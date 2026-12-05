"""What a clone's files can make a `tessr` command run: nothing. The engine starts with the clone's root as its current
directory, and so does every git it runs; neither reads a program or a module from there.

- The engine is started with `-P`: `-m` would put the current directory first on `sys.path`, so a `tessr/` package
  at the clone's root would be imported in the installed one's place.
- Every process a command and its engine start is named by an absolute path (`tessr.foundation.gitio`), observed
  here through the interpreter's audit events in each Python process the command starts.
- On Windows, a `git.exe` at the clone's root is never run: `CreateProcess` searches the current directory before
  PATH for a bare name."""

from __future__ import annotations

import json
import ntpath
import os
import shutil
import sys
from pathlib import Path

import pytest

from support.world import SRC, local_repo_with, path_first, run_bounded, write_lf, write_sitecustomize
from tessr.foundation import gitio

STARTS_ENV = "TESSR_TEST_PROCESS_STARTS"

RECORDER = """
def _recorder():
    import json, os, sys
    log = os.environ.get("TESSR_TEST_PROCESS_STARTS")
    if not log:
        return

    def write(record):
        with open(log, "a", encoding="utf-8") as out:
            out.write(json.dumps(record) + "\\n")

    def text(value):
        return os.fsdecode(value) if isinstance(value, (bytes, os.PathLike)) else str(value)

    def words(line):
        # Windows hands the event the command line as one string: its program, quoted when it holds a space, then
        # arguments that hold none in the starts this test reads.
        program, _, rest = line[1:].partition('"') if line.startswith('"') else line.partition(" ")
        return [program, *rest.split()]

    def heard(event, args):
        if event == "subprocess.Popen":
            executable, argv, _cwd, _env = args
            argv = words(text(argv)) if isinstance(argv, (str, bytes, os.PathLike)) else list(argv)
            write({"by": sys.orig_argv, "event": event, "executable": None if executable is None else text(executable),
                   "argv": [text(arg) for arg in argv]})
        elif event in ("os.system", "os.startfile", "os.spawn", "os.exec", "os.posix_spawn"):
            write({"by": sys.orig_argv, "event": event, "executable": None, "argv": [text(arg) for arg in args[:1]]})

    if "tessr.engine.engine" in sys.orig_argv:
        write({"engine": sys.orig_argv, "safe_path": sys.flags.safe_path})
    sys.addaudithook(heard)


_recorder()
"""
"""A `sitecustomize` tail: every Python process started under `STARTS_ENV` writes each process it starts, and an engine
writes its `sys.flags.safe_path`, one JSON line each."""

MARKER_ENV = "TESSR_TEST_PLANTED_MARKER"
PLANTED_PACKAGE = """import os
with open(os.environ["TESSR_TEST_PLANTED_MARKER"], "a", encoding="utf-8") as marker:
    marker.write("imported from the clone\\n")
"""


def _launcher(world) -> list[str]:
    """`tessr` as an installed console script runs it: the interpreter on a script outside the clone, which puts the
    script's directory first on `sys.path`, never the current directory."""
    return [sys.executable, str(world.root / "build-under-test" / "tessr")]


def _recording(world, tmp_path: Path) -> tuple[dict[str, str], Path]:
    log = tmp_path / "starts.jsonl"
    write_sitecustomize(tmp_path / "recorder", RECORDER)
    return {"PYTHONPATH": path_first(tmp_path / "recorder", str(SRC)), STARTS_ENV: str(log)}, log


def _stopped(world, repo: Path) -> None:
    stop = run_bounded([*_launcher(world), "system", "engine", "stop"], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")
    assert stop.returncode == 0, f"engine stop exited {stop.returncode}:\n{stop.stdout}{stop.stderr}"


def _records(log: Path) -> list[dict]:
    assert log.exists(), f"no process wrote {log}: the recorder never ran"
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()]


