"""The pytest half of the whole campaign: a pytest process that collects the suite once and forks for each mutant.

usage: python3 -m pytest -p whole_worker ... , with WHOLE_IN and WHOLE_OUT two inherited descriptors (whole_run.py
starts it; nobody else does)

It stands in for pytest's own test loop. Once the suite is collected it says `ready`, then reads one JSON job a line on
WHOLE_IN and answers one JSON line on WHOLE_OUT. A job is {"tests": [node ids], "limits": [seconds, one a test],
"base": the scratch directory, "first": seconds added to the first limit, "enough": seconds after which no further test starts, "plants": [{"file": a mutated file, "code": its
bytecode file, "functions": [[name, first line], ...]}, ...]}. The job runs in a fork: its tests in the order given,
until the first that fails.

Why a fork sees the mutant, though this process imported the unmutated package:
- every process a test starts (the command line, an engine, a pool's worker) imports the package from the copy's disk,
  where the runner wrote the mutant;
- in the fork itself, each function object that holds the mutated function's code is given the code compiled from the
  mutated file, so a module that imported the function by name runs the mutant too;
- a line outside every function, a default value, a decorator and a function that ran before the fork (while the package
  or a test file was imported) have already had their effect here. Those are never sent as a job: `ready` lists the
  functions that ran, and the runner starts a fresh pytest for them, which this module only reports for.

A job with "fresh" does that: its fork becomes a new pytest over the job's tests, bounded, followed and swept like any
other. With WHOLE_IN empty this module is that run's reporter: it writes the same events and changes nothing.
"""

from __future__ import annotations

import ctypes
import gc
import json
import marshal
import os
import resource
import select
import signal
import sys
import time
from pathlib import Path

import pytest

SOURCE = os.environ.get("WHOLE_SRC", "")
"""The copy's `src/tessr/`, with its last slash."""
IN = int(os.environ["WHOLE_IN"]) if os.environ.get("WHOLE_IN") else None
OUT = int(os.environ["WHOLE_OUT"]) if os.environ.get("WHOLE_OUT") else None
DATA = 4 << 30
"""Of private writable memory a process: `RLIMIT_AS` would refuse the start of node, which reserves far more than it uses."""
FILE_SIZE = 1 << 30
RESIDENT = 4 << 30
PROCESSES = 400
TICK = 0.01
_environment = dict(os.environ)
_ran: set[tuple[str, int]] = set()
_report = {"to": None}


def _say(descriptor: int, answer: dict) -> None:
    left = (json.dumps(answer) + "\n").encode()
    while left:
        left = left[os.write(descriptor, left):]


def _started(code, _offset):
    if SOURCE and code.co_filename.startswith(SOURCE):
        _ran.add((code.co_filename[len(SOURCE):], code.co_firstlineno))
    return sys.monitoring.DISABLE


if IN is not None:
    sys.monitoring.use_tool_id(4, "whole")
    sys.monitoring.register_callback(4, sys.monitoring.events.PY_START, _started)
    sys.monitoring.set_events(4, sys.monitoring.events.PY_START)


def limited() -> None:
    """The bounds on what a mutant may take, inherited by all it starts."""
    resource.setrlimit(resource.RLIMIT_DATA, (DATA, DATA))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE, FILE_SIZE))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def processes() -> dict[int, tuple[int, int]]:
    """Every process: its parent, and its resident memory in bytes."""
    found = {}
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open(f"/proc/{name}/stat", "rb") as stat:
                    fields = stat.read().rpartition(b")")[2].split()
            except OSError:
                continue
            found[int(name)] = int(fields[1]), int(fields[21]) * 4096
    return found


def descendants(top: int) -> dict[int, int]:
    """The processes below `top`, each with its resident memory."""
    table, below = processes(), {}
    children: dict[int, list[int]] = {}
    for pid, (parent, _) in table.items():
        children.setdefault(parent, []).append(pid)
    pending = [top]
    while pending:
        for pid in children.get(pending.pop(), ()):
            below[pid] = table[pid][1]
            pending.append(pid)
    return below


def adopt_orphans() -> None:
    """A daemon that a test leaves becomes this process's child, so that the sweep finds it by its parent."""
    if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_CHILD_SUBREAPER)")


