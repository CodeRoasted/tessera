"""A `tessr sync`, and a validation, stopped after the grant is on the remote (ADR-2.2, *A draft file is deleted last*):
no document is lost, the next run finishes what the stopped one began, and the numbers are given once.

The clone is on the branch `work`, which it pushed. It holds two drafts of `adr`, each with 6,000 bytes of prose, each
citing the other and linking to its file, a `notes.md` that cites the first and links to its file, and a Moves file that
names both; for a validation, the line `drafting` too. Each case runs on a byte copy of the clone and its remote
(`support.pairs`). The steps stopped at are those the undisturbed run of the code under test makes
(`support.failingwrites`), so a step added later is stopped at too."""

from __future__ import annotations

import errno
import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES, MOVES
from support.failingwrites import APPEAR, DELETE, EXIT, FOREIGN, PUBLISH, SYNC, TORN, WRITE, files, whole
from support.pairs import Pair, pairs
from support.world import write_lf

COMMANDS = {"sync": ("sync",), "stop": ("draft", "stop"), "two": ("draft", "stop"),
            "row": ("draft", "stop")}
"""Each case, and its command. In `two` and `row`, validations too, the second draft is of another Registry, whose files
are written once those of `adr` are and the draft of `adr` is deleted: a file of `design`, or a row of `tasks`. There
`notes.md` cites and links to both drafts."""
NEXT = {"sync": ": tessr sync", "stop": ": tessr draft stop --plan", "two": ": tessr draft stop --plan",
        "row": ": tessr draft stop --plan"}
"""How the `next:` of a step that fails ends."""
each_command = pytest.mark.parametrize("command", ["sync", "stop"])
each_case = pytest.mark.parametrize("command", COMMANDS)
SHARES = 6
each_share = pytest.mark.parametrize("share", range(SHARES))
"""The steps are read when the test runs, so a parameter takes every sixth one: no test is long, and none is left."""
FINALS = ("docs/adr/DEC-1.md", "docs/adr/DEC-2.md")
FINALS_OF = {"sync": FINALS, "stop": FINALS, "two": ("docs/adr/DEC-1.md", "docs/design/DN-1.md"),
             "row": ("docs/adr/DEC-1.md", "docs/tasks.md")}
SECOND = {"sync": "adr", "stop": "adr", "two": "design", "row": "tasks"}
"""The Registry of each case's second draft."""
TWO_REGISTRIES = DRAFTS_REGISTRIES + """
[registries.design]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design.storage]
kind = "directory"
path = "docs/design"
"""
DEAD_LINK = "\nSee [a page](nowhere-at-all.md).\n"


def prose(word: str) -> str:
    """6,000 bytes that no other file holds, so a cut part of them is found wherever it stands."""
    return "".join(f"{word} line {number:03} is kept.\n" for number in range(300))[:5999] + "\n"


PROSE = (prose("First"), prose("Second"))


def drafted(command: str):
    def prepare(world, clone: Path) -> None:
        assert world.tessr(clone, "setup", "converge").code == 0
        world.git(clone, "checkout", "-q", "-b", "work")
        if command != "sync":
            assert world.tessr(clone, "draft", "start").code == 0
        ids, paths = [], []
        for registry, title in (("adr", "First"), (SECOND[command], "Second")):
            minted = world.tessr(clone, "mint", registry, title, "--provisional", "--json")
            assert minted.code == 0, minted.out
            ids.append(minted.json()["id"])
            paths.append(minted.json()["path"])
        for own, other, text in zip((0, 1), (1, 0), PROSE):
            link = os.path.relpath(paths[other], os.path.dirname(paths[own])).replace(os.sep, "/")
            with (clone / paths[own]).open("a", encoding="utf-8", newline="\n") as file:
                file.write(f"\nBeside {ids[other]}, in [its file]({link}).\n\n{text}")
        cited = [(ids[0], paths[0])] if SECOND[command] == "adr" else zip(ids, paths)
        write_lf(clone / "notes.md", "# Notes\n" + "".join(f"\nAs {draft} says, in [its file]({path}).\n"
                                                           for draft, path in cited))
        with (clone / MOVES).open("a", encoding="utf-8", newline="\n") as file:
            file.write("".join(f"draft\t{draft}\n" for draft in ids))
        world.commit_all(clone, "two drafts")
        world.git(clone, "push", "-q", "origin", "work")
    return prepare


