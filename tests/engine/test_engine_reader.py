"""ADR-29's object reader through the engine, every git process the engine starts counted by a `git` first on its PATH
(`support.catfile`): AC-306 (one `git cat-file --batch` per request and object store, asked object names alone, every
process ended when the answer reaches the client), AC-307 (a reader that fails replaces the request's answer with
`E-GIT`), AC-309 (each request kind's process count on the decisions fixture) and AC-312's first item (a cold request
whose reader failed writes no record though its reads carry on, and the next request answers as a fresh engine)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

from support.appending import APPEND
from support.catfile import FIRST, GitLog, decisions, edit_staged, engine_pid, is_batch
from support.lacking import WAY_OUT
from support.world import SRC, path_first, removed, write_lf, write_sitecustomize

REQUESTS = {
    "check-worktree": ("check", "--tree", "worktree", "--json"),
    "check-worktree-changed": ("check", "--tree", "worktree", "--changed", "--json"),
    "check-staged": ("check", "--tree", "staged", "--json"),
    "check-staged-changed": ("check", "--tree", "staged", "--changed", "--json"),
    "brief": ("brief", "ADR-1", "--json"),
    "resolve": ("resolve", "ADR-1", "--json"),
    "status": ("status", "--json"),
}
"""AC-306's first item: each request, its CLI arguments."""
MINT = ("mint", "adr", "x", "--json")
STATE_FIRST = "mint is not idempotent, so read the state before sending it again: tessr status && git status; then "
PRE_COMMIT = ("system", "pre-commit")
PRE_COMMIT_CALLS = 2
"""`tessr system pre-commit` is two engine requests (`cli._pre_commit`), each with its own readers."""
BOUNDS = {"check-worktree": 17, "check-worktree-changed": 19, "check-staged": 19, "check-staged-changed": 20,
          "brief": 16, "resolve": 14, "status": 15}
