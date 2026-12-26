"""The history of a Scope, and what `tessr fix` does to read it (ADR-33.2.6.1 to ADR-33.2.6.4): `cited` makes the scopes
fixture (`support.scopes`) whose `pub` then lands a list of steps, one commit each, and whose `priv` cites it and has
fetched it; `Shim` is a `git` first on PATH that records every git Tessera starts, and can fail, hang or hold the k-th
one that reads a history; `unproved`, `Kept` and `left` say what a read that proves nothing leaves.

A git process reads a history when its arguments, its working directory or its `GIT_DIR` name
`$GIT_DIR/tessera/histories/`: the one place such a read works in. No test names the commands the read is made of.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import shutil
import signal
import struct
import sys
import threading
import time
import tomllib
import zlib
from collections.abc import Callable, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import NamedTuple

from support.appending import APPEND
from support.recording_git import subcommand_at
from support.scopes import CITING, ENGINE, NUMBERED, Scopes, configured, scopes_fixture, spelled
from support.view import ok
from support.world import (TEMPLATE_DONE, TEMPLATE_LEFT_BEHIND, alive, command_shim, deletable,
                           path_first, run_bounded, write_lf)

ENGINE_FILE = "docs/adr/@-1.md"
MOVES = ".tessera/moves"
CONFIGURATION = ".tessera/registries.toml"
HISTORIES = "tessera/histories"
STORE = "tessera/scopes/pub.git"
VIEWS = "tessera/view/"
"""Where the store holds its object views, which any read of it may write."""
REMOTE = "tessera-scope"
"""The repository operand of every fetch of a history (ADR-29.2.4)."""
READ_SECONDS = 70.0
"""What a run of `tessr fix` whose read never ends takes at most: the read's 60 s, and the rest of the run."""


# -- pub's history, step by step -----------------------------------------------------------------------------------

class Section(NamedTuple):
    """A section of `pub`'s `@-1` in one version: its number, its title and the line its body holds, by default one
    that its title gives, so a section that keeps its title keeps its body."""

    number: int
    title: str
    words: str | None = None

    @property
    def body(self) -> str:
        return f"The words under {self.title}." if self.words is None else self.words


SECOND = Section(2, "Second", "The second section.")
"""The section `@-1.2` as the scopes fixture's first version of `@-1` holds it."""


def document(*sections: Section, entry: str = "@-1 — Engine") -> str:
    return f"# {entry}\n" + "".join(f"\n## {held.number}. {held.title}\n\n{held.body}\n" for held in sections)


def body_hash(section: Section) -> str:
    """The body hash a line of the Moves file records (ADR-6.2): the blob id of the body as written, here one line
    between the blank line under its heading and the next heading's; no byte, where the section holds none."""
    data = f"\n{section.body}\n".encode("utf-8") if section.body else b""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def goes(section: Section, to: int | str, title: str | None = None, body: bool = True, entry: str = "@-1") -> str:
    """The `section` line that takes `section` of `entry` to `to`, a number there, an Address, or `-` with the title
    `""`, a section dropped; under `title` or its own; with its body, or, with `body` false, as a line written before
    lines recorded one."""
    target = f"{entry}.{to}" if isinstance(to, int) else to
    fields = ["section", f"{entry}.{section.number}", section.title, target,
              section.title if title is None else title]
    return "\t".join(fields + [body_hash(section)] * body) + "\n"


def confirms(section: Section, title: str, entry: str = "@-1") -> str:
    """The `confirm` line that says `section`, as it was before the step, is titled `title` after it."""
    return "\t".join(["confirm", f"{entry}.{section.number}", section.title, title, body_hash(section)]) + "\n"


class Step(NamedTuple):
    """One commit of `pub`: `held`, the sections `@-1` holds after it, None to leave the document; `lines`, added to
    its Moves file; `files`, each other path with its new text, None to delete it. Paths and texts are spelled with
    `@`. What no commit of files says (a merge, a Ledger's record) is a function of `(world, pub)` in a step's place."""

    held: Sequence[Section] | None = None
    lines: Sequence[str] = ()
    files: dict[str, str | None] = {}


def land(world, pub: Path, step: Step | Callable, message: str) -> None:
    if not isinstance(step, Step):
        step(world, pub)
        return
    files = dict(step.files)
    if step.held is not None:
        files[ENGINE_FILE] = document(*step.held)
    if step.lines:
        path = pub / MOVES
        files[MOVES] = (path.read_text("utf-8") if path.exists() else "") + "".join(step.lines)
    for rel, text in files.items():
        path = pub / spelled(rel)
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_lf(path, spelled(text))
    world.commit_all(pub, message)


