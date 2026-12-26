"""How the residue gate reads (ADR-30.2.5): whether a withheld thing stands in a string, decided on what the string says
and never on the forms that could say it. A string and each withheld thing go through the same three steps, `readings`
then `Words`, and are compared word by word (`Gate.standing`). What is looked for is `withheld`'s, and where, `residue`'s."""

from __future__ import annotations

import html
import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import cached_property
from string import ascii_lowercase, ascii_uppercase, digits as DIGITS
from typing import Any
from urllib.parse import unquote

from ..foundation.slug import casefold, character_class, nfc

REFERENCE = re.compile(r"&(?:#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)")
PERCENT = re.compile(r"%[0-9a-fA-F]{2}")
ESCAPED = re.compile(r"[&%][^\t\n\f <]*")
"""Where one may be undone: from the first character that starts one to the first that stands in none."""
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
LINE_BREAK = r"\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029"
BLANKS = re.compile(rf"{BLANK.pattern}*[{LINE_BREAK}](?:{BLANK.pattern}|>)*|{BLANK.pattern}+")
"""A run of blanks, any `>` after a line break in it included."""
BREAKS = re.compile(rf"\r\n|[{LINE_BREAK}]")
TAKEN_OUT = re.compile(r"[*`~\[\]]")
CASED_LETTER = re.compile(f"[A-Za-z{character_class('L')}]")
PART = re.compile(rf"\.([0-9]+|[{character_class('LdNo')}-]+)")
"""A section's part of an Address, a number read apart from the letters joined to it."""
ANCHORED = re.compile(rf"(?<=#)[A-Za-z0-9_{character_class('LdNonce')}-]+")
"""A whole anchor: the run of letters, marks, digits, `-` and `_` just after a `#`."""
REPEATED = re.compile(r"-[0-9]+\Z")
"""The number a repeated heading's anchor takes."""
IN_SCOPE = re.compile(r"[A-Za-z0-9._-]")
ASCII_WORD = re.compile(r"[0-9A-Za-z]+")
BEYOND_ASCII = re.compile(r"[^\x00-\x7f]+")
LOWER = str.maketrans(ascii_uppercase, ascii_lowercase)


@dataclass(frozen=True)
class Traced:
    """A string being read, and, when `lines` is held, the line of its source that each character came from."""

    text: str
    lines: Sequence[int] | None = None

    def sub(self, pattern: re.Pattern[str], new: str | Callable[[str], str]) -> Traced:
        put = new if callable(new) else lambda _: new
        return self.rewritten(pattern, lambda found: (written := put(found), [0] * len(written)))

    def rewritten(self, pattern: re.Pattern[str], new: Callable[[str], tuple[str, Sequence[int]]]) -> Traced:
        """The string with what `new` writes in place of each match, and the place in the match each character is of."""
        if self.lines is None:
            return Traced(pattern.sub(lambda match: new(match[0])[0], self.text))
        out: list[str] = []
        lines: list[int] = []
        at = 0
        for match in pattern.finditer(self.text):
            text, places = new(match[0])
            out += [self.text[at:match.start()], text]
            lines += self.lines[at:match.start()]
            lines += [self.lines[match.start() + place] for place in places]
            at = match.end()
        return Traced("".join([*out, self.text[at:]]), [*lines, *self.lines[at:]]) if at or out else self


def referred(written: str) -> str:
    """The character a reference stands for, as HTML reads it in text: a control character too, which `html` drops, and
    U+FFFD for a number past the last code point, however many digits write it."""
    if written[1] != "#":
        return html.unescape(written)
    hexadecimal = written[2] in "xX"
    digits = written[3 if hexadecimal else 2:].rstrip(";").lstrip("0") or "0"
    if len(digits) > 7:
        return "\ufffd"
    code = int(digits, 16 if hexadecimal else 10)
    return html.unescape(f"&#{code};") or chr(code)


