"""AC-295 (ADR-6.2): the Derived index holds the records of one build, under `index/<build digest>/`, keyed by their
inputs and no version; the engine prunes, at its start under its lock, every other entry of `index/` in a background
thread, and at most once in 24 hours the records of its build not read or written for 30 days; a read from disk
refreshes a record's modification time. No answer depends on any of it.

The background deletion is held, where a clause needs to see a request answer before it ends, by a `sitecustomize`
shim on the engine's `PYTHONPATH` that makes `shutil.rmtree` of a `.prune-*` entry wait for a release file; in the
test's own process, the whole prune thread waits at its start for an event. Where a clause judges what a start's
prune left, it reads the index once that prune's thread has ended, logged by another shim: never at a moment the
thread may still be running."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from support.appending import APPEND
from support.identity import fixture
from support.world import SRC, WAIT_SECONDS, index_root, package_copy, path_first, removed, write_sitecustomize

from tessr.documents.forms import DocumentForm, LabelRule, form_key
from tessr.documents.rows import RowForm
from tessr.registries import index as index_module
from tessr.registries.index import DerivedIndex

DAY = 86400
SECOND = 1_000_000_000
QUERIES = (("status", "--json"), ("resolve", "SPEC-1.4.1", "--json"), ("resolve", "DEC-3.decision", "--json"),
           ("check", "--json"), ("check", "--tree", "default", "--json"), ("check", "--tree", "HEAD", "--json"),
           ("brief", "SPEC-1", "--json"))
VERSION_FIELDS = {"engine", "walk", "names", "scope", "scan", "declarations", "table", "anchors", "names-history",
                  "judge", "timeline", "log"}
"""The key fields that named the product version or a hand-bumped record version before AC-295."""
VERSION_VALUE = re.compile(r"\b(?:markdown-default|markdown-declared|rows)-[0-9]+\b")
"""The hand-bumped versions a form's and a Row form's key text began with, inside a field's value, before AC-295's
value clause."""


def strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in strings(item)]
    return []
OTHER_BUILD = "0" * 64
HOLD_SHIM = '''import os
import shutil
import time

_release = os.environ["TESSR_TEST_PRUNE_RELEASE"]
_rmtree = shutil.rmtree


def _held(path, *args, **kwargs):
    if os.path.basename(os.fspath(path)).startswith(".prune-"):
        deadline = time.monotonic() + 120
        while not os.path.exists(_release) and time.monotonic() < deadline:
            time.sleep(0.01)
    return _rmtree(path, *args, **kwargs)


shutil.rmtree = _held
'''
RECORD_OPENED = APPEND + '''import builtins
import io
import os

_open = io.open


def _of_a_record(file, mode="r", *args, **kwargs):
    path = os.fsdecode(file).replace(os.sep, "/") if isinstance(file, (str, bytes, os.PathLike)) else ""
    if mode != "rb" or "/tessera/index/" not in path or not path.endswith(".json"):
        return _open(file, mode, *args, **kwargs)
    return _record(file, os.path.realpath(path).replace(os.sep, "/"))


builtins.open = io.open = _of_a_record
'''
"""Each read of a record's file, given to `_record`: where every way that Python opens a file by its path comes through."""
RACE_SHIM = RECORD_OPENED + '''
_mode, _raced = os.environ["TESSR_TEST_RECORD_RACE"], os.environ["TESSR_TEST_RACED"]


def _record(file, path):
    read = None if _mode == "before" else _open(file, "rb").read()
    try:
        os.unlink(path)
        _append(_raced, path + "\\n")
    except FileNotFoundError:
        pass  # another thread's read took it
    return _open(file, "rb") if read is None else io.BytesIO(read)
'''
"""Every record a request reads is deleted while that request runs: `before` its read (the read misses), or `after`
it, before the reader refreshes its modification time. Each one is written to a log."""
READ_LOG_SHIM = RECORD_OPENED + '''
def _record(file, path):
    read = _open(file, "rb")
    _append(os.environ["TESSR_TEST_READ_LOG"], path + "\\n")
    return read
'''
"""Every record file the engine reads, appended to a log, one absolute path per line."""
PRUNE_END_SHIM = APPEND + '''import os
import threading

_ends = os.environ["TESSR_TEST_PRUNE_ENDS"]
_run = threading.Thread.run


def _logged(self):
    try:
        _run(self)
    finally:
        if self.name == "tessr-prune":
            _append(_ends, "ended\\n")


threading.Thread.run = _logged
'''
"""Every end of the engine's prune thread, its deletion and its age pass over, appended to a log, one line each."""


