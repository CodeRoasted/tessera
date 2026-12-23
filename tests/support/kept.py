"""The kept state of the three reads (ADR-15), asked of the engine served in the test's process: what a question reads,
where in a refresh a change falls, and the answer of an engine that keeps nothing.

An **engine that keeps** is asked about one clone while the test changes it. A **fresh answer** is the one another
engine, started after the change with `TESSR_KEPT_STATE_BYTES=0`, gives to the same question on the same clone. Both
run with `TESSR_WATCH=0`: the proof under test is the digest (ADR-15.2.4), whatever a later build can watch.

Nothing here names a class, a method or a slot of the state. A question is answered from memory when it reads no
object of git and nothing of the Derived index: the processes started, the files opened and the folders listed are
counted by one audit hook, and no clock is read.

The settings are read when an engine starts, so each engine here is built with its settings already in the
environment, as `serve` finds them."""

from __future__ import annotations

import http.client
import json
import os
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from support.cost import Cost, cost
from support.mcp import CLIENT
from support.reads import windows_arguments
from support.serving import credential, run_engine, stop_engine
from support.world import World, clone_of, joined
from tessr import API_VERSION
from tessr.engine.engine import Engine
from tessr.engine.service import Service
from tessr.foundation.wire import BUILD_HEADER, CLIENT_HEADER, DOOR_HEADER, HINT_DOOR, MCP_DOOR, build_digest

BOUND_ENV = "TESSR_KEPT_STATE_BYTES"
WATCH_ENV = "TESSR_WATCH"
KEY = "6b" * 32
ANSWER_SECONDS = 120.0

Question = tuple[str, dict[str, Any], str | None]
"""A question's path, its body and its door, None for a command."""


# -- what a question reads ------------------------------------------------------------------------------------------

OBJECT_READERS = frozenset({"blame", "cat-file", "diff-index", "diff-tree", "hash-object", "log", "ls-tree",
                            "merge-base", "rev-list", "show"})
"""The git commands that read objects or hash files: what building an answer runs, and proving a kept one does not."""


def subcommand(argv: tuple[str, ...]) -> str:
    """The git command of `<git> -C <directory> [<option>…] <command> …`."""
    rest = list(argv[3:])
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] == "-c" else rest[1:]
    return rest[0] if rest else ""


@dataclass
class Reads:
    """What a question read, as seen in this process: the git processes, and the files and folders."""

    spawned: list[tuple[str, ...]] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)

    @property
    def building(self) -> list[str]:
        """What it read that only building an answer reads: objects of git, and the Derived index."""
        return ([" ".join(argv[3:]) for argv in self.spawned if subcommand(argv) in OBJECT_READERS]
                + [name for name in self.opened if "/tessera/index" in Path(name).as_posix()])


class _Hook:
    """This process's one audit hook, which cannot be removed: idle unless `reads` or `at_process` is set."""

    def __init__(self) -> None:
        self.reads: Reads | None = None
        self.at_process: tuple[Callable[[], None], ...] = ()

    def __call__(self, event: str, args: tuple) -> None:
        if event not in ("subprocess.Popen", "open", "os.listdir", "os.scandir"):
            return
        reads = self.reads
        if event == "subprocess.Popen":
            if reads is not None:
                argv = windows_arguments(args[1]) if isinstance(args[1], str) else args[1]
                reads.spawned.append(tuple(os.fsdecode(arg) for arg in argv))
            for started in self.at_process:
                started()
        elif reads is not None and isinstance(args[0], (str, bytes, os.PathLike)):
            reads.opened.append(os.fsdecode(args[0]))


_HOOK = _Hook()
sys.addaudithook(_HOOK)


@contextmanager
def reading() -> Iterator[Reads]:
    """What this process reads within the block."""
    _HOOK.reads = found = Reads()
    try:
        yield found
    finally:
        _HOOK.reads = None


@contextmanager
def at_process(number: int, act: Callable[[], None]) -> Iterator[list[bool]]:
    """`act` called once, on the engine's thread that is about to start the `number`th process (from 1) of the block.
    The list yielded holds one item once it was: the block may start fewer. Blocks nest, each with its own count."""
    lock = threading.Lock()
    left = number
    met: list[bool] = []

    def started() -> None:
        nonlocal left
        with lock:
            left -= 1
            if left != 0:
                return
            met.append(True)
        act()

    _HOOK.at_process = (*_HOOK.at_process, started)
    try:
        yield met
    finally:
        _HOOK.at_process = tuple(each for each in _HOOK.at_process if each is not started)


