"""AC-456: a drafted act the shared Ledger contradicts is a finding at its line in the drafter's tree (ADR-34.2.9,
UG-3.1); its first clause, a drafted name, is tests/registries/test_drafted_all.py's.

Every clause runs the CLI on AC-453's repository (`support.drafted.drafted_fixture`): clone A drafts on a branch, and
clone B writes the shared Ledger with `--now`, which A then fetches; but the retirement of an Entry its Temporary
registry removes, which runs on a repository of its own (`removed_and_retired`). A finding is read from `tessr check
--json`, at the line of `.tessera/moves` it names."""

from __future__ import annotations

from support.drafted import drafted_fixture, findings, moves_lines, second
from support.view import ok
from support.world import write_lf


def drafting(world, a, *argv: str) -> None:
    """`argv` drafted on the branch `draft`, made again from `main`, its working tree drafting nothing else."""
    (a / ".tessera/moves").unlink(missing_ok=True)
    world.git(a, "checkout", "-q", "-B", "draft", "main")
    ok(world.tessr(a, *argv), " ".join(argv))


def fetched(world, a) -> None:
    """The shared Ledger as B wrote it, fetched into A."""
    ok(world.tessr(a, "system", "fetch"), "fetch in A")


def test_ac456_a_retirement_another_clone_made_otherwise_is_a_conflict_and_the_same_one_is_none(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-4", "--by", "DEC-5")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-4", "--by", "DEC-1", "--now"), "retire DEC-4 by DEC-1 in B")
    fetched(world, a)
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")]
    c = second(world, remote, "c")
    drafting(world, c, "retire", "DEC-3", "--force")
    ok(world.tessr(b, "retire", "DEC-3", "--force", "--now"), "retire DEC-3 in B")
    ok(world.tessr(c, "system", "fetch"), "fetch in C")
    assert findings(world, c) == [], "the same act is inert"


def test_ac456_a_line_below_the_ledger_stating_another_act_is_a_conflict_and_a_kept_retirement_is_inert(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "ledger", "restore", "DEC-2")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-2", "--by", "DEC-1", "--now"), "correct DEC-2's successor in B")
    fetched(world, a)
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")], "a correction recorded at generation 1"
    drafting(world, a, "retire", "DEC-3", "--force")
    ok(world.tessr(b, "retire", "DEC-3", "--force", "--now"), "retire DEC-3 in B")
    plan = ok(world.tessr(b, "ledger", "restore", "DEC-3", "--plan", "--json"), "plan in B").json()
    ok(world.tessr(b, "ledger", "restore", "DEC-3", "--now", "--confirm", "decisions", "--digest", plan["digest"]),
       "restore DEC-3 in B")
    fetched(world, a)
    assert findings(world, a) == [], "retired by it, then restored: inert, and it retires nothing"
    assert ok(world.tessr(a, "resolve", "DEC-3", "--json"), "resolve").json()["state"] == "bound"


def test_ac456_a_line_whose_successor_another_clone_retired_is_a_conflict(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-4", "--by", "DEC-5")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-5", "--force", "--now"), "retire DEC-5 in B")
    fetched(world, a)
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")]


