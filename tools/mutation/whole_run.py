"""Runs the drawn mutants, in private copies, over the tests that reach them; resumable after any kill.

usage: python3 tools/mutation/whole_run.py --mutants mutants.jsonl --map map.sqlite --out results.jsonl
              --copies COPY [COPY ...] [--scratch DIR] [--hours 14] [--until 23] [--only FILE|ID,...] [--budget S]
              [--fresh] [--no-second]

Each COPY is a detached worktree of the commit the map was made on, that nobody else uses: one worker each. Start it
with nohup. Watch it with `whole_report.py --watch`. Stop it with `touch <results>.stop` (each worker ends its
mutant first) or by killing it: a row is one whole line, written once the mutant is done, and the next start restores
the copies and goes on with what has no row. A start may bring another map, a larger one say: what was killed stays
killed, and what survived or was not reached is seen again over the tests the new map adds. `--hours` counts the hours the workers have run, over all starts.

How a mutant is run. A worker keeps one pytest process that has collected the suite (`whole_worker.py`), and forks it
for each mutant: 0.1 s in place of the start and the collection of a pytest. The fork, and every process it starts, run
the mutant; whole_worker.py says why that is sound, and which mutants (outside any function, or in a function that ran
at import) get a fresh pytest instead. A file is planted with a time of its own and with its own bytecode, compiled
here, beside it: no stale bytecode can be read, and no process compiles it again. A mutant gets a limit on each test
(6 s and 10 times its seconds), 4 GiB of private memory a process, 4 GiB resident and 400 processes in all; every process it
leaves is a child of the worker's pytest, and is killed there.

The order of its tests: those that killed a neighbour in the same function; then by seconds, a test counting for more
when its file is the module's own, when it names the function, and for less when a sibling of it was taken already.

First pass: the most telling mutant of each statement, then the others; file by file, the files whose fault loses data or passes a wrong citation first: a mutant's tests up to a
budget in seconds of tests. The budget is set again at every function from what is left of `--hours`, between 3 and 60
s, so that the pass ends over all files. A fallback (`after`) runs only when none of what it waits for was killed.

Second pass, until `--until` hours or `--ends`: what the first left open, the files whose fault loses data, a number or a
citation first (HARM), a fallback after the others. Two acts, and the cheaper takes the next turn:
- a mutant alone, over every reaching test that it has not met alone, the cheapest mutant first. This alone writes
  `survived`. Before it does, the ten most telling tests run twice more: a mutant that opens a race is red only often;
- a turn of a group, which only finds kills fast: up to 24 mutants, each in a function of its own, planted together, over
  90 s of the tests that most of them have still to meet. A red test is run on halves, then alone on the mutant
  found, and that last run is the kill. What is green says little of each, since one mutant can stop another's line
  from running: it is noted `beside`, and never counts as met. A group's turn comes when its last kills cost fewer
  seconds each than the cheapest mutant alone would.
A test red in a group and green alone goes to no group again: the mutants must meet it alone.

What a kill is worth. The first time a test kills in a function after others were green, it is run a second time on the
mutant; the first time it kills at all (for a test that reads the repository: in this file), it is run on the same file
with only a comment added at its end. A test red there is `banned` for the rest, and the mutant goes on without it.

Verdicts, one JSON row each. `reach` is always the tests that the map gives, the dropped ones too, and `met` those the
mutant was green under, alone.
- `killed` (`by`, `when`, `said`);
- `timeout`: a test passed its limit, and its control was green. Often a loop, but a machine under load can do it too:
  read them apart from the kills;
- `survived`: every reaching test met, alone;
- `together`: every reaching test met, but some of them (`company`) only in a group: a kill may hide there;
- `budget`: some reaching test not met, for want of time, or because the test was dropped (banned, or red once and green
  once): such a mutant is never settled. `cost`: the seconds of the tests run;
- `unreached`; `unmapped` (no test of a map made before the suite had ended reaches it: judged again with the next map);
  `later` (its cheapest test takes over 20 s: none was run in the first pass);
- `implied` (a fallback, and one it waits for was killed); `unsound` (could not be judged: `said`).
`ran` and `beside` hold numbers of tests in the map `map`, whose names are in `<results>.maps/<map>.json`. `wall` and
`cpu` are the seconds the mutant took, its controls included. A later row of the same id replaces an earlier one, but
the tests met add up. A row of `"pass": 2` with the key `together` was written by a second pass that credited a group's
green to each mutant: it is read as `budget`, and its tests as not met.

What the verdicts do not say. A test that skips counts as met. The tests marked `slow`, and the 11 that failed when the
coverage was measured, are not in the map: a mutant that only they would kill is `survived` or `unreached`.

`slot` is a command of the machine the campaign ran on: `slot --mutation CMD` runs CMD while it holds one of the few
file locks that share the processors among the workers, and waits for one first; elsewhere, a script `slot` on the
PATH that drops its first argument and runs the rest does as well. WHOLE_LANE names another first argument.
"""

from __future__ import annotations

import argparse
import calendar
import collections
import fcntl
import hashlib
import heapq
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from importlib._bootstrap_external import _code_to_timestamp_pyc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from whole_draw import TELLING
from whole_map import Map

HARM = ("registries/", "recovery/", "citations/", "migrations/")
HERE = Path(__file__).resolve().parent
LANE = os.environ.get("WHOLE_LANE", "--mutation")
SLOT_SECONDS = 1800
DEAR = 20
TOGETHER = 24
CHUNK_SECONDS = 90
AGAIN_SECONDS = 5
TEXTUAL = ("tests/system/", "tests/harness/", "tests/measure/")


