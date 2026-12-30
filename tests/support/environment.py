"""Two callers of one clone whose environments differ (ADR-3.2.2): a base environment that nothing of the machine
reaches, the changes the criterion's table names, and a command run as its caller alone runs it.

An environment here is whole, never an overlay: `World.tessr` lays variables over the world's, so it can add one and
never take one away. Every value that looks like a secret is made up."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from support.appending import APPEND
from support.finals import FinalAnswers
from support.hint import HINT_DEADLINE_SHIM, unhurried_hint
from support.lsp import Session
from support.mcp import Mcp
from support.serving import credential
from support.view import ok
from support.world import (INTERPRETER, SRC, WAIT_SECONDS, clone_of, index_root, path_first, run_bounded, write_lf,
                           write_sitecustomize)
from tessr import API_VERSION

REGISTRIES = """\
schema = 15

[project]
name = "environment"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[mcp]
clients = ["claude-code"]
"""
DOCUMENT = "docs/dec/DEC-2.md"
"""The untracked document the changes hide: the Entry file of a number granted, which cites one never allocated. So
`check` refuses it, `find` and the Prompt hint name it, and `brief` and `resolve` read it."""
ACCENTED = "docs/dec/DEC-2-é.md"
"""The document of the locale rows, whose name holds an accent. Its Entry was granted under another name, which `check`
says too: one finding more, the same in every environment."""
UNKNOWN = "DEC-999"
COMMANDS: dict[str, tuple[str, ...]] = {
    "check": ("check",),
    "check --tree staged": ("check", "--tree", "staged"),
    "find": ("find", "dec", "zebra"),
    "brief": ("brief", "DEC-2"),
    "resolve": ("resolve", "DEC-2"),
    "status": ("status",),
    "hint": ("system", "hint", "--hook", "claude-code"),
    "find of an accent": ("find", "dec", "été"),
    "mint --plan": ("mint", "dec", "L'été", "--plan"),
}
"""The commands asked in each environment, by the name a failure gives them, the language server's two apart."""
EDITOR = "hover and definition"
"""The hover and the definition of `DEC-2` in an editor's buffer, one language server for the two."""
READS = ("check", "check --tree staged", "find", "brief", "resolve", "status", "hint", EDITOR)
"""The commands every row asks: the criterion's, and `resolve`."""
ACCENTS = (*READS, "find of an accent", "mint --plan")
"""The commands asked under a locale and a temporary folder that must change no answer."""
BUFFER = "# DEC-1 — First\n\nBefore DEC-2.\n"
PROMPT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-2 say of the zebra?"}).encode()


@dataclass(frozen=True)
class Said:
    """What a command gave: its exit code and the bytes of its two streams, never decoded, since a caller's locale
    may be what differs."""

    code: int
    out: bytes
    err: bytes

    def __str__(self) -> str:
        return f"exit {self.code}\n{self.out.decode('utf-8', 'replace')}{self.err.decode('utf-8', 'replace')}"


def base(world) -> dict[str, str]:
    """The environment the changes are made to: the world's, whose git reads a user's file by `HOME` and a system's
    by `GIT_CONFIG_SYSTEM`, an empty one, so that each of the five ways to name a configuration is free to change."""
    environment = {**world.env, **unhurried_hint(world), "TESSR_ENGINE_IDLE_SECONDS": "3600",
                   "GIT_CONFIG_SYSTEM": os.devnull, "TMPDIR": str(made(world.root / "tmp"))}
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        del environment[name]
    return environment


