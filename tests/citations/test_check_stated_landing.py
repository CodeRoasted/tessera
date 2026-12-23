"""A stated row from its pull request to its recording (AC-draft-4b6ca5-4): free on its branch with no `tessr` run,
unrecorded once it lands, granted for good by `tessr adopt --landed` or `tessr sync`, and never dropped meanwhile."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from support.rowrepo import CONFIG, coins, has, key_cell, ran, refused, registry, told
from support.stated import (FORM, FORM_ROWS, FREE, FROM, GAMMA, HEADER, SOUND, UNRECORDED, file, given_notices,
                            passes, put, stated)
from support.world import configured, write_lf

LANDED = (*SOUND, GAMMA)
NOTE = {"docs/note.md": "# Note\n\nPlain words.\n"}


def test_a_pull_request_from_a_fork_passes_with_one_notice(world):
    # refs: AC-draft-4b6ca5-4
    """The contributor's clone runs git alone; the job's clone is the merge of his branch, as the CI Action judges it."""
    fixture = stated(world)
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(fixture.remote), str(fork))
    author = world.clone(fork, "contributor")
    world.git(author, "switch", "-q", "-c", "pr")
    fixture.commit(author, file(*LANDED))
    world.git(author, "push", "-q", "origin", "pr")
    world.git(fixture.remote, "fetch", "-q", str(fork), "refs/heads/pr:refs/heads/pr")
    job, head = fixture.fresh("job"), fixture.head()
    world.git(job, "checkout", "-q", "--detach", "origin/main")
    world.git(job, "merge", "-q", "--no-ff", "-m", "merge pr", "origin/pr")
    answer = fixture.check(job)
    passes(answer, given=1, row=0)
    assert "COIN-1505" in given_notices(answer)[0], told(answer)
    assert fixture.head() == head


@pytest.mark.parametrize("by", ["adopt-landed", "sync"])
def test_a_landed_row_is_unrecorded_until_it_is_granted(world, by):
    # refs: AC-draft-4b6ca5-4
    fixture = stated(world)
    commit = fixture.land(file(*LANDED))
    fixture.branch("other", NOTE)
    refused(fixture.check_main(), (UNRECORDED, key_cell(LANDED, GAMMA)))
    passes(fixture.check_branch("other"))
    argv = ("sync",) if by == "sync" else ("adopt", "--landed", "--at", commit)
    ran(fixture.tessr(fixture.on_main(fixture.a), *argv), " ".join(argv))
    assert fixture.rows()[1505] == ("active", "#COIN-1505"), fixture.rows()
    passes(fixture.check_main(), given=0)
    passes(fixture.check_branch("other"), given=0)


MEETING = """#!/bin/sh
# Two pushes that write the Ledger wait for each other, 60 s at most, so that each holds the commit it built.
grep -q refs/tessera/ || exit 0
mkdir -p "$0.d"; : > "$0.d/$$"
for i in $(seq 600); do [ "$(ls "$0.d" | wc -l)" -ge 2 ] && exit 0; sleep 0.1; done
"""


def test_two_clones_that_record_at_once_make_one_ledger_row(world):
    # refs: AC-draft-4b6ca5-4
    fixture = stated(world)
    commit = fixture.land(file(*LANDED))
    clones = [fixture.on_main(clone) for clone in (fixture.a, fixture.b)]
    hook = fixture.remote / "hooks/pre-receive"
    write_lf(hook, MEETING)
    hook.chmod(0o755)
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda clone: fixture.tessr(clone, "adopt", "--landed", "--at", commit), clones))
    assert len(list((fixture.remote / "hooks/pre-receive.d").iterdir())) >= 2, "the two pushes never met"
    for answer in answers:
        ran(answer, "adopt --landed, beside another")
    lines = world.ledger_file(fixture.remote, "refs/tessera/alloc/coins", "entries").splitlines()
    assert [line.split("\t")[0] for line in lines].count("1505") == 1, lines


NO_SYMBOL = ("1505", "", "Gamma")
"""Gamma with an empty Symbol, so that `title_column = "Symbol"` makes a free place of it and of no other named row."""
MOVED = "docs/moved.md"
DROPS = {
    "deletes-it": file(*SOUND),
    "empties-its-name": file(*SOUND, ("1505", "", "")),
    "path": {CONFIG: configured(registry(FORM, FROM, MOVED), "origin"), MOVED: coins(SOUND, HEADER)},
    "column": {CONFIG: configured(registry(FORM.replace('column = "Coin type"', 'column = "Symbol"', 1), FROM), "origin")},
    "key": {CONFIG: configured(registry(FORM.replace('"number"', '"id"')), "origin")},
    "title_column": {CONFIG: configured(registry(FORM.replace('title_column = "Coin name"', 'title_column = "Symbol"'),
                                                 FROM), "origin")},
}


@pytest.mark.parametrize("drop", DROPS)
def test_a_branch_may_not_drop_a_row_before_its_recording(world, drop):
    # refs: AC-draft-4b6ca5-4
    fixture = stated(world)
    fixture.land(file(*SOUND, NO_SYMBOL))
    answer = fixture.check_branch(fixture.branch("drop", DROPS[drop]))
    found = [line for line in answer.err.splitlines() if f"error[{UNRECORDED}]" in line]
    assert answer.code == 1 and len(found) == 1 and "COIN-1505" in found[0], told(answer)


def test_an_empty_row_filled_is_a_row_added(world):
    # refs: AC-draft-4b6ca5-4
    vault = ("70", "VLT", "Vault")
    rows = put(SOUND, FREE, vault)
    fixture = stated(world)
    answer = fixture.check_branch(fixture.branch("fill", file(*rows)))
    passes(answer, given=1, row=0)
    assert "COIN-70" in given_notices(answer)[0], told(answer)
    fixture.merge("fill")
    refused(fixture.check_main(), (UNRECORDED, key_cell(rows, vault)))
    fixture.record()
    assert fixture.rows()[70] == ("active", "#COIN-70")
    passes(fixture.check_main(), given=0)


def test_two_rows_landed_with_one_number_are_granted_to_neither(world):
    # refs: AC-draft-4b6ca5-4
    delta, extra = ("1505", "DEL", "Delta"), ("1506", "OTH", "Other")
    rows = (*SOUND, GAMMA, extra, delta)
    fixture = stated(world)
    commit = fixture.land(file(*rows))
    has(fixture.check_main(), FORM_ROWS, key_cell(rows, delta))
    answer = fixture.tessr(fixture.on_main(fixture.a), "adopt", "--landed", "--at", commit)
    assert answer.code == 1 and "1505" in answer.err, told(answer)
    assert 1505 not in fixture.rows() and fixture.rows()[1506] == ("active", "#COIN-1506"), fixture.rows()
