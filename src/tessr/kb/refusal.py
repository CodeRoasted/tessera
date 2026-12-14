"""The refusals of `tessr kb`, the second floor's commands (ADR-30.2.8): one view of this repository's Knowledge base
written at a commit as one file, read without git or an engine, and that file printed as one Markdown text. Every
refusal is a code of `tessr` (ADR-30.2.9); a refusal that lists what it refuses is `Listed`."""

from __future__ import annotations

import json

from ..foundation.errors import Diagnostic, TesseraError, literal


def refused(code: str, location: str, message: str, expected: str, found: str, next: str,
            extra: dict | None = None) -> TesseraError:
    """A refusal of `tessr kb`, its one diagnostic written as every code of `tessr` is (UGD-20); `extra`, what its
    `--json` answer holds beside `error`: the list a `block` or residue refusal prints after its message."""
    return TesseraError(Diagnostic(code, location, message, expected, found, next), extra)


class Listed(TesseraError):
    """A refusal followed by the list of what it refuses (ADR-30.2.5): the citations a `block` view leaves, the places
    of a residue. `listing`, those lines as text, printed after the refusal; with `--json` the same list stands beside
    `error` in the answer, under the key `extra` names."""

    def __init__(self, refusal: TesseraError, listing: str):
        super().__init__(refusal.diagnostics[0], refusal.extra)
        self.listing = listing


def quoted(value: object) -> str:
    """A value a file holds, as a refusal's `found` writes it: a string between double quotes (`errors.literal`), any
    other value as JSON writes it, one JSON has no form for (a TOML date) as its own text between double quotes."""
    return literal(value) if isinstance(value, str) else json.dumps(value, default=lambda other: str(other))
