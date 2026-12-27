"""File registries: AC-35, and AC-62 to AC-67. A registry contained in one markdown file, its
rows found by the mandatory declared row form: heading rows, and table rows keyed by a declared column."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.rows import FILE_REGISTRIES, GLOSSARY, file_repo
from support.world import local_repo_with, run_bounded, write_lf


DOCUMENT_ON_LEXICON = """
[registries.lexicon.document]
kind = "markdown"

[[registries.lexicon.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
"""


def errors_of(result) -> list[tuple[str, str]]:
    payload = result.json()
    assert "error" in payload, f"expected an error, got {payload}"
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    return [(err["code"], err["location"]) for err in errors]


def ledger_head(world, repo: Path, key: str) -> str:
    return world.git(repo, "rev-parse", f"refs/tessera/alloc/{key}")


def entries(world, repo: Path, key: str) -> list[list[str]]:
    text = world.ledger_file(repo, f"refs/tessera/alloc/{key}", "entries") or ""
    return [line.split("\t") for line in text.splitlines()]


def blob_of(world, repo: Path, data: bytes) -> str:
    return run_bounded(["git", "hash-object", "--stdin"], cwd=repo, env=world.env, input=data,
                       capture_output=True, check=True).stdout.decode().strip()


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(), "status": world.git(repo, "status", "--porcelain")}


def adopted(payload: dict) -> list[tuple[str, str]]:
    return [(row["id"], row["path"]) for report in payload["registries"] for row in report["adopted"]]


def resolved(world, repo: Path, address: str) -> tuple[str, str, list[int]] | tuple[str]:
    result = world.tessr(repo, "resolve", address, "--json")
    payload = result.json()
    if result.code != 0:
        return (payload["error"]["code"],)
    return payload["state"], payload["path"], payload["lines"]


AC62_CASES = [
    pytest.param(FILE_REGISTRIES.replace('[registries.wip.rows]\non = "heading"\nlevel = 2\n', ""),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.wip.rows"), id="S6-file-without-rows"),
    pytest.param(FILE_REGISTRIES + '\n[registries.dec.rows]\non = "heading"\nlevel = 2\n',
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.dec.rows"), id="S6-directory-with-rows"),
    pytest.param(FILE_REGISTRIES.replace('path = "docs/wip.md"\n', 'path = "docs/wip.md"\nfile_name = "{n}.md"\n'),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.wip.storage.file_name"), id="S5-file-name"),
    pytest.param(FILE_REGISTRIES.replace('column = "Term"', 'column = "Term"\nlevel = 2'),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.lexicon.rows.level"), id="S9-level-on-table"),
    pytest.param(FILE_REGISTRIES.replace('title_column = "Title"\n', ""),
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.roadmap.rows.title_column"),
                 id="S9-id-without-title-column"),
    pytest.param(FILE_REGISTRIES + DOCUMENT_ON_LEXICON,
                 ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.lexicon.document"), id="S9-document-on-table"),
    pytest.param(FILE_REGISTRIES.replace('level = 2\n', 'level = 2\nsyntax = "{id} {id}"\n'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.wip.rows.syntax"), id="schema-two-ids"),
    pytest.param(FILE_REGISTRIES.replace('kind = "file"\npath = "docs/wip.md"', 'kind = "rows"\npath = "docs/wip.md"'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.wip.storage.kind"), id="schema-kind-rows"),
]


@pytest.mark.parametrize("registries,expected", AC62_CASES)
def test_ac62_file_registry_configuration(world, registries, expected):
    repo = world.repo("repo")
    world.write_config(repo, registries, remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert (result.code, errors_of(result)) == (1, [expected]), result.out


def test_ac62_both_row_forms_validate(world):
    repo = world.repo("repo")
    world.write_config(repo, FILE_REGISTRIES, remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree")
    assert (result.code, result.out.strip()) == (0, "valid (worktree)"), result.err


ROADMAP_HEADINGS = """# Roadmap

Preamble text.

## RM-1 — A

Body A.

## Unnumbered B

Body B.

### Status

Green.
"""
HEADING_REGISTRIES = """\
schema = 15

[project]
name = "headings"

[registries.roadmap]
prefix = "RM"
title = "Roadmap"
counter_start = 1

[registries.roadmap.storage]
kind = "file"
path = "docs/roadmap.md"

[registries.roadmap.rows]
on = "heading"
level = 2
"""
def test_ac35_ac63_heading_rows(world):
    repo = file_repo(world, {"docs/roadmap.md": ROADMAP_HEADINGS}, HEADING_REGISTRIES)
    before = snapshot(world, repo)
    result = world.tessr(repo, "adopt", "docs/roadmap.md", "--json")
    assert result.code == 0, result.out
    assert adopted(result.json()) == [("RM-1", "docs/roadmap.md#RM-1"), ("RM-2", "docs/roadmap.md#unnumbered-b")]
    assert snapshot(world, repo) == before, "adoption changed a byte of the working tree or the index"
    data = ROADMAP_HEADINGS.encode()
    row_a = data[data.index(b"## RM-1"):data.index(b"Body A.\n") + len(b"Body A.\n")]
    row_b = data[data.index(b"## Unnumbered B"):]
    assert entries(world, repo, "roadmap") == [["1", "active", "#RM-1", blob_of(world, repo, row_a)],
                                               ["2", "active", "#unnumbered-b", blob_of(world, repo, row_b)]]
    assert resolved(world, repo, "RM-1") == ("bound", "docs/roadmap.md", [5, 7])
    assert resolved(world, repo, "RM-2.status") == ("bound", "docs/roadmap.md", [13, 15])
    assert resolved(world, repo, "RM-2") == ("bound", "docs/roadmap.md", [9, 15])
    reordered = "# Roadmap\n\nPreamble text.\n\n" + row_b.decode() + "\n" + row_a.decode()
    write_lf(repo / "docs/roadmap.md", reordered)
    world.commit_all(repo, "reorder the rows")
    assert resolved(world, repo, "RM-1")[:2] == ("bound", "docs/roadmap.md")
    assert resolved(world, repo, "RM-2.status")[:2] == ("bound", "docs/roadmap.md")
    minted = world.tessr(repo, "mint", "roadmap", "Ship the index", "--json")
    assert minted.code == 0, minted.out
    assert minted.json()["id"] == "RM-3" and minted.json()["path"] == "docs/roadmap.md"
    assert (repo / "docs/roadmap.md").read_bytes() == reordered.encode() + "\n## RM-3 — Ship the index\n".encode()
    assert entries(world, repo, "roadmap")[2] == ["3", "active", "#RM-3",
                                                  blob_of(world, repo, "## RM-3 — Ship the index\n".encode())]
    assert resolved(world, repo, "RM-3")[:2] == ("bound", "docs/roadmap.md")


REFERENCE_ROWS = """\
# Roadmap

## [Later][l]

### [x][l]

Body.

## RM-1 — A

Body A.

[l]: https://example.com/url
"""


def test_ac63_a_row_is_read_as_its_own_bytes(world):
    """(Ruled after items 1-2.) A link reference definition outside a heading row does not apply inside it:
    the row key and the subsection's slug are those of the literal text, editing the definition changes no
    key, address or state, and moving it inside the row changes both."""
    from tessr.foundation.slug import slug

    key, section = slug("[Later][l]"), slug("[x][l]")
    repo = file_repo(world, {"docs/roadmap.md": REFERENCE_ROWS}, HEADING_REGISTRIES)
    result = world.tessr(repo, "adopt", "docs/roadmap.md", "--json")
    assert result.code == 0, result.out
    assert adopted(result.json()) == [("RM-1", "docs/roadmap.md#RM-1"), ("RM-2", f"docs/roadmap.md#{key}")], \
        f"expected the literal key {key!r}: {result.out}"
    assert resolved(world, repo, f"RM-2.{section}") == ("bound", "docs/roadmap.md", [5, 7])
    edited = REFERENCE_ROWS.replace("[l]: https://example.com/url", "[l]: https://example.com/elsewhere")
    write_lf(repo / "docs/roadmap.md", edited)
    assert resolved(world, repo, "RM-2") == ("bound", "docs/roadmap.md", [3, 7])
    assert resolved(world, repo, f"RM-2.{section}") == ("bound", "docs/roadmap.md", [5, 7])
    checked = world.tessr(repo, "check", "--json")
    assert checked.code == 0, checked.out
    moved = REFERENCE_ROWS.replace("\n[l]: https://example.com/url\n", "").replace(
        "Body.\n", "Body.\n\n[l]: https://example.com/url\n", 1)
    write_lf(repo / "docs/roadmap.md", moved)
    assert resolved(world, repo, "RM-2") == ("E-ENTRY-UNBOUND",), "the defined row key must change inside the row"
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    codes = [error["code"] for error in checked.json()["errors"]]
    assert "E-ENTRY-UNBOUND" in codes, f"moving the definition inside the row must unbind RM-2: {checked.out}"


def test_ac63_declared_level_and_syntax(world):
    registries = HEADING_REGISTRIES.replace("level = 2", 'level = 3\nsyntax = "{id}: {title}"')
    text = "# Roadmap\n\n### RM-1: A\n\nBody.\n"
    repo = file_repo(world, {"docs/roadmap.md": text}, registries)
    assert world.tessr(repo, "adopt", "docs/roadmap.md").code == 0
    minted = world.tessr(repo, "mint", "roadmap", "Next", "--json")
    assert minted.code == 0 and minted.json()["id"] == "RM-2", minted.out
    assert (repo / "docs/roadmap.md").read_text("utf-8") == text + "\n### RM-2: Next\n"


def test_ac63_mint_creates_an_absent_heading_file(world):
    repo = file_repo(world, None, HEADING_REGISTRIES)
    minted = world.tessr(repo, "mint", "roadmap", "First", "--json")
    assert minted.code == 0, minted.out
    assert (repo / "docs/roadmap.md").read_text("utf-8") == "## RM-1 — First\n"


ROADMAP_TABLE = """# Roadmap

| Id | Title | Status |
|---|---|---|
| RM-1 | First | open |
| RM-2 | Second | done |
| Later | Someday | open |
"""


def test_ac64_table_rows_keyed_by_id(world):
    from tessr.documents.rows import RowForm, read_rows
    repo = file_repo(world, {"docs/roadmap.md": ROADMAP_TABLE})
    before = snapshot(world, repo)
    result = world.tessr(repo, "adopt", "docs/roadmap.md", "--json")
    assert result.code == 0, result.out
    assert adopted(result.json()) == [("RM-1", "docs/roadmap.md#RM-1"), ("RM-2", "docs/roadmap.md#RM-2"),
                                      ("RM-3", "docs/roadmap.md#later")]
    assert snapshot(world, repo) == before, "adoption changed a byte of the working tree or the index"
    assert [row[2] for row in entries(world, repo, "roadmap")] == ["#RM-1", "#RM-2", "#later"]
    assert entries(world, repo, "roadmap")[0][3] == blob_of(world, repo, b"| RM-1 | First | open |\n")
    assert resolved(world, repo, "RM-3") == ("bound", "docs/roadmap.md", [7, 7])
    assert resolved(world, repo, "RM-1.status") == ("E-RESOLVE-SECTION",), "a table row holds no address inside"
    minted = world.tessr(repo, "mint", "roadmap", "Third", "--json")
    assert minted.code == 0 and minted.json()["id"] == "RM-4", minted.out
    assert (repo / "docs/roadmap.md").read_text("utf-8") == ROADMAP_TABLE + "| RM-4 | Third |  |\n"
    piped = world.tessr(repo, "mint", "roadmap", "Read | write", "--json")
    assert piped.code == 0, piped.out
    assert (repo / "docs/roadmap.md").read_text("utf-8").endswith("| RM-4 | Third |  |\n| RM-5 | Read \\| write |  |\n")
    form = RowForm("table", column="Id", key="id", title_column="Title")
    table = read_rows((repo / "docs/roadmap.md").read_bytes(), form, "RM", ["DEC", "LEX", "WIP"], "ascii")
    assert table.find("RM-5").title == "Read | write", table.find("RM-5")
    assert entries(world, repo, "roadmap")[4][3] == blob_of(world, repo, b"| RM-5 | Read \\| write |  |\n")


@pytest.mark.parametrize("title, end", [("First", ("bound", "docs/roadmap.md", [5, 5])),
                                        ("Collides", ("E-RESOLVE-PENDING",))], ids=["its-title", "another-title"])
def test_ac64_a_mint_meets_a_row_that_carries_the_next_id_and_has_not_landed(world, title, end):
    """No number landed above the counter, so nothing stops the grant: the working tree's row holds the id it wins. The
    number is that row's where the row has the title it was given under, and a second document's under any other
    (ADR-5.2)."""
    repo = file_repo(world)
    (repo / "docs/roadmap.md").write_bytes(ROADMAP_TABLE.encode("utf-8"))
    collision = world.tessr(repo, "mint", "roadmap", title, "--json")
    assert (collision.code, errors_of(collision)) == (1, [("E-MINT-EXISTS", "docs/roadmap.md#RM-1")]), \
        "an unadopted row already carries the next id; the number stays owned"
    assert (repo / "docs/roadmap.md").read_text("utf-8") == ROADMAP_TABLE, "nothing is written"
    assert resolved(world, repo, "RM-1") == end, \
        "the owned number's locator is the row that carries it, as a directory mint's is the existing file"


def test_ac64_mint_inserts_after_the_last_row_of_the_last_row_table(world):
    text = ROADMAP_TABLE + "\nTrailing prose.\n"
    repo = file_repo(world, {"docs/roadmap.md": text})
    collision = world.tessr(repo, "mint", "roadmap", "Collides", "--json")
    assert (collision.code, errors_of(collision)) == (1, [("E-ALLOC-LANDED", "refs/tessera/alloc/roadmap")]), \
        "rows landed above the counter stop the grant until they are adopted (ADR-2.2)"
    assert (repo / "docs/roadmap.md").read_text("utf-8") == text, "nothing is written"
    assert world.ledger_file(repo, "refs/tessera/alloc/roadmap", "counter") == "0\n", "nothing is given"
    adoption = world.tessr(repo, "adopt", "docs/roadmap.md", "--json")
    assert adopted(adoption.json()) == [
        ("RM-1", "docs/roadmap.md#RM-1"), ("RM-2", "docs/roadmap.md#RM-2"), ("RM-3", "docs/roadmap.md#later")]
    minted = world.tessr(repo, "mint", "roadmap", "Inserted", "--json")
    assert minted.code == 0 and minted.json()["id"] == "RM-4", minted.out
    assert (repo / "docs/roadmap.md").read_text("utf-8") == text.replace(
        "| Later | Someday | open |\n", "| Later | Someday | open |\n| RM-4 | Inserted |  |\n")



def test_ac65_a_glossary_by_declaration_alone(world):
    from tessr.documents.rows import RowForm, read_rows
    data = (GLOSSARY / "glossary.md").read_bytes()
    repo = file_repo(world, {"docs/lexicon.md": data.decode("utf-8")})
    before = snapshot(world, repo)
    result = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert result.code == 0, result.out
    assert snapshot(world, repo) == before, "adoption changed a byte of the working tree or the index"
    ids = {path.split("#", 1)[1]: entry_id for entry_id, path in adopted(result.json())}
    table = read_rows(data, RowForm("table", column="Term", key="text"), "LEX", ["DEC", "RM", "WIP"], "ascii")
    assert table.errors == () and table.duplicates == (), (table.errors, table.duplicates)
    rendered = "".join(f"{ids[row.key]}\t{row.key}\t{row.line}-{row.last_line}\t{row.title}\n" for row in table.rows)
    golden = (GLOSSARY / "rows.tsv").read_text("utf-8")
    assert rendered == golden, f"row table differs from the golden:\n{rendered}"
    assert [entry_id for entry_id, _ in adopted(result.json())] == [f"LEX-{n}" for n in range(1, len(table.rows) + 1)], \
        "ids are assigned in file order"


@pytest.mark.parametrize("path,text,location", [
    ("docs/wip.md", "# WIP\n\n## First\n\nBody.\n\n# Stray title\n\n## Second\n", "docs/wip.md:7:3"),
    ("docs/wip.md", "# WIP\n\n## WIP-1 — Ours\n\n## DEC-3 — Theirs\n", "docs/wip.md:5:4"),
    ("docs/roadmap.md", "| Id | Title |\n|---|---|\n| RM-1 | A |\n| DEC-2 | Theirs |\n", "docs/roadmap.md:4:3"),
    ("docs/lexicon.md", "| Term | Meaning |\n|---|---|\n| Ledger | history |\n|  | no term |\n", "docs/lexicon.md:4:2"),
], ids=["lower-heading", "other-prefix-heading", "other-prefix-cell", "empty-key-cell"])
def test_ac66_row_refusals(world, path, text, location):
    repo = file_repo(world, {path: text})
    key = {"docs/wip.md": "wip", "docs/roadmap.md": "roadmap", "docs/lexicon.md": "lexicon"}[path]
    head = ledger_head(world, repo, key)
    result = world.tessr(repo, "adopt", path, "--json")
    assert (result.code, errors_of(result)) == (1, [("E-FORM-ROWS", location)]), result.out
    assert ledger_head(world, repo, key) == head
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert judged.code == 1 and ("E-FORM-ROWS", location) in [(error["code"], error["location"])
                                                              for error in judged.json()["errors"]], judged.out


def test_ac66_duplicate_keys_refuse_adoption(world):
    text = "| Term | Meaning |\n|---|---|\n| Ledger | one |\n| Engine | two |\n| **Ledger** | again |\n"
    repo = file_repo(world, {"docs/lexicon.md": text})
    head = ledger_head(world, repo, "lexicon")
    result = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert (result.code, errors_of(result)) == (1, [("E-ADOPT-DUPLICATE", "docs/lexicon.md:3:3"),
                                                    ("E-ADOPT-DUPLICATE", "docs/lexicon.md:5:3")]), result.out
    assert ledger_head(world, repo, "lexicon") == head
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    rows_errors = [(error["code"], error["location"]) for error in judged.json()["errors"] if error["code"] == "E-FORM-ROWS"]
    assert rows_errors == [("E-FORM-ROWS", "docs/lexicon.md:5:3")], judged.out


@pytest.mark.parametrize("text", [None, "# Roadmap\n\nNo table yet.\n", "| Other | Title |\n|---|---|\n| x | y |\n"],
                         ids=["no-file", "no-table", "no-row-table"])
def test_ac67_mint_without_a_row_table(world, text):
    repo = file_repo(world, {"docs/roadmap.md": text} if text is not None else None)
    head = ledger_head(world, repo, "roadmap")
    result = world.tessr(repo, "mint", "roadmap", "Refused", "--json")
    assert (result.code, errors_of(result)) == (1, [("E-MINT-NO-TABLE", "docs/roadmap.md")]), result.out
    assert ledger_head(world, repo, "roadmap") == head, "a refused mint allocated a number"


# -- states, relink, convergence and provisional rows (UGD-9) -----------------------------

WIP_ROWS = "# Work in progress\n\n## Alpha\n\nFirst.\n\n## Beta\n\nSecond.\n"


def test_row_states_pending_unbound_and_relink(world):
    repo = file_repo(world, {"docs/wip.md": WIP_ROWS})
    result = world.tessr(repo, "adopt", "docs/wip.md", "--json")
    assert adopted(result.json()) == [("WIP-1", "docs/wip.md#alpha"), ("WIP-2", "docs/wip.md#beta")], result.out
    world.git(repo, "checkout", "-q", "-b", "feature")
    minted = world.tessr(repo, "mint", "wip", "Gamma", "--json").json()
    world.commit_all(repo, "a row minted on a feature branch")
    world.git(repo, "checkout", "-q", "main")
    assert resolved(world, repo, minted["id"]) == ("E-RESOLVE-PENDING",), "a row never in this tree's history is pending"
    write_lf(repo / "docs/wip.md", WIP_ROWS.replace("## Beta", "## Beta renamed"))
    world.commit_all(repo, "rename the Beta row")
    assert resolved(world, repo, "WIP-2") == ("E-ENTRY-UNBOUND",), "a renamed unnumbered row is unbound"
    plan = world.tessr(repo, "adopt", "docs/wip.md", "--plan", "--json").json()
    assert adopted(plan) == [("WIP-4", "docs/wip.md#beta-renamed")], "and the renamed row is unregistered"
    refused = world.tessr(repo, "relink", "WIP-2", "docs/wip.md#alpha", "--json")
    assert errors_of(refused) == [("E-RELINK-TARGET", "docs/wip.md#alpha")], refused.out
    relinked = world.tessr(repo, "relink", "WIP-2", "docs/wip.md#beta-renamed", "--json")
    assert relinked.code == 0, relinked.out
    assert resolved(world, repo, "WIP-2") == ("relinked", "docs/wip.md", [7, 9])
    write_lf(repo / "docs/wip.md", "# Work in progress\n\n## Beta renamed\n\nSecond.\n")
    world.commit_all(repo, "remove the Alpha row")
    assert resolved(world, repo, "WIP-1") == ("E-ENTRY-UNBOUND",), "a removed row whose key existed is unbound"


def test_convergence_adopts_numbered_rows_when_it_creates_a_ledger(world):
    text = "# WIP\n\n## WIP-2 — Two\n\n## Unnumbered\n\n## WIP-1 — One\n"
    repo = local_repo_with(world, {"docs/wip.md": text}, registries=FILE_REGISTRIES)
    assert [row[:3] for row in entries(world, repo, "wip")] == [["1", "active", "#WIP-1"], ["2", "active", "#WIP-2"]]
    assert world.ledger_file(repo, "refs/tessera/alloc/wip", "counter") == "2\n"


def test_provisional_rows_and_sync(world):
    """A row keyed by id carries its Provisional id; a row keyed by text carries none, so its draft is the `adopt`
    line `mint --provisional` appends to the moves file. Sync grants each Registry in key order."""
    lexicon = "# Lexicon\n\n| Term | Meaning |\n|---|---|\n"
    roadmap = "# Roadmap\n\n| Id | Title |\n|---|---|\n"
    remote = world.seeded_remote(FILE_REGISTRIES, {"docs/lexicon.md": lexicon, "docs/roadmap.md": roadmap})
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    offline = remote.with_name("away.git")
    remote.rename(offline)
    drafts = {}
    for registry, title in [("wip", "Draft W"), ("lexicon", "Ledger"), ("roadmap", "Draft R")]:
        result = world.tessr(clone, "mint", registry, title, "--provisional", "--json")
        assert result.code == 0, result.out
        drafts[registry] = result.json()["id"]
    clone6 = (clone / ".git/tessera/clone-id").read_text("utf-8")[:6]
    assert drafts == {"wip": f"WIP-draft-{clone6}-1", "lexicon": f"LEX-draft-{clone6}-2",
                      "roadmap": f"RM-draft-{clone6}-3"}, \
        "a text-keyed draft takes a Provisional id, its draft line's (ADR-34.2.9), and its k"
    assert (clone / "docs/wip.md").read_text("utf-8") == f"## {drafts['wip']} — Draft W\n"
    assert (clone / "docs/lexicon.md").read_text("utf-8") == lexicon + "| Ledger |  |\n"
    assert (clone / "docs/roadmap.md").read_text("utf-8") == roadmap + f"| {drafts['roadmap']} | Draft R |\n"
    assert (clone / ".tessera/moves").read_text("utf-8") == f"draft\t{drafts['lexicon']}\tdocs/lexicon.md#ledger\n"
    offline.rename(remote)
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [(m["id"], m["path"]) for m in synced.json()["mappings"]] == [
        ("LEX-1", "docs/lexicon.md"), ("RM-1", "docs/roadmap.md"), ("WIP-1", "docs/wip.md")], synced.out
    assert (clone / "docs/wip.md").read_text("utf-8") == "## WIP-1 — Draft W\n"
    assert (clone / "docs/lexicon.md").read_text("utf-8") == lexicon + "| Ledger |  |\n"
    assert (clone / "docs/roadmap.md").read_text("utf-8") == roadmap + "| RM-1 | Draft R |\n"
    for key, locator, row in [("wip", "#WIP-1", b"## WIP-1 \xe2\x80\x94 Draft W\n"), ("lexicon", "#ledger", b"| Ledger |  |\n"),
                              ("roadmap", "#RM-1", b"| RM-1 | Draft R |\n")]:
        assert entries(world, remote, key) == [["1", "active", locator, blob_of(world, clone, row)]], key
    for address in ("WIP-1", "LEX-1", "RM-1"):
        assert resolved(world, clone, address)[0] == "bound", address
