"""The engine: one process per clone, one serial queue for side effects, HTTP on 127.0.0.1."""

from __future__ import annotations

if __name__ == "__main__":
    # The engine process: before any other import, so a failure of one is stamped too (`logstamp`).
    from tessr.foundation.logstamp import stamp_standard_streams
    stamp_standard_streams()

import argparse
import errno
import io
import json
import os
import re
import secrets
import socket
import socketserver
import sys
import threading
import time
import traceback
from collections import deque
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import contextmanager, nullcontext, suppress
from datetime import datetime, timezone
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, ContextManager, TypeVar

from .. import API_VERSION, product_version, quantity
from ..citations import identity, scanpool, scopes
from ..config.config import REGISTRIES_FILE, McpPolicy
from ..foundation import environment as environments
from ..foundation import acted, deal, denied, gitio, leftout
from ..foundation import runtime as places
from ..foundation.environment import Caller, Environment, caller, serve_callers
from ..foundation.errors import CATALOG, CLONE, EXIT_REFUSED, Diagnostic, TesseraError, fail, recorded, sent, toml_in_next, visible
from ..foundation.wire import DEBT_ANSWERS as DECLARE_ANSWERS
from ..foundation.lock import open_lock, try_lock, unlock
from ..foundation.logstamp import stamp, trace, trace_without_text
from ..foundation.opened import is_root, read
from ..foundation.runtime import no_room, no_room_refusal, pid_space, remove, write_private
from ..foundation.settings import Settings, answer_seconds, engine_settings
from ..registries.allocator import Fetched
from ..registries.index import deriving
from ..foundation.wire import (OF_NO_ENVIRONMENT, BUILD_HEADER, CLIENT_HEADER, CLONE_HEADER, CLOSED, DOOR_HEADER, ENDPOINTS, GIT_DIR_HEADER,
                               HINT_DOOR, KEPT_STATE_READS, KEY_BYTES, MCP_DOOR, NATIVE_PARTS, NONCE_BYTES,
                               NONCE_HEADER, OPEN, PLAN, PROOF_HEADER,
                               PROOF_SCHEME, STOPPING_MESSAGE, Endpoint, build_digest, canonical_json, client_proof,
                               disk_build, door_rows, engine_proof, is_hex, is_read, named_clone, named_git_dir,
                               package_witness, row_of, same_proof)
from ..foundation.wire import READ as READ_ROW
from . import bounds as bounding
from . import limits
from .environments import Environments
from .folder import written_from
from .kbservice import KnowledgeService
from ..kb import kbfolder as folders
from .connections import Connection, Connections, HeadReaders, Prefixed
from .service import LAZY_FETCH_SECONDS, MintRequest, Service

LOCK_ATTEMPTS = 11
LOCK_RETRY_SECONDS = 0.010
"""A refused engine lock is tried again: a client asking whether an engine serves holds the lock for an instant, so a
start tries it `LOCK_ATTEMPTS` times, each at least `LOCK_RETRY_SECONDS` after the refusal before."""
PEER_WAIT_SECONDS = 5.0
"""How long the engine waits for each next byte of a request, and to write an answer: past it, the connection
is closed unanswered and no longer counted, so a peer that does not move never holds the stop or the idle exit."""
WRITE_PIECE_BYTES = 64 * 1024
"""The most an answer's body puts to its socket in one write: Windows queues one send of any size whole, past every
buffer, so an answer written in one piece to a peer that reads nothing never waits and the write bound bounds nothing;
in pieces, the OS's send buffer fills and the next piece waits, on every OS."""
REFUSED_BODY_BYTES = 64 * 1024
"""The longest body the engine reads after refusing its request at the head, when the client sent it without waiting
for the go-ahead: read and dropped, so the connection's close follows the refusal with nothing unread. A
socket closed with bytes unread is reset, and macOS drops on a reset what its peer had not read yet, the refusal with
it (hosted macOS 26 runner, 2026-12-06); Linux keeps it. A longer body is not read, and its connection closed as
before."""
SHUTDOWN_PATH = "/v1/shutdown"
BEFORE = "before"
READ = "read"
WHILE = "while"
AFTER = "after"
ACCEPT_RETRY_SECONDS = 0.1
"""An `accept` the OS refused for want of a descriptor or a thread is tried again this long after, never at once, so the
accept loop costs no core while the limit lasts (an engine out of descriptors, threads or processes)."""
WATCH_SECONDS = 0.1
"""How often the engine closes the unadmitted connections past their head deadline."""
ACCEPT = "accept"
THREAD = "thread"
"""Where a connection is refused for a limit: at its accept (a descriptor), or at the start of its thread, once its head
is whole."""


class Then:
    """A side effect served in two parts (ADR-33.2.3): `job` on the serial queue, then `beside`, a foreign scope fetch,
    which writes its scope's store and nothing else, on the request's thread, beside the queue, given the request's
    `scopes.Pulse`; its answer merged into the job's. A `mint` or a `sync` queued behind it never waits for `beside`."""

    def __init__(self, job: Callable[[], Any], beside: Callable[[scopes.Pulse], dict[str, Any]]):
        self.job = job
        self.beside = beside


class Stop:
    """The serial queue's last item: the engine's stop, and its cause, which the stop writes to the engine log as one
    line: the builds of the client that asked, of the engine and of the package on disk, or the idle
    period."""

    def __init__(self, cause: str):
        self.cause = cause
CHECKED = "POST /v1/check"
"""The read that says itself which file of the judged tree a reader failed on, as a finding (ADR-40.2.5)."""
REFUSED_UNREAD = frozenset({"POST /v1/rename"})
"""The read whose answer an editor writes to files, refused as a command that rewrites them is."""
UNREAD_FILES = "unread_files"
"""The key of the files an answer leaves out because Tessera failed to read them (ADR-40.2.5)."""
COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
CONVERGE = ("POST", "/v1/converge")
SESSION = ("POST", "/v1/session")
"""The one effect row whose body carries `plan`: it fetches into the clone's refs even to plan."""
DOOR_SWITCH = ("POST", "/v1/door")
"""The MCP door's kill switch: a side effect the engine runs on the request's thread under the door lock, never on the
serial queue (UGD-6)."""
ENGINE_STATE = ("GET", "/v1/engine")
"""The engine's state (UGD-21, `tessr system engine status`): a read answered from the engine's memory, on the request's
thread, reading no desired state, so never queued behind a side effect and stamped with no coordinate."""
UNASKED = {"proof": None, "why": None}
"""What proved the last question's answer, before the first question."""
BUILT_AFRESH = {"proof": "none", "why": "this build keeps no state and reads the working tree again at each question"}
"""What proved the answer of an engine that builds every answer afresh."""
FOLDER_READ_ONCE = {"proof": "none", "why": "the engine reads a knowledge folder once, when it starts"}
"""What proved the answer of a knowledge folder's engine, which never reads the folder again (ADR-30.2.6)."""
NO_NATIVE_BUILD = "no native build for this platform"
TIMING_HEADER = "Server-Timing"
NO_REFRESH = ', refresh;dur=0;desc="0"'
"""What a question's cost says of refreshes in an engine that keeps no state: there is none to wait for."""


def _stopping_error() -> TesseraError:
    return TesseraError(Diagnostic("E-ENGINE-UNREACHABLE", "engine", STOPPING_MESSAGE, "a serving engine",
                                   "an engine shutting down", "run the command again, which starts a new engine"))


class OnDisk:
    """The build of the package on disk (ADR-3.3.15), by the build digest's own definition (`package_digest`), taken again
    only when the stat witness of the files it reads (`package_witness`) differs from the one taken before that digest:
    a witness that differs takes the digest again, and keeps it with itself, so a file touched or rewritten with its own
    bytes changes nothing but the next witness compared. The witness is taken first, so a write between it and the
    digest makes the next witness differ, never a digest kept under a witness newer than its bytes. It starts as
    `build`, the engine's own, with no witness, so the first request takes the digest. A package gone, a file or
    directory of it absent or no version stated, is of no build; a read that fails otherwise (no descriptor left, an
    I/O error) proves no change: the build and the witness stay, and the next request reads again."""

    def __init__(self, build: str):
        self.lock = threading.Lock()
        self.witness: tuple[object, ...] | None = None
        self.build = build

    def current(self) -> str:
        """The package's build now: one stat of each file, and one digest more only when they changed (`disk_build`)."""
        witness = package_witness()
        with self.lock:
            if witness is None or witness != self.witness:
                found = disk_build()
                if found is not None:
                    self.build, self.witness = found.digest, witness
            return self.build


class SerialQueue:
    """The engine's queue of side effects: FIFO, plus taking the run of items at its head that match.
    Closing it hands back what it held and refuses every later item, so nothing waits on a worker gone."""

    def __init__(self):
        self._items: deque = deque()
        self._ready = threading.Condition()
        self._closed = False

    def put(self, item: Any) -> bool:
        with self._ready:
            if self._closed:
                return False
            self._items.append(item)
            self._ready.notify()
            return True

    def get(self) -> Any:
        with self._ready:
            while not self._items:
                self._ready.wait()
            return self._items.popleft()

    def take_mints(self, asker: Caller | None) -> list[Any]:
        """The mints of `asker`'s environment that wait before any other side effect; another environment's keep their
        places."""
        with self._ready:
            taken: list[Any] = []
            left: list[Any] = []
            while self._items and _is_mint(self._items[0]):
                item = self._items.popleft()
                (taken if _environment(item[2].caller) is _environment(asker) else left).append(item)
            self._items.extendleft(reversed(left))
            return taken

    def close(self) -> list[Any]:
        with self._ready:
            self._closed = True
            taken = list(self._items)
            self._items.clear()
            return taken

    def waiting(self) -> list["Progress"]:
        """The progress of every request waiting on the queue, in queue order."""
        with self._ready:
            return [progress for _, _, progress in self._items]

    def __len__(self) -> int:
        with self._ready:
            return len(self._items)


def _closed_error() -> TesseraError:
    return TesseraError(Diagnostic("E-MCP-CLOSED", "mcp door", "the MCP door is closed in this clone",
                                   "an open MCP door", "a door closed by tessr system mcp close",
                                   "a human opens the MCP door, then the agent host starts the server again"))


def _door_usage(field: str, expected: str, found: Any) -> TesseraError:
    return TesseraError(Diagnostic("E-CLI-USAGE", field, f"unknown {field}", expected, sent(found),
                                   f"send {field} {expected}"))


def _init(engine: Engine, body: dict[str, Any]) -> Callable[[], Any]:
    """`tessr init`'s request (ADR-26.2.23): `preset`, a name or null; `plan` and `defaults`, each true or false,
    false when absent; `asks` and `answered` (`_asked`); `answers`, the answers a terminal gave so far, a list of strings, or absent or null where
    nobody is asked. Any other value is refused before anything runs: the engine never guesses a plan, a default or an
    answer."""
    _booleans("/v1/init", body, "plan", "defaults")
    answers = body.get("answers")
    if answers is not None and not (isinstance(answers, list) and all(isinstance(item, str) for item in answers)):
        raise TesseraError(Diagnostic("E-CLI-USAGE", "/v1/init", "answers, when sent, is a list of strings",
                                      '"answers": a list of strings', json.dumps(answers, ensure_ascii=False),
                                      "send each answer typed, as a string, in the order of the questions"))
    asked = _asked("/v1/init", body)
    return lambda: engine.service.init(_optional(body, "preset"), body.get("plan", False),
                                       body.get("defaults", False), answers, asked["asks"], asked["answered"])


def _booleans(route: str, body: dict[str, Any], *names: str) -> None:
    for name in names:
        if not isinstance(body.get(name, False), bool):
            raise TesseraError(Diagnostic("E-CLI-USAGE", route, f"{name}, when sent, is true or false",
                                          f'"{name}": true or false', json.dumps(body[name], ensure_ascii=False),
                                          f'send "{name}": true or false'))


def _asked(route: str, body: dict[str, Any]) -> dict[str, Any]:
    """What a client says of the missing ledgers a command starts or puts back (ADR-2.2): `asks`, true where it has a
    terminal to put the question to, false when absent; `answered`, the `ledgers` of each question answered `y`, a list of
    Registry keys; and `returned`, the `returned` of each one answered `y`, a list of `<key>@<head>`. Each list is empty
    when absent; any other value is refused `E-CLI-USAGE`."""
    _booleans(route, body, "asks")
    words = {}
    for name, holds in (("answered", "registry keys"), ("returned", "ledger heads, each <key>@<head>")):
        said = body.get(name, [])
        if not isinstance(said, list) or not all(isinstance(item, str) for item in said):
            raise TesseraError(Diagnostic("E-CLI-USAGE", route, f"{name}, when sent, is a list of {holds}",
                                          f"{name}: a list of strings", json.dumps(said, ensure_ascii=False),
                                          "send each one the question's answer holds, as a string"))
        words[name] = frozenset(said)
    return {"asks": body.get("asks", False), **words}


def _agents(engine: Engine, body: dict[str, Any]) -> Callable[[], Any]:
    """`tessr setup agents`'s request (ADR-26.2.24.4): `plan`, true or false, false when absent; `edit` and `leave`,
    each a list of paths, empty when absent. Any other value is refused before anything runs."""
    if not isinstance(body.get("plan", False), bool):
        raise TesseraError(Diagnostic("E-CLI-USAGE", "/v1/init", "plan, when sent, is true or false",
                                      '"plan": true or false', json.dumps(body["plan"], ensure_ascii=False),
                                      'send "plan": true or false'))
    for name in ("edit", "leave"):
        paths = body.get(name, [])
        if not (isinstance(paths, list) and all(isinstance(path, str) for path in paths)):
            raise TesseraError(Diagnostic("E-CLI-USAGE", "/v1/init", f"{name}, when sent, is a list of paths",
                                          f'"{name}": a list of strings', json.dumps(paths, ensure_ascii=False),
                                          f"send each path answered with {name}, as a string"))
    return lambda: engine.service.init_agents(body.get("plan", False), body.get("edit", []), body.get("leave", []))