"""AC-309's table: each request served a second time, the Derived index warm, starts at most this many git processes."""
FULL_ID = re.compile(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?(?![0-9a-f])")
READER_SHIM = APPEND + '''import os
import threading

import tessr.foundation.gitio as gitio

_log = os.environ["TESSR_TEST_EXCHANGE_LOG"]
_ask = gitio._Reader.ask


def _logged(self, questions):
    _append(_log, f"{id(self)} {len(questions)} {threading.get_ident()}\\n")
    return _ask(self, questions)


gitio._Reader.ask = _logged
'''
"""A `sitecustomize` for AC-307's engine: each exchange with a reader (one `_Reader.ask`) is appended to a log: the
reader, its number of questions and the asking thread. Every reader keeps the product's exit bound: a relay
(`support.catfile`), four processes on Windows, can take more than half a second to exit on a loaded runner (run
49832999592)."""


class Served:
    """One request sent from the CLI door: its result and every git process the engine started for it.

    A mint is sent once its engine has been idle for as long as the mint before it took. From the third in a row by one
    clone it then pushes first, and any other fetches first (ADR-2.2, *When a mint pushes first*, conditions 3 and 4). The
    two read git in another order, so a question's number names one exchange on one of the two routes alone."""

    def __init__(self, world, clone: Path, gitlog: GitLog, argv: tuple[str, ...], env: dict[str, str] | None = None):
        gitlog.clear()
        self.argv = argv
        if argv == MINT:
            time.sleep(gitlog.last_mint)
        started = time.monotonic()
        self.result = world.tessr(clone, *argv, env={**gitlog.env, **(env or {})})
        if argv == MINT:
            gitlog.last_mint = time.monotonic() - started
        self.calls = gitlog.calls(engine_pid(clone))
        self.running = gitlog.running(self.calls)
        self.batches = [call for call in self.calls if is_batch(call)]
        self.asked = {call["pid"]: gitlog.asked(call["pid"]) for call in self.batches}

    def shown(self) -> str:
        calls = "\n".join(f"  {' '.join(call['argv'])}" for call in self.calls)
        return (f"tessr {' '.join(self.argv)}: exit {self.result.code}\nstdout:\n{self.result.out}\nstderr:\n"
                f"{self.result.err}\n{len(self.calls)} git processes:\n{calls}")


def reader_findings(served: Served, requests: int = 1) -> list[str]:
    """AC-306's rules on the git processes of `requests` engine requests."""
    found = []
    if len(served.batches) > requests:
        found.append(f"{len(served.batches)} git cat-file --batch for {requests} requests")
    for call in served.calls:
        argv = call["argv"]
        if "cat-file" in argv and not is_batch(call):
            found.append(f"git cat-file in another mode: {' '.join(argv)}")
        if "cat-file" in argv and "--batch-check" in argv:
            found.append(f"git cat-file --batch-check: {' '.join(argv)}")
        if "rev-parse" in argv and any(FULL_ID.match(word.encode("utf-8")) for word in argv[argv.index("rev-parse"):]):
            found.append(f"git rev-parse of an object id: {' '.join(argv)}")
    for pid, lines in served.asked.items():
        found += [f"a line not beginning with a full object id written to git cat-file --batch {pid}: {line!r}"
                  for line in lines if not FULL_ID.match(line)]
    found += [f"still running once answered: {' '.join(call['argv'])}" for call in served.running]
    return found


@pytest.fixture
def fixture(world) -> tuple[Path, GitLog]:
    clone = world.from_template("clone", "ac306-decisions", decisions)
    edit_staged(world, clone)
    return clone, GitLog(world.root)


def drop_index(clone: Path) -> None:
    removed(clone / ".git/tessera/index")


def test_ac306_each_request_reads_through_one_batch_asked_object_ids(world, fixture):
    clone, gitlog = fixture
    hook = {"GIT_INDEX_FILE": str((clone / ".git/index").resolve())}
    findings = []
    for name, argv in [*REQUESTS.items(), ("pre-commit", PRE_COMMIT)]:
        for cold in (True, False):
            if cold:
                drop_index(clone)
            served = Served(world, clone, gitlog, argv, hook if argv == PRE_COMMIT else None)
            assert served.result.code in (0, 1) and served.calls, served.shown()
            assert served.batches, f"{name}: no git cat-file --batch was logged\n{served.shown()}"
            findings += [f"{name} ({'cold' if cold else 'warm'}): {finding}\n{served.shown()}"
                         for finding in reader_findings(served, PRE_COMMIT_CALLS if argv == PRE_COMMIT else 1)]
    assert findings == [], "\n\n".join(findings)
    status = Served(world, clone, gitlog, ("system", "engine", "status", "--json"))
    assert status.result.code == 0 and not [call for call in status.calls if "cat-file" in call["argv"]], \
        status.shown()


def test_ac306_seven_requests_at_once_start_at_most_seven_batches_none_left_running(world, fixture):
    clone, gitlog = fixture
    for argv in REQUESTS.values():
        assert Served(world, clone, gitlog, argv).result.code in (0, 1)
    gitlog.clear()
    pid = engine_pid(clone)
    env = {**world.env, **gitlog.env}
    procs = [subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=clone, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) for argv in REQUESTS.values()]
    outcomes = [proc.communicate(timeout=120) + (proc.returncode,) for proc in procs]
    calls = gitlog.calls(pid)
    batches = [call for call in calls if is_batch(call)]
    shown = "\n".join(f"  {' '.join(call['argv'])}" for call in calls)
    assert all(code in (0, 1) for _, _, code in outcomes), outcomes
    assert len(batches) <= len(REQUESTS) == 7, f"{len(batches)} git cat-file --batch for seven requests:\n{shown}"
    assert gitlog.running(batches) == [], f"still running once every answer was received:\n{shown}"


