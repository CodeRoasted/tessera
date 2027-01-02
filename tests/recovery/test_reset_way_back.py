"""The way back of a Ledger that an earlier build's purge or clear deleted and that the default branch declares (ADR-13.2,
ADR-34.2.6): a clone that holds the old head joins it by a reset, which tessr names. What the old Ledger alone held comes back,
and no number is given twice.

The world (`deleted`): `adr` (DEC) at counter 3, DEC-1 retired by DEC-2, both landed, and DEC-3 never landed; its
declaration removed; its Ledger deleted, as the earlier build recorded it; then `adr` declared again."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from support import oldrecords
from support.installed import CONFIGURATION, edit, land, ok, run_line
from support.landed import HEAD, landed_repo
from support.world import World, write_lf

ALLOC = "refs/tessera/alloc/adr"
FLOOR = "refs/tessera/floor/DEC"
TABLE = "\n[registries.{key}]\nprefix = \"{prefix}\"\ntitle = \"{key}\"\ncounter_start = 1\n\n[registries.{key}.storage]\n"
ADR = TABLE.format(key="adr", prefix="DEC")
DIRECTORY = ADR + 'kind = "directory"\npath = "docs/adr"\n'
BY_TEXT = ADR + 'kind = "file"\npath = "docs/adr.md"\n\n[registries.adr.rows]\non = "table"\ncolumn = "Term"\nkey = "text"\n'
JOBS = TABLE.format(key="job", prefix="JOB") + 'kind = "directory"\npath = "docs/job"\n'
ROWS = "# Decisions\n\n| Term | Meaning |\n|---|---|\n"
LOOSE = "docs/adr/loose.md"
STATED, UNSTATED, KEYED = "names that state the number", "a name that states none", "rows keyed by their text"
CLEAR, PURGE = "clear", "purge"
buttons = pytest.mark.parametrize("button", [CLEAR, PURGE])


@dataclass
class Deleted:
    """The clone where the Ledger was deleted, the remote, a colleague's clone, and the head deleted."""
    repo: Path
    remote: Path
    colleague: Path
    head: str


def deleted(world: World, button: str, kind: str = STATED, *, rewound: bool = False) -> Deleted:
    """This file's world. With `rewound`, the remote's Ledger was put back to its head at counter 2 before it was deleted."""
    adr = BY_TEXT if kind == KEYED else DIRECTORY
    repo = landed_repo(world, HEAD + adr + JOBS, {"docs/adr.md": ROWS} if kind == KEYED else {"README.md": "# It\n"})
    remote = world.root / "remote.git"
    ok(world, repo, "mint", "adr", "One")
    if kind == UNSTATED:
        write_lf(repo / LOOSE, "# Loose\n\nIts name states no number.\n")
        ok(world, repo, "adopt", LOOSE)
    else:
        ok(world, repo, "mint", "adr", "Two")
    land(world, repo, "Two decisions")
    ok(world, repo, "retire", "DEC-1", "--by", "DEC-2", "--now")
    earlier = world.remote_refs(remote)[ALLOC]
    assert ok(world, repo, "mint", "adr", "Three", "--json").json()["id"] == "DEC-3"
    world.git(repo, "checkout", "-q", "--", "docs")
    world.git(repo, "clean", "-qfd", "docs")
    if button == PURGE:
        edit(repo / CONFIGURATION, adr, "")
        land(world, repo, "adr is no longer declared")
    if rewound:
        world.git(remote, "update-ref", ALLOC, earlier)
    head = world.remote_refs(remote)[ALLOC]
    if button == PURGE:
        oldrecords.purged(world, repo, "adr")
    else:
        oldrecords.cleared(world, repo)
    assert ALLOC not in world.remote_refs(remote), world.remote_refs(remote)
    colleague = world.clone(remote, "colleague")
    world.git(colleague, "revert", "--no-edit", "HEAD")
    world.git(colleague, "push", "-q", "origin", "main")
    return Deleted(repo, remote, colleague, head)


def reset_of(head: str, floor: int = 3) -> str:
    return f"tessr ledger reset adr --plan --include {head} --floor {floor}"


def ran(world: World, repo: Path, line: str) -> str:
    """What `line` printed, run as printed: it exits 0."""
    done = run_line(world, repo, line)
    assert done.returncode == 0, f"{line}: exit {done.returncode}\n{done.stdout}{done.stderr}"
    return done.stdout


def applied(world: World, repo: Path, head: str, plan: str) -> None:
    """The plan that `reset_of` printed, applied."""
    assert [line for line in plan.splitlines() if line.startswith("floor ")][0].startswith("floor 3 "), plan
    [digest] = [line.split()[1] for line in plan.splitlines() if line.startswith("digest ")]
    ok(world, repo, "ledger", "reset", "adr", "--include", head, "--floor", "3", "--confirm", "adr", "--digest", digest)


