"""One finding is known by what it is about, never by its words (ADR-8.2, AC-74): an edit elsewhere that gives an old
finding other words, another place or another code leaves it out of `check --changed` and of the commit hook, and what
only looks like an old finding is refused. Each `HEAD` here holds its finding, committed past the hook."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, ENGINE, HEADER, IGNORE, MOVES, NAMES_1, NAMES_2, NAMING, README, REC_1,
                            REC_2, REGISTRIES, TWO, assert_left_out, assert_refused_alike, committed, configure, ignoring,
                            item, judged, landed, listed_debt, path_of, placed, small, staged, write)
from support.world import write_lf
from tessr.citations.directives import IGNORE as DIRECTIVE

Found = list[tuple[str, str]]


def left_out_in_other_words(world, repo: Path, before: list[dict], old: tuple[str, str], kept: Found = []) -> None:
    """What is staged leaves `old`, a code and a path, out, though the full check gives it otherwise than each finding
    of `before`, `HEAD`'s: in other words, at another path or by another code."""
    now, = [error for error in judged(world, repo)[1] if (error["code"], path_of(error)) == old]
    assert now not in before, f"the change alters nothing of it: {now}"
    assert_left_out(world, repo, [old], kept)


def at_head(world, repo: Path, *held: tuple[str, str]) -> list[dict]:
    """The findings of the full check of `HEAD`, `held`."""
    code, errors = judged(world, repo)
    assert (code, placed(errors)) == (1, sorted(held)), f"HEAD holds: {errors}"
    return errors


# -- what is written at a place -----------------------------------------------------------------------------------------

MOVED_TO_2 = "# REC-1 — One\n\n## 1. Before\n\nPut first.\n\n## 2. First\n\nText.\n"


@pytest.mark.parametrize("beside", ["alone", "beside-a-key"])
def test_ac74_a_stale_citation_whose_target_moves_again_is_left_out(world, beside):
    """`REC-1.1` moved to `REC-1.2`; another section put before that one makes it `REC-1.3`, which the message names. A
    change of the configuration has every file judged."""
    repo = small(world)
    committed(world, repo, {README: "See REC-1.1.\n"})
    committed(world, repo, {REC_1: MOVED_TO_2})
    before = at_head(world, repo, ("E-CITE-STALE", README))
    staged(world, repo, {REC_1: MOVED_TO_2.replace("## 2. First", "## 2. Between\n\nMore.\n\n## 3. First")})
    if beside == "beside-a-key":
        configure(world, repo, NAMING.replace('title = "Decisions"', 'title = "Decided"'))
        staged(world, repo, {})
    left_out_in_other_words(world, repo, before, ("E-CITE-STALE", README))


def test_ac74_a_dead_link_whose_target_comes_without_the_heading_is_left_out(world):
    repo = small(world)
    committed(world, repo, {README: "See [the part](target.md#part).\n"})
    before = at_head(world, repo, ("E-LINK-TARGET", README))
    staged(world, repo, {"target.md": "# Target\n"})
    left_out_in_other_words(world, repo, before, ("E-LINK-ANCHOR", README))


def test_ac74_a_directive_that_took_nothing_out_and_states_no_reason_is_left_out(world):
    repo = small(world)
    committed(world, repo, {"guide.md": f"The Engine starts. <!-- {DIRECTIVE} -->\n"})
    before = at_head(world, repo, ("E-IGNORE-UNUSED", "guide.md"))
    write(repo, {NAMES_1: HEADER + ENGINE})
    adopted = world.tessr(repo, "adopt", f"{NAMES_1}#Engine")
    assert adopted.code == 0, adopted.out + adopted.err
    staged(world, repo, {})
    left_out_in_other_words(world, repo, before, ("E-IGNORE-REASON", "guide.md"))


# -- a name or a file that only had to wait for its number ------------------------------------------------------------------

def test_ac74_a_duplicate_name_whose_other_row_goes_is_left_out(world):
    repo = small(world)
    committed(world, repo, {NAMES_1: HEADER + ENGINE, NAMES_2: HEADER + ENGINE})
    before = at_head(world, repo, ("E-NAME-UNREGISTERED", NAMES_1), ("E-NAME-DUPLICATE", NAMES_2))
    staged(world, repo, {NAMES_1: HEADER})
    left_out_in_other_words(world, repo, before, ("E-NAME-UNREGISTERED", NAMES_2))


LOWER, UPPER = "docs/adr/later.md", "docs/adr/LATER.md"


