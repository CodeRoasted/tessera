"""What the fourth hook costs (ADR-26.2.18, AC-draft-0b0003-2), counted and never timed: an ordinary commit runs no git
process more, a line that a rebase brings back is looked for in the commits that changed its
file and nowhere else, an amend that moves nothing judged asks the engine nothing, and the number of commits rebased adds no
request, nor a git process for each.

The requests are those a proxy relays between the hook and the engine (`support.interjecting`). The git processes are
those a recording git writes down (`support.recording_git`): the engine's, by the `PATH` it was started with, and a hook's
own by git's folder of programs, which git puts before `PATH` when it runs one."""

from __future__ import annotations

import os
import shutil
from collections import Counter
from pathlib import Path

import pytest

from support.interjecting import Interjecting
from support.recording_git import recorded, recording, subcommand_at
from support.rewritten import CITING, DEC_1, NOTES, SHIFTED, corrected, desk, moved
from support.world import run_bounded, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
ORDINARY = {"commit": 1, "rev-parse": 13, "ls-files": 3, "remote": 2, "symbolic-ref": 4, "cat-file": 3, "for-each-ref": 4,
            "diff-index": 3, "ls-tree": 3, "rev-list": 2, "blame": 1, "log": 1}
"""The git processes of the ordinary commit below, by subcommand, before this contract: git's own and those of the commit
hook and of its engine (measured on its base, 617f4d5d)."""
EVERY_LINE_ITS_OWN = 37
"""The git processes of the engine for the rebase below, before an earlier commit of the old work was ever read (measured
on 2b8126ab)."""
REFTABLE = 2
"""The git processes more that read whether the branch went back, in a clone whose reflogs are no files (ADR-6.2)."""


def by_git(here, name: str = "recording") -> Path:
    """Every git the hooks and the engine of `here` run from now on, recorded in the file returned."""
    env, log = recording(here.world, name)
    programs = here.world.root / f"{name}-programs"
    programs.mkdir()
    real = Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout.strip())
    for program in real.iterdir():
        if program.name != "git":
            (programs / program.name).symlink_to(program)
    shutil.copy(here.world.root / name / "git", programs / "git")
    here.world.env.update(env)
    here.env["GIT_EXEC_PATH"] = str(programs)
    assert here.tessr("system", "engine", "stop").code == 0
    return log


def subcommands(log: Path) -> Counter:
    """The git processes recorded, by subcommand; git's own upkeep aside, which it runs or not by its own count."""
    found = [argv[at] for argv in recorded(log) if (at := subcommand_at(argv)) is not None]
    return Counter(name for name in found if name not in ("maintenance", "gc"))


def _ordinary(here, before: int) -> Counter:
    """The git processes of a commit that brings a citing file, after `before` others."""
    assert (here.repo / ".git/hooks/post-rewrite").is_file(), "the four hooks are installed"
    for number in range(before):
        here.must("commit", "-q", "--no-verify", "--allow-empty", "-m", f"before {number}")
    log = by_git(here)
    for number in range(2):  # the first starts the engine
        here.write({f"n{number}.md": CITING})
        here.must("add", "-A")
        write_lf(log, "")
        assert here.said("commit", "-m", "cite") == []
    return subcommands(log)


@pytest.mark.parametrize("before", [1, 60])
def test_an_ordinary_commit_runs_no_git_process_more_however_many_commits_the_reflog_holds(world, before):
    # refs: AC-draft-0b0003-2, AC-draft-0b0003-3, ADR-26.2.18, ADR-6.2
    counted = _ordinary(desk(world), before)
    more = counted - Counter(ORDINARY)
    assert not more, f"git processes started beyond the build before's: {more}, of {counted}"


