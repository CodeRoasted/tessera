"""The Knowledge base file's container as the exporter writes it (ADR-30.2.3): its format number, its members in
order, and every key a member holds, declared once, each with the feature a reader must understand to read it
truthfully, if any (amended on 2026-12-13).

A field that only adds names no feature. One that changes how another field must be read names one, and a file that
holds a value of it lists that name in `manifest.json`'s `requires`. The exporter writes these keys and no other: a key
it does not know is one it cannot cut under a view. Whatever reads the file (the engine, which serves an imported file)
reads it against this declaration.

`read_any` is the one reader of a file's container, for `tessr kb verify`, `tessr kb text`, the merge and the import:
the zip checked whole, each member's size bounded before it is inflated, inflating stopped at the declared size, every
member's digest proved against the manifest (amended on 2026-12-13). It parses the zip's records itself: Python's `zipfile` and
`unzip` resolve a duplicate name, bytes before the first member or an entry the central directory does not list each
their own way, and a person reading `text.md` with one and an agent reading the reader would then read two texts."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from dataclasses import dataclass
from typing import Any

from .refusal import quoted, refused
from ..foundation.errors import TesseraError, is_utf8, visible
from ..foundation.walk import given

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
             "whole": None, "names": None, "ended": None, "declaration": None, "fields": None},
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
them. A Global entry the configuration declares also holds its `declaration`, the graph's too: the lines of the
configuration that a clone's `find` reads as its one part, and their bytes, which `find` over an import serves."""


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
        return given(path)
    except OSError as cause:
        raise unread(path, cause) from None


def writable(name: str) -> str:
    """`name`, a path or a file's name, as an answer gives it: as it is, since whoever prints it escapes what a line cannot
    show, and by its escape where it is not UTF-8, which no answer can write (AC-647)."""
    return name if is_utf8(name) else visible(name)


def unread(path: str, cause: OSError) -> TesseraError:
    return member_refused(writable(path), "the file cannot be read", "a knowledge base file", cause.strerror or type(cause).__name__,
                          "name the knowledge base file the export wrote")


DEPTH_MAX = 32
"""The arrays and objects inside one another (ADR-draft-32c1f8-13.2.1)."""
_NESTS = re.compile(rb'"(?:[^"\\]++|\\.)*+"?+|[\[\]{}]', re.DOTALL)


def _number(text: str) -> float:
    """A number that a reader of our answers can read too: Python alone takes `NaN`, and what is past its floats is infinite."""
    value = float(text)
    if value - value != 0:
        raise json.JSONDecodeError("no number of JSON", text, 0)
    return value


_JSON = json.JSONDecoder(parse_float=_number, parse_constant=_number)


