"""The debt a declaration brings, grouped as `tessr init` and `tessr setup declare` ask about it (ADR-26.2.25.2 and
.3): the findings by folder, and the checks of a pattern given for one; the words are `foundation.debtwords`'s."""

from __future__ import annotations

import posixpath
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable

from ..foundation.wire import DEBT_ANSWER as DEBT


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
