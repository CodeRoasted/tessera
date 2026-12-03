"""The ignore list (UG-7.3, ADR-11): `.tessera/ignore.toml`, the findings a project judges false positives, each
named by code, path and address, with a count and a reason. Two lists are read, the default branch's and the judged
tree's: the entries that apply are their intersection (the lower count, the judged tree's reason), or the judged
tree's own list when the tree differs from the default branch's commit only at that file. `check` ignores each
matching finding up to the applying count in location order, and on a full check refuses an entry of the judged
tree's list whose finding the tree holds fewer times than its count (`E-IGNORE-STALE`). A list holding any defect
ignores nothing."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from importlib import resources
from typing import Any

from .. import quantity
from ..config.config import FormatContext, SchemaValidator, dotted, parse_toml
from ..foundation.errors import Diagnostic
from .citations import Citation

IGNORE_FILE = ".tessera/ignore.toml"
IGNORE_SCHEMA_FILE = "schema/tessera-ignore-1.json"
IGNORABLE = frozenset({
    "E-ENTRY-UNBOUND", "E-FORM-NAME", "E-ENTRY-NAME", "E-FORM-ANCHOR", "E-FORM-LABEL", "E-FORM-ROWS",
    "E-ENTRY-UNREGISTERED",
    "E-CITE-UNKNOWN", "E-CITE-PADDED", "E-CITE-WIDTH", "E-CITE-SECTION", "E-CITE-PENDING", "E-CITE-PROVISIONAL", "E-CITE-STALE", "E-CITE-IDENTITY",
    "E-CITE-HISTORY", "E-CITE-DROPPED",
    "E-CITE-RELEASED", "E-CITE-REMOVED", "E-CITE-FROM",
})
ADDRESSED_PREFIX = "E-CITE-"
DEFAULT_COUNT = 1
NEVER_FALSE_POSITIVE = frozenset({"E-FORM-PORTABLE"})
TREE = "tree"
INTERSECTION = "intersection"
ENTRY_APPLIES = ("an item applies once it is on the default branch, and only to a finding already there: fix a "
                 "finding your change brings at its line (a code span or a quotation for a citation), or land the "
                 "item alone if the finding is on the default branch")
"""The `next:` of a finding the judged tree's list holds an item for beyond what applies (UG-7.3, ADR-11.2): a branch
never grants itself a silence, so a finding the change brings is fixed at its line. A printed line calls an element of
the list an item, so that "entry" keeps the one sense Entry declares (ADR-11.2)."""
_HEADER = re.compile(rb"^[ \t]*\[\[[ \t]*ignore[ \t]*\]\][ \t]*(#.*)?$")


@dataclass(frozen=True)
class Entry:
    """One entry: the finding it names, how many such findings it ignores, the review record, and where it is
    written (its `[[ignore]]` line, else its key path)."""

    code: str
    path: str
    address: str | None
    count: int
    reason: str
    location: str

    @property
    def finding(self) -> tuple[str, str, str | None]:
        return (self.code, self.path, self.address)


@dataclass(frozen=True)
class Ignored:
    """A finding an entry ignored, with that entry's reason."""

    finding: Diagnostic
    reason: str

    def to_json(self) -> dict[str, Any]:
        return {**self.finding.to_json(), "reason": self.reason}


def _schema() -> dict[str, Any]:
    return json.loads(resources.files("tessr.config").joinpath(IGNORE_SCHEMA_FILE).read_text("utf-8"))


def _headers(data: bytes) -> list[int]:
    """The line of each `[[ignore]]` header, in order."""
    return [number for number, line in enumerate(data.split(b"\n"), 1) if _HEADER.match(line.rstrip(b"\r"))]


def read(data: bytes | None, ctx: FormatContext) -> tuple[tuple[Entry, ...], list[Diagnostic]]:
    """The entries of one ignore list's bytes and its defects; an absent file is an empty list. With any defect, no
    entry is returned: a list is reviewed whole, and a defective one ignores nothing."""
    if data is None:
        return (), []
    document, errors = parse_toml(IGNORE_FILE, data)
    if document is None:
        return (), errors
    schema = _schema()
    errors = list(SchemaValidator(schema, IGNORE_FILE, ctx).validate(schema["$defs"]["ignore"], document, ()))
    flagged = {error.location for error in errors}
    items = document.get("ignore", [])
    items = items if isinstance(items, list) else []
    headers = _headers(data)
    entries: list[Entry] = []
    seen: dict[tuple[str, str, str | None], str] = {}
    for position, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        key = ("ignore", position)
        code = item.get("code")
        if isinstance(code, str) and f"{IGNORE_FILE}#{dotted(key + ('code',))}" not in flagged:
            if code not in IGNORABLE:
                why = (": a name that is not portable, or that collides, is never a false positive"
                       if code in NEVER_FALSE_POSITIVE else
                       ": a retired name is rewritten, or quoted in a code span, in the line that writes it"
                       if code == "E-CITE-NAME-RETIRED" else
                       ": a name's number is replaced by the name, or quoted in a code span, in the line that writes it"
                       if code == "E-CITE-NAME-NUMBER" else "")
                errors.append(Diagnostic(
                    "E-IGNORE-CODE", f"{IGNORE_FILE}#{dotted(key + ('code',))}", f"{code} cannot be ignored{why}",
                    "a code check reports with exit 1 in C2 to C4: " + ", ".join(sorted(IGNORABLE)), code,
                    "remove the item: a configuration defect, a run that cannot judge and the ignore list's own "
                    "findings are fixed, never ignored", path=IGNORE_FILE))
                continue
            address_at = f"{IGNORE_FILE}#{dotted(key + ('address',))}"
            if code.startswith(ADDRESSED_PREFIX) and "address" not in item:
                errors.append(Diagnostic("E-CONFIG-SCHEMA", address_at, "missing required key address",
                                         "key address, the cited address of the finding", "nothing",
                                         f"add address to [{dotted(key)}]", "required", path=IGNORE_FILE))
                continue
            if not code.startswith(ADDRESSED_PREFIX) and "address" in item:
                errors.append(Diagnostic("E-CONFIG-SCHEMA", address_at, f"a finding {code} carries no address",
                                         "no key address", "key address", f"remove address from [{dotted(key)}]",
                                         "address", path=IGNORE_FILE))
                continue
        if any(location.startswith(f"{IGNORE_FILE}#{dotted(key)}") for location in flagged):
            continue
        location = (f"{IGNORE_FILE}:{headers[position]}:1" if len(headers) == len(items)
                    else f"{IGNORE_FILE}#{dotted(key)}")
        entry = Entry(item["code"], item["path"], item.get("address"), item.get("count", DEFAULT_COUNT),
                      item["reason"], location)
        if entry.finding in seen:
            named = ", ".join(part for part in entry.finding if part is not None)
            errors.append(Diagnostic("E-IGNORE-DUPLICATE", f"{IGNORE_FILE}#{dotted(key)}",
                                     f"a second item names the finding {named}", "one item per finding",
                                     f"a second item, the first at {seen[entry.finding]}",
                                     "merge the two items into one, its count the findings it ignores",
                                     path=IGNORE_FILE))
            continue
        seen[entry.finding] = entry.location
        entries.append(entry)
    return (() if errors else tuple(entries)), errors


