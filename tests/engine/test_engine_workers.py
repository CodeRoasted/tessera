"""AC-249: an engine's attribution workers keep N's floor: capped by the descriptor budget, one pool for every request
(UG-21.1, *Workers within the budget*; UG-19.2). AC-251's budget table: a soft limit above 1 024 gives the
budget 1 024 (UG-21.1, *The budget is at most 1 024*).

The budget's table and its rule substitute the inputs of the engine's own budget code in this process (the platform,
the soft open-file limit read from `RLIMIT_NOFILE`, the CPUs available) and read `connections.capacity()`. The start
line and the four concurrent checks run against a real engine process started as its client starts it
(`support.limited`), restricted to two CPUs, its `git blame` children read from `/proc` every 10 ms. Sampling can miss
a blame shorter than its period, so the pool's bound is also proved without sampling, in this process: every blame of
four checks served at once by one `Service` is counted as it starts and ends, on the thread it runs on, and the engine
refuses a blame run anywhere but on its pool."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from support.identity import RETITLED, commit, fixture
from support.limited import limited_engine, log_lines
from support.world import finished

linux = pytest.mark.skipif(sys.platform != "linux", reason="the open-file limit, the affinity and /proc are Linux's here")

CITING_FILES = 20
CHECKS = 4
SAMPLE_SECONDS = 0.010
UNLIMITED = "unlimited"


INFINITY = -1
"""The stand-in `resource` module's infinite limit."""


def _soft_limit(patch, connections, read: Callable[[], int]) -> None:
    """`connections` reads its soft open-file limit from `read()`, through a stand-in for the `resource` module, which
    Windows lacks: so the substitution runs on every platform, the platform `capacity` reads substituted too."""
    patch.setattr(connections, "resource", SimpleNamespace(RLIMIT_NOFILE=7, RLIM_INFINITY=INFINITY,
                                                           getrlimit=lambda which: (read(), INFINITY)), raising=False)


def _capacity_at(monkeypatch, platform: str, soft, count: int):
    """`capacity()` with the platform, the soft open-file limit and the CPUs available substituted, the count as
    `capacity` reads it (`identity.cpus`), which macOS, with no `os.sched_getaffinity`, reads too."""
    from tessr.engine import connections

    limit = INFINITY if soft == UNLIMITED else soft
    with monkeypatch.context() as patch:
        _soft_limit(patch, connections, lambda: limit)
        patch.setattr(connections, "cpus", lambda: count)
        patch.setattr(os, "name", platform)
        return connections.capacity()


TABLE = [
    *[("posix", 256, cpus, w, n) for cpus, w, n in
      ((8, 8, 128), (20, 20, 32), (22, 22, 16), (23, 22, 16), (24, 22, 16), (32, 22, 16))],
    *[(platform, soft, cpus, w, n) for platform, soft in (("posix", 1024), ("nt", 1024), ("posix", UNLIMITED))
      for cpus, w, n in ((8, 8, 896), (118, 118, 16), (119, 118, 16), (768, 118, 16))],
    *[("posix", soft, cpus, 1, 16) for soft in (87, 88) for cpus in (1, 8)],
]


@pytest.mark.parametrize("platform, soft, cpus, w, n", TABLE)
def test_ac249_the_workers_and_n_at_each_limit_and_cpu_count_of_the_table(monkeypatch, platform, soft, cpus, w, n):
    found = _capacity_at(monkeypatch, platform, soft, cpus)
    budget = 1024 if platform == "nt" or soft == UNLIMITED else soft
    assert (found.workers, found.connections, found.budget, found.cpus) == (w, n, budget, cpus), (
        f"{platform}, soft limit {soft}, {cpus} CPUs: w {found.workers}, N {found.connections}, budget {found.budget}, "
        f"c {found.cpus}; expected w {w}, N {n}, budget {budget}, c {cpus}")


CEILING_TABLE = [(soft, cpus, w, n) for soft in (1025, 4096, 65536, 1048576) for cpus, w, n in ((8, 8, 896), (768, 118, 16))]


@pytest.mark.parametrize("soft, cpus, w, n", CEILING_TABLE)
def test_ac251_a_soft_limit_above_1024_gives_the_budget_1024_and_its_workers_and_n(monkeypatch, soft, cpus, w, n):
    found = _capacity_at(monkeypatch, "posix", soft, cpus)
    assert (found.budget, found.workers, found.connections) == (1024, w, n), (
        f"soft limit {soft}, {cpus} CPUs: budget {found.budget}, w {found.workers}, N {found.connections}; expected "
        f"budget 1024, w {w}, N {n}, those of a soft limit of 1024")


@pytest.mark.parametrize("soft", [88, 256, 1000, 1023, 1024])
def test_ac251_a_soft_limit_of_1024_or_less_is_the_budget(monkeypatch, soft):
    found = _capacity_at(monkeypatch, "posix", soft, 8)
    assert found.budget == soft, f"soft limit {soft}: budget {found.budget}, the soft limit expected"