def _converge(engine: Engine, body: dict[str, Any]) -> Callable[[], Any]:
    """`POST /v1/converge`: `new_ledger`, when sent, a list of Registry keys (ADR-2.2), else refused `E-CLI-USAGE`; and
    `asks` and `answered` (`_asked`)."""
    keys = body.get("new_ledger", [])
    if not (isinstance(keys, list) and all(isinstance(key, str) for key in keys)):
        raise TesseraError(Diagnostic("E-CLI-USAGE", "/v1/converge", "new_ledger, when sent, is a list of registry keys",
                                      '"new_ledger": a list of strings', json.dumps(keys, ensure_ascii=False),
                                      "send each key --new-ledger names, as a string"))
    asked = _asked("/v1/converge", body)
    return lambda: engine.service.converge(body["plan"], keys, **asked)


def _optional(body: dict[str, Any], name: str) -> str | None:
    """A request's optional string field: absent or null reads None."""
    value = body.get(name)
    return None if value is None else str(value)


def _environment(asker: Caller | None) -> Environment | None:
    return None if asker is None else asker.environment


def _as_asked(asker: Caller | None) -> ContextManager[None]:
    """What follows runs in the environment of `asker`, none for a job of the engine's own."""
    return nullcontext() if asker is None else asker.asking()


def _is_mint(item: tuple[Any, Future]) -> bool:
    return isinstance(item[0], MintRequest)


