"""The Knowledge base file's container as the exporter writes it (ADR-30.2.3): its format number, its members in
order, and every key a member holds, declared once, each with the feature a reader must understand to read it
truthfully, if any (amended on 2026-12-13).

A field that only adds names no feature. One that changes how another field must be read names one, and a file that
holds a value of it lists that name in `manifest.json`'s `requires`. The exporter writes these keys and no other: a key
it does not know is one it cannot cut under a view. Whatever reads the file (the engine, which serves an imported file)
reads it against this declaration.

`read` is the one reader of a file's container, for `tessr kb verify`, `tessr kb text` and the import: the zip checked
whole, each member's size bounded before it is inflated, inflating stopped at the declared size, every member's
digest proved against the manifest (amended on 2026-12-13). It parses the zip's records itself: Python's `zipfile` and
`unzip` resolve a duplicate name, bytes before the first member or an entry the central directory does not list each
their own way, and a person reading `text.md` with one and an agent reading the reader would then read two texts."""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .refusal import quoted, refused
from ..foundation.errors import TesseraError

FORMAT = 3
"""The second floor's format number (ADR-30.2.1)."""
MANIFEST = "manifest.json"
README = "README.md"
TEXT = "text.md"
MEMBERS = (MANIFEST, README, "nodes.jsonl", "citations.jsonl", TEXT)
"""The members of a file, in the order they are stored: the manifest first, naming what the file is, then the reading
instructions and index an agent with no tool but a file reader starts from (amended on 2026-12-13)."""
FEATURES = ("cited", "judged", "outside_citers", "withholds")
"""Every feature name a file's `requires` may hold."""

KEYS: dict[str, dict[str, str | None]] = {
    "manifest": {"format": None, "requires": None, "stamp": None, "registries": None, "counts": None,
                 "members": None},
    "stamp": {"commit": None, "committed": None, "configuration": None, "ledger_digest": None,
              "tessera_version": None, "exporter_version": None, "scope": None, "project": None, "slugs": None,
              "scopes": None, "identity": None, "view": None, "excluded_files": None},
    "stamp.view": {"name": None, "dangling": None, "history": None, "open": None, "withholds": "withholds"},
    "stamp.identity": {"repository": None, "fingerprint": None},
    "stamp.scope": {"tip": None, "ledgers": None, "identity": None, "committed": None},
    "registry": {"counter": None, "counts": None, "forms": None, "global": None, "ledger": None, "lifetime": None,
                 "path": None, "prefix": None, "registry": None, "storage": None, "title": None, "declared": None},
    "node": {"address": None, "registry": None, "kind": None, "parent": None, "title": None, "state": None,
             "path": None, "line": None, "resolve": None, "text_from": None, "removed_by": None,
             "table_header": None, "superseded_by": None, "within": None, "equal_titles": None,
             "outside_citers": "outside_citers", "text_bytes": None, "text_at": None, "line_at": None,
             "whole": None, "names": None, "ended": None, "fields": None},
    "field": {"node": None, "name": None, "value": None, "within": None, "fits": None},
    "resolve": {"address": None, "id": None, "registry": None, "state": None, "path": None, "kind": None,
                "lines": None, "bytes": None, "row": None, "reason": None, "superseded_by": None,
                "followed_from": None, "recorded_as": None, "error": None},
    "resolve.error": {"code": None, "message": None, "location": None, "expected": None, "found": None, "next": None},
    "citation": {"root": None, "node": None, "kind": None, "scope": None, "to": None, "verdict": None, "code": None,
                 "span": None, "within": None, "destination": None, "range": None, "outside_policy": None,
                 "history": None, "judged": "judged", "cited": "cited"},
}
"""Each object a member holds, by its place, and its keys, each with the feature name it requires or None: the
manifest; its `stamp`, the stamp's `view` and `identity`, and each item of its `scopes`; each item of `registries`; a
line of `nodes.jsonl`, each item of a root's `fields`, its `resolve` and a refused `resolve`'s `error`; a line of
`citations.jsonl`. A Global entry's line holds its `names` and its `ended` names, the graph's `names` item's
(ADR-30.2.1): the file has no other place for them, and a brief by name, a `list` and a merge's cited digest read
them."""


def required(nodes: list[dict], citations: list[dict]) -> list[str]:
    """The sorted feature names a file with these lines requires: `withholds`, which every stamp holds, and the name
    of each declared key a line holds a value of."""
    names = {"withholds"}
    for place, lines in (("node", nodes), ("citation", citations)):
        for key, feature in KEYS[place].items():
            if feature is not None and any(line.get(key) is not None for line in lines):
                names.add(feature)
    return sorted(names)