def made(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def script(path: Path, text: str) -> Path:
    """An executable shell script at `path`."""
    made(path.parent)
    write_lf(path, "#!/bin/sh\n" + text)
    path.chmod(0o755)
    return path


def real_git(world) -> str:
    found = shutil.which("git", path=world.env["PATH"])
    assert found is not None, "no git on the world's PATH"
    return found


def run(world, clone: Path, environment: dict[str, str], *argv: str, stdin: bytes = b"") -> Said:
    """`tessr <argv>` with `environment` and nothing else, in `clone`, or in the folder its `PWD` names, as a shell
    sets it: the caller's working tree, where that is another than the clone's."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=environment.get("PWD", clone), env=environment,
                       capture_output=True, input=stdin)
    return Said(done.returncode, done.stdout, done.stderr)


def door_world(world, environment: dict[str, str]):
    """`world` as a door's session reads it, `environment` the whole environment of the door: a session lays its own
    over the world's, which would give back each variable that a row takes away."""
    return SimpleNamespace(env=environment, clones=world.clones, doors=world.doors)


def edited(world, clone: Path, environment: dict[str, str]) -> Said:
    """`EDITOR`, asked of a language server started in `environment`: the two results, one line of JSON each. The
    buffer is that of a file every row holds."""
    copy = Path(environment.get("PWD", clone))
    session = Session(door_world(world, environment), copy if (copy / "docs/dec").is_dir() else clone)
    session.open("docs/dec/DEC-1.md", BUFFER)
    where = session.at("docs/dec/DEC-1.md", 2, BUFFER.splitlines()[2].index("DEC-2") + 2)
    out = [json.dumps(session.request(f"textDocument/{method}", where), sort_keys=True)
           for method in ("hover", "definition")]
    session.close()
    return Said(0, ("\n".join(out) + "\n").encode(), b"")


def first_brief(world, clone: Path, environment: dict[str, str], address: str = "DEC-2") -> dict:
    """The first `brief` of an MCP door started in `environment`, the call's whole result."""
    door = Mcp(door_world(world, environment), clone)
    try:
        return door.tool("brief", {"address": address})
    finally:
        door.close()


def asked(world, clone: Path, environment: dict[str, str], command: str) -> Said:
    """One of `COMMANDS`, or `EDITOR`, run in `environment`."""
    if command == EDITOR:
        return edited(world, clone, environment)
    return run(world, clone, environment, *COMMANDS[command], stdin=PROMPT if command == "hint" else b"")


def stopped(world, clone: Path) -> None:
    """The clone's engine stopped and its Derived index deleted: what a command's own answer starts from. The stop
    runs in the world's environment, which no change reaches."""
    done = world.tessr(clone, "system", "engine", "stop")
    assert done.code == 0, f"tessr system engine stop: {done}"
    shutil.rmtree(index_root(clone), ignore_errors=True)


def started(world, clone: Path, environment: dict[str, str]) -> int:
    """A fresh engine started by a command of `environment`; its pid."""
    stopped(world, clone)
    first = run(world, clone, environment, "status")
    assert first.code == 0, f"tessr status, starting the engine: {first}"
    return engine_pid(clone)


def engine_pid(clone: Path) -> int:
    return json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]


def own(world, clone: Path, environment: dict[str, str], command: str) -> Said:
    """The own answer of `command` in `environment`: what it gives just after a stop, the Derived index deleted."""
    stopped(world, clone)
    return asked(world, clone, environment, command)


def environment_repo(world, document: str = DOCUMENT, name: str = "clone") -> Path:
    """A clone of a bare remote whose Registry `dec` holds `DEC-1`, committed, and `DEC-2`, granted, its Entry file
    `document` untracked and citing `UNKNOWN`. The remote is then taken as fetched: no command has a reason to ask it
    again, save for `UNKNOWN`, which no Ledger holds."""
    remote = world.seeded_remote(REGISTRIES)
    clone = world.clone(remote, name)
    for title in ("First", "Second"):
        ok(world.tessr(clone, "mint", "dec", title), f"mint {title}")
    minted = sorted((clone / "docs/dec").iterdir())
    assert len(minted) == 2, minted
    minted[1].unlink()
    write_lf(minted[0], "# DEC-1 — First\n\nThe first decision.\n")
    world.commit_all(clone, "the first decision")
    world.git(clone, "push", "-q", "origin", "main")
    write_lf(clone / document, f"# DEC-2 — Second\n\nThe zebra follows {UNKNOWN}, un été.\n")
    return clone


def disagreements(world, clone: Path, first: dict[str, str], second: dict[str, str], owned: dict[str, tuple[Said, Said]],
                  names: tuple[str, str]) -> list[str]:
    """Each answer that is not its command's own, in one engine started by a command of `second`: every command
    of `owned` is asked in `first`, in `second`, and in `first` again, no file changed between. The engine must be one
    throughout. `owned` holds, by command, its own answers in `first` and in `second`; `names` names the two."""
    pid = started(world, clone, second)
    out = []
    for command, answers in owned.items():
        for at in (0, 1, 0):
            said = asked(world, clone, (first, second)[at], command)
            if said != answers[at]:
                out.append(f"--- {command}, asked {names[at]} of an engine started {names[1]}:\n{said}"
                           f"... where its own answer is:\n{answers[at]}")
    assert engine_pid(clone) == pid, "one engine answers every environment (its pid changed)"
    return out


