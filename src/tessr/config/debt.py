"""The debt a declaration keeps (ADR-26.2.25.2 to .4): the findings of the check it would give, as the record that `--json`
carries, the lines of a run render (`wire.debt_kept_lines`) and `citations.debt` is written from."""

from __future__ import annotations

import posixpath
from collections import Counter
from typing import Any, Iterable

from ..foundation import deal

UNREAD = ("E-CHECK-BINARY", "E-CHECK-DEPTH", "E-CHECK-CONFLICT")
"""The codes of a file that `check` cannot read whole: what it holds is unknown, never none (ADR-26.2.25.2)."""


def _bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


@deal.post(lambda result: {item["path"] for item in result["unread"]}.isdisjoint(
    path for unit in result["units"] for path in unit["paths"]), message="no file is both counted and not read whole")
def record(findings: Iterable[tuple[str, str]]) -> dict[str, Any]:
    """The debt record of `findings`, each a `(path, code)`: each folder that directly holds kept files, `.` for the root,
    and each file not read whole, whose findings are not counted."""
    codes: dict[str, list[str]] = {}
    for path, code in findings:
        codes.setdefault(path, []).append(code)
    unread = [{"path": path, "code": code} for path in sorted(codes, key=_bytes)
              for code in [code for code in codes[path] if code in UNREAD][:1]]
    folders: dict[str, list[str]] = {}
    for path in sorted(codes.keys() - {item["path"] for item in unread}, key=_bytes):
        folders.setdefault(posixpath.dirname(path) or ".", []).append(path)
    units = []
    for folder in sorted(folders, key=_bytes):
        counted = Counter(code for path in folders[folder] for code in codes[path])
        units.append({"unit": folder, "findings": counted.total(), "files": len(folders[folder]),
                      "codes": dict(sorted(counted.items())), "paths": folders[folder]})
    return {"computed": True, "reason": None, "units": units, "unread": unread}


def listed(debt: dict[str, Any]) -> list[str]:
    """The files that a declaration of the debt record `debt` lists in `citations.debt`, in byte order."""
    return sorted([*(path for unit in debt["units"] for path in unit["paths"]), *(item["path"] for item in debt["unread"])],
                  key=_bytes)
