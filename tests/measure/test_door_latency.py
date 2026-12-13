"""The MCP door's latency instrument (tools/measure/door_latency.py, UGD-6) times only calls the door answers: every
call it makes passes the tool's input schema, checked before the fixture is built, and answers on the AC-78 fixture
without an error. A call the schema refuses stops the instrument before any row, naming the call; a subject the
fixture no longer declares fails the second test. The instrument is a measurement script, not a module of the package,
so it is loaded from its path."""

from __future__ import annotations

import importlib.util
import json
import os

import pytest

from support.brief import brief_repo
from support.mcp import Mcp, declare_mcp
from support.world import REPO

INSTRUMENT = REPO / "tools" / "measure" / "door_latency.py"


def load_instrument():
    spec = importlib.util.spec_from_file_location("door_latency", INSTRUMENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


door_latency = load_instrument()


@pytest.mark.reads_repository
def test_every_call_the_instrument_times_passes_the_tools_schema():
    assert door_latency.schema_refusals() == [], door_latency.schema_refusals()


@pytest.mark.reads_repository
def test_a_call_the_schema_refuses_stops_the_instrument_before_any_row_naming_it(monkeypatch):
    monkeypatch.setattr(door_latency, "VERBS", [*door_latency.VERBS, ("brief", {"term": "Ledger"})])
    monkeypatch.setattr("sys.argv", ["door_latency.py", "--runs", "1", "--settle", "0"])
    refused = door_latency.schema_refusals()
    assert len(refused) == 1 and refused[0].startswith('brief {"term": "Ledger"}: '), refused
    assert "E-CLI-USAGE" in refused[0] and "brief.term" in refused[0], refused
    with pytest.raises(SystemExit) as stopped:
        door_latency.main()
    assert str(stopped.value) == "a call the tool's schema refuses, no row timed:\n" + refused[0], stopped.value


@pytest.mark.reads_repository
def test_every_call_the_instrument_times_answers_its_subject_on_the_fixture(world):
    """Each verb answered without an error on the fixture the instrument builds, and `brief`'s subject read as the
    declared name the fixture binds to `LEX-3`: a subject the fixture stops declaring fails here, not in a night run."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    try:
        for name, arguments in (*door_latency.VERBS, door_latency.FIRST_CALL):
            result = session.tool(name, arguments)
            assert not result.get("isError"), f"{name} {arguments}: {result['content'][0]['text']}"
            if name == "brief":
                answer = json.loads(result["content"][0]["text"])
                assert answer["resolved"]["address"] == "LEX-3", (name, arguments, answer["resolved"])
    finally:
        assert session.close() == 0


@pytest.mark.reads_repository
def test_the_admission_row_admits_on_the_fixture(world):
    """The admission row calls the door's own admission, in this process: a door whose admission is renamed or
    refuses fails here, where a night run would stop at its last row."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    saved = dict(os.environ)
    try:
        row = door_latency.admission(world, repo, 2)
    finally:
        os.environ.clear()
        os.environ.update(saved)
    assert len(row["ms"]) == 2 and all(sample > 0 for sample in row["ms"]), row
