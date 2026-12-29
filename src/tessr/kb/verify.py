"""`tessr kb verify <file>` (ADR-30.2.8): a knowledge base file checked as the import checks it, by the one reader
(`container.read_any`), reading the file alone: no repository, no engine. It prints the file's SHA-256, its deploy
identity, which `sha256sum` prints too, and its content identity, the SHA-256 of `manifest.json` (ADR-30.2.3).

With `--expect`, a file whose SHA-256 is another is refused `E-KB-EXPECT` before any member is read. With `--trust`,
the part is verified under that trust file as the import verifies it (ADR-30.2.7): its signature, which stands beside
the file named with `.manifest.json.sig` in place of `.zip`, by a pinned key whose scopes hold the part's scope, or the
file marked `trusted = true` when it stands in the trust file's folder, as a file of the knowledge folder does; then
its date against `not_before`. The publisher is printed.

A merged file (ADR-38.2.1) is checked whole by the same reader (`container.read_any`): every member against
`merge.json`, then each part against its own manifest. Its record names the file's digest, its content identity (the
SHA-256 of `merge.json`), the merger's version, its home and each part in member order; with `--trust`, each part is
verified as a merge verifies it (`trust.vouched`), its signature the one the file holds for it, and its publisher
named."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .container import DEFAULT_MAX_LOAD_BYTES, FORMAT, Merged, opened, read_any, utf8, writable
from .export import sidecar
from .records import stamped
from .refusal import refused
from .trust import Trust, load, publisher, stale, vouched
from ..foundation.errors import json_escaped, shown_answer, visible
from ..foundation.walk import TEXT, given


def signature_path(file: Path) -> Path:
    """Where a file's signature stands beside it (ADR-30.2.7): the path of its `manifest.json` for the publisher to
    sign, `.sig` after it."""
    manifest = sidecar(file)
    return manifest.with_name(manifest.name + ".sig")


def beside(file: Path, read: Callable[[Path], bytes] = given) -> bytes | None:
    """The bytes of the signature beside `file`, None where nothing stands there."""
    sig = signature_path(file)
    try:
        return read(sig)
    except FileNotFoundError:
        return None
    except OSError as cause:
        raise refused("E-KB-SIGNATURE", writable(str(sig)), "the part's signature cannot be read", "a readable signature "
                      "file", cause.strerror or type(cause).__name__, "make the signature file readable") from cause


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
            trust_bytes = given(args.trust, TEXT)
        except OSError as cause:
            raise refused("E-KB-TRUST", args.trust, "the trust file cannot be read", "a readable trust.toml",
                          cause.strerror or type(cause).__name__, "name the trust file with --trust") from None
        trust = load(trust_bytes, args.trust)
    bound = args.max_load_bytes if args.max_load_bytes is not None else \
        trust.max_load_bytes if trust is not None and trust.max_load_bytes is not None else DEFAULT_MAX_LOAD_BYTES
    utf8(args.file)  # the record names it
    data = opened(args.file)
    digest = hashlib.sha256(data).hexdigest()
    if args.expect is not None and args.expect.lower() != digest:
        raise refused("E-KB-EXPECT", args.file, "the file's SHA-256 is not the one expected", args.expect, digest,
                      "download the file again, or pin the digest its publisher printed")
    held = read_any(data, args.file, bound)
    file = Path(args.file)
    of_folder = trust is not None and file.resolve().parent == Path(args.trust).resolve().parent
    if isinstance(held, Merged):
        record = merged_record(args.file, held, trust, file.name if of_folder else None)
        sys.stdout.write(json_escaped(json.dumps(record, sort_keys=True, ensure_ascii=False)) + "\n" if args.json
                         else visible(merged_text(shown_answer(record)), lines=True))
        return 0
    stamp = stamped(held.manifest, args.file)
    named = None
    if trust is not None:
        named = publisher(trust, held.manifest_bytes, beside(file), stamp.get("scope"),
                          file.name if of_folder else None)
        old = stale(trust, stamp.get("committed"), args.file)
        if old is not None:
            raise old
    record = {"file": args.file, "sha256": held.sha256, "identity": held.identity,
              "format": held.manifest["format"], "requires": held.manifest["requires"],
              "commit": stamp.get("commit"), "committed": stamp.get("committed"), "view": stamp.get("view"),
              "publisher": named}
    sys.stdout.write(json_escaped(json.dumps(record, sort_keys=True, ensure_ascii=False)) + "\n" if args.json
                     else visible(record_text(shown_answer(record)), lines=True))
    return 0


def merged_record(name: str, held: Merged, trust: Trust | None, file_name: str | None) -> dict[str, Any]:
    """A merged file's record: its digest, its content identity, the merger's version, its home, and each part in
    member order, its publisher under `trust` (`trust.vouched`, as a merge reads it), None without one."""
    parts = []
    for item, piece in zip(held.merge["parts"], held.parts):
        stamp = stamped(piece.manifest, f"{name}, part {piece.scope}")
        team = vouched(trust, piece, file_name, True, f"{name}, part {piece.scope}")[0] if trust is not None else None
        parts.append({"scope": piece.scope, "exported_as": item["exported_as"], "identity": piece.identity,
                      "commit": stamp["commit"], "committed": stamp["committed"], "view": stamp["view"]["name"],
                      "withholds": stamp["view"]["withholds"], "publisher": team})
    return {"file": name, "sha256": held.sha256, "identity": held.identity, "format": FORMAT,
            "merger_version": held.merge["merger_version"], "home": held.merge["home"], "parts": parts}


def merged_text(record: dict[str, Any]) -> str:
    lines = [f"verified {record['file']}, a merged file\n", f"  sha256     {record['sha256']}\n",
             f"  identity   {record['identity']}\n",
             f"  format     {record['format']}, merged by tessr {record['merger_version']}, home "
             f"{record['home'] or 'none'}\n"]
    for part in record["parts"]:
        lines.append(f"  part       {part['scope']} (exported as {part['exported_as']}), identity {part['identity']}\n"
                     f"             commit {part['commit']}, committed {part['committed']}, view {part['view']}, "
                     f"withholds {str(part['withholds']).lower()}"
                     + (f", publisher {part['publisher']}" if part["publisher"] is not None else "") + "\n")
    return "".join(lines)
