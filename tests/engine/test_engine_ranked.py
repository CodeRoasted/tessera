"""The tables of the ranked `find` belong to the tree a question reads (ADR-36.2.12): a save elsewhere changes a word's
weight at the next question, each tree ranks by its own weights, many questions leave the engine bounded and write no
file, and an answer equals that of an engine that keeps nothing and runs no native part."""

from __future__ import annotations

import hashlib
import json
import random
import re
import shutil
import sys
from pathlib import Path

import pytest

from support.cost import KEEPS_NOTHING
from support.finding import ADR, NOTE_PATHS, RULINGS, answer, documents, find, finding_repo
from support.mcp import engine_post
from support.ranked import Word, holds, substrings
from support.rankedrepo import (SENTENCE, TEN_WORDS, disagreement, every_page, fixture_tree, generated, places, queries,
                                this_repository, written)
from support.world import FIXTURES, write_lf

PLAIN = {"TESSR_NATIVE": "0", **KEEPS_NOTHING}
"""The environment of an engine of the same build that keeps no state and runs every part in Python."""
THIRD = f"docs/adr/{ADR}-4.md"
ONE, TWO = "so alpha stands here once", "so beta stands here once."


def elsewhere(more: int) -> str:
    """The fourth decision with `more` passages of its own that hold `alpha`, each too long to stand before the two."""
    return documents()[THIRD] + "".join(f"\nalpha again, {'and more words of no weight ' * 9}{n}\n" for n in range(more))


def weighed(more: int) -> dict[str, str]:
    """The find fixture with one short passage that holds `alpha`, one a byte longer that holds `beta`, which stands in
    three passages more, and `more` passages elsewhere that hold `alpha`."""
    return {**documents(), NOTE_PATHS[2]: f"{ONE}\n\n{TWO}\n",
            RULINGS: documents()[RULINGS] + "".join(f"\nbeta again, {'and more words of no weight ' * 9}{n}\n"
                                                    for n in range(3)),
            THIRD: elsewhere(more)}


def mirrored(world, repo: Path, name: str = "fresh") -> Path:
    """A second clone at the coordinate of `repo`, for the answers of an engine that keeps nothing."""
    world.tessr(repo, "system", "engine", "stop")
    other = repo.parent / name
    shutil.copytree(repo, other, symlinks=True, ignore=lambda directory, names: set(names) if Path(directory) ==
                    repo / ".git/tessera" else set())
    world.clones.append(other)
    return other


def asked_of(world, repo: Path, text: str, env: dict[str, str] | None = None, *options: str) -> dict:
    found = world.tessr(repo, "find", "--json", "--every-registry", "--list", "--max-results", "100", *options, "--", text,
                        env=env)
    assert found.code == 0, found.out + found.err
    return found.json()


def first_of(payload: dict) -> list[int]:
    """The lines of the two planted passages in the order the answer gives them."""
    return [hit["lines"][0] for hit in payload["hits"] if hit["path"] == NOTE_PATHS[2]]


def test_a_save_elsewhere_changes_the_weight_of_a_word_at_the_next_question(world):
    # refs: AC-draft-5a42b7-5
    """Two passages change places when a third document takes words in, and again when it takes them out; each answer
    is the reference's, and that of an engine that keeps nothing."""
    repo = written(world, weighed(0))
    fresh = mirrored(world, repo)
    for more, order in ((0, [1, 3]), (24, [3, 1]), (0, [1, 3])):
        for clone in (repo, fresh):
            write_lf(clone / THIRD, elsewhere(more))
        tree = fixture_tree(weighed(more))
        for text in ("alpha beta", TEN_WORDS, SENTENCE):
            kept = asked_of(world, repo, text)
            said = disagreement(kept, kept["hits"], tree.asked(text))
            assert said is None, f"with {more} passages more, {text!r}: {said}"
            assert kept == asked_of(world, fresh, text, PLAIN), f"with {more} passages more, {text!r}"
        assert first_of(asked_of(world, repo, "alpha beta")) == order, f"with {more} passages more"


