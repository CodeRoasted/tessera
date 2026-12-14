"""The refusals of `tessr kb`, the second floor's commands (ADR-30.2.8): one view of this repository's Knowledge base
written at a commit as one file, read without git or an engine, and that file printed as one Markdown text. Every
refusal is a code of `tessr` (ADR-30.2.9)."""

from __future__ import annotations

import json

from ..foundation.errors import Diagnostic, TesseraError, literal


def refused(code: str, location: str, message: str, expected: str, found: str, next: str,
            extra: dict | None = None, listing: str = "") -> TesseraError:
    """A refusal of `tessr kb`, its one diagnostic written as every code of `tessr` is (UGD-20); `extra`, what its
    `--json` answer holds beside `error`, and `listing`, the same list as the lines printed after its message: the
    citations a `block` view leaves, the places of a residue."""
    return TesseraError(Diagnostic(code, location, message, expected, found, next), extra, listing)


def quoted(value: object) -> str:
    """A value a file holds, as a refusal's `found` writes it: a string between double quotes (`errors.literal`), any
    other value as JSON writes it, one JSON has no form for (a TOML date) as its own text between double quotes."""
    return literal(value) if isinstance(value, str) else json.dumps(value, default=lambda other: str(other))
