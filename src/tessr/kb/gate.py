"""How the residue gate reads (ADR-30.2.5): whether a withheld thing stands in a string, decided on what the string says
and never on the forms that could say it. A string and each withheld thing go through the same three steps, `readings`
then `Words`, and are compared word by word (`Gate.standing`). What is looked for is `withheld`'s, and where, `residue`'s."""

from __future__ import annotations

import html
import re
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import cached_property
from string import ascii_lowercase, ascii_uppercase
from typing import Any
from urllib.parse import unquote

from ..foundation.slug import casefold, character_class, nfc

REFERENCE = re.compile(r"&(?:#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)")
PERCENT = re.compile(r"(?:%[0-9a-fA-F]{2})+")
FORMAT = re.compile(f"[{character_class('f')}]+")
COMPOSED = re.compile(r"[\x20-\x7f]?[^\x00-\x7f]+")
"""A run that composition may change: no character composes with an ASCII one before it, but that one."""
WRITTEN_BREAK = re.compile(r"\\[ntr]")
TAG = re.compile(r"</?[A-Za-z][^<>]*>")
MARKUP = re.compile(r"[*`~]|!?\[|\](?:\((?:[^()]++|\([^()]*\))*+\)|\[[^\[\]]*\])?")
"""A link's brackets and its destination, then a mark: one pass, as neither starts or ends inside the other."""
CASED, UNCASED = (re.compile(f"[{character_class(codes)}]") for codes in ("LdN", "o"))
"""A digit, or a letter that has a case; and a letter that has none, which is a word by itself."""
ZEROS = re.compile(r"0(?<![0-9]0)0*(?=[0-9])")
BLANK = re.compile(rf"[\t-\r\x1c-\x1f\x85{character_class('zs')}]")
RUN, LETTER = re.compile(rf"[0-9A-Za-z{character_class('LdNo')}]+"), re.compile(f"[{character_class('Lo')}]")
"""A longest sequence of letters and digits; and a letter."""
ASCII_WORD = re.compile(r"[0-9A-Za-z]+")
BEYOND_ASCII = re.compile(r"[^\x00-\x7f]+")
LOWER = str.maketrans(ascii_uppercase, ascii_lowercase)


@dataclass(frozen=True)
class Traced:
    """A string being read, and, when `lines` is held, the line of its source that each character came from."""

    text: str
    lines: Sequence[int] | None = None

    def sub(self, pattern: re.Pattern[str], new: str | Callable[[str], str]) -> Traced:
        if self.lines is None:
            return Traced(pattern.sub(new if isinstance(new, str) else lambda match: new(match[0]), self.text))
        if pattern.search(self.text) is None:
            return self
        out: list[str] = []
        lines: list[int] = []
        at = 0
        for match in pattern.finditer(self.text):
            put = new if isinstance(new, str) else new(match[0])
            out += [self.text[at:match.start()], put]
            lines += self.lines[at:match.start()]
            lines += [self.lines[match.start()]] * len(put)
            at = match.end()
        return Traced("".join([*out, self.text[at:]]), [*lines, *self.lines[at:]])


def referred(written: str) -> str:
    """The character a reference stands for, as HTML reads it in text: a control character too, which `html` drops."""
    return html.unescape(written) or chr(int(written[3:].rstrip(";"), 16) if written[2] in "xX" else
                                         int(written[2:].rstrip(";")))


def decoded(read: Traced) -> Traced:
    """Step 1: character references and percent-escapes undone until none is left, the format characters dropped, then
    the text composed."""
    while "&" in read.text or "%" in read.text:
        after = read.sub(REFERENCE, referred).sub(PERCENT, unquote)
        if after.text == read.text:
            break
        read = after
    if read.text.isascii():
        return read
    read = read.sub(FORMAT, "")
    composed = {run: nfc(run) for run in {*COMPOSED.findall(read.text)}}
    return read if all(run == after for run, after in composed.items()) else read.sub(COMPOSED, composed.__getitem__)


def bare(read: Traced, tag: str) -> Traced:
    """`read` with its markup out, `tag` in place of each HTML tag."""
    return read.sub(TAG, tag).sub(MARKUP, "")


def readings(read: Traced) -> list[Traced]:
    """Steps 1 and 2: the string as decoded; with its markup out; and with a space for each HTML tag and each line break
    a diagram's label writes, its markup out."""
    first = decoded(read)
    return [first, bare(first, ""), bare(first.sub(WRITTEN_BREAK, " "), " ")]