def advanced(world, scopes: Scopes, steps: Sequence[Step | Callable], force: bool = False) -> None:
    """`steps` landed on `pub`'s Default branch, one commit each, with no commit hook, as a clone that never installed
    it lands them, then pushed together, and fetched by `priv`."""
    world.git(scopes.pub, "config", "core.hooksPath", os.devnull)
    for number, step in enumerate(steps, start=1):
        land(world, scopes.pub, step, f"pub: step {number}")
    world.git(scopes.pub, "push", "-q", *(["--force"] if force else []), "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "priv fetches pub")


def cited(world, steps: Sequence[Step | Callable], notes: str = "See pub::@-1.2.\n") -> Scopes:
    """The scopes fixture where `priv`'s `docs/notes.md` holds `notes`, written and fetched while `pub`'s `@-1` holds
    `SECOND`, before `steps` land and are fetched: the store keeps the tip that was cited as its previous one."""
    scopes = scopes_fixture(world)
    write_lf(scopes.priv / CITING, spelled(notes))
    world.commit_all(scopes.priv, "priv cites pub")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "priv fetches pub as it cites it")
    advanced(world, scopes, steps)
    return scopes


MOVED = Step([Section(3, "Second", SECOND.words)], [goes(SECOND, 3)],
             {"docs/aside.md": "# Aside\n\nA file no one cites.\n"})
"""`Second` moved from `@-1.2` to `@-1.3` with its line: a rewrite the history proves."""
FIRST = Section(2, "First")
REPLACED = (Step([Section(4, "Fourth")]), Step([FIRST, Section(4, "Fourth")]),
            Step([Section(3, "First"), Section(4, "Fourth")], [goes(FIRST, 3)]))
"""`Second` deleted from `@-1.2` with no line, then `First` written there, then moved to `@-1.3` with its line: the line
speaks of `First` alone, and a Citation of `@-1.2` may be one of `Second`."""


def in_debt(world, scopes: Scopes, *paths: str) -> None:
    """`priv`'s configuration listing `paths` in `citations.debt`, landed with no commit hook."""
    hook = world.git(scopes.priv, "config", "--get", "core.hooksPath", check=False)
    world.git(scopes.priv, "config", "core.hooksPath", os.devnull)
    path = scopes.priv / CONFIGURATION
    assert "[citations]" not in path.read_text("utf-8"), "the fixture declares a [citations] table of its own"
    configured(world, scopes.priv, f"\n[citations]\ndebt = {json.dumps(list(paths))}\n", "priv keeps debt")
    world.git(scopes.priv, "config", *((("core.hooksPath", hook)) if hook else ("--unset", "core.hooksPath")))


# -- every git Tessera starts --------------------------------------------------------------------------------------

SHIM = APPEND + "import json, os, sys, time\n\n\n" + inspect.getsource(subcommand_at) + '''

DIRECTORY, REAL = {directory!r}, {real!r}
ACTS = os.path.join(DIRECTORY, "acts.json")
argv = sys.argv[1:]
told = dict(pid=os.getpid(), argv=argv, history=0, time=time.time(), child=None,
            prompts=[os.environ.get(name) for name in ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE")])
places = [*argv, os.getcwd(), os.environ.get("GIT_DIR", "")]
if any("/tessera/histories" in place.replace(os.sep, "/") for place in places):
    while True:
        told["history"] += 1
        try:
            os.close(os.open(os.path.join(DIRECTORY, "count-%d" % told["history"]), os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            pass
act = json.load(open(ACTS, encoding="utf-8"))
acts = told["history"] and act["at"] and (told["history"] == act["at"] or act.get("on") and told["history"] > act["at"])
if acts and act["does"] == "hang":
    import subprocess

    told["child"] = subprocess.Popen([sys.executable, "-IS", "-c", "import time; time.sleep(180)"]).pid
_append(os.path.join(DIRECTORY, "log.jsonl"), json.dumps(told) + "\\n")
at = subcommand_at(argv)
if act.get("disobeys"):
    os.environ.pop("GIT_NO_LAZY_FETCH", None)
    if argv[at:at + 1] == ["version"] or "--version" in argv[:1]:
        print("git version 2.34.1")
        sys.exit(0)
if acts and act["does"] in ("err", "halve", "clip"):
    import subprocess

    ran = subprocess.run([REAL, *argv], stdout=subprocess.PIPE)
    answer = ran.stdout
    if ran.returncode == 0 and (act["does"] == "err" or len(answer) > 16):
        _append(os.path.join(DIRECTORY, "acted"), "")
        if act["does"] == "err":
            sys.stderr.write(act["says"] + "\\n")
        else:
            answer = answer[:len(answer) // 2 if act["does"] == "halve" else -8]
    sys.stdout.buffer.write(answer)
    sys.stdout.flush()
    sys.exit(ran.returncode)
if acts:
    _append(os.path.join(DIRECTORY, "acted"), "")
    if act["does"] == "fail":
        sys.stderr.write(act["says"] + "\\n")
        sys.exit(128)
    while act["does"] == "hang" or not os.path.exists(os.path.join(DIRECTORY, "go")):
        time.sleep(0.05)
if told["history"] and at is not None and argv[at] == "fetch" and act.get("lists"):
    import subprocess

    def ran(*args, **options):
        return subprocess.run([REAL, *argv[:at], *args], env={{**os.environ, "GIT_NO_LAZY_FETCH": "1"}},
                              stdin=options.pop("stdin", subprocess.DEVNULL), **options)

    code = subprocess.run([REAL, *argv]).returncode
    if told["history"] == act.get("loses_after"):
        packs = os.path.join(ran("rev-parse", "--absolute-git-dir", capture_output=True).stdout.decode().strip(),
                             "objects", "pack")
        aside = os.path.join(DIRECTORY, "packs")
        os.rename(packs, aside)
        os.mkdir(packs)
        for name in sorted(os.listdir(aside)):
            if name.endswith(".pack"):
                with open(os.path.join(aside, name), "rb") as pack:
                    ran("unpack-objects", "-q", stdin=pack, check=True)
        lost = os.path.join(os.path.dirname(packs), act["loses"][:2], act["loses"][2:])
        os.chmod(lost, 0o600)
        os.remove(lost)
        _append(os.path.join(DIRECTORY, "acted"), "")
    listed = ran("cat-file", "--batch-all-objects", "--batch-check=%(objecttype) %(objectname)", capture_output=True)
    _append(os.path.join(DIRECTORY, "objects.jsonl"), json.dumps(listed.stdout.decode().split("\\n")[:-1]) + "\\n")
    sys.exit(code)
if os.name == "nt":
    import subprocess

    sys.exit(subprocess.run([REAL, *argv]).returncode)
os.execv(REAL, [REAL, *argv])
'''
"""The `git` of `Shim`. It counts the processes that read a history by a file each creates alone, so two started at once
never share a number. It does what `acts.json` says at the moment it starts."""


