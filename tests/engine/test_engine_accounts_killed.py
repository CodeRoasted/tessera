"""The two lines that move what root left out of the user's way are killed at each of their steps, and one meets a disk
that is full (ADR-3.2.2, "Another account"). What the next command says is then run as printed, until the user's own
command passes: no ref, stash, High-water mark or setting is lost on the way."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest

from support.accounts import IN_PLACE, PYTHON, ROOT, SET_ASIDE, Accounts, lines, refused
from support.accountwork import DIGESTS, root_works, work

STEPS = ["while it copies", "before its first move", "before its second move"]
KILLED = """PATH="${{PATH#*:}}"
case "$NAME $*" in {when}) {part}
echo killed >> "{told}"; kill -9 0;; esac
exec "$NAME" "$@"
"""
PART = 'for last; do :; done; mkdir -p "$last"; [ ! -d "$2" ] || cp -RP "$2" "$last/part" 2>/dev/null || :'
"""What a `cp` has done when it is killed: not all of the copy."""
IN_A_GROUP = "import os, sys\nos.setsid()\nos.execvp(sys.argv[1], sys.argv[1:])\n"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def killed(two, line: str, cwd: Path, place: str, step: str) -> None:
    """The line, run as printed by a shell that dies with the program that it has started, at `step` for `place`."""
    told, name = two.open_log("killed"), "cp" if step == STEPS[0] else "mv"
    source = shlex.quote(place)
    when = {STEPS[0]: f'"cp -RP "*{source}*', STEPS[1]: f'"mv "{source}" "*',
            STEPS[2]: f'"mv "{source}.*.new" "{source}'}[step]
    program = two.program(f"killed-{STEPS.index(step)}/{name}",
                          f"NAME={name}\n" + KILLED.format(when=when, part=PART if name == "cp" else ":", told=told))
    env = two.environment(two.user, PATH=f"{program.parent}:{two.path}")
    said = two.run(two.user, PYTHON, "-I", "-c", IN_A_GROUP, "sh", "-c", line, cwd=cwd, env=env)
    assert lines(told) == ["killed"] and said.code != 0, f"the premise: the line is killed {step} of {place}: {said}"


def every_file(two, folder: Path) -> dict[str, str]:
    return json.loads(two.script_as_root(DIGESTS, str(folder)))


def unchanged_but_the_log(two, git_dir: Path, before: dict[str, str], log: bytes, said) -> None:
    """No file is made or changed. The engine that still runs adds to its log when it will, such as for a slow request."""
    now, name = every_file(two, git_dir), "tessera/engine.log"
    assert {**now, name: ""} == {**before, name: ""}, f"a file is made or changed: {said}"
    assert log_of(two, git_dir).startswith(log), f"what the engine's log held is gone: {said}"


def log_of(two, git_dir: Path) -> bytes:
    return two.run(ROOT, "sh", "-c", '[ ! -e "$1" ] || cat "$1"', "sh", str(git_dir / "tessera/engine.log")).out


def ends_the_move(two, said, place: Path) -> None:
    """The user's command gives the last move of a line that was killed, by its whole path, and the user runs it."""
    following = refused(said, code="E-GIT")
    told = "end the copy that was stopped between its two moves, then run the command again: "
    words = shlex.split(following.removeprefix(told))
    assert following.startswith(told) and len(words) == 3, following
    assert words[0] == "mv" and words[1].startswith(f"{place}.") and words[1].endswith(".new") and words[2] == str(place), following
    two.ok(two.user, "mv", *words[1:], cwd=place.parent)


