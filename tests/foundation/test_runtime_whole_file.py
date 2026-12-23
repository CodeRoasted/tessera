"""A file Tessera writes holds its old bytes or all of its new ones, whatever step of the write fails (ADR-3.2, *A file
is written whole, or not at all*): the files of the working tree, one command each, and the clone's own state.

Each case runs on a byte copy of one Local-mode repository: `DEC-1` granted and landed, a draft synced to `DEC-2`, and
`big.md`, 40,000 bytes that still cite the draft's Provisional id, with an uncommitted edit."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.failingwrites import (APPEAR, FOREIGN, HALF, PUBLISH, SHORT, SYNC, TORN, WRITE, FailingWrites, files,
                                   temporary, whole)
from support.world import ask_to_stop, write_lf
from tessr.doors.client import Client

FAILURES = ((HALF, WRITE), ("ENOSPC", WRITE), ("EIO", WRITE), ("EIO", SYNC), ("EIO", PUBLISH))
"""Each failure of a write, `(fault, step)`: half of the bytes taken, then no room; no room; the device's error at the
write, at the sync, at the rename."""
CONFIG = ".tessera/registries.toml"
each_fault = pytest.mark.parametrize("fault,step", ((SHORT, WRITE), *FAILURES))
COMMANDS = {
    "fix": (("fix",), "big.md"),
    "mint-row": (("mint", "tasks", "Oil the hinges"), "tasks.md"),
    "draft-file": (("mint", "adr", "Cache reads", "--provisional"), "DEC-draft"),
    "draft-row": (("mint", "tasks", "Oil the hinges", "--provisional"), "tasks.md"),
    "move": (("registry", "move", "adr", "--path", "docs/decisions"), "registries.toml"),
    "retire": (("retire", "DEC-1", "--force", "--reason", "Over"), "moves"),
    "init": (("init", "--defaults"), "registries.toml"),
}
"""Each command, and a part of the name of the one file whose write is made to fail."""
each_command = pytest.mark.parametrize("command", COMMANDS)


def built(world, name: str) -> Path:
    repo = world.repo(name)
    world.write_config(repo, DRAFTS_REGISTRIES, remote="")
    for path, text in FILES.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "configuration")
    world.git(repo, "checkout", "-q", "-b", "work")
    for argv in (("setup", "converge"), ("mint", "adr", "First"), ("mint", "adr", "Second", "--provisional")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, done.err
    draft = done.out.split("\t")[0]
    assert world.tessr(repo, "sync").code == 0
    line = "A line of the document.\n"
    text = f"As {draft} says.\n" + line * 2000
    write_lf(repo / "big.md", text[:39_999] + "\n")
    world.commit_all(repo, "two decisions, and a document that cites one by its old id")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--ff-only", "work")
    write_lf(repo / "big.md", text[:39_989] + "\nan edit.\n\n")
    assert (repo / "big.md").stat().st_size in range(39_990, 40_001)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    return repo


def empty(world, name: str) -> Path:
    """A repository with no configuration, its decisions there for `tessr init` to declare."""
    repo = world.repo(name)
    (repo / "docs/adr").mkdir(parents=True)
    for number in (1, 2):
        write_lf(repo / f"docs/adr/ADR-{number}.md", f"# ADR-{number} — Decision {number}\n\nBody.\n")
    world.commit_all(repo, "two decisions")
    return repo


@pytest.fixture
def faults(world):
    return FailingWrites(world)


@pytest.fixture
def copies(world):
    """`copies(command)`: a fresh copy of the repository `command` runs in."""
    made = []

    def copy(command: str = "") -> Path:
        name, build = ("empty", empty) if command == "init" else ("whole", built)
        template = world.root / name
        if not template.exists():
            template = world.from_template(name, f"whole-file-{name}", build)
        repo = world.root / f"copy-{len(made)}" / "repo"  # one name for all: `tessr init` writes it
        made.append(repo)
        shutil.copytree(template, repo, symlinks=True)
        world.clones.append(repo)
        return repo
    return copy


def state(repo: Path) -> dict[str, bytes]:
    """The clone's own state: every file under `.git/tessera`, the Derived index left out."""
    runtime = repo / ".git/tessera"
    return {path.relative_to(runtime).as_posix(): path.read_bytes() for path in sorted(runtime.rglob("*"))
            if path.is_file() and path.relative_to(runtime).parts[0] != "index"}