@pytest.fixture
def sites(world):
    """`sites(command)`: a fresh copy of the pair whose clone `command` is to be run in."""
    makers = {command: pairs(world, f"stopped-{command}", TWO_REGISTRIES if command == "two" else DRAFTS_REGISTRIES,
                             FILES, drafted(command))
              for command in COMMANDS}
    return lambda command: makers[command]()


def drafts_of(site: Pair) -> tuple[str, str]:
    """The two drafts' files, in the order they are granted; a drafted row's is its Registry's."""
    found = sorted(path.relative_to(site.clone).as_posix() for path in site.clone.glob("docs/*/*-draft-*.md"))
    return tuple([*found, "docs/tasks.md"][:2])


@dataclass(frozen=True)
class Undisturbed:
    """What a run nobody stops does: the steps it makes after its push, the tree it ends with, the drafts' files."""

    steps: list[tuple[str, str]]
    tree: dict[str, bytes]
    drafts: tuple[str, str]


RUNS: dict[tuple[str, tuple[str, str]], Undisturbed] = {}
"""The undisturbed run of each command, kept for the session: the copies of one pair hold the same drafts."""


def undisturbed(sites, command: str) -> Undisturbed:
    site = sites(command)
    before, drafts = files(site.clone), drafts_of(site)
    if (command, drafts) in RUNS:
        return RUNS[command, drafts]
    site.faults.arm(site.clone, after_push=True)
    done = site.run(*COMMANDS[command])
    assert done.code == 0, done.err
    steps, tree = site.faults.steps(), files(site.clone)
    site.end()
    changed = {path for path in {*before, *tree} if before.get(path) != tree.get(path)}
    seen = {path for path in changed for _, step in steps if Path(path).name in step}
    assert changed == {*FINALS_OF[command], *drafts, "notes.md", MOVES}, changed
    assert seen == changed, f"written by no function of `os`, so stopped at by no test: {sorted(changed - seen)}"
    assert "draft-" not in b"".join(tree.values()).decode("utf-8"), "a link or a Citation still names a draft"
    return RUNS.setdefault((command, drafts), Undisturbed(steps, tree, drafts))


def lost(site: Pair, command: str, drafts: tuple[str, str]) -> list[str]:
    """What a stopped run did to the drafts: a prose whole in neither its draft file nor its final file, a file cut."""
    tree, found = whole(files(site.clone)), []
    for draft, final, text in zip(drafts, FINALS_OF[command], PROSE):
        held = [path for path in (draft, final) if text.encode() in tree.get(path, b"")]
        if not held:
            found.append(f"the prose of {draft} is whole in no file")
        found += [f"{path} holds a cut part of it" for path in (draft, final)
                  if path in tree and tree[path] and path not in held]
    return found


def finished(site: Pair, command: str, expected: Undisturbed) -> list[str]:
    """What is wrong once the command ran again: its exit, a second grant, a tree unlike the undisturbed run's."""
    before = site.shared()
    again = site.run(*COMMANDS[command])
    found = [] if again.code == 0 else [f"run again, it exits {again.code}: {again.err.splitlines()[:1]}"]
    if site.shared() != before:
        found.append("run again, it pushed a Ledger commit")
    tree = whole(files(site.clone))
    if tree != expected.tree:
        found.append("run again, these files are unlike the undisturbed run's: " + ", ".join(
            sorted(path for path in {*tree, *expected.tree} if tree.get(path) != expected.tree.get(path))))
    return found


def drafting(site: Pair) -> bool:
    path = site.clone / MOVES
    return path.exists() and "drafting" in path.read_text("utf-8").splitlines()


def told(step: tuple[str, str], at: int, wrong: list[str]) -> list[str]:
    return [f"step {at}, {step[0]} of {step[1]}: {item}" for item in wrong]


@each_command
def test_every_file_is_whole_and_synced_before_the_first_draft_is_deleted(sites, command):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    first = next(at for at, (step, path) in enumerate(expected.steps) if step == DELETE and path in expected.drafts)
    before = expected.steps[:first]
    for path in (*FINALS, "notes.md"):
        own = [step for step, at in before if Path(path).name in at]
        assert WRITE in own and SYNC in own and own.index(SYNC) > own.index(WRITE), f"{path} is not synced: {before}"
        assert not [step for step, at in expected.steps[first:] if Path(path).name in at], f"{path} is written late"
    assert [step for step, path in before if Path(MOVES).name in path and step in (PUBLISH, DELETE)], \
        f"the Moves file still names the drafts: {before}"


