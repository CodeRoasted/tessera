"""What the MCP door answers when it is closed under a running request, in a clone that never fetched its ledgers, and
to an argument no tool can read (ADR-12.2, ADR-22.2.5)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from support.installed import decision, installed, land, ok
from support.mcp import Mcp, declare_mcp
from support.world import WAIT_SECONDS, shortened_client_waits, write_lf


def fresh_clone(world) -> Path:
    """A clone made by `git clone` alone, which holds no ledger, of a remote where DEC-1 is granted and the door
    admits the client."""
    repo, remote = installed(world)
    decision(world, repo, "Secret merger", "## Buy the rival")
    decision(world, repo, "Follow-up", "After DEC-1.")
    declare_mcp(world, repo, commit=False)
    land(world, repo, "Two decisions, and the door")
    return world.clone(remote, "hosted")


def held_fetches(world, clone: Path) -> tuple[Path, Path]:
    """The clone's fetches held: a file that stands once one was asked for, and one whose creation lets them end."""
    asked, go = world.root / "asked", world.root / "go"
    program = world.root / "held-upload-pack"
    write_lf(program, f'#!/bin/sh\n: > "{asked.as_posix()}"\nuntil [ -e "{go.as_posix()}" ]; do sleep 0.05; done\n'
                      'exec git-upload-pack "$@"\n')
    program.chmod(0o755)
    world.git(clone, "config", "remote.origin.uploadpack", program.as_posix())
    return asked, go


def until_asked(asked: Path) -> None:
    """Returns once the door has asked for its clone's fetch."""
    deadline = time.monotonic() + WAIT_SECONDS
    while not asked.exists():
        assert time.monotonic() < deadline, "the door's first read asked for no fetch"
        time.sleep(0.02)


def test_a_request_running_when_the_door_closes_is_refused_even_where_its_answer_is_a_refusal(world):
    # refs: AC-99, ADR-12.2
    clone = fresh_clone(world)
    asked, go = held_fetches(world, clone)
    door = Mcp(world, clone)
    door.post(7, "tools/call", {"name": "brief", "arguments": {"address": "DEC-1.buy-the-rivals"}})
    until_asked(asked)
    ok(world, clone, "system", "mcp", "close")
    write_lf(go, "")
    text = door.reply(7)["result"]["content"][0]["text"]
    assert "E-MCP-CLOSED" in text and "rival" not in text, f"sent once the door was closed: {text}"


HELD_SECONDS = 1.0
"""How long the fetch is held once asked for: long enough for a read that waits for nothing to answer, and well under
the 5 s the session's fetch has."""

FIRST = {
    "brief": ({"address": "DEC-1"}, lambda answer: answer["node"]["title"] == "Secret merger"),
    "resolve": ({"address": "DEC-1"}, lambda answer: answer["state"] == "bound"),
    "check": ({}, lambda answer: answer["errors"] == []),
    "list": ({"registry": "adr"}, lambda answer: "DEC-1" in json.dumps(answer)),
    "cites": ({"address": "DEC-2"}, lambda answer: "DEC-1" in json.dumps(answer)),
    "citers": ({"address": "DEC-1"}, lambda answer: "DEC-2" in json.dumps(answer)),
    "find": ({"registry": "adr", "words": ["merger"]}, lambda answer: "DEC-1" in json.dumps(answer)),
    "kinds": ({}, lambda answer: [row["counter"] for row in answer["registries"]] == [2]),
    "hint": ({"text": "see DEC-1"}, lambda answer: [item["address"] for item in answer["items"]] == ["DEC-1"]),
}


@pytest.mark.parametrize("tool", FIRST)
def test_a_first_read_in_a_clone_that_never_fetched_answers_from_the_ledgers(world, tool):
    # refs: AC-560, ADR-12.2, ADR-22.2.5
    arguments, whole = FIRST[tool]
    clone = fresh_clone(world)
    asked, go = held_fetches(world, clone)
    door = Mcp(world, clone)
    door.post(7, "tools/call", {"name": tool, "arguments": arguments})
    until_asked(asked)
    time.sleep(HELD_SECONDS)
    write_lf(go, "")
    result = door.reply(7)["result"]
    text = result["content"][0]["text"]
    assert not result.get("isError") and whole(json.loads(text)), f"{tool} answered before the ledgers came: {text}"


HALF = "\ud83d"
"""The first half of an emoji, what a host that cuts a text at a UTF-16 unit leaves."""


@pytest.mark.parametrize("tool, arguments", [
    ("brief", {"address": HALF}), ("resolve", {"address": HALF}), ("list", {"registry": HALF}),
    ("find", {"registry": "adr" + HALF, "words": ["merger"]})], ids=["brief", "resolve", "list", "find"])
def test_half_an_emoji_in_an_argument_is_refused_and_never_called_an_engine_that_is_down(world, tool, arguments):
    # refs: ADR-12.2
    repo, _ = installed(world)
    declare_mcp(world, repo, commit=False)
    land(world, repo, "The door")
    door = Mcp(world, repo, env=shortened_client_waits(world.root / "short-waits", 2.0))
    door.data("kinds", {})
    reply = door.call("tools/call", {"name": tool, "arguments": arguments})
    text = json.dumps(reply)
    assert "error" in reply or reply["result"].get("isError"), text
    assert "E-ENGINE-" not in text, f"the engine is alive, and the argument is what is wrong: {text}"


@pytest.mark.parametrize("name", [[], {}], ids=["a-list", "an-object"])
def test_a_tool_name_that_is_no_text_is_refused_and_the_door_keeps_serving(world, name):
    # refs: ADR-12.2
    repo, _ = installed(world)
    declare_mcp(world, repo, commit=False)
    land(world, repo, "The door")
    door = Mcp(world, repo)
    reply = door.call("tools/call", {"name": name, "arguments": {}})
    assert "error" in reply or reply["result"].get("isError"), reply
    assert door.data("kinds", {})["registries"], "the door serves the next call"


@pytest.mark.parametrize("block", ["cited_by", "cites", "outside_policy"])
def test_every_page_of_a_brief_names_the_entry_of_its_node(world, block):
    # refs: ADR-12.2
    repo, _ = installed(world)
    declare_mcp(world, repo, commit=False)
    decision(world, repo, "One", "## Part one")
    land(world, repo, "A decision, and the door")
    page = Mcp(world, repo).data("brief", {"address": "DEC-1.part-one", "list": block})
    assert page["node"]["address"] == "DEC-1.part-one" and page["node"].get("entry") == "DEC-1", page["node"]