def left(tree: dict[str, bytes]) -> list[str]:
    """The temporary files of `tree`."""
    return [path for path in tree if temporary(path)]


def drawn(text: str) -> str:
    """`text`, the part of a Provisional id each copy of a clone draws for itself made one."""
    return re.sub(r"-draft-[0-9a-f]{6}-", "-draft-······-", text)


def tree_of(repo: Path) -> dict[str, str]:
    return {drawn(path): drawn(data.decode("utf-8")) for path, data in files(repo).items()}


@each_command
def test_a_write_cut_short_with_no_error_changes_nothing_of_what_the_command_does(world, faults, copies, command):
    # refs: AC-draft-fd2ea1-1
    argv, name = COMMANDS[command]
    plain, cut = copies(command), copies(command)
    expected = world.tessr(plain, *argv)
    assert expected.code == 0 and files(plain) != files(cut), expected
    faults.arm(cut, SHORT, WRITE, name=name, lasting=False)
    got = world.tessr(cut, *argv, env=faults.env)
    assert faults.fired(), f"{argv} writes {name} by no `os.write`: {faults.steps()}"
    assert got.code == expected.code, got.err
    assert tree_of(cut) == tree_of(plain)


@each_command
def test_a_step_that_fails_leaves_the_old_bytes_and_no_temporary_file(world, faults, copies, command):
    # refs: AC-draft-fd2ea1-1
    (argv, name), wrong = COMMANDS[command], []
    for fault, step in FAILURES:
        repo = copies(command)
        before = {path: data for path, data in files(repo).items() if name in path}
        faults.arm(repo, fault, step, name=name)
        failed = world.tessr(repo, *argv, env=faults.env)
        fired = faults.fired()
        faults.disarm()
        after = files(repo)
        found = [] if fired else [f"the command makes no such step: {faults.steps()}"]
        if failed.code == 0:
            found.append("exit 0")
        if {path: data for path, data in whole(after).items() if name in path} != before:
            found.append("the file holds neither its old bytes nor nothing")
        found += [f"{path} is left" for path in left(after)]
        wrong += [f"{fault} at the {step}: {item}" for item in found]
        ask_to_stop(Client(repo))
    assert not wrong, "\n".join(wrong)


def test_a_process_ended_in_the_middle_of_a_write_leaves_no_cut_document(world, faults, copies):
    # refs: AC-draft-fd2ea1-1
    wrong = []
    for command in ("draft-file", "draft-row", "fix"):
        (argv, name), repo = COMMANDS[command], copies(command)
        before = {path: data for path, data in files(repo).items() if name in path}
        faults.arm(repo, TORN, WRITE, name=name, lasting=False)
        assert world.tessr(repo, *argv, env=faults.env).code != 0 and faults.fired()
        after = {path: data for path, data in whole(files(repo)).items() if name in path}
        if {path: data for path, data in after.items() if data} != before:
            wrong.append(f"{command}: {({path: len(data) for path, data in after.items()})}")
    assert not wrong, wrong


@pytest.mark.parametrize("argv,path,code", [
    pytest.param(("mint", "adr", "Cache reads"), "docs/adr/DEC-3.md", "E-MINT-EXISTS", id="granted"),
    pytest.param(("mint", "adr", "Cache reads", "--provisional"), "docs/adr/DEC-draft-{part}-2.md", "E-MINT-EXISTS",
                 id="provisional")])
