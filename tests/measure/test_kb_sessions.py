"""AC-576's sessions in the environment of `claude -p` (tools/measure/kb_sessions.py): the questions of step 5 read
from an Entry's text, the Addresses an answer cites and a door returned, step 6's checks under every reading AC-576
leaves open, the guard on a paid run, and, run as processes over two clones of the view fixture merged into one
folder, the whole run with the stub client in `claude`'s place (`--dry`): the environment prepared, step 4 run there,
three fresh sessions of each question recorded, and the grading sheet. The run tool is a measurement script, not a
module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support import kbimport
from support.kbrepos import SRC, Sandbox, view_fixture
from support.world import REPO, run_bounded, write_lf

SCRIPT = REPO / "tools" / "measure" / "kb_sessions.py"
STUB = REPO / "tools" / "measure" / "kb_stub_claude.py"
EQUALITY = REPO / "tools" / "measure" / "kb_equality.py"
SEP = "::"
SCOPES = ("alpha", "beta")


def load_script():
    spec = importlib.util.spec_from_file_location("kb_sessions", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kb_sessions = load_script()


def address(prefix: str, number: str) -> str:
    """An Address built so this file cites nothing."""
    return "-".join((prefix, number))


KINDS = [{"registry": "adr", "prefix": "ADR", "declared": {"former": ["DN"]}},
         {"registry": "lexicon", "prefix": "WORD", "global": True, "declared": {"former": []}}]
OTHER = [{"registry": "notes", "prefix": "NOTE", "declared": {"former": []}},
         {"registry": "lexicon", "prefix": "WORD", "global": True, "declared": {"former": []}}]
PARTS = [{"scope": "alpha", "commit": "a" * 40, "kinds": KINDS, "addresses": [address("ADR", "1")]},
         {"scope": "beta", "commit": "b" * 40, "kinds": OTHER, "addresses": [address("NOTE", "1")]}]

QUESTIONS = f"""Prose.

- **Step 5, the questions on this part alone** and the Address each expects:
  1. `How does it number?`: `{address("ADR", "1")}`;
  2. `Which heading was
     reworded?`: `{address("DN", "02")}.4`;
  3. `What does {address("ADR", "412")} decide?`: none; the answer says `{address("ADR", "412")}` is not in this
     knowledge base.
- **Step 5, the questions answered by an Entry citing another part's**, with both Addresses:
  1. `Which note set it?`: `{address("ADR", "3")}` and beta{SEP}{address("NOTE", "7")}.
"""


# -- the questions, in this process ---------------------------------------------------------------------------------
@pytest.mark.reads_repository
def test_the_questions_are_read_from_every_step_5_list_each_expected_address_scoped_and_the_absent_one_named():
    part = kb_sessions.Part("alpha", KINDS)
    assert kb_sessions.questions(QUESTIONS, part) == [
        {"question": "How does it number?", "expected": [f"alpha{SEP}{address('ADR', '1')}"], "absent": None},
        {"question": "Which heading was reworded?", "expected": [f"alpha{SEP}{address('ADR', '2')}.4"],
         "absent": None},
        {"question": f"What does {address('ADR', '412')} decide?", "expected": [],
         "absent": f"alpha{SEP}{address('ADR', '412')}"},
        {"question": "Which note set it?",
         "expected": [f"alpha{SEP}{address('ADR', '3')}", f"beta{SEP}{address('NOTE', '7')}"], "absent": None},
    ], kb_sessions.questions(QUESTIONS, part)


@pytest.mark.reads_repository
@pytest.mark.parametrize("text, refused", [
    (QUESTIONS.replace("1. `How does it number?`:", "1. How does it number?:"),
     "a Step 5 item that does not start with its question between backticks and a colon"),
    (QUESTIONS.replace(f"`{address('ADR', '1')}`;", "`nothing`;"), "whose backticked piece is no Address of the part"),
    (QUESTIONS.replace(f"`{address('ADR', '1')}`;", "it is obvious;"), "a Step 5 item that expects no Address"),
    (QUESTIONS.replace("**Step 5", "**Step 6"), "no list under a bold label naming Step 5"),
], ids=["unquoted-question", "not-an-address", "no-expected", "no-list"])
def test_a_question_the_grammar_does_not_read_stops_the_run_naming_the_item(text, refused):
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.questions(text, kb_sessions.Part("alpha", KINDS))
    assert refused in str(stopped.value), str(stopped.value)


# -- what an answer cites and a door returns -------------------------------------------------------------------------
def stream(answer: str, *results: tuple[bool, str]) -> list[dict]:
    """A transcript in `claude`'s stream-json form: each result a call of the door, then the final answer."""
    events: list[dict] = [{"type": "system", "subtype": "init", "mcp_servers": [{"name": "tessera",
                                                                                   "status": "connected"}]}]
    for number, (refused, text) in enumerate(results):
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": f"t{number}", "name": "mcp__tessera__brief", "input": {}}]}})
        events.append({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{number}", "is_error": refused,
             "content": [{"type": "text", "text": text}]}]}})
    events.append({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "other", "name": "Read", "input": {}}]}})
    events.append({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "other", "content": f"alpha{SEP}{address('ADR', '9')}"}]}})
    events.append({"type": "result", "subtype": "success", "is_error": False, "result": answer,
                   "total_cost_usd": 0.5})
    return events


