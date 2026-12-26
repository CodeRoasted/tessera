"""What an engine remembers of a command is its environment's (ADR-3.2.2): the kept answer, the pause after a fetch that
failed, the session's fetch, the work under way, and which sixteen environments are remembered.

Two callers differ here in one variable, `support.environment.CALLER`, that no answer reads. Each reaches the remote
through a gate, an `ssh` that writes which caller's git started it, holds that git or refuses it. So what an engine
remembers shows in the fetches it makes and leaves out, never in a name of its code.

Which memories an engine holds is read in the gits of a hover: an engine that remembers the environment answers from the
graph it kept, and one that does not builds a graph (AC-225). What the clone's last fetch of the ledgers answered is no
environment's memory, and `test_service_fetch_answer` holds it (ADR-22.2.5)."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import pytest

from support.doorengine import held_engine
from support.environment import (BUFFER, CALLER, COMMANDS, PROMPT, REGISTRIES, Gate, Said, asked, base, ended, engine_pid,
                                 environment_repo, ignoring, left_running, own, patient, real_git, run, script, sent,
                                 started, stopped)
from support.mcp import Mcp
from support.scopes import scopes_fixture
from support.world import FETCH_LEDGERS, WAIT_SECONDS, path_first, run_bounded, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the gate is a POSIX shell script")
SESSION = ("system", "hint", "--hook", "claude-code", "--session")
HELD_SECONDS = 10.0
"""How long a fetch is held against a command that must wait for it, the criterion's own figure: a command that answers
sooner is caught, and one that waits is waited for."""


# -- the kept answer ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("command", ["check", "find", "brief", "resolve", "hint"])
def test_an_answer_asked_twice_is_not_kept_for_another_caller(world, command):
    # refs: AC-draft-6aa761-1
    """Each caller asks twice, so what the engine keeps of the first answer is there when the other asks."""
    clone, first = environment_repo(world), base(world)
    second = {**first, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile",
              "GIT_CONFIG_VALUE_0": str(ignoring(world))}
    owned = {"first": own(world, clone, first, command), "second": own(world, clone, second, command)}
    assert owned["first"] != owned["second"], f"the premise: two own answers\n{owned['first']}"
    pid = started(world, clone, first)
    for name in ("first", "first", "second", "second", "first"):
        said = asked(world, clone, {"first": first, "second": second}[name], command)
        assert said == owned[name], f"the {name} caller: {said}\n... where its own answer is:\n{owned[name]}"
    assert engine_pid(clone) == pid


# -- the pause after a fetch that failed -------------------------------------------------------------------------------

def test_a_pause_is_its_own_caller_s(world):
    # refs: AC-draft-6aa761-1
    """A `check` of a number above the view fetches. One caller's fetch fails; another's `check` fetches all the same,
    and the first's still does not, after two commands in each of twenty other environments."""
    gate, here = Gate(world), patient(world)
    clone = gate.behind(world, environment_repo(world))
    refused, reaching = gate.caller(here, "refused"), gate.caller(here, "reaching")
    gate.refuse("refused")
    owned = own(world, clone, reaching, "check")
    started(world, clone, refused)
    asked(world, clone, refused, "check")
    before = gate.fetches("refused")
    assert before >= 1, f"the premise: a check that fetches: {gate.calls()}"
    reached = gate.fetches("reaching")
    said = asked(world, clone, reaching, "check")
    assert gate.fetches("reaching") == reached + 1, f"another caller's pause held this one's fetch: {gate.calls()}\n{said}"
    assert said == owned, f"{said}\n... where its own answer is:\n{owned}"
    for at in range(20):
        for _ in range(2):
            run(world, clone, gate.caller(here, f"other-{at}"), "resolve", "DEC-1")
    asked(world, clone, refused, "check")
    assert gate.fetches("refused") == before, f"the pause ended with the memory it was dropped from: {gate.calls()}"


