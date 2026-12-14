"""A history question derives only what it asks, and the memos it reads close over all they read (ADR-3: the cold
judgement grows with the text written, not with the history's depth). Checked on every historical version of this
repository's file registries, the memoized reading against a direct one:

- a version's row table (`rows.read_rows`), read with the memos of heading readings and of heading segments as every
  earlier version left them, equals the table read with both memos empty;
- the keys a file held over its first-parent history, folded from the record of the previous version that changed it
  (`entries.keys_folded`), equal the union of every version's keys read directly, and each step reads one version."""

from __future__ import annotations

import pytest

from support.world import REPO

from tessr.config.config import registries_at
from tessr.documents import markdown, rows
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import entries
from tessr.registries.index import DerivedIndex

pytestmark = pytest.mark.reads_repository


def file_registries(git: Git) -> list:
    """The file registries with heading or table rows this repository's configuration declares at `HEAD`."""
    found = [registry for registry in (registries_at(git, git.check("rev-parse", "HEAD").text.strip()) or {}).values()
             if registry.is_file and registry.rows is not None]
    assert found, "this repository declares no file registry at HEAD"
    return found


def versions(git: Git, path: str) -> list[str]:
    """Every blob `path` held on the history of `HEAD`, every parent's included, oldest first, once each."""
    out = git.check("log", "--reverse", "--format=", "--raw", "--no-renames", "--no-abbrev", "-z", "HEAD", "--",
                    path).stdout
    tokens = out.split(b"\0")
    blobs: dict[str, None] = {}
    for at, token in enumerate(tokens):
        meta = token.lstrip(b"\n")
        if meta.startswith(b":") and at + 1 < len(tokens):
            _, new_mode, _, new_blob, status = meta[1:].decode("ascii").split()[:5]
            if status in ("A", "M", "T") and new_mode.startswith("100"):
                blobs.setdefault(new_blob)
    return list(blobs)


def table_of(data: bytes, registry) -> rows.RowTable:
    return rows.read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)


def direct(data: bytes, registry, monkeypatch) -> rows.RowTable:
    """The row table read with the memos of heading readings and of heading segments empty: a function of `data` and
    of the declaration alone."""
    with monkeypatch.context() as patch:
        patch.setattr(rows, "_HEADING_READS", rows._HeadingReads())
        patch.setattr(markdown, "_SEGMENTS", markdown._Segments())
        return table_of(data, registry)


def test_every_versions_rows_read_through_the_memos_equal_their_direct_reading(monkeypatch):
    git = Git(REPO)
    checked = 0
    for registry in file_registries(git):
        blobs = versions(git, registry.path)
        assert len(blobs) > 1, f"{registry.path}: {len(blobs)} version(s) on HEAD's history, so nothing is compared"
        read = gitio.serve(lambda: git.read_objects(blobs))
        memoized = {blob: table_of(read[blob][1], registry) for blob in blobs}
        for blob in blobs:
            reference = direct(read[blob][1], registry, monkeypatch)
            table = memoized[blob]
            assert table == reference, (
                f"{registry.path} at blob {blob}: its row table read through the memos differs from its direct "
                f"reading; first differing row: "
                f"{next(((a, b) for a, b in zip(table.rows, reference.rows) if a != b), None)}; errors "
                f"{table.errors} against {reference.errors}")
            checked += 1
    assert checked > 0


def test_the_keys_folded_over_every_first_parent_version_equal_their_union_read_directly(monkeypatch, tmp_path):
    git = Git(REPO)
    index = DerivedIndex(tmp_path, build="history-test")
    read_versions: list[str] = []
    real = DerivedIndex.rows

    def counted(self, data, registry):
        read_versions.append(registry.path)
        return real(self, data, registry)

    monkeypatch.setattr(DerivedIndex, "rows", counted)

    def fold() -> None:
        cut = entries.history_digest(git)
        for registry in file_registries(git):
            out = git.check("--no-replace-objects", "log", "--first-parent", "--diff-merges=first-parent", "--root",
                            "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", "HEAD", "--",
                            registry.path).stdout
            changes = entries.changes_by_commit(out, registry.path)
            assert len(changes) > 1, f"{registry.path}: {len(changes)} change(s) on HEAD's first-parent history"
            blobs = [blob for _, blob in changes if blob is not None]
            data = dict(zip(blobs, (found[1] for found in map(git.read_objects(blobs).get, blobs))))
            union: set[str] = set()
            for at in range(len(changes) - 1, -1, -1):
                commit, blob = changes[at]
                if blob is not None:
                    union.update(direct(data[blob], registry, monkeypatch).keys())
                read_versions.clear()
                folded = entries.keys_folded(git, registry, changes[at:], cut, index)
                assert folded == sorted(union), (
                    f"{registry.path} at {commit}: the keys folded from the previous version's record differ from the "
                    f"union of every version's keys read directly; only folded: {sorted(set(folded) - union)}; only "
                    f"read directly: {sorted(union - set(folded))}")
                assert len(read_versions) == (blob is not None), (
                    f"{registry.path} at {commit}: the fold read {len(read_versions)} version(s), where it reads the "
                    f"one this commit left, {blob}, and folds the record of the commit before it")

    gitio.serve(fold)
