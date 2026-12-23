"""The marks of a partial match in an answer of `tessr find` (ADR-36.2.6): the words each hit holds and lacks, the row of
stage 4, `partial`, `next`, and what a query with no word keeps."""

from __future__ import annotations

import json
import shlex

import pytest

from support.finding import (ADR, NOTE_PATHS, RULE, RULINGS, addresses, answer, counts, documents, finding_repo,
                             fixture_parts, grown_repo)
from support.ranked import Word, holds
from support.rankedrepo import places
from support.world import FIXTURES, write_lf

THREE = ("cache", "ledger", "zebra")
RECORDED = FIXTURES / "find/no-word.json"
"""The answers of the build before the ranked search to queries that ask no word, their stamps left out: each query's
arguments, its JSON answer and its text."""


def test_each_hit_names_the_words_it_holds_and_those_it_lacks(world):
    # refs: AC-draft-5a42b7-3
    """Each word is looked for in the lines of the hit's own file by the reference's rule."""
    repo = finding_repo(world)
    hits = answer(world, repo, "adr", "--max-results", "100", *THREE)["hits"]
    for hit in hits:
        held = (repo / hit["path"]).read_text("utf-8").split("\n")[hit["lines"][0] - 1:hit["lines"][1]]
        holding = [word for word in THREE if holds(Word(word), "\n".join(held))]
        assert (hit["matched"], hit["missing"]) == (holding, [word for word in THREE if word not in holding]), hit
    assert {len(hit["matched"]) for hit in hits} == {1, 2}, "the premise: hits of one word and of two"


def partial_of(payload: dict) -> dict:
    """The answer's `partial`, which the test wants there."""
    assert "partial" in payload, f"the answer says of no partial match: {sorted(payload)}"
    return payload["partial"]


def hit_lines(text: str) -> list[str]:
    """The line of each hit of a text output: a number, two spaces, an Address."""
    return [line for line in text.splitlines() if line.partition("  ")[0].isdigit() and " · depth " in line]


