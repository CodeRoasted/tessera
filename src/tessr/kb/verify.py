"""`tessr kb verify <file>` (ADR-30.2.8): a knowledge base file checked as the import checks it, by the one reader
(`container.read`), reading the file alone: no repository, no engine. It prints the file's SHA-256, its deploy
identity, which `sha256sum` prints too, and its content identity, the SHA-256 of `manifest.json` (ADR-30.2.3).

With `--expect`, a file whose SHA-256 is another is refused `E-KB-EXPECT` before any member is read. With `--trust`,
the part is verified under that trust file as the import verifies it (ADR-30.2.7): its signature, which stands beside
the file named with `.manifest.json.sig` in place of `.zip`, by a pinned key whose scopes hold the part's scope, or the
file marked `trusted = true` when it stands in the trust file's folder, as a file of the knowledge folder does; then
its date against `not_before`. The publisher is printed."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from .container import DEFAULT_MAX_LOAD_BYTES, opened, read
from .export import sidecar
from .refusal import refused
from .trust import load, publisher, stale


def signature_path(file: Path) -> Path:
    """Where a file's signature stands beside it (ADR-30.2.7): the path of its `manifest.json` for the publisher to
    sign, `.sig` after it."""
    manifest = sidecar(file)
    return manifest.with_name(manifest.name + ".sig")


def record_text(record: dict[str, Any]) -> str:
    view = record["view"] if isinstance(record["view"], dict) else {}
    lines = [f"verified {record['file']}\n", f"  sha256     {record['sha256']}\n",
             f"  identity   {record['identity']}\n",
             f"  format     {record['format']}, requires {', '.join(record['requires']) or 'nothing'}\n",
             f"  commit     {record['commit']}, committed {record['committed']}\n",
             f"  view       {view.get('name')}, withholds {str(view.get('withholds')).lower()}\n"]
    if record["publisher"] is not None:
        lines.append(f"  publisher  {record['publisher']}\n")
    return "".join(lines)


def verify(args: argparse.Namespace) -> int:
    """The verification of `args.file`; its exit status. Refused in this order: a bound that is no positive number,
    a trust file that cannot be read or is refused, a file that cannot be read, a digest other than `--expect`, the
    container and its members, the signature, the date."""
    if args.max_load_bytes is not None and args.max_load_bytes < 1:
        raise refused("E-CLI-USAGE", "--max-load-bytes", "the load bound is no positive number of bytes",
                      "a positive integer of bytes", str(args.max_load_bytes), "give --max-load-bytes a positive "
                      "integer, or leave it out for 256 MiB")
    trust = None
    if args.trust is not None:
        try:
            trust_bytes = Path(args.trust).read_bytes()
        except OSError as cause:
            raise refused("E-KB-TRUST", args.trust, "the trust file cannot be read", "a readable trust.toml",
                          cause.strerror or type(cause).__name__, "name the trust file with --trust") from None
        trust = load(trust_bytes, args.trust)
    bound = args.max_load_bytes if args.max_load_bytes is not None else \
        trust.max_load_bytes if trust is not None and trust.max_load_bytes is not None else DEFAULT_MAX_LOAD_BYTES
    data = opened(args.file)
    digest = hashlib.sha256(data).hexdigest()
    if args.expect is not None and args.expect.lower() != digest:
        raise refused("E-KB-EXPECT", args.file, "the file's SHA-256 is not the one expected", args.expect, digest,
                      "download the file again, or pin the digest its publisher printed")
    held = read(data, args.file, bound)
    stamp = held.manifest.get("stamp") if isinstance(held.manifest.get("stamp"), dict) else {}
    named = None
    if trust is not None:
        file = Path(args.file)
        sig = signature_path(file)
        try:
            signature = sig.read_bytes()
        except FileNotFoundError:
            signature = None
        except OSError as cause:
            raise refused("E-KB-SIGNATURE", str(sig), "the part's signature cannot be read", "a readable signature "
                          "file", cause.strerror or type(cause).__name__, "make the signature file readable") \
                from None
        of_folder = file.resolve().parent == Path(args.trust).resolve().parent
        named = publisher(trust, held.manifest_bytes, signature, stamp.get("scope"),
                          file.name if of_folder else None)
        old = stale(trust, stamp.get("committed"), args.file)
        if old is not None:
            raise old
    record = {"file": args.file, "sha256": held.sha256, "identity": held.identity,
              "format": held.manifest["format"], "requires": held.manifest["requires"],
              "commit": stamp.get("commit"), "committed": stamp.get("committed"), "view": stamp.get("view"),
              "publisher": named}
    sys.stdout.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n" if args.json
                     else record_text(record))
    return 0
