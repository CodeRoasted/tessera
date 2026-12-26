"""A clone that no fetch gives the Ledger of the Global registry: a fork, whose remote answers without it, a second clone
of a repository in Local mode, and a branch whose declaration has not landed. A read answers from the rows, `Keel` being
`WORD-1`, and says that it only counts them; a file is refused, since it outlives the notice."""

from __future__ import annotations

import time

import pytest

from support import countednames as names
from support.mcp import Mcp
from support.unfetched import FETCH, Traced, cut_off, land, ok, or_start, refusals
from support.world import WAIT_SECONDS, write_lf
from tessr.citations.suggestions import candidates
from tessr.engine.service import Service

NOWHERE = pytest.mark.parametrize("place", ["fork", "local"])
VIEW = 'schema = 1\n\n[views.records]\ninclude = ["adr"]\ndangling = "remove"\n'
"""A view that shows no name."""


def lacking(world, place: str):
    if place == "local":
        return names.clone_of(world, "local")
    return names.without_ledger_on_the_remote(world, names.clone_of(world, "pulled"))


VALIDATED = "these numbers validates the draft: tessr draft stop --plan"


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
@pytest.mark.parametrize("argv", [("find", "words", "Keel"), ("find", "words", "--n", "2"), ("resolve", "WORD-1"),
                                  ("brief", "WORD-1"), ("brief", "WORD-1", "--short"),
                                  ("brief", "WORD-1", "--list", "cited-by"), ("brief", "WORD-1", "--list", "cites")],
                         ids=" ".join)