def test_a_pause_holds_in_its_own_environment(world):
    # refs: AC-draft-6aa761-1
    """A green control: a second `check` of the caller whose fetch failed fetches nothing."""
    gate, here = Gate(world), patient(world)
    clone = gate.behind(world, environment_repo(world))
    refused = gate.caller(here, "refused")
    gate.refuse("refused")
    started(world, clone, refused)
    asked(world, clone, refused, "check")
    asked(world, clone, refused, "check")
    assert gate.fetches("refused") == 1, gate.calls()


def test_two_commits_of_one_shell_are_one_environment(world):
    # refs: AC-draft-6aa761-1
    """A green control: git gives the hook of each commit another `GIT_AUTHOR_DATE`, and the second hook, within the
    pause that the first one's failed fetch began, fetches nothing."""
    gate, here = Gate(world), patient(world)
    clone = gate.behind(world, environment_repo(world))
    shell = gate.caller(here, "shell")
    gate.refuse("shell")
    assert world.tessr(clone, "setup", "hooks").code == 0
    write_lf(clone / "docs/notes.md", "# Notes\n\nSee DEC-3.\n")
    world.git(clone, "add", "docs/notes.md")
    started(world, clone, shell)
    for date in ("2026-01-02T03:04:05+00:00", "2026-01-02T03:05:06+00:00"):
        done = run_bounded(["git", "commit", "-q", "-m", "notes"], cwd=clone, env={**shell, "GIT_AUTHOR_DATE": date},
                              capture_output=True)
        assert done.returncode != 0, "the premise: the hook refuses the commit"
    assert gate.fetches("shell") == 1, gate.calls()


# -- a Scope's fetch ---------------------------------------------------------------------------------------------------

def scoped(world, gate: Gate) -> tuple[Path, dict[str, str]]:
    """A clone that cites a Scope whose store it does not hold yet, and an environment whose git reaches the Scope's
    repository through the gate."""
    scopes = scopes_fixture(world)
    here = patient(world)
    here |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{gate.url(scopes.pub_remote)}.insteadOf",
             "GIT_CONFIG_VALUE_0": scopes.pub_remote.as_posix()}
    stopped(world, scopes.priv)
    return scopes.priv, here


def forgotten(world, clone: Path) -> None:
    """The engine stopped, and the Scopes' stores and their records deleted."""
    stopped(world, clone)
    shutil.rmtree(clone / ".git/tessera/scopes", ignore_errors=True)


def test_a_scope_s_failed_fetch_is_its_own_caller_s(world):
    # refs: AC-draft-6aa761-1
    """Within the ten minutes after one caller's fetch of a Scope failed, another caller's `check` fetches it, verifies
    its Citations, and says nothing of the failure."""
    gate = Gate(world)
    clone, here = scoped(world, gate)
    refused, reaching = gate.caller(here, "refused"), gate.caller(here, "reaching")
    gate.refuse("refused")
    forgotten(world, clone)
    owned = asked(world, clone, reaching, "check")
    whole = gate.calls()
    assert whole and b"notice[scope]" not in owned.out, f"the premise: a fetch, and nothing unverified: {whole}\n{owned}"
    forgotten(world, clone)
    failed = asked(world, clone, refused, "check")
    assert gate.fetches("refused") == 1 and b"notice[scope]" in failed.out, f"the premise: {gate.calls()}\n{failed}"
    said = asked(world, clone, reaching, "check")
    assert gate.calls() == [*whole, "begin refused", "end refused", *whole], f"another caller's failure held this one's fetch: {gate.calls()}\n{said}"
    assert said == owned, f"{said}\n... where its own answer is:\n{owned}"


