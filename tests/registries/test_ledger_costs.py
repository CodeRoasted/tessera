"""The costs of AC-625 and AC-626: a check, a validation and a mint start no more git processes than
they started before the rule that a place holds one Entry and that a draft is told by its title (ADR-2.2).

Each bound is the count of `main` at cd4854ea on this same fixture (35 and 33 for the mints, 245 for the validation of two
ledgers), with what the contract adds to look for the Ledger heads that git holds: one read of git's log for each Ledger
granted in, and for a validation one process more for each. The remote is a local bare repository."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from support.recording_git import recorded, recording
from support.view import ok
from support.world import write_lf as _write_lf

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
column = "Work"
key = "text"
"""
BEFORE = {"check": 30, "validation": 249, "mint dec": 36, "mint wip": 34}


def told(call: list[str]) -> str:
    """A git's subcommand and its arguments, the options git takes before it left out."""
    rest = list(call)
    while rest and rest[0].startswith("-"):
        if rest.pop(0) in ("-C", "-c"):
            rest.pop(0)
    return " ".join(rest)[:100]


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def digest(world, repo: Path) -> str:
    return re.search(r"^digest:? ([0-9a-f]{16})$", ok(world.tessr(repo, "draft", "stop", "--plan"), "plan").out, re.M)[1]


def drafting(world, repo: Path, *titles: str) -> None:
    world.git(repo, "switch", "-qc", "work")
    ok(world.tessr(repo, "draft", "start"), "draft start")
    for registry in ("dec", "wip"):
        for title in titles:
            ok(world.tessr(repo, "mint", registry, title), title)
    world.commit_all(repo, "four drafts")


def busy(world) -> Path:
    """Clone `b`, level with a remote whose ledgers hold an Entry landed and two that a validation of `a` gave, so that
    each `map` names drafts of `a`. `b` has minted in both since that landing: the numbers that landed are read once per
    commit of the Default branch (ADR-2.2), and that reading is paid."""
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": "| Work | Note |\n|---|---|\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for registry in ("dec", "wip"):
        ok(world.tessr(a, "mint", registry, "Landed"), "mint")
    world.commit_all(a, "one of each")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    drafting(world, a, "One of a", "Two of a")
    ok(world.tessr(a, "draft", "stop", "--digest", digest(world, a)), "the validation of another clone")
    world.commit_all(a, "validated")
    world.git(a, "switch", "-q", "main")
    b = world.clone(remote, "b")
    for repo, title in ((b, "Warm"), (a, "Later")):
        for registry in ("dec", "wip"):
            ok(world.tessr(repo, "mint", registry, title), title)
    world.commit_all(b, "the warm ones")
    ok(world.tessr(b, "system", "fetch"), "fetch")
    for registry in ("dec", "wip"):
        assert "-draft-" in world.ledger_file(remote, f"refs/tessera/alloc/{registry}", "map"), "the premise"
    return b


@pytest.mark.parametrize("act", sorted(BEFORE))
def test_no_act_starts_more_git_processes_than_before(world, act):
    # refs: AC-625, AC-626, AC-636
    clone = busy(world)
    argv = {"check": ("check",), "mint dec": ("mint", "dec", "Minted"), "mint wip": ("mint", "wip", "Minted")}.get(act)
    if not act.startswith("mint"):
        drafting(world, clone, "One of b", "Two of b")
    argv = argv or ("draft", "stop", "--digest", digest(world, clone))
    world.tessr(clone, "system", "engine", "stop")
    env, log = recording(world)
    ok(world.tessr(clone, *argv, env=env), act)
    world.tessr(clone, "system", "engine", "stop")
    ran = [told(call) for call in recorded(log)]
    before = BEFORE[act] + (os.name == "nt")  # there an engine asks its git `--exec-path`, once (ADR-29.2.3)
    assert 0 < len(ran) <= before, f"{len(ran)} git processes, {before} before:\n" + "\n".join(ran)