def indexed(world, repo: Path, path: str, text: str) -> None:
    """`path`, holding `text`, added to the index alone: a file system that folds case holds no two such names."""
    write_lf(repo / ".git/one-blob", text)
    blob = world.git(repo, "hash-object", "-w", ".git/one-blob")
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")


def twins(world, repo: Path) -> None:
    """The commit of `LOWER`, as the working tree holds it if it does, and of `UPPER`, in the index alone: two names that
    differ by case alone."""
    if not (repo / LOWER).exists():
        write(repo, {LOWER: "# Later\n"})
    world.git(repo, "add", "-A")
    indexed(world, repo, UPPER, "# Later still\n")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "two names that differ by case alone")


def branched(world) -> Path:
    """`small` on a branch: what it adds with no number is refused there, and told on the default branch (ADR-8.2)."""
    repo = small(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    return repo


def test_ac74_a_file_whose_twin_by_case_goes_is_left_out(world):
    repo = branched(world)
    twins(world, repo)
    before = at_head(world, repo, ("E-FORM-PORTABLE", LOWER), ("E-FORM-PORTABLE", UPPER))
    world.git(repo, "rm", "-q", "--cached", UPPER)
    left_out_in_other_words(world, repo, before, ("E-ENTRY-UNREGISTERED", LOWER))


# -- what only looks like a wait for a number ------------------------------------------------------------------------------------

def drafting(world) -> Path:
    """`small` on a branch that drafts its acts, its line `drafting` committed."""
    repo = small(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    assert world.tessr(repo, "draft", "start").code == 0
    committed(world, repo, {}, "draft every act")
    return repo


def drafted(world, repo: Path, target: str) -> None:
    adopted = world.tessr(repo, "adopt", target)
    assert adopted.code == 0 and "\ndraft\t" in (repo / MOVES).read_text("utf-8"), adopted.out + adopted.err


def test_ac74_a_name_that_waits_and_gains_a_drafted_rival_is_refused_as_a_duplicate(world):
    """The reverse of a duplicate whose other row goes: `docs/n2.md` waited for its number, and the change takes the name
    away from it."""
    repo = drafting(world)
    committed(world, repo, {NAMES_2: HEADER + ENGINE})
    at_head(world, repo, ("E-NAME-UNREGISTERED", NAMES_2))
    write(repo, {NAMES_1: HEADER + ENGINE})
    drafted(world, repo, f"{NAMES_1}#Engine")
    staged(world, repo, {})
    assert_refused_alike(world, repo, [("E-NAME-DUPLICATE", NAMES_2)])


def test_ac74_a_name_that_waits_and_gains_a_rival_is_refused_as_a_duplicate(world):
    repo = small(world)
    committed(world, repo, {NAMES_2: HEADER + ENGINE})
    staged(world, repo, {NAMES_1: HEADER + ENGINE})
    assert_refused_alike(world, repo, [("E-NAME-UNREGISTERED", NAMES_1), ("E-NAME-DUPLICATE", NAMES_2)])


def test_ac74_a_file_that_waits_and_gains_a_twin_by_case_is_refused(world):
    repo = branched(world)
    committed(world, repo, {LOWER: "# Later\n"})
    at_head(world, repo, ("E-ENTRY-UNREGISTERED", LOWER))
    indexed(world, repo, UPPER, "# Later still\n")
    assert_refused_alike(world, repo, [("E-FORM-PORTABLE", LOWER), ("E-FORM-PORTABLE", UPPER)])


def test_ac74_a_file_whose_draft_line_goes_with_its_twin_by_case_is_refused(world):
    """The line taken back, not the twin, is what leaves the file without a number."""
    repo = drafting(world)
    held = (repo / MOVES).read_text("utf-8")
    write(repo, {LOWER: "# Later\n"})
    drafted(world, repo, LOWER)
    twins(world, repo)
    at_head(world, repo, ("E-FORM-PORTABLE", LOWER), ("E-FORM-PORTABLE", UPPER))
    write(repo, {MOVES: held})
    world.git(repo, "add", MOVES)
    world.git(repo, "rm", "-q", "--cached", UPPER)
    assert_refused_alike(world, repo, [("E-ENTRY-UNREGISTERED", LOWER)])


def test_ac74_a_file_that_an_entry_leaves_as_its_twin_by_case_goes_is_refused(world):
    """An exact move brought `REC-1` to `LOWER`; the change puts its file back at the path the Ledger records, and no line
    of the Moves file changes."""
    repo = branched(world)
    world.git(repo, "mv", REC_1, LOWER)
    world.git(repo, "commit", "-q", "-m", "an exact move, followed")
    text = (repo / LOWER).read_text("utf-8")
    twins(world, repo)
    at_head(world, repo, ("E-FORM-PORTABLE", LOWER), ("E-FORM-PORTABLE", UPPER))
    write(repo, {REC_1: text})
    world.git(repo, "add", REC_1)
    world.git(repo, "rm", "-q", "--cached", UPPER)
    assert_refused_alike(world, repo, [("E-ENTRY-UNREGISTERED", LOWER)])


# -- an Entry no file holds, and the file that states its number ---------------------------------------------------------------

def test_ac74_a_file_that_states_the_number_of_an_entry_put_back_is_left_out(world):
    kept = "docs/adr/kept.md"
    repo = small(world)
    write(repo, {kept: "# Kept\n\nText.\n"})
    assert world.tessr(repo, "adopt", kept).code == 0
    committed(world, repo, {}, "adopted")
    states = "docs/adr/REC-3.md"
    committed(world, repo, {kept: None, states: "# Another\n\nNothing alike.\n"})
    before = at_head(world, repo, ("E-ENTRY-UNBOUND", kept), ("E-ENTRY-UNREGISTERED", states))
    staged(world, repo, {kept: "# Kept\n\nText.\n"})
    left_out_in_other_words(world, repo, before, ("E-ENTRY-UNREGISTERED", states))


def test_ac74_an_unbound_entry_whose_prefix_changes_is_left_out(world):
    repo = small(world)
    committed(world, repo, {REC_1: "# One\n\nFirst.\n"})
    committed(world, repo, {REC_2: None})
    before = at_head(world, repo, ("E-ENTRY-UNBOUND", REC_2))
    configure(world, repo, NAMING.replace('"REC"', '"DEC"'))
    staged(world, repo, {})
    left_out_in_other_words(world, repo, before, ("E-ENTRY-UNBOUND", REC_2))


# -- the number of entries of a Registry ----------------------------------------------------------------------------------------

REC_3 = "docs/adr/REC-3.md"
THREE = "# REC-3 — Three\n\nThird.\n"
CAPPED = REGISTRIES.replace('title = "Decisions"\n', 'title = "Decisions"\nlifetime = "temporary"\n') + \
    "\n[registries.adr.shape]\nmax_entries = 1\n"


def crowded(world) -> Path:
    """Three entries under a cap of one: `E-SHAPE-COUNT` stands at the second file in path order, `REC-2`."""
    files = {REC_2: TWO, REC_3: THREE}
    return world.from_template("repo", "caused-crowded", lambda builder, name: landed(builder, files, CAPPED, name))


def test_ac74_a_count_that_another_file_of_the_registry_comes_to_hold_is_left_out(world):
    repo = crowded(world)
    before = at_head(world, repo, ("E-SHAPE-COUNT", REC_2))
    world.git(repo, "mv", REC_1, "docs/adr/one.md")
    left_out_in_other_words(world, repo, before, ("E-SHAPE-COUNT", REC_3))


def test_a_count_located_in_the_file_the_change_edits_is_left_out(world):
    # refs: ADR-8.2, AC-74
    """The count is no finding of that file: the change adds no entry to the Registry."""
    repo = crowded(world)
    staged(world, repo, {REC_2: TWO + "\nOne line more.\n"})
    assert_left_out(world, repo, [("E-SHAPE-COUNT", REC_2)])


def test_ac74_a_count_already_over_the_cap_is_refused_in_a_commit_that_adds_an_entry(world):
    repo = crowded(world)
    fourth = "docs/adr/later.md"
    write(repo, {fourth: "# Later\n\nFourth.\n"})
    assert world.tessr(repo, "adopt", fourth).code == 0
    staged(world, repo, {})
    assert_refused_alike(world, repo, [("E-SHAPE-COUNT", REC_2)])


# -- a rule of an Entry shape ------------------------------------------------------------------------------------------------

def test_ac74_a_cap_the_change_lowers_is_the_key_an_old_entry_broke_already(world):
    """`REC-1` holds more lines than each of the two caps, and `REC-2` more than the lower one alone."""
    def capped(lines: int) -> str:
        return NAMING + f"\n[registries.adr.shape]\nmax_lines = {lines}\n"
    repo = small(world)
    configure(world, repo, capped(3))
    committed(world, repo, {})
    before = at_head(world, repo, ("E-SHAPE-LINES", REC_1))
    configure(world, repo, capped(2))
    staged(world, repo, {})
    left_out_in_other_words(world, repo, before, ("E-SHAPE-LINES", REC_1), [("E-SHAPE-LINES", REC_2)])


# -- a stale entry of a list, beside a change of a list ------------------------------------------------------------------------------

STALE_ITEM = {IGNORE: ignoring(item("E-CITE-UNKNOWN", README, "REC-9"))}
TITLED = REGISTRIES.replace('title = "Decisions"', 'title = "Decided"')
"""Another change of the configuration, which moves no line of it."""
STALE_ENTRY = REGISTRIES + listed_debt(README)


@pytest.mark.parametrize("head,change,stale", [
    pytest.param((REGISTRIES, STALE_ITEM), (TITLED, {}), ("E-IGNORE-STALE", IGNORE), id="item-and-a-title"),
    pytest.param((STALE_ENTRY, {}), (STALE_ENTRY, {IGNORE: "schema = 1\n"}), ("E-DEBT-STALE", CONFIGURATION),
                 id="debt-and-the-ignore-list")])
def test_ac74_a_stale_entry_left_beside_a_change_of_a_list_is_refused(world, head, change, stale):
    """The next control, `an_old_stale_finding`, edits no list and leaves the entry out."""
    repo = landed(world)
    configure(world, repo, head[0])
    committed(world, repo, {README: "See REC-1.\n", **head[1]})
    before = at_head(world, repo, stale)
    configure(world, repo, change[0])
    staged(world, repo, change[1])
    assert "docs/adr" not in world.git(repo, "diff", "--cached", "--name-only"), "no document changes"
    after = assert_refused_alike(world, repo, [stale])
    assert after[0]["message"] == before[0]["message"], "the change makes it neither better nor worse"


# -- two files that state one number ------------------------------------------------------------------------------------------------

RULES = """
[registries.rules]
prefix = "RL"
title = "Rules"
counter_start = 1

[registries.rules.storage]
"""
ROWS = RULES + """kind = "file"
path = "docs/rules.md"

[registries.rules.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
FILES = RULES + """kind = "directory"
path = "docs/rules"
file_name = "{n}-{title}.md"

[registries.rules.shape]
max_lines = 2
"""


RIVAL, OTHER_RIVAL = "docs/rules/1-one.md", "docs/rules/1-two.md"
RIVALS = {RIVAL: "# One\n\nText.\n", OTHER_RIVAL: "# Two\n\nOther.\n"}


def rivals(world) -> Path:
    """`RL-1`, a row until `rules` becomes a folder whose two files, `RIVALS`, state its number: neither is the
    Entry's."""
    repo = landed(world, {"docs/rules.md": "# Rules\n\n## RL-1 — One\n\nText.\n"}, REGISTRIES + ROWS)
    configure(world, repo, REGISTRIES + FILES)
    committed(world, repo, {"docs/rules.md": None, **RIVALS})
    return repo


def test_ac74_a_file_that_becomes_an_entrys_when_its_rival_goes_is_refused_with_its_shape(world):
    repo = rivals(world)
    before = judged(world, repo)[1]
    assert not [error for error in before if error["code"].startswith("E-SHAPE-")], f"neither is an Entry: {before}"
    staged(world, repo, {OTHER_RIVAL: None})
    assert_refused_alike(world, repo, [("E-SHAPE-LINES", RIVAL)])


# -- a base that no check can judge ----------------------------------------------------------------------------------------------------

PLANS = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"
"""


def test_ac74_nothing_is_old_where_no_check_can_judge_head_and_the_change_ends_that(world):
    """`HEAD` declares `plans`, never converged, beside a file with no number: C1 stops there. The commit that removes the
    file touches nothing under `.tessera/`."""
    undecided = "docs/plans/later.md"
    repo = small(world)
    configure(world, repo, NAMING + PLANS)
    committed(world, repo, {undecided: "# Later\n", README: "See REC-9.\n"})
    stopped = judged(world, repo)
    assert stopped[0] != 0 and ("E-CITE-UNKNOWN", README) not in placed(stopped[1]), f"HEAD was judged: {stopped}"
    staged(world, repo, {undecided: None})
    assert_refused_alike(world, repo, [("E-CITE-UNKNOWN", README)])
