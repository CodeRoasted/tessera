"""Proof of support.world's teardown, `World.stop_all`, and of the `world` fixture that calls it: teardown ends only once
every engine has stopped, each given the bounds `tessr system engine stop` gives it, and every door a session left
running has exited; a template build that fails (`World.from_template`) stops its engines all the same. Determinism: no assertion depends on how fast anything runs;
the one sleep-hook releases the fake engine from inside stop_all's own wait, and the engine that answers late holds its
answer past a shortened deadline, which a slower machine only lengthens."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import support.world as support_world
from support.brief import brief_repo
from support.builds import build_of
from support.lsp import Session
from support.serving import local_clone, serve_in_thread
from support.world import (SRC, WAIT_SECONDS, World, command_shim, engines_left, git_shell, knowledge_engines_left,
                           package_copy, path_first, run_bounded, starts_in_flight, within, windows_environment, write_lf)
from tessr.doors.client import SHUTDOWN_PATH, Client
from tessr.foundation.lock import held, open_lock, try_lock

# Takes the clone's engine lock, says so, and holds it until its standard input closes. No endpoint: it answers nothing.
HOLDER = """
import sys
from tessr.foundation.lock import open_lock, try_lock
fd = open_lock(sys.argv[1])
assert try_lock(fd)
print("held", flush=True)
sys.stdin.read()
"""


def lock_of(clone: Path) -> Path:
    return clone / ".git/tessera/engine.lock"


def started(world: World) -> Path:
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "status").code == 0
    assert held(lock_of(clone))
    return clone


def holder(world: World, clone: Path) -> subprocess.Popen:
    lock_of(clone).parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(lock_of(clone))], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,
                            env={"PYTHONPATH": str(SRC), "PATH": world.env["PATH"], **windows_environment()})
    assert within(proc.stdout.readline, "line from the lock's holder").strip() == b"held"
    world.clones.append(clone)
    return proc


@pytest.fixture
def after_world():
    """Requested before `world`, so it tears down after it: the fixture's own stop is what it reads."""
    seen: list[Path] = []
    yield seen
    assert seen and not any(held(lock_of(clone)) for clone in seen), f"an engine outlived the world fixture: {seen}"


def test_the_world_fixture_leaves_no_engine_alive(after_world, world):
    after_world.append(started(world))


