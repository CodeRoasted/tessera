"""What was there before a change is left out of `check --changed` and of the commit hook (ADR-8.2, AC-74, AC-122, AC-392):
a finding of the staged tree that `HEAD` gives too, known by what it is about (test_check_changed_known.py), in a file the
change does not hold. Each `HEAD` here holds its finding, committed past the hook."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, IGNORE, MOVES, OTHER, README, REC_1, REC_2, REGISTRIES, TWO,
                            assert_hook, assert_left_out, assert_refused_alike, committed, configure, ignoring, item,
                            judged, landed, listed_debt, placed, staged)
from support.check import offline, stale_clone

UNKNOWN = {README: "See REC-9.\n"}
OLD_UNKNOWN = ("E-CITE-UNKNOWN", README)
EDIT = {OTHER: "Any other file.\n"}


# -- three commits over an old unknown Citation -------------------------------------------------------------------------------

def test_ac74_an_old_finding_is_left_out_of_a_commit_that_edits_another_file(world):
    repo = landed(world, UNKNOWN)
    staged(world, repo, EDIT)
    assert_left_out(world, repo, [OLD_UNKNOWN])


def test_ac74_an_old_finding_is_left_out_of_a_commit_that_adds_a_key(world):
    repo = landed(world, UNKNOWN)
    configure(world, repo, REGISTRIES.replace('title = "Decisions"\n',
                                              'title = "Decisions"\ndescription = "What was decided."\n'))
    world.git(repo, "add", "-A")
    assert world.git(repo, "diff", "--cached", "--name-only") == CONFIGURATION
    assert_left_out(world, repo, [OLD_UNKNOWN])


def required(*fields: str) -> str:
    return REGISTRIES + "\n[registries.adr.shape]\n" + "".join(
        f'\n[[registries.adr.shape.fields]]\nname = "{field}"\n' for field in fields)


def test_ac74_a_field_added_is_refused_with_its_own_findings_alone(world):
    """`REC-1` and `REC-2` lack `Owner` already: its findings stand where those of `Status` do, under the same code, and
    only the key of the shape tells them apart."""
    repo = landed(world, {**UNKNOWN, REC_2: TWO}, required("Owner"))
    configure(world, repo, required("Owner", "Status"))
    world.git(repo, "add", "-A")
    both = [("E-SHAPE-FIELD", REC_1), ("E-SHAPE-FIELD", REC_2)]
    assert_left_out(world, repo, [OLD_UNKNOWN, *both], both)
    kept = judged(world, repo, "--changed")[1]
    assert all("Status" in error["message"] for error in kept), f"the findings of the field added: {kept}"


def test_ac74_a_changed_file_is_judged_whole(world):
    """The control: the finding `HEAD` gives refuses the commit that edits its file."""
    repo = landed(world, UNKNOWN)
    staged(world, repo, {README: "See REC-9.\n\nOne line more.\n"})
    assert_refused_alike(world, repo, [OLD_UNKNOWN])


def test_an_old_finding_is_left_out_on_a_branch_that_committed_a_tightening(world):
    # refs: ADR-8.2
    """The branch's own tightening judges `HEAD` and the staged tree alike, so its findings are old at the next commit."""
    repo = landed(world, {REC_2: TWO})
    world.git(repo, "checkout", "-q", "-b", "topic")
    configure(world, repo, required("Owner"))
    committed(world, repo, {}, "a field required")
    staged(world, repo, EDIT)
    assert_left_out(world, repo, [("E-SHAPE-FIELD", REC_1), ("E-SHAPE-FIELD", REC_2)])


# -- the other old findings ------------------------------------------------------------------------------------------------------

LINKING = {"linking.md": "See [the target](target.md).\n"}


def linked(world) -> tuple[Path, tuple[str, str]]:
    return landed(world, LINKING), ("E-LINK-TARGET", "linking.md")


def unbound(world) -> tuple[Path, tuple[str, str]]:
    repo = landed(world, {REC_2: TWO})
    committed(world, repo, {REC_2: None})
    return repo, ("E-ENTRY-UNBOUND", REC_2)


def misstated(world) -> tuple[Path, tuple[str, str]]:
    repo = landed(world)
    committed(world, repo, {MOVES: "no such line\n"})
    return repo, ("E-MOVES-LINE", MOVES)


