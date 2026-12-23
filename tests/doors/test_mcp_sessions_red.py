"""What generated sessions of the MCP door found (`tests/doors/fuzz_mcp.py`): one failing test per defect, each naming
the promise it holds the door to. Each is red on the build it was written on."""

from __future__ import annotations

import json
import time

import pytest

from support.mcp import LEGACY, MODERN, MODERN_META, Mcp, declare_mcp
from support.world import local_repo_with

DOCUMENTS = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nCites DEC-2.\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nText.\n"}


def served(world, files=None, era=LEGACY, registries=None, **bounds):
    repo = local_repo_with(world, files or DOCUMENTS, adopt=("docs/dec",),
                           **({"registries": registries} if registries else {}))
    declare_mcp(world, repo, **bounds)
    return Mcp(world, repo, era=era)


def answers(door: Mcp, body: bytes, seconds: float = 10) -> dict:
    """The next message after the line `body`, within `seconds`; the test fails when the door exits or says nothing."""
    door.proc.stdin.write(body + b"\n")
    door.proc.stdin.flush()
    message = door.incoming.get(timeout=seconds) if not _silent(door, seconds) else "nothing"
    assert message is not None, f"the door exited {door.proc.wait(timeout=10)}: {door.errors.whole().decode()[-300:]}"
    assert message != "nothing", f"the door wrote nothing within {seconds} s and still runs: {door.proc.poll() is None}"
    return message


def _silent(door: Mcp, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while door.incoming.empty() and time.monotonic() < deadline:
        time.sleep(0.02)
    return door.incoming.empty()


def call(name, arguments, era=LEGACY) -> bytes:
    meta = {"_meta": MODERN_META} if era == MODERN else {}
    return json.dumps({"jsonrpc": "2.0", "id": 77, "method": "tools/call",
                       "params": {"name": name, "arguments": arguments, **meta}}).encode()


@pytest.mark.parametrize("era", [LEGACY, MODERN])
@pytest.mark.parametrize("name", [["resolve"], {"a": 1}], ids=["a list", "an object"])
def test_a_tool_name_that_is_no_string_is_an_unknown_tool(world, name, era):
    """UGD-6.3.2: an unknown tool is JSON-RPC error `-32602`. The door exits 1 on a TypeError instead."""
    door = served(world, era=era)
    assert answers(door, call(name, {}, era))["error"]["code"] == -32602


def test_a_message_nested_too_deep_is_answered_and_the_next_one_read(world):
    """UGD-6.2: a line of input the door cannot read is answered `-32700` or `-32600`, and the door reads the next
    line. The reader's thread dies of a RecursionError instead: the door runs on and answers nothing more."""
    door = served(world)
    depth = 100_000
    try:
        refused = answers(door, b'{"jsonrpc":"2.0","id":77,"method":"tools/call","params":{"name":"kinds","arguments":'
                          + b"[" * depth + b"]" * depth + b"}}")
        assert "error" in refused or refused["result"].get("isError"), refused
        assert door.data("resolve", {"address": "DEC-1"})["address"] == "DEC-1"
    finally:
        door.proc.kill()  # its reader gone, the door does not end when its input does


@pytest.mark.parametrize("body, expected", [
    (call("\ud800", {}), -32602), (call("kinds", {"\ud800": 1}), "E-CLI-USAGE"),
    (b'{"jsonrpc":"2.0","id":77,"method":"\\ud800"}', -32601)], ids=["tool", "property", "method"])
def test_a_lone_surrogate_the_door_echoes_is_refused(world, body, expected):
    """UGD-6.3.2 and UGD-6.6.2: an unknown tool is `-32602`, an input failing its schema a result `E-CLI-USAGE`, an
    unserved method `-32601`. JSON may write a lone surrogate (`"\\ud800"`); the door exits 1 on a UnicodeEncodeError
    as it writes the refusal that echoes it."""
    answer = answers(served(world), body)
    if isinstance(expected, int):
        assert answer["error"]["code"] == expected, answer
    else:
        assert expected in answer["result"]["content"][0]["text"], answer


def test_a_lone_surrogate_in_an_address_is_refused_as_an_address(world):
    """UG-20.1 and UGD-6.3.2: a refusal by the engine says what is wrong. The engine dies of a UnicodeEncodeError
    writing its refusal, the door asks again for 30 s, then answers `E-ENGINE-UNREACHABLE` of an engine that serves."""
    door = served(world)
    began = time.monotonic()
    text = door.tool("resolve", {"address": "\ud800"})["content"][0]["text"]
    took = time.monotonic() - began
    assert "error[E-RESOLVE-ADDRESS]" in text and took < 10, f"{took:.1f} s: {text}"


@pytest.mark.parametrize("tool", ["resolve", "brief", "check", "list", "find"])
def test_a_tree_holding_a_nul_is_refused_as_no_revision(world, tool):
    """UGD-6.3.1: `tree` is `"default"`, `"worktree"`, `"staged"` or a revision; any other is refused `E-CLI-USAGE`, as
    `"no-such"` is. A NUL in it is answered `E-ENGINE-INTERNAL`, a defect of the engine by its own words."""
    door = served(world)
    arguments = {"resolve": {"address": "DEC-1"}, "brief": {"address": "DEC-1"}, "check": {}}.get(tool, {"registry": "dec"})
    text = door.tool(tool, {**arguments, "tree": "HEAD\0"})["content"][0]["text"]
    assert "error[E-CLI-USAGE]" in text, text[:400]


@pytest.mark.parametrize("tool, arguments, field", [("list", {"registry": "dec"}, "entries"),
                                                    ("cites", {"address": "DEC-1"}, "cites")])
def test_a_list_holding_an_item_over_max_bytes_is_read_to_its_end(world, tool, arguments, field):
    """UG-6.4: an answer that was cut gives the offset at which to go on; UGD-6.4.4: a client calls again with
    `next_offset` to read the rest. An item longer than `max_bytes` is answered `returned` 0 and `next_offset` the
    offset asked, for ever; `find` refuses `E-MCP-BOUND` there, since "a reader that follows it would never end"
    (`citations/find.py`, `fitted`)."""
    door = served(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nCites DEC-2 and DEC-3.\n",
                          "docs/dec/DEC-2.md": f"# DEC-2 — {'long ' * 900}\n\nText.\n",
                          "docs/dec/DEC-3.md": "# DEC-3 — Three\n\nText.\n"}, max_bytes=4096)
    offset, read = 0, []
    while True:
        result = door.tool(tool, {**arguments, "offset": offset})
        if result.get("isError"):
            assert "E-MCP-BOUND" in result["content"][0]["text"], result
            return
        answered = json.loads(result["content"][0]["text"])
        read += answered[field]
        if not answered["bounds"]["truncated"]:
            break
        record = answered["bounds"]["truncated"][0]
        assert record["next_offset"] > offset, f"the list never ends: {record}"
        offset = record["next_offset"]
    assert "DEC-3" in [item["address"] for item in read], read


