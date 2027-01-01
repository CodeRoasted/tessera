"""AC-449: a Ledger commit that does not parse is refused as no Ledger commit, never an internal error, and a reset
takes it as a parent it reads no row from (ADR-34.2.5).

The world (`fixture`): a remote whose `main` declares the directory Registries `decisions` (DEC) and `notes` (NOTE);
clone A minted DEC-1 and DEC-2 and NOTE-1, and pushed a commit by hand, a child of the `decisions` Ledger's head, of one
of the kinds `BAD` lists. The documents' commit is dated 2026-01-02, a day no Ledger records, so a row dated from the
default branch's history rather than from its Ledger shows. Clone B is cloned after it, so it never saw the Ledger
before the bad commit."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.restore import hand_commit
from support.view import ok
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "unreadable"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
REMOTE_REF = "refs/tessera/alloc/decisions"
VIEW = "refs/tessera/fetched/origin/decisions"
BAD = {
    "garbage": {"entries": "garbage\n"},
    "a state none of the four": None,
    "an active row with an empty locator": None,
    "names": {"names": "not a names record\n"},
    "superseded": {"superseded": "1\n"},
    "map": {"map": "draft\n"},
    "no granted": {"granted": None},
    "garbage and no granted": {"entries": "garbage\n", "granted": None},
}
"""Each commit pushed by hand: the files it replaces, None for a file removed; the state's and the locator's commits are
built from the head's own `entries` (`EDITED`)."""
EDITED = {
    "a state none of the four": lambda entries: entries.replace("\tactive\t", "\tbound\t", 1),
    "an active row with an empty locator": lambda entries: re.sub(r"\tactive\t[^\t\n]+\t", "\tactive\t\t", entries, count=1),
}
"""How each commit whose files `BAD` leaves out changes the head's `entries`: its first row alone."""


def fixture(world, kind: str, counter: str | None = None) -> tuple[Path, Path, str, str]:
    """The remote, clone A, the good head and the bad commit A pushed onto it."""
    remote = world.seeded_remote(REGISTRIES, {"docs/decisions/.keep": "", "docs/notes/.keep": ""})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for registry, title in (("decisions", "One"), ("decisions", "Two"), ("notes", "A note")):
        ok(world.tessr(a, "mint", registry, title), f"mint {title}")
    world.git(a, "add", "-A")
    committed = run_bounded(["git", "commit", "-q", "-m", "three documents"], cwd=a, capture_output=True,
                            env={**world.env, "GIT_COMMITTER_DATE": "2026-01-02T00:00:00+0000"})
    assert committed.returncode == 0, committed.stderr
    world.git(a, "push", "-q", "origin", "main")
    good = world.git(a, "rev-parse", VIEW)
    files = BAD[kind] if BAD[kind] is not None else {
        "entries": EDITED[kind](world.ledger_file(a, VIEW, "entries"))}
    if counter is not None:
        files = {**files, "counter": counter}
    bad = hand_commit(world, a, good, files, f"a commit pushed by hand: {kind}")
    world.git(a, "push", "-q", "origin", f"{bad}:{REMOTE_REF}")
    return remote, a, good, bad


def regression(result, what: str) -> dict:
    assert result.code == 1, f"{what}: {result.out}{result.err}"
    assert "E-ENGINE-INTERNAL" not in result.out + result.err, f"{what}: {result.out}{result.err}"
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    assert (error["code"], error["location"], error["next"]) == (
        "E-ALLOC-REGRESSION", REMOTE_REF, "tessr ledger reset decisions --plan"), f"{what}: {error}"
    return error