def reaped() -> None:
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        pass


def spent() -> float:
    """The CPU seconds of every process below this one that has ended."""
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


def swept() -> None:
    """Ends every process below this one, until none is left."""
    for _ in range(500):
        below = descendants(os.getpid())
        if not below:
            return
        for pid in below:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(0.002)
        reaped()
    raise RuntimeError("processes outlive SIGKILL")


# ---------------------------------------------------------------------------------------------- what a test reports


def _short(report) -> str:
    text = getattr(getattr(report.longrepr, "reprcrash", None), "message", None) or str(report.longrepr or "")
    return " / ".join(line.strip() for line in text.strip().splitlines()[:3])[:300]


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logstart(nodeid, location):
    if _report["to"] is not None:
        _say(_report["to"], {"start": nodeid})


def pytest_collectreport(report):
    if IN is None and OUT is not None and report.failed:
        _say(OUT, {"red": report.nodeid, "when": "collect", "said": _short(report)})


def pytest_sessionfinish(session, exitstatus):
    if IN is None and OUT is not None and exitstatus == 0:
        _say(OUT, {"done": True})


@pytest.hookimpl(trylast=True)
def pytest_runtest_logreport(report):
    if _report["to"] is None:
        return
    if report.failed:
        _say(_report["to"], {"red": report.nodeid, "when": report.when, "said": _short(report)})
    elif report.when == "teardown" or report.skipped:
        _say(_report["to"], {"end": report.nodeid, "when": report.when, "skipped": report.skipped})


# --------------------------------------------------------------------------------------------------- the forking loop


def _functions() -> dict[tuple[str, str, int], list]:
    found: dict[tuple[str, str, int], list] = {}
    for thing in gc.get_objects():
        if type(thing) is type(_functions):
            code = thing.__code__
            if code.co_filename.startswith(SOURCE):
                key = code.co_filename[len(SOURCE):], code.co_qualname, code.co_firstlineno
                found.setdefault(key, []).append(thing)
    return found


def _codes(code, wanted: set[tuple[str, int]]):
    for constant in code.co_consts:
        if hasattr(constant, "co_code"):
            if (constant.co_qualname, constant.co_firstlineno) in wanted:
                yield constant
            yield from _codes(constant, wanted)


def _planted(plants: list[dict], functions: dict) -> str:
    """Gives each mutated function its new code; why it cannot, or the empty text."""
    for plant in plants:
        with open(plant["code"], "rb") as compiled:
            module = marshal.loads(compiled.read()[16:])
        wanted = {(name, line) for name, line in plant["functions"]}
        met = set()
        for code in _codes(module, wanted):
            met.add((code.co_qualname, code.co_firstlineno))
            for function in functions.get((plant["file"], code.co_qualname, code.co_firstlineno), ()):
                if function.__code__.co_freevars != code.co_freevars:
                    return f"{code.co_qualname}: other free variables"
                function.__code__ = code
        if met != wanted:
            return f"no code for {sorted(wanted - met)}"
    return ""


def _become_fresh(job: dict, out: int) -> None:
    """This fork made a pytest of its own, which imports everything from the copy's disk."""
    os.setsid()
    limited()
    null = os.open(os.devnull, os.O_RDWR)
    for stream in (0, 1, 2):
        os.dup2(null, stream)
    os.set_inheritable(out, True)
    os.execve(sys.executable, [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "-p",
                               "whole_worker", "-o", "tmp_path_retention_policy=all", "--basetemp", job["base"],
                               *job["tests"]],
              {**_environment, "WHOLE_IN": "", "WHOLE_OUT": str(out)})


def _run_in_fork(session, items: dict, functions: dict, job: dict, out: int) -> None:
    from _pytest.main import pytest_runtestloop as loop
    os.setsid()
    limited()
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    why = _planted(job["plants"], functions)
    if why:
        _say(out, {"unsound": why})
        return
    wire = sys.modules.get("tessr.foundation.wire")
    if wire is not None:
        wire.own_build.cache_clear()  # the one thing kept in a process that is read from the package's files
    capture = session.config.pluginmanager.getplugin("capturemanager")
    capture.stop_global_capturing()
    capture.start_global_capturing()
    factory = session.config._tmp_path_factory
    factory._basetemp, factory._given_basetemp, factory._retention_policy = None, Path(job["base"]), "all"
    session.items = [items[test] for test in job["tests"]]
    session.testscollected, session.testsfailed = len(session.items), 0
    session.shouldstop = session.shouldfail = False
    session.config.option.maxfail = 1
    _report["to"] = out
    try:
        loop(session)
    except (session.Failed, session.Interrupted):
        pass
    _say(out, {"done": True})


