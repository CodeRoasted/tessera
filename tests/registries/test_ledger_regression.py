"""AC-273: a Ledger that moved backwards stops every side effect of a clone that saw it, and a reset still runs
(ADR-2.2).

The clone C of every case has minted once in `adr` and once in `tasks`, so its high-water mark holds both heads; then
the remote's `tasks` Ledger moves backwards, deleted or force-pushed to the parent of the head C saw. Every remote is
a local bare repository. The fixture's prefixes, `DEC` and `TSK`, are ones this repository does not declare."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.question import at_a_console
from support.recovery import git_state
from support.regressed import rejoined, restored
from support.world import write_lf

ADR = "refs/tessera/alloc/adr"
TASKS = "refs/tessera/alloc/tasks"
RESTORE = re.compile(r"\bgit push origin (?P<head>[0-9a-f]{40}):(?P<ref>[^\s;]+);")
"""The push a regression's `next` names as the first of its two routes (AC-11): the head C saw, back onto its ref,
without `--force`."""
BY_A_WORD = ("if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was deleted, the owner of these "
             "numbers puts it back at a terminal: tessr setup converge")
"""The `next:` where the remote holds no Ledger (AC-628): no line pushes a deleted one."""
AFAR = "while converging registry tasks (not among your arguments): "

REGISTRIES = """\
schema = 15

