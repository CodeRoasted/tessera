"""The order of a `tessr find` by words (ADR-36.2.7), judged by a reference written from the decision's text
(`support.ranked`): on the find fixture, on repositories generated from printed seeds, on this repository, and on trees
small enough to rank by hand."""

from __future__ import annotations

import json
import random
import shlex
from itertools import combinations
from pathlib import Path

import pytest

from support.finding import (ADR, ADR_PATHS, NOTE, NOTE_PATHS, RULE, RULINGS, addresses, answer, documents, find,
                             finding_repo, refusal)
from support.ranked import SOFTENING, Tree, words_read
from support.rankedrepo import (LONG_ALPHA_BETA_DELTA, SENTENCE, SHORT_ALPHA_GAMMA_DELTA, SMALL_ALPHA_DELTA,
                                SMALL_BETA_GAMMA_DELTA, TEN_WORDS, disagreement, every_page, fixture_tree, generated,
                                graph_tree, places, queries, run_in, sixty_four, this_repository, written)
from support.world import write_lf

ALL = ("--every-registry", "--list", "--max-results", "100")
FOUR = "alpha beta gamma delta"


def compared(world, repo: Path, tree: Tree, text: str, *options: str, **asked) -> str | None:
    """How `tessr find` of `text`, every page read, differs from the reference over `tree`; None where they agree."""
    def page(offset: int) -> dict:
        return answer(world, repo, *options, "--list", "--max-results", "100", "--offset", str(offset), "--", text)

    said = disagreement(page(0), every_page(page), tree.asked(text, **asked))
    return said if said is None else f"{shlex.join(options)} {text!r}: {said}"


# -- the order, by the reference ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(4))
def test_the_order_on_the_find_fixture_is_the_reference_s(world, seed):
    # refs: AC-draft-5a42b7-2
    """50 queries of 1 to 20 words a seed, 200 in all, every page of each."""
    tree = fixture_tree()
    repo = finding_repo(world)
    asked = queries(f"fixture {seed}", tree, 50)
    differing = [said for text in asked if (said := compared(world, repo, tree, text, "--every-registry"))]
    assert not differing, f"seed 'fixture {seed}': {len(differing)} of {len(asked)} queries differ, first {differing[0]}"


@pytest.mark.parametrize("seed", range(6))
def test_the_order_on_a_generated_repository_is_the_reference_s(world, seed):
    # refs: AC-draft-5a42b7-2, AC-draft-5a42b7-3
    """25 queries of any word and 10 with `--all` over the texts of `seed`; `adr` alone is asked for one in five."""
    texts = generated(seed)
    tree, repo = fixture_tree(texts), written(world, texts)
    differing, asked = [], queries(seed, tree, 35)
    for at, text in enumerate(asked):
        every = at >= 25
        if every:  # a query of few words, so that some passage holds them all
            text = " ".join(text.replace('"', "").split()[:2])
            if not words_read(text):
                continue
        one = at % 5 == 4
        differing.append(compared(world, repo, tree, text, "adr" if one else "--every-registry",
                                  *(("--all",) if every else ()), every=every,
                                  kept=lambda passage, one=one: not one or passage.registry == "adr"))
    differing = [said for said in differing if said]
    assert not differing, f"seed {seed}: {len(differing)} of {len(asked)} queries differ, first {differing[0]}"


@pytest.fixture(scope="module")
def itself(tmp_path_factory, launcher_environment):
    """A clone of the commit under test with the origin's ledgers, and its passages as the reference reads them."""
    with this_repository(tmp_path_factory.mktemp("ranked") / "tessr", launcher_environment) as (clone, graph):
        yield clone, graph_tree(graph, clone)