# -- the engine -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Answer:
    status: int
    raw: bytes
    cost: Cost

    @property
    def shown(self) -> tuple[int, bytes]:
        return self.status, self.raw


class Kept:
    """An engine over `clone`, served in this process."""

    def __init__(self, clone: Path):
        self.clone = clone
        self._before = set(threading.enumerate())
        self.engine = Engine(Service(clone), KEY, clone_of(clone), 600.0)
        self._serving = run_engine(self.engine)
        self._open = True

    def request(self, method: str, path: str, body: dict[str, Any], door: str | None = None
                ) -> tuple[int, bytes, str | None]:
        headers = {**credential(KEY, self.engine.clone, method, path), "X-Tessera-API": str(API_VERSION),
                   BUILD_HEADER: build_digest(), "Content-Type": "application/json",
                   **({DOOR_HEADER: door} if door else {}), **({CLIENT_HEADER: CLIENT} if door == MCP_DOOR else {})}
        connection = http.client.HTTPConnection("127.0.0.1", self.engine.port, timeout=ANSWER_SECONDS)
        try:
            connection.request(method, path, json.dumps(body).encode("utf-8"), headers)
            response = connection.getresponse()
            return response.status, response.read(), response.getheader("Server-Timing")
        finally:
            connection.close()

    def ask(self, question: Question) -> Answer:
        status, raw, timing = self.request("POST", *question)
        return Answer(status, raw, cost(timing))

    def answers(self, questions: dict[str, Question]) -> dict[str, tuple[int, bytes]]:
        return {name: self.ask(question).shown for name, question in questions.items()}

    def proof(self) -> dict[str, str | None]:
        """What the engine says proved its last answer (AC-602)."""
        status, raw, _ = self.request("GET", "/v1/engine", {})
        assert status == 200, raw
        return json.loads(raw)["kept"]

    def stop(self) -> None:
        if self._open:
            self._open = False
            stop_engine(self.engine, self._serving)
            for thread in set(threading.enumerate()) - self._before:
                if thread.name.endswith("(run)"):  # a build that a hint started beside its answer
                    joined(thread, "a build in the background")


class Engines:
    """Starts engines over a clone and stops them all."""

    def __init__(self) -> None:
        self._started: list[Kept] = []

    def start(self, clone: Path, **settings: str) -> Kept:
        """An engine started with `settings` in its environment, the watch turned off."""
        with pytest.MonkeyPatch.context() as patch:
            patch.delenv(BOUND_ENV, raising=False)
            for name, value in {WATCH_ENV: "0", **settings}.items():
                patch.setenv(name, value)
            engine = Kept(clone)
        self._started.append(engine)
        return engine

    def fresh(self, clone: Path, questions: dict[str, Question]) -> dict[str, tuple[int, bytes]]:
        """The answers of an engine that keeps nothing, started now."""
        engine = self.start(clone, **{BOUND_ENV: "0"})
        try:
            return engine.answers(questions)
        finally:
            engine.stop()

    def stop(self) -> None:
        for engine in reversed(self._started):
            engine.stop()


# -- the clone ------------------------------------------------------------------------------------------------------

REGISTRIES = """\
schema = 15

[project]
name = "kept"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.rul]
prefix = "JUD"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[global]
files = ["docs/lexicon.md"]
prefix = "TERM"
title = "Names"

[global.rows]
on = "table"
column = "Term"

[mcp]
clients = ["claude-code"]
"""
DEC_1, DEC_2, DEC_3 = (f"docs/dec/DEC-{number}.md" for number in (1, 2, 3))
FILES = {
    DEC_1: "# DEC-1 — Beacon alpha\n\nThe beacon turns.\n",
    DEC_2: "# DEC-2 — Beacon bravo\n\nCites DEC-1.\n",
    "docs/rulings.md": "# Rulings\n\n## JUD-1 — First beacon ruling\n\nCites DEC-1 and the Lantern.\n",
    "docs/lexicon.md": "# Names\n\n| Term | Meaning |\n|---|---|\n| Lantern | A small beacon. |\n",
    "README.md": "# Readme\n\nSee DEC-1, DEC-2 and the Lantern.\n",
    ".gitignore": "scratch/\n",
}
UNTRACKED_DEC_3 = "# DEC-3 — Beacon charlie\n\nCites DEC-1.\n"
LEDGERS = "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*"

