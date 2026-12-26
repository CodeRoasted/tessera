"""What the residue gate looks for (ADR-30.2.5): under every policy, the places of what the view withholds, a file, its
page, its folder, the anchor of a section; under `redact`, its words too, an Address, a name, a title, and what a Registry
the view shows nothing of is called."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import replace
from itertools import accumulate
from typing import Any

from .gate import ADDRESS, ANCHOR, LETTER, NAME, PATH, RUN, SEEN, SLUG, TITLE, Longer, Thing, Traced, Words, decoded, \
    distinct, folded, readings
from .title import heading
from ..foundation.slug import heading_anchor, slug, token_set
from ..foundation.wire import REGISTRIES_FILE

FOLDERS_OWN = ("readme", "index", "_index")
"""The names, less their extension, of the file a host shows for its folder: every folder's file has one."""
OWN_FOLDER = re.compile(r"\{(?:n|title)\b")
"""What makes a folder of a file-name template one Entry's own."""

Path = tuple[tuple[str, ...], ...]
"""A path by the words of each of its components: two components are one when their words are."""
Form = tuple[tuple[str, ...], tuple[str, ...]]
"""A whole text by its words and what stands between them: two are one when nothing but markup and blanks differs."""


def as_decoded(text: str) -> Words:
    return Words(decoded(Traced(text)))


def components(path: str) -> Path:
    return tuple(as_decoded(part).lowered for part in path.split("/"))


def endings(path: str) -> Iterator[str]:
    """`path` by its last component, by its last two, up to the whole of it."""
    parts = path.split("/")
    return ("/".join(parts[-length:]) for length in range(1, len(parts) + 1))


def last_name(path: str) -> str:
    return posixpath.splitext(posixpath.basename(path))[0]


def served_folder(path: str) -> str | None:
    """The folder a host shows `path` for, when it is its folder's own file; None for another file."""
    return posixpath.dirname(path) if last_name(path).lower() in FOLDERS_OWN else None


def file_node(path: str, roots: list[dict[str, Any]]) -> str:
    """What a withheld file is listed as: the one Entry it holds, or its path."""
    return roots[0]["address"] if len(roots) == 1 else path


class Around:
    """Shown things, by the words each holds: a withheld one is no hit inside a longer one written whole. Each is its
    form, a path's or a name's, and of a path the word each of its components starts at, and the count of them all."""

    def __init__(self, shown: Iterable[str], path: bool):
        self.held: dict[str, list[tuple[Form, tuple[int, ...]]]] = {}
        for text in dict.fromkeys(shown):
            item = as_decoded(text).form(path), (0, *accumulate(map(len, components(text)))) if path else ()
            for word in {*item[0][0]}:
                self.held.setdefault(word, []).append(item)

    def __call__(self, words: tuple[str, ...], whole: bool = False) -> tuple[Longer, ...]:
        """The longer things around `words`; with `whole`, those of which they are whole components."""
        rarest = min((self.held.get(word, []) for word in words), key=len)
        return tuple(Longer(at, other, partings) for (other, partings), starts in rarest
                     for at in range(len(other) - len(words) + 1)
                     if len(other) > len(words) and other[at:at + len(words)] == words
                     and (not whole or at in starts and at + len(words) in starts and starts[-1] == len(other)))


