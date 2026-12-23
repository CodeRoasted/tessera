"""The MCP door's `find` by words, ranked (ADR-36.2.10): it answers what the command prints for each query of the ranked
search's criteria, and its schema and description say how words are read and ranked."""

from __future__ import annotations

import json

import pytest

from support.finding import ADR, find, finding_repo, refusal
from support.mcp import Mcp, declare_mcp
from support.rankedrepo import SENTENCE, TEN_WORDS, fixture_tree, generated, queries, written

TEXTS = [
    "How does the engine's idle-time work?", "Ledger, ledger. LEDGER", "I can't", '"Read  cache" ledger', 'say "never',
    'C++ "C++"', f"see {ADR}-3, or (docs/adr) --max-results 3", "\u2018idle\u2019 \u00abétat\u00bb\u2026", "read\u00a0cache",
    "cache ledger zebra", "zebra quagga", "zebra", "sign", f"{ADR}-3", "10", "索引", TEN_WORDS, SENTENCE,
    *queries("door", fixture_tree(generated(5)), 20)]
"""The texts of the ranked search's criteria, and twenty drawn from a generated repository."""
OPTIONS = [{}, {"registry": "adr"}, {"all": True}, {"registry": "adr", "section": ["Decision"]},
           {"order": "address", "max_results": 100, "list": True}, {"registry": "adr", "plan": True}]
ARGV = {"registry": lambda value: [value], "all": lambda _: ["--all"], "section": lambda value: ["--section", *value],
        "order": lambda value: ["--order", value], "max_results": lambda value: ["--max-results", str(value)],
        "list": lambda _: ["--list"], "plan": lambda _: ["--plan"]}


def argv(options: dict) -> list[str]:
    said = [word for name, value in options.items() for word in ARGV[name](value)]
    return said if "registry" in options else ["--every-registry", *said]


@pytest.fixture
def served(world):
    repo = finding_repo(world)
    declare_mcp(world, repo, max_calls_per_minute=6000)
    door = Mcp(world, repo)
    yield repo, door
    assert door.close() == 0


def test_the_door_answers_what_the_command_prints_for_each_query_of_words(world):
    # refs: AC-draft-5a42b7-4
    repo = written(world, generated(5))
    declare_mcp(world, repo, max_calls_per_minute=6000)
    door = Mcp(world, repo)
    partial = 0
    for at, text in enumerate(TEXTS):
        options = OPTIONS[at % len(OPTIONS)]
        printed = find(world, repo, *argv(options), "--", text)
        assert printed.code == 0, f"{options} {text!r}: {printed.out}"
        said = door.tool("find", {**options, "words": text})["content"][0]["text"]
        assert said + "\n" == printed.out, f"{options} {text!r}"
        partial += "partial" in json.loads(said)
    assert partial > 5, "the premise: some answers are partial"
    assert door.close() == 0


def test_words_are_one_text_however_the_door_is_given_them(served):
    # refs: AC-draft-5a42b7-1, AC-draft-5a42b7-4
    """A phrase stands between the double quotes of the text alone: an item of an array is none."""
    _, door = served
    forms = ["read cache", ["read", "cache"], ["read cache"], "  read\tcache ", "read\u00a0cache", ["read", "", "cache"]]
    answers = [door.data("find", {"registry": "adr", "words": words}) for words in forms]
    assert len(answers[0]["hits"]) > 6 and all(answer == answers[0] for answer in answers[1:]), \
        [len(answer["hits"]) for answer in answers]
    phrase = door.data("find", {"registry": "adr", "words": '"cache key"'})
    assert [hit["address"] for hit in phrase["hits"]] == [f"{ADR}-2.2", f"{ADR}-3.2"], phrase["stages"]


@pytest.mark.parametrize("nothing", [{}, {"words": ""}, {"words": []}], ids=["absent", "empty-string", "empty-array"])
def test_no_word_asked_is_a_query_with_no_word(world, served, nothing):
    # refs: AC-draft-5a42b7-4
    """Green control: a client may send an empty string for an input it does not use."""
    repo, door = served
    said = door.tool("find", {"registry": "adr", **nothing})
    assert not said.get("isError") and said["content"][0]["text"] + "\n" == find(world, repo, "adr").out, said
    every = door.tool("find", nothing)
    assert every.get("isError") and "error[E-FIND-REGISTRY]" in every["content"][0]["text"], every


@pytest.mark.parametrize("words", [[""], "?", ["?"], "a", '""'], ids=["an-empty-item", "punctuation", "in-an-array",
                                                                     "a-letter", "an-empty-phrase"])
def test_a_text_with_no_word_is_refused_as_the_command_refuses_it(world, served, words):
    # refs: AC-draft-5a42b7-4
    repo, door = served
    refused = door.tool("find", {"registry": "adr", "words": words})
    assert refused.get("isError") and "error[E-FIND-QUERY]" in refused["content"][0]["text"], refused
    error = refusal(world, repo, "adr", "--", *([words] if isinstance(words, str) else words))
    assert error["next"] in refused["content"][0]["text"] and "single letter" in error["next"], (error, refused)


def test_an_apostrophe_refuses_nothing(served):
    # refs: AC-draft-5a42b7-4
    _, door = served
    row = door.data("find", {"words": "what doesn't the hint say"})["stages"][-1]
    assert sorted(row["per_word"]) == ["doesn", "hint", "say", "the", "what"], row


def test_the_schema_and_the_description_say_how_words_are_read_and_ranked(served):
    # refs: AC-draft-5a42b7-4
    _, door = served
    tool, = [tool for tool in door.call("tools/list", {})["result"]["tools"] if tool["name"] == "find"]
    properties = tool["inputSchema"]["properties"]
    assert properties.get("all", {}).get("type") == "boolean" and "any" not in properties, sorted(properties)
    assert "double quotes" in properties["words"]["description"] and "phrase" in properties["words"]["description"]
    said = tool["description"]
    wanted = [("every word", "first"), ("rar",), ("length",), ("lacks",), ("all",), ("begins",), ("stem",),
              ("double quotes", "phrase")]
    at = 0
    for words in wanted:
        for word in words:
            at = said.find(word, at)
            assert at >= 0, f"the description does not say {word!r} after what comes before it: {said}"
    assert "substring" not in said, said


def test_the_former_property_any_is_outside_the_schema(served):
    # refs: AC-draft-5a42b7-4
    _, door = served
    refused = door.tool("find", {"registry": "adr", "words": ["cache"], "any": True})
    assert refused.get("isError") and "error[E-CLI-USAGE]: find.any" in refused["content"][0]["text"], refused