def test_ac309_each_request_starts_no_more_git_processes_than_its_bound(world, fixture):
    clone, gitlog = fixture
    over = []
    for name, argv in REQUESTS.items():
        Served(world, clone, gitlog, argv)
        served = Served(world, clone, gitlog, argv)
        assert served.result.code in (0, 1), served.shown()
        if len(served.calls) > BOUNDS[name]:
            over.append(f"{name}: {len(served.calls)} git processes, the bound {BOUNDS[name]}\n{served.shown()}")
    assert over == [], "\n\n".join(over)


def refused(served: Served) -> list[str]:
    """AC-307's answer to a failed reader: `E-GIT`, exit 2, at `git cat-file`, and nothing besides the error on standard
    output; no process left running."""
    found = []
    if served.result.code != 2:
        found.append(f"exit {served.result.code}, not 2")
    try:
        answer = json.loads(served.result.out)
    except json.JSONDecodeError:
        return found + ["standard output is not one JSON answer"]
    error = answer.get("error") if isinstance(answer, dict) else None
    if not isinstance(error, dict) or error.get("code") != "E-GIT" or error.get("location") != "git cat-file":
        found.append(f"not E-GIT at git cat-file: {error}")
    extra = sorted(set(answer) - {"error", "exit", "coordinate", "engine_version"}) if isinstance(answer, dict) else []
    if extra:
        found.append(f"fields besides the error's: {extra}")
    found += [f"still running once answered: {' '.join(call['argv'])}" for call in served.running]
    return found


def exchanges(world, clone: Path, gitlog: GitLog, argv: tuple[str, ...]) -> dict[str, list[int]]:
    """The request served once, the real git: each reader's exchanges, its number of questions each, from the log
    `READER_SHIM` writes, checked against what each `git cat-file --batch` was asked."""
    gitlog.case(None)
    log = Path(gitlog.env["TESSR_TEST_EXCHANGE_LOG"])
    log.unlink(missing_ok=True)
    served = Served(world, clone, gitlog, argv)
    assert served.batches, served.shown()
    logged = [line.split() for line in log.read_text("ascii").splitlines()]
    assert len({thread for _, _, thread in logged}) == 1, (
        f"the request's exchanges came from several threads, whose order may differ from one run to the next and "
        f"leave an exchange unreached: {logged}")
    sizes: dict[str, list[int]] = {}
    for reader, size, _ in logged:
        sizes.setdefault(reader, []).append(int(size))
    assert sorted(map(sum, sizes.values())) == sorted(len(lines) for lines in served.asked.values()), (
        f"the exchanges logged ({sizes}) do not add up to the questions each git cat-file --batch was asked "
        f"({ {pid: len(lines) for pid, lines in served.asked.items()} })")
    return sizes


def exchange_starts(world, clone: Path, gitlog: GitLog, argv: tuple[str, ...]) -> list[int]:
    """Every k at which one of the request's exchanges with a reader begins, each reader's questions numbered from 0 as
    the relay counts them, the engine warm: the request served twice, then twice more, each reader's exchanges the
    same both times (a k past a run's last question would fail nothing). A failure at any k fails the exchange holding
    that k, raised at that exchange's call; the call sites are the exchanges, so these k reach every one of them. That
    a failure at any other position within an exchange fails it the same way is the reader's own, proven in this
    process (`test_gitio_reader.test_ac307_a_reader_failing_at_any_question_of_any_exchange_fails_its_request`)."""
    gitlog.case(None)
    for _ in range(2):
        Served(world, clone, gitlog, argv)
    first, second = (sorted(exchanges(world, clone, gitlog, argv).values()) for _ in range(2))
    assert first == second, f"the warm request's exchanges differ from one run to the next: {first}, then {second}"
    starts = set()
    for each in first:
        starts.update(sum(each[:index]) for index in range(len(each)))
    return sorted(starts)