def reached(holds: Callable[[], bool], what: str, seconds: float = WAIT_SECONDS) -> None:
    """`holds()` true, polled; still false `seconds` later fails the test: a bound on a defect, never a condition of a
    pass."""
    deadline = time.monotonic() + seconds
    while not holds():
        assert time.monotonic() < deadline, f"no {what} within {seconds:g} s"
        time.sleep(0.01)


def entries(repo: Path) -> list[str]:
    folder = repo / ".git/tessera/index"
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def records(repo: Path) -> dict[str, Path]:
    root = index_root(repo)
    return {path.relative_to(root).as_posix(): path for path in sorted(root.glob("*/*.json"))}


def mtimes(repo: Path) -> dict[str, int]:
    """Every file under `index/`, by its path there, with its modification time in nanoseconds."""
    folder = repo / ".git/tessera/index"
    return {path.relative_to(folder).as_posix(): path.stat().st_mtime_ns for path in sorted(folder.rglob("*"))
            if path.is_file()}


def file_clock(tmp_path: Path) -> int:
    """Now, in nanoseconds, on the clock the kernel stamps a modification time with: a sentinel's time set to now,
    as `os.utime` sets a record's, then read back. `time.time_ns()` reads a finer clock that runs ahead of that one by
    up to a tick, so a modification time set after it can still lie behind it: never compare the two."""
    sentinel = tmp_path / "file-clock"
    sentinel.touch()
    os.utime(sentinel)
    return sentinel.stat().st_mtime_ns


def aged(paths, days: float) -> None:
    stamp = time.time() - days * DAY
    for path in paths:
        os.utime(path, (stamp, stamp))


def plant(path: Path, days: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'{"key":{"planted":true},"value":"a planted record"}\n')
    if days is not None:
        aged([path], days)
    return path


def answers(world, repo: Path, env: dict[str, str] | None = None) -> list[str]:
    out = []
    for query in QUERIES:
        result = world.tessr(repo, *query, env=env)
        assert result.code in (0, 1), f"tessr {' '.join(query)} exited {result.code}\n{result.out}{result.err}"
        out.append(result.out)
    return out


def same(before: list[str], after: list[str], when: str) -> None:
    for query, one, two in zip(QUERIES, before, after):
        assert two == one, f"{when}: tessr {' '.join(query)} answered differently:\n{one}\n{two}"


def shim(tmp_path: Path, name: str, source: str) -> str:
    folder = tmp_path / name
    folder.mkdir()
    write_sitecustomize(folder, source)
    return path_first(folder, str(SRC))


def warm(world, repo: Path) -> list[str]:
    """The fixture's answers with the index deleted first, the engine then stopped: the reference every clause's
    answers are compared with."""
    world.tessr(repo, "system", "engine", "stop")
    removed(repo / ".git/tessera/index")
    expected = answers(world, repo)
    world.tessr(repo, "system", "engine", "stop")
    return expected


# -- the layout ---------------------------------------------------------------------------------------------------

