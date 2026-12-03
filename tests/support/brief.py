"""The brief fixture repository (tests/fixtures/brief), its names declared by the global registry `global` (prefix
`LEX`, `docs/lexicon.md`), and a remote pair of it: the brief, bounds, LSP and MCP tests read it; and AC-78.b's
row-table fixture, a text-keyed file registry of several tables, with LF or CR LF line endings."""

from __future__ import annotations

import re
from pathlib import Path

from support.world import FIXTURES, local_repo_with


FIXTURE = FIXTURES / "brief"


REPO_FILES = ["README.md", "docs/dec/DEC-1.md", "docs/dec/DEC-2.md", "docs/design-notes/NOTE-1.md", "docs/lexicon.md"]


EXTENSION = {
    "docs/dec/DEC-1.md": "# DEC-1 — One engine per clone\n\nEvery side effect runs in one process.\n\n"
                         "The engine writes the Ledger; its format is DEC-3.\n",
    "docs/dec/DEC-3.md": "# DEC-3 — Ledger format\n\nOne line per row.\n",
    "docs/dec/DEC-4.md": "# DEC-4 — Engine idle stop\n\nRefines DEC-1.\n",
    "docs/design-notes/NOTE-2.md": "# NOTE-2 — Ledger\n\nAn entry titled as the term.\n",
    "docs/architecture.md": "# Architecture\n\nThe ledger is central.\n",
    "tools/ledger.py": "# reads the Ledger\nLEDGER_REF = 'refs/tessera/alloc'\n",
    "vendor/notes.md": "ledger, in a vendored file.\n",
}


def text(name: str) -> str:
    return (FIXTURE / "repo" / name).read_text("utf-8")


def brief_repo(world, name: str = "repo", extended: bool = False) -> Path:
    """The AC-78 fixture committed in a local-mode repository, every entry adopted (`LEX-3` is the Ledger): built
    once per session for each name and extension, and copied for each test (`World.from_template`)."""
    key = f"brief-{name.replace('/', '--')}{'-extended' if extended else ''}"
    return world.from_template(name, key, lambda builder, at: _built(builder, at, extended))


def _built(world, name: str, extended: bool) -> Path:
    repo = local_repo_with(world, {}, registries=text(".tessera/registries.toml"), name=name)
    files = {rel: text(rel) for rel in REPO_FILES}
    if extended:
        files.update(EXTENSION)
    for rel, content in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(content.encode("utf-8"))
    world.commit_all(repo, "documents")
    adopt(world, repo)
    return repo


NUMBERED = {"README.md": ("The Ledger is defined at LEX-3.", "The Ledger is defined in the lexicon."),
            "docs/design-notes/NOTE-1.md": ("the Ledger first (LEX-3).", "the Ledger first.")}
"""The two lines of the fixture that write the Ledger's number `LEX-3` beside its name, and each without it: under the
global registry the number is refused `E-CITE-NAME-NUMBER` (AC-432), while the name cites (AC-78)."""


def by_name_alone(world, repo: Path) -> Path:
    """`repo`, a `brief_repo`, with the Ledger's number removed from the two lines that write it beside its name, and
    committed: a fixture whose tree `check` passes, for the criteria that start from a clean tree."""
    for rel, (old, new) in NUMBERED.items():
        content = (repo / rel).read_text("utf-8")
        assert content.count(old) == 1, (rel, content)
        (repo / rel).write_bytes(content.replace(old, new).encode("utf-8"))
    world.commit_all(repo, "the Ledger cited by its name alone")
    return repo


def adopt(world, repo: Path, rows: bool = True) -> None:
    """The fixture's entries adopted: the files of `dec` and `design-notes`, then, with `rows`, the declaring rows of
    the global registry, in file order, so "Ledger", the third, is `LEX-3`. Without `rows`, the global ledger's
    creation, which the first adoption converges, binds them in that order (ADR-23.2.6)."""
    adopted = world.tessr(repo, "adopt", "docs/dec", "docs/design-notes", "--json")
    assert adopted.code == 0, adopted.out
    if not rows:
        return
    named = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert named.code == 0, named.out
    ids = sorted(item["id"] for item in named.json()["names"])
    assert ids == ["LEX-1", "LEX-2", "LEX-3"], ids


def keyed_registries() -> str:
    """The brief fixture's configuration with `docs/lexicon.md` the text-keyed file registry `lexicon` (prefix `LEX`,
    rows keyed by their `Term` cell) in place of the global registry."""
    return text(".tessera/registries.toml").replace(GLOBAL_TABLE, KEYED_TABLE)


