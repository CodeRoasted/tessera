"""The view policy file (ADR-30.2.4): TOML, any number of views, each a list of what it includes and excludes, what a
Citation leaving it meets (`dangling`), whether a retired node shows its text (`history`), and the foreign scopes a
Citation may stay open into (`open`), what a foreign Citation `check` refuses meets (`foreign_broken`), and the URL the
file names its repository by (`repository`).

A view is read in two steps. `load` refuses a file or a view whose shape is wrong before anything else is read; then
`Selection` refuses every string that names nothing the graph declares, before anything is written. Every refusal is
`E-KB-POLICY`, naming the view and the string or key."""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass
from typing import Any

from urllib.parse import urlsplit

from .refusal import refused as kb_refused
from ..foundation import toml
from ..foundation.errors import TesseraError, in_next, key_in_next, literal, name_in_next, operand

SCHEMA = 1
POLICIES = ("block", "remove", "allow", "redact")
"""The `dangling` policies (ADR-30.2.5), `block` the default."""
FOREIGN = ("block", "mark")
"""The `foreign_broken` policies (ADR-30.2.8), `block` the default: a foreign Citation `check` refuses refuses the
export; under `mark` it does not, when every finding of the graph's verdict is such a Citation (`verdict.foreign`), and
the file keeps it as written and lists it as broken at export when `open` names its scope; else it leaves the view."""
KEYS = {"include", "exclude", "dangling", "history", "open", "repository", "foreign_broken"}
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
    repository: str | None = None
    """The URL the file names its repository by (ADR-30.2.4), declared, never read from the clone's remote."""
    foreign_broken: str = "block"
    """What a foreign Citation `check` refuses meets (`FOREIGN`)."""


def refused(view: str, what: str, message: str, expected: str, found: str, next: str) -> TesseraError:
    return kb_refused("E-KB-POLICY", f"view {view}: {what}", message, expected, found, next)