def test_ac295_every_record_lies_under_the_build_digest_and_no_key_names_a_version(world):
    repo = fixture(world)
    warm(world, repo)
    answers(world, repo)
    status = world.tessr(repo, "system", "engine", "status", "--json")
    build = status.json()["build"]
    text = world.tessr(repo, "system", "engine", "status").out
    world.tessr(repo, "system", "engine", "stop")
    assert re.fullmatch(r"[0-9a-f]{64}", build), build
    assert f"build {build[:12]}" in text, f"engine status names no build {build[:12]}:\n{text}"
    folder = repo / ".git/tessera/index"
    assert entries(repo) == [build], f"index/ holds {entries(repo)}, not only the build's directory {build}"
    files = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())
    stray = [name for name in files if not re.fullmatch(rf"{build}/[a-z-]+/[0-9a-f]{{64}}\.json|{build}/PRUNED", name)]
    assert stray == [], f"{len(stray)} files lie outside index/<digest>/<kind>/: {stray[:5]}"
    assert not [name for name in files if name.endswith("FORMAT")], f"a FORMAT file was written: {files}"
    found = records(repo)
    assert len(found) >= 10, f"the fixture's answers wrote too few records to judge: {sorted(found)}"
    versioned = sorted((name, sorted(set(json.loads(path.read_bytes())["key"]) & VERSION_FIELDS))
                       for name, path in found.items() if set(json.loads(path.read_bytes())["key"]) & VERSION_FIELDS)
    assert versioned == [], f"{len(versioned)} of {len(found)} record keys name a version, e.g. {versioned[:5]}"
    valued = sorted((name, text) for name, path in found.items()
                    for text in strings(json.loads(path.read_bytes())["key"]) if VERSION_VALUE.search(text))
    assert valued == [], f"{len(valued)} record key values write a version, e.g. {valued[:5]}"
    kinds = {path.parent.name for path in found.values()}
    assert "nodes" in kinds, f"the fixture wrote no node table to judge the values by: {kinds}"


@pytest.mark.parametrize("text, inputs", [
    pytest.param(lambda: form_key(None, "ascii"), "default;slugs=ascii", id="default-form"),
    pytest.param(lambda: form_key(None, "unicode", row=True), "default;slugs=unicode;row", id="default-form-row"),
    pytest.param(lambda: form_key(DocumentForm((LabelRule("heading", "number", "{label} ", required=True),)), "ascii"),
                 "declared;heading,number,'{label} ',start,entry,1", id="declared-form"),
    pytest.param(lambda: RowForm("heading", level=2).key_text(), "heading;2;'{id} — {title}';'';;None",
                 id="heading-rows"),
    pytest.param(lambda: RowForm("table", column="Id", key="id", title_column="Title").key_text(),
                 "table;0;'{id} — {title}';'Id';id;'Title'", id="table-rows"),
])
def test_ac295_a_form_s_and_a_row_form_s_key_text_writes_no_version(text, inputs):
    """AC-295's value clause for the two key texts a record's key holds: a node table's form (`form_key`) and a row
    table's Row form (`RowForm.key_text`), each the inputs alone, which no fixture of this file writes both of. Each
    text is compared whole: a version can be written in any shape, and a level or a flag is a number too."""
    assert text() == inputs


# -- the other builds, renamed at once and deleted in the background ------------------------------------------------

def test_ac295_an_engine_start_leaves_only_its_build_and_answers_before_the_deletion_ends(world, tmp_path):
    repo = fixture(world)
    expected = warm(world, repo)
    folder = repo / ".git/tessera/index"
    planted = [plant(folder / OTHER_BUILD / "nodes" / f"{'a' * 64}.json"),
               plant(folder / "nodes" / f"{'b' * 64}.json")]
    plant(folder / "FORMAT")
    release = tmp_path / "release"
    env = {"PYTHONPATH": shim(tmp_path, "hold", HOLD_SHIM), "TESSR_TEST_PRUNE_RELEASE": str(release)}
    first = world.tessr(repo, *QUERIES[0], env=env)
    held = entries(repo)
    assert first.out == expected[0], f"the first request answered differently:\n{expected[0]}\n{first.out}"
    assert not any(path.exists() for path in planted), f"another build's records were left in place: {held}"
    pruning = [name for name in held if name.startswith(".prune-")]
    assert pruning and set(held) - set(pruning) <= {index_root(repo).name}, \
        f"while the deletion is held, index/ holds {held}: not the build's directory and the renamed entries alone"
    same(expected[1:], [world.tessr(repo, *query, env=env).out for query in QUERIES[1:]], "the deletion held")
    release.write_bytes(b"")
    reached(lambda: entries(repo) == [index_root(repo).name], f"index/ holding only {index_root(repo).name}")
    world.tessr(repo, "system", "engine", "stop")
    same(expected, answers(world, repo), "after the deletion")


