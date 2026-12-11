"""AC-551: the Prompt hint offers a declared name for a prose word the repository never writes, one edit
from it (ADR-22.2.2). The fixture is a repository in local mode whose project name is `widget`, with the directory
Registry `doc` (`DOC`), whose `DOC-1` writes "The ledges hold nothing.", and a Global registry over `docs/lexicon.md`
(`LEX`) declaring `Address`, `Ledger`, `Label`, `Debt` and `Widget`, `LEX-1` to `LEX-5` in file order. Each prompt is
sent to `tessr system hint - --json`, a complete answer, and to the hook door (`support.hint`). Neither prefix is one
this repository declares, so this file cites nothing by them."""

from __future__ import annotations

from pathlib import Path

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
NAMES = ("Address", "Ledger", "Label", "Debt", "Widget", "Derived index")
"""`LEX-1` to `LEX-5`, in file order, then `Derived index` (`LEX-6`), whose second token is the one misspelt."""
ADRESS = "or the adress is resolved automatically?"


def misspellings_repo(world: World) -> Path:
    """The fixture, every name bound in file order by the Global ledger's creation."""
    rows = "".join(f"| {name} | A meaning. |\n" for name in NAMES)
    repo = local_repo_with(world, {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nThe ledges hold nothing.\n",
                                   "docs/lexicon.md": f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n{rows}"},
                           registries=REGISTRIES, adopt=("docs/doc",), name="misspellings")
    for number, name in enumerate(NAMES, start=1):
        bound = world.tessr(repo, "brief", name, "--json")
        assert bound.code == 0 and bound.json()["resolved"]["address"] == f"LEX-{number}", (name, bound.out, bound.err)
    return repo


def items(world: World, repo: Path, prompt: str) -> list[tuple[str, str, str, str]]:
    """Each item of `tessr system hint - --json` for `prompt`, a complete answer: its Address, class, span and why."""
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {prompt!r}: exit {result.code}\n{result}"
    answer = result.json()
    assert answer["partial"] is False, f"{prompt!r}: the title table is not complete: {answer}"
    return [(item["address"], item["class"], item["span"], item["why"]) for item in answer["items"]]


def near(address: str, span: str) -> tuple[str, str, str, str]:
    return address, "near", span, f'did you mean, for "{span}"'


def test_a_word_one_edit_from_a_name_that_the_repository_never_writes(world):
    """AC-551: "adress" (a code point deleted), "ledgr" (one deleted) and "lable" (two swapped) are each
    offered their name as a near item, `did you mean, for "<word>"`; the notice shows it as a near miss."""
    repo = misspellings_repo(world)
    assert items(world, repo, ADRESS) == [near("LEX-1", "adress")]
    assert hook_answer(world, repo, ADRESS)["systemMessage"] == 'tessr: did you mean "Address" (for "adress")'
    assert items(world, repo, "where is the ledgr kept") == [near("LEX-2", "ledgr")]
    assert items(world, repo, "print the lable") == [near("LEX-3", "lable")]
    assert items(world, repo, "adress") == [near("LEX-1", "adress")], "a prompt of one word is read too"


def test_a_word_the_repository_writes_is_a_word(world):
    """AC-551: "the ledges" prints nothing, since `DOC-1` writes "ledges"; through the hook too."""
    repo = misspellings_repo(world)
    assert items(world, repo, "the ledges") == []
    assert hook_printed(world, repo, "the ledges") == ""


def test_the_first_code_point_stays_and_five_code_points_at_least(world):
    """AC-551: "an edger" (another first code point), "the debit" (`Debt` has 4 code points), "the adres"
    (two edits from `address`) and "the widgte" (the project's own Entry) print nothing; so do "the labl" (4 code
    points, one edit from `label`) and "the lebal" (two edits, of `label`'s length)."""
    repo = misspellings_repo(world)
    for prompt in ("an edger", "the debit", "the adres", "the widgte", "the labl", "the lebal"):
        assert items(world, repo, prompt) == [], prompt


def test_prose_only(world):
    """AC-551: a fenced block holding `adress = 1`, an indented code block holding it, and a code span
    `adress_line` print nothing; the same word beside the fence, in prose, is offered."""
    repo = misspellings_repo(world)
    long_span = "set `" + "x " * 40 + "adress`"
    assert len(long_span.encode("utf-8")) > 64 + 6, "a code span past the 64 bytes the near class reads as a span"
    for prompt in ("```\nadress = 1\n```\n", "set `adress_line`", "set `the adress`", "Run:\n\n    adress = 1\n",
                   long_span):
        assert items(world, repo, prompt) == [], prompt
    assert items(world, repo, "```\nx = 1\n```\nand the adress\n") == [near("LEX-1", "adress")]


def test_after_every_other_class_one_item_per_address(world):
    """AC-551: `Explain "Ledgr" and the adress` answers the quoted span's near item, then the misspelling;
    "the address and the adress" answers `LEX-1` once, of class `name`."""
    repo = misspellings_repo(world)
    assert items(world, repo, 'Explain "Ledgr" and the adress') == [near("LEX-2", "Ledgr"), near("LEX-1", "adress")]
    assert items(world, repo, "the address and the adress") == [("LEX-1", "name", "address", 'name "address"')]
    assert items(world, repo, "the ledgr and the adress") == [near("LEX-2", "ledgr"), near("LEX-1", "adress")], \
        "misspellings in prompt order"
    assert items(world, repo, 'say "the ledgr is" here') == [], "a word inside a quoted span the near class read"


def test_a_misspelt_later_token_of_a_name(world):
    """AC-551 on `Derived index` (LEX-6): "the derived indexx" is offered with the name's two words as its
    span; "indexx derived", the name's first token after the misspelt one, is nothing."""
    repo = misspellings_repo(world)
    assert items(world, repo, "the derived indexx") == [near("LEX-6", "derived indexx")]
    assert items(world, repo, "indexx derived") == []
