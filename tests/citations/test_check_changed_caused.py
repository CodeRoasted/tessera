"""What a change causes is refused by `check --changed` and by the commit hook, wherever the finding is located (ADR-8.2,
AC-74, AC-122, AC-392, ADR-11.4): each test starts from a `HEAD` the full check passes and stages one change, and
`--changed` gives the full check's errors, byte for byte."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.asked import loosened, told
from support.caused import (CONFIGURATION, ENGINE, HEADER, IGNORE, MOVES, NAMES_1, NAMES_2, NAMING, ONE, OTHER, README,
                            REC_1, REC_2, REGISTRIES, TWO, assert_hook, assert_refused_alike, clean, committed,
                            configure, ignoring, item, judged, landed, listed_debt, small, staged, write)
from tessr.citations.directives import IGNORE as DIRECTIVE

Refused = list[tuple[str, str]]
MOVED = "docs/adr/one.md"


def alone(world, repo: Path, files: dict[str, str | None], refused: Refused) -> None:
    """`files`, the one change over a clean `HEAD`, is refused with `refused`."""
    clean(world, repo)
    staged(world, repo, files)
    assert set(world.git(repo, "diff", "--cached", "--name-only", "--no-renames").split("\n")) == set(files)
    assert_refused_alike(world, repo, refused)


# -- an Entry an earlier commit moved --------------------------------------------------------------------------

def moved_earlier(world) -> Path:
    repo = landed(world)
    world.git(repo, "mv", REC_1, MOVED)
    world.git(repo, "commit", "-q", "-m", "an exact move, followed")
    return repo


def test_ac74_a_removed_file_that_an_earlier_commit_moved_is_refused(world):
    alone(world, moved_earlier(world), {MOVED: None}, [("E-ENTRY-UNBOUND", REC_1)])


def test_ac74_a_file_an_earlier_commit_moved_moved_again_and_rewritten_is_refused(world):
    again = "docs/adr/uno.md"
    alone(world, moved_earlier(world), {MOVED: None, again: "# Uno\n\nRewritten from end to end.\n"},
          [("E-ENTRY-UNBOUND", REC_1), ("E-ENTRY-UNREGISTERED", again)])


# -- a line of the Moves file taken back -------------------------------------------------------------------------

def test_ac74_a_relink_line_taken_back_is_refused(world):
    """On its branch. Once the line has landed, `main` itself says where the document is."""
    repo = landed(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    write(repo, {REC_1: None, MOVED: "# One\n\nRewritten from end to end.\n"})
    assert world.tessr(repo, "relink", "REC-1", MOVED).code == 0
    committed(world, repo, {}, "the move and the line that states it")
    alone(world, repo, {MOVES: None}, [("E-ENTRY-UNBOUND", REC_1), ("E-ENTRY-UNREGISTERED", MOVED)])


def test_ac74_a_confirm_line_taken_back_is_refused(world):
    repo = landed(world, {README: "See REC-1.1.\n"})
    write(repo, {REC_1: "# REC-1 — One\n\n## 1. Other\n\nAnother subject.\n"})
    assert world.tessr(repo, "fix", "confirm", "REC-1.1").code == 0
    committed(world, repo, {}, "the edit and the line that states it")
    alone(world, repo, {MOVES: None}, [("E-CITE-IDENTITY", README)])


# -- an item of the ignore list taken back -------------------------------------------------------------------------

UNKNOWN = item("E-CITE-UNKNOWN", README, "REC-9")


def test_ac74_an_ignore_item_removed_is_refused(world):
    repo = landed(world, {README: "See REC-9.\n", IGNORE: ignoring(UNKNOWN)})
    alone(world, repo, {IGNORE: ignoring()}, [("E-CITE-UNKNOWN", README)])


def test_ac74_an_ignore_count_lowered_is_refused(world):
    repo = landed(world, {README: "See REC-9.\n\nAnd REC-9.\n",
                          IGNORE: ignoring(item("E-CITE-UNKNOWN", README, "REC-9", 2))})
    alone(world, repo, {IGNORE: ignoring(UNKNOWN)}, [("E-CITE-UNKNOWN", README)])


# -- a declaration ---------------------------------------------------------------------------------------------------

PLANS = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"
"""