class Engine:
    def __init__(self, service: Service | KnowledgeService, key: str, clone: tuple[str, str], idle_seconds: float, mcp_door: str = OPEN):
        """`key`: what the client's proof and the engine's are computed under, 64 lowercase hexadecimal characters;
        `clone`: the clone id the proofs carry and the `$GIT_DIR` path of the clone the engine serves, whose
        device and inode it records now and judges every proven request by (ADR-3.2, `identified`)."""
        self._service = service
        self.environments = Environments(service) if isinstance(service, Service) else None
        """The environments served (ADR-3.2.2); None for a knowledge folder's engine, which runs no git."""
        self.clone = clone
        opened = service.opened if isinstance(service, KnowledgeService) else None
        self.place = _place(clone[1] if opened is None or opened.fd is None else opened.fd)
        self.displaced = False
        self.mcp_door = mcp_door
        self.door_lock = threading.Lock()
        self.key = key
        self.idle_seconds = idle_seconds
        # When the engine started, before its first log line: the wall clock its `started` names, in the log's stamp,
        # and the monotonic clock its `up_seconds` counts from (UGD-21, `tessr system engine status`).
        self.started_at = datetime.now(timezone.utc)
        self.started = time.monotonic()
        self.port = 0
        self.kept: dict[str, str | None] = UNASKED
        self.queue = SerialQueue()
        # The progress of each request the side effect on the worker serves, a mint group's every request, read and
        # written on the worker's thread alone; empty between two side effects.
        self.index_cleared = False
        """Whether a read ended in a defect with the Derived index just deleted (`_index_dropped`)."""
        self.index_lock = threading.Lock()
        self.index_drops = 0
        """How many times a defect had it deleted: once for the requests that met it at once."""
        self.unread_lock = threading.Lock()
        self.unread_told: set[tuple[leftout.Place, str]] = set()
        """Each file a reader failed on, with the reason, whose trace the log holds (`unread`)."""
        self.serving: list[Progress] = []
        service.lost = self.lost
        # The connections being answered: each from its acceptance, or from its next request line once an answer
        # was written on it, until its answer is written. The stop waits for none to be left (`_stop_when_replied`),
        # woken by the answer that leaves none (`leave`).
        self.in_flight = 0
        self.stopping = False
        # Set once the stop finds no connection being answered: from then on no connection is answered, so the
        # process never exits while an answer is being written.
        self.drained = False
        self.last_activity = time.monotonic()
        self.activity_lock = threading.Condition(threading.Lock())
        self.server: ThreadingHTTPServer | None = None
        self.build = build_digest()
        # The package on disk, compared with `build` at each request (ADR-3.3.15).
        self.on_disk = OnDisk(self.build)
        self.connections = Connections(service.limit)
        self.shortages = limits.Shortages(ACCEPT_RETRY_SECONDS)
        # Set once `serve`'s loop has returned: the watches end on it, so an engine served in a process that goes on
        # leaves no thread behind (`threads`, `end`).
        self.ended = threading.Event()
        self.threads: list[threading.Thread] = []

    @property
    def service(self) -> Service | KnowledgeService:
        """What answers the environment that asks on this thread."""
        return self._service if self.environments is None else self.environments.service()

    @contextmanager
    def asked_by(self, method: str, path: str, body: dict[str, Any]) -> Iterator[None]:
        """The request `body` served in the environment it brings; as it stands where the endpoint runs no git."""
        if self.environments is None or (method, path) in OF_NO_ENVIRONMENT:
            yield
            return
        with self.environments.asking(self.environments.caller(path, body)):
            yield

    # -- the serial queue ---------------------------------------------------------

    def worker(self) -> None:
        while self._next_served():
            pass

    def _next_served(self) -> bool:
        """Serve the queue's next item; False once it stops the engine. In a call of its own: what a request brought, its
        caller's variables, is held by nothing of the worker's while it waits for the next (ADR-3.2.2, *Secrets*)."""
        job, future, progress = self.queue.get()
        asker = progress.caller
        if isinstance(job, Stop):
            with self.activity_lock:
                self.stopping = True
            self.connections.stop()
            with deal.unjudged():  # a broken line of the log leaves no engine that cannot be stopped
                print(f"tessr engine {os.getpid()}: stopping, {visible(job.cause)}", file=sys.stderr, flush=True)
            future.set_result({})
            for _, queued, _ in self.queue.close():
                queued.set_exception(_stopping_error())
            self._start(self._stop_when_replied)
            return False
        if isinstance(job, MintRequest):
            self._mint_group([(job, future, progress)] + self.queue.take_mints(asker))
            return True
        self.serving = [progress]
        try:
            with _as_asked(asker), deriving(self._derived(self.serving)):
                future.set_result(self._effect(lambda: self._run_side_effect(job, progress), progress))
        except BaseException as exc:
            future.set_exception(exc)
        finally:
            self.serving = []
            progress.done()
            self._ended()
        return True

    def _ended(self) -> None:
        """An operation ended: every request that waits behind it on the queue is told (ADR-3.3.4), so a client waits
        for one operation ahead and its own, however many environments mint before it. Run on the worker's thread."""
        for progress in self.queue.waiting():
            if progress.pulse is not None:
                progress.pulse.ended()

    def lost(self) -> None:
        """Once an attempt of a Ledger write has lost and the write goes on (ADR-2.2, *The bound*): each request the
        write serves and each request waiting behind it on the queue told that it progresses, and sent its interim
        answer when one is due, at most every `scopes.INTERIM_SECONDS` (`scopes.Pulse`, ADR-3.3.4). Run on the worker's
        thread, which alone answers a queued request's future; a request whose operation has returned has closed its
        pulse, so no interim answer is written to a connection whose final answer is being written; a request with no
        client to answer has no pulse."""
        for progress in self.serving + self.queue.waiting():
            if progress.pulse is not None:
                progress.pulse.received()
                progress.pulse.tick()

    def _derived(self, serving: list["Progress"]) -> Callable[[], None]:
        """What a side effect tells of each record it writes that the Derived index did not hold (`index.deriving`,
        ADR-3.3.4): every request it serves, a group of mints each of its requests, then each request waiting behind it
        on the queue, as a Ledger write that retries tells them (`lost`); a request with no client to answer has no
        pulse. Run on whichever thread writes the record, the worker's or an attribution worker's: each pulse writes
        under its own lock, and a request whose operation has returned has closed its pulse."""
        def told() -> None:
            for progress in serving + self.queue.waiting():
                if progress.pulse is not None:
                    progress.pulse.derived()
        return told

    def _run_side_effect(self, job: Callable[[], Any], progress: "Progress") -> Any:
        self.service.begin_operation()
        result = job()
        progress.phase = AFTER
        return _stamped(result, self.service.coordinate_read)

    def _mint_group(self, group: list[tuple[MintRequest, Future, "Progress"]]) -> None:
        """Every mint of the first one's environment waiting when the operation starts, before any other side effect, is
        served by it (`SerialQueue.take_mints`), with one push (ADR-3.2.2)."""
        def minted() -> dict[str, Any]:
            self.service.begin_operation()
            outcomes = self.service.mint([request for request, _, _ in group])
            for _, _, progress in group:
                progress.phase = AFTER
            return {"outcomes": outcomes, "coordinate": self.service.coordinate_read()}

        self.serving = [progress for _, _, progress in group]
        try:
            with _as_asked(group[0][2].caller), deriving(self._derived(self.serving)):
                answer = self._effect(minted, group[0][2])
        except BaseException as exc:
            for _, future, _ in group:
                future.set_exception(exc)
            return
        finally:
            self.serving = []
            for _, _, progress in group:
                progress.done()
            self._ended()
        for (_, future, _), outcome in zip(group, answer["outcomes"]):
            said = answer.get(UNREAD_FILES, [])
            if isinstance(outcome, BaseException):
                if isinstance(outcome, TesseraError):
                    _tell_unread(outcome, said)
                future.set_exception(outcome)
            else:
                outcome = {**outcome, UNREAD_FILES: said} if said else outcome
                future.set_result(_stamped(outcome, lambda: answer["coordinate"]))

    def _stop_when_replied(self) -> None:
        """Once no connection is being answered, the stop's own answer written among them, the serving loop ends: woken
        by the last answer (`leave`), never by a poll."""
        with self.activity_lock:
            self.activity_lock.wait_for(lambda: self.in_flight == 0)
            self.drained = True
        self.server.shutdown()

    def _start(self, target: Callable[[], None]) -> None:
        thread = threading.Thread(target=target, daemon=True)
        self.threads.append(thread)
        thread.start()

    def start(self) -> None:
        """The engine's own threads started: the serial queue's worker, the idle watch and the connection watch."""
        for target in (self.worker, self.idle_watch, self.watch_connections):
            self._start(target)

    def beside(self, job: Callable[[Engine], None]) -> None:
        """`job` run on a thread of its own beside the requests, in the environment that asks for it, whose memory stays
        until it ends; joined by `end` like the engine's own threads."""
        self._start(environments.carried(lambda: job(self)))

    def end(self) -> None:
        """Once `serve`'s loop has returned: every thread the engine started has ended, the watches told to, the worker
        and the stop having returned on their own, and so has every worker of the attribution pool, which the engine's
        service sized (`identity.POOL`), and every process of its scan pool (`scanpool.POOL`)."""
        self.ended.set()
        for thread in self.threads:
            thread.join()
        identity.POOL.end()
        scanpool.POOL.end()

    def identified(self, named: str) -> bool:
        """Whether a request naming the client's `$GIT_DIR` as `named`, its `X-Tessera-Git-Dir` value, is this clone's
        (ADR-3.2): the directory it names and the `$GIT_DIR` path recorded at start both of the device and inode recorded
        then. Finding its own path no longer of them, the clone moved or deleted while it ran, it records that it is
        displaced: the request is refused, then the engine stops (`stop_if_displaced`)."""
        if self.place is None or _place(self.clone[1]) != self.place:
            self.displaced = True
            return False
        try:
            directory = named_git_dir(named)
        except UnicodeDecodeError:
            return False
        return _place(directory) == self.place

    def stop_if_displaced(self) -> None:
        """Once a refusal is written, stop, once, as an idle exit does, when the `$GIT_DIR` recorded at start no longer
        names the directory it started in (`identified`), so a client starts the engine of the clone where it now
        stands."""
        with self.activity_lock:
            if not self.displaced or self.stopping:
                return
            self.stopping = True
        print(f"tessr engine {os.getpid()}: {visible(str(self.clone[1]))} no longer names the directory this engine started in; "
              "stopping", file=sys.stderr, flush=True)
        self.queue.put((Stop(f"{self.clone[1]} no longer names its directory"), Future(), Progress.own("shutdown")))

    def enter(self) -> bool:
        """Count a connection as being answered; False once the stop has drained, when it is answered nothing."""
        with self.activity_lock:
            if self.drained:
                return False
            self.in_flight += 1
            return True

    def leave(self) -> None:
        """A counted connection's answer is written, or it closed with no request; the last one wakes the stop waiting
        for it (`_stop_when_replied`)."""
        with self.activity_lock:
            self.in_flight -= 1
            self.last_activity = time.monotonic()
            if self.in_flight == 0:
                self.activity_lock.notify_all()

    def _asked_stop(self, client_build: str | None) -> Stop:
        """The stop a `shutdown` asks for, its cause naming the builds of the client that asked, of this engine, and of
        the package on disk (the stale-client amendment)."""
        found = disk_build()
        return Stop(f"asked by a client of build {client_build or 'none named'}; this engine is of build {self.build}, "
                    f"the package on disk of build {'unread' if found is None else found.digest}")

    def stop_outdated(self, client_build: str | None, found: str) -> None:
        """Once a request was refused because the package on disk is of build `found`, no longer the engine's (ADR-3.3.15):
        the stop, its cause naming the builds of the client refused, of this engine and of the package on disk. Every
        request admitted meanwhile is refused alike and asks it too: the first one the worker takes stops the engine,
        and the queue it closes then refuses the others; `shutdown` is served."""
        self.queue.put((Stop(f"the package on disk changed after this engine started: a client of build "
                             f"{client_build or 'none named'} was refused; this engine is of build {self.build}, the "
                             f"package on disk of build {found}"), Future(), Progress.own("shutdown")))

    def submit(self, job: Any, progress: "Progress") -> Any:
        """Run a side effect on the serial queue; its response carries the coordinate the operation read."""
        return self.enqueue(job, progress).result()

    def submit_then(self, then: Then, progress: "Progress") -> Any:
        """Run `then.job` on the serial queue, then `then.beside` on the request's thread, as one request of the
        service (`_side_effect`), its interim answers sent by `progress.pulse` (ADR-33.2.3, ADR-3.3.4)."""
        result = self.submit(then.job, progress)
        return {**result, **self._effect(lambda: then.beside(progress.pulse), progress)}

    def enqueue(self, job: Any, progress: "Progress") -> Future:
        """Queue a side effect on the serial queue, and return without waiting for it: its future, answered once the
        worker has run it (`submit` waits for it, a lazy fetch for at most what remains of its deadline)."""
        future: Future = Future()
        progress.phase = WHILE
        progress.asked_by(caller())
        if not self.queue.put((job, future, progress)):
            progress.done()
            raise _stopping_error()
        return future

    def read(self, job: Callable[[], Any], progress: "Progress") -> Any:
        """Run a read on the request's thread; its response carries the coordinate the read read. One that ends in a defect,
        or that leaves out a file a reader failed on, is run again, once, with the Derived index deleted
        (`_index_dropped`). A read that gives rewrites, or a plan, leaves out no file of the judged tree and is refused
        (`leftout.Unread`)."""
        progress.phase = READ
        left, drops = leftout.Left(), self.index_drops

        def run() -> Any:
            self.service.begin_operation()
            return _stamped(job(), self.service.coordinate_read)

        def served() -> Any:
            nonlocal left
            with (gitio.remembering(progress.memory), gitio.requesting(progress.request),
                  leftout.request(progress.request not in REFUSED_UNREAD and not progress.plans) as left):
                return self._with_unread(lambda: gitio.serve(run), left, progress)

        try:
            result = served()
            if not left.files or not self._index_dropped(leftout.Unread(left.files), progress, drops):
                return result
        except Exception as exc:
            if not self._index_dropped(exc, progress, drops):
                raise
        progress.memory = gitio.Memory()
        try:
            result = served()
        except Exception as exc:
            if _is_defect(exc):
                self.index_cleared = True
            raise
        if left.files:
            self.index_cleared = True
        return result

    def _with_unread(self, run: Callable[[], Any], left: leftout.Left, progress: "Progress") -> Any:
        """What `run` answers or refuses, with `unread_files`, each file it leaves out (ADR-40.2.5): of a
        check the older versions alone, a finding standing at each file of the judged tree."""
        try:
            result = run()
        except TesseraError as exc:
            _tell_unread(exc, self._unread_files(left))
            raise
        said = self._unread_files(left)
        if progress.request == CHECKED:
            said = [item for item in said if item["commit"] is not None]
        return {**result, UNREAD_FILES: said} if said else result

    def _unread_files(self, left: leftout.Left) -> list[dict[str, Any]]:
        """Each file of `left`, the trace of its failure written to the log once: those of the
        judged tree by path, then the older versions, the newest commit first, a version met at several commits named at
        the oldest of them."""
        files = left.files
        self.unread(files)
        commits = {place.commit for place in files if place.commit is not None and COMMIT.fullmatch(place.commit)}
        order = self.service.git.check("rev-list", "--topo-order", "--ignore-missing", *sorted(commits)).text.split() \
            if len(commits) > 1 else list(commits)
        ranks = {commit: at for at, commit in enumerate(order) if commit in commits}
        met: dict[tuple[str, Any], leftout.Place] = {}
        for place in sorted(files, key=lambda place: (place.path.encode("utf-8", "surrogateescape"),
                                                      ranks.get(place.commit, -1), place.commit or "")):
            met[place.path, files[place].digest or place.commit, place.commit is None] = place
        return [{"path": place.path, "commit": place.commit, "reason": files[place].reason} for place in
                sorted(met.values(), key=lambda place: (place.commit is not None, ranks.get(place.commit, -1)))]

    def _effect(self, run: Callable[[], Any], progress: "Progress") -> Any:
        """`run`, a side effect served as one request (`_side_effect`), and never run again: a defect that ends it drops the
        index for the requests that follow."""
        drops = self.index_drops
        try:
            with leftout.request() as left:
                return self._with_unread(lambda: _side_effect(run, progress), left, progress)
        except Exception as exc:
            self._index_dropped(exc, progress, drops)
            raise

    def _index_dropped(self, exc: Exception, progress: "Progress", drops: int) -> bool:
        """Whether `exc`, which ended a request, is a defect that a record of the Derived index may have caused, one
        written whole and wrong (ADR-29.2.5): the index is then deleted, with what the engine remembers of it, and the log
        says so. Not once a read met its defect again without the index: that one's cause lies elsewhere. `drops`: those
        before the request began. One made since stands for its own, and the request computes again."""
        served = self.service if self.environments is None else self.environments
        if not _is_defect(exc):
            return False
        with self.index_lock:
            if self.index_drops != drops:
                return True
            if self.index_cleared or not served.drop_index():
                return False
            self.index_drops += 1
        print(f"tessr engine {os.getpid()}: the Derived index was deleted, since {progress.request or progress.verb} ended "
              f"in a defect that one of its records may have caused: {type(exc).__name__}",
              file=sys.stderr, flush=True)
        return True

    def unread(self, files: dict[leftout.Place, leftout.Failure]) -> None:
        """The trace of each failure to read one of `files` written to the log, once a file and reason."""
        for place, failure in files.items():
            with self.unread_lock:
                told = (place, failure.reason) in self.unread_told
                self.unread_told.add((place, failure.reason))
            if not told:
                print(f"tessr engine {os.getpid()}: failed to read {ascii(str(place))}: {visible(failure.trace)}", file=sys.stderr,
                      flush=True)

    def advancing(self, seen: list[Any]) -> None:
        """Move the marks to the heads `seen` that a read read (ADR-2.2, rule 2), on the disk once this returns, and never
        behind the serial queue; the read is refused where a mark moved meanwhile to another history (`Service.advance`).
        A mark that cannot be written fails no read: the next command that fetches moves it first, or is refused."""
        with suppress(OSError):
            self.service.advance(seen)

    def recalled(self, job: Callable[[], Any], progress: "Progress") -> Any:
        """Answer the engine's state, a read, from its memory on the request's thread (`ENGINE_STATE`)."""
        progress.phase = READ
        return job()

    def state(self) -> dict[str, Any]:
        """`GET /v1/engine` (UGD-21): what serves this clone, from the engine's memory. Its pid comes with its pid
        space (`pid_space`), so a client in another prints none; `idle_seconds` is the idle period read at start. It
        reads no desired state, so its `coordinate` is null, never one located when it is answered."""
        runtime = self.service.runtime
        return {"engine": "running", "worktree": self.service.worktree.as_posix(),
                "log": runtime.log_path.as_posix(), "pid": os.getpid(), "pid_space": pid_space(),
                "api": API_VERSION, "build": self.build, "started": stamp(self.started_at),
                "up_seconds": int(time.monotonic() - self.started), "idle_seconds": self.idle_seconds,
                "kept": self.kept, "in_python": dict.fromkeys(NATIVE_PARTS, NO_NATIVE_BUILD), "coordinate": None}

    def is_question(self, method: str, path: str, body: dict[str, Any]) -> bool:
        """Whether a request is one of the three reads over the working tree as the disk holds it (ADR-15.2), never over
        an editor's buffers, or over a knowledge folder, whatever tree it names there."""
        return ((method, path) in KEPT_STATE_READS and body.get("overlay") is None
                and (isinstance(self.service, KnowledgeService)
                     or str(body.get("tree", self.service.default_tree)) == "worktree"))

    def told_beside(self, method: str, path: str, body: dict[str, Any]) -> str | None:
        """What an answer's `Server-Timing` says after the engine's own time: a question's refreshes, nothing for any
        other read; None for a request that is no read, whose answer carries no such header."""
        if not is_read(method, path, body):
            return None
        return NO_REFRESH if self.is_question(method, path, body) else ""

    def _question(self, job: Callable[[], Any]) -> Callable[[], Any]:
        """`job`, a question's: once it runs, the engine's state says what proves its answer."""
        def run() -> Any:
            self.kept = FOLDER_READ_ONCE if isinstance(self.service, KnowledgeService) else BUILT_AFRESH
            return job()
        return run

    def switch(self, job: Callable[[], Any], progress: "Progress") -> Any:
        """Run the door switch, a side effect, on the request's thread (UGD-6): a failure names the phase of a side
        effect, while it ran or after it completed, never that of a read."""
        progress.phase = WHILE
        return self._effect(lambda: self._run_side_effect(job, progress), progress)

    def idle_watch(self) -> None:
        while not self.ended.wait(min(1.0, self.idle_seconds / 4)):
            with self.activity_lock:
                quiet = time.monotonic() - self.last_activity
                idle = self.in_flight == 0 and quiet > self.idle_seconds
                if idle:
                    self.stopping = True
            if idle:
                self.queue.put((Stop(f"idle for {quiet:.0f} seconds"), Future(), Progress.own("shutdown")))
                return

    def peer_gone(self, method: str, path: str, status: int, error: OSError) -> None:
        """A peer closed its connection before the answer to its admitted request was written: one line naming
        the method, the routed path, the status and the error, no traceback."""
        print(f"tessr engine {os.getpid()}: a client closed its connection before the {status} answer to {method} "
              f"{visible(path)} was written ({_error_name(error)})", file=sys.stderr, flush=True)

    def body_cut(self, method: str, path: str, error: str) -> None:
        """An admitted request whose body was not read whole, never served: one line naming the method, the
        routed path and the error, no traceback."""
        print(f"tessr engine {os.getpid()}: the body of a request to {visible(method)} {visible(path)} was not read whole ({error}); "
              "it was not served", file=sys.stderr, flush=True)

    def watch_connections(self) -> None:
        """Every `WATCH_SECONDS` until the engine has ended, the unadmitted connections past their head deadline
        closed, and the line counting their closures and the one counting the shortages written when each is due."""
        while not self.ended.wait(WATCH_SECONDS):
            self.connections.watch()
            self.shortages.watch()

    # -- the doors ---------------------------------------

    def door_closed(self) -> bool:
        with self.door_lock:
            return self.mcp_door == CLOSED

    def switch_door(self, body: dict[str, Any]) -> dict[str, str]:
        """The kill switch: persisted before it is applied, applied under the lock every MCP reply is written
        under, so no MCP reply carrying data is written once the switch has returned."""
        door, state = body.get("door"), body.get("state")
        if door != MCP_DOOR:
            raise _door_usage("door", f'"{MCP_DOOR}"', door)
        if state not in (OPEN, CLOSED):
            raise _door_usage("state", f'"{OPEN}" or "{CLOSED}"', state)
        with self.door_lock:
            self.service.runtime.set_door(MCP_DOOR, state)
            self.mcp_door = state
        return {MCP_DOOR: state}

    def _admitted(self, client: str) -> McpPolicy:
        """Rule 2 of the admission, against the configuration this request reads (`Service.read_desired`): the `[mcp]`
        table holds the client name exactly. The door is read-only, so where the default branch cannot be located, the
        working tree's own `[mcp]` admits it (ADR-1.2, ADR-12)."""
        if isinstance(self.service, KnowledgeService):
            return self.service.policy(client)
        state = self.service.read_desired()[0]
        policy = state.mcp
        if policy is not None and client in policy.clients:
            return policy
        fetch = "" if state.local_mode else ", then fetch it: git fetch"
        location = f"{REGISTRIES_FILE}#mcp.clients"
        if policy is None:
            raise TesseraError(Diagnostic(
                "E-MCP-CLIENT", location, f'client "{client}" may not use the MCP door of this repository',
                f'an [mcp] table whose clients hold "{client}"', "no [mcp] table",
                f'add an [mcp] table with clients = [{toml_in_next(client, 'its name')}] to {REGISTRIES_FILE} on the default branch{fetch}'))
        declared = ", ".join(policy.clients) if policy.clients else "no client (clients is empty)"
        raise TesseraError(Diagnostic(
            "E-MCP-CLIENT", location, f'client "{client}" may not use the MCP door of this repository',
            f"one of {declared}", client or "no client name",
            f'add {toml_in_next(client, 'its name')} to [mcp] clients in {REGISTRIES_FILE} on the default branch{fetch}'))

    def gate(self, method: str, path: str, door: str) -> None:
        """A door request's refusals, before it is dispatched or queued: the hint door's read-only rule (ADR-22); the
        MCP door's kill switch, then read-only rule. Its allowlist is read in the request's environment (`_admitted`)."""
        if door == HINT_DOOR:
            _door_reads(HINT_DOOR, "E-HINT-READONLY", "the hint door is read-only", method, path)
            return
        if door != MCP_DOOR:
            raise _door_usage(DOOR_HEADER, f'"{MCP_DOOR}" or "{HINT_DOOR}"', door)
        if self.door_closed():
            raise _closed_error()
        _door_reads(MCP_DOOR, "E-MCP-READONLY", "the MCP door is read-only", method, path)

    def admit(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/door/admit`: the door open, then the client name declared; the bounds to send
        and the door's rate limit (UGD-6 S2)."""
        if body.get("door") != MCP_DOOR:
            raise _door_usage("door", f'"{MCP_DOOR}"', body.get("door"))
        if self.door_closed():
            raise _closed_error()
        policy = self._admitted(str(body.get("client", "")))
        if not isinstance(self.service, KnowledgeService):
            _session_started(self)
        return {"admitted": True, "max_results": policy.max_results, "max_bytes": policy.max_bytes,
                "max_calls_per_minute": policy.max_calls_per_minute}

    # -- dispatch -------------------------------------------------------------------

    def dispatch(self, method: str, path: str, body: dict[str, Any], progress: "Progress", door: str | None,
                 client_build: str | None) -> Any:
        """Serve `method` `path` with `body`, a JSON object: refused `unknown endpoint` off the table, then for a field
        that classes it (`_fields`), then run. `client_build`: the build the request names (`X-Tessera-Build`), which a
        `shutdown` writes to the engine log with the stop."""
        return self._route(method, path, body, progress, door, client_build)()

    def request_body(self, method: str, path: str, raw: bytes) -> dict[str, Any]:
        """A request's body as the engine reads it, once a door's gate has passed: refused `unknown endpoint`
        off the table, then unless it is a JSON object (`{}` when empty); each
        `E-CLI-USAGE` at the path, before anything runs, so no body a peer sends is answered `E-ENGINE-INTERNAL`."""
        _served(method, path)
        return _object(path, raw)

    def routes(self, method: str, path: str) -> bool:
        """Whether the engine serves `method` `path`: a row of the endpoint table, the one way a line it writes names a
        path, never a byte a peer chose."""
        return row_of(method, path) is not None

    def _retire_planned(self, body: dict[str, Any]) -> Callable[[], Any]:
        """`tessr retire --name`, `tessr retire <id> --release` (ADR-23.2.4) and `tessr retire <id> --plan`: a
        plan, which writes nothing, or the act."""
        service, by, plan_only = self.service, _optional(body, "by"), body["plan"]
        release, now = body.get("release") is True, body.get("now") is True
        if "name" in body:
            name = str(body["name"])
            return lambda: service.retire_name(name, by, plan_only, release, now)
        entry_id, reason, force = str(body.get("id", "")), str(body.get("reason", "")), body.get("force") is True
        return lambda: service.retire(entry_id, reason, by, release, plan_only, force, now)

    def _route(self, method: str, path: str, body: dict[str, Any], progress: "Progress", door: str | None,
               client_build: str | None) -> Callable[[], Any]:
        """What serves `method` `path`, not yet run: its row's handler (`HANDLERS`), run as `wire.is_read` classes the
        request, a read on the request's thread (the engine's state from its memory, `recalled`) and any other request
        on the serial queue, the door switch alone on the request's thread under the door lock. A method and path off
        the table, and a field that classes
        the request but is not a boolean, are refused before anything runs, here too for a caller in this process
        (`request_body` refuses them first for a peer). Nothing of the service is touched until it runs."""
        _served(method, path)
        _fields(method, path, body)
        progress.request = f"{method} {path}"
        progress.plans = row_of(method, path).cls != READ_ROW
        if isinstance(self.service, KnowledgeService):
            self.service.refuse_unserved(method, path)
        job = HANDLERS[(method, path)](self, body, door, client_build)
        if (method, path) == DOOR_SWITCH:
            return lambda: self.switch(job, progress)
        advance = _moves_marks(body, door)
        if is_read(method, path, body):
            if (method, path) == ENGINE_STATE:
                return lambda: self.recalled(job, progress)
            read = self._advanced(job, self.advancing) if advance else job
            if self.is_question(method, path, body):
                read = self._question(read)
            waits = (method, path) in FETCHED_FIRST if door == MCP_DOOR else (method, path) == FIND
            if waits and not isinstance(self.service, KnowledgeService):
                read = self._after_the_fetch(read)
            return lambda: self.read(read, progress)
        if isinstance(job, Then):
            if advance:
                job = Then(self._advanced(job.job, lambda seen: self.service.advance(seen)), job.beside)
            return lambda: self.submit_then(job, progress)
        if advance and callable(job):
            job = self._advanced(job, lambda seen: self.service.advance(seen))
        return lambda: self.submit(job, progress)

    def _after_the_fetch(self, read: Callable[[], Any]) -> Callable[[], Any]:
        """`read`, once the session's fetch it asks for has ended (`_fetched_first`), as an operation of its own, which
        records nothing read before that fetch."""
        def run() -> Any:
            _fetched_first(self)
            self.service.begin_operation()
            return read()
        return run

    def _advanced(self, job: Callable[[], Any], moved: Callable[[list[Any]], Any]) -> Callable[[], Any]:
        """`job`, a command's read or side effect, then the move of the marks to the Ledger heads it read (ADR-2.2, rule
        2), read on the command's own reader (`Service.seen`) and written before the command answers:
        by `moved`, `advancing` for a read, `Service.advance` for a side effect, which the queue runs. A command that
        raised read nothing it answers by. One refused for a Ledger that went to another
        history, whichever it is, names what it did before (`Acted.told`, ADR-2.2)."""
        def run() -> Any:
            with acted.acting(self.service.worktree, self.service.runtime.git_dir) as act:
                try:
                    answer = job()
                    seen = self.service.seen()
                    if seen:
                        moved(seen)
                    return answer
                except TesseraError as refused:
                    if not any(diagnostic.code == "E-ALLOC-REGRESSION" for diagnostic in refused.diagnostics):
                        raise
                    raise act.told(refused) from refused
        return run


def _moves_marks(body: dict[str, Any], door: str | None) -> bool:
    """Whether a request is a command whose reads move the marks (ADR-2.2, rule 2): one of the CLI door, which names
    no door, and is no plan. The MCP door names its own and moves none; the language server's requests, sent with no
    door, each carry its editor's buffers (`overlay`), which no command of the CLI sends, and move none."""
    return door is None and body.get("plan") is not True and "overlay" not in body


def _door_reads(door: str, code: str, message: str, method: str, path: str) -> None:
    """A read-only door's rule: every method and path that none of the door's rows of the endpoint table
    holds is refused, served by the engine or not, `expected` the door's rows in the table's order."""
    rows = door_rows(door)
    if row_of(method, path) not in rows:
        raise TesseraError(Diagnostic(code, path, message, ", ".join(f"{row.method} {row.path}" for row in rows),
                                      f"{method} {path}", "run the verb through the tessr CLI, under a human's review"))


def _read_from_folder(method: str, path: str, clone: str) -> None:
    """A request naming its clone from the folder above it (`X-Tessera-Clone`) is a read (ADR-37.2.3): any other row is
    refused `E-ROOT-WRITE` before anything runs, so nothing is written in a clone its user did not choose."""
    if _served(method, path).cls != READ_ROW:
        raise fail("E-ROOT-WRITE", path, f"a request from the folder above the clone {clone} reads, and this endpoint "
                   "is no read", "a read row of the endpoint table", f"{method} {path}",
                   "send the request from inside the clone, without X-Tessera-Clone")


def _served(method: str, path: str) -> Endpoint:
    """The row of `method` `path`; a method and path the table does not declare is refused `unknown endpoint`."""
    row = row_of(method, path)
    if row is None:
        raise TesseraError(Diagnostic("E-CLI-USAGE", path, "unknown endpoint", "an API version 1 endpoint",
                                      f"{method} {path}", "upgrade the client and the engine together"))
    return row


_JSON_TYPES = ((bool, "boolean"), (int, "number"), (float, "number"), (str, "string"), (list, "array"),
               (type(None), "null"))
"""Each JSON value's type as a refusal names it; `bool` before `int`, which it subclasses."""


def _object(path: str, raw: bytes) -> dict[str, Any]:
    """A request's body, a JSON object, `{}` when it is empty. A body the engine cannot read as a JSON object
    is the caller's error, refused `E-CLI-USAGE` at the path, its `found` one of five: bytes that are not UTF-8; text
    that is not JSON; JSON nested past the interpreter's recursion limit; an integer past Python's limit on its
    digits, the one other `ValueError` `json.loads` raises; or, for JSON that is not an object, the JSON type it is."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        found = "bytes that are not UTF-8"
    else:
        try:
            body = json.loads(text or "{}")
        except json.JSONDecodeError:
            found = "text that is not JSON"
        except RecursionError:
            found = "JSON nested deeper than the engine reads"
        except ValueError:
            found = "a JSON integer longer than the engine reads"
        else:
            if isinstance(body, dict):
                return body
            found = next(name for kind, name in _JSON_TYPES if isinstance(body, kind))
    raise TesseraError(Diagnostic("E-CLI-USAGE", path, "a request's body is a JSON object", "a JSON object", found,
                                  "send the body as a JSON object, {} for none"))


def _fields(method: str, path: str, body: dict[str, Any]) -> None:
    """Every field that classes a request is a JSON boolean: `plan`, required on a plan row and on
    `converge`, `false` for the act; `staged_if_policy`, optional on a plan row, its absence `false`. A missing `plan`,
    or any other value of either, is refused before anything runs: the engine never guesses a plan or an act."""
    row = _served(method, path)
    if row.cls == PLAN or (method, path) == CONVERGE:
        if not isinstance(body.get("plan"), bool):
            found = json.dumps(body["plan"], ensure_ascii=False) if "plan" in body else "no plan"
            raise TesseraError(Diagnostic("E-CLI-USAGE", path, "this endpoint's body carries plan, true or false",
                                          '"plan": true or false', found,
                                          'send "plan": true for the plan, or "plan": false for the act'))
    if row.cls == PLAN and "staged_if_policy" in body and not isinstance(body["staged_if_policy"], bool):
        raise TesseraError(Diagnostic("E-CLI-USAGE", path, "staged_if_policy, when sent, is true or false",
                                      '"staged_if_policy": true or false',
                                      json.dumps(body["staged_if_policy"], ensure_ascii=False),
                                      'send "staged_if_policy": true for the staged adoption, or leave it out'))


def _adopt(engine: Engine, body: dict[str, Any]) -> Callable[[], Any]:
    svc = engine.service
    if body.get("provisional") is True:
        return lambda: svc.adopt([str(item) for item in body.get("paths", [])], body["plan"], True)
    if body["plan"]:
        return lambda: svc.adopt([str(item) for item in body.get("paths", [])], True)
    if body.get("staged_if_policy") is True:
        return lambda: svc.adopt_staged(None if body.get("index_file") is None else str(body["index_file"]))
    return lambda: svc.adopt([str(item) for item in body.get("paths", [])], False)


def _mint(engine: Engine, body: dict[str, Any]) -> Any:
    """A mint's plan, a job; or its act, the request the serial queue serves with every mint waiting behind it."""
    request = MintRequest(str(body.get("registry", "")), str(body.get("title", "")),
                          bool(body.get("provisional", False)), tuple(str(alias) for alias in body.get("aliases", ())),
                          _optional(body, "in"), bool(body["plan"]), tuple(str(title) for title in body.get("also", ())), environments.author_date())
    if body["plan"]:
        return lambda: engine.service.mint_plan(request)
    return request


def _retire(engine: Engine, body: dict[str, Any]) -> Callable[[], Any]:
    if "name" in body or body["plan"] or body.get("release") is True:
        return engine._retire_planned(body)
    return lambda: engine.service.retire(str(body.get("id", "")), str(body.get("reason", "")), _optional(body, "by"),
                                         force=body.get("force") is True, now=body.get("now") is True)


def _pair(body: dict[str, Any]) -> tuple[Any, Any]:
    """A readdressing's two operands, each None when the body names none."""
    return body.get("from"), body.get("to")


def _refresh(engine: Engine, body: dict[str, Any], door: str | None) -> Callable[[], Fetched | None] | None:
    """The lazy fetch a `check`, `brief`, `resolve` or `status` request asks for with `"lazy_fetch": true` (ADR-26.2.8,
    ADR-26.2.4), honoured from the CLI door alone, a request naming no door; None for any other: the MCP door runs no
    lazy fetch, and its reads in a clone that lacks a Ledger a fetch could bring wait for the session's fetch instead
    (`_fetched_first`, ADR-22.2.5). Its Ledgers are fetched on the serial queue, as every Ledger fetch is, under `LAZY_FETCH_SECONDS` counted
    from the moment the run asks for it: its wait in the queue, behind a side effect, counts, and the run waits for it
    no longer than the deadline (`lazy_fetch` runs no git once it has passed). Its foreign scopes are then fetched on
    the run's own thread, beside the queue, within `scopes.LAZY_SECONDS` of their own, a scope whose store another
    fetch holds judged as it stands (`Service.lazy_fetch_scopes`, ADR-33.2.3), so no side effect queued behind the run
    waits for them. Its answer is the view after the fetch (`Fetched`); None once the deadline has passed, the Ledger
    fetch then left to a queue that will not run it, and the lazy fetch paused; None with no fetch queued while it is
    paused (`Service.lazy_fetch_paused`), as when the fetch fails."""
    if door is not None or body.get("lazy_fetch") is not True:
        return None

    def refresh() -> Fetched | None:
        if engine.service.lazy_fetch_paused():
            return None
        deadline = time.monotonic() + LAZY_FETCH_SECONDS
        behind = engine.service.seen()
        future = engine.enqueue(lambda: engine.service.lazy_fetch(deadline, behind), Progress.own("lazy fetch"))
        try:
            answer = future.result(max(0.0, deadline - time.monotonic()))
        except TimeoutError:
            engine.service.pause_lazy_fetch()
            return None
        fetched = answer["fetched"]
        return None if fetched is None else engine.service.lazy_fetch_scopes(fetched, answer["scopes"])

    return refresh


def _session(engine: Engine) -> dict[str, Any]:
    """`POST /v1/session` (ADR-22.2.5), the session's start asking for the ledgers of a clone that never fetched them,
    a read answered on the request's thread before any fetch runs: `{"fetch": "queued", "remote": <name>}` when one is
    queued or running, `{"fetch": null}` when none is (`_session_queued`). No answer of this row waits for the fetch."""
    remote = _session_queued(engine)
    return {"fetch": None} if remote is None else {"fetch": "queued", "remote": remote}


def _session_queued(engine: Engine) -> str | None:
    """The remote of the session's fetch queued or running, which this call queues where none is and a fetch could
    bring a declared Ledger that the clone lacks (`Service.session_asked`); None when none is. A fetch it queues runs on the serial queue, under
    `SESSION_FETCH_SECONDS` counted from its asking (`Service.session_fetch`)."""
    remote, queue = engine.service.session_asked()
    if queue:
        engine.enqueue(lambda: _session_fetch(engine, remote), Progress.own("session fetch"))
        engine.beside(lambda started: _cold(started, "cold scan", started.service.cold_scan))
        engine.beside(lambda started: _cold(started, "cold row tables", started.service.cold_rows))
    return remote


def _refused_unread(name: str, refused: TesseraError) -> None:
    """The refusal of a job of the session's whose answer no request reads, on one line of the engine's log."""
    line = " ".join(part.strip() for part in recorded(refused.diagnostics[0].to_json()).splitlines())
    print(f"tessr engine {os.getpid()}: the session's {name}: {line}", file=sys.stderr, flush=True)


def _cold(engine: Engine, name: str, derive: Callable[[], None]) -> None:
    """One of the session's cold derivations beside its fetch (`Service.cold_scan`, `Service.cold_rows`, ADR-3.2), on
    a thread of its own, whose answer no request reads: a refusal, or the OS refusing a resource (AC-244), is written
    to the engine's log as one line, and the read that needs the records derives them itself and gives its own
    answer."""
    try:
        with gitio.requesting(f"the engine's {name}"), leftout.request(leaves=True) as left:
            gitio.serve(derive)
        if left.files:
            engine.unread(left.files)
    except TesseraError as exc:
        _refused_unread(name, exc)
    except Exception as exc:
        found = limits.refusal(exc)
        if found is None:
            raise
        print(f"tessr engine {os.getpid()}: the session's {name}: out of {found.resource} ({found.name})",
              file=sys.stderr, flush=True)


def _session_started(engine: Engine) -> None:
    """At the door's admission: in a clone that lacks a Ledger a fetch could bring, the session's fetch queued and its
    cold scan started beside it, as `POST /v1/session` starts them (ADR-3.2, ADR-22.2.5), waiting for neither. A
    refusal here is the first read's own to give, as before that read (`_fetched_first`)."""
    def ask() -> None:
        try:
            _session_queued(engine)
        except TesseraError:
            return
    gitio.serve(ask)


def _fetched_first(engine: Engine) -> None:
    """Before an MCP read (`FETCHED_FIRST`, ADR-22.2.5) and `tessr find` in a shell (ADR-36.2): where a fetch could bring
    a declared Ledger that the clone lacks, the session's fetch queued as `POST /v1/session` queues it, under its gates,
    then waited for until it ends, at most to its own deadline (`Service.session_wait`). Asked in a request scope and a
    memory of its own, so the read that follows remembers nothing it read before the fetch. A refusal here is
    the read's own to give: the read, which asks the same configuration, gives it."""
    def ask() -> None:
        try:
            remote = _session_queued(engine)
        except TesseraError:
            return
        if remote is not None:
            engine.service.session_wait()
    with gitio.remembering(gitio.Memory()):
        gitio.serve(ask)


def _session_fetch(engine: Engine, remote: str) -> bool:
    """The session's fetch on the serial queue, whose answer no request reads: a refusal, a regressed ledger
    (`E-ALLOC-REGRESSION`), is written to the engine's log as one line, and changes no answer (ADR-22.2.5)."""
    try:
        return engine.service.session_fetch(remote)
    except TesseraError as exc:
        _refused_unread("fetch", exc)
        return False


WRITE_LEDGERS = frozenset({"/v1/mint", "/v1/adopt", "/v1/retire", "/v1/sync", "/v1/converge", "/v1/draft/stop", "/v1/reset",
                           "/v1/purge", "/v1/restore", "/v1/clear"})
"""The acts that write a Ledger, refused in a clone whose place a copy took before they judge anything (ADR-3.2.2)."""

FIND = ("POST", "/v1/find")
FETCHED_FIRST = frozenset({("POST", "/v1/brief"), ("POST", "/v1/resolve"), ("POST", "/v1/check"), ("GET", "/v1/status"),
                           ("POST", "/v1/list"), FIND, ("POST", "/v1/cites"), ("POST", "/v1/citers"), ("GET", "/v1/kinds")})
"""The MCP door's read rows a request waits on the session's fetch before (`_fetched_first`, ADR-22.2.5): those whose
answer reads the ledgers; never `hint`, `validate`, the door's switch or its admission."""


def _was(route: str, body: dict[str, Any], name: str = "was") -> list[str]:
    """The old tips a request names in its field `name`, a list of commits, empty when absent; any other value is refused
    `E-CLI-USAGE`."""
    was = body.get(name, [])
    if not (isinstance(was, list) and all(isinstance(commit, str) for commit in was)):
        raise TesseraError(Diagnostic("E-CLI-USAGE", route, f"{name}, when sent, is a list of commits",
                                      f'"{name}": a list of strings', json.dumps(was, ensure_ascii=False),
                                      "send each old tip as a string"))
    return was


Handler = Callable[[Engine, dict[str, Any], "str | None", "str | None"], Any]
"""A row's handler: from the engine, the request's body, its door and the build its client names, what serves it, not
yet run: a job, or the item the serial queue serves (a mint's `MintRequest`, the `Stop` a `shutdown` asks for)."""
HANDLERS: dict[tuple[str, str], Handler] = {
    ("GET", "/v1/status"): lambda engine, body, door, build: lambda: engine.service.status(
        _refresh(engine, body, door)),
    ("GET", "/v1/kinds"): lambda engine, body, door, build: engine.service.kinds,
    ("POST", "/v1/list"): lambda engine, body, door, build: lambda: engine.service.list_entries(
        str(body.get("registry", "")), str(body.get("tree", engine.service.default_tree)),
        0 if "bounds" in body else int(body.get("offset", 0))),
    ("POST", "/v1/find"): lambda engine, body, door, build: lambda: engine.service.find(body),
    ("POST", "/v1/registry"): lambda engine, body, door, build: lambda: engine.service.registry_entries(
        str(body.get("registry", "")), str(body.get("tree", engine.service.default_tree)),
        0 if "bounds" in body else int(body.get("offset", 0)), _refresh(engine, body, door)),
    ("POST", "/v1/validate"): lambda engine, body, door, build: lambda: engine.service.validate(
        str(body.get("source", "default"))),
    ("POST", "/v1/resolve"): lambda engine, body, door, build: lambda: engine.service.resolve(
        str(body.get("address", "")), str(body.get("tree", engine.service.default_tree)), _refresh(engine, body, door)),
    ("POST", "/v1/cites"): lambda engine, body, door, build: lambda: engine.service.cites(str(body.get("address", ""))),
    ("POST", "/v1/citers"): lambda engine, body, door, build: lambda: engine.service.citers(
        body, stamped=door == MCP_DOOR),
    ("POST", "/v1/brief"): lambda engine, body, door, build: (
        (lambda: engine.service.brief_at(body)) if "path" in body else (lambda: engine.service.brief(
            str(body.get("term", "")), str(body.get("tree", engine.service.default_tree)), body.get("overlay"),
            body.get("short") is True, body.get("list"), _refresh(engine, body, door),
            None if "bounds" in body or "list" not in body else body.get("offset", 0), body.get("named") is True))),
    ("POST", "/v1/check"): lambda engine, body, door, build: lambda: engine.service.check(
        str(body.get("tree", engine.service.default_tree)), bool(body.get("changed", False)),
        None if body.get("index_file") is None else str(body["index_file"]), body.get("overlay"), body.get("units"),
        body.get("propose"), body.get("fetched") is True, _refresh(engine, body, door), body.get("files") is True,
        body.get("first") is True, body.get("hook") is True, body.get("history") is not False,
        _was("/v1/check", body), _was("/v1/check", body, "left")),
    ("POST", "/v1/rewritten"): lambda engine, body, door, build: lambda: engine.service.rewritten(
        _was("/v1/rewritten", body), str(body.get("rewrite", "")), _refresh(engine, body, door)),
    ("POST", "/v1/graph"): lambda engine, body, door, build: lambda: engine.service.graph(
        str(body.get("tree", engine.service.default_tree))),
    ("POST", "/v1/hint"): lambda engine, body, door, build: lambda: engine.service.hint(
        str(body.get("text", "")), str(body.get("tree", engine.service.default_tree))),
    ("POST", "/v1/session"): lambda engine, body, door, build: lambda: _session(engine),
    ("POST", "/v1/locate"): lambda engine, body, door, build: lambda: engine.service.locate(body),
    ("POST", "/v1/complete"): lambda engine, body, door, build: lambda: engine.service.complete(body),
    ("POST", "/v1/citations"): lambda engine, body, door, build: lambda: engine.service.citations(body),
    ("POST", "/v1/text-links"): lambda engine, body, door, build: lambda: engine.service.text_links(body),
    ("POST", "/v1/rename"): lambda engine, body, door, build: lambda: engine.service.rename(body),
    ("GET", "/v1/door"): lambda engine, body, door, build: lambda: {MCP_DOOR: CLOSED if engine.door_closed() else OPEN},
    ("POST", "/v1/door/admit"): lambda engine, body, door, build: lambda: engine.admit(body),
    ENGINE_STATE: lambda engine, body, door, build: engine.state,
    ("POST", "/v1/kb/import"): lambda engine, body, door, build: lambda: engine.service.kb_import(body.get("path"),
                                                                                                   door),
    ("POST", "/v1/adopt"): lambda engine, body, door, build: _adopt(engine, body),
    ("POST", "/v1/migrate"): lambda engine, body, door, build: lambda: engine.service.migrate(
        str(body.get("registry", "")), body["plan"]),
    ("POST", "/v1/move"): lambda engine, body, door, build: lambda: engine.service.move(
        str(body.get("registry", "")), _optional(body, "path"), _optional(body, "template"), body["plan"]),
    ("POST", "/v1/renumber"): lambda engine, body, door, build: lambda: engine.service.renumber(
        body["plan"], [(str(pair.get("from", "")), str(pair.get("to", ""))) for pair in body.get("pairs", [])],
        *_was("/v1/renumber", body)),
    ("POST", "/v1/readdress"): lambda engine, body, door, build: lambda: engine.service.readdress(
        body["plan"], *_pair(body)),
    ("POST", "/v1/confirm"): lambda engine, body, door, build: lambda: engine.service.confirm(
        [str(address) for address in body.get("addresses", [])], body["plan"]),
    ("POST", "/v1/fix"): lambda engine, body, door, build: lambda: engine.service.fix(body["plan"], body.get("paths"),
                                                                                     *_was("/v1/fix", body)),
    ("POST", "/v1/reset"): lambda engine, body, door, build: lambda: engine.service.reset(body, body["plan"]),
    ("POST", "/v1/purge"): lambda engine, body, door, build: lambda: engine.service.purge(body, body["plan"]),
    ("POST", "/v1/restore"): lambda engine, body, door, build: lambda: engine.service.restore(body, body["plan"]),
    ("POST", "/v1/clear"): lambda engine, body, door, build: lambda: engine.service.clear(body, body["plan"]),
    ("POST", "/v1/mint"): lambda engine, body, door, build: _mint(engine, body),
    ("POST", "/v1/retire"): lambda engine, body, door, build: _retire(engine, body),
    ("POST", "/v1/sync"): lambda engine, body, door, build: (
        (lambda: engine.service.sync(True)) if body.get("plan") is True
        else Then(lambda: engine.service.sync(False, _optional(body, "digest")), engine.service.fetch_scopes)),
    ("POST", "/v1/init"): lambda engine, body, door, build: (
        _agents(engine, body) if body.get("agents") else _init(engine, body)),
    CONVERGE: lambda engine, body, door, build: _converge(engine, body),
    ("POST", "/v1/identity"): lambda engine, body, door, build: lambda: engine.service.identity(),
    ("POST", "/v1/fetch"): lambda engine, body, door, build: (
        (lambda: engine.service.fetch(True)) if body["plan"]
        else Then(lambda: engine.service.fetch(False, body.get("rebuild") is True), engine.service.fetch_scopes)),
    ("POST", "/v1/detect"): lambda engine, body, door, build: lambda: engine.service.detect(
        [str(key) for key in body.get("registries", [])], body["plan"], body.get("shape") is True,
        **({"answers": None if body.get("answers") is None else [str(item) for item in body["answers"]],
            "ended": _optional(body, "ended")} if {"answers", "ended"} & body.keys() else {})),
    ("POST", "/v1/declare"): lambda engine, body, door, build: lambda: (
        engine.service.declare_global(str(body.get("path", "")), _optional(body, "key"), _optional(body, "prefix"),
                                      _optional(body, "title"), _optional(body, "column"), body["plan"],
                                      {answer: [str(item) for item in body.get(answer, [])]
                                       for answer in DECLARE_ANSWERS})
        if body.get("global") is True else engine.service.declare_registry(
            str(body.get("path", "")), _optional(body, "key"), _optional(body, "prefix"), _optional(body, "title"),
            body["plan"], {answer: [str(item) for item in body.get(answer, [])] for answer in DECLARE_ANSWERS},
            None if body.get("answers") is None else [str(item) for item in body["answers"]],
            _optional(body, "ended"), [str(item) for item in body.get("record", [])],
            [str(item) for item in body.get("reused", [])], _optional(body, "candidates"))),
    ("POST", "/v1/horizon"): lambda engine, body, door, build: lambda: engine.service.setup_horizon(
        str(body.get("commit", "")), body["plan"]),
    ("POST", "/v1/relink"): lambda engine, body, door, build: lambda: engine.service.relink(
        str(body.get("id", "")), str(body.get("path", "")), body.get("now") is True),
    ("POST", "/v1/index"): lambda engine, body, door, build: engine.service.rebuild_index,
    ("POST", "/v1/hooks"): lambda engine, body, door, build: engine.service.hooks_install,
    ("POST", "/v1/draft"): lambda engine, body, door, build: engine.service.draft_start,
    ("POST", "/v1/draft/stop"): lambda engine, body, door, build: (
        (lambda: engine.service.draft_stop(True)) if body.get("plan") is True
        else Then(partial(engine.service.draft_stop, False, _optional(body, "digest"), **_asked("/v1/draft/stop", body)),
                  engine.service.fetch_scopes)),
    DOOR_SWITCH: lambda engine, body, door, build: lambda: engine.switch_door(body),
    ("POST", SHUTDOWN_PATH): lambda engine, body, door, build: engine._asked_stop(build),
}
"""One handler per row of the endpoint table, keyed by its method and path."""


def _bound(handlers: dict[tuple[str, str], Handler]) -> None:
    """The engine serves exactly the endpoint table: this module does not load when a row has no handler or a
    handler has no row."""
    declared = [(row.method, row.path) for row in ENDPOINTS]
    unbound = [f"{method} {path}" for method, path in declared if (method, path) not in handlers]
    unrowed = [f"{method} {path}" for method, path in handlers if (method, path) not in declared]
    if unbound or unrowed:
        raise ImportError(f"the engine's handlers do not match the endpoint table: rows without a handler: "
                          f"{', '.join(unbound) or 'none'}; handlers without a row: {', '.join(unrowed) or 'none'}")


_bound(HANDLERS)


class Progress:
    """How far a request got (amended): before its operation began, a read, a side effect while it runs on
    the queue, or a side effect that completed; a failure names the phase so that a non-idempotent request is never
    retried blind. `pulse`: what sends the request's interim answers while a foreign scope fetch it runs receives
    bytes (`Then`, ADR-33.2.3), while a Ledger write it is served by or waits behind retries (`Engine.lost`), or
    while its judgement, or the side effect it waits behind on the queue, writes Derived-index records the index did
    not hold (`Engine._derived`, ADR-3.3.4). `memory`: what the request remembers on every thread that serves it
    (`gitio.remembering`), so a remote it asks is asked once (ADR-26.2.3)."""

    def __init__(self, verb: str, pulse: scopes.Pulse | None = None, request: str | None = None):
        self.verb = verb
        self.phase = BEFORE
        self.pulse = pulse
        self.memory = gitio.Memory()
        self.plans = False
        """Whether it plans a side effect, which its act would refuse for a file that no reader could read."""
        self.request = request
        """What the engine's log names the request by (`gitio.requesting`): its method and path once the endpoint table
        routes it, never a byte a peer chose; the engine's own job's name for a job of its own."""
        self.caller: Caller | None = None

    def asked_by(self, asker: Caller | None) -> None:
        """`asker`'s environment is at work from now until the queue has served this (`done`)."""
        if asker is not None:
            asker.environment.hold(asker.variables)
        self.caller = asker

    def done(self) -> None:
        asker, self.caller = self.caller, None
        if asker is not None:
            asker.environment.let_go()

    @classmethod
    def own(cls, verb: str) -> "Progress":
        """The progress of a job the engine queues of its own, named `the engine's <verb>`."""
        return cls(verb, request=f"the engine's {verb}")


def _stamped(result: Any, coordinate: Callable[[], str | None]) -> Any:
    """An operation's response with the coordinate it read, `coordinate()`, asked only when the response holds none: a
    stamp it computed itself is kept, and locating none runs no git (a lazy fetch past its deadline, ADR-26.2.8)."""
    if isinstance(result, dict) and "coordinate" not in result:
        return {**result, "coordinate": coordinate()}
    return result


def _side_effect(run: Callable[[], Any], progress: Progress) -> Any:
    """`run`, a side effect and its stamp, served as one request (`gitio.serve`, ADR-29.2.1): a reader failure is its
    answer, `found` naming the phase it happened in and `next` to read the state before sending it again
    (ADR-29.2.2), as `E-ENGINE-INTERNAL` does in those phases."""
    try:
        with gitio.remembering(progress.memory), gitio.requesting(progress.request):
            return gitio.serve(run, lambda: progress.phase)
    except gitio.ReaderFailed as failure:
        if failure.denied and (failure.phase != AFTER or failure.of_scope):
            raise
        phase = (f"while {progress.verb} ran (its effect may be partial)" if failure.phase != AFTER
                 else f"after {progress.verb} completed (its effect happened; the response could not be built)")
        raise TesseraError(Diagnostic(
            "E-GIT", "git cat-file", "a git cat-file --batch read failed",
            "every question answered in protocol, then exit status 0 within 1 s of its input being closed",
            f"a failure {phase}: {failure.found}",
            f"{progress.verb} is not idempotent, so read the state before sending it again: tessr status && git status"
        )) from None


def _tell_unread(refusal: TesseraError, said: list[dict[str, Any]]) -> None:
    """Adds to `refusal` the files `said`, less those it is located at."""
    located = {diagnostic.location.removesuffix(":1:1") for diagnostic in refusal.diagnostics}
    left = [item for item in said if str(leftout.Place(item["path"], item["commit"])) not in located]
    if left:
        refusal.extra = {**refusal.extra, UNREAD_FILES: left}


def _is_defect(exc: Exception) -> bool:
    """Whether `exc` is a defect of the engine: no refusal, no limit of the machine, no full disk, and no file that the
    system denies (ADR-3.2.2), whose index is another account's to delete."""
    if isinstance(exc, TesseraError):
        return any(diagnostic.code == "E-ENGINE-INTERNAL" for diagnostic in exc.diagnostics)
    return limits.refusal(exc) is None and not no_room(exc) and not isinstance(exc, PermissionError)


def _internal_payload(progress: Progress) -> dict[str, Any]:
    trace = traceback.format_exc(limit=8).strip().replace("\n", " | ")
    if progress.phase in (BEFORE, READ):
        found = f"a failure in a read, which changed nothing: {trace}"
        next_action = "report this defect with the engine log"
    else:
        phase = (f"while {progress.verb} ran (its effect may be partial)" if progress.phase == WHILE
                 else f"after {progress.verb} completed (its effect happened; the response could not be built)")
        found = f"a failure {phase}: {trace}"
        next_action = (f"report this defect with the engine log; {progress.verb} is not idempotent, so read the state "
                       "before retrying: tessr status && git status")
    diag = Diagnostic("E-ENGINE-INTERNAL", "engine", "the engine failed unexpectedly", "a completed operation", found,
                      next_action)
    return {"error": diag.to_json(), "exit": CATALOG["E-ENGINE-INTERNAL"].exit}


def _phase(progress: Progress) -> str:
    """How far a request that a limit refused had got, as its `found` says it."""
    return {BEFORE: f"before {progress.verb} began, which changed nothing",
            READ: "in a read, which changed nothing",
            WHILE: f"while {progress.verb} ran (its effect may be partial)",
            AFTER: f"after {progress.verb} completed (its effect happened)"}[progress.phase]


def _exhausted_payload(refused: limits.Refusal, progress: Progress) -> dict[str, Any]:
    """`E-ENGINE-EXHAUSTED` for a request admitted, then refused a descriptor, a thread or a process
    (`E-ENGINE-EXHAUSTED` in full): `found`
    the OS error, the phase and the limits; `next` how to free or raise them, then to send the request again, or, for a
    side effect whose operation had begun, to read the state first."""
    diag = Diagnostic("E-ENGINE-EXHAUSTED", "engine",
                      "the engine has no free descriptor, thread or process to serve the request",
                      "a free descriptor, thread and process",
                      f"{refused.error} ({refused.name}), {_phase(progress)}; out of {refused.resource}; {limits.limits()}",
                      limits.next_step(progress.phase in (BEFORE, READ)))
    return {"error": diag.to_json(), "exit": CATALOG["E-ENGINE-EXHAUSTED"].exit}


def _full_payload(refused: OSError, progress: Progress, root: Path) -> dict[str, Any]:
    """`E-ENGINE-EXHAUSTED` for a file the disk has no room for, named under `root`, the tree the engine serves, or
    whole."""
    path = Path(refused.filename)
    refusal = no_room_refusal(path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix(),
                              refused, _phase(progress), progress.phase in (BEFORE, READ))
    return {"error": refusal.to_json(), "exit": refusal.exit_code}


def _failed_payload(exc: Exception, progress: Progress, engine: Engine) -> tuple[int, dict[str, Any]]:
    """An unexpected failure's answer: a limit, or a disk with no room, is `E-ENGINE-EXHAUSTED` (503), anything else
    `E-ENGINE-INTERNAL` (500), a defect."""
    refused = limits.refusal(exc)
    if refused is not None:
        return 503, _exhausted_payload(refused, progress)
    another = denied.under(engine.service.runtime.dir, exc) if engine.environments is not None and isinstance(exc, OSError) else None
    if another is not None:
        return 503, {"error": another.to_json(), "exit": another.exit_code}
    if no_room(exc):
        return 503, _full_payload(exc, progress, engine.service.worktree)
    return 500, _internal_payload(progress)


def make_handler(engine: Engine) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        connections = engine.connections
        shortages = engine.shortages
        timeout = PEER_WAIT_SECONDS
        """Each read of the connection waits at most this for its next bytes; a read or a write that times out closes
        the connection unanswered (`BaseHTTPRequestHandler.handle_one_request`), its `finally` uncounting it."""

        def log_message(self, format: str, *args: Any) -> None:
            return

        def setup(self) -> None:
            """The connection's record (`Connections`), read first from the bytes read before it was given this thread,
            its whole head among them (`HeadReaders`). It is counted by the stop and the idle exit only from its
            admission (`_handle`): an unadmitted connection holds neither."""
            super().setup()
            self.record = engine.connections.of(self.connection)
            self.rfile.close()
            self.rfile = io.BufferedReader(Prefixed(self.record))
            self.record.read.clear()
            self.counted = False
            self.writing: int | None = None
            self.proof: str | None = None
            self.routed = "another path"
            self.gone = False

        def handle(self) -> None:
            """A peer gone ends the connection with no traceback: a write of an answer to an admitted request
            that fails (any `OSError` of that write) writes one line; any `OSError` on a connection never admitted, a
            read or a write, is only counted. Its place among the N is freed once its socket is closed
            (`_Server.shutdown_request`)."""
            try:
                super().handle()
            except OSError as exc:
                self.close_connection = True
                if not self.record.admitted:
                    engine.connections.gone(self.record)
                elif self.writing is not None:
                    engine.peer_gone(self.command, self.routed, self.writing, exc)
                else:
                    raise

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            self.writing = code
            super().send_error(code, message, explain)
            self.writing = None

        def parse_request(self) -> bool:
            """No request is proved to before its credential is checked (`proof`). The engine's time for the request
            starts once its head is read, `begun`, and its waits for the client are counted from there."""
            self.awaiting = False
            self.proof: str | None = None
            self.told_beside: str | None = None
            self.routed = "another path"
            parsed = super().parse_request()
            self.begun = self.record.heard
            self.record.waited = 0.0
            return parsed

        def handle_expect_100(self) -> bool:
            """A request that asks for the go-ahead (`Expect: 100-continue`, every request with a body but `shutdown`)
            is given it by `_handle` once its host, credential, build and the engine's stopping are checked,
            never here, before them: a request refused gets its final status and sends no body."""
            self.awaiting = True
            return True

        def handle_one_request(self) -> None:
            """A request is counted from its admission to its answer: an idle kept-alive connection, like an unadmitted
            one, never holds the stop."""
            try:
                super().handle_one_request()
            finally:
                if self.counted:
                    self.counted = False
                    engine.leave()

        def _reply(self, status: int, payload: dict[str, Any], unread: bool = False) -> None:
            """Once the engine is stopping, every answer closes its connection, so none is kept alive into the stop; so
            does a final status given instead of the go-ahead, whose body the client does not send, and a refusal given
            before the body is read (`unread`), so no request's body is left unread on a kept-alive connection. An
            answer to a request the key's proof admitted carries the engine's proof. The answer is written
            within `PEER_WAIT_SECONDS`, its headers and its body together, the body in pieces of
            `WRITE_PIECE_BYTES`, each waiting at most what is left of that bound. An admitted `shutdown` answered once
            the engine is stopping keeps its connection open until the engine lock is released (`Connection.kept`).
            A read's answer tells its cost (`Engine.told_beside`): the engine's time runs from the request's head read
            to the write of the answer's first byte, its waits for the client left out, so its header is computed last."""
            data = canonical_json(payload)
            stopping = engine.stopping
            if stopping and self.counted and self.path == SHUTDOWN_PATH:
                self.record.kept = True
            started = time.monotonic()
            self.writing = status
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if self.proof is not None:
                self.send_header(PROOF_HEADER, self.proof)
            if stopping or self.awaiting or unread:
                self.send_header("Connection", "close")
            if self.told_beside is not None:
                spent = (time.perf_counter() - self.begun - self.record.waited) * 1000
                self.send_header(TIMING_HEADER, f"engine;dur={spent:.3f}{self.told_beside}")
            self.end_headers()
            try:
                for at in range(0, len(data), WRITE_PIECE_BYTES):
                    self.connection.settimeout(max(started + PEER_WAIT_SECONDS - time.monotonic(), 0.001))
                    self.wfile.write(data[at:at + WRITE_PIECE_BYTES])
            finally:
                self.connection.settimeout(PEER_WAIT_SECONDS)
            self.writing = None

        def _processing(self) -> None:
            """An interim answer, `102 Processing` with the engine's proof (ADR-3.3.4, ADR-33.2.3): it commits no final
            status, and resets the client's wait at its answer bound. Written within `PEER_WAIT_SECONDS`; a client gone
            meanwhile is written nothing more until the final answer, whose write then fails as any other does."""
            if self.gone:
                return
            try:
                self.send_response_only(HTTPStatus.PROCESSING)
                if self.proof is not None:
                    self.send_header(PROOF_HEADER, self.proof)
                self.end_headers()
            except OSError:
                self.gone = True

        def _refuse(self, status: int, code: str, message: str, expected: str, found: str, next_action: str) -> None:
            """The refusal written, its connection to close, then the body the client sent unasked read (`_drain`)."""
            diag = Diagnostic(code, "engine", message, expected, found, next_action)
            self._reply(status, {"error": diag.to_json(), "exit": CATALOG[code].exit,
                                 "coordinate": None, "engine_version": product_version()}, unread=True)
            self._drain()

        def _drain(self) -> None:
            """The body of a request refused at its head, read and dropped when the client sent it without asking for
            the go-ahead and it is `REFUSED_BODY_BYTES` long at most: whole within `PEER_WAIT_SECONDS` of the refusal,
            the connection then closes with nothing unread; cut short, it closes as before, its refusal written and
            nothing counted. A request that asked for the go-ahead sends no body after a refusal, and none is waited
            for. The refusal said `Connection: close`, so nothing is read on the connection after it."""
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return
            if self.awaiting or length > REFUSED_BODY_BYTES:
                return
            until = time.monotonic() + PEER_WAIT_SECONDS
            try:
                while length > 0 and (left := until - time.monotonic()) > 0:
                    self.connection.settimeout(left)
                    piece = self.rfile.read1(length)
                    if not piece:
                        return
                    length -= len(piece)
            except OSError:
                return

        def _handle(self, method: str) -> None:
            if self.headers.get("Host") != f"127.0.0.1:{engine.port}":
                if self._refusable():
                    self._refuse(403, "E-ENGINE-UNREACHABLE", "request refused", f"Host 127.0.0.1:{engine.port}",
                                 str(self.headers.get("Host")), "connect through tessr")
                return
            if not self._admitted(method):
                if self._refusable():
                    self._refuse(403, "E-ENGINE-UNREACHABLE", "request refused",
                                 "the proof of the key engine.json names",
                                 "a missing or wrong credential", "connect through tessr")
                engine.stop_if_displaced()
                return
            if not engine.connections.admit(self.record):
                self.close_connection = True
                return
            # Counted from its admission until its answer is written: once the stop has drained, it is closed
            # unanswered, which a client sends again.
            self.counted = engine.enter()
            if not self.counted:
                self.close_connection = True
                return
            if engine.routes(method, self.path):
                self.routed = self.path
            if self.path != SHUTDOWN_PATH and (self.headers.get("X-Tessera-API") != str(API_VERSION)
                                                or self.headers.get(BUILD_HEADER) != engine.build):
                self._refuse(409, "E-ENGINE-VERSION", "client and engine builds differ",
                             f"API {API_VERSION}, build {engine.build}",
                             f"API {self.headers.get('X-Tessera-API')}, build {self.headers.get(BUILD_HEADER)}",
                             "the client stops this engine and starts its own")
                return
            if self.path != SHUTDOWN_PATH and (found := engine.on_disk.current()) != engine.build:
                self._refuse(409, "E-ENGINE-VERSION", "the engine's package changed on disk after it started",
                             f"the package on disk of build {engine.build}", f"build {found}",
                             "run the command again: a client of the package's build starts an engine of it")
                engine.stop_outdated(self.headers.get(BUILD_HEADER), found)
                return
            if self.awaiting:
                if self._stopping():
                    return
                self.writing = HTTPStatus.CONTINUE
                self.send_response_only(HTTPStatus.CONTINUE)
                if self.proof is not None:
                    self.send_header(PROOF_HEADER, self.proof)
                self.end_headers()
                self.writing = None
                self.awaiting = False
            raw = self._body(method)
            if raw is None or self._stopping():
                return
            status, payload = self._answer(method, raw)
            if self.headers.get(DOOR_HEADER) != MCP_DOOR:
                self._reply(status, payload)
                return
            with engine.door_lock:
                if engine.mcp_door == CLOSED and "error" not in payload:
                    diag = _closed_error().diagnostics[0]
                    status, payload = 422, {"error": diag.to_json(), "exit": CATALOG[diag.code].exit,
                                            "coordinate": None, "engine_version": product_version()}
                self._reply(status, payload)

        def _body(self, method: str) -> bytes | None:
            """The admitted request's body, read whole; None when it is not (a reset, a per-byte wait passing, a close
            short of its `Content-Length`): one line is written and the connection closed unanswered, so the request is
            never served."""
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return b"{}"
            try:
                raw = self.rfile.read(length)
            except OSError as exc:
                error = _error_name(exc)
            else:
                if len(raw) == length:
                    return raw
                error = "EOF"
            self.close_connection = True
            engine.body_cut(method, self.routed, error)
            return None

        def _refusable(self) -> bool:
            """Whether a request that did not pass is refused as before: once the stop has begun, an unadmitted
            connection is closed unanswered instead."""
            if engine.connections.refuse(self.record):
                return True
            self.close_connection = True
            return False

        def _admitted(self, method: str) -> bool:
            """The request's credential: the client's proof of the key, for the request's nonce, the engine's
            clone id, the `X-Tessera-Git-Dir` value as sent, method and path, the nonce 32 lowercase hexadecimal
            characters, the directory that value names being this clone's (`Engine.identified`, ADR-3.2), after which
            every answer carries the engine's proof (`proof`). It is compared in constant time; a request not admitted
            is proved nothing."""
            authorization = self.headers.get("Authorization") or ""
            nonce = self.headers.get(NONCE_HEADER)
            named = self.headers.get(GIT_DIR_HEADER)
            scheme, _, proof = authorization.partition(" ")
            clone_id = engine.clone[0]
            if not (scheme == PROOF_SCHEME and is_hex(nonce, 2 * NONCE_BYTES) and named is not None and same_proof(
                    proof, client_proof(engine.key, nonce, clone_id, named, method, self.path))
                    and engine.identified(named)):
                return False
            self.proof = engine_proof(engine.key, nonce, clone_id, named)
            return True

        def _stopping(self) -> bool:
            """Whether the engine is stopping, answered then with the refusal `the engine is stopping`, which says the
            request was not served."""
            with engine.activity_lock:
                stopping = engine.stopping
            if stopping:
                diag = _stopping_error().diagnostics[0]
                self._reply(503, {"error": diag.to_json(), "exit": CATALOG[diag.code].exit,
                                  "coordinate": None, "engine_version": product_version()})
            return stopping

        def _answer(self, method: str, raw: bytes) -> tuple[int, dict[str, Any]]:
            """One status and one complete payload, whatever the dispatch or the payload building raised;
            a failure while building an error payload is itself answered E-ENGINE-INTERNAL. Each record its judgement
            writes on this thread that the Derived index did not hold is told to its pulse (ADR-3.3.4), which sends
            nothing once the operation has returned."""
            pulse = scopes.Pulse(self._processing)
            progress = Progress(self.path.rsplit("/", 1)[-1], pulse)
            try:
                with deriving(pulse.derived):
                    status, payload = self._outcome(method, raw, progress)
            except Exception as exc:
                status, payload = _failed_payload(exc, progress, engine)
            finally:
                pulse.close()
            payload.setdefault("coordinate", None)
            payload["engine_version"] = product_version()
            return status, payload

        def _outcome(self, method: str, raw: bytes, progress: Progress) -> tuple[int, dict[str, Any]]:
            """A success carries the coordinate its operation read (`Engine.read`, `Engine.submit`); a refusal,
            the coordinate located when it is answered."""
            door = self.headers.get(DOOR_HEADER)
            sent_clone = self.headers.get(CLONE_HEADER)
            clone = named_clone(sent_clone) if sent_clone is not None else None
            token = CLONE.set(clone)
            self.told_beside = engine.told_beside(method, self.path, {})
            try:
                try:
                    if door is not None:
                        engine.gate(method, self.path, door)
                    body = engine.request_body(method, self.path, raw)
                    with engine.asked_by(method, self.path, body):
                        try:
                            status, payload = self._served_as_asked(method, body, progress, door, clone)
                        except TesseraError as exc:
                            status, payload = self._refused_with(exc, clone)
                        except Exception as exc:
                            status, payload = _failed_payload(exc, progress, engine)
                        if "coordinate" not in payload:
                            with gitio.remembering(progress.memory), gitio.requesting(progress.request):
                                payload["coordinate"] = engine.service.coordinate()
                        if is_root() and isinstance(engine.service, Service):
                            from ..foundation import remoteowner  # root's alone

                            payload = remoteowner.Lines(engine.service.git).answered(payload)
                except TesseraError as exc:
                    status, payload = self._refused_with(exc, clone)
                except Exception as exc:
                    status, payload = _failed_payload(exc, progress, engine)
                return status, payload
            finally:
                CLONE.reset(token)

        def _refused_with(self, exc: TesseraError, clone: str | None) -> tuple[int, dict[str, Any]]:
            return (422 if exc.exit_code == EXIT_REFUSED else 503,
                    {"error": exc.to_json(), "exit": exc.exit_code, **exc.extra,
                     **({} if clone is None else {"clone": clone})})

        def _served_as_asked(self, method: str, body: dict[str, Any], progress: Progress, door: str | None,
                             clone: str | None) -> tuple[int, dict[str, Any]]:
            """The answer of a request whose environment is entered (`Engine.asked_by`)."""
            _fields(method, self.path, body)
            if engine.environments is not None and (self.path == "/v1/check" or _served(method, self.path).cls != READ_ROW) and (
                    method, self.path) not in OF_NO_ENVIRONMENT:
                denied.readable(engine.service.git)
                if self.path in WRITE_LEDGERS and not is_read(method, self.path, body) and body.get("provisional") is not True:
                    engine.service.refuse_left()
            self.told_beside = engine.told_beside(method, self.path, body)
            if door == MCP_DOOR:
                engine._admitted(str(self.headers.get(CLIENT_HEADER, "")))
            if clone is not None:
                _read_from_folder(method, self.path, clone)
            limits = bounding.requested(self.path, body)
            payload = dict(engine.dispatch(method, self.path, body, progress, door, self.headers.get(BUILD_HEADER)))
            if clone is not None:
                payload = written_from(payload, clone)
            if limits is not None:
                payload = bounding.bound(self.path, {**payload, "engine_version": product_version()}, limits,
                                         engine.service.measure())
            return 200, payload

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

    return Handler


def _error_name(error: OSError) -> str:
    """An OS error's errno name, else its type's name (a wait that passed is `TimeoutError`)."""
    return errno.errorcode.get(error.errno, type(error).__name__) if error.errno is not None else type(error).__name__


class _Server(ThreadingHTTPServer):
    """The engine's listening socket admits no second bind of its address (ADR-3.2): address reuse is off on every OS,
    and on Windows, where `SO_REUSEADDR` would let another socket take the port, `SO_EXCLUSIVEADDRUSE` is set.

    The serving loop watches the listening socket and the heads of the unadmitted connections (`HeadReaders`), and
    blocks until one is ready or `shutdown` wakes it: it never polls. A connection gets a thread of its own only once
    its head is whole, so a flood whose heads never end costs no thread,
    and the connection giving way to a new one is closed at once, on the serving thread. The
    backlog is `request_queue_size`.

    Out of descriptors or threads, the accept loop neither spins nor writes a line per attempt: an `accept`
    refused is tried again `ACCEPT_RETRY_SECONDS` later, a connection whose thread cannot start is closed unanswered,
    and the lines about the shortage are written as `limits.Shortages` rules: one about a shortage a minute."""

    daemon_threads = True
    request_queue_size = 4096
    """The listening socket's backlog: Linux's default cap since 5.4 (`net.core.somaxconn`), which clamps it. A flood
    whose connects outrun the engine's accepts fills a smaller one, and the kernel then drops every new connection's
    SYN, a client's among them, its connect waiting the 1 s, then 2 s, of its retransmission before the engine can see
    it (measured 2026-11-05, Linux 6.6 under WSL2: a backlog of 128 dropped 26 366 SYNs in 75 s under
    2 000 connects in flight, and delayed `tessr status` to 3.59 s)."""
    allow_reuse_address = False

    def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler]):
        super().__init__(address, handler)
        self.readers = HeadReaders(handler.connections, self._serve, self.socket)
        self.stop_asked = False
        self.served = threading.Event()
        self.kept: list[socket.socket] = []

    def serve_forever(self) -> None:
        """The serving loop of `socketserver`, its selector the head readers' (`HeadReaders.wait`), which `shutdown`
        wakes."""
        self.served.clear()
        try:
            while not self.stop_asked:
                if self.readers.wait() and not self.stop_asked:
                    self._handle_request_noblock()
        finally:
            self.stop_asked = False
            self.served.set()

    def shutdown(self) -> None:
        """The serving loop ends at once; called from another thread, it returns once the loop has."""
        self.stop_asked = True
        self.readers.wake()
        self.served.wait()

    def let_go(self) -> None:
        """Every connection a stop was answered on closed (`Connection.kept`), its place among the N freed: called once
        the engine lock is released, so the end of the connection tells the client that asked that it is."""
        connections: Connections = self.RequestHandlerClass.connections
        while self.kept:
            request = self.kept.pop()
            super().shutdown_request(request)
            connections.release(connections.of(request))

    def get_request(self) -> tuple[socket.socket, Any]:
        """Every connection accepted is written without Nagle's delay (`TCP_NODELAY`): an answer written after
        the go-ahead waits for no delayed acknowledgement of the client's. Room is made among the N before the accept
        (`Connections.make_room`); an `accept` refused for a limit waits before the loop tries it again."""
        self.RequestHandlerClass.connections.make_room(self.readers.end_here)
        try:
            connection, address = super().get_request()
        except OSError as exc:
            refused = limits.refusal(exc)
            if refused is not None:
                self.RequestHandlerClass.shortages.refused(refused, ACCEPT)
                time.sleep(ACCEPT_RETRY_SECONDS)
            raise
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return connection, address

    def process_request(self, request: Any, client_address: Any) -> None:
        """The connection's record, its head then read by a head reader: accepted when N are open, none
        unadmitted to give way (`Connections.make_room`), it is closed unanswered."""
        connections: Connections = self.RequestHandlerClass.connections
        record = connections.accept(request)
        if record is None:
            self.shutdown_request(request)
            return
        record.address = client_address
        self.RequestHandlerClass.shortages.succeeded(ACCEPT)
        self.readers.read(record)

    def _serve(self, record: Connection) -> None:
        """A connection whose head is whole, on its own thread, called on the thread that read its head: one whose thread
        cannot start is closed unanswered; any other failure is handled as the serving loop handles one
        (`_handle_request_noblock`)."""
        try:
            super().process_request(record.sock, record.address)
        except RuntimeError as exc:
            refused = limits.refusal(exc)
            if refused is None:
                self.handle_error(record.sock, record.address)
            else:
                self.RequestHandlerClass.shortages.refused(refused, THREAD)
            self.shutdown_request(record.sock)
            return
        except Exception:
            self.handle_error(record.sock, record.address)
            self.shutdown_request(record.sock)
            return
        self.RequestHandlerClass.shortages.succeeded(THREAD)

    def shutdown_request(self, request: Any) -> None:
        """The connection's socket closed, then its place among the N freed: so the engine never holds more than N
        connections' descriptors at once. The one a stop was answered on is kept open until `let_go`."""
        connections: Connections = self.RequestHandlerClass.connections
        record = connections.of(request)
        if record.kept:
            self.kept.append(request)
            return
        super().shutdown_request(request)
        connections.release(record)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A failure that no answer tells, met while a connection is served."""
        failure = sys.exception()
        if failure is not None:
            print(f"tessr engine {os.getpid()}: a connection failed:\n{trace(failure)}", end="", file=sys.stderr,
                  flush=True)

    def server_close(self) -> None:
        """The head readers end, every connection whose head is still read closed unanswered, then the listening
        socket."""
        self.readers.close()
        super().server_close()

    def server_bind(self) -> None:
        """The bind, and the server named by its address. `HTTPServer.server_bind` names it by `socket.getfqdn` of
        that address, a reverse lookup of 127.0.0.1 that no answer reads and that waits on the host's resolver before
        the engine serves: on a hosted macOS 26 runner that lookup took 35.02 s, longer than the client's
        15 s wait for an answer (2026-12-06), so every command there failed `E-ENGINE-UNREACHABLE`."""
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def take_engine_lock(fd: int) -> bool:
    """The engine lock taken within its bounded retries; False when every attempt was refused."""
    refused_at: float | None = None
    for _ in range(LOCK_ATTEMPTS):
        if refused_at is not None:
            while (left := refused_at + LOCK_RETRY_SECONDS - time.monotonic()) > 0:
                time.sleep(left)
        if try_lock(fd):
            return True
        refused_at = time.monotonic()
    return False


def _place(directory: str | bytes | int) -> tuple[int, int] | None:
    """The device and inode of `directory`, a path or the descriptor of an open one, None when it names nothing `os.stat`
    reads (ADR-3.2)."""
    try:
        stat = os.stat(directory)
    except (OSError, ValueError):
        return None
    return stat.st_dev, stat.st_ino


_Served = TypeVar("_Served", Service, KnowledgeService)


def serve(worktree: Path, ready: int | None = None, serving: Callable[[], None] | None = None,
          session: bool = False) -> int:
    """The engine of the clone at `worktree`: its settings checked before it takes its lock (ADR-3.2), a
    refusal written to its log as one line; then the lock, `engine.json`, and the requests until it stops. Once it
    serves, one byte is written to the descriptor `ready`, when given, which is then closed: the client that started
    the engine waits on it rather than polling (`Client.request`); a client gone meanwhile changes nothing. Once the
    lock is released, the connections the stop was answered on are closed (`_Server.let_go`). `serving`, when given, is
    called once the line that says the engine serves is written (`_ServingLog`). `session`, a start a session's start
    requested: once the engine serves, the session's fetch is queued beside the first requests, as `POST /v1/session`
    queues it (`_session_started`, ADR-22.2.5), whether or not the door that requested it still waits."""
    settings = _settings()
    if settings is None:
        return 1
    started = time.time_ns()
    service = _opened(lambda: Service(worktree, settings.retry_seconds, settings.cache_bytes))
    if service is None:
        return 1

    def prepared() -> None:
        try:
            service.index.sweep_temporaries()
            service.index.prune(started)
        except TesseraError as refusal:  # a link in root's way: the command that writes there is refused, and says it
            with deal.unjudged():  # as `_ServingLog.serving`
                print(f"tessr engine {os.getpid()}: index not pruned: {visible(refusal.diagnostics[0].found)}", file=sys.stderr, flush=True)
        service.renew_views()

    return _serve(service, settings, "clone", prepared, ready, serving, session=session)


def serve_knowledge(folder: Path, ready: int | None = None, serving: Callable[[], None] | None = None,
                    holder: Path | None = None) -> int:
    """The engine of the knowledge folder at `folder` (ADR-30.2.7), found in `holder` or named, served as a
    clone's is (`serve`), or refused in its log where it, or its cache, is: its lock and its
    `engine.json` in the folder's cache directory, the folder itself never written. The import starts once the engine
    has told its client it is ready, beside the first requests (`KnowledgeService.start`): started before, it would
    hold the interpreter while the engine binds and writes its endpoint, and the door's handshake, which waits for
    nothing of the import (ADR-30.2.6), would wait for that."""
    settings = _settings()
    if settings is None:
        return 1
    try:
        opened = folders.entered(folder, holder)
        cache = folders.opened_cache(opened, dict(os.environ))
    except TesseraError as exc:
        _logged(exc)
        return 1
    service = KnowledgeService(folder, opened=opened, cache=cache)
    return _serve(service, settings, "knowledge folder", lambda: None, ready, serving, service.start)


def _opened(make: Callable[[], _Served]) -> _Served | None:
    """What `make` gives; None once its refusal, root's in a clone that it is not served in, is written to the engine's log
    as one line."""
    try:
        return make()
    except TesseraError as exc:
        if not is_root():
            raise
        _logged(exc)
        return None


def _settings() -> Settings | None:
    """The engine's settings, read from its environment; None once a refusal is written to its log as one line."""
    try:
        return engine_settings(os.environ)
    except TesseraError as exc:
        _logged(exc)
        return None


