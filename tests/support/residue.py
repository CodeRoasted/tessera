"""ADR-30.2.5's residue gate computed a second time, from the contract alone: nothing here imports the package.

- `readings`: steps 1 to 3 over one string, each character keeping the line it came from; `Gate.stands`: step 4.
- `Viewed.things`: what a view withholds of one graph answer, reduced as the string is.
- `Viewed.strings`: every string of the file that a document, a Ledger, the configuration or the policy file wrote, the
  view's cut made here.
- `Viewed.places`: where a withheld thing stands in one of them, which is what an export must refuse, and nothing else;
  `Viewed.unrefused`: the titles it must name and not refuse.

The graph answer (`tessr system graph`) is this module's input, as it is the exporter's: what is judged is what the
exporter makes of it. The tests write characters that Unicode 15.0 assigns and no other, so the running Python's own
tables give the categories, the composition and the case folding the contract names."""

from __future__ import annotations

import functools
import html
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

CARDED = ("retired", "removed")
"""The states of an Entry whose text is history (ADR-30.2.4): without `history`, its card alone is shown."""
CONFIGURATION = ".tessera/registries.toml"
CUT = "\ufffc"
"""What stands here for the marker and for bytes that are not read: no letter, no digit and no blank."""


@dataclass(frozen=True)
class Traced:
    """A string, and for each of its characters the line of its source it came from."""

    text: str
    lines: tuple[int, ...]

    @staticmethod
    def of(text: str, first: int = 1) -> Traced:
        lines, line = [], first
        for char in text:
            lines.append(line)
            line += char == "\n"
        return Traced(text, tuple(lines))

    def sub(self, pattern: re.Pattern[str], new: Callable[[str], str]) -> Traced:
        """Each match of `pattern` replaced by `new` of it, the replacement standing on the match's first line."""
        out, lines, at = [], [], 0
        for hit in pattern.finditer(self.text):
            written = new(hit.group())
            out += [self.text[at:hit.start()], written]
            lines += [*self.lines[at:hit.start()], *[self.lines[hit.start()]] * len(written)]
            at = hit.end()
        return Traced("".join([*out, self.text[at:]]), (*lines, *self.lines[at:])) if at or out else self


# -- steps 1 to 3 -------------------------------------------------------------------------------------------------

REFERENCE = re.compile(r"&(?:#[0-9]+|#[xX][0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]*);?")
ESCAPE = re.compile(r"(?:%[0-9A-Fa-f]{2})+")
BEYOND = re.compile(r"[^\n]*[^\x00-\x7f][^\n]*")
FORMAT = re.compile("[" + "".join(re.escape(chr(at)) for at in range(0x110000) if unicodedata.category(chr(at)) == "Cf")
                    + "]")
TAG = re.compile(r"</?[A-Za-z][^<>]*>")
LINK = re.compile(r"!?\[|\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\])?")
MARK = re.compile(r"[*`~]")
BREAK = re.compile(r"\\[ntr]")
BLANK = re.compile("[" + "".join(chr(at) for at in range(0x110000) if unicodedata.category(chr(at)) in ("Zs", "Zl", "Zp"))
                   + "\u0009-\u000d\u001c-\u001f\u0085]")


def character(reference: str) -> str:
    """What a character reference stands for, U+FFFD for a number that is no character's, however long it is."""
    number = re.match(r"&#(?:([xX])0*([0-9A-Fa-f]+)|0*([0-9]+))", reference)
    if number is None:
        return html.unescape(reference)
    digits = number[2] or number[3]
    return "\ufffd" if len(digits) > 7 else html.unescape(f"&#{number[1] or ''}{digits};")


def decoded(string: Traced) -> Traced:
    while True:
        step = string.sub(REFERENCE, character).sub(ESCAPE, unquote)
        if step.text == string.text:
            return step if step.text.isascii() else step.sub(FORMAT, lambda it: "").sub(
                BEYOND, lambda it: unicodedata.normalize("NFC", it))
        string = step


def unmarked(string: Traced, tag: str) -> Traced:
    return string.sub(TAG, lambda it: tag).sub(LINK, lambda it: "").sub(MARK, lambda it: "")


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class Reading:
    string: Traced
    words: tuple[Word, ...]

    @functools.cached_property
    def exact(self) -> tuple[str, ...]:
        return tuple(word.text for word in self.words)

    @functools.cached_property
    def folded(self) -> tuple[str, ...]:
        return tuple(word.text.casefold() for word in self.words)

    @functools.cached_property
    def at(self) -> dict[str, list[int]]:
        """Where each word stands, in any case."""
        out: dict[str, list[int]] = {}
        for place, word in enumerate(self.folded):
            out.setdefault(word, []).append(place)
        return out

    def gap(self, after: int) -> str:
        """What stands between the word `after` and the next one; before the first, and after the last, to the end."""
        start = self.words[after].end if after >= 0 else 0
        return self.string.text[start:self.words[after + 1].start if after + 1 < len(self.words) else None]


def words(string: Traced) -> Reading:
    """The string's words: a letter with no case is one; so is each run of other letters and digits, the digits `0` to `9`
    that follow one another in it without their leading zeros."""
    out: list[Word] = []
    start = None
    for at, char in enumerate(string.text + " "):
        category = unicodedata.category(char)
        alone = category in ("Lo", "Lm")
        inside = category[0] in "LN" and not alone
        if inside and start is None:
            start = at
        elif not inside and start is not None:
            out.append(Word(re.sub(r"(?<![0-9])0+(?=[0-9])", "", string.text[start:at]), start, at))
            start = None
        if alone:
            out.append(Word(char, at, at + 1))
    return Reading(string, tuple(out))


