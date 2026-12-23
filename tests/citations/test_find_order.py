"""`tessr find`: its order and its determinism (AC-502), its bounds (AC-504), and its patterns and their work budget
at the command line (AC-503)."""

from __future__ import annotations

import gc
import re
import shutil
import time
from fractions import Fraction
from pathlib import Path

import pytest

from support.finding import (ADR, NOTE, NOTE_PATHS, addresses, answer, finding_repo, fixture_parts,
                             grown_documents, grown_repo, paged, refusal)
from support.patterns import REFUSED
from support.world import write_lf
from tessr.citations import find as finding
from tessr.documents.markdown import split_lines
from tessr.documents.passages import Weights, passages
from tessr.foundation.errors import TesseraError

_TERM = re.compile(rb"[0-9a-z\x80-\xff]{3,}")


def terms(text: str) -> frozenset[bytes]:
    return frozenset(_TERM.findall(text.encode("utf-8").lower()))


def ranked_by_hand(texts: dict[str, str] | None, key: str, words: tuple[str, ...], every: bool,
                   kept=lambda part: True) -> list[tuple[str, int, int]]:
    """The hits of a query by words on `key`, in rank order, computed here in integers from the fixture's text: N is
    the passages of every declared document, df(x) those that hold the term x, w(x) the bits of N // df(x) less one, K
    the whole part of the mean of the passages' masses, and a passage's score S² / (K + its mass), S the sum of w(x)²
    over the terms it shares with the words. A passage that holds more of the words comes first, then the higher
    score, then the Address order; at most three passages of one Entry enter."""
    parts = fixture_parts(texts)
    every_passage = [terms(text) for held in parts.values() for part in held for _, _, text in part["passages"]]
    count = len(every_passage)
    holding: dict[bytes, int] = {}
    for held in every_passage:
        for term in held:
            holding[term] = holding.get(term, 0) + 1
    weight = {term: (count // number).bit_length() - 1 for term, number in holding.items()}
    mean = sum(holding[term] * weight[term] ** 2 for term in holding) // count
    subject = frozenset().union(*(terms(word) for word in words))
    scored = []
    for place, part in enumerate(parts[key]):
        if not kept(part):
            continue
        for first, last, text in part["passages"]:
            matched = [word for word in words if word in text.lower()]
            if not matched or (every and len(matched) < len(words)):
                continue
            shared = sum(weight[term] ** 2 for term in subject & terms(text))
            mass = sum(weight[term] ** 2 for term in terms(text))
            score = Fraction(shared * shared, mean + mass) if shared else Fraction(0)
            scored.append((-len(matched), -score, part["entry"], place, first, part["address"], last))
    scored.sort()
    taken: dict[int, int] = {}
    out = []
    for _, _, entry, _, first, address, last in scored:
        if taken.get(entry, 0) < 3:
            taken[entry] = taken.get(entry, 0) + 1
            out.append((address, first, last))
    return out


def placed(payload: dict) -> list[tuple[str, int, int]]:
    return [(hit["address"], hit["lines"][0], hit["lines"][1]) for hit in payload["hits"]]


# -- AC-502: the order, and what the answer is a function of ------------------------------------------------------

QUERIES = (("adr", "cache", "ledger", "--any"), ("adr", "--n", "1..3"), ("rulings", "--where", "Date >= 2026-01-01"),
           ("notes", "needle"), ("adr", "--plan"), ("--plan",), ("adr", "--regex", r"\bkey\b"), ("glossary", "ledger"))


def second_clone(world, repo: Path) -> Path:
    """A second clone at the coordinate of `repo`: its files, objects and refs copied, less what its engine left."""
    world.tessr(repo, "system", "engine", "stop")
    other = repo.parent / "other"
    shutil.copytree(repo, other, symlinks=True,
                    ignore=lambda directory, names: set(names) if Path(directory) == repo / ".git/tessera" else set())
    world.clones.append(other)
    return other


def test_ac502_two_clones_at_one_coordinate_print_the_same_bytes(world):
    repo = finding_repo(world)
    other = second_clone(world, repo)
    for argv in QUERIES:
        for form in (("--json",), ()):
            here, there = world.tessr(repo, "find", *form, *argv), world.tessr(other, "find", *form, *argv)
            assert here.code == there.code == 0, here.out + here.err + there.out + there.err
            assert here.out == there.out, f"tessr find {' '.join(argv)} {form}: two clones print different bytes"
            assert world.tessr(repo, "find", *form, *argv).out == here.out, "a query run twice prints the same bytes"


def test_ac502_the_answer_changes_with_neither_the_hash_seed_the_locale_nor_the_time_zone(world):
    repo = finding_repo(world)
    printed = []
    for env in ({"PYTHONHASHSEED": "1", "LC_ALL": "C", "TZ": "UTC"},
                {"PYTHONHASHSEED": "4242", "LC_ALL": "C.UTF-8", "TZ": "Pacific/Kiritimati"},
                {"PYTHONHASHSEED": "random", "LANG": "fr_FR.UTF-8", "TZ": "America/Anchorage"}):
        world.tessr(repo, "system", "engine", "stop")
        printed.append([world.tessr(repo, "find", *form, *argv, env=env).out
                        for argv in QUERIES for form in (("--json",), ())])
    world.tessr(repo, "system", "engine", "stop")
    assert printed[0] == printed[1] == printed[2], "an engine started under another seed, locale or zone prints the same"
    assert all(printed[0]), "every query printed an answer"


def test_ac502_with_no_word_hits_stand_in_address_order(world):
    repo = finding_repo(world)
    by_hand = [part["address"] for part in fixture_parts()["adr"]]
    assert addresses(answer(world, repo, "adr", "--max-results", "100")) == by_hand, \
        "the Registry's numbers ascending, then the document's bytes"
    assert addresses(answer(world, repo, "notes")) == [f"{NOTE}-1", f"{NOTE}-1.1", f"{NOTE}-1.2", f"{NOTE}-2"]
    matched = [(part["address"], first, last) for part in fixture_parts()["adr"]
               for first, last, text in part["passages"] if re.search(r"cache", text, re.I)]
    assert placed(answer(world, repo, "adr", "--regex", "cache", "--list")) == matched, \
        "a pattern is not ranked: its hits stand in Address order"


@pytest.mark.parametrize("words,every", [(("cache", "ledger"), False), (("cache", "ledger"), True), (("cache",), True),
                                         (("key", "digest", "path"), False), (("ledger",), True)])
def test_ac502_with_words_hits_stand_by_words_held_then_by_score_then_in_address_order(world, words, every):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", *words, *(() if every else ("--any",)), "--max-results", "100", "--list")
    by_hand = ranked_by_hand(None, "adr", words, every)
    assert len(by_hand) > 2, "the query ranks several passages"
    assert placed(found) == by_hand, f"the order of {words}, computed here from the fixture's text"
    assert [len(hit["matched"]) for hit in found["hits"]] == sorted((len(hit["matched"]) for hit in found["hits"]),
                                                                  reverse=True)


def test_ac502_the_score_counts_every_declared_document_never_the_parts_a_query_kept(world):
    """The same word ranked in `rulings`: its order is the one computed over the passages of the four registries."""
    repo = finding_repo(world)
    found = answer(world, repo, "rulings", "cache", "--list")
    assert placed(found) == ranked_by_hand(None, "rulings", ("cache",), True) and len(found["hits"]) == 3


@pytest.mark.parametrize("narrowing,kept", [
    (("--n", "2..9"), lambda part: 2 <= part["entry"] <= 9),
    (("--section", "Decision"), lambda part: part["address"].split(".")[1:2] == ["2"]),
    (("--where", "Status != superseded"), lambda part: part["entry"] != 2),
    (("--where", "Status = accepted"), lambda part: part["entry"] == 1),
    (("--depth", "1"), lambda part: part["depth"] == 1)])
def test_ac502_a_filter_removes_hits_and_reorders_none(world, narrowing, kept):
    repo = finding_repo(world)
    wide = placed(answer(world, repo, "adr", "cache", "ledger", "--max-results", "100", "--list"))
    narrow = placed(answer(world, repo, "adr", "cache", "ledger", "--max-results", "100", "--list", *narrowing))
    assert narrow and len(wide) == 3, (narrow, wide)
    remaining = iter(wide)
    assert all(hit in remaining for hit in narrow), f"{narrow} is no subsequence of {wide}"
    assert narrow == ranked_by_hand(None, "adr", ("cache", "ledger"), True, kept)


CAPPED = (f"# {ADR}-12 — Decision 12\n\n## 1. Context\n\nCache.\n\nCache it.\n\nCache reads.\n\n## 2. Decision\n\n"
          "The first read of a day goes through the cache, never around it.\n\n"
          "A later read of the same day goes through the cache as well.\n")
"""A twelfth document whose three best passages for `cache` stand under Context, so the cap of three an Entry holds
its two passages under Decision back until a filter takes Context away."""


@pytest.mark.parametrize("narrowing,shows_a_held_back_passage", [
    (("--n", "2..12"), False), (("--section", "Decision"), True), (("--where", "Status != superseded"), False),
    (("--section", "Decision", "--n", "12"), True)])
def test_ac502_the_cap_is_a_window_over_a_kept_order(world, narrowing, shows_a_held_back_passage):
    """In rank order a narrower query may show a passage the cap of three an Entry held back in the wider one: every
    hit is still a hit of the wider query, and two hits both answered stand in the same order. In Address order no
    Entry is capped, and the narrower answer is a subsequence of the wider one."""
    repo = grown_repo(world)
    write_lf(repo / f"docs/adr/{ADR}-12.md", CAPPED)
    query = ("adr", "cache", "--max-results", "100", "--list")
    wide, narrow = answer(world, repo, *query), answer(world, repo, *query, *narrowing)
    cap = [record for record in wide["bounds"]["truncated"] if record.get("cap") == "entry"]
    assert cap and len(wide["bounds"]["truncated"]) == 1, f"the wider answer is cut by the cap alone: {wide['bounds']}"
    shown, kept = placed(wide), placed(narrow)
    matched = [(hit["address"], hit["lines"][0], hit["lines"][1])
               for hit in paged(world, repo, *query, "--order", "address")]
    assert kept and set(kept) <= set(matched), \
        f"a hit of the narrower answer is no hit of the wider query: {sorted(set(kept) - set(matched))}"
    assert bool(set(kept) - set(shown)) is shows_a_held_back_passage, \
        f"{narrowing}: passages the wider answer's cap held back: {sorted(set(kept) - set(shown))}"
    both = set(kept) & set(shown)
    assert [hit for hit in kept if hit in both] == [hit for hit in shown if hit in both], \
        "two hits both answered stand in the same order"
    remaining = iter(matched)
    by_address = [(hit["address"], hit["lines"][0], hit["lines"][1])
                  for hit in paged(world, repo, *query, "--order", "address", *narrowing)]
    assert by_address and all(hit in remaining for hit in by_address), \
        f"in Address order the narrower answer is no subsequence of the wider one: {by_address}"
    assert set(by_address) >= set(kept), "what rank order shows, Address order holds"


def test_ac502_order_address_puts_a_word_query_in_address_order(world):
    repo = finding_repo(world)
    ranked = placed(answer(world, repo, "adr", "ledger", "--list"))
    ordered = placed(answer(world, repo, "adr", "ledger", "--list", "--order", "address"))
    by_hand = [(part["address"], first, last) for part in fixture_parts()["adr"]
               for first, last, text in part["passages"] if "ledger" in text.lower()]
    assert ordered == by_hand and sorted(ranked) == sorted(ordered) and ranked != ordered
    assert placed(answer(world, repo, "adr", "ledger", "--list", "--order", "rank")) == ranked
    assert refusal(world, repo, "adr", "--order", "rank")["code"] == "E-FIND-ORDER"


def test_ac502_a_retired_entry_is_a_hit_unless_a_predicate_on_its_state_leaves_it_out(world):
    repo = finding_repo(world)
    assert f"{ADR}-2.2" in addresses(answer(world, repo, "adr", "path"))
    assert f"{ADR}-2.2" not in addresses(answer(world, repo, "adr", "path", "--where", "state = active"))
    assert addresses(answer(world, repo, "adr", "path", "--where", "state = retired")) == [f"{ADR}-2", f"{ADR}-2.2"]


# -- AC-504: the bounds --------------------------------------------------------------------------------------------

def cache_passages(texts: dict[str, str]) -> list[tuple[str, int, int]]:
    return [(part["address"], first, last) for part in fixture_parts(texts)["adr"]
            for first, last, text in part["passages"] if "cache" in text.lower()]


def test_ac504_the_grown_fixture_holds_the_word_in_150_passages_20_of_them_in_one_entry(world):
    by_hand = cache_passages(grown_documents())
    assert (len(by_hand), sum(1 for address, _, _ in by_hand if address.startswith(f"{ADR}-5."))) == (150, 20)
    row = answer(world, grown_repo(world), "adr", "cache")["stages"][-1]
    assert (row["passages"], row["per_word"]) == (150, {"cache": 150}), row


def test_ac504_an_answer_shows_12_hits_100_under_list_and_no_more_than_100_is_asked(world):
    repo = grown_repo(world)
    assert len(answer(world, repo, "adr", "cache")["hits"]) == 12
    listed = answer(world, repo, "adr", "cache", "--list", "--order", "address")
    assert len(listed["hits"]) == 100 and listed["bounds"]["max_results"] == 100
    assert len(answer(world, repo, "adr", "cache", "--max-results", "100", "--order", "address")["hits"]) == 100
    assert len(answer(world, repo, "adr", "cache", "--max-results", "1")["hits"]) == 1
    for asked in ("101", "0", "many"):
        error = refusal(world, repo, "adr", "cache", "--max-results", asked)
        assert error["code"] == "E-FIND-RANGE" and "from 1 to 100" in error["next"], error
    assert refusal(world, repo, "adr", "cache", "--offset", "-1")["code"] == "E-FIND-RANGE"
    assert refusal(world, repo, "adr", "cache", "--max-bytes", "1499")["code"] == "E-FIND-RANGE"


def test_ac504_no_hit_passes_1500_bytes_and_a_longer_passage_is_cut_around_its_first_matching_line(world):
    repo = finding_repo(world)
    hit = answer(world, repo, "notes", "needle")["hits"][0]
    held = (repo / NOTE_PATHS[1]).read_text("utf-8").splitlines()
    assert (hit["address"], hit["cut"], hit["lines"]) == (f"{NOTE}-1", True, [67, 85]), \
        "the passage, lines 58 to 85, is 2 127 bytes: the matching line 75, the ten after it, then the eight before"
    assert hit["text"] == "\n".join(held[66:85]) and "needle" in hit["text"]
    assert len(hit["text"].encode("utf-8")) == 19 * 75 + 18 <= 1500 < 20 * 75 + 19
    whole = answer(world, repo, "notes", "needle", "--list")["hits"][0]
    assert (whole["lines"], whole["text"], whole["cut"]) == ([58, 85], None, False), "--list names the passage's lines"
    every = answer(world, repo, "notes", "--regex", ".", "--max-bytes", "150000")["hits"]
    assert [(item["lines"], item["cut"]) for item in every if item["cut"]] == [([6, 24], True), ([58, 76], True)], \
        "a passage any line of which matches is cut from its first line"
    assert all(len(item["text"].encode("utf-8")) <= 1500 for item in every)
    text = world.tessr(repo, "find", "notes", "needle").out
    assert "    […]" in text.splitlines(), f"the text form marks a cut hit: {text}"


def test_ac504_a_line_over_1500_bytes_is_cut_at_a_character_around_its_match(world):
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "é" * 1000 + " needle\n")
    hit = answer(world, repo, "notes", "--n", "2", "--regex", "needle")["hits"][0]
    assert hit["cut"] and hit["lines"] == [1, 1] and hit["text"] in "é" * 1000 + " needle", hit["text"][:80]
    assert "needle" in hit["text"] and len(hit["text"].encode("utf-8")) <= 1500, hit["text"][-80:]


def test_ac504_the_text_of_one_answer_passes_neither_12000_bytes_nor_max_bytes(world):
    repo = grown_repo(world)
    for limit, argv in ((12000, ()), (2000, ("--max-bytes", "2000")), (1500, ("--max-bytes", "1500"))):
        found = answer(world, repo, "adr", "--regex", ".", "--max-results", "100", *argv)
        size = sum(len(hit["text"].encode("utf-8")) for hit in found["hits"])
        following = found["hits"][-1]["n"]
        assert size <= limit and found["bounds"]["max_bytes"] == limit, (size, limit)
        record = found["bounds"]["truncated"][0]
        assert (record["returned"], record["next_offset"]) == (len(found["hits"]), following), record
        nearer = answer(world, repo, "adr", "--regex", ".", "--max-results", "1", "--offset", str(following))["hits"]
        assert size + len(nearer[0]["text"].encode("utf-8")) > limit or len(found["hits"]) == 100, \
            "the answer stops at the first hit whose text would pass the bound, never before"


def test_ac504_in_rank_order_three_passages_of_one_entry_enter_and_a_record_names_the_rest(world):
    repo = grown_repo(world)
    found = answer(world, repo, "adr", "cache", "--max-results", "100")
    assert placed(answer(world, repo, "adr", "cache", "--max-results", "100", "--list")) == \
        ranked_by_hand(grown_documents(), "adr", ("cache",), True)
    per_entry: dict[str, int] = {}
    for hit in found["hits"]:
        per_entry[hit["entry"]] = per_entry.get(hit["entry"], 0) + 1
    assert per_entry == {f"{ADR}-{number}": 3 for number in range(1, 13) if number != 4}, \
        f"three of each Entry that holds the word, and the fourth document holds it nowhere: {per_entry}"
    assert found["bounds"]["truncated"] == [{
        "field": "hits", "cap": "entry", "left_out": 150 - 33,
        "next": "tessr find adr --n 5 --order address cache"}], found["bounds"]
    fifth = paged(world, repo, "adr", "--n", "5", "--order", "address", "cache")
    assert [hit["n"] for hit in fifth] == list(range(1, 21)) and {hit["entry"] for hit in fifth} == {f"{ADR}-5"}, \
        "in Address order all 20 are reached, page after page"
    text = world.tessr(repo, "find", "adr", "cache", "--max-results", "100").out.splitlines()
    assert text[-3:-1] == ["117 passages left out: an entry enters at most 3 in rank order",
                           "next: tessr find adr --n 5 --order address cache"], text[-4:]


@pytest.mark.parametrize("argv", [("--order", "address"), ("--order", "address", "--max-results", "7"),
                                  ("--order", "address", "--list"), ("--max-results", "5"), ()])
def test_ac504_reading_on_with_offset_returns_every_hit_once_and_in_order(world, argv):
    repo = grown_repo(world)
    hits = paged(world, repo, "adr", "cache", *argv)
    by_hand = cache_passages(grown_documents()) if "address" in argv else \
        ranked_by_hand(grown_documents(), "adr", ("cache",), True)
    assert [(hit["address"], hit["lines"][0], hit["lines"][1]) for hit in hits] == by_hand
    assert [hit["n"] for hit in hits] == list(range(1, len(by_hand) + 1))


def test_ac504_an_answer_that_leaves_nothing_out_holds_no_record_and_one_that_does_names_where_to_read_on(world):
    repo = grown_repo(world)
    assert answer(world, repo, "adr", "expires")["bounds"] == {"max_results": 12, "max_bytes": 12000, "truncated": []}
    first = answer(world, repo, "adr", "cache", "--order", "address")
    assert first["bounds"]["truncated"] == [{"field": "hits", "total": 150, "offset": 0, "returned": 12,
                                             "next_offset": 12}]
    last = answer(world, repo, "adr", "cache", "--order", "address", "--offset", "144")
    assert last["bounds"]["truncated"] == [{"field": "hits", "total": 150, "offset": 144, "returned": 6,
                                            "next_offset": None}] and [hit["n"] for hit in last["hits"]][0] == 145
    past = answer(world, repo, "adr", "cache", "--order", "address", "--offset", "150")
    assert past["hits"] == [] and past["bounds"]["truncated"][0]["next_offset"] is None
    text = world.tessr(repo, "find", "adr", "cache", "--order", "address").out.splitlines()
    assert text[-2] == "hits 1 to 12 of 150; --offset 12 reads on", text[-3:]


def test_ac504_an_answer_is_fitted_to_a_door_s_bytes_by_leaving_its_last_hits_out():
    """The outer bound, on an answer held in memory, its size the count of its hits: three fit."""
    hits = [{"n": place} for place in range(11, 16)]
    cap = {"field": "hits", "cap": "entry", "left_out": 2, "next": "tessr find x --n 1 --order address y"}
    paged = {"field": "hits", "total": 40, "offset": 10, "returned": 5, "next_offset": 15}
    answer_of = {"hits": hits, "bounds": {"max_results": 5, "max_bytes": 12000, "truncated": [paged, cap]}}

    def size(payload: dict) -> int:
        return len(payload.get("hits", "x" * 9))

    assert finding.fitted(answer_of, 5, size) is answer_of, "an answer within the bound is answered as it is"
    cut = finding.fitted(answer_of, 3, size)
    assert cut["hits"] == hits[:3] and cut["bounds"]["truncated"] == [
        {"field": "hits", "total": 40, "offset": 10, "returned": 3, "next_offset": 13}, cap], cut["bounds"]
    whole = {"hits": hits, "bounds": {"max_results": 5, "max_bytes": 12000, "truncated": []}}
    assert finding.fitted(whole, 4, size)["bounds"]["truncated"] == [
        {"field": "hits", "total": 5, "offset": 0, "returned": 4, "next_offset": 4}]
    assert finding.fitted(whole, 1, size)["hits"] == hits[:1]
    assert finding.fitted(whole, 0, size) is None, \
        "an answer whose first hit alone passes the bound is none: cut to no hit, it would name its own offset next"
    plan = {"registries": []}
    assert finding.fitted(plan, 9, size) is plan and finding.fitted(plan, 8, size) is None, \
        "an answer with no hit to leave out, over the bound, is none: its caller refuses it"
    assert hits == [{"n": place} for place in range(11, 16)] and len(answer_of["bounds"]["truncated"]) == 2, \
        "fitting changes nothing of the answer it is given"


# -- AC-503: patterns at the command line, and their work budget ---------------------------------------------------

@pytest.mark.parametrize("option", ["--title", "--heading", "--regex", "where"])
def test_ac503_a_pattern_outside_the_dialect_is_refused_wherever_it_is_written(world, option):
    repo = finding_repo(world)
    for pattern, why in REFUSED:
        if pattern == "" or (option == "where" and pattern.startswith(" ")):
            continue
        argv = ("rulings", "--where", f"Informs ~ {pattern}") if option == "where" else ("adr", option, pattern)
        error = refusal(world, repo, *argv)
        assert error["code"] == "E-FIND-PATTERN", f"{pattern!r} ({why}) as {option}: {error}"
        over = "4335" in error["message"]
        assert ("at most 4096" in error["next"]) if over else ("write the pattern with literals" in error["next"]), \
            f"the next line names the cap, or the dialect: {error['next']}"


def test_ac503_the_largest_pattern_is_accepted_and_smart_case_reads_each_pattern(world):
    repo = finding_repo(world)
    assert answer(world, repo, "adr", "--regex", r"(\w{255}){16}")["total"]["passages"] == 0
    assert addresses(answer(world, repo, "adr", "--regex", "^# .*cache", "--list")) == \
        [f"{ADR}-1", f"{ADR}-2", f"{ADR}-3"], "a pattern with no upper-case letter ignores case, and is searched"
    assert addresses(answer(world, repo, "adr", "--regex", "Cache", "--list")) == [f"{ADR}-1"]
    assert addresses(answer(world, repo, "adr", "--regex", r"\Wcache\W", "--n", "4", "--list")) == []
    assert addresses(answer(world, repo, "adr", "--regex", "slow.$", "--list")) == [f"{ADR}-1.1"], \
        "`$` matches at the end of the first line of a passage of two"
    assert addresses(answer(world, repo, "adr", "--regex", "slow..a cache", "--list")) == [], \
        "`.` matches no line feed, so no pattern matches across two lines"
    assert addresses(answer(world, repo, "adr", "--title", "DIGEST", "--depth", "0", "--list")) == []
    assert addresses(answer(world, repo, "adr", "--title", "digest$", "--depth", "0", "--list")) == [f"{ADR}-3"]


def test_ac503_a_query_over_its_work_budget_is_refused_and_a_narrower_one_is_answered(world):
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], ("filler words on a line of the long note\n" * 12 + "\n") * 40)
    heavy = r"(\w{255}){16}"
    error = refusal(world, repo, "notes", "--regex", heavy)
    assert error["code"] == "E-FIND-BUDGET", error
    assert f"at most {finding.BUDGET} bytes" in error["expected"] and "--n <ranges>" in error["next"], error
    assert answer(world, repo, "notes", "--n", "1", "--kind", "item", "--regex", heavy)["hits"] == [], \
        "the filters before the pattern narrow what it reads, and the narrower query is under the budget"
    assert answer(world, repo, "notes", "--regex", "filler")["total"]["passages"] == 42, \
        "the same bytes are read by a small pattern"


