"""A refusal of `tessr-kb`, written as `tessr` writes its own (UGD-21): a code, where, what, what was expected and found,
and the next step, on standard error as text, or with `--json` as one object on standard output."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Refusal(Exception):
    """`code` (`E-KB-…`), `location` (the file, view or string refused), `message`, and where they help, `expected`,
    `found` and `next`; `exit` the process's status, 1 unless said. `detail`, the lines that list what it refuses,
    follows it in text; `data`, the same as fields, stands beside `error` in its JSON answer."""

    code: str
    location: str
    message: str
    expected: str | None = None
    found: str | None = None
    next: str | None = None
    exit: int = 1
    detail: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    def text(self) -> str:
        said = f"tessr-kb: error[{self.code}]: {self.location}: {self.message}"
        if self.expected is not None or self.found is not None:
            said += f"; expected {self.expected}, found {self.found}"
        return said + ".\n" + (f"  next: {self.next}\n" if self.next else "")

    def answer(self) -> dict[str, Any]:
        error = {"code": self.code, "location": self.location, "message": self.message}
        error.update({key: value for key, value in (("expected", self.expected), ("found", self.found),
                                                    ("next", self.next)) if value is not None})
        return {**self.data, "error": error, "exit": self.exit}

    def report(self, as_json: bool) -> int:
        """The refusal written, as one JSON object on standard output or as text on standard error; its exit
        status."""
        if as_json:
            sys.stdout.write(json.dumps(self.answer(), sort_keys=True, ensure_ascii=False) + "\n")
        else:
            sys.stderr.write(self.text() + self.detail)
        return self.exit
