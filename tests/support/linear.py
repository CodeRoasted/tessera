"""Time and size in proportion to a file: texts made of one construct each, of any length, and the comparison of two
lengths. Processor time alone is read.

A reader called in this process is judged on lengths `TIMES` apart, as `support.growth` judges a work. Through the engine,
where one command costs as much as a long text, on lengths four times apart: a linear reader takes four times as long, a
quadratic one sixteen, and eight stands between them."""

from __future__ import annotations

import contextlib
import gc
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from itertools import count as counted
from math import isqrt
from pathlib import Path

import pytest

from support import growth
from support.builds import engine_serving
from support.growth import LIMIT, ROUNDS, TIMES
from support.world import WAIT_SECONDS, World
from tessr.citations.directives import IGNORE

FACTOR = 4
MOST = 8
"""How many times as long `FACTOR` times the bytes may take."""
PLAIN, HOPELESS = 5.5, 14
"""Growths that no load turns a quadratic reader's into, nor a linear reader's. The first is seen in one run of each length;
the second in one of the shorter and the least of two of the longer, since what happens once, an import or a table that is
built at its first use, falls in one run alone."""
FIRST_SECONDS = 0.05
"""The least processor time of the shorter of two texts compared: below it, the fixed work hides growth."""
STEP_SECONDS = 1 / 64 if os.name == "nt" else 0.0
"""What the processor clock goes on by at once: Windows charges a process by whole ticks, though it says that its clock is
finer. A read of less reads there as nothing, or as one tick."""
HERE_SECONDS = 0.1
"""The processor time of a spell of a reader called in this process, run as often as fills it: six steps of Windows' clock."""
LONGEST_SECONDS = 0.04
"""What one read of the longest text judged takes there, at least: a text read in less is made longer, since a quadratic part
can hide under what is fast."""
FARTHER_SECONDS = 0.5
"""What a read may take, at most, for one of a text `FACTOR` times as long to be asked for: a square reader takes 16 times that,
under `CAP_SECONDS`."""
SMALLEST = 2_500
JUDGED, JUDGED_SHORT = 160_000, 40_000
"""The length a text is read at, at least, whatever the time. A regular expression can be quadratic with a constant so
small that a text of 40 KB hides it; a walk of lines or of blocks cannot (`judged_at`)."""
LARGEST = 12_000_000
"""A text this long, read in less than `FIRST_SECONDS`, hides no growth that anyone would wait for."""
DEPTH = 32
"""The most levels that a document may nest (ADR-40.2.1)."""

CAP_SECONDS = 15.0
"""The processor time after which one read is judged endless. A linear reader of the texts measured here needs a fifth
of it, whatever the machine."""

ID = "REC-" + "1"
SCOPED = "x:" + f":{ID}"

Text = Callable[[int], str]