FIND: Question = ("/v1/find", {"words": ["beacon"], "tree": "worktree"}, None)
BRIEF: Question = ("/v1/brief", {"term": "DEC-1", "tree": "worktree"}, None)
HINT: Question = ("/v1/hint", {"text": "What do DEC-1, DEC-3 and the Lantern say of the beacon?", "tree": "worktree"},
                  None)
THREE = {"find": FIND, "brief": BRIEF, "hint": HINT}
QUESTIONS: dict[str, Question] = {
    **THREE,
    "brief of DEC-3": ("/v1/brief", {"term": "DEC-3", "tree": "worktree"}, None),
    "short brief": ("/v1/brief", {"term": "DEC-1", "tree": "worktree", "short": True}, None),
    "refused brief": ("/v1/brief", {"term": "DEC-99", "tree": "worktree"}, None),
    "refused find": ("/v1/find", {"registry": "nothing", "words": ["beacon"], "tree": "worktree"}, None),
}
"""What each test asks after its change: the three reads, `DEC-3` allocated but not yet fetched, and two refusals."""
DOORS: dict[str, Question] = {**THREE, "hint by the hook": (*HINT[:2], HINT_DOOR),
                              **{f"{name} by MCP": (*question[:2], MCP_DOOR) for name, question in THREE.items()}}


class Clone:
    """A clone that fetched its ledgers. Since, another clone minted `DEC-3`: `fetch_ledgers` brings it."""

    def __init__(self, world: World, path: Path):
        self.world, self.path = world, path

    def git(self, *args: str) -> str:
        return self.world.git(self.path, *args)

    def write(self, rel: str, text: str | bytes) -> Path:
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
        return path

    def edit(self, rel: str, old: str, new: str) -> None:
        path = self.path / rel
        text = path.read_text("utf-8")
        assert text.count(old) == 1, (rel, old, text)
        path.write_bytes(text.replace(old, new).encode("utf-8"))

    def fetch_ledgers(self) -> None:
        self.git("fetch", "-q", "origin", LEDGERS)


def _built(world: World, name: str) -> Path:
    remote = world.seeded_remote(REGISTRIES, FILES)
    writer = world.clone(remote, "writer")
    adopted = world.tessr(writer, "adopt", "docs/dec", "docs/rulings.md")
    assert adopted.code == 0, adopted.err
    reader = world.clone(remote, name)
    converged = world.tessr(reader, "setup", "converge")
    assert converged.code == 0, converged.err
    minted = world.tessr(writer, "mint", "dec", "Beacon charlie")
    assert minted.code == 0 and minted.out.split() == ["DEC-3", DEC_3], (minted.out, minted.err)
    return reader


def kept_clone(world: World) -> Clone:
    """A copy of the clone built once per session. Its remote is the template's: a test fetches from it, never
    pushes."""
    clone = Clone(world, world.from_template("reader", "kept", _built))
    clone.git("update-index", "-q", "--refresh")  # the copy's files are on other inodes than those the index saw
    return clone


@pytest.fixture
def engines(world: World) -> Iterator[Engines]:
    started = Engines()
    yield started
    started.stop()


def kept_answers(engine: Kept, questions: dict[str, Question]) -> dict[str, tuple[int, bytes]]:
    """The answers of `engine` once it keeps the state: asked twice, the second time from memory. Without this, a test
    of an answer out of date would pass on an engine that keeps nothing."""
    first = engine.answers(questions)
    for name, question in questions.items():
        with reading() as reads:
            answer = engine.ask(question)
        assert reads.building == [], f"{name}: nothing changed since the last answer, and the engine built it again"
        assert answer.shown == first[name], name
    return first


def changed(before: dict[str, Any], after: dict[str, Any]) -> set[str]:
    assert before.keys() == after.keys()
    return {name for name in before if before[name] != after[name]}
