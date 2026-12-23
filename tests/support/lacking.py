"""A clone that lacks an object, or cannot read a ref (ADR-29.2.5): each object of a store as a file of its own, what
`tessr` answers of the clone, the refusal `E-GIT` in an answer, and the repair that its `next:` prints, run."""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import sys
from pathlib import Path

from support.appending import APPEND
from support.serving import credential
from support.world import SRC, WAIT_SECONDS, World, clone_of, removed, run_bounded

from tessr import API_VERSION, product_version
from tessr.foundation.wire import build_digest

CHECKS = (("check", "--tree", "worktree"), ("check", "--tree", "staged"), ("check", "--tree", "default"))
ASKS = (*CHECKS, ("brief", "SPEC-1"), ("find", "spec", "body"), ("status",))
Answers = dict[tuple[str, ...], tuple[int, str]]
ID = r"(?:[0-9a-f]{64}|[0-9a-f]{40})"
FETCH = re.compile(r"git -c fetch\.negotiationAlgorithm=noop fetch --no-tags --no-write-fetch-head (\S+) "
                   rf"({ID}|<id>)")
COMMANDS = re.compile(rf"{FETCH.pattern}|git unpack-objects -r < [^\s,;]+|git fsck(?! ?--)|git fetch [\w-]+"
                      rf"|git update-ref \S+ {ID}|tessr system fetch")
"""The commands a `next:` of the object view gives, as ADR-29.2.5 words them."""


def ask(world: World, repo: Path, asks: tuple[tuple[str, ...], ...] = ASKS, env: dict[str, str] | None = None) -> Answers:
    found = {}
    for argv in asks:
        result = world.tessr(repo, *argv, "--json", env=env)
        found[argv] = (result.code, result.out)
    return found


def ended(world: World, repo: Path) -> None:
    world.tessr(repo, "system", "engine", "stop")


def forgotten(world: World, repo: Path) -> None:
    """The engine ended and its Derived index emptied: the next command reads git."""
    ended(world, repo)
    if (repo / ".git/tessera/index").exists():
        removed(repo / ".git/tessera/index")


def egit(answer: tuple[int, str]) -> dict | None:
    """The one error of an answer that is `E-GIT`, exit 2; None for any other answer."""
    code, out = answer
    held = json.loads(out) if out else {}
    error = held.get("error") or next(iter(held.get("errors", [])), {})
    return error if code == 2 and error.get("code") == "E-GIT" else None


def wrong(found: Answers, wanted: Answers, oid: str = "") -> list[str]:
    """The answers of `found` that are neither the wanted one nor `E-GIT` whose `found` names `oid` or quotes git."""
    bad = []
    for argv, answer in found.items():
        error = egit(answer)
        if answer == wanted[argv]:
            continue
        if error is None:
            bad.append(f"{' '.join(argv)}: exit {answer[0]}, {answer[1][:300]}")
        elif oid and oid not in error["found"] and not re.search(r"\b(error|fatal):", error["found"]):
            bad.append(f"{' '.join(argv)}: E-GIT names neither {oid} nor git's words: {error['found']}")
    return bad


def loose(world: World, git_dir: Path) -> dict[str, Path]:
    """Every object of the store of `git_dir`, unpacked into a file of its own, by its id."""
    objects = git_dir / "objects"
    aside = git_dir / "packs-aside"
    if list((objects / "pack").glob("*.pack")):
        (objects / "pack").rename(aside)
        (objects / "pack").mkdir()
        for pack in sorted(aside.glob("*.pack")):
            done = run_bounded(["git", "--git-dir", str(git_dir), "unpack-objects", "-q"], cwd=git_dir, env=world.env,
                               input=pack.read_bytes(), capture_output=True)
            assert done.returncode == 0, done.stderr
        removed(aside)
    found = {path.parent.name + path.name: path for path in sorted(objects.glob("??/*")) if len(path.name) >= 38}
    assert found, f"no object under {objects}"
    return found


def emptied(path: Path) -> None:
    """The file left empty, as a crash leaves it; git writes an object read-only, so the file is replaced."""
    path.unlink()
    path.write_bytes(b"")


