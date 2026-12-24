"""What git's `post-rewrite` hook says once a rebase or an amend is made (ADR-26.2.18, AC-draft-0b0003-2): the Citations it
moved, once, with one line for each of the two meanings, and nothing where it moved none. Git runs the hook that `tessr
setup hooks` wrote, so each test reads what the author's own command prints."""

from __future__ import annotations

import subprocess

import pytest

from support.rewritten import (BEFORE, CITING, CONFIGURATION, DEC_1, DEC_2, NOTES, ROWS, SCOPE, SETTLE, SHIFTED, STALE,
                               Desk, alike, anchor, desk, either, every, forked, listing, moved, said)
from support.world import run_bounded

QUIET = ("-c", "core.hooksPath=/dev/null")


def told(old: str, step: str = "rebase") -> list[str]:
    """What the hook says of the first fixture."""
    return [moved(step, old), either(old), anchor(), f"tessr: the {step} is made, and {SETTLE}"]


def unchecked(old: str, step: str = "rebase") -> str:
    return (f"tessr: the {step} is made, and what it moved is not checked: once the above is settled, run: tessr check "
            f"--was {old[:12]}")


# -- each operation, once ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("command", [("rebase", "main"), ("rebase", "--apply", "main"),
                                     ("pull", "--rebase", "origin", "main")],
                         ids=["rebase", "apply", "pull"])
def test_a_rebase_that_moves_a_citation_says_so_once_it_is_made(world, command):
    # refs: AC-draft-0b0003-2, ADR-26.2.18, UG-10.2
    here, old = forked(world)
    assert here.said(*command) == told(old)
    assert here.at() != old and here.must("status", "--porcelain") == "", "the rebase stands"


def test_a_rebase_onto_another_base_says_the_same(world):
    # refs: AC-draft-0b0003-2
    here = desk(world)
    here.topic({"other.md": "Not cited.\n"}, name="under")
    old = here.topic({NOTES: CITING}, start="under")
    here.land({DEC_1: SHIFTED})
    assert here.said("rebase", "--onto", "main", "under", "topic") == told(old)


