"""The MCP door's `find` tool in a clone (ADR-36.2.10): it answers the bytes `tessr find --json` prints (AC-499),
refuses as the command does (AC-497), reads `words` as an array or as one string, and is bounded by the door's own
bounds as well (AC-504)."""

from __future__ import annotations

import json

import pytest

from support.finding import ADR, find, finding_repo, grown_repo
from support.mcp import Mcp, declare_mcp, engine_post
from tessr.doors.mcp import FIND_DESCRIPTION, TOOLS

QUERIES = [
    ({"registry": "adr", "words": ["cache", "ledger"]}, ("adr", "cache", "ledger")),
    ({"registry": "adr", "words": ["cache", "zebra"], "any": True, "order": "address", "max_results": 4},
     ("adr", "cache", "zebra", "--any", "--order", "address", "--max-results", "4")),
    ({"registry": "ADR", "n": "2..9", "section": ["Decision"], "where": ["Status != superseded"], "words": ["cache"]},
     ("ADR", "--n", "2..9", "--section", "Decision", "--where", "Status != superseded", "cache")),
    ({"registry": "adr", "title": "^key", "depth": "0..1", "kind": ["entry", "heading"], "list": True},
     ("adr", "--title", "^key", "--depth", "0..1", "--kind", "entry", "--kind", "heading", "--list")),
    ({"registry": "adr", "heading": "^decision", "regex": r"\bkey\b", "offset": 1},
     ("adr", "--heading", "^decision", "--regex", r"\bkey\b", "--offset", "1")),
    ({"registry": "rulings", "where": ["Date >= 2026-01-01", "!Informs"], "tree": "HEAD"},
     ("rulings", "--where", "Date >= 2026-01-01", "--where", "!Informs", "--tree", "HEAD")),
    ({"registry": "adr", "plan": True}, ("adr", "--plan")),
    ({"plan": True}, ("--plan",)),
    ({"registry": "notes", "words": ["needle"]}, ("notes", "needle")),
    ({"words": ["cache"]}, ("--every-registry", "cache")),
    ({"words": ["cache"], "order": "address", "max_results": 100}, ("--every-registry", "cache", "--order", "address",
                                                                    "--max-results", "100")),
]


def served(world):
    repo = finding_repo(world)
    declare_mcp(world, repo)
    return repo, Mcp(world, repo)


@pytest.mark.parametrize("arguments,argv", QUERIES, ids=[" ".join(argv) for _, argv in QUERIES])
def test_ac499_the_find_tool_answers_the_bytes_the_command_line_prints(world, arguments, argv):
    repo, door = served(world)
    printed = find(world, repo, *argv)
    assert printed.code == 0, printed.out + printed.err
    result = door.tool("find", arguments)
    assert not result.get("isError"), result
    assert result["content"][0]["text"].encode("utf-8") + b"\n" == printed.out.encode("utf-8"), \
        f"the tool's one text item is the canonical JSON `tessr find {' '.join(argv)} --json` prints"
    assert door.close() == 0


def test_the_find_tool_takes_the_least_offset_and_max_results_its_schema_allows(world):
    # refs: AC-499
    """`offset` 0 and `max_results` 1, each its schema's minimum, are answered as the command line answers them."""
    repo, door = served(world)
    printed = find(world, repo, "adr", "cache", "--offset", "0", "--max-results", "1")
    assert printed.code == 0, printed.out + printed.err
    result = door.tool("find", {"registry": "adr", "words": ["cache"], "offset": 0, "max_results": 1})
    assert not result.get("isError"), result
    assert result["content"][0]["text"].encode("utf-8") + b"\n" == printed.out.encode("utf-8"), result
    assert door.close() == 0


def test_ac499_words_are_an_array_of_strings_or_one_string_split_as_a_shell_splits_words(world):
    _, door = served(world)
    listed = door.tool("find", {"registry": "adr", "words": ["cache", "ledger"]})["content"][0]["text"]
    assert door.tool("find", {"registry": "adr", "words": "cache ledger"})["content"][0]["text"] == listed
    assert door.tool("find", {"registry": "adr", "words": "  cache\tledger "})["content"][0]["text"] == listed
    phrase = door.data("find", {"registry": "adr", "words": '"cache key" digest'})
    assert phrase == door.data("find", {"registry": "adr", "words": ["cache key", "digest"]})
    assert [hit["address"] for hit in phrase["hits"]] == [f"{ADR}-3.2"] and phrase["hits"][0]["matched"] == \
        ["cache key", "digest"]
    unclosed = door.tool("find", {"registry": "adr", "words": '"cache key'})
    assert unclosed.get("isError") and "error[E-FIND-QUERY]" in unclosed["content"][0]["text"], unclosed
    assert door.close() == 0


