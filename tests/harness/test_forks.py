"""The processes that the harness forks (tests/support/forks.py) against the ones that the system starts: the state each
begins and ends in, how each ends, which starts are never forked, and what a module of `src/tessr` may not read as it is
imported, since a forked process imported it earlier."""

from __future__ import annotations

import importlib.machinery
import json
import os
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from support import forks
from support.world import COMMAND, ENGINE, ENGINE_STARTS_ENV, SRC, WAIT_SECONDS, path_first, write_lf, write_sitecustomize

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="processes are forked on Linux alone")

ASKED = "TESSR_TEST_STATE"
"""Where a process writes its state, as it begins and as it ends (`STATE`): a server's environment has none."""
STATE = '''
if _os.environ.get("TESSR_TEST_STATE"):
    def _state(when):
        import json, locale, resource, signal, stat, threading
        status = dict(line.rstrip("\\n").split(":\\t", 1) for line in open("/proc/self/status") if ":\\t" in line)
        fds = {}
        for name in _os.listdir("/proc/self/fd"):
            try:
                fds[name] = [stat.S_IFMT(_os.fstat(int(name)).st_mode), _os.get_inheritable(int(name))]
            except OSError:
                pass  # the listing's own
        told = {
            "arguments": [_sys.argv, _sys.orig_argv, open("/proc/self/cmdline").read().rstrip("\\0").split("\\0")],
            "path": _sys.path, "folder": _os.getcwd(),
            "environment": dict(_os.environ), "descriptors": fds,
            "status": {name: status[name] for name in ("Umask", "SigBlk", "SigIgn", "SigCgt", "Uid", "Groups")},
            "limits": [resource.getrlimit(getattr(resource, one)) for one in sorted(dir(resource)) if one.startswith("RLIMIT_")],
            "handlers": {str(one): str(signal.getsignal(one)).split(" at ")[0] for one in signal.valid_signals()},
            "leads": [_os.getsid(0) == _os.getpid(), _os.getpgid(0) == _os.getpid()],
            "flags": str(_sys.flags), "options": [_sys._xoptions, _sys.warnoptions, _sys.dont_write_bytecode],
            "locale": [locale.setlocale(locale.LC_ALL), locale.getencoding(), _sys.getfilesystemencoding()],
            "streams": [[type(one).__name__, one.name, getattr(one, "mode", None), one.encoding, one.errors, one.line_buffering,
                         one.seekable()] for one in (_sys.stdin, _sys.stdout, _sys.stderr)],
            "main": [sorted(vars(_sys.modules["__main__"])), _sys.modules.get("__mp_main__") in (None, _sys.modules["__main__"])],
            "threads": [one.name for one in threading.enumerate()],
            "hooks": [_sys.excepthook is _sys.__excepthook__, _sys.getswitchinterval(), _sys.getrecursionlimit()],
            "modules": sorted(_sys.modules)}
        with open(_os.environ["TESSR_TEST_STATE"] + when, "w") as file:
            json.dump(told, file)
    import atexit as _atexit
    _atexit.register(_state, "ends")
    _state("begins")
exec(_os.environ.get("TESSR_TEST_DOES", ""))
'''
"""What each process of these tests runs, after the harness's own `sitecustomize`: its state written twice, and the source
that `TESSR_TEST_DOES` holds."""


@pytest.fixture(scope="module")
def writing_states(tmp_path_factory):
    """Servers whose usual start is one with `STATE`, and its environment."""
    home = tmp_path_factory.mktemp("served")
    write_sitecustomize(home / "shim", STATE)
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "LANG": "C.UTF-8", "PYTHONUTF8": "1",
           "PYTHONPATH": path_first(home / "shim", str(SRC))}
    with forks.serving([COMMAND, ENGINE], env) as servers:
        yield servers, env


@pytest.fixture
def served(writing_states, monkeypatch):
    """The environment whose processes this test's servers fork."""
    servers, env = writing_states
    monkeypatch.setattr(forks, "SERVERS", servers)
    return env


def both(monkeypatch, start):
    """What `start(popen, how)` returns of a process forked, then of one the system starts."""
    forked = start("forked")
    with monkeypatch.context() as patch:
        patch.setattr(forks, "SERVERS", [])
        return forked, start("real")


