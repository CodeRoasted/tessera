"""Which git a subcommand starts (ADR-29.2.3, AC-484): every subcommand is declared with its reach, an undeclared one
refused before any process starts; on Windows the engine starts Git for Windows' own binary for a `clone` subcommand,
found behind one of the two launchers by asking each git where its installation is, and `MSYSTEM` removed from its
environment, and the git PATH names for a `remote` subcommand."""

from __future__ import annotations

import json
import ntpath
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from support.environment import sent
from support.serving import bringing
from support.world import WAIT_SECONDS, write_lf
from tessr.doors.client import ENGINE_FLAGS, _engine_interpreter
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git, Installation, real_binary

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="Git for Windows' launcher")

ROOT = "C:\\Program Files\\Git"
EXEC_PATH = b"C:/Program Files/Git/mingw64/libexec/git-core\n"
CMD = f"{ROOT}\\cmd\\git.exe"
BIN = f"{ROOT}\\bin\\git.exe"
REAL = f"{ROOT}\\mingw64\\bin\\git.exe"


def installation(files: dict[str, tuple[str, bytes | None]]) -> Installation:
    """A fabricated installation: each file's path, its identity (one value per file, whatever its spellings) and what
    it answers to `--exec-path` (None: it does not exit 0). Paths are compared as Windows compares them."""
    known = {ntpath.normcase(ntpath.normpath(path)): found for path, found in files.items()}

    def entry(path: str) -> tuple[str, bytes | None] | None:
        return known.get(ntpath.normcase(ntpath.normpath(path)))

    def same_file(first: str, second: str) -> bool:
        one, other = entry(first), entry(second)
        return one is not None and other is not None and one[0] == other[0]

    def exec_path(program: str) -> bytes | None:
        found = entry(program)
        assert found is not None, f"{program} was started, and no file stands there"
        return found[1]

    return Installation(lambda path: entry(path) is not None, same_file, exec_path)


GIT_FOR_WINDOWS = {CMD: ("cmd", EXEC_PATH), BIN: ("bin", EXEC_PATH), REAL: ("real", EXEC_PATH)}


@pytest.mark.parametrize("launcher, files, expected", [
    (CMD, GIT_FOR_WINDOWS, REAL),
    (BIN, GIT_FOR_WINDOWS, REAL),
    ("C:\\PROGRA~1\\Git\\cmd\\git.exe", {**GIT_FOR_WINDOWS, "C:\\PROGRA~1\\Git\\cmd\\git.exe": ("cmd", EXEC_PATH)},
     REAL),
    ("\\\\host\\share\\Git\\cmd\\git.exe",
     {"\\\\host\\share\\Git\\cmd\\git.exe": ("unc-cmd", b"//host/share/Git/mingw64/libexec/git-core\n"),
      "\\\\host\\share\\Git\\mingw64\\bin\\git.exe": ("unc-real", b"//host/share/Git/mingw64/libexec/git-core\n")},
     "\\\\host\\share\\Git\\mingw64\\bin\\git.exe"),
    ("C:\\Git\\cmd\\git.exe", {"C:\\Git\\cmd\\git.exe": ("arm-cmd", b"C:/Git/clangarm64/libexec/git-core\n"),
                               "C:\\Git\\clangarm64\\bin\\git.exe": ("arm-real", b"C:/Git/clangarm64/libexec/git-core\n")},
     "C:\\Git\\clangarm64\\bin\\git.exe"),
], ids=["cmd launcher", "bin launcher", "another spelling of the launcher", "UNC root", "another build's directory"])
def test_behind_one_of_the_two_launchers_the_real_binary_is_started(launcher, files, expected):
    assert real_binary(launcher, installation(files)) == expected


