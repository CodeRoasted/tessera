"""AC-447: a restore is a recorded act a later reset reads, and it never binds a number or a name to another holder
(ADR-34.2.3, UG-9.6).

The worlds are AC-445's (`test_restore.fixture`: `decisions`, DEC-3 retired by DEC-5, DEC-1 by DEC-3) and AC-446's
(`test_restore_names.fixture`: the Global registry `lexicon`, "Allocation record" retired with its row standing,
"Horizon" released, `LEX-4` retired). The seeded sequence of two clones is built here."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from support.restore import (DECISIONS, LEXICON, LEXICON_REF, REMOTE_DECISIONS, apply_entry, apply_name,
                             decisions_fixture, default_check, land, names_fixture, plan_entry, rows)
from support.view import ok
from support.world import write_lf


def test_ac447_the_command_line_takes_no_operand_that_names_another_holder(world):
    """The command takes one entry by its id, or one name, and nothing to bind it to: a second operand, `--by`, a
    path or an id beside `--name` are each refused before anything is read."""
    remote, clone = decisions_fixture(world)
    head = world.git(clone, "rev-parse", DECISIONS)
    for argv in (("DEC-3", "DEC-4"), ("DEC-3", "--by", "DEC-4"), ("DEC-3", "docs/decisions/DEC-4.md"),
                 ("DEC-3", "--name", "Gate"), (), ("DEC-3", "--now")):
        refused = world.tessr(clone, "ledger", "restore", *argv, "--plan", "--json")
        assert (refused.code, refused.error()["code"]) == (1, "E-CLI-USAGE"), (argv, refused.out, refused.err)
    assert world.git(clone, "rev-parse", DECISIONS) == head


def test_ac447_a_reset_keeps_a_restored_row_active_and_a_join_with_a_history_that_retired_it_keeps_it_retired(world):
    remote, clone = decisions_fixture(world)
    retired = world.git(clone, "rev-parse", DECISIONS)
    late = world.clone(remote, "late")
    assert apply_entry(world, clone, "DEC-3", plan_entry(world, clone, "DEC-3")["digest"]).code == 0
    restored = world.git(clone, "rev-parse", DECISIONS)
    kept = ok(world.tessr(clone, "ledger", "reset", "decisions", "--plan", "--include", retired, "--json"),
              "a reset whose parents are the restore and an ancestor of it").json()
    assert "DEC-3" in kept["kept"] and "DEC-3" not in kept["retired"], kept
    world.git(remote, "update-ref", REMOTE_DECISIONS, retired, restored)
    ok(world.tessr(late, "mint", "decisions", "Another decision"), "a mint on the history before the restore")
    joined = ok(world.tessr(clone, "ledger", "reset", "decisions", "--plan", "--include", restored, "--json"),
                "a reset joining the restore with a history that retired DEC-3").json()
    assert sorted(parent["commit"] for parent in joined["parents"]) == sorted(
        [restored, world.git(remote, "rev-parse", REMOTE_DECISIONS)]), joined["parents"]
    assert "DEC-3" in joined["retired"] and "DEC-3" not in joined["kept"], joined


def test_ac447_the_default_branch_is_never_red_by_a_restore_or_by_the_retirement_of_one_that_never_landed(world):
    """For each restore, and for a retirement that follows a restore whose row never landed, `tessr check --tree
    default` prints the same findings before the act and after it, the Default branch's commit unchanged."""
    remote, a = names_fixture(world)
    main = world.git(a, "rev-parse", "origin/main")
    before = default_check(world, a)

    def same(what: str) -> None:
        assert world.git(a, "rev-parse", "origin/main") == main, what
        assert default_check(world, a) == before, what

    ok(world.tessr(a, "retire", "--now", "DEC-1", "--force"), "retire DEC-1")
    same("a retirement of a numbered Entry")
    assert apply_entry_on(world, a, "DEC-1").code == 0
    same("the restore of a numbered Entry")
    assert apply_name(world, a, "Allocation record").code == 0
    same("the restore of a retired name whose row stands")
    digest = ok(world.tessr(a, "ledger", "restore", "LEX-4", "--plan", "--json"), "plan LEX-4").json()["digest"]
    assert world.tessr(a, "ledger", "restore", "LEX-4", "--now", "--confirm", "lexicon", "--digest", digest).code == 0
    same("the restore of a global entry")
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon", "Fence | Wall")
    assert apply_name(world, a, "Horizon").code == 0
    same("the restore of a released name whose row is not committed")
    world.git(a, "checkout", "-q", "--", LEXICON)
    ok(world.tessr(a, "retire", "--now", "--name", "Horizon"), "retire Horizon again")
    same("a retirement after a restore whose row never landed")


