"""A clone that lacks an object, or cannot read a ref (ADR-29.2.5): each object of a store as a file of its own, what
`tessr` answers of the clone, the refusal `E-GIT` in an answer, and the repair that its `next:` prints, run."""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

from support.appending import APPEND
from support.finals import FinalAnswers
from support.serving import bringing, credential
from support.world import SRC, WAIT_SECONDS, World, clone_of, command_shim, path_first, removed, run_bounded, deletable, remove_tree

from tessr import API_VERSION, product_version
from tessr.foundation.wire import build_digest

CHECKS = (("check", "--tree", "worktree"), ("check", "--tree", "staged"), ("check", "--tree", "default"))
ASKS = (*CHECKS, ("brief", "SPEC-1"), ("find", "spec", "body"), ("status",))
Answers = dict[tuple[str, ...], tuple[int, str]]
PATHS = [("a lossy clone", "a linked worktree"),
         pytest.param(("a lossy:clone", "a linked:worktree"),
                      marks=pytest.mark.skipif(os.name == "nt", reason="a path of Windows holds no `:`"))]
"""The names of a clone and of a worktree linked to it that a printed line must write so that a shell reads them, and git
in a list of folders."""
PATH_IDS = ["a space", "a colon"]
ID = r"(?:[0-9a-f]{64}|[0-9a-f]{40})"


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


WAY_OUT = re.compile(
    r"see what git cannot read: git fsck; if it names none, run the command again, with your remote in reach; if it names some, "
    r"or if the command is refused again, start again in a new clone: (?:https://\S+/)?docs/user-guide-depth/"
    r"020-errors-by-code\.md#5-gits-store-is-damaged-start-again-in-a-new-clone(?: in Tessera's source repository)?")
"""The one `next:` of a clone whose store git cannot read: Tessera repairs none of it (ADR-29.2.5)."""


def not_way_out(found: Answers) -> list[str]:
    """Each `next:` of an `E-GIT` of `found` that is another line than `WAY_OUT`."""
    return [f"{' '.join(argv)}: {error['next']}" for argv, answer in found.items()
            if (error := egit(answer)) and not WAY_OUT.fullmatch(error["next"])]


def git_files(repo: Path) -> dict[str, bytes]:
    """What each file of the git directory holds, but those of Tessera's own folder."""
    git_dir = repo / ".git"
    return {path.relative_to(git_dir).as_posix(): path.read_bytes() for path in git_dir.rglob("*")
            if path.is_file() and not path.is_relative_to(git_dir / "tessera")}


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
    found = {path.parent.name + path.name: deletable(path) for path in sorted(objects.glob("??/*")) if len(path.name) >= 38}
    assert found, f"no object under {objects}"
    return found


def emptied(path: Path) -> None:
    """The file left empty, as a crash leaves it; git writes an object read-only, so the file is replaced."""
    deletable(path).unlink()
    path.write_bytes(b"")


def commands(line: str) -> list[str]:
    """The command lines that a `next:` prints, as they stand: each clause, or what follows its last `: `, that starts
    with a program. Nothing between quotes ends a clause, and the apostrophe of a word opens no quote."""
    ends, quote, at = [0], "", 0
    while at < len(line):
        char = line[at]
        if quote:
            quote = "" if char == quote else quote
        elif char in "'\"" and not line[at - 1:at].isalnum():
            quote = char
        elif line.startswith(("; ", ": "), at):
            ends += [at, at + 2]
        at += 1
    ends.append(len(line))
    clauses = [line[start:end].strip() for start, end in zip(ends[::2], ends[1::2])]
    return [clause for clause in clauses if re.match(r"(?:[A-Z_]+=\S+ )*(git|cd|mkdir|mv|rm|tessr|unset) ", clause)
            and not clause.startswith("git fsck --no-reflogs")]  # said of a lost commit, to find its id: no repair


def held_files(folder: Path) -> dict[Path, bytes]:
    """What each file under `folder` holds, save an index of a pack, a lock and what git writes while this reads: a
    fetch leaves its maintenance running behind it."""
    found = {}
    for path in folder.rglob("*"):
        if path.suffix not in (".idx", ".lock") and not path.name.startswith("tmp_"):
            with contextlib.suppress(FileNotFoundError, IsADirectoryError, PermissionError):
                found[path] = path.read_bytes()
    return found


def kept_files(repo: Path) -> Counter[bytes]:
    """How many files of the git directory hold each text, wherever they lie, Tessera's own aside: a Scope's store is
    made again."""
    git_dir = repo / ".git"
    return Counter(data for path, data in held_files(git_dir).items() if not path.is_relative_to(git_dir / "tessera"))


def standing(repo: Path) -> dict[Path, bytes]:
    return {**held_files(repo / ".git/objects"), **held_files(repo / ".git/refs")}


