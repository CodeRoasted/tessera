"""An engine whose package changed on disk after it started serves no request and stops (AC-522,
ADR-3.3.15): it compares its build with the package on disk at each request, by a stat witness of the files the build
digest reads, and the digest again only when that witness differs.

The end-to-end clauses run the package from a copy (`support.builds.Copy`): its engine is started by a command of the
copy's build, then the copy is edited, then a client of the build the engine was started with, which computed its build
before the edit, sends its request. The refusal's own bytes (its status, its `found`, its drained body) are read on a
raw socket from the real engine served on a thread of the test (`support.serving`), its package directory a copy too."""

from __future__ import annotations

import errno
import json
import os
import socket
import subprocess
import time
from pathlib import Path

import pytest

import tessr
from support.builds import Copy, STOP_ALLOWANCE_SECONDS, engine_left_serving, engine_serving, engine_stopped
from support.brief import brief_repo
from support.lsp import TIMEOUT, Session, citations_of
from support.serving import credential, recording_closes, serve_in_thread, stop_served
from support.world import EXAMPLE_REGISTRIES, INTERPRETER, INTERPRETER_ENV, package_copy
from tessr import API_VERSION
from tessr.engine import engine as engine_module
from tessr.foundation import wire
from tessr.foundation.lock import held
from tessr.foundation.wire import BUILD_HEADER, build_digest

SECONDS = 30.0
"""How long a socket or a process of the test waits; past it the test fails on what it awaited."""

READY_ENV = "TESSR_TEST_READY"
WAITING_CLIENT = ("import os, sys\n"
                  "import tessr.doors.cli\n"
                  "import tessr.doors.client\n"
                  "from tessr.foundation.wire import build_digest\n"
                  "build_digest()\n"
                  f"open(os.environ[{READY_ENV!r}], 'w').close()\n"
                  "sys.stdin.readline()\n"
                  "raise SystemExit(tessr.doors.cli.main(sys.argv[1:]))\n")
"""`tessr <argv>` as a client of the build its process imported: its modules loaded and its build taken, the file `READY_ENV` names created, then, once a
line is read on its standard input, its command run. Its build is the package's before an edit made meanwhile, as for a
command that started before an upgrade and reaches its engine after it."""

CHANGES = {
    # A module the engine imported at its start, rewritten at its own length.
    "an imported module rewritten": lambda copy: copy.rewrite("engine/service.py"),
    # A module no request of the engine imports: a door's.
    "a module never imported rewritten": lambda copy: copy.edit("doors/mcp.py"),
    # The version alone, which lives outside the package directory (ADR-3.2).
    "the version alone": lambda copy: copy.bump_version(),
}