class Ended(Exception):
    """The campaign was asked to stop."""


def in_scope(mutant: dict, scope: list[str]) -> bool:
    """`scope`: starts of a path, or `<file>:<expression>`, the functions of that file whose name the expression finds."""
    for each in scope:
        name, _, functions = each.partition(":")
        if mutant["file"].startswith(name) and (not functions or re.search(functions, mutant["function"])):
            return True
    return False


def rounds(mutants: list[dict]) -> list[list[dict]]:
    """The most telling mutant of each statement, then all the others and the fallbacks."""
    best: dict[tuple, dict] = {}
    for m in mutants:
        if not m["after"]:
            key = m["file"], tuple(m["stmt"])
            if key not in best or TELLING.index(m["kind"]) < TELLING.index(best[key]["kind"]):
                best[key] = m
    first = {m["id"] for m in best.values()}
    return [[m for m in mutants if m["id"] in first], [m for m in mutants if m["id"] not in first]]


def moment(text: str) -> float:
    """`<year>-<month>-<day>T<hour>:<minute>`, UTC, in seconds; no text is never."""
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M")) if text else float("inf")


def limit(seconds: float, patient: bool = False) -> float:
    return round(6 + 10 * seconds + (60 + 10 * seconds if patient else 0), 1)


class Copy:
    """A private copy of the tree: what is planted in it, and its bytecode."""

    def __init__(self, tree: Path):
        self.tree, self.source = tree.resolve(), tree.resolve() / "src/tessr"
        for command in (["checkout", "-q", "--", "."], ["clean", "-fdxq", "src"]):
            subprocess.run(["git", "-C", str(self.tree), *command], check=True)
        subprocess.run([sys.executable, "-m", "compileall", "-q", str(self.source)], check=True)
        self.stamp = int(time.time()) - 100_000_000
        self.kept: dict[str, tuple] = {}

    def plant(self, mutants: list[dict], neutral: str | None = None) -> list[dict]:
        """Writes the mutants' files; what the worker must know of each. With `neutral`, that file and a comment."""
        by = collections.defaultdict(list)
        for mutant in mutants:
            by[mutant["file"]].append(mutant)
        if neutral:
            by[neutral] = []
        plants = []
        for name, edits in by.items():
            path = self.source / name
            compiled = Path(importlib.util.cache_from_source(str(path)))
            self.kept[name] = path, path.read_bytes(), path.stat(), compiled, compiled.read_bytes()
            data = self.kept[name][1]
            for edit in sorted(edits, key=lambda edit: -edit["start"]):
                assert data[edit["start"]:edit["end"]].decode() == edit["old"], edit["id"]
                data = data[:edit["start"]] + edit["new"].encode() + data[edit["end"]:]
            if not edits:
                data += b"# a comment\n"
            code = compile(data, str(path), "exec", dont_inherit=True)
            self.stamp += 1
            path.write_bytes(data)
            os.utime(path, (self.stamp, self.stamp))
            compiled.write_bytes(_code_to_timestamp_pyc(code, self.stamp, len(data)))
            plants.append({"file": name, "code": str(compiled),
                           "functions": sorted({tuple(edit["outer"]) for edit in edits if edit["outer"]})})
        return plants

    def restore(self) -> None:
        for path, data, stat, compiled, code in self.kept.values():
            path.write_bytes(data)
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            compiled.write_bytes(code)
        self.kept.clear()


