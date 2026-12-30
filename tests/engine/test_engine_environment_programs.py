"""The engine's own environment reaches no program, no file and no other caller (ADR-3.2.2): which names a git is given,
what a git started for nobody is answered, what the engine's code reads of its own process, and where a value may show.

A `git` first on `PATH` writes the names it is given, never a value. An engine's git is told from a command's own by its
parent's pid."""

from __future__ import annotations

import ast
import json
import os
import re
import secrets
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

from support.environment import (READS, asked, base, ended, engine_pid, environment_repo, left_running, real_git, run,
                                 script, sent, started, stopped)
from support.scopes import scopes_fixture
from support.scripted import close_listener
from support.world import (SRC, WAIT_SECONDS, path_first, run_bounded, write_endpoint,
                           write_sitecustomize)
from tessr.foundation.lock import exclusive, open_lock
from tessr.foundation.wire import ENDPOINTS

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the programs are POSIX shell scripts")

# -- the names a git is given ------------------------------------------------------------------------------------------

SHELL_S_OWN = {"PWD", "OLDPWD", "SHLVL", "_", "AWKPATH", "AWKLIBPATH"}
"""What the program that lists the names adds itself: its shell, then GNU awk."""
ENGINE_SETS = {"LC_ALL", "GIT_OPTIONAL_LOCKS", "GIT_TERMINAL_PROMPT", "GIT_ASKPASS", "SSH_ASKPASS", "GCM_INTERACTIVE",
               "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
               "GIT_CEILING_DIRECTORIES", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_ATTR_NOSYSTEM",
               "GIT_NO_REPLACE_OBJECTS", "GIT_TRACE_PACKET", "GIT_TRACE_PACKFILE", "GIT_AUTHOR_DATE",
               "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL",
               "GIT_COMMITTER_DATE", "GIT_FLUSH", "GIT_CONFIG_PARAMETERS", "GIT_LITERAL_PATHSPECS"}
"""The names that the engine may give git of itself (ADR-6.2, ADR-29.2.3, ADR-29.2.5, ADR-33.2.3): one more is a name leaked, or a
line to add here."""


def held_by_git(world, clone: Path) -> dict[str, str]:
    """Each name `GIT_…` that the real git's binary holds, with a value under which that git still reads the clone. One
    that no value suits is left out, and only the few that name a folder or a program may be."""
    program = Path(real_git(world)).resolve()
    names = sorted({name.decode() for name in re.findall(rb"\bGIT_[A-Z][A-Z_]+\b", program.read_bytes())})
    assert len(names) > 60, f"the premise: git's own names, read in {program}: {names}"

    def read(environment: dict[str, str]) -> list[tuple[int, bytes, bytes]]:
        done = [run_bounded([str(program), *argv], cwd=clone, env=environment, capture_output=True) for argv in
                (("rev-parse", "--show-toplevel", "--absolute-git-dir"), ("status", "--porcelain"))]
        return [(one.returncode, one.stdout, one.stderr) for one in done]

    out, plain = {}, read(world.env)
    for name in names:
        for value in ("0", "", str(clone / ".git"), str(clone), "/"):
            if read({**world.env, name: value}) == plain:
                out[name] = value
                break
    assert len(names) - len(out) < 6, f"names no value suits: {sorted(set(names) - set(out))}"
    return out


def naming_git(world, name: str) -> tuple[Path, Path]:
    """A folder whose `git` writes a line for each call: its parent's pid, its arguments, then the names it was given;
    and the file of these lines."""
    calls = world.root / f"names-{name}"
    program = script(world.root / f"naming-{name}/git", "names=$(awk 'BEGIN { for (name in ENVIRON) printf \"%s \", name "
                     f"}}')\nprintf '%s\\t%s\\t%s\\n' \"$PPID\" \"$*\" \"$names\" >> \"{calls}\"\n"
                     f'exec "{real_git(world)}" "$@"\n')
    return program.parent, calls


