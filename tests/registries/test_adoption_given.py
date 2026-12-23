"""The recording of a landed number, by `tessr sync` and by `tessr adopt --landed --at <commit>`, the command of the job
on each push to the Default branch (AC-draft-a47165-5, AC-draft-a47165-15, AC-draft-a47165-16): what it grants, to
which document, and all that it leaves alone. The races are in `test_adoption_given_races.py`. Whether a host lets a
run's own token push `refs/tessera/` is not shown here: the remotes are local. Nothing here reads a clock or the
network."""

from __future__ import annotations

import pytest

from support.given import (ALLOC, CONFIG, EXCLUDING, PLAIN, SECOND, SECOND_DOCUMENT, coded, config, findings,
                           given, node_of, passes, ran, refused, state, told)
from support.world import write_lf

AT = "text/4033-x.md"
SELF = "# Itself\n\nThe document that landed first with this number.\n"
UNRECORDED, TAKEN, UNBOUND = "E-ENTRY-UNRECORDED", "E-ENTRY-TAKEN", "E-ENTRY-UNBOUND"


def landed(fixture, commit: str, clone=None, *options: str):
    """`tessr adopt --landed --at <commit>` as the job runs it, from a clone with the history whole."""
    return fixture.tessr(fixture.fresh("job") if clone is None else clone, "adopt", "--landed", "--at", commit, *options)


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


# The job's command (AC-draft-a47165-15).

def drafted_retirement(fixture) -> None:
    """The retirement of the second document, drafted on `main` and not recorded."""
    clone = fixture.on_main(fixture.a)
    ran(fixture.tessr(clone, "retire", "RFC-2", "--force"), "a drafted retirement")
    fixture.commit(clone, {}, message="retire the second")
    fixture.world.git(clone, "push", "-q", "origin", "main")


@pytest.mark.parametrize("order", ["the-second-job-first", "the-first-job-first"])
def test_ac_draft_a47165_15_the_first_of_two_landings_gets_the_number_in_any_order_of_the_jobs(world, order):
    fixture = given(world)
    first = fixture.land({AT: SELF})
    second = fixture.land({"text/4033-other.md": PLAIN})
    if order == "the-second-job-first":
        answer = landed(fixture, second)
        assert answer.code == 1 and AT in told(answer) and "text/4033-other.md" in told(answer), told(answer)
        assert fixture.recorded() == []
        ran(landed(fixture, first), "the first landing's job")
    else:
        ran(landed(fixture, first), "the first landing's job")
        assert landed(fixture, second).code == 1
    assert fixture.recorded() == [4033] and fixture.rows()[4033][1] == "4033-x.md"
    refused(fixture.check_main(), (TAKEN, "text/4033-other.md"))


