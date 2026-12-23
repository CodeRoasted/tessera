"""The races of a recording, where the promise is at stake (AC-draft-a47165-5, AC-draft-a47165-7, AC-draft-a47165-15): a
number never goes to two documents, whichever clone records, whichever landing the history shows first, and whatever is
deleted or declared before the recording. Two recordings meet at the push itself: a `git` first on `PATH` holds each
push until both clones have built their commit. No assertion depends on how fast anything runs."""

from __future__ import annotations

import shutil
import threading

import pytest

from support.given import CONFIG, PLAIN, coded, config, given, passes, ran, refused, told
from support.world import command_shim, joined, path_first, run_bounded

AT, BESIDE = "text/4033-x.md", "text/4033-other.md"
SELF = "# Itself\n\nThe document that landed first with this number.\n"
TAKEN = "E-ENTRY-TAKEN"
HELD = """import os, subprocess, sys, time
argv = sys.argv[1:]
if "push" in argv and any("refs/tessera/" in word for word in argv):
    here = os.path.join({waiting!r}, os.environ["GIVEN_PARTY"])
    open(here, "w").close()
    until = time.monotonic() + 60
    while len(os.listdir({waiting!r})) < 2 and time.monotonic() < until:
        time.sleep(0.01)
    if len(os.listdir({waiting!r})) < 2:
        open({alone!r}, "w").close()
sys.exit(subprocess.run([{real!r}, *argv]).returncode)
"""
"""A `git` that holds a push of a Ledger until two parties have come to theirs; one left alone says so and goes on."""


@pytest.mark.parametrize("left, right", [("sync", "sync"), ("job", "job"), ("job", "sync")])
def test_ac_draft_a47165_5_two_recordings_that_meet_at_the_push_grant_the_number_once(world, left, right):
    fixture = given(world)
    commit = fixture.land({AT: SELF})
    waiting, alone = world.root / "waiting", world.root / "alone"
    waiting.mkdir()
    real = shutil.which("git", path=world.env["PATH"])
    directory = command_shim(world.root / "held", "git",
                             HELD.format(waiting=str(waiting), alone=str(alone), real=real)).parent
    commands = {"sync": ("sync",), "job": ("adopt", "--landed", "--at", commit)}
    answers = {}

    def recorder(party: str, clone, verb: str) -> None:
        env = {"PATH": path_first(directory, world.env["PATH"]), "GIVEN_PARTY": party}
        answers[party] = world.tessr(clone, *commands[verb], env=env)

    parties = [threading.Thread(target=recorder, args=("left", fixture.a, left)),
               threading.Thread(target=recorder, args=("right", fixture.b, right))]
    for party in parties:
        party.start()
    for party in parties:
        joined(party, "a recording", 240)
    assert sorted(path.name for path in waiting.iterdir()) == ["left", "right"] and not alone.exists(), \
        f"the two never met at the push: {[told(answer) for answer in answers.values()]}"
    assert [answers[party].code for party in ("left", "right")] == [0, 0], [told(item) for item in answers.values()]
    entries = world.ledger_file(fixture.remote, "refs/tessera/alloc/rfcs", "entries").splitlines()
    assert len([line for line in entries if line.startswith("4033\t")]) == 1, entries
    passes(fixture.check_main(), notices=0)