def readings(string: Traced) -> tuple[Reading, Reading, Reading]:
    plain = decoded(string)
    return words(plain), words(unmarked(plain, "")), words(unmarked(plain.sub(BREAK, lambda it: " "), " "))


@functools.cache
def read(text: str) -> tuple[Reading, Reading, Reading]:
    return readings(Traced.of(text))


def exact(text: str) -> tuple[tuple[str, ...], ...]:
    """The words of each reading of a withheld or shown thing, each once, in their own case."""
    return tuple(dict.fromkeys(one.exact for one in read(text) if one.words))


def fold(found: Iterable[str]) -> tuple[str, ...]:
    return tuple(word.casefold() for word in found)


# -- the withheld things ------------------------------------------------------------------------------------------

FILE, PAGE, ANCHOR, ADDRESS, NAME, TITLE, SLUG = "file", "page", "anchor", "address", "name", "title", "slug"
PLACES = (FILE, PAGE, ANCHOR)
"""The kinds every policy reads for; the others are words, for `redact`, and for `block` outside a root's text."""
OWN_CASE = (NAME, TITLE)


@dataclass(frozen=True)
class Thing:
    """One way a withheld `node` is looked for: its `kind`; `written`, how the repository writes it; its `words`, in any
    case but a name's and a title's; `blank`, whether its path holds one; `name_at`, of a page, the word its last name
    starts at; `tells`, whether that last name does; `numbered`, of an Address, the word its number is; `registry`,
    whether it is a withheld Registry's; `by_name`, whether an anchor is of a name or a title, which redact alone reads."""

    kind: str
    node: str
    written: str
    words: tuple[str, ...]
    blank: bool = False
    name_at: int = 0
    tells: bool = True
    numbered: int = 0
    registry: bool = False
    by_name: bool = False

    @property
    def placed(self) -> bool:
        return self.kind in PLACES and not self.by_name and not self.registry


def parts_of(path: str) -> list[str]:
    return path.split("/")


def tails(path: str) -> list[str]:
    """The path's tails by whole components, the shortest first."""
    parts = parts_of(path)
    return ["/".join(parts[at:]) for at in reversed(range(len(parts)))]


def compared(path: str) -> tuple[tuple[str, ...], ...]:
    """The words of each of the path's components, as decoded: two are one when these are, in any case."""
    return tuple(read(part)[0].folded for part in parts_of(path))


def every_tail(paths: Iterable[str]) -> set[tuple[tuple[str, ...], ...]]:
    return {compared(tail) for path in paths for tail in tails(path)}


def folder_of(path: str) -> str:
    return path.rpartition("/")[0]


def without_extension(path: str) -> str:
    folder, slash, name = path.rpartition("/")
    return folder + slash + (name.rpartition(".")[0] or name)


def for_its_folder(path: str) -> bool:
    return without_extension(path).rpartition("/")[2].casefold() in ("readme", "index", "_index")


def tessera_slug(text: str, policy: str) -> str | None:
    """UGD-8's slug of a text, None for the `section` of a text that gives none."""
    kept, base = [], ""
    for char in unicodedata.normalize("NFKD", text):
        if unicodedata.category(char) != "Mn":
            base = char
        elif policy == "ascii" or base.isascii() and base.isalpha():
            continue
        kept.append(char)
    plain = unicodedata.normalize("NFC", "".join(kept).casefold())
    slug = re.sub("[^a-z0-9]+", "-", plain) if policy == "ascii" else "".join(
        char if unicodedata.category(char)[0] in "LMN" else "-" for char in plain)
    slug = re.sub("-+", "-", slug).strip("-")
    return f"h{slug}" if slug.isdigit() else slug or None


def hosted_slug(text: str) -> str:
    """The anchor GitHub gives a heading (ADR-8.2): lower case, each space a `-`, and any other character but a letter, a
    mark, a number, a `-` and a `_` dropped, so that two words it parted are one."""
    return "".join("-" if char == " " else char for char in text.strip().lower()
                   if char in " -_" or unicodedata.category(char)[0] in "LMN")


def written_slugs(title_read: Reading, policy: str) -> list[str]:
    """The two slugs of one reading of a title."""
    both = (tessera_slug(title_read.string.text, policy), hosted_slug(title_read.string.text))
    return [slug for slug in both if slug and read(slug)[0].words]


def slugs(title_read: Reading, policy: str) -> list[tuple[str, ...]]:
    """The words of the two slugs of one reading of a title."""
    return list(dict.fromkeys(read(slug)[0].folded for slug in written_slugs(title_read, policy)))


def heading(node: dict[str, Any], text: str) -> str:
    """The heading of a section as it is written in its root's `text`, its marks and an explicit anchor out."""
    line = text.encode("utf-8")[node["within"][0]:].decode("utf-8").split("\n", 1)[0]
    return re.sub(r"^ {0,3}#+[ \t]+|[ \t]+#+[ \t]*$|[ \t]*\{#[^}]*\}[ \t]*$", "", line).strip()


