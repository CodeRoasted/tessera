"""AC-draft-afeeb4-2 (ADR-6.2, ADR-8.2): a prefix change never changes which section a Citation means. The judge reads a
Citation in a former prefix as the same Address in the declared one, before any prefix is rewritten."""

from __future__ import annotations

import re

import pytest

from support.landed import land, ran
from support.prefixes import (CLOSE, CONFIG, EDITED, MOVED, MOVES, ONE, OPENING, PLAN, REGISTRIES, RELAXED, REPLACED,
                              REWRITTEN, TWICE, TWO, at, choice, commit, document, green, judged, prefix, prefixed,
                              read, settle, verdicts)
from support.world import write_lf

CITED = "See DEC-1.2 here.\n"
BESIDE = CITED + "\nSee DEC-1.\n"
PLACE = f"{PLAN}:1:5"
WHOLE = ("E-CITE-STALE", f"{PLAN}:3:5", ("LAW-1",))
"""The finding on `BESIDE`'s Citation of the Entry alone: its one rewrite, whatever its section became."""
FIRSTS = document("First", _1="One")


def changed(world, now: str | None = None, plan: str = CITED, **options):
    """The fixture, `DEC-1` made `now` in a commit of its own, and `dec` then given `LAW`, uncommitted."""
    repo = prefixed(world, plan, **options)
    if now is not None:
        land(world, repo, {ONE: now}, "Restructure")
    prefix(repo, "dec", "LAW")
    return repo


