"""AC-draft-afeeb4-5 (ADR-6.2): while a committed line holds a Citation the judge refuses, or one nobody can read, the
line waits: its other findings keep their code and offer no rewrite, so the refusal is never rewritten away."""

from __future__ import annotations

import pytest

from support.landed import land, ran
from support.prefixes import (ALONE, BOTH_REPLACED, MOVED_BESIDE, NOTED, ONE, PLAN, REGISTRIES, REWRITTEN, SHIFTED,
                              STRICT, TWICE, TWO, WIDE, accepted, at, commit, document, drafted, green, prefix, read, settle,
                              verdicts, waiting)
from support.world import write_lf

FIRST = f"{PLAN}:1:5"
ONLY_REPLACED = document("First", _1="One", _2="Fresh", _3="Three")
IDENTITY = "E-CITE-IDENTITY"
STALE = "E-CITE-STALE"


@pytest.mark.parametrize("operands", [(), (PLAN,)], ids=["whole", "path"])
def test_a_moved_section_waits_beside_a_replaced_one(world, operands):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    line = "See DEC-1.3, and DEC-1.2.\n"
    repo = waiting(world, line)
    write_lf(repo / ONE, MOVED_BESIDE)
    found = [(STALE, FIRST, ()), (IDENTITY, f"{PLAN}:1:18", ())]
    assert verdicts(world, repo) == found
    said = at(world, repo, FIRST)
    assert (said.expected, said.next) == ("DEC-1.4", settle(f"{PLAN}:1:18"))
    for _ in range(2):
        assert world.tessr(repo, "fix", *operands).code == 1
        assert read(repo) == line and verdicts(world, repo) == found


@pytest.mark.parametrize("registries, other, new, code", [
    pytest.param(STRICT, "NOTE-01", "NOTE-1", "E-CITE-PADDED", id="a padded id"),
    pytest.param(REGISTRIES, "NOTE-1", "MEMO-1", STALE, id="another registry's")])
def test_every_kind_of_rewrite_waits_and_another_line_is_rewritten(world, registries, other, new, code):
    # refs: AC-draft-afeeb4-5
    repo = waiting(world, f"See DEC-1.2 and {other}.\n\nSee {other}.\n", registries=registries)
    write_lf(repo / ONE, ONLY_REPLACED)
    if registries == REGISTRIES:
        prefix(repo, "note", "MEMO")
    found = [(IDENTITY, FIRST, ()), (code, f"{PLAN}:1:17", ())]
    assert verdicts(world, repo) == [*found, (code, f"{PLAN}:3:5", (new,))]
    world.tessr(repo, "fix")
    assert read(repo) == f"See DEC-1.2 and {other}.\n\nSee {new}.\n"
    assert verdicts(world, repo) == found


@pytest.mark.parametrize("way", ["renumber", "confirm"])
def test_once_it_is_settled_the_rest_of_the_line_is_rewritten(world, way):
    # refs: AC-draft-afeeb4-5
    repo = waiting(world, "See DEC-1.2, and DEC-2.1.\n")
    write_lf(repo / ONE, BOTH_REPLACED)
    write_lf(repo / TWO, SHIFTED)
    ran(world.tessr(repo, "fix", way, "DEC-1.2=DEC-1.4" if way == "renumber" else "DEC-1.2"))
    ran(world.tessr(repo, "fix"))
    assert read(repo) == f"See DEC-1.{4 if way == 'renumber' else 2}, and DEC-2.2.\n"
    green(world, repo)


def test_a_prefix_change_waits_too(world):
    # refs: AC-draft-afeeb4-5, ADR-8.2
    line = "See DEC-1.2, DEC-2 and DEC-1.1.\n"
    repo = waiting(world, line)
    write_lf(repo / ONE, BOTH_REPLACED)
    prefix(repo, "dec", "LAW")
    assert verdicts(world, repo) == [(IDENTITY, FIRST, ()), (STALE, f"{PLAN}:1:14", ()), (STALE, f"{PLAN}:1:24", ())]
    assert at(world, repo, f"{PLAN}:1:14").next == settle(FIRST)
    world.tessr(repo, "fix")
    assert read(repo) == line
    ran(world.tessr(repo, "fix", "renumber", "LAW-1.2=LAW-1.4"))
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See LAW-1.4, LAW-2 and LAW-1.1.\n"
    green(world, repo)


