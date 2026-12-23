"""The session's fetch as one engine remembers it (ADR-22.2.5.1): the fetch that runs, how the last one ended, and
the words of a question refused meanwhile. It runs no git: the engine runs the fetch (`Service.session_fetch`), and the
clone alone says whether a question can read its Ledgers (`Service.unread`)."""

from __future__ import annotations

import os
import re
import shlex
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..foundation.errors import CLONE, NOWHERE, Diagnostic
from ..foundation.wire import FETCH_NEXT
from ..registries import ledger

QUESTION_SECONDS = 20.0
"""How long a question of the MCP door waits for the fetch, from the moment the engine read it: fixed, with no
setting."""
SILENCE_SECONDS = 20.0
"""How long the first fetch of an engine lets its remote send nothing, from git's start or from the last byte."""
SILENCE_LIMIT_SECONDS = 80.0
"""What that limit, doubled by each fetch that ends in silence, never passes."""
FETCHED = "the ledgers are fetched"
FETCHED_BY_ANOTHER = "already fetched by another command"
GOING_ON = "ask again: the fetch goes on"
RUNNING = "; another is running"
_RECEIVED = re.compile(rb"packet:\s+(?!upload-pack)\S+< ")
"""A pkt-line this clone's side of the fetch received (`GIT_TRACE_PACKET`): the `upload-pack` a local remote runs
writes its own lines to the same trace, and what it reads there is what git sent it."""


def outline(refused: Diagnostic) -> str:
    """A refusal on one line, as a hint's `found` and the engine's log give it: its code, `: `, then the rest of its
    first line, from its location on."""
    code, rest = refused.render().split("\n", 1)[0].removeprefix("tessr: error[").split("]: ", 1)
    return f"{code}: {rest}"


@dataclass(frozen=True)
class Unread:
    """Why a question cannot read its Ledgers: `never`, no declared Ledger is in the view; `refused`, the refusal of the
    first Ledger it reads whose High-water mark the view does not reach, `key` and `mark` that Ledger's and its mark.
    `remote`, the one its Ledgers come from. One of `never` and `refused` holds."""

    remote: str
    never: bool
    refused: Diagnostic | None = None
    key: str = ""
    mark: str = ""


@dataclass(frozen=True)
class Ended:
    """How a fetch ended: `outcome`, as the log says it; `brought`, the clone can read its Ledgers; else `found` and
    `then`, the words of the questions it leaves refused, or `refused`, tessr's own refusal, given as it is. `reached`,
    the view holds what the remote serves; `silent`, the remote sent nothing for as long as it may."""

    outcome: str
    brought: bool = False
    found: str = ""
    then: Callable[[str], str] | None = None
    refused: Diagnostic | None = None
    reached: bool = False
    silent: bool = False


def _ask_git(remote: str) -> str:
    clone = CLONE.get()
    at = "" if clone is None else f"-C {shlex.quote(clone)} "
    return f"to see what fails: git {at}ls-remote {shlex.quote(remote)}; once it answers, ask again"


def _ask_network(remote: str) -> str:
    return f"check the network, then ask again; if {remote} is only slow: {FETCH_NEXT}, which waits longer"


def _ask_owner(remote: str) -> str:
    name = shlex.quote(remote)
    return ("if nobody has numbered this repository yet, its owner starts the first ledger at a terminal; if its "
            f"numbers are taken on another remote: git remote rename {name} fork && git remote add {name} <the URL of the "
            f"repository you forked> && git fetch {name} && git remote set-head {name} --auto; then ask again")


def failed(reason: str) -> Ended:
    """Git ended the fetch, `reason` its first line of error."""
    return Ended(reason, found=f"a fetch that failed: {reason}", then=_ask_git)


def silenced(reason: str) -> Ended:
    return Ended(reason, found=f"a fetch that failed: {reason}", then=_ask_network, silent=True)


def without_ledger(remote: str) -> Ended:
    return Ended("no ledger there", found=f"a fetch that found no ledger on {remote}", then=_ask_owner, reached=True)


