#!/usr/bin/env python3
"""Tries `tessr` on one existing project and records evidence. See README.md in this folder.

Run it as `python3 -I trial.py <subcommand> …`. Standard library only. Project files are data: nothing of a project is
ever run, every git remote is a local bare repository, and git is allowed the `file` protocol alone.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import json
import os
import pty
import re
import select
import shlex
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import time
import tomllib
from pathlib import Path

FORMAT = 1
TESSERA = ".tessera"
REGISTRIES = ".tessera/registries.toml"
SLOTS = 3                      # trees whose engine may live at once on this machine, across every harness process
JSON_OUTPUT_CHARS = 20_000     # a command's output kept in the JSON; the raw log always holds the whole
SAMPLES = 10


class TrialError(Exception):
    """A trial that cannot go on; its text is recorded."""


# ---------------------------------------------------------------------------------------------- running commands

def environment(home: Path, extra: dict | None = None) -> dict:
    """An environment built from nothing: no proxy, no agent marker, no user git configuration, no network protocol."""
    home.mkdir(parents=True, exist_ok=True)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "TZ": "UTC", "TERM": "dumb", "NO_COLOR": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
           # A safety net if this process is killed outright; the harness stops every engine itself.
           "TESSR_ENGINE_IDLE_SECONDS": "300"}
    env.update(extra or {})
    return env


class Result:
    def __init__(self, argv, code, out, err, seconds, timed_out):
        self.argv, self.code, self.out, self.err = argv, code, out, err
        self.seconds, self.timed_out = round(seconds, 3), timed_out

    def json(self) -> dict:
        def cut(text):
            return text if len(text) <= JSON_OUTPUT_CHARS else (
                text[:JSON_OUTPUT_CHARS] + f"\n[harness: {len(text) - JSON_OUTPUT_CHARS} more characters in the log]")
        return {"command": shlex.join(self.argv), "exit": self.code, "seconds": self.seconds,
                "timed_out": self.timed_out, "stdout": cut(self.out), "stderr": cut(self.err)}


def kill_group(process: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)


def execute(argv: list[str], cwd: Path, env: dict, timeout: float, data: bytes | None = None) -> Result:
    start = time.monotonic()
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                               start_new_session=True)
    timed_out = False
    try:
        out, err = process.communicate(data, timeout=max(timeout, 0.1))
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_group(process)
        out, err = process.communicate()
    except BaseException:
        kill_group(process)
        raise
    return Result(argv, process.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"),
                  time.monotonic() - start, timed_out)


class Recorder:
    """Runs commands for one subcommand and writes one raw log per `tessr` command, in order."""

    def __init__(self, folder: Path, env: dict):
        if folder.exists():
            shutil.rmtree(folder)
        self.logs = folder / "logs"
        self.logs.mkdir(parents=True)
        self.folder, self.env, self.count = folder, env, 0

    def tessr(self, cwd: Path, *args: str, timeout: float = 600, extra: dict | None = None, label="") -> Result:
        result = execute(["tessr", *args], cwd, {**self.env, **(extra or {})}, timeout)
        self.log(result, label)
        return result

    def log(self, result: Result, label: str = "") -> None:
        self.count += 1
        name = re.sub(r"[^A-Za-z0-9]+", "-", " ".join(result.argv[1:4])).strip("-")[:40]
        (self.logs / f"{self.count:05}{'-' + label if label else ''}-{name}.txt").write_text(
            f"$ {shlex.join(result.argv)}\nexit {result.code}{' (killed at its time limit)' if result.timed_out else ''}"
            f", {result.seconds} s\n--- stdout\n{result.out}\n--- stderr\n{result.err}\n",
            encoding="utf-8", errors="replace")

    def git(self, cwd: Path, *args: str, extra: dict | None = None, data: bytes | None = None, check=True) -> str:
        result = execute(["git", "-c", "core.hooksPath=/dev/null", *args], cwd, {**self.env, **(extra or {})}, 900, data)
        if check and result.code != 0:
            self.log(result, "git-failed")
            raise TrialError(f"git {' '.join(args[:3])} exited {result.code}: {result.err.strip()[-600:]}")
        return result.out


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", errors="replace")
    temporary.replace(path)


# ---------------------------------------------------------------------------------------------- trees and engines

def engine_processes(clone: Path) -> list[int]:
    """Every process whose arguments hold `--repo <clone>`: the engine and its helpers."""
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            with contextlib.suppress(OSError):
                argv = (entry / "cmdline").read_bytes().split(b"\0")
                if any(a == b"--repo" and b == os.fsencode(clone) for a, b in zip(argv, argv[1:])):
                    found.append(int(entry.name))
    return found


def resident_kb(pids: list[int]) -> int:
    """Proportional memory (each shared page counted once over the processes), in kB."""
    total = 0
    for pid in pids:
        with contextlib.suppress(OSError):
            for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
                if line.startswith("Pss:"):
                    total += int(line.split()[1])
    return total


def stop_engine(clone: Path, env: dict) -> dict:
    """`tessr system engine stop`, then a look at the process table; what is left after 5 s is killed and counted."""
    if not clone.is_dir():
        return {"stopped": "no tree", "killed": 0}
    if not engine_processes(clone):
        return {"stopped": "none was running", "killed": 0}
    try:
        said = execute(["tessr", "system", "engine", "stop"], clone, env, 30)
        text = "no answer in 30 s" if said.timed_out else (said.out + said.err).strip()
    except OSError as error:
        text = f"{error}"
    deadline = time.monotonic() + 5
    while (left := engine_processes(clone)) and time.monotonic() < deadline:
        time.sleep(0.05)
    for pid in left:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
    return {"stopped": text, "killed": len(left)}


@contextlib.contextmanager
def slot(wait: float):
    """One of SLOTS machine-wide places. An abstract socket is the lock: the kernel frees it when its holder dies."""
    deadline, told = time.monotonic() + wait, False
    while True:
        for number in range(SLOTS):
            held = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                held.bind(f"\0tessr-adoption-trial-{number}")
            except OSError:
                held.close()
                continue
            try:
                yield
            finally:
                held.close()
            return
        if time.monotonic() > deadline:
            raise TrialError(f"no free slot in {wait:g} s: {SLOTS} trees are already live")
        if not told:
            print(f"waiting for one of {SLOTS} live-tree slots", file=sys.stderr)
            told = True
        time.sleep(0.5)


class Tree:
    """A throwaway clone and its own local bare remote. `with tree:` holds a slot and always stops its engine."""

    def __init__(self, root: Path, name: str, env: dict, wait: float):
        self.root, self.clone, self.remote = root, root / name, root / f"{name}.git"
        self.env, self.wait, self.stopped = env, wait, None

    def __enter__(self):
        self._slot = slot(self.wait)
        self._slot.__enter__()
        return self

    def __exit__(self, *_):
        try:
            self.stopped = stop_engine(self.clone, self.env)
        finally:
            self._slot.__exit__(None, None, None)

    def _clone(self, rec: Recorder) -> None:
        rec.git(self.root, "clone", "-q", "--shared", "--no-tags", str(self.remote), str(self.clone))
        for key, value in (("user.name", "harness"), ("user.email", "harness@example.invalid"), ("gc.auto", "0"),
                           ("commit.gpgsign", "false"), ("remote.origin.tagOpt", "--no-tags")):
            rec.git(self.clone, "config", key, value)

    def create(self, rec: Recorder, source: Path, commit: str) -> None:
        """`source`'s `commit` as branch main. Objects are borrowed through git alternates, never copied or written."""
        stop_engine(self.clone, self.env)
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        rec.git(self.root, "init", "-q", "--bare", "-b", "main", str(self.remote))
        objects = Path(rec.git(source, "rev-parse", "--path-format=absolute", "--git-path", "objects").strip())
        (self.remote / "objects/info/alternates").write_text(f"{objects}\n")
        rec.git(self.remote, "config", "receive.autogc", "false")
        rec.git(self.remote, "update-ref", "refs/heads/main", commit)
        self._clone(rec)

    def copy_of(self, rec: Recorder, other: "Tree") -> None:
        """A second remote with `other`'s branch and ledgers, and a fresh clone of it."""
        stop_engine(self.clone, self.env)
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        shutil.copytree(other.remote, self.remote)
        self._clone(rec)


