"""The prompt hint's hook door (ADR-22): AC-203, it never blocks a prompt; AC-559's door cases, an answer that is not
the whole one or no answer said so (ADR-22.2.4); and AC-204, a read with no side effect, refused every side-effecting
endpoint (`E-HINT-READONLY`)."""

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
from support.hint import unhurried_hint
from support.unprinted import own_fields
from support.world import SRC, local_repo_with, path_first, refusing_port, write_endpoint, write_lf, write_sitecustomize
from tessr.doors.client import LATE, START_TIMEOUT_SECONDS, STARTING, UNREACHABLE, Client
from tessr.foundation.wire import DOOR_HEADER, ENDPOINTS, HINT_DOOR
from tessr.registries.agents import HINT_TIMEOUT_SECONDS, PLUGIN_HOOKS_PATH

REGISTRIES = """\
schema = 15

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
CLOCK_SECONDS = 0.1
"""More than two clocks differ by: the door counts from its creation as the system reports it, in ticks of 16 ms."""
PROMPT = "what did DEC-2 decide about the hint door?"
HEADER = ("tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or "
          "name> shows where each is written; read those lines before you answer.")
ABSENT = "tessr system hint: no hint for this prompt:"
ASK_THE_DOOR = " Ask the MCP door's hint tool for it, which has no deadline."
"""The end of every absent answer's note line (AC-559, amended on 2026-12-19)."""
STARTING_NOTE = "tessr's engine for this clone is starting."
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