REFUSED = [({"registry": "adr", "where": ["Phase = done"]}, "E-FIND-FIELD", "Status (enum: proposed, accepted, superseded)"),
           ({"registry": "adr", "where": ["status = accepted"]}, "E-FIND-FIELD", "write the name as declared: Status"),
           ({"registry": "adr", "where": ["Status = done"]}, "E-FIND-VALUE", "proposed, accepted, superseded"),
           ({"registry": "adr", "where": ["Status > accepted"]}, "E-FIND-OP", "=, !=, in"),
           ({"registry": "adr", "where": ["Status is accepted"]}, "E-FIND-WHERE", "<name> <operator> <value>"),
           ({"registry": "adr", "section": ["7"]}, "E-FIND-SECTION", '"1 Context", "2 Decision"'),
           ({"registry": "glossary", "depth": "0"}, "E-FIND-SECTION", "a row is one node"),
           ({"registry": "docs/adr"}, "E-FIND-REGISTRY", "grep"),
           ({}, "E-FIND-REGISTRY", "adr (ADR), glossary (GLO), notes (NOTE), rulings (RULE)"),
           ({"where": ["state = active"], "words": ["cache"]}, "E-FIND-REGISTRY",
            "adr (ADR), glossary (GLO), notes (NOTE), rulings (RULE)"),
           ({"registry": "adr", "regex": "(a"}, "E-FIND-PATTERN", "write the pattern with literals"),
           ({"registry": "adr", "words": ["cache"], "max_results": 101}, "E-FIND-RANGE", "from 1 to 100")]


def test_ac497_the_find_tool_refuses_as_the_command_does_with_the_code_and_the_next_line(world):
    repo, door = served(world)
    for arguments, code, named in REFUSED:
        result = door.tool("find", arguments)
        text = result["content"][0]["text"]
        assert result.get("isError") is True and f"error[{code}]" in text, (arguments, result)
        next_line = next(line for line in text.splitlines() if line.strip().startswith("next:"))
        assert named in next_line, f"{arguments}: the next line names {named!r}: {next_line!r}"
    for predicate in ("Status", "!Status", "state = active", "superseded-by"):
        accepted = door.tool("find", {"registry": "adr", "where": [predicate], "list": True})
        assert not accepted.get("isError"), (predicate, accepted)
    assert door.close() == 0


@pytest.mark.parametrize("arguments,named", [
    ({"registry": "adr", "kind": ["paragraph"]}, "find.kind"), ({"registry": "adr", "section": "2"}, "find.section"),
    ({"registry": "adr", "words": [1]}, "find.words"), ({"registry": "adr", "words": 7}, "find.words"),
    ({"registry": "adr", "order": "score"}, "find.order"), ({"registry": "adr", "max_results": 0}, "find.max_results"),
    ({"registry": "adr", "max_bytes": 2000}, "find.max_bytes"), ({"registry": ""}, "find.registry"),
    ({"registry": "adr", "plan": "yes"}, "find.plan"), ({"registry": "adr", "follow": "cites"}, "find.follow")])
def test_ac497_an_input_outside_the_find_tool_s_schema_is_refused_by_the_door(world, arguments, named):
    _, door = served(world)
    refused = door.tool("find", arguments)
    assert refused.get("isError") and f"error[E-CLI-USAGE]: {named}" in refused["content"][0]["text"], refused
    assert door.close() == 0


