"""A scan worker the OS refuses to start (ADR-3.2, AC-244): the read that needed it is answered `E-ENGINE-EXHAUSTED`,
exit 2, naming the OS error, as a refused git process is; never `E-ENGINE-INTERNAL`, and no file is scanned on the
request's thread instead. Once the OS starts workers again, the same read answers as one never refused. The refusal
is injected where a worker process starts, in the engine served on a thread of the test."""

from __future__ import annotations

import errno
import multiprocessing.context
import os
import shutil

from support.brief import brief_repo
from support.serving import serve_in_thread
from tessr.citations import citations, scanpool
from tessr.registries.index import INDEX_DIR

STARTS = [name for name in ("ForkServerProcess", "SpawnProcess") if hasattr(multiprocessing.context, name)]
"""The process classes a scan worker starts as: forkserver's on Linux, spawn's elsewhere."""


def test_ac589_a_scan_worker_the_os_refuses_is_exhausted_and_no_file_is_scanned_on_the_thread(world, monkeypatch):
    repo = brief_repo(world, "refused")
    serve_in_thread(world, monkeypatch, repo)
    shutil.rmtree(repo / ".git/tessera" / INDEX_DIR, ignore_errors=True)
    scanpool.POOL.end()
    refused: list[str] = []
    on_thread: list[str] = []
    scan_record = citations._scan_record

    def refuse(process_obj):
        refused.append(type(process_obj).__name__)
        raise BlockingIOError(errno.EAGAIN, os.strerror(errno.EAGAIN))

    def scanned_here(path, *args, **kwargs):
        on_thread.append(path)
        return scan_record(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        for name in STARTS:
            patch.setattr(getattr(multiprocessing.context, name), "_Popen", staticmethod(refuse))
        patch.setattr(citations, "_scan_record", scanned_here)
        asked = world.tessr(repo, "check", "--json")
    assert refused, "no scan worker was asked for"
    assert not on_thread, f"refused its workers, the engine scanned {len(on_thread)} files on the thread: {on_thread}"
    assert asked.code == 2, (asked.code, asked.out, asked.err)
    error = asked.error()
    assert error["code"] == "E-ENGINE-EXHAUSTED", error
    assert "(EAGAIN), in a read, which changed nothing; out of processes; " in error["found"], error["found"]
    assert "Traceback" not in error["found"], error["found"]
    again = world.tessr(repo, "check", "--json")
    shutil.rmtree(repo / ".git/tessera" / INDEX_DIR, ignore_errors=True)
    scanpool.POOL.end()
    never = world.tessr(repo, "check", "--json")
    assert (again.code, again.out) == (never.code, never.out), (
        f"the check after the refusal differs from one never refused:\n{again.out[:2000]}\n{never.out[:2000]}")
