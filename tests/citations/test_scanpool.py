"""The scan pool (ADR-3.2): the cold Citation scan divided among worker processes, the engine alone writing the
records. On a fixture of 200 Markdown files citing by Address and by name, the table, the brief and the check, and
every `citations` and `scope` record the scan writes, are byte-identical with the pool at 1 worker, at 2 and at one per
CPU. A worker killed during the scan fails the table `E-ENGINE-INTERNAL`, naming the files whose records were written,
never a table missing a file, and the next table scans the rest. Two tables built at once over a cold index scan each
file once: the second joins the first's scan in flight. The session's cold row keys and address tables, derived in
the pool, are byte-identical to the records a brief derives on its own thread, at every pool size, and no version
of the history is recorded as a row table."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

import pytest

from support.brief import brief_repo, keyed_repo
from support.world import removed
from tessr.citations import scanpool
from tessr.citations.identity import cpus
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.registries.index import INDEX_DIR, DerivedIndex, InFlight, canonical_json

FILES = 200
RECORDS = ("citations", "scope")


def cited(number: int) -> str:
    """A note citing by Address (DEC-1, LEX-3) and by name (the Ledger, the Engine), its bytes its own."""
    return (f"# Note {number}\n\nNote {number} follows DEC-1 and, for its format, LEX-3.\n\n"
            f"The Ledger keeps row {number}; the Engine writes it.\n\n- See [DEC-2](../dec/DEC-2.md) too.\n")


def fixture(world) -> Path:
    """The brief fixture with `FILES` notes more, committed."""
    repo = brief_repo(world, "pooled")
    for number in range(FILES):
        path = repo / "notes" / f"note-{number:03}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(cited(number).encode("utf-8"))
    world.commit_all(repo, f"{FILES} notes citing by Address and by name")
    return repo


def cold(repo: Path) -> None:
    removed(repo / ".git/tessera" / INDEX_DIR)


def service_at(repo: Path, workers: int):
    """A service over `repo`, its scan pool sized `workers` once the service sized it as the engine does."""
    from tessr.engine.service import Service

    service = Service(repo)
    scanpool.POOL.size(workers)
    return service


def table_of(service) -> str:
    """The working tree's citation table, every list it assembles, one line each."""
    from tessr.citations.citations import citation_table
    from tessr.registries.trees import WorktreeTree

    def built():
        state = service.desired()
        tree = WorktreeTree(service.git, "worktree", service.git.resolve("HEAD"))
        return citation_table(service.git, tree, state, service.index, service._judge(state, service._view(state), tree))

    table = gitio.serve(built)
    lines = [f"citation {c.path} {c.line} {c.start} {c.end} {c.address}" for c in table.citations]
    lines += [f"padded {c.path} {c.line} {c.start} {c.end} {c.address}" for c in table.padded]
    lines += [f"link {link}" for link in table.links]
    lines += [f"declared {c.path} {c.line} {c.address}" for c in table.declarations]
    lines += [f"body {path} {line}" for path, line in sorted(table.body.items())]
    lines += [f"git line {path} {line} {number}" for (path, line), number in sorted(table.git_line.items())]
    return "\n".join(lines)


def records(repo: Path) -> dict[str, bytes]:
    """Every `citations` and `scope` record file of the index, by kind and file name."""
    return {f"{kind}/{path.name}": path.read_bytes() for kind in RECORDS
            for path in sorted((repo / ".git/tessera" / INDEX_DIR).glob(f"*/{kind}/*.json"))}


def answers(repo: Path, workers: int) -> dict[str, object]:
    """From a cold index, with the pool at `workers`: the table, the brief of LEX-3, the check, and the records."""
    cold(repo)
    service = service_at(repo, workers)
    table = table_of(service)
    cold(repo)
    service = service_at(repo, workers)
    brief = canonical_json(gitio.serve(lambda: service.brief("LEX-3", "HEAD")))
    cold(repo)
    service = service_at(repo, workers)
    check = canonical_json(gitio.serve(lambda: service.check("HEAD", False, None)))
    return {"table": table, "brief": brief, "check": check, "records": records(repo)}