def test_a_scope_s_lock_orders_two_callers_and_shares_nothing(world):
    # refs: AC-draft-6aa761-1
    """While the fetch of a Scope is held in an environment that cannot reach it, a `check` of one that can waits,
    then fetches the Scope itself; a second check of the first environment neither waits nor fetches."""
    gate = Gate(world)
    clone, here = scoped(world, gate)
    refused, reaching = gate.caller(here, "refused"), gate.caller(here, "reaching")
    gate.refuse("refused")
    forgotten(world, clone)
    owned = asked(world, clone, reaching, "check")
    whole = gate.calls()
    forgotten(world, clone)
    started(world, clone, refused)
    before = len(gate.calls())
    gate.hold("refused")
    held = left_running(world, clone, refused, "check")
    try:
        gate.reaches("begin refused")
        again = ended(left_running(world, clone, refused, "check"))
        assert again is not None and len(gate.calls()) == before + 1, f"a second check of one environment: {gate.calls()}"
        waiting = left_running(world, clone, reaching, "check")
        early = ended(waiting, HELD_SECONDS)
        assert early is None, f"answered while the other's fetch was held: {early}\n... its own answer:\n{owned}"
    finally:
        gate.let_go("refused")
    said = ended(waiting)
    assert ended(held) is not None
    assert gate.calls()[before:] == ["begin refused", "end refused", *whole], gate.calls()
    assert said == owned, f"{said}\n... where its own answer is:\n{owned}"


# -- the session's fetch -----------------------------------------------------------------------------------------------

def never_fetched(world, gate: Gate, ledgers: bool = True) -> Path:
    """A clone that never fetched its ledgers, its remote behind the gate; `ledgers`, whether the remote holds one."""
    if ledgers:
        environment_repo(world)
        clone = world.clone(world.root / "remote.git", "fresh")
    else:
        clone = world.clone(world.seeded_remote(REGISTRIES), "fresh")
    return gate.behind(world, clone)


def briefed(world, clone: Path, environment: dict[str, str]) -> dict:
    """The first `brief` of `DEC-1` of an MCP door started in `environment`, the call's whole result."""
    door = Mcp(world, clone, env=environment)
    try:
        return door.tool("brief", {"address": "DEC-1"})
    finally:
        door.close()


def test_a_session_s_failed_fetch_leaves_another_caller_s_its_own(world):
    # refs: AC-draft-6aa761-1
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    refused, reaching = gate.caller(here, "refused"), gate.caller(here, "reaching")
    gate.refuse("refused")
    run(world, clone, refused, *SESSION)
    gate.reaches("end refused")
    result = briefed(world, clone, reaching)
    assert gate.fetches("reaching") == 1, f"no fetch of the door's own environment: {gate.calls()}\n{result}"
    assert result.get("isError") is not True, result


def test_a_session_s_fetch_that_succeeded_serves_every_caller_by_the_clone_s_files(world):
    # refs: AC-draft-6aa761-1
    """A green control: the clone holds the ledgers, so a door in another environment fetches nothing."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    first = briefed(world, clone, gate.caller(here, "reaching"))
    gate.refuse("refused")
    second = briefed(world, clone, gate.caller(here, "refused"))
    assert first.get("isError") is not True and second == first, (first, second)
    assert gate.calls() == ["begin reaching", "end reaching"], gate.calls()


def test_a_remote_with_no_ledger_is_asked_once_for_the_clone(world):
    # refs: AC-draft-6aa761-1
    """The door of another environment reads what the first one's fetch answered (ADR-22.2.5)."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate, ledgers=False)
    door = Mcp(world, clone, env=gate.caller(here, "one"))
    for _ in range(2):
        door.tool("brief", {"address": "DEC-1"})
    door.close()
    assert gate.fetches("one") == 1, f"two reads of one environment: {gate.calls()}"
    result = briefed(world, clone, gate.caller(here, "two"))
    assert gate.fetches("two") == 0, f"a read of another environment: {gate.calls()}\n{result}"