class Counted(bytes):
    """An entry's bytes that count every slice taken of them: the reads of a passage's text."""

    slices = 0

    def __getitem__(self, key):
        if isinstance(key, slice):
            Counted.slices += 1
        return super().__getitem__(key)


class Held:
    """A source of one Registry of `count` entries held in memory, each one passage of `size` bytes: what `find`
    reads, with no clone behind it; `counted`, its bytes count each slice taken of them (`Counted`)."""

    def __init__(self, count: int, size: int, counted: bool = False):
        data = (Counted if counted else bytes)(b"a" * size + b"\n")
        lines = split_lines(data)
        part = finding.Part("X-1", finding.ENTRY, 0, "t", None, ("t",), None, 1, tuple(passages(lines, [1])))
        self.held = [finding.Entry(number, f"X-{number}", "bound", None, "t", "x.md", (part,), {}, data, lines)
                     for number in range(1, count + 1)]

    def entries(self, key: str) -> list:
        return self.held

    def count(self, key: str) -> int:
        return len(self.held)

    def weights(self) -> Weights:
        return Weights(len(self.held), {})

    def holds_path(self, text: str) -> bool:
        return False


ROW = {"registry": "x", "prefix": "X", "title": "X", "declared": {
    "file_name": "{PREFIX}-{n}.md", "rows": None, "headings": "open", "sections": [], "fields": [],
    "cite_policy": "relaxed"}}


