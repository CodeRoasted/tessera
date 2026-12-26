"""AC-183: a directory where `$GIT_DIR/tessera/engine.json` goes is refused at once by every door, and `next` names the
way out (ADR-3.2).

Two states are read: `stopped`, no engine running, and `running`, an engine holding its lock whose file was replaced.
- A command, `tessr system engine status` (AC-269), a commit hook and a server refuse `REFUSAL` in both;
- `tessr system engine stop` refuses while the engine runs, and says that none runs while the lock is free (AC-270);
- the prompt hint's hook exits 0 and prints the line of an engine that cannot be reached (AC-203, AC-559), nothing at a
  session's start; a completion that needs the engine exits 0 and prints `unanswered` (AC-363).
No door starts an engine, adds a line to the engine log, or comes near the 15 s start deadline, which stays the
product's here: a door that waited it out would fail `Clone.settled`.

An engine that ends while the directory stands leaves it, releases its lock and logs no traceback: the directory is not
its file, and an engine removes its own alone (ADR-3.2, ADR-3.3).

On Windows, reading a directory as a file raises `PermissionError`, elsewhere `IsADirectoryError`: no test names
either."""

from __future__ import annotations

import json
import os
import re
import signal
import time

import pytest

from support.brief import brief_repo
from support.lsp import Session, citations_of
from support.mcp import Mcp, declare_mcp
from support.world import (INTERPRETER, INTERPRETER_ENV, SRC, SYMLINKS, WAIT_SECONDS, Result, alive, path_first,
                           run_bounded, starts_in_flight, write_lf, write_sitecustomize)
from tessr.doors.client import Client
from tessr.foundation.errors import TesseraError
from tessr.foundation.lock import held

STOPPED, RUNNING = "stopped", "running"
CODE = "E-ENGINE-UNREACHABLE"
REFUSAL = {
    "message": "a directory stands where tessr's engine, its background process, writes its state file",
    "expected": "the file tessr's engine writes, or nothing at this path",
    "found": "a directory",
}
NEXT = {
    STOPPED: "remove the directory {path}, then run this command again",
    RUNNING: "remove the directory {path}, then end this clone's engine, which is still running: {step}",
}
HOLDER_STEP = (  # AC-242's step that finds the lock's holder, by the client's OS
    "Resource Monitor (resmon), CPU, Associated Handles, searching engine.lock, lists the processes that hold an engine "
    "lock; end the one whose handle name is {lock}" if os.name == "nt" else
    "end the process that holds this clone's engine lock, which this command names: lsof {lock}")
UNREACHABLE = {
    "systemMessage": "tessr: no hint, engine unreachable",
    "hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit",
        "additionalContext": "tessr system hint: no hint for this prompt: tessr's engine for this clone cannot be "
                             "reached. Ask the MCP door's hint tool for it, which has no deadline."}}
"""The absent answer of AC-559 for an engine that cannot be reached."""

AT_ONCE_SECONDS = 15.0
"""AC-183's bound on the refusal: the start deadline, which no door may wait out."""
HOOK_DEADLINE = """import tessr.doors.hint
tessr.doors.hint.DEADLINE_SECONDS = {seconds!r}
"""
"""The hook's deadline, past `AT_ONCE_SECONDS`: a loaded machine never makes its first line late (`slow start`), and a
hook that waits its deadline out instead of answering at once is seen. At 0, every hook is past it at its first line."""

PROMPT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "see LEX-3"}).encode("utf-8")
SESSION = json.dumps({"hook_event_name": "SessionStart"}).encode("utf-8")
HOOK = ("system", "hint", "--hook", "claude-code")
RENDERED = re.compile(r"^tessr: error\[(?P<code>[A-Z-]+)\]: (?P<location>\S*engine\.json): (?P<message>.+); expected "
                      r"(?P<expected>.+), found (?P<found>.+)\.\n  next: (?P<next>.+)$", re.M)