class Withheld:
    """The things a view of `graph` withholds, `shown` being the addresses it shows, `roots_of` each node's root and
    `opened` the scopes it opens, and `source` a root's text."""

    def __init__(self, graph: dict[str, Any], shown: set[str], roots_of: dict[str, str], opened: tuple[str, ...],
                 source: Callable[[str], bytes]):
        self.graph, self.shown, self.roots_of, self.source = graph, shown, roots_of, source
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
        self.last_names = {as_decoded(posixpath.basename(path)).form(True) for path in paths}
        self.path_around = Around(sorted({name for path in paths | pages for name in (path, posixpath.basename(path))}), True)
        self.registry_around = Around([*(kind["registry"] for kind in shown_kinds), *(
            kind["path"] for kind in shown_kinds if kind["storage"] == "directory")], True)

        titles = {node["title"]: None for node in shown_nodes if node["title"]}
        self.anchors: dict[tuple[str, ...], list[str]] = {}
        """The anchors of the shown headings, and of the sections that shown registries declare, by their words."""
        written = {self.heading(node): None for node in shown_nodes}
        declared = (text for kind in shown_kinds for text in _headings(kind))
        for text in {read.text: None for title in (*titles, *written, *declared) if title for read in distinct(title)}:
            for words in self.slugs(text):
                self.anchors.setdefault(words.lowered, []).append(folded(words.text[:words.spans[-1][1]]))
        names = [name for item in graph["names"] if item["address"] in shown for name in item["names"]]
        self.name_around = Around(names, False)
        self.title_around = Around([*names, *(kind["title"] for kind in shown_kinds)], False)
        said = [text for text in (graph["project"], graph["scope"], *opened) if text]
        self.own_pages = {as_decoded(text).form(True) for text in (*said, *(kind["registry"] for kind in shown_kinds))}
        self.said = {read.form(False) for text in (*said, *(text for kind in shown_kinds for text in _declared(kind)))
                     for read in distinct(text)}
        """What the file says of itself: a name or a title that is one of these is not looked for."""
        self.told = self.said | {read.form(False) for title in titles for read in distinct(title)}
        """That, and the shown titles: no withheld title is looked for that is one of these."""

    def heading(self, node: dict[str, Any]) -> str | None:
        """The heading of a section, or of a root whose text the graph gives, as its text writes it, label included."""
        root = self.roots_of[node["address"]]
        return heading(self.source(root), node["within"][0]) if node["parent"] is not None else None

    def slugs(self, title: str) -> list[Words]:
        """A title's two slugs, Tessera's unless the title gives none, and the anchor GitHub gives a heading."""
        policy = self.graph["slugs"]
        written = ([slug(title, policy)] if token_set(title, policy) else []) + [heading_anchor(title)]
        return [words for words in map(as_decoded, dict.fromkeys(written)) if words.exact]

    def nodes(self) -> Iterator[dict[str, Any]]:
        """Each withheld Entry, and each withheld section of a shown one."""
        return (node for node in self.graph["nodes"] if node["address"] not in self.shown
                and (node["parent"] is None or self.roots_of[node["address"]] in self.shown))

    # -- a place ----------------------------------------------------------------------------------------------------

    def files_held(self) -> dict[str, list[dict[str, Any]]]:
        """The path of each withheld root, in the tree and as its Ledger row records it, with the roots it holds: none
        that a shown Entry's file has too, nor the configuration's."""
        return {path: roots for path, roots in self._roots().items() if components(path) not in self.paths}

    def _roots(self) -> dict[str, list[dict[str, Any]]]:
        held: dict[str, list[dict[str, Any]]] = {}
        for node in self.nodes():
            for path in dict.fromkeys((node["path"], node.get("recorded"))) if node["parent"] is None else ():
                if path and path != REGISTRIES_FILE:
                    held.setdefault(path, []).append(node)
        return held

    def alike(self) -> Iterator[Thing]:
        """The last name of each withheld file that a shown file's equals but for what parts its words, with its
        extension, and without it where it tells: what `--plan` names and does not refuse."""
        shown = {words for words, _ in self.last_names}
        for name in dict.fromkeys(map(posixpath.basename, self._roots())):
            form = as_decoded(name).form(True)
            if form[0] and form[0] in shown and form not in self.last_names:
                stem = posixpath.splitext(name)[0]
                for said in (name, stem) if self._tells(stem) else (name,):
                    words, partings = as_decoded(said).form(True)
                    for thing in self._path(name, said, stem):
                        if thing.words == words:
                            yield replace(thing, said=name, partings=partings)

    def places(self) -> Iterator[Thing]:
        """What no policy lets out."""
        for path, roots in self.files_held().items():
            node = file_node(path, roots)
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
                for text in dict.fromkeys((node["title"], self.heading(node) or node["title"])):
                    for read in distinct(text):
                        yield from self._anchors(node["address"], node["title"], read.text)

    def _path(self, node: str, said: str, named: str, page: bool = False, longer: Around | None = None) -> Iterator[Thing]:
        """`said`, a path or its page, whose last name is the last component of `named`."""
        name = posixpath.basename(named)
        tells = self._tells(name)
        for read, read_name in zip(readings(Traced(said)), readings(Traced(name))):
            words, last = Words(read), Words(read_name)
            if not words.exact:
                continue
            ends = not page or tells or words.lowered[-len(last.lowered):] != last.lowered
            edges = (last.text[:last.spans[0][0]], last.text[last.spans[-1][1]:]) if last.spans else ("", "")
            yield Thing(node, said, words.lowered, PATH, blank=words.blank(0, len(words.spans)), whole=not tells,
                        last=None if ends else len(words.exact) - len(last.exact), edges=edges,
                        shown=self._shown(words) if page else (), longer=(
                            *self.path_around(words.lowered, tells), *(longer(words.lowered) if longer else ())))

    def _shown(self, words: Words) -> tuple[str, ...]:
        """Each anchor of a shown heading that has these words."""
        return tuple(self.anchors.get(words.lowered, ()))

    def _page(self, node: str, path: str, longer: Around | None = None) -> Iterator[Thing]:
        """Where a site publishes a file, or a folder, by the shortest tail no shown page ends with."""
        own = next((ending for ending in endings(path) if components(ending) not in self.pages), None) if path else None
        if own is not None and as_decoded(own).form(True) not in self.own_pages:
            yield from self._path(node, own, own, True, longer)

    def _tells(self, name: str) -> bool:
        """Whether a last name is read wherever it stands: two runs or more, one of them no number, and more than an
        Address."""
        *before, last = RUN.findall(folded(decoded(Traced(name)).text)) or [""]
        return bool(before) and any(map(LETTER.search, (*before, last))) and not (
            LETTER.search(last) is None and before in self.prefix_runs)

    def _anchors(self, node: str, said: str, title: str) -> Iterator[Thing]:
        for words in self.slugs(title):
            yield Thing(node, said, words.lowered, ANCHOR, edges=(words.text[:words.spans[0][0]], ""),
                        shown=self._shown(words))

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
                    if read.exact and read.form(False) not in self.said:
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
            for written, split in ((f"{prefix}-{rest}", len(as_decoded(prefix).lowered)), (prefix + rest, 0)):
                yield Thing(address, address, as_decoded(written).lowered, ADDRESS, split=split)

    def addresses(self) -> Iterator[tuple[str, tuple[str, ...]]]:
        """Each withheld Address in the graph's order, with the prefixes it is written in."""
        return ((node["address"], tuple(_prefixes(self.kinds[node["registry"]]))) for node in self.nodes())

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
            if read.form(False) in self.told:
                continue
            if len(read.exact) > 1:
                yield Thing(node, title, read.exact, TITLE, longer=around(read.exact))
            for words in self.slugs(read.text):
                if len(words.exact) > 1:
                    yield Thing(node, title, words.lowered, SLUG, edges=(words.text[:words.spans[0][0]], ""),
                                shown=self._shown(words))
            yield from self._anchors(node, title, read.text)

    def parts(self) -> Iterator[Thing]:
        """The part of each withheld title before its first `:`, read as a title, and the whole title beside it, whose
        node is the Address and a `:`: what `--plan` names and does not refuse, where the whole does not stand."""
        for node, title in self.withheld_titles():
            part = before_colon(title)
            things = [Thing(node, part, read.exact, TITLE, longer=self.name_around(read.exact)) for read in distinct(part)
                      if len(read.exact) > 1 and read.form(False) not in self.told] if part else []
            if things:
                yield from (*things, *self._title(f"{node}:", title, self.name_around))

    def seen(self) -> Iterator[Thing]:
        """Each withheld title in any case, one of one word too: what `--plan` names and does not refuse."""
        for node, title in self.withheld_titles():
            for read in distinct(title):
                if read.exact and read.form(False) not in self.told:
                    yield Thing(node, title, read.lowered, SEEN)


def before_colon(title: str) -> str:
    """The part of a title before its first `:`, nothing where it holds none."""
    part, colon, _ = title.partition(":")
    return part.strip() if colon else ""


def _prefixes(kind: dict[str, Any]) -> list[str]:
    return [kind["prefix"], *((kind.get("declared") or {}).get("former") or ())]


def _sections(kind: dict[str, Any]) -> list[str]:
    return [section["title"] for section in (kind.get("declared") or {}).get("sections") or ()]


def _headings(kind: dict[str, Any]) -> Iterator[str]:
    """The heading of each section a Registry declares, by its title alone and with its label, as each of the forms the
    Registry declares for a heading writes it."""
    syntaxes = [form for form in kind.get("forms") or () if form.get("on") == "heading" and "{label}" in form["syntax"]]
    for section in (kind.get("declared") or {}).get("sections") or ():
        yield section["title"]
        for form in syntaxes if section.get("label") else ():
            label = form["syntax"].replace("{label}", section["label"])
            yield f"{section['title']}{label}" if form["at"] == "end" else f"{label}{section['title']}"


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