def command(served: dict[str, str], cwd: Path, *argv: str, stdout=subprocess.PIPE, **more: str) -> forks.Popen:
    pipe = subprocess.PIPE
    return forks.Popen([*COMMAND, *argv], cwd=cwd, env={**served, **more}, stdin=pipe, stdout=stdout, stderr=pipe)


def ended(proc: subprocess.Popen) -> tuple[int, bytes, bytes]:
    out, err = proc.communicate(timeout=WAIT_SECONDS)
    return proc.returncode, out, err


def states(at: str) -> dict[str, dict]:
    return {when: json.loads(Path(at + when).read_text("utf-8")) for when in ("begins", "ends")}


SERVERS_OWN = {"array", "gc", "_socket", "socket"}
"""The modules that a server imports for itself. None is a package: code that uses one it did not import fails alike."""


def compared(forked: dict, real: dict) -> None:
    """Each part of the two states alike, but for what a new process cannot share, named here."""
    for when, one in forked.items():
        other = real[when]
        one["modules"], other["modules"] = set(one["modules"]), set(other["modules"])
        early = one["modules"] - other["modules"] if when == "begins" else set()
        strange = {name for name in early if name.partition(".")[0] not in {"tessr", "__mp_main__", *sys.stdlib_module_names}}
        assert not strange, strange
        one["modules"] -= early | (SERVERS_OWN - other["modules"])
        for part in one:
            assert one[part] == other[part], f"{part}, as the process {when}: {one[part]} forked, {other[part]} started"


def test_a_forked_command_begins_and_ends_in_the_state_of_a_started_one(served, tmp_path, monkeypatch):
    write_sitecustomize(tmp_path / "another", STATE)
    usual = {**served, "PYTHONPATH": path_first(tmp_path / "another", str(SRC))}
    del usual["PATH"]  # which the server has

    def start(how: str) -> dict:
        at = tmp_path / how
        proc = command(usual, tmp_path, "help", "check", **{ASKED: str(at) + "-"}, MARK="one")
        assert (proc._forked is not None) is (how == "forked")
        said = ended(proc)
        assert said[0] == 0 and not said[2], said
        found = states(str(at) + "-")
        for state in found.values():
            assert state["environment"].pop(ASKED)
        return found

    before = os.umask(0o027)
    try:
        compared(*both(monkeypatch, start))
    finally:
        os.umask(before)


def test_a_forked_engine_begins_and_ends_in_the_state_of_a_started_one(served, world, monkeypatch):
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.tessr(clone, "system", "engine", "stop").code == 0

    def start(how: str) -> dict:
        at = world.root / how
        ready, write = os.pipe()
        with open(world.root / "log", "ab") as log:
            proc = forks.Popen([*ENGINE, "--repo", str(clone), "--ready", str(write)], cwd=clone, stdin=subprocess.DEVNULL,
                               stdout=log, stderr=log, start_new_session=True, pass_fds=(write,),
                               env={**served, ASKED: str(at) + "-", ENGINE_STARTS_ENV: str(world.starts)})
        os.close(write)
        assert (proc._forked is not None) is (how == "forked")
        assert os.read(ready, 1), (world.root / "log").read_text("utf-8")
        os.close(ready)
        assert world.tessr(clone, "system", "engine", "stop").code == 0
        assert proc.wait(WAIT_SECONDS) == 0
        found = states(str(at) + "-")
        for state in found.values():
            assert state["environment"].pop(ASKED)
            state["arguments"] = [part[:-1] for part in state["arguments"]]  # the pipe's number
            state["descriptors"] = sorted(state["descriptors"].values())
        return found

    compared(*both(monkeypatch, start))


ENDS = {
    "returns": "print('said', end='')",
    "raises": "raise ValueError('no')",
    "is-interrupted": "raise KeyboardInterrupt",
    "is-killed": "os.kill(os.getpid(), 9)",
    "exits-with-words": "sys.exit('words')",
    "exits-past-a-byte": "sys.exit(300)",
    "loses-its-output": "print('said'); os.close(1)",
    "leaves-a-thread": "threading.Thread(target=lambda: (time.sleep(0.2), print('late'))).start()",
    "leaves-a-daemon-thread": "threading.Thread(target=time.sleep, args=(60,), daemon=True).start()",
    "leaves-an-exit-function": "atexit.register(print, 'last')",
    "leaves-a-process-on-its-output": "subprocess.Popen(['sh', '-c', 'sleep 0.3; echo late'])",
    "reads-its-input": "print(sys.stdin.read().upper())",
}
"""What a command does in the place of its own work, by how that makes it end."""


