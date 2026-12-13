"""Helpers every suite of the package shares, written apart from the exporter's own code."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def unzipped(data: bytes) -> dict[str, bytes]:
    """A zip's members by name, in the order it stores them."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    """Canonical JSON as ADR-30.2.3 writes it, written here apart from the exporter's."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"