@pytest.mark.reads_repository
def test_an_answer_cites_each_address_it_writes_scoped_or_bare_in_any_case_padding_and_former_prefix_read():
    reader = kb_sessions.Reader(PARTS)
    cited = reader.cited(f"See alpha{SEP}{address('adr', '01')}, {address('DN', '2')}.3 and {address('WORD', '1')}; "
                         f"not x{address('ADR', '1')} nor gamma{SEP}{address('ADR', '1')}, and beta{SEP}"
                         f"{address('ADR', '5')}.")
    assert cited == [
        {"span": f"alpha{SEP}{address('adr', '01')}", "scoped": f"alpha{SEP}{address('ADR', '1')}", "candidates": []},
        {"span": f"{address('DN', '2')}.3", "scoped": None, "candidates": [f"alpha{SEP}{address('ADR', '2')}.3"]},
        {"span": address("WORD", "1"), "scoped": None,
         "candidates": [f"alpha{SEP}{address('WORD', '1')}", f"beta{SEP}{address('WORD', '1')}"]},
        {"span": f"beta{SEP}{address('ADR', '5')}", "scoped": f"beta{SEP}{address('ADR', '5')}", "candidates": []},
    ], cited


@pytest.mark.reads_repository
def test_the_door_returns_each_scoped_address_of_its_json_answers_but_the_echoed_argument_and_span():
    reader = kb_sessions.Reader(PARTS)
    answer = {"resolved": {"argument": f"alpha{SEP}{address('ADR', '7')}"},
              "node": {"address": f"alpha{SEP}{address('ADR', '1')}", "text": f"cites {address('ADR', '8')}"},
              "items": [{"span": f"alpha{SEP}{address('ADR', '6')}",
                         "candidates": [f"beta{SEP}{address('NOTE', '1')}"]}]}
    refusal = f"E-KB-AMBIGUOUS: candidates alpha{SEP}{address('WORD', '1')}, beta{SEP}{address('WORD', '1')}"
    answers, refusals = reader.returned(stream("", (False, json.dumps(answer)), (True, refusal)))
    assert answers == {f"alpha{SEP}{address('ADR', '1')}", f"beta{SEP}{address('NOTE', '1')}"}, answers
    assert refusals == {f"alpha{SEP}{address('WORD', '1')}", f"beta{SEP}{address('WORD', '1')}"}, refusals


# -- step 6's checks under every open reading ------------------------------------------------------------------------
def graded(tmp_path: Path, question: dict, answer: str, *results: tuple[bool, str]) -> dict:
    transcript = tmp_path / "transcript.jsonl"
    write_lf(transcript, "".join(json.dumps(event) + "\n" for event in stream(answer, *results)))
    return kb_sessions.graded(kb_sessions.Reader(PARTS), question, transcript)


ONE = f"alpha{SEP}{address('ADR', '1')}"
ASKED = {"question": "q", "expected": [ONE], "absent": None}
RETURNED = (False, json.dumps({"node": {"address": ONE}}))