CITED_FROM = """\
schema = 15

[project]
name = "policy"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.dec.shape]
cited_from = ["dec"]
"""


def test_the_citers_a_brief_cut_are_read_on_from_its_own_record(world):
    """The `brief` tool's `list`: "a truncation record's field", and its `offset`: "a truncation record's next_offset"
    (`doors/mcp.py`; UGD-6.4.4). The brief's record of `cited_by` counts every citer, those outside the Cite-from
    policy included, where `list` `cited_by` holds those within it: read on by the record, citers are lost."""
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nDEC-1.\n",
             "docs/dec/DEC-3.md": "# DEC-3 — Three\n\nDEC-1.\n", "a.md": "DEC-1.\n", "b.md": "DEC-1.\n"}
    door = served(world, files, registries=CITED_FROM, max_results=2)
    first = door.data("brief", {"address": "DEC-1"})
    read = [item for group in first["cited_by"] for item in group["citers"]]
    record = next(one for one in first["bounds"]["truncated"] if one["field"] == "cited_by")
    total = record["total"]
    while record is not None and record["next_offset"] is not None:
        page = door.data("brief", {"address": "DEC-1", "list": record["field"], "offset": record["next_offset"]})
        read += page["cited_by"]
        record = next((one for one in page["bounds"]["truncated"] if one["field"] == "cited_by"), None)
    assert total == 4 and sorted(item["path"] for item in read) == \
        ["a.md", "b.md", "docs/dec/DEC-2.md", "docs/dec/DEC-3.md"], (total, read)


def test_a_check_beside_much_debt_still_gives_its_verdict(world):
    """UG-6.4: `check` answers the verdict on a tree, every answer "bounded, by default at 100 items and 48,000 bytes",
    a cut one saying where to go on; UG-2.2: debt never blocks. The findings of debt are in the answer and in no
    bounded field (UGD-6.4.1 names `errors` alone), so with 300 of them no `check` of a clean tree answers: each is
    refused `E-MCP-BOUND`, whose `next:` asks for a smaller answer that no argument gives."""
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n",
             "old.md": "".join(f"cites DEC-{number}\n\n" for number in range(100, 400))}
    door = served(world, files, registries=CITED_FROM + '\n[citations]\ndebt = ["old.md"]\n')
    answered = door.tool("check", {})
    assert not answered.get("isError"), answered["content"][0]["text"]