def absent(note: str, notice: str) -> dict:
    """The hook's output for an absent answer (AC-559): one note line, ending with `ASK_THE_DOOR`, and one notice."""
    return {"systemMessage": notice, "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                            "additionalContext": f"{ABSENT} {note}{ASK_THE_DOOR}"}}


def assert_printed(proc: subprocess.CompletedProcess, expected: dict, case: str) -> None:
    assert (proc.returncode, proc.stderr) == (0, b""), (
        f"{case}: exit {proc.returncode}, stderr {proc.stderr!r}; expected 0 and empty")
    assert proc.stdout.endswith(b"\n") and json.loads(proc.stdout) == expected, (
        f"{case}: printed {proc.stdout!r}\nexpected {expected}")


def test_ac203_ac559_a_start_the_os_refuses_is_said(world):
    """With no engine running and its start refused by the OS, here an engine log that cannot be opened for appending
    (a directory where the file goes, `Client._start`), the hook door prints that the engine cannot be reached, exits 0
    and writes nothing to standard error; no engine runs after it."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    log = repo / ".git/tessera/engine.log"
    if log.exists():
        log.unlink()
    log.mkdir()
    proc, _ = hook(world, repo, prompt_json(PROMPT))
    assert_printed(proc, absent("tessr's engine for this clone cannot be reached.", "tessr: no hint, engine unreachable"),
                   "a start the OS refuses")
    assert not engine_running(repo), "an engine runs though its start was refused"


def test_ac203_ac559_no_engine_serving_by_the_deadline_is_said(world, tmp_path):
    """The engine the door starts is held before it runs until the door has exited, so it serves only after the
    door's deadline, whatever the machine's load: the door waits for it until that deadline, the 1 000 ms of AC-559, and
    no later, exits 0 within the start timeout, and prints that the engine is starting. An engine running when the door
    exits was not held, and the case would prove nothing; once released, it runs, and the next prompt gets its answer."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    assert not engine_running(repo)
    released = tmp_path / "released"
    try:
        proc, took = hook(world, repo, prompt_json(PROMPT), env=held_engine(tmp_path / "held-engine", released))
        ran = engine_running(repo)
    finally:
        released.touch()
    assert_printed(proc, absent(STARTING_NOTE, "tessr: no hint, engine starting"), "no engine running")
    assert not ran, "an engine ran when the door exited: its start was not held, so the case proves nothing"
    assert took > 1 - CLOCK_SECONDS, f"the door gave up {took:.3f} s after its spawn, before its deadline"
    assert took < START_TIMEOUT_SECONDS, (
        f"the door took {took:.2f} s while the engine it started was held: it waited past its deadline")
    waited = wait_for_engine(repo)
    answered, _ = hook(world, repo, prompt_json(PROMPT), env=unhurried_hint(world))
    printed = json.loads(answered.stdout)
    assert "DEC-2" in printed["systemMessage"] and "decision" not in printed, (printed, waited)
    assert answered.stderr == b"", answered.stderr


HELD_DOOR = """import json, subprocess, sys, time
if "hint" in sys.orig_argv and "tessr.engine.engine" not in sys.orig_argv:
    time.sleep({seconds!r})
    import tessr.doors.hint as _hint
    from tessr.doors.client import Client
    from tessr.foundation.created import created
    _hook, _send, _popen = _hint.hook, Client._send, subprocess.Popen.__init__
    _seen = {{"started": [], "requests": []}}

    def _started(self, args, *rest, **options):
        _popen(self, args, *rest, **options)
        _seen["started"].append([str(arg) for arg in args])

    def _sent(self, endpoint, method, path, *rest, **options):
        _seen["requests"].append([method, path])
        return _send(self, endpoint, method, path, *rest, **options)

    def _timed(argv, first_line):
        subprocess.Popen.__init__, Client._send = _started, _sent
        try:
            return _hook(argv, first_line)
        finally:
            with open({record!r}, "w", encoding="utf-8") as out:
                json.dump({{"created": created(), "first_line": first_line, **_seen}}, out)

    _hint.hook = _timed
"""
"""A `sitecustomize` holding the hook door's process `seconds` before its first line, as a loaded machine does to an
interpreter's start, and writing to the file `record` its creation and first line as `time.monotonic()` instants,
the argv of each process it started after its first line, and each request it sent its engine. A process is
recorded once it is created: on Windows a start the runner's job refuses to let break away raises before it is made,
and the door starts it again without that flag (`Client._start`), one process."""


def held_door(world, repo: Path, folder: Path) -> tuple[subprocess.CompletedProcess, float, dict]:
    """The hook door held 1 100 ms before its first line (`HELD_DOOR`), with its record kept in `folder`: what it
    printed, the `time.monotonic()` instant it exited, and its record."""
    record = folder / "held-door.json"
    shim = folder / "held-door"
    shim.mkdir()
    write_sitecustomize(shim, HELD_DOOR.format(seconds=1.1, record=str(record)))
    proc, _ = hook(world, repo, prompt_json(PROMPT), env={"PYTHONPATH": path_first(shim, str(SRC))})
    exited = time.monotonic()
    return proc, exited, json.loads(record.read_text("utf-8"))


def started_after_first_line(seen: dict) -> list[str]:
    """Each process the held door started after its first line: a git by its command, `git rev-parse`; an interpreter,
    whatever its name, by the module it runs."""
    return [" ".join(["git", *[arg for arg in argv[1:] if arg == "rev-parse"]]) if Path(argv[0]).stem == "git"
            else next((arg for arg in argv[1:] if arg.startswith("tessr.")), argv[0]) for argv in seen["started"]]


def test_ac205_a_door_that_starts_past_its_deadline_runs_its_work_alone_and_exits_within_the_timeout(world, tmp_path):
    """AC-205: the deadline counts from the process's creation, so a door held 1 100 ms before its first line is past
    it on arrival. It prints the slow-start line with its ending; between its first line and its exit it starts one
    `git rev-parse` and, when no engine runs, the engine's start, which it does not wait for, and it sends the engine
    no request, not even one that runs; it exits within the hook's 3 s `timeout` counted from its process's creation.
    What bounds the path is that work, never a number of milliseconds (ADR-22.2)."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    assert not engine_running(repo)
    slow = absent("tessr took more than 1 000 ms to start on this machine.", "tessr: no hint, slow start")
    for case, expected in (("no engine running", ["git rev-parse", "tessr.engine.engine"]),
                           ("its engine running", ["git rev-parse"])):
        folder = tmp_path / case.replace(" ", "-")
        folder.mkdir()
        proc, exited, seen = held_door(world, repo, folder)
        assert_printed(proc, slow, f"a door past its deadline at its first line, {case}")
        started = started_after_first_line(seen)
        assert started == expected, (
            f"{case}: after its first line the door started {started}, where {expected} is expected")
        assert seen["requests"] == [], f"{case}: the door sent its engine {seen['requests']}, where none is expected"
        assert seen["created"] is not None, f"{sys.platform} reports no creation time for the hook's process"
        assert exited - seen["created"] < HINT_TIMEOUT_SECONDS, (
            f"{case}: the door exited {exited - seen['created']:.2f} s after its process's creation, past the hook's "
            f"{HINT_TIMEOUT_SECONDS} s timeout")
        waited = wait_for_engine(repo)
        assert engine_running(repo), f"{case}: no engine runs {waited:.2f} s after the door"


def test_ac205_the_deadline_counts_from_the_process_s_creation():
    """The creation instant the system reports precedes this test's own first line, by less than the age of the
    process running it."""
    from tessr.foundation.created import created
    before = time.monotonic()
    born = created()
    assert born is not None, f"{sys.platform} reports no creation time for this process"
    assert born <= before, (born, before)


def test_ac559_the_door_waits_for_the_start_it_requests(world):
    """With no engine running, the door starts one and waits for it: an engine that serves within the deadline answers
    this prompt. The deadline is lifted (`unhurried_hint`), so that the engine serves within it on any machine, however
    slow; that the door waits the whole of its own 1 000 ms is the test of an engine held past it."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    assert not engine_running(repo)
    proc, took = hook(world, repo, prompt_json(PROMPT), env=unhurried_hint(world))
    assert (proc.returncode, proc.stderr) == (0, b""), proc
    printed = json.loads(proc.stdout) if proc.stdout else {}
    assert "DEC-2" in printed.get("systemMessage", ""), (
        f"the door, {took:.2f} s from spawn to exit, printed {proc.stdout!r}: it did not wait for the engine it "
        "started")


def test_ac203_ac559_an_answer_after_the_deadline_is_said(world):
    """The fake engine reads the door's request whole and answers only once the door has exited, so after its deadline
    whatever the machine's load: a door that waited for the answer would never exit, and fails at `HOOK_SECONDS`. It
    prints that the engine did not answer within 1 000 ms."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    with FakeEngine(repo, 200, ANSWER, held=True, hangup=True) as engine:
        try:
            proc, _ = hook(world, repo, prompt_json(PROMPT))
        finally:
            engine.release.set()
    assert_printed(proc, absent("tessr's engine did not answer within 1 000 ms.", "tessr: no hint, engine too slow"),
                   "an engine answering after the door exited")
    assert [own_fields(body) for body in engine.asked] == [{"text": PROMPT, "tree": "worktree"}], (
        f"the engine read {engine.asked}: the door's request did not reach it whole, so the case proves nothing")


def test_an_engine_whose_port_refuses_the_connection_is_said(world):
    # refs: AC-203
    """The engine lock is held and `engine.json` names a port nothing listens on, as while a new engine starts over a
    killed one's record: until the deadline no engine serves, and the door says that one is starting."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    with FakeEngine(repo, 200, ANSWER) as engine, refusing_port() as refused:
        record = repo / ".git/tessera/engine.json"
        write_endpoint(record, json.dumps({**json.loads(record.read_text("utf-8")), "port": refused}))
        proc, _ = hook(world, repo, prompt_json(PROMPT))
    assert_printed(proc, absent(STARTING_NOTE, "tessr: no hint, engine starting"), "a port that refuses")
    assert engine.asked == [], f"the door reached the fake engine: {engine.asked}"


@pytest.mark.parametrize("status, code", [(422, "E-RESOLVE-UNKNOWN"), (500, "E-ENGINE-INTERNAL")],
                         ids=["refusal", "internal-error"])
def test_ac203_ac559_a_refusal_or_an_internal_error_is_said(world, status, code):
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    error = {"error": {"code": code, "location": "x", "message": "m", "expected": "e", "found": "f", "next": "n"},
             "exit": 1 if status == 422 else 2, "coordinate": None, "engine_version": "test"}
    with FakeEngine(repo, status, error):
        proc, _ = hook(world, repo, prompt_json(PROMPT))
    assert_printed(proc, absent(f"tessr refused it with {code}.", f"tessr: no hint, {code}"), code)


@pytest.mark.parametrize("reason, missing, notice, line", [
    ("reading", ["title", "near", "unresolved"], "tessr: partial, still reading",
     "- partial: tessr is still reading this tree's documents, so matches by name or title may be missing"),
    ("unfetched", ["address", "name", "title", "near", "unresolved"], "tessr: partial, ledgers never fetched",
     "- partial: this clone lacks ledgers, so no address of their registries is read here: tessr system fetch")],
    ids=["reading", "unfetched"])
def test_ac559_a_partial_answer_with_no_item_is_printed(world, reason, missing, notice, line):
    """A partial answer with no item, as the engine gives one while it reads the tree's documents or before any fetch
    of the ledgers, prints its note, the header then its reason's line, and its notice: never nothing."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    answer = {"coordinate": None, "engine_version": "test", "items": [], "not_shown": 0, "partial": True,
              "partial_reason": reason, "missing": missing}
    with FakeEngine(repo, 200, answer):
        proc, _ = hook(world, repo, prompt_json("show me the brief of a commit"))
    assert_printed(proc, {"systemMessage": notice, "hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit", "additionalContext": f"{HEADER}\n{line}"}}, reason)


def test_ac559_a_partial_answer_ends_its_note_and_its_notice_with_its_reason(world):
    """A partial answer with an item keeps the note's form and the notice's, each ending with its reason's."""
    repo = door_repo(world)
    world.tessr(repo, "system", "engine", "stop")
    answer = {**ANSWER, "partial": True, "partial_reason": "reading", "missing": ["title", "near", "unresolved"]}
    with FakeEngine(repo, 200, answer):
        proc, _ = hook(world, repo, prompt_json(PROMPT))
    assert_printed(proc, {"systemMessage": 'tessr: 1 relevant: DEC-2 "Two"; partial, still reading',
                          "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": (
                              f'{HEADER}\n- DEC-2 "Two"\n- partial: tessr is still reading this tree\'s documents, '
                              "so matches by name or title may be missing")}}, "partial with an item")


