"""AC-14 one engine per clone, started on demand; transport guards and idle stop; AC-183 one start deadline."""

from __future__ import annotations

import http.client
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support.builds import (CLI_MODULES, CLIENT_MODULES, HELP_MODULES, build_environments, build_of, engine_stopped,
                            loaded_modules, version_bumped)
from support.serving import STUB_CLONE, answering, asked_of, bringing, credential, local_clone, run_engine, stop_engine
from support.world import WAIT_SECONDS, clone_of, path_first, shortened_client_waits, write_sitecustomize
from tessr.doors.client import START_INTERVAL_SECONDS, START_TIMEOUT_SECONDS
from tessr.foundation.lock import held
from tessr.foundation.notes import UNREACHABLE, absent_output
from tessr.foundation.runtime import lock_holder_step
from tessr.foundation.wire import canonical_json


def endpoint(clone):
    return json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))


def test_ac14_second_engine_exits_and_cli_uses_first(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    first = endpoint(clone)
    proc = subprocess.run([sys.executable, "-m", "tessr.engine.engine", "--repo", str(clone)], env=world.env,
                          capture_output=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 1, f"second engine exit {proc.returncode}: {proc.stderr}"
    assert "another engine" in proc.stderr
    assert endpoint(clone) == first
    assert world.tessr(clone, "status").code == 0
    assert endpoint(clone)["pid"] == first["pid"]


def test_ac14_every_command_starts_an_engine_on_demand(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    commands = [("status",), ("setup", "validate",), ("setup", "validate", "--worktree"), ("setup", "converge", "--plan"), ("setup", "converge",),
                ("mint", "dec", "On demand"), ("sync",), ("setup", "agents"), ("status",)]
    for argv in commands:
        stopped = world.tessr(clone, "system", "engine", "stop")
        assert stopped.code == 0, stopped.err
        assert not (clone / ".git/tessera/engine.json").exists(), "engine stop must leave no endpoint"
        result = world.tessr(clone, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)} with no engine: exit {result.code}: {result.err}"
    stop_twice = world.tessr(clone, "system", "engine", "stop")
    assert stop_twice.code == 0 and world.tessr(clone, "system", "engine", "stop").out.strip() == "no engine running"


def test_endpoint_file_and_request_guards(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    path = clone / ".git/tessera/engine.json"
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    info = endpoint(clone)

    def call(headers):
        conn = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=10)
        conn.request("GET", "/v1/status", body=json.dumps(bringing(clone)), headers=headers)
        response = conn.getresponse()
        body = json.loads(response.read())
        conn.close()
        return response.status, body

    good = {**credential(info["key"], clone_of(clone), "GET", "/v1/status"), "X-Tessera-API": "1", "X-Tessera-Build": info["build"]}
    assert call(good)[0] == 200
    assert call({**good, "Authorization": "Bearer wrong"})[0] == 403
    assert call({k: v for k, v in good.items() if k != "Authorization"})[0] == 403
    assert call({**good, "Host": f"localhost:{info['port']}"})[0] == 403
    for other in ({"X-Tessera-API": "2"}, {"X-Tessera-Build": "0" * 64}):
        status, body = call({**good, **other})
        assert status == 409 and body["error"]["code"] == "E-ENGINE-VERSION", (other, status, body)
        assert body["error"]["next"] == "the client stops this engine and starts its own", (
            f"the engine's refusal of another build names more than the client's step (AC-242): {body['error']}")


def test_engine_stops_when_idle(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge", env={"TESSR_ENGINE_IDLE_SECONDS": "1"}).code == 0
    pid = endpoint(clone)["pid"]
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and (clone / ".git/tessera/engine.json").exists():
        time.sleep(0.1)
    assert not (clone / ".git/tessera/engine.json").exists(), "idle engine did not stop within 15 s"
    assert engine_stopped(clone), f"engine pid {pid} still holds the engine lock after its idle stop"


def test_responses_carry_coordinate_and_engine_version(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    head = world.git(clone, "rev-parse", "origin/main")
    for argv in (("status", "--json"), ("setup", "validate", "--json"), ("setup", "converge", "--json")):
        payload = world.tessr(clone, *argv).json()
        assert payload["coordinate"] == head and payload["engine_version"], payload


CLIENT_UNNEEDED = ("importlib.metadata", "tempfile")
"""Standard-library modules no CLI process of a source tree loads: the metadata reader, since the version is read from
`pyproject.toml` beside the package, and the temporary files that only the engine's git calls use (23 ms and 3 ms of
the CLI's import before they were deferred, `-X importtime`, 2026-11-15)."""
BEFORE_ENGINE_UNNEEDED = (*CLIENT_UNNEEDED, "http.client")
"""Besides, what a command line that never reaches an engine does not load: the client's HTTP."""
def test_ac310_the_client_imports_no_engine_code(world):
    """Every CLI call is a fresh process, so its imports are paid on every command: importing the CLI, `tessr
    --version`, `tessr help` and a refused command line load the CLI's modules alone (`CLI_MODULES`), and a command
    that reaches the engine adds its client's (`CLIENT_MODULES`); none loads the engine, the service, the
    configuration or the Unicode tables (measured 2026-10-25: importing tessr.doors.cli took 41 ms with them in a fresh
    container process, per call), nor the standard library's metadata reader or temporary files
    (`CLIENT_UNNEEDED`), and none before the engine loads the client's HTTP (`BEFORE_ENGINE_UNNEEDED`)."""
    probe = "import sys, tessr.doors.cli; print(' '.join(sorted(sys.modules)))"
    proc = subprocess.run([sys.executable, "-c", probe], env=world.env, capture_output=True, encoding="utf-8",
                          timeout=60)
    assert proc.returncode == 0, proc.stderr
    names = proc.stdout.split()
    loaded = [name for name in names if name.split(".")[0] == "tessr"]
    assert loaded == CLI_MODULES, f"importing tessr.doors.cli loaded {loaded}, expected exactly {CLI_MODULES}"
    unneeded = [name for name in (*BEFORE_ENGINE_UNNEEDED, "tomllib") if name in names]
    assert not unneeded, f"importing tessr.doors.cli loaded {unneeded}, none of which it needs"
    for argv in (["--version"], ["help"], ["help", "check"], ["check", "--frob"]):
        told, loaded, names = loaded_modules(argv, world.root, world.env)
        expected = HELP_MODULES if argv == ["help", "check"] else CLI_MODULES
        assert loaded == expected, f"tessr {' '.join(argv)} ({told}) loaded {loaded}, expected exactly {expected}"
        unneeded = [name for name in BEFORE_ENGINE_UNNEEDED if name in names]
        assert not unneeded, f"tessr {' '.join(argv)} ({told}) loaded {unneeded}, none of which it needs"
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    for argv in (["check"], ["status"]):
        told, loaded, names = loaded_modules(argv, clone, world.env)
        assert told.startswith("0 "), f"tessr {' '.join(argv)} in the clone: {told}"
        assert loaded == CLIENT_MODULES, \
            f"tessr {' '.join(argv)} loaded {loaded}, expected exactly {CLIENT_MODULES}"
        unneeded = [name for name in CLIENT_UNNEEDED if name in names]
        assert not unneeded, f"tessr {' '.join(argv)} loaded {unneeded}, none of which a client needs"


class _StubService:
    """A service that runs no operation: it serves under the engine's capacity, read as the real one reads it."""

    def __init__(self):
        from tessr.engine.connections import capacity

        self.limit = capacity()

    def coordinate(self):
        return "0" * 40


def _serve_in_process(engine_class, idle_seconds):
    """The engine's HTTP door and threads, in this process, over a stub service: the shape the CLI never
    exercises, used to inject failures the real service cannot be made to raise on demand."""
    import threading

    from tessr.engine.engine import _Server, make_handler

    engine = engine_class(_StubService(), "6b" * 32, STUB_CLONE, idle_seconds)
    server = _Server(("127.0.0.1", 0), make_handler(engine))
    engine.server = server
    engine.port = server.server_address[1]
    threading.Thread(target=engine.worker, daemon=True).start()
    threading.Thread(target=engine.idle_watch, daemon=True).start()
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    return engine, server, serving


def _post(engine, path):
    from tessr import API_VERSION, product_version
    from tessr.foundation.wire import build_digest

    conn = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=10)
    conn.request("POST", path, body=b"{}", headers={
        **credential(engine.key, engine.clone, "POST", path), "X-Tessera-API": str(API_VERSION),
        "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(), "Content-Type": "application/json"})
    response = conn.getresponse()
    body = json.loads(response.read())
    conn.close()
    return response.status, body


def test_a_failure_building_the_error_payload_is_internal_and_the_engine_still_idles_out():
    """A refusal whose own payload cannot be built (here: a code missing from the exit table, so its exit
    code raises) is answered E-ENGINE-INTERNAL, and the request is no longer counted in flight: the engine
    stops on its idle schedule instead of living forever."""
    from tessr.engine.engine import Engine
    from tessr.foundation.errors import Diagnostic, TesseraError

    class Failing(Engine):
        def dispatch(self, method, path, body, progress, door, client_build):
            raise TesseraError(Diagnostic("E-NOT-IN-THE-EXIT-TABLE", "engine", "injected", "x", "y", "z"))

    engine, server, serving = _serve_in_process(Failing, idle_seconds=0.5)
    try:
        status, body = _post(engine, "/v1/list")
        assert status == 500 and body["error"]["code"] == "E-ENGINE-INTERNAL", (status, body)
        assert body["exit"] == 2 and "coordinate" in body and body["engine_version"], body
        serving.join(timeout=10)
        assert not serving.is_alive(), f"engine still serving 10 s after a 0.5 s idle; in_flight={engine.in_flight}"
        assert engine.in_flight == 0, f"in_flight={engine.in_flight} after the reply"
    finally:
        if serving.is_alive():
            server.shutdown()
        server.server_close()


def test_a_side_effect_submitted_after_shutdown_is_refused_not_stranded():
    """A request admitted just before shutdown whose side effect reaches the queue after the worker has
    drained it is answered with the stopping error; were it left in the queue, its handler would wait
    forever and hold the engine's shutdown, which waits for every in-flight request."""
    import threading
    from concurrent.futures import Future

    from tessr.engine.engine import Engine, Progress, Stop
    from tessr.foundation.errors import TesseraError

    engine = Engine(_StubService(), "6b" * 32, STUB_CLONE, 600.0)
    engine.server = type("NoServer", (), {"shutdown": lambda self: None})()
    stop = Future()
    engine.queue.put((Stop("asked by the test"), stop, Progress("shutdown")))
    engine.worker()
    assert stop.result(timeout=1) == {}
    outcome = []

    def late():
        try:
            outcome.append(engine.submit(lambda: {"landed": True}, Progress("late")))
        except TesseraError as exc:
            outcome.append(exc)

    submitter = threading.Thread(target=late, daemon=True)
    submitter.start()
    submitter.join(timeout=5)
    assert not submitter.is_alive(), "a side effect submitted after shutdown was left waiting in the queue"
    assert len(outcome) == 1 and isinstance(outcome[0], TesseraError), outcome
    assert outcome[0].diagnostics[0].code == "E-ENGINE-UNREACHABLE", outcome[0]


def test_a_request_admitted_before_a_stop_is_answered_whole_before_the_server_stops():
    """A request whose headers reach the engine before a `shutdown` and whose body reaches it after is answered the
    stopping refusal, and that answer is written whole before the stop ends the server's loop. `serve` returns when
    the loop ends and the engine's process exits with it, killing every handler thread: an answer still being written
    then loses its body, and the client reads the headers, then the end of the stream (`IncompleteRead`, 0 bytes of
    the refusal's 254). The answer is held between its headers and its body until the stop either ends the loop,
    which it must not do first, or counts the request in flight, the count the stop waits on; no clock decides."""
    import threading

    from tessr import API_VERSION, product_version
    from tessr.engine.engine import SHUTDOWN_PATH, Engine, _Server, make_handler
    from tessr.foundation.wire import STOPPING_MESSAGE, build_digest

    class Service(_StubService):
        """Every member the dispatch table names, so that `shutdown` reaches the queue."""

        def __getattr__(self, name):
            return lambda *args, **kwargs: {}

    engine = Engine(Service(), "6b" * 32, STUB_CLONE, 600.0)
    order: list[str] = []
    accepted, shut_down, stopped = threading.Event(), threading.Event(), threading.Event()

    class Held(make_handler(engine)):
        def setup(self):
            super().setup()
            accepted.set()

        def _handle(self, method):
            super()._handle(method)
            if self.path == SHUTDOWN_PATH:
                shut_down.set()

        def end_headers(self):
            super().end_headers()
            if self.path == "/v1/status":
                while not stopped.is_set():
                    with engine.activity_lock:
                        if engine.in_flight:
                            break
                    stopped.wait(0.01)

        def _reply(self, status, payload):
            super()._reply(status, payload)
            if self.path == "/v1/status":
                order.append("answered")

    server = _Server(("127.0.0.1", 0), Held)
    engine.server = server
    engine.port = server.server_address[1]
    end_loop = server.shutdown

    def shutdown():
        order.append("stopped")
        stopped.set()
        end_loop()

    server.shutdown = shutdown
    threading.Thread(target=engine.worker, daemon=True).start()
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    headers = {"X-Tessera-API": str(API_VERSION), "X-Tessera-Engine": product_version(),
               "X-Tessera-Build": build_digest(), "Content-Type": "application/json"}
    late = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=30)
    stop = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=30)
    try:
        late.putrequest("POST", "/v1/status")
        for name, value in {**headers, **credential(engine.key, engine.clone, "POST", "/v1/status"), "Content-Length": "2"}.items():
            late.putheader(name, value)
        late.endheaders()
        assert accepted.wait(timeout=30), "the engine never accepted the request"
        stop.request("POST", SHUTDOWN_PATH, body=b"{}", headers={**headers, **credential(engine.key, engine.clone, "POST", SHUTDOWN_PATH)})
        answer = stop.getresponse()
        assert answer.status == 200, (answer.status, answer.read())
        answer.read()
        stop.close()
        assert shut_down.wait(timeout=30), "the shutdown request was never finished"
        late.send(b"{}")
        response = late.getresponse()
        body = json.loads(response.read())
        late.close()
        assert response.status == 503 and body["error"]["message"] == STOPPING_MESSAGE, (response.status, body)
        serving.join(timeout=30)
        assert not serving.is_alive(), "the engine did not stop once the request was answered"
        assert order == ["answered", "stopped"], f"the server's loop ended before the answer was whole: {order}"
    finally:
        late.close()
        if serving.is_alive():
            end_loop()
        server.server_close()
        server.let_go()


# -- AC-14.b internal failure phases, and the coordinate an operation read (UGD-21, amended) --------

def _real_engine(repo):
    """The engine's HTTP door and threads in this process over the clone's real service, so a fault can be
    injected at a named point of one operation; with the thread its server's loop runs on."""
    from tessr.engine.engine import Engine
    from tessr.engine.service import Service

    engine = Engine(Service(repo), "6b" * 32, clone_of(repo), 600.0)
    return engine, run_engine(engine)


def _send(engine, method, path, body):
    from tessr import API_VERSION, product_version
    from tessr.foundation.wire import build_digest

    conn = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=30)
    conn.request(method, path, body=json.dumps(asked_of(engine, method, path, body)).encode(), headers={
        **credential(engine.key, engine.clone, method, path), "X-Tessera-API": str(API_VERSION),
        "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(), "Content-Type": "application/json"})
    response = conn.getresponse()
    payload = json.loads(response.read())
    conn.close()
    return response.status, payload


STARTING = {"plan": False, "new_ledger": ["acceptance", "dec", "design-notes", "roadmap", "rulings", "wip"]}
"""A convergence's request that carries the word for each Registry of `EXAMPLE_REGISTRIES`, as `--new-ledger` types it: no
Ledger starts without it (ADR-2.2)."""


def _minted(world, repo) -> list[str]:
    entries = world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or ""
    return [line for line in entries.splitlines() if line]


def test_ac14b_internal_failure_phases(world, monkeypatch):
    repo = local_clone(world)
    engine, serving = _real_engine(repo)
    try:
        status, payload = _send(engine, "POST", "/v1/converge", STARTING)
        assert status == 200, payload
        service = answering(engine)

        def broken(*args, **kwargs):
            raise RuntimeError("injected fault")

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(service, "coordinate_read", broken)
            status, payload = _send(engine, "POST", "/v1/mint", {"registry": "dec", "title": "Once", "plan": False})
        error = payload["error"]
        assert status == 500 and error["code"] == "E-ENGINE-INTERNAL", payload
        assert error["found"].startswith("a failure after mint completed (its effect happened"), error
        assert error["next"].endswith("is not idempotent, so read the state before retrying: tessr status && "
                                      "git status"), error
        assert len(_minted(world, repo)) == 1, f"the ledger does not hold the minted number once: {_minted(world, repo)}"
        monkeypatch.setattr(service, "mint", broken)
        status, payload = _send(engine, "POST", "/v1/mint", {"registry": "dec", "title": "Never", "plan": False})
        assert status == 500 and payload["error"]["found"].startswith("a failure while mint ran (its effect may be "
                                                                      "partial)"), payload
        monkeypatch.setattr(service, "status", broken)
        status, payload = _send(engine, "GET", "/v1/status", {})
        assert status == 500 and payload["error"]["found"].startswith("a failure in a read, which changed nothing"), \
            payload
        assert payload["error"]["next"] == "report this defect with the engine log", payload
    finally:
        stop_engine(engine, serving)


def test_a_door_switch_that_fails_names_the_phase_of_a_side_effect_never_a_read(world):
    """The door switch runs on the request's thread, not the queue (UGD-6), and it is a side effect: a
    failure once the switch is persisted says its effect happened, and a failure while it is persisted says its effect
    may be partial, each sending the caller to read the state; never `a failure in a read, which changed nothing`."""
    repo = local_clone(world)
    engine, serving = _real_engine(repo)
    service = engine.service

    def broken(*args, **kwargs):
        raise RuntimeError("injected fault")

    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(service, "coordinate_read", broken)
            status, payload = _send(engine, "POST", "/v1/door", {"door": "mcp", "state": "closed"})
        error = payload.get("error", {})
        assert (status, error.get("code")) == (500, "E-ENGINE-INTERNAL"), payload
        assert error["found"].startswith("a failure after door completed (its effect happened"), error
        assert error["next"].endswith("is not idempotent, so read the state before retrying: tessr status && "
                                      "git status"), error
        assert service.runtime.doors() == {"mcp": "closed"}, f"the switch was not persisted: {service.runtime.doors()}"
        assert engine.door_closed(), "the switch persisted was not applied"
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(service.runtime, "set_door", broken)
            status, payload = _send(engine, "POST", "/v1/door", {"door": "mcp", "state": "open"})
        error = payload.get("error", {})
        assert (status, error.get("code")) == (500, "E-ENGINE-INTERNAL"), payload
        assert error["found"].startswith("a failure while door ran (its effect may be partial)"), error
        assert error["next"].endswith("is not idempotent, so read the state before retrying: tessr status && "
                                      "git status"), error
    finally:
        stop_engine(engine, serving)


def test_a_response_carries_the_coordinate_its_operation_read(world, monkeypatch):
    """A coordinate located after the operation (a fetch may have moved it) is never the response's stamp."""
    repo = local_clone(world)
    head = world.git(repo, "rev-parse", "HEAD")
    engine, serving = _real_engine(repo)
    try:
        monkeypatch.setattr(type(engine.service), "coordinate", lambda self: "f" * 40)
        for method, path, body in (("GET", "/v1/status", {}), ("POST", "/v1/converge", STARTING)):
            status, payload = _send(engine, method, path, body)
            assert status == 200 and payload["coordinate"] == head, (path, payload["coordinate"], head)
    finally:
        stop_engine(engine, serving)


def test_the_engine_serves_with_no_name_lookup_of_its_address(world, monkeypatch):
    """The engine's bind looks up no name: `HTTPServer.server_bind` names a server by `socket.getfqdn` of its
    address, a reverse lookup of 127.0.0.1 that waits on the host's resolver before the engine serves, which took
    35.02 s on a hosted macOS 26 runner, past the client's 15 s wait (2026-12-06). A lookup here fails the bind."""
    import socket

    looked_up = []

    def no_lookup(name=""):
        looked_up.append(name)
        raise AssertionError(f"the engine looked up a name for {name!r}")

    repo = local_clone(world)
    monkeypatch.setattr(socket, "getfqdn", no_lookup)
    engine, serving = _real_engine(repo)
    try:
        status, payload = _send(engine, "GET", "/v1/status", {})
        assert status == 200, payload
        assert engine.server.server_name == "127.0.0.1" and engine.server.server_port == engine.port
    finally:
        stop_engine(engine, serving)
    assert looked_up == []


# -- AC-14.a the build handshake (amended) --------------------------------------------------------


def test_ac14a_build_handshake(world):
    builds = build_environments(world)
    assert len({build_of(world, env) for env in builds.values()}) == 3, "the three copies share a build"
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge", env=builds["a"]).code == 0
    first = endpoint(clone)
    assert first["build"] == build_of(world, builds["a"]), first
    minting = subprocess.Popen([sys.executable, "-m", "tessr", "mint", "dec", "Queued on A"], cwd=clone,
                               env={**world.env, **builds["a"]}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               encoding="utf-8")
    status = world.tessr(clone, "status", env=builds["b"])
    out, err = minting.communicate(timeout=120)
    assert status.code == 0, status.err
    assert minting.returncode == 0, err
    assert endpoint(clone)["build"] in {build_of(world, builds["a"]), build_of(world, builds["b"])}
    entries = [line for line in (world.ledger_file(remote, "refs/tessera/alloc/dec", "entries") or "").splitlines()
               if line]
    assert len(entries) == 1, f"the mint queued on A landed {len(entries)} times: {entries}"
    assert world.tessr(clone, "status", env=builds["b"]).code == 0
    assert endpoint(clone)["build"] == build_of(world, builds["b"]), "a client of build B was served by another build"
    assert endpoint(clone)["pid"] != first["pid"], f"A's engine {first['pid']} still serves"
    assert world.tessr(clone, "status", env=builds["a"]).code == 0
    serving_a = endpoint(clone)["pid"]
    stopped = world.tessr(clone, "system", "engine", "stop", env=builds["b"])
    assert stopped.code == 0 and stopped.out.strip() == "engine stopped", (stopped.out, stopped.err)
    assert engine_stopped(clone), f"tessr system engine stop of build B left A's engine {serving_a} serving"
    assert world.tessr(clone, "status", env=builds["deaf"]).code == 0
    deaf = endpoint(clone)["pid"]
    try:
        refused = world.tessr(clone, "status", "--json", env=builds["b"])
        assert refused.code == 2, refused.out
        error = refused.error()
        assert error["code"] == "E-ENGINE-VERSION", error
        assert error["next"] == lock_holder_step(clone / ".git/tessera/engine.lock"), (
            f"next is not the step that finds the lock's holder (AC-242): {error['next']!r}")
        assert str(deaf) not in error["next"], f"next names the engine's pid {deaf}: {error['next']!r}"
    finally:
        os.kill(deaf, 15)



def test_ac269_a_version_bumped_alone_is_another_build_and_replaces_the_engine(world):
    """ADR-3.2: two installs whose package files are byte-identical and whose versions differ have two build
    digests, the digest hashing `<version> NUL` first, so a request from the second replaces an engine of the
    first, and the engine then names the second's version."""
    first = version_bumped(world, "first", "0.1.0")
    second = version_bumped(world, "second", "0.1.1")
    files = [{path.relative_to(Path(env["PYTHONPATH"])).as_posix(): path.read_bytes()
              for path in sorted(Path(env["PYTHONPATH"]).rglob("*")) if path.is_file()} for env in (first, second)]
    assert files[0] == files[1], "the two installs' package files differ"
    assert build_of(world, first) != build_of(world, second), "a version bumped alone left the build digest unchanged"
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge", env=first).code == 0
    served = endpoint(clone)
    assert (served["build"], served["engine_version"]) == (build_of(world, first), "0.1.0"), served
    assert world.tessr(clone, "status", env=second).code == 0
    replaced = endpoint(clone)
    assert (replaced["build"], replaced["engine_version"]) == (build_of(world, second), "0.1.1"), replaced
    assert replaced["pid"] != served["pid"], f"the first install's engine {served['pid']} still serves"
    assert world.tessr(clone, "system", "engine", "stop", env=second).code == 0


# -- AC-183 one engine-start deadline (ADR-3.2) ----------------------------------------------------

_UNREACHABLE_FOUND = re.compile(r"^no answer within 15 seconds after (?:(1) engine start|([2-7]) engine starts)$")


def _engines_of(clone) -> list[str]:
    """The engine processes serving `clone`, by command line: `ps` on Linux and macOS, the CIM process table on
    Windows, where a virtual environment's `python.exe` is a launcher whose child runs the engine with the same command
    line, so a process whose parent is listed is that one engine's."""
    if os.name == "nt":
        query = ("Get-CimInstance Win32_Process | ForEach-Object "
                 "{ \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }")
        argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", query]
    else:
        argv = ["ps", "-ww", "-eo", "pid=,ppid=,args="]
    listing = subprocess.run(argv, capture_output=True, encoding="utf-8", check=True, timeout=60).stdout
    engines = {fields[0]: (fields[1], line.strip()) for line in listing.splitlines()
               if "tessr.engine.engine" in line and f"--repo {clone}" in line and len(fields := line.split()) > 2}
    return [line for parent, line in engines.values() if parent not in engines]


DYING_START = """
import os, sys, traceback
if "tessr.engine.engine" in sys.orig_argv:
    try:
        raise RuntimeError("the test's engine dies at its start")
    except RuntimeError:
        traceback.print_exc()
    sys.stderr.flush()
    os._exit(1)
"""
"""A `sitecustomize` that replaces the engine's start with one that writes a traceback and exits before the engine's
module is imported, so before it takes the lock; every other process starts as it would."""


SLOW_START = """
import sys, time
if "tessr.engine.engine" in sys.orig_argv:
    time.sleep(3)
"""
"""A `sitecustomize` that holds each engine's start past `STARTS_APART_SECONDS`, before it takes the lock."""
STARTS_APART_SECONDS = 2.0
"""The least time between two engine starts of one client (ADR-3.2)."""
_SERVING = re.compile(r"\S+ tessr engine (\d+): serving at most \d+ connections? "
                      r"\(descriptor budget \d+, \d+ workers? for \d+ CPUs?\)")
_GITS = re.compile(r"\S+ tessr engine \d+: a clone subcommand starts git by (?:the file that PATH names|its own binary)")
_LOST_THE_LOCK = re.compile(r"\S+ tessr engine: another engine already serves this clone")


def _served_by_one(world, repo: Path, log: str, env: dict[str, str]) -> int:
    """`tessr status` run in `repo`, no engine running and its engine log holding `log`: it exits 0 and leaves one
    engine, whose lines the log gains, and one line for each start that lost the lock to it. Their count, which the
    client's rule bounds: it starts one engine every `STARTS_APART_SECONDS` at most (ADR-3.2), so a command that
    took less than one interval has none. The log is read once the starts that lost have exited."""
    began = time.monotonic()
    valid = subprocess.run([sys.executable, "-m", "tessr", "status"], cwd=repo, env=env,
                           capture_output=True, encoding="utf-8", timeout=30)
    elapsed = time.monotonic() - began
    world.clones.append(repo)
    assert valid.returncode == 0, (valid.returncode, valid.stderr)
    until = time.monotonic() + WAIT_SECONDS
    while len(running := _engines_of(repo)) > 1 and time.monotonic() < until:
        time.sleep(0.1)
    assert len(running) == 1, f"a valid start left {running}, expected exactly one engine"
    after = (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
    assert after.startswith(log), "the valid start rewrote the engine log"
    written = after[len(log):].splitlines()
    lost = [line for line in written if _LOST_THE_LOCK.fullmatch(line)]
    told = [line for line in written if line not in lost]
    git_lines = 1 if os.name == "nt" else 0
    assert len(told) == 1 + git_lines and _SERVING.fullmatch(told[0]) and all(map(_GITS.fullmatch, told[1:])), (
        f"the valid start logged other lines than the one saying how many connections it serves, then, on Windows, "
        f"the one saying by which git it starts, and those of the starts that lost the lock: {written}")
    assert int(_SERVING.fullmatch(told[0])[1]) == endpoint(repo)["pid"], (told[0], endpoint(repo))
    assert len(lost) <= elapsed // STARTS_APART_SECONDS, (
        f"{len(lost)} starts lost the lock in a command of {elapsed:.2f} s, whose client starts one engine every "
        f"{STARTS_APART_SECONDS:g} s at most: {written}")
    return len(lost)


def test_ac183_an_engine_that_dies_at_every_start_ends_the_wait(world):
    """The log is counted once no engine of the clone runs: an engine the client started in its last 2 s may still be
    dying when the client exits, its failure not yet written; once it has exited, every start's failure is."""
    repo = world.clone(world.seeded_remote(), "clone")
    shim = world.root / "dying-start"
    shim.mkdir()
    write_sitecustomize(shim, DYING_START)
    began = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo,
                              env={**world.env, "PYTHONPATH": path_first(shim, world.env["PYTHONPATH"])},
                              capture_output=True, encoding="utf-8", timeout=30)
    except subprocess.TimeoutExpired:
        log = (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
        raise AssertionError(f"tessr status still waiting after 30 s; engine.log holds {log.count('Traceback')} "
                             "start failures")
    elapsed = time.monotonic() - began
    assert proc.returncode == 2, (proc.returncode, proc.stdout, proc.stderr)
    error = json.loads(proc.stdout)["error"]
    assert error["code"] == "E-ENGINE-UNREACHABLE", error
    assert error["location"].endswith(".git/tessera/engine.json"), error
    assert 15.0 <= elapsed <= 18.0, f"exited {elapsed:.2f} s after it started, expected 15 s to 18 s"
    found = _UNREACHABLE_FOUND.match(error["found"])
    assert found, (f"found {error['found']!r}, expected 'no answer within 15 seconds after <k> engine starts', k from 2 "
                   "to 7, or 'after 1 engine start': no start in the deadline's last 2 s")
    starts = int(found.group(1) or found.group(2))
    assert 1 <= starts <= 7, f"{starts} engine starts within 15 s, expected 1 to 7 (one every 2 s at most, none in the last 2 s)"
    assert ".git/tessera/engine.log" in error["next"], error
    time.sleep(2)
    assert _engines_of(repo) == [], f"engines of the clone still run 2 s after the exit: {_engines_of(repo)}"
    log = (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
    assert log.count("Traceback") == starts, f"engine.log holds {log.count('Traceback')} start failures, " \
                                             f"the error names {starts} starts:\n{log}"
    _served_by_one(world, repo, log, world.env)


def test_ac183_a_start_slower_than_the_interval_leaves_one_engine_and_a_start_that_lost(world):
    """Every start held past the client's 2 s interval before it takes the lock: the client starts another (ADR-3.2),
    one engine takes the lock and serves the command, and the other start exits."""
    repo = world.clone(world.seeded_remote(), "clone")
    shim = world.root / "slow-start"
    shim.mkdir()
    write_sitecustomize(shim, SLOW_START)
    assert _served_by_one(world, repo, "", {**world.env, "PYTHONPATH": path_first(shim, world.env["PYTHONPATH"])}) >= 1, \
        "no second start in a start held past the interval: this test proves nothing"


UNREADABLE_SETTINGS = [("TESSR_ENGINE_IDLE_SECONDS", value, "a number of seconds greater than 0", "600")
                       for value in ("bogus", "inf", "nan", "0")] + [
    ("TESSR_MINT_RETRY_SECONDS", "-1", "a number of seconds, 0 or more", "30"),
    ("TESSR_RECORD_CACHE_BYTES", "1.5", "a whole number of bytes, 0 or more", "67108864")]


@pytest.mark.parametrize("variable,value,kind,default", UNREADABLE_SETTINGS)
def test_ac183_a_setting_of_no_value_of_its_kind_is_refused_before_any_engine_starts(world, variable, value, kind,
                                                                                    default):
    repo = world.clone(world.seeded_remote(), "clone")
    log = repo / ".git/tessera/engine.log"
    logged = log.read_bytes() if log.exists() else b""
    proc = subprocess.run([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo,
                          env={**world.env, variable: value}, capture_output=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 1, (proc.returncode, proc.stdout, proc.stderr)
    error = json.loads(proc.stdout)["error"]
    assert (error["code"], error["location"], error["found"], error["next"]) == (
        "E-CONFIG-ENV", variable, value, f"set {variable} to {kind}, or unset it for the default ({default})"), error
    assert _engines_of(repo) == [] and not held(repo / ".git/tessera/engine.lock"), "an engine of the clone runs"
    after = log.read_bytes() if log.exists() else b""
    assert after == logged, f"tessr status wrote to engine.log, so it started an engine: {after[len(logged):]!r}"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as appended:
        engine = subprocess.run([sys.executable, "-m", "tessr.engine.engine", "--repo", str(repo)], cwd=repo,
                                env={**world.env, variable: value}, stdin=subprocess.DEVNULL, stdout=appended,
                                stderr=appended, timeout=60)
    written = log.read_bytes()[len(after):].decode("utf-8").splitlines()
    assert engine.returncode == 1 and len(written) == 1, (engine.returncode, written)
    said = f"error[E-CONFIG-ENV]: {variable}: "
    assert said in written[0] and kind in written[0], written
    assert not re.search(rf"(?<![\w.-]){re.escape(value)}(?![\w.])", written[0].split(said, 1)[1].replace(kind, "").replace(
        f"({default})", "")), f"the log holds a value that a variable gave (ADR-3.2.2, Secrets): {written[0]}"
    assert not (repo / ".git/tessera/engine.json").exists(), "the engine wrote its endpoint, so it took its lock"


_SHORT_LIVED_ENGINES = """
import json, subprocess, sys, time
from pathlib import Path
from tessr.doors.client import START_TIMEOUT_SECONDS, Client
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import build_digest

FAKE = '''
import json, os, socket, sys, time
from pathlib import Path
from tessr.foundation.lock import open_lock, try_lock
from tessr.foundation.runtime import write_private
lock, endpoint, build = sys.argv[1:4]
assert try_lock(open_lock(lock))
peer = socket.socket()
peer.bind(("127.0.0.1", 0))
peer.listen(1)
port_held = socket.socket()
if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
    port_held.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
port_held.bind(("127.0.0.1", 0))
port_held.connect(peer.getsockname())
port = port_held.getsockname()[1]
write_private(Path(endpoint), json.dumps({"pid": os.getpid(), "port": port, "key": "5e" * 32, "build": build,
                                          "answer_seconds": 90.0}).encode())
time.sleep(0.8)
'''

starts = []

def start(self, waker=None):
    starts.append(time.monotonic())
    subprocess.Popen([sys.executable, "-c", FAKE, str(self.runtime.lock_path), str(self.runtime.endpoint_path),
                      build_digest()], start_new_session=True)

Client._start = start
client = Client(Path(sys.argv[1]))
try:
    client.request("GET", "/v1/status")
    print(json.dumps({"answered": True}))
except TesseraError as exc:
    print(json.dumps({"error": exc.to_json(), "starts": len(starts),
                      "after_first": time.monotonic() - starts[0],
                      "last_before_deadline": starts[0] + START_TIMEOUT_SECONDS - starts[-1]}))
"""
"""AC-183's fake engines, each started by the client in place of an engine. A fake takes the engine lock and writes an
`engine.json` of the client's own build, naming a key, so the client takes it for a live engine of its build and sends
it the request, never the `shutdown` it sends an engine of another build. The port it names is the local end of a
connection the fake holds to a listener of its own, bound exclusively where the platform would let another bind share
it: no socket listens there, so every connection to it is refused at once while the fake lives, as to the port of an
engine gone, and no other process can bind it meanwhile. A port bound only to learn its number, then closed, can be
bound by another test's engine, which answers; a port bound and never connected is refused at once on Linux and
Windows, but macOS drops the connection's SYN, and the client's connect waits until a SYN sent again after the fake
exited is refused (hosted macOS 26 runner, 2026-12-06). The fake writes `engine.json` as an engine does, whole, by the
engine's own `write_private`: a file opened in place, then written, is there before its bytes, and a client that reads
it in between finds no JSON, so no live engine, and starts one at once (2 of 72 runs of the late-first-start test
below under 16 busy processes on 8 CPUs, 2026-12-10, before the fake wrote it whole)."""


def test_ac183_engines_that_take_the_lock_and_die_do_not_move_the_deadline(world):
    """Each fake engine takes the lock, writes an endpoint whose port answers nothing and exits after 0.8 s: the
    client sees a live engine, then none, and starts the next one; the deadline stays the first start plus 15 s. The
    fake's start is read on the clock a tick after the client's at most, so the failure comes 15 s after it less a tick
    at the earliest: on Windows, where Python 3.12's monotonic clock ticks every 15.6 ms, both readings fall on ticks
    and the difference is 15 s to the last bit of a float (14.999999999999943 on a hosted runner)."""
    repo = world.repo("repo")
    try:
        proc = subprocess.run([sys.executable, "-c", _SHORT_LIVED_ENGINES, str(repo)], cwd=repo, env=world.env,
                              capture_output=True, encoding="utf-8", timeout=40)
    except subprocess.TimeoutExpired:
        raise AssertionError("the client still waited 40 s after its first start, expected the error at 15 s")
    assert proc.returncode == 0, proc.stderr
    outcome = json.loads(proc.stdout)
    assert "error" in outcome, outcome
    assert outcome["error"]["code"] == "E-ENGINE-UNREACHABLE", outcome
    tick = time.get_clock_info("monotonic").resolution
    assert 15.0 - tick <= outcome["after_first"] <= 16.0, (
        f"failed {outcome['after_first']!r} s after the first start, the clock's tick {tick} s")
    assert 2 <= outcome["starts"] <= 7, f"{outcome['starts']} starts, expected 2 to 7: none in the deadline's last 2 s"
    assert outcome["last_before_deadline"] >= START_INTERVAL_SECONDS, (
        f"the last start came {outcome['last_before_deadline']:.2f} s before the deadline, expected its 2 s interval")
    assert outcome["error"]["found"] == f"no answer within 15 seconds after {outcome['starts']} engine starts", outcome


SHORT_DEADLINE = 2
"""The start deadline AC-183's singular is read under: the singular holds whatever the deadline's length, and the two
tests above prove the real one's."""
LIVE_SECONDS = 4
"""How long the one-start fake holds the lock without answering: past the shortened deadline, the first start plus
`SHORT_DEADLINE`, so the client never starts a second engine."""


def test_ac183_one_engine_start_that_never_answers_is_named_in_the_singular(world):
    """AC-281 on AC-183's `found`: a fake engine that takes the lock, writes an endpoint whose port answers nothing and
    holds the lock past the deadline is started once; the error names `after 1 engine start`. The test then waits for
    the fake to exit, so no process of the clone outlives it."""
    repo = world.repo("repo")
    script = _SHORT_LIVED_ENGINES.replace("time.sleep(0.8)", f"time.sleep({LIVE_SECONDS})")
    assert script != _SHORT_LIVED_ENGINES
    waits = shortened_client_waits(world.root / "short-waits", SHORT_DEADLINE)
    proc = subprocess.run([sys.executable, "-c", script, str(repo)], cwd=repo, env={**world.env, **waits},
                          capture_output=True, encoding="utf-8", timeout=40)
    assert proc.returncode == 0, proc.stderr
    outcome = json.loads(proc.stdout)
    deadline = time.monotonic() + LIVE_SECONDS
    while held(repo / ".git/tessera/engine.lock"):
        assert time.monotonic() < deadline, f"the fake engine outlived its {LIVE_SECONDS} s"
        time.sleep(0.1)
    assert (outcome["starts"], outcome["error"]["code"], outcome["error"]["found"]) == (
        1, "E-ENGINE-UNREACHABLE", f"no answer within {SHORT_DEADLINE} seconds after 1 engine start"), outcome



HELD_SECONDS = START_TIMEOUT_SECONDS - START_INTERVAL_SECONDS / 2
"""How long an engine the client did not start holds the lock without answering: past the start deadline less the 2 s
interval, so a first start held to the interval rule would never come, and short of the deadline, so the first start
comes within it. The deadline is the real one: the engine the client then starts has the whole start timeout to
answer, as the product gives it. Under a shortened deadline of 4 s it did not: on a 16-CPU Windows desk under a
16-worker suite, an engine answered 2.33 s to 5.98 s after its start, 12 of 31 starts past 4 s (2026-12-07)."""

_LATE_FIRST_START = """
import json, subprocess, sys, time
from pathlib import Path
from tessr.doors.client import Client
from tessr.foundation.wire import build_digest

FAKE = {fake!r}
repo = Path(sys.argv[1])
client = Client(repo)
held = subprocess.Popen([sys.executable, "-c", FAKE, str(client.runtime.lock_path), str(client.runtime.endpoint_path),
                         build_digest()], start_new_session=True)
while not client.runtime.endpoint_path.exists():
    time.sleep(0.01)
starts = []
real = Client._start

def start(self, waker=None):
    starts.append(time.monotonic())
    real(self, waker)

Client._start = start
began = time.monotonic()
status, _ = client.request("GET", "/v1/status")
held.wait()
print(json.dumps({{"status": status, "starts": len(starts), "first_after": starts[0] - began if starts else None}}))
"""
"""A client whose clone's lock is held, by an engine it did not start, until near the deadline counted from the
request's beginning: its first start then sets the deadline afresh, so it is never refused for want of an interval."""


def test_ac183_a_first_start_late_in_the_wait_gets_the_whole_deadline(world):
    """UGD-21.9's deadline is the request's beginning, then its first start, plus the start timeout; only a later start
    must fit its 2 s interval before it. An engine the client did not start holds the lock and answers nothing for
    `HELD_SECONDS`, then exits: the client starts its first engine about then, which answers. A client that sees no
    live engine 2 s after its first start starts a second (UGD-21.9's interval), so the test counts starts from one: a
    loaded machine can take that long (2 of 12 runs on a 16-CPU Windows desk under a 16-worker suite, 2026-12-07)."""
    repo = world.clone(world.seeded_remote(), "clone")
    fake = _SHORT_LIVED_ENGINES.split("FAKE = '''", 1)[1].split("'''", 1)[0]
    script = _LATE_FIRST_START.format(fake=fake.replace("time.sleep(0.8)", f"time.sleep({HELD_SECONDS})"))
    assert f"time.sleep({HELD_SECONDS})" in script
    world.clones.append(repo)
    proc = subprocess.run([sys.executable, "-c", script, str(repo)], cwd=repo, env=world.env, capture_output=True,
                          encoding="utf-8", timeout=60)
    assert proc.returncode == 0, f"the client did not answer:\n{proc.stdout}\n{proc.stderr}"
    outcome = json.loads(proc.stdout)
    assert outcome["status"] == 200 and outcome["starts"] >= 1, outcome
    assert outcome["first_after"] >= START_TIMEOUT_SECONDS - START_INTERVAL_SECONDS, (
        f"the first start came {outcome['first_after']:.2f} s into the wait; the premise is a start later than the "
        f"deadline less the interval, {START_TIMEOUT_SECONDS - START_INTERVAL_SECONDS} s")


SOCKET_REFUSED_SHIM = """
import socket

class _Refused(socket.socket):
    def __init__(self, *args, **kwargs):
        raise OSError(24, "Too many open files")

socket.socket = _Refused
"""
"""A `sitecustomize` under which this process cannot create a socket, as a sandbox or an open-file limit refuses it."""


def _socket_refused(world, name: str) -> dict[str, str]:
    """The environment that loads `SOCKET_REFUSED_SHIM` into a `tessr` process of `world`."""
    directory = world.root / name
    write_sitecustomize(directory, SOCKET_REFUSED_SHIM)
    return {"PYTHONPATH": path_first(directory, str(Path(__file__).resolve().parents[2] / "src"))}


SOCKET_FOUND = "OSError: [Errno 24] Too many open files"


def _refused_at_once(world, repo, *argv: str) -> dict:
    """`tessr <argv> --json` run where no socket can be created: exit 2, the refusal of AC-183, sooner than the start
    deadline; its error."""
    began = time.monotonic()
    proc = subprocess.run([sys.executable, "-m", "tessr", *argv, "--json"], cwd=repo,
                          env={**world.env, **_socket_refused(world, "socket-refused")}, capture_output=True,
                          encoding="utf-8", timeout=60)
    elapsed = time.monotonic() - began
    assert proc.returncode == 2, (argv, proc.returncode, proc.stdout, proc.stderr)
    error = json.loads(proc.stdout)["error"]
    assert (error["code"], error["location"], error["message"], error["expected"], error["found"], error["next"]) == (
        "E-ENGINE-UNREACHABLE", (repo / ".git/tessera/engine.json").as_posix(), "this process cannot create a socket",
        "a TCP socket to reach the engine at 127.0.0.1", SOCKET_FOUND,
        "let this command create a TCP socket, which is how it reaches its engine at 127.0.0.1, then run it again"), error
    assert elapsed < 15, f"refused {elapsed:.2f} s after its spawn, past the start deadline"
    return error


def test_ac183_a_client_that_cannot_create_its_socket_fails_at_once_and_starts_no_engine(world):
    repo = world.clone(world.seeded_remote(), "clone")
    log = repo / ".git/tessera/engine.log"
    _refused_at_once(world, repo, "status")
    assert _engines_of(repo) == [] and not held(repo / ".git/tessera/engine.lock"), "an engine of the clone runs"
    assert not log.exists() or log.read_text("utf-8") == "", "the engine log gained a line"
    unreachable = canonical_json(absent_output(UNREACHABLE, 1000)) + b"\n"
    for argv, printed in ((("system", "complete", "--", "brief", "DEC-"), (b"", b"unanswered\n")),
                          (("system", "hint", "--hook", "claude-code"), (unreachable,))):
        door = subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=repo, input=b'{"prompt": "DEC-1"}',
                              env={**world.env, **_socket_refused(world, "socket-refused")}, capture_output=True,
                              timeout=60)
        assert door.returncode == 0 and door.stderr == b"", (argv, door)
        assert door.stdout in printed, (argv, door.stdout, printed)
    assert _engines_of(repo) == [] and not held(repo / ".git/tessera/engine.lock"), "a door started an engine"


def test_ac183_with_an_engine_running_the_command_sends_it_nothing_and_it_serves_the_next(world):
    repo = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(repo, "status").code == 0
    log = repo / ".git/tessera/engine.log"
    before = log.read_bytes()
    for argv in (("status",), ("system", "engine", "stop")):
        _refused_at_once(world, repo, *argv)
    assert log.read_bytes() == before, "the engine logged a request"
    assert held(repo / ".git/tessera/engine.lock"), "the engine stopped"
    assert world.tessr(repo, "status").code == 0, "the engine serves the next request"
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    stopped = subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=repo,
                             env={**world.env, **_socket_refused(world, "socket-refused")}, capture_output=True,
                             encoding="utf-8", timeout=60)
    assert stopped.returncode == 0, ("a stop with no engine running needs no socket", stopped)