def watched(pid: int, events: int, limits: list[float], first: float, fresh: bool, enough: float) -> dict:
    """Follows a run by its events until it ends, a test is red, a test passes its limit, or it takes too much."""
    answer: dict = {"verdict": "survived", "times": []}
    begun = time.monotonic()
    buffer, at, told, looked, open_ = b"", None, begun, begun, True
    index = -1
    while open_:
        now = time.monotonic()
        reaped()
        if select.select([events], [], [], TICK)[0]:
            data = os.read(events, 1 << 16)
            open_ = bool(data)
            buffer += data
        *rows, buffer = buffer.split(b"\n")
        for row in rows:
            event = json.loads(row)
            if "start" in event:
                index, at, told = index + 1, event["start"], now
            elif "end" in event:
                if event["when"] == "teardown":
                    answer["times"].append(round(now - told, 3))
                    at, told = None, now
                    if now - begun > enough:
                        return answer | {"met": index + 1, "cut": True}
            elif "red" in event:
                return answer | {"verdict": "killed", "by": event["red"], "when": event["when"], "said": event["said"],
                                 "met": index + 1}
            elif "unsound" in event:
                return answer | {"verdict": "unsound", "said": event["unsound"], "met": 0}
            elif "done" in event:
                return answer | {"met": index + 1}
        limit = limits[min(max(index, 0), len(limits) - 1)] + (first if index <= 0 else 0)
        if now - told > limit:
            return answer | {"verdict": "timeout", "by": at, "said": f"past {limit:.0f} s", "met": index + 1}
        if now - looked > 1:
            looked = now
            below = descendants(pid)
            if sum(below.values()) > RESIDENT or len(below) > PROCESSES:
                return answer | {"verdict": "killed", "by": at, "when": "bound", "met": index + 1,
                                 "said": f"{len(below)} processes, {sum(below.values()) >> 20} MiB"}
    if fresh and index < 0:
        return answer | {"verdict": "killed", "by": "", "when": "import", "said": "pytest cannot start", "met": 0}
    return answer | {"verdict": "died", "by": at, "said": "the test process ended", "met": index + 1}


@pytest.hookimpl(tryfirst=True)
def pytest_runtestloop(session):
    if IN is None:
        _report["to"] = OUT
        limited()
        return None
    sys.monitoring.set_events(4, 0)
    sys.monitoring.free_tool_id(4)
    adopt_orphans()
    items = {item.nodeid: item for item in session.items}
    functions = _functions()
    gc.collect()
    gc.freeze()
    _say(OUT, {"ready": sorted(items), "ran": sorted(_ran), "errors": session.testsfailed})
    with open("/dev/null") as _, os.fdopen(IN, "rb", closefd=False) as jobs:
        for line in jobs:
            job = json.loads(line)
            missing = [test for test in job["tests"] if test not in items]
            if missing:
                _say(OUT, {"verdict": "unsound", "said": f"not collected: {missing[:3]}", "met": 0})
                continue
            begun, used = time.monotonic(), spent()
            events, write = os.pipe()
            pid = os.fork()
            if pid == 0:
                try:
                    os.close(events)
                    if job.get("fresh"):
                        _become_fresh(job, write)
                    _run_in_fork(session, items, functions, job, write)
                except BaseException as broken:  # the answer must be written whatever a mutant raises
                    try:
                        _say(write, {"red": "", "when": "loop", "said": repr(broken)[:300]})
                    except OSError:
                        pass
                finally:
                    os._exit(0)
            os.close(write)
            answer = watched(os.getpid(), events, job["limits"], job.get("first", 30), bool(job.get("fresh")),
                             job.get("enough", 1e9))
            os.close(events)
            swept()
            _say(OUT, answer | {"seconds": round(time.monotonic() - begun, 3), "cpu": round(spent() - used, 2)})
    os._exit(0)