def test_ac203_bad_input_and_a_missing_configuration(world):
    repo = door_repo(world)
    world.tessr(repo, "status")
    for case, stdin in (("invalid JSON", b"{not json"), ("not UTF-8", b'{"prompt": "DEC-2 \xff\xfe"}'),
                        ("a lone surrogate", b'{"prompt": "DEC-2 \\ud800"}'), ("no prompt", b'{"other": 1}'),
                        ("a prompt that is not a string", b'{"prompt": 7}'), ("no input", b"")):
        proc, _ = hook(world, repo, stdin, env=unhurried_hint(world))  # the engine is asked of the lone surrogate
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
        assert group == {"hooks": [{"type": "command", "command": "tessr", "args": args, "timeout": 3}]}, group
    assert "onFailure" not in (repo / PLUGIN_HOOKS_PATH).read_text("utf-8")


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
    proc, _ = hook(world, repo, prompt_json(marker), env=unhurried_hint(world))
    assert b"DEC-3" in proc.stdout, proc.stdout
    assert world.tessr(repo, "system", "hint", marker, "--json").json()["items"][0]["address"] == "DEC-3"
    assert snapshot(world, repo) == before, "a hint changed a ref, the git index, the working tree or a record"
    found = [str(path) for path in (repo / ".git").rglob("*") if path.is_file() and b"zebra-quokka" in path.read_bytes()]
    assert found == [], f"the prompt's text was written under the git directory: {found}"