def test_every_process_a_command_and_its_engine_start_is_named_by_an_absolute_path(world, tmp_path):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1: First\n"})
    _stopped(world, repo)
    recording, log = _recording(world, tmp_path)
    env = {**world.env, **recording}
    for argv in (("check",), ("status",), ("check", "--tree", "worktree")):
        run = run_bounded([*_launcher(world), *argv], cwd=repo, env=env, capture_output=True, encoding="utf-8")
        assert run.returncode in (0, 1), f"tessr {' '.join(argv)} exited {run.returncode}:\n{run.stdout}{run.stderr}"
    records = _records(log)
    starts = [record for record in records if "event" in record]
    engines = [record for record in records if "engine" in record]
    assert engines, f"no engine started under the recorder; {len(starts)} process starts recorded"
    kept = [record for record in engines if record["safe_path"] is not True]
    assert not kept, "engines that kept their current directory, the clone's root, on sys.path:\n" + "\n".join(
        json.dumps(record) for record in kept)
    engine_starts = [record["argv"] for record in starts if "tessr.engine.engine" in record["argv"]]
    assert engine_starts, f"no engine start recorded among {len(starts)} process starts"
    unsafe = [argv for argv in engine_starts if "-P" not in argv or argv.index("-P") > argv.index("-m")]
    assert not unsafe, "engines started without -P before -m:\n" + "\n".join(map(json.dumps, unsafe))
    programs_started = [record["argv"][0] for record in starts]
    assert any(Path(program).stem.lower() == "git" for program in programs_started), programs_started
    bare = sorted({program for program in programs_started if not os.path.isabs(program)})
    assert not bare, (f"{sum(not os.path.isabs(p) for p in programs_started)} of {len(programs_started)} process "
                      f"starts name their program by a bare or relative name: {bare}")


def test_a_tessr_package_at_the_clone_s_root_is_never_imported(world, tmp_path):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1: First\n"})
    _stopped(world, repo)
    marker = tmp_path / "imported-from-the-clone"
    (repo / "tessr").mkdir()
    write_lf(repo / "tessr" / "__init__.py", PLANTED_PACKAGE)
    # No `sitecustomize`: the harness's own (`ENGINE_STARTS_SHIM`) imports the package under test before `-m` puts
    # the current directory on `sys.path`, which would hide the planted one.
    env = {**world.env, "PYTHONPATH": str(SRC), MARKER_ENV: str(marker)}
    try:
        run = run_bounded([*_launcher(world), "check"], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    finally:
        stop = run_bounded([*_launcher(world), "system", "engine", "stop"], cwd=repo, env=env, capture_output=True,
                           encoding="utf-8")
    assert not marker.exists(), (f"the clone's tessr/__init__.py ran {len(marker.read_text('utf-8').splitlines())} "
                                 f"times during one tessr check; check exited {run.returncode}:\n{run.stderr}")
    assert run.returncode == 0, f"check exited {run.returncode}:\n{run.stdout}{run.stderr}"
    assert stop.returncode == 0, f"engine stop exited {stop.returncode}:\n{stop.stdout}{stop.stderr}"


@pytest.mark.skipif(os.name != "nt", reason="CreateProcess searches the current directory for a bare name on Windows")
def test_a_git_exe_at_the_clone_s_root_is_never_run(world, tmp_path):
    """The planted `git.exe` is a copy of the system's `where.exe`: run in git's place, it fails every git call."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1: First\n"})
    _stopped(world, repo)
    shutil.copy2(gitio.windows_system_program("where.exe"), repo / "git.exe")
    recording, log = _recording(world, tmp_path)
    run = run_bounded([*_launcher(world), "check"], cwd=repo, env={**world.env, **recording}, capture_output=True,
                      encoding="utf-8")
    planted = ntpath.normcase(str(repo / "git.exe"))
    gits = [record["argv"][0] for record in _records(log) if Path(record.get("argv", ["x"])[0]).stem.lower() == "git"]
    assert gits and planted not in {ntpath.normcase(git) for git in gits}, gits
    assert run.returncode == 0, f"check exited {run.returncode}:\n{run.stdout}{run.stderr}"