def test_a_section_that_stands_keeps_its_address(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    repo = changed(world)
    said = at(world, repo, PLAN)
    assert said.verdict == ("E-CITE-STALE", PLACE, ("LAW-1.2",))
    ran(world.tessr(repo, "fix"))
    green(world, repo)


def test_a_section_that_moved_is_followed(world):
    # refs: AC-draft-afeeb4-2, ADR-6.2, ADR-8.2
    repo = changed(world, MOVED)
    moved = world.git(repo, "rev-parse", "HEAD")
    said = at(world, repo, PLAN)
    assert (said.verdict, said.expected) == (("E-CITE-STALE", PLACE, ("LAW-1.3",)), "LAW-1.3")
    assert moved[:12] in said.message and said.message.endswith(CLOSE), said.message
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See LAW-1.3 here.\n"
    green(world, repo)


@pytest.mark.parametrize("target", ["3", "-"])
@pytest.mark.parametrize("written", ["DEC", "LAW"])
def test_a_section_line_is_read_in_either_prefix(world, written, target):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    """The line `tessr fix renumber` writes, before the prefix changes; or the same one written after it."""
    repo = prefixed(world, CITED)
    write_lf(repo / ONE, EDITED if target == "3" else FIRSTS)
    ran(world.tessr(repo, "fix", "renumber", f"DEC-1.2={'-' if target == '-' else 'DEC-1.3'}"))
    write_lf(repo / PLAN, CITED)
    write_lf(repo / MOVES, read(repo, MOVES).replace("DEC-", f"{written}-"))
    land(world, repo, message="Restructure, the section's line with it")
    prefix(repo, "dec", "LAW")
    said = at(world, repo, PLAN)
    if target == "3":
        assert said.verdict == ("E-CITE-STALE", PLACE, ("LAW-1.3",))
        ran(world.tessr(repo, "fix"))
        assert read(repo) == "See LAW-1.3 here.\n"
        green(world, repo)
    else:
        assert said.verdict == ("E-CITE-DROPPED", PLACE, ()) and said.message.endswith(CLOSE), said


@pytest.mark.parametrize("now, stands", [
    pytest.param(REPLACED, True, id="replaced"), pytest.param(EDITED, True, id="moved and edited"),
    pytest.param(document("First", _1="One", _3="Second|Words that nobody wrote before."), False, id="nothing there")])
def test_a_section_nobody_proves_is_refused_and_never_rewritten(world, now, stands):
    # refs: AC-draft-afeeb4-2, ADR-6.2, ADR-8.2
    repo = changed(world, now, BESIDE)
    said = at(world, repo, PLACE)
    assert (said.verdict, said.expected) == (("E-CITE-IDENTITY", PLACE, ()), '"Two"')
    assert said.message.endswith(CLOSE), said.message
    assert said.next == choice("LAW-1.2", stands)
    assert verdicts(world, repo)[1:] == [WHOLE]


@pytest.mark.parametrize("operands", [(), (PLAN,)], ids=["whole", "path"])
def test_fix_never_hides_a_replaced_section(world, operands):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    repo = changed(world, REPLACED)
    for _ in range(2):
        assert world.tessr(repo, "fix", *operands).code == 1
        assert read(repo) == CITED
        assert verdicts(world, repo) == [("E-CITE-IDENTITY", PLACE, ())]


@pytest.mark.parametrize("now, code, rewrites", [pytest.param(REPLACED, "E-CITE-IDENTITY", (), id="replaced"),
                                                 pytest.param(MOVED, "E-CITE-STALE", ("LAW-1.3",), id="moved")])
def test_a_rewritten_prefix_not_yet_committed_keeps_what_the_line_meant(world, now, code, rewrites):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    """`tessr fix` wrote the prefix alone; the section changes before anything is committed."""
    repo = changed(world)
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See LAW-1.2 here.\n"
    write_lf(repo / ONE, now)
    assert verdicts(world, repo) == [(code, PLACE, rewrites)]


def test_the_verdict_is_one_uncommitted_staged_and_committed(world):
    # refs: AC-draft-afeeb4-2
    repo = changed(world, REPLACED)
    refused = [("E-CITE-IDENTITY", PLACE, ())]
    assert verdicts(world, repo, "--tree", "worktree") == refused
    world.git(repo, "add", "-A")
    assert verdicts(world, repo, "--tree", "staged") == refused
    world.git(repo, "switch", "-q", "-c", "work")
    commit(world, repo)
    for tree in ("worktree", "staged", "HEAD"):
        assert verdicts(world, repo, "--tree", tree) == refused, tree


@pytest.mark.parametrize("now, expected", [pytest.param(REPLACED, "E-CITE-IDENTITY", id="replaced"),
                                           pytest.param(MOVED, "E-CITE-STALE", id="moved")])
def test_the_verdict_is_one_on_a_branch_that_takes_the_landed_change(world, now, expected):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    """A branch cites 1.2; `main` restructures the document, then changes the prefix and converges; the branch merges
    it."""
    repo = prefixed(world, "Of nothing.\n")
    world.git(repo, "switch", "-q", "-c", "late")
    write_lf(repo / PLAN, CITED)
    commit(world, repo, "Cite section 2")
    world.git(repo, "switch", "-q", "main")
    land(world, repo, {ONE: now}, "Restructure")
    prefix(repo, "dec", "LAW")
    land(world, repo, message="Change the prefix")
    ran(world.tessr(repo, "setup", "converge"))
    world.git(repo, "switch", "-q", "late")
    world.git(repo, "merge", "-q", "--no-verify", "-m", "Take main in", "main")
    rewrites = ("LAW-1.3",) if now == MOVED else ()
    for tree in ("worktree", "HEAD"):
        assert verdicts(world, repo, "--tree", tree) == [(expected, PLACE, rewrites)], tree
    world.tessr(repo, "fix")
    assert read(repo) == ("See LAW-1.3 here.\n" if now == MOVED else CITED)


def test_a_change_that_replaces_the_section_selects_its_citations(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    repo = changed(world)
    commit(world, repo, "Change the prefix")
    write_lf(repo / ONE, REPLACED)
    assert verdicts(world, repo, "--changed") == [("E-CITE-IDENTITY", PLACE, ())]


def test_a_form_refused_on_the_section_keeps_its_token(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    """Two headings hold `2`, so nobody can say which is cited; the replaced section shows once the form is repaired."""
    repo = changed(world, TWICE, BESIDE)
    said = at(world, repo, PLACE)
    assert said.verdict == ("E-CITE-SECTION", PLACE, ())
    assert "E-FORM-LABEL" in said.message and said.message.endswith(CLOSE), said.message
    assert verdicts(world, repo)[1:] == [WHOLE]
    world.tessr(repo, "fix")
    assert read(repo) == CITED + "\nSee LAW-1.\n"
    write_lf(repo / ONE, REPLACED)
    assert verdicts(world, repo) == [("E-CITE-IDENTITY", PLACE, ())]


def test_an_unbound_entry_s_section_keeps_its_token(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2, ADR-5.2
    """The document moved and rewritten in one step; relinked in the tree's prefix, as `check` says."""
    repo = prefixed(world, BESIDE)
    world.git(repo, "rm", "-q", ONE)
    write_lf(repo / "docs/dec/one.md", REWRITTEN)
    world.git(repo, "add", "-A")
    prefix(repo, "dec", "LAW")
    assert ("E-ENTRY-UNBOUND", ONE) in [(each.code, each.location) for each in judged(world, repo)]
    said = at(world, repo, PLACE)
    assert said.verdict == ("E-CITE-STALE", PLACE, ()) and "E-ENTRY-UNBOUND" in said.message, said
    assert said.next == settle(ONE)
    world.tessr(repo, "fix")
    assert read(repo) == CITED + "\nSee LAW-1.\n"
    ran(world.tessr(repo, "relink", "LAW-1", "docs/dec/one.md"))
    assert verdicts(world, repo) == [("E-CITE-IDENTITY", PLACE, ())]


def test_a_pending_entry_s_section_keeps_its_token(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    """`DEC-3` was minted in another clone, and its document is not in this tree."""
    repo = prefixed(world, CITED)
    other = world.clone(world.root / "remote.git", "other")
    assert "DEC-3" in ran(world.tessr(other, "mint", "dec", "Third")).out
    ran(world.tessr(repo, "system", "fetch"))
    land(world, repo, {PLAN: "See DEC-3.1.\n\nSee DEC-3.\n"})
    prefix(repo, "dec", "LAW")
    assert verdicts(world, repo) == [("E-CITE-PENDING", PLACE, ()), ("E-CITE-STALE", f"{PLAN}:3:5", ("LAW-3",))]


def test_an_uncommitted_citation_means_what_the_section_holds_now(world):
    # refs: AC-draft-afeeb4-2, ADR-6.2
    repo = changed(world, REPLACED, "Of nothing.\n")
    write_lf(repo / PLAN, "Read DEC-1.2 now.\n")
    assert verdicts(world, repo) == [("E-CITE-STALE", f"{PLAN}:1:6", ("LAW-1.2",))]


@pytest.mark.parametrize("now, code, rewrites", [
    pytest.param(None, "E-CITE-STALE", ("LAW-001.2",), id="stands"),
    pytest.param(MOVED, "E-CITE-STALE", ("LAW-001.3",), id="moved"),
    pytest.param(REPLACED, "E-CITE-IDENTITY", (), id="replaced")])
def test_a_padded_citation_gets_the_same_verdict_and_keeps_its_digits(world, now, code, rewrites):
    # refs: AC-draft-afeeb4-2, ADR-7.2
    repo = changed(world, now, "See DEC-001.2 here.\n", registries=RELAXED)
    said = at(world, repo, PLAN)
    assert said.verdict == (code, PLACE, rewrites) and "DEC-001.2" in said.message, said


@pytest.mark.parametrize("cited, code", [("DEC-99", "E-CITE-UNKNOWN"), ("DEC-1.9", "E-CITE-SECTION")])
def test_a_refusal_the_rewrite_leaves_is_named(world, cited, code):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    repo = changed(world, plan=f"See {cited} here.\n")
    said = at(world, repo, PLAN)
    new = cited.replace("DEC", "LAW")
    assert said.verdict == ("E-CITE-STALE", PLACE, (new,))
    assert said.message.endswith(f", and {new} is then refused {code}"), said.message


CITATIONS = '\n[citations]\ndebt = ["old.md"]\nhistory = ["log.md"]\n'
KEPT = REGISTRIES.replace("\n[registries.dec]", CITATIONS + "\n[registries.dec]", 1)


def test_debt_is_counted_and_history_listed(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    held = {"old.md": BESIDE, "log.md": CITED}
    repo = changed(world, REPLACED, "Of nothing.\n", files=held, registries=KEPT)
    assert judged(world, repo) == []
    owed = judged(world, repo, "--debt", listed="debt")
    assert [(each.code, each.location) for each in owed] == [("E-CITE-IDENTITY", "old.md:1:5"),
                                                             ("E-CITE-STALE", "old.md:3:5")]
    listed = world.tessr(repo, "check", "--json").json()["history"]
    assert [(each["path"], each["address"], each["code"]) for each in listed] == [
        ("log.md", "DEC-1.2", "E-CITE-IDENTITY")]
    world.tessr(repo, "fix")
    assert {path: read(repo, path) for path in held} == held


def test_an_accepted_refusal_leaves_the_prefix_s_rewrite(world):
    # refs: AC-draft-afeeb4-2, ADR-8.2
    entry = ('schema = 1\n\n[[ignore]]\ncode = "E-CITE-IDENTITY"\npath = "plan.md"\naddress = "DEC-1.2"\ncount = 1\n'
             'reason = "It is read as the fresh one."\n')
    repo = prefixed(world, CITED)
    land(world, repo, {ONE: REPLACED, ".tessera/ignore.toml": entry})
    green(world, repo)
    prefix(repo, "dec", "LAW")
    assert verdicts(world, repo) == [("E-CITE-STALE", PLACE, ("LAW-1.2",))]


@pytest.mark.parametrize("now, code, rewrites", [
    pytest.param(OPENING + "\nMore.\n", None, (), id="stands"),
    pytest.param(MOVED, "E-CITE-STALE", ("DEC-1.3",), id="moved"),
    pytest.param(REPLACED, "E-CITE-IDENTITY", (), id="replaced"), pytest.param(TWICE, "E-CITE-SECTION", (), id="form")])
def test_the_verdicts_without_a_prefix_change(world, now, code, rewrites):
    # refs: AC-draft-afeeb4-2
    """The controls: the same cases, written in the declared prefix."""
    repo = prefixed(world, CITED)
    land(world, repo, {ONE: now})
    assert verdicts(world, repo) == ([] if code is None else [(code, PLACE, rewrites)])


def test_an_entry_s_own_label_is_rewritten_whatever_its_heading_became(world):
    # refs: AC-draft-afeeb4-2, ADR-7.2
    """A label that names its Entry is no Citation the judge reads."""
    registries = REGISTRIES.replace('syntax = "{label}. "', 'syntax = "{id}.{label} — "')
    labelled = "# First\n\n## DEC-1.1 — One\n\nIts text.\n"
    repo = prefixed(world, "Of nothing.\n", registries=registries, base={ONE: labelled, TWO: "# Second\n"})
    land(world, repo, {ONE: labelled.replace("One", "Another").replace("Its", "Other")})
    prefix(repo, "dec", "LAW")
    assert verdicts(world, repo, path=ONE) == [("E-CITE-STALE", f"{ONE}:3:4", ("LAW-1.1",))]
    ran(world.tessr(repo, "fix"))
    green(world, repo)
    assert re.search(r"^## LAW-1\.1 — Another$", read(repo, ONE), re.MULTILINE) and (repo / CONFIG).is_file()