class Clone:
    """A clone with a directory where its engine writes `engine.json`, from `block` to the test's end."""

    def __init__(self, world):
        self.world = world
        self.repo = brief_repo(world)
        self.file = self.repo / ".git/tessera/engine.json"
        self.kept = self.file.with_name("engine.json.kept")
        self.lock = self.file.with_name("engine.lock")
        self.log = self.file.with_name("engine.log")
        self.hook_deadline(20.0)

    def hook_deadline(self, seconds: float) -> None:
        directory = self.world.root / f"hook-deadline-{seconds:g}"
        write_sitecustomize(directory, HOOK_DEADLINE.format(seconds=seconds))
        self.env = {"PYTHONPATH": path_first(directory, str(SRC))}

    def block(self, state: str) -> None:
        """`running`: an engine serves, and its file is moved aside, kept for the teardown that stops it."""
        started = self.world.tessr(self.repo, "status")
        assert started.code == 0, started
        # A `status` slower than START_INTERVAL_SECONDS starts a second engine, which serves if the first stops before
        # the second has given up the lock (hosted run 51957344525).
        by = time.monotonic() + WAIT_SECONDS
        while starts_in_flight(self.world.starts):
            assert time.monotonic() < by, "an engine start still in flight"
            time.sleep(0.01)
        if state == RUNNING:
            self.file.rename(self.kept)
        else:
            assert self.world.tessr(self.repo, "system", "engine", "stop").code == 0
            assert not self.file.exists(), "a stopped engine left its file"
        self.state = state
        self.file.mkdir()
        by = time.monotonic() + WAIT_SECONDS
        while list(self.world.starts.glob("*.spawned")) and time.monotonic() < by:  # the engine's record takes its last name
            time.sleep(0.05)
        self.started = self.starts()
        self.logged = self.log.read_bytes()
        self.began = time.monotonic()

    def starts(self) -> set[str]:
        """The records of every engine start of this world (`ENGINE_STARTS_SHIM`). Each start leaves one from its spawn
        on, `<token>.spawned` and then `<pid>.lock`, which stays, so a start is seen whenever this reads."""
        spawned = {record.name for record in self.world.starts.glob("*.spawned")}
        return spawned | {record.name for record in self.world.starts.glob("*.lock")}

    def run(self, *argv: str, stdin: bytes = b"") -> Result:
        """`tessr <argv>`, its streams as they are: `World.tessr` would fail on a traceback before the test reads it."""
        proc = run_bounded([INTERPRETER, "-m", "tessr", *argv], cwd=self.repo,
                           env={**self.world.env, **INTERPRETER_ENV, **self.env}, capture_output=True, input=stdin)
        result = Result(proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8"))
        assert "Traceback" not in result.out + result.err, (
            f"tessr {' '.join(argv)}: a traceback, exit {result.code}\n{result.out}{result.err}")
        return result

    def assert_refusal(self, error: dict) -> None:
        """`error`, a refusal's fields, is the one AC-183 fixes for this clone's state."""
        location = error["location"]
        assert location.endswith(".git/tessera/engine.json") and (self.repo / location).samefile(self.file), error
        step = HOLDER_STEP.format(lock=location.removesuffix("engine.json") + "engine.lock")
        expected = {"code": CODE, **REFUSAL, "next": NEXT[self.state].format(path=location, step=step)}
        assert {name: error[name] for name in expected} == expected

    def assert_refused_in(self, text: str) -> None:
        """`text` holds that refusal, rendered, once."""
        found = [match.groupdict() for match in RENDERED.finditer(text)]
        assert len(found) == 1, f"{len(found)} refusals at engine.json in {text!r}"
        self.assert_refusal(found[0])

    def settled(self) -> None:
        """The door answered at once, left the directory, and started no engine."""
        took = time.monotonic() - self.began
        assert took < AT_ONCE_SECONDS, f"the door took {took:.1f} s"
        assert self.file.is_dir(), "the door removed the directory it was to refuse"
        assert self.starts() == self.started, "the door started an engine"
        assert self.log.read_bytes() == self.logged, "the engine log gained a line"
        assert held(self.lock) == (self.state == RUNNING), "the engine lock changed hands"

    def end_engine(self) -> None:
        """What `NEXT` asks a person to do: the process that holds the lock ended, its pid read from the kept file."""
        os.kill(json.loads(self.kept.read_bytes())["pid"], signal.SIGTERM)
        self.kept.unlink()
        deadline = time.monotonic() + WAIT_SECONDS
        while held(self.lock):
            assert time.monotonic() < deadline, "the ended engine still holds its lock"
            time.sleep(0.01)

    def restore(self) -> None:
        if self.file.is_symlink():
            self.file.unlink()
        elif self.file.is_dir():
            self.file.rmdir()
        if self.kept.exists():
            self.kept.rename(self.file)


@pytest.fixture
def clone(world):
    made = Clone(world)
    yield made
    made.restore()


def merged(clone: Clone) -> None:
    """`HEAD` a merge commit whose first parent is `ORIG_HEAD`, the one state `system post-merge` judges."""
    world, repo = clone.world, clone.repo
    world.git(repo, "checkout", "-q", "-b", "side")
    write_lf(repo / "side.txt", "side\n")
    world.commit_all(repo, "side")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge", "side")
    world.git(repo, "update-ref", "ORIG_HEAD", "HEAD^1")


both_states = pytest.mark.parametrize("state", [STOPPED, RUNNING])

COMMANDS = {
    "status": ("status",),
    "engine-status": ("system", "engine", "status"),
    "check": ("check",),
    "brief": ("brief", "LEX-3"),
    "hint-command": ("system", "hint", "see LEX-3"),
    "pre-commit": ("system", "pre-commit"),
    "pre-merge-commit": ("system", "pre-merge-commit"),
    "post-merge": ("system", "post-merge"),
}


@both_states
@pytest.mark.parametrize("door", COMMANDS)
def test_ac183_a_command_or_commit_hook_refuses_the_directory(clone, door, state):
    if door == "post-merge":
        merged(clone)
    clone.block(state)
    result = clone.run(*COMMANDS[door])
    assert result.code == 2, result
    clone.assert_refused_in(result.out + result.err)
    clone.settled()


@both_states
@pytest.mark.parametrize("door", ["status", "engine-status"])
def test_ac183_ac269_the_json_answer_carries_the_refusal(clone, door, state):
    clone.block(state)
    result = clone.run(*COMMANDS[door], "--json")
    assert (result.code, result.err) == (2, ""), result
    clone.assert_refusal(result.error())
    clone.settled()


def test_ac183_engine_stop_refuses_while_the_engine_runs(clone):
    clone.block(RUNNING)
    result = clone.run("system", "engine", "stop")
    assert result.code == 2, result
    clone.assert_refused_in(result.err)
    clone.settled()


def test_ac183_ac270_a_stop_whose_engine_ends_meanwhile_answers_one_state(clone, monkeypatch):
    """The lock is read held, then free, as when the engine ends between two reads: the stop says that no engine runs or
    names the engine to end, never the directory's removal alone, which is the refusal of a command that needs one."""
    clone.block(STOPPED)
    reads = iter([True])
    monkeypatch.setattr(Client, "engine_running", lambda self: next(reads, False))
    try:
        answer = Client(clone.repo).request("POST", "/v1/shutdown", None, start=False)
    except TesseraError as refused:
        clone.state = RUNNING
        clone.assert_refusal(refused.to_json())
    else:
        assert answer is None, answer


def test_ac183_ac270_engine_stop_says_no_engine_runs_while_the_lock_is_free(clone):
    clone.block(STOPPED)
    result = clone.run("system", "engine", "stop")
    assert (result.code, result.out, result.err) == (0, "no engine running\n", ""), result
    clone.settled()


@both_states
def test_ac183_status_exits_0_once_what_next_says_is_done(clone, state):
    clone.block(state)
    refused = clone.run("status")
    clone.assert_refused_in(refused.err)
    clone.file.rmdir()
    if state == RUNNING:
        clone.end_engine()
    again = clone.run("status")
    assert again.code == 0, again


@both_states
def test_ac183_ac559_the_prompt_hook_says_the_engine_cannot_be_reached(clone, state):
    clone.block(state)
    result = clone.run(*HOOK, stdin=PROMPT)
    assert (result.code, result.err) == (0, ""), result
    assert result.out, "the hook printed nothing"
    assert result.json() == UNREACHABLE
    clone.settled()


@both_states
def test_ac183_the_session_hook_prints_nothing(clone, state):
    clone.block(state)
    result = clone.run(*HOOK, "--session", stdin=SESSION)
    assert (result.code, result.out, result.err) == (0, "", ""), result
    clone.settled()


@pytest.mark.parametrize("flags, stdin, notice", [((), PROMPT, "tessr: no hint, slow start"),
                                                  (("--session",), SESSION, None)], ids=["prompt", "session"])
def test_ac183_a_hook_past_its_deadline_starts_no_engine(clone, flags, stdin, notice):
    """The path that asks for an engine start and waits for none (ADR-22.2.4): its line stays the one of a slow start,
    and the start is not made."""
    clone.hook_deadline(0.0)
    clone.block(STOPPED)
    result = clone.run(*HOOK, *flags, stdin=stdin)
    assert (result.code, result.err) == (0, ""), result
    assert (result.json()["systemMessage"] if result.out else None) == notice, result
    clone.settled()


@both_states
def test_ac183_a_completion_that_needs_the_engine_is_unanswered(clone, state):
    clone.block(state)
    result = clone.run("system", "complete", "--", "brief", "LEX-")
    assert (result.code, result.out, result.err) == (0, "unanswered\n", ""), result
    clone.settled()


@both_states
def test_ac183_the_mcp_door_refuses_its_start(clone, state):
    declare_mcp(clone.world, clone.repo)
    clone.block(state)
    door = Mcp(clone.world, clone.repo, env=clone.env)
    refused = door.initialized.get("error")
    assert refused is not None and refused["code"] == -32000, door.initialized
    clone.assert_refusal(refused["data"]["error"])
    assert door.close() == 1
    clone.settled()


@both_states
def test_ac183_an_open_mcp_session_answers_a_tool_call_with_the_refusal(clone, state):
    declare_mcp(clone.world, clone.repo)
    door = Mcp(clone.world, clone.repo, env=clone.env)
    assert "result" in door.initialized, door.initialized
    clone.block(state)
    result = door.tool("resolve", {"address": "LEX-3"})
    assert result.get("isError") is True, result
    clone.assert_refused_in(result["content"][0]["text"])
    assert door.close() == 0
    clone.settled()


@both_states
def test_ac183_the_language_server_answers_null_and_shows_the_refusal_once(clone, state):
    clone.block(state)
    session = Session(clone.world, clone.repo, env=clone.env)
    path, line, column, _ = citations_of(clone.repo)[0]
    for _ in range(2):
        response = session.call("textDocument/hover", session.at(path, line, column + 1))
        assert response.get("result", "absent") is None and "error" not in response, response
    messages = [json.loads(body) for body in session.transcript]
    shown = [message["params"]["message"] for message in messages if message.get("method") == "window/showMessage"]
    assert len(shown) == 1, shown
    clone.assert_refused_in(shown[0])
    session.close()
    clone.settled()


@pytest.mark.skipif(os.name == "nt", reason="whether Windows replaces a link to a directory by a file is not measured")
def test_a_link_to_a_directory_is_replaced_by_the_engines_file(clone):
    """ADR-3.2: a link is not this case. The engine's write replaces it, so the command is served; what the link names
    stays."""
    named = clone.repo.parent / "named"
    named.mkdir()
    assert clone.world.tessr(clone.repo, "system", "engine", "stop").code == 0
    clone.file.symlink_to(named, target_is_directory=True)
    result = clone.run("status")
    assert result.code == 0, result
    assert clone.file.is_file() and not clone.file.is_symlink() and named.is_dir()


@pytest.mark.parametrize("stands", ["directory", pytest.param("link", marks=SYMLINKS), "no-json", "json-array"])
def test_an_engine_that_ends_leaves_what_is_not_its_file_and_logs_no_traceback(clone, stands):
    """The engine is sent its stop with the port and key of its own file, moved aside, as a stop sent before the
    directory stood there was; its log is read once its process has ended, since Python writes an uncaught error after
    the lock is released."""
    clone.block(RUNNING)
    if stands != "directory":
        clone.file.rmdir()
    if stands == "link":
        named = clone.repo.parent / "named"
        named.mkdir()
        clone.file.symlink_to(named, target_is_directory=True)
    elif stands != "directory":
        write_lf(clone.file, {"no-json": "{", "json-array": "[]"}[stands])
    before = os.lstat(clone.file)
    endpoint = json.loads(clone.kept.read_bytes())
    status, answer = Client(clone.repo)._shutdown(endpoint)
    assert status == 200, answer
    deadline = time.monotonic() + WAIT_SECONDS
    while alive(endpoint["pid"]):
        assert time.monotonic() < deadline, "the stopped engine still runs"
        time.sleep(0.05)
    clone.kept.unlink()
    assert not held(clone.lock), "the engine lock is held"
    assert os.path.lexists(clone.file) and os.path.samestat(os.lstat(clone.file), before), (
        f"the engine removed or replaced what stood in place of its file: {stands}")
    logged = clone.log.read_bytes().removeprefix(clone.logged).decode("utf-8")
    assert "Traceback" not in logged and "Error" not in logged, logged
