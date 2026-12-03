"""AC-190: an engine a client starts on Windows is detached from it: it has no console window of its own, survives a
CTRL_C_EVENT sent to the console the client ran in, and survives the client's job object being closed
(`CREATE_BREAKAWAY_FROM_JOB`); where the job forbids breaking away, the client still starts an engine."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import pytest

from support.world import local_repo_with, within
from tessr.foundation.lock import held

pytestmark = pytest.mark.skipif(os.name != "nt", reason="console windows, CTRL_C_EVENT and job objects are Windows's")

TIMEOUT = 60
SURVIVAL_SECONDS = 2.0
HELPER = r'''
import ctypes, json, subprocess, sys, time
from ctypes import wintypes

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x00000800
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
EXTENDED_LIMIT_INFORMATION = 9


class Basic(ctypes.Structure):
    _fields_ = [("per_process_time", ctypes.c_int64), ("per_job_time", ctypes.c_int64), ("flags", wintypes.DWORD),
                ("minimum_working_set", ctypes.c_size_t), ("maximum_working_set", ctypes.c_size_t),
                ("active_processes", wintypes.DWORD), ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                ("scheduling", wintypes.DWORD)]


class Counters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in ("reads", "writes", "others", "read_bytes", "write_bytes",
                                                     "other_bytes")]


class Extended(ctypes.Structure):
    _fields_ = [("basic", Basic), ("io", Counters), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process_memory", ctypes.c_size_t),
                ("peak_job_memory", ctypes.c_size_t)]


repo, breakaway = sys.argv[1], sys.argv[2] == "breakaway"
kernel32.CreateJobObjectW.restype = wintypes.HANDLE
job = kernel32.CreateJobObjectW(None, None)
limits = Extended()
limits.basic.flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | (JOB_OBJECT_LIMIT_BREAKAWAY_OK if breakaway else 0)
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
assert kernel32.SetInformationJobObject(job, EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits),
                                        ctypes.sizeof(limits)), ctypes.get_last_error()
assert kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess()), ctypes.get_last_error()
client = subprocess.run([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo, capture_output=True)
endpoint = json.loads(open(repo + "/.git/tessera/engine.json", "rb").read())
kernel32.SetConsoleCtrlHandler(None, True)
kernel32.GenerateConsoleCtrlEvent(0, 0)
time.sleep(1)
print(json.dumps({"client": client.returncode, "pid": endpoint["pid"]}), flush=True)
time.sleep(600)
'''
CONSOLE_OF = r'''
import ctypes, sys
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.FreeConsole()
if not kernel32.AttachConsole(int(sys.argv[1])):
    print("no console", ctypes.get_last_error())
else:
    print("window" if kernel32.GetConsoleWindow() else "no window")
'''


def run_helper(world, repo, mode: str) -> tuple[subprocess.Popen, dict]:
    helper = subprocess.Popen([sys.executable, "-c", HELPER, str(repo), mode], env=world.env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        line = within(helper.stdout.readline, "report from the helper", TIMEOUT)
    except AssertionError as missing:
        line, failure = b"", str(missing)
    else:
        failure = "the helper ended without a report"
    if not line:
        helper.kill()
        _, told = helper.communicate(timeout=TIMEOUT)
        raise AssertionError(f"{failure}; its error stream: {told!r}")
    return helper, json.loads(line)


def answers(world, repo) -> int:
    status = world.tessr(repo, "status", "--json")
    assert status.code == 0, status.err
    return json.loads((repo / ".git/tessera/engine.json").read_bytes())["pid"]


def test_ac190_the_engine_outlives_the_clients_console_and_job(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"})
    world.tessr(repo, "system", "engine", "stop")
    helper, report = run_helper(world, repo, "breakaway")
    try:
        assert report["client"] == 0, report
        console = subprocess.run([sys.executable, "-c", CONSOLE_OF, str(report["pid"])], capture_output=True,
                                 encoding="utf-8", timeout=TIMEOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        assert console.stdout.strip() in ("no window", "no console 6"), (
            f"the engine's console: {console.stdout!r} {console.stderr!r}")
        assert held(repo / ".git/tessera/engine.lock"), "the engine did not survive CTRL_C_EVENT in the client's console"
    finally:
        helper.kill()
        helper.wait(timeout=TIMEOUT)
        helper.stdout.close()
        helper.stderr.close()
    deadline = time.monotonic() + SURVIVAL_SECONDS
    while time.monotonic() < deadline:
        assert held(repo / ".git/tessera/engine.lock"), "closing the client's job object took the engine down"
        time.sleep(0.05)
    assert answers(world, repo) == report["pid"], "another engine answered after the job closed"


def test_ac190_a_job_that_forbids_breaking_away_still_gets_an_engine(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"})
    world.tessr(repo, "system", "engine", "stop")
    helper, report = run_helper(world, repo, "contained")
    try:
        assert report["client"] == 0, f"the client failed to start an engine inside a job without breakaway: {report}"
    finally:
        helper.kill()
        helper.wait(timeout=TIMEOUT)
        helper.stdout.close()
        helper.stderr.close()
