"""AC-draft-ba1fe3-3: a contract broken in the command itself, before or after the engine answers, is refused as a defect of
tessr, and gives the Prompt hint nothing to say. One broken under `foundation` or `citations` in the engine is refused so too."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import pytest

from support import question
from support.drafted import drafted_fixture
from support.exchanged import ADOPTING
from support.view import ok
from support.world import local_repo_with, write_lf, write_sitecustomize
from tessr.foundation import deal
from tessr.foundation.errors import visible

REGISTRIES = """schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
SENTENCE = "a line holds no character that a terminal obeys"
IN = """
import sys as _sys
if ("tessr.engine.engine" in _sys.orig_argv) is {engine}:
    {source}
"""
SHOWN = "import tessr.foundation.errors as _e; _e.visible.__deal_contract.func = lambda text, lines=False: '\\x1b' + text"
ANSWERED = SHOWN + " if 'starts git' not in text else text"
"""`SHOWN`, but for the line that an engine on Windows logs as it starts: the engine then serves, and stops."""
PRINTED = ("import tessr.doors.cli as _c; from tessr.foundation import deal as _d; "
           "_c._text = _d.post(lambda result: False, message='planted')(_c._text)")
FOLLOWED = ("import tessr.citations.identity as _i; _i.follow.__deal_contract.func = "
            "lambda *_: _i.Lineage(True, 'DEC-1.9', 'Nowhere')")


def repo(world):
    text = "# DEC-1 — One\n\n## 1. First\n\nThe text.\n\n## 2. Second\n\nMore, after DEC-1.1-first.\n"
    return local_repo_with(world, {"docs/dec/DEC-1.md": text}, registries=REGISTRIES, adopt=("docs/dec",))


def planted(world, clone, source: str, engine: bool) -> None:
    """The fault `source` in each process that starts next: an engine whose start was in flight would serve without it."""
    world.stop_all()
    write_sitecustomize(world.root / "engine-starts-shim", IN.format(engine=engine, source=source))


def refused_once(answer, sentence: str) -> None:
    said = answer.out + answer.err
    assert answer.code == 2 and answer.err.count("error[E-ENGINE-INTERNAL]") == 1, (answer.code, said)
    assert sentence in answer.err, said


@pytest.mark.parametrize("text, lines", [("a\x1bb", False), ("a\nb", False), ("a\rb\n", True), ("\u202e", True)])
def test_a_line_that_shows_what_a_terminal_obeys_breaks_the_contract(monkeypatch, text, lines):
    # refs: AC-draft-ba1fe3-3
    monkeypatch.setattr(getattr(visible, "__deal_contract"), "func", lambda text, lines=False: text)
    with pytest.raises(deal.ContractError) as broken:
        visible(text, lines=lines)
    assert broken.value.message == SENTENCE


def test_a_text_of_lines_keeps_its_ends_and_its_tabs():
    # refs: AC-draft-ba1fe3-3
    assert visible("a\tb\r\nc\n\x1b\r", lines=True) == "a\tb\r\nc\n\\x1b\r"


def test_a_contract_broken_in_the_command_alone_is_a_defect_of_tessr(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, SHOWN, engine=False)
    refused = world.tessr(clone, "brief", "DEC-9")
    refused_once(refused, SENTENCE)
    assert "Traceback" not in refused.out + refused.err
    assert "a contract broken in tessr." in refused.err, refused.err
    early = world.tessr(clone, "frob")
    refused_once(early, SENTENCE)
    asked = world.tessr(clone, "brief", "DEC-9", "--json")
    assert asked.code in (1, 2) and json.loads(asked.out)["error"], (asked.code, asked.out, asked.err)


def test_a_contract_broken_in_the_prompt_hint_gives_no_hint(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, "import tessr.doors.hint as _h; from tessr.foundation import deal as _d; "
                          "_h._answer = _d.post(lambda result: False, message='broken')(_h._answer)", engine=False)
    said = subprocess.run([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code"], cwd=clone, env=world.variables(None),
                          input=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "DEC-1"}).encode(), capture_output=True,
                          timeout=120)
    assert (said.returncode, said.stdout, said.stderr) == (0, b"", b"")


def test_a_contract_broken_in_the_engine_is_a_defect_of_tessr(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, ANSWERED, engine=True)
    refused_once(world.tessr(clone, "brief", "DEC-9"), SENTENCE)
    ok(world.tessr(clone, "system", "engine", "stop"), "its last line of the log breaks the contract too")


def test_a_citation_that_the_judge_follows_nowhere_breaks_its_contract(world):
    clone = repo(world)
    text = (clone / "docs/dec/DEC-1.md").read_text("utf-8")
    write_lf(clone / "docs/dec/DEC-1.md", text.replace("1. First", "1. Start"))
    planted(world, clone, FOLLOWED, engine=True)
    refused_once(world.tessr(clone, "check"), "a section that is followed stands in the last table")


def test_an_act_that_was_done_before_the_contract_broke_is_told_with_its_numbers(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, PRINTED, engine=False)
    told = world.tessr(clone, "mint", "dec", "Two", "--also", "Three")
    refused_once(told, "planted; mint was done, for DEC-2, DEC-3")
    assert "do not run again an act that was done" in told.err
    assert (clone / "docs/dec/DEC-3.md").is_file()
    refused_once(world.tessr(clone, "status"), "planted; the engine had answered no act")
    planted(world, clone, "from tessr.engine.service import Service as _s; from tessr.foundation import deal as _d; "
                          "_s.coordinate_read = _d.post(lambda result: False, message='planted')(_s.coordinate_read)", engine=True)
    after = world.tessr(clone, "mint", "dec", "Four")
    refused_once(after, "planted")
    assert "a failure after mint completed (its effect happened" in after.err, after.err