def unchanged_after(world, clone: Path, gitlog: GitLog, name: str, argv: tuple[str, ...]) -> list[str]:
    """After a case: the same request, the real git, answers what a freshly started engine answers."""
    gitlog.case(None)
    warm = Served(world, clone, gitlog, argv).result
    world.tessr(clone, "system", "engine", "stop")
    fresh = Served(world, clone, gitlog, argv).result
    if (warm.code, warm.out) != (fresh.code, fresh.out):
        return [f"{name}: after the case, exit {warm.code}\n{warm.out}\na fresh engine, exit {fresh.code}\n{fresh.out}"]
    return []


def reader_shim(gitlog: GitLog, directory: Path) -> None:
    """The engine `gitlog.env` starts runs `READER_SHIM`, its log in `directory`."""
    directory.mkdir()
    write_sitecustomize(directory, READER_SHIM)
    gitlog.env["PYTHONPATH"] = path_first(directory, gitlog.env["PYTHONPATH"])
    gitlog.env["TESSR_TEST_EXCHANGE_LOG"] = str(directory / "exchanges.log")


CASES = (("halfway", 0), ("header", 0), ("exit", 0))
"""AC-307's failing cases besides the first k answers relayed: an object's bytes cut halfway, a header out of protocol,
and exit 1 once the input is closed. A relay that answered every question and then exits late, or never, fails nothing
(`hang`, `exit-late`, `late`)."""
QUOTED = {"die": ("fatal: injected",), "halfway": ("fatal: injected",), "exit": ("fatal: injected",),
          "header": ("fatal: injected", "tessr-injected-header")}
"""What `found` quotes in each case: git's standard error, and the header out of protocol."""
LATE_LINE = re.compile(r"^\S+ tessr engine \d+: git cat-file --batch serving (?P<request>\S+ \S+) had not exited "
                       r"(?P<seconds>\S+) s after its input was closed, having answered every question: ended with its "
                       r"processes, and the answer served; (?P<said>[^;]*)(?:; (?P<since>\d+) readers? ended late since "
                       r"the line before)?$")
"""ADR-29.2.2's engine-log line about a reader ended late: the request it served, the seconds waited, git's standard
error, and after the first line the readers ended since the line before."""
RESOLVE_REQUEST = "POST /v1/resolve"
"""The method and path `tessr resolve` is served by."""
LATE_RECEIVED_SECONDS = 3.0
"""AC-307: the answer of a request whose reader never exits is received this long at most after that reader's input
is closed."""


def case_findings(served: Served, mode: str) -> list[str]:
    found = refused(served)
    if not found:
        error = json.loads(served.result.out)["error"]
        found += [f"found does not quote {words}: {error['found']}" for words in QUOTED[mode]
                  if words not in error["found"]]
    return found


def first_and_last(starts: list[int]) -> list[int]:
    """ADR-29.2.2's engine sweep: a failure at the request's first exchange and one at its last. What a call site does
    with a failure at any exchange between them reaches no answer (`serve` replaces it) and no store (each drops a write
    made once the failure is recorded, proven store by store in `test_service_stores`)."""
    return sorted({starts[0], starts[-1]})


@pytest.mark.parametrize("name", list(REQUESTS))
def test_ac307_a_reader_that_fails_makes_every_read_answer_e_git(world, fixture, tmp_path, name):
    clone, gitlog = fixture
    reader_shim(gitlog, tmp_path / "shim")
    argv = REQUESTS[name]
    findings = []
    for mode, k in [*(("die", k) for k in first_and_last(exchange_starts(world, clone, gitlog, argv))), *CASES]:
        gitlog.case(mode, k)
        served = Served(world, clone, gitlog, argv)
        findings += [f"{name}, {mode} {k}: {finding}\n{served.shown()}" for finding in case_findings(served, mode)]
    findings += unchanged_after(world, clone, gitlog, name, argv)
    assert findings == [], "\n\n".join(findings)


def late_lines(clone: Path) -> list[str]:
    """The engine log's lines about a reader ended late, in the order written."""
    log = clone / ".git/tessera/engine.log"
    text = log.read_text("utf-8") if log.exists() else ""
    return [line for line in text.splitlines() if "git cat-file --batch serving" in line]