def parts(command: str, first: Said, second: Said) -> list[tuple]:
    """The pairs that must differ where `command` has two own answers: the hover and the definition each, else the
    whole."""
    return list(zip(first.out.splitlines(), second.out.splitlines())) if command == EDITOR else [(first, second)]


def owned_by(world, clone: Path, first: dict[str, str], second: dict[str, str], commands: tuple[str, ...],
             differ: tuple[str, ...]) -> dict[str, tuple[Said, Said]]:
    """The own answers of each command in the two environments, and the premise: each command of `differ` has two."""
    owned = {command: (own(world, clone, first, command), own(world, clone, second, command)) for command in commands}
    same = [command for command in differ if any(first == second for first, second in parts(command, *owned[command]))]
    assert not same, (f"the row no longer shows its change: {same} have one own answer in both environments:\n"
                      + "\n".join(str(owned[command][0]) for command in same))
    return owned


def judged_row(world, clone: Path, without: dict[str, str], change: dict[str, str], differ: tuple[str, ...],
               commands: tuple[str, ...] = READS) -> None:
    """One row of the table: each command's own answers without the change and with it, the commands of `differ` each
    having two; then both directions, each in one engine."""
    owned = owned_by(world, clone, without, change, commands, differ)
    wrong = disagreements(world, clone, without, change, owned, ("without the change", "with it"))
    reverse = {command: (answers[1], answers[0]) for command, answers in owned.items()}
    wrong += disagreements(world, clone, change, without, reverse, ("with the change", "without it"))
    told(wrong)


def judged_same(world, clone: Path, without: dict[str, str], change: dict[str, str]) -> None:
    """A change that alters no answer: under it each command of `ACCENTS`, and the first `brief` of an MCP door, gives
    the own answer that it has without it, alone and in an engine that the other environment started, both ways."""
    owned = {command: own(world, clone, without, command) for command in ACCENTS}
    checked = owned["check"]
    assert checked.code == 1 and b"E-CITE-UNKNOWN" in checked.err, f"the premise: the document is refused: {checked}"
    for command in ("find of an accent", "mint --plan"):
        assert owned[command].code == 0 and "été".encode() in owned[command].out, f"the premise: {owned[command]}"
    said = own(world, clone, change, "check")
    assert said == checked, f"alone with the change, the gate: {said}... where its answer without it is:\n{checked}"
    stopped(world, clone)
    door = first_brief(world, clone, without)
    wrong = [f"--- {command}, alone with the change:\n{said}... where its answer without it is:\n{owned[command]}"
             for command in ACCENTS[1:] if (said := own(world, clone, change, command)) != owned[command]]
    told(wrong)
    stopped(world, clone)
    alike = {command: (answer, answer) for command, answer in owned.items()}
    for first, second, names in ((without, change, ("without the change", "with it")),
                                 (change, without, ("with the change", "without it"))):
        wrong += disagreements(world, clone, first, second, alike, names)
        said = first_brief(world, clone, first)
        if said != door:
            wrong.append(f"--- a door's first brief, asked {names[0]} of an engine started {names[1]}:\n{said}\n"
                         f"... where its own answer is:\n{door}")
    told(wrong)


def told(wrong: list[str]) -> None:
    assert not wrong, f"{len(wrong)} answers are not their own command's:\n" + "\n".join(wrong)


def ignoring(world, name: str = "ignored") -> Path:
    """A git ignore file that hides the untracked document."""
    path = world.root / name
    write_lf(path, "DEC-2*.md\n")
    return path


def ignoring_config(world, directory: Path, name: str) -> Path:
    """A git configuration file at `directory/name` that hides the document, and names the user the world's does."""
    path = made(directory) / name
    user = (world.root / "home/.gitconfig").read_text("utf-8")
    write_lf(path, f"{user}[core]\n\texcludesFile = {ignoring(world).as_posix()}\n")
    return path