def refused_by(refusal: Diagnostic, reached: bool = False) -> Ended:
    """Tessr's own refusal; `reached` when it is of a Ledger the remote served."""
    return Ended(outline(refusal), refused=refusal, reached=reached)


class Fetch:
    """One fetch: `asked`, the instant it was asked for; `started`, git's start, None until then; `last`, git's start or
    the last byte received; `received`, whether the remote has begun to answer; `silence`, how long it may send nothing;
    `ended`, how it ended, None while it runs. Written by the thread that runs it alone, `ended` under the lock of the
    `SessionFetch` that holds it. Every instant is one of `time.monotonic`."""

    def __init__(self, remote: str, silence: float, first: bool, stopping: Callable[[], bool]):
        self.remote, self.silence, self.first, self.stopping = remote, silence, first, stopping
        self.asked = time.monotonic()
        self.started: float | None = None
        self.last = self.asked
        self.received = False
        self.ended: Ended | None = None

    def say(self, what: str) -> None:
        print(f"tessr engine {os.getpid()}: the session's fetch from {self.remote}: {what}", file=sys.stderr,
              flush=True)

    def words(self) -> tuple[str, str]:
        """What a question refused while it runs found, and what to do then."""
        seconds = int(time.monotonic() - self.asked)
        if self.started is None:
            return f"a fetch asked for {seconds} s ago that git has not started", GOING_ON
        if not self.received:
            return f"a fetch running for {seconds} s, with no answer from {self.remote} yet", "ask again"
        return f"a fetch running for {seconds} s, still receiving", GOING_ON


class Watch:
    """What `Git.run_watched` asks while git runs `fetch`, first as soon as git has started: the bytes received, read
    from its two traces, and the reason to end it, a remote silent for `Fetch.silence` or the engine's stop."""

    def __init__(self, fetch: Fetch, packet: Path, pack: Path):
        self.fetch, self.packet, self.pack = fetch, packet, pack
        self.read = self.packed = 0
        self.silent = False

    def __call__(self) -> str | None:
        fetch, now = self.fetch, time.monotonic()
        if fetch.started is None:
            fetch.started = fetch.last = now
            fetch.say(f"git started after {now - fetch.asked:.1f} s")
        if self._received():
            fetch.received, fetch.last = True, now
        if fetch.stopping():
            return "the engine stopped"
        if now - fetch.last < fetch.silence:
            return None
        self.silent = True
        return f"{fetch.remote} sent nothing for {fetch.silence:.0f} s"

    def _received(self) -> bool:
        """Whether a byte came since the last look."""
        packed = self.pack.stat().st_size if self.pack.exists() else 0
        grown, self.packed = packed > self.packed, packed
        if not self.packet.exists():
            return grown
        with self.packet.open("rb") as traced:
            traced.seek(self.read)
            lines = traced.read()
        whole = lines.rfind(b"\n") + 1
        self.read += whole
        return _RECEIVED.search(lines[:whole]) is not None or grown


