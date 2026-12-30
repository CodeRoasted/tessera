"""AC-draft-ba1fe3-3: a contract broken in the command itself, before or after the engine answers, is refused as a defect of
tessr, and gives the Prompt hint nothing to say. One broken under `foundation` or `citations` in the engine is refused so too."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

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
FOLLOWED = ("import tessr.citations.identity as _i; _i.follow.__deal_contract.func = "
            "lambda *_: _i.Lineage(True, 'DEC-1.9', 'Nowhere')")


def repo(world):
    text = "# DEC-1 — One\n\n## 1. First\n\nThe text.\n\n## 2. Second\n\nMore, after DEC-1.1-first.\n"
    return local_repo_with(world, {"docs/dec/DEC-1.md": text}, registries=REGISTRIES, adopt=("docs/dec",))


def planted(world, clone, source: str, engine: bool) -> None:
    ok(world.tessr(clone, "system", "engine", "stop"), "engine stop")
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
    planted(world, clone, SHOWN, engine=True)
    refused_once(world.tessr(clone, "brief", "DEC-9"), SENTENCE)


def test_a_citation_that_the_judge_follows_nowhere_breaks_its_contract(world):
    clone = repo(world)
    text = (clone / "docs/dec/DEC-1.md").read_text("utf-8")
    write_lf(clone / "docs/dec/DEC-1.md", text.replace("1. First", "1. Start"))
    planted(world, clone, FOLLOWED, engine=True)
    refused_once(world.tessr(clone, "check"), "a section that is followed stands in the last table")


def test_an_act_that_was_done_before_the_contract_broke_is_told_with_its_numbers(world):
    # refs: AC-draft-ba1fe3-3
    clone = repo(world)
    planted(world, clone, "import tessr.doors.cli as _c; from tessr.foundation import deal as _d; "
                          "_c._text = _d.post(lambda result: False, message='planted')(_c._text)", engine=False)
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