def test_ac204_the_hint_door_is_refused_every_request_but_its_own_rows(world):
    """Every row of the endpoint table but `POST /v1/hint` and `POST /v1/session`, in the table's order, sent with the
    hint's door header and the body `{}`, a path the engine does not serve, and `POST /v1/hint`'s path under another
    method: each is refused
    `E-HINT-READONLY`, nothing changes, and the engine, sent `shutdown` among them, still runs."""
    repo = door_repo(world)
    assert world.tessr(repo, "status").code == 0
    before = snapshot(world, repo)
    client = Client(repo, {DOOR_HEADER: HINT_DOOR})
    refused = [(row.method, row.path) for row in ENDPOINTS if (row.method, row.path) not in HINT_ROWS]
    assert len(refused) == len(ENDPOINTS) - len(HINT_ROWS), "the rows AC-204 names are rows of the table"
    for method, path in [*refused, UNSERVED, WRONG_METHOD["hint"]]:
        status, payload = client.request(method, path, {} if method == "POST" else None, start=False)
        code = payload.get("error", {}).get("code")
        assert (status, code) == (422, "E-HINT-READONLY"), f"{method} {path} with the hint door: {status} {payload}"
    assert snapshot(world, repo) == before, "a refused side effect changed the clone"
    assert engine_running(repo), "the hint door's shutdown was not refused"
    status, payload = client.request("POST", "/v1/hint", {"text": "DEC-2", "tree": "worktree"}, start=False)
    assert status == 200 and payload["items"][0]["address"] == "DEC-2", payload


def door_answer(monkeypatch, repo: Path, answer) -> bytes:
    """What the hook door prints in `repo` for `PROMPT` when its request comes back as `answer`, in process: the
    door's own reading of each outcome, whatever an engine would make of the prompt."""
    import io

    from tessr.doors import hint as door

    monkeypatch.chdir(repo)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(prompt_json(PROMPT))))
    monkeypatch.setattr(Client, "within", lambda self, method, path, body, deadline: answer)
    return door._answer(time.monotonic(), False, False)