def test_a_session_start_gone_before_its_engine_serves_still_has_the_ledgers_fetched(world):
    # refs: AC-draft-6aa761-1
    """The engine that the session start starts is held until that command has ended. Once it serves, it fetches the
    ledgers in that command's environment, and the clone's door reads them with no fetch of its own."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    released = world.root / "released"
    held = held_engine(world.root / "held-engine", released)
    caller = {**gate.caller(here, "gone"), **held, "PYTHONPATH": held["PYTHONPATH"]}
    try:
        said = run(world, clone, caller, *SESSION)
        assert (said.code, gate.calls()) == (0, []), f"the premise: gone before its engine serves: {said}{gate.calls()}"
    finally:
        released.touch()
    gate.reaches("end gone")
    assert gate.calls() == ["begin gone", "end gone"], gate.calls()
    result = briefed(world, clone, gate.caller(here, "reader"))
    assert result.get("isError") is not True and gate.fetches("reader") == 0, f"{result}\n{gate.calls()}"


def test_a_remote_with_no_ledger_is_asked_once_for_two_working_trees(world):
    # refs: AC-draft-6aa761-1
    """`GIT_DIR` ties a second folder to the clone, and both commands hold it: their variables are the same, and their
    working trees are not. Both give the remote one URL, so one fetch answers for both."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate, ledgers=False)
    caller = {**gate.caller(here, "one"), "GIT_DIR": str(clone / ".git")}
    other = Path(shutil.copytree(clone, world.root / "other-tree", ignore=shutil.ignore_patterns(".git")))
    for at, tree in enumerate([clone, other, clone, other]):
        door = Mcp(world, tree, env=caller)
        door.tool("brief", {"address": "DEC-1"})
        door.close()
        assert gate.fetches("one") == 1, f"read {at}, in {tree.name}: {gate.calls()}"


def test_two_addresses_of_one_remote_are_asked_in_turn(world):
    # refs: AC-draft-6aa761-1, AC-560
    """Two callers whose git reads another address for `origin`, neither remote with a Ledger. The clone holds one view, and
    the answer of the fetch that wrote it: each caller asks its own address again after the other did, and not twice in a
    row. Once the clone's configuration gives both one address, one fetch answers for both."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate, ledgers=False)
    url, callers = world.git(clone, "config", "remote.origin.url"), {}
    for name in ("one", "two"):
        copy = Path(shutil.copytree(world.root / "remote.git", world.root / f"{name}.git"))
        callers[name] = {**gate.caller(here, name), "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{gate.url(copy)}.insteadOf",
                         "GIT_CONFIG_VALUE_0": url}
    for turn in (1, 2):
        for name, caller in callers.items():
            for _ in range(2):
                briefed(world, clone, caller)
                assert gate.fetches(name) == turn, f"{name}, turn {turn}: {gate.calls()}"
    world.git(clone, "remote", "set-url", "origin", gate.url(world.root / "one.git"))
    for name, more in (("one", 1), ("two", 0)):
        briefed(world, clone, callers[name])
        assert gate.fetches(name) == 2 + more, f"{name}, one address for both: {gate.calls()}"


# -- what an engine holds once a command has ended ----------------------------------------------------------------------

SEARCHED = """
import sys as _sys
if "tessr.engine.engine" in _sys.orig_argv:
    import gc as _gc, os as _os, threading as _threading, time as _time, types as _types

    def _holders(wanted):
        seen, stack, found = set(), [*_gc.get_objects(), *(frame.f_locals for thread, frame in _sys._current_frames().items()
                                                           if thread != _threading.get_ident())], []
        while stack:
            one = stack.pop()
            if id(one) in seen or isinstance(one, _types.ModuleType) and one is _sys.modules[__name__]:
                continue
            seen.add(id(one))
            if isinstance(one, (str, bytes, bytearray)):
                text = one.encode("utf-8", "surrogatepass") if isinstance(one, str) else bytes(one)
                if wanted in text:
                    found.append(type(one).__name__ + " of " + str(len(one)))
            else:
                stack.extend(_gc.get_referents(one))
        return found

    def _search():
        while True:
            try:
                with open({asked!r}, "rb") as _file:
                    wanted = _file.read()[::-1]
                _os.unlink({asked!r})
            except FileNotFoundError:
                _time.sleep(0.02)
                continue
            _gc.collect()
            try:
                found = _holders(wanted)
            except Exception as error:
                found = ["the search failed: " + repr(error)]
            with open({told!r} + ".new", "w") as _file:
                _file.write("\\n".join(found[:20]))
            _os.rename({told!r} + ".new", {told!r})
            del wanted, found

    _threading.Thread(target=_search, daemon=True).start()
