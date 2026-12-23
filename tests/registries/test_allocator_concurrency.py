"""AC-8 atomic mint across two clones and branches, AC-9 atomic mint through one engine, group commit
 and fairness between two clones.

AC-8 and AC-9 run against a local bare remote with no retry by the harness: every call must succeed.
They also print mint latency (wall time per mint as seen by a client) and the number of ledger
commits; the numbers are informative, not asserted.

AC-8 and AC-9 assert no time and keep under two cores busy (1.6 and 1.7 cores, measured 2026-11-20), a pytest-xdist
worker's share, so they run in the parallel half. Two tests run serially (`slow`), because what they report reads time:
the single-client latency, whose figure is its point, and the fairness between two clones, whose verdict compares the
two clones' mints over a fixed real time, which the load of other tests would skew."""

from __future__ import annotations

import collections
import os
import re
import statistics
import sys
import threading
import time
from concurrent.futures import Future
from contextlib import ExitStack

import pytest

from support.serving import run_engine, stop_engine
from support.world import COMMAND_SECONDS, WAIT_SECONDS, clone_of
from tessr.doors.client import Client
from tessr.engine.engine import Engine, Progress
from tessr.engine.service import MintRequest, Service
from tessr.foundation.errors import TesseraError, fail
from tessr.registries.allocator import Allocator

AC8_PER_CLONE = int(os.environ.get("TESSR_AC8_PER_CLONE", "500"))
AC9_CLIENTS = int(os.environ.get("TESSR_AC9_CLIENTS", "16"))
AC9_PER_CLIENT = int(os.environ.get("TESSR_AC9_PER_CLIENT", "100"))
SINGLE_MINTS = int(os.environ.get("TESSR_SINGLE_MINTS", "200"))
FAIRNESS_SECONDS = float(os.environ.get("TESSR_FAIRNESS_SECONDS", "20"))
REF = "refs/tessera/alloc/dec"
AC8_ANSWER_SECONDS = 90.0
"""The answer bound each of AC-8's engines names: the default retry budget's, twice the sum of 30 s and 15 s,
so the series runs at the default budget, which no environment of the harness raised."""


def mint_many(clone, label, numbers, latencies, errors, count=None, seconds=None):
    """Mint `count` entries, or for `seconds`, one after another. A failed call is recorded and stops
    the client: the harness never retries. A call the client refuses, `E-ENGINE-LOST` among them, is a failed call
    too, recorded as its diagnostic: raised on a thread, it would end the thread unrecorded, and the test would then
    fail on the count of numbers, naming no refusal."""
    client = Client(clone)
    until = None if seconds is None else time.monotonic() + seconds
    index = 0
    while (count is not None and index < count) or (until is not None and time.monotonic() < until):
        started = time.perf_counter()
        try:
            status, payload = client.request("POST", "/v1/mint", {"registry": "dec", "title": f"{label} {index}",
                                                                  "provisional": False, "plan": False})
        except TesseraError as exc:
            status, payload = None, {"refused": str(exc), "mint": index}
        latencies.append(time.perf_counter() - started)
        if status != 200:
            errors.append(payload)
            return
        numbers.append(payload["number"])
        index += 1


def twice(numbers):
    """Each number `numbers` holds more than once, in order."""
    return sorted(number for number, times in collections.Counter(numbers).items() if times > 1)


def joined_while_minting(threads, what, answered):
    """Every thread of `threads` joined while its mints go on: the test fails, naming `what`, once no mint has been
    answered for `COMMAND_SECONDS`, above the longest one call's own waits can take. `answered()` counts the
    calls answered so far. A bound on a hang, never on the machine's speed: the length of a series is the machine's. A
    bound on the whole series, 600 s, held AC-8's 1 000 mints on Linux (322 s under load, 2026-11-04) and not on
    Windows, where a mint starts about 63 git processes at about 40 ms each against 1 ms or 2 ms on Linux: 2 395 ms a
    mint against 171 ms, two clones minting 50 each (2026-12-03, the AC-192 machine, Windows 11 build 26300)."""
    seen, since = answered(), time.monotonic()
    for thread in threads:
        while True:
            thread.join(timeout=1.0)
            if not thread.is_alive():
                break
            if (count := answered()) != seen:
                seen, since = count, time.monotonic()
            assert time.monotonic() - since < COMMAND_SECONDS, (
                f"{what}: no mint answered for {COMMAND_SECONDS} s, {seen} answered before")


def distribution(latencies):
    ordered = sorted(latencies)
    return (f"median {statistics.median(ordered) * 1000:.0f} ms, p90 {ordered[int(len(ordered) * 0.9)] * 1000:.0f} ms, "
            f"max {ordered[-1] * 1000:.0f} ms")


