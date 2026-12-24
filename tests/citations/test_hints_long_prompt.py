"""A long prompt costs the Prompt hint its length, never its length once per title (AC-600, ADR-22), and the answer is the one
the hint gave before it was made so.

- **The same answer**: over generated prompts, the hint's answer is byte for byte the frozen matcher's
  (`support.hint_reference`). Two sources: a generated set of documents and names, whose prose the prompts are cut
  from; and titles over a vocabulary of a few words, where runs repeat, overlap and tie.
- **The cost**, counted and never timed (`support.hint_source.work`): what a longer prompt adds is the same whatever the
  titles, and twice the length adds twice the work whatever the spans in it."""

from __future__ import annotations

import functools
import json
import random
import re
from collections import Counter

import pytest

from support import hint_reference
from support.hint_source import Entry, Work, answered, frozen_titles, source, work
from tessr.engine.imported import Imported
from tessr.foundation import notes

ACCENTS = {"a": "\u00e0", "e": "\u00e9", "i": "\u0131", "o": "o\u0308", "s": "\u017f", "f": "\uff46", "c": "\u00e7"}
"""A letter written otherwise: precomposed, dotless, with a combining mark, long, full width."""
WORDS = ("ledger", "ledgers", "commit", "commits", "of", "the", "entry", "policy")


def same_answer(graph: Imported, table: hint_reference.Titles, prompt: str) -> dict:
    """The hint's answer, held to the frozen matcher's byte for byte."""
    before = json.dumps(hint_reference.hint(graph, prompt, lambda: table), ensure_ascii=False)
    now = answered(graph, prompt)
    assert json.dumps(now, ensure_ascii=False) == before, (
        f"the answer of a prompt of {len(prompt)} characters changed: {prompt[:400]!r}")
    return now


VOCABULARY = tuple("""anchor archive author baseline branch cache canal charter citation clause clone column commit counter
cursor declare digest document draft editor engine entry epoch failure fence floor folder ghost guide harbor heading history
identity journal kernel lantern ledger line mark merge message mirror moves notice number option order owner path pending
policy prefix prompt quota reader record refusal registry release remote reset review revision row ruling schema scope
section shape stamp status storage table template title token tree tunnel validate verdict version warning window witness
résumé naïve ﬁle Straße""".split())
"""The words of the generated documents, some of them written with letters a slug folds or drops."""
JOINING = ("a", "and", "by", "for", "in", "is", "it", "its", "no", "of", "on", "one", "or", "the", "to", "what", "when", "with")


@functools.cache
def documents() -> tuple[Imported, list[str], tuple[list[str], list[str]]]:
    """A source of generated documents and names, the documents' paragraphs, and what a prompt writes of it: its
    titles, then its names. A paragraph holds what prose does: a line's break, a list, code, a quote, a link, an
    address, a title of another document whole or in part."""
    rng = random.Random("documents")

    def phrase(least: int, most: int) -> str:
        words = [rng.choice(VOCABULARY if at % 2 == 0 or rng.random() < 0.5 else JOINING)
                 for at in range(rng.randint(least, most))]
        return " ".join(words)

    titles = [phrase(1, 9).capitalize() for _ in range(48)]
    sections = [tuple(phrase(1, 7).capitalize() for _ in range(rng.randint(0, 5))) for _ in titles]
    names = [(phrase(1, 3).capitalize(), *(phrase(1, 2) for _ in range(rng.randint(0, 2)))) for _ in range(30)]
    written = [*titles, *(title for held in sections for title in held), *(name for held in names for name in held)]
    pieces = [lambda: phrase(3, 12), lambda: phrase(3, 12), lambda: rng.choice(written),
              lambda: cut(rng, rng.choice(written)), lambda: f"`{rng.choice(written)}`", lambda: f'"{phrase(1, 5)}"',
              lambda: f"[{phrase(1, 4)}](../docs/{rng.choice(VOCABULARY)}.md#{rng.choice(VOCABULARY)})", lambda: address(rng),
              lambda: f"**{phrase(1, 3)}** \u2014 {phrase(1, 4)}", lambda: f"```\n$ {phrase(2, 5)}\n```", lambda: f"\n- {phrase(2, 8)}"]

    def paragraph() -> str:
        return rng.choice([" ", ", ", ". ", "\n"]).join(rng.choice(pieces)() for _ in range(rng.randint(2, 14)))

    texts = [[paragraph() for _ in range(rng.randint(1, 8))] for _ in titles]
    graph = source([Entry(title, held, "\n\n".join(text)) for title, held, text in zip(titles, sections, texts)], names)
    return (graph, [each for text in texts for each in text],
            ([title for one, held in zip(titles, sections) for title in (one, *held)],
             [name for held in names for name in held]))