def test_ac249_every_soft_limit_from_88_to_4096_and_every_count_from_1_to_1024_keeps_n_s_floor(monkeypatch):
    """N + 64 + 8 × w is at most the budget, and w is the CPU count whenever the budget less 64 less 8 per CPU leaves
    16 or more: every pair, read through `capacity()` with its inputs substituted. The budget is the soft limit or
    1 024, whichever is less (AC-251)."""
    from tessr.engine import connections

    soft = [0]
    count = [0]
    over: list[tuple[int, int, int, int]] = []
    capped: list[tuple[int, int, int]] = []
    budgets: list[tuple[int, int]] = []
    with monkeypatch.context() as patch:
        _soft_limit(patch, connections, lambda: soft[0])
        patch.setattr(os, "name", "posix")
        patch.setattr(connections, "cpus", lambda: count[0])
        for soft[0] in range(88, 4097):
            budget = min(soft[0], 1024)
            for count[0] in range(1, 1025):
                found = connections.capacity()
                if found.budget != budget:
                    budgets.append((soft[0], found.budget))
                if found.connections + 64 + 8 * found.workers > budget:
                    over.append((soft[0], count[0], found.workers, found.connections))
                if budget - 64 - 8 * count[0] >= 16 and found.workers != count[0]:
                    capped.append((soft[0], count[0], found.workers))
    assert not budgets, f"{len(budgets)} (soft limit, budget) not the lesser of the limit and 1024, the first {budgets[:5]}"
    assert not over, f"{len(over)} (soft limit, CPUs, w, N) past the budget, the first {over[:5]}"
    assert not capped, f"{len(capped)} (soft limit, CPUs, w) capped though N's floor was kept, the first {capped[:5]}"


@linux
def test_ac249_an_engine_under_256_descriptors_names_its_workers_and_cpus_in_its_start_line(world):
    repo = fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    engine, _ = limited_engine(world, repo, 256)
    try:
        cpus = len(os.sched_getaffinity(0))
        w = min(cpus, 22)
        n = max(16, 256 - 64 - 8 * w)
        workers, available = f"{w} worker" + "s" * (w != 1), f"{cpus} CPU" + "s" * (cpus != 1)
        expected = (f"tessr engine {engine.pid}: serving at most {n} connections (descriptor budget 256, {workers} "
                    f"for {available})")
        lines = [line for line in log_lines(repo) if line.startswith(f"tessr engine {engine.pid}: serving at most")]
        assert lines == [expected], f"the start lines {lines}, expected [{expected!r}]"
    finally:
        engine.terminate()
        engine.wait(timeout=30)


def _citing_fixture(world) -> Path:
    """The identity fixture with `CITING_FILES` more files, each citing three sections on lines of its own, then
    SPEC-1's section 4.1 retitled: every answer names each file's verdicts."""
    repo = fixture(world)
    files = {f"docs/cite/{number:02d}.md": (f"# Note {number}\n\nNaming is SPEC-1.4.1.\n\nForms in SPEC-1.4.2.\n\n"
                                            f"Decided in DEC-3.decision.\n")
             for number in range(CITING_FILES)}
    commit(world, repo, files, "twenty files cite three sections")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "section 4.1 retitled")
    return repo


def _blames(pid: int) -> set[int]:
    """The `git blame` processes that are children of `pid` now."""
    found = set()
    for task in Path(f"/proc/{pid}/task").iterdir():
        try:
            children = (task / "children").read_text("ascii").split()
        except (FileNotFoundError, ProcessLookupError):
            continue
        for child in children:
            try:
                argv = Path(f"/proc/{child}/cmdline").read_bytes().split(b"\0")
            except (FileNotFoundError, ProcessLookupError):
                continue
            if b"blame" in argv:
                found.add(int(child))
    return found


def _check(world, repo: Path) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", "tessr", "check", "--tree", "HEAD"], cwd=repo, env=world.env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)