def left_running(world, clone: Path, environment: dict[str, str], *argv: str) -> subprocess.Popen:
    """`tessr <argv>` in `clone`, started and left running, one of the world's processes, which ends it at teardown."""
    proc = subprocess.Popen([INTERPRETER, "-m", "tessr", *argv], cwd=clone, env=environment, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    world.doors.append(proc)
    return proc


def sent(clone: Path, method: str, path: str, body: dict) -> tuple[int, str]:
    """One request that proves the key, its body as given; the status and the text of its answer."""
    endpoint = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))
    data = json.dumps(body).encode()
    conn = FinalAnswers("127.0.0.1", endpoint["port"], timeout=WAIT_SECONDS)
    try:
        conn.request(method, path, data, {**credential(endpoint["key"], clone_of(clone), method, path),
                                          "X-Tessera-API": str(API_VERSION),
                                          "X-Tessera-Build": endpoint["build"], "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, response.read().decode("utf-8", "replace")
    finally:
        conn.close()


def ended(proc: subprocess.Popen, seconds: float = WAIT_SECONDS) -> Said | None:
    """What a process `left_running` gave, None where it has not ended within `seconds`."""
    try:
        out, err = proc.communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        return None
    return Said(proc.returncode, out, err)


CALLER = "ENVIRONMENT_CALLER"
"""The variable that alone tells two environments of a memory's test apart. A program that git starts for a command
reads in it which command that was."""
MOVED_CLOCK = """import os as _os, sys as _sys, time as _time
if "tessr.engine.engine" in _sys.orig_argv:
    _monotonic = _time.monotonic

    def _moved():
        try:
            with open({path!r}, "rb", buffering=0) as _file:
                return _monotonic() + float(_file.read() or 0)
        except FileNotFoundError:
            return _monotonic()

    _time.monotonic = _moved
"""
"""The head of a `sitecustomize`: an engine's monotonic clock, ahead of the machine's by the seconds a file holds, before
any module of the engine takes a reference to it. No other process's clock moves."""
LONG_WAITS = """
import tessr.citations.scopes as _scopes
import tessr.engine.service as _service
_scopes.ANSWER_SECONDS = _scopes.LAZY_SECONDS = 3600.0
_service.LAZY_FETCH_PAUSE_SECONDS = 3600.0
_service.SESSION_FETCH_SECONDS = 600.0
"""
"""A pause, a session's fetch and a Scope's that no loaded machine outlasts: what is tested is whose they are, never how long."""
QUEUED = APPEND + """
import sys as _sys
from tessr.engine.service import Service as _Service
_made = _Service.__init__


def _with_a_told_queue(self, *args, **named):
    _made(self, *args, **named)
    _queue = getattr(_sys.modules["__main__"], "SerialQueue", None)
    if _queue is None or hasattr(_queue, "told"):
        return
    _put = _queue.put

    def put(self, item):
        taken = _put(self, item)
        if type(item[0]).__name__ == "MintRequest":
            _append({path!r}, "queued\\n")
        return taken

    _queue.put, _queue.told = put, True


_Service.__init__ = _with_a_told_queue
"""
"""An engine that writes a line once a mint is on its serial queue, so a test knows it waits there without a sleep. The
engine runs as `__main__`, so its queue is wrapped when it makes its service, which is after its classes exist."""


TOLD = """
import os as _os
import tessr.doors.client as _client
_interim_line = _client._interim


def _told(status_line):
    interim = _interim_line(status_line)
    if interim and b" 102" in status_line:
        _append({path!r}, _os.environ.get({caller!r}, "nobody") + "\\n")
    return interim


_client._interim = _told
"""
"""A client that writes its caller's name at each `102 Processing` it reads: such an answer shows in no output."""


def progress(world) -> list[str]:
    """The caller of each interim answer that the clients of `patient` have read, in order."""
    path = world.root / "progress"
    return path.read_text("utf-8").splitlines() if path.exists() else []


def queued_log(world) -> Path:
    return world.root / "queued"


def queued(world, times: int) -> None:
    """Until `times` mints have been put on the serial queue of the engine that `patient` started."""
    log = queued_log(world)
    until = time.monotonic() + WAIT_SECONDS
    while (seen := log.read_bytes().count(b"\n") if log.exists() else 0) < times:
        assert time.monotonic() < until, f"{seen} mints queued within {WAIT_SECONDS:g} s, not {times}"
        time.sleep(0.01)


def patient(world, moved: Path | None = None, shim: str = "") -> dict[str, str]:
    """`base`, its engines and its hook given `LONG_WAITS`, the clock that `moved` moves where given, and `shim`, more of
    their `sitecustomize`."""
    folder = world.root / "patient"
    write_sitecustomize(folder, HINT_DEADLINE_SHIM.format(seconds=float(WAIT_SECONDS)) + LONG_WAITS
                        + QUEUED.format(path=str(queued_log(world)))
                        + TOLD.format(path=str(world.root / "progress"), caller=CALLER) + shim)
    if moved is not None:
        (path,) = folder.glob("*.py")  # `write_sitecustomize`'s one file
        write_lf(path, MOVED_CLOCK.format(path=str(moved)) + path.read_text("utf-8"))
    return {**base(world), "PYTHONPATH": path_first(folder, str(SRC))}


class Gate:
    """The way to every remote of a test, an `ssh` that runs git's command here. It writes one line when a caller's git
    starts it and one when it ends, `begin <caller>` and `end <caller>`, the caller read in the environment that git
    gave it; it waits while the test holds that caller, or one of its calls, and refuses the one the test refuses. A push
    writes its caller to a list of its own, and waits while the test holds every push, or for as long as the test says each
    one takes. A call can be answered by another repository: a copy made before a landing gives the answer of a remote that
    was read before it."""

    def __init__(self, world):
        self.root = made(world.root / "gate")
        self.log = self.root / "calls"
        here = self.root.as_posix()
        self.program = script(self.root / "ssh", f"""who="${{{CALLER}:-nobody}}"
echo "begin $who" >> "{here}/calls"
call="$who-$(grep -c "^begin $who$" "{here}/calls")"
while [ -f "{here}/held-$who" ] || [ -f "{here}/held-$call" ]; do sleep 0.02; done
for last; do :; done
if [ -f "{here}/served-$call" ]; then last="git-upload-pack '$(cat "{here}/served-$call")'"; fi
case "$last" in *receive-pack*)
    echo "$who" >> "{here}/pushes"
    while [ -f "{here}/held-push" ]; do sleep 0.02; done
    if [ -f "{here}/push-seconds" ]; then sleep "$(cat "{here}/push-seconds")"; fi;;
esac
if [ -f "{here}/refused-$who" ]; then echo "no key" >&2; code=255; else sh -c "$last"; code=$?; fi
echo "end $who" >> "{here}/calls"
exit $code
""")

    def caller(self, environment: dict[str, str], name: str) -> dict[str, str]:
        """`environment` as the caller `name` has it: the gate its way to a remote, and its name in `CALLER`."""
        return {**environment, "GIT_SSH_COMMAND": self.program.as_posix(), "GIT_SSH_VARIANT": "simple", CALLER: name}

    def behind(self, world, clone: Path) -> Path:
        """`clone`, its remote reached through the gate alone."""
        remote = Path(world.git(clone, "remote", "get-url", "origin"))
        world.git(clone, "remote", "set-url", "origin", self.url(remote))
        return clone

    @staticmethod
    def url(remote: Path) -> str:
        return f"ssh://remote.invalid{remote.as_posix()}"

    def hold(self, name: str) -> None:
        """Every call of the caller `name`; or one, where `name` is `<caller>-<n>`, its `n`th from 1."""
        (self.root / f"held-{name}").touch()

    def let_go(self, name: str) -> None:
        (self.root / f"held-{name}").unlink(missing_ok=True)

    def serves(self, call: str, repository: Path) -> None:
        """The fetch `<caller>-<n>` is answered by `repository`."""
        write_lf(self.root / f"served-{call}", repository.as_posix())

    def refuse(self, name: str) -> None:
        (self.root / f"refused-{name}").touch()

    def hold_pushes(self) -> None:
        self.hold("push")

    def let_pushes_go(self) -> None:
        self.let_go("push")

    def each_push_takes(self, seconds: float) -> None:
        write_lf(self.root / "push-seconds", f"{seconds:g}")

    def pushes(self) -> list[str]:
        """The caller of each push so far, in order."""
        path = self.root / "pushes"
        return path.read_text("utf-8").splitlines() if path.exists() else []

    def calls(self) -> list[str]:
        """Every line so far, in order."""
        return self.log.read_text("utf-8").splitlines() if self.log.exists() else []

    def fetches(self, name: str) -> int:
        """How many times a git of the caller `name` reached for a remote."""
        return self.calls().count(f"begin {name}")

    def reaches(self, line: str, times: int = 1) -> None:
        """Until the log holds `line` that many times."""
        until = time.monotonic() + WAIT_SECONDS
        while self.calls().count(line) < times:
            assert time.monotonic() < until, f"no {line!r} within {WAIT_SECONDS:g} s: {self.calls()}"
            time.sleep(0.01)