def came_back(world: World, repo: Path) -> None:
    """DEC-1's successor is known again, and the next number is one that nobody was given."""
    ok(world, repo, "system", "fetch")
    resolved = ok(world, repo, "resolve", "DEC-1", "--json").json()
    assert resolved["state"] == "retired" and "DEC-2" in str(resolved["superseded_by"]), resolved
    assert ok(world, repo, "mint", "adr", "Four", "--json").json()["id"] == "DEC-4"


# -- it runs as printed -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", [STATED, UNSTATED, KEYED])
@buttons
def test_where_no_ledger_stands_nothing_is_released_and_the_plan_ends_on_the_push(world, button, kind):
    # refs: AC-450, ADR-13.2
    fx = deleted(world, button, kind)
    plan = ran(world, fx.repo, f"git pull -q origin main && {reset_of(fx.head)}")
    assert "released 0" in plan.splitlines(), plan
    push = f"git push origin {fx.head}:{ALLOC}"
    assert plan.splitlines()[-1].endswith(push), plan
    ran(world, fx.repo, push)
    assert world.remote_refs(fx.remote)[ALLOC] == fx.head
    came_back(world, fx.repo)


@buttons
def test_where_a_new_ledger_started_the_apply_joins_the_old_one_to_it(world, button):
    # refs: AC-450, ADR-13.2
    # After a purge, a convergence refuses each file at or below the floor: a new Ledger starts once the files are gone.
    fx = deleted(world, button)
    if button == PURGE:
        world.git(fx.colleague, "rm", "-q", "docs/adr/DEC-1.md", "docs/adr/DEC-2.md")
        land(world, fx.colleague, "The two decisions are filed elsewhere")
    ok(world, fx.colleague, "setup", "converge")
    assert world.remote_refs(fx.remote)[ALLOC] != fx.head
    applied(world, fx.repo, fx.head, ran(world, fx.repo, f"git pull -q origin main && {reset_of(fx.head)}"))
    came_back(world, fx.repo)


@buttons
def test_from_a_rewound_remote_a_number_is_never_given_again(world, button):
    # refs: AC-450, ADR-13.2
    fx = deleted(world, button, rewound=True)
    applied(world, fx.repo, fx.head, ran(world, fx.repo, f"git pull -q origin main && {reset_of(fx.head)}"))
    came_back(world, fx.repo)


def test_the_refusal_at_the_floor_names_the_same_reset(world):
    # refs: AC-450, ADR-34.2.6
    fx = deleted(world, PURGE, rewound=True)
    world.git(fx.repo, "pull", "-q", "origin", "main")
    refused = world.tessr(fx.repo, "setup", "converge", "--json").error()
    refused = refused[0] if isinstance(refused, list) else refused
    assert refused["code"] == "E-ADOPT-FLOOR", refused
    assert refused["next"].startswith(
        f"if the purge of adr was a mistake, put its ledger back: {reset_of(fx.head)}; else "), refused


@buttons
def test_declared_again_the_refusals_name_the_reset_first_in_a_clone_that_holds_the_old_head_alone(world, button):
    # refs: AC-450, ADR-34.2.6
    fx = deleted(world, button)
    world.git(fx.repo, "pull", "-q", "origin", "main")
    ok(world, fx.repo, "system", "fetch")
    first = reset_of(fx.head)
    fresh = world.clone(fx.remote, "fresh")
    ok(world, fresh, "system", "fetch")
    if button == CLEAR:  # the check judges a cleared Registry by its files, unless it cannot know that they are all
        for repo in (fx.repo, fresh):
            world.git(repo, "remote", "set-url", "origin", str(world.root / "gone.git"))
    for argv in [("check",)] + [("setup", "converge")] * (button == PURGE):
        told = world.tessr(fx.repo, *argv)
        nexts = [line.strip() for line in told.err.splitlines() if line.startswith("  next: ")]
        assert told.code and any(first in line.split("; else ")[0] for line in nexts), (argv, told.out + told.err)
        other = world.tessr(fresh, *argv)
        assert "--include" not in other.out + other.err, other.out + other.err


def test_the_floor_and_every_row_stand_after_the_push_that_the_plan_ends_on(world):
    # refs: AC-450
    fx = deleted(world, PURGE)
    floor = world.git(fx.remote, "rev-parse", FLOOR)
    world.git(fx.repo, "pull", "-q", "origin", "main")
    lines = ok(world, fx.repo, *reset_of(fx.head).split()[1:]).out.splitlines()
    assert {"retired 1: DEC-1", "kept 2: DEC-2, DEC-3"} <= set(lines), "\n".join(lines)
    push = lines[-1].split("git push", 1)
    assert lines[-1].startswith("next: ") and "--force" not in lines[-1] and "+" not in push[1], lines[-1]
    ran(world, fx.repo, "git push" + push[1])
    assert world.ledger_file(fx.remote, ALLOC, "entries") == world.ledger_file(fx.remote, fx.head, "entries")
    assert ok(world, fx.repo, "system", "fetch") and ok(world, fx.repo, "check", "--tree", "default")
    assert world.git(fx.remote, "rev-parse", FLOOR) == floor
