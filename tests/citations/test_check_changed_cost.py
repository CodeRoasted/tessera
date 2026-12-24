"""What `check --changed` judges, counted through its calls (ADR-8.2, AC-74): an ordinary commit, one that touches no file
under `.tessera/`, never pays for the full check, and judges its base only for a finding located outside its files.

The calls are those of the arms C2, C4 and C5, each with the tree it judges: the staged tree is an index, its base a
commit, whatever name the base is judged under."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from support.caused import (IGNORE, README, REC_1, REC_2, REGISTRIES, TWO, committed, ignoring, item, landed,
                            listed_debt, placed, staged)
from tessr.citations import check as checking
from tessr.engine.service import Service

STAGED, BASE = "index", "commit"


@dataclass
class Judged:
    """What each kind of tree was asked: the arms run on it, each Citation a verdict was sought for, by its file and its
    Address, and each file whose links were judged."""

    arms: dict[str, set[str]] = field(default_factory=lambda: {STAGED: set(), BASE: set()})
    citations: dict[str, set[tuple[str, str]]] = field(default_factory=lambda: {STAGED: set(), BASE: set()})
    linking: dict[str, set[str]] = field(default_factory=lambda: {STAGED: set(), BASE: set()})


@pytest.fixture
def seen(monkeypatch) -> Judged:
    seen = Judged()
    entries, verdicts, links = checking.entry_errors, checking.citation_verdicts, checking.judge_links

    def entering(state, registry, judgement, tree, *rest, **options):
        seen.arms[tree.kind].add("C2")
        return entries(state, registry, judgement, tree, *rest, **options)

    def citing(git, index, state, heads, tree, table, *rest, **options):
        seen.arms[tree.kind].add("C4")
        seen.citations[tree.kind] |= {(citation.path, citation.address) for citation in table.citations}
        return verdicts(git, index, state, heads, tree, table, *rest, **options)

    def linking(index, git, tree, table, written, untracked, changed=None):
        seen.arms[tree.kind].add("C5")
        seen.linking[tree.kind] |= {link.path for link in table.links if changed is None or link.path in changed}
        return links(index, git, tree, table, written, untracked, changed)

    monkeypatch.setattr(checking, "entry_errors", entering)
    monkeypatch.setattr(checking, "citation_verdicts", citing)
    monkeypatch.setattr(checking, "judge_links", linking)
    return seen


def in_process(world, repo: Path, changed: bool = True) -> list[tuple[str, str]]:
    """The errors of `check --tree staged`, judged in this process, the clone's engine stopped first."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    service = Service(repo)
    service.begin_operation()
    return placed(service.check("staged", changed, None)["errors"])


CITING_ONE, CITING_TWO = "one.md", "two.md"
FILES = {REC_2: TWO, CITING_ONE: "See REC-1.\n", CITING_TWO: "See REC-2 and [the readme](README.md).\n",
         README: "# Readme\n"}
EDITS = {
    "a-document-edited": {README: "# Readme\n\nSee REC-1.\n"},
    "a-document-added": {"new.md": "See REC-2.\n"},
    "an-entry-edited": {REC_1: "# REC-1 — One\n\n## 1. First\n\nOther text.\n"},
}


@pytest.mark.parametrize("edit", EDITS)
def test_ac74_a_commit_with_no_finding_elsewhere_never_judges_its_base(world, seen, edit):
    repo = landed(world, FILES)
    staged(world, repo, EDITS[edit])
    assert in_process(world, repo) == []
    assert seen.arms[STAGED] == {"C2", "C4", "C5"}, f"the recorder saw the staged tree judged: {seen.arms}"
    assert seen.arms[BASE] == set(), f"a passing commit judged its base: {seen.arms[BASE]}"


def test_ac74_a_finding_in_a_changed_file_alone_never_judges_the_base(world, seen):
    repo = landed(world, FILES)
    staged(world, repo, {README: "See REC-9.\n"})
    assert in_process(world, repo) == [("E-CITE-UNKNOWN", README)]
    assert seen.arms[BASE] == set(), f"a commit with no finding elsewhere judged its base: {seen.arms[BASE]}"


