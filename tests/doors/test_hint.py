"""The prompt hint's hook door (ADR-22, UG-6.3): AC-203, it never blocks a prompt, and AC-204, a read with no side
effect, refused every side-effecting endpoint (`E-HINT-READONLY`)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support.doorengine import FakeEngine, engine_running, held_engine, wait_for_engine
from support.endpoints import HINT_ROWS, UNSERVED, WRONG_METHOD
from support.world import local_repo_with, write_lf
from tessr.doors.client import START_TIMEOUT_SECONDS, Client
from tessr.foundation.wire import DOOR_HEADER, ENDPOINTS, HINT_DOOR
from tessr.registries.agents import PLUGIN_HOOKS_PATH

REGISTRIES = """\
schema = 14

[project]
name = "hint-door"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
HOOK_SECONDS = 60
"""How long a test waits for the hook door to exit: a bound on a defect, never a condition of a pass."""
PROMPT = "what did DEC-2 decide about the hint door?"
ANSWER = {"coordinate": None, "engine_version": "test", "not_shown": 0,
          "items": [{"address": "DEC-2", "title": "Two", "class": "address", "span": "DEC-2", "why": None,
                     "superseded_by": [], "cut": False}]}


def door_repo(world) -> Path:
    files = {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — Number {number}\n\nThe body.\n" for number in (1, 2, 3)}
    return local_repo_with(world, files, registries=REGISTRIES, adopt=("docs/dec",))


def hook(world, repo: Path, stdin: bytes, *flags: str, env: dict[str, str] | None = None
         ) -> tuple[subprocess.CompletedProcess, float]:
    """The hook door as Claude Code runs it, timed from spawn to exit; one still running `HOOK_SECONDS` later is killed
    and fails the test."""
    start = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code", *flags], cwd=repo,
                              env={**world.env, **(env or {})}, input=stdin, capture_output=True, timeout=HOOK_SECONDS)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"the hook door had not exited {HOOK_SECONDS} s after it started") from None
    return proc, time.monotonic() - start


def prompt_json(prompt: str) -> bytes:
    return json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode("utf-8")


def assert_silent(proc: subprocess.CompletedProcess, case: str) -> None:
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, b"", b""), (
        f"{case}: exit {proc.returncode}, stdout {proc.stdout!r}, stderr {proc.stderr!r}; expected 0, empty, empty")


# -- AC-203 ---------------------------------------------------------------------------------------------------------

def test_ac203_no_engine_running_starts_one_without_waiting(world, tmp_path):
    """The engine the door starts is held before it runs until the door has exited: a door that waited for the start
    would wait out its start timeout, so the door exits within it only if it did not wait, whatever the machine's
    load. An engine running when the door exits was not held, and the case would prove nothing."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    assert not engine_running(repo)
    released = tmp_path / "released"
    try:
        proc, took = hook(world, repo, prompt_json(PROMPT), env=held_engine(tmp_path / "held-engine", released))
        ran = engine_running(repo)
    finally:
        released.touch()
    assert_silent(proc, "no engine running")
    assert not ran, "an engine ran when the door exited: its start was not held, so the case proves nothing"
    assert took < START_TIMEOUT_SECONDS, (
        f"the door took {took:.2f} s while the engine it started was held: it waited for the start")
    waited = wait_for_engine(repo)
    answered, _ = hook(world, repo, prompt_json(PROMPT))
    printed = json.loads(answered.stdout)
    assert "DEC-2" in printed["systemMessage"] and "decision" not in printed, (printed, waited)
    assert answered.stderr == b"", answered.stderr


def test_ac203_the_session_hook_starts_an_engine_and_prints_nothing(world):
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    proc, _ = hook(world, repo, b'{"hook_event_name": "SessionStart"}', "--session")
    assert_silent(proc, "session start")
    wait_for_engine(repo)


def test_ac203_an_answer_after_the_deadline(world):
    """The fake engine reads the door's request whole and answers only once the door has exited, so after its deadline
    whatever the machine's load: a door that waited for the answer would never exit, and fails at `HOOK_SECONDS`."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    with FakeEngine(repo, 200, ANSWER, held=True, hangup=True) as engine:
        try:
            proc, _ = hook(world, repo, prompt_json(PROMPT))
        finally:
            engine.release.set()
    assert_silent(proc, "an engine answering after the door exited")
    assert [json.loads(body) for body in engine.asked] == [{"text": PROMPT, "tree": "worktree"}], (
        f"the engine read {engine.asked}: the door's request did not reach it whole, so the case proves nothing")


@pytest.mark.parametrize("status, code", [(422, "E-RESOLVE-UNKNOWN"), (500, "E-ENGINE-INTERNAL")],
                         ids=["refusal", "internal-error"])
def test_ac203_a_refusal_or_an_internal_error(world, status, code):
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    error = {"error": {"code": code, "location": "x", "message": "m", "expected": "e", "found": "f", "next": "n"},
             "exit": 1 if status == 422 else 2, "coordinate": None, "engine_version": "test"}
    with FakeEngine(repo, status, error):
        proc, _ = hook(world, repo, prompt_json(PROMPT))
    assert_silent(proc, code)


