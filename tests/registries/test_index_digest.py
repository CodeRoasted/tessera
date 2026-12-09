"""The Derived index hashes a file registry's bytes at most once per request: its row table is keyed by the file's
SHA-256, and a request reads the table once per Entry it reads, so hashing at each read put a check of an edit to a
1 MB file registry over AC-77's edit-time budget. Counted here in calls to `hashlib.sha256` on the file's bytes, never
in time: the count does not move with the machine.

Determinism: the corpus is the test's own bytes, in a local-mode repository for the check; no answer depends on a
clock."""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

import pytest

from support.world import local_repo_with
from tessr.config.config import FILE, make_registry
from tessr.documents.rows import RowForm
from tessr.foundation import gitio
from tessr.registries import index as index_module
from tessr.registries.index import RECENT_DIGESTS, DerivedIndex

ROWS = 40

REGISTRIES = """\
schema = 14

[project]
name = "jobs"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""


def jobs(note: str = "") -> str:
    return "# Jobs\n\n" + "\n".join(f"## JOB-{number} — Job {number}\n\nJob {number}{note}.\n\n### Steps\n\n"
                                    f"The steps of job {number}, after JOB-{number % ROWS + 1}.steps.\n"
                                    for number in range(1, ROWS + 1))


class Hashes:
    """Every `hashlib.sha256` call the Derived index makes, counted by the bytes it hashed."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch):
        self.calls: Counter[bytes] = Counter()
        real = hashlib.sha256

        def counted(data: bytes = b"", *rest, **options):
            self.calls[bytes(data)] += 1
            return real(data, *rest, **options)

        class Hashlib:
            sha256 = staticmethod(counted)

        monkeypatch.setattr(index_module, "hashlib", Hashlib)

    def of(self, data: bytes) -> int:
        return self.calls[data]

    def clear(self) -> None:
        self.calls.clear()


def registry():
    return make_registry("jobs", "JOB", "Jobs", 1, "docs/jobs.md", None, kind=FILE, rows=RowForm("heading", level=2))


def test_a_request_hashes_a_file_registrys_bytes_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Within one request, 50 row-table reads of one content, through the same object and through equal copies, hash
    it once; the next request hashes it once again, so nothing a request keeps outlives it; outside any request each
    read hashes. A request keeps the digests of its last `RECENT_DIGESTS` contents, the least recently asked dropped
    first."""
    hashes = Hashes(monkeypatch)
    index = DerivedIndex(tmp_path / "runtime")
    data, jobs_registry = jobs().encode("utf-8"), registry()

    def reads() -> list[int]:
        tables = [index.rows(data, jobs_registry) for _ in range(25)]
        tables += [index.rows(bytes(bytearray(data)), jobs_registry) for _ in range(25)]
        return sorted({len(table.rows) for table in tables})

    for request in (1, 2):
        hashes.clear()
        sizes = gitio.serve(reads)
        assert sizes == [ROWS], f"request {request}: every read answers the file's {ROWS} rows, answered {sizes}"
        assert hashes.of(data) == 1, (f"request {request}: 50 row-table reads of one {len(data)}-byte content hashed it "
                                      f"{hashes.of(data)} times, expected once per request")
    hashes.clear()
    assert reads() == [ROWS]
    assert hashes.of(data) == 50, f"outside a request every read hashes: {hashes.of(data)} of 50 reads hashed"

    others = [jobs(f", version {version}").encode("utf-8") for version in range(RECENT_DIGESTS)]

    def past_the_bound() -> None:
        for content in [data, *others[:-1], data, others[-1], data, others[0]]:
            index.rows(content, jobs_registry)

    hashes.clear()
    gitio.serve(past_the_bound)
    counts = [hashes.of(data)] + [hashes.of(other) for other in others]
    assert counts == [1, 2] + [1] * (RECENT_DIGESTS - 1), (
        f"a request keeps the digests of its last {RECENT_DIGESTS} contents asked for, the least recently asked "
        f"dropped first: the first content, asked again before and after a {RECENT_DIGESTS + 1}th content, is hashed "
        f"once, and the second, then the least recently asked, is dropped and hashed again; hashes by content, the "
        f"first then the others in order: {counts}")


def test_a_check_of_an_edited_file_registry_hashes_each_content_once(world, monkeypatch: pytest.MonkeyPatch):
    """`check --tree staged --changed` after an edit to one row of a file registry, served in process as the engine
    serves a read (`gitio.serve`), reads the row table once per Entry: each content of the file it reads, the
    committed and the staged, is hashed once."""
    from tessr.engine.service import Service

    repo = local_repo_with(world, {"docs/jobs.md": jobs()}, registries=REGISTRIES, name="digest-check")
    edited = jobs().replace("Job 7.\n", "Job 7, edited.\n")
    (repo / "docs/jobs.md").write_bytes(edited.encode("utf-8"))
    world.git(repo, "add", "docs/jobs.md")
    world.tessr(repo, "system", "engine", "stop")
    monkeypatch.chdir(repo)
    service = Service(repo)
    hashes = Hashes(monkeypatch)

    def check() -> dict:
        service.begin_operation()
        return service.check("staged", True, None)

    answers = []
    for run in (1, 2):
        hashes.clear()
        answers.append(gitio.serve(check))
        contents = {name: hashes.of(text.encode("utf-8")) for name, text in (("committed", jobs()), ("staged", edited))}
        assert contents["staged"] >= 1, f"run {run}: the check never read the staged file registry: {contents}"
        over = {name: count for name, count in contents.items() if count > 1}
        assert over == {}, (f"run {run}: a check hashes each content of the {ROWS}-row file registry at most once; "
                            f"hashed more: {over}; every content hashed more than once: "
                            f"{ {len(data): count for data, count in hashes.calls.items() if count > 1} }")
    assert answers[0]["errors"] == answers[1]["errors"], f"a warm check answers as the cold one: {answers}"
