"""A High-water mark that cannot be written after a grant (ADR-2.2, *A mark that cannot be written never hides a
number*): the command says which numbers were given and that the mark is not written, and the clone neither fetches nor
gives a number until the mark stands.

Clone A's mark of `adr` is at DEC-3. `high-water.json` is unwritable from the push of the Ledger on, inside the
engine."""

from __future__ import annotations

import errno
import json
import os
from pathlib import Path

import pytest

from support.drafts import ADR, DRAFTS_REGISTRIES, FILES, MOVES, TASKS_REF
from support.failingwrites import SYNC, WRITE, files, refuse_writes
from support.pairs import Pair, pairs
from support.world import write_lf
from tessr.engine.service import MintRequest, Service

MARKS = "high-water.json"
LOCATION = f".git/tessera/{MARKS}"
FETCH_NEXT = "fix the cause, then write the mark: tessr system fetch"
NEXT = {"mint": FETCH_NEXT, "adopt": FETCH_NEXT, "sync": "fix the cause, then sync again: tessr sync",
        "stop": "fix the cause, then validate again: tessr draft stop --plan"}
COMMANDS = {"sync": ("sync",), "stop": ("draft", "stop"), "adopt": ("adopt", "docs/adr/foundations.md")}
each_error = pytest.mark.parametrize("error", ["ENOSPC", "EIO"])
REFUSED_AFTER = {"ENOSPC": "E-ENGINE-EXHAUSTED", "EIO": "E-ENGINE-INTERNAL"}


def prepare(world, clone: Path) -> None:
    """Three numbers of `adr` granted and landed, every Ledger there."""
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.tessr(clone, "mint", "adr", "One", "--also", "Two", "--also", "Three").code == 0
    world.commit_all(clone, "three decisions")
    if world.git(clone, "for-each-ref", "refs/remotes/origin/main"):
        world.git(clone, "push", "-q", "origin", "main")


@pytest.fixture
def copy(world):
    return pairs(world, "unmarked", DRAFTS_REGISTRIES, FILES, prepare)


def unmarked(pair: Pair, error: str, *names: str, race=None) -> None:
    pair.faults.arm(pair.clone, error, WRITE, name=(MARKS, *names), after_push=True, race=race)


def mark(pair: Pair) -> str:
    """The head this clone's High-water mark of `adr` holds."""
    return json.loads(pair.state(MARKS))["adr"]["ledger"]


def errors(result) -> dict[str, dict]:
    """The refusals of a `--json` answer, by code."""
    found = result.error()
    return {item["code"]: item for item in (found if isinstance(found, list) else [found])}


def prepared(pair: Pair, command: str) -> None:
    """What `command` grants two numbers of, or one, in this clone's working tree: drafts, or a file to adopt."""
    if command == "adopt":
        write_lf(pair.clone / "docs/adr/foundations.md", "# Foundations\n")
        return
    pair.world.git(pair.clone, "checkout", "-q", "-b", "work")
    if command == "stop":
        assert pair.run("draft", "start").code == 0
    for title in ("Cache reads", "Batch writes"):
        assert pair.run("mint", "adr", title, "--provisional").code == 0