def folded(text: str) -> str:
    """`text` in one case, by full case folding."""
    return BEYOND_ASCII.sub(lambda run: casefold(run[0]), text.translate(LOWER))


def word_pattern(beyond: str) -> re.Pattern[str]:
    """A word, in a text whose characters outside ASCII are those of `beyond`: a class of the few a text holds is read
    many times faster than one of every letter."""
    alone = "".join(UNCASED.findall(beyond))
    return re.compile(f"[0-9A-Za-z{''.join(CASED.findall(beyond))}]+" + (f"|[{alone}]" if alone else ""))


class Words:
    """Step 3 over one reading: its words, a run of digits without its leading zeros."""

    def __init__(self, read: Traced):
        self.text, self.lines = read.text, read.lines

    @cached_property
    def pattern(self) -> re.Pattern[str]:
        return ASCII_WORD if self.text.isascii() else word_pattern("".join(sorted({*"".join(BEYOND_ASCII.findall(self.text))})))

    @cached_property
    def exact(self) -> tuple[str, ...]:
        return tuple(ZEROS.sub("", " ".join(self.pattern.findall(self.text))).split())

    @cached_property
    def lowered(self) -> tuple[str, ...]:
        """The words in one case."""
        return tuple(folded(" ".join(self.exact)).split())

    @cached_property
    def spans(self) -> list[tuple[int, int]]:
        return [match.span() for match in self.pattern.finditer(self.text)]

    def between(self, at: int) -> str:
        """What parts the word `at` from the one before it; nothing where there is none before, or no word `at`."""
        return self.text[self.spans[at - 1][1]:self.spans[at][0]] if 0 < at < len(self.spans) else ""

    def tied(self, at: int) -> bool:
        """Whether a `-` or a `_` alone makes one longer name of the word `at` and the one before it."""
        return self.between(at) in ("-", "_")

    def numbered(self, at: int) -> bool:
        """Whether the word `at` is a number written after the one before it and a `-`."""
        return self.between(at) == "-" and self.exact[at].isdecimal() and self.exact[at].isascii()

    def scoped(self, at: int, scope: str | None) -> bool:
        """Whether the word `at` is written after this repository's `scope` and `::`."""
        said = Words(Traced(scope or "")).exact
        return bool(said) and self.exact[max(at - len(said), 0):at] == said and self.between(at) == "::" \
            and not self.tied(at - len(said)) and not self.blank(at - len(said), at)

    def blank(self, first: int, end: int, but: int = 0) -> bool:
        """Whether a blank stands between two of the words `[first, end)`, before the `but`-th aside."""
        return any(BLANK.search(self.between(at)) for at in range(first + 1, end) if at != first + but)


def words_of(read: Traced) -> list[Words]:
    """The three readings of a string, cut into words, two that are equal being one."""
    held: dict[str, Words] = {}
    return [held.setdefault(reading.text, Words(reading)) for reading in readings(read)]


def distinct(text: str) -> Iterable[Words]:
    return dict.fromkeys(words_of(Traced(text)))


PATH, SLUG, ANCHOR, ADDRESS, NAME, TITLE, SEEN = "path", "slug", "anchor", "address", "name", "title", "seen"
"""How the words of a thing must stand (step 4): a `NAME` and a `TITLE` in their own case, whatever parts them, and a
title that is only `SEEN` in any case; the others in any case, with no blank between them."""
PARTED_BY_ANY = (NAME, TITLE, SEEN)
SLASHES = ("/", "\\")


@dataclass(frozen=True)
class Longer:
    """A longer shown thing: its `words`, of which a withheld one's start at `offset`, and whether it holds a `blank`."""

    offset: int
    words: tuple[str, ...]
    blank: bool