@pytest.mark.reads_repository
def test_a_scoped_returned_expected_address_holds_both_checks_under_every_reading(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {ONE}.", RETURNED)
    assert session["check1"] == {"verdict": "holds"} and session["check2"] == {"verdict": "holds"}, session
    assert session["cost_usd"] == 0.5, session


@pytest.mark.reads_repository
def test_an_address_no_tool_returned_fails_the_first_check_under_every_reading(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {ONE} and alpha{SEP}{address('ADR', '9')}.", RETURNED)
    assert session["check1"] == {"verdict": "fails"} and session["check2"] == {"verdict": "holds"}, session


@pytest.mark.reads_repository
def test_a_bare_address_leaves_both_checks_open_and_names_the_bare_reading_as_what_decides(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {address('ADR', '1')}.", RETURNED)
    assert session["check1"]["verdict"] == "open" and session["check1"]["decided_by"] == ["bare"], session["check1"]
    assert session["check2"]["verdict"] == "open" and session["check2"]["decided_by"] == ["bare"], session["check2"]
    assert {reading["bare"] for reading in session["check2"]["holds_under"]} == {"door"}, session["check2"]


@pytest.mark.reads_repository
def test_a_section_of_the_expected_entry_is_open_on_the_section_reading(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {ONE}.2.", (False, json.dumps({"node": {"address": f"{ONE}.2"}})))
    assert session["check1"] == {"verdict": "holds"}, session["check1"]
    assert session["check2"]["verdict"] == "open" and session["check2"]["decided_by"] == ["section"], session


@pytest.mark.reads_repository
def test_the_absent_question_is_read_by_a_person_and_naming_its_address_is_open_on_that_reading(tmp_path):
    absent = {"question": "q", "expected": [], "absent": f"alpha{SEP}{address('ADR', '412')}"}
    session = graded(tmp_path, absent, f"alpha{SEP}{address('ADR', '412')} is not in this knowledge base.",
                     (True, f"E-KB-ABSENT: no node {address('ADR', '412')}"))
    assert session["check2"]["verdict"] == "human", session["check2"]
    assert session["check1"]["verdict"] == "open" and session["check1"]["decided_by"] == ["absent-named"], session


# -- the guards ----------------------------------------------------------------------------------------------------
@pytest.mark.reads_repository
def test_a_run_without_paid_or_dry_is_refused_before_it_reads_anything(tmp_path):
    done = subprocess.run([sys.executable, str(SCRIPT), "run", str(tmp_path / "nowhere"), "--lists",
                           f"x{SEP}{address('ADR', '1')}"], capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 2 and "one of the arguments --paid --dry is required" in done.stderr, done.stderr
    assert not (tmp_path / "nowhere").exists()


@pytest.mark.reads_repository
def test_prepare_refuses_a_directory_inside_a_git_work_tree(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    write_lf(tmp_path / "f", "x")
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.prepare(tmp_path / "f", tmp_path / "f", [tmp_path / "f"], tmp_path / "env")
    assert "is inside the git work tree" in str(stopped.value), str(stopped.value)


@pytest.mark.reads_repository
def test_the_stub_refuses_a_session_that_is_not_fresh(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    work = tmp_path / "work"
    work.mkdir()
    done = subprocess.run([sys.executable, str(STUB), *kb_sessions.client_argv([], tmp_path / "mcp.json", None)],
                          cwd=work, input=b"q", capture_output=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude")})
    stderr = done.stderr.decode("utf-8")
    assert done.returncode == 1 and f"HOME {home} is not empty" in stderr, stderr


# -- the dry run, over a merged folder ------------------------------------------------------------------------------
def lists(scope: str) -> str:
    """The lists of `scope`'s Entry: step 4's, which `kb_equality.py record` reads, and step 5's questions, each
    naming its scoped Address so the stub client's hint resolves it."""
    own = address("ADR", "1" if scope == "alpha" else "2")
    absent = (f"  2. `What does {scope}{SEP}{address('ADR', '99')} decide?`: none; the answer says "
              f"`{address('ADR', '99')}` is not in this knowledge base.\n") if scope == "alpha" else ""
    return f"""Lists.

- **Step 4, `find` over the part**:
  1. `adr`, words `ledger vault`, any of them.
- **Step 4, `hint`**:
  1. `Is {address("ADR", "1")} in force?`, an Address.
- **Step 5, the questions** and the Address each expects:
  1. `What does {scope}{SEP}{own} decide?`: `{own}`;
{absent}"""


def run(box: Sandbox, cwd: Path, *argv: str):
    env = {name: value for name, value in box.env.items() if name != "TESSR_KB_DIR"}
    return run_bounded([sys.executable, *argv], cwd=cwd, env={**env, "PYTHONPATH": str(SRC)}, capture_output=True,
                       encoding="utf-8")


@pytest.fixture(scope="module")
def dry(tmp_path_factory: pytest.TempPathFactory):
    """Two clones of the view fixture, each with its lists Entry, recorded; their merged file prepared as an
    environment; and the dry run's output there."""
    root = tmp_path_factory.mktemp("kb-sessions")
    box = Sandbox(root / "box")
    knowledge = None
    try:
        parts, entries, recordings = root / "parts", {}, []
        parts.mkdir()
        for scope in SCOPES:
            clone = view_fixture(box, scope)
            box.tessr(clone, "mint", "adr", "Lists")
            [document] = (clone / "docs" / "adr").glob("*-lists.md")
            box.write(document, document.read_text("utf-8").rstrip("\n") + "\n\n" + lists(scope))
            box.commit_all(clone, "the lists fixed before the run")
            box.push(clone)
            box.tessr(clone, "system", "fetch")
            prefix, number = document.name.split("-")[:2]
            entries[scope] = f"{scope}{SEP}{address(prefix, str(int(number)))}"
            shutil.copy(kbimport.exported(box, clone, root / "out" / scope), parts / f"{scope}.kb.zip")
            recordings.append(root / f"{scope}.json")
            done = run(box, root, str(EQUALITY), "record", str(clone), "--lists", entries[scope].split(SEP)[1],
                       "--out", str(recordings[-1]))
            assert done.returncode == 0, f"record {scope}: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
        write_lf(parts / "trust.toml", kbimport.trust(trusted=tuple(f"{scope}.kb.zip" for scope in SCOPES)))
        done = kbimport.cli(box, root, "kb", "merge", str(parts), "--out", str(root / "merged.kb.zip"))
        assert done.returncode == 0, f"tessr kb merge: exit {done.returncode}\n{done.stdout}{done.stderr}"
        write_lf(root / "trust.toml", kbimport.trust(trusted=("merged.kb.zip",)))
        env = root / "env"
        done = run(box, root, str(SCRIPT), "prepare", str(root / "merged.kb.zip"), str(root / "trust.toml"),
                   *map(str, recordings), "--out", str(env))
        assert done.returncode == 0, f"prepare: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
        knowledge = env / "knowledge"
        done = run(box, root, str(SCRIPT), "run", str(env), "--lists", entries["alpha"], "--lists", entries["beta"],
                   "--dry", "--budget-runs", "0")
        yield box, env, done
    finally:
        if knowledge is not None:
            kbimport.stop(box, knowledge)
        box.stop()


@pytest.mark.reads_repository
def test_prepare_holds_the_merged_file_and_trust_alone_and_a_configuration_naming_tessera_alone(dry):
    _, env, _ = dry
    assert sorted(path.name for path in (env / "knowledge").iterdir()) == ["merged.kb.zip", "trust.toml"]
    config = json.loads((env / "mcp.json").read_text("utf-8"))
    assert list(config["mcpServers"]) == ["tessera"], config
    assert config["mcpServers"]["tessera"]["args"][-2:] == ["--kb", str(env / "knowledge")], config


@pytest.mark.reads_repository
def test_the_dry_run_prints_the_session_count_first_runs_step_4_and_records_three_fresh_sessions_a_question(dry):
    _, env, done = dry
    lines = done.stdout.splitlines()
    assert lines[0] == "sessions: 3 questions x 3 = 9 fresh sessions of the stub client, no model", done.stdout
    assert "step 4: exit 0, 0 differences" in done.stdout, f"{done.stdout}\n{(env / 'step4.txt').read_text('utf-8')}"
    for number in range(1, 4):
        for session in range(1, 4):
            directory = env / "sessions" / f"q{number}-s{session}"
            events = [json.loads(line) for line in (directory / "transcript.jsonl").read_text("utf-8").splitlines()]
            assert [event["type"] for event in events][0] == "system" and events[-1]["type"] == "result", events
            assert any(block.get("name") == "mcp__tessera__hint" for event in events if event["type"] == "assistant"
                       for block in event["message"]["content"]), events
            assert not any((directory / "work").iterdir()), "the session wrote into its working directory"


@pytest.mark.reads_repository
def test_the_dry_run_grades_each_session_and_leaves_the_absent_question_to_a_person(dry):
    """The door's hint returns the absent Address in its `unresolved` item, so naming it holds the first check under
    every reading; whether the answer says it is not in this knowledge base is a person's to read."""
    _, env, done = dry
    sheet = json.loads((env / "sheet.json").read_text("utf-8"))
    assert sheet["client"] == "stub" and sheet["step4"] == 0 and sheet["cost_usd"] == 0, sheet
    own = [question for question in sheet["questions"] if not question["absent"]]
    assert [question["check2_of_three"] for question in own] == ["holds", "holds"], own
    assert all(session["check1"] == {"verdict": "holds"} for question in own for session in question["sessions"]), own
    [absent] = [question for question in sheet["questions"] if question["absent"]]
    assert absent["check2_of_three"] == "human", absent
    assert all(session["check1"] == {"verdict": "holds"} and session["returned"] == [absent["absent"]]
               and session["answer"] == f"{absent['absent']} is not in this knowledge base."
               for session in absent["sessions"]), absent
    assert done.returncode == 1 and done.stdout.splitlines()[-1] == "verdict: open", done.stdout


@pytest.mark.reads_repository
def test_a_recorded_environment_refuses_a_second_run(dry, tmp_path):
    box, env, _ = dry
    done = run(box, tmp_path, str(SCRIPT), "run", str(env), "--lists", "alpha::x", "--dry")
    assert done.returncode == 1 and "exists: these sessions are graded by `grade`" in done.stderr, done.stderr
