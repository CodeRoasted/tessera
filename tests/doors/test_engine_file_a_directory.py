"""TASK-327: a directory where `$GIT_DIR/tessera/engine.json` goes crashes no door.

Each test holds what the door's own records already say of an engine no request can reach:
- a command, a commit hook and a server refuse `E-ENGINE-UNREACHABLE`, located at `engine.json`, with a `next:` line
  (ADR-3.2, AC-183: every engine started there dies writing its file; AC-270: a lock held with no file to read);
- `tessr system engine status` and `stop` say that no engine runs, exit 0, while the engine lock is free, since the lock
  decides before the file is read (ADR-3.2, AC-269, AC-270);
- the prompt hint's hook exits 0, writes nothing to standard error and says why no hint came (AC-203, AC-559);
- the completion callback exits 0 and prints `unanswered` (AC-358, AC-363).

Two states are read: `stopped`, no engine running, and `running`, an engine holding its lock whose file was replaced.
What the records leave open is not held: whether a door refuses at once or at its start deadline, the refusal's words,
and which of AC-559's two lines, `starting` or `cannot be reached`, the hook prints.

On Windows a directory read as a file is a `PermissionError`, which the client already takes for a file it cannot read:
these tests were seen red on Linux."""

from __future__ import annotations

import json
import re

import pytest

from support.brief import brief_repo
from support.lsp import Session, citations_of
from support.mcp import Mcp, declare_mcp
from support.world import (INTERPRETER, INTERPRETER_ENV, SRC, Result, path_first, run_bounded, write_lf,
                           write_sitecustomize)

SHORT_WAITS = """import tessr.doors.client
import tessr.doors.hint
tessr.doors.client.START_TIMEOUT_SECONDS = 1.0
tessr.doors.client.LOCK_WAIT_SECONDS = 1.0
tessr.doors.hint.DEADLINE_SECONDS = 3.0
"""
"""The client's start deadline and lock wait shortened, as `shortened_client_waits` does: no test here holds their
length. The hook's deadline lengthened, so that a loaded machine does not make its first line late (`slow start`)."""

STOPPED, RUNNING = "stopped", "running"
CODE = "E-ENGINE-UNREACHABLE"
REFUSAL = re.compile(rf"^tessr: error\[{CODE}\]: \S*\.git/tessera/engine\.json: .+\n  next: \S", re.M)
PROMPT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "see LEX-3"}).encode("utf-8")
SESSION = json.dumps({"hook_event_name": "SessionStart"}).encode("utf-8")
HOOK = ("system", "hint", "--hook", "claude-code")
ABSENT = {
    "tessr: no hint, engine starting": "tessr's engine for this clone is starting.",
    "tessr: no hint, engine unreachable": "tessr's engine for this clone cannot be reached.",
}
"""AC-559's notice of each absent answer that fits an engine no request can reach, and what its note line says."""


class Clone:
    """A clone with a directory where its engine writes `engine.json`, from `block` to `restore`."""

    def __init__(self, world):
        self.world = world
        self.repo = brief_repo(world)
        self.file = self.repo / ".git/tessera/engine.json"
        self.kept = self.file.with_name("engine.json.kept")
        directory = world.root / "short-waits"
        write_sitecustomize(directory, SHORT_WAITS)
        self.waits = {"PYTHONPATH": path_first(directory, str(SRC))}

    def block(self, state: str) -> None:
        """`running`: an engine serves, and its file is moved aside, kept for the teardown that stops it."""
        started = self.world.tessr(self.repo, "status")
        assert started.code == 0, started
        if state == RUNNING:
            self.file.rename(self.kept)
        else:
            assert self.world.tessr(self.repo, "system", "engine", "stop").code == 0
            assert not self.file.exists(), "a stopped engine left its file"
        self.file.mkdir()

    def restore(self) -> None:
        if self.file.is_dir():
            self.file.rmdir()
        if self.kept.exists():
            self.kept.rename(self.file)

    def run(self, *argv: str, stdin: bytes = b"") -> Result:
        """`tessr <argv>`, its streams as they are: `World.tessr` would fail on a traceback before the test reads it."""
        proc = run_bounded([INTERPRETER, "-m", "tessr", *argv], cwd=self.repo,
                           env={**self.world.env, **INTERPRETER_ENV, **self.waits}, capture_output=True, input=stdin)
        result = Result(proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8"))
        assert "Traceback" not in result.out + result.err, (
            f"tessr {' '.join(argv)}: a traceback, exit {result.code}\n{result.out}{result.err}")
        assert self.file.is_dir(), f"tessr {' '.join(argv)} removed the directory it was to refuse"
        return result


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
    "check": ("check",),
    "brief": ("brief", "LEX-3"),
    "hint-command": ("system", "hint", "see LEX-3"),
    "pre-commit": ("system", "pre-commit"),
    "pre-merge-commit": ("system", "pre-merge-commit"),
    "post-merge": ("system", "post-merge"),
}