@pytest.mark.parametrize("does", ENDS.values(), ids=ENDS)
def test_a_forked_command_ends_as_a_started_one(served, tmp_path, monkeypatch, does):
    source = (f"import atexit, os, subprocess, sys, threading, time\nimport tessr.doors.cli\n"
              f"def main():\n    {does}\ntessr.doors.cli.main = main\n")

    def start(how: str) -> tuple:
        proc = command(served, tmp_path, TESSR_TEST_DOES=source)
        assert (proc._forked is not None) is (how == "forked")
        out, err = proc.communicate(b"given", timeout=WAIT_SECONDS)
        return proc.returncode, out, err.splitlines()[-1:]

    forked, real = both(monkeypatch, start)
    assert forked == real


FORKED = ("usual", "folders that hold no module")


@pytest.mark.parametrize("start", [*FORKED, "a variable Python reads", "a zone", "another build", "a shim of its own",
                                   "a package in the folder", "a module in the folder", "a package of Python's in the folder",
                                   "a compiled module in the folder", "an extension in the folder",
                                   "a module beside the shim", "a limit", "an ignored signal", "a niceness",
                                   "an output to a file", "a longer command line", "a folder that is not there",
                                   "a folder that cannot be entered"])
def test_a_start_that_a_fork_would_change_is_real(served, tmp_path, monkeypatch, start):
    """Each of these changes what Python or the system reads as a process starts, and those of `FORKED` change none."""
    import resource  # here: Windows has none, and it reads this file before it skips

    env, limits, handler = dict(served), resource.getrlimit(resource.RLIMIT_NOFILE), signal.getsignal(signal.SIGUSR1)
    cwd = tmp_path / "here"
    cwd.mkdir()
    if start == "a variable Python reads":
        env["PYTHONHASHSEED"] = "7"
    elif start == "a zone":
        env["TZ"] = "Pacific/Kiritimati"
    elif start == "another build":
        env["PYTHONPATH"] = path_first(tmp_path / "build", str(SRC))
        write_sitecustomize(tmp_path / "build", STATE)
        env["PYTHONPATH"] += f"{os.pathsep}{tmp_path}"
    elif start == "a shim of its own":
        write_sitecustomize(tmp_path / "shim", "print('its own')\n")
        env["PYTHONPATH"] = path_first(tmp_path / "shim", str(SRC))
    elif start == "a package in the folder":
        (cwd / "tessr").mkdir()
    elif start == "a module in the folder":
        write_lf(cwd / "json.py", "")
    elif start == "folders that hold no module":
        for name in (".git", "docs", "json"):
            (cwd / name).mkdir()
        write_lf(cwd / "docs/__init__.md", "")
    elif start == "a package of Python's in the folder":
        (cwd / "json").mkdir()
        write_lf(cwd / "json/__init__.py", "")
    elif start == "a compiled module in the folder":
        write_lf(cwd / "json.pyc", "")
    elif start == "an extension in the folder":
        write_lf(cwd / f"json{importlib.machinery.EXTENSION_SUFFIXES[0]}", "")
    elif start == "a module beside the shim":
        write_sitecustomize(tmp_path / "beside", STATE)
        write_lf(tmp_path / "beside/json.py", "")
        env["PYTHONPATH"] = path_first(tmp_path / "beside", str(SRC))
    elif start == "a folder that is not there":
        cwd.rmdir()
        with pytest.raises(FileNotFoundError):
            command(env, cwd, "--version")
        return
    elif start == "a folder that cannot be entered":
        if os.geteuid() == 0:
            pytest.skip("root enters every folder")
        cwd.chmod(0o600)
        with pytest.raises(PermissionError):
            command(env, cwd, "--version")
        return
    try:
        if start == "a limit":
            resource.setrlimit(resource.RLIMIT_NOFILE, (limits[0] - 1, limits[1]))
        if start == "an ignored signal":
            signal.signal(signal.SIGUSR1, signal.SIG_IGN)
        with open(tmp_path / "out", "wb") as file:
            words = ("--version", "x" * forks.ROOM) if start == "a longer command line" else ("--version",)
            out = file if start == "an output to a file" else subprocess.PIPE
            with ThreadPoolExecutor(1) as nice:  # a thread has a niceness of its own, and hands it to what it starts
                if start == "a niceness":
                    nice.submit(lambda: os.setpriority(os.PRIO_PROCESS, 0, os.getpriority(os.PRIO_PROCESS, 0) + 1)).result()
                    proc = nice.submit(command, env, cwd, *words, stdout=out).result()
                else:
                    proc = command(env, cwd, *words, stdout=out)
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, limits)
        signal.signal(signal.SIGUSR1, handler)
    assert (proc._forked is not None) is (start in FORKED)
    ended(proc)