def served_clone(world, monkeypatch) -> tuple[Copy, Path, Path, int]:
    """The copy, a clone of a seeded remote converged by a command of the copy's build, which started its engine, the
    remote, and that engine's pid."""
    copy = Copy(world, monkeypatch)
    remote = world.seeded_remote()
    clone = world.clone(remote, "a")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.err
    endpoint = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint["build"] == copy.own, endpoint
    return copy, clone, remote, endpoint["pid"]


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def worktree(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def stale_client(world, clone: Path, change, copy: Copy, *argv: str) -> subprocess.CompletedProcess:
    """`tessr <argv>` in `clone` by a client of the copy's build before `change`, its request sent after it."""
    ready = world.root / "client-ready"
    proc = subprocess.Popen([INTERPRETER, "-c", WAITING_CLIENT, *argv], cwd=clone,
                            env={**world.env, **INTERPRETER_ENV, READY_ENV: str(ready)}, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + SECONDS
        while not ready.exists():
            assert proc.poll() is None, f"the waiting client exited {proc.returncode} before it was ready"
            assert time.monotonic() < deadline, f"the waiting client was not ready within {SECONDS:g} s"
            time.sleep(0.01)
        change(copy)
        out, err = proc.communicate(b"\n", timeout=SECONDS)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=SECONDS)
    return subprocess.CompletedProcess(proc.args, proc.returncode, out.decode("utf-8"), err.decode("utf-8"))


def stop_line(clone: Path, pid: int) -> str:
    lines = (clone / ".git/tessera/engine.log").read_text("utf-8", "replace").splitlines()
    stops = [line for line in lines if f"tessr engine {pid}: stopping, " in line]
    assert len(stops) == 1, f"the engine {pid} wrote {len(stops)} stop lines:\n" + "\n".join(lines[-20:])
    return stops[0]


@pytest.mark.parametrize("change", list(CHANGES))
@pytest.mark.parametrize("argv", [("status",), ("mint", "dec", "Late")], ids=["a read", "a mint"])
def test_ac522_a_client_of_the_engine_s_build_is_refused_and_the_engine_stops_naming_three_builds(
        world, monkeypatch, change, argv):
    """The client fails `E-CLIENT-STALE`, `expected` its build and `found` the package's, and starts no engine; no ref
    of the clone or of its remote moved and no file of the working tree changed; within `STOP_ALLOWANCE_SECONDS` of the
    refusal no process holds the engine lock, and the engine's stop line names the client's build, its own and the
    package's."""
    copy, clone, remote, pid = served_clone(world, monkeypatch)
    before = refs(world, clone), refs(world, remote), worktree(clone)
    result = stale_client(world, clone, CHANGES[change], copy, *argv)
    assert result.returncode != 0 and "E-CLIENT-STALE" in result.stderr, (result.stdout, result.stderr)
    assert f"build {copy.own}" in result.stderr and f"build {copy.edited}" in result.stderr, result.stderr
    assert engine_stopped(clone), f"the engine {pid} still holds its lock {STOP_ALLOWANCE_SECONDS} s after the refusal"
    assert not (clone / ".git/tessera/engine.json").exists(), "a stale client started an engine"
    assert (refs(world, clone), refs(world, remote), worktree(clone)) == before, "a refused request wrote"
    line = stop_line(clone, pid)
    assert f"a client of build {copy.own} was refused" in line, line
    assert f"this engine is of build {copy.own}" in line and f"the package on disk of build {copy.edited}" in line, line


def hover_card(session: Session, repo: Path) -> dict:
    """The hover answer at the fixture's first Citation: a card, read from the engine."""
    path, line, column, _ = citations_of(repo)[0]
    return session.call("textDocument/hover", session.at(path, line, column + 1))


def test_ac522_a_language_server_of_the_old_build_exits_2_and_one_of_the_new_build_is_served(
        world, monkeypatch):
    """A session whose open buffer was judged before the edit answers its next request `null`, shows `E-CLIENT-STALE`
    once and exits with status 2; a session started after the edit is served by an engine of the package's build."""
    copy = Copy(world, monkeypatch)
    repo = brief_repo(world)
    session = Session(world, repo)
    path = citations_of(repo)[0][0]
    session.open(path)
    first = hover_card(session, repo)
    assert first.get("result") is not None, first
    pid = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    copy.edit("engine/service.py")
    answered = hover_card(session, repo)
    assert answered.get("result", "absent") is None and "error" not in answered, answered
    assert session.proc.wait(timeout=TIMEOUT) == 2, session.errors.whole().decode()
    while session.incoming.get(timeout=TIMEOUT) is not None:
        pass
    for stream in (session.proc.stdin, session.proc.stdout, session.proc.stderr):
        stream.close()
    shown = [json.loads(body)["params"]["message"] for body in session.transcript
             if json.loads(body).get("method") == "window/showMessage"]
    assert len(shown) == 1 and "E-CLIENT-STALE" in shown[0], shown
    assert f"build {copy.own}" in shown[0] and f"build {copy.edited}" in shown[0], shown
    assert engine_stopped(repo), f"the engine {pid} of the old build still serves"
    fresh = Session(world, repo)
    assert hover_card(fresh, repo).get("result") is not None, "the session of the package's build is not served"
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint["build"] == copy.edited and endpoint["pid"] != pid, endpoint
    fresh.close()


SAME_BYTES = {
    "touched": lambda path: os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10**9)),
    "rewritten with its own bytes": lambda path: path.write_bytes(path.read_bytes()),
}


@pytest.mark.parametrize("how", list(SAME_BYTES))
def test_ac522_a_file_touched_or_rewritten_with_its_own_bytes_leaves_the_engine_serving(
        world, monkeypatch, how):
    """The witness differs, the digest taken again equals the engine's build: the next request is answered, by the
    same engine, which took no stop, and so is the one after it."""
    copy, clone, _, pid = served_clone(world, monkeypatch)
    for relative in ("engine/service.py", "doors/mcp.py"):
        SAME_BYTES[how](copy.package / relative)
    for _ in range(2):
        status = world.tessr(clone, "status")
        assert status.code == 0, status.err
        assert engine_left_serving(clone, pid), f"the engine {pid} stopped for a file {how}"


# -- the refusal's bytes, from the engine served in the test's process ---------------------------------------------

def copied_package(world, monkeypatch) -> Path:
    """The package the in-process engine reads its build from on disk: a copy of the tree under test, byte for byte,
    so of this process's build, with its `pyproject.toml` beside it."""
    package = package_copy(world.root / "on-disk") / "tessr"
    monkeypatch.setattr(wire, "PACKAGE", package)
    monkeypatch.setattr(tessr, "PACKAGE_DIRECTORY", package)
    assert wire.package_digest() == build_digest(), "the copy is not of this process's build"
    return package


