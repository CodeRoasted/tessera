"""AC-190: two threads of one engine writing one derived-index record 1 000 times each leave a record equal to one of
the values written and no temporary file (the temporary name carries the thread; on Windows a replace refused while the
other thread's replace holds the record is retried)."""

from __future__ import annotations

import threading

from support.world import WAIT_SECONDS, joined
from tessr.registries.index import TEMPORARY_SUFFIX, DerivedIndex

WRITES = 1000
KEY = {"engine": "test", "bytes": "ab" * 32, "entry": "DEC-1"}


def test_ac190_two_threads_writing_one_record(tmp_path):
    index = DerivedIndex(tmp_path)
    values = [{"writer": writer, "payload": "x" * (40 + writer)} for writer in range(2)]
    start = threading.Barrier(2)
    failures: list[BaseException] = []

    def write(value: dict) -> None:
        try:
            start.wait(timeout=WAIT_SECONDS)
            for _ in range(WRITES):
                index.put("nodes", KEY, value)
        except BaseException as exc:
            failures.append(exc)

    writers = [threading.Thread(target=write, args=(value,)) for value in values]
    for writer in writers:
        writer.start()
    for writer in writers:
        joined(writer, f"a writer of {WRITES} records")
    assert failures == [], f"a writer failed: {failures}"
    reread = DerivedIndex(tmp_path)
    assert reread.get("nodes", KEY) in values, f"the record holds {reread.get('nodes', KEY)!r}"
    leftovers = sorted(path.name for path in (tmp_path / "index").rglob(f"*{TEMPORARY_SUFFIX}"))
    assert leftovers == [], f"temporary files left: {leftovers}"
