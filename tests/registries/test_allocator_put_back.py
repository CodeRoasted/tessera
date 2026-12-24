"""A clone whose High-water mark is older than the head its own `git fetch` brought meets a Ledger gone from the remote.
Its user does all that tessr prints, at a terminal. Whatever that is, no number another clone holds is granted again.

The user is `followed`: from the refused mint on, each command of each printed `next:` is run once, `tessr` commands
included, every question answered yes, and the mint is tried again after each, until it passes or nothing is left. A
step that breaks, of the set-up or of the harness, ends in `pytest.fail`, which the mark does not expect."""

from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path

import pytest

from support.paste import judge
from support.premises import premises
from support.terminal import END_OF_INPUT, POSIX_ONLY, Asked
from support.world import World

pytestmark = POSIX_ONLY

REF = "refs/tessera/alloc/dec"
MINT = ("mint", "dec", "Mine")
ONE_TERMINAL = 'exec "$0" -m tessr "$@" 2>&1'
"""Standard error on the terminal too, where the questions of a Ledger are asked."""


def typed(world: World, cwd: Path, *argv: str) -> tuple[int, str]:
    """`tessr <argv>` at a terminal whose user answers yes to every question: `y`, or the key of the Registry where a
    `tessr ledger` command asks for it. Its exit code and all that the terminal shows."""
    with premises():
        terminal = Asked(world, cwd, *argv, launcher=("sh", "-c", ONE_TERMINAL, sys.executable, *argv))
        os.write(terminal.master, (b"dec\n" if argv[0] == "ledger" else b"y\n") * 8 + END_OF_INPUT)
        done = terminal.finish()
    return done.code, done.out.decode("utf-8")


def ran(world: World, cwd: Path, *argv: str) -> str:
    code, shown = typed(world, cwd, *argv)
    if code != 0:
        pytest.fail(f"the premise is refused: tessr {shlex.join(argv)}: {shown}")
    return shown


def number(shown: str) -> str | None:
    found = re.search(r"^(DEC-\d+)\t", shown, re.MULTILINE)
    return found and found[1]


def commands(shown: str) -> list[str]:
    """Every command the `next:` lines of `shown` name, in order, each clause ending on its command line
    (ADR-26.2.24.7)."""
    grammar, found = judge(), []
    for line in re.findall(r"^\s*next: (.+)$", shown, re.MULTILINE):
        for clause in grammar.clauses(line):
            colon = grammar.unquoted(clause).rfind(": ")
            tail = clause.removeprefix("then ")
            if not grammar.starts_a_command(tail) and colon >= 0:
                tail = clause[colon + 2:]
            if grammar.starts_a_command(tail):
                found += tail.split(" && ")
            elif grammar.names_a_command(clause):
                pytest.fail(f"a next: this reader cannot follow: {line}")
    return found


def followed(world: World, clone: Path) -> tuple[str | None, str]:
    """The number the clone's mint is granted at last, None when every printed command was run and it is still refused,
    and what was run and shown."""
    code, shown = typed(world, clone, *MINT)
    told, waiting, met, left = [f"$ tessr {shlex.join(MINT)}\n{shown}"], commands(shown), set(), []
    while code != 0 and waiting:
        command = waiting.pop(0)
        if command in met:
            continue
        met.add(command)
        program, *argv = shlex.split(command)
        if "<" in command or program not in ("tessr", "git"):
            left.append(command)
            continue
        if program == "git":
            with premises():
                shown = world.git(clone, *argv, check=False)
        else:
            code, shown = typed(world, clone, *argv)
            if "E-CLI-USAGE" in shown:
                pytest.fail(f"no command of tessr: {command}: {shown}")
        told.append(f"$ {command}\n{shown}")
        waiting += commands(shown)
        if program == "git" or argv[0] != "mint" or code != 0:
            code, shown = typed(world, clone, *MINT)
            told.append(f"$ tessr {shlex.join(MINT)}\n{shown}")
            waiting += commands(shown)
    history = "\n".join(told)
    if code == 0:
        granted = number(shown)
        return granted or pytest.fail(f"a mint that names no number: {history}"), history
    if left or "error[E-ALLOC-" not in shown:
        pytest.fail(f"the mint never passed, and the user could not follow {left}: {history}")
    return None, history


def ledger_lost(world: World, *, pruned: bool) -> tuple[Path, list[str]]:
    """The clone `b`, its mark at DEC-2 and its fetched view at DEC-3, once the Ledger is gone from the remote and, when
    `pruned`, `git fetch --prune` took that view away; and the numbers the clone `a` holds."""
    with premises():
        remote = world.seeded_remote()
        a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ran(world, a, "setup", "converge")
    held = [number(ran(world, a, "mint", "dec", title)) for title in ("One", "Two")]
    ran(world, b, "setup", "hooks")
    ran(world, b, "system", "fetch")
    held.append(number(ran(world, a, "mint", "dec", "Three")))
    if held != ["DEC-1", "DEC-2", "DEC-3"]:
        pytest.fail(f"the first clone was granted {held}")
    with premises():
        world.git(b, "fetch", "-q", "origin")
        newest = world.remote_refs(remote)[REF]
        world.git(remote, "update-ref", "-d", REF)
        assert newest in world.git(b, "for-each-ref", "refs/tessera/fetched"), "git fetch did not bring the newest head"
        if pruned:
            world.git(b, "fetch", "-q", "--prune", "origin")
            assert newest not in world.git(b, "for-each-ref"), "git fetch --prune left the newest head"
    return b, held


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "the head that git fetch brought is not recorded as seen, so once a prune takes it away, doing what tessr prints "
    "puts the Ledger back at the older High-water mark, and the next mint grants a number another clone holds"))
def test_a_user_who_does_all_that_tessr_prints_is_never_granted_a_number_another_clone_holds(world):
    clone, held = ledger_lost(world, pruned=True)
    granted, history = followed(world, clone)
    assert granted not in held, f"granted twice: {granted}, held by the other clone: {held}\n{history}"


def test_a_user_whose_clone_kept_its_fetched_view_puts_the_newest_ledger_back_and_is_granted_the_number_after_it(world):
    clone, _ = ledger_lost(world, pruned=False)
    granted, history = followed(world, clone)
    assert granted == "DEC-4", history