[project]
name = "regression"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.tasks]
prefix = "TSK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "directory"
path = "docs/tasks"
"""

WIP = "refs/tessera/alloc/wip"
WITH_WIP = REGISTRIES + """
[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "directory"
path = "docs/wip"
"""


def minted(world, clone: Path, registry: str, title: str) -> dict:
    result = world.tessr(clone, "mint", registry, title, "--json")
    assert result.code == 0, f"mint {registry}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return result.json()


def saw_both(world, registries: str = REGISTRIES, stray: str | None = None) -> tuple[Path, Path, dict[str, str]]:
    """The remote, C, and the two heads C saw: C minted DEC-1 in `adr` and TSK-1 in `tasks`, after `stray`, when
    given, was planted on the remote."""
    remote = world.seeded_remote(registries)
    if stray is not None:  # every Ledger is started first: a convergence refuses beside a stray ref, whatever the word
        started = world.tessr(world.clone(remote, "starter"), "setup", "converge")
        assert started.code == 0, started.out + started.err
        world.git(remote, "update-ref", "-d", stray)
        plant_stray(world, remote, stray)
    clone = world.clone(remote, "c")
    assert minted(world, clone, "adr", "First decision")["id"] == "DEC-1"
    assert minted(world, clone, "tasks", "First task")["id"] == "TSK-1"
    seen = {ref: world.remote_refs(remote)[ref] for ref in (ADR, TASKS)}
    marks = high_water(clone)
    assert {key: marks[key]["ledger"] for key in ("adr", "tasks")} == {"adr": seen[ADR], "tasks": seen[TASKS]}, marks
    return remote, clone, seen


def high_water(clone: Path) -> dict:
    return json.loads((clone / ".git/tessera/high-water.json").read_text("utf-8"))


def plant_stray(world, remote: Path, ref: str) -> str:
    """Point `ref` on the remote at a commit that is not a Ledger commit."""
    scratch = world.repo("scratch")
    write_lf(scratch / "README.md", "an unrelated commit\n")
    world.commit_all(scratch, "unrelated")
    world.git(scratch, "push", "-q", str(remote), f"HEAD:{ref}")
    return world.git(scratch, "rev-parse", "HEAD")


def deleted(world, remote: Path, seen: str) -> None:
    world.git(remote, "update-ref", "-d", TASKS)


def rewound(world, remote: Path, seen: str) -> None:
    """The remote as an earlier copy of it holds it: TSK-1 is not given, so no ref of its prefix stands (AC-132)."""
    world.git(remote, "update-ref", "-d", "refs/tessera/prefix/TSK")
    world.git(remote, "update-ref", TASKS, world.git(remote, "rev-parse", f"{seen}^"))


REGRESSIONS = [pytest.param(deleted, id="deleted"), pytest.param(rewound, id="force-pushed-to-parent")]


def regressed(result, message_prefix: str) -> dict:
    """The refusal AC-273 names: exit 1, E-ALLOC-REGRESSION, located at the `tasks` ref, the message starting with
    `message_prefix` and, past it, not with another prefix."""
    assert result.code == 1, f"expected exit 1, found {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    error = result.error()
    assert (error["code"], error["location"]) == ("E-ALLOC-REGRESSION", TASKS), error
    assert error["message"].startswith(message_prefix), error["message"]
    assert not error["message"].removeprefix(message_prefix).startswith("while converging"), error["message"]
    return error


@pytest.mark.parametrize("regress", REGRESSIONS)
def test_a_regressed_ledger_refuses_a_mint_in_another_registry(world, regress):
    # refs: AC-273, AC-11
    remote, clone, seen = saw_both(world)
    regress(world, remote, seen[TASKS])
    before = git_state(world, clone, None)
    refused = world.tessr(clone, "mint", "adr", "Second decision", "--json")
    error = regressed(refused, AFAR)
    human = world.tessr(clone, "mint", "adr", "Second decision")
    assert f"tessr: error[E-ALLOC-REGRESSION]: {TASKS}: {AFAR}" in human.err, human.err
    after = git_state(world, clone, None)
    assert world.remote_refs(remote)[ADR] == seen[ADR], "a refused mint must not move the adr Ledger"
    assert (after["files"], after["index"]) == (before["files"], before["index"]), "a refused mint writes no file"
    converge = world.tessr(clone, "setup", "converge", "--json")
    assert regressed(converge, "")["next"] == error["next"], "converge and the mint name the same repair"
    push = RESTORE.search(error["next"])
    if regress is deleted:
        assert push is None and error["next"] == BY_A_WORD, error["next"]
        answered = at_a_console(world, clone, "setup", "converge", typed="y\n")
        assert answered.code == 0, answered.out + answered.err
    else:
        assert error["next"] == restored(seen[TASKS], TASKS), error["next"]
        assert push is not None and push["head"] == seen[TASKS] and push["ref"] == TASKS, error["next"]
        world.git(clone, "push", "-q", "origin", f"{push['head']}:{push['ref']}")
    assert world.remote_refs(remote)[TASKS] == seen[TASKS], f"`{error['next']}` must restore the head C saw"
    assert minted(world, clone, "adr", "Second decision")["id"] == "DEC-2"
    assert world.remote_refs(remote)[TASKS] == seen[TASKS], "a mint in adr leaves the restored tasks Ledger alone"


def plan_reset(world, clone: Path) -> dict:
    result = world.tessr(clone, "ledger", "reset", "tasks", "--plan", "--json")
    assert result.code == 0, f"reset tasks --plan: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return result.json()


@pytest.mark.parametrize("regress, pushes", [(rewound, 1), (deleted, 0)], ids=["rewound", "deleted"])
def test_the_output_of_a_refused_mint_holds_one_push_for_a_rewound_ledger_and_none_for_a_deleted_one(world, regress, pushes):
    # refs: AC-11
    remote, clone, seen = saw_both(world)
    regress(world, remote, seen[TASKS])
    refused = world.tessr(clone, "mint", "tasks", "Second task")
    told = refused.out + refused.err
    assert refused.code == 1 and f"error[E-ALLOC-REGRESSION]: {TASKS}: " in told and seen[TASKS] in told, told
    assert told.count("git push") == pushes and "--force" not in told, told
    if not pushes:
        assert "tessr explain E-ALLOC-ABSENT" in told and told.rstrip().endswith("tessr setup converge"), told
        return
    push = f"git push origin {seen[TASKS]}:{TASKS}"
    assert push in told, told
    world.git(clone, *push.split()[1:])
    assert minted(world, clone, "tasks", "Second task")["id"] == "TSK-2"


def test_a_reset_plan_runs_while_one_or_two_ledgers_are_regressed(world):
    remote, clone, seen = saw_both(world)
    deleted(world, remote, seen[TASKS])
    plan_reset(world, clone)
    world.git(remote, "update-ref", ADR, world.git(remote, "rev-parse", f"{seen[ADR]}^"))
    plan_reset(world, clone)


def test_a_ledger_rewound_to_an_ancestor_plans_two_parents_never_an_empty_reset(world):
    """UGD-18 item 6: the ancestor and the head C saw become E's two parents."""
    remote, clone, seen = saw_both(world)
    rewound(world, remote, seen[TASKS])
    plan = plan_reset(world, clone)
    assert ([parent["commit"] for parent in plan["parents"]], plan["empty"]) == (
        [world.remote_refs(remote)[TASKS], seen[TASKS]], False), plan


def test_a_reset_joins_the_rewound_ledger_and_the_head_c_saw_and_the_mint_runs_again(world):
    remote, clone, seen = saw_both(world)
    rewound(world, remote, seen[TASKS])
    later = world.clone(remote, "d")
    assert minted(world, later, "tasks", "Task after the rewind")["id"] == "TSK-1", "D mints on the rewound Ledger"
    head = world.remote_refs(remote)[TASKS]
    assert head != seen[TASKS], "D's grant must leave the remote on a history C never saw"
    joined = regressed(world.tessr(clone, "mint", "tasks", "Second task", "--json"), "")
    assert joined["next"] == rejoined("tasks"), joined
    assert joined["message"].startswith("the ledger regressed: it is not the last-seen head or a descendant of it; "), joined
    for said in ("; the reset's plan joins both histories; never force-push a ledger",
                 "or a descendant of it; if you may not push, ask the repository's owner to repair it, and take a fresh "
                 "clone if they leave it as it is"):
        assert said in joined["message"], (said, joined)
    plan = plan_reset(world, clone)
    parents = [parent["commit"] for parent in plan["parents"]]
    assert sorted(parents) == sorted([head, seen[TASKS]]), plan["parents"]
    applied = world.tessr(clone, "ledger", "reset", "tasks", "--confirm", "tasks", "--digest", plan["digest"], "--json")
    assert applied.code == 0, f"reset tasks: exit {applied.code}\nstdout: {applied.out}\nstderr: {applied.err}"
    assert minted(world, clone, "adr", "Second decision")["id"] == "DEC-2"


def test_a_declared_ref_holding_no_ledger_refuses_only_its_registry_in_a_clone_that_never_saw_it(world):
    remote, clone, _ = saw_both(world, WITH_WIP, stray=WIP)
    stray = world.remote_refs(remote)[WIP]
    assert "wip" not in high_water(clone), "C must hold no high-water mark for wip"
    assert minted(world, clone, "adr", "Second decision")["id"] == "DEC-2"
    refused = world.tessr(clone, "mint", "wip", "Item", "--json")
    assert refused.code == 1, f"expected exit 1, found {refused.code}\nstdout: {refused.out}\nstderr: {refused.err}"
    assert (refused.error()["code"], refused.error()["location"]) == ("E-ALLOC-REGRESSION", WIP), refused.error()
    assert world.remote_refs(remote)[WIP] == stray, "the stray wip ref is never rewritten"


def confirmed_reset(world, clone: Path, plan: dict, *options: str):
    return world.tessr(clone, "ledger", "reset", "tasks", *options, "--confirm", "tasks", "--digest", plan["digest"], "--json")


def test_an_empty_reset_of_a_deleted_ledger_names_the_way_out_the_regression_names(world):
    remote, clone, seen = saw_both(world)
    deleted(world, remote, seen[TASKS])
    regression = world.tessr(clone, "mint", "tasks", "Second task", "--json")
    assert regression.code == 1 and regression.error()["code"] == "E-ALLOC-REGRESSION", regression.out
    plan = plan_reset(world, clone)
    assert (plan["empty"], plan["next"]) == (True, [regression.error()["next"]]), plan
    text = world.tessr(clone, "ledger", "reset", "tasks", "--plan")
    assert f"\nnext: {regression.error()['next']}\n" in text.out and "tessr check --tree default" not in text.out, \
        text.out
    refused = confirmed_reset(world, clone, plan)
    assert refused.code == 1, f"expected exit 1, found {refused.code}\nstdout: {refused.out}\nstderr: {refused.err}"
    error = refused.error()
    assert (error["code"], error["found"]) == ("E-RESET-CONFIRM", "nothing to reset"), error
    assert error["next"] == regression.error()["next"], (error["next"], regression.error()["next"])


def test_an_empty_reset_of_a_ledger_at_the_mark_has_nothing_to_do(world):
    remote, clone, seen = saw_both(world)
    assert high_water(clone)["tasks"]["ledger"] == world.remote_refs(remote)[TASKS]
    plan = plan_reset(world, clone)
    assert (plan["empty"], plan["next"]) == (True, ["nothing to do"]), plan
    refused = confirmed_reset(world, clone, plan)
    assert refused.code == 1, f"expected exit 1, found {refused.code}\nstdout: {refused.out}\nstderr: {refused.err}"
    error = refused.error()
    assert (error["code"], error["found"], error["next"]) == ("E-RESET-CONFIRM", "nothing to reset", "nothing to do"), \
        error


def test_a_mark_whose_commit_was_pruned_is_a_regression_and_a_reset_unblocks_it(world):
    remote, clone, seen = saw_both(world)
    rewound(world, remote, seen[TASKS])
    first = world.tessr(clone, "mint", "tasks", "Second task", "--json")
    assert first.code == 1 and first.error()["code"] == "E-ALLOC-REGRESSION", first.out
    world.git(clone, "reflog", "expire", "--expire=now", "--all")
    world.git(clone, "gc", "-q", "--prune=now")
    assert high_water(clone)["tasks"]["ledger"] == seen[TASKS], high_water(clone)
    assert not world.git(clone, "rev-parse", "--verify", "-q", f"{seen[TASKS]}^{{commit}}", check=False), \
        "C's mark must name a commit absent from C"
    refused = world.tessr(clone, "mint", "tasks", "Second task", "--json")
    assert refused.code == 1, f"expected exit 1, found {refused.code}\nstdout: {refused.out}\nstderr: {refused.err}"
    error = refused.error()
    assert (error["code"], error["location"]) == ("E-ALLOC-REGRESSION", TASKS), error
    assert error["next"] == rejoined("tasks"), error["next"]
    plan = world.tessr(clone, "ledger", "reset", "tasks", "--unknown", "released", "--plan", "--json")
    assert plan.code == 0, f"reset --plan: exit {plan.code}\nstdout: {plan.out}\nstderr: {plan.err}"
    applied = confirmed_reset(world, clone, plan.json(), "--unknown", "released")
    assert applied.code == 0, f"reset tasks: exit {applied.code}\nstdout: {applied.out}\nstderr: {applied.err}"
    minted(world, clone, "tasks", "Second task")
    assert minted(world, clone, "adr", "Second decision")["id"] == "DEC-2"


def another_history(world, remote: Path, seen: str) -> None:
    """The ledger put back to its parent, on which a clone that never saw `seen` mints and lands TSK-1 and TSK-2."""
    rewound(world, remote, seen)
    other = world.clone(remote, "d")
    assert [minted(world, other, "tasks", title)["id"]
            for title in ("Other first", "Other second")] == ["TSK-1", "TSK-2"]
    write_lf(other / "NOTES.md", "See TSK-2.\n")
    world.commit_all(other, "TSK-1 and TSK-2 of the other history")
    world.git(other, "push", "-q", "origin", "main")


def numbered_by_hand(regress):
    """`regress`, then TSK-2, a number no ledger granted, landed by a clone with no hook."""
    def then(world, remote: Path, seen: str) -> None:
        regress(world, remote, seen)
        other = world.clone(remote, "d")
        (other / "docs/tasks").mkdir(parents=True, exist_ok=True)
        write_lf(other / "docs/tasks/TSK-2.md", "# TSK-2 — By hand\n")
        write_lf(other / "NOTES.md", "See TSK-2.\n")
        world.commit_all(other, "TSK-2 by hand")
        world.git(other, "push", "-q", "origin", "main")
    return then


READS = [("check",), ("check", "--tree", "default"), ("check", "--tree", "staged"), ("resolve", "TSK-2"),
         ("brief", "TSK-2")]


@pytest.mark.parametrize("regress", [
    pytest.param(another_history, id="another-history"),
    pytest.param(numbered_by_hand(deleted), id="deleted"),
    pytest.param(numbered_by_hand(rewound), id="control-force-pushed-to-parent"),
])
def test_a_read_refused_for_a_regressed_ledger_is_refused_again_while_the_ledger_stays_regressed(world, regress):
    # refs: AC-628
    """ADR-26.2.8: a regressed ledger ends the run of `check`, `resolve` or `brief`
    with E-ALLOC-REGRESSION, and no verdict is given against a ledger that lost grants. C pulls TSK-2 and a citation of it,
    above the last head it saw, so each read fetches and is refused; nothing is repaired; each read is then run again. The third state
    is the control: a head that is an ancestor of the mark is read at the mark (AC-11)."""
    remote, clone, seen = saw_both(world)
    (clone / "docs/tasks/TSK-1.md").unlink()
    regress(world, remote, seen[TASKS])
    world.git(clone, "pull", "-q", "--ff-only", "origin", "main")

    first = world.tessr(clone, "check", "--json")
    assert (first.code, first.error()["code"]) == (1, "E-ALLOC-REGRESSION"), first.out
    assert high_water(clone)["tasks"]["ledger"] == seen[TASKS], "a refused fetch moves no mark"

    again = {" ".join(argv): world.tessr(clone, *argv, "--json") for argv in READS}
    answered = {told: f"exit {result.code}: {result.out[:160]}" for told, result in again.items()
                if result.code != 1 or "E-ALLOC-REGRESSION" not in result.out + result.err}
    assert not answered, f"answered from a ledger known to have regressed: {json.dumps(answered, indent=1)}"
