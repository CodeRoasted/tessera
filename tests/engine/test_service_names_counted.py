"""A clone that no fetch gives the Ledger of the Global registry: a fork, whose remote answers without it, a second clone
of a repository in Local mode, and a branch whose declaration has not landed. A read answers from the rows, `Keel` being
`WORD-1`, and says that it only counts them; a file is refused, since it outlives the notice."""

from __future__ import annotations

import time

import pytest

from support import countednames as names
from support.mcp import Mcp
from support.unfetched import FETCH, Traced, cut_off, ok, or_start, refusals
from support.world import WAIT_SECONDS, write_lf

NOWHERE = pytest.mark.parametrize("place", ["fork", "local"])
VIEW = 'schema = 1\n\n[views.records]\ninclude = ["adr"]\ndangling = "remove"\n'
"""A view that shows no name."""


def lacking(world, place: str):
    if place == "local":
        return names.clone_of(world, "local")
    return names.without_ledger_on_the_remote(world, names.clone_of(world, "pulled"))


def way_out(place: str, read: str) -> str:
    return names.NO_FILE["local"] if place == "local" else or_start(f"{FETCH} && {read}")


@NOWHERE
@pytest.mark.parametrize("argv, counted", [
    (("find", "words", "Keel"), {"WORD-1"}), (("find", "words", "--n", "2"), set()),
    (("find", "--every-registry", "Keel"), {"WORD-1"}), (names.STATUS, {"WORD-1"}), (("brief", "Keel"), {"WORD-1"}),
    (("brief", "REC-1"), {"WORD-1"}), (("resolve", "WORD-1"), {"WORD-1"})], ids=lambda value: " ".join(value))
def test_a_read_in_a_shell_counts_and_lists_the_ledger_it_lacks(world, place, argv, counted):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-22.2.5
    me = lacking(world, place)
    traced = Traced(world)
    with traced.count() as fetched:
        answer = ok(world.tessr(me, *argv, "--json"))
    assert fetched == [1 if place == "fork" else 0], fetched
    assert answer.json().get("missing") == names.MISSING, answer.out
    assert names.numbers(answer.out) == counted, answer.out


@NOWHERE
@pytest.mark.parametrize("argv", [("find", "words", "Keel"), ("find", "words", "--n", "2"), ("resolve", "WORD-1")],
                         ids=" ".join)