def served_as_real_git(world, clone: Path, gitlog: GitLog, mode: str) -> tuple[Served, list[str]]:
    """`tessr resolve` served by the real git, then with the relay in `mode`: the second request, and how its answer
    differs from the first's (AC-307: exactly what it answers with the real git, its exit code that answer's)."""
    gitlog.case(None)
    real = Served(world, clone, gitlog, REQUESTS["resolve"])
    gitlog.case(mode)
    served = Served(world, clone, gitlog, REQUESTS["resolve"])
    gitlog.case(None)
    differs = [] if (served.result.code, served.result.out) == (real.result.code, real.result.out) else [
        f"answered exit {served.result.code}, the real git exit {real.result.code}:\n{served.result.out}\n"
        f"the real git's:\n{real.result.out}"]
    return served, differs


def test_ac307_a_reader_that_never_exits_is_ended_within_its_request_and_its_answer_served(world, fixture):
    """A relay that answers every question and never exits: the request answers what the real git gives, at most
    `LATE_RECEIVED_SECONDS` after each relay's input is closed, nothing it started still running, and the engine log
    holds one line naming the reader, the request and the 1 s waited, git having said nothing."""
    clone, gitlog = fixture
    before = late_lines(clone)
    served, problems = served_as_real_git(world, clone, gitlog, "hang")
    received = time.time()
    for call in served.batches:
        closed = gitlog.closed(call["pid"])
        if closed is None:
            problems.append(f"the input of git cat-file --batch {call['pid']} was never closed")
        elif received - closed > LATE_RECEIVED_SECONDS:
            problems.append(f"received {received - closed:.1f} s after the input of git cat-file --batch {call['pid']} "
                            f"was closed, more than {LATE_RECEIVED_SECONDS:g} s")
    problems += [f"still running once answered: {' '.join(call['argv'])}" for call in served.running]
    lines = late_lines(clone)[len(before):]
    matched = [LATE_LINE.match(line) for line in lines]
    if len(lines) != 1 or matched[0] is None or (matched[0]["request"], matched[0]["seconds"], matched[0]["said"]) != (
            RESOLVE_REQUEST, "1", "no output from git"):
        problems.append(f"the engine log's lines about a reader ended late, not one naming {RESOLVE_REQUEST} and 1 s "
                        f"with no output from git: {lines}")
    assert problems == [], "\n".join(problems) + f"\n{served.shown()}"


def test_ac307_a_reader_that_answered_everything_then_exits_1_after_two_seconds_is_served(world, fixture):
    """A relay that answers every question, then says `fatal: injected` and exits 1 two seconds after its input is
    closed: its status comes after the 1 s the reader is given, so the request answers what the real git gives."""
    clone, gitlog = fixture
    served, problems = served_as_real_git(world, clone, gitlog, "exit-late")
    problems += [f"still running once answered: {' '.join(call['argv'])}" for call in served.running]
    assert problems == [], "\n".join(problems) + f"\n{served.shown()}"


def test_ac307_a_reader_that_exits_late_answers_as_one_that_exits_at_once(world, fixture, tmp_path):
    """A relay that exits 0 a second after its input is closed and its git has exited fails nothing: whether it exits
    within the 1 s it is given or is ended then, the request answers what it answers with a reader that exits at once."""
    clone, gitlog = fixture
    reader_shim(gitlog, tmp_path / "shim")
    served, problems = served_as_real_git(world, clone, gitlog, "late")
    assert problems == [], "\n".join(problems) + f"\n{served.shown()}"


