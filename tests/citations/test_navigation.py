"""`navigation.citations`, the engine's half of AC-217 and AC-223 over a stand-in graph, and `navigation.error_ranges`,
AC-224's ranges of the errors located in a file whose path holds `#` or `:`: the routines' own promises, which no
session can see. Every other reading of them is a scripted session, in tests/doors/test_lsp.py."""

from __future__ import annotations

from types import SimpleNamespace

from tessr.citations.citations import Citation
from tessr.citations.navigation import UTF16, citations, error_ranges
from tessr.foundation.errors import NOWHERE, Diagnostic, TesseraError
from tessr.registries.trees import Tree

LINES = "LIVE-1 DANGLING-1 LIVE-1\nLIVE-1\n"
TABLE = [Citation("a.md", 1, 0, 6, "LIVE-1"), Citation("a.md", 1, 7, 17, "DANGLING-1"),
         Citation("a.md", 1, 18, 24, "LIVE-1"), Citation("a.md", 2, 0, 6, "LIVE-1"), Citation("b.md", 1, 0, 6, "LIVE-1")]


class Files(Tree):
    """A tree holding `files` (path -> text) and nothing else, read with no repository: `Tree.shown` and
    `Tree.shown_lines` as a graph's tree serves them."""

    def __init__(self, files: dict[str, str]):
        super().__init__("no repository", "worktree", None)
        self.held = files

    def read(self, path: str) -> bytes | None:
        return self.held[path].encode("utf-8") if path in self.held else None

    def read_many(self, paths: list[str]) -> dict[str, bytes | None]:
        return {path: self.read(path) for path in paths}


class Stand:
    """What `citations` reads of a `brief.Graph`, counting each resolution. `DANGLING-1` was never allocated, so
    `check` refuses it (AC-223). It holds no repository: `git` is a name no read can open, and `index` is absent, so
    any read of the repository other than the test's stand-ins (`Reach`, `Graph.ignore_list`) fails. It declares no
    global registry, and no Registry the drafts read for `DANGLING-1` would find (`check.draft_facts`): its tree holds
    no Moves file and no Ledger head is read."""

    table = SimpleNamespace(citations=TABLE, declarations=[], padded=[], names=[], foreign=[], foreign_names=[])
    tree = Files({"a.md": LINES, "b.md": LINES})
    by_path: dict = {}
    git = "no repository"
    state = SimpleNamespace(in_history=lambda path: False, registries={}, as_declared=lambda address: address)
    heads: dict = {}
    index = SimpleNamespace(rows=None)
    prefixes = {"LIVE": SimpleNamespace(key="live"), "DANGLING": SimpleNamespace(key="dangling")}
    judgements = {"live": SimpleNamespace(entries={}), "dangling": SimpleNamespace(entries={})}

    def __init__(self):
        self.resolved: list[str] = []

    def resolve(self, address: str) -> dict:
        self.resolved.append(address)
        if address.startswith("DANGLING"):
            raise TesseraError(Diagnostic("E-RESOLVE-UNKNOWN", address, "never allocated", "an id", address, "fetch"))
        return {"address": address, "state": "bound", "path": "target.md"}

    def span_of(self, address: str) -> SimpleNamespace:
        return SimpleNamespace(line=1)

    def entry_of(self, address: str) -> None:
        return None

    names = None

    def is_global(self, address: str) -> bool:
        return False


class Reach:
    """A stand-in for `check.Reach` of the working tree: `stop` is a property, not cached, so it records every read
    of it, and answers None, `check` judging citations (AC-223)."""

    tree_label = "worktree"

    def __init__(self, reads: list[tuple[str, str]]):
        self.reads = reads

    @property
    def stop(self) -> None:
        self.reads.append(("stop", self.tree_label))
        return None


def test_ac217_each_distinct_address_is_resolved_once_and_only_the_file_is_read(monkeypatch):
    """Amended by AC-223: each distinct address is classified once, and where `check` stops (`Reach.stop`, which reads
    the repository) and the ignore list are each read once per request, only for a file that holds a refused
    citation."""
    reads: list[tuple[str, str]] = []
    monkeypatch.setattr(Stand, "ignore_list", property(lambda self: reads.append(("list", "worktree"))
                        or SimpleNamespace(applies={})), raising=False)
    graph = Stand()
    answer = citations(graph, "a.md", "utf-16", Reach(reads))
    assert answer == {"ranges": [{"line": 1, "start": 0, "end": 6},
                                 {"line": 1, "start": 7, "end": 17, "refused": True},
                                 {"line": 1, "start": 18, "end": 24}, {"line": 2, "start": 0, "end": 6}]}, answer
    assert sorted(graph.resolved) == ["DANGLING-1", "LIVE-1"], graph.resolved
    assert reads == [("stop", "worktree"), ("list", "worktree")], reads
    reads.clear()
    assert citations(Stand(), "b.md", "utf-16", Reach(reads)) == {"ranges": [{"line": 1, "start": 0, "end": 6}]}
    assert reads == [], f"nothing is refused in b.md, so neither where check stops nor the list is read: {reads}"


def _error(location: str, path: str | None) -> Diagnostic:
    return Diagnostic("E-FORM-PORTABLE", location, "m", "e", "f", "n", path=path)


def test_ac224_an_error_in_a_file_whose_path_holds_a_hash_or_a_colon_is_ranged_in_that_file():
    """AC-224's zero-width ranges read the path an error carries beside its location, never one cut from the text: a
    file named `c#.md` or `a:1:2.md` is ranged in that file, at line 1, column 0 when the error is located at the file,
    else at its line and column; an error located in no file (`NOWHERE`) has no range; and an error that carries no
    path, as one read back from the wire, is located by its text."""
    files = {"docs/c#.md": "one\n\U0001f600 two\n", "docs/a:1:2.md": "x\n", "docs/c": "cut\n", "docs/a": "cut\n"}
    tree = Files(files)
    errors = [_error("docs/c#.md", "docs/c#.md"), _error("docs/c#.md#title", "docs/c#.md"),
              _error("docs/c#.md:2:3", "docs/c#.md"), _error("docs/a:1:2.md", "docs/a:1:2.md"),
              _error("refs/tessera/alloc/adr", NOWHERE), _error("docs/c#.md:2:3", None), _error("docs/c#x", None)]
    assert error_ranges(tree, errors, {}, UTF16) == [
        {"path": "docs/c#.md", "line": 1, "start": 0, "end": 0},
        {"path": "docs/c#.md", "line": 1, "start": 0, "end": 0},
        {"path": "docs/c#.md", "line": 2, "start": 3, "end": 3},
        {"path": "docs/a:1:2.md", "line": 1, "start": 0, "end": 0},
        None,
        {"path": "docs/c#.md", "line": 2, "start": 3, "end": 3},
        {"path": "docs/c", "line": 1, "start": 0, "end": 0}]
