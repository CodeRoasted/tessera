"""What the residue gate looks for (ADR-30.2.5): under every policy, the places of what the view withholds, a file, its
page, its folder, the anchor of a section; under `redact`, its words too, an Address, a name, a title, and what a Registry
the view shows nothing of is called."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterable, Iterator
from itertools import accumulate
from typing import Any

from .gate import ADDRESS, ANCHOR, LETTER, NAME, PATH, RUN, SEEN, SLUG, TITLE, Longer, Thing, Traced, Words, decoded, \
    distinct, folded, words_of
from ..foundation.slug import heading_anchor, slug, token_set
from ..foundation.wire import REGISTRIES_FILE

FOLDERS_OWN = ("readme", "index", "_index")
"""The names, less their extension, of the file a host shows for its folder: every folder's file has one."""
OWN_FOLDER = re.compile(r"\{n\b")
"""What makes a folder of a file-name template one Entry's own."""

Path = tuple[tuple[str, ...], ...]
"""A path by the words of each of its components: two components are one when their words are."""


def lowered(text: str) -> tuple[str, ...]:
    return Words(decoded(Traced(text))).lowered


def components(path: str) -> Path:
    return tuple(lowered(part) for part in path.split("/"))


def endings(path: str) -> Iterator[str]:
    """`path` by its last component, by its last two, up to the whole of it."""
    parts = path.split("/")
    return ("/".join(parts[-length:]) for length in range(1, len(parts) + 1))


def last_name(path: str) -> str:
    return posixpath.splitext(posixpath.basename(path))[0]


def served_folder(path: str) -> str | None:
    """The folder a host shows `path` for, when it is its folder's own file; None for another file."""
    return posixpath.dirname(path) if last_name(path).lower() in FOLDERS_OWN else None


class Around:
    """Shown things, by the words each holds: a withheld one is no hit inside a longer one. Each is its words, whether it
    holds a blank, and of a path the word each of its components starts at, and the count of them all."""

    def __init__(self, shown: Iterable[tuple[tuple[str, ...], bool, tuple[int, ...]]]):
        self.held: dict[str, list[tuple[tuple[str, ...], bool, tuple[int, ...]]]] = {}
        for item in dict.fromkeys(shown):
            for word in {*item[0]}:
                self.held.setdefault(word, []).append(item)

    def __call__(self, words: tuple[str, ...], whole: bool = False) -> tuple[Longer, ...]:
        """The longer things around `words`; with `whole`, those of which they are whole components."""
        rarest = min((self.held.get(word, []) for word in words), key=len)
        return tuple(Longer(at, other, blank) for other, blank, starts in rarest
                     for at in range(len(other) - len(words) + 1)
                     if len(other) > len(words) and other[at:at + len(words)] == words
                     and (not whole or at in starts and at + len(words) in starts))


def names_around(names: Iterable[str]) -> Around:
    return Around((words.exact, True, ()) for name in names for words in distinct(name))


def paths_around(paths: Iterable[str]) -> Around:
    return Around((words.lowered, words.blank(0, len(words.spans)),
                   (0, *accumulate(map(len, components(path))))) for path in paths
                  for words in (Words(decoded(Traced(path))),))