def test_the_text_says_what_a_hit_of_several_words_holds_on_its_line(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    three = hit_lines(world.tessr(repo, "find", "adr", *THREE).out)
    assert any(line.endswith(" · holds 2 of 3, without zebra") for line in three), three
    assert any(line.endswith(" · holds 1 of 3, without ledger, zebra") for line in three), three
    assert all(" · holds " in line for line in three), three
    two = hit_lines(world.tessr(repo, "find", "adr", "cache", "ledger").out)
    assert two[0].endswith(" · holds all 2 words"), two
    one = hit_lines(world.tessr(repo, "find", "adr", "ledger").out)
    assert one and not any("holds" in line for line in one), one
    phrase = hit_lines(world.tessr(repo, "find", "adr", 'ledger "zebra crossing" quagga').out)
    assert phrase[0].endswith(' · holds 1 of 3, without "zebra crossing", quagga'), phrase


def test_the_row_of_the_words_counts_any_every_and_each(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    held = [[word for word in THREE if holds(Word(word), text)] for part in fixture_parts()["adr"]
            for _, _, text in part["passages"]]
    wanted = {"any_word": sum(map(bool, held)), "per_word": {word: sum(word in item for item in held) for word in THREE}}
    row = answer(world, repo, "adr", *THREE)["stages"][-1]
    assert "every_word" in row, f"the row counts no whole match: {row}"
    assert (row["any_word"], row["every_word"], row["per_word"], row["passages"], row["filter"]) == (
        wanted["any_word"], 0, wanted["per_word"], wanted["any_word"], "cache ledger zebra"), row
    both = sum(item == ["cache", "ledger"] for item in held)
    row = answer(world, repo, "adr", "--all", "cache", "ledger")["stages"][-1]
    assert (row["any_word"], row["every_word"], row["passages"], row["filter"]) == (
        wanted["any_word"], both, both, "cache ledger --all"), row
    printed = world.tessr(repo, "find", "adr", *THREE).out.splitlines()[2]
    said, _, words = printed.rpartition("any word ")[2].partition("; ")
    assert said == f"{wanted['any_word']}, every word 0", printed
    assert sorted(words.split(", ")) == sorted(f"{word} {count}" for word, count in wanted["per_word"].items()), printed


def test_the_row_s_entries_and_parts_are_those_of_the_passages_kept(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    keeping = [{**part, "passages": [passage for passage in part["passages"] if any(
        holds(Word(word), passage[2]) for word in THREE)]} for part in fixture_parts()["adr"]]
    row = answer(world, repo, "adr", *THREE)["stages"][-1]
    assert {name: row[name] for name in ("entries", "parts", "passages")} == counts(
        [part for part in keeping if part["passages"]])


PHRASED = '"C++" cache "read cache"'


def test_a_phrase_is_named_bare_in_json_and_between_double_quotes_in_what_is_asked_again(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "so a cache\n\nso C++ in a read cache\n")
    words = ["C++", "cache", "read cache"]
    found = answer(world, repo, "notes", "--n", "2", "--", PHRASED)
    row = found["stages"][-1]
    assert sorted(row["per_word"]) == sorted(words) and '"C++"' in row["filter"] and '"read cache"' in row["filter"], row
    assert [(hit["matched"], hit["missing"]) for hit in found["hits"]] == [(words, []), (["cache"], ["C++", "read cache"])]
    again = answer(world, repo, "notes", "--n", "2", "--", row["filter"])
    assert places(again["hits"]) == places(found["hits"]) and again["stages"][-1] == row, "the filter reads the same"
    assert '"read cache" 1' in world.tessr(repo, "find", "notes", "--n", "2", "--", PHRASED).out


def run_as_printed(world, repo, said: str) -> dict:
    """The answer of the command a `next` names, given to a shell's reading as it is printed."""
    command = shlex.split(said[said.index("tessr find"):])
    return answer(world, repo, *command[2:])


def test_each_next_run_as_printed_reads_the_same_words(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    passage = "so C++ in a read cache"
    write_lf(repo / RULINGS, documents()[RULINGS].replace("The cache survives a rename.", "\n\n".join([passage] * 5)))
    cap = next((item for item in answer(world, repo, "rulings", "--", PHRASED)["bounds"]["truncated"] if "cap" in item), None)
    assert cap is not None, "five passages of one entry hold the three words, and the cap held none back"
    rest = run_as_printed(world, repo, cap["next"])
    assert sorted(rest["stages"][-1]["per_word"]) == ["C++", "cache", "read cache"], cap
    assert addresses(rest) == [f"{RULE}-2"] * 5, "every passage the cap held back is reached"
    narrow = answer(world, repo, "adr", "--all", "--", PHRASED)
    wide = run_as_printed(world, repo, narrow["next"])
    assert sorted(wide["stages"][-1]["per_word"]) == ["C++", "cache", "read cache"] and wide["hits"], narrow["next"]


# -- partial ---------------------------------------------------------------------------------------------------------------

def test_partial_says_that_no_passage_searched_holds_every_word(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    assert partial_of(answer(world, repo, "adr", *THREE)) == {"words": 3, "best": 2, "held_by_none": ["zebra"]}
    assert "partial" not in answer(world, repo, "adr", "cache", "ledger"), "a passage holds both"
    assert "partial" not in answer(world, repo, "adr", "ledger")
    one = answer(world, repo, "adr", "ledger", "zebra")
    assert partial_of(one) == {"words": 2, "best": 1, "held_by_none": ["zebra"]} and len(one["hits"]) > 1, one
    assert partial_of(answer(world, repo, "adr", "zebra")) == {"words": 1, "best": 0, "held_by_none": ["zebra"]}


@pytest.mark.parametrize("operands,said,hits", [
    (THREE, "none of the passages searched holds all 3 words: the best holds 2; held by none: zebra", True),
    (("expires", "digest"), "none of the passages searched holds all 2 words: the best holds 1", True),
    (("zebra", "quagga"), "none of the passages searched holds any of the 2 words: zebra, quagga", False),
    (("zebra",), "none of the passages searched holds zebra", False),
    (('"zebra crossing"',), 'none of the passages searched holds "zebra crossing"', False)],
    ids=["some-held-by-none", "each-held-by-one", "none-of-several", "one-word", "one-phrase"])
def test_the_text_says_it_between_the_rows_and_the_first_hit(world, operands, said, hits):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    printed = world.tessr(repo, "find", "adr", "--", *operands)
    assert printed.code == 0, printed.err
    lines = printed.out.splitlines()
    assert lines[3] == said and lines[2].startswith("4 "), lines[:5]
    assert bool(hit_lines(printed.out)) is hits and (not hits or lines[4].startswith("1  ")), lines[:5]


def test_a_word_held_elsewhere_is_said_to_be_held_by_none_of_the_passages_searched(world):
    # refs: AC-draft-5a42b7-3
    """In another Registry, outside the section asked, and under a filter that keeps no passage."""
    repo = finding_repo(world)
    write_lf(repo / RULINGS, documents()[RULINGS].replace("The cache survives a rename.", "The quill survives a rename."))
    assert partial_of(answer(world, repo, "adr", "cache", "quill"))["held_by_none"] == ["quill"]
    assert partial_of(answer(world, repo, "--every-registry", "cache", "quill"))["held_by_none"] == []
    outside = answer(world, repo, "adr", "--section", "Context", "cache", "expires")
    assert partial_of(outside) == {"words": 2, "best": 1, "held_by_none": ["expires"]}, partial_of(outside)
    nothing = answer(world, repo, "adr", "--n", "400..", "cache", "ledger")
    assert partial_of(nothing) == {"words": 2, "best": 0, "held_by_none": ["cache", "ledger"]} and nothing["hits"] == []


def test_a_next_stands_with_all_alone_where_a_passage_holds_one_word_and_none_every_one(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    narrow = answer(world, repo, "adr", "--all", "cache", "zebra")
    assert narrow["hits"] == [] and partial_of(narrow)["best"] == 1, narrow
    command = shlex.split(narrow["next"][narrow["next"].index("tessr find"):])
    assert "--all" not in command and command[:3] == ["tessr", "find", "adr"] and command[-2:] == ["cache", "zebra"]
    assert "next: " in world.tessr(repo, "find", "adr", "--all", "cache", "zebra").out
    for argv in (("adr", "cache", "zebra"), ("adr", "--all", "cache", "ledger"), ("adr", "--all", "zebra", "quagga")):
        assert "next" not in answer(world, repo, *argv), argv


def test_a_plan_has_the_rows_of_the_query_and_neither_partial_nor_next(world):
    # refs: AC-draft-5a42b7-3
    repo = finding_repo(world)
    for argv in (("adr", *THREE), ("adr", "--all", *THREE), ("--every-registry", *THREE)):
        run, plan = answer(world, repo, *argv), answer(world, repo, *argv, "--plan")
        assert plan["stages"] == run["stages"] and "every_word" in plan["stages"][-1], plan["stages"]
        assert "partial" in run and not {"partial", "next", "hits"} & set(plan), sorted(plan)
        assert "none of the passages" not in world.tessr(repo, "find", *argv, "--plan").out


# -- a query with no word --------------------------------------------------------------------------------------------------

NO_WORD = [("adr",), ("adr", "--n", "1..3"), ("rulings", "--where", "Date >= 2026-01-01"), ("notes", "--regex", "needle"),
           ("adr", "--regex", "cache"), ("adr", "--regex", "Cache", "--list"), ("adr", "--section", "Decision"),
           ("--every-registry", "--regex", "ledger", "--max-results", "5"), ("adr", "--plan"), ("--plan",),
           ("glossary",), ("adr", "--title", "^key", "--depth", "0..1", "--kind", "entry")]


def test_a_query_with_no_word_answers_the_bytes_it_answered_before(world):
    # refs: AC-draft-5a42b7-3
    """Green control: by filters alone or by a pattern, an answer is the one recorded from the build before."""
    repo = finding_repo(world)
    recorded = json.loads(RECORDED.read_text("utf-8"))
    assert [item["argv"] for item in recorded] == [list(argv) for argv in NO_WORD]
    for item in recorded:
        assert unstamped(world, repo, item["argv"]) == item, item["argv"]
        assert not {"partial", "every_word", "missing"} & set(item["json"].replace('"', " ").split()), item["argv"]


def unstamped(world, repo, argv) -> dict:
    """An answer as recorded: its arguments, its JSON less its stamp, and its text less the line of its stamp."""
    payload = answer(world, repo, *argv)
    kept = {name: value for name, value in payload.items()
            if name not in ("coordinate", "configuration", "ledger_digest", "engine_version", "fetched")}
    for row in [*kept.get("registries", ()), *([kept["kind"]] if "kind" in kept else [])]:
        row.pop("ledger", None)
    text = [line for line in world.tessr(repo, "find", *argv).out.splitlines() if not line.startswith("stamp: ")]
    return {"argv": list(argv), "json": json.dumps(kept, sort_keys=True, ensure_ascii=False), "text": text}


def test_the_grown_fixture_says_how_many_words_its_best_passage_holds(world):
    # refs: AC-draft-5a42b7-3
    """`best` is that of the passages searched, not of the page shown."""
    repo = grown_repo(world)
    found = answer(world, repo, "adr", "--max-results", "1", "--offset", "20", "cache", "ledger", "zebra")
    assert partial_of(found)["best"] == 2 and len(found["hits"][0]["matched"]) == 1, partial_of(found)
    assert found["hits"][0]["entry"].startswith(ADR)
