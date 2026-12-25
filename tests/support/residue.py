"""ADR-30.2.5's residue gate computed a second time, from the contract alone: nothing here imports the package.

- `readings`: steps 1 to 3 over one string, each character keeping the line it came from; `stands`: step 4.
- `things`: what a view withholds of one graph answer, reduced as the string is.
- `strings`: every string of the file that a document, a Ledger or the configuration wrote, the view's cut made here.
- `places`: where a withheld thing stands in one of them, which is what an export must refuse, and nothing else.

The graph answer (`tessr system graph`) is this module's input, as it is the exporter's: what is judged is what the
exporter makes of it. `recorded`, a root's path in its Ledger row, is read from the answer, or given by a test that
wrote the row."""

from __future__ import annotations

import functools
import html
import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

MARKER = "[withheld]"
CARDED = ("retired", "removed")
"""The states of an Entry whose text is history (ADR-30.2.4): without `history`, its card alone is shown."""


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
        return Traced("".join([*out, self.text[at:]]), (*lines, *self.lines[at:]))


# -- steps 1 to 3 -------------------------------------------------------------------------------------------------

REFERENCE = re.compile(r"&(?:#[0-9]+|#[xX][0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]*);?")
ESCAPE = re.compile(r"(?:%[0-9A-Fa-f]{2})+")
COMPOSED = re.compile("[^\u0300-\u036f][\u0300-\u036f]+")
"""A character and the combining marks after it, the only sequences the tests write decomposed."""
FORMAT = re.compile("[" + "".join(re.escape(chr(at)) for at in range(0x110000) if unicodedata.category(chr(at)) == "Cf")
                    + "]")
TAG = re.compile(r"</?[A-Za-z][^<>]*>")
LINK = re.compile(r"!?\[|\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\])")
MARK = re.compile(r"[*`~]")
BREAK = re.compile(r"\\[ntr]")


def decoded(string: Traced) -> Traced:
    while True:
        step = string.sub(REFERENCE, html.unescape).sub(ESCAPE, unquote)
        if step.text == string.text:
            return step.sub(COMPOSED, lambda it: unicodedata.normalize("NFC", it)).sub(FORMAT, lambda it: "")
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


def words(string: Traced) -> Reading:
    """The string's longest runs of letters and digits, a run of digits without its leading zeros."""
    out, start = [], None
    for at, char in enumerate(string.text + " "):
        inside = unicodedata.category(char)[0] in "LN"
        if inside and start is None:
            start = at
        elif not inside and start is not None:
            run = string.text[start:at]
            out.append(Word(re.sub(r"(?<![0-9])0+(?=[0-9])", "", run), start, at))
            start = None
    return Reading(string, tuple(out))


def readings(string: Traced) -> tuple[Reading, Reading, Reading]:
    plain = decoded(string)
    return words(plain), words(unmarked(plain, "")), words(unmarked(plain.sub(BREAK, lambda it: " "), " "))


# -- the withheld things ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Thing:
    """One way a withheld node is looked for: `kind` (`path`, `page`, `anchor`, `address`, `name`, `title` or `slug`),
    the `node` it tells of, `written`, how the repository writes it, and its `words`. `blank`: its path holds a blank.
    `slashed`: a hit only with a `/` just before or after its last words, as many as this. `inside`: the longer shown things in whose place it is no hit."""

    kind: str
    node: str
    written: str
    words: tuple[str, ...]
    blank: bool = False
    slashed: int = 0
    inside: tuple[Thing, ...] = ()


PLACES = ("path", "page", "anchor")
"""The kinds every policy reads for; the others are words, for `redact`, and for `block` outside a root's text."""
OWN_CASE = ("name", "title")


def key(kind: str, found: Iterable[str]) -> tuple[str, ...]:
    return tuple(found) if kind in OWN_CASE else tuple(word.casefold() for word in found)


