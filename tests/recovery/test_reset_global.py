"""`tessr ledger reset` joins the histories of the Global registry by its names, and releases no Entry for stating no
number (ADR-34.2.4, UGD-18): AC-448, its generations included, which a drafted line reads (ADR-34.2.9).

The world (`forked`): a remote whose Global registry `lexicon` (LEX), declared in `docs/lexicon.md` with an Aliases
column, holds eight entries minted on `main`, the shared head at counter 8: LEX-4 "Barrier" with the alias "Fence",
LEX-7 "Seven", LEX-8 "Eight" with the alias "Eighth". Clone A then acts on `main` and pushes its Ledger; the remote's Ledger is rewound to the shared head,
and clone B acts on a branch of its own, `b`, pushing its Ledger, which the remote then holds. A's head stays A's last
seen; the plan, made in A, joins both. Each test gives the acts of A and of B."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from support.restore import under
from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "join"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
LEXICON = "docs/lexicon.md"
HEADER = "# Names\n\n| Name | Aliases |\n|---|---|\n"
REF = "refs/tessera/alloc/lexicon"
MOVES = ".tessera/moves"
VIEW = "refs/tessera/fetched/origin/lexicon"
SHARED = (("One",), ("Two",), ("Three",), ("Barrier", "--alias", "Fence"), ("Five",), ("Six",), ("Seven",),
          ("Eight", "--alias", "Eighth"))


def mint(world, repo: Path, *argv: str) -> None:
    ok(world.tessr(repo, "mint", "lexicon", *argv), f"mint {argv}")


def alias(repo: Path, primary: str, name: str) -> None:
    """The row of `primary` with `name` added to its Aliases cell."""
    lines = (repo / LEXICON).read_text("utf-8").split("\n")
    for at, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if line.startswith("| ") and cells[0] == primary:
            kept = [item.strip() for item in cells[1].split(",") if item.strip()]
            lines[at] = f"| {primary} | {', '.join([*kept, name])} |"
    write_lf(repo / LEXICON, "\n".join(lines))


def unalias(repo: Path, name: str) -> None:
    """Every row with `name` taken out of its Aliases cell."""
    lines = (repo / LEXICON).read_text("utf-8").split("\n")
    for at, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if line.startswith("| ") and len(cells) == 2 and name in [item.strip() for item in cells[1].split(",")]:
            lines[at] = f"| {cells[0]} | {', '.join(item.strip() for item in cells[1].split(',') if item.strip() != name)} |"
    write_lf(repo / LEXICON, "\n".join(lines))


def bind(world, repo: Path, primary: str, name: str) -> None:
    alias(repo, primary, name)
    ok(world.tessr(repo, "adopt", f"{LEXICON}#{name}"), f"adopt {name}")


Acts = Callable[[object, Path], None]


def forked(world, a_acts: Acts, b_acts: Acts) -> tuple[Path, Path, Path, str, str]:
    """The remote, clone A, clone B, A's Ledger head and B's."""
    remote = world.seeded_remote(REGISTRIES, {LEXICON: HEADER, "docs/decisions/.keep": ""})
    seed = world.clone(remote, "minter")
    ok(world.tessr(seed, "setup", "converge"), "converge")
    for argv in SHARED:
        mint(world, seed, *argv)
    world.commit_all(seed, "eight names")
    world.git(seed, "push", "-q", "origin", "main")
    shared = world.git(remote, "rev-parse", REF)
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    for repo in (a, b):
        ok(world.tessr(repo, "system", "fetch"), "fetch")
    a_acts(world, a)
    if world.git(a, "status", "--porcelain=v1"):
        world.commit_all(a, "A's acts")
    world.git(a, "push", "-q", "origin", "main")
    a_head = world.git(remote, "rev-parse", REF)
    world.git(remote, "update-ref", REF, shared, a_head)
    world.git(b, "checkout", "-q", "-b", "b")
    b_acts(world, b)
    if world.git(b, "status", "--porcelain=v1"):
        world.commit_all(b, "B's acts")
    world.git(b, "push", "-q", "origin", "b")
    b_head = world.git(remote, "rev-parse", REF)
    assert b_head != a_head and world.git(remote, "merge-base", a_head, b_head) == shared
    world.git(a, "fetch", "-q", "origin", "b:refs/remotes/origin/b")
    return remote, a, b, a_head, b_head


def ac448_a(world, repo: Path) -> None:
    mint(world, repo, "Gate", "--alias", "Gates")
    ok(world.tessr(repo, "retire", "--now", "--name", "Fence"), "retire Fence")


def ac448_b(world, repo: Path) -> None:
    mint(world, repo, "Portal")
    bind(world, repo, "Seven", "Gates")
    bind(world, repo, "Barrier", "Wall")


def reset(world, repo: Path) -> None:
    digest = plan(world, repo)["digest"]
    ok(world.tessr(repo, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", digest), "reset")
    ok(world.tessr(repo, "system", "fetch"), "fetch")


def drafted_lines(world, repo: Path, *lines: str) -> None:
    """The branch `work` of `repo`, its Moves file holding `lines`, committed."""
    if world.git(repo, "branch", "--show-current") != "work":
        world.git(repo, "checkout", "-q", "-b", "work")
    write_lf(repo / MOVES, "".join(line + "\n" for line in lines))
    world.commit_all(repo, "drafted lines")


def findings(world, repo: Path, *tree: str) -> list[tuple[str, str]]:
    answer = world.tessr(repo, "check", *tree, "--json").json()
    return sorted((error["code"], error["location"]) for error in answer["errors"])


def plan(world, repo: Path, *argv: str) -> dict:
    return ok(world.tessr(repo, "ledger", "reset", "lexicon", "--plan", *argv, "--json"), "plan").json()


def names_at(world, repo: Path, ref: str) -> dict[str, list[str]]:
    record = world.ledger_file(repo, ref, "names") or ""
    return {fields[0]: fields[1:3] for fields in (line.split("\t") for line in record.splitlines())}


def rows_at(world, repo: Path, ref: str) -> dict[int, str]:
    return {int(fields[0]): fields[1] for fields in (line.split("\t") for line in
                                                     world.ledger_file(repo, ref, "entries").splitlines())}


def test_ac448_the_plan_joins_both_histories_by_their_names_and_releases_no_entry_for_stating_no_number(world):
    remote, a, b, a_head, b_head = forked(world, ac448_a, ac448_b)
    refs = world.remote_refs(remote)
    planned = plan(world, a)
    assert world.remote_refs(remote) == refs, "the plan wrote"
    assert sorted(parent["commit"] for parent in planned["parents"]) == sorted([a_head, b_head]), planned["parents"]
    assert planned["moved"] == [{"from": "LEX-9", "to": "LEX-10", "name": "Gate"},
                                {"from": "LEX-9", "to": "LEX-11", "name": "Portal"}], planned["moved"]
    assert planned["twice"] == ["Gates"] and planned["unbound"] == [{"name": "Gates", "ids": ["LEX-7", "LEX-10"]}]
    assert [item["id"] for item in planned["released"]] == ["LEX-9"], planned["released"]
    assert (planned["floor"], planned["counter"]) == (9, 11), planned
    assert all(item["reason"] != "unnumbered" for item in planned["released"]), planned["released"]
    text = ok(world.tessr(a, "ledger", "reset", "lexicon", "--plan"), "plan text").out.splitlines()
    assert {'LEX-9 -> LEX-10 "Gate"', 'LEX-9 -> LEX-11 "Portal"', '"Gates" granted twice: unbound',
            "floor 9 (set by W1)", "counter 11: the numbers the join gives above the floor"} <= set(text), text


def test_ac448_the_epoch_holds_each_entry_in_its_most_ended_state_and_voids_the_name_granted_twice(world):
    remote, a, b, a_head, b_head = forked(world, ac448_a, ac448_b)
    planned = plan(world, a)
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    rows = rows_at(world, remote, REF)
    assert rows == {**{n: "active" for n in range(1, 9)}, 9: "released", 10: "active", 11: "active"}, rows
    names = names_at(world, remote, REF)
    assert (names["Gate"], names["Portal"], names["Fence"], names["Wall"]) == (
        ["10", "active"], ["11", "active"], ["4", "retired"], ["4", "active"]), names
    assert "Gates" not in names, names
    op = world.ledger_file(remote, REF, "op").splitlines()
    assert op[0].startswith("reset ") and "release 9" in op and {"unbind-name 7 Gates", "unbind-name 10 Gates"} <= \
        set(op), op
    staged = world.tessr(a, "check", "--tree", "staged", "--json")
    unregistered = [item for item in staged.json()["errors"] if item["code"] == "E-NAME-UNREGISTERED"]
    assert [item["message"] for item in unregistered] == [
        'the name "Gates" is declared and no ledger act binds it'], staged.out
    ok(world.tessr(a, "adopt", f"{LEXICON}#Gates"), "adopt Gates")
    assert names_at(world, a, VIEW)["Gates"] == ["10", "active"], "bound to the Entry of the row that declares it"
    minted = ok(world.tessr(a, "mint", "lexicon", "Twelve", "--json"), "mint").json()
    assert minted["id"] == "LEX-12", minted


def test_ac448_one_name_minted_twice_in_one_file_is_one_entry_listed_merged(world):
    def a_acts(world, repo):
        mint(world, repo, "Door")

    def b_acts(world, repo):
        mint(world, repo, "Other")
        mint(world, repo, "Door")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert planned["merged"] == ["LEX-10"], planned
    assert {"from": "LEX-9", "to": "LEX-11", "name": "Other"} in planned["moved"], planned["moved"]
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    names = names_at(world, remote, REF)
    assert (names["Door"], names["Other"]) == (["10", "active"], ["11", "active"]), names


def test_ac448_an_entry_each_history_left_one_name_of_is_retired_left_with_no_name(world):
    def a_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Eight"), "A retires Eight")

    def b_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Eighth"), "B retires Eighth")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert planned["nameless"] == ["LEX-8"] and "LEX-8" in planned["retired"], planned
    assert "left with no name: LEX-8" in ok(world.tessr(a, "ledger", "reset", "lexicon", "--plan"), "text").out


def test_ac448_a_name_retired_with_two_successors_keeps_none_and_the_plan_lists_both(world):
    def a_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Fence", "--by", "Rail"), "Fence by Rail")
        ok(world.tessr(repo, "retire", "--now", "--name", "Eighth", "--by", "Eight"), "Eighth by Eight")

    def b_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Fence", "--by", "Hedge"), "Fence by Hedge")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert planned["successors"] == [{"name": "Fence", "successors": ["Hedge", "Rail"]}], planned["successors"]
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    record = (world.ledger_file(remote, REF, "names") or "").splitlines()
    assert "Fence\t4\tretired\t" in record, record
    assert "Eighth\t8\tretired\tEight" in record, f"a name given one successor keeps it, and is not listed: {record}"


def end(world, repo: Path, released: str, retired: str) -> None:
    """The alias `released` retired, then released; the alias `retired` retired alone."""
    for name in (released, retired):
        ok(world.tessr(repo, "retire", "--now", "--name", name), f"retire {name}")
    unalias(repo, released)
    ok(world.tessr(repo, "retire", "--now", "--name", released, "--release"), f"release {released}")


def test_ac448_a_name_any_head_records_released_stays_released_and_a_name_a_tip_declares_unbound_is_listed(world):
    def a_acts(world, repo):
        end(world, repo, released="Fence", retired="Eighth")

    def b_acts(world, repo):
        end(world, repo, released="Eighth", retired="Fence")
        alias(repo, "Seven", "Nobody")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert "Nobody" in planned["declared"], planned["declared"]
    assert '"Nobody" declared, bound by no history' in ok(world.tessr(a, "ledger", "reset", "lexicon", "--plan"),
                                                           "text").out
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    names = names_at(world, remote, REF)
    assert (names["Fence"], names["Eighth"]) == (["4", "released"], ["8", "released"]), \
        f"released in one history and retired in the other, whichever is read first: {names}"


def test_ac448_the_plan_reads_no_order_of_its_parents(world):
    remote, a, b, a_head, b_head = forked(world, ac448_a, ac448_b)
    from_a = plan(world, a, "--include", b_head)
    world.git(b, "fetch", "-q", "origin", "main:refs/remotes/origin/main")
    world.git(b, "fetch", "-q", str(a), f"{a_head}:refs/tessera/kept/a")
    from_b = plan(world, b, "--include", a_head)

    def rows(planned: dict) -> tuple:
        return (planned["kept"], planned["retired"], planned["released"], planned["moved"], planned["unbound"],
                planned["floor"])

    assert rows(from_a) == rows(from_b), (rows(from_a), rows(from_b))


def test_ac448_a_clone_whose_last_seen_head_the_reset_did_not_join_refuses_regression(world):
    remote, a, b, a_head, b_head = forked(world, ac448_a, ac448_b)
    world.git(remote, "update-ref", REF, a_head, b_head)
    late = world.clone(remote, "late")
    ok(world.tessr(late, "system", "fetch"), "fetch")
    mint(world, late, "Late")
    late_head = world.git(remote, "rev-parse", REF)
    world.git(remote, "update-ref", REF, b_head, late_head)
    planned = plan(world, a)
    assert late_head not in [parent["commit"] for parent in planned["parents"]]
    assert world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"]).code == 0
    refused = world.tessr(late, "mint", "lexicon", "Later", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-ALLOC-REGRESSION"), refused.out + refused.err


def test_ac448_an_entry_one_history_retired_stays_retired_its_successor_renumbered_and_the_name_the_other_bound_retired(world):
    """A retires LEX-5 by its Address, superseded by LEX-9, the "Gate" it minted; B mints "Portal" as LEX-9 and binds
    the alias "Fifth" to LEX-5. The epoch holds LEX-5 retired, the most ended state a history records, and not for
    want of an active name, its successor rewritten to Gate's new number, and B's alias retired with it: no active
    name is left on a retired Entry."""
    def a_acts(world, repo):
        mint(world, repo, "Gate")
        world.commit_all(repo, "Gate")
        world.git(repo, "push", "-q", "origin", "main")
        ok(world.tessr(repo, "retire", "--now", "LEX-5", "--by", "LEX-9"), "retire LEX-5 by Gate")

    def b_acts(world, repo):
        mint(world, repo, "Portal")
        bind(world, repo, "Five", "Fifth")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert "LEX-5" in planned["retired"] and "LEX-5" not in planned["nameless"], \
        f"retired as the most ended head records it, not for its names: B's alias Fifth is active: {planned}"
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    assert rows_at(world, remote, REF)[5] == "retired"
    assert names_at(world, remote, REF)["Fifth"] == ["5", "retired"], names_at(world, remote, REF)
    assert "5\tLEX-10" in (world.ledger_file(remote, REF, "superseded") or "").splitlines(), \
        world.ledger_file(remote, REF, "superseded")


def test_ac448_a_name_bound_twice_that_one_history_released_stays_released(world):
    def a_acts(world, repo):
        mint(world, repo, "Gate", "--alias", "Gates")
        world.commit_all(repo, "Gate")
        ok(world.tessr(repo, "retire", "--now", "--name", "Gates"), "retire Gates")
        unalias(repo, "Gates")
        ok(world.tessr(repo, "retire", "--now", "--name", "Gates", "--release"), "release Gates")

    def b_acts(world, repo):
        bind(world, repo, "Seven", "Gates")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    planned = plan(world, a)
    assert planned["twice"] == ["Gates"] and planned["unbound"] == [], planned
    assert '"Gates" granted twice: released' in ok(world.tessr(a, "ledger", "reset", "lexicon", "--plan"), "text").out
    applied = world.tessr(a, "ledger", "reset", "lexicon", "--confirm", "lexicon", "--digest", planned["digest"])
    assert applied.code == 0, applied.out + applied.err
    assert names_at(world, remote, REF)["Gates"][1] == "released"


def test_ac448_a_name_both_histories_recorded_alike_keeps_its_generation_and_a_line_drafted_before_reads_as_it_was(world):
    """A and B each retire "Eighth" by name, and B mints "Portal": "Eighth" keeps its generation, 1, in the epoch, and
    the restore drafted against it before the reset applies after it."""
    def a_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Eighth"), "retire Eighth in A")

    def b_acts(world, repo):
        mint(world, repo, "Portal")
        ok(world.tessr(repo, "retire", "--now", "--name", "Eighth"), "retire Eighth in B")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    assert under(world, a, "LEX-8") == ['  "Eighth" · retired']
    drafted_lines(world, a, "restore-name\tEighth\t1")
    assert (findings(world, a), under(world, a, "LEX-8")) == ([], []), "the line applies against A's history"
    reset(world, a)
    acts = world.ledger_file(remote, REF, "acts").splitlines()
    assert [line for line in acts if "\tEighth\t" in line] == ["retire-name\tEighth\t"], acts
    assert names_at(world, a, VIEW)["Eighth"] == ["8", "retired"], "the clone's view is the epoch's"
    assert (findings(world, a), under(world, a, "LEX-8")) == ([], []), \
        "the line applies against the epoch as it did before it"


def test_ac448_a_name_and_an_entry_the_histories_differ_on_take_one_generation_above_the_longer_history(world):
    """A retires the name "Fence", and B retires it by "Barrier" and retires the Entry LEX-6, "Six", with its name. In
    the epoch each takes the acts of both histories and the join, one generation more: a line either history recorded
    is inert in every tree, the Default branch's included, B's retirement of "Fence" as A's at the one generation
    both stand at; the restore A drafted against its own history is refused, and applies once written again."""
    def a_acts(world, repo):
        ok(world.tessr(repo, "retire", "--now", "--name", "Fence"), "retire Fence in A")

    def b_acts(world, repo):
        mint(world, repo, "Portal")
        ok(world.tessr(repo, "retire", "--now", "--name", "Fence", "--by", "Barrier"), "retire Fence by Barrier in B")
        ok(world.tessr(repo, "retire", "--now", "--force", "LEX-6"), "retire LEX-6 in B")

    remote, a, b, a_head, b_head = forked(world, a_acts, b_acts)
    write_lf(a / MOVES, "retire-name\tFence\t0\n")
    world.commit_all(a, "the recorded retirement, on the Default branch")
    world.git(a, "push", "-q", "origin", "main")
    drafted_lines(world, a, "retire-name\tFence\t0", "retire\tLEX-6\t0", "restore-name\tFence\t1")
    assert (findings(world, a), under(world, a, "LEX-4")) == ([], []), \
        "against A's history: the line A recorded is inert, B's retirement applies, and so does the restore"
    reset(world, a)
    acts = world.ledger_file(remote, REF, "acts").splitlines()
    fence = [line for line in acts if "\tFence\t" in line]
    assert sorted(fence[:2]) == ["retire-name\tFence\t\t0", "retire-name\tFence\tBarrier\t0"] \
        and fence[2:] == ["join-name\tFence\t\t1"], acts
    assert [line for line in acts if line.split("\t")[1] == "6"] == ["retire\t6\t\t0", "join\t6\t\t1"], acts
    assert [line for line in acts if "\tSix\t" in line] == ["retire-name\tSix\t\t0", "join-name\tSix\t\t1"], acts
    assert findings(world, a) == [("E-DRAFT-CONFLICT", f"{MOVES}:3:1")], \
        "the recorded lines are inert; the restore drafted against generation 1 was written before the join"
    assert under(world, a, "LEX-4") == ['  "Fence" · retired · succeeded by "Barrier"'], "the refused restore is not read"
    assert findings(world, a, "--tree", "default") == [], "a recorded line is inert on the Default branch too"
    drafted_lines(world, a, "retire-name\tFence\t0\tBarrier", "retire\tLEX-6\t0", "restore-name\tFence\t2")
    assert (findings(world, a), under(world, a, "LEX-4")) == ([], []), \
        "written again against the epoch, the restore applies"


def test_ac273_the_plan_of_a_global_ledger_the_remote_lost_prints_the_next_of_its_refusal(world):
    # refs: AC-273
    """AC-273 states it of a Registry `tasks`; the Global registry's Ledger, lost the same way, has the same `next:`,
    which the plan prints as the refusal does: the two actions, and no push (AC-draft-ac9003-2)."""
    remote = world.seeded_remote(REGISTRIES, {LEXICON: HEADER, "docs/decisions/.keep": ""})
    a = world.clone(remote, "a")
    mint(world, a, "One")
    world.git(remote, "update-ref", "-d", REF)
    refused = world.tessr(a, "mint", "lexicon", "Two", "--json").error()
    assert (refused["code"], refused["next"]) == (
        "E-ALLOC-REGRESSION", "if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was deleted, the "
        "owner of these numbers puts it back at a terminal: tessr setup converge"), refused
    planned = plan(world, a)
    assert (planned["empty"], planned["next"]) == (True, [refused["next"]]), planned