def repeated(unit: str, end: str = "", start: str = "") -> Text:
    """`unit` again and again, about as many bytes as asked for, between `start` and `end`."""
    return lambda size: start + unit * max(1, size // len(unit.encode("utf-8"))) + end


def numbered(unit: str, start: str = "", end: str = "") -> Text:
    """`unit` again and again, each `@` in it the number of its repetition, from 1, between `start` and `end`."""
    return lambda size: start + "".join(unit.replace("@", str(number))
                                        for number in range(1, size // (len(unit) + 4) + 2)) + end


def _rising(size: int) -> str:
    return "".join("`" * length + "a" for length in range(1, isqrt(2 * size) + 1)) + "\n"


def _table(size: int, columns: int) -> str:
    rows = size // (4 * columns)
    return "|" + " a |" * columns + "\n|" + "---|" * columns + "\n" + ("|" + " b |" * columns + "\n") * max(1, rows)


def _short_rows(size: int) -> str:
    """A table of as many columns as rows, each row holding one cell alone."""
    side = size // 12
    return "|" + "a|" * side + "\n|" + "-|" * side + "\n" + "|b|\n" * (2 * side)


ON_ONE_LINE_AND_ON_MANY = {
    "link": "[a](b.md) ",
    "link-never-closed": "[a](b",
    "bracket": "[",
    "image": "![",
    "reference-never-closed": "[a][",
    "definition": "[a]: b",
    "comment-never-closed": "<!--a",
    "instruction-never-closed": "<?",
    "declaration-never-closed": "<!A",
    "cdata-never-closed": "<![CDATA[",
    "attribute-never-closed": '<a b="',
    "less-than": "<",
    "ampersand": "&",
    "backtick": "`",
    "star": "*a",
    "underscore": "_a",
    "star-and-underscore": "*a_",
    "two-stars-then-one": "**a *b",
    "id": f"{ID} ",
    "foreign-id": f"{SCOPED} ",
    "code-then-foreign-id": f"`a` {SCOPED} ",
    "foreign-id-in-code": f"`{SCOPED}` ",
    "directive": f"{IGNORE} a ",
    "directive-in-a-comment": f"{ID} <!-- {IGNORE} a --> ",
}
"""Each unit repeated on one line, and once a line."""

_CONFLICT = ("<" * 7 + " a\n", "=" * 7 + "\n", ">" * 7 + " b\n")

SHAPED: dict[str, Text] = {
    "brackets-then-as-many-links": lambda size: "[" * (size // 7) + "[a](b)" * (size // 7) + "\n",
    "backticks-of-rising-length": _rising,
    "backticks-that-open-no-code": repeated("``` a`\n"),
    "backticks-that-open-no-code-on-one-line": repeated("`", " a`\n"),
    "stars-in-one-run": repeated("*", "\n", "a"),
    "stars-in-one-run-then-a-word": repeated("*", "a\n"),
    "images-inside-one-another": lambda size: "![" * (size // 9) + "a" + "](b.md)" * (size // 9) + "\n",
    "images-32-deep": repeated("![" * DEPTH + "a" + "](b.md)" * DEPTH + " ", "\n"),
    "stars-in-two-runs": lambda size: "*" * (size // 2) + "a" + "*" * (size // 2) + "\n",
    "setext-headings": repeated("a\n=\n"),
    "setext-underline-of-one-line": repeated("=", "\n", "a\n"),
    "heading-with-a-long-run-of-spaces": repeated(" ", "b\n", "# a"),
    "headings": repeated("# a\n"),
    "spaces-before-a-line-end": repeated(" ", "\nb\n", "a"),
    "spaces-inside-a-line": repeated(" ", "b\n", "a"),
    "spaces-inside-a-line-that-ends-with-one": repeated(" ", "b \nc\n", "a"),
    "rows-of-a-table": lambda size: _table(size, 2),
    "cells-of-one-row": lambda size: _table(size, size // 12 + 1),
    "short-rows-of-a-wide-table": _short_rows,
    "items-at-one-level": repeated("- a\n"),
    "items-at-32-levels": repeated("- " * DEPTH + "a\n"),
    "block-quotes": repeated("> a\n"),
    "block-quotes-at-32-levels": repeated("> " * DEPTH + "a\n"),
    "32-items-then-empty-lines": repeated("\n", start="- " * DEPTH + "a\n"),
    "32-block-quotes-then-empty-lines": repeated("\n", start="> " * DEPTH + "a\n"),
    "32-of-both-then-empty-lines": repeated("\n", start="> - " * (DEPTH // 2) + "a\n"),
    "code-never-closed": repeated("a\n", start="```\n"),
    "conflicts-never-closed": repeated(_CONFLICT[0]),
    "conflicts": repeated("a\n".join(_CONFLICT)),
    "id-of-many-segments": repeated(".1", "\n", ID),
}

OPENS_A_BLOCK = ("definition", "comment-never-closed", "instruction-never-closed", "declaration-never-closed",
                 "cdata-never-closed", "attribute-never-closed")
"""The units that a line starts a block with: after a word, they are read as the text of a paragraph."""

CONSTRUCTS: dict[str, Text] = {
    **{f"{name}-on-one-line": repeated(unit, "\n") for name, unit in ON_ONE_LINE_AND_ON_MANY.items()},
    **{f"{name}-on-many-lines": repeated(unit.rstrip() + "\n") for name, unit in ON_ONE_LINE_AND_ON_MANY.items()},
    **{f"{name}-after-a-word": repeated(ON_ONE_LINE_AND_ON_MANY[name], "\n", "a ") for name in OPENS_A_BLOCK},
    **{f"{name}-after-a-word-on-many-lines": repeated(f"a {ON_ONE_LINE_AND_ON_MANY[name]}\n") for name in OPENS_A_BLOCK},
    **SHAPED,
}
"""Every construct a document is judged on, by its name in a test's id."""


def judged_at(construct: str) -> int:
    """How long a text of `construct` a markdown reader is judged at: short for many short lines, unless a paragraph's
    text goes on over them with a unit that a regular expression looks for the end of."""
    many = CONSTRUCTS[construct](SMALLEST).count("\n") > SMALLEST // 100
    return JUDGED_SHORT if many and "after-a-word" not in construct else JUDGED


def quickest(measure: Callable[[], float]) -> float:
    """The least of three measures."""
    return min(measure() for _ in range(3))


def least_of_each(shorter: Callable[[], float], longer: Callable[[], float], empty: float = 0.0,
                  enough: float = 0.0) -> tuple[float, float]:
    """The least of five measures of each, less `empty`. They are taken in turn, so that a slow spell of the machine
    falls on both. Once they show a growth of `enough` or less, no more are taken."""
    before = now = float("inf")
    for _ in range(5):
        before, now = min(before, shorter() - empty), min(now, longer() - empty)
        if now <= enough * before:
            break
    return before, now


_RUN = counted(1)


def fresh(text: bytes, mark: str = "") -> bytes:
    """`text` below a line no other run holds, so that no run is answered from what an earlier one kept. The line starts
    with `mark`: a comment's, where another line would end the read."""
    return f"{mark}run {next(_RUN)}\n\n".encode("ascii") + text


class Endless(AssertionError):
    """A reader or a command that went past `CAP_SECONDS`."""


@contextlib.contextmanager
def _capped() -> Iterator[None]:
    """The block ended by `Endless` once it has used `CAP_SECONDS` of processor time, where the system can tell."""
    if not hasattr(signal, "ITIMER_PROF"):
        yield
        return

    def end(_signal: int, _frame: object) -> None:
        raise Endless(f"more than {CAP_SECONDS:.0f} s of processor time")

    before = signal.signal(signal.SIGPROF, end)
    signal.setitimer(signal.ITIMER_PROF, CAP_SECONDS)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_PROF, 0)
        signal.signal(signal.SIGPROF, before)


@contextlib.contextmanager
def _alone() -> Iterator[None]:
    """The block under `_capped`, and what the process held before kept from the collector meanwhile: a test process that has
    run a thousand tests holds millions of objects, and one collection of them takes longer than the read that it falls in.
    The objects that the block makes are collected as ever."""
    gc.freeze()
    try:
        with _capped():
            yield
    finally:
        gc.unfreeze()


def seconds_of(work: Callable[[], object], spell: float = 0.0) -> float:
    """The processor time that a run of `work` takes this process, `Endless` past `CAP_SECONDS`: one run, or the mean of as
    many as fill `spell` seconds."""
    with _alone():
        if spell:
            return growth.spell(work, spell)
        began = time.process_time()
        work()
        return time.process_time() - began


def ratios(measured: Callable[[bytes], Callable[[], float]], text: Callable[[int], bytes],
           judged: int = JUDGED, first: float = FIRST_SECONDS) -> list[tuple[int, float, float]]:
    """`(size, seconds, times)` for each size of a ladder whose text took `first` or more, less what an empty
    text takes: the seconds, and how many times as long `FACTOR` times the size took. The ladder starts so low that a
    quadratic reader is told in a second or two, stops at the first growth past `MOST`, and else goes on until it has
    judged a text of `judged` bytes or more. Where one run of each size shows neither a growth of `PLAIN` or less nor
    one of `HOPELESS` or more, both are measured again, in turn (`least_of_each`)."""
    empty = quickest(measured(b""))
    size, found = SMALLEST, []
    shorter = measured(text(size))
    before = shorter() - empty
    while size * FACTOR <= LARGEST:
        size *= FACTOR
        longer = measured(text(size))
        now = longer() - empty
        if before >= first and now >= HOPELESS * before:
            now = min(now, longer() - empty)
        if before >= first and PLAIN * before < now < HOPELESS * before:
            before, now = least_of_each(shorter, longer, empty, PLAIN)
        if before >= first:
            found.append((size // FACTOR, before, now / before))
            if now > MOST * before or size >= judged:
                return found
        shorter, before = longer, now
    return found


def assert_linear(measured: Callable[[bytes], Callable[[], float]], text: Callable[[int], bytes],
                  judged: int = JUDGED, first: float = FIRST_SECONDS) -> None:
    for size, seconds, times in ratios(measured, text, judged, first):
        print(f"{size} bytes: {seconds:.3f} s, then {times:.1f} times as long")
        assert times <= MOST, f"{FACTOR} times the {size} bytes took {times:.1f} times as long as {seconds:.3f} s"


def assert_read_linear(read: Callable[[bytes], object], text: Text, head: str = "", mark: str = "",
                       judged: int = JUDGED) -> None:
    """Assert that `read`, called in this process on `head` and a text, takes less than `LIMIT` times as long for `TIMES` the
    bytes (`_growth`).

    The longer text is twice `judged` or more, and takes `LONGEST_SECONDS` or more. A growth of more than half of `LIMIT` is no
    verdict yet while a longer text can be read (`FARTHER_SECONDS`): a quadratic part shows so, and so does memory that costs
    three or four times as much past some length. Texts `FACTOR` times as long tell them apart: the first grows on, the
    second does not.

    A ladder of shorter texts, read once each, leads there: one that takes more than `MOST` times as long as the one before is
    compared at once, so a quadratic reader is told before a text that it would not end. That single measure passes no
    verdict."""
    def work(size: int) -> Callable[[], object]:
        whole = head.encode("utf-8"), text(size).encode("utf-8") if size else b""
        return lambda: read(whole[0] + fresh(whole[1], mark))

    growth.keep_memory()
    empty = seconds_of(work(0), HERE_SECONDS)
    size, before = 2 * judged, 0.0
    while size > 4 * FACTOR * SMALLEST:
        size //= FACTOR
    while size <= LARGEST:
        now = seconds_of(work(size)) - empty
        last = size >= 2 * judged
        if now >= LONGEST_SECONDS and (last or now > MOST * before):
            times, told = _growth(work(size // TIMES), work(size), empty)
            print(f"{size // TIMES} bytes, then {size}: {told}")
            farthest = now >= FARTHER_SECONDS or size * FACTOR > LARGEST
            assert times < LIMIT or not farthest, f"{TIMES} times the {size // TIMES} bytes took {told}"
            if last and times and (times <= LIMIT / 2 or farthest):
                return
        size, before = size * FACTOR, now


def _growth(short: Callable[[], object], long: Callable[[], object], empty: float) -> tuple[float, str]:
    """How many times as long `long` takes as `short`, less `empty`, what a read of no text takes, and the same in words; 0
    where `short` is mostly that fixed work, so that it tells nothing. The least of `ROUNDS` spells of each, taken in turn,
    since a load only adds to a spell; no more are taken once they show half of `LIMIT` or less,
    or twice it in two."""
    spells: list[tuple[float, float]] = []
    while len(spells) < ROUNDS:
        spells.append((seconds_of(short, HERE_SECONDS), seconds_of(long, HERE_SECONDS)))
        least, most = map(min, zip(*spells))
        if least < 2 * empty:
            return 0.0, "nothing: a read of no text takes as long as the shorter"
        times = (most - empty) / (least - empty)
        if times <= LIMIT / 2 or times >= 2 * LIMIT and len(spells) == 2:
            break
    return times, f"{times:.1f} times as long: {spells}, {empty} with no text"


# -- The same measure through the engine -----------------------------------------------------------------------------

TICKS = os.name == "posix" and Path("/proc/self/stat").exists()
ON_LINUX = pytest.mark.skipif(not TICKS, reason="another process's processor time is read from Linux's /proc")

REGISTRIES = """\
schema = 15

[project]
name = "linear"

[registries.records]
prefix = "REC"
title = "Records"
counter_start = 1

[registries.records.storage]
kind = "directory"
path = "docs/records"

[registries.rules]
prefix = "RULE"
title = "Rules"
counter_start = 1

[registries.rules.storage]
kind = "file"
path = "docs/rules.md"

[registries.rules.rows]
on = "heading"
level = 2

[registries.rules.shape]
enforce = "all"
section_max_bytes = 2000

[[registries.rules.shape.sections]]
title = "Why"

[[registries.rules.shape.fields]]
name = "Status"

[global]
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
BARE_RULE = "# Rules\n\n## RULE-1 \u2014 First\n\n"
"""A File registry down to its first row's heading, where a row's fields stand."""
RECORD = "docs/records/REC-" + "1.md"
HOLDERS = {
    "markdown": ("notes/note.md", ""),
    "entry": (RECORD, f"# {ID} \u2014 First\n\n"),
    "file-registry": ("docs/rules.md", "# Rules\n\n## RULE-1 \u2014 First\n\n**Status:** open\n\n### Why\n\nA reason.\n\n"),
    "lexicon": ("docs/names.md", "# Names\n\n| Name | Meaning |\n|---|---|\n| Widget | a thing |\n\n"),
    "code": ("src/note.py", ""),
}
"""Where a text is read, by kind of file: its path, and what the file holds before the text."""


def _descendants(pid: int) -> list[int]:
    """The processes below `pid` now; one that ends while it is asked has none."""
    found = []
    with contextlib.suppress(FileNotFoundError, ProcessLookupError):
        for task in Path(f"/proc/{pid}/task").iterdir():
            for child in map(int, (task / "children").read_text("ascii").split()):
                found += [child, *_descendants(child)]
    return found


def _spent(pid: int) -> float:
    """The processor time of the engine `pid`, of its workers, and of its children that ended."""
    ticks = 0
    for one in (pid, *_descendants(pid)):
        try:
            ticks += sum(map(int, Path(f"/proc/{one}/stat").read_text("ascii").rsplit(")", 1)[1].split()[11:15]))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return ticks / os.sysconf("SC_CLK_TCK")


class Judged:
    """A repository in Local mode that holds one file of each kind of `HOLDERS`, and its engine."""

    def __init__(self, world: World, registries: str = REGISTRIES):
        self.world = world
        self.repo = world.repo("repo")
        self.killed: set[int] = set()
        world.write_config(self.repo, registries, remote="")
        for path, head in HOLDERS.values():
            self.write(path, head.encode("utf-8"))
        world.commit_all(self.repo, "one file of each kind")
        done = world.tessr(self.repo, "setup", "converge", "--json")
        assert done.code == 0, f"tessr setup converge: {done.out}{done.err}"

    def write(self, path: str, data: bytes) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_bytes(data)

    def _serving(self) -> int | None:
        """The process id of the engine that holds the clone's engine lock, but that of one killed here."""
        if not engine_serving(self.repo):
            return None
        pid = json.loads((self.repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
        return pid if pid not in self.killed else None

    def _kill(self, pid: int) -> None:
        self.killed.add(pid)
        for one in (pid, *_descendants(pid)):
            with contextlib.suppress(ProcessLookupError):
                os.kill(one, signal.SIGKILL)

    def run(self, *argv: str, cap: float = CAP_SECONDS) -> tuple[float, int, bytes]:
        """The engine's processor time for `tessr *argv`, the exit code and standard output. Past `cap` the engine is
        killed, and the next command starts another."""
        if self._serving() is None:
            self.world.tessr(self.repo, "status", "--json")
        pid = self._serving()
        assert pid is not None, "no engine serves the clone"
        began = _spent(pid)
        with tempfile.TemporaryFile() as out:
            client = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=self.repo, env=self.world.env,
                                      stdout=out, stderr=subprocess.STDOUT)
            while client.poll() is None:
                time.sleep(0.02)
                if _spent(pid) - began > cap:
                    client.kill()
                    client.wait(timeout=WAIT_SECONDS)
                    self._kill(pid)
                    raise Endless(f"tessr {' '.join(argv)}: more than {cap:.0f} s of processor time")
            used = _spent(pid) - began
            out.seek(0)
            said = out.read()
            if b"E-ENGINE-LOST" in said:  # on a loaded machine the client gives up before the engine has used `cap`
                self._kill(pid)
                raise Endless(f"tessr {' '.join(argv)}: no answer after {used:.0f} s of processor time")
            assert self._serving() == pid, f"tessr {' '.join(argv)}: another engine answered"
            return used, client.returncode, said

    def reading(self, path: str, head: str = "", mark: str = "") -> Callable[[bytes], Callable[[], float]]:
        """A measure of `tessr check --json` once the file `path` holds `head` and a text."""
        def measured(text: bytes) -> Callable[[], float]:
            def once() -> float:
                self.write(path, head.encode("utf-8") + fresh(text, mark))
                used, code, said = self.run("check", "--json")
                assert code in (0, 1), said[-2000:]
                return used
            return once
        return measured

    @contextlib.contextmanager
    def held(self, path: str) -> Iterator[None]:
        """What `path` held before, once the block ends."""
        before = (self.repo / path).read_bytes() if (self.repo / path).exists() else None
        try:
            yield
        finally:
            if before is None:
                (self.repo / path).unlink(missing_ok=True)
            else:
                self.write(path, before)


@contextlib.contextmanager
def judged_in(root: Path) -> Iterator[Judged]:
    """A `Judged` below `root`, for a fixture that a module shares; its engine is stopped after."""
    world = World(root)
    try:
        yield Judged(world)
    finally:
        world.stop_all()