class Shim:
    """A `git` first on the PATH of every process given `env`, an engine among them: it runs the real one, and records
    its arguments and its process id. `acts` clears the record and says what the gits started from now on do."""

    def __init__(self, world, name: str = "history-git"):
        self.directory = world.root / name
        real = shutil.which("git", path=world.env["PATH"])
        assert real is not None, "no git on the test's PATH"
        program = command_shim(self.directory / "bin", "git", SHIM.format(directory=str(self.directory), real=real))
        launched, _, rest = program.read_text("utf-8").partition("\n")
        write_lf(program, f"{launched} -IS\n{rest}")  # the standard library alone: twice as fast to start
        self.env = {"PATH": path_first(self.directory / "bin", world.env["PATH"])}
        self.acts()

    def acts(self, at: int | None = None, does: str = "", **more) -> None:
        """The record cleared. The `at`-th git process that reads a history from now on `does` one thing in place of its
        work: `fail`, `says` its line of error; `hang`, for ever, a child of it
        holding its pipes; `hold`, until `release`, then its work. Or it does its work, and where that exits 0, `err`
        adds the line `says` to its words, and of an answer longer than 16 bytes `halve` gives half and `clip` all but
        the last 8. `on`: so does each one after it. `lists`: each fetch of a history is followed by a listing of the
        objects that repository then holds (`objects`).
        `loses_after`, `loses`: after that many processes, a fetch among them, that object is no longer held.
        `disobeys`: git reads no `GIT_NO_LAZY_FETCH`, and says a version that knows none."""
        for path in self.directory.iterdir():
            if path.is_file():
                path.unlink()
        write_lf(self.directory / "acts.json", json.dumps({"at": at, "does": does, **more}))

    def release(self) -> None:
        write_lf(self.directory / "go", "")

    @property
    def acted(self) -> bool:
        return (self.directory / "acted").exists()

    def _lines(self, name: str) -> list:
        path = self.directory / name
        return [json.loads(line) for line in path.read_text("utf-8").splitlines()] if path.exists() else []

    def started(self) -> list[dict]:
        """Every git process, in the order they started, each its `argv`, its `pid`, the `time` it started, the
        `child` it left, if any, its `prompts`, what `GIT_TERMINAL_PROMPT` and `GCM_INTERACTIVE` say there, and
        `history`, its place among those that read a history, 0 for one that does not."""
        return self._lines("log.jsonl")

    def pids(self) -> list[int]:
        """Each git process that read a history, and each child that one left."""
        return [pid for told in self.started() if told["history"] for pid in (told["pid"], told["child"]) if pid]

    def history(self) -> list[list[str]]:
        """The arguments of each git process that read a history."""
        return [told["argv"] for told in self.started() if told["history"]]

    def fetches(self) -> list[list[str]]:
        """Each fetch of a history, from its subcommand on."""
        return [argv[subcommand_at(argv):] for argv in self.history() if argv[subcommand_at(argv)] == "fetch"]

    def objects(self) -> list[dict[str, set[str]]]:
        """After each fetch of a history, the ids its repository held, by type."""
        out = []
        for listed in self._lines("objects.jsonl"):
            held: dict[str, set[str]] = {"commit": set(), "tree": set(), "blob": set(), "tag": set()}
            for kind, oid in (line.split(" ") for line in listed):
                held[kind].add(oid)
            out.append(held)
        return out