# -- the records of this build not read or written for 30 days -------------------------------------------------------

def prune_ends(log: Path) -> int:
    """How many prune threads of a `PRUNE_END_SHIM` engine have ended."""
    return len(log.read_text("utf-8").splitlines()) if log.exists() else 0


def test_ac295_the_age_pass_deletes_what_30_days_left_unread_once_in_24_hours(world, tmp_path):
    repo = fixture(world)
    expected = warm(world, repo)
    root = index_root(repo)
    folder = repo / ".git/tessera/index"
    (root / "PRUNED").unlink(missing_ok=True)
    current = records(repo)
    old = plant(root / "nodes" / f"{'1' * 64}.json", 31)
    young = plant(root / "nodes" / f"{'2' * 64}.json", 29)
    ends = tmp_path / "prune-ends.log"
    env = {"PYTHONPATH": shim(tmp_path, "ends", PRUNE_END_SHIM), "TESSR_TEST_PRUNE_ENDS": str(ends)}
    started = file_clock(tmp_path)
    same(expected, answers(world, repo, env), "the first age pass")
    reached(lambda: prune_ends(ends) == 1, "the first start's prune thread ended")
    assert (root / "PRUNED").is_file(), "the age pass wrote no PRUNED"
    assert not old.exists(), "a record unread for 31 days survived the age pass"
    assert young.exists(), "a record unread for 29 days was deleted"
    assert [name for name, path in current.items() if not path.exists()] == [], "a record in use was deleted"
    pruned = (root / "PRUNED").stat().st_mtime_ns
    ended = file_clock(tmp_path)
    assert started <= pruned <= ended, f"PRUNED's time {pruned} is not the pass's, within [{started}, {ended}]"
    world.tessr(repo, "system", "engine", "stop")

    kept = records(repo)
    aged(kept.values(), 31)
    second_old = plant(root / "nodes" / f"{'3' * 64}.json", 31)
    plant(folder / OTHER_BUILD / "nodes" / f"{'a' * 64}.json")
    before = (root / "PRUNED").stat().st_mtime_ns
    first = world.tessr(repo, *QUERIES[0], env=env)
    assert first.out == expected[0], f"the second start answered differently:\n{expected[0]}\n{first.out}"
    reached(lambda: prune_ends(ends) == 2, "the second start's prune thread ended")
    assert entries(repo) == [root.name], f"the second start's prune left {entries(repo)} under index/"
    same(expected[1:], [world.tessr(repo, *query, env=env).out for query in QUERIES[1:]], "the second start")
    assert second_old.exists(), "a second engine start within 24 hours of PRUNED ran the age pass"
    assert (root / "PRUNED").stat().st_mtime_ns == before, "a second engine start within 24 hours rewrote PRUNED"
    gone = sorted(name for name, path in kept.items() if not path.exists())
    assert gone == [], f"a second engine start within 24 hours deleted {len(gone)} records, e.g. {gone[:3]}"
    world.tessr(repo, "system", "engine", "stop")


# -- a read refreshes, a view does not ----------------------------------------------------------------------------

def read_log(tmp_path: Path, name: str) -> tuple[dict[str, str], Path]:
    """The environment of an engine that logs every record file it reads, and the log."""
    log = tmp_path / f"{name}.log"
    return {"PYTHONPATH": shim(tmp_path, name, READ_LOG_SHIM), "TESSR_TEST_READ_LOG": str(log)}, log


def logged(log: Path, repo: Path) -> set[str]:
    """The records of this build a logged engine read, by their path under the build's directory."""
    root = index_root(repo).resolve().as_posix() + "/"
    lines = log.read_text("utf-8").splitlines() if log.exists() else []
    return {line.removeprefix(root) for line in lines if line.startswith(root)}


