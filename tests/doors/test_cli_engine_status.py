"""AC-269: `tessr system engine status` reports this clone's engine without starting one (its three answers).

The command is a thin client: it reads the engine lock and `engine.json`, sends `GET /v1/engine` to an engine of its
build, and prints the answer. So it is proved here, end to end, against real engines started the way every command
starts one, each reading checked against a second producer that does not go through the command: the pid against the
engine log's own lines, the build against `engine.json` and against the package's digest computed apart
(`support.builds.build_of`), the pid space against `/proc/<pid>/ns/pid`, the log against git's own `$GIT_DIR`.

Nothing here reads a clock to decide a pass. The duration is proved on the integers and fractions AC-269 gives, the live
`up` only for its format. The engine that a mint holds in its push is held by a pre-receive hook that waits for the
test's release file, so "it answers while the mint is held" is an order the test fixes, never a race
against a sleep. The lines `kept` and `native` (AC-602, AC-605) are read by their form, and their
reasons against the engine's `--json` answer: a reason changes with the build and the machine. The default idle period is read by an engine started with `TESSR_ENGINE_IDLE_SECONDS` removed from its
environment, the world's 60 s being a test setting. The rule of the endpoint table that keeps every door off
`GET /v1/engine` is proved where the table is judged, `tests/engine/test_engine_endpoint_table.py`."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Callable

import pytest

from support.builds import build_environments, build_of, engine_left_serving
from support.cost import KEEPS_NOTHING, PARTS, UNASKED, native_text, one_line
from support.hint import unhurried_hint
from support.world import COMMAND_SECONDS, REPO, SRC, WAIT_SECONDS, World, package_copy, path_first, run_bounded, write_lf
from tessr import API_VERSION, product_version
from tessr.doors.cli import duration
from tessr.foundation.lock import held

ONE_REGISTRY = """\
schema = 15

[project]
name = "engine-status"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z"
DURATION = r"(?:[1-5]?\d s|[1-5]?\d min(?: [1-5]?\d s)?|(?:1?\d|2[0-3]) h(?: [1-5]?\d min)?|\d+ d(?: (?:1?\d|2[0-3]) h)?)"
"""An engine's duration: whole seconds under a minute, minutes and seconds under an hour, hours and minutes under a day,
then days and hours, a zero part left out."""
LOG_LINE = re.compile(rf"^({STAMP}) tessr engine (\d+): ", re.M)
"""A line the engine writes of itself, which names its pid."""
HELD_HOOK = """#!/bin/sh
: > '{entered}'
i=0
while [ ! -e '{release}' ] && [ $i -lt 30000 ]; do
    sleep 0.01
    i=$((i + 1))
done
exit 0
"""
"""A pre-receive hook that says it was entered, then holds the push until the test writes its release file; the loop's
bound only keeps a test that died from leaving a hook behind for ever."""


def reached(holds: Callable[[], bool], what: str) -> None:
    """`holds()` true, polled; still false `WAIT_SECONDS` later fails the test: a bound on a defect, never a condition
    of a pass."""
    deadline = time.monotonic() + WAIT_SECONDS
    while not holds():
        assert time.monotonic() < deadline, f"no {what} within {WAIT_SECONDS:g} s"
        time.sleep(0.01)