def stands(thing: Thing, reading: Reading, scope: str = "") -> Iterator[tuple[int, int]]:
    """Step 4: the first and last word of each place where `thing` stands in `reading`."""
    text, found, size = reading.string.text, reading.words, len(thing.words)
    folded = key(thing.kind, (word.text for word in found))
    covers = [span for longer in thing.inside for span in stands(longer, reading)]
    for at in range(len(found) - size + 1):
        if folded[at:at + size] != thing.words:
            continue
        last = at + size - 1
        gaps = [text[found[one].end:found[one + 1].start] for one in range(at, last)]
        before = text[found[at - 1].end if at else 0:found[at].start]
        after = text[found[last].end:found[last + 1].start if last + 1 < len(found) else len(text)]
        if thing.kind not in OWN_CASE and not thing.blank and any(re.search(r"\s", gap) for gap in gaps):
            continue
        if at and thing.kind in ("path", "page", "address") and before in ("-", "_"):
            continue
        if last + 1 < len(found) and thing.kind in PLACES and after in ("-", "_"):
            continue
        if thing.kind == "anchor" and not before.endswith("#"):
            continue
        if thing.slashed and not ([before, *gaps][size - thing.slashed].endswith("/") or after.startswith("/")):
            continue
        if thing.kind == "address" and before.endswith("::"):
            owner = re.search(r"([\w.-]+)::$", text[:found[at].start])
            if owner is None or owner.group(1) != scope:
                continue
        if any(first <= at and last <= end and end - first > last - at for first, end in covers):
            continue
        yield at, last


@functools.cache
def spelled(text: str) -> tuple[str, ...]:
    return tuple(word.text for word in words(decoded(Traced.of(text))).words)


def blank(path: str) -> bool:
    return re.search(r"\s", path) is not None


def tails(path: str) -> list[str]:
    """The path's tails by whole components, the shortest first."""
    parts = path.split("/")
    return ["/".join(parts[at:]) for at in reversed(range(len(parts)))]


def compared(path: str) -> tuple[tuple[str, ...], ...]:
    """The words of each of the path's components: two are one when these are, in any case."""
    return tuple(key("path", spelled(part)) for part in path.split("/"))


def every_tail(paths: Iterable[str]) -> set[tuple[tuple[str, ...], ...]]:
    return {compared(tail) for path in paths for tail in tails(path)}


def without_extension(path: str) -> str:
    folder, slash, name = path.rpartition("/")
    return folder + slash + (name.rpartition(".")[0] or name)


def path_things(node: str, path: str, shown: set[str], prefixes: set[str], files: set[Any],
                pages: set[Any]) -> list[Thing]:
    """How a withheld root's file is looked for: the file, unless it is a folder's `README.md`, and its page; `files`
    and `pages`, every tail of a `shown` path, and of one without its extension or of a shown file's folder."""
    folder, _, name = path.rpartition("/")
    out = []
    if name != "README.md" or not folder:
        tail = next((tail for tail in tails(path) if compared(tail) not in files), None)
        longer = () if tail else tuple(Thing("path", node, other, key("path", spelled(other)), blank(other))
                                       for other in sorted(shown) if compared(path) in every_tail([other]))
        tail = tail or path
        out.append(Thing("path", node, tail, key("path", spelled(tail)), blank(tail), inside=longer))
    page = folder if name == "README.md" else without_extension(path)
    tail = next((tail for tail in tails(page) if compared(tail) not in pages), None) if page else None
    if tail:
        last = spelled(tail.rpartition("/")[2])
        an_address = len(last) >= 2 and last[-1].isdigit() and any(key("path", spelled(prefix)) == key("path", last[:-1])
                                                                   for prefix in prefixes)
        telling = len(last) >= 2 and any(not word.isdigit() for word in last) and not an_address
        out.append(Thing("page", node, tail, key("page", spelled(tail)), blank(tail), slashed=0 if telling else len(last)))
    return out


def slugs(title_read: Reading) -> set[tuple[str, ...]]:
    """The words of the two slugs of one reading of a title: Tessera's (UGD-8.1.2), in which every word is lower case
    and each letter without its accent; and the anchor GitHub gives a heading (ADR-8.2), in which each blank is a `-`
    and any other character but a letter, a digit, a `-` and a `_` is dropped, so that two words it parted are one."""
    plain = "".join(char for char in unicodedata.normalize("NFKD", title_read.string.text)
                    if not unicodedata.combining(char))
    hosted = re.sub(r"[^\w\- ]", "", title_read.string.text.strip().lower()).replace(" ", "-")
    return {key("slug", spelled(plain)), key("slug", spelled(hosted))} - {()}


HEADING = re.compile(r"^#+ +(.*?)(?: +\{#[^}]*\})?$", re.MULTILINE)