@pytest.mark.parametrize("kind", sorted(BAD))
def test_ac449_every_command_that_reads_the_ledger_refuses_it_as_no_ledger_commit_and_names_the_reset_plan(world,
                                                                                                          kind):
    remote, a, good, bad = fixture(world, kind)
    b = world.clone(remote, "b")
    for repo, clone in ((a, "the clone that saw the Ledger"), (b, "a fresh clone")):
        for argv in (("mint", "decisions", "Three"), ("sync",), ("sync", "--plan"), ("check",)):
            error = regression(world.tessr(repo, *argv, "--json"), f"{' '.join(argv)} in {clone}")
            assert error["found"] == f"{bad}, which is not a Tessera ledger commit", error
    fresh = world.clone(remote, "fresh")
    minted = world.tessr(fresh, "mint", "notes", "Another note", "--json")
    assert minted.code == 0 and minted.json()["id"] == "NOTE-2", \
        f"a command naming another Registry alone is not refused: {minted.out}{minted.err}"


@pytest.mark.parametrize("kind", ["garbage", "no granted"])
def test_ac449_the_reset_takes_the_head_as_a_parent_it_reads_no_row_from_and_its_apply_is_a_fast_forward(world, kind):
    remote, a, good, bad = fixture(world, kind)
    planned = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan", "--json"), "reset plan").json()
    assert planned["parents"] == [{"commit": bad, "counter": 2, "source": "remote head", "ledger": False,
                                   "rows_from": [good]}], planned["parents"]
    assert (planned["kept"], planned["released"]) == (["DEC-1", "DEC-2"], []), planned
    text = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan"), "reset plan text").out.splitlines()
    assert f"parent {bad} not a ledger commit (remote head): rows read from {good}" in text, text
    applied = world.tessr(a, "ledger", "reset", "decisions", "--confirm", "decisions", "--digest", planned["digest"],
                          "--json")
    assert applied.code == 0, applied.out + applied.err
    epoch = world.git(remote, "rev-parse", REMOTE_REF)
    assert world.git(remote, "rev-parse", f"{epoch}^1") == bad, "the epoch is a child of the head that does not read"
    assert world.ledger_file(remote, epoch, "granted") == world.ledger_file(a, good, "granted"), \
        "each row keeps the grant day the commit its rows were read from records"
    for argv in (("sync", "--plan"), ("check",)):
        assert world.tessr(a, *argv).code == 0, argv
    assert [ok(world.tessr(a, "resolve", f"DEC-{n}", "--json"), "resolve").json()["state"] for n in (1, 2)] == [
        "bound", "bound"]
    assert ok(world.tessr(a, "mint", "decisions", "Three", "--json"), "mint").json()["id"] == "DEC-3"


def test_ac449_a_counter_the_head_states_above_every_other_witness_sets_the_floor(world):
    remote, a, good, bad = fixture(world, "garbage", counter="9\n")
    planned = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan", "--json"), "reset plan").json()
    assert planned["floor"] == 9, planned
    assert ok(world.tessr(a, "ledger", "reset", "decisions", "--confirm", "decisions", "--digest", planned["digest"]),
              "apply")
    assert ok(world.tessr(a, "mint", "decisions", "Three", "--json"), "mint").json()["id"] == "DEC-10"


@pytest.mark.parametrize("kind", ["garbage", "no granted"])
def test_ac449_removing_the_registry_of_an_unreadable_ledger_is_refused_in_every_tree(world, kind):
    """With a Ledger that reads, `E-CONVERGE-REMOVED` keeps the active numbers: with one that does not, the refusal says so,
    and the removal passes nowhere."""
    remote, *_ = fixture(world, kind)
    repo = world.clone(remote, "fresh")
    config = (repo / ".tessera/registries.toml").read_text("utf-8")
    kept = config[:config.index("[registries.decisions]")] + config[config.index("[registries.notes]"):]
    write_lf(repo / ".tessera/registries.toml", kept)
    world.git(repo, "add", "-A")
    for argv in (("check",), ("check", "--tree", "staged"), ("check", "--changed")):
        regression(world.tessr(repo, *argv, "--json"), " ".join(argv))
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the Registry removed")
    regression(world.tessr(repo, "check", "--tree", "HEAD", "--json"), "check --tree HEAD")