def test_ac499_the_find_tool_is_listed_after_kinds_with_the_inputs_of_the_command(world):
    _, door = served(world)
    tools = door.call("tools/list", {})["result"]["tools"]
    names = [tool["name"] for tool in tools]
    assert names.index("find") == names.index("kinds") + 1, names
    tool = tools[names.index("find")]
    assert tool == TOOLS[names.index("find")] and tool["description"] == FIND_DESCRIPTION
    assert tool["annotations"] == {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                                   "openWorldHint": False}
    schema = tool["inputSchema"]
    assert sorted(schema["properties"]) == sorted([
        "registry", "n", "title", "section", "heading", "depth", "kind", "where", "words", "regex", "any", "plan",
        "list", "order", "offset", "max_results", "tree"]) and schema["required"] == []
    assert schema["properties"]["words"]["type"] == ["array", "string"]
    said = [tool["description"].index(text) for text in (
        "one registry a call", "four stages", "as a substring", "no registry search every registry",
        "needs one registry", "plan true and no registry", "is refused", "A hit carries its place, its registry",
        "grep")]
    assert said == sorted(said), "the description says, in this order, what ADR-36.2.10 lists"
    assert tool["description"].startswith("Search every registry by words, or one registry a call by what it "
                                          "declares; ") and \
        tool["description"].endswith(" are not searched: use grep for them."), tool["description"]
    assert '"sign" finds "signs" and "signing", while "signing" does not find "signs"' in tool["description"]
    assert schema["properties"]["registry"]["description"] == (
        "a declared registry, by its key or its prefix; none with words or regex searches every registry, and none "
        "with plan lists every registry")
    assert door.close() == 0


def test_ac504_through_the_door_a_query_is_bounded_by_the_door_s_own_bounds_as_well(world):
    repo = grown_repo(world)
    declare_mcp(world, repo, max_results=5)
    door = Mcp(world, repo)
    asked = {"registry": "adr", "words": ["cache"], "order": "address", "max_results": 50}
    found = door.data("find", asked)
    assert len(found["hits"]) == 5 and found["bounds"]["max_results"] == 5, "no more results than the door's 5"
    assert found["bounds"]["truncated"] == [{"field": "hits", "total": 150, "offset": 0, "returned": 5,
                                             "next_offset": 5}]
    assert door.close() == 0
    declare_mcp(world, repo, max_bytes=4096)
    door = Mcp(world, repo)
    text = door.tool("find", asked)["content"][0]["text"]
    found = json.loads(text)
    content = {key: value for key, value in found.items() if key not in ("coordinate", "fetched", "knowledge_base",
                                                                         "across", "clone")}
    size = len(json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    assert 0 < len(found["hits"]) < 50 and size <= 4096, \
        f"the last hits are left out until the answer less its stamp fits the door's 4 096 bytes: " \
        f"{len(found['hits'])} hits, {size} bytes"
    record = found["bounds"]["truncated"][0]
    assert record == {"field": "hits", "total": 150, "offset": 0, "returned": len(found["hits"]),
                      "next_offset": len(found["hits"])}, record
    wider = door.data("find", {**asked, "max_results": len(found["hits"]) + 1, "list": True})
    assert len(wider["hits"]) == len(found["hits"]) + 1, "one more hit fits without its text, so the bytes cut it"
    hits, offset = [], 0
    while offset is not None:
        page = door.data("find", {"registry": "adr", "words": ["cache"], "order": "address", "offset": offset,
                                  "list": True, "n": "5"})
        hits += page["hits"]
        records = [item for item in page["bounds"]["truncated"] if "cap" not in item]
        offset = records[0]["next_offset"] if records else None
    assert [hit["n"] for hit in hits] == list(range(1, 21)), "reading on with next_offset returns every hit once"
    assert door.close() == 0


def test_ac499_the_door_sends_one_request_a_call_and_no_other_door_is_served(world):
    repo = finding_repo(world)
    declare_mcp(world, repo)
    body = {"registry": "adr", "words": ["cache"], "tree": "worktree", "bounds": {"max_results": 100, "max_bytes": 65536}}
    status, raw = engine_post(world, repo, "POST", "/v1/find", body)
    assert status == 200 and json.loads(raw)["registry"]["key"] == "adr", raw
    door = Mcp(world, repo)
    assert door.tool("find", {"registry": "adr", "words": ["cache"]})["content"][0]["text"].encode("utf-8") == \
        raw.rstrip(b"\n")
    assert door.close() == 0
    status, raw = engine_post(world, repo, "GET", "/v1/find", None)
    assert status != 200, raw
    for wrong in ({"max_results": 100}, {"max_results": 0, "max_bytes": 65536}, "none"):
        status, raw = engine_post(world, repo, "POST", "/v1/find", {**body, "bounds": wrong})
        assert json.loads(raw)["error"]["code"] == "E-CLI-USAGE", raw