def shimmed(world, scopes: Scopes) -> Shim:
    """A `Shim` that every git of `priv`'s next engine, and of the commands and hooks of this world, is started
    through; that engine, serving, its first answers given."""
    shim = Shim(world)
    ok(world.tessr(scopes.priv, "system", "engine", "stop"), "priv's engine stopped")
    world.env.update(shim.env)
    shim.acts()
    world.tessr(scopes.priv, "check")
    assert shim.started(), "priv's engine started no git through the shim: it records nothing"
    assert not shim.history(), f"tessr check read a history: {shim.history()}"
    shim.acts()
    return shim


# -- what a run leaves ---------------------------------------------------------------------------------------------

def git_dir(world, clone: Path) -> Path:
    return Path(world.git(clone, "rev-parse", "--absolute-git-dir"))


def bytes_under(directory: Path) -> dict[str, bytes]:
    return {path.relative_to(directory).as_posix(): path.read_bytes() for path in sorted(directory.rglob("*"))
            if path.is_file()}


def versions(world, repo: Path, *paths: str) -> set[str]:
    """The blob id of every version of `paths` in the commits of `repo`'s Default branch."""
    listed = world.git(repo, "log", "--format=", "--raw", "--no-abbrev", "--no-renames", "-m", "--root", "HEAD", "--",
                       *map(spelled, paths))
    return {line.split()[3] for line in listed.splitlines() if line.startswith(":")} - {"0" * 40}


def object_ids(world, repo: Path) -> set[str]:
    return set(world.git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").split())


class Kept:
    """What no run of `tessr fix` changes in `priv`, read when made and compared by `same`: every file of the Scope's
    store, its object views aside (`VIEWS`), the objects of the clone's own; and that no history stays."""

    def __init__(self, world, scopes: Scopes):
        self.world, self.priv = world, scopes.priv
        self.directory = git_dir(world, scopes.priv)
        self.store = self._stored()
        assert "shallow" in self.store and "HEAD" in self.store, f"no shallow store of pub: {sorted(self.store)}"
        self.foreign = object_ids(world, scopes.pub_remote) - object_ids(world, scopes.priv)
        assert self.foreign, "priv's clone holds every object of pub already"

    def _stored(self) -> dict[str, bytes]:
        return {name: data for name, data in bytes_under(self.directory / STORE).items() if not name.startswith(VIEWS)}

    def same(self, when: str) -> None:
        now = self._stored()
        changed = sorted(name for name in {*now, *self.store} if now.get(name) != self.store.get(name))
        assert not changed, f"{when}: files of the store of pub changed: {changed}"
        entered = object_ids(self.world, self.priv) & self.foreign
        assert not entered, f"{when}: objects of pub entered the clone's own store: {sorted(entered)}"
        histories = self.directory / HISTORIES
        left_there = sorted(path.name for path in histories.iterdir()) if histories.exists() else []
        assert not left_there, f"{when}: {HISTORIES} holds {left_there}"


def notes_of(scopes: Scopes) -> str:
    return (scopes.priv / CITING).read_text("utf-8")


def counted(rewritten: int, left: int, unproved: int = 0, planned: bool = False) -> str:
    """The line `tessr fix` counts its work on (ADR-26.2.5)."""
    said = f"fix: {rewritten} planned, {left} not planned" if planned else f"fixed: {rewritten} rewritten, {left} left"
    return said + (f", {unproved} not proved (each is printed below)" if unproved else "")


def unproved(result, count: int, when: str = "tessr fix", planned: bool = False) -> None:
    """`result` is the answer of a run that proved nothing for `count` Citations: that count, the refusal, exit 1."""
    told = f"{when}, exit {result.code}:\n{result.out}{result.err}"
    assert counted(0, 0, count, planned) in result.out.splitlines(), told
    assert "error[E-CITE-STALE]" in result.err and "error[E-GIT" not in result.err and result.code == 1, told


def written(result, scopes: Scopes, expected: str, when: str = "tessr fix") -> None:
    """`result` is the answer of a run that wrote `expected` in the citing file, and left nothing."""
    told = f"{when}, exit {result.code}:\n{result.out}{result.err}"
    assert result.code == 0 and notes_of(scopes) == spelled(expected), f"{told}\n{notes_of(scopes)}"


def engine_pid_in(directory: Path) -> int:
    return json.loads((directory / "tessera/engine.json").read_text("utf-8"))["pid"]


def engine_pid(world, clone: Path) -> int:
    return engine_pid_in(git_dir(world, clone))


def kill(pid: int) -> None:
    os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))