def apply_entry_on(world, repo: Path, entry: str):
    digest = ok(world.tessr(repo, "ledger", "restore", entry, "--plan", "--json"), f"plan {entry}").json()["digest"]
    key = "decisions" if entry.startswith("DEC-") else "lexicon"
    return world.tessr(repo, "ledger", "restore", entry, "--now", "--confirm", key, "--digest", digest)


def test_ac447_the_one_branch_tip_a_restore_reddens_is_the_one_whose_history_declared_the_name(world):
    """Two tips: `never`, forked before "Horizon" was minted, whose history never declared it, and `dropped`, forked
    after its release landed, whose history declared it. Each prints the same findings before the restore and after
    it; once the row lands, `never` is unchanged and `dropped` is refused `E-NAME-UNBOUND`."""
    remote, a = names_fixture(world)
    first = world.git(a, "rev-list", "--max-parents=0", "HEAD")
    tips = {"never": first, "dropped": world.git(a, "rev-parse", "HEAD")}
    for name, start in tips.items():
        world.git(a, "branch", name, start)
    findings = {name: tip_findings(world, a, name) for name in tips}
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon", "Fence | Wall")
    assert apply_name(world, a, "Horizon").code == 0
    assert {name: tip_findings(world, a, name) for name in tips} == findings, "the act alone reddens no tip"
    land(world, a, "Horizon's row back")
    assert tip_findings(world, a, "never") == findings["never"]
    assert tip_findings(world, a, "dropped") == findings["dropped"] + [("E-NAME-UNBOUND", LEXICON)]


def tip_findings(world, repo: Path, tip: str) -> list[tuple[str, str]]:
    judged = world.tessr(repo, "check", "--tree", tip, "--json")
    return [(error["code"], error["location"]) for error in judged.json()["errors"]]


SEED = 447
ACTS = 200