@pytest.mark.parametrize("launcher, files", [
    (CMD, {**GIT_FOR_WINDOWS, REAL: ("cmd", EXEC_PATH)}),
    ("\\cmd\\git.exe", {"\\cmd\\git.exe": ("posix-cmd", b"/mingw64/libexec/git-core\n"),
                         "\\mingw64\\bin\\git.exe": ("posix-real", b"/mingw64/libexec/git-core\n")}),
    (CMD, {**GIT_FOR_WINDOWS, REAL: ("real", b"C:/Other/mingw64/libexec/git-core\n")}),
    (CMD, {**GIT_FOR_WINDOWS, REAL: ("real", None)}),
    ("C:\\tools\\git.exe", {**GIT_FOR_WINDOWS, "C:\\tools\\git.exe": ("copy", EXEC_PATH)}),
    ("C:\\scoop\\shims\\git.exe", {**GIT_FOR_WINDOWS, "C:\\scoop\\shims\\git.exe": ("shim", EXEC_PATH)}),
    ("C:\\msys64\\usr\\bin\\git.exe", {"C:\\msys64\\usr\\bin\\git.exe": ("msys", b"/usr/lib/git-core\n")}),
    ("C:\\Git\\cmd\\git.exe", {"C:\\Git\\cmd\\git.exe": ("relative", b"mingw64\\libexec\\git-core\n")}),
    ("C:\\Git\\cmd\\git.exe", {"C:\\Git\\cmd\\git.exe": ("drive-relative", b"C:mingw64\\libexec\\git-core\n")}),
    (CMD, {CMD: ("cmd", EXEC_PATH)}),
    (REAL, {REAL: ("real", EXEC_PATH)}),
    (CMD, {CMD: ("cmd", None), REAL: ("real", EXEC_PATH)}),
], ids=["the binary is the launcher's file by another name", "a POSIX exec path whose layout is complete",
        "the binary answers another installation", "the binary answers nothing", "a copy in a third directory",
        "a shim that starts the launcher", "a POSIX exec path", "an exec path with no drive",
        "an exec path relative to a drive", "no file at the binary's place", "the binary is the launcher",
        "the launcher answers nothing"])
def test_any_other_git_starts_every_subcommand_itself(launcher, files):
    assert real_binary(launcher, installation(files)) == launcher


def test_an_undeclared_subcommand_is_refused_before_any_process_starts(tmp_path, monkeypatch):
    started: list[list[str]] = []
    monkeypatch.setattr(gitio.subprocess, "Popen", lambda argv, *args, **kwargs: started.append(argv))
    with pytest.raises(TesseraError) as refused:
        Git(tmp_path).run("-c", "core.x=1", "frobnicate", "--all")
    diagnostic = refused.value.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-INTERNAL", "git frobnicate"), diagnostic
    assert started == [], started


def test_the_subcommands_that_reach_a_remote_are_declared_so():
    remote = {name for name, scope in gitio.SUBCOMMANDS.items() if scope == gitio.REMOTE_REACH}
    assert remote == {"fetch", "push", "ls-remote", "remote"}, remote
    assert set(gitio.SUBCOMMANDS.values()) == {gitio.REMOTE_REACH, gitio.CLONE_REACH}


def test_outside_the_engine_every_git_is_the_one_path_names_in_the_caller_s_environment(monkeypatch):
    monkeypatch.setattr(gitio, "_REPORT", [])
    env = {"PATH": os.environ["PATH"], "MSYSTEM": "MINGW64"}
    assert gitio.started_by(env["PATH"], ("rev-parse",), env) == (gitio.git_program(env["PATH"]), env)


def test_msystem_is_removed_whatever_the_case_of_its_name():
    assert gitio.without_msystem({"MSYSTEM": "UCRT64", "Msystem": "x", "PATH": "p"}) == {"PATH": "p"}


# -- On Windows, the engine's gits in git's own trace (AC-484) --------------------------------------------------------

REQUESTS = 50


