"""The environments an engine serves (ADR-3.2.2): what each request brings, and one memory for each, sixteen at most."""
from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from ..foundation.environment import AUTHOR_DATE, LEFT_OUT, Caller, Environment, caller, digest
from ..foundation.errors import Diagnostic, TesseraError
from ..foundation import cloneowner
from ..foundation.opened import is_root
from .service import Service

KEPT = 16
QUIET_SECONDS = 600.0

SEND = "send the variables of the command and its working tree, as UGD-21.4.3 says"


def _refused(path: str, expected: str, found: str, next_action: str = SEND) -> TesseraError:
    return TesseraError(Diagnostic("E-CLI-USAGE", path, "a request that runs git says where it comes from", expected,
                                   found, next_action))


def _text(value: Any) -> bool:
    if not isinstance(value, str) or "\0" in value:
        return False
    try:
        os.fsencode(value)
    except UnicodeEncodeError:
        return False
    return True


class Remembered:
    """One environment's memory: its service, when it last asked, and whether it asked more than once."""

    def __init__(self, service: Service):
        self.service = service
        self.asked = float("-inf")
        self.requests = 0


class Environments:
    """`first`, the service the engine started with, whose files and Derived index every other shares and which answers
    no request that brings an environment."""

    def __init__(self, first: Service):
        self.first = first
        self._git_dir = first.runtime.git_dir
        self._kept: dict[bytes, Remembered] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._kept)

    def caller(self, path: str, body: dict[str, Any]) -> Caller:
        """Who `body` says asks, both fields taken out of it: refused, before any git starts, where one is missing or
        no value of its kind, and where its `GIT_DIR` is another clone's."""
        sent, worktree = body.pop("environment", None), body.pop("worktree", None)
        if not isinstance(sent, dict):
            raise _refused(path, "environment, an object of names and values", "none" if sent is None else "another type")
        if not all(name and "=" not in name and _text(name) and _text(value) for name, value in sent.items()):
            raise _refused(path, "environment, each name and value a string a system takes", "one that is not")
        if not _text(worktree) or not os.path.isabs(worktree):
            raise _refused(path, "worktree, the absolute path of the working tree", "none" if worktree is None else
                           "no absolute path")
        variables = {name: value for name, value in sent.items() if name not in LEFT_OUT}
        named = variables.get("GIT_DIR")
        if named is not None and not self._own(named):
            raise _refused(path, "a GIT_DIR that is the engine's own", "another git directory",
                           "ask the engine of the git directory that GIT_DIR names")
        cloneowner.refuse_sudo(variables)
        cloneowner.refuse_unchecked(variables)
        author_date = variables.pop(AUTHOR_DATE, None)
        identity = digest(variables, worktree)
        with self._lock:
            found = self._kept.get(identity)
            environment = found.service.git.environment if found is not None else \
                Environment(identity, worktree, str(self._git_dir))
        return Caller(environment, variables, author_date)

    def _own(self, named: str) -> bool:
        try:
            return os.path.samefile(named, self._git_dir)
        except OSError:
            return False

    @contextmanager
    def asking(self, asked: Caller) -> Iterator[Caller]:
        """The request of `asked`, its environment's memory found or made, and kept while the request is at work."""
        if is_root():
            with asked.asking():
                asked.tree = cloneowner.open_tree(asked.environment.worktree)
        now = time.monotonic()
        with self._lock:
            found = self._kept.get(asked.environment.identity)
            if found is None:
                asked.environment.hold(asked.variables)
                try:
                    found = Remembered(self._made(asked))
                finally:
                    asked.environment.let_go()
                self._kept[asked.environment.identity] = found
            else:
                asked = asked.of(found.service.git.environment)
            found.asked, found.requests = now, found.requests + 1
            asked.environment.hold(asked.variables)
            self._make_room(now)
        try:
            with asked.asking():
                yield asked
        finally:
            asked.environment.let_go()

    def _made(self, asked: Caller) -> Service:
        first = self.first
        with asked.asking():
            return Service(Path(asked.environment.worktree), first.retry_seconds, clock=first.clock, sleep=first.sleep,
                           rng=first.rng, beside=first)

    def _make_room(self, now: float) -> None:
        """Past `KEPT`, the one dropped asked least recently among those that sent one request or have been quiet; where
        there is none, among all. One at work stays."""
        while len(self._kept) > KEPT:
            idle = [(identity, held) for identity, held in self._kept.items()
                    if not held.service.git.environment.at_work]
            if not idle:
                return
            passing = [item for item in idle if item[1].requests == 1 or now - item[1].asked >= QUIET_SECONDS]
            identity, _ = min(passing or idle, key=lambda item: item[1].asked)
            del self._kept[identity]

    def drop_index(self) -> bool:
        """The Derived index deleted, with what each environment's service remembers of it (ADR-29.2.5)."""
        with self._lock:
            services = [self.first, *(held.service for held in self._kept.values())]
        return all([service.drop_index() for service in services])

    def service(self) -> Service:
        """The service of the environment that asks on this thread; the first one's where none does."""
        asking = caller()
        if asking is None:
            return self.first
        with self._lock:
            found = self._kept.get(asking.environment.identity)
        return self.first if found is None else found.service