@each_share
@each_case
def test_an_engine_that_dies_at_any_step_loses_no_document_and_the_next_run_finishes(sites, command, share):
    # refs: AC-draft-fd2ea1-2
    expected, wrong = undisturbed(sites, command), []
    stops = [(at, step, fault) for at, step in enumerate(expected.steps)
             for fault in ((EXIT, TORN) if step[0] == WRITE else (EXIT,))]
    for at, step, fault in stops[share::SHARES]:
        site = sites(command)
        site.faults.arm(site.clone, fault, at=at, after_push=True, lasting=False)
        stopped = site.run(*COMMANDS[command])
        assert site.faults.fired() and stopped.code != 0, (step, stopped)
        site.faults.disarm()
        found = lost(site, command, expected.drafts)
        if command != "sync" and not drafting(site):
            found.append("the line `drafting` is gone")
        wrong += told(step, at, found + finished(site, command, expected))
        site.end()
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("error", ["ENOSPC", "EIO"])
@each_share
@each_case
def test_a_step_that_fails_is_refused_and_the_next_run_finishes(sites, command, share, error):
    # refs: AC-draft-fd2ea1-2
    expected, wrong = undisturbed(sites, command), []
    for at, step in list(enumerate(expected.steps))[share::SHARES]:
        site = sites(command)
        site.faults.arm(site.clone, error, at=at, after_push=True, lasting=False)
        stopped = site.run(*COMMANDS[command], "--json")
        assert site.faults.fired(), step
        site.faults.disarm()
        found = lost(site, command, expected.drafts)
        if stopped.code == 0:
            found.append("exit 0")
        else:
            refused = stopped.error()
            refused = refused if isinstance(refused, dict) else refused[0]
            if (stopped.code, refused["code"]) != (1, "E-SYNC-CONFLICT"):
                found.append(f"exit {stopped.code}, {refused['code']}")
            elif os.strerror(getattr(errno, error)) not in refused["found"]:
                found.append(f"the OS error is not named: {refused['found']}")
            elif not refused["next"].endswith(NEXT[command]):
                found.append(f"next: {refused['next']}")
        tree = files(site.clone)
        found += [f"{path} is left empty" for path in FINALS_OF[command] if tree.get(path) == b""]
        if step[0] != DELETE:  # a temporary file whose own deletion fails stays
            found += [f"{path} is left" for path in tree if path not in whole(tree)]
        if command != "sync" and not drafting(site):
            found.append("the line `drafting` is gone")
        wrong += told(step, at, found + finished(site, command, expected))
        site.end()
    assert not wrong, "\n".join(wrong)


def left_by_a_stop(sites, command: str, expected: Undisturbed) -> tuple[Pair, dict[str, bytes]]:
    """A copy whose run was stopped just before its first deletion, every other file written: the drafts still stand
    beside the final files. Made by hand from a run stopped before its first step and the undisturbed run's files, so
    it is the same whatever order the code under test writes in. The copy, and the drafts' bytes."""
    site = sites(command)
    held = {path: (site.clone / path).read_bytes() for path in expected.drafts}
    site.faults.arm(site.clone, EXIT, at=0, after_push=True, lasting=False)
    assert site.run(*COMMANDS[command]).code != 0 and site.faults.fired()
    site.faults.disarm()
    for path, data in expected.tree.items():
        (site.clone / path).write_bytes(data)
    if command == "stop":
        write_lf(site.clone / MOVES, "drafting\n")
    elif MOVES not in expected.tree:
        (site.clone / MOVES).unlink()
    assert all((site.clone / path).read_bytes() == data for path, data in held.items())
    return site, held


@pytest.mark.parametrize("fixed", [False, True], ids=["", "after-fix"])
@pytest.mark.parametrize("kept", [None, 0, 1], ids=["both", "first", "second"])
@each_command
def test_the_drafts_a_stop_left_beside_their_final_files_are_finished(sites, command, kept, fixed):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    site, _ = left_by_a_stop(sites, command, expected)
    for index, path in enumerate(expected.drafts):
        if kept is not None and index != kept:
            (site.clone / path).unlink()
    if fixed:
        assert "E-ENGINE" not in site.run("fix").err
    assert finished(site, command, expected) == []


def stopped_early(sites, command: str) -> Pair:
    """A copy whose run was stopped once its numbers were granted, before its first step."""
    site = sites(command)
    site.faults.arm(site.clone, EXIT, at=0, after_push=True, lasting=False)
    assert site.run(*COMMANDS[command]).code != 0 and site.faults.fired()
    site.faults.disarm()
    return site