def _processes(trace: Path) -> list[dict]:
    """Each git the trace names whose session has no git above it: its arguments (`argv`), its subcommand as the
    engine named it (`subcommand`) and its `cmd_ancestry`, lowercased."""
    found: dict[str, dict] = {}
    for path in trace.iterdir():
        for line in path.read_text("utf-8").splitlines():
            event = json.loads(line)
            if "/" in event["sid"]:
                continue
            record = found.setdefault(event["sid"], {"sid": event["sid"]})
            if event["event"] == "start":
                argv = event["argv"]
                record["argv"] = argv
                record["subcommand"] = gitio._subcommand(tuple(argv[3:] if argv[1:2] == ["-C"] else argv[1:]))
            elif event["event"] == "cmd_ancestry":
                record["ancestry"] = [name.lower() for name in event["ancestry"]]
    return list(found.values())


def _launcher_first(path: str) -> tuple[str, str]:
    """Git for Windows' `cmd\\git.exe` launcher of the installation `path`'s git belongs to, and `path` with its
    directory first: the premise of AC-484, which a Git Bash session, the hosted runner's shell, does not give, since it
    puts the installation's own binary first on `PATH`."""
    found = gitio.git_program(path)
    asked = subprocess.run([found, "--exec-path"], stdin=subprocess.DEVNULL, capture_output=True, timeout=WAIT_SECONDS)
    assert asked.returncode == 0, asked
    root = ntpath.normpath(ntpath.join(asked.stdout.decode("utf-8").strip(), "..", "..", ".."))
    launcher = ntpath.join(root, "cmd", "git.exe")
    assert os.path.isfile(launcher), f"no launcher at {launcher}, the installation of {found}"
    return launcher, os.pathsep.join([ntpath.dirname(launcher), path])


def _serving(world, clone: Path, env: dict[str, str], log: Path) -> subprocess.Popen:
    """An engine of `clone` started in `env`, its log `log`, once its `engine.json` names it."""
    with log.open("wb") as written:
        engine = subprocess.Popen([_engine_interpreter(env), *ENGINE_FLAGS, "-m", "tessr.engine.engine", "--repo",
                                   str(clone)], cwd=clone, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=written)
    world.clones.append(clone)
    endpoint = clone / ".git/tessera/engine.json"
    deadline = time.monotonic() + WAIT_SECONDS
    while not (endpoint.exists() and json.loads(endpoint.read_bytes() or b"{}").get("pid") == engine.pid):
        assert engine.poll() is None, f"the engine exited {engine.returncode}: {log.read_text('utf-8', 'replace')}"
        assert time.monotonic() < deadline, f"no engine.json named the engine {engine.pid} within {WAIT_SECONDS} s"
        time.sleep(0.05)
    return engine


@WINDOWS_ONLY
def test_ac484_the_engine_starts_the_real_binary_for_a_clone_subcommand_and_the_launcher_for_a_remote_one(world,
                                                                                                         tmp_path):
    launcher, path = _launcher_first(world.env["PATH"])
    clone = world.clone(world.seeded_remote(), "clone")
    trace = tmp_path / "trace"
    trace.mkdir()
    log = tmp_path / "engine.log"
    env = {**world.env, "PATH": path}
    engine = _serving(world, clone, env, log)

    def asked_for(place: str, body: dict) -> tuple[int, str]:  # by no client, whose own gits would stand in the trace
        return sent(clone, "POST", place, bringing(clone, body, {**env, "GIT_TRACE2_EVENT": str(trace)}))

    for _ in range(REQUESTS):
        asked_for("/v1/resolve", {"address": "DN-1", "tree": "worktree"})
    fetched = asked_for("/v1/fetch", {"plan": False})
    assert fetched[0] == 200, fetched
    world.stop_all()
    engine.wait(WAIT_SECONDS)
    processes = _processes(trace)
    interpreter = ntpath.basename(_engine_interpreter(dict(world.env))).lower()
    questions = [record for record in processes if record["argv"][1:] == ["--exec-path"]]
    asked = sorted(record["ancestry"][0] for record in questions)
    assert asked == sorted(["git.exe", interpreter]), (
        f"expected one --exec-path question of the launcher and one of the binary, found {questions}")
    started = [record for record in processes if record not in questions]
    undeclared = [record for record in started if record["subcommand"] not in gitio.SUBCOMMANDS]
    assert undeclared == [], f"gits the engine started for an undeclared subcommand: {undeclared}"
    clone_gits = [record for record in started if gitio.SUBCOMMANDS[record["subcommand"]] == gitio.CLONE_REACH]
    remote_gits = [record for record in started if gitio.SUBCOMMANDS[record["subcommand"]] == gitio.REMOTE_REACH]
    assert clone_gits and remote_gits, f"the trace holds no clone or no remote subcommand: {processes}"
    through_launcher = [record for record in clone_gits if record["ancestry"][0] != interpreter
                        or "git.exe" in record["ancestry"]]
    assert through_launcher == [], f"clone subcommands not started by the engine's {interpreter}: {through_launcher}"
    by_binary = [record for record in remote_gits if record["ancestry"][0] != "git.exe"]
    assert by_binary == [], f"remote subcommands the launcher did not start: {by_binary}"
    named = log.read_text("utf-8")
    assert named.count("a clone subcommand starts git by its own binary") == 1, named
    assert "git.exe" not in named, f"the log holds the path of a git, which `PATH` gave: {named}"


