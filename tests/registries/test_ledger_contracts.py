"""AC-667: a contract on the choice or the record of a number breaks on the fault planted under it, and the
command that meets it is refused as a defect before anything is pushed. The contracts of `foundation` and `citations` are
in `tests/foundation/test_errors_contracts.py`."""

from __future__ import annotations

import hashlib
import importlib
from types import SimpleNamespace

import pytest

from support.drafted import cache
from support.ledgerlanded import intact, land, write_lf
from support.restore import HEADER, LEXICON, NAMES_REGISTRIES
from support.view import ok
from support.world import write_sitecustomize
from tessr.foundation import deal
from tessr.registries import deciding, granting, held_head, ledger

COUNTER, FOLLOWING = "tessr.registries.allocator:Allocator.counter", "tessr.registries.granting:following"
STOPS, TAKEN = "tessr.registries.granting:LandedNumbers.stops", "tessr.registries.granting:Places.taken"
PASSED = "tessr.registries.held_head:Held.passed"
ENTRIES, MAP, NAMES, ACTS = (f"tessr.registries.ledger:{name}_text" for name in ("entries", "map", "names", "acts"))
SENTENCES = {
    COUNTER: "a grant counts from no less than the Ledger's own counter",
    FOLLOWING: "a number given is above the counter, and is none of those passed over",
    STOPS: "a number that landed is given to no other document, and none is given below the last that landed",
    TAKEN: "a place holds one Entry: it is refused when another holds it, and then alone",
    PASSED: "a number passed over is above the counter, is recorded by a head that git holds, and is given to nobody",
    ENTRIES: "the rows of a Ledger read back as they were written",
    MAP: "the map of a Ledger reads back as it was written",
    NAMES: "the names of a Ledger read back as they were written",
    ACTS: "the acts of a Ledger read back as they were written"}
CHILD = "the counter of a Ledger never goes down, and a commit gives each number once, none above the counter"
ROWS = [ledger.Row(number, ledger.ACTIVE, f"{number:03}-x.md", f"{number:040x}") for number in (1, 2, 3)]
GIT = SimpleNamespace(object_oid=lambda kind, data: hashlib.sha1(kind.encode() + data).hexdigest())
HEAD = ledger.LedgerHead("c" * 40, 2, "adr", tuple(ROWS[:2]), None, prefixes=("ADR",),
                         granted=((1, "2026-01-01"), (2, "2026-01-01")))
LANDED = granting.LandedNumbers("t", {3: ("003-x.md",)}, {5: "c"})
HELD = held_head.Held((held_head.Head("c", 9, frozenset({4, 5})),))


def contracts(name: str):
    """What deal holds of the function `name`, `<module>:<path>`: the function under its contracts among it."""
    module, _, path = name.partition(":")
    found = importlib.import_module(module)
    for part in path.split("."):
        found = getattr(found, part)
    return found, getattr(found, "__deal_contract")


@pytest.mark.parametrize("name, fault, arguments", [
    (COUNTER, lambda *_: 1, (None, None, HEAD)),
    (FOLLOWING, lambda counter, passed: iter([counter]), (4, ())),
    (FOLLOWING, lambda counter, passed: iter([counter + 1]), (4, {5})),
    (STOPS, lambda *_: None, (LANDED, granting.Given({3: "003-other.md"}, frozenset({3})), 4)),
    (STOPS, lambda *_: None, (LANDED, granting.Given({4: "004-x.md"}), 3)),
    (STOPS, lambda *_: None, (LANDED, granting.Given({6: "006-x.md"}, passed=frozenset({3})), 5)),
    (TAKEN, lambda *_: None, (granting.Places(ROWS), [ledger.Row(4, ledger.ACTIVE, "001-X.md", "")])),
    (TAKEN, lambda *_: None, (granting.Places(()), [ROWS[0], ROWS[0]])),
    (TAKEN, lambda self, rows: granting.Taken(rows[0], rows[0], False), (granting.Places(()), ROWS)),
    (PASSED, lambda *_: frozenset({4}), (HELD, 3, {4, 6})),
    (PASSED, lambda *_: frozenset({4}), (HELD, 4, {6})),
    (PASSED, lambda *_: frozenset({6}), (HELD, 3, {7})),
    (ENTRIES, lambda rows: b"", (ROWS,)),
    (ENTRIES, lambda rows: "".join(row.line() for row in reversed(rows)).encode(), (ROWS,)),
    (MAP, lambda drafts: b"", ((("ADR-draft-a-1", "ADR-1"),),)),
    (MAP, lambda drafts: b"\n", ((),)),
    (NAMES, lambda names: b"\n", ((),)),
    (NAMES, lambda names: b"", ((ledger.NameBinding("N", 1, ledger.ACTIVE),),)),
    (ACTS, lambda acts: b"", ((ledger.Recorded(ledger.RETIRE_ACT, "1"),),)),
])
def test_each_contract_breaks_on_its_fault(monkeypatch, name, fault, arguments):
    # refs: AC-667
    function, held = contracts(name)
    monkeypatch.setattr(held, "func", fault)
    with pytest.raises(deal.ContractError) as broken:
        for _ in function(*arguments) if name == FOLLOWING else [function(*arguments)]:
            pass
    assert broken.value.message == SENTENCES[name]