def report(name, latencies, elapsed):
    print(f"\n{name}: {len(latencies)} mints in {elapsed:.1f} s; latency {distribution(latencies)}")


def ledger_commits(world, remote):
    """Mint commits on the remote ledger: one per won push (the initial commit is not a mint)."""
    return int(world.git(remote, "rev-list", "--count", REF)) - 1


def converged_clone(world, remote, name):
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    return clone


# -- group commit, driven in-process so the test decides what the queue holds ------------------------


class CountingAllocator(Allocator):
    def __init__(self, *args, pushes: list[str], **kwargs):
        super().__init__(*args, **kwargs)
        self.pushes = pushes

    def push(self, writes):
        self.pushes.append(tuple(writes))
        return super().push(writes)


@pytest.fixture
def held_engine(world):
    """A maker of engines whose worker is blocked behind a gate, so the test fills the queue before it runs; each
    engine stopped at teardown, even when another's stop fails, every thread it started ended
    (`support.serving.stop_engine`)."""
    running = []

    def make(clone):
        world.tessr(clone, "system", "engine", "stop")
        service = Service(clone)
        pushes: list[str] = []
        service.allocator = lambda state: CountingAllocator(service.git, service.runtime, state, pushes=pushes)
        engine = Engine(service, "6b" * 32, clone_of(clone), idle_seconds=60.0)
        gate = threading.Event()
        engine.queue.put((lambda: gate.wait(timeout=30), Future(), Progress("gate")))
        running.append((engine, gate, run_engine(engine)))
        return engine, gate, pushes

    yield make
    for _, gate, _ in running:
        gate.set()
    with ExitStack() as stopping:
        for engine, _, serving in reversed(running):
            stopping.callback(stop_engine, engine, serving)


def enqueue(engine, item):
    future: Future = Future()
    engine.queue.put((item, future, Progress("enqueued")))
    return future


def test_burst_through_one_engine_costs_one_push(world, held_engine):
    burst = 40
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    engine, gate, pushes = held_engine(clone)
    futures = [enqueue(engine, MintRequest("dec", f"burst {index}", False)) for index in range(burst)]
    gate.set()
    numbers = [future.result(timeout=60)["number"] for future in futures]
    assert numbers == list(range(1, burst + 1)), f"numbers must follow queue order: {numbers}"
    assert pushes == [("dec",)], f"a burst of {burst} queued mints must cost one push, cost {len(pushes)}: {pushes}"
    assert ledger_commits(world, remote) == 1
    expected = "".join(f"mint {index + 1} burst {index}\n" for index in range(burst))
    assert world.ledger_file(remote, REF, "op") == expected
    entries = world.ledger_file(remote, REF, "entries").splitlines()
    assert [line.split("\t")[:3] for line in entries] == [[str(n), "active", f"DEC-{n}.md"] for n in numbers]
    assert sorted(path.name for path in (clone / "docs/dec").iterdir()) == sorted(f"DEC-{n}.md" for n in numbers)


def test_group_serves_registries_in_order_and_refuses_alone(world, held_engine):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    engine, gate, pushes = held_engine(clone)
    pushes_before_side_effect: list[int] = []
    futures = [
        enqueue(engine, MintRequest("dec", "a1", False)),
        enqueue(engine, MintRequest("wip", "w1", False)),
        enqueue(engine, MintRequest("dec", " padded", False)),
        enqueue(engine, MintRequest("nope", "x", False)),
        enqueue(engine, MintRequest("dec", "a2", False)),
        enqueue(engine, lambda: pushes_before_side_effect.append(len(pushes)) or {}),
        enqueue(engine, MintRequest("dec", "a3", False)),
    ]
    gate.set()
    outcomes = []
    for future in futures:
        try:
            outcomes.append(future.result(timeout=60).get("id"))
        except Exception as exc:
            outcomes.append(exc.diagnostics[0].code)
    assert outcomes == ["DEC-1", "WIP-1", "E-MINT-TITLE", "E-MINT-REGISTRY", "DEC-2", None, "DEC-3"], outcomes
    assert pushes_before_side_effect == [1], "the side effect queued behind the group runs after its one push"
    assert pushes == [("dec", "wip"), ("dec",)], pushes
    assert world.ledger_file(remote, REF, "op") == "mint 3 a3\n"
    assert world.ledger_file(remote, f"{REF}~1", "op") == "mint 1 a1\nmint 2 a2\n"


# -- AC-9, AC-8, single-mint latency and fairness ---------------------------------------------------------