"""
"""A thread of the engine's that, when a test asks, follows every reference of the process for a text, which the test writes
reversed, so that the search never finds its own words."""


def test_no_value_of_a_command_s_variables_stays_in_the_engine_once_it_has_ended(world):
    # refs: AC-draft-6aa761-1
    """The engine is started by another caller. While a command that fetches is held, its secret is found there: the
    search sees what an engine holds."""
    asking, told = world.root / "search", world.root / "searched"
    gate, here = Gate(world), patient(world, shim=SEARCHED.replace("{asked!r}", repr(str(asking))).replace("{told!r}", repr(str(told))))
    clone = never_fetched(world, gate, ledgers=False)
    started(world, clone, gate.caller(here, "starter"))
    secret = "kept-" + os.urandom(12).hex()
    caller = {**gate.caller(here, "bearer"), "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": secret}

    def holders() -> list[str]:
        told.unlink(missing_ok=True)
        (world.root / "search.new").write_bytes(secret.encode()[::-1])
        os.rename(world.root / "search.new", asking)
        until = time.monotonic() + WAIT_SECONDS
        while not told.exists():
            assert time.monotonic() < until, "the engine's search has not ended"
            time.sleep(0.02)
        return told.read_text("utf-8").splitlines()

    gate.hold("bearer")
    held = left_running(world, clone, caller, "system", "fetch")
    try:
        gate.reaches("begin bearer")
        assert holders(), "the premise: the search finds what a request at work holds"
    finally:
        gate.let_go("bearer")
    assert ended(held) is not None
    for argv in (("check",), ("status",), ("mint", "dec", "Of the bearer"), ("system", "hint", "--hook", "claude-code", "--session")):
        run(world, clone, caller, *argv)
    until = time.monotonic() + WAIT_SECONDS
    while (left := holders()) and time.monotonic() < until:
        time.sleep(0.5)
    assert left == [], f"the engine still holds a variable's value: {left}"


# -- work under way ----------------------------------------------------------------------------------------------------

def test_a_door_never_receives_the_failure_of_another_caller_s_fetch(world):
    # refs: AC-draft-6aa761-1
    """A door's first read is sent while another environment's session fetch is held, which then fails: the read is
    answered by a fetch of its own."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    refused, reaching = gate.caller(here, "refused"), gate.caller(here, "reaching")
    gate.refuse("refused")
    gate.hold("refused")
    try:
        run(world, clone, refused, *SESSION)
        gate.reaches("begin refused")
        door = Mcp(world, clone, env=reaching)
        door.post(10, "tools/call", {"name": "brief", "arguments": {"address": "DEC-1"}})
    finally:
        gate.let_go("refused")
    result = door.reply(10)["result"]
    door.close()
    assert result.get("isError") is not True, f"{result}\n{gate.calls()}"
    assert gate.fetches("reaching") == 1, gate.calls()