def test_the_file_of_a_registry_s_rows_is_written_before_the_files_that_cite_them(sites):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, "row")
    deleted = expected.steps.index((DELETE, expected.drafts[0]))
    after = [path for step, path in expected.steps[deleted + 1:] if step == PUBLISH and path in expected.tree]
    assert after and after[0] == "docs/tasks.md" and {"notes.md", FINALS[0]} <= set(after[1:]), expected.steps


def row_rewritten(sites, expected: Undisturbed) -> Pair:
    """A copy whose run was stopped once the row was rewritten, before the next step: `notes.md` still cites the draft."""
    site = sites("row")
    deleted = expected.steps.index((DELETE, expected.drafts[0]))
    at = next(at for at, step in enumerate(expected.steps) if at > deleted and step == (PUBLISH, "docs/tasks.md"))
    site.faults.arm(site.clone, EXIT, at=at + 1, after_push=True, lasting=False)
    assert site.run(*COMMANDS["row"]).code != 0 and site.faults.fired()
    site.faults.disarm()
    assert (site.clone / "docs/tasks.md").read_bytes() == expected.tree["docs/tasks.md"]
    assert "CHORE-draft-" in (site.clone / "notes.md").read_text("utf-8")
    return site


def test_a_stop_after_the_row_is_rewritten_is_finished(sites):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, "row")
    assert finished(row_rewritten(sites, expected), "row", expected) == []


@pytest.mark.parametrize("stopped", ["none-written", "first-written", "second-written"])
@each_case
def test_a_stop_then_a_fix_is_finished_by_the_next_run(sites, command, stopped):
    # refs: AC-draft-fd2ea1-2
    """The run stops before its first step, before the first step of the second document's final file or row, or once
    that one is in place. `tessr fix` then rewrites the Citations of the numbers given, whether or not their files are
    written."""
    expected = undisturbed(sites, command)
    second = FINALS_OF[command][1]
    begun = expected.steps.index((DELETE, expected.drafts[0])) if command == "row" else -1
    named = [at for at, (_, path) in enumerate(expected.steps) if at > begun and Path(second).name in path]
    placed = max(at for at in named if expected.steps[at] == (PUBLISH, second))
    at = {"none-written": 0, "first-written": named[0], "second-written": placed + 1}[stopped]
    site = sites(command)
    site.faults.arm(site.clone, EXIT, at=at, after_push=True, lasting=False)
    assert site.run(*COMMANDS[command]).code != 0 and site.faults.fired()
    site.faults.disarm()
    before = files(site.clone)
    assert "E-ENGINE" not in site.run("fix").err
    assert files(site.clone) != before, "the control: there was a Citation to rewrite"
    assert finished(site, command, expected) == []