def compact(value) -> str:
    """`value` as AC-269 prints every `--json` output: one line, keys sorted, no space between tokens."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def worktree(path: Path) -> str:
    return path.resolve().as_posix()


def git_dir(world: World, path: Path) -> Path:
    return Path(world.git(path, "rev-parse", "--absolute-git-dir"))


@pytest.fixture
def clone(world: World) -> Path:
    """A clone of a repository with one Registry declared, converged, its engine started by the converge."""
    remote = world.seeded_remote(ONE_REGISTRY)
    path = world.clone(remote, "clone")
    converged = world.tessr(path, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    return path


def started_without_idle(world: World, path: Path) -> None:
    """`tessr status` in `path` with no `TESSR_ENGINE_IDLE_SECONDS`, once its engine is stopped: the engine it starts
    reads the default idle period."""
    stopped = world.tessr(path, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    env = {name: value for name, value in world.env.items() if name != "TESSR_ENGINE_IDLE_SECONDS"}
    run = run_bounded([sys.executable, "-m", "tessr", "status"], cwd=path, env=env, capture_output=True)
    assert run.returncode == 0, run.stderr


def engine_json(world: World, path: Path) -> dict:
    return json.loads((git_dir(world, path) / "tessera/engine.json").read_text("utf-8"))


NOT_SHOWN = "  pid       not shown: the engine runs in another pid space"


def running(world: World, path: Path, out: str, idle: str, pid_shown: bool = True, kept: str = UNASKED) -> int | None:
    """The eight lines of a running engine of this build, each exact or of its declared shape; its pid, read against the
    engine log's own lines, or, `pid_shown` false, the line that says it is not shown in place of it. `kept`: what its
    line `kept` reads, by default that no `find`, `brief` or hint was asked."""
    log = git_dir(world, path) / "tessera/engine.log"
    build = engine_json(world, path)["build"]
    assert out.endswith("\n"), out
    lines = out[:-1].split("\n")
    assert len(lines) == 8, f"a running engine's status has eight lines, `kept` and `native` last: {out}"
    assert lines[0] == f"engine running for {worktree(path)}", lines[0]
    pid = re.fullmatch(r"  pid       (\d+)", lines[1])
    assert pid if pid_shown else lines[1] == NOT_SHOWN, lines[1]
    assert lines[2] == f"  version   {product_version()}, API {API_VERSION}, build {build[:12]}", lines[2]
    started = re.fullmatch(rf"  started   ({STAMP}), up {DURATION}", lines[3])
    assert started, lines[3]
    assert lines[4] == f"  stops     after {idle} with no request; the next command starts it again", lines[4]
    assert lines[5] == f"  log       {log.resolve().as_posix()}", lines[5]
    assert lines[6] == f"  kept      {kept}", lines[6]
    assert lines[7].startswith("  native    ") and all(part in lines[7] for part in PARTS), lines[7]
    stamps = LOG_LINE.findall(log.read_text("utf-8"))
    if not pid_shown:
        return None
    logged = [stamp for stamp, number in stamps if number == pid[1]]
    assert logged, f"no line of {log} carries the pid {pid[1]}:\n{log.read_text('utf-8')}"
    assert started[1] <= logged[0], f"started {started[1]}, after the engine's first line, logged {logged[0]}"
    return int(pid[1])


def no_engine(world: World, path: Path) -> None:
    """No engine runs, and none was started since the caller removed `engine.log`: the client opens that log before
    it spawns an engine (`Client._start`), in the command's own process, so a log absent after the command is a start
    never attempted, whereas a lock not yet held could be an engine still on its way to take it."""
    runtime = git_dir(world, path) / "tessera"
    assert not ((runtime / "engine.lock").exists() and held(runtime / "engine.lock")), "an engine runs"
    assert not (runtime / "engine.json").exists(), "engine.json exists"
    assert not (runtime / "engine.log").exists(), "an engine was started: its log was opened"


def test_ac269_the_version_is_the_packages_written_once():
    """ADR-3.2: `product_version()`, which `version` prints, is `[project] version` of `pyproject.toml`, the number the
    package is built and installed under, and `API_VERSION` is another number, the wire protocol's."""
    project = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]
    assert product_version() == project["version"], (product_version(), project["version"])
    assert isinstance(API_VERSION, int), API_VERSION