@pytest.mark.parametrize("ends", ["let go", "made to fail"])
def test_a_check_that_must_fetch_waits_for_its_turn_and_makes_its_own_fetch(world, ends):
    # refs: AC-draft-6aa761-1
    """A `check` of a number above every view must fetch, and is asked while another environment's session fetch is
    held. It waits for its turn on the queue, then makes its own fetch, however the first one ended. The wait is watched
    for half of `HELD_SECONDS`: a slow machine could hide an early answer there, and never make correct code fail."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    alone = gate.behind(world, world.clone(world.root / "remote.git", "alone"))
    for each in (clone, alone):
        write_lf(each / "docs/notes.md", "# Notes\n\nSee DEC-999.\n")
        world.git(each, "add", "docs/notes.md")
    first, reaching = gate.caller(here, "first"), gate.caller(here, "reaching")
    owned = asked(world, alone, reaching, "check")
    before = gate.fetches("reaching")
    assert owned.code == 1 and before == 1, f"the premise: a check that fetches once: {gate.calls()}\n{owned}"
    if ends == "made to fail":
        gate.refuse("first")
    gate.hold("first")
    try:
        run(world, clone, first, *SESSION)
        gate.reaches("begin first")
        waiting = left_running(world, clone, reaching, "check")
        early = ended(waiting, HELD_SECONDS / 2)
        assert early is None, f"answered while the other's fetch was held: {early}"
        assert gate.fetches("reaching") == before, f"two fetches at once: {gate.calls()}"
    finally:
        gate.let_go("first")
    said = ended(waiting)
    assert gate.fetches("reaching") == before + 1, f"its own fetch: {gate.calls()}\n{said}"
    assert said == owned, f"{said}\n... where its own answer is:\n{owned}"


@pytest.mark.parametrize("command", ["status", "find", "brief", "check"])
def test_a_command_that_needs_no_fetch_answers_while_another_caller_s_fetch_is_held(world, command):
    # refs: AC-draft-6aa761-1
    """The clone lacks its ledgers when the session starts. While its fetch is held, git itself brings them, so that no
    command after it has one to fetch."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate)
    first, reaching = gate.caller(here, "first"), gate.caller(here, "reaching")
    argv = {"brief": ("brief", "DEC-1"), "find": ("find", "dec", "first")}.get(command, (command,))
    gate.hold("first")
    try:
        run(world, clone, first, *SESSION)
        gate.reaches("begin first")
        world.git(clone, "fetch", "-q", "--no-tags", str(world.root / "remote.git"), *FETCH_LEDGERS)
        said = ended(left_running(world, clone, reaching, *argv))
        assert "end first" not in gate.calls(), gate.calls()
    finally:
        gate.let_go("first")
    gate.reaches("end first")
    fetched = gate.fetches("reaching")
    stopped(world, clone)
    owned = run(world, clone, reaching, *argv)
    assert (owned.code, gate.fetches("reaching")) == (0, 0), f"the premise: no fetch needed: {gate.calls()}\n{owned}"
    assert said == owned, f"while another caller's fetch was held: {said}\n... where its own answer is:\n{owned}"
    assert fetched == 0, gate.calls()


@pytest.mark.parametrize("command", ["check", "find", "brief", "hint"])
def test_a_scan_held_in_one_environment_holds_no_other(world, command):
    # refs: AC-draft-6aa761-1
    """A clean filter holds every git of one caller while a file exists. Another caller's command answers before the
    first is let go. `resolve` is left out: it reads no converted text, so it answers on an engine so held already."""
    clone, here = environment_repo(world), patient(world)
    held = world.root / "held"
    log = world.root / "scans"
    program = script(world.root / "filter", f'if [ "$HELD_CALLER" = yes ]; then echo held >> "{log}"\n'
                                            f'while [ -f "{held}" ]; do sleep 0.02; done; fi\nexec cat\n')
    write_lf(clone / ".git/info/attributes", "*.md filter=held\n")
    world.git(clone, "config", "filter.held.clean", str(program))
    holding = {**here, "HELD_CALLER": "yes"}
    owned = own(world, clone, here, command)
    stopped(world, clone)
    held.touch()
    first = left_running(world, clone, holding, "check")
    try:
        until = time.monotonic() + WAIT_SECONDS
        while not log.exists():
            assert time.monotonic() < until and first.poll() is None, "the premise: a scan held"
            time.sleep(0.01)
        said = asked_within(world, clone, here, command)
    finally:
        held.unlink()
    assert ended(first) is not None
    assert said == owned, f"while another caller's scan was held: {said}\n... where its own answer is:\n{owned}"


