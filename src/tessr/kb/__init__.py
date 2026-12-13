"""The second floor's exporter (ADR-30): one view of this repository's Knowledge base written at a commit as one file,
read without git or an engine, and that file printed as one Markdown text. `tessr kb export` and `tessr kb text` are
its commands (ADR-30.2.8); the graph it cuts is the one `POST /v1/graph` answers, read in the same request as every
other read, so it never runs git and never reads a clock."""

from __future__ import annotations

from ..foundation.errors import Diagnostic, TesseraError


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