@pytest.mark.slow
def test_ac307_a_reader_late_on_every_request_adds_at_most_one_line_a_minute(world, fixture):
    """The `hang` relay on every request of a 2-minute run: the engine log's lines about a reader ended late are at
    least 60 s apart, and each after the first counts the readers ended since the one before, which add up to every
    reader the run ended but those of the requests answered since the last line was written."""
    clone, gitlog = fixture
    Served(world, clone, gitlog, REQUESTS["resolve"])
    before = late_lines(clone)
    gitlog.case("hang")
    received: list[tuple[float, int]] = []
    start = time.monotonic()
    while time.monotonic() - start < 120:
        served = Served(world, clone, gitlog, REQUESTS["resolve"])
        assert served.result.code == 0 and served.running == [], served.shown()
        received.append((time.time(), len(served.batches)))
    gitlog.case(None)
    lines = late_lines(clone)[len(before):]
    matched = [LATE_LINE.match(line) for line in lines]
    assert lines and None not in matched, f"lines not of the shape of a reader ended late: {lines}"
    times = [datetime.fromisoformat(line.split(" ", 1)[0].replace("Z", "+00:00")) for line in lines]
    gaps = [(later - earlier).total_seconds() for earlier, later in zip(times, times[1:])]
    counted = [int(match["since"]) for match in matched[1:] if match["since"] is not None]
    problems = [f"two lines {gap:.1f} s apart" for gap in gaps if gap < 60]
    if matched[0]["since"] is not None or len(counted) != len(lines) - 1:
        problems.append("the first line counts readers, or a later one counts none")
    ended = sum(readers for _, readers in received)
    since_last = sum(readers for at, readers in received if at >= times[-1].timestamp())
    if not 0 <= ended - (1 + sum(counted)) <= since_last:
        problems.append(f"{ended} readers ended, the lines count {1 + sum(counted)}, and {since_last} were ended in "
                        "the requests answered since the last line")
    assert problems == [], "\n".join(problems) + "\n" + "\n".join(lines)


def failed_mint(world, clone: Path, gitlog: GitLog, mode: str, k: int, only: int | None = None) -> tuple[int, Served]:
    """The numbers granted before a mint whose reader fails as `mode` says, and that mint. One mint asks fewer questions
    than another now and then (a loaded runner, run 51790359923): a reader that dies after `k` answers fails nothing where
    no reader was asked more, so the mint is sent again."""
    for _ in range(3):
        before = granted(world, clone, gitlog)
        gitlog.case(mode, k, only)
        served = Served(world, clone, gitlog, MINT)
        if mode != "die" or served.result.code != 0 or max(map(len, served.asked.values())) > k:
            return before, served
    raise AssertionError(f"three mints asked no reader more than {k} questions, so none of them failed\n{served.shown()}")


def test_ac307_a_mint_whose_reader_fails_names_its_phase(world, fixture, tmp_path):
    clone, gitlog = fixture
    reader_shim(gitlog, tmp_path / "shim")
    mint = MINT
    findings = []
    phases = set()
    gitlog.case(None)  # each reader in turn: they are not closed in the order they start, and one alone is the mint's last
    readers = len(Served(world, clone, gitlog, mint).batches)
    cases = [("die", k, None) for k in first_and_last(exchange_starts(world, clone, gitlog, mint))]
    for mode, k, only in [*cases, *((mode, k, None) for mode, k in CASES), *(("exit", 0, n) for n in range(1, readers + 1))]:
        before, served = failed_mint(world, clone, gitlog, mode, k, only)
        problems = case_findings(served, mode)
        error = json.loads(served.result.out).get("error", {}) if not problems else {}
        phase = "after" if "after mint completed" in error.get("found", "") else \
            "while" if "while mint ran" in error.get("found", "") else None
        if not problems and phase is None:
            problems.append(f"found names no phase: {error.get('found')}")
        if not problems and not re.fullmatch(f"{re.escape(STATE_FIRST)}{WAY_OUT.pattern}", error.get("next", "")):
            problems.append(f"next is not to read the state first, then the store's way out: {error.get('next')}")
        if phase == "after" and granted(world, clone, gitlog) != before + 1:
            problems.append(f"tessr status shows no grant: {before} before, {granted(world, clone, gitlog)} now")
        phases.add(phase)
        findings += [f"mint, {mode} {k}: {problem}\n{served.shown()}" for problem in problems]
    assert findings == [], "\n\n".join(findings)
    assert phases == {"while", "after"}, f"the cases failed in these phases only: {phases}"
    gitlog.case(None)
    last = Served(world, clone, gitlog, mint)
    assert last.result.code == 0, last.shown()