def test_ac295_a_record_read_from_disk_has_its_time_set_to_the_read(world, tmp_path):
    repo = fixture(world)
    warm(world, repo)
    found = records(repo)
    aged(found.values(), 10)
    env, log = read_log(tmp_path, "reads")
    started = file_clock(tmp_path)
    answers(world, repo, env)
    world.tessr(repo, "system", "engine", "stop")
    read = sorted(logged(log, repo) & set(found))
    assert len(read) >= 10, f"the answers read {len(read)} of {len(found)} records from disk, too few to judge: {read}"
    stale = [name for name in read if found[name].stat().st_mtime_ns < started]
    assert stale == [], f"{len(stale)} of the {len(read)} records read from disk kept their time, e.g. {stale[:3]}"
    unread = sorted(name for name in set(found) - set(read) if found[name].stat().st_mtime_ns >= started)
    assert unread == [], f"{len(unread)} records no request read had their time set, e.g. {unread[:3]}"


def test_ac295_a_view_that_writes_nothing_changes_no_modification_time(world, tmp_path):
    registries = """\
schema = 15

[project]
name = "view"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{n:04}-{title}.md"
"""
    files = {f"docs/dec/{n:04}-{letter}.md": f"# DEC-{n} — {letter.upper()}\n\nBody {letter}.\n"
             for n, letter in zip(range(1, 4), "abc")}
    files["docs/plan.md"] = "# Plan\n\nAs DEC-2 decides, and DEC-3 before it.\n"
    remote = world.seeded_remote(registries, files)
    clone = world.clone(remote, "a")
    assert world.tessr(clone, "setup", "converge", "--json").code == 0
    assert world.tessr(clone, "check", "--json").code == 0
    plan = world.tessr(clone, "ledger", "reset", "dec", "--plan", "--json")
    assert plan.code == 0, f"reset --plan exited {plan.code}\n{plan.out}{plan.err}"
    world.tessr(clone, "system", "engine", "stop")
    aged(records(clone).values(), 10)
    before = mtimes(clone)
    assert [name for name in before if name.endswith(".json")], f"no record to judge under index/: {sorted(before)}"
    plan = world.tessr(clone, "ledger", "reset", "dec", "--plan", "--json")
    world.tessr(clone, "system", "engine", "stop")
    assert plan.code == 0, f"reset --plan exited {plan.code}\n{plan.out}{plan.err}"
    after = mtimes(clone)
    changed = sorted(name for name in before if after.get(name) != before[name])
    assert changed == [], f"reset --plan changed {len(changed)} modification times under index/, e.g. {changed[:3]}"


def test_ac295_a_view_s_read_sets_no_time_and_the_engine_s_read_does(tmp_path):
    """The reads themselves, on the index's own object: the reset plan's view (`reading`) reads a record and leaves
    its time; the engine's index reads it from disk, a miss of its record cache, and sets it."""
    index = DerivedIndex(tmp_path, cache_bytes=1 << 20)
    key = {"bytes": "ab" * 32, "entry": "SPEC-1"}
    index.put("nodes", key, {"root": ["SPEC-1"]})
    path = next(index.root.glob("nodes/*.json"))
    aged([path], 10)
    stamp = path.stat().st_mtime_ns
    assert index.reading().get("nodes", key) == {"root": ["SPEC-1"]}, "the view did not read the record"
    assert path.stat().st_mtime_ns == stamp, "a view's read set the record's time"
    started = file_clock(tmp_path)
    fresh = DerivedIndex(tmp_path, cache_bytes=1 << 20)
    assert fresh.get("nodes", key) == {"root": ["SPEC-1"]}, "the engine's index did not read the record"
    assert path.stat().st_mtime_ns >= started, "a read from disk left the record's time"


def held_prune_thread(monkeypatch) -> tuple[threading.Event, threading.Event]:
    """The prune thread held at its start: the first event set once a thread named `tessr-prune` is held, the second
    its release. What `prune` did before it returned is read while its thread has done nothing, renamed nothing and
    deleted nothing; a prune thread under another name is never held, and the wait on the first event fails."""
    engaged, release = threading.Event(), threading.Event()
    run = threading.Thread.run

    def held(self):
        if self.name == "tessr-prune":
            engaged.set()
            assert release.wait(WAIT_SECONDS), "the prune thread was never released"
        run(self)

    monkeypatch.setattr(threading.Thread, "run", held)
    return engaged, release