def declared(world, repo: Path, registries: str, refused: Refused) -> None:
    """The configuration changed to `registries`, the one change over a clean `HEAD`, is refused with `refused`."""
    clean(world, repo)
    configure(world, repo, registries)
    world.git(repo, "add", "-A")
    assert world.git(repo, "diff", "--cached", "--name-only") == CONFIGURATION
    assert_refused_alike(world, repo, refused)


def test_ac74_a_prefix_changed_is_refused_at_the_citing_file(world):
    repo = landed(world, {REC_1: "# One\n\nFirst.\n", README: "See REC-1.\n"})
    declared(world, repo, REGISTRIES.replace('"REC"', '"DEC"'), [("E-CITE-STALE", README)])


def test_ac74_a_registry_declared_whose_prefix_a_file_already_uses_is_refused(world):
    declared(world, landed(world, {README: "See PLAN-4.\n"}), REGISTRIES + PLANS, [("E-CITE-UNKNOWN", README)])


def test_ac74_a_storage_path_changed_whose_files_stay_is_refused_at_each_entry(world):
    declared(world, landed(world, {REC_2: TWO}), REGISTRIES.replace("docs/adr", "docs/records"),
             [("E-ENTRY-UNBOUND", "docs/records/REC-1.md"), ("E-ENTRY-UNBOUND", "docs/records/REC-2.md")])


def test_a_storage_path_widened_over_a_file_with_no_number_passes_and_tells_that_file(world):
    # refs: AC-683, ADR-26.2.24.7
    repo = landed(world, {"docs/guide.md": "# Guide\n\nNo number.\n"})
    clean(world, repo)
    configure(world, repo, REGISTRIES.replace("docs/adr", "docs"))
    world.git(repo, "add", "-A")
    full, changed = (world.tessr(repo, "check", "--tree", "staged", *argv, "--json") for argv in ((), ("--changed",)))
    for judged_so in (full, changed):
        assert (judged_so.code, judged_so.json()["errors"], [path for path, _ in told(judged_so.json())]) == (
            0, [], ["docs/guide.md"]), judged_so.out
    assert_hook(world, repo, 0, [])


# -- a name that collides ----------------------------------------------------------------------------------------------

def test_ac74_a_file_added_whose_name_differs_by_case_alone_is_refused_at_the_entry(world):
    """The added file is no candidate of the Registry, by its suffix, so the finding is located at the Entry alone."""
    repo = landed(world)
    clean(world, repo)
    added = "docs/adr/REC-1.MD"
    blob = world.git(repo, "hash-object", "-w", REC_1)
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{added}")
    assert world.git(repo, "diff", "--cached", "--name-only") == added
    assert_refused_alike(world, repo, [("E-FORM-PORTABLE", REC_1)])


def test_ac74_a_row_that_declares_a_name_a_later_file_declares_is_refused_there(world):
    repo = landed(world, {NAMES_1: HEADER, NAMES_2: HEADER + ENGINE}, NAMING)
    alone(world, repo, {NAMES_1: HEADER + ENGINE}, [("E-NAME-DUPLICATE", NAMES_2)])


def test_ac74_a_name_removed_leaves_a_directive_that_takes_nothing_out(world):
    guide = f"The Engine starts. <!-- {DIRECTIVE} a quoted sentence -->\n"
    repo = landed(world, {NAMES_1: HEADER, NAMES_2: HEADER + ENGINE, "guide.md": guide}, NAMING)
    alone(world, repo, {NAMES_2: HEADER}, [("E-ENTRY-UNBOUND", NAMES_2), ("E-IGNORE-UNUSED", "guide.md"),
                                        ("E-NAME-UNBOUND", NAMES_2)])


