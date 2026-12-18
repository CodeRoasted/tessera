"""Every program Tessera starts is named by an absolute path, found in an absolute directory of PATH or in the Windows
system directory, never looked up by the operating system, which can reach the current directory: a clone's root for
the engine and for most commands (Windows' `CreateProcess` searches the current directory before PATH; on POSIX an
empty or relative PATH entry names it)."""

from __future__ import annotations

import ast
import ntpath
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support.world import SRC, WAIT_SECONDS, run_bounded, within, write_lf
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="CreateProcess's search is Windows'")
POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="the POSIX execute bit and PATH separator")


def _program(directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(b"#!/bin/sh\nexit 0\n")
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("entry, windows, absolute", [
    ("", False, False), (".", False, False), ("bin", False, False), ("./bin", False, False), ("/usr/bin", False, True),
    ("", True, False), (".", True, False), ("bin", True, False), ("C:bin", True, False), ("\\bin", True, False),
    ("C:\\Windows\\System32", True, True), ("C:/Git/cmd", True, True), ("\\\\host\\share\\bin", True, True),
    ('"C:\\Git\\cmd"', True, False),
])
def test_a_path_entry_counts_only_when_no_current_directory_or_drive_can_move_it(entry, windows, absolute):
    assert gitio.absolute_directory(entry, windows) is absolute, (entry, windows)


@POSIX_ONLY
def test_an_empty_or_relative_path_entry_never_finds_the_program_in_the_current_directory(tmp_path, monkeypatch):
    here = tmp_path / "clone"
    _program(here, "git")
    _program(here / "bin", "git")
    monkeypatch.chdir(here)
    installed = _program(tmp_path / "installed", "git")
    path = os.pathsep.join(["", ".", "bin", "./bin", str(installed.parent)])
    assert gitio.on_path("git", path) == str(installed), path
    assert gitio.on_path("git", os.pathsep.join(["", ".", "bin"])) is None


@POSIX_ONLY
def test_the_first_absolute_directory_holding_an_executable_file_wins(tmp_path):
    first = tmp_path / "first"
    first.mkdir()
    (first / "git").write_bytes(b"not executable\n")
    (tmp_path / "second" / "git").mkdir(parents=True)
    third = _program(tmp_path / "third", "git")
    _program(tmp_path / "fourth", "git")
    path = os.pathsep.join(str(tmp_path / name) for name in ("first", "second", "third", "fourth"))
    assert gitio.on_path("git", path) == str(third), path
    assert gitio.on_path("git", None) is None


def test_git_is_started_by_the_absolute_path_path_names_and_never_by_its_name(tmp_path, monkeypatch):
    """The view's PATH decides which git runs, as for a bare name; the process gets that file's absolute path."""
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    started: list[list[str]] = []
    real = subprocess.Popen

    def recorded(argv, *args, **kwargs):
        started.append(list(argv))
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(gitio.subprocess, "Popen", recorded)
    Git(tmp_path).check("rev-parse", "--git-dir")
    expected = gitio.on_path("git", os.environ.get("PATH"))
    assert expected is not None and os.path.isabs(expected), expected
    assert [argv[0] for argv in started] == [expected], started


def test_git_is_looked_up_once_per_path_value(monkeypatch):
    asked: list[str | None] = []
    real = gitio.on_path

    def counted(name: str, path: str | None) -> str | None:
        asked.append(path)
        return real(name, path)

    monkeypatch.setattr(gitio, "on_path", counted)
    monkeypatch.setattr(gitio, "_GIT_PROGRAMS", {})
    path = os.environ.get("PATH")
    first = gitio.git_program(path)
    assert gitio.git_program(path) == first and asked == [path], asked


@POSIX_ONLY
def test_the_path_of_the_view_s_environment_decides_which_git_runs(tmp_path):
    """A view whose environment names another PATH runs the git found there, as git started by its name did."""
    real = shutil.which("git")
    assert real is not None, "no git on PATH"
    run_bounded([real, "init", "-q", str(tmp_path / "repo")], check=True, capture_output=True)
    log = tmp_path / "ran"
    wrapper = tmp_path / "wrapper" / "git"
    wrapper.parent.mkdir()
    write_lf(wrapper, f'#!/bin/sh\necho "$0" >> "{log}"\nexec "{real}" "$@"\n')
    wrapper.chmod(0o755)
    git = Git(tmp_path / "repo", extra_env={"PATH": str(wrapper.parent)})
    assert git.run("rev-parse", "--git-dir").returncode == 0
    assert log.read_text("utf-8").split() == [str(wrapper)], log.read_text("utf-8")


def test_no_git_in_an_absolute_directory_of_path_is_e_git_and_is_looked_up_again(tmp_path, monkeypatch):
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    real = shutil.which("git")
    assert real is not None, "no git on PATH"
    if os.name != "nt":
        _program(tmp_path, "git")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", os.pathsep.join(["", "."]))
    with pytest.raises(TesseraError) as refused:
        Git(tmp_path).run("rev-parse", "--git-dir")
    diagnostic = refused.value.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-GIT", "git"), diagnostic
    assert "absolute directory of the PATH" in diagnostic.found, diagnostic
    monkeypatch.setenv("PATH", os.path.dirname(os.path.abspath(real)))
    assert Git(tmp_path).run("rev-parse", "--git-dir").returncode == 0


def test_a_git_gone_from_its_path_is_e_git_and_is_looked_up_again(tmp_path, monkeypatch):
    """A git removed under a running process: its start fails `E-GIT`, and the next start looks PATH up again."""
    run_bounded(["git", "init", "-q", str(tmp_path / "repo")], check=True, capture_output=True)
    real = shutil.which("git")
    assert real is not None, "no git on PATH"
    vanishing = tmp_path / "vanishing"
    path = os.pathsep.join([str(vanishing), os.path.dirname(os.path.abspath(real))])
    monkeypatch.setenv("PATH", path)
    copied = vanishing / os.path.basename(real)
    vanishing.mkdir()
    shutil.copy2(real, copied)
    assert os.path.normcase(gitio.git_program(path)) == os.path.normcase(copied)
    copied.unlink()
    with pytest.raises(TesseraError) as refused:
        Git(tmp_path / "repo").run("rev-parse", "--git-dir")
    assert refused.value.diagnostics[0].code == "E-GIT", refused.value.diagnostics[0]
    assert Git(tmp_path / "repo").run("rev-parse", "--git-dir").returncode == 0
    assert gitio.git_program(path) == gitio.on_path("git", path)
    assert os.path.normcase(gitio.git_program(path)) != os.path.normcase(copied)


def test_a_tree_s_members_are_the_processes_its_known_ones_started_no_earlier_than_them():
    """`tree_members` over one snapshot: a grandchild listed before its parent is found, a process older than the
    known one whose number it names as its parent is not (that number was reused), nor one that exited before it was
    read, nor one outside the tree; each found is added to what is known, with its creation time."""
    born = {20: 110, 30: 120, 40: 90, 50: 130, 60: None, 70: 140}
    known = {10: 100}
    listed = [(30, 20), (40, 10), (20, 10), (50, 99), (60, 10), (70, 60), (10, 1)]
    assert gitio.tree_members(known, listed, born.get) == [20, 30]
    assert known == {10: 100, 20: 110, 30: 120}


HOLDER = """import msvcrt, os, subprocess, sys, time
fd = os.open(sys.argv[2], os.O_RDWR | os.O_CREAT | os.O_BINARY, 0o600)
os.lseek(fd, 1 << 30, os.SEEK_SET)
msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
if sys.argv[3:]:
    subprocess.Popen([sys.executable, __file__, sys.argv[1], *sys.argv[3:]])
while not os.path.exists(sys.argv[1]):
    time.sleep(0.05)
"""
"""A process that holds, at its second argument, the lock `tessr.foundation.lock.held` reads on Windows, let go when
it ends; starts itself again over the arguments after it; and exits once its first argument names a file."""


def waited(condition, what: str) -> None:
    """`condition()` true within `WAIT_SECONDS`, or the test fails naming `what`: a bound on a hang, never a speed."""
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert time.monotonic() < deadline, f"{what}: not within {WAIT_SECONDS} s"
        time.sleep(0.05)


@WINDOWS_ONLY
def test_a_windows_process_tree_is_ended_from_this_process_starting_no_program(monkeypatch, tmp_path):
    """On Windows `_end_tree` ends a process, the process it started and the one that one started, and reaps the
    first, starting no program: `taskkill.exe`, which it started before, took up to 2.4 s to end a reader's tree on a
    loaded runner, where AC-307 gives that request 3 s from the reader's input closed (hosted windows-2025,
    2026-12-18)."""
    from tessr.foundation.lock import held

    holder, stop = tmp_path / "holder.py", tmp_path / "stop"
    holder.write_text(HOLDER, encoding="utf-8")
    locks = [tmp_path / name for name in ("root", "child", "grandchild")]
    proc = subprocess.Popen([sys.executable, str(holder), str(stop), *map(str, locks)], **gitio._session())
    try:
        waited(lambda: all(lock.exists() and held(lock) for lock in locks), "the tree's three processes started")

        def started(*args, **kwargs):
            raise AssertionError(f"a program started: {args[0] if args else kwargs.get('args')}")

        monkeypatch.setattr(subprocess, "Popen", started)
        monkeypatch.setattr(subprocess, "run", started)
        try:
            gitio._end_tree(proc)
        finally:
            monkeypatch.undo()
        assert proc.returncode is not None
        waited(lambda: not any(held(lock) for lock in locks), "the tree's three processes ended")
    finally:
        stop.touch()
        proc.wait(WAIT_SECONDS)


@pytest.mark.skipif(os.name == "nt", reason="a POSIX session, ended by killpg")
def test_a_session_whose_processes_all_exited_is_reaped_whatever_killpg_answers(monkeypatch):
    """`_end_tree` of a session whose processes all exited: `killpg` answers `ESRCH` once its leader is reaped, and on
    macOS `EPERM` before that, where Linux signals the unreaped leader; whichever it answers, the process is reaped and
    no error leaves `_end_tree`, which a reader's failure runs before it records the failure (ADR-29.2.2)."""
    import errno

    for refusal in (ProcessLookupError(errno.ESRCH, "No such process"), PermissionError(errno.EPERM, "Not permitted")):
        def killpg(pgid, sig, refusal=refusal):
            raise refusal

        monkeypatch.setattr(gitio.os, "killpg", killpg)
        proc = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
        gitio._end_tree(proc)
        assert proc.returncode == 0, (refusal, proc.returncode)


# -- Every process start the package holds --------------------------------------------------------------------------

SPAWNS = {("subprocess", name) for name in ("Popen", "run", "call", "check_call", "check_output", "getoutput",
                                             "getstatusoutput")}
SPAWNS |= {("os", name) for name in ("system", "popen", "startfile", "posix_spawn", "posix_spawnp", "execv", "execve",
                                     "execl", "execle", "execlp", "execlpe", "execvp", "execvpe", "spawnl", "spawnle",
                                     "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe")}
SPAWNS |= {("asyncio", "create_subprocess_exec"), ("asyncio", "create_subprocess_shell")}

STARTS = {
    ("tessr/doors/client.py", "Client._start"): "the engine: this interpreter, `-P`, by the client's absolute path",
    ("tessr/foundation/gitio.py", "Git.popen"): "git, by `started_by`'s absolute path: `git_program`'s, or the binary "
                                                "`real_binary` found behind it",
    ("tessr/foundation/gitio.py", "_exec_path.asked"): "git asked `--exec-path`: `git_program`'s absolute path, or the "
                                                       "absolute path `real_binary` built from its answer",
}
"""Every place the package starts a process, and what it starts: a new one is reviewed for how its program is found,
proved by a test that its first argument is an absolute path, then added here."""


def _starts(tree: ast.Module) -> list[tuple[str, int]]:
    """Each process start in a module: (its enclosing `Class.function`, line)."""
    found: list[tuple[str, int]] = []

    def visit(node: ast.AST, scope: list[str]) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(child, [*scope, child.name])
                continue
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
                    and isinstance(child.func.value, ast.Name) and (child.func.value.id, child.func.attr) in SPAWNS):
                found.append((".".join(scope), child.lineno))
            visit(child, scope)

    visit(tree, [])
    return found


