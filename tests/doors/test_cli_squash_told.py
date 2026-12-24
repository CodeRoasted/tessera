"""A squash is told as soon as it is staged (ADR-26.2.18, AC-draft-0b0003-3): git runs the `post-merge` hook that `tessr
setup hooks` wrote, while `SQUASH_MSG` still names the old commits. Then what the author does next: he commits, or he
resets, switches branch, stashes, commits a part; and an abandoned squash, whose text a later merge must not read. The
refusal of the commit itself: test_cli_squash_hook.py."""

from __future__ import annotations

import pytest

from support.rewritten import (CITING, CONFIGURATION, DEC_1, KEEP, NOTES, REGISTRIES, ROWS, SHIFTED, SOME_STAGED, STAGED,
                               STALE, UNHOOKED, Desk, anchor, desk, either, every, forked, kept, listing, moved, said)
from support.world import write_lf

RIGHT = "Alpha is DEC-1.2.\n"
STOPPED = ["tessr: notice[squash]: this squash stopped on a conflict: what it moved is not checked yet",
           "  next: resolve it and stage it, then: tessr check --tree staged"]
MISSING = "f" * 40


def told(old: str) -> list[str]:
    return [moved("squash", old), either(None), anchor(), STAGED]


def on_main(world, notes: str = CITING, after: str = SHIFTED) -> tuple[Desk, str]:
    """The fixture, `main` checked out and nothing merged yet."""
    here, old = forked(world, notes, after)
    here.must("switch", "-q", "main")
    return here, old


def squash_text(here: Desk):
    return here.repo / here.must("rev-parse", "--git-path", "SQUASH_MSG")


# -- told when it is staged ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("command", [("merge", "--squash", "topic"), ("-c", "pull.rebase=false", "pull", "--squash", "origin", "topic")], ids=["merge", "pull"])
def test_the_squash_is_told_as_soon_as_it_is_staged_and_its_repair_ends_it(world, command):
    # refs: AC-draft-0b0003-3, ADR-26.2.18, UG-10.2
    here, old = on_main(world)
    here.must("push", "-q", "origin", "topic")
    head = here.at()
    assert here.said(*command) == told(old)
    assert here.at() == head and here.must("diff", "--cached", "--name-only") == NOTES, "staged, as git leaves it"
    done = here.sh("tessr fix")
    assert done.returncode == 0 and here.read() == RIGHT, done.stdout + done.stderr
    here.must("add", "-A")
    assert here.said("commit", "--no-edit") == []


def test_two_lines_are_told_with_the_choice_that_takes_both(world):
    # refs: AC-draft-0b0003-3, ADR-26.2.18, ADR-26.2.24.7
    here, old = on_main(world, ROWS)
    assert here.said("merge", "--squash", "topic") == [
        moved("squash", old, "notes.md:1:3"), every(None, "DEC-1.1", "New."),
        moved("squash", old, "notes.md:2:3", "DEC-1.2", "Beta.", "DEC-1.3"), every(None, "DEC-1.2", "Alpha."),
        SOME_STAGED, anchor(more=1), STAGED]


def test_the_choice_told_when_it_is_staged_keeps_the_line_too(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here, old = on_main(world)
    lines = here.said("merge", "--squash", "topic")
    assert len(lines) == 4, f"the squash says nothing: {lines}"
    done = here.sh(lines[1].split('if you meant "New.": ')[1])
    assert done.returncode == 0 and kept(old)[0] in said(done.stdout + "\n" + done.stderr), done.stdout + done.stderr
    assert here.must("show", f"HEAD:{NOTES}") == CITING.strip()


def test_only_what_the_squash_moved_is_told_there(world):
    # refs: AC-draft-0b0003-3, ADR-26.2.18
    """The branch also cites a number never given: that finding is the commit hook's."""
    here, _ = on_main(world)
    here.must("switch", "-q", "topic")
    old = here.commit({"other.md": "See DEC-9.\n"})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic") == told(old)
    assert "E-CITE-UNKNOWN" in "".join(here.said("commit", code=1))


@pytest.mark.parametrize("notes, after", [(CITING, listing("Alpha.", "Beta.", "Gamma.")), ("See DEC-9.\n", SHIFTED)],
                         ids=["same-address", "a-finding-of-another-kind"])
def test_a_squash_that_moves_nothing_prints_nothing(world, notes, after):
    # refs: AC-draft-0b0003-3, ADR-26.2.18
    """Beside the same squash of a line that moved, which is told."""
    here, _ = on_main(world, notes, after)
    assert here.said("merge", "--squash", "topic") == []
    here.must("reset", "-q", "--hard")
    old = here.topic({"moved.md": CITING}, name="cites", start="main~1")
    here.land({DEC_1: listing("Newer.", "Alpha.", "Beta.")})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "cites")[:1] == [moved("squash", old, "moved.md:1:10")]