def misspelt(rng: random.Random, text: str) -> str:
    """`text` with one letter of one of its words of 6 letters or more, but the first, another."""
    long = [match for match in re.finditer(r"[a-z]{6,}", text, re.IGNORECASE)]
    if not long:
        return text
    word = rng.choice(long)
    at = rng.randrange(word.start() + 1, word.end())
    return text[:at] + rng.choice("qxz") + text[at + 1:]


def cut(rng: random.Random, text: str) -> str:
    """A run of `text`'s words, at least one."""
    held = text.split(" ")
    first = rng.randrange(len(held))
    return " ".join(held[first:rng.randrange(first, len(held)) + 1])


def overlapping(rng: random.Random, text: str, other: str) -> str:
    """`text` running into `other`: its words, then `other`'s, the word where they meet written once."""
    left, right = text.split(" "), other.split(" ")
    return " ".join([*left[:rng.randrange(len(left)) + 1], *right[rng.randrange(len(right)):]])


WRITTEN = {
    "whole": lambda rng, text, _: text,
    "cut": lambda rng, text, _: cut(rng, text),
    "code": lambda rng, text, _: f"`{text}`",
    "quoted": lambda rng, text, _: f'"{text}"',
    "misspelt": lambda rng, text, _: misspelt(rng, text),
    "misspelt code": lambda rng, text, _: f"`{misspelt(rng, text)}`",
    "misspelt in a quote": lambda rng, text, _: f'"so {misspelt(rng, text)}"',
    "overlapping": overlapping,
    "repeated": lambda rng, text, _: " ".join([text] * rng.randint(2, 4)),
    "stuttered": lambda rng, text, _: " ".join(word for word in text.split(" ") for _ in range(rng.randint(1, 2))),
    "across lines": lambda rng, text, _: re.sub(" ", lambda _: rng.choice([" ", "\n", "\r\n", "  ", "\n\n"]), text),
    "upper": lambda rng, text, _: text.upper(),
    "hyphened": lambda rng, text, _: text.replace(" ", "-"),
    "accented": lambda rng, text, _: "".join(ACCENTS.get(char, char) if rng.random() < 0.3 else char for char in text),
    "plural": lambda rng, text, _: " ".join(word + "s" for word in text.split(" ")),
    "in a path": lambda rng, text, _: f"docs/{text}/{text}.md",
    "left open": lambda rng, text, _: rng.choice(['"', "`", "```\n", "    "]) + text,
}
"""How a prompt writes a title or a name, the second title there for the ways that join two."""


def address(rng: random.Random) -> str:
    """An address-shaped span: a held one, a padded, former, undeclared, Global or absent one, with a section or not."""
    number, section = rng.choice([1, 2, 7, 11, 999]), rng.choice(["", "", ".1", ".2", ".nowhere"])
    prefix = rng.choice(["DEC", "DEC", "dec", "DE", "OLD", "NAME", "UTF"])
    return f"{prefix}-{rng.choice(['', '', '00'])}{number}{section}"