@each_error
def test_a_mint_whose_mark_is_not_written_writes_its_entry_and_names_its_number(copy, error):
    # refs: AC-draft-fd2ea1-5
    pair = copy()
    before = pair.state(MARKS)
    unmarked(pair, error)
    minted = pair.run("mint", "adr", "Use Postgres", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    path = "docs/adr/DEC-4.md"
    assert (pair.clone / path).is_file() and (pair.clone / path).read_text("utf-8") == "# DEC-4 — Use Postgres\n"
    assert pair.state(MARKS) == before
    refused = errors(minted)
    assert minted.code == 1 and list(refused) == ["E-ALLOC-MARK"], minted.out
    told = refused["E-ALLOC-MARK"]
    assert told["location"] == LOCATION and told["next"] == FETCH_NEXT, told
    assert "DEC-4" in told["message"] and path in told["message"], told
    assert os.strerror(getattr(errno, error)) in told["found"], told
    pair.faults.disarm()
    assert pair.run("system", "fetch").code == 0
    assert mark(pair) == pair.shared()[ADR]


@pytest.mark.skipif(os.name == "nt", reason="Windows opens no folder to sync it")
@each_error
@pytest.mark.parametrize("command", ["mint", *COMMANDS])
def test_a_mark_whose_folder_is_not_synced_is_said_with_each_number_given(copy, command, error):
    # refs: AC-draft-fd2ea1-5
    """The mark's file is written and renamed, and the sync of `.git/tessera` that keeps the rename fails."""
    pair = copy()
    if command != "mint":
        prepared(pair, command)
    held = pair.shared()[ADR]
    pair.faults.arm(pair.clone, error, SYNC, name="tessera", after_push=True)
    stopped = pair.run(*COMMANDS.get(command, ("mint", "adr", "Use Postgres")), "--json")
    assert pair.faults.fired() and set(pair.faults.steps()) == {(SYNC, ".git/tessera")}, pair.faults.steps()
    pair.faults.disarm()
    refused = errors(stopped)
    assert stopped.code == 1 and list(refused) == ["E-ALLOC-MARK"], stopped.out
    told, given = refused["E-ALLOC-MARK"], ["DEC-4", "DEC-5"] if command in ("sync", "stop") else ["DEC-4"]
    assert told["location"] == LOCATION and told["next"] == NEXT[command], told
    assert all(number in told["message"] for number in given), told
    assert os.strerror(getattr(errno, error)) in told["found"], told
    granted = pair.shared()[ADR]
    assert pair.world.git(pair.remote, "rev-list", "--count", f"{held}..{granted}") == "1"
    assert command == "adopt" or all((pair.clone / f"docs/adr/{number}.md").is_file() for number in given)
    assert pair.run("system", "fetch").code == 0 and mark(pair) == granted


def test_each_of_two_mints_of_one_ledger_commit_names_its_own_number(copy, monkeypatch):
    # refs: AC-draft-fd2ea1-5
    """The two wait in the engine's queue together, so one operation serves them; it runs in this process."""
    pair = copy()
    held = pair.shared()[ADR]
    refuse_writes(monkeypatch, MARKS)
    try:
        answers = Service(pair.clone).mint([MintRequest("adr", title, provisional=False) for title in ("Four", "Five")])
    except OSError as failed:
        answers = [failed]
    monkeypatch.undo()
    assert pair.world.git(pair.remote, "rev-list", "--count", f"{held}..{ADR}") == "1"
    assert [(pair.clone / f"docs/adr/DEC-{n}.md").exists() for n in (4, 5)] == [True, True], answers
    told = [[(error.code, error.message) for error in answer.diagnostics] for answer in answers]
    assert [[code for code, _ in each] for each in told] == [["E-ALLOC-MARK"]] * 2, told
    assert "DEC-4" in told[0][0][1] and "DEC-5" not in told[0][0][1], told
    assert "DEC-5" in told[1][0][1] and "DEC-4" not in told[1][0][1], told


@pytest.mark.parametrize("command,code,file", [("mint", "E-MINT-WRITE", "DEC-4.md"),
                                               ("sync", "E-SYNC-CONFLICT", "DEC-4.md")])
def test_a_file_and_a_mark_that_are_both_unwritable_are_both_said(copy, command, code, file):
    # refs: AC-draft-fd2ea1-5
    pair = copy()
    argv = ("mint", "adr", "Use Postgres")
    if command == "sync":
        prepared(pair, command)
        argv = ("sync",)
    unmarked(pair, "ENOSPC", file)
    refused = pair.run(*argv)
    assert pair.faults.fired()
    assert f"error[{code}]" in refused.err and "error[E-ALLOC-MARK]" in refused.err, refused.err
    assert refused.code == (2 if command == "mint" else 1)
    assert "DEC-4" in refused.err and not (pair.clone / "docs/adr" / file).exists()


@each_error
@pytest.mark.parametrize("command", COMMANDS)
def test_a_command_whose_mark_is_not_written_writes_what_landed_and_ends_when_run_again(copy, command, error):
    # refs: AC-draft-fd2ea1-5
    control, pair = copy(), copy()
    for each in (control, pair):
        prepared(each, command)
    assert control.run(*COMMANDS[command]).code == 0
    ended, given = files(control.clone), ["DEC-4"] if command == "adopt" else ["DEC-4", "DEC-5"]
    twice = control.run(*COMMANDS[command]).code
    control.end()
    before, held = pair.state(MARKS), pair.shared()[ADR]
    unmarked(pair, error)
    stopped = pair.run(*COMMANDS[command], "--json")
    assert pair.faults.fired(), pair.faults.steps()
    pair.faults.disarm()
    granted, tree = pair.shared(), files(pair.clone)
    assert granted[ADR] != held and pair.state(MARKS) == before
    finals = [path for path in ended if any(path.endswith(f"{number}.md") for number in given)]
    assert {path: tree.get(path) for path in finals} == {path: ended[path] for path in finals}
    refused = errors(stopped)
    assert stopped.code == 1 and list(refused) == ["E-ALLOC-MARK"], stopped.out
    told = refused["E-ALLOC-MARK"]
    assert all(number in told["message"] for number in given) and told["location"] == LOCATION, told
    assert os.strerror(getattr(errno, error)) in told["found"] and told["next"] == NEXT[command], told
    if command == "stop":
        assert "drafting" in tree[MOVES].decode("utf-8").splitlines()
    assert pair.run(*COMMANDS[command]).code == (twice if command == "adopt" else 0)
    assert files(pair.clone) == ended and pair.shared() == granted, "run again, a second number was given"
    assert mark(pair) == granted[ADR]


@each_error
def test_while_the_mark_cannot_be_written_no_command_fetches_or_pushes_and_reads_answer(copy, world, error):
    # refs: AC-draft-fd2ea1-5
    pair = copy()
    unmarked(pair, error)
    assert pair.run("mint", "adr", "Use Postgres").code != 0 and pair.faults.fired()
    pair.faults.arm(pair.clone, error, WRITE, name=MARKS)
    other = world.clone(pair.remote, "other")
    assert world.tessr(other, "mint", "tasks", "Another clone's").code == 0
    shared, view, marks = pair.shared(), pair.view(), pair.state(MARKS)
    wrong = []
    for argv in (("mint", "adr", "Batch writes"), ("system", "fetch"), ("mint", "adr", "Batch writes")):
        refused = pair.run(*argv, "--json")
        if refused.code != 2 or list(errors(refused)) != [REFUSED_AFTER[error]]:
            wrong.append(f"{argv}: exit {refused.code}: {refused.out[:300]}")
        if (pair.shared(), pair.view()) != (shared, view):
            wrong.append(f"{argv} moved a ref")
    for argv in (("resolve", "DEC-4"), ("brief", "DEC-4"), ("check",)):
        read = pair.run(*argv)
        if read.code != 0 or "E-ENGINE" in read.err or pair.view() != view:
            wrong.append(f"{argv}: exit {read.code}: {read.err[:300]}")
    assert pair.state(MARKS) == marks and not (pair.clone / "docs/adr/DEC-5.md").exists()
    assert not wrong, "\n".join(wrong)
    pair.faults.disarm()
    assert pair.run("system", "fetch").code == 0 and mark(pair) == pair.shared()[ADR]


@pytest.mark.parametrize("argv", [("mint", "adr", "Batch writes"), ("system", "fetch")], ids=["mint", "fetch"])
def test_a_ledger_rewound_past_a_number_whose_mark_was_not_written_is_refused(copy, argv):
    # refs: AC-draft-fd2ea1-5
    pair = copy()
    before = pair.shared()[ADR]
    unmarked(pair, "ENOSPC")
    pair.run("mint", "adr", "Use Postgres")
    assert pair.faults.fired() and pair.shared()[ADR] != before
    pair.faults.disarm()
    pair.world.git(pair.remote, "update-ref", ADR, before)
    refused = pair.run(*argv, "--json")
    assert refused.code == 1 and list(errors(refused)) == ["E-ALLOC-REGRESSION"], refused.out
    assert pair.shared()[ADR] == before
    assert not (pair.clone / "docs/adr/DEC-5.md").exists()
    assert (pair.clone / "docs/adr/DEC-4.md").read_text("utf-8") == "# DEC-4 — Use Postgres\n"


def raced(copy, world, ref: str, registry: str) -> tuple[Pair, str]:
    """A copy, and a commit of `ref` another clone made on the head the copy holds, taken back from the remote for a
    race to put there."""
    pair = copy()
    before = pair.shared()[ref]
    other = world.clone(pair.remote, "other")
    assert world.tessr(other, "mint", registry, "Another clone's").code == 0
    theirs = pair.shared()[ref]
    pair.world.git(pair.remote, "update-ref", ref, before)
    return pair, theirs


def test_a_ledger_that_lost_the_race_is_not_built_again_while_the_mark_cannot_be_written(copy, world):
    # refs: AC-draft-fd2ea1-5
    pair, theirs = raced(copy, world, TASKS_REF, "tasks")
    prepared(pair, "sync")
    assert pair.run("mint", "tasks", "Oil the hinges", "--provisional").code == 0
    held = pair.shared()[ADR]
    unmarked(pair, "ENOSPC", race=(pair.remote, TASKS_REF, theirs))
    stopped = pair.run("sync", "--json")
    assert pair.faults.fired()
    assert pair.shared()[ADR] != held and pair.shared()[TASKS_REF] == theirs, "the lost Ledger was built again"
    refused = errors(stopped)
    assert stopped.code == 1 and list(refused) == ["E-ALLOC-MARK"], stopped.out
    message = refused["E-ALLOC-MARK"]["message"]
    assert "DEC-4" in message and "DEC-5" in message and "tasks" in message, message
    pair.faults.disarm()
    assert pair.run("sync").code == 0
    assert "CHORE-2" in (pair.clone / "docs/tasks.md").read_text("utf-8")


@each_error
def test_a_mint_that_lost_the_race_gives_no_number_while_the_mark_cannot_be_written(copy, world, error):
    # refs: AC-draft-fd2ea1-5
    pair, theirs = raced(copy, world, ADR, "adr")
    before = files(pair.clone)
    unmarked(pair, error, race=(pair.remote, ADR, theirs))
    refused = pair.run("mint", "adr", "Use Postgres", "--json")
    assert pair.faults.fired()
    assert pair.shared()[ADR] == theirs and files(pair.clone) == before
    assert refused.code == 2 and list(errors(refused)) == [REFUSED_AFTER[error]], refused.out


@each_error
def test_in_local_mode_a_mint_whose_mark_is_not_written_names_its_number(world, error):
    # refs: AC-draft-fd2ea1-5
    pair = pairs(world, "unmarked-local", DRAFTS_REGISTRIES, FILES, prepare, remote="")()
    before = pair.state(MARKS)
    assert before is not None and "adr" in json.loads(before)
    unmarked(pair, error)
    minted = pair.run("mint", "adr", "Use Postgres", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    assert (pair.clone / "docs/adr/DEC-4.md").is_file() and pair.state(MARKS) == before
    refused = errors(minted)
    assert minted.code == 1 and list(refused) == ["E-ALLOC-MARK"], minted.out
    assert "DEC-4" in refused["E-ALLOC-MARK"]["message"] and refused["E-ALLOC-MARK"]["next"] == FETCH_NEXT
    pair.faults.disarm()
    assert pair.run("system", "fetch").code == 0
    assert mark(pair) == pair.world.git(pair.clone, "rev-parse", ADR)