def held_query(source: Held, **body) -> finding.Query:
    return finding.parsed({"registry": "x", **body}, [ROW], "ascii", source)


def test_ac503_the_budget_counts_the_bytes_each_pattern_would_read_times_its_size_before_any_match(monkeypatch):
    """16 entries, each one passage of 4 096 bytes: a pattern of size 1 024 would be asked 65 536 x 1 024 = 2**26,
    the budget itself, and one more unit of size passes it."""
    source = Held(16, 4096)
    matched = []
    monkeypatch.setattr(finding.Pattern, "matches_a_line", lambda self, text: matched.append(self.source) or False)
    at_budget, over = r"\w{255}\w{255}\w{255}\w{255}\w{4}", r"\w{255}\w{255}\w{255}\w{255}\w{5}"
    assert finding.compiled(at_budget).size * 16 * 4096 == finding.BUDGET == 67_108_864
    assert finding.find(held_query(source, regex=at_budget), source, [ROW])["total"]["passages"] == 0
    assert matched == [at_budget] * 16, "a query at the budget is run"
    matched.clear()
    with pytest.raises(TesseraError) as refused:
        finding.find(held_query(source, regex=over), source, [ROW])
    error = refused.value.diagnostics[0]
    assert error.code == "E-FIND-BUDGET" and str(16 * 4096 * 1025) in error.found, error
    assert matched == [], "the refusal comes before any pattern is matched"
    matched.clear()
    with pytest.raises(TesseraError):
        finding.find(held_query(source, regex=at_budget, title="t"), source, [ROW])
    assert matched == [], "the budget sums every pattern of the query: the 16 bytes of the titles count too"
    assert finding.find(held_query(source, regex=over, n="1..15"), source, [ROW])["total"]["passages"] == 0, \
        "a range of numbers narrows what the pattern reads"


