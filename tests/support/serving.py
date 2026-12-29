"""The clone's real engine, `serve` itself, on a thread of the test's process: it takes the clone's engine lock, writes
its endpoint file and serves its HTTP door, so a client of another process finds it as it finds a started engine, while
the test holds the `Engine` it built and may give it a handler that misbehaves at a named point. `world` stops it at
teardown like any engine of its clones (`World.stop_all`), and a test that ends it sooner does it the same way
(`stop_served`): `tessr system engine stop` waits for the process `engine.json` names, the test's own here. An engine a test builds itself, over a service it built or
altered, is run and stopped as `serve` runs and stops one (`run_engine`, `stop_engine`), with no endpoint file and no
lock: the test reaches it at its port."""

from __future__ import annotations

import json
import os
import secrets
import socket
import sys
import threading
import time
import traceback
from collections.abc import Mapping
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable

from support.world import EXAMPLE_REGISTRIES, LAZY_FETCH_ENV
from tessr.doors.client import Client
from tessr.engine import connections
from tessr.engine import engine as engine_module
from tessr.engine import service as service_module
from tessr.engine.connections import Connection
from tessr.foundation import environment
from tessr.foundation.environment import Caller
from tessr.foundation.settings import IDLE_ENV
from tessr.foundation.wire import (GIT_DIR_HEADER, NONCE_BYTES, NONCE_HEADER, PROOF_SCHEME, build_digest, client_proof,
                                   engine_proof, git_dir_header)

READY_SECONDS = 30.0
"""How long the engine's thread may take to write its endpoint file; past it the test fails."""
STOP_SECONDS = 60.0
"""How long an engine `stop_engine` stops may take to end its server's loop; past it the test fails."""


STUB_CLONE = ("0" * 32, Path(__file__).resolve().parent.as_posix())
"""The clone id and `$GIT_DIR` an engine a test builds over a stub service records (ADR-3.2): a directory that stands
for the session, this module's own, whose device and inode the engine judges a proven request by."""


def local_clone(world) -> Path:
    """A repository with the example configuration and no remote: its ledger is local."""
    repo = world.repo("local")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    return repo


def proven_by(key: str, clone: tuple[str, str], nonce: str) -> str:
    """The engine's proof for a `credential` of `clone` under `nonce`: over the `X-Tessera-Git-Dir` value it
    sent."""
    return engine_proof(key, nonce, clone[0], git_dir_header(clone[1]))


def credential(key: str, clone: tuple[str, str], method: str, path: str) -> dict[str, str]:
    """The credential a client of this build sends its engine: its proof of `key` for `clone`, the clone id
    and canonical `$GIT_DIR` of the engine's clone (`clone_of`, or an `Engine`'s own), `method` and `path`, under a
    nonce drawn for the request, as `Authorization` and `X-Tessera-Nonce`."""
    nonce = secrets.token_hex(NONCE_BYTES)
    named = git_dir_header(clone[1])
    return {"Authorization": f"{PROOF_SCHEME} {client_proof(key, nonce, clone[0], named, method, path)}",
            NONCE_HEADER: nonce, GIT_DIR_HEADER: named}


OF_ITS_OWN = frozenset({"PWD", "OLDPWD", "SHLVL", "_", "GIT_COMMITTER_DATE", "GIT_INDEX_FILE"})
"""The variables that a request's `environment` leaves out (UGD-21.4.3)."""
RUNS_NO_GIT = frozenset({("POST", "/v1/shutdown"), ("GET", "/v1/engine"), ("GET", "/v1/door"), ("POST", "/v1/door")})
"""The requests of a clone's engine that bring no environment (UGD-21.4.3)."""