class Undone:
    """The references, then the runs of percent-escapes of `text` undone, turn after turn until none is left. Its
    characters are linked, so one written in place of others stands next to its neighbours, and a turn reads again only
    where the one before it wrote: what is written is shorter than what it replaces, so the whole is linear, however deep
    one escape stands in another."""

    def __init__(self, text: str):
        self.chars = [*text]
        self.after = [*range(1, len(text) + 1)]
        self.before = [*range(-1, len(text) - 1)]
        self.gone = bytearray(len(text))
        wrote = [at for at, char in enumerate(text) if char in "&%"]
        while wrote:
            referred_to = self.turn("&", 33, self.reference, wrote)
            wrote = [*referred_to, *self.turn("%", 2, self.escapes, [*wrote, *referred_to])]

    def read(self) -> tuple[str, list[int]]:
        """What the text says, and the place in it each character is of."""
        places = [at for at, gone in enumerate(self.gone) if not gone]
        return "".join([self.chars[at] for at in places]), places

    def turn(self, first: str, reach: int, read: Callable[[int], tuple[int, str] | None], wrote: list[int]) -> list[int]:
        """Everything that `first` starts and that `wrote`, the places last written, may have made, at most `reach`
        characters after it, found by `read` and then written; the places written. The nearest `first` before a place is
        the one it may be of: nothing undone holds the character that starts it twice, but for a run, read whole."""
        starts = set()
        for at in wrote:
            if self.gone[at]:
                continue
            for _ in range(reach):
                if at < 0 or self.chars[at] == first:
                    break
                at = self.before[at]
            if at >= 0 and self.chars[at] == first:
                starts.add(at)
        found: list[tuple[int, int, str]] = []
        for at in sorted(starts):
            if (not found or at >= found[-1][1]) and (one := read(at)) is not None:
                found.append((at, *one))
        return [place for one in found for place in self.write(*one)]

    def ahead(self, at: int, length: int) -> list[int]:
        """The places of `length` characters from `at` on, or of those there are."""
        places = []
        while at < len(self.chars) and len(places) < length:
            places.append(at)
            at = self.after[at]
        return places

    def reference(self, at: int) -> tuple[int, str] | None:
        """The end of the reference that starts at `at`, and what it stands for."""
        length = 35
        while True:
            places = self.ahead(at, length)
            match = REFERENCE.match("".join([self.chars[place] for place in places]))
            if match is None:
                return None
            if match.end() < len(places):
                end = places[match.end()]
            elif len(places) == length:
                length *= 2
                continue
            else:
                end = len(self.chars)
            new = referred(match[0])
            return None if new == match[0] else (end, new)

    def escapes(self, at: int) -> tuple[int, str] | None:
        """The end of the run of percent-escapes that starts at `at`, and the text it writes in UTF-8."""
        run = []
        while True:
            places = self.ahead(at, 3)
            one = "".join([self.chars[place] for place in places])
            if PERCENT.fullmatch(one) is None:
                break
            run.append(one)
            at = self.after[places[-1]]
        return (at, unquote("".join(run))) if run else None

    def write(self, at: int, end: int, new: str) -> list[int]:
        """`new` in place of the characters from `at` to before `end`; its places."""
        places = self.ahead(at, len(new))
        for place, char in zip(places, new):
            self.chars[place] = char
        left = self.after[places[-1]]
        while left != end:
            self.gone[left] = 1
            left = self.after[left]
        self.after[places[-1]] = end
        if end < len(self.chars):
            self.before[end] = places[-1]
        return places