def repaired(world: World, repo: Path, line: str, lent: str | None = None, branch: str = "", shell: str = "sh",
             where: Path | None = None, env: dict[str, str] | None = None) -> list[str]:
    """The commands of the `next:` `line`, run by `shell` in `where`, or `repo`, each as it is printed. `lent` stands
    where the line says that another repository can, `branch` for `<branch>`, and for `<id>` what the command before it
    says is missing, or the commit that `git fsck` finds dangling. Of each file that stands no more as it did, the git
    directory still holds the bytes. The commands run, as they were, with `env` exported to them."""
    ran: list[str] = []
    before, kept = standing(repo), kept_files(repo)
    missing: list[str] = []
    store = re.match(r"delete the folder (\S+), then run: tessr system fetch$", line)
    if store:  # the one thing said in words: what it names is a Scope's store, and nothing else
        folder = Path(store[1].strip("'\""))
        assert folder.is_relative_to(repo / ".git/tessera/scopes") and folder != repo / ".git/tessera/scopes", line
        remove_tree(folder)
    found = commands(line)
    assert found, f"no command to run in: {line}"
    for command in found:
        if lent is not None:
            command = re.sub(r"(?<= )(<repository>|origin)(?= |$)", lambda _: shlex.quote(lent), command)
        command = command.replace("<branch>", branch)
        if "<id>" in command and "update-ref" in command:
            assert "git fsck --no-reflogs" in line and "dangling commit" in line, line
            told = run_bounded(["git", "fsck", "--no-reflogs"], cwd=repo, env=world.env, capture_output=True)
            missing = re.findall(rf"^dangling commit ({ID})$", told.stdout.decode("utf-8", "replace"), re.MULTILINE)
        for oid in missing if "<id>" in command else [""]:
            one = command.replace("<id>", oid)
            done = run_bounded([shell, "-c", one], cwd=where or repo, env={**world.env, **(env or {})}, capture_output=True)
            words = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
            if re.search(r"\bgit (-C .+ --git-dir=.+ )?fsck$", one):  # it exits with the kinds of damage it found
                missing = re.findall(rf"^missing \w+ ({ID})$", words, re.MULTILINE)
            elif "<id>" not in command:  # a file that git calls missing where it cannot read it, the answers judge
                assert done.returncode == 0, f"{one}: {words[-300:]}"
            ran.append(one)
    after, now = standing(repo), kept_files(repo)
    gone = [str(path) for path, data in before.items() if after.get(path) != data and now[data] < kept[data]]
    assert gone == [], f"taken away for good by {ran}: {gone}"
    return ran


GIT_FIRST = APPEND + '''import os, re, subprocess, sys
OBJECT = {"blame", "cat-file", "diff-tree", "log", "ls-tree", "merge-base", "rev-list", "show"}
REAL = os.environ["KLEIO_REAL_GIT"]
argv = sys.argv[1:]
at = 0
while at < len(argv) and argv[at].startswith("-"):
    at += 2 if argv[at] in ("-C", "-c", "--git-dir") else 1
command = argv[at] if at < len(argv) else ""
started = argv[argv.index("-C") + 1] if "-C" in argv[:at] else ""
in_view = "/tessera/view/" in os.path.join(started, os.environ.get("GIT_DIR", "")).replace(os.sep, "/")
line, only = os.environ.get("KLEIO_LINE"), os.environ.get("KLEIO_ONLY")
if line and in_view and command in OBJECT and command == only:
    _append(os.environ["KLEIO_MARK"], command + "\\n")
    code = subprocess.run([REAL, *argv]).returncode
    sys.stderr.write(line + "\\n")
    sys.exit(code)
mute = os.environ.get("KLEIO_MUTE")
if mute:
    done = subprocess.Popen([REAL, *argv], stderr=subprocess.PIPE)
    said = done.stderr.read()
    code = done.wait()
    if code and b".pack" in said:
        _append(os.environ["KLEIO_MARK"], command + "\\n")
        named = re.search(rb"packed object ([0-9a-f]+)", said)
        if mute == "cat-file" and command != mute and named:
            sys.stderr.write("fatal: unable to read " + named[1].decode() + "\\n")
            sys.exit(code)
        sys.exit(139)
    sys.stderr.buffer.write(said)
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
the view; with `KLEIO_SPOIL`, it changes the bytes, never the length, of what each object command prints in the clone; with
`KLEIO_MUTE`, a git that fails and names a pack exits 139 and says nothing, as one that crashes there; where it is
`cat-file`, that command alone does, and any other names the object without its pack, as `git log -p` can. Each command it altered is appended to `KLEIO_MARK`."""


def git_first(world: World, **settings: str) -> dict[str, str]:
    """The environment that puts `GIT_FIRST` before git, with `settings`; `KLEIO_MARK` names the file it marks."""
    real = shutil.which("git")
    assert real is not None
    folder = world.root / "git-first"
    if not folder.exists():
        command_shim(folder, "git", GIT_FIRST)
    mark = world.root / "git-first.mark"
    deletable(mark).unlink(missing_ok=True)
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
    conn = FinalAnswers("127.0.0.1", info["port"], timeout=WAIT_SECONDS)
    try:
        conn.request("POST", path, body=json.dumps(bringing(repo, body, world.variables(env))).encode("utf-8"), headers={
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