def test_ac580_a_query_over_its_budget_is_refused_reading_no_passage():
    """AC-580: the refusal weighs what each pattern would read from the passages' sizes alone, reading no byte of a
    passage before it, so its cost does not grow with the bytes held (8 192 000 here)."""
    source = Held(2000, 4096, counted=True)
    query = held_query(source, regex=r"(\w{255}){16}")
    Counted.slices = 0
    with pytest.raises(TesseraError) as refused:
        finding.find(query, source, [ROW])
    assert refused.value.diagnostics[0].code == "E-FIND-BUDGET", refused.value.diagnostics[0].render()
    assert Counted.slices == 0, f"the refusal read {Counted.slices} slices of the passages' bytes before refusing"


def test_ac580_the_budgets_dry_run_of_a_words_query_reads_no_passage():
    """The budget's dry run of a query by words and a pattern (here on titles) weighs the pattern alone: words are
    no pattern, so it matches none of them and reads no byte of a passage; the run that answers reads them once."""
    source = Held(2000, 4096, counted=True)
    query = held_query(source, words=["aaa"], title="t")
    Counted.slices = 0
    finding._budget(query, [(query.key, source.entries(query.key))])
    assert Counted.slices == 0, f"the budget's dry run read {Counted.slices} slices of the passages' bytes"


