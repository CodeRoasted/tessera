"""A mint is its own caller's (ADR-3.2.2): one push serves the mints of one environment, in that environment, and a
name's binding is signed and dated by the command that asked for it. The date itself, `GIT_AUTHOR_DATE`, reaches the one
git that names the signer and nothing else.

Each caller reaches the remote through `support.environment.Gate`, which writes whose git pushed. The engine writes a
line once a request waits on its serial queue, so a test holds a push until the queue holds what it needs."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from support.environment import (REGISTRIES, Gate, Said, ended, engine_pid, left_running, made, patient, progress, queued,
                                 real_git, run, script, started, stopped)
from support.names import GLOBAL_REGISTRIES, LEDGER_REF, NAMES, NAMES_HEADER
from support.view import ok
from support.world import path_first, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the gate is a POSIX shell script")
DAY = 86_400
FIRST_DAY = 1_700_000_000
"""The author's date of the first caller, in seconds since the epoch; each other caller's is a day later."""


def signed(environment: dict[str, str], name: str, at: int) -> dict[str, str]:
    """`environment` as the author `name`, a made-up person, has it on the day `at`."""
    return {**environment, "GIT_AUTHOR_NAME": f"Author {name}", "GIT_AUTHOR_EMAIL": f"{name}@example.invalid",
            "GIT_AUTHOR_DATE": f"@{FIRST_DAY + at * DAY} +0000"}


def signature(name: str, at: int) -> str:
    return f"Author {name} <{name}@example.invalid> {FIRST_DAY + at * DAY}"


def names_clone(world, gate: Gate) -> Path:
    """A clone, its remote behind the gate, that declares a Global registry whose Ledger is made and fetched."""
    remote = world.seeded_remote(REGISTRIES + GLOBAL_REGISTRIES, {NAMES: NAMES_HEADER})
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    stopped(world, clone)
    return gate.behind(world, clone)


def bindings(world) -> dict[str, str]:
    """Each name the remote's Ledger binds, with who signed the commit that bound it: `<author> <<email>> <time>`."""
    remote = world.root / "remote.git"
    out = {}
    for commit in world.git(remote, "rev-list", "--reverse", LEDGER_REF).split():
        author = world.git(remote, "show", "-s", "--format=%an <%ae> %at", commit)
        added = [line for line in world.git(remote, "show", "--format=", "-p", "--root", commit).splitlines()
                 if line.startswith("+")]
        for name in (word for line in added for word in line.replace('"', " ").replace("\t", " ").split()):
            if name.startswith("Bound"):
                out.setdefault(name, author)
    return out


def minted(said: Said | None, what: str) -> None:
    assert said is not None and said.code == 0, f"{what}: {said}"


def waiting(world, clone: Path, callers: list[tuple[str, dict[str, str]]], gate: Gate,
            registry: str = "global") -> dict[str, Said | None]:
    """The mint in `registry` of each of `callers`, `(name or title, environment)`: the first one's push held until every other
    waits on the queue, each put there after the one before. What each gave."""
    already = (world.root / "queued").read_bytes().count(b"\n") if (world.root / "queued").exists() else 0
    gate.hold_pushes()
    running = {}
    try:
        for at, (name, environment) in enumerate(callers, start=1):
            running[name] = left_running(world, clone, environment, "mint", registry, name)
            queued(world, already + at)
    finally:
        gate.let_pushes_go()
    return {name: ended(proc, 300) for name, proc in running.items()}


def test_six_environments_make_six_pushes_each_signed_and_dated_by_its_own_caller(world):
    # refs: AC-draft-6aa761-1
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    started(world, clone, gate.caller(here, "starter"))
    names = [f"caller-{at}" for at in range(6)]
    said = waiting(world, clone, [(f"Bound{at}", signed(gate.caller(here, name), name, at))
                                  for at, name in enumerate(names)], gate)
    for name, answer in said.items():
        minted(answer, name)
    assert gate.pushes() == names, f"one push for each environment, in the order they came: {gate.pushes()}"
    assert bindings(world) == {f"Bound{at}": signature(name, at) for at, name in enumerate(names)}


def test_mints_that_outlast_the_answer_bound_behind_others_pushes_are_all_answered(world):
    # refs: AC-draft-6aa761-1
    """The criterion's figures: the bound is 30 s and each of the six pushes takes 7 s, so the last client waits longer
    than the bound. It is told of progress after each push ahead of its own (UGD-21.4), which starts its wait again."""
    gate, here = Gate(world), {**patient(world), "TESSR_MINT_RETRY_SECONDS": "0"}
    clone = names_clone(world, gate)
    started(world, clone, gate.caller(here, "starter"))
    bound = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["answer_seconds"]
    assert bound == 30, f"the premise: an engine whose answer bound is 30 s, not {bound}"
    names = [f"caller-{at}" for at in range(6)]
    gate.each_push_takes(7.0)
    said = waiting(world, clone, [(f"Bound{at}", gate.caller(here, name)) for at, name in enumerate(names)], gate)
    for name, answer in said.items():
        minted(answer, name)
    assert gate.pushes() == names, f"one push for each environment, in the order they came: {gate.pushes()}"
    told = progress(world)
    short = [f"{name}: {told.count(name)}" for at, name in enumerate(names) if told.count(name) < at]
    assert not short, f"fewer answers of progress than pushes ahead: {short}"


