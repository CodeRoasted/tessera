"""The trust file, `trust.toml` (ADR-30.2.7): written by whoever deploys an agent, never downloaded beside the files,
it pins each team's Ed25519 key and the scopes that key may sign, marks the files of the folder read unsigned, renames
parts, bounds what a member may inflate to, refuses a part older than a date, and sets the door's bounds.

`load` refuses, `E-KB-TRUST` naming the line, a key the schema does not declare at any level, a `[files."<name>"]` whose
name does not end `.kb.zip`, its `next:` naming the files of the trust file's folder that name begins, a team with no
key, a key line that is not Ed25519, a value of the wrong type, a `not_before` that is no date, and an `[mcp]` key that
is none of the door's bounds: then nothing is served. The bounds' values are held to the configuration's `[mcp]` ranges
where the engine reads them (`engine/kbtrust.py`), since this domain reads no configuration. `publisher` names who a
part comes from or refuses it `E-KB-SIGNATURE`; `stale` refuses a part older than `not_before`, `E-KB-STALE`, comparing
the part's date with the trust file's, never with a clock."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .refusal import quoted, refused
from .container import Piece
from .kbfolder import SUFFIX
from .signature import fingerprint, public_key, verifies
from ..foundation import clonefiles, toml
from ..foundation.errors import TesseraError, in_next, key_in_next, toml_in_next
from ..foundation.scope import SCOPE_NAME

SCHEMA = 1
TOP = ("schema", "home", "not_before", "max_load_bytes", "teams", "files", "mcp")
TEAM = ("key", "scopes")
FILE = ("trusted", "scope", "same_repository", "parts")
PART = ("scope", "same_repository")
MCP = ("max_results", "max_bytes", "max_calls_per_minute")
"""The door's bounds the `[mcp]` table may set (ADR-30.2.7), the keys of the configuration's table of that name but
`clients`: over a knowledge folder the client is the one that started the door."""
HEADER = re.compile(r"\s*\[(?!\[)(.*)\]\s*(?:#.*)?")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
COMMITTED = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
TRUSTED = "trusted"
"""The publisher of a file of the folder its trust file marks `trusted = true`, read unsigned."""


@dataclass(frozen=True)
class Team:
    """One team: its pinned key's 32 bytes, the key line as written, and the scopes, as exported, whose parts that key
    may sign, None for any."""

    key: bytes
    line: str
    scopes: tuple[str, ...] | None


@dataclass(frozen=True)
class Part:
    """`[files."<name>".parts.<scope>]`: a part of a merged file, keyed by the scope it was exported as, renamed with
    `scope`, kept beside a part of its identity with `same_repository`."""

    scope: str | None
    same_repository: bool


@dataclass(frozen=True)
class File:
    """`[files."<name>"]`: a file of the folder read unsigned (`trusted`), its part renamed (`scope`), kept beside a
    part of its identity (`same_repository`), and the parts of a merged file (`parts`)."""

    trusted: bool
    scope: str | None
    same_repository: bool
    parts: dict[str, Part]


@dataclass(frozen=True)
class Trust:
    home: str | None
    not_before: str | None
    max_load_bytes: int | None
    teams: dict[str, Team]
    files: dict[str, File]
    mcp: dict[str, Any]


class _Reading:
    """The trust file's document and where each of its keys is written, for refusals naming the line."""

    def __init__(self, data: bytes, location: str, document: dict[str, Any]):
        self.location = location
        self.lines = key_lines(data.decode("utf-8"))
        self.document = document

    def refuse(self, path: tuple[str, ...], message: str, expected: str, found: str, next: str) -> TesseraError:
        line = None
        for length in range(len(path), 0, -1):
            line = self.lines.get(path[:length])
            if line is not None:
                break
        where = f"{self.location}:{line}" if line is not None else self.location
        return refused("E-KB-TRUST", where, f"{'.'.join(path) or 'the trust file'}: {message}", expected, found, next)

    def table(self, path: tuple[str, ...], value: Any, keys: tuple[str, ...]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise self.wrong(path, value, "a table")
        for key in value:
            if key not in keys:
                raise self.refuse(path + (key,), "the trust file's schema declares no such key",
                                  "one of " + ", ".join(keys), f"key {key}", f"remove {in_next(key, 'the key named above')}")
        return value

    def wrong(self, path: tuple[str, ...], value: Any, expected: str) -> TesseraError:
        return self.refuse(path, "wrong type", expected, f"{type(value).__name__} {quoted(value)}"[:120],
                           f"write {'.'.join(map(key_in_next, path))} as {expected}")

    def typed(self, path: tuple[str, ...], value: Any, kind: type, expected: str) -> Any:
        if value is None:
            return None
        if type(value) is not kind:
            raise self.wrong(path, value, expected)
        return value

    def strings(self, path: tuple[str, ...], value: Any) -> tuple[str, ...] | None:
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise self.wrong(path, value, "a list of strings")
        return tuple(value)


def _team(reading: _Reading, name: str, value: Any) -> Team:
    path = ("teams", name)
    table = reading.table(path, value, TEAM)
    if "key" not in table:
        raise reading.refuse(path, "the team pins no key", "key = \"ssh-ed25519 AAAA… <comment>\"", "no key",
                             f"pin the team's OpenSSH Ed25519 public key under [teams.{key_in_next(name)}]")
    line = reading.typed(path + ("key",), table["key"], str, "an OpenSSH public key line")
    try:
        key = public_key(line)
    except ValueError as cause:
        raise reading.refuse(path + ("key",), "the key line is not an OpenSSH Ed25519 public key", "ssh-ed25519 "
                             "AAAA… <comment>", str(cause), "pin the team's Ed25519 key, ssh-keygen -t ed25519") \
            from None
    return Team(key, line, reading.strings(path + ("scopes",), table.get("scopes")))


def _file(reading: _Reading, name: str, value: Any) -> File:
    path = ("files", name)
    if not name.endswith(SUFFIX):
        raise reading.refuse(path, "a file is named by its full name, which ends .kb.zip", f'[files."<name>{SUFFIX}"]',
                             quoted(name), f"write {_full_name(reading.location, name)} in its place")
    table = reading.table(path, value, FILE)
    parts = {}
    for scope, part in reading.table(path + ("parts",), table.get("parts", {}), tuple(table.get("parts", {}))).items():
        held = reading.table(path + ("parts", scope), part, PART)
        parts[scope] = Part(_scope(reading, path + ("parts", scope, "scope"), held.get("scope")),
                            bool(reading.typed(path + ("parts", scope, "same_repository"), held.get("same_repository"),
                                               bool, "true or false")))
    return File(bool(reading.typed(path + ("trusted",), table.get("trusted"), bool, "true or false")),
                _scope(reading, path + ("scope",), table.get("scope")),
                bool(reading.typed(path + ("same_repository",), table.get("same_repository"), bool, "true or false")),
                parts)


def _full_name(location: str, key: str) -> str:
    """The `[files."…"]` key to write for `key`, which names no file by its full name: each file of the trust file's
    folder whose name begins with `key`, `<key>.kb.zip` itself first; `<key>.kb.zip` when none does."""
    try:
        found = [name for name in clonefiles.names(Path(location).parent) if name.startswith(key) and name.endswith(SUFFIX)]
    except OSError:
        found = []
    exact = key + SUFFIX
    names = sorted(found, key=lambda name: (name != exact, name.encode("utf-8", "surrogateescape"))) or [exact]
    return " or ".join(f"[files.{toml_in_next(name, 'its name')}]" for name in names)


def _scope(reading: _Reading, path: tuple[str, ...], value: Any) -> str | None:
    """A part's new scope, refused unless it is a scope (ADR-33.2.1): a merged file names each part by it."""
    scope = reading.typed(path, value, str, "a string")
    if scope is not None and SCOPE_NAME.match(scope) is None:
        raise reading.refuse(path, "the rename is no scope", "lowercase letters and digits, with inner -, 1 to 64 "
                             "characters", quoted(scope), f"write {'.'.join(map(key_in_next, path))} as a scope")
    return scope


def _mcp(reading: _Reading, value: Any) -> dict[str, Any]:
    """The `[mcp]` table as written, its keys among the door's bounds; its values are the engine's to hold to their
    ranges."""
    return {} if value is None else dict(reading.table(("mcp",), value, MCP))


def key_lines(text: str) -> dict[tuple[str, ...], int]:
    """The 1-based line of each table header and key the trust file writes at the start of a line, by its key path,
    each prefix of a dotted path included, the first writing kept. A line is read as a header or a key by TOML's own
    parser, so a quoted or dotted key is read as TOML reads it; a line inside a value written over several lines is
    none, and a refusal of a key it holds names the line of the nearest key above it in the path."""
    found: dict[tuple[str, ...], int] = {}
    table: tuple[str, ...] = ()
    for number, line in enumerate(text.split("\n"), 1):
        header = HEADER.fullmatch(line.rstrip("\r"))
        if header is not None:
            path = _path(f"[{header.group(1)}]")
            if path is not None:
                table = path
                for length in range(1, len(path) + 1):
                    found.setdefault(path[:length], number)
            continue
        key = _key_part(line)
        path = _path(f"{key} = 0") if key is not None else None
        if path is not None:
            for length in range(1, len(path) + 1):
                found.setdefault(table + path[:length], number)
    return found


def _key_part(line: str) -> str | None:
    """What stands before the line's first `=` outside quotes, or None for a line with none."""
    quote = None
    for at, char in enumerate(line):
        if quote is not None:
            quote = None if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#":
            return None
        elif char == "=":
            return line[:at].strip() or None
    return None


def _path(document: str) -> tuple[str, ...] | None:
    """The one key path a TOML document of one header or one key writes, None when it is not one."""
    try:
        value: Any = toml.loads(document)
    except toml.TOMLDecodeError:
        return None
    path: tuple[str, ...] = ()
    while isinstance(value, dict) and len(value) == 1:
        (key, value), = value.items()
        path += (key,)
    return path or None


def load(data: bytes, location: str) -> Trust:
    """The trust file whose bytes are `data`, read from `location` (the module's docstring)."""
    try:
        document = toml.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError) as cause:
        raise refused("E-KB-TRUST", location, "the trust file is no UTF-8 TOML", "a TOML document", str(cause),
                      "correct the trust file's syntax") from None
    reading = _Reading(data, location, document)
    reading.table((), document, TOP)
    if document.get("schema") != SCHEMA or type(document.get("schema")) is not int:
        raise reading.refuse(("schema",), "the trust file states no schema this tessr reads", f"schema = {SCHEMA}",
                             quoted(document.get("schema")), f"write schema = {SCHEMA} first")
    not_before = reading.typed(("not_before",), document.get("not_before"), str, "a quoted date, \"YYYY-MM-DD\"")
    if not_before is not None:
        try:
            valid = DATE.fullmatch(not_before) is not None and _date(not_before)
        except ValueError:
            valid = False
        if not valid:
            raise reading.refuse(("not_before",), "not_before is no date", "a date, \"YYYY-MM-DD\"", quoted(not_before),
                                 'write not_before = "YYYY-MM-DD"')
    bound = reading.typed(("max_load_bytes",), document.get("max_load_bytes"), int, "a positive integer of bytes")
    if bound is not None and bound < 1:
        raise reading.refuse(("max_load_bytes",), "max_load_bytes is no positive number of bytes",
                             "a positive integer of bytes", str(bound), "write max_load_bytes as a positive integer")
    teams = {name: _team(reading, name, value)
             for name, value in reading.table(("teams",), document.get("teams", {}), tuple(document.get("teams", {})))
             .items()}
    files = {name: _file(reading, name, value)
             for name, value in reading.table(("files",), document.get("files", {}), tuple(document.get("files", {})))
             .items()}
    return Trust(reading.typed(("home",), document.get("home"), str, "a string"), not_before, bound, teams, files,
                 _mcp(reading, document.get("mcp")))