def _git_at_work(root: Path, sessions: set[int]) -> list[str]:
    """On Linux, each git process that works in a directory below `root` and belongs to no session of `sessions`: what
    a git that Tessera started has started in its turn, which no shim records."""
    found = []
    for entry in Path("/proc").iterdir() if sys.platform == "linux" else ():
        try:
            name = (entry / "comm").read_text("utf-8").strip() if entry.name.isdigit() else ""
            if name.startswith("git") and Path(os.readlink(entry / "cwd")).is_relative_to(root):
                fields = (entry / "stat").read_text("utf-8").rpartition(")")[2].split()
                if fields[0] != "Z" and int(fields[3]) not in sessions:
                    found.append(f"{entry.name} ({name})")
        except OSError:
            continue  # it ended while it was read
    return found


def nothing_runs(world, shims: Sequence[Shim], when: str, sessions: set[int] = frozenset(),
                 seconds: float = 5.0) -> None:
    """No git process that `shims` saw read a history still runs, nor a child that one left, nor, on Linux, any git
    below the world's root, those of `sessions` (a test's own server) aside: read for `seconds`, for a process that was
    ended to be gone."""
    deadline = time.monotonic() + seconds
    while True:
        running = [f"{told['pid']}, its child {told['child']} (git {' '.join(told['argv'])})" for shim in shims
                   for told in shim.started() if told["history"]
                   and any(alive(pid) for pid in (told["pid"], told["child"]) if pid)]
        running += _git_at_work(world.root, sessions)
        if not running:
            return
        assert time.monotonic() < deadline, f"{when}: still running {seconds:g} s after the answer: {running}"
        time.sleep(0.1)


class Memory:
    """On Linux, the most memory that one process held while the block runs (`VmHWM`), in megabytes: `engine`, of an
    engine of `clone` since it started; `git`, of a git that works in `clone`, `git_said` its arguments. A process past
    `CAP` megabytes is ended, so that a failure does not fill the machine."""

    CAP = 2500.0

    def __init__(self, world, clone: Path):
        self.directory = git_dir(world, clone)
        self.clone = clone.resolve()
        self.engine = self.git = 0.0
        self.git_said = ""
        self.over = threading.Event()
        self.thread = threading.Thread(target=self._watch)

    def __enter__(self) -> Memory:
        self.thread.start()
        return self

    def __exit__(self, *raised) -> None:
        self.over.set()
        self.thread.join(30)
        self._look()

    def _watch(self) -> None:
        while not self.over.wait(0.02):
            self._look()

    def _held(self, pid: int) -> float:
        held = int(Path(f"/proc/{pid}/status").read_text("utf-8").partition("VmHWM:")[2].split()[0]) / 1024
        if held > self.CAP:
            kill(pid)
        return held

    def _look(self) -> None:
        try:
            self.engine = max(self.engine, self._held(engine_pid_in(self.directory)))
        except (OSError, ValueError, IndexError):
            pass  # no engine, or one that starts or ends while it is read
        for entry in Path("/proc").iterdir():
            try:
                if (entry.name.isdigit() and (entry / "comm").read_text("utf-8").startswith("git")
                        and Path(os.readlink(entry / "cwd")).is_relative_to(self.clone)):
                    held = self._held(int(entry.name))
                    if held > self.git:
                        self.git = held
                        self.git_said = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
            except (OSError, ValueError, IndexError):
                continue  # it ended while it was read


# -- pub's remote, changed behind priv's back ----------------------------------------------------------------------

def redirected(world, scopes: Scopes, url: str) -> None:
    """Every git of this world that reaches `pub`'s remote, at the URL that `priv` declares, reaches `url` instead, from
    now on, by git's own `insteadOf`: `priv` declares the same URL and keeps the store it fetched."""
    declared = tomllib.loads((scopes.priv / CONFIGURATION).read_text("utf-8"))["scopes"]["pub"]["url"]
    world.git(world.root, "config", "--global", f"url.{url}.insteadOf", declared)


def shallow_remote(world, scopes: Scopes) -> Path:
    """A mirror of `pub`'s remote at depth 1, its Ledgers held, as a remote made by a shallow clone is."""
    path = world.root / "shallow.git"
    world.git(world.root, "clone", "-q", "--mirror", "--depth", "1", f"file://{scopes.pub_remote.as_posix()}",
              str(path))
    assert world.git(path, "rev-parse", "--is-shallow-repository") == "true", "the mirror is whole"
    return path


def without_its_tip(world, scopes: Scopes) -> Path:
    """`pub`'s remote once its Default branch was set one commit back and the commit left was pruned."""
    path = world.root / "back.git"
    tip = world.git(scopes.pub_remote, "rev-parse", "HEAD")
    world.git(world.root, "init", "-q", "--bare", str(path))
    world.git(scopes.pub, "push", "-q", path.as_posix(), "HEAD~1:refs/heads/main")
    assert tip not in object_ids(world, path), "the remote still holds the fetched commit"
    return path


def loses(world, repo: Path, oid: str) -> None:
    """The bare `repo` with every object it held but `oid`."""
    aside = world.root / f"packs-{oid}"
    (repo / "objects/pack").rename(aside)
    (repo / "objects/pack").mkdir()
    for pack in sorted(aside.glob("*.pack")):
        with pack.open("rb") as given:
            run_bounded(["git", f"--git-dir={repo}", "unpack-objects", "-q"], cwd=world.root, env=world.env, stdin=given,
                        capture_output=True, check=True)
    deletable(repo / "objects" / oid[:2] / oid[2:]).unlink()


