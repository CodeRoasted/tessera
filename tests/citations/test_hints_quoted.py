"""AC-draft-6377ee-1: the Prompt hint offers a declared name for a quoted or code span only when the span misspells it
(ADR-22.2.3). The fixture is a repository in local mode whose project name is `widget`, with the directory Registry
`doc` (`DOC`), whose one Entry `DOC-1`, titled `Notes`, writes "The ledges hold nothing.", and a Global registry over
`docs/lexicon.md` (`LEX`) declaring `Address`, `Ledger`, `Label`, `Widget`, `Tasks` and `Derived column`, `LEX-1` to
`LEX-6` in file order. Each prompt is sent to `tessr system hint - --json`, a complete answer, and to the hook door
(`support.hint`). Neither prefix is one this repository declares, so this file cites nothing by them."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.hint import hook_answer, hook_printed
from support.world import World, local_repo_with

REGISTRIES = """\
schema = 14

[project]
name = "widget"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
NAMES = ("Address", "Ledger", "Label", "Widget", "Tasks", "Derived column")
SILENT = ('"thanks"', '"Thanks"', 'he said "thanks" and left', '"talks"', '"lable"', '"ledges"', '"hedger"',
          '"adrees"', '"derived"', '"Notes"', '"the adress"', "`adress_line`", 'say "the ledgre is" here', '"Widgte"')
"""The prompts that print nothing, each for the reason the criterion gives."""


@pytest.fixture
def repo(world: World) -> Path:
    """The fixture, every name bound in file order by the Global ledger's creation."""
    rows = "".join(f"| {name} | A meaning. |\n" for name in NAMES)
    built = local_repo_with(world, {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nThe ledges hold nothing.\n",
                                    "docs/lexicon.md": f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n{rows}"},
                            registries=REGISTRIES, adopt=("docs/doc",), name="quoted")
    for number, name in enumerate(NAMES, start=1):
        bound = world.tessr(built, "brief", name, "--json")
        assert bound.code == 0 and bound.json()["resolved"]["address"] == f"LEX-{number}", (name, bound.out, bound.err)
    return built


def items(world: World, repo: Path, prompt: str) -> list[tuple[str, str, str, str]]:
    """Each item of `tessr system hint - --json` for `prompt`, a complete answer: its Address, class, span and why."""
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {prompt!r}: exit {result.code}\n{result}"
    answer = result.json()
    assert answer["partial"] is False, f"{prompt!r}: the title table is not complete: {answer}"
    return [(item["address"], item["class"], item["span"], item["why"]) for item in answer["items"]]


def near(address: str, span: str) -> tuple[str, str, str, str]:
    return address, "near", span, f'did you mean, for "{span}"'


def test_ac558_a_span_that_misspells_a_name_is_offered_it(world, repo):
    assert items(world, repo, "`adress`") == [near("LEX-1", "adress")]
    assert hook_answer(world, repo, "`adress`")["systemMessage"] == 'tessr: did you mean "Address" (for "adress")'
    for span in ("Ledgre", "Ledgr"):
        assert items(world, repo, f'"{span}"') == [near("LEX-2", span)], f"{span}: the word of 5 code points is read"
    for span in ("derived colum", "Derived Colum"):
        assert items(world, repo, f'"{span}"') == [near("LEX-6", span)], span


@pytest.mark.parametrize("prompt", SILENT)
def test_ac558_an_ordinary_quoted_word_is_offered_nothing(world, repo, prompt):
    assert items(world, repo, prompt) == [], prompt
    assert hook_printed(world, repo, prompt) == "", prompt


def test_ac558_an_address_shaped_span_is_read_as_before(world, repo):
    for prompt in ('"DOC-10"', "`DOC-10`"):
        assert [(address, kind, why) for address, kind, _, why in items(world, repo, prompt)] == [
            ("DOC-1", "near", 'did you mean, for "DOC-10"')], prompt


def test_ac558_the_name_class_first_and_in_order_with_the_other_near_items(world, repo):
    assert [(address, kind) for address, kind, _, _ in items(world, repo, '"ledgers"')] == [("LEX-2", "name")]
    assert items(world, repo, 'Explain "Ledgr" and the adress') == [near("LEX-2", "Ledgr"), near("LEX-1", "adress")]


def test_ac558_a_refused_brief_still_suggests(world, repo):
    result = world.tessr(repo, "brief", "thanks")
    assert result.code == 1 and "E-BRIEF-TERM" in result.err and "did you mean: tessr brief Tasks" in result.err, \
        result


def test_the_misspelt_word_stands_where_the_names_token_stands(world, repo):
    """ADR-22.2.3: the span's tokens are the name's in order, each as written but the misspelt one, so `"colum
    derived"`, the words of `Derived column` swapped, and `"other colum"`, its misspelt word in place beside another
    word, are offered nothing."""
    assert items(world, repo, '"colum derived"') == []
    assert items(world, repo, '"other colum"') == []