def test_ac74_a_base_is_judged_at_the_files_of_the_findings_elsewhere_alone(world, seen):
    """An Entry unbound at `HEAD`, whose finding stands at a path the change does not hold, asks for the base."""
    repo = landed(world, {**FILES, "docs/adr/REC-3.md": "# REC-3 — Three\n\nThird.\n"})
    committed(world, repo, {"docs/adr/REC-3.md": None})
    staged(world, repo, {README: "# Readme\n\nSee REC-1.\n"})
    assert in_process(world, repo) == [], "the old finding is left out"
    assert "C2" in seen.arms[BASE], "the staged tree holds an E-ENTRY-UNBOUND elsewhere, and its base was not asked"
    assert seen.citations[BASE] == set(), \
        f"the base gives a verdict to Citations of files that hold no such finding: {sorted(seen.citations[BASE])}"
    assert seen.linking[BASE] == set(), f"and to links of files that hold none: {sorted(seen.linking[BASE])}"


def test_ac74_a_base_asked_for_a_stale_item_is_judged_at_the_file_it_names(world, seen):
    """An item stale at `HEAD`, and a change that holds the file it names: the staleness is asked of the base, at that file
    alone."""
    ignored = {"old.md": "See REC-1.9.\n", IGNORE: ignoring(item("E-CITE-SECTION", "old.md", "REC-1.9"))}
    repo = landed(world, {**FILES, **ignored})
    committed(world, repo, {IGNORE: ignoring(item("E-CITE-SECTION", "old.md", "REC-1.9", 2))}, "an item stale at HEAD")
    staged(world, repo, {README: "# Readme\n\nSee [the old page](old.md).\n", "old.md": "See REC-1.9.\n\nMore.\n"})
    assert in_process(world, repo) == [], "the stale item was there before"
    assert seen.arms[BASE] != set(), "the staged tree holds an E-IGNORE-STALE elsewhere, and its base was not asked"
    assert {path for path, _ in seen.citations[BASE]} <= {"old.md"}, \
        f"the base is judged beyond the file the stale item names: {sorted(seen.citations[BASE])}"
    assert ("old.md", "REC-1.9") in seen.citations[BASE], "whether the item was stale is read from its file"


def test_ac74_no_verdict_is_given_to_an_unchanged_citation_of_an_unchanged_node(world, seen):
    repo = landed(world, FILES)
    staged(world, repo, {REC_1: "# REC-1 — One\n\n## 1. First\n\nOther text.\n", "new.md": "See REC-2.\n"})
    assert in_process(world, repo) == []
    assert (CITING_ONE, "REC-1") in seen.citations[STAGED] and ("new.md", "REC-2") in seen.citations[STAGED], \
        f"a Citation of an edited node, and one of a changed file, are judged: {sorted(seen.citations[STAGED])}"
    assert (CITING_TWO, "REC-2") not in seen.citations[STAGED], \
        "a commit gave a verdict to a Citation neither whose file nor whose node it changes"
    assert in_process(world, repo, changed=False) == []
    assert (CITING_TWO, "REC-2") in seen.citations[STAGED], "the recorder sees that verdict under the full check"


@pytest.mark.parametrize("listed", ["item", "debt"])
@pytest.mark.parametrize("cited", ["REC-1.9", "REC-2.9"], ids=["cites-the-edited-entry", "cites-another"])
def test_ac74_a_file_a_list_names_is_judged_at_each_commit(world, seen, listed, cited):
    """An item of the ignore list, or an entry of `citations.debt`, names `old.md`, whose Citation names a section that
    never was; the change edits `REC-1.1`. No other unchanged file is judged for the list's sake."""
    code = "E-CITE-SECTION"
    accepted = {IGNORE: ignoring(item(code, "old.md", cited))} if listed == "item" else {}
    repo = landed(world, {**FILES, "old.md": f"See {cited}.\n", **accepted},
                  REGISTRIES + ("" if accepted else listed_debt("old.md")))
    committed(world, repo, {"plain.md": "See REC-1.8.\n"})
    staged(world, repo, EDITS["an-entry-edited"])
    assert in_process(world, repo) == []
    assert ("old.md", cited) in seen.citations[STAGED], \
        f"the file the list names, whose Citation is {cited}: {sorted(seen.citations[STAGED])}"
    assert not {path for path, _ in seen.citations[STAGED]} & {"plain.md", CITING_TWO}, \
        f"a file no list names is judged for the Entry the change edits: {sorted(seen.citations[STAGED])}"
