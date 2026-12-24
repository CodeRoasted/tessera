"""A mint whose engine is killed while its `git push` runs: what its `next:` shows, and what the next mint is granted.
The push has two moments that a remote's hook can hold: before the ref moves (`pre-receive`) and after it
(`post-receive`). The hook says that it runs and waits to be let go, so no clock decides what happens first. The
sequences are those of `models/engine-succession`, `broken-stale-copy.cfg` and `broken-git-outlives.cfg`."""
from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.world import WAIT_SECONDS, finished, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the hook is a POSIX shell script and the kill a signal")
LEDGER = "refs/tessera/alloc/rulings"


class NotSetUp(Exception):
    """The case a test is about was not made, so what the test says of it was not seen."""


@contextmanager
def _setting_up() -> Iterator[None]:
    """An assertion that fails here is raised as `NotSetUp`: an expected failure names `AssertionError`, and hides none
    of these."""
    try:
        yield
    except AssertionError as failed:
        raise NotSetUp(str(failed)) from failed


def _until(true: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not true():
        assert time.monotonic() < deadline, f"no {what} within {WAIT_SECONDS:g} s"
        time.sleep(0.02)


@contextmanager
def _mint_lost(world, remote: Path, clone: Path, hook: str) -> Iterator[str]:
    """`RUL-3`'s mint, its engine killed while the remote's `hook` holds its push: what the client said. The push is let
    go at the end, and its hook has ended then."""
    arrived, let_go, left = (world.root / name for name in ("arrived", "let-go", "left"))
    path = remote / "hooks" / hook
    write_lf(path, f"#!/bin/sh\ncat >/dev/null\n: > '{arrived}'\nwhile [ ! -e '{let_go}' ]; do sleep 0.02; done\n"
             f": > '{left}'\n")
    path.chmod(0o755)
    mint = subprocess.Popen([sys.executable, "-m", "tessr", "mint", "rulings", "Third"], cwd=clone, env=world.env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    try:
        _until(arrived.exists, "push held by the remote's hook")
        os.kill(json.loads((clone / ".git/tessera/engine.json").read_bytes())["pid"], signal.SIGKILL)
        code, _, err = finished(mint, "the mint whose engine was killed")
        assert code == 2 and "error[E-ENGINE-LOST]" in err, (code, err)
        yield err
    finally:
        let_go.touch()
        _until(left.exists, "end of the hook that held the push")
        path.unlink()


def _minted_twice(world) -> tuple[Path, Path]:
    """A remote and a clone that holds two grants of its own, so its next mint pushes before it fetches (ADR-2.2, *When
    a mint pushes first*)."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    for number, title in enumerate(("First", "Second"), 1):
        minted = world.tessr(clone, "mint", "rulings", title)
        assert (minted.code, minted.out.split()[0]) == (0, f"RUL-{number}"), (minted.out, minted.err)
    return remote, clone


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the next: line of a lost mint names `tessr status`, which "
                   "reads the Ledger as last fetched, so the number the mint was granted is not shown")
def test_the_commands_a_lost_mint_names_show_the_number_it_was_granted(world):
    with _setting_up():
        remote, clone = _minted_twice(world)
        with _mint_lost(world, remote, clone, "post-receive") as said:
            assert world.git(remote, "show", f"{LEDGER}:counter") == "3", "the push had not landed"
            named = said.partition("next: ")[2].strip().rpartition(": ")[2]
            shown = [world.tessr(clone, *words[1:]) for words in map(shlex.split, named.split(" && "))
                     if words[0] == "tessr"]
        assert shown, f"the next: line names no tessr command: {said}"
        assert shown[-1].code == 0, f"{named}: {shown[-1].out}{shown[-1].err}"
    assert "counter 3" in shown[-1].out, f"{named} shows no third number:\n{shown[-1].out}"


def test_a_number_whose_push_lands_after_its_engine_was_killed_is_not_granted_again(world):
    remote, clone = _minted_twice(world)
    with _mint_lost(world, remote, clone, "pre-receive"):
        assert world.git(remote, "show", f"{LEDGER}:counter") == "2", "the push landed before it was let go"
    _until(lambda: world.git(remote, "show", f"{LEDGER}:counter") == "3", "late push of the killed engine")
    late = world.git(remote, "rev-parse", LEDGER)
    again = world.tessr(clone, "mint", "rulings", "Third")
    assert (again.code, again.out.split()[0]) == (0, "RUL-4"), (again.out, again.err)
    assert world.git(remote, "merge-base", late, LEDGER) == late, "the late grant is no longer in the Ledger"