def title(node: dict[str, Any]) -> str:
    """The node's title; of an Entry the tree no longer holds, its last text's."""
    return node.get("title") or node.get("last_title") or ""


OUT = re.compile(r"[*`~\[\]]")
"""The markup characters taken out before what parts two words is compared."""


def parting(gap: str, path: bool) -> str:
    """What stands between two words, as it is compared: of a path, a `\\` as a `/`; of a name or a title, a run of blanks
    as one, any `>` after a line break in it included, but a run of more than one line break, which is no blank."""
    gap = OUT.sub("", gap)
    if path:
        return gap.replace("\\", "/")
    out, breaks, run = "", 0, False
    for char in gap:
        if BLANK.match(char) or char == ">" and breaks:
            breaks += char == "\n"
            run = True
            continue
        out += (("\n" if breaks > 1 else " ") if run else "") + char
        breaks, run = 0, False
    return out + (("\n" if breaks > 1 else " ") if run else "")


class Longer:
    """Shown things a shorter withheld one is no hit inside, each written whole: `any_case`, as a path is, or in its own
    case; and parted as it is itself, the same characters between two of its words."""

    def __init__(self, texts: Iterable[str], any_case: bool):
        self.any_case = any_case
        self.first: dict[str, list[tuple[tuple[str, ...], tuple[str, ...], frozenset[int]]]] = {}
        for text in dict.fromkeys(texts):
            parts = [read(part) for part in parts_of(text)]
            for at, one in enumerate(read(text)):
                if one.words:
                    ends = frozenset(sum(len(part[at].words) for part in parts[:end]) for end in range(len(parts) + 1))
                    held = (one.folded if any_case else one.exact,
                            tuple(parting(one.gap(word), any_case) for word in range(len(one.words) - 1)), ends)
                    if held not in self.first.setdefault(one.folded[0], []):
                        self.first[one.folded[0]].append(held)

    def around(self, reading: Reading, first: int, last: int, whole: bool = False) -> bool:
        """Whether the words `first` to `last` stand inside one of them; `whole`, and are whole components of it."""
        source = reading.folded if self.any_case else reading.exact
        for word in set(reading.folded[:first + 1]) & self.first.keys():
            for start in (at for at in reading.at[word] if at <= first):
                for found, gaps, ends in self.first[word]:
                    end = start + len(found)
                    if whole and not {first - start, last + 1 - start} <= ends:
                        continue
                    if end > last and len(found) > last - first + 1 and source[start:end] == found \
                            and gaps == tuple(parting(reading.gap(at), self.any_case) for at in range(start, end - 1)):
                        return True
        return False


@dataclass(frozen=True)
class Shown:
    """What the view shows that a withheld thing is no hit beside: the longer paths, names, and names of registries; the
    words of each anchor a shown heading has; the prefixes; the repository's own scope."""

    paths: Longer
    names: Longer
    titles: Longer
    keys: Longer
    anchors: frozenset[str]
    prefixes: frozenset[str]
    scope: str


OWNER = re.compile(r"([A-Za-z0-9._-]+)::$")
"""The scope written before a `::`: the longest run there of ASCII letters and digits, `.`, `_` and `-`."""
NOTHING = Shown(Longer((), True), Longer((), False), Longer((), False), Longer((), True), frozenset(), frozenset(), "")
TIES = ("-", "_")


def stands(thing: Thing, reading: Reading, shown: Shown = NOTHING) -> Iterator[int]:
    """Step 4: the first word of each place where `thing` stands in `reading`."""
    size = len(thing.words)
    source = reading.exact if thing.kind in OWN_CASE else reading.folded
    for at in reading.at.get(thing.words[0].casefold(), ()):
        if source[at:at + size] == thing.words and _placed(thing, reading, at, at + size - 1, shown):
            yield at


def foreign(text: str, start: int, own: str) -> bool:
    """Whether another repository's scope and a `::` stand just before `start`: a `::` with no scope before it names none,
    and this repository's is its own in any case."""
    owner = OWNER.search(text[max(start - 200, 0):start])
    return owner is not None and owner.group(1).casefold() != own.casefold()


def in_a_shown_anchor(text: str, start: int, end: int, anchors: frozenset[str]) -> bool:
    """Whether `text[start:end]` stands inside a whole anchor of a shown heading: the run just after a `#`, in any case; or
    before the `-1` a repeated heading's takes."""
    while start and (text[start - 1] in "-_" or unicodedata.category(text[start - 1])[0] in "LMN"):
        start -= 1
    stop = start
    while stop < len(text) and (text[stop] in "-_" or unicodedata.category(text[stop])[0] in "LMN"):
        stop += 1
    run = text[start:stop].casefold()
    if text[start - 1:start] != "#" or end > stop:
        return False
    first = re.sub("-[0-9]+$", "", run)
    return run in anchors or first in anchors and end <= start + len(first)