def retired_name(world) -> Path:
    """`docs/n2.md` declares a retired name, which `guide.md` writes."""
    repo = small(world)
    committed(world, repo, {NAMES_2: HEADER + ENGINE, "guide.md": "The Engine starts.\n"})
    for argv in (("adopt", f"{NAMES_2}#Engine"), ("retire", "GLOBAL-1", "--force")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, done.out + done.err
    committed(world, repo, {}, "the name retired")
    return repo


def test_ac74_a_retired_name_whose_row_goes_is_refused_where_it_is_written(world):
    alone(world, retired_name(world), {NAMES_2: HEADER}, [("E-CITE-NAME-RETIRED", "guide.md")])


def test_ac74_a_retired_name_held_as_debt_whose_row_comes_back_leaves_the_entry_stale(world):
    repo = retired_name(world)
    configure(world, repo, NAMING + listed_debt("guide.md"))
    committed(world, repo, {NAMES_2: HEADER}, "the row removed, the finding accepted")
    alone(world, repo, {NAMES_2: HEADER + ENGINE}, [("E-DEBT-STALE", CONFIGURATION)])


# -- the form of an Entry -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("title,again", [("## 2. Second", "## 1. Second"), ("## 1. First", "## 1. Before\n\nPut first.\n\n## 1. First")],
                         ids=["after", "before"])
def test_ac74_a_heading_that_takes_the_label_of_a_cited_one_is_refused_at_the_citing_file(world, title, again):
    """The cited section stands as it was, and two headings hold its label."""
    text = ONE + "\n## 2. Second\n\nMore.\n"
    repo = landed(world, {REC_1: text, README: "See REC-1.1.\n"})
    alone(world, repo, {REC_1: text.replace(title, again)}, [("E-CITE-SECTION", README), ("E-FORM-LABEL", REC_1)])


# -- a Draft ---------------------------------------------------------------------------------------------------------------

DRAFTED = "REC-draft-abc123-1"
DRAFT = f"docs/adr/{DRAFTED}.md"
DRAFT_TEXT = f"# {DRAFTED} — Later\n\n## 1. Kept\n\nText.\n\n## 2. Cited\n\nMore.\n"


@pytest.mark.parametrize("cited,after,code", [
    pytest.param(DRAFTED, None, "E-CITE-PROVISIONAL", id="the-draft"),
    pytest.param(f"{DRAFTED}.2", DRAFT_TEXT.split("## 2.")[0], "E-CITE-SECTION", id="its-section")])