@pytest.mark.parametrize("left", ["import threading, time; threading.Thread(target=time.sleep, args=(60,), daemon=True).start()",
                                  "KEPT = open(__file__)"], ids=["a thread", "an open file"])
def test_a_module_whose_import_leaves_what_no_fork_hands_on_is_refused(tmp_path, left):
    write_sitecustomize(tmp_path / "shim")
    build = tmp_path / "src/tessr/doors"
    build.mkdir(parents=True)
    write_lf(build / "cli.py", left + "\n")
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "PYTHONPATH": path_first(tmp_path / "shim", str(tmp_path / "src"))}
    with pytest.raises(RuntimeError, match="left threads or open files"), forks.serving([COMMAND, ENGINE], env):
        pass


def test_a_forked_start_is_told_to_an_audit_as_a_real_one_is(served, tmp_path, monkeypatch):
    """What `support.reads` judges a test by: a command that runs in the repository reads it."""
    def start(how: str) -> list:
        told: list = []
        with monkeypatch.context() as patch:
            patch.setattr(sys, "audit", lambda *event: told.append(event))
            proc = command(served, tmp_path, "--version")
        ended(proc)
        return [event for event in told if event[0] == "subprocess.Popen"]

    forked, real = both(monkeypatch, start)
    assert forked == real and len(real) == 1


def test_a_process_whose_server_ends_first_is_an_error(served, tmp_path, monkeypatch):
    """A server that dies fails the test that waits, and never reads as a command that ended well. The commands that
    follow fail too, and each error names the server."""
    with forks.serving([COMMAND, ENGINE], served) as servers:
        monkeypatch.setattr(forks, "SERVERS", servers)
        proc = command(served, tmp_path, TESSR_TEST_DOES="import time; time.sleep(1)")
        assert proc._forked is not None
        pids = [pid for pid, _ in servers[0]["each"]]
        for pid in pids:
            os.kill(pid, signal.SIGKILL)
            os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
        with pytest.raises(EOFError, match=f"the process that forks this run's `tessr`, {proc._server}, ended"):
            proc.communicate(timeout=WAIT_SECONDS)
        for _ in pids:
            with pytest.raises(RuntimeError, match=f"the process that forks this run's `tessr`, ({'|'.join(map(str, pids))}), ended"):
                command(served, tmp_path, "--version")


def test_commands_in_a_row_have_hash_seeds_of_their_own(served, tmp_path):
    """Else an answer whose order follows a set's is the same at each command of a test, and only there."""
    hashed = [ended(command(served, tmp_path, TESSR_TEST_DOES="print(hash('a')); raise SystemExit"))[1]
              for _ in range(forks.SEEDS)]
    assert len(set(hashed)) == forks.SEEDS > 1, hashed


def test_a_long_temporary_folder_holds_the_servers_sockets(served, tmp_path, monkeypatch):
    """The system gives a socket's name 107 bytes."""
    deep = tmp_path / ("a" * 100) / ("b" * 100)
    deep.mkdir(parents=True)
    monkeypatch.setattr(tempfile, "tempdir", str(deep))
    with forks.serving([COMMAND, ENGINE], served) as servers:
        monkeypatch.setattr(forks, "SERVERS", servers)
        proc = command(served, tmp_path, "--version")
        assert proc._forked is not None and str(deep) in servers[0]["each"][0][1]
        assert ended(proc)[0] == 0