def test_a_squash_that_cannot_be_judged_says_so_with_the_command_that_asks_again(world):
    # refs: ADR-26.2.18, UGD-7
    here = desk(world)
    old = here.topic({NOTES: CITING, CONFIGURATION: "schema = 15\n[project\n"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    lines = here.said("merge", "--squash", "topic")
    assert len(lines) > 1, f"silence reads as a pass: {lines}"
    assert lines[0].startswith("tessr: error[E-CONFIG-")
    assert lines[-1] == ("tessr: what this squash moved is not checked: once the above is settled, run: tessr check --tree "
                         f"staged --was {old[:12]}")


# -- a conflict ------------------------------------------------------------------------------------------------------------------

def test_a_squash_that_stops_on_a_conflict_says_it_is_not_checked_yet(world):
    # refs: AC-draft-0b0003-3, ADR-26.2.18
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING, "other.md": "One, of the branch.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic", code=1) == STOPPED
    here.write({"other.md": "One, of both.\n"})
    here.must("add", "-A")
    assert here.check_lines("--tree", "staged", code=1)[:2] == [moved("squash", old), either(None)]


def test_a_conflict_of_a_squash_that_changes_no_judged_path_says_nothing(world):
    # refs: ADR-26.2.18
    here = desk(world)
    here.land({"tool.bin": "\0one\n"})
    here.topic({"tool.bin": "\0two\n"})
    here.land({"tool.bin": "\0three\n"})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic", code=1) == []
    here.must("reset", "-q", "--hard")
    here.must("switch", "-q", "topic")
    here.commit({NOTES: CITING})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic", code=1) == STOPPED, "the same conflict beside a citing file"


# -- once git has forgotten it -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("acts", [
    [("reset", "-q")],
    [("switch", "-q", "-c", "new")],
    [("stash", "-q", "-u"), ("stash", "pop", "-q")],
    [("commit", "-q", "-m", "part", "z.md")],
], ids=["reset", "switch", "stash", "a-part"])
def test_a_squash_put_aside_was_told_and_a_command_still_asks(world, acts):
    # refs: AC-draft-0b0003-3, ADR-6.2, UG-10.2
    here = desk(world)
    old = here.topic({NOTES: CITING, "z.md": "Of the branch.\n"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic") == told(old), "told before git forgets"
    for act in acts:
        assert here.said(*act) == []
    here.must("add", "-A")
    assert here.check_lines("--tree", "staged", "--was", "topic", code=1)[:1] == [moved("rewrite", old)]
    assert here.said("commit", "-m", "the rest") == [], "no hook knows of the squash any more"
    assert here.verdict("--tree", "HEAD") == []


@pytest.mark.parametrize("acts", [
    [("reset", "-q", "--", ".")],
    [("stash", "push", "-q", "--", NOTES), ("stash", "pop", "-q")],
], ids=["reset-the-paths", "stash-the-path"])
def test_a_squash_that_git_still_knows_is_refused_at_its_commit(world, acts):
    # refs: ADR-6.2, ADR-26.2.18
    here, old = on_main(world)
    assert here.said("merge", "--squash", "topic") == told(old)
    for act in acts:
        assert here.said(*act) == []
    here.must("add", "-A")
    assert here.said("commit", code=1) == told(old)[:3]


@pytest.mark.parametrize("acts, was", [
    ([("cherry-pick", "topic")], "topic"),
    ([("merge", "-q", "--squash", "topic"), ("commit", "-q", "--no-verify", "--no-edit")], "topic"),
    ([("switch", "-q", "topic"), (*UNHOOKED, "rebase", "-q", "main")], "ORIG_HEAD"),
], ids=["cherry-pick", "no-verify", "a-clone-with-no-hook"])
def test_each_command_of_the_table_asks_after_the_act_of_its_row(world, acts, was):
    # refs: UG-10.2, ADR-6.2
    here, _ = on_main(world)
    for act in acts:
        here.must(*act)
    assert here.verdict() == [], "the check told nothing is green"
    assert here.verdict("--was", was) == [STALE]


def test_a_branch_squashed_by_its_host_is_asked_about_once_main_is_pulled(world):
    # refs: UG-10.2, ADR-6.2
    here, _ = on_main(world)
    host = world.root / "host"
    world.git(world.root, "clone", "-q", str(here.remote), str(host))
    here.must("push", "-q", "origin", "topic")
    world.git(host, "fetch", "-q")
    world.git(host, "merge", "-q", "--squash", "origin/topic")
    world.git(host, "commit", "-q", "-m", "Cite the first rule (#1)")
    world.git(host, "push", "-q", "origin", "main")
    assert here.said("pull", "-q") == []
    assert here.verdict() == [] and here.verdict("--was", "topic") == [STALE]


# -- the section that was dropped ------------------------------------------------------------------------------------------------------

def _dropped(world, notes: str) -> tuple[Desk, str]:
    """`main` ends Alpha with a line of its own, and New takes the place; `topic`, checked out, cites Alpha."""
    here = desk(world)
    here.commit({"use.md": CITING})
    old = here.topic({NOTES: notes})
    here.must("switch", "-q", "main")
    here.write({DEC_1: listing("New.", "Beta.")})
    ended = here.tessr("fix", "renumber", "DEC-1.1=-")
    assert ended.code == 0, ended.out + ended.err
    here.commit({"use.md": "Nothing is cited.\n"}, "Alpha is dropped")
    here.must("push", "-q", "origin", "main")
    here.must("switch", "-q", "topic")
    return here, old


def _repair(keep: str) -> str:
    return f'  next: if you meant "Alpha.": correct or remove the citation; if you meant "New.": {keep}'


def test_a_dropped_section_is_asked_about_when_the_squash_is_staged_and_when_it_is_committed(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.18, ADR-26.2.24.7
    here, old = _dropped(world, CITING)
    here.must("switch", "-q", "main")
    lines = here.said("merge", "--squash", "topic")
    assert len(lines) > 2, f"the squash says nothing: {lines}"
    assert lines[0].startswith("tessr: error[E-CITE-DROPPED]: notes.md:1:10: ") and f"your squash of {old[:12]}" in lines[0]
    assert lines[1] == _repair(KEEP) and lines[-1] == STAGED
    assert here.said("commit", code=1)[:2] == lines[:2]


@pytest.mark.parametrize("meant", ["Alpha.", "New."])
def test_each_choice_of_a_dropped_section_is_followed_to_its_landing(world, meant):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.24.7
    here, old = _dropped(world, CITING)
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    refused = here.said("commit", code=1)
    assert refused[1] == _repair(KEEP)
    if meant == "New.":
        done = here.sh(refused[1].split('if you meant "New.": ')[1])
        assert done.returncode == 0 and "\n".join(kept(old)) in done.stdout + done.stderr, done.stdout + done.stderr
    else:
        here.write({NOTES: "Alpha is gone.\n"})
        here.must("add", "-A")
        assert here.said("commit", "--no-edit") == []
    here.must("push", "-q", "origin", "main")
    assert here.verdict("--tree", "HEAD") == [] == here.verdict("--tree", "default")
    here.write({"more.md": "More.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "more") == [], "and it is never asked again"


def test_a_dropped_section_is_asked_about_after_a_rebase_too(world):
    # refs: AC-draft-0b0003-2, ADR-6.2, ADR-26.2.24.7
    here, old = _dropped(world, CITING)
    lines = here.said("rebase", "main")
    assert lines[0].startswith("tessr: error[E-CITE-DROPPED]: notes.md:1:10: ") and f"your rebase of {old[:12]}" in lines[0], lines
    assert lines[1] == _repair("nothing to do")
    here.write({"more.md": "More.\n"})
    here.must("add", "-A")
    assert here.said("commit", "-m", "more") == [], "nothing to do is enough"


# -- several branches ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("order", [("topic", "side"), ("side", "topic")], ids=["topic-first", "side-first"])
def test_a_line_that_two_squashed_branches_hold_by_one_commit_is_told_once(world, order):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The finding names the first of the two heads in the order of their ids, whatever the command's."""
    here = desk(world)
    here.topic({NOTES: CITING})
    side = here.topic({"side.md": "Of a colleague.\n"}, name="side", start="topic")
    here.must("switch", "-q", "topic")
    topic = here.commit({"other.md": "Not cited.\n"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", *order) == told(min(side, topic))


# -- a squash that was abandoned -------------------------------------------------------------------------------------------------------

def _abandoned(world, absent: bool) -> tuple[Desk, str]:
    """A squash whose files are taken back one by one, which leaves git's text; `absent`: it names a commit that the clone
    does not hold too. A branch `side`, that cites nothing moved, waits."""
    here = desk(world)
    here.topic({"side.md": "Not cited.\n"}, name="side")
    old = here.topic({NOTES: CITING})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    here.must("reset", "-q", "--", ".")
    (here.repo / NOTES).unlink()
    text = squash_text(here)
    if absent:
        write_lf(text, text.read_text("utf-8") + f"\ncommit {MISSING}\nAuthor: Someone\n\n    lost\n")
    assert text.is_file() and here.must("status", "--porcelain") == ""
    return here, old


@pytest.mark.parametrize("absent", [False, True], ids=["held", "absent"])
def test_a_merge_made_while_an_old_squash_text_stands_says_nothing_of_it(world, absent):
    # refs: AC-draft-0b0003-3, ADR-6.2, ADR-26.2.18
    here, _ = _abandoned(world, absent)
    assert here.said("merge", "--no-ff", "--no-edit", "side") == []
    assert len(here.must("rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "the merge is made"


def test_a_fast_forward_made_while_an_old_squash_text_stands_says_nothing_of_it(world):
    # refs: ADR-26.2.18
    here, _ = _abandoned(world, absent=True)
    here.must("switch", "-q", "-c", "ahead")
    here.commit({"ahead.md": "Not cited.\n"})
    text = squash_text(here)
    here.must("switch", "-q", "main")
    write_lf(text, f"Squashed commit of the following:\n\ncommit {MISSING}\nAuthor: Someone\n\n    lost\n")
    assert here.said("merge", "--ff-only", "ahead") == []


def test_the_merge_of_a_branch_whose_squash_was_abandoned_is_judged_as_a_merge(world):
    # refs: AC-draft-0b0003-3, ADR-6.2, AC-243
    """The words are the merge's and so is the repair: the squash's choice, `mv` of git's text, would keep nothing."""
    here, old = _abandoned(world, absent=False)
    done = here.git("merge", "--no-ff", "--no-edit", "topic")
    text = done.stdout + done.stderr
    assert "squash" not in text.replace("SQUASH", "squash"), text
    here.must("commit", "-q", "--no-verify", "--no-edit") if done.returncode else None
    assert here.verdict("--tree", "HEAD") == [STALE], old


def test_a_cherry_pick_and_a_rebase_of_a_squash_stopped_on_a_conflict_keep_nothing(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """Git writes the message of the commit it applies, a squash's, where an author would put it to keep his lines."""
    here = desk(world)
    here.topic({NOTES: CITING, "other.md": "One.\n"})
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    here.must("commit", "-q", "--no-edit")
    squash = here.at()
    here.must("switch", "-q", "-c", "release", "HEAD~1")
    here.commit({DEC_1: SHIFTED, "other.md": "Two.\n"})
    here.env["GIT_EDITOR"] = "true"
    for command, ends in ((("cherry-pick", squash), ("cherry-pick", "--continue")),
                          (("rebase", "release", "taken"), ("rebase", "--continue"))):
        here.must("branch", "-f", "taken", squash)
        here.must("reset", "-q", "--hard")
        assert here.git(*command).returncode == 1, "other.md conflicts"
        here.write({"other.md": "Both.\n"})
        here.must("add", "-A")
        assert not any("notice[squash]" in line for line in here.check_lines("--tree", "staged")), command
        assert not any("notice[squash]" in line for line in here.said(*ends)), command
        here.must("switch", "-q", "release")


def test_a_repository_with_another_configuration_on_the_squashed_branch_is_told_all_the_same(world):
    # refs: ADR-26.2.18, ADR-6.2
    """The branch adds a comment to the configuration: the staged one is read, and it is whole."""
    here = desk(world)
    text = here.read(CONFIGURATION)
    assert text.startswith(REGISTRIES[:12])
    old = here.topic({NOTES: CITING, CONFIGURATION: text + "# of the branch\n"})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "main")
    assert here.said("merge", "--squash", "topic")[:1] == [moved("squash", old)]