def test_a_text_that_prints_a_count_or_finds_none_says_so_once(world, place, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-2
    answer = ok(world.tessr(lacking(world, place), *argv))
    assert names.notices(answer) == names.noticed(names.COUNTED, names.EXPLAIN), answer
    assert names.COUNTED in answer.err.splitlines(), answer.err


@NOWHERE
@pytest.mark.parametrize("argv", [("brief", "Keel"), ("brief", "REC-1"), ("check",)], ids=" ".join)
def test_a_text_that_prints_no_count_says_nothing(world, place, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = ok(world.tessr(lacking(world, place), *argv))
    assert names.notices(answer) == [] and names.numbers(answer.out + answer.err) == set(), answer


COUNTED_STATUS = "counter none (no ledger: its numbers here only count the rows)"


@pytest.mark.parametrize("place", ["fork", "local", "unlanded"])
def test_the_status_of_the_registry_says_that_its_numbers_only_count_and_lists_none(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = names.clone_of(world, "unlanded") if place == "unlanded" else lacking(world, place)
    shown = ok(world.tessr(me, *names.STATUS))
    assert COUNTED_STATUS in shown.out and names.numbers(shown.out) == set() and names.notices(shown) == [], shown


@NOWHERE
@pytest.mark.parametrize("verb", ["brief", "resolve"])
def test_a_number_that_no_row_reaches_is_refused_never_said_unallocated(world, place, verb):
    # refs: AC-draft-636865-1, ADR-23.2.6
    answer = world.tessr(lacking(world, place), verb, "WORD-2")
    assert names.refused(answer, way_out(place, f"tessr {verb} WORD-2")) and "Keel" not in answer.err, answer


@NOWHERE
def test_a_suggestion_of_a_name_says_that_its_number_is_a_count(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    error = world.tessr(lacking(world, place), "brief", "Keal", "--json").json()["error"]
    assert [(item["address"], item["name"], item.get("uncertain")) for item in error["suggestions"]] == [
        ("WORD-1", "Keel", ["WORD-1"])], error


@pytest.mark.parametrize("argument, code", [("WORD-2", "E-RESOLVE-UNKNOWN"), ("WORD-01", "E-RESOLVE-ADDRESS")])
def test_a_suggestion_for_a_number_that_only_counts_names_none(world, argument, code):
    # refs: ADR-23.2.6
    """Asked of the one function of every "did you mean": the reads refuse such a number before they come to it."""
    graph = Service(names.clone_of(world, "local"))._graph(None)
    said = [(item["address"], item["title"], item.get("name"), item.get("uncertain"))
            for item in candidates(graph, argument, code)]
    assert said == [("WORD-1", None, None, ["WORD-1"])], said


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


def whole_hint(world, me, text: str = names.TEXT) -> dict:
    deadline = time.monotonic() + WAIT_SECONDS
    while (hinted := ok(world.tessr(me, "system", "hint", text, "--json")).json())["partial"]:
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


@NOWHERE
def test_the_hint_of_a_number_names_nothing(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-559
    me = lacking(world, place)
    if place == "fork":
        ok(world.tessr(me, "system", "fetch"))
    hinted = whole_hint(world, me, "What does WORD-1 say?")
    assert hinted["items"] == [], hinted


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


@pytest.mark.parametrize("by", ["shell", "door"])
@pytest.mark.parametrize("place", ["offline", "fork", "local", "unlanded"])
def test_the_projection_that_check_lists_says_that_its_number_is_a_count(world, place, by):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = {"offline": lambda: names.offline(world), "unlanded": lambda: names.clone_of(world, "unlanded")}.get(
        place, lambda: lacking(world, place))()
    if by == "shell":
        answer = ok(world.tessr(me, "check", "--json")).json()
    else:
        door = Mcp(world, me)
        answer = door.data("check", {})
        assert door.close() == 0
    assert names.misstated(answer["projected"]) == (1, []), answer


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

@pytest.mark.parametrize("argv", [("find", "words", "Keel"), ("resolve", "WORD-1"), ("brief", "WORD-1"),
                                  ("brief", "WORD-1", "--short"), ("brief", "WORD-1", "--list", "cited-by"),
                                  ("brief", "WORD-1", "--list", "cites")], ids=" ".join)
def test_on_a_branch_whose_declaration_has_not_landed_a_read_counts_and_says_so(world, argv):
    # refs: AC-draft-636865-1, ADR-23.2.6, ADR-1.2
    me = names.clone_of(world, "unlanded")
    answer = ok(world.tessr(me, *argv))
    assert "WORD-1" in names.numbers(answer.out) or "--list" in argv and "node: Keel" in answer.out, answer.out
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


@pytest.mark.parametrize("place, by", [("offline", "line"), ("fork", "line"), ("local", "line"), ("offline", "policy")])
def test_in_a_tree_that_drafts_the_second_way_out_is_the_validation(world, place, by):
    # refs: AC-draft-636865-1, ADR-23.2.6
    if by == "line":
        me = standing(world, place)
        world.git(me, "checkout", "-q", "-b", "drafting")
        ok(world.tessr(me, "draft", "start"))
    else:
        me = names.clone_of(world, "pulled")
        names.edited(me, lambda text: text + '\n[policy]\ndraft = "all"\n', names.CONFIG)
        land(world, me, "every act is drafted")
        cut_off(world, me)
    asked = {("system", "graph"): names.NO_FILE[place], ("brief", "WORD-2"): way_out(place, "tessr brief WORD-2")}
    for argv, following in asked.items():
        drafted = following.replace("these numbers: tessr setup converge", VALIDATED)
        assert names.refused(answer := world.tessr(me, *argv), drafted), (answer, drafted)


@pytest.mark.parametrize("act, in_reach", [("graph", True), ("export", True), ("graph", False), ("export", False),
                                           ("check", False)], ids=lambda value: value if isinstance(value, str)
                         else "fork" if value else "fresh-offline")
def test_with_no_ledger_at_all_the_refusal_of_the_names_alone_names_both_ways_out(world, in_reach, act):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-323, KBG-1.6.3
    ways = {"adr": FETCH, "words": or_start(FETCH)}
    me = names.without_a_ledger(world, in_reach)
    if act == "export":
        result, written = export(world, me)
        assert written == [], written
    else:
        argv = ("system", "graph") if act == "graph" else ("check",)
        result = world.tessr(me, *argv)
        answer = world.tessr(me, *argv, "--json").json()
        told = answer["errors"] if act == "check" else answer["error"]
        assert [(error["code"], error["location"], error["next"]) for error in told] == [
            ("E-CHECK-LEDGER", f"refs/tessera/alloc/{key}", way) for key, way in ways.items()], answer
    lines = result.err.rstrip("\n").splitlines()
    assert result.code == 2 and [line.split(": ")[2] for line in lines[::2]] == [
        f"refs/tessera/alloc/{key}" for key in ways], result
    assert lines[1::2] == [f"  next: {way}" for way in ways.values()], result


def test_with_the_ledger_offline_the_same_view_and_the_graph_are_written(world):
    # refs: AC-draft-636865-1, KBG-1.6.3
    me = names.clone_of(world, "never-moved")
    ok(world.tessr(me, "system", "fetch"))
    cut_off(world, me)
    assert "WORD-2" in ok(world.tessr(me, "system", "graph", "--json")).out
    exported, written = export(world, me)
    assert ok(exported) and written == ["records.kb.manifest.json", "records.kb.zip"], written
