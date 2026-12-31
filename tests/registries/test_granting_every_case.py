"""A number belongs to one document, for ever: the function that gives numbers, on every case up to a stated size, and the
two functions that write a row (ADR-2.2, *One pure function gives numbers*). Nothing is drawn. The tests of the drafted
criterion on what no grant gives; its scenes on real git are in `test_granting_kept_numbers.py`.

By day, three files with two numbers and two files with three. At night, or with `TESSERA_TESTS_EVERY_CASE` set, the
criterion's three files with three numbers, 17,399,460 cases."""

from __future__ import annotations

import ast
import os

import pytest

from support.deciding import HELD, READ, Case, Objects, core, decided, stands
from support.numbercases import cases, differs, readings
from support.world import SRC
from tessr.registries import ledger

NIGHT = pytest.mark.skipif(not os.environ.get("TESSERA_TESTS_EVERY_CASE"),
                           reason="17 million cases: TESSERA_TESTS_EVERY_CASE=1 runs them, as the nightly run does")
DAY, BLOB, CLONE = "2026-12-30", "a" * 40, ("c" * 6, "0" * 16)


def judged(every) -> int:
    count = 0
    for count, case in enumerate(every, 1):
        wrong = differs(case, answer := decided(case))
        assert wrong is None, f"{case}\nanswers {answer}\nexpected {wrong}"
    return count


@pytest.mark.parametrize(("files", "numbers", "count"), [(3, 2, 842_168), (2, 3, 757_600)])
def test_every_case_gives_a_number_to_the_one_document_it_belongs_to(files, numbers, count):
    # refs: AC-draft-38e81b-9
    assert judged(cases(files, numbers)) == count


@NIGHT
@pytest.mark.parametrize("first", readings(3), ids=lambda held: "no number" if held is None else f"{held[0]}{held[1]}")
def test_every_case_of_three_files_and_three_numbers(first):
    # refs: AC-draft-38e81b-9
    counts = {(READ, 1): 3_078_900, (READ, 2): 3_019_700, (READ, 3): 2_883_780}
    assert judged(cases(3, 3, first)) == counts.get(first, 1_202_440), "17,399,460 in all"


@pytest.mark.parametrize(("since", "holds"), [
    pytest.param(Case({"b": (READ, 3)}, {}, 1, ("mint", "new")), False, id="another landed above it"),
    pytest.param(Case({"b": (READ, 3)}, {3: "b"}, 3, ("mint", "new")), True, id="an Entry has that one"),
    pytest.param(Case({}, {}, 1, ("mint", "new"), (3,)), False, id="it landed and was removed"),
    pytest.param(Case({}, {}, 1, ("mint", "new"), (3,), (3,)), True, id="it was removed and is kept")])
def test_a_number_that_landed_above_the_counter_since_stops_the_read_back(since, holds):
    # refs: AC-draft-38e81b-9
    """The steps of the model have no name that states a number above the next one."""
    before = Case({}, {}, 0, ("mint", "new"))
    grants = decided(before).grants
    assert [grant.number for grant in grants] == [1] and stands(grants, before, since) is holds


def rows(*states: str) -> list[ledger.Row]:
    return [ledger.Row(number, state, f"{number}.md", BLOB) for number, state in enumerate(states, 1)]


def head(git: Objects, *states: str) -> ledger.LedgerHead:
    """The Ledger whose rows are in `states`, from number 1, as its reader reads it back."""
    held = [row.line() for row in rows(*states)]
    files = {"counter": f"{len(held)}\n", "registry": "adr\n", "prefixes": "ADR\n", "entries": "".join(held),
             "granted": "".join(f"{number}\t{DAY}\n" for number in range(1, len(held) + 1))}
    built = ledger._build(git, {name: text.encode() for name, text in files.items()}, (), "a Ledger\n")
    built.write(git)
    return ledger.read_heads(git, [built.commit])[built.commit]


@pytest.mark.parametrize(("before", "after", "case"), [
    pytest.param(("active",), ("active", "active"), Case({}, {1: "1.md"}, 1, ("mint", "2.md")), id="a new row"),
    pytest.param(("removed",), ("active",), Case({"1.md": (READ, 1)}, {1: "ended"}, 1, ("path", "1.md"),
                                                 rec={1: ("1.md", {"1.md": "text"})}), id="a removed row that is active again")])
def test_a_row_is_written_for_the_grant_that_names_it_alone(before, after, case):
    # refs: AC-draft-38e81b-9
    git = Objects()
    held, grants = head(git, *before), decided(case).grants

    def written(given):
        dates = {number: DAY for number in range(len(before) + 1, len(after) + 1)}
        built = ledger.build_child(git, held, len(after), rows(*after), "", *CLONE, "m\n", dates=dates, grants=given)
        built.write(git)
        return ledger.read_heads(git, [built.commit])[built.commit].rows

    assert written(grants) == tuple(rows(*after))
    with pytest.raises(Exception, match=str(len(after))):
        written(())


def test_the_first_ledger_writes_the_rows_of_its_grants_alone():
    # refs: AC-draft-38e81b-9
    git, grants = Objects(), decided(Case({"1.md": (READ, 1)}, {}, 0, ("folder",))).grants
    built = ledger.build_initial(git, "adr", "ADR", 1, rows("active"), DAY, grants=grants)
    built.write(git)
    assert ledger.read_heads(git, [built.commit])[built.commit].rows == tuple(rows("active"))
    with pytest.raises(Exception, match="1"):
        ledger.build_initial(git, "adr", "ADR", 1, rows("active"), DAY, grants=())


def test_one_module_makes_a_grant():
    # refs: AC-draft-38e81b-9
    """A `Grant` made elsewhere is a number that no rule judged."""
    assert [grant.number for grant in decided(Case({"q": (HELD, 1)}, {}, 0, ("mint", "new"))).grants] == [2]
    makers = {path.stem for path in (SRC / "tessr").rglob("*.py") for node in ast.walk(ast.parse(path.read_text("utf-8")))
              if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "Grant"}
    assert makers == {core().__name__.rpartition(".")[2]}