def _logged(refusal: TesseraError) -> None:
    print(" ".join(line.strip() for line in recorded(refusal.diagnostics[0].to_json()).splitlines()), file=sys.stderr, flush=True)


def _serve(service: Service | KnowledgeService, settings: Settings, serves: str, prepared: Callable[[], None],
           ready: int | None, serving: Callable[[], None] | None, begun: Callable[[], None] = lambda: None,
           session: bool = False) -> int:
    """What `serve` says, for `service`: `serves` names what a second engine is told is already served, `prepared`
    runs once the lock is held, before the engine is built, and `begun` once the engine has told its client it is
    ready, before it serves its first request; with `session`, the session's fetch is then asked for on a thread beside
    the requests (`_session_started`)."""
    retry_seconds = settings.retry_seconds
    runtime = service.runtime
    lock_fd = open_lock(runtime.lock_path)
    if not take_engine_lock(lock_fd):
        os.close(lock_fd)
        print(f"tessr engine: another engine already serves this {serves}", file=sys.stderr)
        return 1
    server: _Server | None = None
    try:
        denied.forget_engine(runtime.endpoint_path)
        prepared()
        engine = Engine(service, secrets.token_hex(KEY_BYTES),
                        (runtime.clone_id(), runtime.git_dir), settings.idle_seconds,
                        runtime.doors().get(MCP_DOOR, OPEN))
        server = _Server(("127.0.0.1", 0), make_handler(engine))
        engine.server = server
        engine.port = server.server_address[1]
        endpoint = {"pid": os.getpid(), "port": engine.port, "key": engine.key,
                    "api": API_VERSION, "engine_version": product_version(), "build": engine.build,
                    "answer_seconds": answer_seconds(retry_seconds)}
        written = canonical_json(endpoint) + b"\n"
        write_private(runtime.endpoint_path, written)
        limit = engine.connections.limit
        print(f"tessr engine {os.getpid()}: serving at most {quantity(limit.connections, 'connection', 'connections')} "
              f"(descriptor budget {limit.budget}, {quantity(limit.workers, 'worker', 'workers')} for "
              f"{quantity(limit.cpus, 'CPU', 'CPUs')})", file=sys.stderr, flush=True)
        if serving is not None:
            serving()
        serve_callers(isinstance(service, Service))
        engine.start()
        if ready is not None:
            _tell_ready(ready)
        begun()
        if session:
            with engine.asked_by(*SESSION, environments.sent(os.environ, os.path.abspath(service.worktree), runtime.git_dir)):
                engine.beside(_session_started)
        server.serve_forever()
        server.server_close()
        engine.end()
        if _reads(runtime.endpoint_path, written):
            remove(runtime.endpoint_path)
        return 0
    finally:
        unlock(lock_fd)
        os.close(lock_fd)
        serve_callers(False)
        if server is not None:
            server.let_go()