def test_ac295_prune_renames_at_once_and_the_age_pass_keeps_what_was_used(tmp_path, monkeypatch):
    """`prune` on the index's own object, its thread held at its start, then released and joined: every other entry
    renamed before it returns, every `.prune-*` entry (a file among them) deleted, the age pass bounded by the
    engine's start, and `PRUNED` written."""
    engaged, release = held_prune_thread(monkeypatch)
    folder = tmp_path / "index"
    index = DerivedIndex(tmp_path)
    plant(folder / OTHER_BUILD / "nodes" / f"{'a' * 64}.json")
    plant(folder / "nodes" / f"{'b' * 64}.json")
    plant(folder / "FORMAT")
    plant(folder / ".prune-left" / "nodes" / f"{'c' * 64}.json")
    old = plant(index.root / "nodes" / f"{'1' * 64}.json", 33)
    young = plant(index.root / "nodes" / f"{'2' * 64}.json", 29)
    started = time.time_ns() - 2 * DAY * SECOND
    used = plant(index.root / "nodes" / f"{'3' * 64}.json", 31.5)
    os.utime(used, ns=(started - (30 * DAY - 60) * SECOND,) * 2)
    thread = index.prune(started)
    try:
        assert engaged.wait(WAIT_SECONDS), "no thread named tessr-prune was held: the listing would race the prune"
        renamed = sorted(name for name in os.listdir(folder) if name != index.build)
    finally:
        release.set()
    assert all(name.startswith(".prune-") for name in renamed) and len(renamed) == 4, renamed
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive(), "the prune thread did not end"
    assert sorted(os.listdir(folder)) == [index.build], sorted(os.listdir(folder))
    assert not old.exists() and young.exists() and used.exists(), (old.exists(), young.exists(), used.exists())
    assert (index.root / "PRUNED").is_file(), "the age pass wrote no PRUNED"
    again = plant(index.root / "nodes" / f"{'4' * 64}.json", 31)
    second = index.prune(time.time_ns())
    second.join(WAIT_SECONDS)
    assert again.exists(), "a second prune within 24 hours of PRUNED ran the age pass"
    assert index.reading().prune(time.time_ns()) is None, "a view pruned"


