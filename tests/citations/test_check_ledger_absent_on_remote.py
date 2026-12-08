"""AC-134 as amended on 2026-12-07 (ADR-8.2): a run's own fetch of the ledgers that finds a Registry's Ledger absent on
the remote shows the ledgers were fetched, so the absent Ledger is judged as its initialisation; `--fetched`, the
caller's statement, shows nothing, and keeps the fetch as its `next:`.

The fixture is the case the amendment was read from: a repository of one Registry, declared and landed before any
Ledger exists, where no other Ledger can show a fetch. The remote counts the fetches it serves (`support.lazy.Remote`),
so "fetches once" and "never fetches" are the remote's own count."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.check import NEXT_FETCH, shim, stamp_block
from support.lazy import Remote
from support.world import run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "ercs"

[registries.ercs]
prefix = "ERC"
title = "ERCs"
counter_start = 1

[registries.ercs.storage]
kind = "directory"
path = "ERCS"
file_name = "erc-{n}.md"
"""
FILES = {"ERCS/erc-20.md": "# ERC-20 — Token\n\nBody.\n", "ERCS/erc-721.md": "# ERC-721 — NFT\n\nBody.\n"}
PROJECTED = "absent, judged as its initialisation: counter 721, adopted ERC-20, ERC-721"
"""The stamp's `ercs` line once the run's own fetch found no Ledger (AC-134 as amended)."""
ADOPT_NOTES = "tessr setup converge && tessr adopt ERCS/notes.md --plan"
"""The `next:` of the one item the projection does not decide, an unnumbered file (AC-134)."""


def one_registry(world) -> tuple[Remote, Path]:
    """A remote whose `main` declares `ercs` alone over ERC-20 and ERC-721 and holds no Ledger, and a clone of it whose
    fetches the remote counts."""
    remote = Remote(world, world.seeded_remote(REGISTRIES, FILES))
    clone = remote.counting(world.clone(remote.path, "clone"))
    assert world.git(remote.path, "for-each-ref", "refs/tessera/") == "", "the premise: the remote holds no Ledger"
    return remote, clone


def nexts(result) -> list[str]:
    return [error["next"] for error in result.json()["errors"]]


def test_ac134_a_runs_own_fetch_that_finds_no_ledger_judges_it_as_its_initialisation(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        result = world.tessr(clone, "check", "--tree", "default", "--verbose")
    assert served == [1], f"the run fetches once, served {served}:\n{result.out}{result.err}"
    assert (result.code, result.err) == (0, ""), f"exit {result.code}:\n{result.out}{result.err}"
    stamp = stamp_block(result.out)
    assert (stamp.fetched, stamp.ledgers) == ("fetched by this run", {"ercs": PROJECTED}), \
        f"the stamp names the run's fetch and the projection:\n  actual: {(stamp.fetched, stamp.ledgers)!r}\n{result.out}"
    with remote.count() as served:
        payload = world.tessr(clone, "check", "--tree", "default", "--json")
    assert (payload.code, payload.json()["errors"], payload.json()["fetched"]) == (0, [], "run"), payload.out


def test_ac134_after_the_runs_own_fetch_an_undecided_item_names_its_own_next_never_the_fetch(world):
    _, clone = one_registry(world)
    write_lf(clone / "ERCS/notes.md", "# Notes\n\nNo number.\n")
    world.commit_all(clone, "notes")
    world.git(clone, "push", "-q", "origin", "main")
    result = world.tessr(clone, "check", "--tree", "default", "--json")
    errors = [(error["code"], error["location"]) for error in result.json()["errors"]]
    assert (result.code, errors) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/ercs")]), \
        f"exit {result.code}, {result.json()['errors']}"
    error = result.json()["errors"][0]
    assert "ERCS/notes.md" in error["found"], f"found names the undecided file: {error['found']!r}"
    assert error["next"] == ADOPT_NOTES, f"next:\n  actual:   {error['next']!r}\n  expected: {ADOPT_NOTES!r}"
    assert result.json()["fetched"] == "run", result.out


def test_ac134_the_commit_hook_answers_as_the_runs_own_fetch_does(world, tmp_path):
    remote, clone = one_registry(world)
    assert world.tessr(clone, "setup", "hooks").code == 0
    write_lf(clone / "ERCS/erc-20.md", "# ERC-20 — Token\n\nBody, edited.\n")
    world.git(clone, "add", "ERCS/erc-20.md")
    with remote.count() as served:
        proc = run_bounded(["git", "commit", "-q", "-m", "edit ERC-20"], cwd=clone,
                           env={**world.env, **shim(tmp_path)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           encoding="utf-8")
    assert proc.returncode == 0, f"the hook passes the commit, exit {proc.returncode}:\n{proc.stdout}"
    assert served == [1], f"the hook fetches once, served {served}:\n{proc.stdout}"
    assert NEXT_FETCH not in proc.stdout, f"no next: of the hook is the fetch:\n{proc.stdout}"


def test_ac134_fetched_states_a_fetch_and_shows_none_so_it_keeps_the_fetch(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        result = world.tessr(clone, "check", "--tree", "default", "--fetched", "--json")
    assert served == [0], f"--fetched never fetches, served {served}"
    errors = [(error["code"], error["location"]) for error in result.json()["errors"]]
    assert (result.code, errors) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/ercs")]), \
        f"--fetched is no observation, so the precondition does not hold: exit {result.code}, {result.json()['errors']}"
    assert nexts(result) == [NEXT_FETCH], f"next:\n  actual: {nexts(result)!r}"
