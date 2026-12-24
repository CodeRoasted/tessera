"""A Registry `plan` (PLN) whose Ledger is ended and started again, in throwaway clones of a local bare remote: the
tests that ask whether an old number is granted again share it. Each step a test needs before its question goes through
`done`, which raises `Refused`, a `RuntimeError`, never `AssertionError`: a set-up that fails is no proof of the defect
that a red test states. A refusal that keeps the promise is accepted by `unless_refused`, where the test names it.

When the branch `heph/ledger-trust` lands, the first Ledger of a Registry is started by a person. Three tests must then
run `setup converge` in the clone `a`, just after the last `land` that declares `plan` again (in `test_allocator_late_start`,
after its first one), before anything else happens, and lose their mark: so changed, they pass there. In the last one the
push held is then no longer the one that starts the Ledger.
`test_a_reset_planned_in_a_clone_that_is_behind_a_purge_repeats_no_number` (recovery/test_reset_floor),
`test_a_clone_that_is_behind_a_purge_and_a_clear_is_told_no_push_that_repeats_a_number` (recovery/test_clear_numbers) and
`test_a_ledger_started_late_after_a_purge_repeats_no_number` (registries/test_allocator_late_start).

A fourth loses its mark there and changes nothing else: the case `undone` of
`test_a_ledger_rewound_after_a_purge_of_an_earlier_one_repeats_no_number_to_a_clone_that_saw_past_it`
(recovery/test_purge_numbers),
that case alone; its cases `other_prefix` and `restarted` keep theirs. The other five tests change nothing there."""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from support.world import WAIT_SECONDS, command_shim, path_first

ALLOC = "refs/tessera/alloc/plan"
HEAD = """\
schema = 15

[project]
name = "endings"
"""
ADR = """
[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
PLAN = """
[registries.plan]
prefix = "{prefix}"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""

PAUSE = '''"""The test's git: its first push of the Ledger of `plan` waits until the test lets it go."""
import os, subprocess, sys, time

REAL, HELD, GO = {real!r}, {held!r}, {go!r}
args = sys.argv[1:]
if "push" in args and any({ref!r} in arg for arg in args) and not os.path.exists(HELD):
    open(HELD, "w").close()
    while not os.path.exists(GO):
        time.sleep(0.02)
sys.exit(subprocess.run([REAL, *args]).returncode)
'''


class Refused(RuntimeError):
    """A command that did not exit 0; `code`, the error code it names, or None."""

    def __init__(self, result, what: str):
        super().__init__(f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}")
        named = re.search(r'error\[(E-[A-Z-]+)\]|"code":\s*"(E-[A-Z-]+)"', result.err + result.out)
        self.code = (named[1] or named[2]) if named else None


def done(result, what: str):
    if result.code != 0:
        raise Refused(result, what)
    return result


def unless_refused(codes: tuple[str, ...], step: Callable, *args):
    """What `step(*args)` answers, or None when tessr refused it with one of `codes`: a refusal that repeats no number.
    Any other failure is one of the set-up."""
    try:
        return step(*args)
    except Refused as refused:
        if refused.code not in codes:
            raise
        return None


def git(world, repo: Path, *args: str) -> str:
    """`World.git`, whose failure is one of the set-up."""
    try:
        return world.git(repo, *args)
    except AssertionError as failed:
        raise RuntimeError(f"git {' '.join(args)}: {failed}") from failed


def commit_all(world, repo: Path, message: str) -> str:
    git(world, repo, "add", "-A")
    git(world, repo, "commit", "-q", "--no-verify", "-m", message)
    return git(world, repo, "rev-parse", "HEAD")


def land(world, repo: Path, prefix: str | None = "PLN", horizon: str | None = None, remote: str = "origin") -> str:
    """Land a configuration that declares `adr`, and `plan` under `prefix` unless None, the horizon at `horizon`; its
    commit. The entry files of `plan` leave the working tree, so that none stands where a later mint writes."""
    shutil.rmtree(repo / "docs/plan", ignore_errors=True)
    start = f'\n[horizon]\nstart = "{horizon}"\n' if horizon else ""
    (repo / ".tessera").mkdir(exist_ok=True)
    world.write_config(repo, HEAD + start + ADR + (PLAN.format(prefix=prefix) if prefix else ""), remote)
    commit = commit_all(world, repo, "configuration")
    if remote:
        git(world, repo, "push", "-q", "origin", "main")
    return commit


