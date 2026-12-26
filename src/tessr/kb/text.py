"""`tessr kb text <file>` (ADR-30.2.8): a Knowledge base file printed as one Markdown text, its `README.md` then its
`text.md`, for an agent that takes pasted text alone (ADR-30.2.3); a merged file as its own `README.md`, then each
part's `README.md` and `text.md` in member order (ADR-38.2.7). It reads the file alone: no repository, no engine.

It prints nothing of a file the one reader refuses: the zip checked whole, every member's digest proved against the
manifest, its format and its requirements read (`container.read_any`)."""

from __future__ import annotations

import argparse
import json
import sys

from .container import README, TEXT, Merged, opened, read_any
from ..foundation.errors import visible

NOTICE_BYTES = 400_000
"""Past this size, about 100 000 tokens at about 4 bytes a token, the single-file form is whole only in a large
context: the command says so on standard error (ADR-30.2.3)."""


def text(args: argparse.Namespace) -> int:
    held = read_any(opened(args.file), visible(args.file))
    if isinstance(held, Merged):
        form = held.members[README] + b"".join(part.members[README] + part.members[TEXT] for part in held.parts)
    else:
        form = held.members[README] + held.members[TEXT]
    if args.json:
        sys.stdout.write(json.dumps({"bytes": len(form), "text": form.decode("utf-8")}, sort_keys=True,
                                    ensure_ascii=False) + "\n")
    else:
        sys.stdout.flush()
        sys.stdout.buffer.write(form)
        sys.stdout.buffer.flush()
    if len(form) > NOTICE_BYTES:
        sys.stderr.write(f"tessr: notice: this text is {len(form)} bytes, about {len(form) // 4} tokens: past "
                         f"{NOTICE_BYTES} bytes, read the file's members by the index in its README.md with a file "
                         "reader\n")
    return 0
