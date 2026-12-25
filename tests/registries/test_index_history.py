"""A history question derives only what it asks, and the memos it reads close over all they read (ADR-3: the cold
judgement grows with the text written, not with the history's depth). Checked on every version of a small seeded history
of two file registries (tests/support/filehistory.py), the memoized reading against a direct one:

- a version's row table (`rows.read_rows`), read with the memos of heading readings and of heading segments as every
  earlier version left them, equals the table read with both memos empty;
- the keys a file held over its first-parent history, folded from the record of the previous version that changed it
  (`entries.keys_folded`), equal the union of every version's keys read directly, and each step reads one version;
- every version's every row's node facts, read through the record kept by the row's bytes (`row-facts`) as every
  earlier version left it, equal the row's facts read directly (`identity.node_facts`), and a row whose bytes an
  earlier version held is not read again; the record's key separates every input the facts read besides the bytes:
  the entry and the Row form's root level."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from support.filehistory import NAMES, NOTES, VERSIONS, file_history

from tessr.citations import identity
from tessr.citations.identity import CitationJudge
from tessr.config.config import registries_at
from tessr.documents import markdown, rows
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import entries
from tessr.registries.index import DerivedIndex


def tip(git: Git) -> str:
    """The commit of `HEAD`, by its id: no name resolves where git reads objects (ADR-29.2.5)."""
    return git.check("rev-parse", "HEAD").text.strip()


def file_registries(git: Git) -> list:
    """The two file registries, of heading rows and of a table, the history's configuration declares."""
    found = [registry for registry in (registries_at(git, tip(git)) or {}).values()
             if registry.is_file and registry.rows is not None]
    assert {registry.path for registry in found} == {NOTES, NAMES}
    return found


def versions(git: Git, path: str) -> list[str]:
    """Every blob `path` held on the history of `HEAD`, every parent's included, oldest first, once each."""
    out = git.check("log", "--reverse", "--format=", "--raw", "--no-renames", "--no-abbrev", "-z", tip(git), "--",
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


def test_every_versions_rows_read_through_the_memos_equal_their_direct_reading(world, monkeypatch):
    git = Git(file_history(world))
    checked = 0
    for registry in file_registries(git):
        blobs = versions(git, registry.path)
        assert len(blobs) > VERSIONS / 2, f"{registry.path}: {len(blobs)} version(s) on HEAD's history"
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


def test_the_keys_folded_over_every_first_parent_version_equal_their_union_read_directly(world, monkeypatch, tmp_path):
    git = Git(file_history(world))
    index = DerivedIndex(tmp_path, build="history-test", through=(git,))
    read_versions: list[bytes] = []
    real = entries.row_keys

    def counted(data, *inputs):
        read_versions.append(data)
        return real(data, *inputs)

    monkeypatch.setattr(entries, "row_keys", counted)

    def fold() -> None:
        cut = entries.history_digest(git)
        for registry in file_registries(git):
            out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                            "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", tip(git), "--",
                            registry.path).stdout
            changes = entries.changes_by_commit(out, registry.path)
            assert len(changes) > VERSIONS / 2, f"{registry.path}: {len(changes)} change(s) on HEAD's first-parent history"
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


def facts_value(found) -> dict:
    """`node_facts`' answer as a `node-facts` or `row-facts` record holds it."""
    return {"nodes": None if found is None else [[fact.address, fact.slot, fact.title, fact.body, fact.empty,
                                                  fact.masked, fact.line, fact.unlabelled, fact.rooted_body,
                                                  fact.rooted_line, fact.rooted_unlabelled] for fact in found]}


def test_every_versions_row_facts_read_through_their_record_equal_their_direct_reading(world, monkeypatch, tmp_path):
    git = Git(file_history(world))
    judge = SimpleNamespace(git=git, index=DerivedIndex(tmp_path, build="history-test", through=(git,)))
    direct_facts = identity.node_facts
    computed: list[str] = []

    def counted(git, data, entry_id, registry):
        computed.append(entry_id)
        return direct_facts(git, data, entry_id, registry)

    monkeypatch.setattr(identity, "node_facts", counted)

    def compare() -> tuple[int, int]:
        checked = held = 0
        for registry in file_registries(git):
            blobs = versions(git, registry.path)
            read = git.read_objects(blobs)
            seen: set[tuple[bytes, str]] = set()
            for blob in blobs:
                data = read[blob][1]
                for row in table_of(data, registry).rows:
                    piece = data[row.start:row.end]
                    computed.clear()
                    found = CitationJudge._computed_facts(judge, piece, row.key, registry)
                    expected = facts_value(direct_facts(git, piece, row.key, registry))
                    assert found == expected, (
                        f"{registry.path} at blob {blob}, row {row.key}: the facts read through the row-facts record "
                        f"differ from the row's direct reading:\n{found}\n!=\n{expected}")
                    again = (piece, row.key) in seen
                    assert computed == ([] if again else [row.key]), (
                        f"{registry.path} at blob {blob}, row {row.key}: read {len(computed)} time(s), where a row an "
                        f"earlier version held is read from its record and any other row once")
                    seen.add((piece, row.key))
                    checked += 1
                    held += again
        return checked, held

    checked, held = gitio.serve(compare)
    assert checked > held > 0, f"{checked} row(s) compared, {held} read from a record: nothing was shared"


def test_the_row_facts_record_separates_the_entry_and_the_root_level(world, tmp_path):
    """The same bytes read as another entry's row, or under a Row form of another root level, are no record's: each
    answer equals its direct reading."""
    git = Git(file_history(world))
    registry = next(registry for registry in file_registries(git) if registry.rows.on == "heading")
    judge = SimpleNamespace(git=git, index=DerivedIndex(tmp_path, build="history-test", through=(git,)))
    prefix = registry.prefix
    piece = f"## {prefix}-7 — a row\n\n### A section\n\nbody\n\n#### Deeper\n\ntext\n".encode("utf-8")
    deeper = replace(registry, rows=replace(registry.rows, level=registry.rows.level + 1))
    readings = [(f"{prefix}-7", registry), (f"{prefix}-8", registry), (f"{prefix}-7", deeper)]

    def read() -> list[tuple[dict, dict]]:
        return [(CitationJudge._computed_facts(judge, piece, entry, declared),
                 facts_value(identity.node_facts(git, piece, entry, declared))) for entry, declared in readings]

    answers = gitio.serve(read)
    for (entry, declared), (found, expected) in zip(readings, answers):
        assert found == expected, f"{entry} at root level {declared.rows.level}: {found} != {expected}"
    assert len({repr(expected) for _, expected in answers}) == len(readings), \
        f"the readings do not differ, so the test separates nothing: {answers}"