def test_ac269_a_copy_never_installed_imports_and_is_refused_by_name(world):
    """ADR-3.2: a copy of the package with no metadata, run through `PYTHONPATH`, imports; its first command refuses
    `E-INSTALL`, exit 2, at the package directory, in the one message shape and as `--json`, never a traceback."""
    copy = world.root / "bare"
    shutil.copytree(SRC / "tessr", copy / "tessr", ignore=shutil.ignore_patterns("__pycache__"))
    env = {**world.env, "PYTHONPATH": str(copy)}
    imported = run_bounded([sys.executable, "-c", "import tessr"], env=env, capture_output=True, encoding="utf-8")
    assert (imported.returncode, imported.stderr) == (0, ""), imported.stderr
    location = (copy / "tessr").resolve().as_posix()
    repo = world.repo("repo")
    text = run_bounded([sys.executable, "-m", "tessr", "status"], cwd=repo, env=env, capture_output=True,
                       encoding="utf-8")
    assert (text.returncode, text.stdout, text.stderr.splitlines()) == (2, "", [
        f"tessr: error[E-INSTALL]: {location}: this copy of tessr was never installed, so it has no version; expected "
        "an installed package, found a copy of the package with no metadata.",
        "  next: install it: pip install <the project directory>; for a checkout you edit: pip install -e <the project directory>"]), text.stderr
    data = run_bounded([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo, env=env, capture_output=True,
                       encoding="utf-8")
    assert (data.returncode, json.loads(data.stdout)["error"]["code"], data.stderr) == (2, "E-INSTALL", ""), data.stdout


# -- the duration -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seconds, written", [
    (0, "0 s"), (38, "38 s"), (90, "1 min 30 s"), (302, "5 min 2 s"), (600, "10 min"), (3600, "1 h"),
    (8040, "2 h 14 min"), (8059, "2 h 14 min"), (86400, "1 d"), (273600, "3 d 4 h"),
    (0.999, "0 s"), (59.999, "59 s"), (89.5, "1 min 29 s"), (8099.9, "2 h 14 min")])
def test_ac269_a_duration_is_written_by_the_first_rule_that_applies_to_its_whole_seconds(seconds, written):
    """AC-269's pairs on integers, then fractions, each the duration of the integer below it."""
    assert duration(seconds) == written


# -- no engine --------------------------------------------------------------------------------------------------

def test_ac269_after_engine_stop_it_says_no_engine_runs_and_starts_none(world, clone):
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    (git_dir(world, clone) / "tessera/engine.log").unlink()
    status = world.tessr(clone, "system", "engine", "status")
    assert (status.code, status.err) == (0, ""), (status.code, status.err)
    assert status.out == (f"no engine running for {worktree(clone)}\n"
                          "  the next command that needs one starts it; nothing needs starting by hand\n"), status.out
    no_engine(world, clone)
    as_json = world.tessr(clone, "system", "engine", "status", "--json")
    assert (as_json.code, as_json.out) == (0, f'{{"engine":"not running","worktree":"{worktree(clone)}"}}\n'), \
        as_json.out
    no_engine(world, clone)


# -- an engine of this build ------------------------------------------------------------------------------------

def test_ac269_after_status_it_prints_the_engines_pid_version_start_idle_period_and_log(world, clone):
    started_without_idle(world, clone)
    status = world.tessr(clone, "system", "engine", "status")
    assert (status.code, status.err) == (0, ""), (status.code, status.err)
    pid = running(world, clone, status.out, "10 min")
    if sys.platform == "linux":
        assert Path(f"/proc/{pid}").exists(), f"the pid printed, {pid}, names no live process"


def test_ac269_an_idle_period_set_at_the_engines_start_is_the_one_it_states(world, clone):
    world.tessr(clone, "system", "engine", "stop")
    started = world.tessr(clone, "status", env={"TESSR_ENGINE_IDLE_SECONDS": "90"})
    assert started.code == 0, started.err
    status = world.tessr(clone, "system", "engine", "status")
    assert status.code == 0, status.err
    running(world, clone, status.out, "1 min 30 s")
    assert world.tessr(clone, "system", "engine", "status", "--json").json()["idle_seconds"] == 90