def test_ac559_an_unreachable_engine_is_said_and_a_listed_refusal_names_its_first_code(world, monkeypatch):
    """At a clone, an engine no request can reach (`UNREACHABLE`: the OS refused its start, no socket, or an engine that
    does not prove its key) is said; a refusal listing several diagnostics, as a validation's, is said with the first
    one's code."""
    repo = door_repo(world)
    printed = door_answer(monkeypatch, repo, UNREACHABLE)
    assert json.loads(printed) == absent("tessr's engine for this clone cannot be reached.",
                                         "tessr: no hint, engine unreachable"), printed
    listed = {"error": [{"code": "E-CONFIG-SCHEMA", "location": "a"}, {"code": "E-CONFIG-KEY", "location": "b"}]}
    printed = door_answer(monkeypatch, repo, (422, listed))
    assert json.loads(printed) == absent("tessr refused it with E-CONFIG-SCHEMA.", "tessr: no hint, E-CONFIG-SCHEMA"), \
        printed


def test_ac203_no_line_is_printed_where_no_tessera_clone_is(world, monkeypatch):
    """At a git working tree that is no Tessera clone, no absent answer is said, late, unreachable or refused: the
    absent answer is a Tessera clone's (ADR-22.2.4)."""
    bare = world.repo("no-clone")
    write_lf(bare / "README.md", "DEC-2\n")
    world.commit_all(bare)
    for answer in (STARTING, LATE, UNREACHABLE, (422, {"error": {"code": "E-CONFIG-SOURCE"}})):
        assert door_answer(monkeypatch, bare, answer) == b"", answer


FOLDER_LINES = [
    (STARTING, "tessr's engine for this knowledge folder is starting.", "tessr: no hint, engine starting"),
    (LATE, "tessr's engine did not answer within 1 000 ms.", "tessr: no hint, engine too slow"),
    (UNREACHABLE, "tessr's engine for this knowledge folder cannot be reached.", "tessr: no hint, engine unreachable"),
    ((422, {"error": {"code": "E-KB-EMPTY"}}), "tessr refused it with E-KB-EMPTY.", "tessr: no hint, E-KB-EMPTY")]
"""Each line the hook prints over a knowledge folder when no answer comes (ADR-22.2.4, ADR-30.2.6): a folder's engine
is named as the folder's, never as a clone's."""


@pytest.mark.parametrize("answer, note, notice", FOLDER_LINES, ids=["starting", "late", "unreachable", "refused"])
def test_ac334_each_no_hint_line_over_a_knowledge_folder_names_the_folder_and_no_clone(
        monkeypatch, tmp_path, answer, note, notice):
    """Outside a clone, `TESSR_KB_DIR` naming the folder, the hook says why no hint came in the folder's words."""
    folder = tmp_path / "kb"
    folder.mkdir()
    away = tmp_path / "away"
    away.mkdir()
    monkeypatch.setenv("TESSR_KB_DIR", str(folder))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    printed = door_answer(monkeypatch, away, answer)
    assert json.loads(printed) == absent(note, notice), printed
    assert b"clone" not in printed, printed


def test_ac334_an_unreachable_engine_over_a_knowledge_folder_is_said_as_the_folders(world, tmp_path):
    """AC-334: outside a clone, `TESSR_KB_DIR` naming the folder, its engine's start refused by the OS (a directory
    where its engine log goes, under the user's cache directory), the hook prints that the folder's engine cannot be
    reached, exits 0, writes nothing to standard error, and no line it prints names a clone."""
    from tessr.kb.kbfolder import cache_dir

    folder = tmp_path / "kb"
    folder.mkdir()
    away = tmp_path / "away"
    away.mkdir()
    env = {"TESSR_KB_DIR": str(folder), "XDG_CACHE_HOME": str(tmp_path / "cache")}
    log = cache_dir(folder, env) / "engine.log"
    log.mkdir(parents=True)
    proc, _ = hook(world, away, prompt_json(PROMPT), env=env)
    assert_printed(proc, absent("tessr's engine for this knowledge folder cannot be reached.",
                                "tessr: no hint, engine unreachable"), "a folder engine's start the OS refuses")
    assert b"clone" not in proc.stdout, proc.stdout