def granted(world, clone: Path, gitlog: GitLog) -> int:
    """The counter `tessr status` shows for the `adr` registry, read with the real git."""
    gitlog.case(None)
    result = world.tessr(clone, "status", "--json", env=gitlog.env)
    assert result.code in (0, 1), result.out + result.err
    registries = json.loads(result.out)["registries"]
    return next(item for item in registries if item["registry"] == "adr")["counter"]


CAUGHT_SHIM = '''import os
import threading

import tessr.foundation.gitio as gitio

_objects = gitio.Git.objects
_serve = gitio.serve
_started_by = gitio.started_by
_outside = {}
_lock = threading.Lock()


def _caught(self, questions):
    scope = gitio._SCOPE.get()
    if scope is None:
        return _objects(self, questions)
    if scope.failed() is None:
        try:
            return _objects(self, questions)
        except gitio.ReaderFailed:
            pass
    with _lock:
        outside = _outside.setdefault(scope, gitio.Scope())
    token = gitio._SCOPE.set(outside)
    try:
        return _objects(self, questions)
    finally:
        gitio._SCOPE.reset(token)


def _served(job, phase=None):
    def run():
        scope = gitio._SCOPE.get()
        try:
            return job()
        finally:
            with _lock:
                outside = _outside.pop(scope, None)
            if outside is not None:
                outside.close()

    return _serve(run, phase)


def _straight(path, args, env):
    program, env = _started_by(path, args, env)
    return (program if "cat-file" in args else os.environ["TESSR_TEST_REAL_GIT"]), env


gitio.Git.objects = _caught
gitio.serve = _served
gitio.started_by = _straight
'''
"""A `sitecustomize` for AC-312's engine: each object read of a request whose reader has failed, the failing one
included, is answered outside the request, by a scope of its own that the request keeps until it ends, as a call site
that caught the failure and read the objects another way would answer it: one reader per view for the rest of the
request, ended before its answer, as the request's own would have been. So the request computes what it computes
without a failure, and every write it makes once the failure is recorded is a write the stores must drop
(ADR-29.2.2); without such a call site, a failure ends the computation before any write, and no write follows it to
prove the guard. A scope per read instead started a reader, and asked the clone's remembered facts again, for every
read: about 400 git processes for one cold `check` (measured 2026-11-20), each through the `git` shim's interpreter.
The facts that outlive a request are still asked again, since a store drops what a failed request writes: 439 processes
for `check --tree worktree --changed` on Windows, 90 s through that interpreter, the answer's whole bound (run
51803326272). So a git that is no reader starts straight, and `GitLog` logs the readers alone."""


def caught_shim(gitlog: GitLog, directory: Path) -> None:
    """The engine `gitlog.env` starts runs `CAUGHT_SHIM`."""
    directory.mkdir()
    write_sitecustomize(directory, CAUGHT_SHIM)
    gitlog.env["PYTHONPATH"] = path_first(directory, gitlog.env["PYTHONPATH"])


def index_records(clone: Path) -> list[str]:
    """Every record the Derived index holds, by its path under the index's directory: `<build>/<kind>/<digest>.json`.
    The build's other files, such as the `PRUNED` file an engine's start writes, are no record."""
    root = clone / ".git/tessera/index"
    return [path.relative_to(root).as_posix() for path in sorted(root.glob("*/*/*.json")) if path.is_file()]


