"""The stated way back of a Ledger that a clear or a purge deleted and the default branch declares (ADR-13.2, *The
limit*): `tessr ledger reset <key> --plan --include <old head> --floor <recorded counter>`, from the clone that ran the
command, once it pulled the configuration. What the old Ledger alone held comes back, and no number is given twice."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.installed import CONFIGURATION, configured, decision, edit, installed, land, ok, run_line
from support.world import World

ALLOC = "refs/tessera/alloc/adr"
JOBS = """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
"""
CLEAR, PURGE = ("setup", "clear"), ("ledger", "purge", "adr")
buttons = pytest.mark.parametrize("button", [pytest.param(CLEAR, id="clear"), pytest.param(PURGE, id="purge")])


def pressed(world: World, repo: Path, button: tuple[str, ...]) -> None:
    plan = ok(world, repo, *button, "--plan", "--json").json()
    ok(world, repo, *button, "--confirm", plan.get("project") or plan["registry"], "--digest", plan["digest"])


def deleted(world: World, button: tuple[str, ...], *, rewound: bool = False) -> tuple[Path, Path, Path, str]:
    """`adr` at counter 3: DEC-1 retired by DEC-2, and DEC-3, never landed. Its declaration removed, its Ledger deleted
    by `button`, then the revert of that removal landed by a colleague. The clone that ran it, which has pulled; the
    remote; the colleague's clone; the head deleted, which with `rewound` is the one at counter 2 that the remote's
    Ledger was put back to before the plan."""
    repo, remote = installed(world)
    configured(repo, JOBS)
    for title in ("One", "Two"):
        decision(world, repo, title)
    land(world, repo)
    ok(world, repo, "init")
    ok(world, repo, "retire", "DEC-1", "--by", "DEC-2", "--now")
    earlier = world.remote_refs(remote)[ALLOC]
    third = ok(world, repo, "mint", "adr", "Three", "--json").json()
    assert third["id"] == "DEC-3", third
    (repo / third["path"]).unlink()
    if button == CLEAR:
        pressed(world, repo, CLEAR)
    else:
        text = (repo / CONFIGURATION).read_text("utf-8")
        edit(repo / CONFIGURATION, text[text.index("[registries.adr]"):text.index("[registries.job]")], "")
    land(world, repo, "adr is no longer declared")
    colleague = world.clone(remote, "colleague")
    world.git(colleague, "revert", "--no-edit", "HEAD")
    if rewound:
        world.git(remote, "update-ref", ALLOC, earlier)
    head = world.remote_refs(remote)[ALLOC]
    assert world.ledger_file(remote, head, "counter") == ("2\n" if rewound else "3\n")
    pressed(world, repo, button)
    assert ALLOC not in world.remote_refs(remote), world.remote_refs(remote)
    world.git(colleague, "push", "-q", "origin", "main")
    world.git(repo, "pull", "-q", "origin", "main")
    return repo, remote, colleague, head


def back(world: World, repo: Path, head: str) -> dict:
    return ok(world, repo, "ledger", "reset", "adr", "--plan", "--include", head, "--floor", "3", "--json").json()


def applied(world: World, repo: Path, remote: Path, head: str) -> None:
    plan = back(world, repo, head)
    assert plan["floor"] == 3, plan
    ok(world, repo, "ledger", "reset", "adr", "--include", head, "--floor", "3", "--confirm", "adr", "--digest",
       plan["digest"])
    assert world.remote_refs(remote)[ALLOC] == world.remote_refs(remote)["refs/tessera/reset/adr/1"]


def came_back(world: World, repo: Path) -> None:
    """DEC-1's successor is known again, and the next number is one that nobody was given."""
    resolved = ok(world, repo, "resolve", "DEC-1", "--json").json()
    assert resolved["state"] == "retired" and "DEC-2" in str(resolved["superseded_by"]), resolved
    assert ok(world, repo, "mint", "adr", "Four", "--json").json()["id"] == "DEC-4"


@buttons
def test_a_ledger_deleted_under_a_declaration_is_put_back_by_the_push_the_plan_ends_on(world, button):
    # refs: AC-draft-ec0212-1, ADR-13.2
    repo, remote, _, head = deleted(world, button)
    line = f"git push origin {head}:{ALLOC}"
    following = back(world, repo, head)["next"][-1]
    assert following.endswith(line), following
    ran = run_line(world, repo, line)
    assert ran.returncode == 0 and world.remote_refs(remote)[ALLOC] == head, ran.stdout + ran.stderr
    came_back(world, repo)


@buttons
def test_a_ledger_deleted_under_a_declaration_is_joined_to_the_one_started_since(world, button):
    # refs: AC-draft-ec0212-1, ADR-13.2
    # After a purge, a convergence refuses each file at or below the floor: a new Ledger starts once the files are gone.
    repo, remote, colleague, head = deleted(world, button)
    if button == PURGE:
        world.git(colleague, "rm", "-q", "docs/adr/DEC-1.md", "docs/adr/DEC-2.md")
        land(world, colleague, "The two decisions are filed elsewhere")
        world.git(repo, "pull", "-q", "origin", "main")
    ok(world, colleague, "setup", "converge")
    assert world.remote_refs(remote)[ALLOC] != head
    applied(world, repo, remote, head)
    came_back(world, repo)


@buttons
def test_the_way_back_from_a_rewound_remote_never_gives_a_number_again(world, button):
    # refs: AC-draft-ec0212-1, ADR-13.2
    repo, remote, _, head = deleted(world, button, rewound=True)
    applied(world, repo, remote, head)
    came_back(world, repo)
