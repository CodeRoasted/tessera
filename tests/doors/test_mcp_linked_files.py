"""The MCP door over a configuration that is a link, wherever it leads: it gives the refusal, and nothing of the target."""

from __future__ import annotations

import pytest

from support.landedrepo import CONFIG
from support.linked import IGNORED, TARGETS, Clone, stranger, way_out
from support.mcp import Mcp
from support.world import SYMLINKS

pytestmark = SYMLINKS

TOOLS = (("check", {}), ("brief", {"address": "DEC-1"}))


def refused_and_silent(clone: Clone, door: Mcp, answers: list[str]) -> None:
    clone.said.append(f"the door: {b''.join(door.transcript).decode()}{door.errors.whole().decode()}")
    assert (clone.holding(), clone.reads()) == ([], []), answers
    for text in answers:
        assert "E-ENGINE-UNREACHABLE" in text, text
        assert way_out(CONFIG) in text, text


@pytest.mark.parametrize("kind", [*TARGETS, IGNORED])
def test_an_open_mcp_door_refuses_once_a_branch_brings_the_link(world, kind):
    # refs: AC-draft-32c1f8-12, AC-draft-5a18af-1
    clone = stranger(world)
    door = Mcp(world, clone.path)
    assert [door.tool(*tool).get("isError", False) for tool in TOOLS] == [False, False]
    if kind == IGNORED:
        clone.keep(kind)
    clone.link(CONFIG, clone.target(kind))
    answers = [door.tool(*tool) for tool in TOOLS]
    door.close()
    assert all(answer.get("isError") for answer in answers), answers
    refused_and_silent(clone, door, [answer["content"][0]["text"] for answer in answers])


@pytest.mark.parametrize("kind", [*TARGETS, IGNORED])
def test_an_mcp_door_started_over_the_link_refuses(world, kind):
    # refs: AC-draft-32c1f8-12, AC-draft-5a18af-1
    clone = stranger(world)
    if kind == IGNORED:
        clone.keep(kind)
    clone.link(CONFIG, clone.target(kind))
    clone.commit()
    door = Mcp(world, clone.path)
    if "error" in door.initialized:
        answers = [door.initialized["error"]["message"]]
    else:
        answers = [door.tool(*tool)["content"][0]["text"] for tool in TOOLS]
    door.close()
    refused_and_silent(clone, door, answers)
