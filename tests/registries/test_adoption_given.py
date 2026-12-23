"""The recording of a landed number by a maintainer's `tessr sync` after the merge, the one way it gets its row
(AC-draft-a47165-5, AC-draft-a47165-15, AC-draft-a47165-16): what it grants, to which document, however long it waited,
and all that it leaves alone. The races are in `test_adoption_given_races.py`. Nothing here reads a clock or the
network."""

from __future__ import annotations

import pytest

from support.given import (ALLOC, CONFIG, EXCLUDING, PLAIN, SECOND, SECOND_DOCUMENT, coded, config, given, node_of, passes, ran, refused, state, told)
from support.world import write_lf

AT = "text/4033-x.md"
SELF = "# Itself\n\nThe document that landed first with this number.\n"
UNRECORDED, TAKEN, UNBOUND = "E-ENTRY-UNRECORDED", "E-ENTRY-TAKEN", "E-ENTRY-UNBOUND"


# A recording grants for good (AC-draft-a47165-5).

def test_ac_draft_a47165_5_sync_records_a_landing_once(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    before = fixture.shared()
    plan = ran(fixture.tessr(fixture.a, "sync", "--plan"), "sync --plan")
    assert "RFC-4033" in plan.out and AT in plan.out and fixture.shared() == before, told(plan)
    answer = fixture.record()
    lines = [line for line in answer.out.splitlines() if line.startswith("recorded ")]
    assert len(lines) == 1 and "RFC-4033" in lines[0] and AT in lines[0], told(answer)
    passes(fixture.check_main(), notices=0)
    fixture.bound(4033, AT)
    after = fixture.shared()
    fixture.record()
    assert fixture.shared() == after, "a second recording writes nothing"
    assert fixture.recorded() == [4033]


def test_ac_draft_a47165_5_two_clones_write_the_same_row(world):
    rows = []
    for name, by in (("left-", "a"), ("right-", "b")):
        fixture = given(world, name=name)
        fixture.land({AT: SELF})
        fixture.record(getattr(fixture, by))
        rows.append(fixture.rows())
    assert rows[0] == rows[1] and 4033 in rows[0], rows


def test_ac_draft_a47165_5_a_mint_in_another_registry_records_nothing(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    fixture.land({AT: SELF})
    ran(fixture.tessr(fixture.a, "mint", "dec", "Next"), "a mint beside it")
    assert fixture.recorded() == []
    refused(fixture.check_main(), (UNRECORDED, AT))


@pytest.mark.parametrize("since", ["deleted", "forced-back", "excluded", "moved-to-another-folder"])
def test_ac_draft_a47165_5_a_recorded_number_goes_to_no_other_document(world, since):
    fixture = given(world)
    before = fixture.tip()
    fixture.land({AT: SELF})
    fixture.record()
    other, files = "text/4033-other.md", {}
    if since == "deleted":
        fixture.land({AT: None})
        refused(fixture.check_main(), (UNBOUND, AT))
    elif since == "forced-back":
        world.git(fixture.host, "push", "-q", "--force", "origin", f"{before}:refs/heads/main")
    elif since == "excluded":
        fixture.land({CONFIG: config(storage=EXCLUDING)})
        files = {CONFIG: config()}
    else:
        clone = fixture.on_main(fixture.a)
        ran(fixture.tessr(clone, "registry", "move", "rfcs", "--path", "rfcs"), "registry move")
        fixture.commit(clone, {}, message="move the Registry")
        world.git(clone, "push", "-q", "origin", "main")
        passes(fixture.check_main(), notices=0)
        other = "rfcs/4033-other.md"
    answer = fixture.check_merge(fixture.branch("pr", {**files, other: PLAIN}))
    assert answer.code == 1 and (TAKEN, other) in coded(answer), told(answer)
    assert fixture.rows()[4033][0] == "active"


def test_ac_draft_a47165_5_a_document_landed_again_under_its_name_is_its_entry(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.record()
    fixture.land({AT: None})
    fixture.land({AT: SELF + "\nLanded again, with an edit.\n"})
    fixture.bound(4033, AT)
    passes(fixture.check_main(), notices=0)


@pytest.mark.parametrize("recorded", [False, True], ids=["before-the-sync", "after-the-sync"])
def test_ac_draft_a47165_5_a_new_file_at_the_old_path_of_a_moved_document_is_not_it(world, recorded):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.record()
    fixture.land({}, ((AT, "text/4033-y.md"),))
    if recorded:
        fixture.record()
        assert fixture.rows()[4033][1] == "4033-y.md"
    clone = fixture.merge_of(fixture.branch("pr", {AT: PLAIN}))
    [finding] = refused(fixture.check(clone), (TAKEN, AT))
    assert "text/4033-y.md" in finding.message, finding
    assert " text/4033-y.md:" in node_of(ran(fixture.tessr(clone, "brief", "RFC-4033"), "brief"))


# A maintainer's `tessr sync` (AC-draft-a47165-15).

Z, Q = "text/4035-z.md", "text/4037-q.md"


def test_ac_draft_a47165_15_a_day_with_no_recording_is_recorded_whole_by_one_sync(world):
    """Three merges and nobody records: `main` is red at each, a pull request is judged as on any day, and one run
    clears it all at the same commit."""
    fixture = given(world)
    for number, path in enumerate((AT, Z, Q), 1):
        fixture.branch(f"day-{number}", {path: f"# Day {number}\n\nThe text of proposal {number} of the day.\n"})
    for number in (1, 2, 3):
        fixture.merge(f"day-{number}")
    refused(fixture.check_main(), (UNRECORDED, AT), (UNRECORDED, Z), (UNRECORDED, Q))
    fixture.branch("citing", {"text/4050-w.md": "# W\n\nIt follows RFC-4033.\n"})
    fixture.branch("same-number", {"text/4035-other.md": PLAIN})
    fixture.branch("deleting", {Q: None})
    passes(fixture.check_merge("citing"), notices=4)
    refused(fixture.check_merge("same-number"), (TAKEN, "text/4035-other.md"))
    answer = fixture.check_merge("deleting")
    [finding] = refused(answer, (UNRECORDED, Q))
    assert finding.next.startswith("wait until main records it"), finding
    tip = fixture.tip()
    lines = [line for line in fixture.record().out.splitlines() if line.startswith("recorded ")]
    assert len(lines) == 3 and all(any(path in line for line in lines) for path in (AT, Z, Q)), lines
    passes(fixture.check_main(), notices=0)
    assert fixture.tip() == tip and fixture.recorded() == [4033, 4035, 4037]
    refused(fixture.check_merge("same-number"), (TAKEN, "text/4035-other.md"))


def test_ac_draft_a47165_15_a_document_deleted_since_has_spent_its_number(world):
    fixture = given(world)
    fixture.land({Z: PLAIN})
    fixture.land({Z: None})
    fixture.record()
    assert fixture.recorded() == [4035]
    refused(fixture.check_main(), (UNBOUND, Z))


def test_ac_draft_a47165_15_a_landing_is_read_under_its_own_configuration(world):
    fixture = given(world)
    fixture.branch("cfg", {CONFIG: config(storage=EXCLUDING)})
    fixture.land({"text/4036-v.md": PLAIN})
    fixture.merge("cfg")
    fixture.record()
    assert fixture.recorded() == [4036] and fixture.rows()[4036][1] == "4036-v.md"


def test_ac_draft_a47165_15_sync_records_the_rest_before_it_refuses_a_contested_number(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.land({"text/4033-other.md": PLAIN})
    fixture.land({"text/4050-w.md": "# Third\n\nA number that nobody contests.\n"})
    before = fixture.shared()
    plan = ran(fixture.tessr(fixture.a, "sync", "--plan"), "sync --plan")
    assert AT in told(plan) and "text/4033-other.md" in told(plan) and fixture.shared() == before, told(plan)
    answer = fixture.tessr(fixture.a, "sync")
    assert answer.code == 1 and AT in told(answer) and "text/4033-other.md" in told(answer), told(answer)
    assert fixture.recorded() == [4050]


def test_ac_draft_a47165_15_a_file_of_a_counting_registry_nobody_adopted_is_granted_nothing(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    fixture.land({AT: SELF, "docs/dec/DEC-7.md": "# DEC-7 — By hand\n\nNobody adopted it.\n"})
    counting = fixture.shared()["refs/tessera/alloc/dec"]
    fixture.record()
    assert fixture.recorded() == [4033] and fixture.shared()["refs/tessera/alloc/dec"] == counting


def test_ac_draft_a47165_15_a_sync_from_another_branch_changes_no_document(world):
    """The clone stands on a branch made before the landing, one document edited, one staged, one never added."""
    fixture = given(world)
    clone = fixture.a
    world.git(clone, "switch", "-q", "-c", "work")
    fixture.edit(clone, {"text/0002-two.md": PLAIN})
    write_lf(clone / "text/0001-one.md", "# One\n\nHalf written.\n")
    write_lf(clone / "text/4060-mine.md", SELF.replace("landed first", "is still being written"))
    fixture.land({AT: SELF})
    before = state(world, clone)
    fixture.record()
    assert fixture.recorded() == [4033]
    assert state(world, clone)[1:] == before[1:], "a document or the index changed"


def test_ac_draft_a47165_15_it_records_the_moves_git_proves(world):
    fixture = given(world)
    fixture.land({}, (("text/0001-one.md", "text/0001-uno.md"),))
    assert fixture.rows()[1][1] == "0001-one.md"
    fixture.record()
    assert fixture.rows()[1][1] == "0001-uno.md"


def refusing(fixture, namespace: str) -> None:
    """The remote refuses each push to a ref under `namespace`, with a message of its own."""
    hook = fixture.remote / "hooks/update"
    hook.parent.mkdir(exist_ok=True)
    write_lf(hook, f'#!/bin/sh\ncase "$1" in {namespace}*) echo "closed by the host: $1" >&2; exit 1;; esac\n')
    hook.chmod(0o755)


@pytest.mark.parametrize("namespace, records", [("refs/heads/", True), ("refs/tessera/", False)])
def test_ac_draft_a47165_15_it_pushes_the_ledger_alone_and_quotes_a_refusal(world, namespace, records):
    fixture = given(world)
    fixture.land({AT: SELF})
    refusing(fixture, namespace)
    answer = fixture.tessr(fixture.a, "sync")
    if records:
        ran(answer, "a Default branch nobody may push to")
        assert fixture.recorded() == [4033]
    else:
        assert answer.code == 1 and f"closed by the host: {ALLOC}" in told(answer), told(answer)
        assert fixture.recorded() == []


def prints_the_validation(fixture, clone) -> None:
    before = fixture.shared()
    answer = ran(fixture.tessr(clone, "sync"), "sync in a tree that drafts")
    assert "draft" in answer.out and fixture.shared() == before, told(answer)


def test_ac_draft_a47165_15_a_tree_that_drafts_records_nothing(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-c", "work")
    ran(fixture.tessr(clone, "draft", "start"), "draft start")
    prints_the_validation(fixture, clone)
    # The same clone records from a branch that does not draft.
    fixture.record(fixture.on_main(clone))
    assert fixture.recorded() == [4033]


def test_ac_draft_a47165_15_a_repository_whose_every_branch_drafts_leaves_it_to_its_validations(world):
    """The policy lands once the Ledger exists: `tessr init` creates none where every branch drafts."""
    fixture = given(world)
    fixture.land({CONFIG: config(more='\n[policy]\ndraft = "all"\n')})
    fixture.land({AT: SELF})
    refused(fixture.check_main(), (UNRECORDED, AT))
    prints_the_validation(fixture, fixture.on_main(fixture.a))


# A number that only a rebase merge shows (AC-draft-a47165-16).

@pytest.mark.parametrize("edited", [False, True], ids=["moved-unchanged", "moved-and-edited"])
def test_ac_draft_a47165_16_a_number_left_between_two_commits_of_one_push(world, edited):
    fixture = given(world)
    host = fixture.on_main(fixture.host)
    fixture.commit(host, {"text/4040-w.md": SELF})
    if edited:
        fixture.commit(host, {"text/4040-w.md": None, "text/4041-w.md": SELF + "\nEdited.\n"})
    else:
        fixture.commit(host, {}, (("text/4040-w.md", "text/4041-w.md"),))
    world.git(host, "push", "-q", "origin", "main")
    fixture.record()
    answer = fixture.check_merge(fixture.branch("pr", {"text/4040-v.md": PLAIN}))
    if edited:
        assert fixture.recorded() == [4040, 4041]
        refused(fixture.check_main(), (UNBOUND, "text/4040-w.md"))
        assert (TAKEN, "text/4040-v.md") in coded(answer), told(answer)
    else:
        assert fixture.recorded() == [4041]
        passes(answer, notices=1)
    assert fixture.rows()[4041][1] == "4041-w.md"