def test_ac589_the_table_brief_check_and_records_are_byte_identical_at_1_2_and_one_worker_per_cpu(world):
    repo = fixture(world)
    counts = sorted({1, 2, cpus()})
    found = {workers: answers(repo, workers) for workers in counts}
    first = found[counts[0]]
    assert first["table"].count("citation notes/") >= 2 * FILES, first["table"][:2000]
    assert sum(name.startswith("citations/") for name in first["records"]) >= FILES, sorted(first["records"])[:5]
    for workers in counts[1:]:
        for part in ("table", "brief", "check"):
            assert found[workers][part] == first[part], (
                f"the {part} with {workers} workers differs from the one with {counts[0]}:\n"
                f"{counts[0]}: {str(first[part])[:3000]}\n{workers}: {str(found[workers][part])[:3000]}")
        other = found[workers]["records"]
        assert sorted(other) == sorted(first["records"]), (
            f"{workers} workers wrote other records than {counts[0]}: "
            f"only at {workers}: {sorted(set(other) - set(first['records']))[:10]}, "
            f"only at {counts[0]}: {sorted(set(first['records']) - set(other))[:10]}")
        differ = [name for name in other if other[name] != first["records"][name]]
        assert not differ, (f"{len(differ)} records differ between {counts[0]} and {workers} workers, the first "
                            f"{differ[0]}:\n{first['records'][differ[0]][:1500]!r}\n{other[differ[0]][:1500]!r}")


def test_ac589_a_worker_killed_during_the_scan_fails_the_table_naming_what_was_scanned_and_the_next_scans_the_rest(
        world, monkeypatch):
    repo = fixture(world)
    cold(repo)
    expected = table_of(service_at(repo, 2))
    reference = records(repo)
    cold(repo)
    service = service_at(repo, 2)
    scan = scanpool.ScanPool.scan
    killed: list[int] = []

    def killing(self, inputs, jobs, between=None):
        for path, result in scan(self, inputs, jobs, between):
            if not killed:
                workers = list(self._executor._processes.values())
                killed.extend(worker.pid for worker in workers)
                for worker in workers:
                    worker.kill()
            yield path, result

    with monkeypatch.context() as patch:
        patch.setattr(scanpool.ScanPool, "scan", killing)
        with pytest.raises(TesseraError) as refused:
            table_of(service)
    assert killed, "the scan never yielded a record, so no worker was killed"
    error = refused.value.diagnostics[0]
    assert error.code == "E-ENGINE-INTERNAL", error.render()
    assert error.message == "a worker of the scan pool exited during the scan", error.render()
    written = sorted(name for name in records(repo) if name.startswith("citations/"))
    scanned = int(error.found.split(" of ", 1)[0])
    assert 1 <= scanned < FILES, error.found
    assert len(written) >= scanned, (written, error.found)
    for name in records(repo):
        assert records(repo)[name] == reference[name], f"the record {name} written before the loss differs"
    assert table_of(service) == expected, "the table after the loss differs from the one never interrupted"
    assert records(repo) == reference, "the records after the loss differ from the ones never interrupted"


def test_two_tables_built_at_once_over_a_cold_index_scan_each_file_once(world, monkeypatch):
    repo = fixture(world)
    cold(repo)
    service = service_at(repo, 2)
    writes: Counter = Counter()
    put = DerivedIndex.put
    lock = threading.Lock()

    def counted(self, kind, key, value, decoded=None):
        if kind == "citations":
            with lock:
                writes[canonical_json(key)] += 1
        put(self, kind, key, value, decoded)

    monkeypatch.setattr(DerivedIndex, "put", counted)
    tables: list[str] = []
    failures: list[BaseException] = []
    start = threading.Barrier(2)

    def build() -> None:
        try:
            start.wait(60)
            tables.append(table_of(service))
        except BaseException as exc:
            failures.append(exc)

    builders = [threading.Thread(target=build) for _ in range(2)]
    for builder in builders:
        builder.start()
    for builder in builders:
        builder.join(120)
    assert not failures, failures
    assert len(tables) == 2 and tables[0] == tables[1], "the two tables built at once differ"
    twice = {json.loads(key)["object"]: count for key, count in writes.items() if count > 1}
    assert not twice, f"{len(twice)} files were scanned more than once by two tables built at once: {twice}"
    assert len(writes) >= FILES, len(writes)


VERSIONS = 6
COLD = ("rows", "row-history", "nodes")


def kinds(repo: Path, names: tuple[str, ...]) -> dict[str, bytes]:
    """Every record file of the index of the kinds `names`, by kind and file name."""
    return {f"{kind}/{path.name}": path.read_bytes() for kind in names
            for path in sorted((repo / ".git/tessera" / INDEX_DIR).glob(f"*/{kind}/*.json"))}