# ---------------------------------------------------------------------------------------------- reading tessr's answers

LOCATION = re.compile(r"^(.*?):(\d+)(?::(\d+))?$", re.S)


class Lines:
    """The source lines of a tree's files, each file read once; a link out of the tree is never followed."""

    def __init__(self, root: Path):
        self.root, self.files = root.resolve(), {}

    def get(self, path: str, line: int | None) -> str | None:
        if line is None:
            return None
        if path not in self.files:
            full = self.root / path
            try:
                inside = full.resolve().is_relative_to(self.root)
                self.files[path] = full.read_bytes().decode("utf-8", "replace").split("\n") if inside else []
            except OSError:
                self.files[path] = []
        lines = self.files[path]
        return lines[line - 1].rstrip("\r") if 0 < line <= len(lines) else None


def finding(error: dict, lines: Lines, visibility: str) -> dict:
    location = error.get("location") or ""
    placed = LOCATION.match(location)
    path = placed[1] if placed else location
    line = int(placed[2]) if placed else None
    return {"code": error.get("code"), "visibility": visibility, "file": path, "line": line,
            "column": int(placed[3]) if placed and placed[3] else None, "target": error.get("found"),
            "message": error.get("message"), "expected": error.get("expected"), "text": lines.get(path, line),
            "next": error.get("next")}


def answer(result: Result) -> dict | None:
    if result.timed_out:
        return None
    try:
        value = json.loads(result.out)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def refusal_text(result: Result, value: dict | None) -> str:
    """Why a command gave no judgement, in one line."""
    if result.timed_out:
        return f"killed at its time limit after {result.seconds} s"
    error = (value or {}).get("error")
    if isinstance(error, dict):
        return f"{error.get('code')}: {error.get('location')}: {error.get('message')}"
    return (result.err or result.out).strip()[:500] or f"exit {result.code}"


class Judgement:
    """One `tessr check --json`: every finding it lists, and whether it judged at all."""

    LISTS = (("errors", "blocking"), ("unfinished", "unfinished"), ("debt", "debt"), ("ignored", "ignored"))

    def __init__(self, result: Result, lines: Lines):
        self.result, self.value = result, answer(result)
        # Exit 2, or no `errors` list, is "could not judge": never read as clean.
        self.judged = self.value is not None and isinstance(self.value.get("errors"), list) and result.code in (0, 1)
        self.why = None if self.judged else refusal_text(result, self.value)
        if not self.judged and self.value is not None and self.value.get("errors"):
            first = self.value["errors"][0]
            self.why = f"exit {result.code}: {first.get('code')}: {first.get('location')}: {first.get('message')}"
        self.findings = [finding(item, lines, seen) for key, seen in self.LISTS
                         for item in (self.value or {}).get(key) or [] if isinstance(item, dict)]

    def of(self, *kinds: str) -> list[dict]:
        return [item for item in self.findings if item["visibility"] in kinds]


def by_code(findings: list[dict]) -> dict:
    return dict(sorted(collections.Counter(item["code"] for item in findings).items()))


def counts(judgement: Judgement) -> dict:
    return {"judged": judgement.judged, "why_not": judgement.why, "exit": judgement.result.code,
            **{seen: by_code(judgement.of(seen)) for _, seen in Judgement.LISTS}}


def configuration(root: Path) -> dict:
    with open(root / REGISTRIES, "rb") as file:
        return tomllib.load(file)


def registries(config: dict) -> list[dict]:
    return [{"key": key, "prefix": table.get("prefix"), "title": table.get("title"),
             "kind": table.get("storage", {}).get("kind"), "path": table.get("storage", {}).get("path", ""),
             "file_name": table.get("storage", {}).get("file_name"), "check_links": table.get("check_links", True)}
            for key, table in config.get("registries", {}).items()]


def under(path: str, folder: str) -> bool:
    folder = folder.rstrip("/")
    return folder in ("", ".") or path == folder or path.startswith(folder + "/")


# ---------------------------------------------------------------------------------------------- following a next: line

def runnable(next_line: str | None, allowed: tuple[str, ...]) -> list[list[str]] | None:
    """The commands of a `next:` that is one unconditional line of allowed commands, else None. No shell is used."""
    if not next_line or "; " in next_line or "<" in next_line:
        return None
    try:
        words = shlex.split(next_line)
    except ValueError:
        return None
    commands, current = [], []
    for word in words + ["&&"]:
        if word == "&&":
            commands.append(current)
            current = []
        else:
            current.append(word)
    return commands if all(" ".join(c).startswith(allowed) for c in commands) else None


def last_next(text: str) -> str | None:
    found = re.findall(r"^\s*next: (.+)$", text, re.M)
    return found[-1] if found else None


# ---------------------------------------------------------------------------------------------- the trial