def test_ac203_bad_input_and_a_missing_configuration(world):
    repo = door_repo(world)
    world.tessr(repo, "status")
    for case, stdin in (("invalid JSON", b"{not json"), ("not UTF-8", b'{"prompt": "DEC-2 \xff\xfe"}'),
                        ("a lone surrogate", b'{"prompt": "DEC-2 \\ud800"}'), ("no prompt", b'{"other": 1}'),
                        ("a prompt that is not a string", b'{"prompt": 7}'), ("no input", b"")):
        proc, _ = hook(world, repo, stdin)
        assert_silent(proc, case)
    proc, _ = hook(world, repo, prompt_json(PROMPT), "--extra")
    assert_silent(proc, "an unknown flag")
    bare = world.repo("bare-repo")
    write_lf(bare / "README.md", "DEC-2\n")
    world.commit_all(bare)
    world.clones.append(bare)
    for attempt in ("starting", "running"):
        proc, _ = hook(world, bare, prompt_json(PROMPT))
        assert_silent(proc, f"a missing configuration, engine {attempt}")
        wait_for_engine(bare)


def test_ac203_the_plugin_declares_both_hooks(world):
    repo = door_repo(world)
    result = world.tessr(repo, "setup", "agents", "--json")
    assert result.code == 0, result.err
    hooks = json.loads((repo / PLUGIN_HOOKS_PATH).read_text("utf-8"))["hooks"]
    assert sorted(hooks) == ["SessionStart", "UserPromptSubmit"], hooks
    expected = {"UserPromptSubmit": ["system", "hint", "--hook", "claude-code"],
                "SessionStart": ["system", "hint", "--hook", "claude-code", "--session"]}
    for event, args in expected.items():
        [group] = hooks[event]
        assert group == {"hooks": [{"type": "command", "command": "tessr", "args": args, "timeout": 2}]}, group
    assert "onFailure" not in (repo / PLUGIN_HOOKS_PATH).read_text("utf-8")


# -- AC-204 ---------------------------------------------------------------------------------------------------------

def snapshot(world, repo: Path) -> dict:
    index_dir = repo / ".git/tessera/index"
    records = {path.relative_to(index_dir).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(index_dir.rglob("*")) if path.is_file()}
    return {"refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            "index": hashlib.sha256((repo / ".git/index").read_bytes()).hexdigest(),
            "status": world.git(repo, "status", "--porcelain=v1", "--untracked-files=all"), "records": records}


def test_ac204_a_hint_changes_nothing_and_stores_no_prompt(world):
    repo = door_repo(world)
    assert world.tessr(repo, "check", "--tree", "worktree").code == 0
    assert world.tessr(repo, "system", "hint", "warm the DEC-1 tables").code == 0
    before = snapshot(world, repo)
    marker = "zebra-quokka-1729 asks about DEC-3"
    proc, _ = hook(world, repo, prompt_json(marker))
    assert b"DEC-3" in proc.stdout, proc.stdout
    assert world.tessr(repo, "system", "hint", marker, "--json").json()["items"][0]["address"] == "DEC-3"
    assert snapshot(world, repo) == before, "a hint changed a ref, the git index, the working tree or a record"
    found = [str(path) for path in (repo / ".git").rglob("*") if path.is_file() and b"zebra-quokka" in path.read_bytes()]
    assert found == [], f"the prompt's text was written under the git directory: {found}"


def test_ac204_the_hint_door_is_refused_every_request_but_its_own_row(world):
    """Every row of the endpoint table but `POST /v1/hint`, in the table's order, sent with the hint's door header and
    the body `{}`, a path the engine does not serve, and `POST /v1/hint`'s path under another method: each is refused
    `E-HINT-READONLY`, nothing changes, and the engine, sent `shutdown` among them, still runs."""
    repo = door_repo(world)
    assert world.tessr(repo, "status").code == 0
    before = snapshot(world, repo)
    client = Client(repo, {DOOR_HEADER: HINT_DOOR})
    refused = [(row.method, row.path) for row in ENDPOINTS if (row.method, row.path) not in HINT_ROWS]
    assert len(refused) == len(ENDPOINTS) - len(HINT_ROWS), "the row AC-204 names is a row of the table"
    for method, path in [*refused, UNSERVED, WRONG_METHOD["hint"]]:
        status, payload = client.request(method, path, {} if method == "POST" else None, start=False)
        code = payload.get("error", {}).get("code")
        assert (status, code) == (422, "E-HINT-READONLY"), f"{method} {path} with the hint door: {status} {payload}"
    assert snapshot(world, repo) == before, "a refused side effect changed the clone"
    assert engine_running(repo), "the hint door's shutdown was not refused"
    status, payload = client.request("POST", "/v1/hint", {"text": "DEC-2", "tree": "worktree"}, start=False)
    assert status == 200 and payload["items"][0]["address"] == "DEC-2", payload