def decoded(read: Traced) -> Traced:
    """Step 1: character references and percent-escapes undone until none is left, the format characters dropped, then
    the text composed."""
    read = read.rewritten(ESCAPED, lambda text: Undone(text).read())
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

    @cached_property
    def anchors(self) -> list[tuple[int, tuple[tuple[int, str], ...]]]:
        """Each whole anchor: where it starts, then where it ends and what it says in one case, as it is and without a
        repeated heading's number."""
        found = []
        for match in ANCHORED.finditer(self.text):
            number = REPEATED.search(self.text, *match.span())
            ends = (match.end(), *([number.start()] if number else []))
            found.append((match.start(), tuple((end, folded(self.text[match.start():end])) for end in ends)))
        return found

    def anchored(self, start: int, end: int, shown: frozenset[str]) -> bool:
        """Whether `[start, end)` stands inside a whole anchor that is one of `shown`, before the number of a repeat."""
        at = bisect_right(self.anchors, start, key=lambda anchor: anchor[0]) - 1
        return at >= 0 and any(end <= stop and anchor in shown for stop, anchor in self.anchors[at][1])

    def between(self, at: int) -> str:
        """What parts the word `at` from the one before it; nothing where there is none before, or no word `at`."""
        return self.text[self.spans[at - 1][1]:self.spans[at][0]] if 0 < at < len(self.spans) else ""

    def tied(self, at: int) -> bool:
        """Whether a `-` or a `_` alone makes one longer name of the word `at` and the one before it."""
        return self.between(at) in ("-", "_")

    def numbered(self, at: int) -> bool:
        """Whether the word `at` is a number written after the one before it and a `-`."""
        return self.between(at) == "-" and self.exact[at].isdecimal() and self.exact[at].isascii()

    def partings(self, first: int, end: int, path: bool) -> tuple[str, ...]:
        """What stands between each two of the words `[first, end)`, a path's or a name's."""
        return tuple(parting(self.between(at), path) for at in range(first + 1, end))

    def form(self, path: bool) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The whole of it: a path's words in one case, a name's in their own, and what stands between them."""
        words = self.lowered if path else self.exact
        return words, self.partings(0, len(words), path)

    def blank(self, first: int, end: int, but: int = 0) -> bool:
        """Whether a blank stands between two of the words `[first, end)`, before the `but`-th aside."""
        return any(BLANK.search(self.between(at)) for at in range(first + 1, end) if at != first + but)


def parting(between: str, path: bool) -> str:
    """What stands between two words, as a longer shown thing's is compared: a doubt shields nothing."""
    between = TAKEN_OUT.sub("", between)
    return between.replace("\\", "/") if path else BLANKS.sub(blank_of, between)


def blank_of(run: re.Match[str]) -> str:
    """The one blank a run of them is; a run of two line breaks or more is none, and like nothing a name holds."""
    return " " if len(BREAKS.findall(run[0])) < 2 else "\n\n"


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
    """A longer shown thing: its `words`, of which a withheld one's start at `offset`, and what stands between each two
    of them, `partings`, a path's or a name's."""

    offset: int
    words: tuple[str, ...]
    partings: tuple[str, ...]


@dataclass(frozen=True)
class Thing:
    """One reading of one thing the view withholds: `node`, the withheld node, file or Registry it stands for; `said`,
    the thing as the repository writes it; its `words`, in one case but a name's and a title's; `kind`, how they must
    stand. Of a path: `blank`, whether it holds one; `whole`, whether a word tied to it makes it another name; `last`, the
    word its last name starts at, where it is a place only beside a slash, `edges` what that name writes before its first
    word and after its last; `page`, whether it is one, which a shown heading's anchor may hold. `split`, the word of an
    Address before which a blank may stand; `starts`, whether a name is also a prefix, and so may start an Address;
    `longer`, the shown things it is no hit inside; `partings`, what must stand between its words, None where anything
    may."""

    node: str
    said: str
    words: tuple[str, ...]
    kind: str
    blank: bool = False
    whole: bool = False
    last: int | None = None
    edges: tuple[str, str] = ("", "")
    page: bool = False
    split: int = 0
    starts: bool = False
    longer: tuple[Longer, ...] = ()
    partings: tuple[str, ...] | None = None

    def stands(self, words: Words, first: int, scope: str | None, anchors: frozenset[str]) -> bool:
        """Step 4: whether the thing, whose words in one case are those of `words` from `first` on, stands there, `scope`
        being this repository's and `anchors` the shown headings'."""
        end = first + len(self.words)
        own_case = self.kind in (NAME, TITLE)
        source = words.exact if own_case else words.lowered
        if own_case and source[first:end] != self.words:
            return False
        if self.kind not in PARTED_BY_ANY and not self.blank and words.blank(first, end, self.split):
            return False
        if self.partings is not None and words.partings(first, end, True) != self.partings:
            return False
        before, after = words.spans[first][0], words.spans[end - 1][1]
        if self.kind in (NAME, ADDRESS) and words.text.endswith("::", 0, before) and not scoped(words.text, before - 2, scope) \
                or self.starts and words.numbered(end):
            return False
        if self.kind == ANCHOR and not (words.text.endswith(("#", "#" + self.edges[0]), 0, before)
                                        and not words.tied(end + words.numbered(end))):
            return False
        if (self.page or self.kind in (SLUG, ANCHOR)) and words.anchored(before, after, anchors):
            return False
        if self.whole and (words.tied(first) or words.tied(end)):
            return False
        if self.last is not None and not (
                words.text.endswith((*SLASHES, *(slash + self.edges[0] for slash in SLASHES)), 0,
                                    words.spans[first + self.last][0])
                or words.text.startswith((*SLASHES, *(self.edges[1] + slash for slash in SLASHES)), after)):
            return False
        return not any(self.inside(words, source, first - one.offset, one, not own_case) for one in self.longer)

    @staticmethod
    def inside(words: Words, source: tuple[str, ...], first: int, longer: Longer, path: bool) -> bool:
        """Whether `longer` is written whole from the word `first` on."""
        end = first + len(longer.words)
        return first >= 0 and source[first:end] == longer.words and words.partings(first, end, path) == longer.partings


