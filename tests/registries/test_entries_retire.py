"""The retire guard (ADR-5.2, UG-9.3): AC-305. `tessr retire <id>` fetches the default branch with the ledgers first,
then refuses a bare retirement of an entry the default branch's commit binds, `E-RETIRE-BOUND`, unless given
`--force`; a supersession needs none, and no `next:` offers to retire an entry the default branch binds.

The fixture is the criterion's, its prefixes ones this repository does not declare, so no line here cites its own
registries: the directory registry `adr` (prefix `DEC`, the criterion's `ADR`), the File registry `tasks` (prefix
`CHORE`, the criterion's `TASK`) and the global registry `global` (prefix `GLOBAL`). Every remote is a local bare
repository."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.world import World, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "guard"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.tasks]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
""" + GLOBAL_REGISTRIES
SEED = {"docs/tasks.md": "# Chores\n", "docs/names.md": NAMES_HEADER}
LEDGERS = ("refs/tessera/alloc/adr", "refs/tessera/alloc/tasks", "refs/tessera/alloc/global")
REFUSAL = ("tessr: error[E-RETIRE-BOUND]: {id}: {ref} binds {id} at {at}, and a retirement ends it for every reader; expected "
           "a successor named with --by, or --force to withdraw it, found neither.")
NEXT = ("  next: if {id} is superseded: tessr retire {id} --by <its successor>{before}; if it is withdrawn for good: "
        "tessr retire {id}{after}")


def minted(world: World, repo: Path, *argv: str) -> str:
    result = world.tessr(repo, "mint", *argv, "--json")
    assert result.code == 0, f"mint {argv}: {result.out}{result.err}"
    return result.json()["id"]


def guard_fixture(world: World) -> tuple[Path, Path, Path]:
    """The criterion's fixture: the bare `remote`, whose main binds DEC-1 to DEC-5 and DEC-7 at `docs/adr/DEC-<n>.md`,
    CHORE-1 to CHORE-4 and the global entry GLOBAL-1 ("Ledger"), and holds DEC-6 unbound (its file deleted); `clone`,
    on main at origin/main, DEC-8 minted on the branch `dropped` and DEC-9 on the branch `unlanded`, neither merged; and
    `behind`, a second clone one commit behind origin/main, the commit it lacks adding `docs/adr/DEC-3.md`."""
    remote = world.seeded_remote(REGISTRIES, SEED)
    clone = world.clone(remote, "clone")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    ids = [minted(world, clone, "adr", f"Number {number}") for number in range(1, 8)]
    assert ids == [f"DEC-{number}" for number in range(1, 8)], ids
    assert [minted(world, clone, "tasks", f"Chore {number}") for number in range(1, 5)] == [
        f"CHORE-{number}" for number in range(1, 5)]
    assert minted(world, clone, "global", "Ledger") == "GLOBAL-1"
    world.git(clone, "add", "-A")
    world.git(clone, "reset", "-q", "docs/adr/DEC-3.md")
    world.git(clone, "commit", "-q", "-m", "every entry but DEC-3")
    world.git(clone, "rm", "-q", "docs/adr/DEC-6.md")
    world.git(clone, "commit", "-q", "-m", "DEC-6 deleted")
    world.git(clone, "push", "-q", "origin", "main")
    behind = world.clone(remote, "behind")
    world.git(clone, "add", "docs/adr/DEC-3.md")
    world.git(clone, "commit", "-q", "-m", "DEC-3")
    world.git(clone, "push", "-q", "origin", "main")
    for branch, title in (("dropped", "Dropped"), ("unlanded", "Not landed")):
        world.git(clone, "checkout", "-q", "-b", branch)
        minted(world, clone, "adr", title)
        world.commit_all(clone, title)
        world.git(clone, "checkout", "-q", "main")
    assert world.git(behind, "rev-list", "--count", "HEAD..origin/main") == "0"
    assert world.git(remote, "rev-list", "--count", f"{world.git(behind, 'rev-parse', 'HEAD')}..main") == "1"
    return remote, clone, behind


def ledgers(world: World, remote: Path) -> dict[str, str]:
    return world.remote_refs(remote, "refs/tessera/alloc/")


def ledger_commits(world: World, remote: Path, ref: str) -> int:
    return int(world.git(remote, "rev-list", "--count", ref))


def refusal(entry_id: str, at: str, ref: str = "origin/main", options: str = "", plan: bool = False,
            now: bool = False) -> str:
    """The criterion's `E-RETIRE-BOUND`, two lines, its `next:` each command as given with `--by <its successor>` or
    `--force` added in the order `--by`, `--reason`, `--release`, `--force`, `--now`, `--plan`."""
    tail = " --plan" if plan else " --now" if now else ""
    return (REFUSAL.format(id=entry_id, ref=ref, at=at) + "\n"
            + NEXT.format(id=entry_id, before=options + tail, after=options + " --force" + tail))