def test_a_clone_whose_refs_are_a_reftable_pays_two_processes_and_is_told_of_its_reset(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    here = desk(world)
    if here.git("refs", "migrate", "--ref-format=reftable").returncode != 0:
        pytest.skip("this git keeps no reflog in a reftable")
    counted = _ordinary(here, 1)
    more = counted - Counter(ORDINARY)
    assert sum(more.values()) <= REFTABLE, f"git processes started beyond the build before's: {more}, of {counted}"
    old = here.topic({"n0.md": None, "n1.md": None}, {NOTES: CITING})
    here.must("reset", "-q", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert any(f"in {old[:12]}, which you left" in line for line in here.said("commit", "-m", "again"))


def relayed(here, *argv: str, prints: int | None = 0) -> tuple[list[bytes], Counter]:
    """What git's `argv` asks the engine through the hooks, and the git processes the engine starts for it."""
    env, log = recording(here.world, "engine")
    assert here.tessr("system", "engine", "stop").code == 0
    started = here.world.tessr(here.repo, "check", env=env)
    assert started.code in (0, 1), started.out + started.err
    write_lf(log, "")
    proxy = Interjecting(here.repo)
    try:
        said = here.said(*argv)
    finally:
        proxy.close()
    assert prints is None or len(said) == prints, said
    return [line for line in proxy.requests if b" /v1/" in line], subcommands(log)


@pytest.mark.parametrize("operation", ["amend", "rebase"])
def test_a_rewrite_that_changes_no_judged_path_asks_the_engine_nothing(world, operation):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    here.land({NOTES: CITING})
    here.topic({"tool.bin": "\0one\n"})
    if operation == "amend":
        here.write({"tool.bin": "\0two\n"})
        here.must("add", "-A")
        argv = ("commit", "--amend", "--no-verify", "--no-edit")
    else:
        here.land({"other.bin": "\0main\n"})
        argv = ("rebase", "main")
    assert relayed(here, *argv)[0] == []
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    proxy = Interjecting(here.repo)
    try:
        here.said("commit", "--amend", "--no-verify", "--no-edit")
    finally:
        proxy.close()
    assert any(b" /v1/" in line for line in proxy.requests), "an amend that changes a cited document asks"


def test_a_rebase_of_fifty_commits_costs_what_a_rebase_of_one_costs(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    """And it reads no file but those the branch changed: `aside.md`, on `main`, cites sections too."""
    counted = {}
    here = desk(world)
    here.land({"aside.md": "Alpha is DEC-1.1.\n", "log.md": "# Log\n"}, {DEC_1: SHIFTED, "aside.md": "Alpha is DEC-1.2.\n"})
    for commits in (1, 50):
        text = "# Log\n"
        works = []
        for number in range(commits):
            text += f"Day {number}, under DEC-2.\n"
            works.append({"log.md": text, NOTES: CITING})
        old = here.topic(*works, name=f"topic-{commits}", start="main~1")
        log = here.world.root / "engine"
        if log.exists():
            shutil.rmtree(log)
        requests, processes = relayed(here, "rebase", "main", prints=4)
        blamed = [argv for argv in recorded(log / "argv.jsonl") if "blame" in argv and "aside.md" in argv]
        assert blamed == [], "a file the branch did not change is not read line by line"
        assert here.check_lines("--was", old, code=1)[0] == moved("rewrite", old)
        counted[commits] = (requests, processes)
    assert counted[50][0] == counted[1][0] != [], "the same requests"
    fifty, one = (sum(counted[commits][1].values()) for commits in (50, 1))
    assert fifty < one + 10, f"git processes in the engine, for fifty commits and for one: {counted}"


def test_a_line_that_is_back_is_looked_for_in_the_commits_that_changed_its_file(world):
    # refs: ADR-6.2, AC-draft-0b0003-2
    """The merge that corrected the line is dropped, among one commit of another file or among forty: the same requests,
    and no git process for each commit."""
    counted = {}
    for commits in (1, 40):
        here, old = corrected(world, after=tuple({"log.md": f"Day {number}.\n"} for number in range(commits)))
        shutil.rmtree(here.world.root / "engine", ignore_errors=True)
        _, log = _recorded(here)
        proxy = Interjecting(here.repo)
        try:
            lines = here.said("rebase", "--force-rebase", "main")
        finally:
            proxy.close()
        assert lines[:1] == [moved("rebase", old)], lines
        counted[commits] = [line for line in proxy.requests if b" /v1/" in line], subcommands(log)
        shutil.rmtree(here.repo.parent)
    assert counted[40][0] == counted[1][0] != [], "the same requests"
    forty, one = (sum(counted[commits][1].values()) for commits in (40, 1))
    assert forty < one + 10, f"git processes in the engine, for forty commits and for one: {counted}"


def test_where_every_line_is_the_old_tips_nothing_more_is_read(world):
    # refs: ADR-6.2
    here = desk(world)
    here.topic({NOTES: "Before.\n"}, {NOTES: CITING}, {NOTES: CITING + "\nMore of it.\n"})
    here.land({DEC_1: SHIFTED})
    _, log = _recorded(here)
    assert len(here.said("rebase", "main")) == 4
    counted = subcommands(log)
    assert sum(counted.values()) <= EVERY_LINE_ITS_OWN, f"git processes in the engine: {sum(counted.values())}, {counted}"


def _recorded(here):
    env, log = recording(here.world, "engine")
    assert here.tessr("system", "engine", "stop").code == 0
    assert here.world.tessr(here.repo, "check", env=env).code == 0
    write_lf(log, "")
    return env, log