@pytest.mark.reads_repository
@pytest.mark.parametrize("seed", range(4))
def test_the_order_on_this_repository_is_the_reference_s(itself, seed):
    # refs: AC-draft-5a42b7-2, AC-draft-5a42b7-5
    """50 queries a seed, 200 in all, the ten words and the sentence of AC-606 first: the first page of 100 hits of each,
    and one later page of every fifth, drawn from the seed."""
    clone, tree = itself
    rng = random.Random(f"pages {seed}")
    asked = [*((TEN_WORDS, SENTENCE) if seed == 0 else ()), *queries(f"itself {seed}", tree, 50)][:50]
    differing = []
    for at, text in enumerate(asked):
        expected = tree.asked(text)
        later = rng.randrange(0, max(1, len(expected.hits)), 100)
        for offset in {0, later} if at % 5 == 0 else {0}:
            found = json.loads(run_in(clone, "find", *ALL, "--json", "--offset", str(offset), "--", text))
            window = expected.places[offset:offset + 100]
            if places(found["hits"]) != window:
                differing.append(f"{text!r} from {offset}: {places(found['hits'])[:3]}, not {window[:3]}")
            elif found.get("partial") != expected.partial:
                differing.append(f"{text!r}: partial {found.get('partial')}, not {expected.partial}")
    assert not differing, f"seed 'itself {seed}': {len(differing)} pages differ, first {differing[0]}"


# -- the order, by hand --------------------------------------------------------------------------------------------------

def ranks(payload: dict) -> dict[str, int]:
    """The place of each hit of the tree of 64 by its text, for the four texts planted."""
    return {hit["text"]: hit["n"] for hit in payload["hits"]}


def test_in_the_tree_of_64_telling_words_stand_before_more_words_and_the_shorter_passage_before_the_richer(world):
    # refs: AC-draft-5a42b7-2
    texts = sixty_four()
    repo = written(world, texts)
    found = answer(world, repo, "--every-registry", "--max-results", "100", "--", FOUR)
    assert found["stages"][0]["passages"] == 64 and found["stages"][-1]["per_word"] == {
        "alpha": 3, "beta": 32, "gamma": 33, "delta": 64}, found["stages"]
    assert found.get("partial") == {"words": 4, "best": 3, "held_by_none": []}, "no passage holds the four"
    place = ranks(found)
    assert place[SMALL_ALPHA_DELTA] < place[SMALL_BETA_GAMMA_DELTA], \
        f"two passages of 100 bytes: 6² is greater than 4²: {place}"
    assert place[SHORT_ALPHA_GAMMA_DELTA] < place[LONG_ALPHA_BETA_DELTA], \
        f"7² x ({SOFTENING} + 120) is greater than 8² x ({SOFTENING} + 20): {place}"
    assert [hit["address"] for hit in found["hits"][:3]] == [f"{ADR}-4", f"{ADR}-3", f"{ADR}-1"], \
        "49 / 276, then 64 / 376, then 36 / 356"


LONG_BOTH = "so the cache of " + "the reads of it " * 180
SHORT_RARE = "so quill"


def every_word_first(world) -> Path:
    """The find fixture whose second note holds a long passage with `the` and `cache`, and a short one with the rarer
    `quill`, which the first note's long one lacks."""
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], f"{SHORT_RARE}\n\nso quill cache\n\n{LONG_BOTH}quill\n")
    return repo


def test_a_passage_with_every_word_stands_first_and_an_absent_word_leaves_the_worth_alone(world):
    # refs: AC-draft-5a42b7-2
    repo = every_word_first(world)
    three = answer(world, repo, "--every-registry", "--list", "--max-results", "100", "the", "cache", "quill")
    assert three["hits"][0]["lines"] == [5, 5] and three["hits"][0]["missing"] == [], three["hits"][:2]
    four = answer(world, repo, "--every-registry", "--list", "--max-results", "100", "the", "cache", "quill", "zebra")
    order = [tuple(hit["lines"]) for hit in four["hits"] if hit["address"] == f"{NOTE}-2"]
    assert order == [(3, 3), (1, 1), (5, 5)], \
        f"no passage holds zebra, so the long passage stands by its worth, behind the two short ones: {order}"