DEFAULT_MAX_LOAD_BYTES = 256 * 1024 * 1024
"""What one member may inflate to unless a command's `--max-load-bytes` or the trust file's `max_load_bytes` says
otherwise (ADR-30.2.3)."""
MAGIC_LOCAL = b"PK\x03\x04"
MAGIC_CENTRAL = b"PK\x01\x02"
MAGIC_END = b"PK\x05\x06"
LOCAL = struct.Struct("<4sHHHHHIIIHH")
CENTRAL = struct.Struct("<4sHHHHHHIIIHHHHHII")
END = struct.Struct("<4sHHHHIIH")
STORED = 0
DEFLATED = 8
ENCRYPTED = 0x1
DESCRIPTOR = 0x8
UTF8 = 0x800
NEXT = "export the file again, or name the knowledge base file the export wrote"


@dataclass(frozen=True)
class Held:
    """A knowledge base file read whole and proved: its manifest, parsed and as stored, its five members by name in
    their order, the SHA-256 of the zip's bytes (its deploy identity) and the SHA-256 of `manifest.json` (its content
    identity, ADR-30.2.3)."""

    manifest: dict[str, Any]
    manifest_bytes: bytes
    members: dict[str, bytes]
    sha256: str
    identity: str


@dataclass(frozen=True)
class Entry:
    """One member as the zip's records state it: its name, its method, its CRC-32, its sizes compressed and inflated,
    and where its compressed bytes stand in the file."""

    name: str
    method: int
    crc: int
    compressed: int
    size: int
    at: int


def member_refused(name: str, message: str, expected: str, found: str, next: str = NEXT) -> TesseraError:
    return refused("E-KB-MEMBER", name, message, expected, found, next)


