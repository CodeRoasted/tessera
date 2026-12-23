"""The reference of the ranked `tessr find`: the words read, the words held, the order, the cap and the marks, written
from the text of ADR-36.2.3, ADR-36.2.6, ADR-36.2.7 and ADR-36.2.12 alone. It imports nothing of `tessr` and copies
none of its code: a test compares the two, so a rule read wrong by one is a difference, and never an agreement.

It is written to be read against the decision, slowly where that is plainer. What it leaves to its caller is the list
of passages, each with its text as it is served: `support.rankedrepo` reads them from files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Iterable, Sequence

WORDS_MAX = 64
ENTRY_PASSAGES = 3
SOFTENING = 256
"""The constant of a passage's worth, S² / (256 + L)."""
WHITE = "".join(map(chr, [*range(0x21), 0x7F]))
"""White space: the space and the ASCII control characters, in a query and in a passage."""
NO_BREAK = "\u00a0"
APOSTROPHES = "'\u2019"
PUNCTUATION = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~" + "\u2018\u201c\u201d\u00ab\u00bb\u2013\u2014\u2026"
"""What is dropped at the two ends of a word: every ASCII punctuation sign, and eight others."""
_FOLD = {upper: upper + 32 for upper in range(ord("A"), ord("Z") + 1)}


def folded(text: str) -> str:
    """`text` with the case of its ASCII letters lost, and nothing else: the same length, character for character."""
    return text.translate(_FOLD)


def is_digit(character: str) -> bool:
    return "0" <= character <= "9"


def is_letter(character: str) -> bool:
    """A letter, in the rule of where a word begins: an ASCII letter or digit, or a character from U+00C0 to U+058F or
    from U+1E00 to U+1FFF, the two signs × and ÷ aside."""
    if is_digit(character) or "a" <= folded(character) <= "z":
        return True
    if character in "\u00d7\u00f7":
        return False
    return "\u00c0" <= character <= "\u058f" or "\u1e00" <= character <= "\u1fff"


# -- the words of a query ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Word:
    """One word read: `text` as a JSON answer names it, and whether it was written as a phrase."""

    text: str
    phrase: bool = False

    @property
    def shown(self) -> str:
        """The word as the text output, a `filter` and a `next` write it."""
        return f'"{self.text}"' if self.phrase else self.text


def _pieces(text: str, separators: str) -> list[str]:
    out = [""]
    for character in text:
        if character in separators:
            out.append("")
        else:
            out[-1] += character
    return [piece for piece in out if piece]


def words_read(asked: str | Iterable[str]) -> list[Word]:
    """The words of a query, its operands joined by a space: a phrase between two double quotes, else the pieces that
    white space, a no-break space and an apostrophe separate, less the punctuation at their two ends; a single ASCII
    letter is none, and a word already read, its ASCII case aside, is read once."""
    text = asked if isinstance(asked, str) else " ".join(asked)
    read: list[Word] = []
    parts = text.split('"')
    if len(parts) % 2 == 0:  # the last quote is closed by nothing: it is punctuation
        parts[-2:] = [parts[-2] + '"' + parts[-1]]
    for place, part in enumerate(parts):
        if place % 2 == 1:
            phrase = " ".join(_pieces(part, WHITE))
            read += [Word(phrase, True)] if phrase else []
            continue
        for piece in _pieces(part, WHITE + NO_BREAK + APOSTROPHES):
            word = piece.strip(PUNCTUATION)
            if word and not (len(word) == 1 and "a" <= folded(word) <= "z"):
                read.append(Word(word))
    seen: set[str] = set()
    return [word for word in read if not (folded(word.text) in seen or seen.add(folded(word.text)))]


# -- the words a passage holds ---------------------------------------------------------------------------------------

def begins(word: Word, text: str) -> list[int]:
    """Every place of `text` where `word` begins: its characters stand there, ASCII case aside, each space of a phrase
    matching any run of white space; no letter just before it when it starts with a letter; no digit just after it when
    it ends with one."""
    low = folded(text)
    pieces = folded(word.text).split(" ") if word.phrase else [folded(word.text)]
    out = []
    at = low.find(pieces[0])
    while at >= 0:
        end: int | None = at + len(pieces[0])
        for piece in pieces[1:]:
            start = end
            while start < len(low) and low[start] in WHITE:
                start += 1
            if start == end or not low.startswith(piece, start):
                end = None
                break
            end = start + len(piece)
        if end is not None and not (is_letter(word.text[0]) and at > 0 and is_letter(text[at - 1])) \
                and not (is_digit(word.text[-1]) and end < len(text) and is_digit(text[end])):
            out.append(at)
        at = low.find(pieces[0], at + 1)
    return out


def holds(word: Word, text: str) -> bool:
    return bool(begins(word, text))


# -- the order -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Passage:
    """One passage: its Registry's key, its Entry's number, the Address of the deepest node that holds it, that node's
    depth, its file's path, its first and last lines there, and its text as it is served."""

    registry: str
    entry: int
    address: str
    depth: int
    path: str
    first: int
    last: int
    text: str

    @property
    def length(self) -> int:
        return len(self.text.encode("utf-8"))

    @property
    def place(self) -> tuple[str, int, int]:
        """What an answer says of a hit's place."""
        return self.address, self.first, self.last