def test_ac74_a_draft_or_a_section_of_it_removed_is_refused_at_the_citing_file(world, cited, after, code):
    repo = landed(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    committed(world, repo, {DRAFT: DRAFT_TEXT, README: f"See {cited}.\n"}, "a Draft and its citation")
    alone(world, repo, {DRAFT: after}, [(code, README)])


# -- an accepted finding -------------------------------------------------------------------------------------------------------

ACCEPTED = pytest.mark.parametrize("accepted", ["item", "debt", "history", "exclude"])


def accepting(world, accepted: str) -> Path:
    """A branch whose one commit, not landed, accepts the finding the default branch holds in `README.md`."""
    repo = landed(world, {README: "See REC-9.\n"})
    world.git(repo, "checkout", "-q", "-b", "topic")
    if accepted == "item":
        write(repo, {IGNORE: ignoring(UNKNOWN)})
    else:
        configure(world, repo, f'{REGISTRIES}\n[citations]\n{accepted} = ["{README}"]\n')
    committed(world, repo, {}, "accept the finding")
    clean(world, repo)
    return repo


@ACCEPTED
def test_ac74_a_file_added_over_a_branch_whose_one_change_accepts_a_finding_passes(world, accepted):
    """The branch's own lists judge it whatever else it changes (ADR-8.2): the acceptance holds beside the next file."""
    repo = accepting(world, accepted)
    staged(world, repo, {OTHER: "Any other file.\n"})
    assert judged(world, repo) == judged(world, repo, "--changed") == (0, [])
    assert_hook(world, repo, 0, [])


@ACCEPTED
def test_ac74_an_acceptance_removed_beside_another_file_is_refused_with_the_finding(world, accepted):
    repo = accepting(world, accepted)
    if accepted == "item":
        write(repo, {IGNORE: None})
    else:
        configure(world, repo, REGISTRIES)
    staged(world, repo, {OTHER: "Any other file.\n"})
    assert_refused_alike(world, repo, [("E-CITE-UNKNOWN", README)])


SECOND = ONE + "\n## 2. Second\n\nAdded.\n"
CLEARED = {
    "in-its-file": ("See REC-1.2.\n", "E-CITE-SECTION", "REC-1.2", {README: "See REC-1.1.\n"}),
    "by-the-section-it-cites": ("See REC-1.2.\n", "E-CITE-SECTION", "REC-1.2", {REC_1: SECOND}),
}


@pytest.mark.parametrize("cleared", CLEARED)
def test_ac74_ac122_an_ignore_item_whose_finding_the_change_clears_is_refused(world, cleared):
    text, code, address, change = CLEARED[cleared]
    repo = landed(world, {README: text, IGNORE: ignoring(item(code, README, address))})
    alone(world, repo, change, [("E-IGNORE-STALE", IGNORE)])


@pytest.mark.parametrize("cleared", [*CLEARED, "by-the-file-it-links-to"])
def test_ac74_ac392_a_debt_entry_whose_finding_the_change_clears_is_refused(world, cleared):
    text, _, _, change = CLEARED.get(cleared, ("See [the target](target.md).\n", None, None,
                                               {"target.md": "The target.\n"}))
    repo = landed(world, {README: text}, REGISTRIES + listed_debt(README))
    alone(world, repo, change, [("E-DEBT-STALE", CONFIGURATION)])


def test_ac74_a_cleared_finding_whose_item_goes_with_it_passes(world):
    """The control of the two tests above: the commit that clears the finding and drops its item causes nothing."""
    repo = landed(world, {README: "See REC-1.2.\n", IGNORE: ignoring(item("E-CITE-SECTION", README, "REC-1.2"))})
    clean(world, repo)
    staged(world, repo, {REC_1: SECOND, IGNORE: None})
    assert judged(world, repo) == judged(world, repo, "--changed") == (0, [])
    assert world.tessr(repo, "system", "pre-commit").code == 0


# -- a finding the commit brings, and what would accept it ----------------------------------------------------------------------------

def test_ac122_a_finding_and_its_item_in_one_commit_pass_and_the_item_is_told(world):
    # refs: AC-122, AC-681
    repo = small(world)
    staged(world, repo, {"new.md": "See REC-9.\n", IGNORE: ignoring(item("E-CITE-UNKNOWN", "new.md", "REC-9"))})
    for argv in ((), ("--changed",)):
        passed = world.tessr(repo, "check", "--tree", "staged", *argv, "--json")
        payload = passed.json()
        assert (passed.code, payload["errors"], [(each["code"], each["location"].split(":")[0]) for each in payload["ignored"]],
                loosened(payload)) == (0, [], [("E-CITE-UNKNOWN", "new.md")],
                                       [("ignore", "+= E-CITE-UNKNOWN of REC-9 in new.md, reason: Quoted.")]), passed.out
    assert_hook(world, repo, 0, [])


def test_ac122_a_finding_and_a_directive_in_one_commit_pass_and_the_directive_is_counted(world):
    repo = small(world)
    staged(world, repo, {"new.md": f"See REC-9. <!-- {DIRECTIVE} a quoted sentence -->\n"})
    assert judged(world, repo) == judged(world, repo, "--changed") == (0, [])
    assert world.tessr(repo, "system", "pre-commit").code == 0
    printed = world.tessr(repo, "check", "--tree", "staged").out
    assert "directives: 1 line unread in 1 file, 1 token on them (tessr check --json lists them)" in printed.splitlines(), \
        printed
