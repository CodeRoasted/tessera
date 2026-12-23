"""The residue gate (ADR-30.2.5): whether a withheld thing stands in a string, decided on what the string says and never
on the forms that could say it. A string and each withheld thing go through the same three steps, `readings` then
`Words`, and are compared word by word (`Gate.standing`)."""

from __future__ import annotations

import html
import posixpath
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Any
from urllib.parse import unquote

from ..foundation.slug import casefold

REFERENCE = re.compile(r"&(?:#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)")
PERCENT = re.compile(r"(?:%[0-9a-fA-F]{2})+")
WRITTEN_BREAK = re.compile(r"\\[ntr]")
TAG = re.compile(r"</?[A-Za-z][^<>]*>")
BRACKETS = re.compile(r"!?\[|\](?:\((?:[^()]++|\([^()]*\))*+\)|\[[^\[\]]*\])?")
MARKS = re.compile(r"[*`~]")
WORD = re.compile(r"[^\W_]+")
ZEROS = re.compile(r"(?<!\d)0+(?=\d)")
BLANK = re.compile(r"\s")
BEYOND_ASCII = re.compile(r"[^\x00-\x7f]+")
SCOPE_BEFORE = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)?::\Z")
LINE = re.compile(r"[^\n]*\n|[^\n]+")
FOLDER_FILE = "README.md"
"""The file a host shows for its folder, and a name every folder's file has."""


@dataclass(frozen=True)
class Traced:
    """A string being read, and, when `lines` is held, the line of its source that each character came from."""

    text: str
    lines: Sequence[int | None] | None = None

    def sub(self, pattern: re.Pattern[str], new: str | Callable[[str], str]) -> Traced:
        def written(match: re.Match[str]) -> str:
            return new if isinstance(new, str) else new(match[0])

        if self.lines is None:
            return Traced(pattern.sub(written if callable(new) else new, self.text))
        out: list[str] = []
        lines: list[int | None] = []
        at = 0
        for match in pattern.finditer(self.text):
            put = written(match)
            out += [self.text[at:match.start()], put]
            lines += self.lines[at:match.start()]
            if match.start() < match.end():
                lines += [self.lines[match.start()]] * len(put)
            at = match.end()
        return Traced("".join([*out, self.text[at:]]), [*lines, *self.lines[at:]])


def decoded(read: Traced) -> Traced:
    """Step 1: character references and percent-escapes undone until none is left, the text composed, its format
    characters dropped."""
    while "&" in read.text or "%" in read.text:
        after = read.sub(REFERENCE, html.unescape).sub(PERCENT, unquote)
        if after.text == read.text:
            break
        read = after
    if read.text.isascii():
        return read
    if not unicodedata.is_normalized("NFC", read.text):
        read = read.sub(LINE, lambda line: unicodedata.normalize("NFC", line))
    formats = "".join(char for char in set(read.text) if unicodedata.category(char) == "Cf")
    return read.sub(re.compile(f"[{re.escape(formats)}]"), "") if formats else read


def bare(read: Traced, tag: str) -> Traced:
    """`read` with its markup out, `tag` in place of each HTML tag."""
    return read.sub(TAG, tag).sub(BRACKETS, "").sub(MARKS, "")


def readings(read: Traced) -> list[Traced]:
    """Steps 1 and 2: the string as decoded; with its markup out; and with a space for each HTML tag and each line break
    a diagram's label writes, its markup out. A reading equal to one before it is left out."""
    first = decoded(read)
    out = [first]
    for after in (bare(first, ""), bare(first.sub(WRITTEN_BREAK, " "), " ")):
        if all(after.text != other.text for other in out):
            out.append(after)
    return out


def folded(text: str) -> str:
    return text.lower() if text.isascii() else BEYOND_ASCII.sub(lambda run: casefold(run[0]), text).lower()


class Words:
    """Step 3 over one reading: its words, a run of digits without its leading zeros. `joined`, them all one space apart
    and in one case, finds a run of whole words as a substring."""

    def __init__(self, read: Traced):
        self.read = read

    @cached_property
    def exact(self) -> list[str]:
        return ZEROS.sub("", " ".join(WORD.findall(self.read.text))).split()

    @cached_property
    def joined(self) -> str:
        return f" {folded(' '.join(self.exact))} "

    @cached_property
    def folded(self) -> list[str]:
        return self.joined.split()

    @cached_property
    def spans(self) -> list[tuple[int, int]]:
        return [match.span() for match in WORD.finditer(self.read.text)]

    @cached_property
    def places(self) -> dict[str, list[int]]:
        """Where each word stands, by its number."""
        held: dict[str, list[int]] = {}
        for at, word in enumerate(self.folded):
            held.setdefault(word, []).append(at)
        return held

    def between(self, at: int) -> str:
        """What parts the word `at` from the one before it."""
        return self.read.text[self.spans[at - 1][1]:self.spans[at][0]]