class SessionFetch:
    """The session's fetches of one engine, one at a time (ADR-22.2.5.1), in memory alone: `running`; `last`, how the
    last one ended without Ledgers, None when none has since the clone last read them; the silence the next one allows.
    Questions wait on its one condition, woken by the end of a fetch, by each job of the serial queue, which may have
    brought the Ledgers, and by the stop. It also keeps the questions' reads of the view and the engine's move of it
    apart (`reading`, `moving`)."""

    def __init__(self, start: Callable[[Fetch], None]):
        """`start` runs the fetch it is given on a thread of its own, and gives its end to `end`."""
        self._start = start
        self._changed = threading.Condition()
        self.changes = 0
        self.running: Fetch | None = None
        self.last: Ended | None = None
        self.stopping = False
        self._silence = SILENCE_SECONDS
        self._first = True
        self._readers = 0
        self._moving = False

    def ask(self, remote: str) -> Fetch:
        """The fetch that runs, started from `remote` where none does."""
        with self._changed:
            return self._asked(remote)

    def _asked(self, remote: str) -> Fetch:
        if self.running is None:
            fetch = Fetch(remote, self._silence, self._first, lambda: self.stopping)
            self._start(fetch)
            self.running, self._first = fetch, False
        return self.running

    def end(self, fetch: Fetch, ended: Ended) -> None:
        with self._changed:
            fetch.ended, self.running = ended, None
            self.last = None if ended.brought else ended
            if ended.silent:
                self._silence = min(2 * self._silence, SILENCE_LIMIT_SECONDS)
            fetch.say(f"ended after {time.monotonic() - fetch.asked:.1f} s: {ended.outcome}")
            self._tell()

    def changed(self) -> None:
        """The clone's view may have moved: each waiting question reads it again."""
        with self._changed:
            self._tell()

    def stop(self) -> None:
        with self._changed:
            self.stopping = True
            self._tell()

    def _tell(self) -> None:
        self.changes += 1
        self._changed.notify_all()

    def over(self, fetch: Fetch) -> bool:
        """Whether `fetch` ended, waited for: False when the engine stops first."""
        with self._changed:
            self._changed.wait_for(lambda: fetch.ended is not None or self.stopping)
            return fetch.ended is not None

    def awaited(self, unread: Unread, seen: int, fetch: Fetch | None, until: float
                ) -> tuple[Fetch | None, Diagnostic | None]:
        """One wait of a question that read `unread` in the clone when `changes` was `seen`: the fetch it waits for, and
        its refusal, None when it is to read the clone again. `fetch`, the one it already waited for: a question whose
        fetch ends under it without Ledgers starts no other. It waits until `until`, and, once a fetch has ended here
        without Ledgers, only for one whose remote has begun to answer."""
        with self._changed:
            if self.changes != seen or self.stopping:
                return fetch, None
            if fetch is None or fetch.ended is not None and fetch.ended.brought:
                fetch = self._asked(unread.remote)
            while self.changes == seen:
                left = until - time.monotonic()
                if fetch.ended is not None or left <= 0 or self.last is not None and not fetch.received:
                    return fetch, self._refusal(unread, fetch)
                self._changed.wait(left)
            return fetch, None

    def _refusal(self, unread: Unread, fetch: Fetch) -> Diagnostic:
        """The words of the fetch as it stands now: of the one that runs, where none ended without Ledgers before it or
        its remote has begun to answer; else of the last that ended."""
        running, last = self.running, self.last or fetch.ended
        if last is None or running is not None and running.received:
            found, then = (running or fetch).words()
        elif unread.refused is not None and last.reached:
            return unread.refused
        elif last.refused is not None:
            return last.refused
        else:
            assert last.then is not None
            found, then = last.found + (RUNNING if running is not None else ""), last.then(unread.remote)
        if unread.refused is not None:
            return Diagnostic("E-ALLOC-REGRESSION", ledger.ledger_ref(unread.key),
                              "this clone's view of the ledger lost grants this clone saw",
                              f"{unread.mark[:12]} or a descendant", found, then, path=NOWHERE)
        return Diagnostic("E-CHECK-LEDGER", ledger.REF_PREFIX.rstrip("/"), "this clone has never fetched its ledgers",
                          f"the ledgers of {unread.remote}", found, then, path=NOWHERE)

    @contextmanager
    def reading(self) -> Iterator[None]:
        """A question's reads of the view: none runs while this engine moves it."""
        with self._changed:
            self._changed.wait_for(lambda: not self._moving)
            self._readers += 1
        try:
            yield
        finally:
            with self._changed:
                self._readers -= 1
                self._changed.notify_all()

    @contextmanager
    def moving(self) -> Iterator[None]:
        """The engine's move of the view, on the serial queue: the questions that read it end first, and none begins."""
        with self._changed:
            self._moving = True
            self._changed.wait_for(lambda: self._readers == 0)
        try:
            yield
        finally:
            with self._changed:
                self._moving = False
                self._changed.notify_all()