@pytest.mark.parametrize("kind", ["narrow", "full"])
def test_the_weights_follow_a_refresh_of_the_kept_state_of_either_kind(world, kind):
    # refs: AC-draft-5a42b7-5
    """A word saved in one paragraph of one document is refreshed narrowly, two documents saved at once are not: the
    engine counts both (AC-603), and the order after each is the reference's."""
    repo = written(world, weighed(24))
    asked_of(world, repo, "alpha beta")

    def refreshes() -> dict[str, int]:
        status, raw = engine_post(world, repo, "GET", "/v1/engine", None, door=False)
        assert status == 200, raw
        told = json.loads(raw)
        assert "refreshes" in told, f"the engine keeps no state and counts no refresh of it: {sorted(told)}"
        return told["refreshes"]

    before = refreshes()
    texts = weighed(24)
    texts[THIRD] = texts[THIRD].replace("alpha again, and more words of no weight ", "beta again, and more words of no weight ", 1)
    if kind == "full":
        texts[NOTE_PATHS[1]] = texts[NOTE_PATHS[1]].replace("Thoughts on", "Thoughts alpha on")
    for path in (THIRD, NOTE_PATHS[1]):
        write_lf(repo / path, texts[path])
    found = asked_of(world, repo, "alpha beta")
    assert refreshes()[kind] > before[kind], f"no {kind} refresh was counted: {before}, then {refreshes()}"
    said = disagreement(found, found["hits"], fixture_tree(texts).asked("alpha beta"))
    assert said is None, said


def test_each_tree_ranks_by_the_weights_of_its_own(world):
    # refs: AC-draft-5a42b7-5
    """`alpha` stands in 24 passages more of the commit, in none more of the index and in the working tree in 24 again."""
    repo = written(world, weighed(24))
    world.commit_all(repo, "alpha everywhere")
    write_lf(repo / THIRD, elsewhere(0))
    world.git(repo, "add", "-A")
    write_lf(repo / THIRD, elsewhere(24))
    for tree, more, order in ((None, 24, [3, 1]), ("staged", 0, [1, 3]), ("HEAD", 24, [3, 1]), ("staged", 0, [1, 3]),
                              (None, 24, [3, 1])):
        found = asked_of(world, repo, "alpha beta", None, *(("--tree", tree) if tree else ()))
        said = disagreement(found, found["hits"], fixture_tree(weighed(more)).asked("alpha beta"))
        assert said is None and first_of(found) == order, (tree, said, first_of(found))


def test_an_answer_equals_that_of_the_same_build_that_keeps_nothing_and_runs_no_native_part(world):
    # refs: AC-draft-5a42b7-5
    texts = generated(41)
    tree, repo = fixture_tree(texts), written(world, texts)
    plain = mirrored(world, repo, "plain")
    for text in [TEN_WORDS, SENTENCE, *queries("plain", tree, 20)]:
        ours = asked_of(world, repo, text)
        said = disagreement(ours, ours["hits"], tree.asked(text))
        assert said is None, f"{text!r}: {said}"
        assert ours == asked_of(world, plain, text, PLAIN), text


# -- an answer recorded from the build before ----------------------------------------------------------------------------

RECORDED = FIXTURES / "find/every-word.json"
"""What the build before the ranked search kept for queries of lower-case words of ASCII letters, in Address order: over
`generated(SEED)`, each query with its passages, an Address and two lines each."""
SEED = 31
WORDS = ("sign", "signs", "read", "the", "ledger", "cache", "caches", "of", "it", "alpha", "idle", "engine", "state",
         "design", "max", "results", "tat", "so")


def recorded_queries() -> list[list[str]]:
    rng = random.Random("every word of the build before")
    return [[word] for word in WORDS] + [rng.sample(WORDS, rng.choice((2, 2, 3))) for _ in range(40)]


def test_all_in_address_order_keeps_what_was_kept_less_the_words_found_inside_others(world):
    # refs: AC-draft-5a42b7-5
    texts = generated(SEED)
    tree, repo = fixture_tree(texts), written(world, texts)
    text_at = {passage.place: passage.text for passage in tree.passages}
    recorded = json.loads(RECORDED.read_text("utf-8"))
    kept = lost = 0
    for item in recorded:
        former = [tuple(place) for place in item["kept"]]
        still = [place for place in former if all(holds(Word(word), text_at[place]) for word in item["words"])]
        hits = every_page(lambda offset, words=item["words"]: answer(
            world, repo, "--every-registry", "--all", "--order", "address", "--list", "--max-results", "100", "--offset",
            str(offset), *words))
        assert places(hits) == still, item["words"]
        kept, lost = kept + len(still), lost + len(former) - len(still)
    assert kept > 100 and lost > 100, (kept, lost)


def test_the_recorded_answers_are_those_of_a_search_of_every_word_found_anywhere():
    # refs: AC-draft-5a42b7-5
    """Green control: the record is read rightly, over the texts it was taken from."""
    tree = fixture_tree(generated(SEED))
    recorded = json.loads(RECORDED.read_text("utf-8"))
    assert [item["words"] for item in recorded] == recorded_queries()
    for item in recorded:
        assert [list(passage.place) for passage in tree.passages if substrings(passage.text, item["words"])] == \
            item["kept"], item["words"]