def test_a_place_that_is_held_is_refused_to_the_row_that_asks_for_it(monkeypatch):
    # refs: AC-667
    taken, held = contracts(TAKEN)
    new = [ROWS[1], ledger.Row(4, ledger.ACTIVE, "001-X.md", "")]
    assert taken(granting.Places(ROWS[:1]), new) == granting.Taken(new[1], ROWS[0], False)
    monkeypatch.setattr(held, "func", lambda self, rows: granting.Taken(rows[0], ROWS[0], False))
    with pytest.raises(deal.ContractError) as broken:
        taken(granting.Places(ROWS[:1]), new)
    assert broken.value.message == "what is refused is a new row, with the row that holds its place"


def child(counter: int, rows) -> ledger.BuiltCommit:
    given = deciding.decide({}, {row.number: row.locator for row in HEAD.rows}, HEAD.counter, (deciding.MINT, "003-x.md"), (), (), {})
    return ledger.build_child(GIT, HEAD, counter, rows, "mint 3 X\n", "aaaaaa", "b" * 16, "m\n", dates={3: "2026-01-02"},
                              grants=given.grants)


def test_a_row_that_the_caller_leaves_out_stays():
    assert child(3, [ROWS[2]]) == child(3, ROWS) == child(3, [ROWS[2], ROWS[0]])
    assert ledger.entries_text(ROWS) in [data for _, data in child(3, [ROWS[2]]).objects]
    changed = ledger.retired(ROWS[0])
    assert ledger.entries_text([changed, *ROWS[1:]]) in [data for _, data in child(3, [changed, ROWS[2]]).objects]


@pytest.mark.parametrize("counter, rows", [(1, []), (2, [ROWS[2]]), (3, [ROWS[2], ROWS[2]])],
                         ids=["lower", "above", "twice"])
def test_a_commit_that_no_ledger_may_hold_is_not_built(counter, rows):
    # refs: AC-667
    with pytest.raises(deal.PreContractError) as broken:
        child(counter, rows)
    assert broken.value.message == CHILD


@pytest.mark.parametrize("counter, rows", [(2, ROWS), (3, [*ROWS, ROWS[0]])], ids=["above", "twice"])
def test_no_ledger_starts_nor_is_reset_so(counter, rows):
    # refs: AC-667
    with pytest.raises(deal.PreContractError):
        ledger.build_initial(GIT, "adr", "ADR", counter, rows[:1], "2026-01-01", removed=rows[1:])
    with pytest.raises(deal.PreContractError):
        ledger.build_reset(GIT, "adr", (), counter, 1, rows, ("ADR",), {row.number: "2026-01-01" for row in rows}, (), [],
                           "aaaaaa", "b" * 16)


UNDER = """
import importlib as _importlib
_found = _importlib.import_module({module!r})
for _part in {path!r}.split("."):
    _found = getattr(_found, _part)
_found.__deal_contract.func = {fault}
"""
BY_A_CALLER = """
import tessr.registries.ledger as _ledger
_built = _ledger.build_child
_ledger.build_child = lambda git, head, counter, *rest: _built(git, head, 0, *rest)
"""


def planted(world, repo, source: str) -> None:
    """The engine of `repo` started again with the fault `source`; one whose start was in flight would serve without it."""
    world.stop_all()
    write_sitecustomize(world.root / "engine-starts-shim", source)


def under(name: str, fault: str) -> str:
    module, _, path = name.partition(":")
    return UNDER.format(module=module, path=path, fault=fault)


def refused_as_a_defect(world, remote, repo, sentence: str, *command: str) -> None:
    before = world.git(remote, "for-each-ref")
    refused = world.tessr(repo, *command)
    assert refused.code == 2 and refused.err.count("error[") == refused.err.count("error[E-ENGINE-INTERNAL]") == 1, \
        (refused.code, refused.out, refused.err)
    assert sentence in refused.err, refused.err
    assert world.git(remote, "for-each-ref") == before