def opened(path: str) -> bytes:
    """The bytes of the file at `path`, refused `E-KB-MEMBER` when it cannot be read."""
    try:
        return Path(path).read_bytes()
    except OSError as cause:
        raise member_refused(path, "the file cannot be read", "a knowledge base file",
                             cause.strerror or type(cause).__name__,
                             "name the knowledge base file the export wrote") from None


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def entries(data: bytes, name: str) -> list[Entry]:
    """The zip's members as its central directory lists them, each proved to be the local entry that stands at its
    place: the first at byte 0, each next where the previous one's bytes end, the central directory where the last
    one's end, the end record right after it and ending the file, with no comment. Refused `E-KB-MEMBER` naming what
    stands elsewhere."""
    end_at = len(data) - END.size
    if end_at < 0 or data[end_at:end_at + 4] != MAGIC_END:
        commented = data.rfind(MAGIC_END, max(0, len(data) - END.size - 0xFFFF))
        if commented >= 0 and commented + END.size <= len(data):
            length = END.unpack_from(data, commented)[7]
            if commented + END.size + length == len(data):
                raise member_refused(name, "the zip carries an archive comment, which a knowledge base file never "
                                     "holds", "no archive comment", f"an archive comment of {plural(length, 'byte')}")
        raise member_refused(name, "the file is no zip archive", "a knowledge base file",
                             "no zip end record ending the file", "name the knowledge base file the export wrote")
    _, disk, cd_disk, on_disk, total, cd_size, cd_at, comment = END.unpack_from(data, end_at)
    if disk or cd_disk or on_disk != total:
        raise member_refused(name, "the zip spans several disks", "one zip archive", f"disk {disk} of a spanned "
                             "archive")
    stands = end_at - cd_size
    if stands < 0 or stands != cd_at:
        if 0 < stands - cd_at and data[stands - cd_at:stands - cd_at + 4] == MAGIC_LOCAL and \
                data[stands:stands + 4] == MAGIC_CENTRAL and CENTRAL.unpack_from(data, stands)[16] == 0:
            raise member_refused(name, "bytes stand before the zip's first member", "the first member at byte 0",
                                 f"{plural(stands - cd_at, 'byte')} before the first member")
        raise member_refused(name, "the zip's central directory does not stand where its end record says",
                             f"the central directory at byte {cd_at}, ending where the end record starts",
                             f"it would start at byte {stands}")
    listed: list[Entry] = []
    at = cd_at
    expected_at = 0
    for _ in range(total):
        if at + CENTRAL.size > end_at or data[at:at + 4] != MAGIC_CENTRAL:
            raise member_refused(name, "the zip's central directory holds fewer entries than its end record counts",
                                 plural(total, "entry"), plural(len(listed), "entry"))
        (_, _, _, flags, method, _, _, crc, compressed, size, name_length, extra_length, comment_length, _, _, _,
         local_at) = CENTRAL.unpack_from(data, at)
        raw = data[at + CENTRAL.size:at + CENTRAL.size + name_length]
        at += CENTRAL.size + name_length + extra_length + comment_length
        member = raw.decode("utf-8" if flags & UTF8 else "cp437", "replace")
        if local_at != expected_at:
            what = f"{plural(local_at - expected_at, 'byte')} before the first member" if not listed and \
                local_at > expected_at else f"member {member} at byte {local_at}, where byte {expected_at} was due"
            raise member_refused(name, "the zip's members are not contiguous from byte 0", "each member where the "
                                 "previous one ends, the first at byte 0", what)
        if data[local_at:local_at + 4] != MAGIC_LOCAL or local_at + LOCAL.size > cd_at:
            raise member_refused(name, f"no local entry stands where the zip's central directory places {member}",
                                 f"a local entry at byte {local_at}", "other bytes")
        (_, _, local_flags, local_method, _, _, local_crc, local_compressed, local_size, local_name_length,
         local_extra_length) = LOCAL.unpack_from(data, local_at)
        local_name = data[local_at + LOCAL.size:local_at + LOCAL.size + local_name_length]
        if (local_name, local_flags, local_method, local_crc, local_compressed, local_size) != \
                (raw, flags, method, crc, compressed, size):
            raise member_refused(name, f"the local entry of {member} disagrees with the zip's central directory",
                                 "one name, method, CRC-32 and sizes in both records", "two")
        if flags & ENCRYPTED:
            raise member_refused(name, f"the member {member} is encrypted", "a member in clear", "an encrypted member")
        if flags & DESCRIPTOR:
            raise member_refused(name, f"the member {member} is followed by a data descriptor, which a knowledge "
                                 "base file never holds", "no data descriptor", "a data descriptor")
        if method not in (STORED, DEFLATED):
            raise member_refused(name, f"the member {member} is compressed by a method this tessr does not read",
                                 "stored or deflated", f"method {method}")
        starts = local_at + LOCAL.size + local_name_length + local_extra_length
        expected_at = starts + compressed
        listed.append(Entry(member, method, crc, compressed, size, starts))
    if expected_at != cd_at:
        raise member_refused(name, "bytes stand between the zip's members and its central directory",
                             "the central directory where the last member ends",
                             f"{plural(cd_at - expected_at, 'byte')} after the last member"
                             if cd_at > expected_at else "members overlapping the central directory")
    if at != end_at:
        raise member_refused(name, "bytes stand between the zip's central directory and its end record",
                             "the end record where the central directory ends", plural(end_at - at, "byte"))
    return listed


def inflated(data: bytes, entry: Entry, declared: int, name: str) -> bytes:
    """The member's bytes, inflated from its raw entry and never past `declared` + 1 bytes, so a member that would
    inflate further is refused having inflated no more; refused `E-KB-MEMBER` when it is not exactly `declared` bytes
    whose CRC-32 is the zip's."""
    raw = data[entry.at:entry.at + entry.compressed]
    if entry.method == STORED:
        out, whole = raw[:declared + 1], True
    else:
        inflater = zlib.decompressobj(-zlib.MAX_WBITS)
        try:
            out = inflater.decompress(raw, declared + 1)
            while not inflater.eof and inflater.unconsumed_tail and len(out) <= declared:
                out += inflater.decompress(inflater.unconsumed_tail, declared + 1 - len(out))
        except zlib.error as cause:
            raise member_refused(name, f"the member {entry.name} does not inflate", "a deflated member",
                                 str(cause)) from None
        whole = inflater.eof and not inflater.unused_data
    if len(out) > declared:
        raise member_refused(name, f"the member {entry.name} inflates past its declared size, so inflating stopped",
                             plural(declared, "byte"), f"more than {plural(declared, 'byte')}")
    if len(out) < declared or not whole:
        raise member_refused(name, f"the member {entry.name} does not inflate to its declared size",
                             plural(declared, "byte"), plural(len(out), "byte") + ("" if whole else ", its stream "
                                                                                     "unended"))
    if zlib.crc32(out) != entry.crc:
        raise member_refused(name, f"the member {entry.name} does not match its CRC-32", f"{entry.crc:08x}",
                             f"{zlib.crc32(out):08x}")
    return out


