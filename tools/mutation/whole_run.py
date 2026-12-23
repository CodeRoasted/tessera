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

Second pass, until `--until` hours: the survivors, in the order of the first pass, over
the rest of their reaching tests. Up to 24 of them, each in a function of its own, are planted in one copy together: a
green test lets each of them through, a red one is run again on halves until one mutant alone turns it red.

What a kill is worth. The first time a test kills in a function after others were green, it is run a second time on the
mutant; the first time it kills at all (for a test that reads the repository: in this file), it is run on the same file
with only a comment added at its end. A test red there is `banned` for the rest, and the mutant goes on without it.

Verdicts, one JSON row each: `killed` (`by`, `when`, `said`), `timeout` (a test passed its limit, then its control was
green), `budget` (survived the tests run; `met` of `reach` tests, `cost` seconds of them; `ran` holds their numbers in
the map), `survived` (all the reaching tests met), `unreached`, `unmapped` (no test of a map made before the suite had
ended reaches it: judged again with the next map), `later` (its cheapest test takes over 20 s: none was run, and the
second pass shares that test among many mutants), `implied` (a fallback, and one it waits for was killed), `unsound`
(could not be judged: `said`). `wall` and `cpu` are the seconds the mutant took, its controls included. A later row of
the same id replaces an earlier one.
"""

from __future__ import annotations

import argparse
import calendar
import collections
import fcntl
import hashlib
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

HERE = Path(__file__).resolve().parent
LANE = os.environ.get("WHOLE_LANE", "--mutation")
SLOT_SECONDS = 1800
DEAR = 20
TOGETHER = 24
CHUNK_SECONDS = 90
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
        self.near: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
        self.killers: collections.Counter = collections.Counter()
        self.trusted: set[tuple[str, str]] = set()
        self.banned: set[str] = set(self.map.failed)
        self.flaky: collections.Counter = collections.Counter()
        self.spent = 0.0
        self.tally = collections.Counter()
        self.walls = {"killed": [60.0, 20], "budget": [60.0, 10]}
        self.texts: dict[str, str] = {}
        self.named: dict[tuple[str, str], bool] = {}
        self.numbers: dict[str, list[int | None]] = {}
        self.early: set[tuple[str, int]] = set()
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

    def noted(self, mutant: dict, row: dict) -> None:
        numbers = self.numbers.get(row.get("map"), [])
        if row["verdict"] in ("unmapped", "unreached", "survived") and row.get("map") != self.stamp:
            if row["verdict"] != "survived":
                return  # another map may know a test for it
            row = row | {"verdict": "budget"}
        self.verdict[row["id"]] = row
        self.tally[row["verdict"]] += 1
        for at in row.get("ran", ()):
            if at < len(numbers) and numbers[at] is not None:
                self.ran[row["id"]] |= 1 << numbers[at]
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

    def judge(self, worker: Worker, mutant: dict) -> None:
        after = [self.verdict.get(mark, {}).get("verdict") for mark in mutant["after"]]
        if any(verdict in ("killed", "timeout", "implied") for verdict in after):
            return self.write({"verdict": "implied", "wall": 0}, mutant)
        worker.ready()
        self.banned |= self.at.keys() - worker.items  # the map knows a test that this copy does not collect
        bits = self.reach(mutant)
        reaching = [test for test in self.map.tests(bits) if test not in self.banned]
        if not reaching:
            return self.write({"verdict": "unmapped" if self.map.waiting else "unreached", "reach": bits.bit_count(), "map": self.stamp, "wall": 0},
                              mutant)
        budget = self.budget()
        if self.args.thin and mutant["file"].startswith(tuple(self.args.thin.split(","))):
            budget = max(2.0, budget / 2)
        if not self.args.budget and self.cost(min(reaching, key=self.cost)) > DEAR:
            return self.write({"verdict": "later", "reach": len(reaching), "met": 0, "wall": 0}, mutant)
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
        known, met, answer = self.near[self.place(mutant)], [], {}
        while chosen:
            answer = worker.run([mutant], chosen, self.cost, fresh=self.args.fresh)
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
        row = {"verdict": answer.get("verdict", "unsound"), "reach": len(reaching), "met": len(met) + answer.get("met", 0) * (answer.get("verdict") in ("killed", "timeout"))}
        if row["verdict"] in ("killed", "timeout"):
            row |= {key: answer[key] for key in ("by", "when", "said") if key in answer}
        elif row["verdict"] == "survived":
            row |= {"met": len(met), "cost": round(sum(map(self.cost, met)), 1), "map": self.stamp,
                    "ran": sorted(self.at[test] for test in met),
                    "verdict": "survived" if len(met) == len(reaching) and not self.map.waiting else "budget"}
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

    def work(self, worker: Worker, queue: collections.deque, call) -> None:
        try:
            while not self.stopped():
                with self.lock:
                    if not queue:
                        return
                    group = queue.popleft()
                call(worker, group)
        except Ended:
            pass
        except Exception as broken:  # a worker that breaks must say so, and leave the queue to the other
            print(f"worker {worker.copy.tree.name}: {broken!r}", file=sys.stderr, flush=True)
            raise
        finally:
            worker.copy.restore()

    def first(self, worker: Worker, group: list[dict]) -> None:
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

    def left(self, mutant: dict) -> int:
        bits = self.reach(mutant) & ~self.ran[mutant["id"]]
        for test in self.banned:
            if test in self.at:
                bits &= ~(1 << self.at[test])
        return bits

    def second(self, worker: Worker, group: list[dict]) -> None:
        """The group's mutants together, over all their reaching tests that none has met."""
        worker.ready()
        self.banned |= self.at.keys() - worker.items
        rest = {m["id"]: self.left(m) for m in group}
        alive = {m["id"]: m for m in group}
        while alive and not self.over():
            for mark in [mark for mark in alive if not rest[mark]]:
                self.write({"verdict": "survived", "reach": self.ran[mark].bit_count(), "map": self.stamp,
                            "met": self.ran[mark].bit_count(), "pass": 2}, alive.pop(mark))
            if not alive:
                return
            weight = collections.Counter(test for mark in alive for test in self.map.tests(rest[mark]))
            order = sorted(weight, key=lambda test: (self.cost(test) + 0.1) / (weight[test] + min(5, self.killers[test])))
            chunk, cost = [], 0.0
            for test in order:
                chunk.append(test)
                cost += self.cost(test)
                if cost > CHUNK_SECONDS:
                    break
            answer = worker.run(list(alive.values()), chunk, self.cost)
            self.learn(chunk, answer)
            red = answer.get("by") if answer["verdict"] != "survived" else None
            green = chunk[:chunk.index(red)] if red in chunk else chunk[:answer["met"]] if answer["verdict"] == "survived" else []
            for mark, mutant in alive.items():
                met = [self.at[test] for test in green if rest[mark] >> self.at[test] & 1]
                for at in met:
                    rest[mark] &= ~(1 << at)
                if met:
                    self.write({"verdict": "budget", "map": self.stamp, "ran": met, "pass": 2, "together": len(alive),
                                "met": self.ran[mark].bit_count() + len(met),
                                "reach": (self.ran[mark] | rest[mark]).bit_count() + len(met),
                                "wall": round(answer["wall"] / len(alive), 2)}, mutant)
            if red not in chunk:
                if answer["verdict"] != "survived":  # nothing says which of them: each goes back alone
                    self.write({"note": "a group ended without a test's name", "said": answer.get("said", ""),
                                "wall": answer["wall"]})
                    if len(alive) > 1:
                        for mutant in alive.values():
                            self.second(worker, [mutant])
                    return
                continue
            bit = 1 << self.at[red]
            suspects = [mutant for mark, mutant in alive.items() if rest[mark] & bit] or list(alive.values())
            wall = 0.0
            while len(suspects) > 1:
                half = suspects[:len(suspects) // 2]
                tried = worker.run(half, [red], self.cost)
                wall += tried["wall"]
                suspects = half if tried["verdict"] != "survived" else suspects[len(suspects) // 2:]
            alone = worker.run(suspects, [red], self.cost)
            wall += alone["wall"]
            mutant = suspects[0]
            if alone["verdict"] in ("killed", "timeout", "died") and self.credible(
                    worker, mutant, alone | {"by": red, "met": 1}, False):
                verdict = "killed" if alone["verdict"] == "died" else alone["verdict"]
                self.write({"verdict": verdict, "by": red, "when": alone.get("when", ""), "said": alone.get("said", ""),
                            "met": self.ran[mutant["id"]].bit_count() + 1, "pass": 2, "wall": round(wall, 2),
                            "reach": (self.ran[mutant["id"]] | rest[mutant["id"]]).bit_count()}, mutant)
                del alive[mutant["id"]]
            else:  # red together, green alone: it is not counted as met by any
                self.write({"note": "red together, green alone", "test": red, "wall": round(wall, 2)})
                for mark in alive:
                    rest[mark] &= ~bit

    def groups(self) -> collections.deque:
        """The survivors, in groups of one file or its neighbours, no two in one function."""
        ready = [m for m in self.mutants if self.verdict.get(m["id"], {}).get("verdict") in ("budget", "later") and m["outer"]
                 and (m["file"], m["outer"][1]) not in self.early]
        among = {m["id"] for m in ready}
        ready.sort(key=lambda m: bool(m["after"]))  # else in the first pass's order
        found: list[tuple[set, str, bool, list]] = []
        for mutant in ready:
            key, domain = (mutant["file"], tuple(mutant["outer"])), mutant["file"].split("/")[0]
            for places, held, after, group in found:
                if held == domain and len(group) < TOGETHER and key not in places and after == bool(mutant["after"]):
                    places.add(key)
                    group.append(mutant)
                    break
            else:
                found.append(({key}, domain, bool(mutant["after"]), [mutant]))
        alone = [[m] for m in self.mutants if self.verdict.get(m["id"], {}).get("verdict") in ("budget", "later")
                 and m["id"] not in among]
        return collections.deque([group for *_, group in found] + alone)

    def run(self) -> int:
        Path(f"{self.args.out}.stop").unlink(missing_ok=True)
        workers = [Worker(copy, self.args.scratch, self.args.suite.split()) for copy in self.args.copies]
        by: dict[tuple, list] = {}
        for at, part in enumerate(rounds(self.mutants)):
            for mutant in part:
                if mutant["id"] not in self.verdict:
                    by.setdefault((at, mutant["file"], str(mutant["outer"])), []).append(mutant)
        try:
            for name, queue, call in (("first", lambda: collections.deque(by.values()), self.first),
                                      ("second", self.groups, self.second)):
                if name == "second":
                    self.ends = moment(self.args.ends)
                if name == "second" and (self.args.no_second or self.map.waiting or self.over()):
                    break
                if name == "second":
                    workers[0].ready()
                    self.early = workers[0].ran
                filled = queue()
                print(f"{time.strftime('%d %H:%M', time.gmtime())} {name} pass: {sum(map(len, filled))} mutants in "
                      f"{len(filled)} groups; {self.spent / 3600:.1f} worker-hours spent; budget {self.budget():.1f} s",
                      flush=True)
                threads = [threading.Thread(target=self.work, args=(worker, filled, call)) for worker in workers]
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
        print(f"{time.strftime('%d %H:%M', time.gmtime())} ended: {dict(self.tally)}", flush=True)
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