def test_a_text_that_prints_a_count_or_finds_none_says_so_once(world, place, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-2
    answer = ok(world.tessr(lacking(world, place), *argv))
    assert names.notices(answer) == names.noticed(names.COUNTED, names.EXPLAIN), answer
    assert names.COUNTED in answer.err.splitlines(), answer.err


@NOWHERE
@pytest.mark.parametrize("argv", [("brief", "Keel"), ("brief", "REC-1"), ("check",), names.STATUS], ids=" ".join)
def test_a_text_that_prints_no_count_says_nothing(world, place, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = ok(world.tessr(lacking(world, place), *argv))
    assert names.notices(answer) == [] and names.numbers(answer.out + answer.err) == set(), answer


@NOWHERE
@pytest.mark.parametrize("verb", ["brief", "resolve"])
def test_a_number_that_no_row_reaches_is_refused_never_said_unallocated(world, place, verb):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = world.tessr(lacking(world, place), verb, "WORD-2")
    assert names.refused(answer, way_out(place, f"tessr {verb} WORD-2")), answer


@NOWHERE
def test_check_lists_the_ledger_it_lacks(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = ok(world.tessr(lacking(world, place), "check", "--json")).json()
    assert (answer["errors"], answer.get("missing")) == ([], names.MISSING), answer


@NOWHERE
def test_each_answer_of_the_door_lists_the_ledger_it_lacks(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-22.2.5
    me = lacking(world, place)
    traced = Traced(world)
    with traced.count() as fetched:
        door = Mcp(world, me)
        said = {tool: door.data(tool, arguments) for tool, arguments in (
            ("find", {"registry": "words", "words": "Keel"}), ("list", {"registry": "words"}),
            ("brief", {"address": "Keel"}), ("resolve", {"address": "WORD-1"}), ("cites", {"address": "WORD-1"}),
            ("citers", {"address": "WORD-1"}), ("kinds", {}), ("check", {}))}
        above = [(tool, {"address": "WORD-2"}, "words", way_out(place, f"tessr {read} WORD-2"))
                 for tool, read in (("brief", "brief"), ("resolve", "resolve"), ("cites", "brief"), ("citers", "brief"))]
        assert refusals(door, above) == {}
        assert door.close() == 0
    assert {tool: answer for tool, answer in said.items() if answer.get("missing") != names.MISSING} == {}
    rows = {row["registry"]: (row["counter"], row["highest"]) for row in said["kinds"]["registries"]}
    assert rows["words"] == (None, "WORD-1") and said["brief"]["node"]["address"] == "WORD-1", said
    assert fetched == [1 if place == "fork" else 0], fetched


def whole_hint(world, me) -> dict:
    deadline = time.monotonic() + WAIT_SECONDS
    while (hinted := ok(world.tessr(me, "system", "hint", names.TEXT, "--json")).json())["partial"]:
        assert time.monotonic() < deadline, hinted
        time.sleep(0.05)
    return hinted


@NOWHERE
def test_the_whole_hint_lists_the_ledger_and_its_note_prints_no_number(world, place):
    # refs: AC-draft-636865-1, AC-559, ADR-23.2.6
    me = lacking(world, place)
    if place == "fork":
        ok(world.tessr(me, "system", "fetch"))
    hinted = whole_hint(world, me)
    assert [item["address"] for item in hinted["items"]] == ["REC-1", "WORD-1"], hinted
    assert (hinted.get("missing_ledgers"), hinted["missing"]) == (names.MISSING, []), hinted
    note = ok(world.tessr(me, "system", "hint", names.TEXT))
    assert "Keel" in note.out and names.numbers(note.out) == set() and names.notices(note) == [], note


# -- each number says that it is a count --------------------------------------------------------------------------------

def answers(world, me) -> dict[str, dict]:
    """Every JSON answer that holds the number of `Keel`, from a shell and through the door, the whole hint included."""
    number = ok(world.tessr(me, "brief", "Keel", "--json")).json()["node"]["address"]
    said = {" ".join(argv): ok(world.tessr(me, *argv, "--json")).json() for argv in (
        ("find", "words", "Keel"), ("find", "--every-registry", "Keel"), names.STATUS, ("brief", "Keel"),
        ("brief", "REC-1"), ("resolve", number))}
    door = Mcp(world, me)
    for tool, arguments in (("find", {"registry": "words", "words": "Keel"}), ("list", {"registry": "words"}),
                            ("brief", {"address": "Keel"}), ("brief", {"address": "REC-1"}),
                            ("cites", {"address": "REC-1"}), ("citers", {"address": number}),
                            ("resolve", {"address": number}), ("kinds", {})):
        said[f"the door's {tool} {arguments}"] = door.data(tool, arguments)
    assert door.close() == 0
    said["hint"] = whole_hint(world, me)
    return said


@NOWHERE
def test_each_object_that_holds_a_count_says_so_and_no_other_does(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = lacking(world, place)
    if place == "fork":
        ok(world.tessr(me, "system", "fetch"))
    said = {read: names.misstated(answer) for read, answer in answers(world, me).items()}
    assert {read: wrong for read, (held, wrong) in said.items() if wrong or not held} == {}


def test_with_the_ledger_no_answer_calls_its_numbers_uncertain(world):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = names.clone_of(world, "pulled")
    ok(world.tessr(me, "system", "fetch"))
    said = {read: names.misstated(answer, counted=False) for read, answer in answers(world, me).items()}
    assert {read: wrong for read, (held, wrong) in said.items() if wrong or not held} == {}


@pytest.mark.parametrize("argv", [("find", "words", "Keel"), ("brief", "Keel"), ("resolve", "WORD-1")], ids=" ".join)
def test_on_a_branch_whose_declaration_has_not_landed_each_number_says_that_it_is_a_count(world, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = ok(world.tessr(names.clone_of(world, "unlanded"), *argv, "--json")).json()
    held, wrong = names.misstated(answer)
    assert held > 0 and wrong == [], wrong


# -- a declaration that has not landed ---------------------------------------------------------------------------------

@pytest.mark.parametrize("argv", [("find", "words", "Keel"), ("resolve", "WORD-1")], ids=" ".join)
def test_on_a_branch_whose_declaration_has_not_landed_a_read_counts_and_says_so(world, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-1.2
    me = names.clone_of(world, "unlanded")
    answer = ok(world.tessr(me, *argv))
    assert names.numbers(answer.out) == {"WORD-1"}, answer.out
    assert names.notices(answer) == names.noticed(names.COUNTED, names.UNLANDED), answer
    assert ok(world.tessr(me, *argv, "--json")).json().get("missing") == names.MISSING


def test_on_that_branch_check_passes_with_no_notice_and_lists_nothing(world):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-1.2
    me = names.clone_of(world, "unlanded")
    shown = ok(world.tessr(me, "check"))
    assert names.notices(shown) == [] and "missing" not in ok(world.tessr(me, "check", "--json")).json(), shown


# -- no file --------------------------------------------------------------------------------------------------------------

def standing(world, place: str):
    if place == "offline":
        return names.offline(world)
    if place == "unlanded":
        return names.clone_of(world, "unlanded")
    me = lacking(world, place)
    if place == "fork":
        ok(world.tessr(me, "system", "fetch"))
    return me


def export(world, me, *tree: str):
    policy, file = world.root / "views.toml", world.root / "records.kb.zip"
    write_lf(policy, VIEW)
    result = world.tessr(me, "kb", "export", "records", "--policy", str(policy), "--out", str(file), *tree)
    return result, sorted(path.name for path in world.root.glob("records.kb*"))


@pytest.mark.parametrize("place", names.NO_FILE)
def test_no_graph_and_no_export_is_written_from_a_count(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-1.2, KBG-1.6.3
    me = standing(world, place)
    graph = world.tessr(me, "system", "graph")
    coded = world.tessr(me, "system", "graph", "--json")
    exported, written = export(world, me, *(("--tree", "HEAD") if place == "unlanded" else ()))
    assert names.refused(graph, names.NO_FILE[place]), graph
    assert coded.code == 2 and coded.json().get("error", {}).get("code") == "E-CHECK-LEDGER", coded.out[:300]
    assert names.refused(exported, names.NO_FILE[place]) and written == [], (exported, written)


def test_with_the_ledger_offline_the_same_view_and_the_graph_are_written(world):
    # refs: AC-draft-636865-1, KBG-1.6.3
    me = names.clone_of(world, "never-moved")
    ok(world.tessr(me, "system", "fetch"))
    cut_off(world, me)
    assert "WORD-2" in ok(world.tessr(me, "system", "graph", "--json")).out
    exported, written = export(world, me)
    assert ok(exported) and written == ["records.kb.manifest.json", "records.kb.zip"], written