class Trial:
    def __init__(self, args):
        self.args, self.out = args, Path(args.out).resolve()
        self.env = environment(self.out / "home")
        self.wait = args.slot_wait

    def tree(self, label: str) -> Tree:
        return Tree(self.out / "trees" / label, self.prepared()["name"], self.env, self.wait)

    def recorder(self, name: str) -> Recorder:
        return Recorder(self.out / name, self.env)

    def prepared(self) -> dict:
        path = self.out / "prepare.json"
        if not path.exists():
            raise TrialError("run `prepare` first: there is no prepare.json in the output folder")
        value = json.loads(path.read_text())
        if not value.get("ok"):
            raise TrialError(f"`prepare` failed: {value.get('error')}")
        return value

    def landed(self) -> dict:
        path = self.out / "land.json"
        value = json.loads(path.read_text()) if path.exists() else {}
        if not value.get("ok"):
            raise TrialError("run `land` first, and have it succeed: " + str(value.get("error", "there is no land.json")))
        return value

    # -- 1. prepare

    def prepare(self) -> dict:
        args = self.args
        described: dict = {}
        if args.project:
            listed = json.loads(Path(args.projects).read_text())
            listed = listed.get("projects", listed) if isinstance(listed, dict) else listed
            matching = [item for item in listed if item.get("id") == args.project]
            if len(matching) != 1:
                raise TrialError(f"{len(matching)} projects have the id {args.project!r} in {args.projects}")
            described = matching[0]
        source = args.src or (
            Path(args.src_root) / (args.project.replace("/", "__") + ".git") if args.project and args.src_root
            else described.get("clone"))
        if source is None:
            raise TrialError("give --src, or a --project that states its `clone`, or --src-root")
        source = Path(source).resolve()
        if not source.is_dir():
            raise TrialError(f"no source repository at {source}")
        rec = self.recorder("prepare")
        config = rec.git(source, "config", "--list")
        if "partialclonefilter" in config.lower() or (source / "shallow").exists():
            raise TrialError(f"{source} is a partial or shallow clone: a trial needs its whole history")
        window = described.get("window") or {}

        def full(revision):
            return rec.git(source, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").strip()

        commit = full(args.commit or described.get("commit") or "HEAD")
        start, end = args.from_sha or window.get("from_sha"), args.to_sha or window.get("to_sha")
        name = re.sub(r"\.git$", "", source.name).split("__")[-1] or "project"
        value = {"name": name, "id": args.project, "source": str(source), "commit": commit,
                 "window": {"from_sha": full(start), "to_sha": full(end)} if start and end else None}
        tree = Tree(self.out / "trees/base", name, self.env, self.wait)
        tree.create(rec, source, commit)
        remotes = rec.git(tree.clone, "remote", "-v").split()
        value.update(
            subject=rec.git(tree.clone, "log", "-1", "--format=%cI %s").strip(),
            commits=int(rec.git(tree.clone, "rev-list", "--count", "HEAD")),
            tracked_files=len(rec.git(tree.clone, "ls-files", "-z").split("\0")) - 1,
            remotes=sorted({word for word in remotes if "/" in word}),
            clone=str(tree.clone), tessr=execute(["tessr", "--version"], tree.clone, self.env, 60).out.strip(),
            git=rec.git(tree.clone, "--version").strip())
        return value

    # -- 2. init

    def init(self) -> dict:
        base, rec = self.prepared(), self.recorder("init")
        with self.tree("init") as tree:
            tree.create(rec, Path(base["source"]), base["commit"])
            plan = rec.tessr(tree.clone, "init", "--plan", timeout=self.args.limit)
            planned = answer(rec.tessr(tree.clone, "init", "--plan", "--json", timeout=self.args.limit)) or {}
            draft = next((step["answer"] for step in planned.get("steps", []) if step.get("step") == "draft"), {})
            first = self._terminal(rec, tree, "first")
            value = {"plan": plan.json(), "proposals": [self._proposal(item) for item in draft.get("proposals") or []],
                     "held": draft.get("held"), "debt_proposed": draft.get("debt"), "first": first}
            hooks = tree.clone / ".git/hooks"
            value["wrote"] = {
                "tracked_or_new": [line for line in rec.git(tree.clone, "status", "--porcelain", "-uall").splitlines()],
                "hooks": sorted(path.name for path in hooks.iterdir() if not path.name.endswith(".sample"))
                if hooks.is_dir() else [],
                "fetch": rec.git(tree.clone, "config", "--get-all", "remote.origin.fetch").splitlines()}
            if (tree.clone / REGISTRIES).exists():
                config = configuration(tree.clone)
                value["declared"] = registries(config)
                value["debt_files"] = config.get("citations", {}).get("debt", [])
                shutil.copytree(tree.clone / TESSERA, rec.folder / "drafted")
                # What the printed `next:` says: commit, push, and init again. Its own hook judges that commit.
                rec.git(tree.clone, "add", "-f", TESSERA)
                commit = execute(["git", "commit", "-q", "-m", "Declare Tessera registries"], tree.clone, self.env,
                                 self.args.limit)
                rec.log(commit, "with-hook")
                value["commit_with_hook"] = commit.json()
                if commit.code == 0:
                    rec.git(tree.clone, "push", "-q", "origin", "main")
                    value["second"] = self._terminal(rec, tree, "second")
                    value["check"] = counts(Judgement(rec.tessr(tree.clone, "check", "--json", "--debt",
                                                                timeout=self.args.limit), Lines(tree.clone)))
            else:
                value["declared"] = []
        value["engine"] = tree.stopped
        return value

    @staticmethod
    def _proposal(item: dict) -> dict:
        files = item.get("files") or []
        return {"registry": item.get("registry"), "path": item.get("path"), "file_name": item.get("file_name"),
                "declared": item.get("declared"), "not_proposed": item.get("not_proposed"),
                # A folder init asks about without proposing it states a reason and a count in place of its files.
                "reason": item.get("reason"), "numbered": item.get("numbered"), "files": len(files),
                "outcomes": dict(sorted(collections.Counter(str(f.get("outcome")) for f in files).items())),
                "duplicates": item.get("duplicates"), "check_links": item.get("check_links"),
                "exclude": item.get("exclude"), "evidence": [e.get("line") for e in item.get("evidence") or []],
                "held": [e.get("line") for e in item.get("held") or []]}

    def _terminal(self, rec: Recorder, tree: Tree, label: str) -> dict:
        """`tessr init` in a pseudo-terminal. Enter is sent each time it waits, silent, at the end of an open line."""
        limit, quiet, start = self.args.limit, 0.25, time.monotonic()
        parent, child = pty.openpty()
        process = subprocess.Popen(["tessr", "init"], cwd=tree.clone, env=self.env, stdin=child, stdout=child,
                                   stderr=child, start_new_session=True)
        os.close(child)
        heard, answers, timed_out = bytearray(), 0, False
        try:
            while True:
                if time.monotonic() - start > limit or answers > 2000:
                    timed_out = True
                    break
                if select.select([parent], [], [], quiet)[0]:
                    try:
                        block = os.read(parent, 65536)
                    except OSError:
                        break
                    if not block:
                        break
                    heard += block
                elif process.poll() is not None:
                    break
                elif heard and not heard.endswith(b"\n"):
                    heard += b"<Enter>"
                    os.write(parent, b"\n")
                    answers += 1
        finally:
            if process.poll() is None:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.wait(0 if timed_out else 10)
                kill_group(process)
            process.wait()
            os.close(parent)
        seconds = time.monotonic() - start
        text = heard.decode("utf-8", "replace").replace("\r\n", "\n")
        (rec.folder / f"transcript-{label}.txt").write_text(text, encoding="utf-8")
        return {"exit": process.returncode, "timed_out": timed_out, "seconds": round(seconds, 3), "answers": answers,
                "seconds_without_the_harness_waits": round(seconds - answers * quiet, 3),
                "questions": [line for line in text.split("\n") if "<Enter>" in line],
                "transcript": text, "next": last_next(text)}

    # -- 3. land

    def config_files(self) -> dict[str, bytes]:
        given = self.args.config
        source = self.out / "init/drafted" if given == "init" else Path(given or "").resolve() if given else None
        if source is None or not source.exists():
            if given != "init":
                raise TrialError("--config names no file or folder")
            tried = (self.out / "init.json").exists() and json.loads((self.out / "init.json").read_text()).get("ok")
            raise TrialError("tessr init, answered with Enter, declared nothing: give a hand-made --config" if tried
                             else "--config init needs a draft: run `init` first")
        if source.is_file():
            return {REGISTRIES: source.read_bytes()}
        return {f"{TESSERA}/{path.relative_to(source).as_posix()}": path.read_bytes()
                for path in sorted(source.rglob("*")) if path.is_file()}

    def _land(self, rec: Recorder, tree: Tree, files: dict[str, bytes]) -> dict:
        """Lands `files` on the local remote's main as UG-15.1 says, converges and adopts. Installs no hook."""
        limit, clone, steps = self.args.limit, tree.clone, []
        project = rec.git(clone, "rev-parse", "HEAD").strip()

        def tessr(*argv):
            result = rec.tessr(clone, *argv, timeout=limit)
            steps.append(result.json())
            return result

        def save(message):
            rec.git(clone, "add", "-A", "-f", TESSERA)
            rec.git(clone, "add", "-A")
            if rec.git(clone, "status", "--porcelain", "--untracked-files=no"):
                rec.git(clone, "commit", "-q", "--no-verify", "-m", message)
                rec.git(clone, "push", "-q", "origin", "main")
                steps.append({"command": f"git add, commit and push: {message}", "exit": 0})

        for path, data in files.items():
            (clone / path).parent.mkdir(parents=True, exist_ok=True)
            (clone / path).write_bytes(data)
        value = {"ok": False, "project_commit": project, "steps": steps}
        validated = tessr("setup", "validate", "--worktree")
        if validated.code != 0:
            value["error"] = "tessr setup validate --worktree: " + refusal_text(validated, None)
            return value
        save("Declare Tessera registries")
        converged = tessr("setup", "converge")
        if converged.code != 0:
            value["error"] = "tessr setup converge: " + refusal_text(converged, None)
            return value
        save("What tessr setup converge wrote")
        declared = registries(configuration(clone))
        for registry in declared:
            if registry["kind"] == "directory" and (clone / registry["path"]).is_dir():
                if tessr("adopt", registry["path"], "--plan").code == 0:
                    tessr("adopt", registry["path"])
        save("What tessr adopt wrote")
        lines = Lines(clone)
        judged = Judgement(tessr("check", "--json", "--debt"), lines)
        # A folder adoption can be refused whole for one file, and a debt list written for another commit can be
        # stale: each finding's own printed command is then run, once.
        followed = self._follow(rec, clone, judged.findings, time.monotonic() + limit)
        if followed:
            value["followed"] = followed
            save("What the printed next: lines wrote")
            judged = Judgement(tessr("check", "--json", "--debt"), Lines(clone))
        tessr("status")
        value.update(ok=judged.judged, registries=declared, check=counts(judged),
                     landed_commit=rec.git(clone, "rev-parse", "HEAD").strip(),
                     files_changed=rec.git(clone, "diff", "--name-status", project, "HEAD").splitlines())
        if not judged.judged:
            value["error"] = f"the landed tree is not judged: {judged.why}"
        self._baseline = judged
        return value

    def _follow(self, rec: Recorder, clone: Path, findings: list[dict], deadline: float) -> list[dict]:
        """Runs the printed `next:` of each unregistered file (adopt or relink) and of a stale debt item (fix, limited to
        the configuration). Nothing else is followed: every other next: edits the project's text or needs its author."""
        done, seen = [], set()
        for item in findings:
            if item["code"] == "E-ENTRY-UNREGISTERED":
                commands = runnable(item["next"], ("tessr adopt ", "tessr relink "))
            elif item["code"] == "E-DEBT-STALE":
                commands = [["tessr", "fix", REGISTRIES]] if item["next"] == "tessr fix" else None
            else:
                continue
            record = {"code": item["code"], "file": item["file"], "next": item["next"], "ran": [], "worked": None}
            if commands is None:
                record["ran"] = "not followed: the line is a choice, or no adopt, relink or fix"
            elif time.monotonic() > deadline:
                record["ran"] = "not followed: time limit"
            else:
                if str(commands) in seen:
                    continue
                seen.add(str(commands))
                commands += [[w for w in c if w != "--plan"] for c in commands if "--plan" in c]
                for command in commands:
                    result = rec.tessr(clone, *command[1:], timeout=max(deadline - time.monotonic(), 1), label="next")
                    record["ran"].append(result.json())
                    if result.code != 0:
                        break
                # `tessr fix` exits 1 when other findings are left, so what it wrote says whether it worked.
                record["worked"] = (f"wrote {REGISTRIES}" in result.out if command[1] == "fix" else result.code == 0)
            done.append(record)
        return done

    def land(self) -> dict:
        base, rec, files = self.prepared(), self.recorder("land"), self.config_files()
        with self.tree("base") as tree:
            tree.create(rec, Path(base["source"]), base["commit"])
            value = self._land(rec, tree, files)
        value["engine"] = tree.stopped
        return value

    # -- 4. findings

    def findings(self) -> dict:
        self.landed()
        rec = self.recorder("findings")
        with self.tree("base") as tree:
            judged = Judgement(rec.tessr(tree.clone, "check", "--json", "--debt", timeout=self.args.limit),
                               Lines(tree.clone))
        if not judged.judged:
            raise TrialError(f"check did not judge: {judged.why}")
        records = list(judged.findings)
        value = {"as_configured": counts(judged)}
        text, removed = reveal((tree.clone / REGISTRIES).read_text(encoding="utf-8"))
        ignored = (tree.clone / TESSERA / "ignore.toml").exists()
        if not removed:
            value["hidden"] = {"measured": True, "removed": [], "note": "check_links = false is declared nowhere"}
        else:
            with self.tree("revealed") as other:
                other.copy_of(rec, tree)
                (other.clone / REGISTRIES).write_text(text, encoding="utf-8")
                rec.git(other.clone, "commit", "-q", "-a", "--no-verify", "-m", "Judge every link")
                rec.git(other.clone, "push", "-q", "origin", "main")
                fetch = rec.tessr(other.clone, "system", "fetch", timeout=self.args.limit)
                shown = Judgement(rec.tessr(other.clone, "check", "--json", "--debt", timeout=self.args.limit),
                                  Lines(other.clone))
            if shown.judged:
                known = collections.Counter(map(place, judged.findings))
                hidden = []
                for item in shown.findings:
                    if known[place(item)] > 0:
                        known[place(item)] -= 1
                    else:
                        hidden.append({**item, "visibility": "hidden"})
                records += hidden
                value["hidden"] = {"measured": True, "removed": removed, "by_code": by_code(hidden)}
            else:
                value["hidden"] = {"measured": False, "removed": removed, "why": shown.why, "fetch_exit": fetch.code}
        write_json(rec.folder / "findings.json", records)
        config = configuration(tree.clone)
        value.update(total=len(records), by_code=by_code(records), records="findings/findings.json",
                     by_visibility=dict(collections.Counter(item["visibility"] for item in records)),
                     not_measured={"citations.exclude": config.get("citations", {}).get("exclude", []),
                                   "citations.history": config.get("citations", {}).get("history", []),
                                   "ignore_list": ignored})
        return value

    # -- 5. citations

    def citations(self) -> dict:
        self.landed()
        rec = self.recorder("citations")
        with self.tree("base") as tree:
            graphed = rec.tessr(tree.clone, "system", "graph", "--json", timeout=self.args.limit)
            graph = answer(graphed)
            judged = Judgement(rec.tessr(tree.clone, "check", "--json", "--debt", timeout=self.args.limit),
                               Lines(tree.clone))
        if not graph or "nodes" not in graph:
            raise TrialError("tessr's own list is not available: " + refusal_text(graphed, graph))
        if not judged.judged:
            raise TrialError(f"check did not judge: {judged.why}")
        reads, documents = tessr_reads(graph, judged.findings, Lines(tree.clone))
        names = {path.rsplit("/", 1)[-1]: root for path, root in documents.items()}
        patterns = json.loads(Path(self.args.patterns).read_text()) if self.args.patterns else [
            pattern for registry in registries(configuration(tree.clone)) for pattern in default_patterns(registry)]
        compiled = [(p, None if p["pattern"] == "@filenames" else re.compile(p["pattern"])) for p in patterns]

        at = collections.defaultdict(list)
        for number, item in enumerate(reads):
            at[item["path"], item["line"]].append((number, item))
        matched, found, skipped, scanned = set(), [], [], 0
        for path in filter(None, rec.git(tree.clone, "ls-files", "-z").split("\0")):
            full = tree.clone / path
            if under(path, TESSERA) or full.is_symlink() or not full.is_file():
                continue
            data = full.read_bytes()
            if b"\0" in data[:8000]:
                skipped.append(path)
                continue
            scanned += 1
            code = CodeSpans(path)
            for number, line in enumerate(data.decode("utf-8", "replace").split("\n"), 1):
                hidden = code.feed(line)
                for pattern, regex in compiled:
                    for start, end, target in occurrences(pattern, regex, line, names):
                        hits = [(i, r) for i, r in at[path, number] if r["start"] < end and start < r["end"]]
                        matched.update(i for i, _ in hits)
                        own = documents.get(path)
                        agree = [r for _, r in hits if same_target(r["to"], target, pattern)]
                        best = (agree or [r for _, r in hits] or [None])[0]
                        found.append({
                            "pattern": pattern["name"], "kind": pattern.get("kind"), "file": path, "line": number,
                            "column": start + 1, "match": line[start:end], "target": target,
                            "read": best is not None, "read_as": best and best["kind"],
                            "tessr_target": best and best["to"], "agrees": bool(agree) if best else None,
                            "refused": bool(best and best["refused"]),
                            "own_document": own is not None and same_target(own, target, pattern),
                            "in_markdown_code": any(a < end and start < b for a, b in hidden), "text": line[:400]})
        rows = {pattern["name"]: self._census(pattern, [o for o in found if o["pattern"] == pattern["name"]])
                for pattern in patterns}
        unmatched = [{**item, "text": Lines(tree.clone).get(item["path"], item["line"])}
                     for number, item in enumerate(reads) if number not in matched and names_document(item)]
        write_json(rec.folder / "occurrences.json", found)
        write_json(rec.folder / "tessr_reads.json", reads)
        write_json(rec.folder / "tessr_reads_no_pattern_matched.json", unmatched)
        places = {(o["file"], o["line"], str(o["target"])) for o in found if not o["own_document"]}
        read = {(o["file"], o["line"], str(o["target"])) for o in found if not o["own_document"] and o["read"]}
        return {"source_of_tessr_list": "tessr system graph --json (nodes' citations, and each node's outside_citers) "
                                        "plus the refused citations and links of tessr check --json",
                "patterns": patterns, "text_files_scanned": scanned, "binary_files_skipped": len(skipped),
                "excluded_files_of_tessr": graph.get("excluded_files"), "by_pattern": rows,
                "places": {"note": "distinct file, line and target over all patterns, a document's own number left out",
                           "all": len(places), "read": len(read), "unread": len(places - read)},
                "tessr_reads": {"to_another_document": sum(1 for r in reads if names_document(r) and not r["refused"]),
                                "inside_one_document": sum(r["inside_its_document"] for r in reads),
                                "ids_refused": sum(1 for r in reads if names_document(r) and r["refused"]),
                                "by_kind": dict(collections.Counter(r["kind"] for r in reads if names_document(r))),
                                "links_refused": sum(1 for r in reads if r["refused"] and not names_document(r)),
                                "links_to_other_files": sum(1 for r in reads if not r["to"] and not r["refused"]),
                                "no_pattern_matched": len(unmatched), "sample": spread(unmatched)},
                "engine": tree.stopped}

    @staticmethod
    def _census(pattern: dict, found: list[dict]) -> dict:
        others = [o for o in found if not o["own_document"]]
        read, unread = [o for o in others if o["read"]], [o for o in others if not o["read"]]

        def brief(items):
            return [{k: o[k] for k in ("file", "line", "match", "tessr_target", "in_markdown_code", "text")}
                    for o in spread(items)]
        return {"kind": pattern.get("kind"), "occurrences": len(found), "own_document": len(found) - len(others),
                "citing": len(others), "files": len({o["file"] for o in others}),
                "distinct_targets": len({str(o["target"]) for o in others}), "read": len(read),
                "read_as": dict(collections.Counter(o["read_as"] for o in read)),
                "read_and_refused": sum(o["refused"] for o in read),
                "read_with_another_target": sum(not o["agrees"] and not o["refused"] for o in read),
                "unread": len(unread), "unread_in_markdown_code": sum(o["in_markdown_code"] for o in unread),
                "read_sample": brief(read), "unread_sample": brief(unread)}

    # -- 6. replay

    def replay(self) -> dict:
        args, base = self.args, self.prepared()
        window = {**(base["window"] or {}), **({"from_sha": args.from_sha} if args.from_sha else {}),
                  **({"to_sha": args.to_sha} if args.to_sha else {})}
        if not window.get("from_sha") or not window.get("to_sha"):
            raise TrialError("no window: give --from-sha and --to-sha, here or to prepare")
        rec, files, source = self.recorder("replay"), self.config_files(), Path(base["source"])
        listed = rec.git(source, "rev-list", "--first-parent", "--reverse",
                         f"{window['from_sha']}..{window['to_sha']}").split()
        value: dict = {"window": window, "commits_in_window": len(listed)}
        if not listed:
            raise TrialError("the window holds no commit")
        parent = rec.git(source, "rev-parse", f"{listed[0]}^1").strip()
        value["continuous"] = parent == rec.git(source, "rev-parse", window["from_sha"]).strip()
        chosen = listed[:args.max_commits]
        value["selection"] = (f"all {len(listed)} first-parent commits" if len(chosen) == len(listed) else
                              f"the first {len(chosen)} consecutive first-parent commits of {len(listed)} "
                              f"(--max-commits {args.max_commits}); the last {len(listed) - len(chosen)} are not replayed")
        commits, refusals, silent, stopped = [], [], [], None
        with self.tree("replay") as tree:
            tree.create(rec, source, window["from_sha"])
            landed = self._land(rec, tree, files)
            value["land"] = landed
            if not landed["ok"]:
                raise TrialError(f"the configuration does not land at the window's start: {landed.get('error')}")
            replay = Replay(self, rec, tree, landed, self._baseline)
            value["baseline"] = {"note": "findings the tree already held when the configuration landed; never counted "
                                         "as refusals", "by_code": by_code(replay.open),
                                 "debt_by_code": by_code(replay.debt), "findings": replay.open}
            start = time.monotonic()
            with open(rec.folder / "commits.jsonl", "w", encoding="utf-8", errors="replace") as stream:
                for number, sha in enumerate(chosen, 1):
                    if time.monotonic() - start > args.total_limit:
                        stopped = f"stopped at commit {number - 1} of {len(chosen)}: total limit of {args.total_limit:g} s"
                        break
                    record = replay.step(number, sha, start + args.total_limit)
                    refusals += record.pop("_refusals")
                    silent += record.pop("_silent")
                    commits.append(record)
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                    stream.flush()
            closing = Judgement(rec.tessr(tree.clone, "check", "--tree", "HEAD", "--json", "--debt",
                                          timeout=args.limit), Lines(tree.clone))
            final = collections.Counter(map(identity, closing.of("blocking", "unfinished")))
            kept = collections.Counter(map(identity, replay.open))
            value["closing_check"] = {**counts(closing), "equals_the_replay_state": final == kept,
                                      "only_in_closing_check": sorted(map(str, (final - kept).elements())),
                                      "only_in_replay_state": sorted(map(str, (kept - final).elements()))}
        write_json(rec.folder / "refusals.json", refusals)
        write_json(rec.folder / "debt_added.json", silent)
        verdicts = collections.Counter(record["verdict"] for record in commits)
        hook = sorted(record["hook_seconds"] for record in commits)
        value.update(
            complete=stopped is None, stopped=stopped or f"replayed {len(commits)} of {len(chosen)} commits chosen",
            replayed=len(commits), verdicts=dict(sorted(verdicts.items())),
            commits_changing_a_registry_file=sum(record["registry_files_changed"] > 0 for record in commits),
            new_documents=sum(len(record["new_documents"]) for record in commits),
            document_renames=sum(len(record["document_renames"]) for record in commits),
            refusals=len(refusals), refusals_by_code=by_code(refusals),
            refusals_cleared_by_following_next=sum(r["cleared_by_following"] is True for r in refusals),
            missed_by_hook=sum(r["seen_by_hook"] is False for r in refusals),
            debt_added=len(silent), hook_seconds={"median": statistics.median(hook), "max": hook[-1]} if hook else None,
            records={"commits": "replay/commits.jsonl", "refusals": "replay/refusals.json",
                     "debt": "replay/debt_added.json"}, engine=tree.stopped)
        return value

    # -- 7. timing

    def timing(self) -> dict:
        self.landed()
        rec = self.recorder("timing")
        base = self.tree("base")
        with self.tree("timing") as tree:
            tree.copy_of(rec, base)

            def check():
                result = rec.tessr(tree.clone, "check", timeout=self.args.limit)
                return {"seconds": result.seconds, "exit": result.code, "timed_out": result.timed_out}, result.out + result.err

            load = os.getloadavg()[0]
            first, _ = check()
            warm, texts = zip(*(check() for _ in range(3)))
            memory = resident_kb(engine_processes(tree.clone))
            stop_engine(tree.clone, self.env)
            restarted, _ = check()
        return {"first_check": first, "warm_checks": list(warm), "warm_median_seconds": statistics.median(
                    w["seconds"] for w in warm), "warm_outputs_identical": len(set(texts)) == 1,
                "check_after_engine_restart": restarted, "engine_memory_kb": memory,
                "load_average_before": round(load, 2), "cores": os.cpu_count(), "engine": tree.stopped}


# ---------------------------------------------------------------------------------------------- replay, one commit

def identity(item: dict) -> tuple:
    """What makes two findings of two trees the same: never the line number, which moves."""
    return item["code"], item["file"], item["target"]


def place(item: dict) -> tuple:
    return item["code"], item["file"], item["line"], item["column"], item["target"]


def introduced(now: list[dict], before: list[dict], renames: dict[str, str]) -> list[dict]:
    """The findings of `now` that `before` did not hold, `before` read through this commit's renames. A second look, by
    the text of the line, carries a finding whose target moved with its folder."""
    keys = collections.Counter((i["code"], renames.get(i["file"], i["file"]), i["target"]) for i in before)
    left = []
    for item in now:
        if keys[identity(item)] > 0:
            keys[identity(item)] -= 1
        else:
            left.append(item)
    texts: collections.Counter = collections.Counter()
    for item in before:
        key = (item["code"], renames.get(item["file"], item["file"]), item["target"])
        if keys[key] > 0 and item["text"]:
            keys[key] -= 1
            texts[item["code"], key[1], item["text"]] += 1
    fresh = []
    for item in left:
        key = (item["code"], item["file"], item["text"])
        if texts[key] > 0:
            texts[key] -= 1
        else:
            fresh.append(item)
    return fresh


class Replay:
    """The state carried from one replayed commit to the next: the findings open, the debt, and our files."""

    def __init__(self, trial: Trial, rec: Recorder, tree: Tree, landed: dict, baseline: Judgement):
        self.trial, self.rec, self.tree, self.clone = trial, rec, tree, tree.clone
        self.previous = landed["project_commit"]
        self.registries = landed["registries"]
        self.open, self.debt = baseline.of("blocking", "unfinished"), baseline.of("debt")
        self.overlay: dict[str, tuple[str, str]] = {}
        self.extra: dict[str, tuple[str, str]] = {}
        self.attributes: list[str] = []
        self.unjudged: list[str] = []
        self._keep_ours()
        for line in landed["files_changed"]:
            path = line.split("\t")[-1]
            if path == ".gitattributes":
                old = self.git("cat-file", "blob", f"{self.previous}:{path}", check=False).splitlines()
                self.attributes = [x for x in self.git("cat-file", "blob", f"HEAD:{path}").splitlines() if x not in old]
            elif not under(path, TESSERA):
                mode, sha = self.git("ls-files", "-s", "--", path).split()[:2]
                self.extra[path] = (mode, sha)

    def git(self, *args, **options) -> str:
        return self.rec.git(self.clone, *args, **options)

    def _keep_ours(self) -> None:
        self.overlay = {}
        for row in filter(None, self.git("ls-files", "-s", "-z", "--", TESSERA).split("\0")):
            head, path = row.split("\t", 1)
            self.overlay[path] = tuple(head.split()[:2])

    def _place(self, sha: str) -> None:
        """The project's tree at `sha` with our files over it, in the index and in the working tree."""
        index = {"GIT_INDEX_FILE": str(self.tree.root / "next-index")}
        self.git("read-tree", sha, extra=index)
        ours = dict(self.overlay)
        for path, entry in self.extra.items():
            if not self.git("ls-files", "-z", "--", path, extra=index):
                ours[path] = entry
        if self.attributes:
            theirs = self.git("cat-file", "blob", f"{sha}:.gitattributes", check=False)
            text = theirs + ("" if not theirs or theirs.endswith("\n") else "\n") + "\n".join(self.attributes) + "\n"
            blob = self.git("hash-object", "-w", "--stdin", data=text.encode()).strip()
            ours[".gitattributes"] = ("100644", blob)
        rows = "".join(f"{mode} {blob}\t{path}\0" for path, (mode, blob) in ours.items())
        self.git("update-index", "-z", "--index-info", extra=index, data=rows.encode())
        self.git("read-tree", "--reset", "-u", self.git("write-tree", extra=index).strip())
        self.git("clean", "-fdq")

    def _changes(self, sha: str) -> dict:
        fields = self.git("diff", "--name-status", "-M", "-l0", "-z", self.previous, sha).split("\0")
        added, renames, count, touched, at = [], [], 0, 0, 0

        def ours(path):
            return any(under(path, registry["path"]) for registry in self.registries)
        while at < len(fields) and fields[at]:
            status, path = fields[at], fields[at + 1]
            at, count, new = at + 2, count + 1, path
            if status[0] in "RC":
                new, at = fields[at], at + 1
                if status[0] == "R":
                    renames.append({"from": path, "to": new, "similarity": int(status[1:])})
            elif status == "A":
                added.append(path)
            touched += ours(path) or ours(new)
        return {"files_changed": count, "registry_files_changed": touched, "renames": len(renames),
                "new_documents": [p for p in added if p.endswith(".md") and ours(p)],
                "document_renames": [r for r in renames if ours(r["from"]) or ours(r["to"])],
                "_renames": {r["from"]: r["to"] for r in renames}}

    def _judge(self, number: int, deadline: float) -> tuple[Result, Judgement | None, Judgement | None]:
        """The installed hook's own command, then the two JSON judgements it does not print: the whole staged tree, and,
        after a refusal, the hook's own scope (`--changed`)."""
        label = f"c{number:04}"
        # git names the index it is about to commit to its hook; the hook passes it on.
        named = {"GIT_INDEX_FILE": str(self.clone / ".git/index")}

        def left():
            return max(deadline - time.monotonic(), 0.1)
        hook = self.rec.tessr(self.clone, "system", "pre-commit", timeout=left(), extra=named, label=label)
        if hook.timed_out:
            return hook, None, None
        lines = Lines(self.clone)
        whole = Judgement(self.rec.tessr(self.clone, "check", "--tree", "staged", "--json", "--debt", timeout=left(),
                                         label=label), lines)
        scope = Judgement(self.rec.tessr(self.clone, "check", "--tree", "staged", "--changed", "--json",
                                         timeout=left(), label=label), lines) if hook.code == 1 else None
        return hook, whole, scope

    def step(self, number: int, sha: str, end: float) -> dict:
        start = time.monotonic()
        deadline = min(start + self.trial.args.commit_limit, end + self.trial.args.commit_limit)
        when, _, subject = self.git("log", "-1", "--format=%cI%n%s", sha).rstrip("\n").partition("\n")
        parents = len(self.git("rev-list", "--parents", "-1", sha).split()) - 1
        changes = self._changes(sha)
        renames = changes.pop("_renames")
        self._place(sha)
        hook, whole, scope = self._judge(number, deadline)
        record = {"number": number, "commit": sha, "date": when, "subject": subject, "parents": parents, **changes,
                  "hook_exit": hook.code, "hook_seconds": hook.seconds, "notices": sorted(
                      collections.Counter(re.findall(r"^tessr: notice\[([\w-]+)\]", hook.out, re.M)).items()),
                  "_refusals": [], "_silent": []}
        problem = None
        if hook.timed_out or (whole and whole.result.timed_out) or (scope and scope.result.timed_out):
            problem, record["verdict"] = f"over the limit of {self.trial.args.commit_limit:g} s a commit", "timeout"
        elif hook.code not in (0, 1):
            problem, record["verdict"] = (hook.out + hook.err).strip()[:1500], "not_judged"
        elif not whole.judged or (scope and not scope.judged):
            problem, record["verdict"] = (whole.why or scope.why), "not_judged"
        if problem:
            # No verdict is made up: the open findings stay as they were, and a later commit may show what this one added.
            record["problem"] = problem
            self.unjudged.append(sha)
            if record["verdict"] == "timeout":
                record["engine"] = stop_engine(self.clone, self.trial.env)
        else:
            self._compare(record, renames, whole, scope, number, deadline)
            for item in record["_refusals"] + record["_silent"]:
                item["or_introduced_by"] = list(self.unjudged)
            self.unjudged = []
        self._commit(sha, when)
        record["seconds"] = round(time.monotonic() - start, 3)
        return record

    def _compare(self, record, renames, whole, scope, number, deadline) -> None:
        now = whole.of("blocking", "unfinished")
        fresh = introduced(now, self.open, renames)
        hooked = scope.of("blocking") if scope else []
        seen = collections.Counter(map(place, hooked))
        only_hook = introduced([i for i in hooked if place(i) not in set(map(place, now))], self.open, renames)
        fresh += only_hook
        record["verdict"] = "pass" if scope is None else "refused" if any(
            place(i) in seen for i in fresh) else "refused_for_older_findings"
        record["findings_open_before"] = len(self.open)
        debt = whole.of("debt")
        for item in introduced(debt, self.debt, renames):
            record["_silent"].append(self._refusal(record, item))
        followed = self._follow_next(record, fresh, deadline)
        after, late = now, []
        if followed:
            hook2, whole2, scope2 = self._judge(number, deadline)
            record["after_following"] = {"hook_exit": hook2.code}
            if whole2 and whole2.judged and hook2.code in (0, 1) and (scope2 is None or scope2.judged):
                after, debt = whole2.of("blocking", "unfinished"), whole2.of("debt")
                late = introduced(after, self.open + fresh, renames)
                fresh_left = introduced(after, self.open, renames)
                record["after_following"].update(new_findings_left=len(fresh_left),
                                                 appeared=len(late))
            else:
                record["after_following"]["problem"] = "not judged again"
                followed = []
        still = collections.Counter(map(identity, introduced(after, self.open, renames)))
        by_file = {(item["code"], item["file"]): item for item in followed}
        for item, origin in [(i, "commit") for i in fresh] + [(i, "following next:") for i in late]:
            refusal = self._refusal(record, item)
            cleared = None
            if followed and origin == "commit":
                cleared = still[identity(item)] == 0
                still[identity(item)] -= not cleared
            refusal.update(origin=origin, seen_by_hook=place(item) in seen if origin == "commit" else None,
                           followed=by_file.get((item["code"], item["file"])), cleared_by_following=cleared)
            record["_refusals"].append(refusal)
        record["new_findings"] = len(fresh)
        record["findings_gone"] = len(introduced([{**i, "file": renames.get(i["file"], i["file"])} for i in self.open],
                                                 after, {}))
        self.open, self.debt = after, debt
        record["findings_open_after"] = len(after)

    @staticmethod
    def _refusal(record: dict, item: dict) -> dict:
        return {"commit": record["commit"], "number": record["number"], "subject": record["subject"],
                "code": item["code"], "file": item["file"], "line": item["line"], "column": item["column"],
                "target": item["target"], "message": item["message"], "expected": item["expected"],
                "text": item["text"], "next": item["next"], "class": None}

    def _follow_next(self, record, fresh, deadline) -> list[dict]:
        followed = self.trial._follow(self.rec, self.clone, fresh, deadline)
        if any(isinstance(item["ran"], list) for item in followed):
            self.git("add", "-A", "-f", "--", TESSERA)
            outside = self.git("diff", "--name-only").splitlines()
            if outside:
                record["following_wrote_outside_tessera"] = outside
            self._keep_ours()
        return followed

    def _commit(self, sha: str, when: str) -> None:
        """The project did make this commit: it is made here with its message, author and dates, on one parent."""
        author, email, date = self.git("log", "-1", "--format=%an%n%ae%n%aI", sha).rstrip("\n").split("\n")
        message = self.git("log", "-1", "--format=%B", sha)
        made = self.git("commit-tree", self.git("write-tree").strip(), "-p", "HEAD", "-F", "-", data=message.encode(),
                        extra={"GIT_AUTHOR_NAME": author or "unknown", "GIT_AUTHOR_EMAIL": email or "unknown",
                               "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": when}).strip()
        self.git("update-ref", "refs/heads/main", made)
        self.git("push", "-q", "origin", "main")
        self.previous = sha


# ---------------------------------------------------------------------------------------------- findings, citations

def reveal(text: str) -> tuple[str, list[str]]:
    """The configuration with every `check_links = false` line taken out, proven by reading both."""
    kept, removed = [], []
    for line in text.split("\n"):
        (removed if re.match(r"^\s*check_links\s*=\s*false\s*(#.*)?$", line) else kept).append(line)
    wanted = tomllib.loads(text)
    declared = [key for key, table in wanted.get("registries", {}).items() if table.get("check_links") is False]
    for key in declared:
        del wanted["registries"][key]["check_links"]
    if tomllib.loads("\n".join(kept)) != wanted:
        raise TrialError("check_links = false is written in a form the harness cannot take out by line")
    return "\n".join(kept), [f"registries.{key}.check_links" for key in declared]


def spread(items: list, count: int = SAMPLES) -> list:
    """Up to `count` items, evenly spaced and always the same ones."""
    return items if len(items) <= count else [items[i * len(items) // count] for i in range(count)]


def tessr_reads(graph: dict, findings: list[dict], lines: Lines) -> tuple[list[dict], dict]:
    """Every Citation and link tessr read, one record each with its place, and each document's path."""
    documents = {node["path"]: node["address"] for node in graph["nodes"] if node.get("kind") == "root" and node.get("path")}
    paths = {address: path for path, address in documents.items()}
    reads = []

    def add(path, line, start, end, to, kind, refused):
        own = documents.get(path)
        reads.append({"path": path, "line": line, "start": start, "end": end, "to": to, "kind": kind,
                      "refused": refused, "inside_its_document": bool(to and own and to.split(".")[0] == own)})
    for item in graph["citations"]:
        span = item["range"]
        add(paths.get(item["root"]), span["line"], span["start"], span["end"], item["to"], item["kind"], bool(item["code"]))
    for node in graph["nodes"]:
        for item in node.get("outside_citers") or []:
            for span in item.get("ranges") or [{"line": item["line"], "start": 0, "end": 1 << 30}]:
                add(item["path"], span["line"], span["start"], span["end"], node["address"], item["kind"], False)
    known = {(r["path"], r["line"], r["start"]) for r in reads}
    for item in findings:
        if item["code"].startswith(("E-CITE-", "E-LINK-")) and item["column"]:
            start = item["column"] - 1
            if (item["file"], item["line"], start) in known:
                continue
            text, target = lines.get(item["file"], item["line"]) or "", item["target"] or ""
            link = item["code"].startswith("E-LINK-")
            close = text.find(")", start)
            end = (close + 1 if close >= 0 else len(text)) if link else start + max(len(target), 1)
            add(item["file"], item["line"], start, end, None if link else target, "link" if link else "address", True)
    return reads, documents


def names_document(read: dict) -> bool:
    """Whether a read place names another numbered document: one tessr resolved, or an id it refused. A refused link
    does not say so; one whose text or path a pattern matches is still counted as read by that pattern."""
    return (bool(read["to"]) or read["refused"] and read["kind"] != "link") and not read["inside_its_document"]


def same_target(address: str | None, target, pattern: dict) -> bool:
    if address is None:
        return False
    root = address.split("::")[-1].split(".")[0]
    if isinstance(target, str):
        return root == target
    prefix, _, number = root.rpartition("-")
    return number.isdigit() and int(number) == target and pattern.get("prefix") in (None, prefix)


def default_patterns(registry: dict) -> list[dict]:
    if registry["kind"] != "directory" or not registry["prefix"]:
        return []
    prefix = registry["prefix"]
    return [{"name": f"{prefix} n", "kind": "token", "prefix": prefix,
             "pattern": rf"(?i)(?<![\w-]){re.escape(prefix)}[-_ #]{{0,2}}0*(?P<n>\d+)(?![\w])"},
            {"name": f"{registry['key']} file name", "kind": "path", "prefix": prefix, "pattern": "@filenames"}]


def occurrences(pattern: dict, regex, line: str, names: dict[str, str]):
    """(start, end, target) of each match: a number from the group `n`, else the whole match, else a document's id."""
    if regex is None:
        for match in re.finditer(r"[^\s()<>\[\]\"'`/#?]+\.md\b", line):
            root = names.get(match[0])
            if root and pattern.get("prefix") in (None, root.rpartition("-")[0]):
                yield match.start(), match.end(), root
        return
    for match in regex.finditer(line):
        number = match.groupdict().get("n")
        yield match.start(), match.end(), int(number) if number and number.isdigit() else match[0]


class CodeSpans:
    """Where a markdown line is code: fences and backtick spans of one line. An approximation, used only to explain."""

    def __init__(self, path: str):
        self.markdown, self.fence = path.lower().endswith((".md", ".markdown", ".mdx")), None

    def feed(self, line: str) -> list[tuple[int, int]]:
        if not self.markdown:
            return []
        mark = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if self.fence:
            if mark and mark[1].startswith(self.fence) and not line.strip().strip(self.fence[0]):
                self.fence = None
            return [(0, len(line))]
        if mark:
            self.fence = mark[1]
            return [(0, len(line))]
        return [match.span() for match in re.finditer(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)", line)]


# ---------------------------------------------------------------------------------------------- the command line

ORDER = ("prepare", "init", "land", "findings", "citations", "timing", "replay")


def perform(trial: Trial, name: str) -> bool:
    """Runs one subcommand and always writes `<name>.json`, a failure included."""
    started, start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), time.monotonic()
    path = trial.out / f"{name}.json"
    path.unlink(missing_ok=True)
    try:
        value = getattr(trial, name)()
        value = {"ok": True, **value}
    except (TrialError, OSError, ValueError, KeyError, re.error) as error:
        value = {"ok": False, "error": f"{type(error).__name__}: {error}"}
    except BaseException as error:
        write_json(path, {"format": FORMAT, "subcommand": name, "ok": False, "error": f"interrupted: {error!r}"})
        raise
    write_json(path, {"format": FORMAT, "subcommand": name, "started": started,
                      "seconds": round(time.monotonic() - start, 3), **value})
    complete = value["ok"] and value.get("complete", True)
    print(f"{name}: {'ok' if complete else value.get('error') or value.get('stopped')} "
          f"({time.monotonic() - start:.1f} s) {path}")
    return bool(complete)


def main() -> int:
    parser = argparse.ArgumentParser(description="Try tessr on one existing project and record evidence.")
    parser.add_argument("subcommand", choices=(*ORDER, "run", "sweep"),
                        help="run: every step in order; sweep: stop every engine of the output folder's trees")
    parser.add_argument("--out", required=True, help="output folder: one JSON per subcommand, raw logs, the trees")
    parser.add_argument("--src", help="the project's bare repository")
    parser.add_argument("--project", help="an id of projects.json, in place of --src, --commit and the window")
    parser.add_argument("--projects", default=str(Path(__file__).resolve().parent.parent / "projects.json"))
    parser.add_argument("--src-root", help="with --project: the folder of <id>.git, `/` written `__` "
                                           "(default: the project's own `clone` field)")
    parser.add_argument("--commit", help="the commit tried (default: the project's, else HEAD)")
    parser.add_argument("--from-sha")
    parser.add_argument("--to-sha")
    parser.add_argument("--config", default="init", help="a registries.toml, a .tessera folder, or `init`, its draft")
    parser.add_argument("--patterns", help="a JSON list of {name, pattern, kind, prefix?}; see README.md")
    parser.add_argument("--max-commits", type=int, default=150)
    parser.add_argument("--limit", type=float, default=600, help="seconds for one tessr command")
    parser.add_argument("--commit-limit", type=float, default=120, help="seconds for the checks of one replayed commit")
    parser.add_argument("--total-limit", type=float, default=1800, help="seconds for the replay's commits")
    parser.add_argument("--slot-wait", type=float, default=7200, help="seconds to wait for a live-tree slot")
    parser.add_argument("--drop-trees", action="store_true", help="with run: delete the clones once it ends")
    args = parser.parse_args()
    if not sys.flags.isolated:
        parser.error("run it isolated: python3 -I trial.py …")
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda signum, _: sys.exit(128 + signum))
    trial = Trial(args)
    trial.out.mkdir(parents=True, exist_ok=True)
    if args.subcommand == "sweep":
        for clone in (trial.out / "trees").glob("*/*"):
            if (clone / ".git").exists():
                print(clone, stop_engine(clone, trial.env))
        return 0
    if args.subcommand != "run":
        return 0 if perform(trial, args.subcommand) else 3
    results = {}
    for name in ORDER:
        needs = {"prepare": (), "init": ("prepare",), "land": ("prepare",), "replay": ("prepare",)}.get(name, ("land",))
        if not all(results.get(need) for need in needs):
            (trial.out / f"{name}.json").unlink(missing_ok=True)
            print(f"{name}: not run, {needs[0]} failed")
            results[name] = False
            continue
        results[name] = perform(trial, name)
    if args.drop_trees:
        shutil.rmtree(trial.out / "trees", ignore_errors=True)
    return 0 if all(results.values()) else 3


if __name__ == "__main__":
    sys.exit(main())