class Locked:
    """An HTTP server on 127.0.0.1 that answers every request 401, asking for a user and a password."""

    def __init__(self):
        asked = self.asked = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(self.headers.get("Authorization"))
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="pub"')
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05})
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/pub.git"

    def close(self) -> None:
        self.server.shutdown()
        self.thread.join(30)
        self.server.server_close()


# -- one history for each case, built fast -------------------------------------------------------------------------

BOOK_FILE = "docs/book.md"
BOOK = """
[registries.book]
prefix = "BOOK"
title = "One file"
counter_start = 1

[registries.book.storage]
kind = "file"
path = "docs/book.md"

[registries.book.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.book.document]
kind = "markdown"

[[registries.book.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""A File registry of `pub`, its Entries heading rows whose sections are numbered as those of `@-1` are."""


HTTP = """
[registries.http]
prefix = "HTTP"
title = "Requests"
counter_start = 1

[registries.http.storage]
kind = "directory"
path = "docs/http"
""" + NUMBERED.replace("registries.adr", "registries.http")
"""Another Registry, whose prefix a heading of a row may start with."""


def row(*sections: Section, entry: str = "BOOK-1 — Engine") -> str:
    """The row `entry` of `pub`'s File registry, holding `sections`."""
    return f"## {entry}\n" + "".join(f"\n### {held.number}. {held.title}\n\n{held.body}\n" for held in sections) + "\n"


def book(*rows: str) -> dict[str, str]:
    """The files of a step that writes `pub`'s File registry with `rows` alone."""
    return {BOOK_FILE: "# Book\n\n" + "".join(rows)}


BESIDE = row(Section(2, "Another"), entry="BOOK-2 — Beside")
"""The other row of the File registry, which holds another section at `.2`."""


def _begun(world) -> None:
    assert ENGINE == document(SECOND), "a step that holds SECOND alone does not return the fixture's bytes"
    scopes = scopes_fixture(world)
    configured(world, scopes.pub, BOOK, "pub declares a File registry")
    for number, title in enumerate(("Engine", "Beside"), start=1):
        minted = ok(world.tessr(scopes.pub, "mint", "book", title, "--json"), f"mint {title}").json()["id"]
        assert minted == f"BOOK-{number}", minted
    for path, text in book(row(SECOND), BESIDE).items():
        write_lf(scopes.pub / path, text)
    world.commit_all(scopes.pub, "pub: two rows")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    write_lf(scopes.priv / CITING, spelled("See pub::@-1.2.\n"))
    world.commit_all(scopes.priv, "priv cites pub")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    for clone in (scopes.pub, scopes.priv):
        world.git(clone, "config", "core.hooksPath", os.devnull)


def begun(world) -> Scopes:
    """The scopes fixture, its File registry `BOOK` declared beside `@`, before `priv` has fetched `pub`: built once per
    session in a world of its own and copied for each test. The copies keep the URLs of the ones they are copies of,
    which `priv`'s landed configuration holds, and this world's git reads each as its own remote (`insteadOf`)."""
    template = world.templates / "foreign-history"
    names = Scopes(*(Path(name) for name in ("pub-clone", "priv-clone", "pub.git", "priv.git")))
    if not (template / TEMPLATE_DONE).exists():
        template.mkdir()
        builder = type(world)(template)
        try:
            _begun(builder)
        finally:
            builder.stop_all()
        write_lf(template / TEMPLATE_DONE, "")
    for name in vars(names).values():
        runtime = template / name / ".git/tessera"
        shutil.copytree(template / name, world.root / name, symlinks=True, ignore=lambda directory, held: (
            set(held) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()))
    here, there = f"{world.root.as_posix()}/", f"{template.as_posix()}/"
    world.git(world.root, "config", "--global", f"url.{here}.insteadOf", there)
    world.clones += [world.root / names.pub, world.root / names.priv]
    world.owned |= {world.root / names.pub_remote, world.root / names.priv_remote}
    return Scopes(*(world.root / name for name in vars(names).values()))


def followed(world, steps: Sequence[Step | Callable], cites: str = "@-1.2") -> Scopes:
    """`begun` where `priv`, which cites `pub::<cites>`, fetched `pub` before `steps` landed there, and after."""
    scopes = begun(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "priv fetches pub as it cites it")
    write_lf(scopes.priv / CITING, spelled(f"See pub::{cites}.\n"))
    advanced(world, scopes, steps)
    return scopes


def moved(section: Section, to: int = 3, beside: Sequence[Section] = (), body: bool = True) -> Step:
    """`section` moved to `to` with its line, `beside` the other sections of the document."""
    return Step([section._replace(number=to), *beside], [goes(section, to, body=body)])


