"""AC-550: the Prompt hint's name class matches a declared name written in its plural (ADR-22.2.2). The
fixture is a repository in local mode whose project name is `widget`, with the directory Registry `doc` (`DOC`) and a
Global registry over `docs/lexicon.md` (`LEX`) declaring `Ledger`, `Entry`, `Provisional id`, `RAG` and `Widget`,
`LEX-1` to `LEX-5` in file order. Each prompt is sent to `tessr system hint - --json`, a complete answer. Neither prefix
is one this repository declares, so this file cites nothing by them."""

from __future__ import annotations

from pathlib import Path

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
NAMES = ("Ledger", "Entry", "Provisional id", "RAG", "Widget", "Pass")
"""`LEX-1` to `LEX-5`, in file order, then `Pass` (`LEX-6`), a token of exactly 4 code points."""


def plurals_repo(world: World, document: str = "# DOC-1 — Install\n\nRun the installer.\n") -> Path:
    """The fixture, `DOC-1` holding `document`, every name bound in file order by the Global ledger's creation."""
    rows = "".join(f"| {name} | A meaning. |\n" for name in NAMES)
    repo = local_repo_with(world, {"docs/doc/DOC-1.md": document,
                                   "docs/lexicon.md": f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n{rows}"},
                           registries=REGISTRIES, adopt=("docs/doc",), name="plurals")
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


def test_ac550_a_plural_names_the_entry(world):
    """AC-550: `s` after a token, `ies` in place of a final `y`, every token of a name in its plural, and a
    plural followed by an apostrophe: each names its Entry, its span the prompt's words, its why `name "<span>"`."""
    repo = plurals_repo(world)
    assert items(world, repo, "how do ledgers work") == [("LEX-1", "name", "ledgers", 'name "ledgers"')]
    assert items(world, repo, "list the entries") == [("LEX-2", "name", "entries", 'name "entries"')]
    assert items(world, repo, "where do provisional ids come from") == [
        ("LEX-3", "name", "provisional ids", 'name "provisional ids"')]
    assert items(world, repo, "the Ledgers' heads") == [("LEX-1", "name", "Ledgers", 'name "Ledgers"')]


def test_ac550_only_the_three_forms_and_es_or_ies_from_four_code_points(world):
    """AC-550: "the ledgered rows" and "a ledgerful" print nothing; `RAG`, of 3 code points, takes `s`
    ("rags" names it) and never `es` ("rages" names nothing); the project's own Entry stays out, "two widgets"."""
    repo = plurals_repo(world)
    for prompt in ("the ledgered rows", "a ledgerful", "rages", "two widgets"):
        assert items(world, repo, prompt) == [], prompt
    assert items(world, repo, "rags") == [("LEX-4", "name", "rags", 'name "rags"')]
    assert items(world, repo, "the ledgeres") == [("LEX-1", "name", "ledgeres", 'name "ledgeres"')], \
        "a token of 4 code points or more takes `es`"
    assert items(world, repo, "two passes") == [("LEX-6", "name", "passes", 'name "passes"')], \
        "a token of exactly 4 code points takes `es`"
    assert items(world, repo, "the ledgeies") == [], "`ies` replaces a final `y` only"


def test_ac550_a_plural_is_never_a_citation(world):
    """AC-550, citations do not change: `DOC-1` writing "Ledgers" holds no Citation of `LEX-1`: `tessr
    check` reports none there, and `tessr brief LEX-1` lists no Citer in that file."""
    repo = plurals_repo(world, "# DOC-1 — Install\n\nThe Ledgers hold the numbers.\n")
    checked = world.tessr(repo, "check", "--json")
    assert checked.code == 0, checked.out
    long = world.tessr(repo, "brief", "LEX-1", "--json").json()
    citers = [item for group in long["cited_by"] for item in group["citers"]]
    assert not any(item["path"] == "docs/doc/DOC-1.md" for item in citers), citers