def unregistered(world) -> tuple[Path, tuple[str, str]]:
    """On a branch, which adds the file: the default branch refuses none (ADR-26.2.24.7)."""
    repo = landed(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    committed(world, repo, {"docs/adr/new.md": "# New\n\nNo number.\n"})
    return repo, ("E-ENTRY-UNREGISTERED", "docs/adr/new.md")


CAPPED = REGISTRIES.replace('title = "Decisions"\n', 'title = "Decisions"\nlifetime = "temporary"\n') + \
    "\n[registries.adr.shape]\nmax_entries = 1\n"


def crowded(world) -> tuple[Path, tuple[str, str]]:
    return landed(world, {REC_2: TWO}, CAPPED), ("E-SHAPE-COUNT", REC_2)


def stale_item(world) -> tuple[Path, tuple[str, str]]:
    return (landed(world, {README: "See REC-1.\n", IGNORE: ignoring(item("E-CITE-UNKNOWN", README, "REC-9"))}),
            ("E-IGNORE-STALE", IGNORE))


def stale_entry(world) -> tuple[Path, tuple[str, str]]:
    return landed(world, {README: "See REC-1.\n"}, REGISTRIES + listed_debt(README)), ("E-DEBT-STALE", CONFIGURATION)


@pytest.mark.parametrize("before", [linked, unbound, misstated, unregistered, crowded, stale_item, stale_entry])
def test_ac74_each_other_old_finding_is_left_out_of_a_commit_that_edits_another_file(world, before):
    repo, old = before(world)
    staged(world, repo, EDIT)
    assert_left_out(world, repo, [old])


@pytest.mark.parametrize("before", [stale_item, stale_entry])
def test_ac74_ac392_an_old_stale_finding_is_left_out_of_a_commit_that_edits_the_file_it_names(world, before):
    repo, old = before(world)
    staged(world, repo, {README: "See REC-1.\n\nOne line more.\n"})
    assert_left_out(world, repo, [old])


def test_ac74_a_count_the_change_lowers_and_leaves_over_the_cap_is_left_out(world):
    """An entry closed, and the Registry still over its cap: its count is no worse than `HEAD`'s, whatever the message
    says of it."""
    third = "docs/adr/REC-3.md"
    repo = landed(world, {REC_2: TWO, third: "# REC-3 — Three\n\nThird.\n"}, CAPPED)
    assert placed(judged(world, repo)[1]) == [("E-SHAPE-COUNT", REC_2)], "at HEAD, at the same Entry"
    staged(world, repo, {third: None})
    assert_left_out(world, repo, [("E-SHAPE-COUNT", REC_2)])


# -- a stale item the change holds, or clears further --------------------------------------------------------------------------------

def test_ac74_ac122_a_stale_item_is_refused_in_a_commit_that_edits_the_list_and_leaves_it(world):
    repo, old = stale_item(world)
    staged(world, repo, {IGNORE: "# The list.\n" + (repo / IGNORE).read_text("utf-8")})
    assert_refused_alike(world, repo, [old])


def test_ac74_ac122_a_stale_item_is_refused_in_a_commit_that_clears_one_more_of_its_findings(world):
    twice = {README: "See REC-9.\n\nAnd REC-9.\n", IGNORE: ignoring(item("E-CITE-UNKNOWN", README, "REC-9", 3))}
    repo = landed(world, twice)
    before = judged(world, repo)[1]
    assert placed(before) == [("E-IGNORE-STALE", IGNORE)], f"stale at HEAD already: {before}"
    staged(world, repo, {README: "See REC-9.\n"})
    after = assert_refused_alike(world, repo, [("E-IGNORE-STALE", IGNORE)])
    assert after[0]["location"] == before[0]["location"] and after[0]["message"] != before[0]["message"], (before, after)


# -- a message that names the tree, or depends on the fetch -------------------------------------------------------------------------------

@pytest.mark.parametrize("before", [linked, unbound])
def test_ac74_an_old_finding_whose_message_names_the_tree_is_left_out_in_each_tree(world, before):
    repo, old = before(world)
    staged(world, repo, EDIT)
    world.git(repo, "reset", "-q")
    for tree, act in (("worktree", None), ("staged", ("add", "-A")), ("HEAD", ("commit", "-q", "--no-verify", "-m", "e"))):
        if act is not None:
            world.git(repo, *act)
        full = judged(world, repo, tree=tree)
        assert placed(full[1]) == [old], f"{tree}, the full check: {full}"
        changed = judged(world, repo, "--changed", tree=tree)
        assert changed == (0, []), f"{tree}: the base is judged under another name than the tree: {changed}"


def test_ac74_an_old_citation_above_the_view_of_the_ledger_is_left_out_with_a_fetch_stated_and_without(world):
    clone, _ = stale_clone(world)
    committed(world, clone, {"plan.md": "See DEC-4.\n"})
    staged(world, clone, EDIT)
    with offline(world, clone):
        said = []
        for argv in ((), ("--fetched",)):
            full = judged(world, clone, *argv)[1]
            assert placed(full) == [("E-CITE-UNKNOWN", "plan.md")], f"{argv}, the full check: {full}"
            said.append((full[0]["message"], full[0]["next"]))
            assert judged(world, clone, "--changed", *argv) == (0, []), \
                f"{argv}: the base is judged with another fetch state than the tree"
        assert said[0][0] != said[1][0], f"the message must depend on the fetch: {said}"
        assert_hook(world, clone, 0, [])