def test_a_mint_the_client_refuses_is_a_failed_mint_of_its_series(monkeypatch, tmp_path):
    """A call the client refuses on a series' thread is recorded as that series' failed mint, so AC-8, AC-9 and
    AC-473 name the refusal, where it ended the thread unrecorded and AC-8 failed on its count of numbers, saying
    "duplicate numbers" (Windows run 50136484972: 646 numbers, every one distinct, the right clone's 147th mint lost
    at its 90 s answer bound)."""
    lost = fail("E-ENGINE-LOST", "/v1/mint", "no answer within the answer bound the engine names",
                "the engine's whole answer within its answer bound", "no answer within 90 seconds",
                "stop the engine")

    class Refusing:
        def __init__(self, clone):
            self.calls = 0

        def request(self, method, path, body):
            self.calls += 1
            if self.calls == 2:
                raise lost
            return 200, {"number": self.calls}

    monkeypatch.setattr(sys.modules[__name__], "Client", Refusing)
    numbers, latencies, errors = [], [], []
    thread = threading.Thread(target=mint_many, args=(tmp_path, "right", numbers, latencies, errors),
                              kwargs={"count": 3})
    thread.start()
    thread.join(timeout=WAIT_SECONDS)
    assert not thread.is_alive()
    assert numbers == [1] and len(latencies) == 2
    assert errors == [{"refused": str(lost), "mint": 1}], errors