def keyed_repo(world, name: str = "keyed", extended: bool = False) -> Path:
    """The brief fixture's files, `EXTENSION`'s too when `extended`, under `keyed_registries`, every entry adopted in
    local mode: `LEX-1` to `LEX-3` are the rows Engine, Allocator and Ledger, on lines 9 to 11."""
    files = {rel: text(rel) for rel in REPO_FILES}
    if extended:
        files.update(EXTENSION)
    return local_repo_with(world, files, registries=keyed_registries(), name=name,
                           adopt=("docs/dec", "docs/design-notes", "docs/lexicon.md"))


GLOBAL_TABLE = """[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
KEYED_TABLE = """[registries.lexicon]
prefix = "LEX"
title = "Lexicon"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Term"
key = "text"
"""


def remote_pair(world) -> tuple[Path, Path]:
    """Two clones of one remote at different absolute paths, the remote's ledgers adopted from the first and
    fetched by the second."""
    remote = world.seeded_remote(text(".tessera/registries.toml"), {rel: text(rel) for rel in REPO_FILES})
    first = world.clone(remote, "first")
    adopt(world, first, rows=False)
    second = world.clone(remote, "elsewhere/deeper/second")
    assert world.tessr(second, "setup", "converge").code == 0
    return first, second


ROW_TABLE_REGISTRIES = """\
schema = 14

[project]
name = "rows"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "heading"
level = 2

[registries.lexicon]
prefix = "LEX"
title = "Lexicon"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Term"
key = "text"
"""
ROW_TABLE_DOCUMENTS = {
    "docs/dec/DEC-1.md": "# DEC-1 — One engine\n\n## Context\n\nEvery side effect runs in one process.\n",
    "docs/wip.md": "# Work\n\n## WIP-1 — First\n\nA heading row.\n",
}
ROW_TABLE_LINES = [
    b"# Lexicon",
    b"",
    b"| Form | Meaning |",
    b"|---|---|",
    b"| `LEX-n` | a term of this lexicon |",
    b"",
    b"  | Term | *Meaning* |",
    b"| :--- | ---: |",
    b"| Engine | The one process per clone. |",
    b"| <span id=\"pin\"></span>**Pin** | A *fixed* `version \\| range`, A \\| B. |",
    b"",
    b"| Term | Definition | Status |",
    b"|---|---|---|",
    b"| Ward | A **guard** <i>kept</i> on `x \\| y`, and a \\| bar. | active |",
    b"| Broken | A byte \xff that is not UTF-8. | draft |",
    b"| Tail | The last row, with no line ending. | active |",
]
"""The AC-78.b text-keyed file, one item per line: a table that is no row table (lines 3-5), a row table whose header row is
indented by two spaces, holds emphasis in a header cell and is followed by a delimiter row with alignment colons
(lines 7-10), and a second row table with another header and a third column (lines 12-16). Each row table holds a row
whose cells hold emphasis, inline HTML, an escaped `\\|` and a code span (Pin, Ward); Broken holds a byte that is not
UTF-8, and Tail is the file's last line, with no line ending."""
ROW_TABLE_ROWS = {"Engine": (9, 7), "Pin": (10, 7), "Ward": (14, 12), "Broken": (15, 12), "Tail": (16, 12)}
"""Each row's line and its own table's header line, 1-based."""


def row_table_lexicon(ending: bytes) -> bytes:
    """The AC-78.b text-keyed file with `ending` after every line but the last."""
    return ending.join(ROW_TABLE_LINES)


def row_table_repo(world, ending: bytes) -> Path:
    """The AC-78.b fixture committed in a local-mode repository with the lexicon's lines ended by `ending`, every
    registry adopted: DEC-1 an entry document with a section, WIP-1 a heading row, `lexicon`'s rows table rows."""
    name = "rows-crlf" if ending == b"\r\n" else "rows-lf"
    repo = local_repo_with(world, ROW_TABLE_DOCUMENTS, registries=ROW_TABLE_REGISTRIES,
                           name=name, adopt=("docs/dec", "docs/wip.md"))
    (repo / "docs/lexicon.md").write_bytes(row_table_lexicon(ending))
    world.commit_all(repo, "the lexicon")
    adopted = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert adopted.code == 0, adopted.out
    keys = [row["path"] for report in adopted.json()["registries"] for row in report["adopted"]]
    assert keys == [f"docs/lexicon.md#{row.lower()}" for row in ROW_TABLE_ROWS], \
        f"the AC-78.b text-keyed file adopts five table rows, in file order: {keys}"
    return repo


def file_lines(data: bytes, first: int, last: int) -> bytes:
    """The bytes of the file's lines `first` to `last` (1-based), each with its line ending (CR LF, LF or CR)."""
    lines = re.findall(rb"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+\Z", data)
    return b"".join(lines[first - 1:last])