def test_ac269_json_prints_the_engines_answer(world, clone):
    started_without_idle(world, clone)
    text = world.tessr(clone, "system", "engine", "status")
    pid = running(world, clone, text.out, "10 min")
    answer = world.tessr(clone, "system", "engine", "status", "--json")
    assert (answer.code, answer.err) == (0, ""), (answer.code, answer.err)
    body = answer.json()
    assert answer.out == compact(body), f"one line of compact JSON, keys sorted: {answer.out!r}"
    fields = {"engine", "worktree", "log", "pid", "pid_space", "api", "build", "package", "started", "up_seconds",
              "idle_seconds", "kept", "in_python"}
    assert fields <= set(body), sorted(fields - set(body))
    log = (git_dir(world, clone) / "tessera/engine.log").resolve().as_posix()
    assert {key: body[key] for key in ("engine", "worktree", "log", "pid", "api", "idle_seconds")} == {
        "engine": "running", "worktree": worktree(clone), "log": log, "pid": pid, "api": API_VERSION,
        "idle_seconds": 600}, body
    assert re.fullmatch(r"[0-9a-f]{64}", body["build"]) and body["build"] == engine_json(world, clone)["build"] \
        == build_of(world, {}), body["build"]
    assert re.fullmatch(STAMP, body["started"]), body["started"]
    assert body["package"] == (SRC / "tessr").resolve().as_posix(), body["package"]
    assert body["kept"] == {"proof": None, "why": None}, body["kept"]
    assert text.out.endswith(f"\n  native    {native_text(body['in_python'])}\n"), (text.out, body["in_python"])
    assert isinstance(body["up_seconds"], int) and body["up_seconds"] >= 0, body["up_seconds"]
    if sys.platform == "linux":
        assert body["pid_space"] == os.readlink(f"/proc/{pid}/ns/pid") == os.readlink("/proc/self/ns/pid"), body
    else:
        assert body["pid_space"] is None, body


def test_ac269_a_linked_working_tree_reports_its_own_engine(world, clone):
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", "-b", "linked", str(linked))
    for path in (clone, linked):
        assert world.tessr(path, "status").code == 0
    main = world.tessr(clone, "system", "engine", "status")
    other = world.tessr(linked, "system", "engine", "status")
    assert (main.code, other.code) == (0, 0), (main.err, other.err)
    main_pid = running(world, clone, main.out, "1 min")
    linked_pid = running(world, linked, other.out, "1 min")
    assert git_dir(world, linked) != git_dir(world, clone), "the linked working tree has its own $GIT_DIR"
    assert linked_pid != main_pid, f"both working trees name the pid {main_pid}"


@pytest.mark.skipif(sys.platform != "linux", reason="a pid namespace is Linux's")
def test_ac269_in_another_pid_space_the_pid_is_not_shown(world, clone):
    namespace = ["unshare", "--user", "--pid", "--fork", "--mount-proc"]
    probe = subprocess.run([*namespace, "true"], capture_output=True, encoding="utf-8", timeout=COMMAND_SECONDS)
    if probe.returncode != 0:
        pytest.skip(f"this machine refuses an unprivileged pid namespace: {probe.stderr.strip()}")
    assert world.tessr(clone, "status").code == 0
    inside = run_bounded([*namespace, sys.executable, "-m", "tessr", "system", "engine", "status"], cwd=clone, env=world.env,
                         capture_output=True, encoding="utf-8")
    assert (inside.returncode, inside.stderr) == (0, ""), (inside.returncode, inside.stderr)
    running(world, clone, inside.stdout, "1 min", pid_shown=False)


# -- what proved the last answer, and the native parts ----------------------------------------------------------------

ASKED = {
    "find": (("find", "dec", "engine"), None),
    "brief": (("brief", "DEC-1"), None),
    "hint": (("system", "hint", "what does DEC-1 say?"), None),
    "hook": (("system", "hint", "--hook", "claude-code"),
             {"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-1 say?"})}
"""The three reads as a user or a hook asks them."""


@pytest.mark.parametrize("read", ASKED)
def test_the_status_says_that_nothing_is_kept_and_why_once_a_question_was_asked(world, clone, read):
    """An engine that keeps nothing: its line `kept` reads `nothing asked yet` until one of the three reads is asked,
    then `not kept: <why>`, the reason its `--json` answer gives."""
    minted = world.tessr(clone, "mint", "dec", "Engine")
    assert minted.code == 0, minted.err
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    assert world.tessr(clone, "status", env=KEEPS_NOTHING).code == 0
    running(world, clone, world.tessr(clone, "system", "engine", "status").out, "1 min")
    argv, hook = ASKED[read]
    asked = world.tessr(clone, *argv, env=unhurried_hint(world), stdin=json.dumps(hook).encode("utf-8") if hook else None)
    assert asked.code == 0 and "DEC-1" in asked.out, (asked.code, asked.out, asked.err)
    kept = world.tessr(clone, "system", "engine", "status", "--json").json().get("kept")
    assert kept is not None and kept["proof"] == "none", kept
    running(world, clone, world.tessr(clone, "system", "engine", "status").out, "1 min",
            kept=f"not kept: {one_line(kept['why'])}")