def test_one_more_word_never_lowers_a_passage_of_the_same_length(world):
    # refs: AC-draft-5a42b7-2
    """Read from the answers alone, over a generated repository with passages of one length planted in it."""
    texts = generated(77)
    words = ("ledger", "alpha", "the", "cache")
    lines = [" ".join(["so", *held]).ljust(40, "x").replace("xx", " x", 1)
             for size in range(1, 5) for held in combinations(words, size)]
    texts[NOTE_PATHS[2]] = "\n\n".join(reversed(lines[5:])) + "\n"
    texts[NOTE_PATHS[1]] = "\n\n".join(lines[:5]) + "\n"
    repo = written(world, texts)
    judged = 0
    # A word none holds keeps the first rule out; --n one at a time and the cap leave three an Entry, so ask by pairs.
    for text in (" ".join([*words, "zebra"]), " ".join(words)):
        hits = answer(world, repo, "notes", "--max-results", "100", "--", text)["hits"] + [
            hit for key in ("adr", "rulings") for hit in
            answer(world, repo, key, "--max-results", "100", "--max-bytes", "150000", "--", text)["hits"]]
        for at, (one, other) in ((at, pair) for at, pair in enumerate(combinations(hits, 2))):
            same = one["registry"] == other["registry"] and len(one["text"].encode()) == len(other["text"].encode())
            if same and not (one["cut"] or other["cut"]) and set(one["matched"]) < set(other["matched"]):
                raise AssertionError(f"{text!r}: {other['matched']} stands behind {one['matched']}: {one} {other}")
            judged += same and set(one["matched"]) > set(other["matched"])
    assert judged > 3, f"{judged} pairs of one length were judged"


def test_ties_stand_in_address_order(world):
    # refs: AC-draft-5a42b7-2
    """The same text in two registries, in two entries of one, and twice in one Entry; a longer one in none of them."""
    repo = finding_repo(world)
    tied = "so quill and quagga"
    write_lf(repo / RULINGS, documents()[RULINGS].replace("A cache entry may be 30 seconds old.", tied))
    for number in (3, 4):
        path = repo / ADR_PATHS[number]
        write_lf(path, documents()[ADR_PATHS[number]] + f"\n{tied}\n" * (5 - number))
    found = answer(world, repo, "--every-registry", "quill", "zebra")
    assert [hit["address"] for hit in found["hits"]] == [f"{ADR}-3.2", f"{ADR}-3.2", f"{ADR}-4.2", f"{RULE}-1"]
    first, second = (hit["lines"][0] for hit in found["hits"][:2])
    assert first < second, "in one Entry the earlier lines"


def test_a_tie_in_one_entry_stands_by_its_lines_whatever_node_holds_them(world):
    # refs: AC-draft-5a42b7-2
    """Green control: a list item, then a passage of the Entry's own after the list: the item's line is the earlier, though its node
    comes after the Entry's."""
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "- so quill, x\n\nso quill, xyz\n")
    found = answer(world, repo, "notes", "quill")
    assert places(found["hits"]) == [(f"{NOTE}-2.1", 1, 1), (f"{NOTE}-2", 3, 3)]


# -- the filters -------------------------------------------------------------------------------------------------------

def under(section: str):
    return lambda passage: passage.registry == "adr" and passage.address.split(".")[1:2] == [section]


FILTERS = [
    (("adr", "--n", "2..5"), lambda passage: passage.registry == "adr" and 2 <= passage.entry <= 5),
    (("adr", "--section", "2"), under("2")),
    (("adr", "--section", "Context", "--n", "..7"), lambda passage: under("1")(passage) and passage.entry <= 7),
    (("adr", "--depth", "0"), lambda passage: passage.registry == "adr" and passage.depth == 0),
    (("rulings", "--n", "1,3"), lambda passage: passage.registry == "rulings" and passage.entry in (1, 3)),
]


@pytest.mark.parametrize("seed", range(3))
def test_a_filter_removes_hits_and_reorders_none(world, seed):
    # refs: AC-draft-5a42b7-2
    """For queries of which no passage holds every word, and for a few of which some does: two hits both answered stand
    in one order in the wider answer and in the narrower, and the narrower order is the reference's, its weights those
    of the whole tree."""
    texts = generated(100 + seed)
    tree, repo = fixture_tree(texts), written(world, texts)
    swayed = lacking = 0
    for text in queries(f"filters {seed}", tree, 8, most=7):
        for options, kept in FILTERS:
            expected = tree.asked(text, kept=kept)
            said = compared(world, repo, tree, text, *options, kept=kept)
            assert said is None, f"seed {seed}: {said}"
            wide = places(answer(world, repo, options[0], "--list", "--max-results", "100", "--", text)["hits"])
            narrow = places(answer(world, repo, *options, "--list", "--max-results", "100", "--", text)["hits"])
            assert [place for place in wide if place in narrow] == [place for place in narrow if place in wide], \
                f"seed {seed}, {shlex.join(options)} {text!r}"
            alone = Tree([passage for passage in tree.passages if kept(passage)]).asked(text)
            swayed += alone.places != expected.places
            lacking += expected.every_word == 0
    assert swayed > 2 and lacking > 5, \
        f"weights counted over what a filter keeps give another order {swayed} times; {lacking} have no whole match"