def _placed(thing: Thing, reading: Reading, at: int, last: int, shown: Shown) -> bool:
    text, before, after = reading.string.text, reading.gap(at - 1), reading.gap(last)
    follows = last + 1 < len(reading.words)
    tied_before, tied_after = at > 0 and before in TIES, follows and after in TIES
    if thing.kind not in OWN_CASE and not thing.blank:
        first = at + thing.numbered if thing.kind == ADDRESS else at
        if any(BLANK.search(reading.gap(one)) for one in range(first, last)):
            return False
    if thing.kind in (ADDRESS, NAME) and before.endswith("::"):
        if foreign(text, reading.words[at].start, shown.scope):
            return False
    if thing.kind == NAME:
        starts_an_address = after == "-" and follows and re.fullmatch("[0-9]+", reading.exact[last + 1]) \
            and text[reading.words[at].start:reading.words[last].end] in shown.prefixes
        return not starts_an_address and not shown.names.around(reading, at, last)
    if thing.kind == TITLE:
        return not shown.names.around(reading, at, last) and not (
            thing.registry and shown.titles.around(reading, at, last))
    if thing.kind == ADDRESS:
        return True
    if thing.kind != FILE and in_a_shown_anchor(text, reading.words[at].start, reading.words[last].end, shown.anchors):
        return False
    if thing.kind == SLUG:
        return not (thing.registry and shown.keys.around(reading, at, last))
    if thing.kind == ANCHOR:
        if not before.endswith("#"):
            return False
        if after == "-" and follows and re.fullmatch("[0-9]+", reading.exact[last + 1]):
            tied_after = last + 2 < len(reading.words) and reading.gap(last + 1) in TIES
        if tied_after:
            return False
        return thing.by_name or not shown.paths.around(reading, at, last)
    if not thing.tells and (tied_before or tied_after):
        return False
    if thing.kind == PAGE and not thing.tells:
        beside = reading.words[at + thing.name_at].start, reading.words[last].end
        if text[max(beside[0] - 1, 0):beside[0]] not in ("/", "\\") and text[beside[1]:beside[1] + 1] not in ("/", "\\"):
            return False
    return not shown.paths.around(reading, at, last, whole=thing.tells) and not (thing.registry and shown.keys.around(reading, at, last))


@dataclass(frozen=True)
class Place:
    """A withheld `node` standing in the field `where` of the shown `roots`, None for the configuration's, or on the
    `line` of their file; `literal`, the longest of its things that stand there."""

    roots: frozenset[str | None]
    where: str | None
    line: int | None
    node: str
    literal: str


@dataclass(frozen=True)
class String:
    """A string of the file: its root, or None for the configuration's and the policy file's; the field it is, None when
    it stands on lines of the root's file; the string read for paths, then the one read for words; whether it stands in
    the text of an Entry the tree holds, whose citations `block` lists."""

    root: str | None
    where: str | None
    for_paths: Traced
    for_words: Traced
    in_text: bool = False


