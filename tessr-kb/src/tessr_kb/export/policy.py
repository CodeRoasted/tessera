"""The view policy file (ADR-30.2.4): TOML, any number of views, each a list of what it includes and excludes, what a
Citation leaving it meets (`dangling`), whether a retired node shows its text (`history`), and the foreign scopes a
Citation may stay open into (`open`).

A view is read in two steps. `load` refuses a file or a view whose shape is wrong before anything else is read; then
`Selection` refuses every string that names nothing the graph declares, before anything is written. Every refusal is
`E-KB-POLICY`, naming the view and the string or key."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from typing import Any

from ..errors import Refusal

SCHEMA = 1
POLICIES = ("block", "remove")
"""The `dangling` policies this exporter writes (ADR-30.2.5), `block` the default. `allow` and `redact` are decided
there too; their output waits for ADR-30's amendment of 2026-12-13, which restates redaction, so a view that declares
either is refused rather than written in a format about to change."""
HELD = ("allow", "redact")
KEYS = {"include", "exclude", "dangling", "history", "open"}
EVERYTHING = "*"
STATES_CARDED = ("retired", "removed")
"""The states whose node, under `history = false`, shows its card and no text."""


@dataclass(frozen=True)
class View:
    name: str
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    dangling: str
    history: bool
    open: tuple[str, ...]


def refused(view: str, what: str, message: str, next: str | None = None) -> Refusal:
    return Refusal("E-KB-POLICY", f"view {view}: {what}", message, next=next)


def strings(view: str, key: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise refused(view, key, f"{key} is no list of strings", f"write {key} = [\"…\"]")
    return tuple(value)


def load(data: bytes, where: str, name: str) -> View:
    """The view `name` of the policy file whose bytes are `data`, read from `where`, its shape proved."""
    try:
        document = tomllib.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as cause:
        raise Refusal("E-KB-POLICY", where, f"the policy file is no TOML: {cause}") from None
    unknown = sorted(set(document) - {"schema", "views"})
    if unknown:
        raise Refusal("E-KB-POLICY", where, f"the policy file declares an unknown key: {unknown[0]}",
                      "schema and views", unknown[0])
    if document.get("schema") != SCHEMA:
        raise Refusal("E-KB-POLICY", where, "the policy file's schema is not the one this exporter reads",
                      f"schema = {SCHEMA}", repr(document.get("schema")), f"write schema = {SCHEMA}")
    views = document.get("views", {})
    if not isinstance(views, dict) or not isinstance(views.get(name), dict):
        raise Refusal("E-KB-POLICY", f"view {name}", f"{where} declares no view {name}",
                      next=f"declare [views.{name}] in {where}")
    table = views[name]
    unknown = sorted(set(table) - KEYS)
    if unknown:
        raise refused(name, unknown[0], f"no view key is named {unknown[0]}", f"write one of {', '.join(sorted(KEYS))}")
    dangling = table.get("dangling", "block")
    if dangling in HELD:
        raise refused(name, "dangling", f"this tessr-kb writes no {dangling} view: ADR-30's amendment of 2026-12-13 "
                      "restates what it writes", f"write one of {', '.join(POLICIES)}")
    if dangling not in POLICIES:
        raise refused(name, "dangling", f"{dangling!r} is no policy", f"write one of {', '.join(POLICIES)}")
    history = table.get("history", False)
    if not isinstance(history, bool):
        raise refused(name, "history", "history is no boolean", "write history = true or false")
    return View(name, strings(name, "include", table.get("include", [])),
                strings(name, "exclude", table.get("exclude", [])), dangling, history,
                strings(name, "open", table.get("open", [])))


@dataclass(frozen=True)
class Selection:
    """What a view's strings select in one graph: the Registry keys, the Entry and section addresses it includes and
    excludes, each name read as the Address of its Global entry."""

    view: View
    registries: frozenset[str]
    included: frozenset[str]
    excluded_registries: frozenset[str]
    excluded: frozenset[str]

    @staticmethod
    def of(view: View, graph: dict[str, Any]) -> Selection:
        """The view's strings read against the graph's declarations: each refused that is no declared key, no declared
        name, no Address of a declared prefix and not `"*"`; an `include` of a section or of a Global entry's number, an
        `exclude` of a Global entry's number, and an `open` that names no scope the tree's citations name."""
        kinds = {kind["registry"]: kind for kind in graph["kinds"]}
        prefixes = {kind["prefix"]: kind for kind in kinds.values()}
        names = {name: item["address"] for item in graph["names"] for name in item["names"]}
        named_by = {item["address"]: item["names"][0] for item in graph["names"] if item["names"]}
        pattern = re.compile(r"(?P<prefix>[A-Za-z][A-Za-z0-9_]*)-(?P<number>[1-9][0-9]*)(?P<section>(?:\.[^.\s]+)+)?")

        def read(key: str, string: str) -> tuple[str, str]:
            """("registry", key) or ("address", address) for one string of `include` or `exclude`."""
            if string == EVERYTHING and key == "include":
                return "everything", string
            if string in kinds:
                return "registry", string
            if string in names:
                return "address", names[string]
            match = pattern.fullmatch(string)
            if match is None or match["prefix"] not in prefixes:
                raise refused(view.name, f"{key} {string!r}",
                              "no declared registry key, declared name or address of a declared prefix")
            kind = prefixes[match["prefix"]]
            if kind.get("global"):
                address = f"{match['prefix']}-{match['number']}"
                said = named_by.get(address)
                raise refused(view.name, f"{key} {string!r}", "a global entry is selected by its name, never by its "
                              "number", f"write {said!r} in its place" if said else "write the entry's name")
            if match["section"] and key == "include":
                raise refused(view.name, f"{key} {string!r}", "a view includes registries, entries and names, never a "
                              "section", f"include {match['prefix']}-{match['number']} and exclude what it withholds")
            return "address", string

        included = [read("include", string) for string in view.include]
        excluded = [read("exclude", string) for string in view.exclude]
        cited = set(graph["scopes"])
        for scope in view.open:
            if scope not in cited:
                raise refused(view.name, f"open {scope!r}", "no scope the tree's citations name: open names a declared "
                              "scope, judged, that the tree cites")
        everything = any(kind == "everything" for kind, _ in included)
        return Selection(
            view,
            frozenset(kinds) if everything else frozenset(value for kind, value in included if kind == "registry"),
            frozenset(value for kind, value in included if kind == "address"),
            frozenset(value for kind, value in excluded if kind == "registry"),
            frozenset(value for kind, value in excluded if kind == "address"))

    def selects(self, node: dict[str, Any]) -> bool:
        """Whether an `include` covers the node and no `exclude` does: a Registry covers its entries and their
        sections, an Entry its sections, a section its subsections."""
        def covered(addresses: frozenset[str], registries: frozenset[str]) -> bool:
            address = node["address"]
            return node["registry"] in registries or any(
                address == other or address.startswith(other + ".") for other in addresses)

        return covered(self.included, self.registries) and not covered(self.excluded, self.excluded_registries)