def test_two_mints_of_one_environment_share_a_push_with_another_s_between_them(world):
    # refs: AC-draft-6aa761-1
    """Entries, whose mints main already serves by one push where they wait together."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    started(world, clone, gate.caller(here, "starter"))
    first, twice, between = (gate.caller(here, name) for name in ("first", "twice", "between"))
    said = waiting(world, clone, [("First", first), ("Twice A", twice), ("Between", between), ("Twice B", twice)], gate,
                   "dec")
    for name, answer in said.items():
        minted(answer, name)
    assert gate.pushes() == ["first", "twice", "between"], gate.pushes()


def test_two_names_of_one_environment_that_wait_together_each_record_their_own_date(world):
    # refs: AC-draft-6aa761-1
    """A date makes no other environment, and each binding records its own command's."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    started(world, clone, gate.caller(here, "starter"))
    first, twice, between = (gate.caller(here, name) for name in ("first", "twice", "between"))
    said = waiting(world, clone, [("BoundFirst", signed(first, "first", 0)), ("BoundTwiceA", signed(twice, "twice", 1)),
                                  ("BoundBetween", signed(between, "between", 2)),
                                  ("BoundTwiceB", signed(twice, "twice", 3))], gate)
    for name, answer in said.items():
        minted(answer, name)
    assert bindings(world) == {"BoundFirst": signature("first", 0), "BoundTwiceA": signature("twice", 1),
                               "BoundBetween": signature("between", 2), "BoundTwiceB": signature("twice", 3)}
    assert gate.pushes() == ["first", "twice", "twice", "between"], f"a push for each name: {gate.pushes()}"


@pytest.mark.parametrize("starter", ["refused", "reaching"])
def test_a_mint_reaches_the_remote_by_its_own_caller_s_means(world, starter):
    # refs: AC-draft-6aa761-1
    """One environment's `ssh` is refused, the other's is not, in an engine that either of them started."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    gate.refuse("refused")
    callers = {name: gate.caller(here, name) for name in ("refused", "reaching")}
    pid = started(world, clone, callers[starter])
    refused = run(world, clone, callers["refused"], "mint", "global", "BoundRefused")
    reaching = run(world, clone, callers["reaching"], "mint", "global", "BoundReaching")
    assert engine_pid(clone) == pid
    assert refused.code != 0 and b"E-ALLOC-REMOTE" in refused.err, f"a mint with no way to the remote: {refused}"
    minted(reaching, "a mint that reaches the remote")
    assert list(bindings(world)) == ["BoundReaching"], bindings(world)


def test_a_mint_that_is_refused_fails_no_other_that_waits_with_it(world):
    # refs: AC-draft-6aa761-1
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    gate.refuse("refused")
    started(world, clone, gate.caller(here, "starter"))
    said = waiting(world, clone, [("BoundFirst", gate.caller(here, "first")),
                                  ("BoundRefused", gate.caller(here, "refused")),
                                  ("BoundReaching", gate.caller(here, "reaching"))], gate)
    refused = said["BoundRefused"]
    assert refused is not None and refused.code != 0, f"a mint with no way to the remote: {refused}"
    minted(said["BoundReaching"], "a mint that reaches the remote")
    assert sorted(bindings(world)) == ["BoundFirst", "BoundReaching"], bindings(world)


@pytest.mark.parametrize("argv", [("mint", "global", "Bound"), ("adopt", "docs/dec"), ("sync",)], ids=lambda argv: argv[0])
def test_a_retry_budget_that_is_no_number_is_refused_by_a_running_engine(world, argv):
    # refs: AC-draft-6aa761-1
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    caller = gate.caller(here, "caller")
    write_lf(made(clone / "docs/dec") / "DEC-1.md", "# DEC-1 — First\n\nA decision.\n")
    started(world, clone, caller)
    said = run(world, clone, {**caller, "TESSR_MINT_RETRY_SECONDS": "soon"}, *argv)
    assert said.code != 0 and b"E-CONFIG-ENV" in said.err and b"TESSR_MINT_RETRY_SECONDS" in said.err, said


LOSING = """for last; do :; done
case "$last" in *receive-pack*)
    ref=$({git} --git-dir "{remote}" for-each-ref --format='%(refname)' refs/tessera/alloc/dec)
    head=$({git} --git-dir "{remote}" rev-parse "$ref")
    next=$({git} --git-dir "{remote}" commit-tree -p "$head" -m rival "$head^{{tree}}")
    {git} --git-dir "{remote}" update-ref "$ref" "$next" "$head"
    echo lost >> "{lost}";;
