"""AC-194: derived-index records are written without `fsync`, by a rename of a temporary file in their directory; the
reader accepts a record only when its bytes end with one newline and hold no other, parse as JSON and carry the
requested key, so a torn record is a miss, recomputed and written in its place; temporary files a killed engine left
are deleted at the next engine start. An index deleted under a running engine is rebuilt under its build's directory
(AC-295), so the next engine start keeps it."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from support.identity import fixture
from support.world import SRC, index_root, path_first, write_sitecustomize

from tessr.registries.index import DerivedIndex

QUERIES = (("status", "--json"), ("resolve", "SPEC-1.4.1", "--json"), ("resolve", "DEC-3.decision", "--json"),
           ("check", "--json"), ("check", "--tree", "default", "--json"), ("check", "--tree", "HEAD", "--json"),
           ("brief", "SPEC-1", "--json"))
SAMPLE_RECORDS = (
    ("nodes", {"engine": "x", "bytes": "ab" * 32, "entry": "SPEC-1"}, {"root": ["SPEC-1", "root", 1], "nodes": []}),
    ("timelines", {"tip": "c" * 40, "path": "docs/spec/SPEC-1.md"}, [["d" * 40, None, ["4.1", "Registry form"]]]),
    ("citations", {"path": "docs/plan.md", "bytes": "e" * 64}, {"text": "naïve — “quoted” \\n escaped", "n": 0}),
)
FSYNC_SHIM = '''import os

from tessr.foundation.lock import exclusive
from tessr.foundation.runtime import BINARY

_log = os.environ["TESSR_TEST_FSYNC_LOG"]
_fsync = os.fsync


def _append(path, text):
    """One whole line appended, under the file's lock: O_APPEND alone interleaves writers on Windows."""
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY)
    try:
        with exclusive(fd):
            os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def _path_of(fd):
    if os.name != "nt":
        import fcntl
        if hasattr(fcntl, "F_GETPATH"):  # macOS has no /proc: the path the kernel holds for the descriptor
            return os.fsdecode(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).split(b"\\0", 1)[0])
        return os.readlink(f"/proc/self/fd/{fd}")
    import ctypes
    import msvcrt
    buffer = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetFinalPathNameByHandleW(msvcrt.get_osfhandle(fd), buffer, 32768, 0):
        raise OSError(ctypes.GetLastError(), "GetFinalPathNameByHandleW")
    return buffer.value.removeprefix(chr(92) * 2 + "?" + chr(92))


def _logged(fd):
    try:
        target = _path_of(fd)
    except OSError as exc:
        target = f"<unreadable fd {fd}: {exc}>"
    _append(_log, target + "\\n")
    return _fsync(fd)