def test_every_engine_of_a_batch_has_stopped_when_stop_all_returns(world):
    remote = world.seeded_remote()
    clones = [world.clone(remote, f"clone-{n}") for n in range(4)]
    for clone in clones:
        assert world.tessr(clone, "status").code == 0
    pids = [json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"] for clone in clones]
    assert len(set(pids)) == 4
    world.stop_all()
    assert [held(lock_of(clone)) for clone in clones] == [False] * 4


def test_an_engine_that_answers_nothing_is_still_waited_for(world):
    """The audit's gap: a shutdown with no answer was not waited for. The fake is released from stop_all's first wait, so
    an implementation that returns without waiting never releases it and fails, whatever the machine's speed."""
    clone = world.repo("clone")
    proc = holder(world, clone)
    sleep = time.sleep
    waited = []

    def release(seconds: float) -> None:
        if not waited:
            proc.stdin.close()
        waited.append(seconds)
        sleep(seconds)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(support_world.time, "sleep", release)
        world.stop_all()
    assert waited, "stop_all returned without waiting for an engine that gave no answer"
    assert not held(lock_of(clone))
    proc.wait(30)


def test_an_engine_left_alive_fails_teardown_and_the_others_still_stop(world, monkeypatch):
    """The bound is an assertion: the fake never lets go and names no endpoint, so no shutdown is ever sent to it, and
    stop_all raises, naming it, once the live engine has stopped. The start deadline is shortened so the proof does not
    wait out 15 s; the fake does not depend on it."""
    live = started(world)
    deaf = world.repo("deaf")
    proc = holder(world, deaf)
    monkeypatch.setattr(support_world, "START_TIMEOUT_SECONDS", 1)
    with pytest.raises(AssertionError, match="deaf: no shutdown sent within 1 s"):
        world.stop_all()
    assert not held(lock_of(live)) and held(lock_of(deaf))
    proc.stdin.close()
    proc.wait(30)


def test_an_engine_that_answers_its_shutdown_late_is_waited_for_from_the_answer(world, monkeypatch):
    """The bounds are the stop's own: the answer is waited for within the answer bound `engine.json` names,
    the lock from the answer, so an engine whose shutdown is answered after the start deadline has passed, as one is
    behind a flood of connections it has yet to accept, is not failed for it. The engine holds the answer for four
    times the shortened deadline: on a slower machine the answer comes later still, never earlier."""
    repo = local_clone(world)
    deadline = 0.25

    def late(handler, engine):
        class Late(handler):
            def do_POST(self):
                if self.path == SHUTDOWN_PATH:
                    time.sleep(4 * deadline)
                super().do_POST()
        return Late

    serve_in_thread(world, monkeypatch, repo, handler=late)
    monkeypatch.setattr(support_world, "START_TIMEOUT_SECONDS", deadline)
    began = time.monotonic()
    world.stop_all()
    assert time.monotonic() - began >= 4 * deadline, "the shutdown was answered before the engine held it"
    assert not held(lock_of(repo))


def test_a_linked_worktree_is_stopped_through_the_spawned_stop(world):
    clone = started(world)
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", str(linked))
    assert (linked / ".git").is_file()
    world.stop_all()
    assert world.tessr(linked, "status").code == 0
    world.stop_all()
    assert not held(world.root / "clone/.git/worktrees/linked/tessera/engine.lock")


def test_a_failed_template_build_leaves_no_engine(world):
    """The build fails once an engine serves the clone it built: the failure reaches the caller, and the template's world
    is stopped all the same, so a session whose every test retries a failing build does not leave one engine a test."""

    def failing(builder: World, name: str) -> Path:
        clone = builder.clone(builder.seeded_remote(), name)
        assert builder.tessr(clone, "status").code == 0
        assert engines_left(builder.root) == [clone]
        raise RuntimeError("the build failed with its engine serving")

    with pytest.raises(RuntimeError, match="with its engine serving"):
        world.from_template("clone", "failed-build", failing)
    assert engines_left(world.templates / "failed-build") == [], "a failed template build left its engine serving"


def waited_for(condition, what: str) -> None:
    """`condition()` polled until it holds; past `WAIT_SECONDS` the test fails naming `what`, a bound on a defect."""
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert time.monotonic() < deadline, f"no {what} within {WAIT_SECONDS:g} s"
        time.sleep(0.01)


def test_an_engine_whose_start_was_in_flight_when_its_clone_was_stopped_is_stopped_in_turn(world, tmp_path):
    """Hosted run 45582982178's leak: a door started a second engine while the first waited on a lock the test held;
    still trying the lock when teardown stopped the first, the second took it once free and served past the session.
    Made rather than waited for: the second engine is held before it runs (`support.doorengine.held_engine`) until the
    first's lock is free, so its start is in flight across the whole stop; `stop_all` waits for it and stops it. It is
    started by the interpreter the client starts an engine with, so its pid is the one its start record names."""
    from support.doorengine import held_engine
    from tessr.doors.client import _engine_interpreter

    clone = started(world)
    released = tmp_path / "released"
    env = {**world.env, **held_engine(tmp_path / "held", released)}
    late = subprocess.Popen([_engine_interpreter(env), "-m", "tessr.engine.engine", "--repo", str(clone)], cwd=clone,
                            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        waited_for(lambda: late.pid in world.engine_starts(), "the late engine's start record")

        def release_once_free() -> None:
            waited_for(lambda: not held(lock_of(clone)), "the first engine's lock let go")
            released.touch()

        releaser = threading.Thread(target=release_once_free, daemon=True)
        releaser.start()
        world.stop_all()
        releaser.join(WAIT_SECONDS)
        assert not releaser.is_alive(), "the first engine's lock was never let go"
        assert not held(lock_of(clone)) and world.engine_starts() == [], "an engine outlived stop_all"
        assert late.wait(timeout=WAIT_SECONDS) == 0, "the late engine was not stopped as a served engine is"
    finally:
        released.touch()
        if late.poll() is None:
            world.stop_all()
        late.wait(timeout=WAIT_SECONDS)


# Waits for the file argv[1] names, then runs the engine command HELD_SPAWN_ENGINE holds (JSON) until it exits: a spawn
# whose interpreter has not run yet, held there. The command is not on this process's own command line, where
# `ENGINE_STARTS_SHIM` would take this process for the engine.
HELD_SPAWN = """
import json, os, subprocess, sys, time
bound = float(os.environ["HELD_SPAWN_SECONDS"])
deadline = time.monotonic() + bound
while not os.path.exists(sys.argv[1]):
    assert time.monotonic() < deadline, "never released"
    time.sleep(0.01)
engine = json.loads(os.environ.pop("HELD_SPAWN_ENGINE"))
sys.exit(subprocess.run(engine, stdin=subprocess.DEVNULL, timeout=bound).returncode)
"""


def test_an_engine_spawned_whose_interpreter_has_not_run_yet_is_waited_for_and_stopped(world, tmp_path):
    """The leak a code review reproduced 20 times in 20: a `tessr` process that starts an engine without waiting (a
    completion's `unanswered`, ADR-31.2.7) writes `<token>.spawned` before its spawn (`ENGINE_STARTS_SHIM`), and the
    engine records its own start only once its interpreter runs; a stop that reads the engines' own records alone
    returns before then, and the engine serves past the test. Made rather than waited for: the spawn record is written
    as the shim writes it, and the engine is held before its interpreter runs until `stop_all`'s first wait, so an
    implementation that returns without waiting releases it only after it returned, and the engine is found serving."""
    from tessr.doors.client import _engine_interpreter

    clone = world.clone(world.seeded_remote(), "clone")
    world.clones.append(clone)
    name = "held.spawned"
    (world.starts / name).touch()
    released = tmp_path / "released"
    engine = [_engine_interpreter(world.env), "-m", "tessr.engine.engine", "--repo", str(clone)]
    env = {**world.env, "TESSR_TEST_ENGINE_SPAWN": name, "HELD_SPAWN_SECONDS": str(WAIT_SECONDS),
           "HELD_SPAWN_ENGINE": json.dumps(engine)}
    spawn = subprocess.Popen([sys.executable, "-c", HELD_SPAWN, str(released)], cwd=clone, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep = time.sleep
    waited = []

    def release(seconds: float) -> None:
        released.touch()
        waited.append(seconds)
        sleep(seconds)

    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(support_world.time, "sleep", release)
            world.stop_all()
        released.touch()
        waited_for(lambda: not starts_in_flight(world.starts), "settled engine start")
        assert not held(lock_of(clone)), (
            f"the engine whose spawn was in flight when stop_all ran serves past it; stop_all waited {len(waited)} "
            "times")
        assert spawn.wait(timeout=WAIT_SECONDS) == 0, "the held engine was not stopped as a served engine is"
    finally:
        released.touch()
        if spawn.poll() is None:
            waited_for(lambda: not starts_in_flight(world.starts), "settled engine start")
            world.stop_all()
        spawn.wait(timeout=WAIT_SECONDS)


def test_the_tessr_a_hook_finds_on_its_path_records_the_engine_it_starts(world, tmp_path):
    """A leak met once in some three hundred tests of the hooks: the `tessr` of the world's `PATH`, a script and no
    `python -m tessr`, started an engine with no spawn record, so `stop_all` returned before the engine's interpreter
    ran. The class such a process creates its children with is the one that writes the record."""
    shown = "import subprocess\nprint(subprocess.Popen.__name__)\n"
    for name, creates in (("tessr", "_Spawned"), ("other", "Popen")):
        shim = command_shim(tmp_path / name, name, shown)
        ran = run_bounded([git_shell("sh"), "-c", name], cwd=tmp_path, capture_output=True, encoding="utf-8",
                          env={**world.env, "PATH": path_first(shim.parent, world.env["PATH"])})
        assert (ran.returncode, ran.stdout.strip()) == (0, creates), (name, ran.stdout, ran.stderr)


def test_an_engine_a_command_of_another_build_starts_records_its_start_in_the_world(world):
    """Hosted run 51131218732's leak: a build before schema 15, named alone on the command's `PYTHONPATH`, started two
    engines of one clone, and the second, whose start was recorded nowhere, served past the session. A command given a
    `PYTHONPATH` of its own records its engine's start where `stop_all` reads it, and still runs that path's package."""
    clone = world.clone(world.seeded_remote(), "clone")
    other = {"PYTHONPATH": str(package_copy(world.root / "other"))}
    (Path(other["PYTHONPATH"]) / "tessr/another_build.py").touch()
    assert world.tessr(clone, "status", env=other).code == 0
    endpoint = Client(clone).endpoint()
    assert endpoint["build"] == build_of(world, other) != build_of(world, {}), "the engine is not of the build named"
    records = sorted(int(record.stem) for record in world.starts.glob("*.lock"))
    assert endpoint["pid"] in records, (f"the engine {endpoint['pid']} is not among the start "
                                       f"records {records} under {world.starts}")


def test_an_engine_an_in_process_client_starts_records_its_start_in_the_world(world):
    """Hosted runs 47358572219 and 47498295781's leak: AC-230's in-process door started two engines of one clone, the
    second still starting when `stop_all` stopped the first, then serving past the session. An engine started with this
    process's environment (`Client._start`), under the `world` fixture, records its start where `stop_all` reads it
    (`World.sandbox_this_process`), so the in-flight wait above covers it as it covers one the world spawns."""
    clone = world.clone(world.seeded_remote(), "clone")
    world.clones.append(clone)
    client = Client(clone)
    client._start()
    waited_for(lambda: client.engine_running() and client.endpoint() is not None, "engine serving the clone")
    records = sorted(int(record.stem) for record in world.starts.glob("*.lock"))
    assert records == [client.endpoint()["pid"]], f"start records {records} under {world.starts}"


def test_an_engine_an_in_process_client_spawns_is_in_flight_before_its_interpreter_runs(world, monkeypatch):
    """Hosted run 49261275952's leak (part 4 of a pull request that touched no door): AC-230's in-process door left an
    engine serving past the session, every test passed. The engine's own record comes only once its interpreter runs,
    so an in-process spawn that wrote none before it left a window, as long as the runner's load makes the interpreter's
    start, in which `stop_all` saw no start in flight and returned. Made rather than waited for: what `stop_all` reads is
    read at each instant a child is created, before any interpreter of it can run, and names that spawn alone. On
    Windows a job that forbids breaking away refuses the first creation (`Client._start`), whose record goes with it."""
    seen: list[list[str]] = []
    create = subprocess.Popen._execute_child

    def created(self, args, *rest):
        if "tessr.engine.engine" in args:
            seen.append(starts_in_flight(world.starts))
        return create(self, args, *rest)

    clone = world.clone(world.seeded_remote(), "clone")
    world.clones.append(clone)
    client = Client(clone)
    with monkeypatch.context() as patch:
        patch.setattr(subprocess.Popen, "_execute_child", created)
        client._start()
    assert seen and all(len(read) == 1 and read[0].endswith(".spawned") for read in seen), (
        f"what stop_all read at each creation of the engine's process: {seen}")
    waited_for(lambda: not starts_in_flight(world.starts), "settled engine start")
    assert client.engine_running(), "the spawned engine never served its clone"


def test_a_start_handed_from_its_spawn_record_to_its_own_between_two_reads_is_still_in_flight(tmp_path, monkeypatch):
    """Hosted run 49297747367's leak (part 5; EX-38's completion starts an engine it does not wait for): an engine
    hands its start from its spawn record to its own, locking `<pid>.lock` then deleting `<token>.spawned`
    (`ENGINE_STARTS_SHIM`). A reading of its own records first, then the spawn records, that falls across the hand-over
    reads neither, so the stop that follows finds no engine and the engine serves past it. Made rather than waited
    for: the hand-over is made right after the reading's first look at the folder, whichever records it looks at."""
    starts = tmp_path / "engine-starts"
    starts.mkdir()
    spawned = starts / "token.spawned"
    spawned.touch()
    own: list[int] = []
    glob = Path.glob
    looks: list[str] = []

    def looked(self, pattern, *rest, **options):
        found = list(glob(self, pattern, *rest, **options))
        looks.append(pattern)
        if len(looks) == 1:
            own.append(open_lock(starts / "4242.lock"))
            assert try_lock(own[0])
            spawned.unlink()
        return iter(found)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(Path, "glob", looked)
            read = starts_in_flight(starts)
        assert len(looks) == 2 and read in (["4242"], ["token.spawned"], ["4242", "token.spawned"]), (
            f"a start handed over between the reading's looks {looks}: {read}")
    finally:
        for fd in own:
            os.close(fd)


def test_every_sitecustomize_the_tests_write_records_engine_starts():
    """A process imports only the first `sitecustomize` on its path, so one written past `write_sitecustomize` would
    hide its engines' starts from `stop_all`: no test file names the module's file but the helper's own, `forks.py`,
    which reads it to know whether a start is the usual one, and this one."""
    tests = Path(support_world.__file__).resolve().parents[1]
    naming = sorted(path.relative_to(tests).as_posix() for path in tests.rglob("*.py")
                    if '"sitecustomize.py"' in path.read_text("utf-8") and path != Path(__file__).resolve())
    assert naming == ["support/forks.py", "support/world.py"], naming


def test_a_door_its_test_left_running_is_ended_at_teardown(world):
    """A session its test never closed, as a test that fails before its `close` leaves it: `stop_all` ends the door as
    an editor does, by closing its input (UGD-5), and the door has exited when it returns."""
    session = Session(world, brief_repo(world))
    assert session.proc.poll() is None
    world.stop_all()
    assert session.proc.poll() is not None, "the door outlived its world's teardown"
    assert session.errors.whole() == b"", "a door whose input ends exits with nothing on its standard error"


def test_a_knowledge_folders_engine_settles_its_start_and_is_seen_by_the_leak_check(world):
    """Hosted run 49297747367 part 5 asked whether an engine serving a knowledge folder (ADR-30.2.7) escapes teardown.
    One started under a world (`Client._start` with `kb`, as `tessr kb import` and every door outside a clone start it)
    is started `--kb`, not `--repo`, and its engine lock is its folder's runtime's under the user's cache directory, not
    a clone's: its start settles once it takes that lock, as a clone's does (`ENGINE_STARTS_SHIM`), and while it serves,
    `knowledge_engines_left` names it where `engines_left`, which reads clones, cannot."""
    folder = world.root / "kb"
    folder.mkdir()
    write_lf(folder / "trust.toml", "schema = 1\n")
    client = Client(folder, kb=folder)
    client._start()
    try:
        waited_for(lambda: client.engine_running() and client.endpoint() is not None, "engine serving the folder")
        waited_for(lambda: not starts_in_flight(world.starts), "settled start of the folder's engine")
        runtime = client.runtime.dir
        assert knowledge_engines_left(world.root) == [runtime], (runtime, knowledge_engines_left(world.root))
        assert engines_left(world.root) == [], "a knowledge folder's engine serves no clone"
    finally:
        client.request("POST", SHUTDOWN_PATH, None, start=False)
    waited_for(lambda: not client.engine_running(), "stopped engine of the folder")
    assert knowledge_engines_left(world.root) == []