@pytest.mark.skipif(bool(os.environ.get("TESSERA_TESTS_REAL_STARTS")), reason="every process of this run is started for real")
def test_a_test_s_command_and_its_engines_are_forked_each_by_another_server(world):
    clone = world.clone(world.seeded_remote(), "clone")
    parents = []
    for command_line in (("setup", "converge"), ("status",)):
        assert world.tessr(clone, *command_line).code == 0
        engine = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
        parents.append(int(Path(f"/proc/{engine}/status").read_text("utf-8").split("PPid:\t")[1].split("\n")[0]))
        assert world.tessr(clone, "system", "engine", "stop").code == 0
    assert set(parents) <= {pid for pid, _ in forks.SERVERS[1]["each"]} and len(set(parents)) == 2, parents


@pytest.mark.real_start
def test_a_test_marked_real_start_has_no_server(world):
    assert forks.SERVERS == []


READS_AS_IMPORTED = """
import importlib, os, sys
STARTS = {"getcwd", "getcwdb", "getpid", "getppid", "getuid", "geteuid", "getgid", "umask", "getsid", "isatty", "uname",
          "gethostname", "time", "time_ns", "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns", "urandom",
          "random", "getrandbits", "setlocale", "getlocale", "getrlimit", "getsignal", "sched_getaffinity"}
found = set()

def reader(frame):
    while frame and "importlib" not in frame.f_code.co_filename:
        if frame.f_code.co_filename.startswith(sys.argv[2]):
            return os.path.relpath(frame.f_code.co_filename, sys.argv[2])
        frame = frame.f_back

def seen(frame, event, called):
    read = (frame.f_code.co_qualname if event == "call" and frame.f_code.co_qualname.startswith("_Environ.") else
            called.__name__ if event == "c_call" and called.__name__ in STARTS else None)
    if read and (by := reader(frame)):
        found.add(f"{by} reads {read}")

sys.setprofile(seen)
importlib.import_module(sys.argv[1])
sys.setprofile(None)
print(*sorted(found), sep="\\n", end="")
"""
"""Imports a module, and prints each file of the folder that asks, as it is imported, what differs between processes."""


def read_as_imported(module: str, folder: Path) -> list[str]:
    proc = subprocess.run([sys.executable, "-c", READS_AS_IMPORTED, module, f"{folder}{os.sep}"], capture_output=True,
                          encoding="utf-8", timeout=WAIT_SECONDS, env={**os.environ, "PYTHONPATH": str(folder)})
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.splitlines()


KEPT_BY_NOTHING = "tessr/foundation/deal/_state.py reads _Environ.__getitem__"
"""deal asks for `NO_COLOR`, in a file that is our fork's byte for byte, and `deal/__init__.py` writes over the answer."""


@pytest.mark.parametrize("module", forks.IMPORTS.values())
def test_no_module_reads_as_it_is_imported_what_differs_between_processes(module):
    """A forked process imported these modules in another environment, folder and moment: a value read then would be the
    server's for every test, and right in none. A module reads them as it runs."""
    assert read_as_imported(module, SRC) == [KEPT_BY_NOTHING]


BROKEN_CONTRACT = """
import sys, tessr.doors.cli
from tessr.foundation import deal
@deal.pre(lambda x: x > 0, message="more than none")
def same(x): return x
def main():
    try: same(0)
    except deal.ContractError as broken: print(sys.modules["tessr.foundation.deal._state"].state.color, broken)
tessr.doors.cli.main = main
"""


@pytest.mark.parametrize("variables", [{}, {"NO_COLOR": "1"}], ids=["unset", "set"])
def test_what_deal_reads_of_no_color_as_it_is_imported_is_kept_by_nothing(served, tmp_path, monkeypatch, variables):
    """`KEPT_BY_NOTHING`: the package's own value stands, in a process forked and in one started."""
    def start(how: str) -> tuple:
        proc = command(served, tmp_path, TESSR_TEST_DOES=BROKEN_CONTRACT, **variables)
        assert (proc._forked is not None) is (how == "forked")
        return ended(proc)

    assert both(monkeypatch, start) == ((0, b"False more than none (where x=0)\n", b""),) * 2


def test_a_module_that_reads_them_as_it_is_imported_is_named(tmp_path):
    write_lf(tmp_path / "read.py", "import os, time, inner\nHERE = os.path.abspath('x')\nWHO = os.environ.get('WHO')\n"
                                   "def later():\n    return os.getpid()\n")
    write_lf(tmp_path / "inner.py", "import time\nBEGAN = time.monotonic()\n")
    assert read_as_imported("read", tmp_path) == [
        "inner.py reads monotonic", "read.py reads _Environ.__getitem__", "read.py reads getcwd"]