def test_an_install_with_no_native_part_names_each_and_is_no_fault(world, clone):
    """A copy of the package with nothing beside it, as an install from source leaves it: each part runs in Python for
    want of a build, and `tessr status` has no notice of it, since nothing is there to repair."""
    copy = {"PYTHONPATH": path_first(package_copy(world.root / "bare"), str(SRC))}
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    status = world.tessr(clone, "status", env=copy)
    assert status.code == 0 and "notice[native]" not in status.out + status.err, (status.out, status.err)
    absent = {part: "no native build for this platform" for part in PARTS}
    assert world.tessr(clone, "system", "engine", "status", "--json", env=copy).json().get("in_python") == absent
    text = world.tessr(clone, "system", "engine", "status", env=copy)
    assert text.out.endswith(f"\n  native    {native_text(absent)}\n"), text.out


# -- an engine of another build ---------------------------------------------------------------------------------

def test_ac269_an_engine_of_another_build_is_reported_by_its_build_and_left_running(world, clone):
    world.tessr(clone, "system", "engine", "stop")
    builds = build_environments(world)
    started = world.tessr(clone, "status", env=builds["b"])
    assert started.code == 0, started.err
    theirs, ours = build_of(world, builds["b"]), build_of(world, {})
    assert theirs != ours and engine_json(world, clone)["build"] == theirs
    pid = engine_json(world, clone)["pid"]
    status = world.tessr(clone, "system", "engine", "status")
    assert (status.code, status.err) == (0, ""), (status.code, status.err)
    assert status.out == (f"engine running for {worktree(clone)}, of another build\n"
                          f"  its build    {theirs[:12]}\n"
                          f"  this tessr   {ours[:12]}\n"
                          "  the next command that needs the engine stops it and starts one of this build\n"), status.out
    as_json = world.tessr(clone, "system", "engine", "status", "--json")
    assert (as_json.code, as_json.out) == (0, f'{{"build":"{theirs}","client_build":"{ours}","engine":"another build",'
                                              f'"worktree":"{worktree(clone)}"}}\n'), as_json.out
    assert engine_left_serving(clone, pid), "the engine of another build was stopped or replaced"


# -- while a side effect runs -----------------------------------------------------------------------------------

def test_ac269_it_answers_while_a_mint_is_held_in_its_push(world, clone):
    """The engine answers `GET /v1/engine` from its memory, never queued behind the mint: the mint's push is held by
    the remote's pre-receive hook until the test releases it, after the answer, so a status queued behind the mint
    could not answer at all."""
    remote = Path(world.git(clone, "remote", "get-url", "origin"))
    entered, release = world.root / "hook-entered", world.root / "hook-release"
    hook = remote / "hooks/pre-receive"
    write_lf(hook, HELD_HOOK.format(entered=entered.as_posix(), release=release.as_posix()))
    hook.chmod(0o755)
    mint = subprocess.Popen([sys.executable, "-m", "tessr", "mint", "dec", "Held", "--json"], cwd=clone,
                            env=world.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    try:
        reached(lambda: entered.exists() or mint.poll() is not None, "the mint's push reaching the pre-receive hook")
        assert entered.exists(), \
            f"the mint ended before its push reached the hook: {mint.communicate(timeout=WAIT_SECONDS)}"
        status = world.tessr(clone, "system", "engine", "status")
        held_still = mint.poll() is None and not release.exists()
    finally:
        write_lf(release, "")
        out, err = mint.communicate(timeout=WAIT_SECONDS)
    assert held_still, "the mint was no longer held when the status answered"
    assert (status.code, status.err) == (0, ""), (status.code, status.err)
    running(world, clone, status.out, "1 min")
    assert mint.returncode == 0, (out, err)
    assert json.loads(out)["id"] == "DEC-1", out