esac
exec sh -c "$last"
"""
"""An `ssh` by which each push of the Ledger comes after another clone's, so each attempt is lost: the Ledger's head
moves by a commit that grants nothing."""


@pytest.mark.parametrize("argv", [("mint", "dec", "Beaten"), ("adopt", "docs/dec"), ("sync",)], ids=lambda argv: argv[0])
def test_a_retry_budget_of_0_ends_a_write_at_the_eighth_lost_attempt(world, argv):
    # refs: AC-draft-6aa761-1
    """The command has the budget, and the engine was started with the default of 30 s."""
    remote = world.seeded_remote(REGISTRIES)
    clone, here = world.clone(remote, "clone"), patient(world)
    ok(world.tessr(clone, "mint", "dec", "First"), "the first mint")
    if argv[0] == "adopt":
        write_lf(clone / "docs/dec/DEC-7.md", "# DEC-7 — To adopt\n\nA decision.\n")
    if argv[0] == "sync":
        ok(world.tessr(clone, "mint", "dec", "Drafted", "--provisional"), "a draft")
    lost = world.root / "lost"
    losing = script(world.root / "losing-ssh", LOSING.format(git=real_git(world), remote=remote, lost=lost))
    world.git(clone, "remote", "set-url", "origin", Gate.url(remote))
    caller = {**here, "GIT_SSH_COMMAND": str(losing), "GIT_SSH_VARIANT": "simple"}
    started(world, clone, caller)
    said = run(world, clone, {**caller, "TESSR_MINT_RETRY_SECONDS": "0"}, *argv)
    attempts = lost.read_text("utf-8").count("lost") if lost.exists() else 0
    assert said.code != 0 and b"E-ALLOC-CONTENTION" in said.err and b"8 lost attempts" in said.err and attempts == 8, \
        f"{attempts} attempts lost: {said}"


# -- the author's date -------------------------------------------------------------------------------------------------

def test_the_author_s_date_reaches_the_one_git_that_names_the_signer(world):
    # refs: AC-draft-6aa761-1
    """A `git` first on `PATH` writes, for each call of the engine, whether it was given the date; a clean filter and a
    pre-push hook write whether they were. The engine is started by a command that has a date, as the hook of a commit
    has, and each command of the list has another."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    calls, programs = world.root / "git-calls", world.root / "program-calls"
    dated = '"${GIT_AUTHOR_DATE+dated}"'
    git = script(world.root / "telling/git", f'echo "$PPID {dated} $*" >> "{calls}"\nexec "{real_git(world)}" "$@"\n')
    told = script(world.root / "told-filter", f'echo "filter "{dated} >> "{programs}"\nexec cat\n')
    write_lf(clone / ".git/info/attributes", "*.md filter=told\n")
    world.git(clone, "config", "filter.told.clean", str(told))
    script(clone / ".git/hooks/pre-push", f'echo "pre-push "{dated} >> "{programs}"\n')
    write_lf(made(clone / "docs/dec") / "DEC-7.md", "# DEC-7 — Untracked\n\nSee DEC-999.\n")
    caller = {**gate.caller(here, "caller"), "PATH": path_first(git.parent, here["PATH"])}
    pid = started(world, clone, signed(caller, "starter", 0))
    for at, argv in enumerate([("check",), ("find", "dec", "decision"), ("status",), ("mint", "global", "Bound")], 1):
        run(world, clone, signed(caller, "caller", at), *argv)
    assert engine_pid(clone) == pid
    engines = [line.split(" ", 2)[1:] for line in calls.read_text("utf-8").splitlines() if line.startswith(f"{pid} ")]
    assert engines, f"the premise: the engine's git calls are written: {calls.read_text('utf-8')}"
    given = [argv for date, argv in engines if date]
    assert len(given) == 1 and "GIT_AUTHOR_IDENT" in given[0], \
        f"{len(given)} of the engine's {len(engines)} gits were given the author's date, the first of them: {given[:5]}"
    spoken = programs.read_text("utf-8").splitlines()
    assert set(spoken) == {"filter ", "pre-push "}, f"a program that git starts was given the date, or none ran: {spoken}"
    assert bindings(world) == {"Bound": signature("caller", 4)}


def test_a_binding_is_dated_by_the_commit_whose_command_asked_for_it(world):
    # refs: AC-draft-6aa761-1
    """The date alone: two mints of one shell, one after the other, in an engine that a command of a third date
    started."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    shell = gate.caller(here, "shell")
    started(world, clone, signed(shell, "shell", 0))
    for at in (1, 2):
        minted(run(world, clone, signed(shell, "shell", at), "mint", "global", f"Bound{at}"), f"Bound{at}")
    assert bindings(world) == {"Bound1": signature("shell", 1), "Bound2": signature("shell", 2)}


def test_a_mint_alone_is_signed_by_its_caller(world):
    # refs: AC-draft-6aa761-1
    """A green control: the caller who started the engine is the author of its own binding."""
    gate, here = Gate(world), patient(world)
    clone = names_clone(world, gate)
    caller = signed(gate.caller(here, "caller"), "caller", 3)
    started(world, clone, caller)
    minted(run(world, clone, caller, "mint", "global", "Bound"), "the mint")
    assert (gate.pushes(), bindings(world)) == (["caller"], {"Bound": signature("caller", 3)})