@pytest.mark.slow
def test_ac580_a_query_over_its_budget_is_refused_in_under_50_ms():
    """The refusal's own work, read on the CPU clock of the thread that refuses: the time it waits for a CPU is the
    machine's load, never the refusal's. Measured on the 8-CPU desk (2026-12-16, 300 refusals each): on the elapsed
    clock, 1.46 ms at the median alone, and with 64 busy processes 26.7 ms at the median and 29 over 50 ms (the longest
    117 ms); on the thread's CPU clock, 1.72 ms at the median and 9.5 ms at the longest under the same load. A full
    collection is run before the clock starts, the collector left on, since one that the suite's own heap triggers
    inside the window cost 75 to 78 ms of that clock on Windows and macOS (runs 50756470938, 50756475187)."""
    source = Held(2000, 4096)
    query = held_query(source, regex=r"(\w{255}){16}")
    gc.collect()
    started = time.thread_time_ns()
    with pytest.raises(TesseraError) as refused:
        finding.find(query, source, [ROW])
    worked = time.thread_time_ns() - started
    assert refused.value.diagnostics[0].code == "E-FIND-BUDGET"
    assert worked < 50_000_000, (
        f"the refusal of a query over 8 192 000 bytes took {worked / 1e6:.1f} ms of CPU, over 50 ms")