def test_a_renumber_of_one_leaves_the_other_refused(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    repo = waiting(world, "See DEC-1.2 and DEC-1.3.\n")
    write_lf(repo / ONE, BOTH_REPLACED)
    ran(world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.4"))
    assert read(repo) == "See DEC-1.4 and DEC-1.3.\n"
    assert verdicts(world, repo) == [(IDENTITY, f"{PLAN}:1:17", ())]


def test_a_renumber_leaves_the_other_refused_on_each_of_two_equal_lines(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    repo = waiting(world, "See DEC-1.2 and DEC-1.3.\n\nSee DEC-1.2 and DEC-1.3.\n")
    write_lf(repo / ONE, BOTH_REPLACED)
    ran(world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.4"))
    assert read(repo) == "See DEC-1.4 and DEC-1.3.\n\nSee DEC-1.4 and DEC-1.3.\n"
    assert verdicts(world, repo) == [(IDENTITY, f"{PLAN}:{line}:17", ()) for line in (1, 3)]


def test_of_two_equal_lines_each_keeps_the_commit_of_its_own_rank(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    """Line 3 was committed once section 3 was replaced, so its `DEC-1.3` means the new one."""
    line = "See DEC-1.2 and DEC-1.3.\n"
    repo = waiting(world, line)
    land(world, repo, {ONE: BOTH_REPLACED.replace("## 2. Fresh\n\nWhat Fresh says", "## 2. Two\n\nWhat Two says")})
    land(world, repo, {PLAN: f"{line}\n{line}"})
    land(world, repo, {ONE: BOTH_REPLACED})
    before = [(IDENTITY, f"{PLAN}:1:5", ()), (IDENTITY, f"{PLAN}:1:17", ()), (IDENTITY, f"{PLAN}:3:5", ())]
    assert verdicts(world, repo) == before
    ran(world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.4"))
    assert read(repo) == "See DEC-1.4 and DEC-1.3.\n\nSee DEC-1.4 and DEC-1.3.\n"
    assert verdicts(world, repo) == [(IDENTITY, f"{PLAN}:1:17", ())]


def test_a_citation_whose_form_is_refused_holds_its_line(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2, ADR-8.2
    line = "See DEC-1.2 and DEC-2.1.\n"
    repo = waiting(world, line)
    write_lf(repo / ONE, TWICE)
    write_lf(repo / TWO, SHIFTED)
    assert verdicts(world, repo) == [("E-CITE-SECTION", FIRST, ()), (STALE, f"{PLAN}:1:17", ())]
    assert at(world, repo, f"{PLAN}:1:17").next == settle(FIRST)
    world.tessr(repo, "fix")
    assert read(repo) == line
    write_lf(repo / ONE, ONLY_REPLACED)
    assert (IDENTITY, FIRST, ()) in verdicts(world, repo)


def test_a_citation_of_an_unbound_entry_holds_its_line(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    """The Citation has no finding, so what waits names the Entry's."""
    line = "See DEC-1.2 and DEC-2.1.\n"
    repo = waiting(world, line)
    world.git(repo, "rm", "-q", ONE)
    write_lf(repo / "docs/dec/one.md", REWRITTEN)
    write_lf(repo / TWO, SHIFTED)
    world.git(repo, "add", "-A")
    said = at(world, repo, PLAN)
    assert (said.verdict, said.next) == ((STALE, f"{PLAN}:1:17", ()), settle(ONE))
    world.tessr(repo, "fix")
    assert read(repo) == line
    ran(world.tessr(repo, "relink", "DEC-1", "docs/dec/one.md"))
    assert (IDENTITY, FIRST, ()) in verdicts(world, repo)


def test_a_line_of_the_tree_s_own_does_not_wait(world):
    # refs: AC-draft-afeeb4-5
    """A line not committed, which no rewrite of a committed one gives: its Citation of a section that nobody can read
    holds nothing."""
    repo = waiting(world, "Of nothing.\n", registries=STRICT)
    write_lf(repo / ONE, TWICE)
    write_lf(repo / PLAN, "See DEC-1.2 and NOTE-01.\n")
    assert verdicts(world, repo) == [("E-CITE-SECTION", FIRST, ()), ("E-CITE-PADDED", f"{PLAN}:1:17", ("NOTE-1",))]
    world.tessr(repo, "fix")
    assert read(repo) == "See DEC-1.2 and NOTE-1.\n"


def test_an_accepted_refusal_of_the_judge_holds_nothing(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    repo = waiting(world, "See DEC-1.2 and DEC-2.1.\n")
    land(world, repo, {ONE: ONLY_REPLACED, ".tessera/ignore.toml": accepted(IDENTITY, "DEC-1.2")})
    write_lf(repo / TWO, SHIFTED)
    assert verdicts(world, repo) == [(STALE, f"{PLAN}:1:17", ("DEC-2.2",))]


def test_a_citation_of_a_draft_the_tree_states_holds_nothing(world):
    # refs: AC-draft-afeeb4-5
    repo = waiting(world, "Of nothing.\n")
    world.git(repo, "switch", "-q", "-c", "work")
    draft = drafted(world, repo, "note", "Beside")
    write_lf(repo / PLAN, f"See {draft} and DEC-2.1.\n")
    commit(world, repo)
    write_lf(repo / TWO, SHIFTED)
    ran(world.tessr(repo, "fix"))
    assert read(repo) == f"See {draft} and DEC-2.2.\n"


def test_an_accepted_form_refusal_still_holds_its_line(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    line = "See DEC-1.2 and DEC-2.1.\n"
    repo = waiting(world, line)
    land(world, repo, {ONE: TWICE, ".tessera/ignore.toml": accepted("E-CITE-SECTION", "DEC-1.2")})
    write_lf(repo / TWO, SHIFTED)
    assert verdicts(world, repo) == [(STALE, f"{PLAN}:1:17", ())]
    world.tessr(repo, "fix")
    assert read(repo) == line


def test_an_accepted_pending_citation_still_holds_its_line(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    line = "See DEC-3.1 and DEC-2.1.\n"
    repo = waiting(world, "Of nothing.\n")
    other = world.clone(world.root / "remote.git", "other")
    ran(world.tessr(other, "mint", "dec", "Third"))
    ran(world.tessr(repo, "system", "fetch"))
    land(world, repo, {PLAN: line, ".tessera/ignore.toml": accepted("E-CITE-PENDING", "DEC-3.1")})
    write_lf(repo / TWO, SHIFTED)
    assert verdicts(world, repo) == [(STALE, f"{PLAN}:1:17", ())]
    world.tessr(repo, "fix")
    assert read(repo) == line


def test_a_line_with_no_refused_citation_is_rewritten(world):
    # refs: AC-draft-afeeb4-5
    """The control: the same moves, nothing replaced beside them."""
    repo = waiting(world, "See DEC-1.1 and DEC-2.1.\n")
    write_lf(repo / TWO, SHIFTED)
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See DEC-1.1 and DEC-2.2.\n"
    green(world, repo)
    assert (read(repo, ONE), ALONE != SHIFTED, (repo / NOTED).is_file()) == (WIDE, True, True)