def test_after_each_kind_of_act_the_command_tells_whether_it_was_done_and_for_which_numbers(world):
    # refs: AC-draft-ba1fe3-3
    remote, a = drafted_fixture(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n")
    planted(world, a, SHOWN, engine=False)
    refused_once(world.tessr(a, "adopt", "docs/decisions/later.md", "--plan"), "the engine had answered no act")
    refused_once(world.tessr(a, "adopt", "docs/decisions/none.md"), "the engine refused adopt, E-ADOPT-MISSING")
    refused_once(world.tessr(a, "adopt", "docs/decisions/later.md"), "adopt was done, for DEC-6")
    planted(world, a, "pass", engine=False)
    world.commit_all(a, "adopted")
    world.git(a, "checkout", "-q", "-b", "drafting")
    ok(world.tessr(a, "draft", "start"), "draft start")
    for act in (("mint", "decisions", "One"), ("mint", "decisions", "Two"), ("mint", "lexicon", "Hedge")):
        ok(world.tessr(a, *act), " ".join(act))
    world.commit_all(a, "drafts")
    digest = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()["sync"]["digest"]
    planted(world, a, SHOWN, engine=False)
    told = world.tessr(a, "draft", "stop", "--digest", digest)
    refused_once(told, "stop was done, for ")
    assert set(re.findall(r"\b(?:DEC|LEX)-\d+", told.err)) == {"DEC-7", "DEC-8", "LEX-3"}, told.err


def test_a_question_of_init_is_not_told_as_an_init_that_was_done(world, monkeypatch):
    # refs: AC-draft-ba1fe3-3
    clone = world.repo("fresh")
    (clone / "docs/adr").mkdir(parents=True)
    write_lf(clone / "docs/adr/001-a.md", "# One\n")
    world.commit_all(clone, "a document")
    monkeypatch.setattr(question, "CONSOLE", question.CONSOLE + "    " + SHOWN + "\n")
    told = question.at_a_console(world, clone, "init")
    refused_once(told, SENTENCE)
    assert not (clone / ".tessera/registries.toml").exists()
    assert "init was done" not in told.err, told.err


def test_an_act_is_told_by_the_command_that_was_typed_and_the_hook_s_as_an_adoption(world):
    # refs: AC-draft-ba1fe3-3
    clone = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, registries=REGISTRIES + ADOPTING, adopt=("docs/dec",))
    planted(world, clone, PRINTED, engine=False)
    refused_once(world.tessr(clone, "setup", "agents"), "; setup agents was done")
    write_lf(clone / "docs/dec/later.md", "# Later\n")
    world.git(clone, "add", "docs/dec/later.md")
    refused_once(world.tessr(clone, "system", "pre-commit"), "; adopt was done, for DEC-2")


def test_a_ledger_s_question_is_told_as_the_refusal_it_comes_with(world, monkeypatch):
    # refs: AC-draft-ba1fe3-3
    clone = world.repo("waiting", started=False)
    world.write_config(clone, REGISTRIES, remote="")
    (clone / "docs/dec").mkdir(parents=True)
    write_lf(clone / "docs/dec/DEC-1.md", "# DEC-1 — One\n")
    world.commit_all(clone, "configuration")
    monkeypatch.setattr(question, "CONSOLE", question.CONSOLE + "    " + SHOWN + "\n")
    for command in (("setup", "converge"), ("init",)):
        told = question.at_a_console(world, clone, *command)
        refused_once(told, f"; the engine refused {' '.join(command)}, E-ALLOC-ABSENT")
    assert world.remote_refs(clone) == {}


def test_an_engine_whose_first_line_of_the_log_breaks_the_contract_starts(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, SHOWN + "; import tessr.foundation.gitio as _g; _g.look_behind_launcher = lambda report: report('first')",
            engine=True)
    refused_once(world.tessr(clone, "brief", "DEC-9"), SENTENCE)
    ok(world.tessr(clone, "system", "engine", "stop"), "engine stop")
    assert ": \x1bfirst" in (clone / ".git/tessera/engine.log").read_text("utf-8")


@pytest.mark.xfail(strict=True, reason="the hook's request is told as an adoption that was done, where it adopted nothing")
def test_a_commit_hook_that_adopts_nothing_tells_no_adoption(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, PRINTED, engine=False)
    refused_once(world.tessr(clone, "system", "pre-commit"), "planted; the engine had answered no act")


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="this account writes in every folder")
@pytest.mark.xfail(strict=True, reason="a mint refused once its number is given is told as refused, and its number is not")
def test_a_number_given_to_a_file_that_could_not_be_written_is_named(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, SHOWN, engine=False)
    (clone / "docs/dec").chmod(0o555)
    try:
        told = world.tessr(clone, "mint", "dec", "Two")
    finally:
        (clone / "docs/dec").chmod(0o755)
    refused_once(told, "E-MINT-WRITE")
    assert "DEC-2" in told.err, told.err