def test_ac295_a_prune_in_the_instant_pruned_was_written_runs_no_age_pass(tmp_path, monkeypatch):
    """A start whose clock reads the very instant `PRUNED`'s time records, as on Windows a start in the tick that
    wrote it does (its clock and its file times advance by the same tick): within 24 hours of `PRUNED`, so no age
    pass. The instant is one whose two float renderings differ, `st_mtime` after `time.time()`, so a comparison of
    floats reads it as a clock set back and runs the pass."""
    index = DerivedIndex(tmp_path)
    marker = index.root / index_module.PRUNED_FILE
    plant(marker)
    base = (time.time_ns() // 1_000_000_000) * 1_000_000_000
    tried = []
    for step in range(1, 100_000):
        instant = base + step * 100
        os.utime(marker, ns=(instant, instant))
        stat = marker.stat()
        tried.append(instant)
        if stat.st_mtime_ns == instant and stat.st_mtime > instant / 1e9:
            break
    else:
        pytest.fail(f"no instant in {len(tried)} tried, {tried[0]} to {tried[-1]} by 100 ns, has an st_mtime after "
                    f"its time.time() rendering: this file system keeps no 100 ns time")
    monkeypatch.setattr(time, "time_ns", lambda: instant)
    monkeypatch.setattr(time, "time", lambda: instant / 1e9)
    old = plant(index.root / "nodes" / f"{'1' * 64}.json")
    os.utime(old, ns=(instant - 31 * DAY * SECOND,) * 2)
    thread = index.prune(instant)
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive(), "the prune thread did not end"
    assert old.exists(), (f"a prune at {instant} ns, PRUNED's own time (st_mtime {stat.st_mtime!r}, time.time() "
                          f"{instant / 1e9!r}), ran the age pass and deleted a record 31 days old")
    assert marker.stat().st_mtime_ns == instant, "a prune within 24 hours of PRUNED rewrote it"


def test_ac295_the_age_pass_keeps_a_record_of_exactly_30_days_and_deletes_one_100_ns_older(tmp_path, monkeypatch):
    """The age pass's cutoff to the nanosecond, the file system's 100 ns tick on Windows: a record whose time lies
    exactly `PRUNE_AGE_SECONDS` before the engine's start is not more than that before it and stays; one 100 ns older
    is deleted. The start and the clock are one instant whose float renderings would round the cutoff."""
    index = DerivedIndex(tmp_path)
    instant = (time.time_ns() // 1_000_000_000) * 1_000_000_000 + 600
    monkeypatch.setattr(time, "time_ns", lambda: instant)
    monkeypatch.setattr(time, "time", lambda: instant / 1e9)
    cutoff = instant - index_module.PRUNE_AGE_SECONDS * SECOND
    kept = plant(index.root / "nodes" / f"{'1' * 64}.json")
    gone = plant(index.root / "nodes" / f"{'2' * 64}.json")
    os.utime(kept, ns=(cutoff, cutoff))
    os.utime(gone, ns=(cutoff - 100, cutoff - 100))
    times = {path.name[:4]: path.stat().st_mtime_ns for path in (kept, gone)}
    assert times == {"1111": cutoff, "2222": cutoff - 100}, f"this file system kept no 100 ns time: {times}"
    thread = index.prune(instant)
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive(), "the prune thread did not end"
    assert (kept.exists(), gone.exists()) == (True, False), (
        f"cutoff {cutoff} ns: the record at the cutoff exists {kept.exists()} (expected True), the record 100 ns "
        f"before it exists {gone.exists()} (expected False)")


def test_a_rebuild_s_clear_waits_for_the_prune_pass_so_nothing_is_left_after_it(tmp_path, monkeypatch):
    """`clear`, as `tessr system index rebuild` runs it, while the prune thread of the engine's start is held: it returns
    only once that thread has written `PRUNED`, then deletes the build's directory, so nothing of the build is left;
    a deletion before the pass would find the directory made again by it."""
    engaged, release = held_prune_thread(monkeypatch)
    index = DerivedIndex(tmp_path)
    plant(index.root / "nodes" / f"{'1' * 64}.json", 1)
    thread = index.prune(time.time_ns())
    failed: list[BaseException] = []

    def clear() -> None:
        try:
            index.clear()
        except BaseException as exc:
            failed.append(exc)

    clearing = threading.Thread(target=clear)
    try:
        assert engaged.wait(WAIT_SECONDS), "no thread named tessr-prune was held"
        clearing.start()
    finally:
        release.set()
    clearing.join(WAIT_SECONDS)
    thread.join(WAIT_SECONDS)
    assert not clearing.is_alive() and not thread.is_alive(), "the clear or the prune did not end"
    assert failed == [], f"the clear failed: {failed}"
    assert not index.root.exists(), f"the build's directory is left after the clear: {sorted(os.listdir(index.root))}"


def thread_failures(monkeypatch) -> list[BaseException]:
    """Each exception a thread of this process lets escape, recorded in place of pytest's warning."""
    escaped: list[BaseException] = []
    monkeypatch.setattr(threading, "excepthook", lambda args: escaped.append(args.exc_value))
    return escaped


def test_a_first_start_s_pass_makes_the_index_and_marks_it(tmp_path, monkeypatch):
    """A runtime directory with no `index/` yet, as a clone's first engine start finds it: the pass makes `index/` and
    the build's directory, and writes `PRUNED` there."""
    escaped = thread_failures(monkeypatch)
    index = DerivedIndex(tmp_path)
    thread = index.prune(time.time_ns())
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive() and escaped == [], escaped
    assert (index.root / "PRUNED").is_file(), sorted(os.walk(tmp_path))


def test_a_clone_moved_before_the_pass_marks_it_ends_it_unmarked_and_plants_nothing(tmp_path, monkeypatch, capfd):
    """The engine's clone moved while its prune thread was held (AC-241's copy put at the moved original's path, ADR-3.2):
    the released pass writes no `PRUNED` at the old path, makes no directory there, raises nothing, and says so on
    the engine's log."""
    engaged, release = held_prune_thread(monkeypatch)
    escaped = thread_failures(monkeypatch)
    runtime = tmp_path / "clone" / ".git" / "tessera"
    index = DerivedIndex(runtime)
    plant(index.root / "nodes" / f"{'1' * 64}.json", 1)
    thread = index.prune(time.time_ns())
    try:
        assert engaged.wait(WAIT_SECONDS), "no thread named tessr-prune was held"
        os.rename(tmp_path / "clone", tmp_path / "moved")
    finally:
        release.set()
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive() and escaped == [], escaped
    assert not (tmp_path / "clone").exists(), f"the pass made the old path again: {sorted(os.walk(tmp_path / 'clone'))}"
    assert f"index/{index.build}/PRUNED not written, its directory gone during the pass" in capfd.readouterr().err


def test_a_directory_taken_between_the_write_and_the_rename_ends_the_pass_unmarked(tmp_path, monkeypatch, capfd):
    """The window the suite met in AC-241's test: `PRUNED`'s temporary file written, then the clone moved before its
    rename into place. The pass raises nothing, says so on the engine's log, and the next start runs the age pass."""
    escaped = thread_failures(monkeypatch)
    runtime = tmp_path / "clone" / ".git" / "tessera"
    index = DerivedIndex(runtime)
    plant(index.root / "nodes" / f"{'1' * 64}.json", 1)
    replacing = os.replace

    def moved_first(source, target):
        if Path(target).name == "PRUNED":
            os.rename(tmp_path / "clone", tmp_path / "moved")
        replacing(source, target)

    monkeypatch.setattr(os, "replace", moved_first)
    thread = index.prune(time.time_ns())
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive() and escaped == [], escaped
    assert f"index/{index.build}/PRUNED not written, its directory gone during the pass" in capfd.readouterr().err
    assert not (tmp_path / "moved" / ".git" / "tessera" / "index" / index.build / "PRUNED").exists()
    assert DerivedIndex(tmp_path / "moved" / ".git" / "tessera")._age_pass_due(), "an unmarked pass is not due again"


# -- a deletion racing a request ----------------------------------------------------------------------------------

def test_ac295_a_record_deleted_while_a_request_reads_it_changes_no_answer(world, tmp_path):
    repo = fixture(world)
    expected = warm(world, repo)
    for mode in ("before", "after"):
        world.tessr(repo, "system", "engine", "stop")
        assert records(repo), f"{mode}: no record left to delete under a request"
        env = {"PYTHONPATH": shim(tmp_path, mode, RACE_SHIM), "TESSR_TEST_RECORD_RACE": mode,
               "TESSR_TEST_RACED": str(tmp_path / f"{mode}.log")}
        same(expected, answers(world, repo, env), f"every record deleted {mode} its read")
        assert (tmp_path / f"{mode}.log").exists(), f"{mode}: the premise: no record was deleted under a request"
    world.tessr(repo, "system", "engine", "stop")


# -- another build --------------------------------------------------------------------------------------------------

def test_ac295_one_byte_more_in_a_module_is_another_build_with_a_cold_index(world):
    repo = fixture(world)
    expected = warm(world, repo)
    answers(world, repo)
    ours = index_root(repo).name
    source = package_copy(world.root / "builds" / "one-byte")
    module = source / "tessr/citations/links.py"
    module.write_bytes(module.read_bytes() + b"\n")
    env = {"PYTHONPATH": str(source)}
    theirs_before = world.tessr(repo, "system", "engine", "stop")
    assert theirs_before.code == 0
    first = world.tessr(repo, "check", "--json", env=env)
    theirs = world.tessr(repo, "system", "engine", "status", "--json", env=env).json()["build"]
    assert theirs != ours, f"one byte more in {module.name} left the build {ours}"
    assert first.out == expected[3], f"check under the other build answered differently:\n{expected[3]}\n{first.out}"
    written = sorted((repo / ".git/tessera/index" / theirs).glob("*/*.json"))
    assert written, f"check under build {theirs[:12]} wrote no record under index/{theirs}/: {entries(repo)}"
    reached(lambda: entries(repo) == [theirs], f"index/ holding only {theirs} after the other build's start")
    same(expected, answers(world, repo, env), "under the other build")
    world.tessr(repo, "system", "engine", "stop", env=env)