def sequences(text: str) -> list[tuple[str, ...]]:
    """The words of each reading of `text`, each run once; none for a reading that holds no word."""
    return [*dict.fromkeys(tuple(found) for read in readings(Traced(text)) if (found := Words(read).exact))]


def lowered(words: Iterable[str]) -> tuple[str, ...]:
    return tuple(folded(word) for word in words)


PATH, ADDRESS, SLUG, ANCHOR, NAME = "path", "address", "slug", "anchor", "name"
"""How a thing's words must stand (ADR-30.2.5, step 4): a `NAME`, a title too, in its own case, whatever parts them;
the others in any case, with no blank between them."""
JOINING = ("-", "_")


@dataclass(frozen=True)
class Thing:
    """One reading of one thing the view withholds: the withheld node, or the file it stands for, `node`; `said`, the
    thing as the repository writes it; its `words`. `beside`, the word its last component starts at, when that component
    is a place only beside a `/`. `longer`, the words before and after it in each shown thing that holds it, inside
    which it is no hit."""

    node: str
    said: str
    words: tuple[str, ...]
    kind: str
    beside: int | None = None
    longer: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = ()

    @cached_property
    def lowered(self) -> tuple[str, ...]:
        return lowered(self.words)

    @cached_property
    def run(self) -> str:
        return f" {' '.join(self.lowered)} "

    def stands(self, words: Words, own_scope: str) -> Iterator[int]:
        """Step 4: each word of `words` the thing starts at."""
        length = len(self.words)
        rarest = min(range(length), key=lambda at: len(words.places[self.lowered[at]]))
        for at in (found - rarest for found in words.places[self.lowered[rarest]] if found >= rarest):
            if tuple(words.folded[at:at + length]) == self.lowered and self._placed(words, at, at + length, own_scope):
                yield at

    def _placed(self, words: Words, first: int, end: int, own_scope: str) -> bool:
        source = words.exact if self.kind == NAME else words.folded
        for before, after in self.longer:
            if tuple(source[max(first - len(before), 0):first]) == before and tuple(source[end:end + len(after)]) == after:
                return False
        if self.kind == NAME:
            return tuple(words.exact[first:end]) == self.words
        if not (self.kind == PATH and BLANK.search(self.said)) and any(BLANK.search(words.between(at)) for at in range(first + 1, end)):
            return False
        text, start, stop = words.read.text, words.spans[first][0], words.spans[end - 1][1]
        if self.kind in (PATH, ADDRESS) and first > 0 and words.between(first) in JOINING:
            return False
        if self.kind in (PATH, ANCHOR) and end < len(words.spans) and words.between(end) in JOINING:
            return False
        if self.kind == ANCHOR:
            return text[start - 1:start] == "#"
        if self.kind == ADDRESS and (scope := SCOPE_BEFORE.search(text, max(start - 100, 0), start)) is not None:
            return scope[1] is not None and scope[1] == own_scope
        if self.beside is None:
            return True
        last = words.spans[first + self.beside][0]
        return "/" in (text[max(last - 1, 0):last], text[stop:stop + 1])


class Gate:
    """What a view withholds, looked for in a string (`standing`): each thing is indexed by the one of its words that
    the fewest things hold, so a string is compared with the things it may hold and no other."""

    def __init__(self, things: Iterable[Thing], own_scope: str):
        held = [*dict.fromkeys(things)]
        shared = Counter(word for thing in held for word in {*thing.lowered})
        self.own_scope = own_scope
        self.by_word: dict[str, list[Thing]] = {}
        for thing in held:
            self.by_word.setdefault(min(thing.lowered, key=lambda word: (shared[word], word)), []).append(thing)

    def candidates(self, words: Words) -> list[Thing]:
        return [thing for word in self.by_word.keys() & {*words.folded} for thing in self.by_word[word]
                if thing.run in words.joined]


def standing(gates: Sequence[Gate], text: str, lines: Callable[[], Sequence[int | None]]) -> dict[Any, Thing]:
    """The things of `gates` that stand in `text`, `lines` giving the line of its source each character came from: each
    withheld node once a line, by the longest of its things there, at `(line, node)`."""
    held = [gate for gate in gates if gate.by_word]
    if not held:
        return {}
    read = [Words(reading) for reading in readings(Traced(text))]
    met = [gate for gate in held if any(gate.candidates(words) for words in read)]
    if not met:
        return {}
    found: dict[Any, Thing] = {}
    for words in map(Words, readings(Traced(text, lines()))):
        for gate in met:
            for thing in gate.candidates(words):
                for at in thing.stands(words, gate.own_scope):
                    longest(found, (words.read.lines[words.spans[at][0]], thing.node), thing)
    return found


def longest(found: dict[Any, Thing], place: Any, thing: Thing) -> None:
    if place not in found or (len(found[place].said), thing.said) < (len(thing.said), found[place].said):
        found[place] = thing


# -- the things a view withholds ------------------------------------------------------------------------------------

