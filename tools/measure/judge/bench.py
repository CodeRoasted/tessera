#!/usr/bin/env python3
"""The benchmark of `tessr find`, `tessr brief` and the prompt hint, and its verdict on a build against the contract's targets.

    python3 tools/measure/judge/bench.py [--candidate TREE|REV] [--pairs 3] [--changes 8] [--sweep] [--out FILE]
        [--noisy] [--lab DIR] [--source DIR | --seal ARCHIVE --sha256 DIGEST] [--record]

With no `--candidate` it measures the baseline build and prints its table; the exit is 0 when every command answered.
With one, the two builds run on two copies of one repository, their commands alternating, and the verdict is printed.

Two times a command. *Command*: the client a user runs, from just before its spawn to its exit (`clock.c`); the
hint's is the one Claude Code runs, `sh -c "tessr system hint --hook claude-code"`, its event on standard input.
*Engine*: what that client waited for its engine, read at the C library (`probe.c`): its connects, then from the start
of each request's sending to the first byte of its answer, then the time blocked on the bytes after it. The client's
own work between two requests is not in it. A command is timed or probed, never both, and no query is asked twice of
one tree: before each round a commit changes one line, so a kept answer of the last round is no answer of this one.

Rows, over the queries of `bench.json`:

- warm: each query once a round, in an order drawn a round, after one `find` and one `brief` that are discarded;
  `find.seven` and `brief.several` are seven commands in a row, their sum. A query's time is its median over the
  rounds; the row gives the median query and the worst one. `--sweep` adds every address of the repository and 400
  words, once each; one over its target is asked again in three later trees and stands at its median.
  `hint.100` to `hint.300000` are the hint by the characters of its message (`prompts.py`). A hook that passes its
  deadline is a late hint: the command's time stands for the engine's too, whose exchange ended with no answer, then the
  engine is waited for, and the same message is asked once with no deadline,
  `--json`, for the engine's own time. The reference is not asked a second time what it was late for in a unit.
- first answers: right after an edit, an edit on a tree with five changed files, a commit, a change of branch over
  twenty changed documents, with no pause: a `find` of the word the change wrote, or a `brief` of the entry it
  changed, or a `hint` of a prompt that names the entry whose title it changed, whose answer must hold that word. Beside each, the next command's time, the same verb on the now warm tree.
  One sample in four is *settled* instead: after the change nothing is asked until the engine rests, and the time that
  took, seen from outside in the processor its processes use, is the *refresh*, reported apart.
- the costs a speedup can hide: the first answer of a stopped engine with its store and with none, the store's bytes,
  the engine's memory with its children, the processor time an edit costs the engine until it rests, and what it
  uses at rest; `check --changed` after an edit, `check`, `resolve`, `status`, and a commit through the installed hook.

The verdict, every line of which must hold:

- command and engine: the median and the worst of every warm row within 10 ms and 1 ms;
- first answers: the settled ones no more than the warm ones beside them, plus MARGIN, and within the targets; the ones
  asked at once no more than that plus the refresh;
- the costs: no median over the baseline's of the same run, plus MARGIN (times) or SIZE_MARGIN (bytes);
- the answers: each the same bytes from both builds, wherever both were asked, and every warm hint the recorded one
  (`answers/hint-bench.tsv`), where its message is judged (`oracle.py`);
- the first answers: each holds the word just written, or is what the reference gives on a fresh copy of the tree;
- the late hints: none of the warm and first ones. A hint that says it is partial, or that the engine is too slow, is a
  failure, never a fast answer; after a stop, no more of them than the baseline gives;
- the compiled part, where the build ships one: no warm command started Python where the build has a compiled `tessr`,
  and the engine holds every compiled module (`native.py`), so a silent fall back to Python misses.

It waits for an idle machine: a one-minute load below 1 and other processes below 5 % of one processor; after 15
minutes it gives up, unless `--noisy`, which measures anyway and marks the record. Exit 0: held, or the baseline
measured. 1: a target missed. 2: no verdict. `--record` writes the baseline's record to `baseline.json`; its `before.quiet` says whether the machine was idle. The
one-minute load stands beside every row. Each phase's samples are kept in the lab, under `runs/`, even when the run
refuses or dies. Linux only."""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native
from make_cases import corpus
from oracle import JUDGED, plain, references, unsealed, waits
from prompts import Prose
from side import BASELINE, HERE, Box, Instrument, Places, Ran, install, lab, must

COMMAND_MS, ENGINE_MS = 10.0, 1.0
MARGIN, SIZE_MARGIN = 1.10, 1.05
SMALL_MS = 1.0
"""A time guard's floor: a difference under it is the machine's, whatever its ratio."""
TICK = os.sysconf("SC_CLK_TCK")
EVENT = struct.Struct("qqqii")
HOOK = ["system", "hint", "--hook", "claude-code"]
WHOLE = ["system", "hint", "--json", "-"]
REST_SECONDS = 0.05
"""How long an engine's processes use no processor before a refresh is said to have ended."""
Command = tuple[list[str], bytes]
"""A command's words after `tessr`, and its standard input."""