def test_every_process_the_package_starts_is_one_whose_program_is_found_by_an_absolute_path():
    """A start of another program, or of one by a literal name, fails here before it ships."""
    seen: dict[tuple[str, str], list[int]] = {}
    literal: list[str] = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"), str(path))
        rel = path.relative_to(SRC).as_posix()
        for scope, line in _starts(tree):
            seen.setdefault((rel, scope), []).append(line)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(
                    node.func.value, ast.Name) and (node.func.value.id, node.func.attr) in SPAWNS and node.args:
                argv = node.args[0]
                first = argv.elts[0] if isinstance(argv, (ast.List, ast.Tuple)) and argv.elts else argv
                if isinstance(first, ast.Constant):
                    literal.append(f"{rel}:{node.lineno}: starts {first.value!r} by a literal name")
    assert not literal, "\n".join(literal)
    assert set(seen) == set(STARTS), (
        f"process starts found: {sorted(seen)}; declared: {sorted(STARTS)}. A new start must find its program by an "
        "absolute path, prove it in a test, and be declared in STARTS")


# -- Windows: CreateProcess's search of the current directory -------------------------------------------------------

def _planted(directory: Path, name: str) -> Path:
    """`name` in `directory`: a copy of the system directory's `where.exe`, which ends nothing and prints no git
    version, so a test can tell it ran in place of the real program."""
    directory.mkdir(parents=True, exist_ok=True)
    planted = directory / name
    shutil.copy2(gitio.windows_system_program("where.exe"), planted)
    return planted


