"""Proof of support.lsp's `Session`: it reads the door's standard error as the door writes it, so a door that writes
more than a pipe holds is never blocked by its test. A door writes each engine failure there (UGD-5), 654 bytes on
Linux and about 860 on Windows with this test's paths, and a pipe holds 64 KiB on Linux and 4 KiB on Windows: here 200
reads fail, about 130 KB, which no pipe of either OS holds. Determinism: every read fails at once, its engine unable to start; no assertion reads a time."""

from __future__ import annotations

from support.brief import brief_repo
from support.lsp import Session

READS = 200


def test_a_session_reads_the_door_s_error_stream_as_it_is_written(world):
    repo = brief_repo(world)
    session = Session(world, repo)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    (repo / ".git/tessera/engine.log").unlink(missing_ok=True)
    (repo / ".git/tessera/engine.log").mkdir()  # the client's start of an engine fails at once
    at = {"textDocument": {"uri": (repo / "README.md").as_uri()}, "position": {"line": 2, "character": 26}}
    for read in range(READS):
        assert session.request("textDocument/hover", at) is None, f"read {read + 1} of {READS}"
    session.close()
    written = session.errors.whole()
    assert written.count(b"error[E-ENGINE-UNREACHABLE]") == READS and len(written) > 64 * 1024, (
        f"{READS} failures written to standard error, more than a pipe holds: {len(written)} bytes")
