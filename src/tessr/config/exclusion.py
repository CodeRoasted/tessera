"""The words that say where the exclusion of a document is written (ADR-26.2.24.7): the table and the key as the
configuration file writes them."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from ..foundation import deal, toml
from ..foundation.errors import in_next, key_in_next, pattern_in_next
from ..foundation.wire import REGISTRIES_FILE
from . import wildmatch
from .config import ROOT, state_from

NAMED_AT_MOST = 3
"""The most files that one line names."""
_HEADER = re.compile(r"\s*\[\s*([A-Za-z0-9_-]+(?:\s*\.\s*[A-Za-z0-9_-]+)*)\s*\]\s*(?:#.*)?")
_ANY_HEADER = re.compile(r"\s*\[")
_KEY = re.compile(r"\s*([A-Za-z0-9_-]+(?:\s*\.\s*[A-Za-z0-9_-]+)*)\s*=(.*)")
_PATTERN_MARKS = str.maketrans("", "", '"*[]\\')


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


def _string(pattern: str) -> str:
    """`pattern` as a TOML string, a literal one where it holds a backslash; empty where a stranger's name is not plain."""
    shown = pattern_in_next(pattern.replace("\\", "\\\\").replace('"', '\\"'), [pattern.translate(_PATTERN_MARKS)], "", quotes=True)
    return f"'{pattern}'" if shown and "\\" in pattern and "'" not in pattern else shown


def _strings(names: list[str]) -> str:
    """Each of `names`, up to `NAMED_AT_MOST`; empty for more, or where one is not plain."""
    written = list(map(_string, names))
    return ", ".join(written) if len(names) <= NAMED_AT_MOST and all(written) else ""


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

    def named(self, name: str) -> str:
        """The key `name` as the table writes it, or in full."""
        if self.home is None:
            return f"registries.{key_in_next(self.key)}.storage.{name}"
        if self.home.braces:
            return f"the {name} of {key_in_next(self.home.key)}"
        return key_in_next(self.home.key.removesuffix("path") + name)

    def begun(self, name: str, items: str) -> str:
        """The words that write the list `name`, which the file does not hold."""
        if self.home is None:
            return f"set {self.named(name)} to [{items}]"
        if self.home.braces:
            return f"add {name} = [{items}] inside the braces of {key_in_next(self.home.key)}"
        return f"add {self.named(name)} = [{items}]"

    @property
    def where(self) -> str:
        if self.home is None:
            return f"in {REGISTRIES_FILE}"
        return f"at the top of {REGISTRIES_FILE}" if self.home.table is None \
            else f"under [{key_in_next(self.home.table)}] in {REGISTRIES_FILE}"


def _patterns(names: list[str], kept: set[str], root: str) -> str:
    """The patterns that take out the files at `names`, below the storage path `root`, and none of `kept`: their one folder,
    where it holds none of `kept`, else each name, else the words that ask for each. A name that a pattern reads otherwise is
    never left to the reader."""
    folder, literals = names[0].rpartition("/")[0], list(map(wildmatch.literal, names))
    if len(names) > 1 and folder and all(name.startswith(f"{folder}/") for name in names) \
            and not any(name.startswith(f"{folder}/") for name in kept) and (whole := _string(f"{wildmatch.literal(folder)}/**")):
        return whole
    if named := _strings(literals):
        return named
    escaped = [shown for name, literal in zip(names, literals) if literal != name and (shown := _string(literal))]
    below = "" if root == ROOT else f" relative to {in_next(root, 'the storage path')}"
    others = [f"the path of each{' other' if escaped else ''}{below}"] if len(escaped) < len(names) else []
    return ", ".join([*escaped, *others])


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
    patterns = _patterns(names, {*map(registry.locator, standing), *include} - set(names), registry.path)
    said = []
    if listed:
        taken = _strings(listed)
        said.append(f"take {taken} out of {storage.named('include')}" if taken else
                    f"take those that {storage.named('include')} lists out of it")
    said.append(f"add {patterns} to {storage.named('exclude')}" if "exclude" in declared else storage.begun("exclude", patterns))
    return f"{' and '.join(said)} {storage.where}"
