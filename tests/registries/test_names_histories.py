"""Names that change hands over more than one landing (AC-28, ADR-5.2), each history found by a search and cut to its
shortest: what `main` holds was printed, followed and landed, or landed with no check, and a second step follows it."""

from __future__ import annotations

import re

import pytest

from support.asked import question, told
from support.exchanged import (EXCHANGE, REGISTRIES, Names, at, beside, new_text, offers, own, relink, unnumbered)

UNBOUND = "E-ENTRY-UNBOUND"


def put_over(world) -> Names:
    """`main` holds DEC-5's document over DEC-6's, renamed there with no check; `work` starts from it."""
    names = Names(world)
    names.on_main(lambda: names.git("mv", "-f", at("old"), at("other")))
    return names


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
def test_a_name_put_back_and_landed_is_never_offered_to_the_entry_that_lost_its_file(world, how):
    # refs: AC-28, ADR-5.2
    """DEC-5's name is put back as printed, and that lands. DEC-6's file is gone, and DEC-5's is no answer for it."""
    names = put_over(world)
    back = names.lines()[(UNBOUND, at("old"))]
    names.run(re.match(r"to put the name back: (git mv \S+ [^\s;]+);", back)[1])
    names.commit("the name put back")
    names.land(how)
    lines = names.lines("default")
    assert lines.keys() == {(UNBOUND, at("other"))}
    line = lines[(UNBOUND, at("other"))]
    assert line.startswith(f"to restore it: put {at('other')} back; "), line
    assert names.ends(5, 6, tree="default") == {**own(_5="old"), "DEC-6": (UNBOUND, line)}


def shift_half_undone(world) -> Names:
    """`main` holds a shift that landed with no check; `work` gives DEC-6's document its name back, and DEC-5's takes
    the free one."""
    names = Names(world)
    names.on_main(lambda: names.renamed([("other", "third"), ("old", "other")]))
    names.renamed([("other", "between"), ("third", "other"), ("between", "third")])
    return names


def test_a_shift_landed_with_no_check_and_half_undone_offers_each_document_to_its_own_entry(world):
    # refs: AC-28, ADR-5.2
    names = shift_half_undone(world)
    offered = {offer for error in names.errors() for offer in offers(error["next"])}
    assert offered <= {("DEC-5", at("third"))}


def test_a_shift_landed_with_no_check_and_half_undone_lands_by_the_line_of_its_unbound_entry(world):
    # refs: AC-28, ADR-5.2
    names = shift_half_undone(world)
    assert relink(5, "third") in names.lines()[(UNBOUND, at("old"))]
    names.run(relink(5, "third"))
    ends = own(_5="third", _6="other")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("the line")
    names.lands("squash", ends)


JOBS = """
[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "directory"
path = "docs/jobs"

[policy]
adopt_on_commit = true
"""


def test_the_hook_lists_a_file_moved_to_another_registry_with_the_keys_of_the_criterion(world):
    # refs: AC-30
    names = Names(world, registries=REGISTRIES + JOBS, extra={"docs/jobs/first.md": "# First\n\nOne job.\n"})
    names.git("mv", at("old"), "docs/jobs/old.md")
    assert {"registry": "jobs", "path": "docs/jobs/old.md", "moved": "DEC-5", "from": at("old")} in \
        names.service.adopt_staged(None)["withheld"]


# -- clauses that no fault reddened ----------------------------------------------------------------------------------

UNREGISTERED = "E-ENTRY-UNREGISTERED"