@both_states
@pytest.mark.parametrize("door", COMMANDS)
def test_a_command_or_commit_hook_refuses_with_its_code_and_next(clone, door, state):
    if door == "post-merge":
        merged(clone)
    clone.block(state)
    result = clone.run(*COMMANDS[door])
    assert result.code == 2 and REFUSAL.search(result.out + result.err), result


@both_states
def test_a_json_answer_carries_the_refusal(clone, state):
    clone.block(state)
    result = clone.run("status", "--json")
    error = result.error()
    assert (result.code, result.err, error["code"]) == (2, "", CODE), result
    assert error["location"].endswith(".git/tessera/engine.json") and error["next"], error


def test_engine_stop_refuses_while_the_lock_is_held(clone):
    clone.block(RUNNING)
    result = clone.run("system", "engine", "stop")
    assert result.code == 2 and REFUSAL.search(result.err), result


def test_engine_status_refuses_while_the_lock_is_held(clone):
    clone.block(RUNNING)
    result = clone.run("system", "engine", "status")
    assert result.code == 2 and REFUSAL.search(result.err), result


@pytest.mark.parametrize("verb", ["status", "stop"])
def test_engine_status_and_stop_say_no_engine_runs_while_the_lock_is_free(clone, verb):
    clone.block(STOPPED)
    result = clone.run("system", "engine", verb, "--json")
    assert (result.code, result.err) == (0, ""), result
    assert result.json() == {"engine": "not running", "worktree": clone.repo.as_posix()}, result


@both_states
def test_the_prompt_hook_exits_0_and_says_why_no_hint_came(clone, state):
    clone.block(state)
    result = clone.run(*HOOK, stdin=PROMPT)
    assert (result.code, result.err) == (0, ""), result
    assert result.out, "the hook printed nothing: AC-203 has it print the absent answer's note and notice"
    printed = result.json()
    assert "decision" not in printed and printed["systemMessage"] in ABSENT, printed
    note = printed["hookSpecificOutput"]["additionalContext"]
    assert note.startswith(f"tessr system hint: no hint for this prompt: {ABSENT[printed['systemMessage']]}"), printed


@both_states
def test_the_session_hook_exits_0_and_prints_nothing(clone, state):
    clone.block(state)
    result = clone.run(*HOOK, "--session", stdin=SESSION)
    assert (result.code, result.out, result.err) == (0, "", ""), result


@both_states
def test_the_completion_callback_is_unanswered(clone, state):
    clone.block(state)
    result = clone.run("system", "complete", "--", "brief", "LEX-")
    assert (result.code, result.out, result.err) == (0, "unanswered\n", ""), result


@both_states
def test_the_mcp_door_refuses_its_start(clone, state):
    declare_mcp(clone.world, clone.repo)
    clone.block(state)
    door = Mcp(clone.world, clone.repo, env=clone.waits)
    refused = door.initialized.get("error")
    assert refused is not None and refused["code"] == -32000, door.initialized
    error = refused["data"]["error"]
    assert error["code"] == CODE and error["location"].endswith(".git/tessera/engine.json") and error["next"], error
    assert door.close() == 1


def test_an_mcp_session_already_open_answers_a_tool_call_with_the_refusal(clone):
    declare_mcp(clone.world, clone.repo)
    door = Mcp(clone.world, clone.repo, env=clone.waits)
    assert "result" in door.initialized, door.initialized
    clone.block(RUNNING)
    result = door.tool("resolve", {"address": "LEX-3"})
    text = result["content"][0]["text"]
    assert result.get("isError") is True and CODE in text and "next" in text, result
    assert door.close() == 0


@both_states
def test_the_language_server_answers_null_and_shows_the_refusal_once(clone, state):
    clone.block(state)
    session = Session(clone.world, clone.repo, env=clone.waits)
    path, line, column, _ = citations_of(clone.repo)[0]
    response = session.call("textDocument/hover", session.at(path, line, column + 1))
    assert response.get("result", "absent") is None and "error" not in response, response
    messages = [json.loads(body) for body in session.transcript]
    shown = [message["params"]["message"] for message in messages if message.get("method") == "window/showMessage"]
    assert len(shown) == 1 and REFUSAL.search(shown[0]), shown
    session.close()