@pytest.mark.parametrize("rewritten", [False, True], ids=["control", "row-rewritten"])
def test_a_citation_of_a_section_a_rewritten_row_does_not_have_still_refuses(sites, rewritten):
    # refs: AC-draft-fd2ea1-2
    """`control`: no run was stopped, and the Citation alone refuses the validation. The test above finishes the same
    stop without that Citation."""
    expected = undisturbed(sites, "row")
    site = sites("row")
    row = next(word for word in (site.clone / "docs/tasks.md").read_text("utf-8").split() if "CHORE-draft-" in word)
    if rewritten:
        site = row_rewritten(sites, expected)
    with (site.clone / "notes.md").open("a", encoding="utf-8", newline="\n") as file:
        file.write(f"\nAs {row}.9 says.\n")
    before, shared = files(site.clone), site.shared()
    refused = site.run("draft", "stop", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-DRAFT-FINDINGS", refused.out
    assert files(site.clone) == before and site.shared() == shared


@pytest.mark.parametrize("kept", [0, 1], ids=["first", "second"])
@each_command
def test_a_draft_minted_after_a_stop_is_granted_as_the_one_left_is_finished(sites, command, kept):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    site, _ = left_by_a_stop(sites, command, expected)
    (site.clone / expected.drafts[1 - kept]).unlink()
    minted = site.run("mint", "adr", "Third", "--provisional", "--json")
    assert minted.code == 0, minted.out
    again = site.run(*COMMANDS[command])
    assert again.code == 0, again.err
    assert whole(files(site.clone)) == {**expected.tree, "docs/adr/DEC-3.md": "# DEC-3 — Third\n".encode()}


@each_command
def test_a_final_file_edited_before_the_second_is_written_is_named(sites, command):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    site = stopped_early(sites, command)
    (site.clone / FINALS[0]).write_bytes(expected.tree[FINALS[0]].replace(b"line 150 is kept", b"line 150 is Kept"))
    before, shared = files(site.clone), site.shared()
    refused = site.run(*COMMANDS[command], "--json")
    assert refused.code == 1, refused.out
    assert (refused.error()["code"], refused.error()["location"]) == ("E-SYNC-CONFLICT", FINALS[0]), refused.out
    assert files(site.clone) == before and site.shared() == shared


@each_command
def test_an_empty_final_file_is_filled_by_the_next_run(sites, command):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    site = sites(command)
    site.faults.arm(site.clone, EXIT, at=0, after_push=True, lasting=False)
    assert site.run(*COMMANDS[command]).code != 0 and site.faults.fired()
    site.faults.disarm()
    (site.clone / FINALS[0]).write_bytes(b"")
    assert finished(site, command, expected) == []


@pytest.mark.parametrize("edited", ["draft", "final"])
@each_command
def test_a_file_edited_after_a_stop_is_refused_and_both_files_keep_their_bytes(sites, command, edited):
    # refs: AC-draft-fd2ea1-2
    expected = undisturbed(sites, command)
    site, _ = left_by_a_stop(sites, command, expected)
    path = site.clone / (expected.drafts[1] if edited == "draft" else FINALS[1])
    data = path.read_bytes()
    path.write_bytes(data.replace(b"line 150 is kept", b"line 150 is Kept"))
    assert path.read_bytes() != data
    before, shared = files(site.clone), site.shared()
    refused = site.run(*COMMANDS[command], "--json")
    assert refused.code == 1, refused.out
    error = refused.error()
    assert (error["code"], error["location"]) == ("E-SYNC-CONFLICT", FINALS[1]), error
    after = files(site.clone)
    assert {path: after.get(path) for path in (expected.drafts[1], FINALS[1])} == \
        {path: before[path] for path in (expected.drafts[1], FINALS[1])}
    assert site.shared() == shared


@pytest.mark.parametrize("left", ["nothing", "one-draft", "deleted-draft", "empty-final"])
def test_a_dead_link_still_refuses_the_validation_of_a_stopped_run(sites, left):
    # refs: AC-draft-fd2ea1-2
    """`nothing` is the control: no run was stopped, and the dead link alone refuses the validation. In `deleted-draft`
    the link is to the file of the draft that is gone: no run repairs it in `notes.md`. The same link in the draft left
    refuses nothing (`test_the_drafts_a_stop_left_beside_their_final_files_are_finished`)."""
    expected = undisturbed(sites, "stop")
    linked, link = "notes.md", DEAD_LINK
    if left in ("one-draft", "deleted-draft"):
        site, _ = left_by_a_stop(sites, "stop", expected)
        (site.clone / expected.drafts[0]).unlink()
        if left == "deleted-draft":
            link = f"\nSee [the draft]({expected.drafts[0]}).\n"
    else:
        site = sites("stop")
        if left == "empty-final":
            site.faults.arm(site.clone, EXIT, at=0, after_push=True, lasting=False)
            assert site.run("draft", "stop").code != 0 and site.faults.fired()
            site.faults.disarm()
            (site.clone / FINALS[0]).write_bytes(b"")
            linked = expected.drafts[0]
    with (site.clone / linked).open("a", encoding="utf-8", newline="\n") as file:
        file.write(link)
    before, shared = files(site.clone), site.shared()
    refused = site.run("draft", "stop", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-DRAFT-FINDINGS", refused.out
    assert files(site.clone) == before and site.shared() == shared


def test_a_file_that_appears_at_a_final_path_at_any_step_is_never_replaced(sites):
    # refs: AC-draft-fd2ea1-2, AC-draft-fd2ea1-1
    expected, appeared = undisturbed(sites, "sync"), 0
    for at, step in enumerate(expected.steps):
        site = sites("sync")
        site.faults.arm(site.clone, APPEAR, at=at, after_push=True, appears=FINALS[1])
        stopped = site.run("sync", "--json")
        assert site.faults.fired(), step
        if FOREIGN.encode() in (data := (site.clone / FINALS[1]).read_bytes()):
            appeared += 1
            assert data == FOREIGN.encode(), (at, step)
            assert stopped.code == 1 and stopped.error()["code"] == "E-SYNC-CONFLICT", (at, step, stopped.out)
            assert PROSE[1].encode() in (site.clone / expected.drafts[1]).read_bytes(), (at, step)
        else:
            assert PROSE[1].encode() in data or data == b"", (at, step)
        site.end()
        if data != FOREIGN.encode():
            break  # sync holds the path from this step on, so nothing can appear there later
    assert appeared, "at no step was the final path free"
