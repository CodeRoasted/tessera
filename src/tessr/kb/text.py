"""`tessr kb text <file>` (ADR-30.2.8): a Knowledge base file printed as one Markdown text, its `README.md` then its
`text.md`, for an agent that takes pasted text alone (ADR-30.2.3). It reads the file alone: no repository, no engine.

It reads what it prints and no more: a zip whose members are the file's five, in order, and a manifest of the format
this build writes. Proving every member's digest is `tessr kb verify`'s."""

from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

from .refusal import refused
from .container import FORMAT, MANIFEST, MEMBERS, README, TEXT
from ..foundation.errors import sent

NOTICE_BYTES = 400_000
"""Past this size, about 100 000 tokens at about 4 bytes a token, the single-file form is whole only in a large
context: the command says so on standard error (ADR-30.2.3)."""


def members(path: str) -> dict[str, bytes]:
    """The file's members by name, refused `E-KB-MEMBER` when it is no zip of the five members in order, and
    `E-KB-FORMAT` when its first member is not a manifest of format 3."""
    try:
        data = Path(path).read_bytes()
    except OSError as cause:
        raise refused("E-KB-MEMBER", path, "the file cannot be read", "a knowledge base file",
                      cause.strerror or type(cause).__name__,
                      "name a knowledge base file; to write one: tessr kb export <view>") from None
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if names[:1] != [MANIFEST]:
                raise refused("E-KB-FORMAT", path, "the file's first member is not a manifest this tessr reads",
                              MANIFEST, names[0] if names else "no member",
                              "print it with a tessr that reads it, or export it again")
            if names != list(MEMBERS):
                raise refused("E-KB-MEMBER", path, "the file's members are not a knowledge base file's, in order",
                              ", ".join(MEMBERS), ", ".join(names), "export the file again")
            read = {name: archive.read(name) for name in names}
    except (zipfile.BadZipFile, EOFError) as cause:
        raise refused("E-KB-MEMBER", path, "the file is no zip archive", "a knowledge base file", str(cause),
                      "name a knowledge base file; to write one: tessr kb export <view>") from None
    try:
        stated = json.loads(read[MANIFEST]).get("format")
    except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        stated = None
    if stated != FORMAT:
        raise refused("E-KB-FORMAT", path, "the file's manifest states no format this tessr reads", f"format {FORMAT}",
                      sent(stated), "print it with a tessr that reads it, or export it again")
    return read


def text(args: argparse.Namespace) -> int:
    read = members(args.file)
    form = read[README] + read[TEXT]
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