def _date(text: str) -> bool:
    from datetime import date

    date.fromisoformat(text)
    return True


def publisher(trust: Trust, manifest_bytes: bytes, signature: bytes | None, scope: str | None,
              file_name: str | None, where: str | None = None) -> str:
    """Who the part whose `manifest.json` is `manifest_bytes` comes from (ADR-30.2.7, ADR-38.2.2): the first team, in
    the trust file's order, whose pinned key verifies `signature` and whose `scopes`, when given, hold `scope`, the
    part's scope as exported; else `trusted`, when `file_name` names a file of the folder that `[files."<name>"]`
    marks `trusted = true`; else refused `E-KB-SIGNATURE`, naming why and `where` the part stands, else the file, else
    the part by its scope."""
    verified = [name for name, team in trust.teams.items()
                if signature is not None and verifies(team.key, manifest_bytes, signature)]
    for name in verified:
        scopes = trust.teams[name].scopes
        if scopes is None or scope in scopes:
            return name
    if file_name is not None and file_name in trust.files and trust.files[file_name].trusted:
        return TRUSTED
    if where is None:
        where = file_name if file_name is not None else f"the part of scope {scope}"
    if signature is None:
        raise refused("E-KB-SIGNATURE", where, "the part carries no signature, and the trust file does not mark its "
                      "file trusted", "a signature by a key the trust file pins", "no signature",
                      "publish the part's .manifest.json.sig beside its file, or mark a file of the folder trusted = true")
    if verified:
        scopes = trust.teams[verified[0]].scopes or ()
        raise refused("E-KB-SIGNATURE", where, f"the key of team {verified[0]} verifies the part, and its scopes leave "
                      "out the part's scope", "a scope among " + ", ".join(scopes), f"scope {scope}",
                      f"add {in_next(scope or '', 'its scope')} to teams.{key_in_next(verified[0])}.scopes, if that team may sign it")
    raise refused("E-KB-SIGNATURE", where, "no key the trust file pins verifies the part's signature", "a signature "
                  "of its manifest.json, namespace tessera-kb, by a pinned Ed25519 key", "a signature no pinned key "
                  "verifies", "pin the publisher's key in the trust file, or ask for the file signed again")