def parsed(data: bytes) -> Any:
    """The value of the JSON text `data`; `ValueError` where it is none, nests past `DEPTH_MAX`, or holds an integer of more
    digits than Python converts, which is the limit of 4,300 of ADR-draft-32c1f8-13.2.3, or half of a character."""
    if data.count(b"[") + data.count(b"{") > DEPTH_MAX:
        depth = 0
        for token in _NESTS.finditer(data):
            depth += (token[0] in b"[{") - (token[0] in b"]}")
            if depth > DEPTH_MAX:
                raise ValueError(f"more than {DEPTH_MAX} arrays and objects inside one another")
    try:
        value = _JSON.decode(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise
    except ValueError:  # its words name a setting of Python's
        raise ValueError("an integer of too many digits") from None
    if b"\\u" in data:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    return value


def utf8(path: str) -> None:
    """Refused where `path`, or the name of a file, is not UTF-8, so that no answer could write it."""
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        raise member_refused(visible(path), "the file's name is not UTF-8", "a name in UTF-8", visible(path),
                             "give the file a name in UTF-8") from None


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


def _listed(data: bytes, name: str, max_load_bytes: int) -> list[Entry]:
    """The zip's members (`entries`), each name once and each declared size within the load bound, so no member is
    inflated past it."""
    listed = entries(data, name)
    seen: set[str] = set()
    for entry in listed:
        if entry.name in seen:
            raise member_refused(name, "the zip holds two members of one name", "each member once",
                                 f"two members named {entry.name}")
        seen.add(entry.name)
    for entry in listed:
        if entry.size > max_load_bytes:
            raise member_refused(name, f"the member {entry.name} declares more bytes than the load bound, so it is "
                                 "not inflated", f"at most {plural(max_load_bytes, 'byte')}",
                                 plural(entry.size, "byte"), "raise the bound with --max-load-bytes, or max_load_bytes "
                                 "in the trust file, if the file is trusted to be that large")
    return listed


def _manifest(manifest_bytes: bytes, name: str, at: str = "") -> tuple[dict[str, Any], list[tuple[str, int, str]]]:
    """A part's manifest, parsed, and its `members` stated (`stated_members`): refused `E-KB-FORMAT` for a format this
    tessr does not read, `E-KB-REQUIRES` for a feature it does not know. `at` is where the part stands in a merged
    file, `parts/<scope>/`, empty for one repository's file."""
    manifest_name, part = ("file's manifest", "file") if not at else (f"{at}{MANIFEST}", f"part {at}")
    try:
        manifest = parsed(manifest_bytes)
    except ValueError:
        manifest = None
    stated = manifest.get("format") if isinstance(manifest, dict) else None
    if not isinstance(manifest, dict) or type(stated) is not int or stated != FORMAT:
        raise refused("E-KB-FORMAT", name, f"the {manifest_name} states no format this tessr reads", f"format {FORMAT}",
                      f"format {quoted(stated)}" if isinstance(manifest, dict) else "no JSON object",
                      "read it with a tessr that reads it, or export it again")
    requires = manifest.get("requires")
    if not isinstance(requires, list) or not all(isinstance(feature, str) for feature in requires):
        raise refused("E-KB-REQUIRES", name, f"the {manifest_name} lists no features it requires",
                      "requires, a list of feature names", quoted(requires), "export the file again")
    unknown = [feature for feature in requires if feature not in FEATURES]
    if unknown:
        raise refused("E-KB-REQUIRES", name, f"the {part} requires a feature this tessr does not "
                      "implement, so it would misread it", "features among " + ", ".join(FEATURES), ", ".join(unknown),
                      "read it with a tessr that implements it")
    return manifest, stated_members(manifest, name)


def _single(data: bytes, name: str, listed: list[Entry]) -> Held:
    if not listed or listed[0].name != MANIFEST:
        raise refused("E-KB-FORMAT", name, "the file's first member is not a manifest this tessr reads", MANIFEST,
                      listed[0].name if listed else "no member", "read it with a tessr that reads it, or export it "
                      "again")
    if [entry.name for entry in listed] != list(MEMBERS):
        raise member_refused(name, "the file's members are not a knowledge base file's, in order", ", ".join(MEMBERS),
                             ", ".join(entry.name for entry in listed))
    manifest_bytes = inflated(data, listed[0], listed[0].size, name)
    manifest, stated = _manifest(manifest_bytes, name)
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


MERGE = "merge.json"
BINDINGS = "bindings.jsonl"
SIGNATURE = "manifest.json.sig"
PARTS = "parts/"
MERGED_HEAD = (MERGE, README, BINDINGS)
"""A merged file's first members, in order (ADR-38.2.1); each part's follow, `parts/<scope>/`."""
MERGE_PART = ("scope", "exported_as", "identity", "key", "commit", "committed", "repository", "fingerprint", "view",
              "withholds")
"""The keys of each item of `merge.json`'s `merge.parts` (ADR-38.2.1)."""


@dataclass(frozen=True)
class Piece:
    """One part's members, proved against its own manifest: what a merge reads of every part, from one repository's
    file or from a merged file. `scope` is the scope the part holds in a merged file, its `parts/<scope>/` directory,
    None in one repository's file; `signature` the bytes of its `manifest.json.sig`, None when it carries none."""

    scope: str | None
    manifest: dict[str, Any]
    manifest_bytes: bytes
    members: dict[str, bytes]
    identity: str
    signature: bytes | None


@dataclass(frozen=True)
class Merged:
    """A merged file read whole and proved (ADR-38.2.1): `merge.json`'s `merge`, as stored, every member by name in
    its order, its parts in member order, the SHA-256 of the zip's bytes and its content identity, the SHA-256 of
    `merge.json`."""

    merge: dict[str, Any]
    merge_bytes: bytes
    members: dict[str, bytes]
    parts: list[Piece]
    sha256: str
    identity: str


def part_names(scope: str, signed: bool) -> list[str]:
    """The members of the part of `scope` in a merged file, in order: its five, then its signature when it has one."""
    return [f"{PARTS}{scope}/{member}" for member in MEMBERS] + ([f"{PARTS}{scope}/{SIGNATURE}"] if signed else [])


def _merge_record(merge_bytes: bytes, name: str) -> tuple[dict[str, Any], list[tuple[str, int, str]]]:
    """`merge.json`'s `merge` and its `members` stated: refused `E-KB-FORMAT` for a format this tessr does not read,
    `E-KB-MEMBER` for a record that does not describe its parts."""
    try:
        record = parsed(merge_bytes)
    except ValueError:
        record = None
    stated = record.get("format") if isinstance(record, dict) else None
    if not isinstance(record, dict) or type(stated) is not int or stated != FORMAT:
        raise refused("E-KB-FORMAT", name, f"the file's {MERGE} states no format this tessr reads", f"format {FORMAT}",
                      f"format {quoted(stated)}" if isinstance(record, dict) else "no JSON object",
                      "read it with a tessr that reads it, or merge the files again")
    merge = record.get("merge")
    shaped = isinstance(merge, dict) and isinstance(merge.get("merger_version"), str) and \
        (merge.get("home") is None or isinstance(merge.get("home"), str)) and isinstance(merge.get("parts"), list) \
        and merge["parts"] and all(isinstance(part, dict) and sorted(part) == sorted(MERGE_PART)
                                   and isinstance(part["scope"], str) and part["scope"]
                                   and "/" not in part["scope"] and isinstance(part["identity"], str)
                                   for part in merge["parts"])
    if not shaped:
        raise member_refused(name, f"the file's {MERGE} does not describe its parts", "merge: merger_version, home and "
                             "parts, each part " + ", ".join(MERGE_PART), json.dumps(merge, sort_keys=True)[:200],
                             "merge the files again")
    listed = record.get("members")
    if not isinstance(listed, list) or not all(
            isinstance(item, dict) and isinstance(item.get("name"), str) and type(item.get("bytes")) is int
            and item["bytes"] >= 0 and isinstance(item.get("sha256"), str) and len(item["sha256"]) == 64
            and all(char in "0123456789abcdef" for char in item["sha256"]) for item in listed):
        raise member_refused(name, f"the file's {MERGE} names no length and SHA-256 for each other member",
                             "members, each with its name, bytes and sha256", json.dumps(listed, sort_keys=True)[:200],
                             "merge the files again")
    return merge, [(item["name"], item["bytes"], item["sha256"]) for item in listed]


def _proved(at: str, members: dict[str, bytes], name: str) -> tuple[dict[str, Any], bytes]:
    """The part at `at` of a merged file proved against its own manifest, as one repository's file is (`_single`): each
    other member's length and SHA-256 the ones its manifest states."""
    manifest_bytes = members[f"{at}{MANIFEST}"]
    manifest, stated = _manifest(manifest_bytes, name, at)
    for member, declared, digest in stated:
        held = members[f"{at}{member}"]
        if len(held) != declared or hashlib.sha256(held).hexdigest() != digest:
            found = hashlib.sha256(held).hexdigest()
            raise member_refused(name, f"the member {at}{member} differs from its part's manifest",
                                 f"{plural(declared, 'byte')}, SHA-256 {digest}",
                                 f"{plural(len(held), 'byte')}, SHA-256 {found}")
    return manifest, manifest_bytes


def read_merged(data: bytes, name: str, listed: list[Entry]) -> Merged:
    """The merged file whose bytes are `data`, its members `listed`, checked whole: `merge.json` first, then
    `README.md` and `bindings.jsonl`, then each part's members in the order `merge.parts` names them, every other
    member's length and SHA-256 the ones `merge.json` states, each part proved against its own manifest, its content
    identity and its scope as exported the ones `merge.parts` states, and the parts in the order of their scopes'
    bytes. Refused `E-KB-MEMBER` naming what differs."""
    merge_bytes = inflated(data, listed[0], listed[0].size, name)
    merge, stated = _merge_record(merge_bytes, name)
    names = [entry.name for entry in listed]
    scopes = [part["scope"] for part in merge["parts"]]
    expected = list(MERGED_HEAD)
    for scope in scopes:
        expected += part_names(scope, f"{PARTS}{scope}/{SIGNATURE}" in names)
    if names != expected:
        raise member_refused(name, "the file's members are not a merged file's, in order", ", ".join(expected),
                             ", ".join(names))
    if [member for member, _, _ in stated] != names[1:]:
        raise member_refused(name, f"{MERGE} names other members than the file holds", ", ".join(names[1:]),
                             ", ".join(member for member, _, _ in stated))
    if scopes != sorted(scopes, key=lambda scope: scope.encode("utf-8")) or len(set(scopes)) != len(scopes):
        raise member_refused(name, "the file's parts are not each once in the order of their scopes' bytes",
                             ", ".join(sorted(set(scopes), key=lambda scope: scope.encode("utf-8"))),
                             ", ".join(scopes))
    members = {MERGE: merge_bytes}
    for entry, (member, declared, digest) in zip(listed[1:], stated):
        if declared != entry.size:
            raise member_refused(name, f"the member {member}'s size in the zip differs from {MERGE}'s",
                                 f"{plural(declared, 'byte')}, as {MERGE} states", plural(entry.size, "byte"))
    for entry, (member, declared, digest) in zip(listed[1:], stated):
        held = inflated(data, entry, declared, name)
        if hashlib.sha256(held).hexdigest() != digest:
            raise member_refused(name, f"the member {member}'s SHA-256 differs from {MERGE}'s", digest,
                                 hashlib.sha256(held).hexdigest())
        members[member] = held
    parts = []
    for item in merge["parts"]:
        at = f"{PARTS}{item['scope']}/"
        manifest, manifest_bytes = _proved(at, members, name)
        identity = hashlib.sha256(manifest_bytes).hexdigest()
        exported = (manifest.get("stamp") or {}).get("scope") if isinstance(manifest.get("stamp"), dict) else None
        if identity != item["identity"] or exported != item["exported_as"]:
            raise member_refused(name, f"the part {at} is not the one {MERGE} describes",
                                 f"identity {item['identity']}, exported as {item['exported_as']}",
                                 f"identity {identity}, exported as {exported}")
        parts.append(Piece(item["scope"], manifest, manifest_bytes,
                           {member: members[f"{at}{member}"] for member in MEMBERS}, identity,
                           members.get(f"{at}{SIGNATURE}")))
    return Merged(merge, merge_bytes, members, parts, hashlib.sha256(data).hexdigest(),
                  hashlib.sha256(merge_bytes).hexdigest())


def read_any(data: bytes, name: str, max_load_bytes: int = DEFAULT_MAX_LOAD_BYTES) -> Held | Merged:
    """A knowledge base file of either kind, by its first member (ADR-30.2.3): one repository's file (`_single`), or a
    merged file (`read_merged`)."""
    listed = _listed(data, name, max_load_bytes)
    if listed and listed[0].name == MERGE:
        return read_merged(data, name, listed)
    return _single(data, name, listed)
