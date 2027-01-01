"""The words that say where the exclusion of a document is written (ADR-26.2.24.7): the table and the key as the
configuration file writes them."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from ..foundation import deal, toml
from ..foundation.errors import in_next, key_in_next
from ..foundation.wire import REGISTRIES_FILE
from . import wildmatch
from .config import Registry, state_from

_HEADER = re.compile(r"\s*\[\s*([A-Za-z0-9_-]+(?:\s*\.\s*[A-Za-z0-9_-]+)*)\s*\]\s*(?:#.*)?")
_ANY_HEADER = re.compile(r"\s*\[")
_KEY = re.compile(r"\s*([A-Za-z0-9_-]+(?:\s*\.\s*[A-Za-z0-9_-]+)*)\s*=(.*)")
_PATTERN_MARKS = f"{wildmatch.MARKS}]"


@dataclass(frozen=True)
class Place:
    """Where the file writes a key of a storage: its table, None at the top of the file, the key as written there, and
    whether it stands in the braces of that key."""

    table: str | None
    key: str
    braces: bool = False


def _places(text: str, storage: str, name: str) -> list[Place]:
    """Each line of `text` that writes the key `name` of the table `storage`, as a bare key under a bare header."""
    found: list[Place] = []
    table: str | None = ""
    for line in text.split("\n"):
        key = _KEY.fullmatch(line)
        if key is None:
            if _ANY_HEADER.match(line):
                header = _HEADER.fullmatch(line)
                table = re.sub(r"\s", "", header[1]) if header is not None else None
        elif table is not None:
            written = re.sub(r"\s", "", key[1])
            whole = f"{table}.{written}" if table else written
            if whole == f"{storage}.{name}":
                found.append(Place(table or None, written))
            elif whole == storage and re.search(rf"[{{,]\s*{name}\s*=", key[2]):
                found.append(Place(table or None, written, braces=True))
    return found


def _string(name: str, marks: str = "", below: str = "") -> str:
    """`name` as a TOML string: each character that a `next:` may not show (ADR-26.2.24.14) as TOML's own escape, and each
    of `marks` behind a backslash; then `below`, a pattern of ours."""
    plain = not below and not set(marks) & set(name)
    return (in_next(name, "", quotes=True) if plain else "") or f'"{_escaped(name, marks)}{below}"'


def _escaped(name: str, marks: str) -> str:
    written, plain = [], ""
    for char in name:
        if char in _PATTERN_MARKS:
            written.append(("\\\\" if char in marks else "") + char.replace("\\", "\\\\"))
            plain += "a"
        elif in_next(f"a{plain}{char}a", ""):
            written.append(char)
            plain += char
        else:
            written.append(f"\\u{ord(char):04X}" if ord(char) <= 0xFFFF else f"\\U{ord(char):08X}")
            plain += "a"
    return "".join(written)


@dataclass(frozen=True)
class _Storage:
    """The storage table of the Registry `key` as the file writes it, for a sentence that names the keys `names`: `home`, where
    `path` stands, None where `path` or one of them is not written plainly, so that each is named in full."""

    key: str
    home: Place | None

    @staticmethod
    def read(text: str, key: str, declared: Mapping[str, object], names: list[str]) -> _Storage:
        storage = f"registries.{key}.storage"
        home = _places(text, storage, "path")
        plain = len(home) == 1 and all(len(_places(text, storage, name)) == (name in declared) for name in names)
        return _Storage(key, home[0] if plain else None)

    def spelled(self, name: str) -> str:
        """The key `name` as the table writes it, or in full."""
        if self.home is None:
            return f"registries.{key_in_next(self.key)}.storage.{name}"
        if self.home.braces:
            return f"the {name} of {key_in_next(self.home.key)}"
        return key_in_next(self.home.key.removesuffix("path") + name)

    def begun(self, name: str, items: str) -> str:
        """The words that write the list `name`, which the file does not hold."""
        if self.home is None:
            return f"set {self.spelled(name)} to [{items}]"
        if self.home.braces:
            return f"add {name} = [{items}] inside the braces of {key_in_next(self.home.key)}"
        return f"add {self.spelled(name)} = [{items}]"

    def placed(self) -> str:
        if self.home is None:
            return f"in {REGISTRIES_FILE}"
        return f"at the top of {REGISTRIES_FILE}" if self.home.table is None \
            else f"under [{key_in_next(self.home.table)}] in {REGISTRIES_FILE}"


def _patterns(names: list[str], kept: set[str]) -> str:
    """The patterns that take out the files at `names` and none of `kept`: their one folder, where it holds none of `kept`,
    else each name."""
    folder = names[0].rpartition("/")[0]
    if len(names) > 1 and folder and all(name.startswith(f"{folder}/") for name in names) \
            and not any(name.startswith(f"{folder}/") for name in kept):
        return _string(folder, wildmatch.MARKS, "/**")
    return ", ".join(_string(name, wildmatch.MARKS) for name in names)


@deal.pre(lambda text, key, asked, standing: bool(asked) and set(asked) <= {path for path, entry in standing.items() if not entry},
          message="each file asked of stands and is no Entry")
@deal.post(lambda result: REGISTRIES_FILE in result, message="the words name the file to write")
def words(text: str, key: str, asked: list[str], standing: Mapping[str, bool]) -> str:
    """How the configuration `text` is changed so that the files `asked` are no candidates of the Registry `key`, and no
    other document of `standing` leaves it: each out of `include` where it is listed, and into `exclude`. `standing` holds each
    document that the Registry reads, with whether it is an Entry's."""
    document = toml.loads(text)
    registry, declared = state_from({REGISTRIES_FILE: document}, None, None).registries[key], document["registries"][key]["storage"]
    names, include = list(map(registry.locator, asked)), set(declared.get("include", ()))
    listed = [name for name in names if name in include]
    storage = _Storage.read(text, key, declared, ["exclude", *(["include"] if listed else [])])
    patterns = _patterns(names, {*map(registry.locator, standing), *include} - set(names))
    said = []
    if listed:
        said.append(f"take {', '.join(map(_string, listed))} out of {storage.spelled('include')}")
    said.append(f"add {patterns} to {storage.spelled('exclude')}" if "exclude" in declared else storage.begun("exclude", patterns))
    return f"{' and '.join(said)} {storage.placed()}"


def words_alone(text: str, registry: Registry, path: str) -> str:
    """`words` for the file at `path` alone, which no Entry of `registry` holds."""
    return words(text, registry.key, [path], {path: False})
