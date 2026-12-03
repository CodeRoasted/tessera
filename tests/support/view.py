"""The fixture of a clone whose ledger view stands behind the default branch (AC-216, AC-219): a bare remote whose
default branch declares a file registry `chores` (`docs/chores.md`) and a directory registry `notes` (`docs/notes`),
each holding one granted, landed number, and the clones that read it through the CLI."""

from __future__ import annotations

import subprocess

from support.routes import run_route
from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "viewed"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\n{result.out}{result.err}"
    return result


def grant(world, clone, registry: str, title: str, *, land: bool = True) -> None:
    """Mint in `clone`; `land` commits the entry and pushes it to the default branch."""
    ok(world.tessr(clone, "mint", registry, title), f"mint {registry} {title!r}")
    if land:
        world.commit_all(clone, f"{registry}: {title}")
        world.git(clone, "push", "-q", "origin", "main")


def seeded(world, registries: str = REGISTRIES):
    """A remote whose `chores` and `notes` each granted number 1, landed, and the clone that granted them."""
    remote = world.seeded_remote(registries, {"docs/chores.md": "# Chores\n\n"})
    minter = world.clone(remote, "minter")
    grant(world, minter, "chores", "First")
    grant(world, minter, "notes", "First")
    return remote, minter


def refreshed_clone(world, remote, name: str):
    """A clone whose ledger view a tessr verb brought to the remote's current heads."""
    clone = world.clone(remote, name)
    ok(world.tessr(clone, "setup", "converge"), f"converge in {name}")
    return clone


def view(world, clone) -> str:
    return world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/fetched/origin/")


def every_ref(world, clone) -> str:
    return world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)")


def land_by_hand(world, clone, files: dict[str, str]) -> None:
    """Commit `files` in `clone` and push them to the default branch: no mint, so no ledger moves."""
    for path, text in files.items():
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / path, text)
    world.commit_all(clone, "written by hand")
    world.git(clone, "push", "-q", "origin", "main")


def chores_file(world, clone) -> str:
    world.git(clone, "pull", "-q", "origin", "main")
    return (clone / "docs/chores.md").read_text("utf-8")


BEHIND = "git merge --ff-only origin/main && "
"""What `<claim>` puts before `tessr adopt` with the default branch checked out behind the fetched C (ADR-26.2.21):
the fast-forward that makes the file present first. AC-216's B, which a plain `git fetch` left behind C, reads it."""
AT_C = ""
"""What `<claim>` puts before `tessr adopt` when `HEAD` already holds every file or row stating the numbers: nothing."""
ELSEWHERE = "git switch main && " + BEHIND
"""What `<claim>` puts before `tessr adopt` on a branch other than the default: the switch, then the fast-forward."""


def claim_next(path: str, before: str = BEHIND) -> str:
    """The `next` of a view notice (AC-216, ADR-26.2.21): the fetch, then the claim of a number the fetch leaves above,
    `before` (`BEHIND`, `AT_C` or `ELSEWHERE`, by where the checkout stands) then the plan of the adoption of `path`,
    the Registry's storage (ADR-26.2.24.7)."""
    return (f"fetch the ledgers: tessr system fetch; if this notice stays, claim the number: {before}tessr adopt {path} "
            "--plan")


def fetch_of(line: str) -> str:
    """The command a view notice's `next` names first, the fetch, as printed."""
    head, _, rest = line.partition("fetch the ledgers: ")
    assert head == "" and "; " in rest, f"not a view notice's next: {line!r}"
    return rest.split("; ", 1)[0]


def claim_of(line: str) -> str:
    """The command a view notice's `next` names last, the adoption that claims the number, as printed."""
    head, found, command = line.rpartition("claim the number: ")
    assert found, f"not a view notice's next: {line!r}"
    return command


def _pasted(world, clone, line: str) -> subprocess.CompletedProcess:
    """`line` run through a POSIX shell, its quotes and all, `tessr` on its PATH as the source tree's build."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    return run_bounded([git_shell("sh"), "-c", line], cwd=clone, env=env, capture_output=True, encoding="utf-8")


def run_printed(world, clone, line: str) -> str:
    """Run a printed command as a reader pastes it: through a POSIX shell, its quotes and all, `tessr` on its PATH as
    the source tree's build; its standard output."""
    proc = _pasted(world, clone, line)
    assert proc.returncode == 0, f"{line}: exit {proc.returncode}\n{proc.stderr}"
    return proc.stdout


def run_claimed(world, clone, line: str) -> str:
    """Run a claim as its reader runs it (`run_route`): its command line pasted whole, then, as it ends on an
    adoption's plan, the apply that plan prints; their standard output."""
    proc = run_route(line, lambda command: _pasted(world, clone, command))
    assert proc.returncode == 0, f"{line}: exit {proc.returncode}\n{proc.stdout}{proc.stderr}"
    return proc.stdout


def default_branch(world, clone) -> str:
    return world.git(clone, "rev-parse", "refs/remotes/origin/main")


def status(world, clone) -> dict:
    return ok(world.tessr(clone, "status", "--json"), "status --json").json()


def placed(world, clone, position: str) -> str:
    """Bring the default branch's commit C to `clone`, standing where `position` says (ADR-26.2.21's three forms of
    `<claim>`): `behind`, a plain fetch leaving `main` behind C; `at-c`, a pull bringing `main` to C; `elsewhere`, the
    fetch, then a branch `topic` checked out. Returns what `<claim>` puts before `tessr adopt` there."""
    if position == "at-c":
        world.git(clone, "pull", "-q", "origin", "main")
        return AT_C
    world.git(clone, "fetch", "-q", "origin")
    if position == "elsewhere":
        world.git(clone, "checkout", "-q", "-b", "topic")
        return ELSEWHERE
    assert position == "behind", position
    return BEHIND


POSITIONS = ("behind", "at-c", "elsewhere")
"""Where a checkout stands against the fetched C, each giving one form of `<claim>` (ADR-26.2.21)."""