def test_no_name_of_the_engine_s_own_environment_reaches_a_git(world):
    # refs: AC-663
    """The engine is started by a command that has 200 random names, and each name that git holds. Another caller, with
    names of its own, then asks: its gits are given its names and those that the engine sets, and no other."""
    clone, here = environment_repo(world), base(world)
    folder, calls = naming_git(world, "all")
    here = {**here, "PATH": path_first(folder, here["PATH"])}
    foreign = {f"N{secrets.token_hex(6).upper()}": "x" for _ in range(200)}
    held = held_by_git(world, clone)
    pid = started(world, clone, {**here, **held, **foreign})
    begun = len(calls.read_text("utf-8").splitlines())
    named = {f"C{secrets.token_hex(6).upper()}": "x" for _ in range(20)}
    caller = {**here, **named}
    for command in READS:
        asked(world, clone, caller, command)
    run(world, clone, caller, "mint", "dec", "Third")
    assert engine_pid(clone) == pid
    after = [line.split("\t") for line in calls.read_text("utf-8").splitlines()[begun:]]
    engines = [(argv, set(names.split())) for parent, argv, names in after if parent == str(pid)]
    assert len(engines) > 10, f"the premise: the engine's gits write their names: {after[:5]}"
    asked_by = run_bounded([sys.executable, "-c", "import os; print(*os.environ)"], env=caller, capture_output=True)
    allowed = set(asked_by.stdout.decode("utf-8").split()) | ENGINE_SETS | SHELL_S_OWN  # macOS adds a name to each Python's
    leaked = {argv: sorted(names - allowed) for argv, names in engines if names - allowed}
    assert not leaked, (f"{len(leaked)} of {len(engines)} calls were given names that are not the command's, the first: "
                        f"{[(argv, names[:4]) for argv, names in list(leaked.items())[:3]]}")
    lacking = [argv for argv, names in engines if not set(named) <= names and "cat-file" not in argv]
    assert not lacking, f"calls that lack the command's own names: {lacking[:5]}"


UNNAMED = """
import os, sys, threading, time
if "tessr.engine.engine" in sys.orig_argv:
    def _ask():
        while not os.path.exists({ask!r}):
            time.sleep(0.02)
        from pathlib import Path
        from tessr.foundation.gitio import Git
        try:
            said = "ran: %r" % (Git(Path({clone!r})).run("rev-parse", {marker!r}),)
        except BaseException as error:
            said = "refused: %r" % (error,)
        with open({told!r} + ".new", "w") as file:
            file.write(said)
        os.replace({told!r} + ".new", {told!r})
    threading.Thread(target=_ask, daemon=True).start()
"""
"""An engine in which a thread that serves no request runs a git, once a file exists."""


def test_a_git_started_for_no_environment_is_refused_before_any_process_starts(world):
    # refs: AC-663
    clone, here = environment_repo(world), base(world)
    folder, calls = naming_git(world, "unnamed")
    ask, told, marker = world.root / "ask", world.root / "told", "--no-environment-named"
    write_sitecustomize(world.root / "unnamed", UNNAMED.format(ask=str(ask), told=str(told), clone=str(clone),
                                                               marker=marker))
    pid = started(world, clone, {**here, "PATH": path_first(folder, here["PATH"]),
                                 "PYTHONPATH": path_first(world.root / "unnamed", str(SRC))})
    ask.touch()
    until = time.monotonic() + WAIT_SECONDS
    while not told.exists():
        assert time.monotonic() < until, "the engine's thread has answered nothing"
        time.sleep(0.02)
    said = told.read_text("utf-8")
    assert marker not in calls.read_text("utf-8"), f"the git was started, in the engine's own environment: {said}"
    assert said.startswith("refused: "), said
    assert engine_pid(clone) == pid and asked(world, clone, here, "check").code == 1, "the engine goes on"


# -- the engine's code reads its own process nowhere else --------------------------------------------------------------

READS_ITS_PROCESS = {
    ("engine/engine.py", "os.environ"): "the settings that change a time or a size (UG-19.1)",
    ("engine/kbservice.py", "os.environ"): "the cache folder that a knowledge folder's engine was started for: another "
                                           "one is another engine (ADR-30.2.7)",
    ("foundation/deal/_state.py", "os.environ"): "the copy of deal: its colour and its state, which our `__init__` sets",
    ("foundation/gitio.py", "os.environ"): "a client's git, and the first one of an engine, which finds its clone",
    ("kb/kbfolder.py", "os.path.expanduser"): "the cache folder, where no variable names one, which names the engine "
                                              "(ADR-30.2.7)",
}
"""Each read of the process's own variables, home folder or temporary folder outside `doors/`, whose programs are the
caller's own process, by file and name, with its reason. One that moves is moved here."""