def pulled_under(fixture, late) -> None:
    """`late` commits the other document on its own `main`, then `git pull` and `git push`: the first-parent history now
    shows the other document alone, and the first landing inside a merge."""
    world = fixture.world
    fixture.commit(late, {BESIDE: PLAIN}, message="the other document")
    world.git(late, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
    world.git(late, "push", "-q", "origin", "main")
    shown = world.git(late, "log", "--first-parent", "--format=%s", "origin/main").splitlines()
    assert "the first document" not in shown and "the other document" in shown, shown


@pytest.mark.parametrize("order", ["one-after-the-other", "pulled-under", "first-deleted-between", "folder-moved-between"])
def test_ac_draft_a47165_7_two_landings_before_a_recording_are_granted_to_neither(world, order):
    fixture = given(world)
    late = fixture.fresh("late")
    fixture.land({AT: SELF}, message="the first document")
    beside = BESIDE
    if order == "one-after-the-other":
        fixture.land({BESIDE: PLAIN})
    elif order == "pulled-under":
        pulled_under(fixture, late)
    elif order == "first-deleted-between":
        fixture.land({AT: None})
        fixture.land({BESIDE: PLAIN})
    else:
        beside = "rfcs/4033-other.md"
        names = ("0001-one.md", "0002-two.md", "4030-three.md")
        fixture.land({CONFIG: config(path="rfcs")}, tuple((f"text/{name}", f"rfcs/{name}") for name in names))
        fixture.land({beside: PLAIN})
    answer = fixture.check_main()
    assert answer.code == 1 and (TAKEN, beside) in coded(answer) and AT in told(answer), told(answer)
    for clone in (fixture.a, fixture.fresh()):
        said = fixture.tessr(clone, "sync")
        assert said.code == 1 and AT in told(said) and beside in told(said), told(said)
        assert fixture.recorded() == [], f"{order}: the recording chose a holder: {fixture.rows()[4033]}"


def test_ac_draft_a47165_15_the_first_landings_late_job_still_finds_it_under_a_pull(world):
    """The first landing's job runs once `main` shows another line of commits: the commit it names is still `main`'s,
    and the number is the first document's, whatever the first-parent history of the tip shows."""
    fixture = given(world)
    late = fixture.fresh("late")
    first = fixture.land({AT: SELF}, message="the first document")
    pulled_under(fixture, late)
    ran(fixture.tessr(fixture.fresh("job"), "adopt", "--landed", "--at", first), "the first landing's job")
    assert fixture.rows()[4033][1] == "4033-x.md"
    refused(fixture.check_main(), (TAKEN, BESIDE))


@pytest.mark.parametrize("first_merged", ["left", "right"])
def test_ac_draft_a47165_6_the_number_is_whose_landing_was_recorded_in_both_orders_of_the_merges(world, first_merged):
    """Two pull requests, both green, merged in either order with a recording between: the first merged holds the number,
    the second is refused before its merge and after it, and no recording moves the row."""
    fixture = given(world)
    branches = {"left": (AT, SELF), "right": (BESIDE, PLAIN)}
    for name, (path, text) in branches.items():
        fixture.branch(name, {path: text})
        passes(fixture.check_merge(name), notices=1)
    second = next(name for name in branches if name != first_merged)
    fixture.merge(first_merged)
    fixture.record(fixture.a)
    held = fixture.rows()[4033]
    refused(fixture.check_merge(second), (TAKEN, branches[second][0]))
    fixture.merge(second)
    for clone in (fixture.b, fixture.a):
        fixture.tessr(clone, "sync")
        assert fixture.rows()[4033] == held and held[1] == branches[first_merged][0].removeprefix("text/")
    refused(fixture.check_main(), (TAKEN, branches[second][0]))


def test_ac_draft_a47165_5_a_clone_that_records_from_an_old_copy_changes_no_holder(world):
    """`B` last fetched while the first document alone had landed; `A` recorded it, and it was then replaced on `main`:
    `B`'s recording, which fetches, neither moves the row nor grants the number again."""
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.refresh(fixture.b)
    fixture.record(fixture.a)
    held = fixture.rows()[4033]
    fixture.land({AT: None, BESIDE: PLAIN})
    fixture.tessr(fixture.b, "sync")
    assert fixture.rows()[4033] == held
    done = run_bounded(["git", "log", "--format=%H", "refs/tessera/alloc/rfcs"], cwd=fixture.remote, env=world.env,
                       capture_output=True, encoding="utf-8")
    holders = {line.split("\t")[2] for commit in done.stdout.split()
               for line in (world.ledger_file(fixture.remote, commit, "entries") or "").splitlines()
               if line.startswith("4033\t")}
    assert holders == {"4033-x.md"}, f"the Ledger's history gave 4033 to {holders}"