def test_two_commands_under_way_at_once_each_run_git_in_their_own_environment(world):
    # refs: AC-draft-6aa761-1
    """A clean filter holds each caller's `check`. The first is let go while the second is still held, so whatever git
    the engine then starts is the first one's: a `git` on `PATH` writes whose variables it was given. The order is fixed
    by the holds, where two loops meet by chance."""
    clone, here = environment_repo(world), patient(world)
    calls, reached = world.root / "calls", world.root / "reached"
    program = script(world.root / "filter", f'''echo "${{{CALLER}:-nobody}}" >> "{reached}"
while [ -f "{world.root}/held-${CALLER}" ]; do sleep 0.02; done
exec cat
''')
    telling = script(world.root / "telling/git", f'''case "$(ps -o command= -p $PPID)" in *tessr.engine.engine*)
    echo "${{{CALLER}:-nobody}}" >> "{calls}";; esac
exec "{real_git(world)}" "$@"
''')
    write_lf(clone / ".git/info/attributes", "*.md filter=held\n")
    world.git(clone, "config", "filter.held.clean", str(program))
    here = {**here, "PATH": path_first(telling.parent, here["PATH"])}
    callers = {name: {**here, CALLER: name} for name in ("one", "two")}
    owned = own(world, clone, callers["one"], "check")
    started(world, clone, here)
    reached.unlink()
    for name in callers:
        (world.root / f"held-{name}").touch()
    running = {}
    try:
        for name, environment in callers.items():
            running[name] = left_running(world, clone, environment, "check")
            until = time.monotonic() + WAIT_SECONDS
            while not reached.exists() or name not in reached.read_text("utf-8").split():
                assert time.monotonic() < until and running[name].poll() is None, \
                    f"the filter of {name} was not given its variables: {reached.read_text('utf-8') if reached.exists() else None}"
                time.sleep(0.01)
        begun = len(calls.read_text("utf-8").splitlines())
        (world.root / "held-one").unlink()
        first = ended(running["one"])
        after = calls.read_text("utf-8").splitlines()[begun:]
    finally:
        for name in callers:
            (world.root / f"held-{name}").unlink(missing_ok=True)
    second = ended(running["two"])
    assert after, "the premise: the first command starts a git once it is let go"
    assert set(after) == {"one"}, f"gits of the first command, by the caller whose variables they were given: {after}"
    assert (first, second) == (owned, owned), f"{first}\n{second}\n... where the own answer of each is:\n{owned}"


def asked_within(world, clone: Path, environment: dict[str, str], command: str) -> Said | None:
    """`command`'s answer, None where it has not come within the harness's bound on a defect, the held work never let
    go meanwhile."""
    proc = left_running(world, clone, environment, *COMMANDS[command])
    if command == "hint":
        proc.stdin.write(PROMPT)
    return ended(proc)


# -- sixteen environments ----------------------------------------------------------------------------------------------

HIT = {"show-ref", "config", "diff-files", "ls-files", "check-attr", "symbolic-ref"}
"""The gits of a request that the kept graph answers (AC-225): those of its key."""


class Remembered:
    """An engine, and callers that ask it by a hover: a git first on their `PATH` writes each call of the engine's."""

    def __init__(self, world):
        self.world, self.moved = world, world.root / "moved"
        self.log = world.root / "gits"
        self.log.touch()
        program = script(world.root / "telling/git", f"""for word; do case "$skip$word" in -C|-c) skip=x;; x*) skip=;; -*) ;;
*) break;; esac; done
echo "${{{CALLER}:-nobody}} $word" >> "{self.log}"
exec "{real_git(world)}" "$@"
""")
        here = patient(world, self.moved)
        self.here = {**here, "PATH": path_first(program.parent, here["PATH"])}
        self.clone = environment_repo(world)
        started(world, self.clone, self.caller("starter"))

    def caller(self, name: str) -> dict[str, str]:
        return {**self.here, CALLER: name}

    def built(self, name: str) -> bool:
        """Whether one hover of the caller `name` built a graph. It is sent with no process of its own, since these tests
        send hundreds."""
        before = self.log.stat().st_size
        status, text = sent(self.clone, "POST", "/v1/locate", {
            "path": "docs/dec/DEC-1.md", "overlay": {"docs/dec/DEC-1.md": BUFFER}, "line": 3, "character": 9,
            "environment": self.caller(name), "worktree": str(self.clone)})
        assert status == 200 and json.loads(text)["address"] == "DEC-2", text
        calls = [line.split(" ", 1) for line in self.log.read_bytes()[before:].decode().splitlines()]
        assert calls and {who for who, _ in calls} == {name}, f"the gits of the hover of {name!r} ran for another: {calls}"
        return not {words for _, words in calls} <= HIT

    def first(self, name: str) -> None:
        """The one request of a caller the engine does not know."""
        assert self.built(name), f"the first hover of the environment {name!r} built nothing, as if another's graph were its own"

    def twice(self, name: str) -> None:
        """Two requests in a row of a caller the engine does not know."""
        self.first(name)
        assert not self.built(name), f"the premise: a second hover builds nothing: {self.log.read_text('utf-8')[-2000:]}"

    def held(self, name: str) -> bool:
        """Whether the engine still held the memory of `name`."""
        return not self.built(name)

    def assert_held(self, kept: list[str], dropped: list[str]) -> None:
        """`kept` are asked first: asking a caller that is held drops no other."""
        lost = [name for name in kept if not self.held(name)]
        assert not lost, f"dropped, and should be held: {lost}"
        still = [name for name in dropped[:1] if self.held(name)]
        assert not still, f"held, and should be dropped: {still}"