def own_reads(source: str) -> list[tuple[int, str]]:
    """Each such read in `source`: its line and its name. A function of `tempfile` counts where it is given no `dir`,
    and `gettempdir` always."""
    found = []
    tree = ast.parse(source)
    called = {id(node.func): node for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("os", "tempfile", "os.path"):
            found += [(node.lineno, f"{node.module}.{alias.name}") for alias in node.names
                      if alias.name in ("environ", "environb", "getenv", "getenvb", "expanduser", "expandvars")
                      or node.module == "tempfile"]
        if not isinstance(node, ast.Attribute):
            continue
        name = ast.unparse(node)
        if name in ("os.environ", "os.environb", "os.getenv", "os.getenvb", "os.path.expanduser", "os.path.expandvars",
                    "Path.home"):
            found.append((node.lineno, name))
        elif node.attr == "expanduser":
            found.append((node.lineno, "Path.expanduser"))
        elif name.startswith("tempfile."):
            call = called.get(id(node))
            if name in ("tempfile.gettempdir", "tempfile.gettempdirb", "tempfile.tempdir") or call is not None and not any(
                    word.arg == "dir" for word in call.keywords):
                found.append((node.lineno, name))
    return found


def test_the_engine_s_code_reads_nothing_of_its_own_process_but_what_is_listed():
    # refs: AC-663
    sample = ("import os, tempfile\nfrom os import environ\nos.getenv('A')\ntempfile.mkdtemp()\n"
              "tempfile.mkdtemp(dir=x)\nPath(v).expanduser()\n")
    assert [line for line, _ in sorted(own_reads(sample))] == [2, 3, 4, 6], "the scan sees each form"
    package = SRC / "tessr"
    found = {}
    for path in sorted(package.rglob("*.py")):
        rel = path.relative_to(package).as_posix()
        if not rel.startswith("doors/"):
            for line, name in own_reads(path.read_text("utf-8")):
                found.setdefault((rel, name), []).append(line)
    new = [f"{rel}:{lines}: {name}" for (rel, name), lines in found.items() if (rel, name) not in READS_ITS_PROCESS]
    assert not new, "the engine reads its own process where a command's environment is meant:\n" + "\n".join(new)
    gone = sorted(set(READS_ITS_PROCESS) - set(found))
    assert not gone, f"listed, and read no more: {gone}"


# -- a request says where it comes from --------------------------------------------------------------------------------

NO_GIT = {("POST", "/v1/shutdown"), ("GET", "/v1/engine"), ("GET", "/v1/door"), ("POST", "/v1/door")}
"""The rows that run no git (UGD-21.4.3), and need neither field."""


@pytest.mark.parametrize("lacking", ["environment", "worktree"])
def test_a_request_that_lacks_where_it_comes_from_is_refused(world, lacking):
    # refs: AC-663
    """Each row of the endpoint table, those that run no git aside. No git starts for any."""
    clone, here = environment_repo(world), base(world)
    folder, calls = naming_git(world, "lacking")
    here = {**here, "PATH": path_first(folder, here["PATH"])}
    pid = started(world, clone, here)
    whole = {"environment": here, "worktree": str(clone)}
    before = calls.read_text("utf-8")
    body = {name: value for name, value in whole.items() if name != lacking}
    wrong = []
    for row in ENDPOINTS:
        if (row.method, row.path) not in NO_GIT:
            status, text = sent(clone, row.method, row.path, body)
            if "E-CLI-USAGE" not in text or lacking not in text:
                wrong.append(f"{row.method} {row.path}: {status} {text[:120]}")
    assert not wrong, f"{len(wrong)} rows served or refused otherwise, the first:\n" + "\n".join(wrong[:5])
    assert calls.read_text("utf-8") == before, "a git started for a request that names no environment"
    for method, path in NO_GIT - {("POST", "/v1/shutdown"), ("POST", "/v1/door")}:
        status, text = sent(clone, method, path, {})
        assert status == 200, f"{method} {path} runs no git and needs neither field: {status} {text}"
    assert engine_pid(clone) == pid


def test_a_request_whose_git_dir_is_another_clone_s_is_refused(world):
    # refs: AC-663
    clone, here = environment_repo(world), base(world)
    other = world.clone(world.root / "remote.git", "other")
    folder, calls = naming_git(world, "other")
    here = {**here, "PATH": path_first(folder, here["PATH"])}
    started(world, clone, here)
    before = calls.read_text("utf-8")
    status, text = sent(clone, "GET", "/v1/status", {
        "environment": {**here, "GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}, "worktree": str(other)})
    assert "E-CLI-USAGE" in text, f"{status} {text}"
    assert calls.read_text("utf-8") == before, "a git started for it"


# -- nothing is shown --------------------------------------------------------------------------------------------------

def valued(prefix: str) -> dict[str, str]:
    """Variables a command may have, each with a random value of its own."""
    return {name: f"{prefix}{secrets.token_hex(12)}" for name in (
        "API_TOKEN", "AWS_SECRET_ACCESS_KEY", "GIT_AUTHOR_NAME", "NPM_TOKEN", "SOME_PASSWORD", "UNKNOWN_NAME")}


def shown_in(values: dict[str, str], text: str) -> list[str]:
    return [name for name, value in values.items() if value in text]


SPEAKING = """case "$*" in *{failing}*) echo "told $API_TOKEN" >&2; {fails};; esac
echo "told $API_TOKEN" >&2
exec "{git}" "$@"
"""


@pytest.mark.parametrize("failing", ["nothing", "for-each-ref", "cat-file", "a Scope's fetch"])
def test_no_value_is_in_a_file_a_command_line_or_another_s_answer(world, failing):
    # refs: AC-663
    """The first caller's `git` writes one of its values to its standard error in each call, and in turn fails a command,
    the exit of `git cat-file` and a Scope's fetch. Its own answer may quote that text. Then another caller asks."""
    scopes = scopes_fixture(world) if failing == "a Scope's fetch" else None
    clone, here = scopes.priv if scopes else environment_repo(world), base(world)
    git = real_git(world)
    if scopes:
        stopped(world, clone)
        shutil.rmtree(clone / ".git/tessera/scopes", ignore_errors=True)
    word, fails = {"nothing": ("no-such-word", "exit 1"), "for-each-ref": ("for-each-ref", "exit 9"),
                   "cat-file": ("cat-file", f'"{git}" "$@"; exit 9'),
                   "a Scope's fetch": (str(world.root / "pub.git"), "exit 9")}[failing]
    speaking = script(world.root / "speaking/git", SPEAKING.format(failing=word, fails=fails, git=git))
    values, others = valued("first"), valued("other")
    first = {**here, **values, "PATH": path_first(speaking.parent, here["PATH"])}
    second = {**here, **others}
    run(world, clone, first, "status")
    engine = clone / ".git/tessera/engine.json"
    pid = json.loads(engine.read_text("utf-8"))["pid"] if engine.exists() else None
    for command in ("check", "find", "status", "hint"):
        asked(world, clone, first, command)
    for command in ("check", "find", "status", "hint", "brief"):
        said = asked(world, clone, second, command)
        shown = shown_in(values, (said.out + said.err).decode("utf-8", "replace"))
        assert not shown, f"the other caller's {command} shows {shown}: {said}"
    if pid is not None:
        line = run_bounded(["ps", "-ww", "-o", "command=", "-p", str(pid)], capture_output=True, encoding="utf-8")
        assert not shown_in({**values, **others}, line.stdout), "the engine's command line shows a value"
    written = {path.relative_to(clone).as_posix(): shown for path in (clone / ".git/tessera").rglob("*") if path.is_file()
               and (shown := shown_in({**values, **others}, path.read_bytes().decode("utf-8", "replace")))}
    assert not written, f"values written under .git/tessera/: {written}"


def test_the_log_holds_neither_the_folder_of_the_git_it_starts_nor_a_remote_s_name(world):
    # refs: AC-663
    """The caller that starts the engine gives both by its variables. The log says that a remote was skipped, so the test
    is not passed by a log that says nothing."""
    clone, here = environment_repo(world), base(world)
    git = script(world.root / "folder-of-one-caller/git", f'exec "{real_git(world)}" "$@"')
    env = {**here, "PATH": path_first(git.parent, here["PATH"]), "GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": "remote.-named-by-a-caller.url", "GIT_CONFIG_VALUE_0": str(world.root)}
    for command in ("status", "check", "find"):
        asked(world, clone, env, command)
    log = (clone / ".git/tessera/engine.log").read_text("utf-8")
    assert log.count("skipped a remote") == 1, "the premise: one line says that a remote was skipped"
    for value in ("folder-of-one-caller", "named-by-a-caller"):
        assert value not in log, [line for line in log.splitlines() if value in line]


def test_a_peer_that_does_not_prove_the_key_receives_no_value(world):
    # refs: AC-663
    """A listener that `engine.json` names, while a process holds the engine's lock, answers the go-ahead without a
    proof: whatever the command then sends is kept, and holds no value."""
    clone, here = environment_repo(world), base(world)
    started(world, clone, here)
    endpoint = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))
    stopped(world, clone)
    received = bytearray()
    server = socket.create_server(("127.0.0.1", 0))
    server.settimeout(WAIT_SECONDS)

    def serve() -> None:
        while True:
            try:
                peer, _ = server.accept()
            except OSError:
                return
            with peer:
                peer.settimeout(1.0)
                try:
                    received.extend(peer.recv(65536))
                    peer.sendall(b"HTTP/1.1 100 Continue\r\n\r\n")
                    while data := peer.recv(65536):
                        received.extend(data)
                except OSError:
                    pass

    thread = threading.Thread(target=serve)
    thread.start()
    values = valued("told")
    lock = open_lock(clone / ".git/tessera/engine.lock")
    try:
        with exclusive(lock):
            write_endpoint(clone / ".git/tessera/engine.json", json.dumps({**endpoint, "port": server.getsockname()[1],
                                                                           "pid": os.getpid()}))
            said = ended(left_running(world, clone, {**here, **values}, "find", "dec", "first"))
        assert said is not None and said.code != 0, said
    finally:
        (clone / ".git/tessera/engine.json").unlink(missing_ok=True)
        os.close(lock)
        close_listener(server, thread)
    assert received, "the premise: the command reached the listener"
    assert shown_in(values, received.decode("utf-8", "replace")) == [], "values sent to a peer that proved nothing"