class Worker:
    """One copy and its collected pytest, which runs the jobs; it holds one of the machine's slots."""

    def __init__(self, tree: Path, scratch: Path, suite: list[str]):
        self.suite = suite
        self.lock = open(f"{tree.resolve()}.lock", "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)  # an earlier run's pytest ends its last job first
        self.copy, self.scratch = Copy(tree), scratch / tree.name
        shutil.rmtree(self.scratch, ignore_errors=True)
        self.scratch.mkdir(parents=True)
        self.process = self.slot = None
        self.number = self.failures = 0
        self.cpu = self.waited = 0.0
        self.ran: set[tuple[str, int]] = set()
        self.items: set[str] = set()

    def ready(self) -> None:
        self.hold()
        if self.process is None:
            self.start()

    def hold(self) -> None:
        """Takes a slot, and lets it go for a moment every half hour, so that another long run gets its turn."""
        if self.slot is not None and time.time() - self.since > SLOT_SECONDS:
            self.free()
            time.sleep(3)
        if self.slot is None:
            asked = time.time()
            self.slot = subprocess.Popen(["slot", LANE, "sh", "-c", "echo held; exec cat"], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE)
            self.slot.stdout.readline()
            self.since = time.time()
            self.waited += self.since - asked

    def free(self) -> None:
        if self.slot is not None:
            self.slot.stdin.close()
            self.slot.wait()
            self.slot = None

    def start(self) -> None:
        self.hold()
        jobs, self.jobs = os.pipe()
        self.answers, answers = os.pipe()
        env = {name: value for name, value in os.environ.items() if not name.startswith(("MUTCOV", "WHOLE", "PROOF"))}
        env |= {"WHOLE_SRC": f"{self.copy.source}/", "WHOLE_IN": str(jobs), "WHOLE_OUT": str(answers),
                "PYTHONPATH": str(HERE)}
        self.log = open(self.scratch / "pytest.log", "ab")
        self.process = subprocess.Popen(
            ["nice", "-n", "10", sys.executable, "-m", "pytest", "-q", "-m", "not slow", "-p", "no:cacheprovider",
             "-p", "whole_worker", f"--basetemp={self.scratch}/server", *self.suite], cwd=self.copy.tree, env=env,
            stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log, start_new_session=True,
            pass_fds=(jobs, answers, self.lock.fileno()))
        os.close(jobs)
        os.close(answers)
        self.reader = os.fdopen(self.answers, "rb")
        ready = self.answer()
        if ready is None or ready["errors"]:
            raise RuntimeError(f"the suite does not collect: see {self.scratch}/pytest.log")
        self.ran = {(name, line) for name, line in ready["ran"]}
        self.items = set(ready["ready"])

    def answer(self) -> dict | None:
        line = self.reader.readline()
        return json.loads(line) if line else None

    def end(self) -> None:
        if self.process is not None:
            os.close(self.jobs)
            self.reader.close()
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait()
            self.log.close()
            self.process = None

    def fresh(self, mutants: list[dict]) -> bool:
        return any(m["outer"] is None or (m["file"], m["outer"][1]) in self.ran for m in mutants)

    def run(self, mutants: list[dict], tests: list[str], seconds, neutral: str | None = None,
            fresh: bool = False, patient: bool = False) -> dict:
        """The tests on the copy with the mutants planted, until the first red one."""
        for _ in range(2):
            self.ready()
            fresh = fresh or self.fresh(mutants)
            self.number += 1
            base = self.scratch / f"t{self.number}"
            begun, cost = time.time(), sum(map(seconds, tests))
            try:
                plants = self.copy.plant(mutants, neutral)
                job = {"tests": tests, "limits": [limit(seconds(test), patient) for test in tests], "base": str(base),
                       "first": 90 if fresh else 8, "plants": plants, "fresh": fresh,
                       "enough": 1e9 if patient else 2 * cost + (45 if fresh else 15)}
                os.write(self.jobs, (json.dumps(job) + "\n").encode())
                answer = self.answer()
            except BrokenPipeError:
                answer = None
            finally:
                self.copy.restore()
                subprocess.Popen(["rm", "-rf", str(base)], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait()
            if answer is not None and answer["verdict"] == "unsound" and not fresh:
                fresh = True  # the fork cannot take this mutant: a pytest that imports it from the disk can
                continue
            if answer is not None:
                self.cpu += answer.get("cpu", 0)
                return answer | {"fresh": fresh, "wall": round(time.time() - begun, 2)}
            self.end()
        return {"verdict": "unsound", "said": "the collected pytest ended twice on this mutant", "met": 0, "times": [],
                "fresh": fresh, "wall": 0.0}


class Campaign:
    def __init__(self, args):
        self.args, self.map = args, Map(args.map)
        self.stamp = hashlib.sha1("\n".join(self.map.nodes).encode()).hexdigest()[:8]
        self.at = {node: at for at, node in enumerate(self.map.nodes)}
        self.mutants = [json.loads(line) for line in args.mutants.read_text("utf-8").splitlines()]
        leading = [name for name in args.lead.split(",") if name]
        self.mutants.sort(key=lambda m: next((at for at, name in enumerate(leading) if m["file"].startswith(name)),
                                             len(leading)))
        if args.scope:
            self.mutants = [m for m in self.mutants if in_scope(m, args.scope.split())]
        self.ends = moment(args.first_ends)
        if args.only:
            wanted = set(args.only.split(","))
            self.mutants = [m for m in self.mutants if m["file"] in wanted or m["id"] in wanted]
        self.lock = threading.RLock()
        self.seconds = dict(self.map.seconds)
        self.verdict: dict[str, dict] = {}
        self.ran: dict[str, int] = collections.defaultdict(int)
        self.beside: dict[str, int] = collections.defaultdict(int)
        self.near: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
        self.killers: collections.Counter = collections.Counter()
        self.trusted: set[tuple[str, str]] = set()
        self.banned: set[str] = set(self.map.failed)
        self.flaky: collections.Counter = collections.Counter()
        self.spent = 0.0
        self.walls = {"killed": [60.0, 20], "budget": [60.0, 10]}
        self.texts: dict[str, str] = {}
        self.named: dict[tuple[str, str], bool] = {}
        self.numbers: dict[str, list[int | None]] = {}
        self.early: set[tuple[str, int]] = set()
        self.dropped = 0
        self.singles: list[tuple] = []
        self.crowds: list[tuple] = []
        self.busy: set[str] = set()
        self.lost: set[tuple[str, str]] = set()
        self.hunt = [60.0, 3.0]
        self.resume()

    # ------------------------------------------------------------------------------------------------------- the rows

    def resume(self) -> None:
        known = {m["id"]: m for m in self.mutants}
        kept = Path(f"{self.args.out}.maps")
        kept.mkdir(parents=True, exist_ok=True)
        (kept / f"{self.stamp}.json").write_text(json.dumps(self.map.nodes), "utf-8")
        for path in kept.glob("*.json"):  # the numbers of a row are those of the map it was made with
            self.numbers[path.stem] = [self.at.get(node) for node in json.loads(path.read_text("utf-8"))]
        if not self.args.out.exists():
            return
        data = self.args.out.read_bytes()
        if data and not data.endswith(b"\n"):
            with self.args.out.open("ab") as out:
                out.write(b"\n")
        for line in data.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            self.spent += row.get("wall", 0)
            if "banned" in row:
                self.banned.add(row["banned"])
            elif "trusted" in row:
                self.trusted.add((row["trusted"], row["in"]))
            elif row.get("id") in known and row["verdict"] != "implied":  # it costs nothing to say again
                self.noted(known[row["id"]], row)

    @staticmethod
    def credulous(row: dict) -> bool:
        """A row of the second pass as it was first written: what a group met was credited to each of its mutants."""
        return row.get("pass") == 2 and ("together" in row or row["verdict"] == "survived" and "ran" not in row)

    def noted(self, mutant: dict, row: dict) -> None:
        numbers = self.numbers.get(row.get("map"), [])
        if row["verdict"] in ("unmapped", "unreached", "survived", "together") and row.get("map") != self.stamp:
            if row["verdict"] in ("unmapped", "unreached"):
                return  # another map may know a test for it
            row = row | {"verdict": "budget"}
        if self.credulous(row):
            row = {key: value for key, value in row.items() if key != "ran"} | {"verdict": "budget"}
        for name, bits in (("ran", self.ran), ("beside", self.beside)):
            for at in row.get(name, ()):
                if at < len(numbers) and numbers[at] is not None:
                    bits[row["id"]] |= 1 << numbers[at]
        if row["verdict"] == "survived" and self.reach(mutant) & ~self.ran[row["id"]]:
            row = row | {"verdict": "budget"}  # a test of its reach was dropped, and the row did not say so
        self.verdict[row["id"]] = row
        if row["verdict"] == "killed" and row.get("by") in self.at:
            self.near[self.place(mutant)][row["by"]] += 1
            self.killers[row["by"]] += 1

    def write(self, row: dict, mutant: dict | None = None) -> None:
        with self.lock:
            if mutant is not None:
                row = {key: mutant[key] for key in ("id", "file", "line", "function", "kind")} | {
                    "old": mutant["old"][:160], "new": mutant["new"][:160]} | row
                self.noted(mutant, row)
            self.spent += row.get("wall", 0)
            with self.args.out.open("a", encoding="utf-8") as out:
                out.write(json.dumps(row | {"at": time.strftime("%d %H:%M:%S", time.gmtime())}, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------------------------------------------ which tests

    @staticmethod
    def place(mutant: dict) -> tuple:
        return mutant["file"], mutant["function"]

    def cost(self, test: str) -> float:
        return self.seconds.get(test, 1.0)

    def reach(self, mutant: dict) -> int:
        """The tests that run the mutated lines; those of the statement when the interpreter names none of the lines."""
        found = 0
        for line in range(mutant["line"], mutant["last"] + 1):
            found |= self.map.bits(mutant["file"], line)
        if not found:
            for line in range(mutant["stmt"][0], mutant["stmt"][1] + 1):
                found |= self.map.bits(mutant["file"], line)
        return found

    def names(self, test: str, word: str) -> bool:
        path = test.partition("::")[0]
        if (path, word) not in self.named:
            if path not in self.texts:
                self.texts[path] = (self.args.copies[0] / path).read_text("utf-8")
            self.named[path, word] = word in self.texts[path]
        return self.named[path, word]

    def ordered(self, mutant: dict, tests: list[str]) -> list[str]:
        domain, _, name = mutant["file"].partition("/")
        own, word = f"tests/{domain}/test_{Path(name).stem}", mutant["function"].rpartition(".")[2]
        near, ranks, among = self.near[self.place(mutant)], [], set(tests)
        for test in tests:
            weight = 1 + 3 * test.startswith(own) + 4 * bool(word and self.names(test, word))
            weight += min(3, self.killers[test] / 5)
            ranks.append(((self.cost(test) + 0.1) / weight, test))
        ranks.sort()
        siblings, files, again = collections.Counter(), collections.Counter(), []
        for value, test in ranks:
            path, _, rest = test.partition("::")
            base = path + rest.partition("[")[0]
            again.append((value * (1 + 2 * siblings[base] + 0.3 * files[path]), test))
            siblings[base] += 1
            files[path] += 1
        again.sort()
        first = [test for test, _ in sorted(near.items(), key=lambda each: self.cost(each[0]) / each[1])
                 if test in among][:6]
        return first + [test for _, test in again if test not in first]

    def budget(self) -> float:
        """The seconds of tests a survivor may cost, so that what is left of the first pass fits in its hours."""
        if self.args.budget:
            return self.args.budget
        with self.lock:
            left = sum(1 for m in self.mutants if m["id"] not in self.verdict and not m["after"]) or 1
            time_left = max(0.0, min(self.args.hours * 3600 * len(self.args.copies) - self.spent,
                                     (self.ends - time.time()) * len(self.args.copies)))
            killed, survived = self.walls["killed"], self.walls["budget"]
            share = survived[1] / (survived[1] + killed[1])
            each = time_left / left - (1 - share) * killed[0] / killed[1]
        return max(3.0, min(60.0, 0.8 * each / share))

    # ----------------------------------------------------------------------------------------------------- one mutant

    def credible(self, worker: Worker, mutant: dict, answer: dict, new_here: bool) -> bool:
        """Whether the red or endless test says something of the mutant."""
        test = answer["by"]
        if answer.get("when") in ("import", "collect") or test not in self.at:
            return True
        if new_here and answer["met"] > 1 and answer["verdict"] == "killed":
            if worker.run([mutant], [test], self.cost, fresh=answer["fresh"])["verdict"] == "survived":
                self.flaky[test] += 1
                if self.flaky[test] >= 2:
                    self.ban(test, "red once and green once on a mutant, twice")
                return False
        if answer["verdict"] == "timeout":  # a machine under load, or a fixture whose time nobody charged it with
            control = worker.run([], [test], self.cost, neutral=mutant["file"], patient=True)
            if control["verdict"] == "survived" and control["times"][0] > limit(self.cost(test)) / 4:
                self.learn([test] * 4, {"times": control["times"] * 4})
                again = worker.run([mutant], [test], self.cost, patient=True)
                if again["verdict"] == "survived":
                    return False
                answer |= {key: again[key] for key in ("verdict", "by", "when", "said") if key in again}
        key = test, mutant["file"] if test.startswith(TEXTUAL) else "*"
        if key in self.trusted:
            return True
        control = worker.run([], [test], self.cost, neutral=mutant["file"], patient=True)
        if control["verdict"] != "survived":
            control = worker.run([], [test], self.cost, neutral=mutant["file"], patient=True)
        if control["verdict"] == "survived":
            self.trusted.add(key)
            self.write({"trusted": key[0], "in": key[1]})
            return True
        self.ban(test, control.get("said", ""))
        return False

    def ban(self, test: str, why: str) -> None:
        self.banned.add(test)
        self.write({"banned": test, "said": why})

    def learn(self, tests: list[str], answer: dict) -> None:
        with self.lock:
            for test, took in zip(tests, answer.get("times", ())):
                self.seconds[test] = 0.5 * self.seconds.get(test, took) + 0.5 * took

    def tried(self, worker: Worker, mutant: dict, chosen: list[str], fresh: bool = False) -> tuple[dict, list[str]]:
        """The mutant alone over the tests: the last answer, and the tests it met. A red one that says nothing is not met."""
        known, met, answer = self.near[self.place(mutant)], [], {}
        while chosen:
            answer = worker.run([mutant], chosen, self.cost, fresh=fresh)
            self.learn(chosen, answer)
            if answer["verdict"] == "died" and answer.get("by") in self.at:
                answer |= {"verdict": "killed", "when": "end of the process"}
            if answer["verdict"] not in ("killed", "timeout"):
                met += chosen[:answer["met"]]
                break
            if self.credible(worker, mutant, answer, answer.get("by") not in known):
                break
            at = chosen.index(answer["by"])  # the test says nothing here: on with the others
            met += chosen[:at]
            chosen = chosen[at + 1:]
            answer |= {"verdict": "survived"}
        return answer, met

    def judge(self, worker: Worker, mutant: dict) -> None:
        after = [self.verdict.get(mark, {}).get("verdict") for mark in mutant["after"]]
        if any(verdict in ("killed", "timeout", "implied") for verdict in after):
            return self.write({"verdict": "implied", "wall": 0}, mutant)
        worker.ready()
        self.banned |= self.at.keys() - worker.items  # the map knows a test that this copy does not collect
        bits = self.reach(mutant)
        reaching = [test for test in self.map.tests(bits) if test not in self.banned]
        if not bits:
            return self.write({"verdict": "unmapped" if self.map.waiting else "unreached", "reach": 0, "map": self.stamp,
                               "wall": 0}, mutant)
        if not reaching:  # only dropped tests reach it
            return self.write({"verdict": "budget", "reach": bits.bit_count(), "met": 0, "map": self.stamp, "ran": [],
                               "wall": 0}, mutant)
        budget = self.budget()
        if self.args.thin and mutant["file"].startswith(tuple(self.args.thin.split(","))):
            budget = max(2.0, budget / 2)
        if not self.args.budget and self.cost(min(reaching, key=self.cost)) > DEAR:
            return self.write({"verdict": "later", "reach": bits.bit_count(), "met": 0, "wall": 0}, mutant)
        begun, used = time.time() - worker.waited, worker.cpu
        if mutant["after"]:
            budget = min(budget, 10.0)
        order, chosen, cost = self.ordered(mutant, reaching), [], 0.0
        for test in order:
            if chosen and cost + self.cost(test) > budget:
                if len(chosen) >= 3 or cost > budget:
                    break
                continue
            chosen.append(test)
            cost += self.cost(test)
        answer, met = self.tried(worker, mutant, chosen, fresh=self.args.fresh)
        row = {"verdict": answer.get("verdict", "unsound"), "reach": bits.bit_count(),
               "met": len(met) + answer.get("met", 0) * (answer.get("verdict") in ("killed", "timeout"))}
        if row["verdict"] in ("killed", "timeout"):
            row |= {key: answer[key] for key in ("by", "when", "said") if key in answer}
        elif row["verdict"] == "survived":
            row |= {"met": len(met), "cost": round(sum(map(self.cost, met)), 1), "map": self.stamp,
                    "ran": sorted(self.at[test] for test in met),
                    "verdict": "survived" if len(met) == bits.bit_count() and not self.map.waiting else "budget"}
        else:
            row["said"] = answer.get("said", "no test left to run")
        row |= {"fresh": answer.get("fresh", False), "pass": 1, "wall": round(time.time() - worker.waited - begun, 2),
                "cpu": round(worker.cpu - used, 2)}
        with self.lock:
            kind = "killed" if row["verdict"] == "killed" else "budget"
            wall = self.walls[kind]
            wall[0], wall[1] = wall[0] * 0.995 + row["wall"], wall[1] * 0.995 + 1
        self.write(row, mutant)

    # ---------------------------------------------------------------------------------------------------- the passes

    def stopped(self) -> bool:
        return Path(f"{self.args.out}.stop").exists() or time.time() > self.ends

    def work(self, worker: Worker, call) -> None:
        try:
            call(worker)
        except Ended:
            pass
        except Exception as broken:  # a worker that breaks must say so, and leave the queue to the other
            print(f"worker {worker.copy.tree.name}: {broken!r}", file=sys.stderr, flush=True)
            raise
        finally:
            worker.copy.restore()

    def first(self, worker: Worker) -> None:
        while not self.stopped():
            with self.lock:
                if not self.queue:
                    return
                group = self.queue.popleft()
            self.function(worker, group)

    def function(self, worker: Worker, group: list[dict]) -> None:
        for mutant in group:
            if self.stopped():
                raise Ended
            if mutant["id"] in self.verdict:
                continue
            try:
                self.judge(worker, mutant)
                worker.failures = 0
            except (AssertionError, OSError, RuntimeError, ValueError) as broken:
                worker.failures += 1
                if worker.failures > 5:
                    raise
                worker.copy.restore()
                worker.end()
                self.write({"verdict": "unsound", "said": repr(broken)[:200], "wall": 0}, mutant)

    def over(self) -> bool:
        return self.stopped() or self.spent > self.args.until * 3600 * len(self.args.copies)

    # ----------------------------------------------------------------------------------------------- the second pass

    def unsettled(self, mutant: dict) -> bool:
        return self.verdict.get(mutant["id"], {}).get("verdict") in ("budget", "later", "together")

    def left(self, mutant: dict, beside: bool = False) -> int:
        """The reaching tests, but the dropped, that the mutant has not met alone; with `beside`, nor in a group."""
        bits = self.reach(mutant) & ~self.ran[mutant["id"]] & ~self.dropped
        return bits & ~self.beside[mutant["id"]] if beside else bits

    @staticmethod
    def rank(mutant: dict) -> int:
        """The files whose fault loses data first; a fallback waits for the others of its rank."""
        return 2 * (not mutant["file"].startswith(HARM)) + bool(mutant["after"])

    def drop(self) -> None:
        self.dropped = sum(1 << self.at[test] for test in list(self.banned) if test in self.at)

    def plan(self) -> None:
        """What the second pass may do: each unsettled mutant alone, with its price in seconds, and the groups."""
        self.drop()
        table = [[0.0] * 256 for _ in range(len(self.map.nodes) // 8 + 1)]
        for at, node in enumerate(self.map.nodes):
            for byte in range(256):
                if byte >> at % 8 & 1:
                    table[at // 8][byte] += self.cost(node)
        ready = [m for m in self.mutants if self.unsettled(m)]
        self.singles, self.crowds = [], []
        for number, mutant in enumerate(ready):
            bits = self.left(mutant)
            if bits:  # else a test of its reach was dropped: it stays unsettled
                price = sum(row[byte] for row, byte in zip(table, bits.to_bytes(len(table), "little")))
                self.singles.append((self.rank(mutant), price, number, mutant))
        found: dict[tuple, list[tuple[set, list]]] = collections.defaultdict(list)
        for mutant in ready:
            if mutant["outer"] and (mutant["file"], mutant["outer"][1]) not in self.early and self.left(mutant, True):
                place = mutant["file"], tuple(mutant["outer"])
                held = found[self.rank(mutant), mutant["file"].split("/")[0]]
                for places, group in held:
                    if len(group) < TOGETHER and place not in places:
                        places.add(place)
                        group.append(mutant)
                        break
                else:
                    held.append(({place}, [mutant]))
        for (rank, _), held in found.items():
            for _, group in held:
                self.crowds.append((rank, 0.0, len(self.crowds), group))
        heapq.heapify(self.singles)
        heapq.heapify(self.crowds)

    def kill_price(self) -> float:
        """The seconds that a kill has cost in the groups, the late ones counting for more."""
        return self.hunt[0] / max(self.hunt[1], 0.01)

    def second(self, worker: Worker) -> None:
        """One act after another: the cheapest mutant alone, or a turn of a group when a kill costs less there."""
        while not self.over():
            with self.lock:
                if not self.crowds and not self.singles:
                    return
                crowd = bool(self.crowds) and (not self.singles or (self.crowds[0][0], self.kill_price()) < self.singles[0][:2])
                rank, price, number, what = heapq.heappop(self.crowds if crowd else self.singles)
            mutants = what if crowd else [what]
            for mutant in mutants:
                if self.unsettled(mutant) and any(self.verdict.get(mark, {}).get("verdict") in
                                                  ("killed", "timeout", "implied") for mark in mutant["after"]):
                    self.write({"verdict": "implied", "wall": 0}, mutant)
            mutants = [m for m in mutants if self.unsettled(m) and m["id"] not in self.busy]
            if len(mutants) < 1 + crowd:
                continue
            begun = time.time()
            try:
                worker.ready()
                if not crowd:
                    self.busy.add(what["id"])
                    self.settle(worker, what)
                elif self.crowded(worker, mutants):
                    with self.lock:
                        heapq.heappush(self.crowds, (rank, price + time.time() - begun, number, mutants))
                worker.failures = 0
            except (AssertionError, OSError, RuntimeError, ValueError) as broken:
                worker.failures += 1
                if worker.failures > 5:
                    raise
                worker.copy.restore()
                worker.end()
                self.write({"note": "an act of the second pass broke", "said": repr(broken)[:200],
                            "of": [m["id"] for m in mutants], "wall": 0})
            finally:
                if not crowd:
                    self.busy.discard(what["id"])

    def chunk(self, order: list[str]) -> list[str]:
        chunk, cost = [], 0.0
        for test in order:
            chunk.append(test)
            cost += self.cost(test)
            if cost > CHUNK_SECONDS:
                break
        return chunk

    def standing(self, mutant: dict, answer: dict, wall: float, ran: list[str], beside: list[str], others: int,
                 doubt: bool = False) -> None:
        """The row of a mutant still green: what it met, alone or beside others, of all the tests that reach it."""
        mark, reach = mutant["id"], self.reach(mutant)
        alone = (self.ran[mark] | sum(1 << self.at[test] for test in ran)) & reach
        both = (alone | self.beside[mark] | sum(1 << self.at[test] for test in beside)) & reach
        row = {"verdict": "budget" if doubt else "survived" if alone == reach else "together" if both == reach else "budget",
               "reach": reach.bit_count(), "met": alone.bit_count(), "company": (both & ~alone).bit_count(),
               "map": self.stamp, "ran": sorted(self.at[test] for test in ran)}
        if beside:
            row |= {"beside": sorted(self.at[test] for test in beside), "others": others}
        self.write(row | {"fresh": answer.get("fresh", False), "pass": 2, "wall": round(wall, 2)}, mutant)

    def fell(self, mutant: dict, answer: dict, wall: float, met: int) -> None:
        reach = self.reach(mutant)
        self.write({key: answer[key] for key in ("verdict", "by", "when", "said") if key in answer} | {
            "reach": reach.bit_count(), "met": min(reach.bit_count(), (self.ran[mutant["id"]] & reach).bit_count() + met),
            "fresh": answer.get("fresh", False), "pass": 2, "wall": round(wall, 2)}, mutant)

    def settle(self, worker: Worker, mutant: dict) -> None:
        """The mutant alone, over every reaching test that it has not met alone: the one way to `survived`."""
        order = self.ordered(mutant, self.map.tests(self.left(mutant)))
        while order and not self.over():
            begun, waited = time.time(), worker.waited
            chunk = self.chunk(order)
            answer, met = self.tried(worker, mutant, chunk)
            doubt = False
            if answer["verdict"] == "survived" and not self.lacks(mutant, met):
                answer, doubt = self.again(worker, mutant, answer)
            self.drop()
            wall = time.time() - begun - (worker.waited - waited)
            if answer["verdict"] in ("killed", "timeout"):
                return self.fell(mutant, answer, wall, len(met) + answer.get("met", 1))
            if met:
                self.standing(mutant, answer, wall, met, [], 0, doubt)
            if answer["verdict"] != "survived":
                return self.write({"note": "a mutant alone ended without a test's name", "said": answer.get("said", ""),
                                   "of": [mutant["id"]], "wall": 0 if met else round(wall, 2)})
            past = set(met) if answer.get("cut") else set(chunk)  # a test that says nothing here is not tried again
            if not past:
                return
            order = [test for test in order if test not in past]

    def lacks(self, mutant: dict, met: list[str]) -> int:
        """The reaching tests, dropped ones too, that the mutant has not met alone."""
        return self.reach(mutant) & ~self.ran[mutant["id"]] & ~sum(1 << self.at[test] for test in met)

    def again(self, worker: Worker, mutant: dict, answer: dict) -> tuple[dict, bool]:
        """Before `survived`: the most telling tests twice more, since a mutant that opens a race is red only often.

        The last answer, and whether a test was red once and green once: such a mutant stays unsettled.
        """
        telling, cost = [], 0.0
        for test in self.ordered(mutant, [test for test in self.map.tests(self.reach(mutant)) if test not in self.banned]):
            if telling and (cost + self.cost(test) > AGAIN_SECONDS or len(telling) == 10):
                break
            telling.append(test)
            cost += self.cost(test)
        if cost > 2 * AGAIN_SECONDS:
            return answer, False
        for _ in range(2):
            answer, met = self.tried(worker, mutant, telling)
            if answer["verdict"] != "survived" or len(met) < len(telling) and not answer.get("cut"):
                return answer, True
        return answer | {"cut": False}, False

    def crowded(self, worker: Worker, mutants: list[dict]) -> bool:
        """One turn of a group, over a chunk of the tests that most of them have still to meet; whether to come back.

        A mutant may stop another's line from running: what is green here is noted `beside`, and settles nobody. What is
        red is looked for among them by halves, and counts once a mutant is red with it alone.
        """
        begun, waited = time.time(), worker.waited
        rest = {m["id"]: self.left(m, True) for m in mutants}
        mutants = [m for m in mutants if rest[m["id"]]]
        weight = collections.Counter(test for m in mutants for test in self.map.tests(rest[m["id"]])
                                     if (m["id"], test) not in self.lost)
        if len(mutants) < 2 or not weight:
            return False
        chunk = self.chunk(sorted(weight, key=lambda test: (self.cost(test) + 0.1)
                                  / (weight[test] + min(5, self.killers[test]))))
        answer = worker.run(mutants, chunk, self.cost)
        self.learn(chunk, answer)
        red = answer.get("by") if answer["verdict"] != "survived" else None
        green = chunk[:chunk.index(red)] if red in chunk else chunk[:answer["met"]] if red is None else []
        if answer["verdict"] == "unsound":
            green = []
        for mutant in mutants:
            met = [test for test in green if rest[mutant["id"]] >> self.at[test] & 1]
            if met and self.unsettled(mutant):
                self.standing(mutant, answer, answer["wall"] / len(mutants), [], met, len(mutants) - 1)
        killed = 0
        if red in chunk:
            killed = self.blamed(worker, mutants, red, rest)
        elif answer["verdict"] != "survived":  # nothing says which of them: they are left to be run alone
            self.write({"note": "a group ended without a test's name", "said": answer.get("said", ""),
                        "of": [m["id"] for m in mutants], "wall": answer["wall"]})
        with self.lock:
            took = time.time() - begun - (worker.waited - waited)
            self.hunt = [self.hunt[0] * 0.98 + took, self.hunt[1] * 0.98 + killed]
        return bool(green) or red in chunk

    def blamed(self, worker: Worker, mutants: list[dict], red: str, rest: dict[str, int]) -> int:
        """Finds the mutant that a red test of a group kills alone: 1, or 0 when there is none."""
        begun, waited = time.time(), worker.waited
        suspects = [m for m in mutants if rest[m["id"]] >> self.at[red] & 1]
        while len(suspects) > 1:
            half = suspects[:len(suspects) // 2]
            green = worker.run(half, [red], self.cost)["verdict"] == "survived"
            suspects = suspects[len(half):] if green else half
        answer, met = self.tried(worker, suspects[0], [red])
        wall = time.time() - begun - (worker.waited - waited)
        if answer["verdict"] in ("killed", "timeout"):
            self.fell(suspects[0], answer, wall, 1)
            return 1
        self.drop()
        if met:
            self.standing(suspects[0], answer, wall, met, [], 0)
        self.write({"note": "red together, green alone", "test": red, "of": [m["id"] for m in mutants],
                    "wall": 0 if met else round(wall, 2)})
        self.lost |= {(m["id"], red) for m in mutants}  # no group tries it on them again: they meet it alone, or never
        return 0

    def run(self) -> int:
        Path(f"{self.args.out}.stop").unlink(missing_ok=True)
        workers = [Worker(copy, self.args.scratch, self.args.suite.split()) for copy in self.args.copies]
        by: dict[tuple, list] = {}
        for at, part in enumerate(rounds(self.mutants)):
            for mutant in part:
                if mutant["id"] not in self.verdict:
                    by.setdefault((at, mutant["file"], str(mutant["outer"])), []).append(mutant)
        try:
            for name, call in (("first", self.first), ("second", self.second)):
                if name == "second":
                    self.ends = moment(self.args.ends)
                    if self.args.no_second or self.map.waiting or self.over():
                        break
                    workers[0].ready()
                    self.early = workers[0].ran
                    self.banned |= self.at.keys() - workers[0].items
                    self.plan()
                    size = f"{len(self.singles)} mutants to settle, {len(self.crowds)} groups"
                else:
                    self.queue = collections.deque(by.values())
                    size = f"{sum(map(len, self.queue))} mutants in {len(self.queue)} groups; budget {self.budget():.1f} s"
                print(f"{time.strftime('%d %H:%M', time.gmtime())} {name} pass: {size}; {self.spent / 3600:.1f} "
                      "worker-hours spent", flush=True)
                threads = [threading.Thread(target=self.work, args=(worker, call)) for worker in workers]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                if self.stopped() and (name == "second" or time.time() < self.ends):
                    break
        finally:
            for worker in workers:
                worker.end()
                worker.free()
        ended = collections.Counter(row["verdict"] for row in self.verdict.values())
        print(f"{time.strftime('%d %H:%M', time.gmtime())} ended: {dict(ended)}", flush=True)
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mutants", type=Path, required=True)
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--copies", type=Path, nargs="+", required=True)
    parser.add_argument("--scratch", type=Path, default=Path("/work/tmp/whole"))
    parser.add_argument("--hours", type=float, default=14, help="hours the first pass may take, all workers running")
    parser.add_argument("--until", type=float, default=23, help="hours after which the second pass ends")
    parser.add_argument("--budget", type=float, help="seconds of tests a survivor may cost, in place of the reckoning")
    parser.add_argument("--only", help="files or ids, with commas")
    parser.add_argument("--suite", default="", help="the test files the map holds, with spaces, when not the whole suite")
    parser.add_argument("--fresh", action="store_true", help="a new pytest for every mutant (to compare)")
    parser.add_argument("--lead", default="", help="the domains or files to run first, with commas")
    parser.add_argument("--thin", default="", help="domains whose mutants get half the budget, with commas")
    parser.add_argument("--scope", default="", help="run these alone, with spaces: starts of a path under src/tessr, or "
                        "<file>:<regular expression> for the functions of a file")
    parser.add_argument("--first-ends", default="", help="the UTC time the first pass ends at, as 2026-12-24T03:00")
    parser.add_argument("--ends", default="", help="the UTC time everything ends at")
    parser.add_argument("--no-second", action="store_true")
    return Campaign(parser.parse_args()).run()


if __name__ == "__main__":
    sys.exit(main())
