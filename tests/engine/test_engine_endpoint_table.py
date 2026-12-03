"""The engine's endpoint table (UG-21.1): one row per method and path, its class and the doors that may call it, read by
the doors' gate, by `Engine.routes` and by `wire.is_read`, the one predicate that says how a request runs.

Each property is read where it is decided, with no engine process: the table's own refusals when it is built, the gate
of an `Engine` whose service runs nothing, and the dispatch of an engine whose three ways of running a request are
replaced by a record of which it took. The doors' allowlists are written out in `support.endpoints` as AC-100 and
AC-204 state them, a second producer beside the table."""

from __future__ import annotations

from collections import Counter
from typing import Any

import pytest

from support.endpoints import HINT_ROWS, MCP_ROWS, UNSERVED, WRONG_METHOD
from support.serving import STUB_CLONE
from tessr.engine.engine import Engine, Progress
from tessr.foundation import wire
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import EFFECT, ENDPOINTS, HINT_DOOR, MCP_DOOR, PLAN, READ, Endpoint

ROWS = [(row.method, row.path) for row in ENDPOINTS]
DOORS = {MCP_DOOR: ("E-MCP-READONLY", MCP_ROWS), HINT_DOOR: ("E-HINT-READONLY", HINT_ROWS)}
BODIES = ({"plan": True}, {"plan": False}, {"plan": True, "staged_if_policy": True},
          {"plan": True, "staged_if_policy": False})
"""A plan, an act, a plan that asks for the staged act, and a plan that says it does not: the bodies whose class
differs on a plan row."""


def probes() -> list[tuple[str, str]]:
    """Every row, every row's path under each method, and a path no row declares under each method."""
    paths = sorted({path for _, path in ROWS} | {UNSERVED[1]})
    return sorted(set(ROWS) | {(method, path) for path in paths for method in ("GET", "POST", "PUT", "DELETE")})


class _AnyService:
    """Every member a handler names, none of them run."""

    def __getattr__(self, name: str):
        return lambda *args, **kwargs: {}


class _Open(Engine):
    """An engine whose MCP door is open and admits every client: its gate's read-only rule alone is judged."""

    def door_closed(self) -> bool:
        return False

    def _admitted(self, client: str):
        return None


class _Recorded(Engine):
    """The engine's own dispatch, its ways of running a request replaced by a record of which it took: a read on the
    request's thread, the engine's state among them, answered from its memory; the serial queue, a foreign scope fetch
    following it beside the queue included (`Then`); the door switch."""

    def read(self, job, progress):
        return "read"

    def recalled(self, job, progress):
        return "read"

    def submit(self, job, progress):
        return "queue"

    def submit_then(self, then, progress):
        return "queue"

    def switch(self, job, progress):
        return "switch"


def engine(cls: type[Engine]) -> Engine:
    return cls(_AnyService(), "t" * 64, "6b" * 32, STUB_CLONE, 600.0)


# -- the table ----------------------------------------------------------------------------------------------------------

def test_the_table_declares_each_method_and_path_once_and_opens_read_rows_alone_to_a_door():
    assert [key for key, count in Counter(ROWS).items() if count > 1] == [], ROWS
    assert {row.cls for row in ENDPOINTS} == {READ, PLAN, EFFECT}, ENDPOINTS
    assert [row for row in ENDPOINTS if row.doors and row.cls != READ] == [], "a door names a plan or an effect row"
    assert [(row.method, row.path) for row in wire.door_rows(MCP_DOOR)] == list(MCP_ROWS), "AC-100's eleven rows"
    assert [(row.method, row.path) for row in wire.door_rows(HINT_DOOR)] == list(HINT_ROWS), "AC-204's one row"


@pytest.mark.parametrize("rows, refused", [
    ((Endpoint("GET", "/a", READ), Endpoint("GET", "/a", EFFECT)), "GET /a twice"),
    ((Endpoint("POST", "/b", PLAN, frozenset({MCP_DOOR})),), "a door calls read rows alone"),
    ((Endpoint("POST", "/c", EFFECT, frozenset({HINT_DOOR})),), "a door calls read rows alone"),
    ((Endpoint("POST", "/d", "write"),), "of class 'write'"),
], ids=["duplicate", "door-on-plan", "door-on-effect", "unknown-class"])
def test_a_table_breaking_a_rule_refuses_to_build(rows, refused):
    with pytest.raises(ValueError) as error:
        wire._table(rows)
    assert refused in str(error.value), error.value