@dataclass(frozen=True)
class Hit:
    """One passage kept, with the words it holds and those it lacks, in the query's order."""

    passage: Passage
    matched: tuple[str, ...]
    missing: tuple[str, ...]


class Tree:
    """The passages of every declared document of one tree: what a word's weight is counted over. They are put here in
    Address order: the registries as `passages` names them first, then the numbers, then the bytes of the document,
    whatever the nodes that hold them, so a passage a list or a section stands before comes after it."""

    def __init__(self, passages: Sequence[Passage]):
        registries = {key: at for at, key in enumerate(dict.fromkeys(passage.registry for passage in passages))}
        self.passages = sorted(passages, key=lambda item: (registries[item.registry], item.entry, item.first))
        self._held: dict[Word, frozenset[int]] = {}

    def holding(self, word: Word) -> frozenset[int]:
        """The places of the passages that hold `word`."""
        key = Word(folded(word.text), word.phrase)
        if key not in self._held:
            self._held[key] = frozenset(at for at, passage in enumerate(self.passages) if holds(word, passage.text))
        return self._held[key]

    def weight(self, word: Word) -> int:
        """The count of bits of N // n, 0 for a word that no passage holds."""
        held = len(self.holding(word))
        return len(bin(len(self.passages) // held)) - 2 if held else 0

    def asked(self, text: str | Iterable[str], kept: Callable[[Passage], bool] = lambda passage: True,
              every: bool = False, order: str = "rank") -> Asked:
        return Asked(self, words_read(text), kept, every, order)


class Asked:
    """What a query answers over a tree: `kept` what its filters of stages 1 to 3 keep, `every` for `--all`."""

    def __init__(self, tree: Tree, words: list[Word], kept: Callable[[Passage], bool], every: bool, order: str):
        self.tree, self.words, self.every = tree, words, every
        self.searched = [at for at, passage in enumerate(tree.passages) if kept(passage)]
        counted = {at: [word for word in words if at in tree.holding(word)] for at in self.searched}
        self.per_word = {word.text: sum(1 for held in counted.values() if word in held) for word in words}
        self.any_word = sum(1 for held in counted.values() if held)
        self.every_word = sum(1 for held in counted.values() if len(held) == len(words))
        self.best = max(map(len, counted.values()), default=0)
        self.held_by_none = [word.text for word in words if not self.per_word[word.text]]
        found = [at for at, held in counted.items() if held and (not every or len(held) == len(words))]
        weights = {word: tree.weight(word) for word in words}

        def rank(at: int) -> tuple:
            said = sum(weights[word] for word in counted[at])
            return len(counted[at]) < len(words), -Fraction(said * said, SOFTENING + tree.passages[at].length), at

        def hit(at: int) -> Hit:
            return Hit(tree.passages[at], tuple(word.text for word in words if word in counted[at]),
                       tuple(word.text for word in words if word not in counted[at]))

        self.uncapped = [hit(at) for at in sorted(found, key=rank if order == "rank" else None)]
        """Every passage kept, in the query's order, before the cap of an Entry."""
        self.hits: list[Hit] = []
        self.held_back: list[Hit] = []
        taken: dict[tuple[str, int], int] = {}
        for item in self.uncapped:
            entry = item.passage.registry, item.passage.entry
            taken[entry] = taken.get(entry, 0) + 1
            (self.held_back if order == "rank" and taken[entry] > ENTRY_PASSAGES else self.hits).append(item)

    @property
    def places(self) -> list[tuple[str, int, int]]:
        return [hit.passage.place for hit in self.hits]

    @property
    def partial(self) -> dict | None:
        """The answer's `partial`, None where a passage searched holds every word."""
        if self.every_word:
            return None
        return {"words": len(self.words), "best": self.best, "held_by_none": self.held_by_none}

    @property
    def read_on(self) -> Hit | None:
        """The first passage in rank order that the cap held back and that holds every word: the `next` of its record."""
        return next((hit for hit in self.held_back if not hit.missing), None)

    def shown_line(self, passage: Passage) -> int:
        """The line a passage too long to show is cut around, counted from 0 in it: the first of those on which words of
        the greatest summed weight begin."""
        worth = [0] * (passage.text.count("\n") + 1)
        for word in self.words:
            for line in {passage.text.count("\n", 0, at) for at in begins(word, passage.text)}:
                worth[line] += self.tree.weight(word)
        return worth.index(max(worth))


def substrings(text: str, words: Sequence[str]) -> bool:
    """Whether a search that wants every word, found anywhere, keeps `text` for words of lower-case ASCII letters: the
    rule of the build before the ranked search, which AC-draft-5a42b7-5 relates to `--all`."""
    assert all(re.fullmatch("[a-z]{2,}", word) for word in words), words
    return all(word in folded(text) for word in words)
