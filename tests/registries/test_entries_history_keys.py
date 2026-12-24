"""AC-589, history read as keys (ADR-3.2): a walk of a file registry's history reads each version's row keys and
numbers by the reading and the key function `read_rows` builds its rows from, never the version's table. Checked on
every version of `docs/acceptance-criteria.md` on the first-parent history of `feae07a`: each version's keys and
numbers equal its full row table's; the `row-history`, `row-removals` and `final-removals` records the walks write are
byte-identical to those the same walks write reading each version's full table; and the walks write no `rows` record
of a version they read. The registry is the one `feae07a` declares, its configuration carried to the build's schema as
a bump carries it, the `schema` line alone (RUL-213.1): a build reads its own schema and no other, and the criterion is
about the file's history, never the schema of the commit it ends at.

The same is held on a small seeded history (tests/support/filehistory.py), of heading rows and of table rows, which no
document of this repository changes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.filehistory import VERSIONS, file_history
from support.world import REPO

from tessr.config.config import REGISTRIES_FILE, SCHEMA_VERSION, declared_registries, registries_at
from tessr.documents import rows
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import entries
from tessr.registries.index import DerivedIndex

COMMIT = "feae07a"
PATH = "docs/acceptance-criteria.md"
WALKS = ("row-history", "row-removals", "final-removals", "rows")


def registry_at(git: Git, commit: str):
    held = git.check("show", f"{commit}:{REGISTRIES_FILE}").stdout
    carried, lines = re.subn(rb"(?m)^schema = [0-9]+$", b"schema = %d" % SCHEMA_VERSION, held)
    assert lines == 1, f"{COMMIT}'s configuration states its schema on {lines} lines"
    declared = declared_registries(git, {REGISTRIES_FILE: carried})
    assert declared is not None, f"{COMMIT}'s configuration, carried to schema {SCHEMA_VERSION}, is refused"
    found = [registry for registry in declared.values() if registry.path == PATH]
    assert len(found) == 1, f"{COMMIT} declares {len(found)} registries at {PATH}"
    return found[0]


def first_parent_blobs(git: Git, tip: str, path: str = PATH) -> list[str]:
    out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw", "--no-renames",
                    "--no-abbrev", "-z", "--format=%x01%H", tip, "--", path).stdout
    return list(dict.fromkeys(blob for _, blob in entries.changes_by_commit(out, path) if blob is not None))


def records(directory: Path) -> dict[str, bytes]:
    """Every record of the walks' kinds, and of `rows`, the index under `directory` holds, by kind and file name."""
    return {f"{kind}/{path.name}": path.read_bytes() for kind in WALKS
            for path in sorted(directory.glob(f"**/{kind}/*.json"))}


def walked(git: Git, registry, tip: str, directory: Path) -> dict[str, bytes]:
    """The three walks of the file's history from a fresh index, and the records they write."""
    index = DerivedIndex(directory, build="history-keys", through=(git,))

    def walk() -> None:
        entries.keys_seen(git, registry, tip, index)
        entries._row_removals(git, registry, tip, index)
        entries._absences(git, registry, tip, index, None)

    gitio.serve(walk)
    return records(directory)


def differing_keys(git: Git, registry, blobs: list[str]) -> list[tuple[str, list]]:
    """Each version whose keys and numbers are not those of its full row table, with what differs."""
    data = gitio.serve(lambda: git.read_objects(blobs))
    inputs = (registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
    out = []
    for blob in blobs:
        keys = list(rows.row_keys(data[blob][1], *inputs))
        table = entries.table_keys(rows.read_rows(data[blob][1], *inputs))
        if keys != table:
            out.append((blob, sorted(set(keys) ^ set(table), key=repr)[:10]))
    return out


def walked_with_full_tables(git: Git, registry, tip: str, directory: Path, monkeypatch) -> dict[str, bytes]:
    """The walks' records, each version's keys taken from its full row table."""
    with monkeypatch.context() as patch:
        patch.setattr(entries, "row_keys",
                      lambda data, *inputs: tuple(entries.table_keys(rows.read_rows(data, *inputs))))
        return walked(git, registry, tip, directory)


@pytest.mark.parametrize("key", ["note", "name"])
def test_ac589_a_versions_keys_and_a_walks_records_are_those_full_row_tables_give(world, monkeypatch, tmp_path, key):
    """On heading rows, then on table rows. The two walks write the same records, and neither a `rows` record."""
    git = Git(file_history(world))
    tip = git.check("rev-parse", "HEAD").text.strip()
    registry = registries_at(git, tip)[key]
    blobs = first_parent_blobs(git, tip, registry.path)
    assert len(blobs) > VERSIONS / 2, f"{registry.path}: {len(blobs)} versions"
    assert differing_keys(git, registry, blobs) == []
    keyed = walked(git, registry, tip, tmp_path / "keys")
    assert {name.split("/")[0] for name in keyed} == {"row-history", "row-removals", "final-removals"}, sorted(keyed)
    assert keyed == walked_with_full_tables(git, registry, tip, tmp_path / "tables", monkeypatch)


@pytest.mark.reads_repository
def test_ac589_every_versions_keys_and_numbers_equal_those_of_its_full_row_table():
    git = Git(REPO)
    tip = git.check("rev-parse", COMMIT).text.strip()
    registry = registry_at(git, tip)
    blobs = first_parent_blobs(git, tip)
    assert len(blobs) > 100, f"{PATH} has {len(blobs)} versions on {COMMIT}'s first-parent history"
    data = gitio.serve(lambda: git.read_objects(blobs))
    differ = []
    for blob in blobs:
        inputs = (registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
        keys = rows.row_keys(data[blob][1], *inputs)
        table = entries.table_keys(rows.read_rows(data[blob][1], *inputs))
        if list(keys) != table:
            differ.append((blob, sorted(set(keys) ^ set(table))[:10]))
    assert not differ, f"{len(differ)} of {len(blobs)} versions' keys differ from their full tables', the first: {differ[0]}"


@pytest.mark.reads_repository
def test_ac589_the_walks_records_are_byte_identical_to_those_full_tables_give_and_no_rows_record_is_written(
        monkeypatch, tmp_path):
    git = Git(REPO)
    tip = git.check("rev-parse", COMMIT).text.strip()
    registry = registry_at(git, tip)
    keyed = walked(git, registry, tip, tmp_path / "keys")
    assert {name.split("/")[0] for name in keyed} == {"row-history", "row-removals", "final-removals"}, sorted(keyed)
    monkeypatch.setattr(entries, "row_keys",
                        lambda data, *inputs: tuple(entries.table_keys(rows.read_rows(data, *inputs))))
    tabled = walked(git, registry, tip, tmp_path / "tables")
    assert sorted(keyed) == sorted(tabled), (f"the walks wrote other records reading keys than reading tables: only "
                                            f"keys {sorted(set(keyed) - set(tabled))}, only tables "
                                            f"{sorted(set(tabled) - set(keyed))}")
    differ = [name for name in keyed if keyed[name] != tabled[name]]
    assert not differ, (f"{len(differ)} records differ, the first {differ[0]}:\nkeys:   {keyed[differ[0]][:1500]!r}\n"
                        f"tables: {tabled[differ[0]][:1500]!r}")