def test_ac305_a_bare_retire_of_a_bound_entry_is_refused_and_writes_nothing(world):
    remote, clone, _ = guard_fixture(world)
    held = ledgers(world, remote)
    for plan in (False, True):
        argv = ("retire", "DEC-3") + (("--plan",) if plan else ())
        refused = world.tessr(clone, *argv)
        assert refused.code == 1, f"{argv}: exit {refused.code}\n{refused.out}{refused.err}"
        assert refused.err.rstrip("\n") == refusal("DEC-3", "docs/adr/DEC-3.md", plan=plan), refused.err
        assert refused.out == "", refused.out
        assert ledgers(world, remote) == held, f"{argv} wrote a ledger"


@pytest.mark.parametrize("force", [(), ("--force",)], ids=["bare", "force"])
def test_ac305_a_supersession_needs_no_force_and_force_beside_by_changes_nothing(world, force):
    remote, clone, _ = guard_fixture(world)
    before = ledger_commits(world, remote, LEDGERS[0])
    result = world.tessr(clone, "retire", "--now", "DEC-3", "--by", "DEC-7", *force)
    assert (result.code, result.out) == (0, "DEC-3\tretired\t(superseded by DEC-7)\n"), \
        f"{force}: exit {result.code}\n{result.out}{result.err}"
    assert ledger_commits(world, remote, LEDGERS[0]) == before + 1, force
    assert world.ledger_file(remote, LEDGERS[0], "op") == "retire 3\nsupersede 3 DEC-7\n", force


def test_ac305_force_withdraws_a_bound_entry_in_one_ledger_commit(world):
    remote, clone, _ = guard_fixture(world)
    before = ledger_commits(world, remote, LEDGERS[0])
    result = world.tessr(clone, "retire", "--now", "DEC-3", "--force")
    assert (result.code, result.out) == (0, "DEC-3\tretired\n"), f"exit {result.code}\n{result.out}{result.err}"
    assert ledger_commits(world, remote, LEDGERS[0]) == before + 1
    assert world.ledger_file(remote, LEDGERS[0], "op") == "retire 3\n"


def test_ac305_a_successor_not_landed_is_refused_with_or_without_force(world):
    remote, clone, _ = guard_fixture(world)
    held = ledgers(world, remote)
    for force in ((), ("--force",)):
        result = world.tessr(clone, "retire", "--now", "DEC-3", "--by", "DEC-9", *force, "--json")
        assert (result.code, result.error()["code"]) == (1, "E-RETIRE-BY"), f"{force}: {result.out}{result.err}"
        assert ledgers(world, remote) == held, f"{force}: a refused successor wrote a ledger"


def test_ac305_the_clone_behind_fetches_main_before_it_judges(world):
    remote, _, behind = guard_fixture(world)
    held = ledgers(world, remote)
    tip = world.git(remote, "rev-parse", "main")
    refused = world.tessr(behind, "retire", "--now", "DEC-3", "--reason", "obsolete")
    assert refused.code == 1, f"exit {refused.code}\n{refused.out}{refused.err}"
    assert refused.err.rstrip("\n") == refusal("DEC-3", "docs/adr/DEC-3.md", options=" --reason obsolete", now=True), \
        refused.err
    assert world.git(behind, "rev-parse", "origin/main") == tip, "retire judged without fetching main"
    assert ledgers(world, remote) == held


@pytest.mark.parametrize("force", [(), ("--force",)], ids=["bare", "force"])
def test_ac305_a_pending_or_unbound_entry_is_retired_bare_and_force_changes_nothing(world, force):
    remote, clone, _ = guard_fixture(world)
    for entry_id in ("DEC-8", "DEC-6"):
        before = ledger_commits(world, remote, LEDGERS[0])
        result = world.tessr(clone, "retire", "--now", entry_id, *force)
        assert (result.code, result.out) == (0, f"{entry_id}\tretired\n"), \
            f"{entry_id} {force}: exit {result.code}\n{result.out}{result.err}"
        assert ledger_commits(world, remote, LEDGERS[0]) == before + 1, (entry_id, force)