def prompt_of(rng: random.Random, length: int, prose: list[str], written: tuple[list[str], ...], ways: Counter) -> str:
    """A prompt of `length` characters: paragraphs of `prose`, cut anywhere, with what `written` holds, titles
    and names, and addresses between them, each way counted in `ways`."""
    pieces, size = [], 0
    while size < length:
        roll = rng.random()
        if roll < 0.45:
            paragraph = rng.choice(prose)
            start = rng.randrange(len(paragraph))
            piece = paragraph[start:start + rng.randint(5, 40 + length // 20)]
        elif roll < 0.9:
            way = rng.choice(list(WRITTEN))
            ways[way] += 1
            piece = WRITTEN[way](rng, rng.choice(rng.choice(written)), rng.choice(rng.choice(written)))
        else:
            piece = address(rng)
        pieces.append(piece)
        size += len(piece) + 1
    return rng.choice([" ", " ", "\n"]).join(pieces)[:length]


LENGTHS = (0, 1, 2, 20, 74, 200, 600, 2_000, 8_000)
COVERED = 200
"""The length whose prompts are checked to hold every way of writing a title and to give an item of every class."""
PAST_THE_INPUT = (32_767, 32_768, 32_769, 40_000)
"""Characters: at 32 768 bytes read, one that is not ASCII puts the cut elsewhere."""


@pytest.mark.parametrize("length", [*LENGTHS, *PAST_THE_INPUT])
def test_adr22_the_answer_over_prose_that_writes_titles_names_and_addresses_is_unchanged(length):
    graph, prose, written = documents()
    table = frozen_titles(graph)
    rng, ways, classes = random.Random(f"prose {length}"), Counter(), Counter()
    for _ in range(72 if length <= COVERED else 24 if length in LENGTHS else 2):
        answer = same_answer(graph, table, prompt_of(rng, length, prose, written, ways))
        classes.update(item["class"] for item in answer["items"])
        classes["not shown"] += answer["not_shown"]
    if length == COVERED:
        assert set(ways) == set(WRITTEN), sorted(set(WRITTEN) - set(ways))
        assert set(classes) == {"address", "name", "title", "near", "unresolved", "not shown"}, classes


@pytest.mark.parametrize("slugs", ["ascii", "unicode"])
def test_adr22_the_answer_where_titles_share_their_few_words_is_unchanged(slugs):
    """Titles, sections and names of 1 to 6 words out of `WORDS`, and prompts of the same words: a run occurs many
    times, in several titles, whole in one and cut in another, and the anchor lies inside it or not."""
    rng, titled = random.Random(f"few words {slugs}"), Counter()

    def phrase(least: int, most: int) -> str:
        return " ".join(rng.choice(WORDS) for _ in range(rng.randint(least, most)))

    for _ in range(60):
        graph = source([Entry(phrase(1, 6), (phrase(3, 4),), phrase(0, 6)) for _ in range(rng.randint(1, 8))],
                       [(phrase(1, 2),) for _ in range(rng.randint(0, 2))], slugs)
        table = frozen_titles(graph)
        for _ in range(40):
            text = rng.choice([" ", " ", "\n", "-", " \u00e9 "]).join(phrase(1, 4) for _ in range(rng.randint(1, 5)))
            answer = same_answer(graph, table, WRITTEN[rng.choice(list(WRITTEN))](rng, text, phrase(1, 4)))
            titled.update(item["why"].partition(' "')[0] for item in answer["items"] if item["class"] == "title")
    assert set(titled) == {"title words", "section title"} and min(titled.values()) > 100, titled


HELD = 40
"""The titles whose first two words, and the sections whose every word, the prompt of a cost test holds."""
ENTRIES = [*(Entry(f"amber{at} basin{at} the cedar{at}") for at in range(HELD)),
           Entry("Notes", (), " ".join(f"the cedar{at}" for at in range(HELD)))]
"""The last one's text uses each `cedar` once more, so a title's anchor (ADR-22.2.1) is the two words
the prompt holds."""
SECTIONS = [Entry(f"Number {at}", (f"echo{at} fjord{at} the grove{at}",)) for at in range(HELD)]
UNTITLED = [Entry("Notes")]


def added(entries: list[Entry], prompt, length: int, names: list[tuple[str, ...]] = ()) -> Work:
    """What doubling a prompt of `length` words of filler adds to the hint's work over `entries` and `names`."""
    graph = source(entries, names)
    answered(graph, "read the title table")
    short, long = (work(lambda text: answered(graph, text), prompt(size)) for size in (length, 2 * length))
    return Work(*(after - before for before, after in zip(short, long)))


def within(every: Work, few: Work) -> bool:
    """Whether each meter of `every` is at most 1.2 times the same one of `few`."""
    return all(more <= 1.2 * less for more, less in zip(every, few))


@pytest.mark.parametrize("filler", ["lorem", "the"])
def test_ac600_a_longer_prompt_costs_the_same_however_many_titles_it_holds(filler):
    """The filler is a word no title holds, then a word every title holds, alone, so no longer run comes of it."""
    def prompt(size: int) -> str:
        return " ".join([*(f"amber{at} basin{at}" for at in range(HELD)), *[f"{filler} x"] * size])

    assert answered(source(ENTRIES), prompt(1))["not_shown"] == HELD - notes.MAX_ITEMS, "a title is not held"
    none, every = added(UNTITLED, prompt, 100), added(ENTRIES, prompt, 100)
    assert within(every, none), f"200 more words cost {none} with no title held and {every} with {HELD}"


def test_ac600_no_pattern_is_run_over_the_prompt_for_each_title():
    prompt = " ".join(f"amber{at} basin{at}" for at in range(HELD))
    runs = [work(lambda text: answered(graph, text), prompt).scans
            for graph in (source(ENTRIES[HELD - 1:]), source(ENTRIES)) if answered(graph, "read the title table")]
    assert runs[1] - runs[0] < HELD - 1, f"{runs} runs of a pattern with 1 title held and {HELD}"


@pytest.mark.parametrize("filler", ["lorem", "the"])
def test_ac600_a_longer_prompt_costs_the_same_however_many_sections_it_holds(filler):
    """The words of each section's title stand at both ends of the prompt, so its item spans the filler: the items a
    hint shows quote it, `notes.MAX_ITEMS` of them, and no other reads it."""
    def prompt(size: int) -> str:
        return " ".join([*(f"echo{at} fjord{at} the" for at in range(HELD)), *[f"{filler} x"] * size,
                         *(f"grove{at}" for at in range(HELD))])

    assert answered(source(SECTIONS), prompt(1))["not_shown"] == HELD - notes.MAX_ITEMS, "a section is not held"
    few, every = added(SECTIONS[:notes.MAX_ITEMS], prompt, 100), added(SECTIONS, prompt, 100)
    assert within(every, few), (
        f"200 more words cost {few} with {notes.MAX_ITEMS} sections held and {every} with {HELD}")


def test_adr22_a_longer_prompt_costs_the_same_however_many_names_share_its_words():
    """Each name is the word the filler repeats, then a word of its own, which the prompt holds once, away from it."""
    def prompt(size: int) -> str:
        return " ".join([*(f"cove{at} or" for at in range(HELD)), *["harbor or"] * size])

    names = [(f"harbor cove{at}",) for at in range(HELD)]
    assert [item["address"] for item in answered(source(UNTITLED, names), "the harbor cove7")["items"]] == ["NAME-8"]
    one, every = added(UNTITLED, prompt, 100, names[:1]), added(UNTITLED, prompt, 100, names)
    assert every.steps <= 1.2 * one.steps, f"200 more words cost {one} with 1 name and {every} with {HELD}"
    assert every.read <= 1.2 * one.read, (one, every)


def test_adr22_a_misspelt_word_twice_as_long_costs_twice_the_work():
    """A word of n, 2n and 4n letters, its last one wrong, under the 64 characters a name's word
    may hold: an edit distance counted on a table of the two words grows with the square of their length."""
    def spent(size: int) -> Work:
        graph = source(UNTITLED, [("h" * size + "a",)])
        written = f"the {'h' * size}q"
        [item] = answered(graph, written)["items"]
        assert (item["address"], item["class"]) == ("NAME-1", "near"), item
        return work(lambda text: answered(graph, text), written)

    small, twice, fourfold = map(spent, (15, 30, 60))
    assert fourfold.steps - twice.steps <= 2.2 * (twice.steps - small.steps), (small, twice, fourfold)


NEAR = {"quoted spans": "`zebra` or ",
        "quoted addresses": "`DEC-1` or ",
        "misspellings among quoted spans": "harbar `zz` ",
        "misspellings among addresses": "harbar DEC-1 ",
        "every kind mixed": "`zebra` DEC-1 UTF-8 harbor harbar or "}
LINEAR = {"words": "zebra or ", "addresses": "DEC-1 or ", "absent addresses": "UTF-8 or ", "names": "harbor or ",
          "misspellings": "harbar or "}
REPEATS = 100


@pytest.mark.parametrize("kind", [*NEAR, *LINEAR])
def test_ac600_twice_the_spans_cost_twice_the_work(kind):
    """The spans repeated n, 2n and 4n times: a work that grows with the length adds twice as much the second time, one
    that grows with its square four times as much."""
    graph = source([Entry("Shutters")], [("harbor",)])
    answered(graph, "read the title table")
    small, twice, fourfold = (work(lambda text: answered(graph, text), {**NEAR, **LINEAR}[kind] * count)
                              for count in (REPEATS, 2 * REPEATS, 4 * REPEATS))
    for meter, at_first, then, at_last in zip(Work._fields, small, twice, fourfold):
        assert at_last - then <= 2.2 * (then - at_first), (
            f"{kind}: {REPEATS}, {2 * REPEATS} and {4 * REPEATS} of them cost {at_first}, {then} and {at_last} {meter}")


def test_the_same_prompt_counts_the_same_work_twice():
    graph = source(ENTRIES)
    answered(graph, "read the title table")
    first, second = (work(lambda text: answered(graph, text), "amber1 basin1 and `zebra`") for _ in range(2))
    assert first == second and min(first) > 0, (first, second)