def test_ac456_two_merged_lines_with_two_successors_are_each_a_moves_conflict_and_neither_is_read(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-4", "--by", "DEC-5")
    write_lf(a / ".tessera/moves", "retire\tDEC-4\t0\tDEC-5\nretire\tDEC-4\t0\tDEC-1\n")
    assert findings(world, a) == [("E-MOVES-CONFLICT", ".tessera/moves:1:1"),
                                  ("E-MOVES-CONFLICT", ".tessera/moves:2:1")]
    assert ok(world.tessr(a, "resolve", "DEC-4", "--json"), "resolve").json()["state"] == "bound"


def test_ac456_sync_records_nothing_in_a_registry_while_a_finding_of_its_lines_stands(world):
    remote, a = drafted_fixture(world)
    (a / ".tessera").mkdir(exist_ok=True)
    write_lf(a / ".tessera/moves", "retire\tDEC-3\t0\nretire\tDEC-4\t0\tDEC-5\nretire\tDEC-4\t0\tDEC-1\n")
    world.commit_all(a, "two successors")
    world.git(a, "push", "-q", "origin", "main")
    plan = ok(world.tessr(a, "sync", "--plan", "--json"), "plan").json()
    assert plan["acts"] == [] and {item["code"] for item in plan["refused"]} == {"E-MOVES-CONFLICT"}, plan
    named = [line for line in ok(world.tessr(a, "sync", "--plan"), "plan").out.splitlines()
             if line.startswith("would record nothing in its registry: ")]
    assert len(named) == len(plan["refused"]), named
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/decisions")
    synced = ok(world.tessr(a, "sync"), "sync")
    said = [line for line in synced.out.splitlines() if line.startswith("recorded nothing in its registry: ")]
    assert said == [line.replace("would record nothing", "recorded nothing", 1) for line in named], \
        f"the apply names each finding --plan names, in its tense:\n{synced.out}"
    assert "nothing to sync" not in synced.out.splitlines(), synced.out
    answer = ok(world.tessr(a, "sync", "--json"), "sync --json").json()
    assert answer["acts"] == [] and answer["refused"] == plan["refused"], answer
    assert world.git(remote, "rev-parse", "refs/tessera/alloc/decisions") == head
    assert len(moves_lines(a)) == 3


def test_ac456_a_tree_without_the_line_and_two_clones_of_one_tree_give_the_same_findings(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-4", "--by", "DEC-5")
    world.commit_all(a, "drafted")
    world.git(a, "push", "-q", "origin", "draft")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-4", "--by", "DEC-1", "--now"), "retire in B")
    fetched(world, a)
    world.git(b, "checkout", "-q", "draft")
    assert findings(world, a) == findings(world, b) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")]
    assert findings(world, a, "--tree", "default") == []


def test_ac456_the_ledger_settles_two_lines_of_one_generation_one_inert_the_other_contradicted(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-4", "--by", "DEC-5")
    write_lf(a / ".tessera/moves", "retire\tDEC-4\t0\tDEC-5\nretire\tDEC-4\t0\tDEC-1\n")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-4", "--by", "DEC-1", "--now"), "retire DEC-4 by DEC-1 in B")
    fetched(world, a)
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")], "line 2 is inert, line 1 contradicted"


def test_ac456_one_act_drafted_by_two_merged_branches_is_one_line_read_once(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-3", "--force")
    write_lf(a / ".tessera/moves", "retire\tDEC-3\t0\nretire\tDEC-3\t0\n")
    assert findings(world, a) == []
    assert ok(world.tessr(a, "resolve", "DEC-3", "--json"), "resolve").json()["state"] == "retired"


def test_ac456_a_release_of_an_active_name_is_contradicted(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-3", "--force")
    write_lf(a / ".tessera/moves", "release-name\tDoor\t0\n")
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1")], "only a retired name is released"


def test_ac456_a_restore_of_an_active_entry_and_the_retirement_of_a_last_name_are_contradicted(world):
    remote, a = drafted_fixture(world)
    drafting(world, a, "retire", "DEC-3", "--force")
    write_lf(a / ".tessera/moves", "restore\tDEC-3\t0\nretire-name\tDoor\t0\nretire-name\tGate\t0\n")
    assert findings(world, a) == [("E-DRAFT-CONFLICT", ".tessera/moves:1:1"),
                                  ("E-DRAFT-CONFLICT", ".tessera/moves:3:1")], "nothing to restore; Gate is the last name"


TASKS_REGISTRY = """\
schema = 14

[project]
name = "tasks"

[registries.tasks]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
TASK_1 = "# Tasks\n\n## ITEM-1 — First\n\nDo it.\n"
TASKS = TASK_1 + "\n## ITEM-2 — Second\n\nDo it.\n"
REMOVED_RETIRE = ("E-DRAFT-CONFLICT", ".tessera/moves:1:1")
REMOVED_NEXT = ("next: delete the line in .tessera/moves: deleting its row or file ends an Entry of a temporary "
                "registry, and a removed Entry needs no retire")


def removed_and_retired(world):
    """A remote whose `main` declares the temporary File registry `tasks` holding ITEM-1 and ITEM-2, and clone A of
    it, on the branch `close`: ITEM-2's row deleted from `docs/tasks.md` and the line `retire ITEM-2 0` in its Moves
    file, both staged, as one commit lands them."""
    remote = world.seeded_remote(TASKS_REGISTRY, {"docs/tasks.md": TASKS})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    world.git(a, "checkout", "-q", "-b", "close")
    (a / ".tessera").mkdir(exist_ok=True)
    write_lf(a / ".tessera/moves", "retire\tITEM-2\t0\n")
    write_lf(a / "docs/tasks.md", TASK_1)
    world.git(a, "add", "-A")
    return remote, a


def test_ac456_a_retire_line_of_an_entry_its_temporary_registry_removes_is_one_conflict_staged_and_landed(world):
    remote, a = removed_and_retired(world)
    staged = world.tessr(a, "check", "--tree", "staged")
    said = staged.out + staged.err
    assert staged.code == 1 and "ITEM-2 is removed" in said and REMOVED_NEXT in said, (
        f"the staged tree that deletes ITEM-2's row reads its retire line as the landed tree will:\n{said}")
    assert findings(world, a, "--tree", "staged") == [REMOVED_RETIRE]
    world.git(a, "commit", "-q", "-m", "close ITEM-2")
    world.git(a, "push", "-q", "origin", "close:main")
    ok(world.tessr(a, "system", "fetch"), "fetch the landing")
    landed = world.tessr(a, "check", "--tree", "default")
    assert landed.code == 1, f"the landed tree is red, as its staged tree was:\n{landed.out}{landed.err}"
    assert findings(world, a, "--tree", "default") == findings(world, a, "--tree", "HEAD") == [REMOVED_RETIRE]
    assert (landed.out.split("stamp:")[0], landed.err) == (staged.out.split("stamp:")[0], staged.err), (
        f"one tree, one verdict:\nstaged:\n{said}\nlanded:\n{landed.out}{landed.err}")
    plan = ok(world.tessr(a, "sync", "--plan", "--json"), "plan").json()
    assert plan["acts"] == [] and [item["code"] for item in plan["refused"]] == ["E-DRAFT-CONFLICT"], plan
    (a / ".tessera/moves").unlink()
    ok(world.tessr(a, "check"), "the next: as printed, the line deleted")
    world.git(a, "checkout", "-q", "-b", "behind", "close~1")
    behind = world.tessr(a, "retire", "ITEM-2", "--force")
    assert behind.code == 1 and "error[E-RETIRE-STATE]: ITEM-2" in behind.out + behind.err, (
        f"a branch that holds the row, behind its landed removal, retires nothing:\n{behind.out}{behind.err}")
    world.git(a, "checkout", "-q", "close")
    ok(world.tessr(a, "sync"), "sync records the removal")
    recorded = world.tessr(a, "retire", "ITEM-2", "--force")
    assert recorded.code == 1 and "next: nothing to retire" in recorded.out + recorded.err, (
        f"an Entry the Ledger records removed:\n{recorded.out}{recorded.err}")


def test_ac456_a_retire_line_whose_successor_the_tree_removes_from_its_temporary_registry_is_a_conflict(world):
    remote = world.seeded_remote(TASKS_REGISTRY, {"docs/tasks.md": TASKS})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "retire", "ITEM-1", "--by", "ITEM-2"), "retire ITEM-1 by ITEM-2, drafted")
    write_lf(a / "docs/tasks.md", TASK_1)
    world.git(a, "add", "-A")
    answer = world.tessr(a, "check", "--tree", "staged", "--json").json()
    assert [(error["code"], error["location"], error["message"]) for error in answer["errors"]] == [
        ("E-DRAFT-CONFLICT", ".tessera/moves:1:1", "the Ledger contradicts this drafted act of ITEM-1, so it is not "
         "read: its successor ITEM-2 is removed")], answer["errors"]


def test_ac456_retire_refuses_an_entry_of_a_temporary_registry_the_working_tree_removes_drafted_or_now(world):
    remote = world.seeded_remote(TASKS_REGISTRY, {"docs/tasks.md": TASKS})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    write_lf(a / "docs/tasks.md", TASK_1)
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/tasks")
    for now in ((), ("--now",)):
        refused = world.tessr(a, "retire", "ITEM-2", "--force", *now)
        said = refused.out + refused.err
        assert refused.code == 1 and "error[E-RETIRE-STATE]: ITEM-2" in said, f"exit {refused.code}:\n{said}"
        assert "next: nothing to retire" in said and "tessr brief ITEM-2" in said, said
        assert moves_lines(a) == [], f"retire {' '.join(now)} wrote a line"
        assert world.git(remote, "rev-parse", "refs/tessera/alloc/tasks") == head, f"retire {' '.join(now)} wrote"
    ok(world.tessr(a, "brief", "ITEM-2"), "the next: as printed")
    write_lf(a / "docs/tasks.md", TASKS)
    ok(world.tessr(a, "retire", "ITEM-2", "--force"), "an Entry its tree holds is retired as built")
    assert moves_lines(a) == ["retire\tITEM-2\t0"]