@pytest.mark.slow
def test_ac447_over_a_seeded_sequence_of_two_clones_each_number_keeps_one_locator_and_each_name_one_number(world):
    """200 acts drawn by a seeded generator, each by clone A or clone B, each clone pulling `main` first: mints of a
    numbered Entry and of a global entry, adoptions, retirements of an Entry and of a name, releases, and restores of
    an Entry and of a name. An act the state does not allow is refused and writes nothing. At every commit of both
    Ledgers, each number has one locator across the whole chain, and each name one number."""
    remote, a = names_fixture(world)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "fetch in B")
    draw = random.Random(SEED)
    for step in range(ACTS):
        repo = draw.choice((a, b))
        world.git(repo, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
        act(world, repo, draw, step)
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    recorded: dict[str, int] = {}
    for ref in (DECISIONS, LEXICON_REF):
        for commit in world.git(a, "rev-list", ref).splitlines():
            for line in (world.ledger_file(a, commit, "op") or "").splitlines():
                recorded[line.split(" ", 1)[0]] = recorded.get(line.split(" ", 1)[0], 0) + 1
    print(f"acts recorded over {ACTS} drawn: {sorted(recorded.items())}")
    assert all(recorded.get(kind) for kind in ("mint", "adopt", "retire", "retire-name", "release-name", "restore",
                                               "restore-name")), f"a kind of act was never recorded: {recorded}"
    for ref in (DECISIONS, LEXICON_REF):
        held_locators: dict[str, str] = {}
        held_names: dict[str, str] = {}
        for commit in world.git(a, "rev-list", ref).splitlines():
            for line in (world.ledger_file(a, commit, "entries") or "").splitlines():
                number, _, locator, _ = line.split("\t")
                assert held_locators.setdefault(number, locator) == locator, (ref, commit, line)
            for line in (world.ledger_file(a, commit, "names") or "").splitlines():
                name, number = line.split("\t")[:2]
                assert held_names.setdefault(name, number) == number, (ref, commit, line)


def act(world, repo: Path, draw: random.Random, step: int) -> None:
    """One act of the seeded sequence in `repo`, landed on `main` when it changes a file."""
    kind = draw.choice(("mint", "global", "adopt", "retire", "retire-name", "release", "restore", "restore-name"))
    entries = [line.split("\t") for line in (world.ledger_file(repo, DECISIONS, "entries") or "").splitlines()]
    record = [line.split("\t") for line in (world.ledger_file(repo, LEXICON_REF, "names") or "").splitlines()]
    if kind == "adopt":
        write_lf(repo / f"docs/decisions/adopted-{step}.md", f"# Adopted {step}\n")
        ok(world.tessr(repo, "adopt", f"docs/decisions/adopted-{step}.md"), "adopt")
    elif kind == "mint":
        ok(world.tessr(repo, "mint", "decisions", f"Decision {step}"), "mint")
    elif kind == "global":
        ok(world.tessr(repo, "mint", "lexicon", f"Term {step}", "--alias", f"Word {step}"), "mint a name")
    elif kind == "retire":
        active = [fields[0] for fields in entries if fields[1] == "active"]
        if active:
            world.tessr(repo, "retire", "--now", f"DEC-{draw.choice(active)}", "--force")
    elif kind == "retire-name":
        active = [fields[0] for fields in record if fields[2] == "active"]
        if active:
            world.tessr(repo, "retire", "--now", "--name", draw.choice(active))
    elif kind == "release":
        retired = [fields[0] for fields in record if fields[2] == "retired"]
        aliased = [name for name in retired if alias_removed(repo, name) is not None]
        if aliased:
            name = draw.choice(aliased)
            write_lf(repo / LEXICON, alias_removed(repo, name))
            world.tessr(repo, "retire", "--now", "--name", name, "--release")
    elif kind == "restore":
        retired = [fields[0] for fields in entries if fields[1] == "retired"]
        if retired:
            apply_entry_on(world, repo, f"DEC-{draw.choice(retired)}")
    else:
        ended = [fields[0] for fields in record if fields[2] != "active"]
        if ended:
            name = draw.choice(ended)
            plan = world.tessr(repo, "ledger", "restore", "--name", name, "--plan", "--json")
            if plan.code == 0:
                world.tessr(repo, "ledger", "restore", "--name", name, "--now", "--confirm", "lexicon", "--digest",
                            plan.json()["digest"])
    if world.git(repo, "status", "--porcelain=v1"):
        world.commit_all(repo, f"step {step}")
    world.git(repo, "push", "-q", "origin", "HEAD:main")


def alias_removed(repo: Path, name: str) -> str | None:
    """The declaring file with `name` taken out of the Aliases cell of the one row that lists it there, None when no
    row lists it as an alias: a release needs the name declared nowhere, and a row keeps its primary name."""
    lines = (repo / LEXICON).read_text("utf-8").split("\n")
    for at, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip("|").split("|")] if line.startswith("| ") else []
        if len(cells) == 2 and name in [alias.strip() for alias in cells[1].split(",")]:
            kept = ", ".join(alias.strip() for alias in cells[1].split(",") if alias.strip() not in ("", name))
            lines[at] = f"| {cells[0]} | {kept} |"
            return "\n".join(lines)
    return None