def test_the_engine_routes_exactly_the_tables_rows():
    probe = engine(Engine)
    routed = [key for key in probes() if probe.routes(*key)]
    assert routed == sorted(ROWS), sorted(set(routed) ^ set(ROWS))


# -- the doors ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("door", sorted(DOORS))
def test_a_door_refuses_every_request_but_its_rows_naming_them_in_the_tables_order(door):
    code, allowed = DOORS[door]
    gate = engine(_Open)
    named = ", ".join(f"{method} {path}" for method, path in allowed)
    refused = []
    for method, path in [*probes(), WRONG_METHOD[door]]:
        try:
            gate.gate(method, path, door, "c")
        except TesseraError as error:
            diagnostic = error.diagnostics[0]
            assert (diagnostic.code, diagnostic.location, diagnostic.expected, diagnostic.found) == (
                code, path, named, f"{method} {path}"), diagnostic
            refused.append((method, path))
        else:
            assert (method, path) in allowed, f"{door} let {method} {path} through"
    assert sorted(set(probes()) - set(refused)) == sorted(allowed), "the door refused one of its own rows"


# -- one predicate ------------------------------------------------------------------------------------------------------

def classed(row: Endpoint, body: dict[str, Any]) -> bool:
    """UG-21.1's classes, written out here: a read row is a read; a plan row is a read when its `plan` is true and its
    `staged_if_policy` is not true; an effect row never is."""
    if row.cls == PLAN:
        return body["plan"] is True and body.get("staged_if_policy") is not True
    return row.cls == READ


@pytest.mark.parametrize("body", BODIES, ids=["plan", "act", "plan-staged-if-policy", "plan-not-staged"])
def test_a_request_runs_as_a_read_exactly_when_is_read_says_so(body: dict[str, Any]):
    """`wire.is_read` decides what a client sends again after a lost answer, as UG-21.1 classes each row; the engine
    runs a request on the request's thread as a read by the same predicate, never by a second one of its own."""
    assert {(row.method, row.path): wire.is_read(row.method, row.path, dict(body)) for row in ENDPOINTS} == {
        (row.method, row.path): classed(row, body) for row in ENDPOINTS}
    assert not wire.is_read(*UNSERVED, dict(body)), "a method and path the table does not declare is never a read"
    dispatch = engine(_Recorded)
    ways = {(method, path): dispatch.dispatch(method, path, dict(body), Progress("probe"), None, None)
            for method, path in ROWS}
    disagree = {key: way for key, way in ways.items() if (way == "read") != wire.is_read(*key, dict(body))}
    assert disagree == {}, disagree
    assert {way for way in ways.values()} >= {"read", "queue"}, ways


# -- the engine state (AC-269) ------------------------------------------------------------------------------------------

ENGINE_STATE = ("GET", "/v1/engine")


def test_ac269_the_engine_state_is_a_read_no_door_may_call():
    """`GET /v1/engine` is a row of the table, a read, named by no door: so the test above, which judges every row,
    judges it, and this one says it is there to be judged."""
    rows = {(row.method, row.path): row for row in ENDPOINTS}
    assert ENGINE_STATE in rows, sorted(rows)
    assert (rows[ENGINE_STATE].cls, rows[ENGINE_STATE].doors) == (READ, frozenset()), rows[ENGINE_STATE]
    assert wire.is_read(*ENGINE_STATE, None), "the client sends it again after a lost answer, as every read"
    assert ENGINE_STATE not in MCP_ROWS + HINT_ROWS, "AC-100 and AC-204 name no such row"


@pytest.mark.parametrize("door", sorted(DOORS))
def test_ac269_a_door_asking_for_the_engine_state_is_refused_as_a_row_it_may_not_call(door):
    code, allowed = DOORS[door]
    with pytest.raises(TesseraError) as refused:
        engine(_Open).gate(*ENGINE_STATE, door, "c")
    diagnostic = refused.value.diagnostics[0]
    assert (diagnostic.code, diagnostic.location, diagnostic.expected, diagnostic.found) == (
        code, "/v1/engine", ", ".join(f"{method} {path}" for method, path in allowed), "GET /v1/engine"), diagnostic