def test_while_main_is_being_merged_nothing_asks_for_that_merge(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.on_main(lambda: names.write("third", new_text("Arrivals")))
    names.git("checkout", "-q", "main")
    names.append("third")
    names.commit("main edits the page that no Entry holds")
    names.git("checkout", "-q", "work")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of the branch's own")
    assert names.lines() == {(UNREGISTERED, at("third")): "git merge main"}
    names.git("merge", "-q", "--no-commit", "--no-ff", "main")
    assert names.lines() == {}, "main holds the page: the merge adds none"
    names.service.begin_operation()
    assert told(names.service.check("staged", False, None)) == [
        (at("third"), question("adr", at("third"), "third.md", refused=False))]


def test_the_earlier_file_of_a_pending_entry_keeps_its_relink_on_a_branch_that_is_behind(world):
    # refs: ADR-5.2
    names = Names(world)
    names.on_main(lambda: names.write("third", new_text("Arrivals")))
    names.git("checkout", "-q", "main")
    names.service.adopt([at("third")], False)
    names.git("mv", at("third"), at("fourth"))
    names.commit("adopted, then moved")
    names.service.sync()
    names.git("checkout", "-q", "work")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of the branch's own")
    assert names.lines() == {(UNREGISTERED, at("third")): relink(7, "third")}


def test_a_text_left_beside_its_home_is_refused_to_any_other_entry(world):
    # refs: ADR-5.2
    names = Names(world, numbers=(5, 6, 7))
    text = names.text("old")
    names.holds({"old": new_text("Arrivals"), "third": text, "last": None})
    refused = names.refusal(lambda: names.service.relink("DEC-7", at("third")))
    assert (refused["code"], refused["next"]) == ("E-RELINK-TARGET", beside(5, "old", "third"))
    assert names.moves() == []


def test_a_moved_document_whose_old_text_stands_beside_it_gets_no_move_notice_and_no_line(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.renamed([("other", "third")])
    names.commit("moved")
    text = names.text("third")
    names.holds({"third": text + "\nOne more line.\n", "fourth": text})
    assert names.lines() == {(UNREGISTERED, at("fourth")): beside(6, None, "fourth")}
    assert not names.answer().get("unfollowed")
    names.commit("edited, its text kept beside it")
    names.service.sync()
    assert names.moves() == []


def test_a_new_page_is_never_offered_to_an_entry_whose_document_stands_at_two_other_homes(world):
    # refs: AC-28, ADR-5.2
    names = Names(world, numbers=(5, 6, 7))
    text = names.text("other")
    names.holds({"old": text, "other": None, "last": text, "third": new_text("Arrivals")})
    lines = names.lines()
    assert lines[(UNREGISTERED, at("third"))] == unnumbered("third")
    assert {offer for line in lines.values() for offer in offers(line)} <= {("DEC-6", "<its file>")}


# -- lines already recorded ------------------------------------------------------------------------------------------


def adopted_on_main(names: Names, name: str, subject: str) -> None:
    """A new page adopted and landed: like any act that converges the Ledger, it records the lines `main` holds."""
    names.git("checkout", "-q", "-B", "page", "main")
    names.write(name, new_text(subject))
    names.service.adopt([at(name)], False)
    names.commit(f"adopt {name}")
    names.git("checkout", "-q", "main")
    names.git("merge", "-q", "--no-ff", "-m", f"land {name}", "page")


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
def test_an_exchange_undone_after_it_was_recorded_leaves_each_number_on_its_document(world, how):
    # refs: AC-28, ADR-5.2
    """The lines of the first exchange are recorded and stay in the file; those of the way back are recorded too. The
    first ones say nothing any more: read again, they would exchange the numbers under a green check."""
    names = Names(world)
    names.renamed(EXCHANGE)
    for line in (relink(5, "other"), relink(6, "old")):
        names.run(line)
    names.commit("the exchange and its lines")
    names.land(how)
    adopted_on_main(names, "page", "Arrivals")
    assert names.ends(5, 6, tree="default") == own(_5="other", _6="old")
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed(EXCHANGE)
    for line in (relink(6, "other"), relink(5, "old")):
        names.run(line)
    names.commit("the way back and its lines")
    names.land(how)
    assert names.ends(5, 6, tree="default") == own(_5="old", _6="other")
    adopted_on_main(names, "leaving", "Departures")
    assert names.ends(5, 6, tree="default") == own(_5="old", _6="other")


def test_a_page_adopted_at_a_name_that_a_retired_entry_left_keeps_its_own_number(world):
    # refs: AC-28, ADR-5.2
    """DEC-6's document moved to third.md, which no `tessr sync` recorded, and was retired. On a branch it leaves that name to a new page, DEC-7."""
    names = Names(world)
    names.git("checkout", "-q", "main")
    names.git("mv", at("other"), at("third"))
    names.commit("moved")
    names.service.retire("DEC-6", "", force=True)
    names.commit("retired")
    names.git("checkout", "-q", "-B", "work", "main")
    names.git("mv", at("third"), at("fourth"))
    names.git("commit", "-qm", "the retired document moves on")
    names.write("third", new_text("Arrivals"))
    names.git("add", "-A")
    names.service.adopt([at("third")], False)
    offered = {offer for error in names.errors() for offer in offers(error["next"])}
    assert not {(number, path) for number, path in offered if number == "DEC-7"}
    assert not [error for error in names.errors() if "DEC-7" in error["message"]]
    assert names.ends(7) == {"DEC-7": (at("third"), "Arrivals")}
