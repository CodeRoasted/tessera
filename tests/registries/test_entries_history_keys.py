"""AC-589, history read as keys (ADR-3.2): a walk of a file registry's history reads each version's row keys and
numbers by the reading and the key function `read_rows` builds its rows from, never the version's table. Checked on a
small seeded history (tests/support/filehistory.py), of heading rows and of table rows: each version's keys and numbers
equal its full row table's; the `row-history`, `row-removals` and `final-removals` records the walks write are
byte-identical to those the same walks write reading each version's full table; and the walks write no `rows` record of
a version they read, so that the first `brief` leaves fewer of them than there are versions."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from support.filehistory import NOTES, VERSIONS, file_history
from support.world import index_root

from tessr.config.config import registries_at
from tessr.documents import rows
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import entries
from tessr.registries.index import DerivedIndex

WALKS = ("row-history", "row-removals", "final-removals", "rows")


def first_parent_blobs(git: Git, tip: str, path: str) -> list[str]:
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


def test_ac589_the_first_brief_leaves_fewer_row_tables_of_a_file_than_it_has_versions(world):
    repo = file_history(world)
    world.git(repo, "reset", "-q", "--hard")
    converged = world.tessr(repo, "setup", "converge", "--new-ledger", "note", "--new-ledger", "name")
    assert converged.code == 0, converged.err
    git = Git(repo)
    tip = git.check("rev-parse", "HEAD").text.strip()
    declared = registries_at(git, tip)
    heading = re.search(r"^## NOTE-([1-9][0-9]?) ", (repo / NOTES).read_text("utf-8"), re.M)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    shutil.rmtree(index_root(repo))
    briefed = world.tessr(repo, "brief", f"NOTE-{heading[1]}")
    assert briefed.code == 0, briefed.err
    tables = [json.loads(path.read_bytes())["key"]["prefix"] for path in index_root(repo).glob("**/rows/*.json")]
    for key in ("note", "name"):
        versions = first_parent_blobs(git, tip, declared[key].path)
        assert 0 < tables.count(declared[key].prefix) < len(versions), (key, sorted(tables), len(versions))