def scoped(text: str, end: int, scope: str | None) -> bool:
    """Whether a `::` at `end` names this repository: the longest run of a scope's characters before it is its `scope`,
    in any case, or there is none."""
    own = (scope or "").lower()
    return any(end >= len(one) and text[end - len(one):end].lower() == one
               and (end == len(one) or IN_SCOPE.match(text, end - len(one) - 1) is None) for one in ("", own))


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
    """Withheld things looked for in a string (`standing`), in this repository's `scope`, beside the shown `anchors`: each is indexed by the one of
    its words that the fewest things hold, so a word of a string is compared with the things it may be of and no other."""

    def __init__(self, things: Iterable[Thing], scope: str | None, anchors: frozenset[str]):
        held = {thing: tuple(folded(" ".join(thing.words)).split()) for thing in things}
        shared = Counter(word for words in held.values() for word in {*words})
        self.scope, self.anchors = scope, anchors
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
                    if first >= 0 and source[first:first + len(sought)] == sought \
                            and thing.stands(words, first, self.scope, self.anchors):
                        line = said.traced[number].lines[words.spans[first][0]]
                        longest(found, (line, thing.node), thing)
        return found


class Joined:
    """Withheld Addresses looked for with a letter joined to them, `ADR-1a` or `aADR-1`: what `--plan` names and does not
    refuse. Each comes with the `prefixes` it is written in; `registered` is every Registry's, so that a prefix is read
    whole."""

    def __init__(self, addresses: Iterable[tuple[str, tuple[str, ...]]], registered: Iterable[str], scope: str | None):
        self.scope = scope
        self.held = {(prefix, *map(unpadded, address.partition("-")[2].split("."))): address
                     for address, prefixes in addresses for prefix in prefixes}
        self.deepest = max(map(len, self.held), default=0)
        written = "|".join(map(re.escape, sorted(registered, key=len, reverse=True)))
        self.pattern = re.compile(rf"({written})-([0-9]+)") if self.held else None

    def standing(self, said: Said) -> set[tuple[int, str]]:
        """The line and the Address of each."""
        found = set()
        for number, words in enumerate(said.read if self.pattern is not None else ()):
            text = words.text
            for match in self.pattern.finditer(text):
                start = run = match.start()
                while run and RUN.fullmatch(text[run - 1]):
                    run -= 1
                if any(text.endswith("::", 0, at) and not scoped(text, at - 2, self.scope) for at in (start, run)):
                    continue
                before = start and CASED_LETTER.match(text, start - 1)
                key, end = (match[1], unpadded(match[2])), match.end()
                while True:
                    address = self.held.get(key)
                    if address is not None and (before or text[end - 1] in DIGITS and CASED_LETTER.match(text, end)):
                        found.add((said.traced[number].lines[start], address))
                    part = PART.match(text, end) if len(key) < self.deepest else None
                    if part is None:
                        break
                    key, end = (*key, unpadded(part[1])), part.end()
        return found


def unpadded(part: str) -> str:
    return part.lstrip("0") or "0"


def longest(found: dict[Any, Thing], place: Any, thing: Thing) -> None:
    """`thing` held at `place` unless a longer one is, or one as long that comes first in the order of code points."""
    if place not in found or (-len(thing.said), thing.said) < (-len(found[place].said), found[place].said):
        found[place] = thing