# -- any word, and --all -----------------------------------------------------------------------------------------------

def test_any_word_keeps_a_passage_and_all_wants_every_one(world):
    # refs: AC-draft-5a42b7-2
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "so a cache\n\nso a cache and a ledger\n")
    either = answer(world, repo, "notes", "--n", "2", "cache", "ledger")
    assert places(either["hits"]) == [(f"{NOTE}-2", 3, 3), (f"{NOTE}-2", 1, 1)], "the one that holds both stands first"
    both = answer(world, repo, "notes", "--n", "2", "--all", "cache", "ledger")
    assert places(both["hits"]) == [(f"{NOTE}-2", 3, 3)] and both["stages"][-1]["filter"] == "cache ledger --all"


def test_all_keeps_the_order_and_address_order_keeps_the_hits(world):
    # refs: AC-draft-5a42b7-2
    texts = generated(8)
    tree, repo = fixture_tree(texts), written(world, texts)
    for text in ("the ledger", "cache sign", "read"):
        for every in (False, True):
            options = ("--every-registry", *(("--all",) if every else ()))
            expected = tree.asked(text, every=every)
            assert len(expected.uncapped) > 2, (text, every)
            assert compared(world, repo, tree, text, *options, every=every) is None
            ordered = compared(world, repo, tree, text, *options, "--order", "address", every=every, order="address")
            assert ordered is None, ordered


def test_the_former_option_any_is_none_of_the_command_s(world):
    # refs: AC-draft-5a42b7-2
    assert refusal(world, finding_repo(world), "adr", "--any", "cache", "ledger")["code"] == "E-CLI-USAGE"


# -- the pages, the cap of an Entry, the cut -----------------------------------------------------------------------------

@pytest.mark.parametrize("size", [1, 5, 12])
def test_pages_join_up_into_the_whole(world, size):
    # refs: AC-draft-5a42b7-2
    texts = generated(9)
    tree, repo = fixture_tree(texts), written(world, texts)
    text = "ledger cache sign 10 état zebra"
    hits = every_page(lambda offset: answer(world, repo, "--every-registry", "--list", "--max-results", str(size),
                                            "--offset", str(offset), "--", text))
    expected = tree.asked(text)
    assert len(expected.hits) > 24 and expected.held_back, "the premise: several pages, and a cap that holds some back"
    assert places(hits) == expected.places and [hit["n"] for hit in hits] == list(range(1, len(hits) + 1))


def capped(world, texts: dict[str, str]) -> Path:
    repo = finding_repo(world)
    for path, text in texts.items():
        write_lf(repo / path, text)
    return repo


def cap_of(payload: dict) -> dict:
    records = [item for item in payload["bounds"]["truncated"] if item.get("cap") == "entry"]
    assert len(records) == 1, f"the cap of an entry held nothing back, of {len(payload['hits'])} hits"
    return records[0]


BOTH = "so quill and quagga"
TWO_ENTRIES = {
    ADR_PATHS[4]: documents()[ADR_PATHS[4]] + "".join(f"\n{BOTH}, said at more length, {n}\n" for n in range(5)),
    RULINGS: documents()[RULINGS].replace("A cache entry may be 30 seconds old.\n",
                                          "\n".join(f"{BOTH} {n}\n" for n in range(6))),
}
"""Five passages of the fourth decision and six of the first ruling hold both words, the ruling's the shorter."""