@pytest.mark.parametrize("name", [*REQUESTS, "mint"])
def test_ac312_a_cold_request_whose_reader_failed_writes_no_record_though_its_reads_carry_on(
        world, fixture, tmp_path, name):
    """AC-312's first item: the engine stopped and the Derived index deleted, so the request computes and would write
    every record it reads; a relay that fails its first exchange, then every later read answered outside the request
    (`CAUGHT_SHIM`). The request answers `E-GIT`, the Derived index holds no record after it, and the next request
    served with the real git answers byte for byte what a freshly started engine answers. After a mint, that next
    request is `check --tree worktree`: a mint sent again would mint another number."""
    clone, gitlog = fixture
    caught_shim(gitlog, tmp_path / "shim")
    argv = MINT if name == "mint" else REQUESTS[name]
    after_argv = REQUESTS["check-worktree"] if name == "mint" else argv
    world.tessr(clone, "system", "engine", "stop")
    drop_index(clone)
    gitlog.case("die-once")
    served = Served(world, clone, gitlog, argv)
    assert served.batches, served.shown()
    found = case_findings(served, "die") + [f"written {path}" for path in index_records(clone)]
    findings = [f"{name}: {finding}\n{served.shown()}" for finding in found]
    findings += unchanged_after(world, clone, gitlog, name, after_argv)
    assert findings == [], "\n\n".join(findings)


HOLDING_SHIM = """import tempfile

_mkstemp, _held = tempfile.mkstemp, []


def _holding(*args, **kwargs):
    fd, path = _mkstemp(*args, **kwargs)
    if str(kwargs.get("prefix")).startswith("tessr-objects-"):
        _held.append(open(path, "rb"))
    return fd, path


tempfile.mkstemp = _holding
"""
"""A `sitecustomize` whose process holds each scratch file open until it ends, as an antivirus can on Windows."""


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses to delete a file that a process holds open")
def test_a_check_answers_alike_while_another_handle_holds_its_scratch_files(world, tmp_path):
    clone = world.from_template("clone", "ac306-decisions", decisions)
    plain = world.tessr(clone, *REQUESTS["check-worktree"])
    world.tessr(clone, "system", "engine", "stop")
    write_sitecustomize(tmp_path / "holding", HOLDING_SHIM)
    held = world.tessr(clone, *REQUESTS["check-worktree"],
                       env={"PYTHONPATH": path_first(tmp_path / "holding", str(SRC))})
    assert (held.code, held.out) == (plain.code, plain.out), held
    log = (clone / ".git/tessera/engine.log").read_text("utf-8")
    assert "tessr-objects-" in log, log


LEAVING_SHIM = """import os
import shutil

import tessr.foundation.runtime

tessr.foundation.runtime.RETRY_SECONDS = 0


def _refusing(real):
    def delete(path, *args, **kwargs):
        if os.path.basename(path).startswith("tessr-objects-"):
            raise PermissionError(13, "held by another process", str(path))
        return real(path, *args, **kwargs)
    return delete


os.unlink, shutil.rmtree = _refusing(os.unlink), _refusing(shutil.rmtree)
"""
"""A `sitecustomize` whose process is refused the deletion of every scratch file and folder, at once."""


def test_an_adopt_answers_what_it_did_while_no_scratch_file_can_be_deleted(world, tmp_path):
    clone = world.from_template("clone", "ac306-decisions", decisions)
    world.tessr(clone, "system", "engine", "stop")
    document = clone / FIRST.replace("-1.", "-7.")
    write_lf(document, "# A decision of before\n\nIts text.\n")
    write_sitecustomize(tmp_path / "leaving", LEAVING_SHIM)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    env = {"PYTHONPATH": path_first(tmp_path / "leaving", str(SRC)), **dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(scratch))}
    adopted = world.tessr(clone, "adopt", document.relative_to(clone).as_posix(), "--json", env=env)
    assert adopted.code == 0, adopted
    (granted,) = adopted.json()["registries"]
    assert [row["number"] for row in granted["adopted"]] == [7], adopted
    left = [path.name for path in scratch.iterdir() if path.name.startswith("tessr-objects-")]
    log = (clone / ".git/tessera/engine.log").read_text("utf-8")
    assert left and all(name in log for name in left), (left, log)
    assert world.tessr(clone, "check", env=env).code == 0
