"""What the fourth hook costs (ADR-26.2.18, AC-draft-0b0003-2), counted and never timed: an ordinary commit runs no git
process more, an amend that moves nothing judged asks the engine nothing, and the number of commits rebased adds no
request, nor a git process for each.

The requests are those a proxy relays between the hook and the engine (`support.interjecting`). The git processes are
those a recording git writes down (`support.recording_git`): the engine's, by the `PATH` it was started with, and a hook's
own by git's folder of programs, which git puts before `PATH` when it runs one."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

from support.interjecting import Interjecting
from support.recording_git import recorded, recording, subcommand_at
from support.rewritten import CITING, DEC_1, NOTES, SHIFTED, desk, moved
from support.world import write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
ORDINARY = {"commit": 1, "rev-parse": 13, "ls-files": 3, "remote": 2, "symbolic-ref": 4, "cat-file": 3, "for-each-ref": 4,
            "diff-index": 3, "ls-tree": 3, "rev-list": 2, "blame": 1, "log": 1}
"""The git processes of the ordinary commit below, by subcommand, before this contract: git's own and those of the commit
hook and of its engine (measured on its base, 617f4d5d)."""


def by_git(here, name: str = "recording") -> Path:
    """Every git the hooks and the engine of `here` run from now on, recorded in the file returned."""
    env, log = recording(here.world, name)
    programs = here.world.root / f"{name}-programs"
    programs.mkdir()
    real = Path(subprocess.run(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout.strip())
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


def test_an_ordinary_commit_runs_no_git_process_more(world):
    # refs: AC-draft-0b0003-2, ADR-26.2.18
    here = desk(world)
    assert (here.repo / ".git/hooks/post-rewrite").is_file(), "the four hooks are installed"
    log = by_git(here)
    for number in range(2):  # the first starts the engine
        here.write({f"n{number}.md": CITING})
        here.must("add", "-A")
        write_lf(log, "")
        assert here.said("commit", "-m", "cite") == []
    counted = subcommands(log)
    more = {name: (count, ORDINARY.get(name, 0)) for name, count in counted.items() if count > ORDINARY.get(name, 0)}
    assert more == {}, f"git processes started, against the build before's: {more}"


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