# -- the bounds ------------------------------------------------------------------------------------------------------------

QUESTIONS = 2000
MEMORY_KIB = 256 * 1024
"""What the kept state may add to the engine's resident memory at rest (AC-604)."""


def ten_words(tree, count: int) -> list[str]:
    """`count` queries of ten words each, no two alike, drawn from the words of the tree."""
    words = sorted({word for passage in tree.passages for word in re.findall("[a-z]{3,}", passage.text)})
    rng = random.Random("two thousand queries")
    out: dict[str, None] = {}
    while len(out) < count:
        out[" ".join(rng.sample(words, 10))] = None
    return list(out)


def ask_engine(world, repo: Path, text: str) -> dict:
    status, raw = engine_post(world, repo, "POST", "/v1/find", {"words": [text], "tree": "worktree", "list": True},
                              door=False)
    assert status == 200, raw
    return json.loads(raw)


def files_of(repo: Path, log: str) -> dict[str, str]:
    """Every file of the clone, its git directory included, by its digest, less the engine's log."""
    return {str(path.relative_to(repo)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(repo.rglob("*")) if path.is_file() and not path.is_symlink() and str(path) != log}


def test_two_thousand_queries_of_ten_words_write_no_file_and_stay_ranked(world):
    # refs: AC-draft-5a42b7-5
    texts = generated(51)
    tree, repo = fixture_tree(texts), written(world, texts)
    asked = ten_words(tree, 50) if len({*re.findall("[a-z]{3,}", " ".join(texts.values()))}) < 30 else \
        ten_words(tree, QUESTIONS)
    ask_engine(world, repo, asked[0])
    status, raw = engine_post(world, repo, "GET", "/v1/engine", None, door=False)
    log = json.loads(raw)["log"]
    before = files_of(repo, log)
    for at, text in enumerate(asked):
        found = ask_engine(world, repo, text)
        if at % 100 == 0:
            assert places(found["hits"]) == tree.asked(text).places[:100], text
    assert len(asked) == QUESTIONS and files_of(repo, log) == before, "find wrote a file beside its log"


def resident(world, repo: Path) -> int:
    """The engine's resident memory, in KiB."""
    _, raw = engine_post(world, repo, "GET", "/v1/engine", None, door=False)
    status = Path(f"/proc/{json.loads(raw)['pid']}/status").read_text("utf-8")
    return int(re.search(r"^VmRSS:\s+(\d+) kB", status, re.M).group(1))


@pytest.mark.slow
@pytest.mark.reads_repository
@pytest.mark.skipif(sys.platform != "linux", reason="the bound is read in /proc")
def test_two_thousand_queries_on_this_repository_leave_the_engine_within_the_memory_allowed(
        world, launcher_environment, monkeypatch):
    # refs: AC-draft-5a42b7-5
    """The engine that keeps nothing, whose memory a query leaves as it was, is asked one query in twenty."""
    with this_repository(world.root / "tessr", launcher_environment) as (clone, _):
        words = sorted({word for path in (clone / "docs").rglob("*.md")
                        for word in re.findall("[a-z]{3,}", path.read_text("utf-8"))})
        rng = random.Random("this repository")
        asked = [" ".join(rng.sample(words, 10)) for _ in range(QUESTIONS)]
        assert len(set(asked)) == QUESTIONS
        assert "partial" in ask_engine(world, clone, asked[0]), "the premise: any word keeps a passage"
        for text in asked[1:]:
            ask_engine(world, clone, text)
        kept = resident(world, clone)
        plain = mirrored(world, clone, "plain-tessr")
        assert world.tessr(plain, "find", "--every-registry", "ledger", env=PLAIN).code == 0
        for text in asked[::20]:
            ask_engine(world, plain, text)
        assert kept - resident(world, plain) <= MEMORY_KIB, f"{kept} KiB, against {resident(world, plain)} KiB"


def test_a_question_asked_again_prints_the_same_bytes_and_the_queries_hold_what_the_criterion_names(world):
    # refs: AC-draft-5a42b7-5
    """Green control: the ten words and the sentence of 18 of AC-606 are the ones the tests above ask."""
    assert (len(TEN_WORDS.split()), len(SENTENCE.split())) == (10, 18)
    repo = finding_repo(world)
    assert find(world, repo, "adr", "ledger").out == find(world, repo, "adr", "ledger").out