class Withheld:
    """The things a view of `graph` withholds, `shown` being the addresses it shows, `roots_of` each node's root and
    `opened` the scopes it opens."""

    def __init__(self, graph: dict[str, Any], shown: set[str], roots_of: dict[str, str], opened: tuple[str, ...]):
        self.graph, self.shown, self.roots_of = graph, shown, roots_of
        shown_nodes = [node for node in graph["nodes"] if node["address"] in shown]
        keys = {node["registry"] for node in shown_nodes}
        self.kinds = {kind["registry"]: kind for kind in graph["kinds"]}
        shown_kinds = [kind for key, kind in self.kinds.items() if key in keys]
        self.unshown = [kind for key, kind in self.kinds.items() if key not in keys]
        self.prefixes = {prefix for kind in self.kinds.values() for prefix in _prefixes(kind)}
        self.prefix_runs = [RUN.findall(folded(prefix)) for prefix in self.prefixes]

        paths = {node["path"] for node in shown_nodes if node["parent"] is None and node["path"]}
        paths |= {kind["path"] for kind in shown_kinds if kind["storage"] == "file"}
        self.paths = {*map(components, paths)}
        pages = {posixpath.splitext(path)[0] for path in paths}
        self.files = {components(ending) for path in paths for ending in endings(path)}
        self.pages = {components(ending) for path in pages | {posixpath.dirname(path) for path in paths} if path
                      for ending in endings(path)}
        self.path_around = paths_around({name for path in paths | pages for name in (path, posixpath.basename(path))})
        self.registry_around = paths_around({kind["registry"] for kind in shown_kinds} | {
            kind["path"] for kind in shown_kinds if kind["storage"] == "directory"})

        titles = {node["title"] for node in shown_nodes if node["title"]}
        read_titles = [read for title in titles for read in distinct(title)]
        self.anchors: dict[tuple[str, ...], tuple[str, ...]] = {}
        """The anchors of the shown headings, and of the section titles that shown registries declare, by their words,
        each `_` in one read as a `-`."""
        declared = [read for kind in shown_kinds for title in _sections(kind) for read in distinct(title)]
        for text in {read.text for read in (*read_titles, *declared)}:
            for words in self.slugs(text):
                held = self.anchors.get(words.lowered, ())
                self.anchors[words.lowered] = (*held, *({folded(words.text).replace("_", "-")} - {*held}))
        names = [name for item in graph["names"] if item["address"] in shown for name in item["names"]]
        self.name_around = names_around(names)
        self.title_around = names_around([*names, *(kind["title"] for kind in shown_kinds)])
        said = [text for text in (graph["project"], graph["scope"], *opened) if text]
        self.own_pages = {lowered(text) for text in (*said, *(kind["registry"] for kind in shown_kinds))}
        self.said = {read.exact for text in (*said, *(text for kind in shown_kinds for text in _declared(kind)))
                     for read in distinct(text)}
        """What the file says of itself: a name or a title that is one of these is not looked for."""
        self.told = self.said | {read.exact for read in read_titles}
        """That, and the shown titles: no withheld title is looked for that is one of these."""

    def slugs(self, title: str) -> list[Words]:
        """A title's two slugs, Tessera's unless the title gives none, and the anchor GitHub gives a heading."""
        policy = self.graph["slugs"]
        written = ([slug(title, policy)] if token_set(title, policy) else []) + [heading_anchor(title)]
        return [words for words in (Words(decoded(Traced(text))) for text in dict.fromkeys(written)) if words.exact]

    def nodes(self) -> Iterator[dict[str, Any]]:
        """Each withheld Entry, and each withheld section of a shown one."""
        return (node for node in self.graph["nodes"] if node["address"] not in self.shown
                and (node["parent"] is None or self.roots_of[node["address"]] in self.shown))

    # -- a place ----------------------------------------------------------------------------------------------------

    def files_held(self) -> dict[str, list[dict[str, Any]]]:
        """The path of each withheld root, in the tree and as its Ledger row records it, with the roots it holds: none
        that a shown Entry's file has too, nor the configuration's."""
        held: dict[str, list[dict[str, Any]]] = {}
        for node in self.nodes():
            for path in dict.fromkeys((node["path"], node.get("recorded"))) if node["parent"] is None else ():
                if path and path != REGISTRIES_FILE and components(path) not in self.paths:
                    held.setdefault(path, []).append(node)
        return held

    def places(self) -> Iterator[Thing]:
        """What no policy lets out."""
        for path, roots in self.files_held().items():
            node = roots[0]["address"] if len(roots) == 1 else path
            folder = served_folder(path)
            if folder is None:
                own = next((ending for ending in endings(path) if components(ending) not in self.files), path)
                yield from self._path(node, own, posixpath.splitext(own)[0])
            yield from self._page(node, posixpath.splitext(path)[0] if folder is None else folder)
            for own_folder in _own_folder(self.kinds[roots[0]["registry"]], path):
                if self._tells(posixpath.basename(own_folder)):
                    yield from self._page(node, own_folder)
        for node in self.nodes():
            if node["parent"] is not None and node["title"]:
                for read in distinct(node["title"]):
                    yield from self._anchors(node["address"], node["title"], read.text)

    def _path(self, node: str, said: str, named: str, page: bool = False, longer: Around | None = None) -> Iterator[Thing]:
        """`said`, a path or its page, whose last name is the last component of `named`."""
        name = posixpath.basename(named)
        tells = self._tells(name)
        written = Words(decoded(Traced(name)))
        edges = (written.text[:written.spans[0][0]], written.text[written.spans[-1][1]:]) if written.spans else ("", "")
        for words, name_words in zip(words_of(Traced(said)), words_of(Traced(name))):
            if words.exact:
                yield Thing(node, said, words.lowered, PATH, blank=words.blank(0, len(words.spans)), whole=not tells,
                            last=len(words.exact) - len(name_words.exact) if page and not tells else None, edges=edges,
                            shown=self.anchors.get(words.lowered, ()) if page else (), longer=(
                                *self.path_around(words.lowered, tells), *(longer(words.lowered) if longer else ())))

    def _page(self, node: str, path: str, longer: Around | None = None) -> Iterator[Thing]:
        """Where a site publishes a file, or a folder, by the shortest tail no shown page ends with."""
        own = next((ending for ending in endings(path) if components(ending) not in self.pages), None) if path else None
        if own is not None and lowered(own) not in self.own_pages:
            yield from self._path(node, own, own, True, longer)

    def _tells(self, name: str) -> bool:
        """Whether a last name is read wherever it stands: two runs or more, one of them no number, and more than an
        Address."""
        *before, last = RUN.findall(folded(decoded(Traced(name)).text)) or [""]
        return bool(before) and any(map(LETTER.search, (*before, last))) and not (
            LETTER.search(last) is None and before in self.prefix_runs)

    def _anchors(self, node: str, said: str, title: str) -> Iterator[Thing]:
        for words in self.slugs(title):
            if words.lowered not in self.anchors:
                lead = words.text[:words.spans[0][0]]
                yield Thing(node, said, words.lowered, ANCHOR, edges=(lead, ""))

    # -- a word -----------------------------------------------------------------------------------------------------

    def words(self) -> Iterator[Thing]:
        """What `redact` keeps in too."""
        names = {item["address"]: [*item["names"], *(ended["name"] for ended in item["ended"])]
                 for item in self.graph["names"]}
        for node in self.nodes():
            address = node["address"]
            yield from self._address(address, self.kinds[node["registry"]])
            for name in names.get(address, ()):
                for read in distinct(name):
                    if read.exact and read.exact not in self.said:
                        yield Thing(address, name, read.exact, NAME, starts=name in self.prefixes,
                                    longer=self.name_around(read.exact))
                        yield from self._anchors(address, name, read.text)
        for node, title in self.withheld_titles():
            yield from self._title(node, title, self.name_around)
        for kind in self.unshown:
            node = f"registries.{kind['registry']}"
            yield from self._title(node, kind["title"], self.title_around)
            for path in (kind["registry"], *([kind["path"]] if kind["storage"] == "directory" else [])):
                yield from self._page(node, path, self.registry_around)

    def _address(self, address: str, kind: dict[str, Any]) -> Iterator[Thing]:
        """The Address in its Registry's prefix and in each former one: its number after its prefix, whatever parts
        them, or nothing."""
        rest = address.removeprefix(kind["prefix"] + "-")
        for prefix in _prefixes(kind):
            for written, split in ((f"{prefix}-{rest}", len(lowered(prefix))), (prefix + rest, 0)):
                yield Thing(address, address, lowered(written), ADDRESS, split=split)

    def withheld_titles(self) -> Iterator[tuple[str, str]]:
        """The title of each withheld Entry that is no declared name, the one its last text gives where the tree no
        longer holds it, and of each withheld section of a shown one, by its Address."""
        for node in self.nodes():
            title = node["title"] or node.get("last_title")
            if title and not self.kinds[node["registry"]].get("global"):
                yield node["address"], title

    def _title(self, node: str, title: str, around: Around) -> Iterator[Thing]:
        """A title in each reading that holds two words or more, with that reading's slugs; a slug of one word is a
        common one, and is read as an anchor alone."""
        for read in distinct(title):
            if read.exact in self.told:
                continue
            if len(read.exact) > 1:
                yield Thing(node, title, read.exact, TITLE, longer=around(read.exact))
            for words in self.slugs(read.text):
                if len(words.exact) > 1:
                    yield Thing(node, title, words.lowered, SLUG, edges=(words.text[:words.spans[0][0]], ""),
                                shown=self.anchors.get(words.lowered, ()))
            yield from self._anchors(node, title, read.text)

    def seen(self) -> Iterator[Thing]:
        """Each withheld title in any case, one of one word too: what `--plan` names and does not refuse."""
        for node, title in self.withheld_titles():
            for read in distinct(title):
                if read.exact and read.exact not in self.told:
                    yield Thing(node, title, read.lowered, SEEN)


def _prefixes(kind: dict[str, Any]) -> list[str]:
    return [kind["prefix"], *((kind.get("declared") or {}).get("former") or ())]


def _sections(kind: dict[str, Any]) -> list[str]:
    return [section["title"] for section in (kind.get("declared") or {}).get("sections") or ()]


def _declared(kind: dict[str, Any]) -> Iterator[str]:
    """What a shown Registry says of itself: its key, its title, its prefix and the former ones, and the section titles,
    field names and enum values it declares."""
    yield from (kind["registry"], kind["title"], *_prefixes(kind), *_sections(kind))
    for rule in (kind.get("declared") or {}).get("fields") or ():
        yield from (rule["name"], *rule["values"])


def _own_folder(kind: dict[str, Any], path: str) -> Iterator[str]:
    """The folder the Registry's `file_name` gives each Entry, for the file `path`."""
    folders = ((kind.get("declared") or {}).get("file_name") or "").split("/")[:-1]
    own = next((at for at in reversed(range(len(folders))) if OWN_FOLDER.search(folders[at])), None)
    if own is not None:
        yield path.rsplit("/", len(folders) - own)[0]