def _reads(path: Path, written: bytes) -> bool:
    """Whether `path` reads as `written`, the bytes this engine wrote there: an engine removes its own `engine.json`
    alone at its exit and leaves whatever else stands in its place, a directory or a file it cannot read included
    (ADR-3.2, ADR-3.3)."""
    try:
        return read(path, anew=True)[0] == written
    except (OSError, TesseraError):
        return False


def _tell_ready(ready: int) -> None:
    """One byte written to the descriptor `ready`, then closed; a reader gone (`BrokenPipeError`) is the client's own
    end, which the engine serves on regardless."""
    try:
        os.write(ready, b"\0")
    except BrokenPipeError:
        pass
    finally:
        os.close(ready)


class _ServingLog:
    """The lines the engine writes about itself only once it serves: which git it starts (ADR-29.2.3), found at its
    first git call, before its lock is taken. Held until the line that says it serves, so a start that loses the lock or
    fails writes only its own line; written at once afterwards, when a git no longer starts and is found
    again."""

    def __init__(self) -> None:
        self._held: list[str] | None = []
        self._lock = threading.Lock()

    def write(self, line: str) -> None:
        with self._lock:
            if self._held is not None:
                self._held.append(line)
                return
        print(f"tessr engine {os.getpid()}: {visible(line)}", file=sys.stderr, flush=True)

    def serving(self) -> None:
        with self._lock:
            held, self._held = self._held or [], None
        with deal.unjudged():  # a broken line of the log leaves no engine that cannot start
            for line in held:
                print(f"tessr engine {os.getpid()}: {visible(line)}", file=sys.stderr, flush=True)