Finding = tuple[str, str, str | None]


@dataclass(frozen=True)
class Applying:
    """What one finding's entry ignores in a judged tree: its count and its reason."""

    count: int
    reason: str


def applying(default: tuple[Entry, ...], judged: tuple[Entry, ...], list_only: bool) -> dict[Finding, Applying]:
    """The entries that apply (UG-7.3): the judged tree's own list for a list-only tree, else the findings both
    lists hold, with the lower count and the judged tree's reason."""
    if list_only:
        return {entry.finding: Applying(entry.count, entry.reason) for entry in judged}
    counts = {entry.finding: entry.count for entry in default}
    return {entry.finding: Applying(min(entry.count, counts[entry.finding]), entry.reason)
            for entry in judged if entry.finding in counts}


def ignores(findings: list[Finding], applies: dict[Finding, Applying]) -> list[bool]:
    """Whether each of `findings`, given in location order, is ignored: each applying entry ignores its finding up to
    its count, the first ones in that order (UG-7.3). `apply` reads it, and so do the LSP door's semantic tokens,
    which mark no refusal the list ignores (UG-5.1)."""
    used: dict[Finding, int] = {}
    out = []
    for finding in findings:
        entry = applies.get(finding)
        hit = entry is not None and used.get(finding, 0) < entry.count
        if hit:
            used[finding] = used.get(finding, 0) + 1
        out.append(hit)
    return out


def apply(errors: list[Diagnostic], tokens: dict[str, Citation], applies: dict[Finding, Applying],
          judged: tuple[Entry, ...], full: bool) -> tuple[list[Diagnostic], list[Ignored]]:
    """`errors` (in location order) less the findings `applies` ignores, each up to its count in that order, and the
    ignored findings. A finding left an error while the judged tree's list (`judged`) holds its entry beyond what
    applies gets `next:` ENTRY_APPLIES. On a `full` check, each entry of `judged` whose finding the errors, counted
    before any is ignored, hold fewer times than its count is `E-IGNORE-STALE` at its line. `tokens` maps a
    citation's (or a zero-padded lookalike's) location to that token, whose address as written an addressed finding
    names; a finding's path is the one it carries (`Diagnostic.path`), never cut from its location. An entry accepts
    one verdict, not the Citation (ADR-8.2): an ignored finding's `then`, the verdicts after it at its Citation, is
    judged next, as `errors` are, so its first one no entry accepts is shown and counted."""
    held = {entry.finding: entry.count for entry in judged}
    found: dict[Finding, int] = {}
    used: dict[Finding, int] = {}
    kept: list[Diagnostic] = []
    ignored: list[Ignored] = []
    pending = list(reversed(errors))
    while pending:
        error = pending.pop()
        finding = (error.code, error.path,
                   tokens[error.location].address
                   if error.code.startswith(ADDRESSED_PREFIX) and error.location in tokens else None)
        found[finding] = found.get(finding, 0) + 1
        entry = applies.get(finding)
        hit = entry is not None and used.get(finding, 0) < entry.count
        if hit:
            used[finding] = used.get(finding, 0) + 1
            ignored.append(Ignored(error, entry.reason))
            pending.extend(reversed(error.then))
        elif held.get(finding, 0) > (entry.count if entry is not None else 0):
            kept.append(replace(error, next=ENTRY_APPLIES))
        else:
            kept.append(error)
    if full:
        for entry in judged:
            matched = found.get(entry.finding, 0)
            if matched < entry.count:
                kept.append(Diagnostic(
                    "E-IGNORE-STALE", entry.location,
                    f"the item ignoring {entry.code} in {entry.path}"
                    + (f" at {entry.address}" if entry.address is not None else "")
                    + f" matches {matched} of its {quantity(entry.count, 'finding', 'findings')}",
                    quantity(entry.count, "matching finding", "matching findings"),
                    f"{matched}", "remove the item or lower its count", path=IGNORE_FILE))
    return kept, ignored