def test_ac_draft_a47165_15_sync_records_the_rest_before_it_refuses_a_contested_number(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.land({"text/4033-other.md": PLAIN})
    third = "# Third\n\nA number that nobody contests.\n"
    commit = fixture.land({"text/4050-w.md": third})
    plan = ran(landed(fixture, commit, None, "--plan"), "adopt --landed --plan")
    assert AT in told(plan) and "text/4033-other.md" in told(plan) and fixture.recorded() == [], told(plan)
    answer = fixture.tessr(fixture.a, "sync")
    assert answer.code == 1 and AT in told(answer) and "text/4033-other.md" in told(answer), told(answer)
    assert fixture.recorded() == [4050]


@pytest.mark.parametrize("at", ["C1", "C2"])
def test_ac_draft_a47165_15_a_landing_is_read_under_its_own_configuration(world, at):
    fixture = given(world)
    fixture.branch("cfg", {CONFIG: config(storage=EXCLUDING)})
    commits = {"C1": fixture.land({"text/4036-v.md": PLAIN}), "C2": fixture.merge("cfg")}
    ran(landed(fixture, commits[at]), f"the job of {at}")
    assert fixture.recorded() == [4036] and fixture.rows()[4036][1] == "4036-v.md"


def test_ac_draft_a47165_15_a_document_deleted_a_minute_later_has_spent_its_number(world):
    fixture = given(world)
    first = fixture.land({"text/4035-z.md": PLAIN})
    fixture.land({"text/4035-z.md": None})
    ran(landed(fixture, first), "the job of the landing, after the deletion")
    assert fixture.recorded() == [4035]
    refused(fixture.check_main(), (UNBOUND, "text/4035-z.md"))


def test_ac_draft_a47165_15_it_records_no_ending_no_other_registry_and_writes_no_file(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    drafted_retirement(fixture)
    commit = fixture.land({AT: SELF, "docs/dec/DEC-7.md": "# DEC-7 — By hand\n\nNobody adopted it.\n"})
    counting = fixture.shared()["refs/tessera/alloc/dec"]
    clone = fixture.on_main(fixture.a)
    before = state(world, clone)
    plan = ran(landed(fixture, commit, clone, "--plan"), "--plan")
    assert "RFC-4033" in plan.out and fixture.recorded() == [], told(plan)
    ran(landed(fixture, commit, clone), "adopt --landed")
    assert fixture.recorded() == [4033]
    assert fixture.rows()[2][0] == "active", "the drafted retirement waits for a validation"
    assert fixture.shared()["refs/tessera/alloc/dec"] == counting
    after = state(world, clone)
    assert after[1:] == before[1:], "a file or the index changed"
    head = fixture.head()
    ran(landed(fixture, commit, clone), "the same job once more")
    assert fixture.head() == head, "a job that runs twice writes once"


def test_ac_draft_a47165_15_a_commit_main_does_not_contain_is_refused(world):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.branch("pr", {"text/4050-w.md": PLAIN})
    elsewhere = world.git(fixture.remote, "rev-parse", "refs/heads/pr")
    before = fixture.shared()
    for commit in (elsewhere, "0" * 39 + "1"):
        answer = landed(fixture, commit)
        assert answer.code == 1 and commit[:7] in told(answer) and "main" in told(answer), told(answer)
        assert findings(answer)[0].code != "E-CLI-USAGE", told(answer)
    assert fixture.shared() == before


def test_ac_draft_a47165_15_it_records_the_moves_git_proves(world):
    fixture = given(world)
    commit = fixture.land({}, (("text/0001-one.md", "text/0001-uno.md"),))
    assert fixture.rows()[1][1] == "0001-one.md"
    ran(landed(fixture, commit), "adopt --landed")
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
    commit = fixture.land({AT: SELF})
    refusing(fixture, namespace)
    answer = landed(fixture, commit)
    if records:
        ran(answer, "a Default branch nobody may push to")
        assert fixture.recorded() == [4033]
    else:
        assert answer.code == 1 and f"closed by the host: {ALLOC}" in told(answer), told(answer)
        assert fixture.recorded() == []


def test_ac_draft_a47165_15_a_tree_that_drafts_records_nothing(world):
    fixture = given(world)
    commit = fixture.land({AT: SELF})
    clone = fixture.on_main(fixture.a)
    world.git(clone, "switch", "-q", "-c", "work")
    ran(fixture.tessr(clone, "draft", "start"), "draft start")
    answer = landed(fixture, commit, clone)
    assert answer.code == 1 and [item.code for item in findings(answer)] == ["E-DRAFT-SHARED"], told(answer)
    fixture.tessr(clone, "sync")
    assert fixture.recorded() == [], "in a tree that drafts, tessr sync prints the validation and records nothing"


def test_ac_draft_a47165_15_a_repository_whose_every_branch_drafts_has_no_such_job(world):
    fixture = given(world, text=config(more='\n[policy]\ndraft = "all"\n'))
    answer = landed(fixture, fixture.land({AT: SELF}))
    assert answer.code == 1 and [item.code for item in findings(answer)] == ["E-DRAFT-SHARED"], told(answer)
    assert fixture.recorded() == []


# A number that only a rebase merge shows (AC-draft-a47165-16).

@pytest.mark.parametrize("by", ["job", "sync"])
@pytest.mark.parametrize("edited", [False, True], ids=["moved-unchanged", "moved-and-edited"])
def test_ac_draft_a47165_16_a_number_left_between_two_commits_of_one_push(world, by, edited):
    fixture = given(world)
    host = fixture.on_main(fixture.host)
    fixture.commit(host, {"text/4040-w.md": SELF})
    if edited:
        fixture.commit(host, {"text/4040-w.md": None, "text/4041-w.md": SELF + "\nEdited.\n"})
    else:
        fixture.commit(host, {}, (("text/4040-w.md", "text/4041-w.md"),))
    world.git(host, "push", "-q", "origin", "main")
    if by == "job":
        ran(landed(fixture, fixture.tip()), "adopt --landed")
    else:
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