class LateReaders:
    """The engine log's lines about readers ended late (ADR-29.2.2): the first written when its reader is ended; each
    later one no sooner than `limits.LINE_SECONDS` after the one before, written when a reader is ended then and
    counting the readers ended since that one, itself included. A git late every time adds at most one line a minute."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._written: float | None = None
        self._since = 0

    def ended(self, line: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._since += 1
            if self._written is not None and now - self._written < limits.LINE_SECONDS:
                return
            first, since = self._written is None, self._since
            self._written, self._since = now, 0
        counted = "" if first else f"; {quantity(since, 'reader', 'readers')} ended late since the line before"
        print(f"tessr engine {os.getpid()}: {line}{counted}", file=sys.stderr, flush=True)


def main() -> int:
    environments.start_engine()
    parser = argparse.ArgumentParser(prog="tessr-engine")
    served = parser.add_mutually_exclusive_group(required=True)
    served.add_argument("--repo", help="the clone to serve")
    served.add_argument("--kb", help="the knowledge folder to serve (ADR-30.2.7)")
    parser.add_argument("--holder", help="the folder that the knowledge folder was found in; none for one that a person named")
    parser.add_argument("--tree", help="the working tree that git gives the command, where no .git stands at its top")
    parser.add_argument("--ready", type=int, help="a descriptor written one byte and closed once the engine serves")
    parser.add_argument("--session", action="store_true",
                        help="started by a session's start: queue its fetch once the engine serves (ADR-22.2.5)")
    args = parser.parse_args()
    trace_without_text()
    log = _ServingLog()
    gitio.report_late_readers(LateReaders().ended)
    if args.kb is not None:
        places.TREE[:] = [args.tree]
        return serve_knowledge(Path(os.path.abspath(args.kb)), args.ready, log.serving, args.holder and Path(args.holder))
    gitio.look_behind_launcher(log.write)
    return serve(Path(args.repo).resolve(), args.ready, log.serving, args.session)


if __name__ == "__main__":
    sys.exit(main())