def started(world, prefix: str | None = "PLN") -> tuple[Path, Path]:
    """The bare remote and a clone `a` of it, `adr` converged, and `plan` too unless `prefix` is None."""
    remote = world.bare()
    seed = world.repo("seed")
    git(world, seed, "remote", "add", "origin", str(remote))
    land(world, seed, prefix)
    a = world.clone(remote, "a")
    done(world.tessr(a, "setup", "converge"), "converge")
    return remote, a


def pulled(world, repo: Path) -> Path:
    git(world, repo, "pull", "-q", "--ff-only")
    return repo


def minted(world, repo: Path, count: int) -> list[str]:
    """The ids that `count` mints in `plan` are granted in `repo`, whose entry files of `plan` leave its tree first."""
    shutil.rmtree(repo / "docs/plan", ignore_errors=True)
    return [json.loads(done(world.tessr(repo, "mint", "plan", f"Plan {n}", "--json"), "mint").out)["id"]
            for n in range(count)]


def granted(world, repo: Path, *ids: str) -> None:
    """Mint in `plan` until `ids` are granted; another id is a failure of the set-up."""
    found = minted(world, repo, len(ids))
    if found != list(ids):
        raise RuntimeError(f"expected {list(ids)} granted, found {found}")


def purged(world, repo: Path) -> dict:
    """The purge of `plan` from `repo`, planned and confirmed; its plan."""
    plan = json.loads(done(world.tessr(repo, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan").out)
    done(world.tessr(repo, "ledger", "purge", "plan", "--confirm", "plan", "--digest", plan["digest"]), "purge")
    return plan


def clear_run(world, repo: Path) -> str:
    """One run of `tessr setup clear` in `repo`, planned and confirmed; which run it was (`phase`)."""
    plan = json.loads(done(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan").out)
    done(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
    return plan["phase"]


def cleared(world, repo: Path) -> None:
    """Both runs of the clear in `repo`, the commit between them landed."""
    shutil.rmtree(repo / "docs/plan", ignore_errors=True)
    phases = [clear_run(world, repo)]
    commit_all(world, repo, "Clear Tessera")
    git(world, repo, "push", "-q", "origin", "main")
    phases.append(clear_run(world, repo))
    if phases != ["tree", "ledgers"]:
        raise RuntimeError(f"a clear runs in two parts, found {phases}")


def pushes_named(text: str) -> list[list[str]]:
    """Each `git push` of a commit to the Ledger of `plan` that `text` names, as git's arguments."""
    return [found.split()[1:] for found in re.findall(rf"git push origin [0-9a-f]{{40}}:{ALLOC}", text)]


@contextmanager
def held_at_its_first_push(world, repo: Path, *argv: str) -> Iterator[Callable]:
    """`tessr <argv>` started in `repo` with a git whose first push of the Ledger of `plan` waits. The block begins once
    that push waits, and is given the function that lets it go and answers the command's result. However the block ends,
    the push is let go and the command waited for: an engine whose git still waits would not stop, and would fail the
    teardown of this test and the end of the session."""
    done(world.tessr(repo, "system", "engine", "stop"), "engine stop")
    held, go = world.root / "push-held", world.root / "push-go"
    shims = world.root / "pausing-git"
    command_shim(shims, "git", PAUSE.format(real=shutil.which("git"), held=str(held), go=str(go), ref=ALLOC))
    what = f"tessr {' '.join(argv)}"
    answers: list = []

    def run() -> None:
        try:
            answers.append(world.tessr(repo, *argv, env={"PATH": path_first(shims, world.env["PATH"])}))
        except BaseException as failed:  # raised again by `go_on`, never lost in this thread
            answers.append(failed)

    thread = threading.Thread(target=run, daemon=True)
    pause = threading.Event()

    def waits() -> None:
        until = time.monotonic() + WAIT_SECONDS
        while not held.exists():
            if time.monotonic() > until:
                raise RuntimeError(f"{what} made no push within {WAIT_SECONDS:g} s")
            if not thread.is_alive():
                raise RuntimeError(f"{what} ended with no push: {answers}")
            pause.wait(0.02)

    def ended() -> None:
        thread.join(timeout=WAIT_SECONDS)
        if thread.is_alive():
            raise RuntimeError(f"{what} still ran {WAIT_SECONDS:g} s after its push was let go")

    def go_on():
        go.touch()
        ended()
        if isinstance(answers[0], BaseException):
            raise RuntimeError(f"{what} gave no answer") from answers[0]
        return answers[0]

    thread.start()
    try:
        waits()
        yield go_on
    finally:
        go.touch()
        ended()