def found(value: Any) -> str:
    """A value the policy file gave, as a refusal's found part writes it (ADR-23): a string between double quotes
    (`literal`), a TOML date or time as TOML writes it, an array and a table item by item, a boolean and a number as
    JSON writes them."""
    if isinstance(value, str):
        return literal(value)
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(found(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{literal(key)}: {found(item)}" for key, item in value.items()) + "}"
    return json.dumps(value)


def strings(view: str, key: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise refused(view, key, f"{key} is no list of strings", "a list of strings", found(value),
                      f"write {key} = [\"…\"]")
    return tuple(value)


def repository(view: str, value: Any) -> str | None:
    """The view's `repository`, an `https://` URL with a host and a path and no user information, query or fragment
    (ADR-30.2.4), or None when the view declares none."""
    if value is None:
        return None
    parts = urlsplit(value) if isinstance(value, str) else None
    if parts is None or parts.scheme != "https" or not parts.hostname or parts.path in ("", "/") \
            or parts.username is not None or parts.password is not None or parts.query or parts.fragment \
            or "?" in value or "#" in value:
        raise refused(view, "repository", "repository is no https URL with a host and a path, and no user "
                      "information, query or fragment", "https://<host>/<path>", found(value),
                      'write repository = "https://<host>/<path>", as the publisher wants it read')
    return value


def load(data: bytes, where: str, name: str) -> View:
    """The view `name` of the policy file whose bytes are `data`, read from `where`, its shape proved."""
    try:
        document = toml.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError) as cause:
        raise kb_refused("E-KB-POLICY", where, "the policy file is no TOML", "a TOML file", str(cause),
                         f"correct {operand(where)}") from None
    unknown = sorted(set(document) - {"schema", "views"})
    if unknown:
        raise kb_refused("E-KB-POLICY", where, f"the policy file declares an unknown key: {unknown[0]}",
                         "schema and views", unknown[0], f"remove {in_next(unknown[0], 'the key named above')} from {operand(where)}")
    if document.get("schema") != SCHEMA:
        raise kb_refused("E-KB-POLICY", where, "the policy file's schema is not the one this tessr reads",
                         f"schema = {SCHEMA}", found(document.get("schema")), f"write schema = {SCHEMA}")
    views = document.get("views", {})
    if not isinstance(views, dict) or not isinstance(views.get(name), dict):
        declared = sorted(views) if isinstance(views, dict) else []
        raise kb_refused("E-KB-POLICY", f"view {name}", f"{where} declares no view {name}", f"[views.{name}]",
                         ", ".join(declared) or "no view", f"declare [views.{key_in_next(name)}] in {operand(where)}")
    table = views[name]
    unknown = sorted(set(table) - KEYS)
    if unknown:
        raise refused(name, unknown[0], f"no view key is named {unknown[0]}", ", ".join(sorted(KEYS)), unknown[0],
                      f"write one of {', '.join(sorted(KEYS))}")
    dangling = table.get("dangling", "block")
    if dangling not in POLICIES:
        raise refused(name, "dangling", f"{found(dangling)} is no policy", " or ".join(POLICIES), found(dangling),
                      f"write one of {', '.join(POLICIES)}")
    foreign = table.get("foreign_broken", "block")
    if foreign not in FOREIGN:
        raise refused(name, "foreign_broken", f"{found(foreign)} is no foreign_broken policy", " or ".join(FOREIGN),
                      found(foreign), f"write one of {', '.join(FOREIGN)}, or leave it out")
    history = table.get("history", False)
    if not isinstance(history, bool):
        raise refused(name, "history", "history is no boolean", "true or false", found(history),
                      "write history = true or false")
    return View(name, strings(name, "include", table.get("include", [])),
                strings(name, "exclude", table.get("exclude", [])), dangling, history,
                strings(name, "open", table.get("open", [])), repository(name, table.get("repository")), foreign)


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
        `exclude` of a Global entry's number, an Address whose number is padded, its `next:` naming it unpadded, and an
        `open` that names no scope of the graph's `declared_scopes`, or one declared `judged = false`."""
        kinds = {kind["registry"]: kind for kind in graph["kinds"]}
        prefixes = {kind["prefix"]: kind for kind in kinds.values()}
        names = {name: item["address"] for item in graph["names"] for name in item["names"]}
        named_by = {item["address"]: item["names"][0] for item in graph["names"] if item["names"]}
        pattern = re.compile(r"(?P<prefix>[A-Za-z][A-Za-z0-9_]*)-(?P<padding>0*)(?P<number>[1-9][0-9]*)(?P<section>(?:\.[^.\s]+)+)?")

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
                raise refused(view.name, f"{key} {literal(string)}",
                              "no declared registry key, declared name or address of a declared prefix",
                              "a registry key, a declared name or an address", found(string),
                              f"correct {key}; to list the registries: tessr status; to read a name: tessr brief <name>")
            kind = prefixes[match["prefix"]]
            if kind.get("global"):
                address = f"{match['prefix']}-{match['number']}"
                said = named_by.get(address)
                raise refused(view.name, f"{key} {literal(string)}", "a global entry is selected by its name, never by its "
                              "number", "a declared name", found(string) + (f"; its name: {literal(said)}" if said and not in_next(said, "") else ""),
                              f"write {name_in_next(said)} in its place" if said else "write the entry's name")
            if match["padding"]:
                unpadded = f"{match['prefix']}-{match['number']}{match['section'] or ''}"
                raise refused(view.name, f"{key} {literal(string)}", "an address is written with its number unpadded, "
                              "as a citation writes it; an entry's folder name is no address", "an address",
                              found(string), f"write {in_next(unpadded, 'the address unpadded', quotes=True)} in its place")
            if match["section"] and key == "include":
                raise refused(view.name, f"{key} {literal(string)}", "a view includes registries, entries and names, never a "
                              "section", "a registry key, an entry or a name", found(string),
                              f"include {match['prefix']}-{match['number']} and exclude what it withholds")
            return "address", string

        included = [read("include", string) for string in view.include]
        excluded = [read("exclude", string) for string in view.exclude]
        declared = {item["scope"]: item["judged"] for item in graph["declared_scopes"]}
        for scope in view.open:
            if scope not in declared:
                raise refused(view.name, f"open {literal(scope)}", "no scope the configuration declares",
                              "a declared scope", ", ".join(sorted(declared, key=str.encode)) or "no declared scope",
                              f"take {in_next(scope, 'the scope named above', quotes=True)} out of open, or declare the scope")
            if not declared[scope]:
                raise refused(view.name, f"open {literal(scope)}", "the scope is declared judged = false, so no citation "
                              "of it is judged and open would keep none", "a judged scope", "judged = false",
                              f"take {in_next(scope, 'the scope named above', quotes=True)} out of open")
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