def title(node: dict[str, Any]) -> str:
    """The node's title; of an Entry the tree no longer holds, the heading of its last text, its id left out."""
    if node.get("title") is not None or not node.get("text"):
        return node.get("title") or ""
    found = HEADING.search(node["text"])
    return re.sub(rf"^{re.escape(node['address'])}\W+", "", found.group(1)) if found else ""


@dataclass
class Viewed:
    """One view of one graph: what it selects, its policy, and each root's `recorded` path."""

    graph: dict[str, Any]
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    dangling: str
    history: bool = False
    recorded: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.nodes = {node["address"]: node for node in self.graph["nodes"]}
        self.names = {item["address"]: [*item["names"], *(ended["name"] for ended in item.get("ended", []))] for item in self.graph["names"]}
        self.shown = {address for address in self.nodes if self.selects(address)}
        self.cards = {address for address in self.shown if self.nodes[address]["parent"] is None and not self.history
                      and self.nodes[address]["state"] in CARDED}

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

    def paths(self, address: str) -> set[str]:
        node = self.nodes[address]
        recorded = self.recorded.get(address) or node.get("recorded")
        return {path for path in (node.get("path"), recorded and recorded.partition("#")[0]) if path}

    def things(self) -> list[Thing]:
        roots = [address for address, node in self.nodes.items() if node["parent"] is None]
        shown_paths = {path for address in roots if address in self.shown for path in self.paths(address)}
        files = every_tail(shown_paths)
        pages = every_tail({without_extension(path) for path in shown_paths}
                           | {path.rpartition("/")[0] for path in shown_paths} - {""})
        prefixes = {kind["prefix"] for kind in self.graph["kinds"]}
        shown_titles = {tuple(word.text for word in one.words) for address in self.shown
                        for one in readings(Traced.of(title(self.nodes[address])))}
        shown_slugs = {one for address in self.shown for read in readings(Traced.of(title(self.nodes[address])))
                       for one in slugs(read)}
        shown_names = tuple(Thing("name", address, name, spelled(name)) for address in self.shown
                            for name in self.names.get(address, []))
        out: list[Thing] = []
        for address, node in self.nodes.items():
            section = node["parent"] is not None
            if address in self.shown or section and self.root(address) not in self.shown:
                continue
            read: dict[tuple[str, ...], set[tuple[str, ...]]] = {}
            for one in readings(Traced.of(title(node))):
                if one.words:
                    read.setdefault(tuple(word.text for word in one.words), set()).update(slugs(one))
            if section:
                out += [Thing("anchor", address, title(node), one)
                        for one in sorted(set().union(*read.values()) - shown_slugs)]
            else:
                out += [thing for path in sorted(self.paths(address) - shown_paths)
                        for thing in path_things(address, path, shown_paths, prefixes, files, pages)]
            out.append(Thing("address", address, address, key("address", spelled(address))))
            for name in self.names.get(address, []):
                out.append(Thing("name", address, name, spelled(name), inside=shown_names))
            for one in sorted(it for it in read.keys() - shown_titles if len(it) >= 2):
                out.append(Thing("title", address, title(node), one, inside=shown_names))
                out += [Thing("slug", address, title(node), it, inside=shown_names) for it in sorted(read[one])]
        return out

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

    def served(self, address: str, words_too: bool, only: tuple[int, int] | None = None) -> Traced:
        """A shown root's text once cut, or the bytes `only` of it: its withheld sections, its links that leave the view,
        and, with `words_too`, the Address or name citations `redact` writes over. Under `block` a
        link that leaves is listed as a Citation, so its bytes are left out here."""
        node = self.nodes[address]
        data = node["text"].encode("utf-8")
        first_byte, end_byte = only or (0, len(data))
        edits: list[tuple[int, int, bytes]] = []
        for one, inner in self.nodes.items():
            if inner["parent"] is not None and one not in self.shown and self.root(one) == address:
                edits.append((*inner["within"], MARKER.encode() + b"\n"))
        for citation in self.graph["citations"]:
            if citation["root"] != address or not self.leaves(citation):
                continue
            start, end = citation["within"]
            if start < first_byte or end > end_byte:
                continue
            if citation["kind"] != "link":
                if self.dangling == "redact" and words_too:
                    edits.append((start, end, MARKER.encode()))
                continue
            if self.dangling == "allow" and citation["to"] is None:
                continue
            written = data[start:end]
            if written[:citation["destination"][0] - start].rstrip().rstrip(b"<").rstrip().endswith(b"]:"):
                line = data.find(b"\n", end)
                edits.append((data.rfind(b"\n", 0, start) + 1, len(data) if line < 0 else line + 1, b""))
            elif self.dangling == "redact":
                edits.append((start, end, MARKER.encode()))
            else:
                head = written[:citation["destination"][0] - start]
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

    def strings(self) -> Iterator[tuple[str | None, str | None, Traced, Traced]]:
        """Each string the file holds that a document, a Ledger or the configuration wrote: its root, or None for the
        configuration's; the field it is, None when it stands on lines of the root's file; the string read for paths,
        then the one read for words."""
        for address in sorted(self.shown):
            node = self.nodes[address]
            if node["parent"] is not None:
                continue
            answer = node["resolve"] if isinstance(node.get("resolve"), dict) else {}
            in_tree = node.get("line") is not None
            if address in self.cards and node.get("title") is None:
                pass
            elif address in self.cards:
                yield (address, None if in_tree else "title", self.served_title(address, False),
                       self.served_title(address, True))
            elif node.get("text"):
                yield address, None if in_tree else "text", self.served(address, False), self.served(address, True)
            if node.get("table_header"):
                header = Traced.of(node["table_header"]["text"], node["table_header"]["lines"][0])
                yield address, None, header, header
            told = {"path": node.get("path"), "reason": answer.get("reason") if self.history else None,
                    "message": (answer.get("error") or {}).get("message"),
                    "names": "\n".join(self.names.get(address, []) if self.history else next(
                        (item["names"] for item in self.graph["names"] if item["address"] == address), []))}
            for name, value in told.items():
                if value:
                    yield address, name, Traced.of(value), Traced.of(value)
        for address in sorted(self.kept_cards()):
            if self.nodes[address].get("title"):
                yield address, None if self.nodes[address].get("line") else "title", *[self.served_title(address, True)] * 2
        kinds = {self.nodes[address]["registry"] for address in self.shown}
        for kind in self.graph["kinds"]:
            if kind["registry"] in kinds:
                yield None, f"registries.{kind['registry']}", *[Traced.of(kind["title"])] * 2

    def places(self) -> list[Place]:
        """Every place the export must refuse, one for a withheld node and the line it starts on, whichever of the roots
        that show the line lists it: two shown rows of one table have one header."""
        first_word: dict[str, list[Thing]] = {}
        for thing in self.things():
            first_word.setdefault(thing.words[0].casefold(), []).append(thing)
        out: dict[tuple[Any, ...], Place] = {}
        for root, where, for_paths, for_words in self.strings():
            in_text = where in (None, "text") and root is not None and root not in self.cards
            header = in_text and for_paths is for_words
            for paths in (True, False):
                if not paths and not (self.dangling == "redact" or self.dangling == "block" and (not in_text or header)):
                    continue
                for reading in readings(for_paths if paths else for_words):
                    for thing in [thing for word in {word.text.casefold() for word in reading.words}
                                  for thing in first_word.get(word, ())]:
                        if (thing.kind in PLACES) != paths:
                            continue
                        for first, last in stands(thing, reading, self.graph["scope"]):
                            at = (reading.string.lines[reading.words[first].start],
                                  reading.string.lines[reading.words[last].end - 1])
                            held = (root, where) if where else (self.nodes[root]["path"], at[0])
                            place = out.setdefault((*held, thing.node), Place(root, where, at, thing.node, set(), set()))
                            place.roots.add(root)
                            place.lines = (at[0], max(at[1], place.lines[1]))
                            place.written.add(thing.written)
        return list(out.values())


@dataclass
class Place:
    """A withheld `node` standing in `root`'s field `where`, or on the `lines` of its file, `written` as each of the
    things of it that stand there; `roots`, each root that shows those lines."""

    root: str | None
    where: str | None
    lines: tuple[int, int]
    node: str
    written: set[str]
    roots: set[str | None]


def found(text: str, things: list[Thing], scope: str = "") -> set[str]:
    """The kinds of `things` that stand in one string."""
    return {thing.kind for reading in readings(Traced.of(text)) for thing in things
            if any(True for _ in stands(thing, reading, scope))}