@WINDOWS_ONLY
def test_ac484_a_git_exe_at_the_clone_s_root_that_is_not_git_is_never_started(world):
    clone = world.clone(world.seeded_remote(), "clone")
    shutil.copy2(gitio.windows_system_program("where.exe"), clone / "git.exe")
    shown = world.tessr(clone, "status")
    assert shown.code == 0, shown


@WINDOWS_ONLY
def test_ac484_under_msystem_and_a_path_of_the_launcher_alone_a_clean_filter_sees_what_git_gives_it(world, tmp_path):
    """The engine started from an environment that holds `MSYSTEM=UCRT64` and a `PATH` naming the launcher's folder
    and the system's alone: the clean filter git runs for a check of the working tree runs, and records the `MSYSTEM`
    and the set of `PATH` entries it records when `git` runs it from that environment outside the engine."""
    launcher, _ = _launcher_first(world.env["PATH"])
    system = gitio.windows_system_program("where.exe")
    path = os.pathsep.join([ntpath.dirname(launcher), ntpath.dirname(system), ntpath.dirname(ntpath.dirname(system))])
    clone = world.clone(world.seeded_remote(extra={"docs/note.md": "A note.\n"}), "clone")
    recorded = tmp_path / "recorded"
    script = tmp_path / "record.sh"
    write_lf(script, f'printf "%s\\n%s\\n" "$MSYSTEM" "$PATH" > "{recorded.as_posix()}"\nsed -e "s/[[:space:]]*$//"\n')
    world.git(clone, "config", "filter.record.clean", f'sh "{script.as_posix()}"')
    write_lf(clone / ".git/info/attributes", "*.md filter=record\n")
    write_lf(clone / "docs/note.md", "A note.   \n")
    env = {**world.env, "PATH": path, "MSYSTEM": "UCRT64"}
    outside = subprocess.run([launcher, "hash-object", "--path=docs/note.md", "--stdin"], cwd=clone, env=env,
                             input=b"A note.   \n", capture_output=True, timeout=WAIT_SECONDS)
    assert outside.returncode == 0, outside
    expected = recorded.read_text("utf-8").splitlines()
    recorded.unlink()
    _serving(world, clone, env, tmp_path / "engine.log")
    checked = world.tessr(clone, "check", "--tree", "worktree", env=env)
    assert recorded.exists(), f"the clean filter never ran under the engine: {checked}"
    found = recorded.read_text("utf-8").splitlines()
    assert found[0] == expected[0], f"MSYSTEM {found[0]!r} under the engine, {expected[0]!r} outside it"
    assert set(found[1].split(":")) == set(expected[1].split(":")), (
        f"PATH entries under the engine: {found[1]}; outside it: {expected[1]}")