@pytest.mark.parametrize("step", STEPS)
@pytest.mark.parametrize("place", ["refs", "logs", "a folder of objects"])
def test_a_line_killed_in_the_git_directory_loses_nothing(two, place, step):
    # refs: AC-draft-6aa761-1
    made = work(two)
    root_works(made)
    two.ok(ROOT, two.git_program, "branch", "root/made", cwd=made.tree)
    mint = ("mint", "dec", "The user's")
    first = refused(two.tessr(two.user, made.tree, *mint), code="E-GIT")
    told = IN_PLACE.fullmatch(first)
    assert told is not None, f"`next` copies what is in the way, then puts the copy in its place: {first!r}"
    if place == "a folder of objects":
        named = shlex.split(told[1].partition(" for p in ")[2].partition("; do ")[0])
        place = next(one for one in named if one.startswith("objects/"))
    held, stashes, marks = made.holds(), every_file(two, made.git_dir / "logs"), every_file(two, made.git_dir / "tessera")
    killed(two, told[1], made.tree, place, step)
    before, log = (every_file(two, made.git_dir), made.ledgers(made.remote)), log_of(two, made.git_dir)
    for _ in range(3):
        said = two.tessr(two.user, made.tree, *mint)
        if said.code == 0:
            break
        assert made.ledgers(made.remote) == before[1], f"a Ledger moved for a command that failed: {said}"
        if not (made.git_dir / place).exists():
            assert step == STEPS[2], f"the premise: where the line was killed: {said}"
            unchanged_but_the_log(two, made.git_dir, before[0], log, said)
            ends_the_move(two, said, made.git_dir / place)
        else:
            assert step != STEPS[2] or _, "the premise: the line was killed between its two moves"
            again = IN_PLACE.fullmatch(refused(said, code="E-GIT"))
            assert again is not None, said
            two.ok(two.user, "sh", "-c", again[1], cwd=made.tree)
        assert made.holds() == held, "a ref or a stash is gone, or has another id"
        now = every_file(two, made.git_dir / "tessera")
        assert now.get("high-water.json") == marks.get("high-water.json"), "a High-water mark is gone, or has changed"
        assert every_file(two, made.git_dir / "logs") == stashes, "a reflog is gone, or has changed"
    assert said.code == 0, f"the user's mint passes in the end: {said}"


def left_by_root(two, clone: Path) -> tuple[Path, dict[str, str], str]:
    """The user's `tessera/`, its door closed, in which root's `tessr` made the log. What must be kept there, and the line."""
    runtime = clone / ".git/tessera"
    two.trusts(clone)
    assert two.tessr(two.user, clone, "system", "mcp", "close").code == 0
    two.stop(two.user, clone)
    two.ok(two.user, "rm", str(runtime / "engine.log"))
    assert two.tessr(ROOT, clone, "status").code == 0
    two.kill_engines()
    told = SET_ASIDE.fullmatch(refused(two.tessr(two.user, clone, "check", seconds=30), found="root"))
    assert told is not None, "`next` is the user's own way out"
    files = every_file(two, runtime)
    assert {"high-water.json", "doors.json"} <= set(files), f"the premise: what the folder must keep: {sorted(files)}"
    return runtime, {name: files[name] for name in ("high-water.json", "doors.json")}, told[2]


def goes_on(two, clone: Path, runtime: Path, keeps: dict[str, str]) -> None:
    """The user does what each `next` says, until `mint` grants the next number."""
    for _ in range(3):
        before = every_file(two, clone / ".git")
        said = two.tessr(two.user, clone, "mint", "dec", "The user's", seconds=30)
        if said.code == 0:
            break
        if not runtime.exists():
            assert every_file(two, clone / ".git") == before, f"a file is made or changed: {said}"
            ends_the_move(two, said, runtime)
        else:
            told = SET_ASIDE.fullmatch(refused(said, found="root"))
            assert told is not None, said
            two.ok(two.user, "sh", "-c", told[2], cwd=clone)
        now = every_file(two, runtime)
        assert {name: now.get(name) for name in keeps} == keeps, "a High-water mark or the door's state is gone, or has changed"
    assert said.code == 0 and b"DEC-2" in said.out, f"the user's mint passes in the end: {said}"


@pytest.mark.parametrize("step", STEPS)
def test_the_line_of_tessera_s_own_folder_killed_at_a_step_loses_nothing(two, step):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user, "it's a clone")
    runtime, keeps, line = left_by_root(two, clone)
    killed(two, line, clone, "tessera", step)
    assert runtime.exists() == (step != STEPS[2]), "the premise: where the line was killed"
    goes_on(two, clone, runtime, keeps)


def test_the_line_of_tessera_s_own_folder_moves_nothing_on_a_full_disk(two):
    # refs: AC-draft-6aa761-1
    disk = two.small_disk(megabytes=8)
    clone = two.clone(two.user, "it's a clone", folder=disk)
    runtime, keeps, line = left_by_root(two, clone)
    before = every_file(two, runtime)
    filled = two.run(two.user, "sh", "-c", 'cat /dev/zero > "$1"', "sh", str(disk / "fill"))
    assert filled.code != 0 and b"No space left" in filled.err, f"the premise: the disk is full: {filled}"
    said = two.run(two.user, "sh", "-c", line, cwd=clone)
    assert said.code == 1, f"the line stops at the copy that fails: {said}"
    assert every_file(two, runtime) == before, "a file of the folder moved, changed or is gone"
    two.ok(two.user, "rm", str(disk / "fill"))
    goes_on(two, clone, runtime, keeps)
