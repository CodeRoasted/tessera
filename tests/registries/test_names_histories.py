"""Names over more than one landing (ADR-5.2), each history found by a search and cut to its shortest."""

from __future__ import annotations

from support.asked import question as unnumbered
from support.asked import told
from support.exchanged import (REGISTRIES, Names, at, new_text, offers)
from support.filenames import question, title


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
    # refs: AC-draft-90a03e-2
    names = Names(world)
    names.on_main(lambda: names.write("third", new_text("Arrivals")))
    names.git("checkout", "-q", "main")
    names.append("third")
    names.commit("main edits the page that no Entry holds")
    names.git("checkout", "-q", "work")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of the branch's own")
    assert names.lines() == {(UNREGISTERED, at("third")): "merge main"}
    names.git("merge", "-q", "--no-commit", "--no-ff", "main")
    assert names.lines() == {}, "main holds the page: the merge adds none"
    names.service.begin_operation()
    assert told(names.service.check("staged", False, None)) == [
        (at("third"), unnumbered("adr", at("third"), "third.md", refused=False))]


def test_the_earlier_file_of_a_pending_entry_waits_for_the_merge_on_a_branch_that_is_behind(world):
    # refs: AC-draft-90a03e-2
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
    assert names.lines() == {(UNREGISTERED, at("third")): "merge main"}


def test_a_text_left_beside_its_home_is_refused_to_any_other_entry(world):
    # refs: ADR-5.2
    names = Names(world, numbers=(5, 6, 7))
    text = names.text("old")
    names.holds({"old": new_text("Arrivals"), "third": text, "last": None})
    refused = names.refusal(lambda: names.service.relink("DEC-7", at("third")))
    assert (refused["code"], refused["next"]) == (
        "E-RELINK-TARGET", question(5, "third", title("third")))
    assert names.moves() == []