def test_the_cap_names_the_entry_of_the_best_passage_held_back_that_holds_every_word(world):
    # refs: AC-draft-5a42b7-2
    repo = capped(world, TWO_ENTRIES)
    found = answer(world, repo, "--every-registry", "quill", "quagga")
    record = cap_of(found)
    assert (record["left_out"], [hit["entry"] for hit in found["hits"]]) == (
        5, [f"{RULE}-1"] * 3 + [f"{ADR}-4"] * 3), record
    command = shlex.split(record["next"])
    assert command[:3] == ["tessr", "find", "rulings"] and "--every-registry" not in command, record
    assert command[command.index("--n") + 1] == "1" and command[command.index("--order") + 1] == "address", record
    assert "--all" in command and command[-2:] == ["quill", "quagga"], record
    reached = answer(world, repo, *command[2:])
    assert [hit["address"] for hit in reached["hits"]] == [f"{RULE}-1"] * 6, "the next, run, reaches the whole Entry"
    text = world.tessr(repo, "find", "--every-registry", "quill", "quagga").out
    assert f"next: {record['next']}" in text.splitlines(), text


def test_the_cap_names_no_all_for_one_word(world):
    # refs: AC-draft-5a42b7-2
    command = shlex.split(cap_of(answer(world, capped(world, TWO_ENTRIES), "adr", "--section", "2", "quill"))["next"])
    assert "--all" not in command and command[-1] == "quill" and command[command.index("--n") + 1] == "4", command
    assert command[command.index("--section") + 1] == "2", f"the query's own filter is kept: {command}"


def test_the_cap_names_nothing_where_it_held_back_partial_matches_alone(world):
    # refs: AC-draft-5a42b7-2
    repo = capped(world, TWO_ENTRIES)
    record = cap_of(answer(world, repo, "--every-registry", "quill", "quagga", "zebra"))
    assert (record["left_out"], record["next"]) == (5, None), record
    text = world.tessr(repo, "find", "--every-registry", "quill", "quagga", "zebra").out
    assert "5 passages left out" in text and "next:" not in text, text


FILLER = "so nothing here but filler words, all alike\n"


@pytest.mark.parametrize("last,query", [("the alpha ends it", "the alpha"), ("max alpha\nbeta ends it", '"alpha beta" the'),
                                        ("the alpha ends it\nthe alpha again", "alpha the")],
                         ids=["the-criterion-s", "a-phrase-across-two-lines", "the-first-of-two"])
def test_a_cut_hit_shows_the_line_where_the_most_telling_words_begin(world, last, query):
    # refs: AC-draft-5a42b7-2
    """The passage is about 3 000 bytes, `the` on its first line. `alphabet`-like near misses stand between."""
    repo = finding_repo(world)
    body = "the first line\n" + FILLER * 30 + "so the thealpha\n" + FILLER * 36
    write_lf(repo / NOTE_PATHS[2], f"{body}{last}\n")
    assert 2900 < len((body + last).encode()) < 3300
    hit, = answer(world, repo, "notes", "--n", "2", "--", query)["hits"]
    lines = f"{body}{last}".split("\n")
    first, end = hit["lines"]
    assert hit["cut"] and hit["text"] == "\n".join(lines[first - 1:end]) and len(hit["text"].encode()) <= 1500, hit
    assert end == len(lines), f"the last lines are shown: {hit['lines']} of {len(lines)}"
    wanted = fixture_tree({**documents(), NOTE_PATHS[2]: f"{body}{last}\n"})
    passage = next(item for item in wanted.passages if item.address == f"{NOTE}-2")
    assert wanted.asked(query).shown_line(passage) == len(body.split("\n")) - 1, "the reference cuts around it too"


def test_a_cut_hit_is_cut_around_the_first_of_two_equal_lines(world):
    # refs: AC-draft-5a42b7-2
    """Two lines far apart begin both words: the first is shown, and not the second."""
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], f"the first\n{FILLER * 40}the alpha\n{FILLER * 40}the alpha\n")
    hit, = answer(world, repo, "notes", "--n", "2", "the", "alpha")["hits"]
    assert hit["cut"] and hit["lines"][0] <= 42 <= hit["lines"][1] < 83 and hit["lines"][1] > 42, hit["lines"]


def test_the_hits_of_a_word_query_print_the_same_bytes_twice(world):
    # refs: AC-draft-5a42b7-2
    """Green control: a query run twice prints the same bytes; two clones at one coordinate are `test_find_order.py`'s."""
    repo = finding_repo(world)
    assert find(world, repo, "--every-registry", "ledger").out == find(world, repo, "--every-registry", "ledger").out
    assert addresses(answer(world, repo, "--every-registry", "ledger"))
