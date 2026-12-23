"""How `tessr find` reads the words of a query and where a word matches (ADR-36.2.3): the letter rule on characters, the
digit rule, the case, the phrases, and a text that holds no word."""

from __future__ import annotations

import pytest

from support.finding import (ADR, ADR_PATHS, NOTE_PATHS, answer, documents, finding_repo, refusal)
from support.ranked import begins, holds, words_read
from support.rankedrepo import places
from support.world import write_lf

READ = [
    ("How does the engine's idle-time work?", ["How", "does", "the", "engine", "idle-time", "work"]),
    ("Ledger, ledger. LEDGER", ["Ledger"]),
    ("I can't", ["can"]),
    ('"Read  cache" ledger', ["Read cache", "ledger"]),
    ('say "never', ["say", "never"]),
    ('C++ "C++"', ["C++"]),
    (f"see {ADR}-36.2.7, or (docs/adr) --max-results 3", ["see", f"{ADR}-36.2.7", "or", "docs/adr", "max-results", "3"]),
    ("\u2018idle\u2019 \u00abétat\u00bb\u2026", ["idle", "état"]),
    # beside the criterion's table, each from the rule's own words
    ("read\u00a0cache\tledger", ["read", "cache", "ledger"]),
    ("the engine\u2019s max_results \u2013 \u2014", ["the", "engine", "max_results"]),
    ('"cache" cache Cache', ["cache"]),
    ('".tessera" .tessera', [".tessera", "tessera"]),
    ("é", ["é"]),
    ('say "never stop', ["say", "never", "stop"]),
]
"""A text asked and the words read of it: the eight of the criterion, then six more, the last one since a quote that
nothing closes would open a phrase of two words, which the criterion's own text, with one word after it, cannot tell."""


@pytest.mark.parametrize("text,words", READ, ids=[str(at) for at in range(len(READ))])
def test_the_words_read_of_a_text(world, text, words):
    # refs: AC-draft-5a42b7-1
    row = answer(world, finding_repo(world), "adr", "--", text)["stages"][-1]
    assert sorted(row["per_word"]) == sorted(words), f"{text!r} reads {list(row['per_word'])}"


def test_the_reference_reads_the_same_words():
    # refs: AC-draft-5a42b7-1
    """Green control: the reference the order is judged by reads the criterion's table as the criterion states it."""
    for text, words in READ:
        assert [word.text for word in words_read(text)] == words, text


ONE_TEXT = [("read cache",), ("read", "cache?"), ("read\u00a0cache",), ("  read ", "", "cache",), ("Read", "CACHE")]


@pytest.mark.parametrize("operands", ONE_TEXT, ids=["one-operand", "punctuation", "no-break-space", "an-empty-one", "case"])
def test_the_operands_are_one_text(world, operands):
    # refs: AC-draft-5a42b7-1
    """However the shell's operands cut it, a text answers the same hits in the same order as `read cache`."""
    repo = finding_repo(world)
    written = answer(world, repo, "adr", "read", "cache", "--max-results", "100")
    found = answer(world, repo, "adr", "--max-results", "100", "--", *operands)
    assert len(written["hits"]) > 6, "the premise: passages that hold one word of the two are answered"
    assert places(found["hits"]) == places(written["hits"])
    assert [hit["matched"] for hit in found["hits"]] == [
        [{"read": operands[0].split()[0], "cache": "CACHE"}[word] for word in hit["matched"]]
        if operands == ("Read", "CACHE") else hit["matched"] for hit in written["hits"]]


def planted(world, texts: list[str]):
    """The find fixture whose second note holds one passage for each of `texts`, on a line that opens with `so`."""
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "".join(f"so {text}\n\n" for text in texts))
    return repo


def kept(world, repo, word: str) -> list[str]:
    """The planted texts that `word` keeps, in the order planted."""
    found = answer(world, repo, "notes", "--n", "2", "--order", "address", "--max-results", "100", "--", word)
    return [hit["text"].removeprefix("so ") for hit in found["hits"]]


def test_the_quotes_of_the_shell_make_no_phrase_and_those_of_the_text_do(world):
    # refs: AC-draft-5a42b7-1
    repo = planted(world, ["the cache is read", "a read cache"])
    assert kept(world, repo, "read cache") == ["the cache is read", "a read cache"]
    assert kept(world, repo, '"read cache"') == ["a read cache"]


@pytest.mark.parametrize("spellings", [("cache", "Cache", "CACHE"), ('"cache key"', '"Cache key"', '"CACHE KEY"')],
                         ids=["word", "phrase"])
def test_the_case_of_a_word_counts_for_nothing(world, spellings):
    # refs: AC-draft-5a42b7-1
    repo = finding_repo(world)
    found = [places(answer(world, repo, "--every-registry", "--max-results", "100", "--", word)["hits"])
             for word in spellings]
    assert len(found[0]) > 1 and found[0] == found[1] == found[2], list(map(len, found))


def test_a_pattern_with_a_capital_stays_exact(world):
    # refs: AC-draft-5a42b7-1
    """Green control: smart case is a rule of patterns, and stays."""
    repo = planted(world, ["a Cache", "a cache"])
    for pattern, texts in (("Cache", ["a Cache"]), ("cache", ["a Cache", "a cache"])):
        found = answer(world, repo, "notes", "--n", "2", "--regex", pattern)
        assert [hit["text"].removeprefix("so ") for hit in found["hits"]] == texts, pattern


def test_a_word_is_never_found_inside_another(world):
    # refs: AC-draft-5a42b7-1
    assert kept(world, planted(world, ["the signs", "the design"]), "sign") == ["the signs"]


