"""Offline, in a clone that lacks the Ledger of the Global registry: a read that needs a name's number is refused, never
answered with a count of the rows, however the declaration reached the clone; what needs none answers."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.mcp import Mcp
from support.unfetched import FETCH, cut_off, ok, refusals

STATES = pytest.mark.parametrize("state", ["pulled", "merged", "early", "unstarted"])


@STATES
def test_offline_every_read_in_a_shell_is_refused(world, state):
    # refs: AC-draft-636865-1, ADR-22.2.5, ADR-23.2.6
    me = names.offline(world, state)
    said = {read: world.tessr(me, *argv) for read, (argv, _) in names.SHELL.items()}
    assert {read: answer for read, answer in said.items() if not names.refused(answer, names.SHELL[read][1])} == {}
    coded = {read: world.tessr(me, *argv, "--json") for read, (argv, _) in names.SHELL.items()}
    assert {read: (answer.code, answer.json().get("error", {}).get("code")) for read, answer in coded.items()} == \
        dict.fromkeys(names.SHELL, (2, "E-CHECK-LEDGER"))


@STATES
def test_offline_every_read_through_the_door_is_refused(world, state):
    # refs: AC-draft-636865-1, ADR-22.2.5
    door = Mcp(world, names.offline(world, state))
    assert refusals(door, [(tool, arguments, "words", following) for tool, arguments, following in names.DOOR.values()]) == {}
    assert door.close() == 0


@STATES
def test_offline_status_and_kinds_give_no_number(world, state):
    # refs: AC-draft-636865-1, ADR-22.2.5
    me = names.offline(world, state)
    shown = ok(world.tessr(me, *names.STATUS))
    assert "counter unknown (ledgers not fetched)" in shown.out and names.numbers(shown.out) == set(), shown.out
    door = Mcp(world, me)
    rows = {row["registry"]: (row["counter"], row["highest"]) for row in door.data("kinds", {})["registries"]}
    assert door.close() == 0
    assert rows == {"adr": (1, "REC-1"), "words": (None, None)}


@STATES
def test_offline_the_hint_is_unfetched_and_names_the_address_alone(world, state):
    # refs: AC-draft-636865-1, AC-559, ADR-22.2.4
    me = names.offline(world, state)
    hinted = ok(world.tessr(me, "system", "hint", names.TEXT, "--json")).json()
    assert (hinted["partial_reason"], [item["address"] for item in hinted["items"]]) == ("unfetched", ["REC-1"]), hinted
    assert "missing_ledgers" not in hinted, hinted


def test_offline_what_needs_no_name_answers_and_a_brief_lists_the_ledger_it_lacks(world):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = names.offline(world)
    assert "REC-1 " in ok(world.tessr(me, "find", "adr")).out
    text = ok(world.tessr(me, "brief", "REC-1"))
    assert "The Keel holds." in text.out and names.numbers(text.out) == set() and names.notices(text) == [], text
    assert ok(world.tessr(me, "brief", "REC-1", "--json")).json().get("missing") == names.MISSING


def test_offline_the_plan_of_an_adoption_says_that_it_counts(world):
    # refs: AC-draft-636865-1, ADR-23.2.6, AC-2
    me = names.offline(world)
    assert names.notices(world.tessr(me, "adopt", names.LEXICON, "--plan")) == names.noticed(names.COUNTED, FETCH)


def test_offline_the_ledger_of_the_names_missing_changes_nothing_for_another_registry(world, monkeypatch):
    # refs: AC-draft-636865-1, ADR-22.2.5
    """`specs`, declared since, with no Ledger and no number; the twin declares no `[global]`."""
    answers = {}
    for state in ("specs", "specs-alone"):
        with monkeypatch.context() as patch:
            patch.setattr(world, "root", world.root / state)
            world.root.mkdir()
            me = names.offline(world, state)
            answer = ok(world.tessr(me, "find", "specs", "--json")).json()
        answers[state] = {key: answer.get(key) for key in ("hits", "stages", "total", "registry", "missing")}
    assert answers["specs"] == answers["specs-alone"] and answers["specs"]["missing"] is None, answers


@pytest.mark.parametrize("graph", [("system", "graph"), ("system", "graph", "--json")], ids=["text", "json"])
def test_with_the_ledger_offline_every_read_answers(world, graph):
    # refs: AC-draft-636865-1
    """The control: the same reads, offline, once the clone fetched."""
    me = names.clone_of(world, "pulled")
    ok(world.tessr(me, "system", "fetch"))
    cut_off(world, me)
    for argv, _ in names.SHELL.values():
        assert "Keel" in ok(world.tessr(me, *argv)).out or argv[0] == "resolve", argv
    ok(world.tessr(me, *graph))