def head(port: int, method: str, path: str, headers: dict[str, str], length: int) -> bytes:
    lines = [f"{method} {path} HTTP/1.1", f"Host: 127.0.0.1:{port}", f"X-Tessera-API: {API_VERSION}",
             f"{BUILD_HEADER}: {build_digest()}", "Content-Type: application/json", "Connection: close",
             f"Content-Length: {length}", *(f"{name}: {value}" for name, value in headers.items())]
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")


def answered(port: int, data: bytes) -> tuple[int, dict]:
    """`data` sent at once, the answer read to the engine's close: its status and its JSON body."""
    with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
        sock.sendall(data)
        answer = b""
        while chunk := sock.recv(65536):
            answer += chunk
    status = int(answer.split(b" ", 2)[1])
    return status, json.loads(answer.partition(b"\r\n\r\n")[2] or b"{}")


def test_ac522_the_refusal_is_409_before_the_body_is_read_its_found_the_package_s_build(
        world, monkeypatch):
    """A read whose body, `REFUSED_BODY_BYTES` long, more than the engine reads with the head, is sent at once,
    without asking for the go-ahead: `E-ENGINE-VERSION`, status 409, its `expected` the engine's build and its `found`
    the package's; its body read and dropped after the refusal, so the connection closes with nothing unread (no
    reset, which macOS reads as a lost answer); then the engine stops."""
    package = copied_package(world, monkeypatch)
    unread, errors, closed = recording_closes(monkeypatch)
    repo = world.repo("local")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    served = serve_in_thread(world, monkeypatch, repo)
    engine = served.engine
    rewritten = package / "engine/service.py"
    rewritten.write_bytes(rewritten.read_bytes() + b"# rewritten\n")
    found = wire.package_digest()
    body = b"x" * engine_module.REFUSED_BODY_BYTES
    status, payload = answered(engine.port, head(engine.port, "POST", "/v1/list",
                                                 credential(engine.key, engine.clone, "POST", "/v1/list"),
                                                 len(body)) + body)
    assert closed.wait(SECONDS), "the engine never closed the refused connection"
    assert status == 409 and payload["error"]["code"] == "E-ENGINE-VERSION", payload
    assert payload["error"]["found"] == f"build {found}", payload
    assert payload["error"]["expected"] == f"the package on disk of build {build_digest()}", payload
    assert (unread, errors) == ([0], []), f"bytes left unread at the close {unread}, errors {errors}"
    served.thread.join(STOP_ALLOWANCE_SECONDS)
    assert not served.thread.is_alive() and not held(repo / ".git/tessera/engine.lock"), \
        f"the engine still serves {STOP_ALLOWANCE_SECONDS} s after its refusal"


def test_ac522_shutdown_is_served_by_an_engine_whose_package_changed(world, monkeypatch):
    package = copied_package(world, monkeypatch)
    repo = world.repo("local")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    served = serve_in_thread(world, monkeypatch, repo)
    engine = served.engine
    (package / "doors/mcp.py").write_bytes((package / "doors/mcp.py").read_bytes() + b"\n")
    status, payload = answered(engine.port, head(engine.port, "POST", engine_module.SHUTDOWN_PATH,
                                                 credential(engine.key, engine.clone, "POST",
                                                            engine_module.SHUTDOWN_PATH), 0))
    assert status == 200 and "error" not in payload, payload
    served.thread.join(STOP_ALLOWANCE_SECONDS)
    assert not served.thread.is_alive(), f"the engine still serves {STOP_ALLOWANCE_SECONDS} s after its shutdown"
    assert not engine_serving(repo)


def test_ac522_a_package_that_cannot_be_read_for_want_of_a_descriptor_leaves_the_engine_serving(world, monkeypatch):
    """Measured on 2026-12-08 in the suite's AC-244 flood: out of descriptors, the digest's read of `pyproject.toml`
    failed `EMFILE`, and the engine refused and stopped as if its package had changed. A read that fails for another
    cause than a package gone proves no change: the request is answered, by the same engine, and the next one reads the
    package again."""
    copied_package(world, monkeypatch)
    repo = world.repo("local")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    served = serve_in_thread(world, monkeypatch, repo)
    engine = served.engine
    reads: list[int] = []

    def exhausted() -> str:
        reads.append(1)
        raise OSError(errno.EMFILE, "Too many open files", "pyproject.toml")

    digest = engine_module.package_digest
    monkeypatch.setattr(engine_module, "package_digest", exhausted)
    for _ in range(2):
        status, payload = answered(engine.port, head(engine.port, "GET", "/v1/status",
                                                     credential(engine.key, engine.clone, "GET", "/v1/status"), 0))
        assert status == 200 and "error" not in payload, payload
    assert len(reads) == 2, f"each request read the package again: {len(reads)} reads"
    assert served.thread.is_alive(), "the engine stopped on a read that proves no change"
    monkeypatch.setattr(engine_module, "package_digest", digest)
    stop_served(repo, served.thread)
