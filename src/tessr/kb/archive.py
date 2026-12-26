"""The Knowledge base file's bytes (ADR-30.2.3): canonical JSON members and one text member, in a zip whose every byte is
a function of its members.

Every JSON byte is canonical: keys sorted, no space, UTF-8 unescaped, one LF after each line. The members are stored
in order, deflated at level 9, dated 1980-01-01 00:00, external attributes a regular file of mode 0644, created on
Unix, with no extra field, no data descriptor and no comment. The zip is written in memory, a seekable stream, so no
data descriptor is ever written. Nothing here reads a clock, a locale, an environment variable or a path."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

from .container import FORMAT, MANIFEST, README, TEXT
from .readme import readme
from ..config.template import is_utf8
from ..foundation.errors import escaped

DATE = (1980, 1, 1, 0, 0, 0)
MODE = 0o100644
UNIX = 3


def shown(value: Any) -> Any:
    """`value` with each string that no UTF-8 holds, a path or what quotes one, written by its escape, as `tessr` prints
    it (`escaped`)."""
    if isinstance(value, dict):
        return {key: shown(held) for key, held in value.items()}
    if isinstance(value, list):
        return [shown(held) for held in value]
    return escaped(value) if isinstance(value, str) and not is_utf8(value) else value


def canonical(value: Any) -> bytes:
    return json.dumps(shown(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


def lines(values: list[dict[str, Any]]) -> bytes:
    return b"".join(canonical(value) for value in values)


def members(stamp: dict[str, Any], requires: list[str], registries: list[dict[str, Any]], nodes: list[dict[str, Any]],
            citations: list[dict[str, Any]], text: bytes) -> dict[str, bytes]:
    """The five members by name, in order, the manifest naming each other member's length and SHA-256, and the
    features a reader must understand (`requires`); `README.md` read from the other four."""
    held = {README: readme(stamp, registries, nodes, citations, text), "nodes.jsonl": lines(nodes),
            "citations.jsonl": lines(citations), TEXT: text}
    manifest = {"format": FORMAT, "requires": requires, "stamp": stamp, "registries": registries,
                "counts": {"citations": len(citations), "nodes": len(nodes), "text_bytes": len(text)},
                "members": [{"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                            for name, data in held.items()]}
    return {MANIFEST: canonical(manifest), **held}


def zipped(files: dict[str, bytes]) -> bytes:
    """The zip of `files`, each stored in the order `files` holds it: a file's `MEMBERS`, or a merged file's members
    (ADR-38.2.1)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = UNIX
            info.external_attr = MODE << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()