def test_a_rebase_of_several_commits_stopped_on_a_conflict_says_it_once_at_its_end(world):
    # refs: AC-draft-0b0003-2
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING}, {"other.md": "One, of the branch.\n"}, {"last.md": "Last.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    assert here.said("rebase", "main", code=1) == []
    here.write({"other.md": "One, of both.\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    assert here.said("rebase", "--continue") == told(old)


def test_an_aborted_rebase_says_nothing(world):
    # refs: AC-draft-0b0003-2
    """Then the same rebase is ended, and speaks."""
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING}, {"other.md": "One, of the branch.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    assert here.said("rebase", "main", code=1) == []
    assert here.said("rebase", "--abort") == [] and here.at() == old
    assert here.said("rebase", "main", code=1) == []
    assert here.said("rebase", "--skip") == told(old), "the commit that conflicts is dropped, the other rewritten"


def test_an_amend_that_inserts_the_item_says_the_amend_is_made(world):
    # refs: AC-draft-0b0003-2
    here = desk(world)
    old = here.topic({NOTES: CITING})
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == told(old, "amend")


def test_an_amend_and_a_reword_inside_an_interactive_rebase_wait_for_its_end(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    old = here.topic({NOTES: CITING}, {"other.md": "Two.\n"})
    here.land({DEC_1: SHIFTED})
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak -e '1s/^pick/edit/' -e '2s/^pick/reword/'")
    assert here.said("rebase", "-i", "main") == [], "it stops at the first commit, to be edited"
    here.write({"first.md": "One more file.\n"})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-edit") == []
    assert here.said("rebase", "--continue") == told(old), "said once, the reword's own hook silent"


def test_an_amend_that_moves_a_citation_inside_a_rebase_is_told_at_the_rebases_end(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    old = here.topic({NOTES: CITING}, {"other.md": "Two.\n"})
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak -e '1s/^pick/edit/'")
    assert here.said("rebase", "-i", "HEAD~2") == [], "it stops at the first commit, to be edited"
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == [], "the amend is a step of the rebase"
    assert here.said("rebase", "--continue") == told(old)


def test_in_local_mode_a_rebase_of_the_default_branch_itself_is_judged(world):
    # refs: AC-draft-0b0003-2, ADR-6.2
    """The Default branch holds the rewritten commits: they are those that O does not hold."""
    here = desk(world, local=True)
    here.topic({DEC_1: SHIFTED}, name="other")
    here.must("switch", "-q", "main")
    old = here.commit({NOTES: CITING})
    assert here.said("rebase", "other") == told(old)


# -- the words -----------------------------------------------------------------------------------------------------------------

def test_two_items_moved_are_offered_one_anchor_line_and_the_choice_takes_both(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.24.7
    here, old = forked(world, ROWS)
    lines = here.said("rebase", "main")
    assert lines[:4] == [moved("rebase", old, "notes.md:1:3"), every(old, "DEC-1.1", "New."),
                         moved("rebase", old, "notes.md:2:3", "DEC-1.2", "Beta.", "DEC-1.3"),
                         every(old, "DEC-1.2", "Alpha.")]
    assert lines.count(anchor(more=1)) == 1 and lines[-1] == f"tessr: the rebase is made, and {SETTLE}", lines
    assert [line for line in lines if line.startswith("tessr: notice[rewrite]: each choice above takes all of these lines: to "
                                                      "repair some and keep the others, first write the expected address in "
                                                      "each line to repair")], lines
    assert len(lines) == 7, lines


def test_an_item_that_main_gave_an_anchor_is_offered_none(world):
    # refs: AC-draft-0b0003-2
    here, old = forked(world, after=listing("New.", "{#alpha} Alpha.", "Beta."))
    lines = here.said("rebase", "main")
    assert lines and "expected DEC-1.alpha, found DEC-1.1" in lines[0] and not any("notice[anchor]" in line for line in lines), \
        lines


def test_an_item_reworded_on_main_is_told_with_the_command_that_takes_a_new_address(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.24.7
    here, old = forked(world, after=listing("Alpha, at last.", "Beta."))
    lines = here.said("rebase", "main")
    assert lines[0].startswith("tessr: error[E-CITE-IDENTITY]: notes.md:1:10: ") and \
        f"your rebase of {old[:12]}" in lines[0], lines
    assert lines[1] == (f'  next: if you meant "Alpha.": tessr fix renumber --was {old[:12]} --plan DEC-1.1=<its new '
                        'address>; if you meant "Alpha, at last.": nothing to do')
    assert lines[-1] == f"tessr: the rebase is made, and {SETTLE}"


def test_a_heading_renamed_that_is_cited_by_its_slug_is_refused_by_every_check(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    old = here.topic({NOTES: "It is DEC-2.reach.\n"})
    here.land({DEC_2: SCOPE.replace("Reach", "Extent")})
    lines = here.said("rebase", "main")
    assert lines[0].startswith("tessr: error[E-CITE-STALE]: notes.md:1:7: ") and "expected DEC-2.extent, " in lines[0], lines
    assert lines[1:] == [f"  next: tessr fix --was {old[:12]}", "tessr: the rebase is made: settle this before you push"]
    assert [place for _, place, *_ in here.verdict("--tree", "HEAD")] == ["notes.md:1:7"], "`check` refuses the place too"


def test_a_row_dropped_by_the_solution_of_a_conflict_is_a_notice_and_no_finding(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18, UGD-8
    here = desk(world)
    here.land({NOTES: "Rows.\n"})
    old = here.topic({NOTES: "Rows.\n" + ROWS})
    here.land({DEC_1: SHIFTED, NOTES: "The rows.\n"})
    assert here.said("rebase", "main", code=1) == []
    here.write({NOTES: "The rows.\n- DEC-1.2\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    assert here.said("rebase", "--continue") == alike(old, 1)
    direct = post_rewrite(here, "rebase", f"{old} {here.at()}\n")
    assert direct.returncode == 0 and said(direct.stdout + "\n" + direct.stderr) == alike(old, 1), "the hook exits 0"


def post_rewrite(here: Desk, word: str, lines: str):
    ran = run_bounded(["tessr", "system", "post-rewrite", word], cwd=here.repo, env=here.world.env, input=lines.encode(),
                      capture_output=True)
    return subprocess.CompletedProcess(ran.args, ran.returncode, ran.stdout.decode("utf-8"), ran.stderr.decode("utf-8"))


# -- nothing to say -----------------------------------------------------------------------------------------------------------

def test_an_amend_that_adds_a_row_alike_under_unchanged_titles_says_nothing(world):
    # refs: AC-draft-0b0003-2, ADR-6.2
    here = desk(world)
    here.topic({NOTES: ROWS})
    here.write({NOTES: ROWS + "- DEC-1.1\n"})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-edit") == []
    here.land({DEC_1: SHIFTED})
    assert len(here.said("rebase", "main")) > 1, "the same rows, moved, are told"


@pytest.mark.parametrize("notes, after", [
    (CITING, {DEC_1: listing("Alpha.", "Beta.", "Gamma.")}),
    ("It is DEC-2.\n", {DEC_1: SHIFTED}),
    ("See DEC-9.\n", {DEC_1: SHIFTED}),
], ids=["same-title", "a-whole-document", "a-finding-of-check"])
def test_a_rebase_and_an_amend_that_move_no_citation_say_nothing(world, notes, after):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    """The last branch cites a number never given: `check` says so, so the hook does not."""
    here = desk(world)
    here.topic({NOTES: notes, "moved.md": CITING})
    here.land(after)
    lines = here.said("rebase", "main")
    if after == {DEC_1: SHIFTED}:
        assert [line for line in lines if "error[" in line and "moved.md:1:10" not in line] == [], lines
        assert lines, "the line that moved, beside it, is told"
    else:
        assert lines == []
    here.write({"more.md": "More.\n"})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == []


def test_an_amend_of_the_first_commit_and_a_commit_with_no_configuration_say_nothing(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    here.must("switch", "-q", "--orphan", "alone")
    here.commit({NOTES: CITING})
    here.write({NOTES: CITING + "More.\n"})
    assert here.said("commit", "-a", "--amend", "--no-verify", "--no-edit") == [], "no configuration, and a first commit"
    here.must("switch", "-q", "main")
    here.must("switch", "-q", "--orphan", "configured")
    here.must("checkout", "main", "--", ".")
    here.commit({NOTES: CITING})
    here.write({DEC_1: SHIFTED})
    assert here.said("commit", "-a", "--amend", "--no-verify", "--no-edit") == [], "a first commit"


def test_left_alone_it_is_said_once_and_asked_again_by_hand(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18, UG-10.2
    here, old = forked(world)
    assert here.said("rebase", "main") == told(old)
    assert here.check_lines() == [] and here.check_lines("--tree", "HEAD") == []
    here.write({"more.md": "More.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "more") == []
    assert here.said("commit", "--amend", "-m", "more, said better") == []
    here.land({"main.md": "Main moves.\n"})
    assert here.said("rebase", "main") == []
    assert here.check_lines("--tree", "HEAD", "--was", old, code=1) == [moved("rewrite", old), either(old)]


# -- when it cannot judge ----------------------------------------------------------------------------------------------------------

def test_a_shallow_clone_says_what_is_not_checked_and_judges_once_it_is_whole(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    team = desk(world)
    repo = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", f"file://{team.remote}", str(repo))
    world.clones.append(repo)
    here = Desk(world, repo, team.remote)
    for argv in (("setup", "hooks"), ("system", "fetch")):
        done = here.tessr(*argv)
        assert done.code == 0, done.out + done.err
    old = here.topic({NOTES: CITING})
    team.land({DEC_1: SHIFTED})
    here.must("fetch", "-q", "origin", "main")
    lines = here.said("rebase", "origin/main")
    assert here.must("rev-parse", "--is-shallow-repository") == "true"
    assert lines == [*here.check_lines("--tree", "HEAD", code=2), unchecked(old)] and len(lines) == 3, lines
    here.must("fetch", "-q", "--unshallow")
    assert here.told(old) == [STALE]


def test_a_broken_configuration_is_refused_and_what_the_rebase_moved_is_not_checked(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    old = here.topic({NOTES: CITING, CONFIGURATION: "schema = 15\n[project\n"})
    here.land({DEC_1: SHIFTED})
    lines = here.said("rebase", "main")
    assert lines and lines[0].startswith("tessr: error[E-CONFIG-") and lines[-1] == unchecked(old), lines


def test_a_tool_that_passes_no_line_on_is_refused(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    for word in ("rebase", "amend"):
        done = post_rewrite(here, word, "")
        assert done.returncode == 1 and "tessr: error[E-CLI-USAGE]: " in done.stderr, done.stdout + done.stderr
        assert "git gives this hook one line per rewritten commit, and none came: what the rebase or the amend moved is not " \
               "checked" in done.stderr, done.stderr
        assert "  next: have the tool that runs this hook pass its standard input to the command\n" in done.stderr


def test_the_repair_the_hook_prints_and_its_commit_end_it(world):
    # refs: AC-draft-0b0003-2, UG-10.2
    here, old = forked(world)
    command = here.said("rebase", "main")[1].split('if you meant "Alpha.": ')[1].split("; ")[0]
    done = here.sh(command)
    assert done.returncode == 0 and here.read() == "Alpha is DEC-1.2.\n", done.stdout + done.stderr
    here.must("add", NOTES)
    assert here.said("commit", "--amend", "--no-edit") == []
    assert here.told(old) == [] and here.must("show", f"main:{DEC_1}") + "\n" == SHIFTED != BEFORE