def test_a_new_file_never_replaces_one_that_appeared_at_any_step(world, faults, copies, argv, path, code):
    # refs: AC-draft-fd2ea1-1
    at = 0
    while True:
        repo = copies()
        assert world.tessr(repo, "status", env=faults.env).code == 0
        target = path.format(part=state(repo)["clone-id"].decode("ascii")[:6])
        faults.arm(repo, APPEAR, name=Path(target).name, at=at, appears=target)
        minted = world.tessr(repo, *argv, "--json", env=faults.env)
        reached = faults.fired()
        faults.disarm()
        ask_to_stop(Client(repo))
        if not reached:
            break
        held = (repo / target).read_text("utf-8")
        if held == FOREIGN:
            assert minted.code == 1 and minted.error()["code"] == code, (at, minted.out)
        else:
            assert minted.code == 0 and "Cache reads" in held, (at, minted.out, held)
        assert at > 0 or held == FOREIGN, "the control: a file there before the first step is kept"
        assert left(files(repo)) == [], at
        at += 1
    assert at > 1, faults.steps()


@each_fault
def test_a_provisional_sequence_that_fails_to_be_written_is_read_again_and_gives_no_id_twice(world, faults, copies,
                                                                                            fault, step):
    # refs: AC-draft-fd2ea1-1
    repo, given = copies(), []

    def mint():
        done = world.tessr(repo, "mint", "adr", "Cache reads", "--provisional", env=faults.env)
        given.extend([done.out.split("\t")[0]] if done.code == 0 else [])
        return done

    assert mint().code == 0
    before = state(repo)["provisional.json"]
    faults.arm(repo, fault, step, name="provisional.json", lasting=fault != SHORT)
    failed = mint()
    assert faults.fired(), faults.steps()
    faults.disarm()
    judged(fault, failed, before, state(repo), "provisional.json")
    for _ in range(2):
        again = mint()
        assert again.code == 0, again.err
    assert len(given) == (4 if fault == SHORT else 3) and len(set(given)) == len(given), given


@each_fault
def test_a_high_water_file_that_fails_to_be_written_is_read_by_the_next_command(world, faults, copies, fault, step):
    # refs: AC-draft-fd2ea1-1
    repo = copies()
    before = state(repo)["high-water.json"]
    faults.arm(repo, fault, step, name="high-water.json", lasting=fault != SHORT)
    minted = world.tessr(repo, "mint", "adr", "Cache reads", env=faults.env)
    assert faults.fired(), faults.steps()
    faults.disarm()
    judged(fault, minted, before, state(repo), "high-water.json")
    again = world.tessr(repo, "mint", "adr", "Batch writes", env=faults.env)
    assert again.code == 0 and "DEC-4" in again.out, again.err


@each_fault
@pytest.mark.parametrize("name", ["clone-id", "engine.json"])
def test_a_file_the_engine_s_start_writes_is_whole_or_absent_and_the_next_command_reads_it(world, faults, copies, name,
                                                                                         fault, step):
    """The command that meets a lasting fault waits 3 s for an engine, not the client's 15 s: it is to be refused."""
    # refs: AC-draft-fd2ea1-1
    repo = copies()
    (repo / ".git/tessera" / name).unlink(missing_ok=True)
    faults.arm(repo, fault, step, name=name, lasting=fault != SHORT)
    first = world.tessr(repo, "status", env=faults.env if fault == SHORT else {**faults.env, **faults.short_waits(3)})
    assert faults.fired(), faults.steps()
    faults.disarm()
    judged(fault, first, None, state(repo), name)
    again = world.tessr(repo, "status", env=faults.env)
    assert again.code == 0, again.err
    held = state(repo)[name].decode("utf-8")
    assert json.loads(held) if name == "engine.json" else re.fullmatch(r"[0-9a-f]{32}\n\d+ \d+\n", held), held


def judged(fault: str, result, before: bytes | None, after: dict[str, bytes], name: str) -> None:
    """A write cut short with no error changes nothing of the command; any other fault refuses it, and the state file
    keeps the bytes it had, or stays absent. No temporary file is left."""
    assert (result.code == 0) == (fault == SHORT), (result.code, after.get(name))
    assert fault == SHORT or after.get(name) == before, after.get(name)
    assert left(after) == []
