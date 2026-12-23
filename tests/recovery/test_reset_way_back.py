"""The way back of a Ledger that a clear or a purge deleted and the default branch declares (ADR-13.2, *The limit*;
ADR-34.2.6): the line that the command prints, right as it is, in the clone that ran it. What the old Ledger alone held
comes back, and no number is given twice.

The world (`deleted`): `adr` (DEC) at counter 3, DEC-1 retired by DEC-2, both landed, and DEC-3 never landed; its
declaration removed; its Ledger deleted; then the revert of that removal landed by a colleague."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from support.installed import CONFIGURATION, edit, land, ok, run_line
from support.landed import HEAD, landed_repo
from support.world import World, write_lf
from tessr.foundation.gitio import Git
from tessr.registries import ledger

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
CLEAR, PURGE = ("setup", "clear"), ("ledger", "purge", "adr")
buttons = pytest.mark.parametrize("button", [pytest.param(CLEAR, id="clear"), pytest.param(PURGE, id="purge")])


@dataclass
class Deleted:
    """The clone that ran the command, the remote, the colleague's clone, the head deleted, and what the plan and the
    apply printed."""
    repo: Path
    remote: Path
    colleague: Path
    head: str
    plan: str
    apply: str


def pressed(world: World, repo: Path, button: tuple[str, ...]) -> tuple[str, str]:
    """`button` planned, then confirmed: what each printed."""
    plan = ok(world, repo, *button, "--plan", "--json").json()
    return ok(world, repo, *button, "--plan").out, ok(world, repo, *button, "--confirm", plan.get("project") or
                                                      plan["registry"], "--digest", plan["digest"]).out


def undeclared(world: World, repo: Path, button: tuple[str, ...], adr: str = DIRECTORY) -> None:
    """`adr`'s declaration removed from the tree: by the clear's first run, or its table alone."""
    if button == CLEAR:
        pressed(world, repo, CLEAR)
    else:
        edit(repo / CONFIGURATION, adr, "")


def raised(world: World, repo: Path) -> str:
    """The floor of DEC raised to 9 by the purge of another Registry, `old`; the commit that purge read."""
    git, read = Git(repo), world.git(repo, "rev-parse", "HEAD")
    built = ledger.build_floor(git, "DEC", 9, (("old", read, 9, read),), None)
    built.write(git)
    world.git(repo, "push", "-q", "origin", f"{built.commit}:{FLOOR}")
    return read


def freed(world: World) -> Path:
    """A clone where the horizon was moved past the purge that raised the floor of DEC to 9, and `adr` declared since:
    it numbers from 1 again."""
    repo = landed_repo(world, HEAD + JOBS, {"README.md": "# It\n"})
    read = raised(world, repo)
    ok(world, repo, "setup", "horizon", read)
    land(world, repo, "Move the horizon")
    ok(world, repo, "setup", "converge")
    edit(repo / CONFIGURATION, JOBS, DIRECTORY + JOBS)
    land(world, repo, "Declare adr")
    ok(world, repo, "setup", "converge")
    return repo


def deleted(world: World, button: tuple[str, ...], kind: str = STATED, *, rewound: bool = False, floor: str = "",
            landed: bool = True) -> Deleted:
    """This file's world. With `rewound`, the remote's Ledger was put back, before the plan, to its head at counter 2;
    with `floor`, the purge of another Registry had raised the floor of DEC to 9, which "holds", or which a horizon
    "freed" (`freed`); `landed` false leaves the revert to a line the command printed."""
    adr = BY_TEXT if kind == KEYED else DIRECTORY
    repo = freed(world) if floor == "freed" else landed_repo(
        world, HEAD + adr + JOBS, {"docs/adr.md": ROWS} if kind == KEYED else {"README.md": "# It\n"})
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
    undeclared(world, repo, button, adr)
    land(world, repo, "adr is no longer declared")
    colleague = world.clone(remote, "colleague")
    world.git(colleague, "revert", "--no-edit", "HEAD")
    if rewound:
        world.git(remote, "update-ref", ALLOC, earlier)
    if floor == "holds":
        raised(world, repo)
    head = world.remote_refs(remote)[ALLOC]
    assert world.ledger_file(remote, head, "counter") == ("2\n" if rewound else "3\n")
    plan, apply = pressed(world, repo, button)
    assert ALLOC not in world.remote_refs(remote), world.remote_refs(remote)
    if landed:
        world.git(colleague, "push", "-q", "origin", "main")
    return Deleted(repo, remote, colleague, head, plan, apply)


def reset_of(head: str, floor: int = 3) -> str:
    return f"tessr ledger reset adr --plan --include {head} --floor {floor}"


def way_back(button: tuple[str, ...], commands: str) -> str:
    """The line the command prints, which ends on `commands`."""
    return ("if main declares adr again: " if button == CLEAR else "if this purge was a mistake: declare adr again and "
            "land it; then, in a clone that holds this Ledger: ") + commands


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


# -- the line printed -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rewound", [False, True], ids=["a sound remote", "a rewound remote"])
@buttons
def test_the_plan_and_the_apply_print_the_way_back_with_the_recorded_counter(world, button, rewound):
    # refs: AC-draft-ec0212-1, AC-450, ADR-34.2.6
    fx = deleted(world, button, rewound=rewound)
    line = way_back(button, f"git pull origin main && {reset_of(fx.head)}")
    for printed in (fx.plan, fx.apply):
        assert line in printed.splitlines(), f"expected {line}\n{printed}"


@buttons
def test_in_local_mode_the_way_back_holds_no_pull(world, button):
    # refs: AC-draft-ec0212-1, AC-450, ADR-34.2.6
    repo = world.repo("local")
    world.write_config(repo, HEAD + DIRECTORY + JOBS, remote="")
    world.commit_all(repo, "Declare")
    ok(world, repo, "setup", "converge")
    ok(world, repo, "mint", "adr", "One")
    world.commit_all(repo, "One")
    undeclared(world, repo, button)
    world.commit_all(repo, "adr is no longer declared")
    line = way_back(button, reset_of(world.git(repo, "rev-parse", ALLOC), 1))
    for printed in pressed(world, repo, button):
        assert line in printed.splitlines(), f"expected {line}\n{printed}"
        assert "git pull" not in printed, printed


def test_the_way_back_holds_the_floor_that_another_purge_had_raised(world):
    # refs: AC-draft-ec0212-1, ADR-34.2.6
    fx = deleted(world, PURGE, floor="holds")
    purged = world.git(fx.remote, "show", f"{FLOOR}:purged").splitlines()
    assert [line.split("\t")[:3] for line in purged if line.startswith("adr\t")] == [["adr", fx.head, "3"]], purged
    line = way_back(PURGE, f"git pull origin main && {reset_of(fx.head, 9)}")
    for printed in (fx.plan, fx.apply):
        assert line in printed.splitlines(), f"expected {line}\n{printed}"


@buttons
def test_a_floor_that_a_horizon_freed_is_left_out_of_the_way_back(world, button):
    # refs: AC-draft-ec0212-1, ADR-34.2.6
    # With --floor 9, the plan would write an epoch, and release DEC-2, whose file states no number.
    fx = deleted(world, button, UNSTATED, floor="freed")
    line = way_back(button, f"git pull origin main && {reset_of(fx.head)}")
    for printed in (fx.plan, fx.apply):
        assert line in printed.splitlines(), f"expected {line}\n{printed}"
    plan = ran(world, fx.repo, f"git pull -q origin main && {reset_of(fx.head)}")
    assert "released 0" in plan.splitlines() and plan.splitlines()[-1].endswith(f"git push origin {fx.head}:{ALLOC}"), plan
    ran(world, fx.repo, f"git push origin {fx.head}:{ALLOC}")
    came_back(world, fx.repo)


# -- it runs as printed -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", [STATED, UNSTATED, KEYED])
@buttons
def test_where_no_ledger_stands_nothing_is_released_and_the_plan_ends_on_the_push(world, button, kind):
    # refs: AC-draft-ec0212-1, ADR-13.2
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
    # refs: AC-draft-ec0212-1, ADR-13.2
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
    # refs: AC-draft-ec0212-1, ADR-13.2
    fx = deleted(world, button, rewound=True)
    applied(world, fx.repo, fx.head, ran(world, fx.repo, f"git pull -q origin main && {reset_of(fx.head)}"))
    came_back(world, fx.repo)


def test_the_refusal_at_the_floor_names_the_same_reset(world):
    # refs: AC-draft-ec0212-1, AC-450, ADR-34.2.6
    fx = deleted(world, PURGE, rewound=True)
    world.git(fx.repo, "pull", "-q", "origin", "main")
    refused = world.tessr(fx.repo, "setup", "converge", "--json").error()
    refused = refused[0] if isinstance(refused, list) else refused
    assert refused["code"] == "E-ADOPT-FLOOR", refused
    assert refused["next"].startswith(
        f"if the purge of adr was a mistake, put its ledger back: {reset_of(fx.head)}; else "), refused


def test_a_clear_made_by_mistake_pushes_back_no_ledger_below_its_recorded_counter(world):
    # refs: AC-draft-ec0212-1, AC-450, ADR-34.2.6
    # A Ledger pushed back at counter 2 where DEC-3 was given would give it again.
    fx = deleted(world, CLEAR, rewound=True, landed=False)
    [line] = [line.split(": ", 1)[1] for line in fx.apply.splitlines() if line.startswith("if this clear was a mistake: ")]
    assert f":{ALLOC}" not in line and line.endswith(f" && {reset_of(fx.head)}"), line
    plan = ran(world, fx.repo, line)
    assert "[registries.adr]" in world.git(fx.remote, "show", f"main:{CONFIGURATION}")
    applied(world, fx.repo, fx.head, plan)
    came_back(world, fx.repo)


# -- with the terminal closed -----------------------------------------------------------------------------------------

def test_after_a_purge_the_remote_holds_the_old_head_and_the_counter(world):
    # refs: AC-draft-ec0212-1, ADR-13.2
    fx = deleted(world, PURGE, rewound=True)
    lines = ran(world, fx.colleague, f"git fetch -q origin {FLOOR} && git show FETCH_HEAD:purged FETCH_HEAD:counter"
                ).splitlines()
    assert lines[-2].split("\t")[:2] == ["adr", fx.head] and lines[-1] == "3", lines


def test_after_a_second_clear_the_remote_holds_the_last_head_and_the_counter(world):
    # refs: AC-draft-ec0212-1, ADR-13.2
    fx = deleted(world, CLEAR)
    world.git(fx.repo, "pull", "-q", "origin", "main")
    ok(world, fx.repo, "setup", "converge")
    assert ok(world, fx.repo, "mint", "adr", "Four", "--json").json()["id"] == "DEC-4"
    world.git(fx.repo, "clean", "-qfd", "docs")
    last = world.remote_refs(fx.remote)[ALLOC]
    pressed(world, fx.repo, CLEAR)
    land(world, fx.repo, "Clear Tessera again")
    pressed(world, fx.repo, CLEAR)
    shown = ran(world, fx.colleague, "git fetch -q origin refs/tessera/cleared && git show --format= FETCH_HEAD -- cleared")
    heads = [line[1:].split() for line in shown.splitlines() if line.startswith("+refs/")]
    assert [ALLOC, last] in heads and fx.head not in [head for _, head in heads], shown
    counters = ran(world, fx.colleague, "git show FETCH_HEAD:counters").splitlines()
    assert ["DEC", "4"] in [line.split("\t")[:2] for line in counters], counters