MATCHES = {
    "sign": (["Signing", "re-sign", "max_sign", "\u2014sign", "\u2192sign", "2\u00d7sign", "\u4f7f\u7528sign"],
             ["9sign", "maxSign", "d\u00e9sign", "\u0431sign", "\u1ec7sign"]),
    f"{ADR}-3": ([f"{ADR}-3", f"{ADR.lower()}-3.2", f"({ADR}-3)"], [f"{ADR}-30", f"X{ADR}-3", f"{ADR}-003"]),
    "10": (["10 ms", "10.5", "-10"], ["100", "210", "v10"]),
    "état": (["état", "états", "l'état"], ["etat", "État", "rétat"]),
    "索引": (["索引", "重建索引"], ["索 引"]),
    '"read cache"': (["Read cache", "read\ncache", "read caches"], ["bread cache", "read the cache"]),
}
"""The criterion's table: a word, the texts that hold it and those that do not."""
LETTER_EDGES = {
    "sign": (["\u00d7sign", "\u00f7sign", "\u00bfsign", "\u0590sign", "\u1dffsign", "\u2000sign", "_sign"],
             ["\u00c0sign", "\u00d6sign", "\u00d8sign", "\u00f6sign", "\u00f8sign", "\u058fsign", "\u1e00sign",
              "\u1fffsign", "e\u0301sign", "Zsign", "0sign"]),
    "\u1e00b": (["\u1e00b", "-\u1e00b"], ["a\u1e00b", "\u1e01b"]),
    "\u0590b": (["\u0590b", "a\u0590b"], ["\u0591b"]),
    "é": (["é", "éa"], ["aé", "É", "e\u0301"]),
}
"""The edges of the two ranges of letters, each a character: the two signs set aside, what stands just before and just
after each range, and a combining accent, which lies in the first one, so the word it precedes begins there no more.
The three words after `sign` start with a letter of the second range, with what follows the first range, and with an
accented letter."""
DIGIT_EDGES = {
    "v10": (["v10", "v10a", "v10.1", "V10"], ["v100", "v109"]),
    '"part 1"': (["part 1", "part\t1", "part  1."], ["part 10", "part 12"]),
    '".5"': ([".5", "10.5"], [".55"]),
}
"""Where a word ends with a digit, no digit follows, a phrase's end included; and a word that starts with a point is
found anywhere."""


@pytest.mark.parametrize("word,texts", [*MATCHES.items(), *LETTER_EDGES.items(), *DIGIT_EDGES.items()],
                         ids=[f"{name}-{at}" for name, table in (("table", MATCHES), ("letter", LETTER_EDGES),
                                                                 ("digit", DIGIT_EDGES)) for at in range(len(table))])
def test_where_a_word_matches(world, word, texts):
    # refs: AC-draft-5a42b7-1
    holding, without = texts
    found = kept(world, planted(world, [*holding, *without]), word)
    assert (sorted(set(found) - set(holding)), sorted(set(holding) - set(found))) == ([], []), \
        f"{word}: found where it does not begin, then missed where it does"


def test_the_reference_matches_where_the_criterion_says():
    # refs: AC-draft-5a42b7-1
    """Green control: the reference follows the criterion's table and the edges above."""
    for table in (MATCHES, LETTER_EDGES, DIGIT_EDGES):
        for text, (holding, without) in table.items():
            word, = words_read(text)
            assert [held for held in holding if not holds(word, f"so {held}")] == [], text
            assert [held for held in without if holds(word, f"so {held}")] == [], text
    assert begins(*words_read("sign"), "sign design Signs re-sign") == [0, 12, 21]


def words_of(count: int) -> str:
    return " ".join(f"w{number}x" for number in range(count))


def test_64_words_are_read_one_of_them_written_100_times(world):
    # refs: AC-draft-5a42b7-1
    row = answer(world, finding_repo(world), "adr", words_of(64) + " W0X" * 99)["stages"][-1]
    assert len(row["per_word"]) == 64, len(row["per_word"])


NO_WORD = ("a word other than a single letter", "a phrase between double quotes")


@pytest.mark.parametrize("operands,named", [
    (("?",), NO_WORD), (("a",), NO_WORD), (('""',), NO_WORD), (("",), NO_WORD), (("I", "'", "\u2014 t."), NO_WORD),
    ((words_of(65),), ("64", "one sentence")), (("cache", "\udcff"), ())],
    ids=["punctuation", "a-letter", "an-empty-phrase", "an-empty-operand", "letters-apart", "65-words", "not-utf-8"])
def test_a_text_that_no_query_can_read_is_refused(world, operands, named):
    # refs: AC-draft-5a42b7-1
    """That no Entry is read before the refusal is `test_find.py`'s, over the same texts."""
    error = refusal(world, finding_repo(world), "adr", "--", *operands)
    assert error["code"] == "E-FIND-QUERY", error
    assert [text for text in named if text not in error["next"]] == [], error["next"]


def test_an_empty_operand_over_every_registry_is_a_text_with_no_word(world):
    # refs: AC-draft-5a42b7-1
    """Green control: the command sends an empty operand as a text, never as no word asked."""
    assert refusal(world, finding_repo(world), "--every-registry", "--", "")["code"] == "E-FIND-QUERY"


def test_the_length_of_a_passage_and_its_words_are_those_of_the_text_served(world):
    # refs: AC-draft-5a42b7-1
    """A document with CR LF line ends: a phrase crosses its line end, whose two characters are one run."""
    repo = finding_repo(world)
    text = documents()[ADR_PATHS[1]].replace("Reads are slow.\n", "Reads are slow\n")
    (repo / ADR_PATHS[1]).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    found = answer(world, repo, "adr", '"slow a cache"')
    assert places(found["hits"]) == [(f"{ADR}-1.1", 7, 8)], found["hits"]