def test_ac305_force_beside_name_is_a_usage_error(world):
    _, clone, _ = guard_fixture(world)
    refused = world.tessr(clone, "retire", "--now", "--name", "Ledger", "--force", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-CLI-USAGE"), f"{refused.out}{refused.err}"


def test_ac305_the_last_names_refusal_retires_its_entry_with_force_only_where_the_default_branch_binds_it(world):
    """E-RETIRE-NAME's `next:` never leads into E-RETIRE-BOUND: `--force` for GLOBAL-1, which main declares; bare for
    GLOBAL-2, minted on a branch that has not landed."""
    remote, clone, _ = guard_fixture(world)
    world.git(clone, "checkout", "-q", "-b", "ephemeral")
    assert minted(world, clone, "global", "Ephemeral") == "GLOBAL-2"
    world.commit_all(clone, "GLOBAL-2")
    world.git(clone, "checkout", "-q", "main")
    held = ledgers(world, remote)
    for name, entry_id, force in (("Ledger", "GLOBAL-1", " --force"), ("Ephemeral", "GLOBAL-2", "")):
        refused = world.tessr(clone, "retire", "--now", "--name", name, "--json")
        assert (refused.code, refused.error()["code"]) == (1, "E-RETIRE-NAME"), f"{name}: {refused.out}{refused.err}"
        assert refused.error()["next"] == (f"to keep {entry_id}, retire the name --by the name that replaces it; to "
                                           f"retire the entry with its names: tessr retire {entry_id}{force}"), \
            f"{name}: {refused.out}"
        followed = world.tessr(clone, "retire", entry_id, *force.split(), "--plan", "--json")
        assert followed.code == 0, f"{name}: the next: led to {followed.out}{followed.err}"
    assert ledgers(world, remote) == held


def test_ac305_a_file_registrys_row_reads_its_key_and_local_mode_names_main(world):
    remote, clone, _ = guard_fixture(world)
    refused = world.tessr(clone, "retire", "--now", "CHORE-4")
    assert (refused.code, refused.err.rstrip("\n")) == (1, refusal("CHORE-4", "docs/tasks.md#CHORE-4", now=True)), refused.err
    local = world.repo("local")
    world.write_config(local, REGISTRIES, remote="")
    for rel, text in SEED.items():
        (local / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(local / rel, text)
    world.commit_all(local, "configuration")
    assert world.tessr(local, "setup", "converge", "--json").code == 0
    assert minted(world, local, "adr", "Local") == "DEC-1"
    assert minted(world, local, "tasks", "Local chore") == "CHORE-1"
    world.commit_all(local, "DEC-1 and CHORE-1")
    for entry_id, at in (("DEC-1", "docs/adr/DEC-1.md"), ("CHORE-1", "docs/tasks.md#CHORE-1")):
        refused = world.tessr(local, "retire", "--now", entry_id)
        assert (refused.code, refused.err.rstrip("\n")) == (1, refusal(entry_id, at, ref="main", now=True)), refused.err


def unbound_next(result) -> list[tuple[str, str, str]]:
    return [(item["code"], item["location"], item["next"]) for item in result.json()["errors"]
            if item["code"] == "E-ENTRY-UNBOUND"]


BARE_RETIRE = re.compile(r"tessr retire (DEC-3|GLOBAL-1)(?! --)")
"""A bare retirement of an Entry the default branch binds, which `E-RETIRE-BOUND` refuses: no `next:` offers it, while
one with `--by` or `--force`, drafted for review (ADR-34.2.9), is the deleted document's ending."""


def test_ac305_no_next_offers_a_bare_retire_of_an_entry_the_default_branch_binds(world):
    _, clone, behind = guard_fixture(world)
    world.git(clone, "checkout", "-q", "-b", "deletes")
    world.git(clone, "rm", "-q", "docs/adr/DEC-3.md")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert unbound_next(staged) == [
        ("E-ENTRY-UNBOUND", "docs/adr/DEC-3.md", "origin/main binds DEC-3 at docs/adr/DEC-3.md: git checkout origin/main "
         "-- docs/adr/DEC-3.md; to bind it to another file: tessr relink DEC-3 <its file>; to end it, drafted, if it "
         "is superseded: tessr retire DEC-3 --by <its successor>; if it is withdrawn for good: tessr retire DEC-3 "
         "--force"),
        ("E-ENTRY-UNBOUND", "docs/adr/DEC-6.md", "to restore it: put docs/adr/DEC-6.md back; to bind it to another "
         "file: tessr relink DEC-6 <its file>; to end it, drafted, if it is superseded: tessr retire DEC-6 --by <its "
         "successor>; if it is withdrawn for good: tessr retire DEC-6 --force")], f"DEC-6, which main holds unbound, keeps its retirement\n{staged.out}"
    world.git(clone, "reset", "-q", "--hard", "main")
    write_lf(clone / "docs/names.md", NAMES_HEADER)
    world.git(clone, "add", "docs/names.md")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert [(code, nxt) for code, location, nxt in unbound_next(staged) if location == "docs/names.md"] == [
        ("E-ENTRY-UNBOUND", "restore its row in a declaring file")], staged.out
    world.git(clone, "reset", "-q", "--hard", "main")
    for repo in (clone, behind):
        world.git(repo, "checkout", "-q", "-B", "deletes")
        if (repo / "docs/adr/DEC-3.md").exists():
            world.git(repo, "rm", "-q", "docs/adr/DEC-3.md")
        write_lf(repo / "docs/names.md", NAMES_HEADER)
        world.git(repo, "add", "docs/names.md")
        for argv in (("check", "--tree", "staged"), ("check",), ("resolve", "DEC-3"), ("resolve", "GLOBAL-1"),
                     ("brief", "DEC-3"), ("brief", "GLOBAL-1")):
            answer = world.tessr(repo, *argv)
            said = answer.out + answer.err
            assert BARE_RETIRE.search(said) is None, f"{repo.name} {argv}: {said}"
