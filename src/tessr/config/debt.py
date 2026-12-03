"""The debt a declaration brings, grouped as `tessr init` and `tessr setup declare` ask about it (ADR-26.2.25.2 and
.3): the findings by folder, and the checks of a pattern given for one; the words are `foundation.debtwords`'s."""

from __future__ import annotations

import posixpath
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable

from .. import quantity
from ..foundation.wire import DEBT_ANSWER as DEBT, EXCLUDE_ANSWER as EXCLUDE, HISTORY_ANSWER as HISTORY
from . import wildmatch


def _bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


@dataclass(frozen=True)
class Unit:
    """One folder asked about (RUL-169.1): the folder that directly holds the files with findings, or a file at the
    repository root alone; its findings counted by code, most first, and each file holding them with its count."""

    unit: str
    codes: dict[str, int]
    counts: dict[str, int]

    @property
    def paths(self) -> list[str]:
        return sorted(self.counts, key=_bytes)

    def to_json(self) -> dict[str, Any]:
        return {"unit": self.unit, "findings": sum(self.codes.values()), "files": len(self.counts),
                "codes": self.codes, "paths": self.paths, "default": DEBT}


def unit_of(path: str) -> str:
    """The unit a file with findings belongs to: its folder, or the file itself at the repository root."""
    return posixpath.dirname(path) or path


def units(findings: Iterable[tuple[str, str]]) -> list[Unit]:
    """The units of `findings`, each a `(path, code)`, in byte order of their names; each unit's codes most first, then
    by code in byte order."""
    grouped: dict[str, tuple[Counter, Counter]] = {}
    for path, code in findings:
        codes, counts = grouped.setdefault(unit_of(path), (Counter(), Counter()))
        codes[code] += 1
        counts[path] += 1
    return [Unit(name, dict(sorted(codes.items(), key=lambda item: (-item[1], _bytes(item[0])))), dict(counts))
            for name, (codes, counts) in sorted(grouped.items(), key=lambda item: _bytes(item[0]))]


def pattern_problem(value: str, unit: Unit) -> str | None:
    """Why `value` is no pattern for `unit` (ADR-26.2.25.3): no valid wildmatch, or one that leaves a file of the unit
    holding a finding unmatched, the first such file named with its count."""
    why = wildmatch.check(value)
    if why is not None:
        return f"{value if value else 'an empty answer'} is no pattern: {why}"
    for path in unit.paths:
        if not wildmatch.matches(value, path):
            return (f"the pattern leaves {path} unmatched, which holds "
                    f"{quantity(unit.counts[path], 'finding', 'findings')}")
    return None


def covered(unit: Unit, patterns: Iterable[str]) -> bool:
    """Whether the patterns an earlier answer gave cover `unit` whole: every file of it holding a finding matched."""
    patterns = list(patterns)
    return bool(patterns) and all(any(wildmatch.matches(pattern, path) for pattern in patterns) for path in unit.paths)


@dataclass
class Answered:
    """What the answers to the units' questions write (ADR-26.2.25.3): the files kept as debt, and the patterns given
    to `history` and `exclude`, each in answer order; `fix` writes nothing."""

    debt: list[str] = field(default_factory=list)
    history: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)

    def patterns(self) -> list[str]:
        return [*self.history, *self.exclude]

    def take(self, unit: Unit, answer: str, pattern: str | None) -> None:
        if answer == DEBT:
            self.debt.extend(unit.paths)
        elif answer == HISTORY and pattern is not None:
            self.history.append(pattern)
        elif answer == EXCLUDE and pattern is not None:
            self.exclude.append(pattern)

    def lists(self) -> dict[str, list[str]]:
        return {"exclude": self.exclude, "history": self.history, "debt": self.debt}