@dataclass(frozen=True)
class Thing:
    """One reading of one thing the view withholds: `node`, the withheld node, file or Registry it stands for; `said`,
    the thing as the repository writes it; its `words`, in one case but a name's and a title's; `kind`, how they must
    stand. Of a path: `blank`, whether it holds one; `whole`, whether a word tied to it makes it another name; `last`, the
    word its last name starts at, where it is a place only beside a slash, `edges` what that name writes before its first
    word and after its last. `split`, the word of an Address before which a blank may stand; `starts`, whether a name is
    also a prefix, and so may start an Address; `shown`, each anchor of a shown heading that has its words; `longer`, the
    shown things it is no hit inside."""

    node: str
    said: str
    words: tuple[str, ...]
    kind: str
    blank: bool = False
    whole: bool = False
    last: int | None = None
    edges: tuple[str, str] = ("", "")
    split: int = 0
    starts: bool = False
    shown: tuple[str, ...] = ()
    longer: tuple[Longer, ...] = ()

    def stands(self, words: Words, first: int, scope: str | None) -> bool:
        """Step 4: whether the thing, whose words in one case are those of `words` from `first` on, stands there, `scope`
        being this repository's."""
        end = first + len(self.words)
        own_case = self.kind in (NAME, TITLE)
        source = words.exact if own_case else words.lowered
        if own_case and source[first:end] != self.words:
            return False
        if self.kind not in PARTED_BY_ANY and not self.blank and words.blank(first, end, self.split):
            return False
        before, after = words.spans[first][0], words.spans[end - 1][1]
        if self.kind in (NAME, ADDRESS) and words.text.endswith("::", 0, before) and not words.scoped(first, scope) \
                or self.starts and words.numbered(end):
            return False
        closed = end + words.numbered(end)
        anchor = words.text.endswith(("#", "#" + self.edges[0]), 0, before) and not words.tied(closed)
        if self.kind == ANCHOR and not anchor:
            return False
        if anchor and (closed == len(words.spans) or words.between(closed)) and any(
                folded(words.text[max(before - len(self.edges[0]) - 1, 0):after]).replace("_", "-").endswith("#" + shown) for shown in self.shown):
            return False
        if self.whole and (words.tied(first) or words.tied(end)):
            return False
        if self.last is not None and not (
                words.text.endswith((*SLASHES, *(slash + self.edges[0] for slash in SLASHES)), 0,
                                    words.spans[first + self.last][0])
                or words.text.startswith((*SLASHES, *(self.edges[1] + slash for slash in SLASHES)), after)):
            return False
        return not any(offset <= first and source[first - offset:first - offset + len(other)] == other
                       and (own_case or blank or not words.blank(first - offset, first - offset + len(other)))
                       for offset, other, blank in ((one.offset, one.words, one.blank) for one in self.longer))


class Said:
    """A string as the gates read it, once for them all: `lines` gives the line of its source each character came from."""

    def __init__(self, text: str, lines: Callable[[], Sequence[int]]):
        self.text, self.lines = text, lines

    @cached_property
    def read(self) -> list[Words]:
        return [*distinct(self.text)]

    @cached_property
    def traced(self) -> list[Words]:
        return [*dict.fromkeys(words_of(Traced(self.text, self.lines())))]


class Gate:
    """Withheld things looked for in a string (`standing`), in this repository's `scope`: each is indexed by the one of
    its words that the fewest things hold, so a word of a string is compared with the things it may be of and no other."""

    def __init__(self, things: Iterable[Thing], scope: str | None):
        held = {thing: tuple(folded(" ".join(thing.words)).split()) for thing in things}
        shared = Counter(word for words in held.values() for word in {*words})
        self.scope = scope
        self.by_word: dict[str, list[tuple[int, tuple[str, ...], Thing]]] = {}
        for thing, words in held.items():
            at = min(range(len(words)), key=lambda at: (shared[words[at]], at))
            self.by_word.setdefault(words[at], []).append((at, words, thing))

    def standing(self, said: Said) -> dict[tuple[int, str], Thing]:
        """The things that stand in `said`: each withheld node once a line, by the longest of its things there, at
        `(line, node)`."""
        found: dict[tuple[int, str], Thing] = {}
        for number, words in enumerate(said.read if self.by_word else ()):
            source = words.lowered
            for place, word in [(place, word) for place, word in enumerate(source) if word in self.by_word]:
                for at, sought, thing in self.by_word[word]:
                    first = place - at
                    if first >= 0 and source[first:first + len(sought)] == sought and thing.stands(words, first, self.scope):
                        line = said.traced[number].lines[words.spans[first][0]]
                        longest(found, (line, thing.node), thing)
        return found


def longest(found: dict[Any, Thing], place: Any, thing: Thing) -> None:
    """`thing` held at `place` unless a longer one is, or one as long that comes first in the order of code points."""
    if place not in found or (-len(thing.said), thing.said) < (-len(found[place].said), found[place].said):
        found[place] = thing