def command(verb: str, words: Sequence[str]) -> Command:
    if verb != "hint":
        return [verb, *words], b""
    return HOOK, json.dumps(
        {"session_id": "judge", "transcript_path": "", "cwd": "/", "permission_mode": "default",
         "hook_event_name": "UserPromptSubmit", "prompt": words[0]}).encode()


WARMING = (command("find", ["--every-registry", "warming"]), command("hint", ["warming this tree up"]))


def compiled(where: Path) -> tuple[Path, Path]:
    tools = where / "tools"
    tools.mkdir(exist_ok=True)
    must(["cc", "-O2", "-shared", "-fPIC", "-o", str(tools / "probe.so"), str(HERE / "probe.c"), "-ldl"])
    must(["cc", "-O2", "-o", str(tools / "clock"), str(HERE / "clock.c")])
    return tools / "clock", tools / "probe.so"


def waited(log: Path) -> float | None:
    """The milliseconds a client waited for its engine, from its probe log; None when it holds no answered exchange."""
    data = log.read_bytes()
    count, = struct.unpack_from("q", data)
    total, sent, answered = 0, None, False
    for index in range(min(count, (len(data) - 8) // EVENT.size)):
        begun, ended, result, kind, _fd = EVENT.unpack_from(data, 8 + index * EVENT.size)
        if chr(kind) == "C":
            total += ended - begun
        elif chr(kind) == "S":
            sent = begun if sent is None else sent
        elif result >= 0:
            total += ended - (begun if sent is None else sent)
            sent, answered = None, True
    return total / 1e6 if answered else None


def processes(pid: int) -> list[int]:
    """`pid` and its descendants."""
    children: dict[int, list[int]] = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                parent = int((entry / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError):
                continue
            children.setdefault(parent, []).append(int(entry.name))
    found = [pid]
    for each in found:
        found += children.get(each, [])
    return found


def spent(pid: int) -> float:
    """The processor seconds of an engine, its children and the children it waited for."""
    total = 0
    for each in processes(pid):
        try:
            fields = Path(f"/proc/{each}/stat").read_text().rsplit(")", 1)[1].split()
        except OSError:
            continue
        total += sum(map(int, fields[11:15]))
    return total / TICK


def memory(pid: int) -> tuple[int, int]:
    """The resident bytes of an engine and its descendants now, and the sum of their peaks."""
    now = peak = 0
    for each in processes(pid):
        try:
            text = Path(f"/proc/{each}/status").read_text()
        except OSError:
            continue
        held = dict(re.findall(r"^(VmRSS|VmHWM):\s+(\d+) kB", text, re.M))
        now += int(held.get("VmRSS", 0)) * 1024
        peak += int(held.get("VmHWM", 0)) * 1024
    return now, peak


def running(pid: int) -> int:
    """The nanoseconds of processor an engine and its descendants have used, by the scheduler's own count; read often,
    so the descendants are the ones the kernel lists beside each thread."""
    total = 0
    found = [pid]
    for each in found:
        for listed in Path(f"/proc/{each}/task").glob("*/children"):
            try:
                found += map(int, listed.read_text().split())
            except OSError:
                continue
        for thread in Path(f"/proc/{each}/task").glob("*/schedstat"):
            try:
                total += int(thread.read_text().split()[0])
            except (OSError, IndexError):
                continue
    return total


def weight(*places: Path) -> int:
    """The bytes of every file under `places`, git's objects left out."""
    return sum(path.lstat().st_size for place in places if place.exists() for path in place.rglob("*")
               if path.is_file() and "objects" not in path.relative_to(place).parts[:1])


def others() -> float:
    """The share of one processor that the machine's processes use, read over one second in which the judge sleeps."""
    def read() -> tuple[int, int]:
        fields = list(map(int, Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]))
        return sum(fields) - fields[3] - fields[4], sum(fields)
    busy, _ = read()
    time.sleep(1)
    return (read()[0] - busy) / TICK


class Side:
    def __init__(self, name: str, binaries: Path, places: Places, repo: str, root: Path, tools: tuple[Path, Path]):
        self.name, self.tools = name, tools
        self.box = Box(root / name, binaries)
        self.places, self.repo_name = places, repo
        self.repo = places.place(repo, self.box)
        self.start = self.box.git(self.repo, "rev-parse", "HEAD").strip()
        self.failures: list[str] = []
        self.answers: dict[str, str] = {}
        self.late: dict[str, int] = {}
        """The late hints by the kind of question, a key's first word."""
        self.was_late: set[tuple[bool, bytes]] = set()
        self.expected: dict[str, tuple[str, str]] = {}
        """The recorded answer of each hint of the warm rows."""
        self.watch = native.Watch(binaries)
        self.unused: list[str] = []
        self.unshown: list[tuple[str, Sequence[str], bytes, Ran]] = []
        """The answers that lack the word just written, until `fresh_answers` judges them."""
        self.left_out: list[str] = []
        """The keys of those that were right to lack it."""
        self.refused: list[dict[str, str]] = []

    def ask(self, argv: Sequence[str], probe: bool = False, key: str | None = None, holds: str | None = None,
            command: Sequence[str] | None = None, given: bytes = b"") -> float | None:
        """One command: its milliseconds, or, probed, its wait for the engine. A command that fails is a failure of
        the build, an answer that lacks `holds` waits for `fresh_answers`, and `key` names an answer to compare with
        the other side's."""
        clock, probed = self.tools
        into, out, err, log = (self.box.root / "tmp" / f"judge-{part}" for part in ("in", "out", "err", "log"))
        into.write_bytes(given)
        env = {**self.box.env, **({"JUDGE_PROBE": str(log), "LD_PRELOAD": str(probed)} if probe else {})}
        self.box.served.add(self.repo)
        words = list(command) if command else [str(self.box.binaries / "tessr"), *argv]
        if argv == HOOK:
            words = ["sh", "-c", " ".join(["tessr", *HOOK])]
        if not words[0].startswith("/"):
            words[0] = shutil.which(words[0], path=self.box.env["PATH"]) or words[0]
        self.watch.taken()
        told = must([str(clock), str(into), str(out), str(err), *words], cwd=self.repo, env=env, timeout=600).split()
        ran = Ran(int(told[1]), out.read_bytes(), err.read_bytes(), int(told[0]) / 1e9, int(told[2]))
        shown = " ".join(argv)[:80]
        opened, started = self.watch.taken()
        if self.watch.programs and key is not None and key.startswith("warm/") and (not opened or started):
            self.unused.append(shown)
        late = argv in (HOOK, WHOLE) and waits(ran)
        if late:
            phase = (key or "warming").split("/")[0]
            self.late[phase] = self.late.get(phase, 0) + 1
            self.was_late.add((probe, given))
        if ran.exit != 0 or not (ran.out or command or given):
            self.failures.append(f"{shown}: exit {ran.exit}: {ran.err.decode('utf-8', 'replace')[:200]}")
            self.keep(key or shown, ran)
        if holds is not None and not late and holds.encode() not in ran.out:
            self.unshown.append((key or shown, argv, given, ran))
        if key is not None and not late:
            self.answers[key] = ran.digest(self.box.root)
        if not probe:
            return ran.seconds * 1000
        logs = [Path(f"{log}.{ran.pid}"), *sorted(log.parent.glob("judge-log.*"))]
        milliseconds = next((read for file in logs if file.exists() and (read := waited(file)) is not None), None)
        for left in log.parent.glob("judge-log.*"):
            left.unlink()
        return ran.seconds * 1000 if late else milliseconds

    def keep(self, key: str, ran: Ran, right: Ran | None = None) -> None:
        texts = {"out": ran.out, "err": ran.err, **({"right": right.out} if right else {})}
        self.refused.append({"key": key, **{name: text.decode("utf-8", "replace") for name, text in texts.items()}})

    def fresh_answers(self, row: str) -> None:
        """Judges each answer that lacks the word just written, on the tree it was asked of. A hint may leave out an
        entry its message names: the note holds 1,024 bytes, and items give way to the ids it cannot resolve. So the
        right answer is asked of the reference, in a new sandbox, on a copy of the tree with no store and no engine:
        nothing there can be stale. Other bytes are a stale answer."""
        for key, argv, given, ran in self.unshown:
            root = Path(tempfile.mkdtemp(prefix="fresh-", dir=self.box.root.parent))
            box = Box(root, self.places.baseline)
            try:
                repo = root / "work/repo"
                must(["cp", "-a", "--reflink=auto", str(self.repo), str(repo)])
                self.places._stripped(repo)
                deadline = time.monotonic() + 60
                right = box.tessr(repo, *argv, stdin=given)
                while waits(right) and time.monotonic() < deadline:
                    time.sleep(0.2)
                    right = box.tessr(repo, *argv, stdin=given)
                if waits(right) or right.exit != 0:
                    raise Instrument(f"{row}, {key}: the reference gives no whole answer on a fresh copy")
                if right.digest(root) == ran.digest(self.box.root):
                    self.left_out.append(key)
                else:
                    self.failures.append(f"{' '.join(argv)[:80]}: {row}, {key}: a stale answer: it lacks the word just "
                                         "written and is not the reference's on a fresh copy of the tree")
                    self.keep(key, ran, right)
            finally:
                box.close()
        self.unshown.clear()

    def git(self, *argv: str) -> None:
        self.box.git(self.repo, *argv)

    def write(self, path: str, text: str) -> None:
        with (self.repo / path).open("a", encoding="utf-8") as out:
            out.write(text)

    def retitle(self, path: str, word: str) -> None:
        """`word` put first in the title of a document's first line."""
        first, rest = (self.repo / path).read_text("utf-8").split("\n", 1)
        lead = re.match(r"# (?:[A-Z]+-\d+ (?:—|:) )?", first)
        if lead is None:
            raise Instrument(f"{path} opens with no title")
        (self.repo / path).write_text(f"{lead[0]}{word} {first[lead.end():]}\n{rest}", "utf-8")

    def warmed(self, entry: str) -> None:
        """One answer of each verb on the tree as it stands, then an engine at rest."""
        for argv, given in (*WARMING, command("brief", ["--short", entry])):
            self.ask(argv, given=given)
        self.rested(self.engine())

    def engine(self) -> int:
        pid = self.box.engine(self.repo)
        if pid is None:
            raise Instrument(f"{self.name}: no engine answers `system engine status`")
        return pid

    def refreshed(self, pid: int, begun: float, seconds: float = 120) -> float:
        """The milliseconds from `begun` until the engine last used the processor, waited for until it rests."""
        before, last = running(pid), begun
        while time.perf_counter() - max(last, begun) < REST_SECONDS and time.perf_counter() - begun < seconds:
            time.sleep(0.001)
            now = running(pid)
            if now - before > 100_000:
                last = time.perf_counter()
                before = now
        return (last - begun) * 1000

    def rested(self, pid: int, seconds: float = 120) -> float:
        """Waits until the engine uses no processor for a second; the seconds it used meanwhile."""
        begun = before = spent(pid)
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            time.sleep(1)
            after = spent(pid)
            if after - before < 0.02:
                return after - begun
            before = after
        return spent(pid) - begun


class Bench:
    def __init__(self, sides: list[Side], queries: dict[str, Any], pairs: int, changes: int, seed: int):
        self.sides, self.queries = sides, queries
        self.pairs, self.changes = pairs, changes
        self.draw = random.Random(seed)
        self.warm: dict[str, dict[str, dict[str, list[list[float | None]]]]] = {side.name: {} for side in sides}
        self.first: dict[str, dict[str, dict[str, list[float | None]]]] = {side.name: {} for side in sides}
        self.costs: dict[str, dict[str, list[float]]] = {side.name: {} for side in sides}
        self.loads: list[tuple[str, float]] = []
        self.beside: dict[str, list[float]] = {}

    def phase(self, name: str) -> None:
        self.loads.append((name, round(os.getloadavg()[0], 2)))
        print(f"{time.strftime('%H:%M:%S')} {name}, load {self.loads[-1][1]}", file=sys.stderr, flush=True)

    def loaded(self, row: str) -> None:
        """The one-minute load as a sample of `row` is taken: the table prints its range beside the row's times."""
        self.beside.setdefault(row, []).append(os.getloadavg()[0])

    def turn(self, count: int) -> list[Side]:
        return self.sides if count % 2 == 0 else self.sides[::-1]

    def cost(self, side: Side, name: str, value: float) -> None:
        self.costs[side.name].setdefault(name, []).append(value)
        self.loaded(name)

    def groups(self) -> list[tuple[str, int, list[Command]]]:
        """Every warm row's queries: the row, the query's place in it, its commands."""
        found = []
        for verb in ("find", "brief", "hint"):
            for row, held in self.queries[verb].items():
                start = ["--every-registry"] if verb == "find" and row != "forms" else []
                found += [(f"{verb}.{row}", index, [command(verb, [*start, *words])]) for index, words in enumerate(held)]
        for row, verb, start in (("find.seven", "find", ["--every-registry"]), ("brief.several", "brief", [])):
            found += [(row, index, [command(verb, [*start, *words]) for words in held])
                      for index, held in enumerate(self.queries[row])]
        return found

    def tree(self, side: Side, round_: int) -> None:
        """A tree no query was asked of, and an engine that has answered once on it."""
        side.write("README.md", f"\nJudged {round_}.\n")
        side.git("commit", "-q", "--no-verify", "-am", f"round {round_}")
        side.warmed(self.queries["change"][0][1])

    def warm_rows(self) -> None:
        """`pairs` pairs of rounds: in each, one timed and one probed. The other side of a pair runs one pair."""
        for round_ in range(2 * self.pairs):
            probe = round_ % 2 == 1
            sides = [side for side in self.sides if len(self.sides) == 1 or side.name == "candidate" or round_ < 2]
            self.phase(f"warm round {round_ + 1} of {2 * self.pairs}, {'engine' if probe else 'command'}")
            for side in sides:
                self.tree(side, round_)
            groups = self.groups()
            self.draw.shuffle(groups)
            for count, (row, index, commands) in enumerate(groups):
                self.loaded(row)
                for side in sides if count % 2 == 0 else sides[::-1]:
                    if side.name == "baseline" and (probe, commands[0][1]) in side.was_late:
                        continue
                    times = [side.ask(argv, probe, f"warm/{round_}/{row}/{index}/{at}", given=given)
                             for at, (argv, given) in enumerate(commands)]
                    held = self.warm[side.name].setdefault("engine" if probe else "command", {}).setdefault(row, [])
                    while len(held) <= index:
                        held.append([])
                    held[index].append(None if None in times else sum(times))
                    if (probe, commands[0][1]) in side.was_late:
                        side.rested(side.engine())
                        if probe:
                            self.cost(side, f"{row} with no deadline, engine, ms", side.ask(
                                WHOLE, True, given=json.loads(commands[0][1])["prompt"].encode()) or 0.0)
        for side in self.sides:
            pid = side.engine()
            side.unused += [f"{file.name}: no engine holds it" for file in side.watch.modules
                            if not native.mapped(processes(pid), file)]
            now, peak = memory(pid)
            self.cost(side, "memory, bytes", now)
            self.cost(side, "peak memory, bytes", peak)
            begun = spent(pid)
            time.sleep(5)
            self.cost(side, "processor at rest, ms a second", (spent(pid) - begun) * 200)

    def first_rows(self) -> None:
        """The first answers. Every sample is a change of its own, with a word no earlier one wrote."""
        for side in self.sides:
            side.git("reset", "-q", "--hard", side.start)
        for kind in ("edit", "edit on a dirty tree", "commit", "branch"):
            self.phase(f"first answers after: {kind}")
            lengths = [int(row) for row in self.queries["hint"] if row.isdigit()]
            rows = [("find", 0), ("brief", 0), ("hint", 2_000)] + [
                ("hint", size) for size in lengths if size != 2_000 and (kind == "edit" or size == 32_000)]
            samples = [(verb, size, number) for verb, size in rows
                       for number in range(self.changes if size in (0, 2_000) else max(4, self.changes // 2))]
            for count, (verb, size, number) in enumerate(samples):
                self.sample(kind, count, verb, size, number)

    def sample(self, kind: str, count: int, verb: str, size: int, number: int) -> None:
        """One change and the first answer after it, on each side: one in four settled, and as many timed as probed."""
        probe, settled = number % 2 == 1, number % 8 >= 6 or (size not in (0, 2_000) and number % 4 >= 2)
        held = [change for change in self.queries["change"] if verb == "find" or change[1]]
        path, entry = held[number % len(held)]
        word = f"zyx{kind[0]}{kind[-1]}{count}w"
        pool = self.queries[verb][str(size) if verb == "hint" else "one" if verb == "find" else "short"]
        every = ["--every-registry"] if verb == "find" else []
        lead = f"Does {entry} still hold, {word}? "
        asked = command(verb, {"find": [*every, word], "brief": [entry],
                               "hint": [(lead + pool[number % len(pool)][0])[:size]]}[verb])
        beside = command(verb, [*every, *pool[(number + 1) % len(pool)]])
        row = f"{verb}{f' {size}' if size else ''}, {kind}"
        for side in self.turn(count):
            side.git("checkout", "-q", "main")
            if kind == "edit on a dirty tree":
                for place, other in enumerate(self.queries["wide"][:5]):
                    side.write(other, f"\nDirty {count} {place}.\n")
            if kind == "branch":
                side.git("checkout", "-q", "-B", "other")
                for other in {*self.queries["wide"], path}:
                    side.write(other, f"\nBranched {word}.\n")
                if verb == "hint":
                    side.retitle(path, word)
                side.git("commit", "-q", "--no-verify", "-am", word)
                side.git("checkout", "-q", "main")
            side.warmed(self.queries["change"][0][1])
            pid = side.engine()
            counted = kind == "edit" and not probe and not settled and verb != "hint"
            before = spent(pid) if counted else 0.0
            if kind == "branch":
                side.git("checkout", "-q", "other")
            else:
                side.write(path, f"\nJudged {word}.\n")
                if verb == "hint":
                    side.retitle(path, word)
                if kind == "commit":
                    side.git("commit", "-q", "--no-verify", "-am", word)
            self.loaded(row)
            into = self.first[side.name].setdefault(row, {})
            if settled:
                into.setdefault("refresh", []).append(side.refreshed(pid, time.perf_counter()))
            unit = "engine" if probe else "command"
            late = side.late.get("first", 0)
            into.setdefault(f"{unit} settled" if settled else unit, []).append(side.ask(
                asked[0], probe, f"first/{kind}/{count}", word, given=asked[1]))
            into.setdefault("late", []).append(float(side.late.get("first", 0) - late))
            into.setdefault(f"{unit} beside", []).append(side.ask(
                beside[0], probe, f"beside/{kind}/{count}", given=beside[1]))
            if counted:
                side.rested(pid)
                self.cost(side, "processor an edit costs the engine, ms", (spent(pid) - before) * 1000)
            side.fresh_answers(row)
            side.git("reset", "-q", "--hard")

    def guards(self) -> None:
        self.phase("costs beside the answers")
        asked = {"find": command("find", ["--every-registry", *self.queries["find"]["one"][0]]),
                 "brief": command("brief", self.queries["brief"]["longest"][0]),
                 "hint": command("hint", self.queries["hint"]["prompt"][0])}
        path = self.queries["change"][0][0]
        for count in range(self.changes):
            for side in self.turn(count):
                side.git("checkout", "-q", "main")
                for verb, (argv, given) in asked.items():
                    side.box.stop(side.repo)
                    self.cost(side, f"cold {verb}, store kept, ms", side.ask(
                        argv, key=f"cold/{verb}/{count}", given=given) or 0.0)
                side.rested(side.engine())
                side.write(path, f"\nChecked zyxc{count}.\n")
                self.cost(side, "check --changed after an edit, ms", side.ask(
                    ["check", "--changed"], key=f"changed/{count}") or 0.0)
                side.git("reset", "-q", "--hard")
                for argv in (["check"], ["resolve", self.queries["change"][0][1]], ["status"]):
                    self.cost(side, f"{argv[0]}, ms", side.ask(argv, key=None if argv == ["status"]
                                                               else f"{argv[0]}/{count}") or 0.0)
        for side in self.sides:
            side.box.tessr(side.repo, "setup", "hooks")
        for count in range(self.changes):
            for side in self.turn(count):
                side.write(path, f"\nCommitted zyxh{count}.\n")
                side.git("add", path)
                self.cost(side, "commit through the hook, ms", side.ask(
                    ["commit"], command=["git", "commit", "-q", "-m", f"hooked {count}"]) or 0.0)
        for side in self.sides:
            self.cost(side, "store at the end, bytes", weight(side.repo / ".git", *(
                side.box.root / name for name in ("home", "cache", "tmp"))))

    def fresh(self, runs: int = 3) -> None:
        self.phase("a clone with no store")
        for count in range(runs):
            for side in self.turn(count):
                side.box.stop(side.repo)
                for name in ("home/.cache", "cache", "tmp"):
                    shutil.rmtree(side.box.root / name, ignore_errors=True)
                    (side.box.root / name).mkdir(parents=True)
                side.repo = side.places.place(side.repo_name, side.box)
                kept = [side.repo / ".git", *(side.box.root / name for name in ("home", "cache", "tmp"))]
                before = weight(*kept)
                self.cost(side, "first find, no store, ms", side.ask(
                    ["find", "--every-registry", "ledger"], key=f"fresh/{count}") or 0.0)
                pid = side.engine()
                side.ask(["brief", self.queries["change"][0][1]], key=f"fresh/brief/{count}")
                side.rested(pid)
                self.cost(side, "processor of the first build, ms", spent(pid) * 1000)
                self.cost(side, "store of a new clone, bytes", weight(*kept) - before)
        for side in self.sides:
            self.cost(side, "late hints after a stop", side.late.get("cold", 0))

    def sweep(self, held: Any) -> None:
        """Every address, and words of every stratum, once each on one warm tree, asked again where over the target."""
        addresses = sorted({*(entry for ids in held.ids.values() for entry in ids), *(each for _, each in held.sections)})
        words = self.draw.sample(held.common + held.middle + held.rare, 400)
        side = self.sides[-1]
        asked = [["brief", address] for address in addresses] + [["find", "--every-registry", word] for word in words]
        for probe, unit, target in ((False, "command", COMMAND_MS), (True, "engine", ENGINE_MS)):
            self.phase(f"sweep of {len(asked)} commands, {unit}")
            self.tree(side, 100 + probe)
            failed = len(side.failures)
            self.loaded("find.sweep")
            self.loaded("brief.sweep")
            times = {tuple(argv): [side.ask(argv, probe)] for argv in asked}
            # An address the text names and the tree does not declare is refused, by either build: no row is its.
            refused = {line.split(": exit ")[0] for line in side.failures[failed:]}
            del side.failures[failed:]
            times = {argv: held for argv, held in times.items() if " ".join(argv)[:80] not in refused}
            for again in range(3):
                late = [argv for argv, values in times.items() if None not in values
                        and statistics.median(values) > target]
                if not late or len(late) > 200:
                    break
                self.tree(side, 110 + 10 * probe + again)
                for argv in late:
                    times[argv].append(side.ask(argv, probe))
            for verb in ("find", "brief"):
                self.warm[side.name].setdefault(unit, {})[f"{verb}.sweep"] = [
                    values for argv, values in times.items() if argv[0] == verb]


def recorded(key: str) -> str:
    """The name in `answers/hint-bench.tsv` of a warm hint's answer, `warm/<round>/hint.<row>/<index>/0`; "" for another."""
    parts = key.split("/")
    if parts[0] != "warm" or not parts[2].startswith("hint."):
        return ""
    return f"hint-bench-{parts[2].removeprefix('hint.')}/{int(parts[3]):03}/hook"


def told(values: list[float | None]) -> tuple[float, float] | None:
    """The median and the worst; None when one is unread."""
    return None if not values or None in values else (statistics.median(values), max(values))


def per_query(rows: list[list[float | None]]) -> list[float | None]:
    return [None if None in values else statistics.median(values) for values in rows if values]


def shown(value: tuple[float, float] | None) -> str:
    return "unread".rjust(21) if value is None else f"{value[0]:10.2f} {value[1]:10.2f}"


def tables(bench: Bench) -> None:
    def load(row: str) -> str:
        held = bench.beside[row]
        return f"load {min(held):.1f} to {max(held):.1f}"

    for side in bench.sides:
        name = side.name
        print(f"\n{name}: ms, the median query and the worst\n{'warm':26}{'command':>21} {'engine':>21}  queries")
        for row in sorted(bench.warm[name].get("command", {}), key=lambda row: [
                int(part) if part.isdigit() else 0 for part in row.split(".")] + [row]):
            command, engine = (per_query(bench.warm[name].get(unit, {}).get(row, [])) for unit in ("command", "engine"))
            print(f"{row:26}{shown(told(command))} {shown(told(engine))}  {len(command):7}  {load(row)}")
        for title, first, second, last in (("first answer after", "command", "engine", "then warm: command, engine"),
                                           ("settled, then asked", "command settled", "engine settled", "refresh")):
            print(f"{title:34}{'command':>21} {'engine':>21}  {last}")
            for row, units in bench.first[name].items():
                more = ("command beside", "engine beside") if first == "command" else ("refresh",)
                print(f"{row:34}" + " ".join(shown(told(units.get(unit, []))) for unit in (first, second, *more))
                      + f"  {load(row)}"
                      + (f", {sum(units['late']):.0f} of {len(units['late'])} late" if any(units["late"]) else ""))
        print(f"answers right to lack the word just written: {len(side.left_out)}")
        print(f"late hints: {side.late or 'none'}; compiled files in the build: {len(side.watch.files)}")
        print(f"{'cost':44}{'median':>14}{'least':>14}{'most':>14}  runs")
        for row, values in bench.costs[name].items():
            print(f"{row:44}{statistics.median(values):14.1f}{min(values):14.1f}{max(values):14.1f}  {len(values):4}  {load(row)}")


def judged(bench: Bench) -> bool:
    """The verdict's lines on the candidate, each `held` or `MISSED`; True when every one holds."""
    good = True

    def line(held: bool, text: str) -> None:
        nonlocal good
        good &= held
        print(f"{'held' if held else 'MISSED':7}{text}")

    print("\nverdict")
    for unit, target in (("command", COMMAND_MS), ("engine", ENGINE_MS)):
        for row, held in bench.warm["candidate"][unit].items():
            several = len(bench.queries.get(row, [[0]])[0]) if row in ("find.seven", "brief.several") else 1
            value = told(per_query(held))
            line(value is not None and value[1] <= target * several,
                 f"{unit}, {row}: {shown(value).strip()} ms within {target * several:g}")
    for row, units in bench.first["candidate"].items():
        refresh = told(units.get("refresh", []))
        for unit, target in (("command", COMMAND_MS), ("engine", ENGINE_MS)):
            beside = told(units.get(f"{unit} beside", []))
            for name, kind, more in (("first", unit, refresh), ("settled", f"{unit} settled", (0.0, 0.0))):
                value = told(units.get(kind, []))
                line(value is not None and beside is not None and more is not None
                     and value[0] <= beside[0] * MARGIN + more[0]
                     and value[1] <= target + more[1],
                     f"{unit}, {name} {row}: {shown(value).strip()} beside {shown(beside).strip()} ms"
                     + (f", refresh {shown(refresh).strip()} ms" if name == "first" else ""))
    for row, values in bench.costs["candidate"].items():
        if row.endswith("with no deadline, engine, ms"):
            continue
        ours, theirs = statistics.median(values), statistics.median(bench.costs["baseline"][row])
        allowed = theirs * SIZE_MARGIN if "bytes" in row else max(theirs * MARGIN, theirs + SMALL_MS)
        line(ours <= allowed, f"{row}: {ours:.1f} against {theirs:.1f}")
    candidate = bench.sides[-1]
    if candidate.watch.files:
        line(not candidate.unused, f"compiled part: {len(candidate.unused)} fell back to Python"
             + (f", {candidate.unused[0]} first" if candidate.unused else ""))
    late = {phase: count for phase, count in candidate.late.items() if phase in ("warm", "first", "beside")}
    line(not late, f"late hints: {late or 'none'}")
    hints = {key: digest for key, digest in candidate.answers.items() if recorded(key) in candidate.expected}
    judged_ = {key: digest for key, digest in hints.items() if candidate.expected[recorded(key)][1] == JUDGED}
    wrong = [key for key, digest in judged_.items() if candidate.expected[recorded(key)][0] != digest]
    line(not wrong and bool(judged_ or not candidate.expected),
         f"{len(judged_) - len(wrong)} of {len(judged_)} warm hints are the recorded ones, {len(hints) - len(judged_)} "
         "not judged")
    both = bench.sides[0].answers.keys() & bench.sides[1].answers.keys()
    both = {key for key in both if recorded(key) not in candidate.expected}
    unlike = [key for key in both if bench.sides[0].answers[key] != bench.sides[1].answers[key]]
    line(bool(both) and not unlike, f"{len(both) - len(unlike)} of {len(both)} answers are the baseline's")
    return good


def idle(noisy: bool) -> dict[str, Any]:
    deadline = time.monotonic() + 900
    while True:
        load, used = os.getloadavg()[0], others()
        if load < 1 and used < 0.05:
            return {"quiet": True, "load": load, "others": round(used, 3)}
        if noisy:
            return {"quiet": False, "load": load, "others": round(used, 3)}
        if time.monotonic() > deadline:
            raise Instrument(f"the machine is not idle: load {load:.2f}, other processes at {used:.0%} of a processor")
        time.sleep(10)


def machine() -> dict[str, str]:
    cpu = re.search(r"model name\s*: (.*)", Path("/proc/cpuinfo").read_text())
    return {"processor": cpu[1] if cpu else "unknown", "processors": str(os.cpu_count()), "kernel": platform.release(),
            "python": platform.python_version(), "git": must(["git", "--version"]).strip()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate")
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--changes", type=int, default=8)
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--noisy", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--source", type=Path, default=HERE)
    parser.add_argument("--seal", type=Path)
    parser.add_argument("--sha256", default="")
    args = parser.parse_args()
    if args.record and (args.candidate or args.seal):
        parser.error("--record takes the baseline alone")
    where = lab(args.lab)
    private = Path(tempfile.mkdtemp(prefix="opened-", dir=where)) if args.seal else None
    root = Path(tempfile.mkdtemp(prefix="bench-", dir=where))
    sides: list[Side] = []
    keep: Callable[[], None] | None = None
    try:
        source = unsealed(args.seal, args.sha256, private) if private else args.source.resolve()
        queries = plain(json.loads((source / "bench.json").read_text("utf-8")))
        prose = Prose(source / "fixtures")
        for row, held in queries["hint"].items():
            queries["hint"][row] = [[prose.text(words[0])] for words in held]
        tools = compiled(where)
        baseline = install(where, BASELINE)
        places = Places(private or where, source / "fixtures", baseline)
        builds = [("baseline", baseline)] + ([("candidate", install(where, args.candidate))] if args.candidate else [])
        places.template(queries["repo"])
        rows = [line.split("\t") for line in (source / "answers/hint-bench.tsv").read_text("utf-8").splitlines()]
        answers = {row[0]: (row[3], row[4]) for row in rows if row[0].endswith("/hook")}
        before = idle(args.noisy)
        for name, binaries in builds:
            sides.append(Side(name, binaries, places, queries["repo"], root, tools))
            sides[-1].expected = answers
        floor = [sides[0].ask(["true"], command=["true"]) for _ in range(30)]
        bench = Bench(sides, queries, args.pairs, args.changes, seed=20261222)
        runs = where / "runs"
        runs.mkdir(exist_ok=True)
        kept = runs / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.json"

        def kept_so_far() -> None:
            """The samples so far, whatever the run ends with."""
            kept.write_text(json.dumps({
                "baseline": BASELINE, "candidate": args.candidate, "sealed": bool(private), "before": before,
                "loads": bench.loads, "row_loads": bench.beside, "warm": bench.warm, "first": bench.first,
                "costs": bench.costs, "late": {side.name: side.late for side in sides},
                "refused": {side.name: len(side.refused) if private else side.refused for side in sides}}) + "\n", "utf-8")

        keep = kept_so_far
        steps: list[Callable[[], None]] = [bench.warm_rows, bench.first_rows, bench.guards, bench.fresh]
        if args.sweep:
            steps.insert(1, lambda: bench.sweep(corpus(queries["repo"], source / "fixtures")))
        for step in steps:
            step()
            kept_so_far()
        after = {"load": os.getloadavg()[0], "others": round(others(), 3)}
        tables(bench)
        print(f"\nthe instrument's own floor, a command that does nothing: {statistics.median(floor):.2f} ms"
              f"\nmachine: {machine()}\nbefore: {before}; after: {after}")
        failures = [f"{side.name}: {failure}" for side in sides for failure in side.failures]
        for failure in failures[:1 if private else 20]:
            print(f"FAILED {'an answer of the seal' if private else failure}")
        record = {"baseline": BASELINE, "references": references(source), "late": {side.name: side.late for side in sides}, "candidate": args.candidate, "machine": machine(), "before": before,
                  "after": after, "loads": bench.loads, "row_loads": bench.beside, "floor_ms": floor, "pairs": args.pairs, "changes": args.changes,
                  "warm": bench.warm, "first": bench.first, "costs": bench.costs,
                  "left_out": {side.name: len(side.left_out) for side in sides}, "failures": len(failures)}
        out = HERE / "baseline.json" if args.record else args.out
        if out is not None and not failures:
            out.write_text(json.dumps(record, indent=None, separators=(",", ":")) + "\n", "utf-8")
        held = judged(bench) if args.candidate else True
        if args.candidate and not before["quiet"]:
            print("no verdict: the machine was not idle")
            return 2
        return 0 if held and not failures else 1
    except (Instrument, OSError, subprocess.SubprocessError) as error:
        print(f"no verdict: {type(error).__name__ if private else error}", file=sys.stderr)
        return 2
    finally:
        if keep is not None:
            keep()
            print(f"the samples are kept in {kept}", file=sys.stderr)
        for side in sides:
            side.box.close()
        for left in (root, private):
            if left is not None:
                shutil.rmtree(left, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