os.fsync = _logged
'''


def index_files(repo: Path) -> dict[str, bytes]:
    """Every record file of this build's index, its `PRUNED` file apart."""
    root = index_root(repo)
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*"))
            if path.is_file() and path.parent != root}


def torn_forms(data: bytes, other: bytes) -> list[tuple[str, bytes]]:
    """Every damaged form AC-194 names for one record: empty, truncated at every offset (the closing brace kept with
    only the trailing newline removed included, at offset len - 1), as many zero bytes, and another record's bytes;
    and one it does not name, a second newline after the record."""
    forms = [("empty", b""), ("zeros", b"\0" * len(data)), ("another record", other), ("two newlines", data + b"\n")]
    forms += [(f"truncated at {offset} of {len(data)}", data[:offset]) for offset in range(1, len(data))]
    return forms


def test_ac194_a_torn_record_reads_as_a_miss_at_every_offset(tmp_path):
    index = DerivedIndex(tmp_path)
    for kind, key, value in SAMPLE_RECORDS:
        index.put(kind, key, value)
    files = {kind: next((index.root / kind).iterdir()) for kind, _, _ in SAMPLE_RECORDS}
    intact = {kind: path.read_bytes() for kind, path in files.items()}
    for position, (kind, key, value) in enumerate(SAMPLE_RECORDS):
        assert index.get(kind, key) == value, f"{kind}: the intact record {intact[kind]!r} did not read back {value!r}"
        assert intact[kind].endswith(b"}\n") and intact[kind].count(b"\n") == 1, f"{kind}: {intact[kind]!r}"
        other = intact[SAMPLE_RECORDS[(position + 1) % len(SAMPLE_RECORDS)][0]]
        accepted = []
        for name, damaged in torn_forms(intact[kind], other):
            files[kind].write_bytes(damaged)
            found = index.get(kind, key)
            if found is not None:
                accepted.append((name, damaged, found))
        files[kind].write_bytes(intact[kind])
        assert accepted == [], f"{kind}: {len(accepted)} damaged forms read as a hit, the first: {accepted[:3]}"


def test_ac194_a_torn_record_is_recomputed_and_rewritten(world):
    """Every record a fixture's answers wrote, damaged in each form at once: every answer is byte-identical to the
    answer with the index deleted, and afterwards every file holds its complete record again."""
    repo = fixture(world)
    shutil.rmtree(repo / ".git/tessera/index", ignore_errors=True)
    expected = [world.tessr(repo, *query).out for query in QUERIES]
    complete = index_files(repo)
    assert len(complete) >= 10 and {path.split("/")[0] for path in complete} >= {"nodes", "citations", "timelines", "attributions"}, \
        f"the fixture's answers wrote too few records to judge: {sorted(complete)}"
    names = sorted(complete)
    forms = {
        "empty": lambda name, data: b"",
        "truncated at the half": lambda name, data: data[:len(data) // 2],
        "the trailing newline removed": lambda name, data: data[:-1],
        "zeros": lambda name, data: b"\0" * len(data),
        "another record": lambda name, data: complete[names[(names.index(name) + 1) % len(names)]],
    }
    root = index_root(repo)
    for form, damage in forms.items():
        world.tessr(repo, "system", "engine", "stop")
        for name, data in complete.items():
            (root / name).write_bytes(damage(name, data))
        answers = [world.tessr(repo, *query).out for query in QUERIES]
        for query, before, after in zip(QUERIES, expected, answers):
            assert after == before, f"{form}: tessr {' '.join(query)} answered differently:\n{before}\n{after}"
        rewritten = index_files(repo)
        wrong = sorted(name for name in complete if rewritten.get(name) != complete[name])
        assert wrong == [], f"{form}: {len(wrong)} of {len(complete)} records not rewritten whole, e.g. " + \
            "; ".join(f"{name}: {rewritten.get(name)!r:.120}" for name in wrong[:3])
        assert sorted(rewritten) == names, f"{form}: the index holds {sorted(set(rewritten) - set(names))} beyond"


def test_ac194_no_fsync_under_the_index_on_a_cold_full_check(world, tmp_path):
    """The engine's every `os.fsync` is logged by a `sitecustomize` shim on its `PYTHONPATH`; the fsync of its own
    `engine.json`, through its temporary file, is the control that the shim ran in the engine."""
    repo = fixture(world)
    shim = tmp_path / "fsync-shim"
    shim.mkdir()
    write_sitecustomize(shim, FSYNC_SHIM)
    log = tmp_path / "fsync.log"
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_FSYNC_LOG": str(log)}
    world.tessr(repo, "system", "engine", "stop")
    shutil.rmtree(repo / ".git/tessera/index", ignore_errors=True)
    result = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert result.code == 0, f"check --tree default exited {result.code}\n{result.out}{result.err}"
    written = index_files(repo)
    assert written, "the cold check wrote no index record, so it judged nothing about their writes"
    synced = log.read_text("utf-8").splitlines() if log.exists() else []
    index_dir = str((repo / ".git/tessera/index").resolve())
    assert any(Path(path).name.startswith(".engine.json.") for path in synced), \
        f"the shim logged no fsync of engine.json, so it did not run in the engine: {synced}"
    under = [path for path in synced if path.startswith(index_dir)]
    assert under == [], f"{len(under)} fsync calls under {index_dir} ({len(written)} records written): {under[:5]}"


def test_ac194_temporaries_a_killed_engine_left_are_deleted_at_engine_start(world):
    repo = fixture(world)
    assert world.tessr(repo, "check", "--json").code == 0
    world.tessr(repo, "system", "engine", "stop")
    root = index_root(repo)
    records = index_files(repo)
    kinds = sorted({name.split("/")[0] for name in records})
    left = [root / kind / f".{'0' * 64}.json.{4242 + position}.{7}.tmp" for position, kind in enumerate(kinds)]
    left.append(root / ".PRUNED.4242.7.tmp")
    for path in left:
        path.write_bytes(b'{"key":')
    assert world.tessr(repo, "status", "--json").code == 0
    assert [path for path in left if path.exists()] == [], "temporary files survived the engine's start"
    assert index_files(repo) == records, "the engine's start changed a complete record"


def test_ac194_the_writer_leaves_no_temporary(tmp_path):
    index = DerivedIndex(tmp_path)
    for kind, key, value in SAMPLE_RECORDS:
        index.put(kind, key, value)
        index.put(kind, key, value)
    left = sorted(path.relative_to(tmp_path).as_posix() for path in (tmp_path / "index").rglob(".*"))
    assert left == [], f"the writer left {left}"


def test_ac194_an_index_deleted_under_a_running_engine_is_rebuilt_under_its_build(world):
    """The index deleted while the engine runs: the same engine's next answers write their records under the build's
    directory, so the next engine start keeps them, and a record no answer reads, planted there, with them."""
    repo = fixture(world)
    assert world.tessr(repo, "check", "--json").code == 0
    pid = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    shutil.rmtree(repo / ".git/tessera/index")
    answers = [world.tessr(repo, *query).out for query in QUERIES]
    assert json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"] == pid, \
        "the engine restarted, so the index was not rebuilt under a running engine"
    root = index_root(repo)
    rebuilt = index_files(repo)
    assert rebuilt, f"the running engine wrote no record under {root} after its index was deleted"
    world.tessr(repo, "system", "engine", "stop")
    unread = root / "nodes" / f"{'f' * 64}.json"
    unread.write_bytes(b'{"key":{"planted":true},"value":"a record no answer reads"}\n')
    stats = {name: _inode(root / name) for name in rebuilt}
    again = [world.tessr(repo, *query).out for query in QUERIES]
    assert again == answers, "the restarted engine answered differently"
    assert unread.exists(), "the engine start deleted a record of its own build"
    rewritten = sorted(name for name, before in stats.items() if _inode(root / name) != before)
    assert rewritten == [], f"the engine start deleted the index again: {len(rewritten)} of {len(stats)} records " \
        f"were written anew (inode changed), e.g. {rewritten[:3]}"


def _inode(path: Path) -> int | None:
    """A file's inode: a record deleted and written again by a rename changes it (a read sets its modification time,
    ADR-6.2, so the time tells nothing)."""
    try:
        return path.stat().st_ino
    except FileNotFoundError:
        return None