Component = tuple[str, ...]


def components(path: str) -> tuple[Component, ...]:
    """The words of each component of `path`: two components are one when their words are."""
    return tuple(lowered(Words(decoded(Traced(part))).exact) for part in path.split("/"))


def tails(path: str) -> list[str]:
    """`path` by its last component, by its last two, up to the whole of it."""
    parts = path.split("/")
    return ["/".join(parts[-length:]) for length in range(1, len(parts) + 1)]


def folder_of(path: str) -> str | None:
    """The folder a host shows `path` for, when it is a folder's `README.md`."""
    folder, name = posixpath.split(path)
    return folder or None if name == FOLDER_FILE else None


def page(path: str) -> str:
    """Where a site publishes `path`: the path without its extension, or the folder a `README.md` is shown for."""
    return posixpath.dirname(path) if posixpath.basename(path) == FOLDER_FILE else posixpath.splitext(path)[0]


class Places:
    """The paths a view shows, against which each withheld path is written by a tail that is its own."""

    def __init__(self, shown: Iterable[str], prefixes: Iterable[str]):
        self.shown = {*shown}
        self.files = {ending for path in self.shown for ending in self._endings(components(path))}
        self.whole = {components(path) for path in self.shown}
        folders = {posixpath.dirname(path) for path in self.shown}
        self.pages = {ending for path in {*map(page, self.shown), *folders} if path
                      for ending in self._endings(components(path))}
        self.prefixes = {lowered(Words(Traced(prefix)).exact) for prefix in prefixes}

    @staticmethod
    def _endings(parts: tuple[Component, ...]) -> list[tuple[Component, ...]]:
        return [parts[-length:] for length in range(1, len(parts) + 1)]

    def things(self, node: str, path: str) -> Iterator[Thing]:
        """What a withheld file is looked for by: its own path's shortest tail no shown path ends with, and its
        page's."""
        parts = components(path)
        if parts in self.whole:
            return
        if posixpath.basename(path) != FOLDER_FILE:
            own = next((tail for tail in tails(path) if components(tail) not in self.files), None)
            longer = () if own is not None else tuple(
                (sum(other[:-len(parts)], ()), ()) for other in sorted(self.whole) if other[-len(parts):] == parts)
            for words in sequences(own if own is not None else path):
                yield Thing(node, own if own is not None else path, words, PATH, longer=longer)
        served = page(path)
        own = next((tail for tail in tails(served) if components(tail) not in self.pages), None) if served else None
        if own is not None:
            last = components(own)[-1]
            for words in sequences(own):
                yield Thing(node, own, words, PATH, None if self._tells(last) else max(len(words) - len(last), 0))

    def _tells(self, name: Component) -> bool:
        """Whether a page's last name is read wherever it stands: two words or more, one of them no number, and more
        than an Address."""
        return (len(name) >= 2 and not all(word.isdigit() for word in name)
                and not (name[:-1] in self.prefixes and name[-1].isdigit()))


def address_thing(address: str) -> Iterator[Thing]:
    for words in sequences(address):
        yield Thing(address, address, words, ADDRESS)


def by_word(names: Iterable[str]) -> dict[str, list[tuple[str, ...]]]:
    """The words of each name, under each word it holds."""
    held: dict[str, list[tuple[str, ...]]] = {}
    for name in names:
        for words in sequences(name):
            for word in {*words}:
                held.setdefault(word, []).append(words)
    return held


def name_things(node: str, names: Iterable[str], shown: dict[str, list[tuple[str, ...]]]) -> Iterator[Thing]:
    """Each withheld name, no hit inside a longer shown name that holds it, `shown` by its words (`by_word`)."""
    for name in names:
        for words in sequences(name):
            length = len(words)
            longer = tuple(dict.fromkeys((other[:at], other[at + length:]) for other in shown.get(words[0], ()) if len(other) > length
                                         for at in range(len(other) - length + 1) if other[at:at + length] == words))
            yield Thing(node, name, words, NAME, longer=longer)


def title_things(node: str, title: str, shown: set[tuple[str, ...]], slugged: Callable[[str], str]) -> Iterator[Thing]:
    """A withheld title, in each reading that holds two words or more and is no shown title's, and that reading's
    slug."""
    for read in readings(Traced(title)):
        words = tuple(Words(read).exact)
        if len(words) >= 2 and words not in shown:
            yield Thing(node, title, words, NAME)
            for slug_words in sequences(slugged(read.text)):
                yield Thing(node, title, slug_words, SLUG)


def anchor_things(node: str, title: str, shown: set[str], slugged: Callable[[str], str]) -> Iterator[Thing]:
    """The anchor of a withheld section's title, in each of its readings, unless a shown heading has it."""
    for read in readings(Traced(title)):
        anchor = slugged(read.text)
        if anchor not in shown:
            for words in sequences(anchor):
                yield Thing(node, title, words, ANCHOR)
