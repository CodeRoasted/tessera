"""AC-483: an owner who lets an agent handle Tessera is told to have it draft, and no act of the agent reaches the others
before the owner validates. The advice `tessr setup agents` prints is run as it says, line for line, on a repository
with a remote, a directory Registry and a File registry; what the others share is read from the remote's own refs."""

from __future__ import annotations

import re
from pathlib import Path


from support.view import ok
from support.world import write_lf

REGISTRIES = """\
schema = 15

[project]
name = "advised"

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
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "heading"
level = 2
"""
POLICY = '\n[policy]\ndraft = "{}"\n'
ADVICE = ('an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on main makes '
          "every branch draft")
PROVISIONAL = r"(?:DEC|NOTE)-draft-[0-9a-f]+-[1-9][0-9]*"


def advised(world) -> tuple[Path, Path, str]:
    """The remote; clone A on `main`, which holds what `tessr setup agents` wrote, `DEC-1` and `NOTE-1`, landed; and what
    that command printed."""
    remote = world.seeded_remote(REGISTRIES, {"readme.md": "# Advised\n", "docs/notes.md": "# Notes\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    printed = ok(world.tessr(a, "setup", "agents"), "setup agents").out
    ok(world.tessr(a, "mint", "decisions", "One"), "mint a decision")
    ok(world.tessr(a, "mint", "notes", "One"), "mint a note")
    landed(world, a, "the agent files and two entries")
    return remote, a, printed


def landed(world, clone: Path, message: str) -> None:
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "HEAD:main")


def shared(world, clone: Path) -> str:
    return world.git(clone, "ls-remote", "origin", "refs/tessera/*")


def policy(world, a: Path, value: str) -> None:
    config = a / ".tessera/registries.toml"
    text = config.read_text("utf-8").split(POLICY.partition("{")[0])[0]
    write_lf(config, text + POLICY.format(value))
    landed(world, a, f"policy.draft = {value}")


def test_the_advised_route_drafts_every_act_and_the_owner_grants_the_numbers_from_the_plan(world):
    # refs: AC-483
    _, a, printed = advised(world)
    assert ADVICE in printed.splitlines(), printed
    before = shared(world, a)
    world.git(a, "switch", "-q", "-c", "agent-work")
    started = ok(world.tessr(a, "draft", "start"), "draft start")
    world.git(a, "add", ".tessera")
    world.git(a, "commit", "-q", "-m", "Draft every act")
    assert "drafting: on (agent-work)" in ok(world.tessr(a, "status"), "status").out.splitlines(), started.out
    drafted = []
    for registry in ("decisions", "notes"):
        minted = ok(world.tessr(a, "mint", registry, "Two"), registry).out
        assert re.match(rf"{PROVISIONAL}\t", minted), minted
        drafted.append(minted.split("\t")[0])
    refused = world.tessr(a, "retire", "DEC-1", "--force", "--now")
    assert refused.code == 1 and "error[E-DRAFT-SHARED]" in refused.err, (refused.code, refused.err)
    ok(world.tessr(a, "retire", "DEC-1", "--force"), "retire, drafted")
    assert re.search(r"^retire\tDEC-1\t", (a / ".tessera/moves").read_text("utf-8"), re.M)
    world.commit_all(a, "the agent's work")
    world.git(a, "push", "-q", "-u", "origin", "agent-work")
    assert shared(world, a) == before, "an act of the agent reached the others"
    plan = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan").out
    for provisional in drafted:
        granted = f"{provisional.split('-')[0]}-2"
        assert any(provisional in line and re.search(rf"\b{granted}\b", line) for line in plan.splitlines()), plan
    assert "would retire DEC-1" in plan and shared(world, a) == before, plan
    digest = re.search(r"tessr draft stop --digest ([0-9a-f]+)$", plan.rstrip().splitlines()[-1])
    assert digest, plan
    ok(world.tessr(a, "draft", "stop", "--digest", digest[1]), "the validation")
    assert shared(world, a) != before
    assert [ok(world.tessr(a, "resolve", entry, "--json"), entry).json()["id"] for entry in ("DEC-2", "NOTE-2")] == \
        ["DEC-2", "NOTE-2"]


def test_the_policy_landed_makes_every_clone_draft_and_landed_back_makes_none(world):
    # refs: AC-483
    remote, a, _ = advised(world)
    policy(world, a, "all")
    before = shared(world, a)
    b = world.clone(remote, "b")

    def first_mint(branch: str) -> str:
        world.git(b, "fetch", "-q", "origin")
        world.git(b, "switch", "-q", "-c", branch, "--no-track", "origin/main")
        return ok(world.tessr(b, "mint", "decisions", "Two"), "mint").out

    minted = first_mint("team-work")
    assert re.match(rf"{PROVISIONAL}\t", minted) and shared(world, a) == before, minted
    world.commit_all(b, "drafted")
    policy(world, a, "endings")
    assert first_mint("later-work").startswith("DEC-2\t")