@pytest.mark.slow
def test_single_client_latency(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    numbers, latencies, errors = [], [], []
    started = time.perf_counter()
    mint_many(clone, "single", numbers, latencies, errors, count=SINGLE_MINTS)
    report("single client", latencies, time.perf_counter() - started)
    assert errors == [], f"failed mint: {errors[:1]}"
    assert numbers == list(range(1, SINGLE_MINTS + 1))


def test_ac9_one_engine_many_clients(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    numbers: list[int] = []
    latencies: list[float] = []
    errors: list[dict] = []
    started = time.perf_counter()
    threads = [threading.Thread(target=mint_many, args=(clone, f"client{i}", numbers, latencies, errors),
                                kwargs={"count": AC9_PER_CLIENT})
               for i in range(AC9_CLIENTS)]
    for thread in threads:
        thread.start()
    joined_while_minting(threads, "AC-9's clients", lambda: len(latencies))
    total = AC9_CLIENTS * AC9_PER_CLIENT
    report("AC-9", latencies, time.perf_counter() - started)
    print(f"AC-9: {total} mints in {ledger_commits(world, remote)} ledger commits (one push each)")
    assert errors == [], f"{len(errors)} failed mints, first: {errors[:1]}"
    assert len(numbers) == total, f"{len(numbers)} numbers for {total} mints"
    assert len(set(numbers)) == len(numbers), f"numbers granted twice: {twice(numbers)[:10]}"
    assert sorted(numbers) == list(range(1, total + 1)), "the numbers have a gap"
    assert len(list((clone / "docs/dec").iterdir())) == total


def two_clones_minting(world, remote, branches, held: bool = False, **limit):
    """Two clones, each on its branch, minting at once. `held`: each clone first grants two numbers alone, one clone
    after the other, so that each holds a Ledger head whose last two commits it wrote, and its first mint of the
    series pushes before it fetches (ADR-2.2, *When a mint pushes first*). Each clone's results are its numbers, its
    latencies, its failed mints and, once its series ended, what `engine.json` then holds (`Client.endpoint`)."""
    clones = [world.clone(remote, name) for name in ("left", "right")]
    for clone, branch in zip(clones, branches):
        world.git(clone, "checkout", "-q", "-b", branch)
        assert world.tessr(clone, "setup", "converge").code == 0
    for clone in clones if held else ():
        for title in ("held one", "held two"):
            assert world.tessr(clone, "mint", "dec", f"{clone.name} {title}").code == 0
    results = {clone: ([], [], [], []) for clone in clones}
    barrier = threading.Barrier(2)

    def run(clone):
        barrier.wait(timeout=WAIT_SECONDS)
        *series, endpoints = results[clone]
        mint_many(clone, clone.name, *series, **limit)
        endpoints.append(Client(clone).endpoint())

    started = time.perf_counter()
    threads = [threading.Thread(target=run, args=(clone,)) for clone in clones]
    for thread in threads:
        thread.start()
    joined_while_minting(threads, "the two clones", lambda: sum(len(latencies) for _, latencies, *_ in results.values()))
    elapsed = time.perf_counter() - started
    for clone in clones:
        numbers, latencies, *_ = results[clone]
        print(f"\n{clone.name}: {len(numbers)} mints, latency {distribution(latencies)}")
    return clones, results, elapsed


def test_ac8_two_clones_two_branches(world):
    """AC-8. Each engine's answer bound is the one its `engine.json` names as its own clone's series ends, never once both
    have: the clone that ends first may wait for the other longer than the harness's idle period of 60 s, and its engine
    then stops and removes the file, as it must (hosted Windows run 51114333147: the first ended a minute earlier)."""
    remote = world.seeded_remote()
    clones, results, elapsed = two_clones_minting(world, remote, ("feature-left", "feature-right"), count=AC8_PER_CLONE)
    report("AC-8", results[clones[0]][1] + results[clones[1]][1], elapsed)
    for clone in clones:
        assert results[clone][2] == [], f"{clone.name}: failed mint (the harness does not retry) {results[clone][2][:1]}"
    numbers = results[clones[0]][0] + results[clones[1]][0]
    assert len(numbers) == 2 * AC8_PER_CLONE, f"{len(numbers)} numbers for {2 * AC8_PER_CLONE} mints"
    assert len(set(numbers)) == len(numbers), f"numbers granted twice: {twice(numbers)[:10]}"
    for clone in clones:
        [endpoint] = results[clone][3]
        assert endpoint is not None, f"{clone.name}: no engine.json as its series ended"
        assert endpoint.get("answer_seconds") == AC8_ANSWER_SECONDS, (
            f"{clone.name}: engine.json names answer_seconds {endpoint.get('answer_seconds')!r}; the series ran at the "
            f"default retry budget, whose answer bound is {AC8_ANSWER_SECONDS} s (RUL-201, AC-8 is not eased)")
    for clone in clones:
        world.commit_all(clone, f"entries from {clone.name}")
        world.git(clone, "push", "-q", "origin", "HEAD")
    left = clones[0]
    world.git(left, "checkout", "-q", "main")
    world.git(left, "fetch", "-q", "origin")
    world.git(left, "merge", "-q", "--no-edit", "origin/feature-left")
    world.git(left, "merge", "-q", "--no-edit", "origin/feature-right")
    files = sorted(path.name for path in (left / "docs/dec").iterdir())
    ids = [int(re.fullmatch(r"DEC-(\d+)[.]md", name).group(1)) for name in files]
    assert sorted(ids) == list(range(1, 2 * AC8_PER_CLONE + 1)), \
        f"ids missing from 1 to {2 * AC8_PER_CLONE}: {sorted(set(range(1, 2 * AC8_PER_CLONE + 1)) - set(ids))[:10]}"
    counter = int(world.ledger_file(remote, REF, "counter"))
    assert counter == 2 * AC8_PER_CLONE, f"ledger counter {counter}: a number granted that no mint returned"


def test_ac473_two_clones_each_pushing_on_the_head_it_wrote_never_grant_a_number_twice(world):
    """AC-473's never twice: AC-8's two series, each clone holding a head whose last two commits it wrote, give
    distinct numbers, each a row of the remote's Ledger."""
    remote = world.seeded_remote()
    clones, results, elapsed = two_clones_minting(world, remote, ("held-left", "held-right"), held=True,
                                                  count=AC8_PER_CLONE)
    report("AC-473", results[clones[0]][1] + results[clones[1]][1], elapsed)
    for clone in clones:
        assert results[clone][2] == [], f"{clone.name}: failed mint (the harness does not retry) {results[clone][2][:1]}"
    numbers = results[clones[0]][0] + results[clones[1]][0]
    assert len(numbers) == 2 * AC8_PER_CLONE, f"{len(numbers)} numbers for {2 * AC8_PER_CLONE} mints"
    assert len(set(numbers)) == len(numbers), f"numbers granted twice: {twice(numbers)[:10]}"
    rows = {int(line.split("\t")[0]) for line in world.ledger_file(remote, REF, "entries").splitlines()}
    assert set(numbers) <= rows and len(rows) == 2 * AC8_PER_CLONE + 4, \
        f"numbers that are no row of the remote's Ledger: {sorted(set(numbers) - rows)[:10]}"


@pytest.mark.slow
def test_fairness_two_clones_sustained(world):
    """Two clones mint back to back for a fixed time: every call succeeds and neither clone is starved
    (each wins at least a quarter of the mints)."""
    remote = world.seeded_remote()
    clones, results, elapsed = two_clones_minting(world, remote, ("fair-left", "fair-right"), seconds=FAIRNESS_SECONDS)
    counts = {clone.name: len(results[clone][0]) for clone in clones}
    total = sum(counts.values())
    report("fairness", results[clones[0]][1] + results[clones[1]][1], elapsed)
    print(f"fairness: {counts} in {ledger_commits(world, remote)} ledger commits")
    for clone in clones:
        assert results[clone][2] == [], f"{clone.name}: failed mint {results[clone][2][:1]}"
    numbers = results[clones[0]][0] + results[clones[1]][0]
    assert sorted(numbers) == list(range(1, total + 1)), "duplicate or missing numbers"
    for name, count in counts.items():
        assert count >= total / 4, f"{name} was starved: {counts}"