def stated_members(manifest: dict[str, Any], name: str) -> list[tuple[str, int, str]]:
    """The manifest's `members`, each name with its length and SHA-256, refused `E-KB-MEMBER` unless they name the
    four other members in order, each with a length and a SHA-256 of 64 lowercase hex digits."""
    stated = manifest.get("members")
    shaped = isinstance(stated, list) and all(
        isinstance(item, dict) and isinstance(item.get("name"), str) and type(item.get("bytes")) is int
        and item["bytes"] >= 0 and isinstance(item.get("sha256"), str) and len(item["sha256"]) == 64
        and all(char in "0123456789abcdef" for char in item["sha256"]) for item in stated)
    if not shaped or [item["name"] for item in stated] != list(MEMBERS[1:]):
        raise member_refused(name, "the manifest's members are not the file's other four, each with its length and "
                             "SHA-256", ", ".join(MEMBERS[1:]), json.dumps(stated, sort_keys=True)[:200])
    return [(item["name"], item["bytes"], item["sha256"]) for item in stated]


def read(data: bytes, name: str, max_load_bytes: int = DEFAULT_MAX_LOAD_BYTES) -> Held:
    """The knowledge base file whose bytes are `data`, read from `name`, checked whole (the module's docstring).
    Refused `E-KB-MEMBER` for its container and members, `E-KB-FORMAT` for a first member or a format this tessr does
    not read, `E-KB-REQUIRES` for a feature it does not know; a key no required feature covers is read past."""
    listed = entries(data, name)
    seen: set[str] = set()
    for entry in listed:
        if entry.name in seen:
            raise member_refused(name, "the zip holds two members of one name", "each member once",
                                 f"two members named {entry.name}")
        seen.add(entry.name)
    if not listed or listed[0].name != MANIFEST:
        raise refused("E-KB-FORMAT", name, "the file's first member is not a manifest this tessr reads", MANIFEST,
                      listed[0].name if listed else "no member", "read it with a tessr that reads it, or export it "
                      "again")
    if [entry.name for entry in listed] != list(MEMBERS):
        raise member_refused(name, "the file's members are not a knowledge base file's, in order", ", ".join(MEMBERS),
                             ", ".join(entry.name for entry in listed))
    for entry in listed:
        if entry.size > max_load_bytes:
            raise member_refused(name, f"the member {entry.name} declares more bytes than the load bound, so it is "
                                 "not inflated", f"at most {plural(max_load_bytes, 'byte')}",
                                 plural(entry.size, "byte"), "raise the bound with --max-load-bytes, or max_load_bytes "
                                 "in the trust file, if the file is trusted to be that large")
    manifest_bytes = inflated(data, listed[0], listed[0].size, name)
    try:
        manifest = json.loads(manifest_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError):
        manifest = None
    stated = manifest.get("format") if isinstance(manifest, dict) else None
    if not isinstance(manifest, dict) or type(stated) is not int or stated != FORMAT:
        raise refused("E-KB-FORMAT", name, "the file's manifest states no format this tessr reads", f"format {FORMAT}",
                      f"format {quoted(stated)}" if isinstance(manifest, dict) else "no JSON object",
                      "read it with a tessr that reads it, or export it again")
    requires = manifest.get("requires")
    if not isinstance(requires, list) or not all(isinstance(feature, str) for feature in requires):
        raise refused("E-KB-REQUIRES", name, "the file's manifest lists no features it requires",
                      "requires, a list of feature names", quoted(requires), "export the file again")
    unknown = [feature for feature in requires if feature not in FEATURES]
    if unknown:
        raise refused("E-KB-REQUIRES", name, "the file requires a feature this tessr does not implement, so it would "
                      "misread it", "features among " + ", ".join(FEATURES), ", ".join(unknown),
                      "read it with a tessr that implements it")
    stated = stated_members(manifest, name)
    for entry, (member, declared, _) in zip(listed[1:], stated):
        if declared != entry.size:
            raise member_refused(name, f"the member {member}'s size in the zip differs from the manifest's",
                                 f"{plural(declared, 'byte')}, as the manifest states", plural(entry.size, "byte"))
    members = {MANIFEST: manifest_bytes}
    for entry, (member, declared, digest) in zip(listed[1:], stated):
        held = inflated(data, entry, declared, name)
        if hashlib.sha256(held).hexdigest() != digest:
            raise member_refused(name, f"the member {member}'s SHA-256 differs from the manifest's", digest,
                                 hashlib.sha256(held).hexdigest())
        members[member] = held
    return Held(manifest, manifest_bytes, members, hashlib.sha256(data).hexdigest(),
                hashlib.sha256(manifest_bytes).hexdigest())
