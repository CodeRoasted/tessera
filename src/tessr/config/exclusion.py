"""The words that say where the exclusion of a document is written (ADR-26.2.24.7): the table and the key as the
configuration file writes them."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..foundation import deal, toml
from ..foundation.errors import key_in_next, pattern_in_next
from ..foundation.wire import REGISTRIES_FILE
from . import wildmatch
from .config import CANDIDATES_NAMED, Registry, state_from
from .template import NUMBERED

NAMED_AT_MOST = 3
"""The most files that one line names."""
EACH = "the path of each"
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
    """`pattern` as a TOML string, `EACH` where a stranger's name is not plain."""
    escaped = pattern.replace("\\", "\\\\").replace('"', '\\"')
    return pattern_in_next(escaped, [pattern.translate(_PATTERN_MARKS)], EACH, quotes=True)


def _strings(patterns: list[str]) -> str:
    written = list(map(_string, patterns))
    return EACH if EACH in written else ", ".join(written)


def _where(place: Place) -> str:
    return f"at the top of {REGISTRIES_FILE}" if place.table is None else f"under [{key_in_next(place.table)}] in {REGISTRIES_FILE}"


@dataclass(frozen=True)
class _Storage:
    """The storage table of one Registry, as the file writes it."""

    text: str
    key: str
    declared: Mapping[str, object]

    @property
    def name(self) -> str:
        return f"registries.{self.key}.storage"

    def full(self, name: str) -> str:
        return f"registries.{key_in_next(self.key)}.storage.{name}"

    def place(self, name: str) -> Place | None:
        """Where the key `name` stands, or, of one that the file does not hold, where `path` does; None where the file does
        not write it plainly."""
        found = _places(self.text, self.name, name)
        if len(found) != (name in self.declared):
            return None
        if found:
            return found[0]
        beside = _places(self.text, self.name, "path")
        if len(beside) != 1:
            return None
        path = beside[0]
        return path if path.braces else Place(path.table, path.key.removesuffix("path") + name)

    def added(self, name: str, value: str) -> str:
        """The words that write the key `name`, which the file does not hold, with `value`."""
        place = self.place(name)
        if place is None:
            return self.set(name, value)
        if place.braces:
            return f"add {name} = {value} inside the braces of {key_in_next(place.key)} {_where(place)}"
        return f"add {key_in_next(place.key)} = {value} {_where(place)}"

    def set(self, name: str, value: str) -> str:
        """The words that give the key `name` the value `value`, whether the file holds it or not."""
        place = self.place(name)
        if place is None:
            return f"set {self.full(name)} to {value} in {REGISTRIES_FILE}"
        return f"set {f'the {name} of ' if place.braces else ''}{key_in_next(place.key)} to {value} {_where(place)}"

    def listed(self, name: str, act: str, patterns: str) -> str:
        """The words that add `patterns` to the list `name` that the file holds, or take them out of it."""
        place = self.place(name)
        if place is None:
            return f"{act.format(patterns)} {self.full(name)} in {REGISTRIES_FILE}"
        return f"{act.format(patterns)} {f'the {name} of ' if place.braces else ''}{key_in_next(place.key)} {_where(place)}"


def _patterns(registry: Registry, names: list[str], entries: list[str]) -> str | None:
    """The patterns that take out the files at `names` and no other of the storage: their one folder where it holds no
    Entry, else each of up to `NAMED_AT_MOST`; None for more."""
    folders = {name.rpartition("/")[0] for name in names}
    if len(names) > 1 and len(folders) == 1 and "" not in folders:
        [folder] = folders
        if not any(entry.startswith(f"{folder}/") for entry in entries):
            return _string(f"{wildmatch.literal(folder)}/**")
    return _strings(list(map(wildmatch.literal, names))) if len(names) <= NAMED_AT_MOST else None


@deal.pre(lambda text, key, asked, standing: bool(asked) and set(asked) <= {path for path, entry in standing.items() if not entry},
          message="each file asked of stands and is no Entry")
@deal.post(lambda result: REGISTRIES_FILE in result, message="the words name the file to write")
def words(text: str, key: str, asked: list[str], standing: Mapping[str, bool]) -> str:
    """How the configuration `text` is changed so that the files `asked` are no candidates of the Registry `key`, and no
    other file of `standing` leaves it, each file of the storage with whether it is an Entry's."""
    document = toml.loads(text)
    registry = state_from({REGISTRIES_FILE: document}, None, None).registries[key]
    storage = _Storage(text, key, document["registries"][key]["storage"])
    included = [path for path in asked if registry.included(path) and not registry.template_names(path)]
    others = [registry.locator(path) for path in asked if path not in included]
    entries = [registry.locator(path) for path, entry in standing.items() if entry]
    said = []
    if included:
        said.append(storage.listed("include", "take {} out of", _strings([registry.locator(path) for path in included])))
    if others:
        patterns = _patterns(registry, others, entries)
        numbered: Callable[[str], bool] = lambda name: registry.template.parse(name).kind == NUMBERED
        if patterns is None and all(map(numbered, entries)) and not any(map(numbered, others)):
            said.append(storage.set("candidates", f'"{CANDIDATES_NAMED}"'))
        elif "exclude" in storage.declared:
            said.append(storage.listed("exclude", "add {} to", patterns or EACH))
        else:
            said.append(storage.added("exclude", f"[{patterns or EACH}]"))
    return " and ".join(said)