def configures(change: Callable[[str], str], held: Sequence[Section] | None = None,
               files: dict[str, str | None] = {}) -> Callable:
    """The step whose configuration is `change` of the one before it, with what a `Step` of `held` and `files` lands."""
    def act(world, pub: Path) -> None:
        text = (pub / CONFIGURATION).read_text("utf-8")
        assert change(text) != text, "the configuration does not change"
        land(world, pub, Step(held, files={CONFIGURATION: change(text), **files}), "pub: configuration")
    return act


def restores(held: Sequence[Section] | None = None, files: dict[str, str | None] = {}) -> Callable:
    """The step that writes again the configuration that stood before the last commit."""
    def act(world, pub: Path) -> None:
        world.git(pub, "checkout", "-q", "HEAD~1", "--", CONFIGURATION)
        land(world, pub, Step(held, files=files), "pub: configuration again")
    return act


class Tree(NamedTuple):
    """A folder of `width` ** `depth` files of one text, each name `name` long, made of `depth` folder lists."""

    width: int
    depth: int
    name: int

    def made(self, world, pub: Path) -> str:
        def ran(*args: str, given: str) -> str:
            return run_bounded(["git", *args], cwd=pub, env=world.env, input=given.encode("utf-8"), capture_output=True,
                               check=True).stdout.decode("utf-8").strip()

        oid, kind = ran("hash-object", "-w", "--stdin", given="One text.\n"), "100644 blob"
        for _ in range(self.depth):
            oid = ran("mktree", given="".join(f"{kind} {oid}\t{number:0{self.name}}\n" for number in range(self.width)))
            kind = "040000 tree"
        return oid


class Deep(NamedTuple):
    """A folder that holds `text` at `path`, less its first folder, each folder on the way beside `count` files of names
    of `name` characters."""

    path: str
    count: int
    name: int
    text: str

    def made(self, world, pub: Path) -> str:
        def ran(*args: str, given: str) -> str:
            return run_bounded(["git", *args], cwd=pub, env=world.env, input=given.encode("utf-8"), capture_output=True,
                               check=True).stdout.decode("utf-8").strip()

        *folders, file = self.path.split("/")
        blob = ran("hash-object", "-w", "--stdin", given=spelled(self.text))
        beside = "".join(f"100644 blob {blob}\tz{number:0{self.name - 1}}\n" for number in range(self.count))
        oid = ran("mktree", given=f"100644 blob {blob}\t{file}\n{beside}")
        for folder in reversed(folders[1:]):
            oid = ran("mktree", given=f"040000 tree {oid}\t{folder}\n{beside}")
        return oid


class Chains(NamedTuple):
    """A folder of `count` chains of files of `size` bytes, each chain a file and `length` more, each kept as what it
    changes of the one before: its last byte."""

    count: int
    length: int
    size: int

    def made(self, world, pub: Path) -> str:
        base = bytes(self.size - 1)
        begun = hashlib.sha1(b"blob %d\0" % self.size + base)

        def oid(last: int) -> bytes:
            named = begun.copy()
            named.update(bytes([last]))
            return named.digest()

        def number(value: int) -> bytes:
            out = bytearray()
            while value > 127:
                out.append(value & 127 | 128)
                value >>= 7
            return bytes([*out, value])

        def head(kind: int, size: int) -> bytes:
            return bytes([kind << 4 | size & 15 | 128 * (size > 15)]) + (number(size >> 4) if size > 15 else b"")

        # a change: both sizes, copies of the 16 MB at most that one instruction copies, and the new byte
        copies = b"".join(b"\xff" + struct.pack("<I", at) + struct.pack("<I", min(0xffffff, self.size - 1 - at))[:3]
                          for at in range(0, self.size - 1, 0xffffff))
        packed, names = [], []
        for last in range(self.count * (self.length + 1)):
            if last % (self.length + 1) == 0:
                packed.append(head(3, self.size) + zlib.compress(base + bytes([last]), 1))
            else:
                change = number(self.size) * 2 + copies + bytes([1, last])
                packed.append(head(7, len(change)) + oid(last - 1) + zlib.compress(change))
            names.append(oid(last).hex())
        pack = b"PACK" + struct.pack(">II", 2, len(packed)) + b"".join(packed)

        def ran(*args: str, given: bytes) -> str:
            return run_bounded(["git", *args], cwd=pub, env=world.env, input=given, capture_output=True,
                               check=True).stdout.decode("ascii").strip()

        ran("index-pack", "--stdin", given=pack + hashlib.sha1(pack).digest())
        return ran("mktree", given="".join(f"100644 blob {name}\t{at:03}\n" for at, name in enumerate(names)).encode())