def stale(trust: Trust, committed: str, name: str) -> TesseraError | None:
    """`E-KB-STALE`, naming both dates, when the part read from `name` was committed (`YYYY-MM-DDTHH:MM:SSZ`) on a day
    before the trust file's `not_before`; None when it was not, or the trust file sets no date. A part whose date is
    not of that form is refused too: it cannot be shown not to be older."""
    if trust.not_before is None:
        return None
    matched = COMMITTED.fullmatch(committed) if isinstance(committed, str) else None
    if matched is not None and matched.group(1) >= trust.not_before:
        return None
    return refused("E-KB-STALE", name, "the part's commit is older than the trust file's not_before",
                   f"committed on or after {trust.not_before}", committed if matched else f"no commit date: "
                   f"{quoted(committed)}", "download a newer file of that part, or move not_before back")


def vouched(trust: Trust, piece: Piece, file_name: str | None, merged: bool, where: str) -> tuple[str, str | None]:
    """Who the part `piece` comes from and the fingerprint of the key that verified it, None for a part read unsigned
    (ADR-38.2.2), then held to `not_before`. `file_name` names its file when it stands in the trust file's folder,
    where `trusted = true` vouches for the file: for every part of a merged file, signed or not; for one repository's
    file, when no pinned key verifies it. Refused `E-KB-SIGNATURE` or `E-KB-STALE`, naming `where`."""
    rules = trust.files.get(file_name) if file_name is not None else None
    if merged and rules is not None and rules.trusted:
        team, key = TRUSTED, None
    else:
        team = publisher(trust, piece.manifest_bytes, piece.signature, piece.manifest["stamp"]["scope"], file_name,
                         where)
        key = None if team == TRUSTED else fingerprint(trust.teams[team].key)
    old = stale(trust, piece.manifest["stamp"]["committed"], where)
    if old is not None:
        raise old
    return team, key