@dataclass
class Viewed:
    """One view of one graph: its name, what it selects, its policy, and what else its table writes."""

    graph: dict[str, Any]
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    dangling: str
    history: bool = False
    name: str = "public"
    repository: str | None = None
    opened: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.nodes = {node["address"]: node for node in self.graph["nodes"]}
        self.names = {item["address"]: [*item["names"], *(ended["name"] for ended in item.get("ended", []))]
                      for item in self.graph["names"]}
        self.active = {item["address"]: item["names"] for item in self.graph["names"]}
        self.shown = {address for address in self.nodes if self.selects(address)}
        self.cards = {address for address in self.shown if self.nodes[address]["parent"] is None and not self.history
                      and self.nodes[address]["state"] in CARDED}
        self.kinds = {self.nodes[address]["registry"] for address in self.shown}

    def root(self, address: str) -> str:
        return address if self.nodes[address]["parent"] is None else self.root(self.nodes[address]["parent"])

    def selects(self, address: str) -> bool:
        node, root = self.nodes[address], self.root(address)
        held = {address, root, node["registry"], *self.names.get(root, [])}
        above = node["parent"]
        while above is not None:
            held.add(above)
            above = self.nodes[above]["parent"]
        return ("*" in self.include or bool(held & set(self.include))) and not held & set(self.exclude)

    def headings(self, address: str) -> tuple[str, ...]:
        """The title of a node; of a section, whose label stands before it, the heading as written too."""
        node = self.nodes[address]
        text = self.nodes[self.root(address)].get("text")
        return (title(node),) if node["parent"] is None or not text else (title(node), heading(node, text))

    # -- what it shows, and what it withholds ---------------------------------------------------------------------

    @functools.cached_property
    def shown_paths(self) -> set[str]:
        """The path in the tree of each shown root, and the file of each File registry shown."""
        return {self.nodes[address]["path"] for address in self.shown if self.nodes[address].get("path")} | {
            kind["path"] for kind in self.graph["kinds"] if kind["storage"] == "file" and kind["registry"] in self.kinds}

    @functools.cached_property
    def prefixes(self) -> set[str]:
        return {prefix for kind in self.graph["kinds"] for prefix in (kind["prefix"], *kind["declared"]["former"])}

    @functools.cached_property
    def shows(self) -> Shown:
        shown_kinds = [kind for kind in self.graph["kinds"] if kind["registry"] in self.kinds]
        written = {form for path in self.shown_paths for whole in (path, without_extension(path))
                   for form in (whole, whole.rpartition("/")[2])}
        return Shown(
            Longer(sorted(written), True),
            Longer(sorted(name for address in self.shown for name in self.active.get(address, [])), False),
            Longer(sorted(kind["title"] for kind in shown_kinds), False),
            Longer(sorted({kind["registry"] for kind in shown_kinds}
                          | {kind["path"] for kind in shown_kinds if kind["storage"] == "directory"}), True),
            frozenset(slug.casefold() for said in (*(said for address in self.shown for said in self.headings(address)), *(
                section["title"] for kind in shown_kinds for section in kind["declared"]["sections"]))
                for one in read(said) for slug in written_slugs(one, self.graph["slugs"])),
            frozenset(self.prefixes), self.graph["scope"])

    @functools.cached_property
    def itself(self) -> tuple[set[tuple[str, ...]], set[tuple[str, ...]]]:
        """What the file says of itself: the words no page is looked for by, in any case; then those no name nor title is,
        in their own."""
        pages = [self.graph["project"] or "", self.graph["scope"] or "", *self.opened, *self.kinds]
        said = list(pages)
        for kind in self.graph["kinds"]:
            if kind["registry"] in self.kinds:
                declared = kind["declared"]
                said += [kind["title"], kind["prefix"], *declared["former"]]
                said += [section["title"] for section in declared["sections"]]
                said += [text for one in declared["fields"] for text in (one["name"], *one["values"])]
        return {fold(found) for text in pages for found in exact(text)}, {found for text in said for found in exact(text)}

    def tells(self, name: str) -> bool:
        """Whether a last name holds two runs or more, one of them no number, and says more than an Address."""
        runs = re.findall(r"\S+", "".join(char if unicodedata.category(char)[0] in "LN" else " "
                                          for char in read(name)[0].string.text))
        number = [all(unicodedata.category(char)[0] == "N" for char in run) for run in runs]
        an_address = len(runs) >= 2 and number[-1] and fold(runs[:-1]) in {read(prefix)[0].folded for prefix in self.prefixes}
        return len(runs) >= 2 and not all(number) and not an_address

    def page_things(self, node: str, page: str, telling_alone: bool = False, registry: bool = False) -> Iterator[Thing]:
        pages = every_tail({without_extension(path) for path in self.shown_paths}
                           | {folder_of(path) for path in self.shown_paths} - {""}) if self._pages is None else self._pages
        self._pages = pages
        tail = next((tail for tail in tails(page) if compared(tail) not in pages), None) if page else None
        if tail is None:
            return
        last = tail.rpartition("/")[2]
        tells = self.tells(last)
        if telling_alone and not tells:
            return
        for whole, name in zip(read(tail), read(last)):
            if whole.words and whole.folded not in self.itself[0]:
                yield Thing(PAGE, node, tail, whole.folded, BLANK.search(whole.string.text) is not None,
                            len(whole.words) - len(name.words), tells, registry=registry)

    _pages = None

    def path_things(self, node: str, path: str, kind: dict[str, Any]) -> Iterator[Thing]:
        """How a withheld root's file is looked for: the file, its page, and the folder its `file_name` gives it."""
        if not for_its_folder(path):
            files = every_tail(self.shown_paths) if self._files is None else self._files
            self._files = files
            tail = next((tail for tail in tails(path) if compared(tail) not in files), path)
            tells = self.tells(without_extension(tail).rpartition("/")[2])
            for one in read(tail):
                if one.words:
                    yield Thing(FILE, node, tail, one.folded, BLANK.search(one.string.text) is not None, tells=tells)
        yield from self.page_things(node, folder_of(path) if for_its_folder(path) else without_extension(path))
        folder = folder_of(path)
        if "/" in (kind["declared"]["file_name"] or "") and folder.startswith(kind["path"] + "/"):
            yield from self.page_things(node, folder, telling_alone=True)

    _files = None

    def title_things(self, node: str, written: str, registry: bool = False) -> Iterator[Thing]:
        """A title in each of its readings of two words or more that no shown node's title has, with that reading's slugs;
        a slug of one word, and those of a title of one word, are anchors alone."""
        for one in read(written):
            if not one.words or one.exact in self.shown_titles or one.exact in self.itself[1]:
                continue
            if len(one.words) >= 2:
                yield Thing(TITLE, node, written, one.exact, registry=registry)
            for slug in slugs(one, self.graph["slugs"]):
                alone = len(one.words) < 2 or len(slug) < 2
                yield Thing(ANCHOR if alone else SLUG, node, written, slug, registry=registry, by_name=alone)

    @functools.cached_property
    def shown_titles(self) -> set[tuple[str, ...]]:
        return {found for address in self.shown for found in exact(title(self.nodes[address]))}

    @functools.cached_property
    def withheld(self) -> list[dict[str, Any]]:
        """Each withheld Entry, and each withheld section of a shown one."""
        return [node for address, node in self.nodes.items() if address not in self.shown
                and (node["parent"] is None or self.root(address) in self.shown)]

    @functools.cached_property
    def things(self) -> list[Thing]:
        kinds = {kind["registry"]: kind for kind in self.graph["kinds"]}
        shown_whole = {compared(path) for path in (*self.shown_paths, CONFIGURATION)}
        out: list[Thing] = []
        held = {node["address"]: [path for path in dict.fromkeys((node.get("path"), node.get("recorded")))
                                  if path and compared(path) not in shown_whole]
                for node in self.withheld if node["parent"] is None}
        shared = Counter(path for paths in held.values() for path in paths)
        for node in self.withheld:
            address, kind = node["address"], kinds[node["registry"]]
            for path in held.get(address, []):
                out += self.path_things(address if shared[path] == 1 else path, path, kind)
            if node["parent"] is not None:
                out += [Thing(ANCHOR, address, title(node), slug) for said in self.headings(address) for one in read(said)
                        for slug in slugs(one, self.graph["slugs"])]
            number = address.removeprefix(kind["prefix"] + "-")
            for prefix in (kind["prefix"], *kind["declared"]["former"]):
                parted, tail = read(prefix)[0].folded, read(number)[0].folded
                out += [Thing(ADDRESS, address, address, (*parted, *tail), numbered=len(parted)),
                        Thing(ADDRESS, address, address, (*parted[:-1], parted[-1] + tail[0], *tail[1:]),
                              numbered=len(parted) - 1)]
            for name in self.names.get(address, []):
                for one in read(name):
                    if one.words and one.exact not in self.itself[1]:
                        out.append(Thing(NAME, address, name, one.exact))
                        out += [Thing(ANCHOR, address, name, slug, by_name=True) for slug in slugs(one, self.graph["slugs"])]
            if address not in self.names and title(node):
                out += self.title_things(address, title(node))
        for key, kind in kinds.items():
            if key not in self.kinds:
                named = f"the Registry {key}"
                out += self.title_things(named, kind["title"], registry=True)
                for page in (key, *([kind["path"]] if kind["storage"] == "directory" else [])):
                    out += self.page_things(named, page, registry=True)
        return list(dict.fromkeys(out))

    # -- the cut --------------------------------------------------------------------------------------------------

    def leaves(self, citation: dict[str, Any]) -> bool:
        """Whether a Citation of this repository names nothing the view shows; one in a card counts in its title."""
        return citation["scope"] == self.graph["scope"] and citation["to"] not in self.shown and (
            citation["node"] in self.shown or self.dangling == "allow")

    def kept_cards(self) -> set[str]:
        """The withheld entries `allow` shows a card of: each an Address, a name or a successor in the view names."""
        if self.dangling != "allow":
            return set()
        named = {citation["to"] for citation in self.graph["citations"] if citation["kind"] != "link"
                 and citation["root"] not in self.cards and citation["node"] in self.shown
                 and self.leaves(citation)}
        named |= {hop["address"] for address in self.shown for hop in self.nodes[address].get("superseded_by") or []}
        return {self.root(address) for address in named if address in self.nodes} - self.shown

    def served_title(self, address: str, words_too: bool) -> Traced:
        """A card's title, the citations in it cut as any other."""
        node = self.nodes[address]
        text, plain = node.get("text") or "", node["title"]
        at = len(text[:max(text.find(plain), 0)].encode("utf-8"))
        first = (node.get("line") or 1) + text[:max(text.find(plain), 0)].count("\n")
        return self.served(address, words_too, (at, at + len(plain.encode("utf-8")))) if plain in text \
            else Traced.of(plain, first)

    @functools.cached_property
    def cited(self) -> dict[str, list[dict[str, Any]]]:
        """The citations that leave the view, by root."""
        out: dict[str, list[dict[str, Any]]] = {}
        for citation in self.graph["citations"]:
            if self.leaves(citation):
                out.setdefault(citation["root"], []).append(citation)
        return out

    @functools.cached_property
    def hidden(self) -> dict[str, list[list[int]]]:
        """The bytes of each withheld section of a shown root, by root."""
        out: dict[str, list[list[int]]] = {}
        for node in self.withheld:
            if node["parent"] is not None:
                out.setdefault(self.root(node["address"]), []).append(node["within"])
        return out

    def served(self, address: str, words_too: bool, only: tuple[int, int] | None = None) -> Traced:
        """A shown root's text once cut, or the bytes `only` of it: its withheld sections, its links that leave the view,
        and, with `words_too`, the Address or name citations `redact` writes over. Under `block` no byte of a Citation
        that leaves is read, since it is listed as one."""
        node = self.nodes[address]
        data = node["text"].encode("utf-8")
        first_byte, end_byte = only or (0, len(data))
        cut = CUT.encode()
        edits: list[tuple[int, int, bytes]] = [(*within, cut + b"\n") for within in self.hidden.get(address, [])]
        for citation in self.cited.get(address, []):
            start, end = citation["within"]
            if start < first_byte or end > end_byte:
                continue
            if self.dangling == "block":
                edits.append((start, end, cut))
                continue
            if citation["kind"] != "link":
                if self.dangling == "redact" and words_too:
                    edits.append((start, end, cut))
                continue
            if self.dangling == "allow" and citation["to"] is None:
                continue
            written = data[start:end]
            head = written[:citation["destination"][0] - start]
            if head.rstrip().rstrip(b"<").rstrip().endswith(b"]:"):
                line = data.find(b"\n", end)
                edits.append((data.rfind(b"\n", 0, start) + 1, len(data) if line < 0 else line + 1, b""))
            elif self.dangling == "redact":
                edits.append((start, end, cut))
            else:
                opening = 2 if written.startswith(b"!") else 1
                edits += [(start, start + opening, b""), (start + head.rfind(b"]("), end, b"")]
        text, lines, at, line = "", [], first_byte, node.get("line") or 1
        for start, end, new in [*sorted(edits, key=lambda edit: (edit[0], -edit[1])), (end_byte, end_byte, b"")]:
            if start < at:
                continue
            kept = data[at:start].decode("utf-8")
            traced = Traced.of(kept, line + data[:at].count(b"\n"))
            text += kept + new.decode("utf-8")
            lines += [*traced.lines, *[line + data[:start].count(b"\n")] * len(new.decode("utf-8"))]
            at = end
        return Traced(text, tuple(lines))

    def less_names(self, address: str, served: Traced) -> Traced:
        """The text of a row less its own names and its key, each a cell or a part of one, which are read by themselves."""
        own = {*self.active.get(address, []), (self.nodes[address]["resolve"] or {}).get("row")} - {None}
        if self.nodes[address]["kind"] != "row" or not served.text.lstrip().startswith("|"):
            return served
        cells = re.compile("|".join(rf"(?<=[|,])[ \t]*{re.escape(name)}[ \t]*(?=[|,])" for name in sorted(own)) or "(?!)")
        return served.sub(cells, lambda _: CUT)

    def strings(self) -> Iterator[String]:
        """Each string the file holds that a document, a Ledger, the configuration or the policy file wrote, each read by itself; a row's
        key that is one of its Entry's names is that name."""
        for address in sorted(self.shown):
            node = self.nodes[address]
            if node["parent"] is not None:
                continue
            answer = node["resolve"] if isinstance(node.get("resolve"), dict) else {}
            in_tree = node.get("line") is not None
            if address in self.cards and node.get("title") is not None:
                yield String(address, None if in_tree else "title", self.served_title(address, False),
                             self.served_title(address, True))
            elif address not in self.cards and node.get("text"):
                paths, only_words = self.served(address, False), self.served(address, True)
                yield String(address, None if in_tree else "text", self.less_names(address, paths),
                             self.less_names(address, only_words), in_tree)
            if node.get("table_header"):
                header = Traced.of(node["table_header"]["text"], node["table_header"]["lines"][0])
                yield String(address, None, header, header)
            told: list[tuple[str, str | None]] = [("path", node.get("path")), ("row", answer.get("row"))]
            told += [("names", name) for name in self.active.get(address, [])]
            told += [("resolve", text) for key, text in (answer.get("error") or {}).items()
                     if key != "code" and isinstance(text, str)]
            if self.history:
                told += [("reason", answer.get("reason"))]
                told += [("ended", name) for name in self.names.get(address, []) if name not in self.active[address]]
            for name, value in {value: (name, value) for name, value in reversed(told) if value}.values():
                if value:
                    yield String(address, name, Traced.of(value), Traced.of(value))
        for address in sorted(self.kept_cards()):
            if self.nodes[address].get("title"):
                shown = self.served_title(address, True)
                yield String(address, None if self.nodes[address].get("line") else "title", shown, shown)
        for kind in self.graph["kinds"]:
            if kind["registry"] in self.kinds:
                for text in dict.fromkeys(every_text([kind["registry"], kind["title"], self.path_of(kind), kind["declared"],
                                                      kind["forms"]])):
                    yield String(None, f"registries.{kind['registry']}", Traced.of(text), Traced.of(text))
        for where, text in (("project", self.graph["project"]), ("project", self.graph["scope"]),
                            *((f"views.{self.name}", said) for said in (self.name, self.repository, *self.opened))):
            if text:
                yield String(None, where, Traced.of(text), Traced.of(text))

    def path_of(self, kind: dict[str, Any]) -> str:
        """A shown Registry's path as the file writes it: the Global registry's names only its files that hold a shown
        Entry, while the view withholds anything (ADR-30.2.3)."""
        if not kind.get("global") or not self.withheld:
            return kind["path"]
        held = {self.nodes[address].get("path") for address in self.shown}
        return ", ".join(path for path in kind["path"].split(", ") if path in held)

    @functools.cached_property
    def by_first(self) -> dict[str, list[Thing]]:
        out: dict[str, list[Thing]] = {}
        for thing in self.things:
            out.setdefault(thing.words[0].casefold(), []).append(thing)
        return out

    def hits(self, string: String) -> Iterator[tuple[Thing, int]]:
        """Each thing that stands in `string` as the policy reads it, with the line it starts on."""
        words_too = self.dangling == "redact" or self.dangling == "block" and not string.in_text
        for for_paths, text in ((True, string.for_paths), *([(False, string.for_words)] if words_too else [])):
            for reading in readings(text):
                for word in reading.at.keys() & self.by_first.keys():
                    for thing in self.by_first[word]:
                        if thing.placed == for_paths:
                            for at in stands(thing, reading, self.shows):
                                yield thing, reading.string.lines[reading.words[at].start]

    def places(self) -> list[Place]:
        """Every place the export must refuse, one for a withheld node and the line it starts on, whichever of the roots
        that show the line lists it: two shown rows of one table have one header."""
        found: dict[tuple[Any, ...], tuple[set[str | None], set[str]]] = {}
        for string in self.strings():
            for thing, line in self.hits(string):
                held = (string.root, string.where, None) if string.where else (self.nodes[string.root]["path"], None, line)
                roots, written = found.setdefault((*held, thing.node), (set(), set()))
                roots.add(string.root)
                written.add(thing.written)
        return [Place(frozenset(roots), where, line, node, min(written, key=lambda it: (-len(it), it)))
                for (_, where, line, node), (roots, written) in found.items()]

    def joined(self, node: dict[str, Any], reading: Reading) -> Iterator[int]:
        """The line of each place where the Address of `node` stands with a letter that has a case joined to it."""
        kind = next(kind for kind in self.graph["kinds"] if kind["registry"] == node["registry"])
        number = re.escape(node["address"].removeprefix(kind["prefix"] + "-"))
        text = reading.string.text
        for prefix in (kind["prefix"], *kind["declared"]["former"]):
            for hit in re.finditer(rf"{re.escape(prefix)}-0*{number}(?![0-9])", text):
                at = hit.start()
                while at and (text[at - 1].isalnum() or text[at - 1] == "_"):
                    at -= 1
                before, scoped = text[at:hit.start()], foreign(text, at, self.graph["scope"])
                beside = text[max(hit.start() - 1, 0):hit.start()] + text[hit.end():hit.end() + 1]
                if not scoped and before + prefix not in self.prefixes - {prefix} \
                        and any(unicodedata.category(char) in ("Lu", "Ll", "Lt") for char in beside):
                    yield reading.string.lines[hit.start()]

    @functools.cached_property
    def alike(self) -> dict[str, tuple[set[str], list[Thing]]]:
        """Each last name of a withheld file that a shown file's equals but for what parts its words, no shown file having
        that very name: the nodes the gate names its file by, and how it is looked for."""
        shown = {path.rpartition("/")[2] for path in self.shown_paths}
        same, very = {compared(name) for name in shown}, {name.casefold() for name in shown}
        held: dict[str, list[str]] = {}
        for node in self.withheld:
            for path in {node.get("path"), node.get("recorded")} - {None} if node["parent"] is None else ():
                held.setdefault(path, []).append(node["address"])
        out: dict[str, tuple[set[str], list[Thing]]] = {}
        for path, addresses in held.items():
            name = path.rpartition("/")[2]
            if path == CONFIGURATION or compared(name) not in same or name.casefold() in very:
                continue
            tells = self.tells(without_extension(name))
            nodes, things = out.setdefault(name, (set(), []))
            nodes |= {path, *addresses}
            for written in (name, *([without_extension(name)] if tells else [])):
                things += [Thing(FILE, path, written, one.folded, BLANK.search(written) is not None, tells=tells)
                           for one in read(written) if one.words]
        return out

    def unrefused(self, of_the_entry: bool = False) -> list[dict[str, Any]]:
        """What the plan names and does not refuse, each with the count of its lines: under `redact`, in the graph's order,
        a withheld Address with a letter joined to it, then the title of that node whose words stand in any case where no
        hit of it starts, or, `of_the_entry`, no hit of anything of its node, then the part of that title before its first
        `:`; and under every policy the withheld files `alike` a shown one. The served text is read whole, a row's names in
        it too."""
        said_itself = self.shown_titles | self.itself[1]
        wanted = [node for node in self.withheld if self.dangling == "redact"]
        titled = {node["address"]: [fold(found) for found in exact(title(node))] for node in wanted
                  if node["address"] not in self.names and not any(found in said_itself for found in exact(title(node)))}
        parts = {address: [Thing(TITLE, address, part, found) for found in exact(part)
                           if len(found) > 1 and found not in said_itself] for address in titled
                 for part, colon, _ in [title(self.nodes[address]).partition(":")] if colon}
        lines: dict[tuple[str | None, str | None, str | None], set[tuple[str | None, int]]] = {}

        def count(address: str | None, named: str | None, file: str | None, line: int) -> None:
            lines.setdefault((address, named, file), set()).add((string.root, line))

        for string in self.strings():
            if string.root is None or string.where not in (None, "text") or string.root in self.cards \
                    or string.for_words.text == (self.nodes[string.root].get("table_header") or {}).get("text"):
                continue
            hits = [*self.hits(string)]
            refused = {(thing.node, line) for thing, line in hits
                       if of_the_entry or thing.kind in (TITLE, SLUG) or thing.by_name}
            placed = {(thing.node, line) for thing, line in hits if thing.kind in (FILE, PAGE)}
            for reading in readings(self.served(string.root, True)):
                for node in wanted:
                    address = node["address"]
                    for line in self.joined(node, reading):
                        count(address, None, None, line)
                    for found in titled.get(address, []):
                        for at in reading.at.get(found[0], ()):
                            line = reading.string.lines[reading.words[at].start]
                            if reading.folded[at:at + len(found)] == found and (address, line) not in refused:
                                count(address, title(node), None, line)
                    for thing in parts.get(address, []):
                        for at in stands(thing, reading, self.shows):
                            line = reading.string.lines[reading.words[at].start]
                            if (address, line) not in refused:
                                count(address, thing.written.strip(), None, line)
            for reading in readings(self.served(string.root, False)):
                for name, (nodes, things) in self.alike.items():
                    for thing in things:
                        gaps = {tuple(parting(one.gap(word), True) for word in range(len(one.words) - 1))
                                for one in read(thing.written)}
                        for at in stands(thing, reading, self.shows):
                            line = reading.string.lines[reading.words[at].start]
                            if not any((node, line) in placed for node in nodes) and tuple(
                                    parting(reading.gap(word), True) for word in range(at, at + len(thing.words) - 1)) in gaps:
                                count(None, None, name, line)
        order = [(node["address"], said, None) for node in wanted for said in dict.fromkeys(
            (None, title(node), title(node).partition(":")[0].strip()))] + [(None, None, name) for name in sorted(self.alike)]
        return [{"address": key[0], "title": key[1], "file": key[2], "lines": len(lines[key])} for key in order if key in lines]


def every_text(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, tuple, dict)):
        for one in value.values() if isinstance(value, dict) else value:
            yield from every_text(one)