def versioned(world) -> Path:
    """The keyed brief fixture (`LEX` the text-keyed file registry `docs/lexicon.md`) with `VERSIONS` more versions of
    the registry's file committed, each its own bytes, the last without the row of LEX-2: an entry whose row is absent,
    so judging the registry folds the file's whole history (`keys_seen`)."""
    repo = keyed_repo(world, "versioned")
    lexicon = repo / "docs/lexicon.md"
    for version in range(VERSIONS):
        data = lexicon.read_bytes() + f"\nVersion {version} of the lexicon.\n".encode("utf-8")
        if version == VERSIONS - 1:
            data = data.replace(b"| Allocator | Hands out numbers through the ledger. |\n", b"")
        lexicon.write_bytes(data)
        world.commit_all(repo, f"the lexicon's version {version}")
    return repo


def test_the_cold_row_keys_and_address_tables_are_the_records_a_brief_derives_at_1_2_and_one_worker_per_cpu(world):
    """The session's cold derivations (`Service.cold_rows`, `Service.cold_scan`) write the `row-history` record of the
    registry's file, its versions' keys read in the pool, and each `nodes` record, byte-identical to the ones a brief
    derives on its own thread, at every pool size; neither writes a `rows` record of a version of the history; and a
    brief after them derives none of those records again."""
    repo = versioned(world)
    cold(repo)
    service = service_at(repo, 1)
    reference_brief = canonical_json(gitio.serve(lambda: service.brief("LEX-3", "HEAD")))
    reference = kinds(repo, COLD)
    assert any(name.startswith("row-history/") for name in reference), (
        f"the reference brief folded no history of the registry's file: {sorted(reference)}")
    tables = sorted(name for name in reference if name.startswith("rows/"))
    assert len(tables) == 1, f"the reference brief wrote {len(tables)} rows records, not the judged file's alone: {tables}"
    for workers in sorted({1, 2, cpus()}):
        cold(repo)
        service = service_at(repo, workers)
        gitio.serve(service.cold_rows)
        made = kinds(repo, COLD)
        missing = sorted(name for name in reference if name.startswith("row-history/") and name not in made)
        assert not missing, f"with {workers} workers the cold row keys left {missing} to the brief: {sorted(made)}"
        assert not [name for name in made if name.startswith("rows/")], (
            f"with {workers} workers the cold row keys wrote a rows record: {sorted(made)}")
        gitio.serve(service.cold_scan)
        made = kinds(repo, COLD)
        assert any(name.startswith("nodes/") for name in made), f"{workers} workers wrote no address table: {made}"
        differ = [name for name in made if name in reference and made[name] != reference[name]]
        assert not differ, (f"with {workers} workers {len(differ)} records differ from the brief's own, the first "
                            f"{differ[0]}:\n{reference[differ[0]][:1500]!r}\n{made[differ[0]][:1500]!r}")
        brief = canonical_json(gitio.serve(lambda: service.brief("LEX-3", "HEAD")))
        assert brief == reference_brief, (f"the brief after the cold derivations with {workers} workers differs:\n"
                                          f"{reference_brief[:3000]}\n{brief[:3000]}")
        after = kinds(repo, COLD)
        again = sorted(set(after) - set(made))
        assert not [name for name in again if not name.startswith("row-history/")], (
            f"the brief after the cold derivations with {workers} workers derived {again} again")


def test_two_folds_of_one_history_at_once_read_each_version_once(world, monkeypatch):
    """Two callers folding the registry file's history at once (`entries.keys_seen`): the second joins the first's
    fold in flight, so each version's keys are read once, and both answer the same keys."""
    from tessr.registries import entries

    repo = versioned(world)
    cold(repo)
    service = service_at(repo, 1)
    reads: Counter = Counter()
    real = entries.row_keys
    lock = threading.Lock()
    reading = threading.Event()

    def counted(data, *inputs):
        with lock:
            reads[data] += 1
        reading.set()
        time.sleep(0.05)
        return real(data, *inputs)

    monkeypatch.setattr(entries, "row_keys", counted)
    registry = next(registry for registry in service.desired().registries.values() if registry.is_file)
    tip = service.git.resolve("HEAD")
    answers: list[list[str]] = []
    failures: list[BaseException] = []

    def fold() -> None:
        try:
            answers.append(gitio.serve(lambda: entries.keys_seen(service.git, registry, tip, service.index)))
        except BaseException as exc:
            failures.append(exc)

    first = threading.Thread(target=fold)
    first.start()
    assert reading.wait(60), "the first fold read no version within 60 s"
    second = threading.Thread(target=fold)
    second.start()
    for thread in (first, second):
        thread.join(120)
        assert not thread.is_alive(), "a fold did not end within 120 s"
    assert not failures, failures
    assert answers[0] == answers[1], answers
    twice = sorted(count for count in reads.values() if count > 1)
    assert len(reads) >= VERSIONS and not twice, (f"{len(reads)} versions read, {len(twice)} of them more than once "
                                                  f"({twice}): the second fold did not join the first")


