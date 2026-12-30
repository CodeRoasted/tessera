"""The names by which the tests of a number given for ever call the code (ADR-2.2, *One pure function gives numbers*). The
contract names `decide`, `Grant`, `build_child` and `build_initial`. It leaves open their module, their arguments and the
name of the read-back: what is chosen here is chosen in this one file, and no test calls the code another way.

- `decide(files, rows, counter, act, hist, kept, rec, seen)`, the values of `Case`, returns an object of three:
  `verdicts`, each place it judged with a pair, a word of `WORDS` and a number; `grants`, one `Grant` for each number
  given or returned, with `number` and `place`; `passed`, the numbers it stepped over.
- `stands(grants, before, files, counter, hist, rec)`, beside it, tells whether `grants` stand on what the read-back
  brings, `before` the files that they were decided on: a document that bore its number then keeps it.
- `build_child` and `build_initial` take the grants as `grants`.
- `Registry.bears(locator)` is the reading of a name (ADR-4.2, *The number a document bears*)."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from functools import cache
from hashlib import sha1
from importlib import import_module
from types import ModuleType
from typing import Any, NamedTuple

from support.world import SRC

GONE, ENDED = "gone", "ended"
"""What `Case.rows` holds in place of a file: an Entry whose file is gone, and a row recorded removed."""
READ, HELD, OUT = "s", "m", "o"
"""How a file's name holds its number: read by the declaration, held and not read, in a file that is no candidate."""
GIVEN, BACK, IS, REFUSED, ASIDE, UNSEEN = WORDS = "given", "back", "is", "refused", "asked", "unseen"
"""A new row; a removed row active again; the Entry's own document, no row changed; refused; left aside; refused for a
history that the clone does not hold."""


class Case(NamedTuple):
    files: Mapping[str, tuple[str, int] | None]
    """Each file of the Default branch with what its name holds."""
    rows: Mapping[int, str]
    counter: int
    act: tuple[str, ...]
    """`("mint", place)`, `("folder",)` or `("path", place)`."""
    hist: tuple[int, ...] = ()
    """The numbers of no row that the history shows removed."""
    kept: tuple[int, ...] = ()
    """Those of `hist` that an exclusion or a `reused` line covers."""
    rec: Mapping[int, tuple[str, Mapping[str, str]]] = {}
    """For each removed or unbound number, its place, and each file that has its recorded `"text"`, or its `"title"` alone."""
    seen: bool = True
    """Whether the clone holds the history down to the start in force."""


@cache
def core() -> ModuleType:
    """The module that defines `decide`; the test fails where none, or more than one, does."""
    found = [path for path in sorted((SRC / "tessr").rglob("*.py")) if any(
        isinstance(node, ast.FunctionDef) and node.name == "decide" for node in ast.parse(path.read_text("utf-8")).body)]
    assert len(found) == 1, f"one module defines `decide`, the function that gives numbers (ADR-2.2); found {found}"
    return import_module(".".join(found[0].relative_to(SRC).with_suffix("").parts))


def decided(case: Case) -> Any:
    return core().decide(*case)


def stands(grants: tuple[Any, ...], before: Case, case: Case) -> bool:
    return core().stands(grants, before.files, case.files, case.counter, case.hist, case.rec)


class Objects:
    """The one thing the Ledger's builders and its reader ask of git, objects by their id, held in memory."""

    def __init__(self) -> None:
        self._held: dict[str, tuple[str, bytes]] = {}

    def object_oid(self, kind: str, data: bytes) -> str:
        return sha1(b"%s %d\0" % (kind.encode(), len(data)) + data).hexdigest()

    def write_object(self, kind: str, data: bytes) -> str:
        oid = self.object_oid(kind, data)
        self._held[oid] = kind, data
        return oid

    def objects(self, names: list[str]) -> list[tuple[str, str, bytes] | None]:
        return [self._object(name) for name in names]

    def _object(self, name: str) -> tuple[str, str, bytes] | None:
        commit, _, path = name.replace("^{commit}", "").partition(":")
        if path:
            tree = self._held[commit][1].split(b"\n", 1)[0].split(b" ")[1].decode()
            files, listing = {}, self._held[tree][1]
            while listing:
                entry, _, rest = listing.partition(b"\0")
                files[entry.split(b" ", 1)[1].decode()], listing = rest[:20].hex(), rest[20:]
            commit = files.get(path, "")
        return (commit, *self._held[commit]) if commit in self._held else None


def bears(registry: Any, locator: str) -> int | None:
    """The number that `registry`'s declaration reads in the name of the file at `locator`, None for none: the one method
    of a Registry that every command asks (ADR-4.2)."""
    return registry.bears(locator)