def test_the_seventeenth_environment_drops_the_one_that_asked_least_recently(world):
    # refs: AC-draft-6aa761-1
    engine = Remembered(world)
    names = [f"caller-{at}" for at in range(17)]
    for name in names:
        engine.twice(name)
    engine.assert_held(names[1:], names[:1])


def test_an_environment_that_asked_twice_outlives_a_hundred_that_asked_once(world):
    # refs: AC-draft-6aa761-1
    engine = Remembered(world)
    engine.twice("agent")
    for at in range(100):
        engine.first(f"shell-{at}")
    engine.assert_held(["agent", *(f"shell-{at}" for at in range(85, 100))], ["shell-84"])


def test_an_environment_silent_for_ten_minutes_is_dropped_before_those_that_asked_once(world):
    # refs: AC-draft-6aa761-1
    engine = Remembered(world)
    engine.twice("silent")
    write_lf(engine.moved, "601")
    others = [f"other-{at}" for at in range(16)]
    for name in others:
        engine.first(name)
    engine.assert_held(others, ["silent"])


def test_two_hundred_environments_leave_sixteen_memories(world):
    # refs: AC-draft-6aa761-1
    engine = Remembered(world)
    names = [f"caller-{at}" for at in range(200)]
    for name in names:
        engine.first(name)
    engine.assert_held(names[-16:], [names[-17]])


def test_an_environment_whose_work_is_under_way_is_not_dropped(world):
    # refs: AC-draft-6aa761-1
    """The remote holds no Ledger. While the session's fetch of one environment is held, twenty others send two requests
    each: a second question of the first then joins that same fetch. A fetch made again would wait behind the held one, so
    the engine's queue is empty of any once the clone's next read has waited for its turn."""
    gate, here = Gate(world), patient(world)
    clone = never_fetched(world, gate, ledgers=False)
    started(world, clone, gate.caller(here, "starter"))
    world.git(clone, "remote", "set-url", "origin", gate.url(Path(shutil.copytree(world.root / "remote.git", world.root / "other.git"))))

    def asks(name: str) -> object:
        status, text = sent(clone, "POST", "/v1/session", {"environment": gate.caller(here, name), "worktree": str(clone)})
        assert status == 200, text
        return json.loads(text)["fetch"]

    gate.hold("busy")
    try:
        assert asks("busy"), f"the premise: a session start that fetches: {gate.calls()}"
        gate.reaches("begin busy")
        for at in range(20):
            for _ in range(2):
                asks(f"other-{at}")
        assert asks("busy"), "the held fetch is still the one that the first environment waits for"
    finally:
        gate.let_go("busy")
    gate.reaches("end busy")
    assert run(world, clone, gate.caller(here, "last"), "system", "fetch").code == 0
    assert gate.fetches("busy") == 1, gate.calls()