def history(service) -> bytes:
    from tessr.registries import entries

    registry = next(registry for registry in service.desired().registries.values() if registry.is_file)
    return canonical_json(gitio.serve(lambda: entries.keys_seen(
        service.git, registry, service.git.resolve("HEAD"), service.index)))


def address_tables(service) -> None:
    gitio.serve(service.cold_scan)


INTERLEAVED = {"citations": (fixture, table_of), "row-history": (versioned, history), "nodes": (versioned, address_tables)}


@pytest.mark.parametrize("kind", INTERLEAVED)
def test_a_read_that_ends_before_another_takes_its_records_leaves_it_none_to_derive(world, monkeypatch, kind):
    """However two reads of one engine interleave (ADR-3.2): the second finds no record, the first ends, and only then the
    second takes the record to derive."""
    made, read = INTERLEAVED[kind]
    repo = made(world)
    cold(repo)
    service = service_at(repo, 2)
    writes: Counter = Counter()
    put, claim = DerivedIndex.put, InFlight.claim
    derived: Counter = Counter()
    answers: list = []

    def counted(self, named, key, value, decoded=None):
        if named == kind:
            writes[canonical_json(key)] += 1
        put(self, named, key, value, decoded)

    def late(self, named, *asked):
        if named == kind and threading.current_thread() is second and not answers:
            first = threading.Thread(target=lambda: answers.append(read(service)))
            first.start()
            first.join(120)
            derived.update(writes)
        return claim(self, named, *asked)

    monkeypatch.setattr(DerivedIndex, "put", counted)
    monkeypatch.setattr(InFlight, "claim", late)
    second = threading.Thread(target=lambda: answers.append(read(service)))
    second.start()
    second.join(240)
    assert not second.is_alive() and len(answers) == 2, "the second read gave no answer"
    assert answers[0] == answers[1], "the two reads answer differently"
    assert derived, "the first read derived nothing"
    assert writes == derived, f"{len(writes - derived)} records of {len(derived)} were derived again"
    cold(repo)
    again = service_at(repo, 2)
    third = threading.Thread(target=lambda: answers.append(read(again)), daemon=True)
    third.start()
    third.join(120)
    assert not third.is_alive(), "a record that was found made is still held as one being made: a later read waits for ever"
    assert answers[2] == answers[0]


ORPHANED = """
import json, multiprocessing.forkserver, os, sys
from tessr.citations import scanpool
from tessr.documents.rows import RowForm
scanpool.POOL.size(2)
inputs = (RowForm("heading", level=2), "JOB", [], "ascii", ())
jobs = [(str(number), f"## JOB-{number} \u2014 Row\\n".encode()) for number in range(1, 9)]
assert len(dict(scanpool.POOL.derive(scanpool._keys_chunk, inputs, jobs))) == 8
pids = list(scanpool.POOL._executor._processes)
server = getattr(multiprocessing.forkserver._forkserver, "_forkserver_pid", None)
with open(sys.argv[1], "w", encoding="utf-8") as out:
    out.write(json.dumps({"workers": pids, "server": server}))
os._exit(0)
"""


def test_the_scan_pools_processes_end_when_the_process_that_started_them_ends_without_ending_the_pool(tmp_path):
    """A process that sized the pool, derived in it and then ended without ending it (`os._exit`, as a killed engine
    ends): each worker ends, and under forkserver the forkserver too, never left running for good. The process
    writes their ids to a file and is given no pipe, which a worker left running would hold open."""
    from support.world import SRC, WAIT_SECONDS, alive, run_bounded

    env = {**os.environ, "PYTHONPATH": str(SRC)}
    ids = tmp_path / "pool.json"
    log = tmp_path / "pool.log"
    with log.open("wb") as written:
        result = run_bounded([sys.executable, "-c", ORPHANED, str(ids)], env=env, stdin=subprocess.DEVNULL,
                             stdout=written, stderr=subprocess.STDOUT)
    assert result.returncode == 0 and ids.exists(), log.read_text("utf-8", "replace")
    started = json.loads(ids.read_text("utf-8"))
    pids = [*started["workers"], *([started["server"]] if started["server"] else [])]
    assert len(started["workers"]) >= 1, started
    deadline = time.monotonic() + WAIT_SECONDS
    while [pid for pid in pids if alive(pid)] and time.monotonic() < deadline:
        time.sleep(0.05)
    left = [pid for pid in pids if alive(pid)]
    assert not left, (f"{len(left)} of the pool's processes ({started}) still ran {WAIT_SECONDS:g} s after the process "
                      f"that started them ended: {left}")