@linux
def test_ac249_two_cpus_serving_four_checks_run_at_most_two_blames_and_answer_as_one_check_alone(world):
    available = sorted(os.sched_getaffinity(0))
    if len(available) < 2:
        pytest.skip(f"this machine gives the tests {len(available)} CPU, AC-249 restricts the engine to 2")
    repo = _citing_fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    index = repo / ".git/tessera/index"
    shutil.rmtree(index, ignore_errors=True)
    engine, _ = limited_engine(world, repo, None, set(available[:2]))
    samples: list[set[int]] = []
    sampling = threading.Event()
    try:
        [start] = [line for line in log_lines(repo) if line.startswith(f"tessr engine {engine.pid}: serving at most")]
        assert start.endswith(" workers for 2 CPUs)") and ", 2 workers for" in start, start

        def sample() -> None:
            while not sampling.is_set():
                samples.append(_blames(engine.pid))
                time.sleep(SAMPLE_SECONDS)

        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        checks = [_check(world, repo) for _ in range(CHECKS)]
        answers = [finished(check, "tessr check --tree HEAD") for check in checks]
        sampling.set()
        sampler.join(timeout=30)
    finally:
        sampling.set()
        engine.terminate()
        engine.wait(timeout=30)
    peak = max(len(found) for found in samples)
    assert peak <= 2, f"{peak} git blame children of the engine at one sample, at most 2 expected: {samples}"
    for code, out, err in answers:
        assert b"E-ENGINE-EXHAUSTED" not in out + err and b"E-ENGINE-INTERNAL" not in out + err, (code, out, err)
    shutil.rmtree(index)
    alone = _check(world, repo)
    expected = finished(alone, "tessr check --tree HEAD")
    assert expected[0] == 1 and b"SPEC-1.4.1" in expected[2], f"the check alone answered {expected}"
    for number, answer in enumerate(answers):
        assert answer == expected, (
            f"check {number} of {CHECKS} answered exit {answer[0]}:\n{answer[1].decode()}{answer[2].decode()}\n"
            f"alone, exit {expected[0]}:\n{expected[1].decode()}{expected[2].decode()}")


def test_ac249_four_checks_served_at_once_run_every_blame_on_one_pool_of_w(world, monkeypatch):
    """Not sampled: every blame of four `check --tree HEAD` served at once by one `Service` is counted as it starts and
    as it ends, with the thread it runs on. The pool is sized 2 by the engine's start (`capacity()`
    substituted); every blame runs on a pool worker, never more than 2 at once, and on no request's thread."""
    from tessr.citations import identity
    from tessr.engine import connections, service as service_module
    from tessr.engine.connections import Capacity

    repo = _citing_fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    shutil.rmtree(repo / ".git/tessera/index", ignore_errors=True)
    monkeypatch.setattr(service_module, "capacity", lambda: Capacity(176, 256, 2, 2))
    lock = threading.Lock()
    running = [0]
    peak = [0]
    threads: set[str] = set()
    count = [0]
    real = identity.Attributor.blame

    def counted(self, *args, **kwargs):
        with lock:
            running[0] += 1
            count[0] += 1
            peak[0] = max(peak[0], running[0])
            threads.add(threading.current_thread().name)
        try:
            return real(self, *args, **kwargs)
        finally:
            with lock:
                running[0] -= 1

    monkeypatch.setattr(identity.Attributor, "blame", counted)
    try:
        service = service_module.Service(repo)
        answers: list = [None] * CHECKS
        requests = []

        def ask(slot: int) -> None:
            try:
                answers[slot] = service.check("HEAD", False, None)
            except Exception as exc:
                answers[slot] = exc

        for slot in range(CHECKS):
            requests.append(threading.Thread(target=ask, args=(slot,), name=f"request-{slot}"))
        for request in requests:
            request.start()
        for request in requests:
            request.join(timeout=300)
    finally:
        identity.POOL.size(connections.capacity().workers)
    assert isinstance(answers[0], dict) and answers[0]["errors"], f"the first check answered {answers[0]!r}"
    assert all(answer == answers[0] for answer in answers), answers
    assert count[0] >= CITING_FILES, f"{count[0]} blames for {CITING_FILES} citing files never attributed"
    assert peak[0] <= 2, f"{peak[0]} blames ran at once on a pool of 2"
    assert threads == {"tessr-blame"}, f"blames ran on the threads {sorted(threads)}, only the pool's expected"


def test_ac249_a_blame_on_a_request_s_thread_is_refused_as_a_defect(world):
    """The engine's own guard: a blame called on any thread but the pool's is `E-ENGINE-INTERNAL`, so a code path
    that escapes the pool fails every test that reaches it, whatever a sample saw."""
    from tessr.citations import identity
    from tessr.engine import connections
    from tessr.foundation.errors import TesseraError
    from tessr.foundation.gitio import Git

    repo = fixture(world)
    git = Git(repo).history()
    attributor = identity.Attributor(git, None, ["SPEC"], identity.Shallow.read(git))
    with pytest.raises(TesseraError) as raised:
        attributor.blame("docs/plan.md", [3], ["HEAD"])
    [found] = raised.value.diagnostics
    assert (found.code, found.message) == ("E-ENGINE-INTERNAL", "a blame ran outside the engine's attribution pool"), (
        raised.value)
    identity.POOL.size(connections.capacity().workers)
    on_pool = identity.POOL.run([lambda: attributor.blame("docs/plan.md", [3], ["HEAD"])])
    assert on_pool[0] and on_pool[0][0].final == 3, on_pool