def fsck(world: World, repo: Path) -> list[str]:
    """The ids that `git fsck` lists as missing."""
    done = run_bounded(["git", "fsck"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8", errors="replace")
    return re.findall(rf"^missing \w+ ({ID})$", done.stdout + done.stderr, re.MULTILINE)


def repaired(world: World, repo: Path, line: str, lent: str | None = None) -> list[str]:
    """The repair that the `next:` `line` prints, run in `repo`: each file or folder it names is deleted, a pack's files
    moved out of the store, then its commands run in their order. `lent` stands where the line says that another
    repository can. The commands run, as they were."""
    ran, named = [], []
    commands = list(COMMANDS.finditer(line))
    assert commands, f"no command to run in: {line}"
    prose = line[:commands[0].start()]
    for word in re.findall(r"[^\s,;'\"`]+", prose):
        path = Path(os.path.normpath(repo / word.rstrip(".:")))
        if (path.is_relative_to(repo / ".git") or path.is_relative_to(repo / "..")) and path != repo and path.exists():
            named.append(path)
    pack = next((command[0].split("< ")[1] for command in commands if "unpack-objects" in command[0]), None)
    for path in named if pack is None else [path for path in named if not path.is_dir()]:
        assert path.is_relative_to(repo / ".git") and path != repo / ".git", f"told to delete {path}: {line}"
        if pack is not None and "/objects/pack/pack-" in path.as_posix():
            out = Path(os.path.normpath(repo / pack)).parent if "<" not in pack else repo / ".git"
            for file in path.parent.glob(f"{path.stem}.*"):
                file.rename(out / file.name)
        elif path.is_dir():
            assert path.is_relative_to(repo / ".git/tessera/scopes"), f"told to delete the folder {path}: {line}"
            shutil.rmtree(path)
        elif path.exists() and "/objects/pack/pack-" not in path.as_posix():
            path.unlink()
    missing: list[str] = []
    for command in commands:
        words = command[0]
        if words == "git fsck":
            missing = fsck(world, repo)
            ran.append(words)
            continue
        if words == "tessr system fetch":
            result = world.tessr(repo, "system", "fetch")
            assert result.code == 0, f"{words}: {result.out}{result.err}"
            ran.append(words)
            continue
        fetch = FETCH.fullmatch(words)
        if lent is not None and fetch:
            words = words.replace(f" {fetch[1]} ", f" {lent} ")
        for oid in missing if "<id>" in words else [""]:
            one = words.replace("<id>", oid)
            done = run_bounded(["sh", "-c", one], cwd=repo, env=world.env, capture_output=True)
            stopped = "unpack-objects" in one and done.returncode == 128  # at the damage: what it lost is fetched next
            assert done.returncode == 0 or stopped, f"{one}: {done.stderr.decode('utf-8', 'replace')[-300:]}"
            ran.append(one)
    return ran


GIT_FIRST = APPEND + '''import os, subprocess, sys
OBJECT = {"blame", "cat-file", "diff-tree", "log", "ls-tree", "merge-base", "rev-list", "show"}
REAL = os.environ["KLEIO_REAL_GIT"]
argv = sys.argv[1:]
at = 0
while at < len(argv) and argv[at].startswith("-"):
    at += 2 if argv[at] in ("-C", "-c", "--git-dir") else 1
command = argv[at] if at < len(argv) else ""
in_view = "/tessera/view/" in os.environ.get("GIT_DIR", "").replace(os.sep, "/")
line, only = os.environ.get("KLEIO_LINE"), os.environ.get("KLEIO_ONLY")
if line and in_view and command in OBJECT and command == only:
    _append(os.environ["KLEIO_MARK"], command + "\\n")
    code = subprocess.run([REAL, *argv]).returncode
    sys.stderr.write(line + "\\n")
    sys.exit(code)
if os.environ.get("KLEIO_SPOIL") and not in_view and command in OBJECT:
    done = subprocess.Popen([REAL, *argv], stdout=subprocess.PIPE)
    spoilt = done.stdout
    _append(os.environ["KLEIO_MARK"], command + "\\n")
    batch = "--batch" in argv or "--batch-check" in argv
    while True:
        header = spoilt.readline()
        if not header:
            break
        body = b""
        if batch and "--batch" in argv and header.split()[-1:][0:1] and header.split()[-1].isdigit():
            body = spoilt.read(int(header.split()[-1]))
            sys.stdout.buffer.write(header + b"x" * len(body) + spoilt.read(1))
        else:
            sys.stdout.buffer.write(header if batch else b"x" * (len(header) - 1) + b"\\n")
        sys.stdout.buffer.flush()
    sys.exit(done.wait())
os.execv(REAL, [REAL, *argv]) if os.name != "nt" else sys.exit(subprocess.run([REAL, *argv]).returncode)
'''
"""A `git` first on an engine's `PATH`. With `KLEIO_LINE`, it adds that line to the standard error of each `KLEIO_ONLY` run in
the view; with `KLEIO_SPOIL`, it changes the bytes, never the length, of what each object command prints in the clone.
Each command it altered is appended to `KLEIO_MARK`."""


def git_first(world: World, **settings: str) -> dict[str, str]:
    """The environment that puts `GIT_FIRST` before git, with `settings`; `KLEIO_MARK` names the file it marks."""
    from support.world import command_shim, path_first

    real = shutil.which("git")
    assert real is not None
    folder = world.root / "git-first"
    if not folder.exists():
        command_shim(folder, "git", GIT_FIRST)
    mark = world.root / "git-first.mark"
    mark.unlink(missing_ok=True)
    return {"PATH": path_first(folder, os.environ["PATH"]), "KLEIO_REAL_GIT": real, "KLEIO_MARK": str(mark), **settings}


DOOR = """
import json, sys
from pathlib import Path
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git, serve

def one(question):
    try:
        found = serve(lambda: Git(Path(sys.argv[1])).objects([question]))[0]
    except TesseraError as refused:
        return refused.diagnostics[0].code
    return None if found is None else found[0]

print(json.dumps([one(question) for question in json.load(sys.stdin)]))
"""


def asked_of_the_door(world: World, repo: Path, questions: list[str], env: dict[str, str] | None = None) -> list:
    """What Tessera's git door says of each question, asked in a request of its own: the object's id, None where it is
    absent, or the code of the refusal."""
    done = run_bounded([sys.executable, "-c", DOOR, str(repo)], cwd=repo, input=json.dumps(questions).encode(),
                       env={**world.env, "PYTHONPATH": str(SRC), **(env or {})}, capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return json.loads(done.stdout)


def of_the_engine(world: World, repo: Path, path: str, body: dict, env: dict[str, str] | None = None) -> tuple[int, dict]:
    """The status and the answer of one request with editor buffers, to the clone's engine, started in `env`."""
    assert world.tessr(repo, "status", env=env).code == 0
    info = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    conn = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=WAIT_SECONDS)
    try:
        conn.request("POST", path, body=json.dumps(body).encode("utf-8"), headers={
            **credential(info["key"], clone_of(repo), "POST", path), "X-Tessera-API": str(API_VERSION),
            "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(), "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def stored(repo: Path) -> set[str]:
    """The files of the clone's object store."""
    objects = repo / ".git/objects"
    return {path.relative_to(objects).as_posix() for path in objects.rglob("*") if path.is_file()}