@WINDOWS_ONLY
def test_a_git_exe_bat_or_cmd_in_the_current_directory_or_a_relative_entry_is_never_git(tmp_path, monkeypatch):
    here = tmp_path / "clone"
    for name in ("git.exe", "git.bat", "git.cmd"):
        _planted(here, name)
        _planted(here / "bin", name)
    monkeypatch.chdir(here)
    real = shutil.which("git", path=os.environ["PATH"])
    assert real is not None, "no git on PATH"
    found = gitio.on_path("git", os.pathsep.join(["", ".", "bin", os.environ["PATH"]]))
    assert found is not None and ntpath.isabs(found) and found.lower().endswith("git.exe"), found
    assert ntpath.dirname(found).lower() not in (str(here).lower(), str(here / "bin").lower()), found
    batch = tmp_path / "batch"
    _planted(batch, "git.cmd")
    _planted(batch, "git.bat")
    assert gitio.on_path("git", str(batch)) is None


@WINDOWS_ONLY
def test_ending_a_process_tree_never_runs_a_taskkill_exe_of_the_current_directory(tmp_path, monkeypatch):
    """A planted `taskkill.exe` in the current directory: the tree is still ended, its grandchild included, which only
    the system's taskkill does (`proc.kill` ends the child alone)."""
    import ctypes

    _planted(tmp_path, "taskkill.exe")
    monkeypatch.chdir(tmp_path)
    source = ("import subprocess, sys, time\n"
              "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
              "print(child.pid, flush=True)\n"
              "time.sleep(600)\n")
    proc = subprocess.Popen([sys.executable, "-c", source], stdout=subprocess.PIPE,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    try:
        grandchild = int(within(proc.stdout.readline, "the grandchild's pid"))
        synchronize_and_terminate = 0x00100000 | 0x0001
        handle = kernel32.OpenProcess(synchronize_and_terminate, False, grandchild)
        assert handle, f"the grandchild {grandchild} cannot be opened: {ctypes.get_last_error()}"
        try:
            gitio._end_tree(proc)
            waited = kernel32.WaitForSingleObject(handle, int(WAIT_SECONDS * 1000))
            assert waited == 0, f"the grandchild {grandchild} outlived the end of its tree (wait {waited:#x})"
        finally:
            kernel32.TerminateProcess(handle, 1)
            kernel32.CloseHandle(handle)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(WAIT_SECONDS)
        proc.stdout.close()