def bringing(worktree: Path, body: dict[str, Any] | None = None, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """`body` and the two fields that every request which runs git brings (UGD-21.4.3): the variables of `env`, this
    process's where it is not given, and the working tree `worktree`."""
    variables = {name: value for name, value in (os.environ if env is None else env).items() if name not in OF_ITS_OWN}
    return {**(body or {}), "environment": variables, "worktree": os.path.abspath(worktree)}


def as_a_command(worktree: Path, env: Mapping[str, str] | None = None) -> Caller:
    """What the engine makes of a request that brings `env`, this process's variables where it is not given, and
    `worktree`: with its `asking()`, a `Service` of the test's own is made, and serves, for a command of those variables
    (ADR-3.2.2)."""
    sent = bringing(worktree, None, env)
    variables, tree = sent["environment"], sent["worktree"]
    return Caller(environment.Environment(environment.digest(variables, tree), tree), variables)


def asked_of(engine: Any, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """`body` as a client of the clone's working tree sends it to `engine`: with what `bringing` adds, save to an endpoint
    or an engine that runs no git."""
    if (method, path) in RUNS_NO_GIT or engine.environments is None:
        return body
    return bringing(engine.service.worktree, body)


def answering(engine: Any) -> Any:
    """The `Service` of `engine` that answers what this process asks in its working tree: the engine keeps one for each
    environment, and none answers for the one it started with (ADR-3.2.2). A test that times or counts its work reaches
    it here."""
    with engine.asked_by("GET", "/v1/status", bringing(engine.service.worktree)):
        return engine.service


def serving_endpoint(world, repo: Path) -> dict[str, Any]:
    """The `engine.json` of the clone's engine, an engine of this build that holds the clone's lock: started by
    `tessr status` only when none such serves, so a test's run of direct requests pays one spawn, not one a request."""
    endpoint = repo / ".git/tessera/engine.json"

    def read() -> dict[str, Any] | None:
        try:
            return json.loads(endpoint.read_text("utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    info = read()
    if info is None or info.get("build") != build_digest() or not Client(repo).engine_running():
        started = world.tessr(repo, "status")
        assert started.code == 0, started.err
        info = read()
    assert info is not None and info["build"] == build_digest(), f"the engine must be of this build: {info}"
    return info


class Served:
    """The engine `serve` built (`engine`), the thread `serve` runs on (`thread`), and what `serve` returned once it
    returned (`returned`)."""

    def __init__(self, engine: Any, thread: threading.Thread, returned: list[int]):
        self.engine = engine
        self.thread = thread
        self.returned = returned


class _ServesOnItsThreads:
    """`environment`'s flag that this process serves, true on the threads of the engine alone: the one that raised it and
    each one started, at any remove, from it. A test's process is an engine and its clients at once, and in the product
    those are processes apart: the engine's threads run nothing in the process's own environment (ADR-3.2.2), while a
    test's own thread, and any it starts, is a client, whose environment is the process's."""

    def __init__(self, monkeypatch):
        self._raised_by: threading.Thread | None = None
        self._descends = "_tessr_test_started_by"
        start = threading.Thread.start

        def noting(thread: threading.Thread) -> None:
            setattr(thread, self._descends, threading.current_thread())
            start(thread)

        monkeypatch.setattr(threading.Thread, "start", noting)

    def set(self) -> None:
        self._raised_by = threading.current_thread()

    def clear(self) -> None:
        self._raised_by = None

    def is_set(self) -> bool:
        if self._raised_by is None:
            return False
        thread: threading.Thread | None = threading.current_thread()
        while thread is not None:
            if thread is self._raised_by:
                return True
            thread = getattr(thread, self._descends, None)
        return False


def serve_in_thread(world, monkeypatch, repo: Path, engine_class: type | None = None,
                    handler: Callable[[type, Any], type] | None = None, idle_seconds: float | None = None) -> Served:
    """`serve(repo)` on a daemon thread, the engine built of `engine_class` (the engine's own by default) and, when
    `handler` is given, answered by `handler(make_handler(engine), engine)`. Returns once the endpoint file names this
    process: a read of it is tried again while it is absent, half written, or, on Windows, held by the rename that
    replaces it, which refuses the read with `PermissionError`. Its lazy fetch and its session's fetch are given the
    world's deadline, as a spawned engine's are (`LAZY_FETCH_ENV`), or the product's when the world keeps it."""
    if LAZY_FETCH_ENV in world.env:
        monkeypatch.setattr(engine_module, "LAZY_FETCH_SECONDS", float(world.env[LAZY_FETCH_ENV]))
        monkeypatch.setattr(service_module, "SESSION_FETCH_SECONDS", float(world.env[LAZY_FETCH_ENV]))
    if idle_seconds is not None:
        monkeypatch.setenv(IDLE_ENV, str(idle_seconds))
    monkeypatch.setattr(environment, "_SERVING", _ServesOnItsThreads(monkeypatch))
    built: list[Any] = []

    class Recorded(engine_class or engine_module.Engine):
        def __init__(self, *args: Any, **kwargs: Any):
            super().__init__(*args, **kwargs)
            built.append(self)

    monkeypatch.setattr(engine_module, "Engine", Recorded)
    if handler is not None:
        make = engine_module.make_handler
        monkeypatch.setattr(engine_module, "make_handler", lambda engine: handler(make(engine), engine))
    returned: list[int] = []
    raised: list[str] = []

    def run() -> None:
        try:
            returned.append(engine_module.serve(repo))
        except BaseException:
            raised.append(traceback.format_exc())
            raise

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    endpoint = repo / ".git/tessera/engine.json"
    deadline = time.monotonic() + READY_SECONDS
    while True:
        try:
            if json.loads(endpoint.read_text("utf-8")).get("pid") == os.getpid():
                break
        except (FileNotFoundError, PermissionError, json.JSONDecodeError):
            pass
        assert thread.is_alive(), (f"serve raised before it wrote its endpoint file:\n{raised[0]}" if raised else
                                   f"serve returned {returned} before it wrote its endpoint file")
        assert time.monotonic() < deadline, f"no endpoint file of this process {READY_SECONDS:.0f} s after serve began"
        time.sleep(0.01)
    if repo not in world.clones:
        world.clones.append(repo)
    return Served(built[0], thread, returned)


def stop_served(repo: Path, thread: threading.Thread, seconds: float = STOP_SECONDS) -> None:
    """End an engine served on `thread` of the test's process as the suite's teardown ends one (ADR-3.3.14): its stop
    request sent, then the clone's engine lock released, then the serving thread ended. `tessr system engine stop`
    waits for the process `engine.json` names, which here is the test's own and outlives the engine, so it would wait
    out its bound and refuse `E-ENGINE-STOP` on Windows, a refusal its own test holds (AC-192)."""
    from support.world import ask_to_stop
    from tessr.foundation.lock import held

    client = Client(repo)
    deadline = time.monotonic() + seconds
    while ask_to_stop(client) is None:
        assert time.monotonic() < deadline, f"no stop sent to the in-process engine within {seconds:.0f} s"
        time.sleep(0.01)
    lock = repo / ".git/tessera/engine.lock"
    while held(lock):
        assert time.monotonic() < deadline, f"the in-process engine kept its lock {seconds:.0f} s after its stop"
        time.sleep(0.01)
    thread.join(max(0.0, deadline - time.monotonic()))
    assert not thread.is_alive(), f"the in-process engine's thread still runs {seconds:.0f} s after its stop"


def run_engine(engine: Any) -> threading.Thread:
    """`engine`'s threads started and its HTTP door served on a thread of the test, as `serve` starts them; the thread
    its server's loop runs on."""
    engine.server = engine_module._Server(("127.0.0.1", 0), engine_module.make_handler(engine))
    engine.port = engine.server.server_address[1]
    engine.start()
    serving = threading.Thread(target=engine.server.serve_forever, daemon=True)
    serving.start()
    return serving


def stop_engine(engine: Any, serving: threading.Thread) -> None:
    """`engine`, run by `run_engine`, stopped as a `shutdown` stops it, unless it was stopped already: its server's loop
    returned, its server closed, every thread it started ended (`Engine.end`), and every connection a stop was answered
    on closed (`_Server.let_go`), as `serve` closes them once it holds no lock."""
    engine.queue.put((engine_module.Stop("the test is over"), Future(), engine_module.Progress("shutdown")))
    serving.join(STOP_SECONDS)
    assert not serving.is_alive(), f"the engine's loop still runs {STOP_SECONDS:.0f} s after its stop was queued"
    engine.server.server_close()
    engine.end()
    engine.server.let_go()


class SelfShutdownUnreported(connections.WATCHING):
    """The engine's selector as Windows' `select` behaves: a socket its own side shut down is never reported ready,
    where Linux's `poll` reports it readable at once (measured 2026-12-03 on the AC-192 machine, Windows 11 build
    26300, CPython 3.12.10: a `select` over a socket another thread shut down returned at its 3 s timeout with nothing
    ready; on Linux, 0.30 s after the shutdown, the socket ready). So the engine learns of a connection it closed only
    by telling the selector watching it. A wait that finds only such sockets ready pauses 10 ms instead of spinning."""

    def select(self, timeout=None):
        ready = super().select(timeout)
        reported = [(key, events) for key, events in ready
                    if not (isinstance(key.data, Connection) and key.data.closed is not None)]
        if ready and not reported:
            time.sleep(0.01)
        return reported


def recording_closes(monkeypatch) -> tuple[list[int | str], list[BaseException], threading.Event]:
    """The bytes left unread on each connection the engine closes, peeked as its socket is closed, and every error a
    connection's thread raised: a socket closed with bytes unread is reset, and on macOS a reset drops what its peer had
    not read yet, the refusal before it included."""
    unread: list[int | str] = []
    errors: list[BaseException] = []
    closed = threading.Event()
    close = engine_module._Server.close_request

    def recording(self, request):
        request.setblocking(False)
        try:
            unread.append(len(request.recv(65536, socket.MSG_PEEK)))
        except BlockingIOError:
            unread.append(0)
        except OSError as exc:
            unread.append(repr(exc))
        close(self, request)
        closed.set()

    monkeypatch.setattr(engine_module._Server, "close_request", recording)
    monkeypatch.setattr(engine_module._Server, "handle_error", lambda self, request, address: errors.append(
        sys.exc_info()[1]))
    return unread, errors, closed