FAULTS = [(COUNTER, "lambda *_: 0"), (FOLLOWING, "lambda counter, passed=(): iter([counter])"),
          (TAKEN, "lambda self, rows: rows and _importlib.import_module('tessr.registries.granting').Taken(rows[0], rows[0], False) or None"),
          (PASSED, "lambda self, start, given: frozenset(given)"), (ENTRIES, "lambda rows: b''")]


@pytest.mark.parametrize("command", [("mint", "adr", "Five"), ("adopt", "docs/adr/notes.md"), ("draft", "stop")],
                         ids=["mint", "adoption", "validation"])
def test_a_fault_under_each_contract_stops_the_act_before_its_push(world, command):
    # refs: AC-667
    remote, a = intact(world)
    if command == ("draft", "stop"):
        world.git(a, "checkout", "-q", "-b", "drafting")
        ok(world.tessr(a, "draft", "start"), "draft start")
        ok(world.tessr(a, "mint", "adr", "Drafted"), "a drafted mint")
        world.commit_all(a, "a draft")
        plan = ok(world.tessr(a, *command, "--plan", "--json"), "the plan").json()
        command = (*command, "--digest", plan["sync"]["digest"])
    elif command[0] == "adopt":
        write_lf(a / command[1], "# Notes\n")
        world.git(a, "add", "-A")
    for name, fault in FAULTS:
        planted(world, a, under(name, fault))
        refused_as_a_defect(world, remote, a, SENTENCES[name], *command)
    planted(world, a, BY_A_CALLER)
    refused_as_a_defect(world, remote, a, CHILD, *command)
    planted(world, a, "")
    ok(world.tessr(a, *command), "with no fault")


START = """
import tessr.registries.ledger as _ledger
_built = _ledger.build_initial
_ledger.build_initial = lambda git, registry, prefix, counter, *rest, **named: _built(git, registry, prefix, 0, *rest, **named)
"""
RESET = """
import tessr.registries.ledger as _ledger
_built = _ledger.build_reset
_ledger.build_reset = lambda git, registry, parents, counter, *rest, **named: _built(git, registry, parents, 0, *rest, **named)
"""


def test_a_ledger_whose_rows_pass_its_counter_is_neither_started_nor_reset(world):
    # refs: AC-667
    remote = world.seeded_remote(NAMES_REGISTRIES, {LEXICON: HEADER, "docs/decisions/DEC-1.md": "# DEC-1 — One\n"})
    a = world.clone(remote, "a")
    planted(world, a, START)
    refused_as_a_defect(world, remote, a, "a Ledger starts with each number once, and none above its counter", "setup", "converge")
    planted(world, a, "")
    ok(world.tessr(a, "setup", "converge"), "with no fault")
    land(world, a, "a number that the reset counts from", {"docs/decisions/DEC-9.md": "# DEC-9 — By hand\n"})
    digest = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan", "--json"), "the plan").json()["digest"]
    reset = ("ledger", "reset", "decisions", "--confirm", "decisions", "--digest", digest)
    planted(world, a, RESET)
    refused_as_a_defect(world, remote, a, "a reset gives each number once, and none above its counter", *reset)
    planted(world, a, "")
    ok(world.tessr(a, *reset), "with no fault")


def test_a_number_that_landed_is_given_to_nobody_by_a_broken_judge(world):
    # refs: AC-667
    remote, a = intact(world)
    land(world, a, "DOC-5 by hand", {"docs/adr/005-hand.md": "# By hand\n"})
    assert "E-ALLOC-LANDED" in world.tessr(a, "mint", "adr", "Another").err
    planted(world, a, under(STOPS, "lambda *_: None"))
    refused_as_a_defect(world, remote, a, SENTENCES[STOPS], "mint", "adr", "Another")


def test_a_broken_map_stops_a_validation_and_a_broken_record_a_name_and_an_ending(world):
    # refs: AC-667
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Drafted"), "a drafted mint")
    world.commit_all(a, "a draft")
    plan = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    planted(world, a, under(MAP, "lambda drafts: b''"))
    refused_as_a_defect(world, remote, a, SENTENCES[MAP], "draft", "stop", "--digest", plan["sync"]["digest"])
    world.git(a, "checkout", "-q", "main")
    planted(world, a, under(NAMES, "lambda names: b''"))
    refused_as_a_defect(world, remote, a, SENTENCES[NAMES], "mint", "lexicon", "Hedge")
    planted(world, a, under(ACTS, "lambda acts: b''"))
    refused_as_a_defect(world, remote, a, SENTENCES[ACTS], "retire", "DEC-3", "--force", "--now")