class Listed(NamedTuple):
    """A folder whose list, written as it is, gives the first of `files` the mode `mode`."""

    mode: str
    files: dict[str, str]

    def made(self, world, pub: Path) -> str:
        def ran(kind: str, given: bytes) -> str:
            done = run_bounded(["git", "hash-object", "--literally", "-w", "-t", kind, "--stdin"], cwd=pub, env=world.env,
                               input=given, capture_output=True, check=True)
            return done.stdout.decode("ascii").strip()

        blobs = {text: bytes.fromhex(ran("blob", spelled(text).encode("utf-8"))) for text in set(self.files.values())}
        return ran("tree", b"".join(
            f"{'100644' if number else self.mode} {spelled(name)}\0".encode("utf-8") + blobs[text]
            for number, (name, text) in enumerate(self.files.items())))


class Kind(NamedTuple):
    """What stands at a path that is no plain file: `EXECUTABLE` a file of `text`, `LINK` a symbolic link to it, or
    `MODULE` the commit it names, of another repository, or `FOLDER` the folder list it names."""

    mode: str
    text: str


EXECUTABLE, LINK, MODULE, FOLDER = "100755", "120000", "160000", "040000"


def commits(*held: dict[str, str | Kind | Tree | Deep | Chains | Listed | None]) -> Callable:
    """The step of one commit for each of `held`, a `Step.files`, made with no checkout of them, so that one may hold
    thousands of files, a folder made as `Tree` is, a `Kind`, or a path that no file system takes."""
    def act(world, pub: Path) -> None:
        stream = []
        for number, files in enumerate(held):
            stream.append(f"commit refs/heads/drawn\ncommitter Test <test@example.invalid> {1_800_000_000 + number} +0000\n"
                          "data 0\n" + ("from refs/heads/main^0\n" if number == 0 else ""))
            for rel, content in files.items():
                path = json.dumps(spelled(rel))
                if content is None:
                    stream.append(f"D {path}\n")
                elif hasattr(content, "made"):
                    stream.append(f"M 040000 {content.made(world, pub)} {path}\n")
                elif isinstance(content, Kind) and content.mode in (MODULE, FOLDER):
                    stream.append(f"M {content.mode} {content.text} {path}\n")
                else:
                    mode, text = content if isinstance(content, Kind) else ("100644", content)
                    text = spelled(text)
                    stream.append(f"M {mode} inline {path}\ndata {len(text.encode('utf-8'))}\n{text}\n")
        ran = run_bounded(["git", "fast-import", "--quiet"], cwd=pub, env=world.env, input="".join(stream).encode("utf-8"),
                          capture_output=True)
        assert ran.returncode == 0, ran.stderr.decode("utf-8", "replace")
        world.git(pub, "reset", "-q", "--hard", "drawn")
        world.git(pub, "branch", "-q", "-D", "drawn")
    return act


def replaces(old: str, new: str, table: str = "") -> Callable[[str], str]:
    """A change of a configuration: the first `old` after `table` made `new`."""
    def change(text: str) -> str:
        at = text.index(old, text.index(table))
        return text[:at] + new + text[at + len(old):]
    return change


def merges(ours: Sequence[Step], theirs: Sequence[Step | Callable], merged: Step) -> Callable:
    """The steps `theirs` landed on a branch that leaves here, `ours` on the Default branch, and the branch merged
    there, `merged` being what the merge commit holds."""
    def act(world, pub: Path) -> None:
        world.git(pub, "switch", "-q", "-c", "side")
        for step in theirs:
            land(world, pub, step, "pub: on a branch")
        world.git(pub, "switch", "-q", "main")
        for step in ours:
            land(world, pub, step, "pub: beside the branch")
        world.git(pub, "merge", "-q", "--no-ff", "--no-commit", "-s", "ours", "side")
        land(world, pub, merged, "pub: the branch merged")
        assert len(world.git(pub, "rev-parse", "HEAD^@").split()) == 2, "no merge was made"
    return act


def synced(world, pub: Path) -> None:
    """What landed on `pub`'s Default branch recorded in its Ledger by `tessr sync`, and what the sync wrote, if
    anything, landed."""
    world.git(pub, "push", "-q", "origin", "main")
    ok(world.tessr(pub, "sync"), "pub's sync")
    if world.git(pub, "status", "--porcelain"):
        world.commit_all(pub, "pub: what tessr sync wrote")


def lists(world, ref: str, *held: str) -> None:
    """One commit for each of `held` added to the Ledger at `ref` of `pub`'s remote, its list of Entries alone changed:
    what no command writes."""
    remote = world.root / "pub.git"

    def ran(*args: str, given: str = "") -> str:
        return run_bounded(["git", *args], cwd=remote, env=world.env, input=given.encode("utf-8"), capture_output=True,
                           check=True).stdout.decode("utf-8").strip()

    for text in held:
        oid = ran("hash-object", "-w", "--stdin", given=text)
        files = [line for line in ran("ls-tree", ref).splitlines() if not line.endswith("\tentries")]
        tree = ran("mktree", given="".join(f"{line}\n" for line in [*files, f"100644 blob {oid}\tentries"]))
        ran("update-ref", ref, ran("commit-tree", tree, "-p", ref, given=ran("log", "-1", "--format=%B", ref)))
