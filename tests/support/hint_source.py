"""A Prompt hint asked in this process (ADR-22), and the count of the work it does.

`source` is an imported Knowledge base (`engine.imported.Imported`) written by hand from titles, texts and names: the
cheapest source of a Judged tree the matcher asks, with no git, no ledger and no engine. `answered` is the hint's own
answer over it, `reference` the answer of the frozen matcher (`support.hint_reference`) over the same source.

`work` counts instead of timing, so a loaded machine changes nothing: the same call counts the same twice."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Callable, NamedTuple

from support import hint_reference
from tessr.citations import hints
from tessr.engine.imported import Imported, Part


class Entry(NamedTuple):
    """An Entry of the Registry `DEC`, the next number its own: its title, the titles of its sections, its text."""

    title: str
    sections: tuple[str, ...] = ()
    text: str = ""


def _line(address: str, registry: str, title: str, parent: str | None, **more: Any) -> dict[str, Any]:
    root = address.partition(".")[0]
    return {"address": address, "parent": parent, "registry": registry, "state": "bound", "title": title,
            "kind": "section" if parent else "root", "line": None, "path": None,
            "resolve": {"address": address, "id": root, "registry": registry, "state": "bound", "path": None}, **more}


def source(entries: list[Entry], names: list[tuple[str, ...]] = (), slugs: str = "ascii") -> Imported:
    """`entries` as `DEC-1`, `DEC-2`…, their sections `DEC-1.1`, `DEC-1.2`…, and each tuple of `names` as a Global Entry
    `NAME-1`, `NAME-2`…, its primary name first. `DEC` is read `strict` and was once `OLD`."""
    nodes, text = [], b""
    for number, entry in enumerate(entries, 1):
        address, body = f"DEC-{number}", f"# {entry.title}\n\n{entry.text}\n".encode()
        nodes.append(_line(address, "dec", entry.title, None, text_at=len(text), text_bytes=len(body)))
        nodes += [_line(f"{address}.{place}", "dec", title, address) for place, title in enumerate(entry.sections, 1)]
        text += body
    nodes += [_line(f"NAME-{number}", "names", held[0], None, names=list(held), ended=[])
              for number, held in enumerate(names, 1)]
    declared = {"cite_policy": "strict", "former": []}
    registries = [{"registry": "dec", "prefix": "DEC", "title": "dec", "storage": "directory",
                   "declared": {**declared, "former": ["OLD"]}},
                  {"registry": "names", "prefix": "NAME", "title": "names", "storage": "global", "global": True,
                   "declared": declared}]
    stamp = {"scope": "app", "slugs": slugs, "project": "app", "commit": "c" * 40,
             "view": {"name": "v", "dangling": "allow", "history": True, "open": [], "withholds": True}}
    return Imported(Part({"registries": registries, "stamp": stamp}, nodes, [], text, "identity"))


def frozen_titles(graph: Imported) -> hint_reference.Titles:
    """The frozen matcher's title table over `graph`, from the lines `Imported.titles` reads."""
    own = [node for node in graph.part.nodes if not graph.is_global(node["address"])]
    roots = [node for node in own if node["parent"] is None]
    return hint_reference.Titles(graph.slugs, [(node["address"], node["title"]) for node in roots],
                                 [hints.sets_of(graph.served(node), graph.slugs) for node in roots],
                                 [(node["address"], node["title"]) for node in own if node["parent"] is not None])


def answered(graph: Imported, prompt: str) -> dict[str, Any]:
    return hints.hint(graph, prompt, graph.titles)


class Work(NamedTuple):
    """What a call did. `steps`: the lines of the product's Python it ran (`OWN`), each turn of a loop or of a
    comprehension one. `read`: the characters copied by slices of the prompt, and the characters or items each scanning
    method of a string, a list or a tuple went over (`str.find`, `list.index`). `scans`: how many times a pattern was
    run over a text (`PATTERN_SCANS`); what a pattern reads is not seen, so a caller holds the prompt still and counts
    the runs."""

    steps: int
    read: int
    scans: int


SCANS = frozenset({"find", "rfind", "index", "rindex", "count", "split", "rsplit", "replace", "partition"})
PATTERN_SCANS = frozenset({"search", "finditer", "findall", "split", "scanner"})


OWN = str(Path(hints.__file__).parents[1])
"""The product's package: `work` counts the steps of its code alone. A hint over a clone also runs git, and Python polls
while it waits (`subprocess`, `selectors`, `foundation.gitio`): those steps follow the machine's load, up to 190 more or
fewer from one call to the next."""
WAITS = str(Path(OWN) / "foundation" / "gitio.py")


class _Counted(str):
    """A prompt that counts the characters its slices copy."""

    copied = 0

    def __getitem__(self, key: Any) -> str:
        found = super().__getitem__(key)
        self.copied += len(found)
        return found


def work(ask: Callable[[str], Any], prompt: str) -> Work:
    """The work of `ask(prompt)`, counted by the interpreter's own tracing."""
    steps = read = scans = 0

    def line(_: Any, event: str, __: Any) -> Any:
        nonlocal steps
        steps += event == "line"
        return line

    def trace(frame: Any, _: str, __: Any) -> Any:
        return line if frame.f_code.co_filename.startswith(OWN) and frame.f_code.co_filename != WAITS else None

    def profile(_: Any, event: str, called: Any) -> None:
        nonlocal read, scans
        if event != "c_call":
            return
        held, name = getattr(called, "__self__", None), getattr(called, "__name__", "")
        if isinstance(held, (str, list, tuple)) and name in SCANS:
            read += len(held)
        elif isinstance(held, re.Pattern) and name in PATTERN_SCANS:
            scans += 1

    text = _Counted(prompt)
    before = sys.gettrace(), sys.getprofile()
    sys.settrace(trace)
    sys.setprofile(profile)
    try:
        ask(text)
    finally:
        sys.setprofile(before[1])
        sys.settrace(before[0])
    return Work(steps, read + text.copied, scans)
