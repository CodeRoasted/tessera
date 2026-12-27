"""No date of a commit keeps the hook from telling what a `git reset` moved, or costs a git process more
(ADR-6.2, AC-draft-f3c4e1-1): a commit is read by its parents, whatever its
date says. After a pull and after a switch, where nothing went back, the hook starts as many git processes as in a
clone with no reflog."""

from __future__ import annotations

import os
import shutil
import time
from collections import Counter
from pathlib import Path

import pytest

from support.recording_git import by_git
from support.rewritten import CITING, DEC_1, LEFT_COMMITTED, NOTES, UNHOOKED, choice, left, listing
from support.strangers import Bench, processes, shown
from support.world import run_bounded, write_lf

WHO = "Test <test@example.invalid>"
COUNTED = os.name != "nt"
"""Whether git's processes are counted: a folder of links stands for git's folder of programs, which Windows has not."""
NOW = int(time.time())
DAY = 86_400
YEARS = 3_652 * DAY
"""Ten years, in seconds."""
ORDINARY = [str(NOW - days * DAY) for days in (5, 4, 3, 2)]
DATES = {"in-another-order": {
    "out of order": [str(NOW - days * DAY) for days in (2, 3, 4, 5)],
    "the middle one old": [ORDINARY[0], ORDINARY[1], "315532800", ORDINARY[3]],
    "the last one old": [*ORDINARY[:3], "315532800"],
    "the one reset to ahead": [str(NOW + YEARS), *ORDINARY[1:]],
    "all ahead": [str(NOW + YEARS + days) for days in range(4)]},
    "as-git-writes-none": {
    "the middle one long": [*ORDINARY[:2], "9" * 5000, ORDINARY[3]],
    "the last one long": [*ORDINARY[:3], "9" * 5000],
    "the one reset to long": ["9" * 5000, *ORDINARY[1:]],
    "past 64 bits": [*ORDINARY[:2], "18446744073709551617", ORDINARY[3]],
    "no digits": [*ORDINARY[:2], "never", ORDINARY[3]], "negative": [*ORDINARY[:2], "-1", ORDINARY[3]],
    "empty": [*ORDINARY[:2], "", ORDINARY[3]]}}
"""The date of the commit reset to, then those of the three commits left, in order."""


def dated(bench: Bench, parent: str, date: str, files: dict[str, str], message: str) -> str:
    """The commit of `files` over what is checked out, of `date` as it is written: made by git's plumbing, and checked out."""
    for path, text in files.items():
        bench.write(path, text)
    bench.git("add", "-A")
    tree = bench.git("write-tree").decode("ascii").strip()
    raw = f"tree {tree}\nparent {parent}\nauthor {WHO} {ORDINARY[0]} +0000\ncommitter {WHO} {date} +0000\n\n{message}\n"
    done = run_bounded(["git", "hash-object", "-t", "commit", "-w", "--stdin", "--literally"], cwd=bench.here.repo,
                       env=bench.here.world.env, input=raw.encode("ascii"), capture_output=True)
    assert done.returncode == 0, done.stderr
    commit = done.stdout.decode("ascii").strip()
    bench.git("reset", "-q", "--soft", commit)
    return commit


def told(bench: Bench, log: Path | None, dates: list[str], turn: int) -> tuple[str, list[str], Counter]:
    """`topic` of three commits over one, of `dates`, reset to the first and committed again beside the item inserted: O, what
    the hook printed, and the git processes of that commit. `turn` stands in each of them, so that no commit is one that
    the engine read in another turn."""
    bench.git("switch", "-q", "-f", "main")
    bench.git("switch", "-q", "-C", "topic", bench.base)
    base = dated(bench, bench.base, dates[0], {"first.md": f"Not cited, {turn}.\n"}, "the one reset to")
    commit = base
    for number, (date, files) in enumerate(zip(dates[1:], ({"a.md": f"One, {turn}.\n"}, {"a.md": f"Two, {turn}.\n"}, {NOTES: CITING}))):
        commit = dated(bench, commit, date, files, f"work {number}")
    bench.git("reflog", "expire", "--expire=now", "--all")
    bench.git("reset", "-q", "--soft", base)
    bench.write(DEC_1, listing("New.", "Alpha.", "Beta."))
    bench.git("add", "-A")
    if log is not None:
        write_lf(log, "")
    lines = shown(bench.git("commit", "-m", "again"))
    return commit, lines, Counter() if log is None else processes(log)


@pytest.mark.parametrize("kinds", DATES)
def test_the_commit_after_a_reset_is_told_the_same_at_the_same_cost_whatever_the_dates(world, kinds):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    """Beside commits of ordinary dates, new to the engine as each of the others is: before them, and after them all. What is
    told is held on every system, its cost where git's processes are counted."""
    bench = Bench(world)
    log = by_git(bench.here) if COUNTED else None
    bench.tessr("check", code=0)
    for turn in (-2, -1):  # what the engine keeps of the clone is written once, and not counted
        told(bench, log, ORDINARY, turn)
    counted, unsaid = {}, {}
    turns = {"ordinary": ORDINARY, **DATES[kinds], "ordinary, again": ORDINARY}
    for turn, (name, dates) in enumerate(turns.items(), start=1):
        old, lines, started = told(bench, log, dates, turn)
        counted[name] = started
        if lines[:2] != [left(old), choice()] or lines[-1] != LEFT_COMMITTED or any("is not checked" in line for line in lines):
            unsaid[name] = lines
    totals = {name: sum(started.values()) for name, started in counted.items()}
    print(totals)
    assert not unsaid, unsaid
    if not COUNTED:
        return
    assert set(totals.values()) == {totals["ordinary"]}, \
        (totals, {name: (started - counted["ordinary"], counted["ordinary"] - started)
                  for name, started in counted.items() if started != counted["ordinary"]})


# -- where nothing went back ------------------------------------------------------------------------------------------------------------------------

PULLED = 900


@pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
@pytest.mark.parametrize("step", ["pull", "switch"])
def test_a_commit_after_a_pull_or_a_switch_starts_as_many_git_processes_as_with_no_reflog(world, step):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    bench = Bench(world)
    log = by_git(bench.here)
    stream = "".join(f"commit refs/heads/ahead\ncommitter {WHO} {NOW - DAY + number} +0000\ndata 5\nahead\n"
                     + (f"from {bench.base}\n" if number == 0 else "") for number in range(PULLED))
    assert run_bounded(["git", "fast-import", "--quiet"], cwd=bench.here.repo, env=bench.here.world.env,
                       input=stream.encode("ascii")).returncode == 0
    bench.git("switch", "-q", "-c", "work")
    bench.commit({"plain.md": "Not cited.\n"}) if step == "switch" else None
    if step == "pull":
        bench.git(*UNHOOKED, "pull", "-q", "--ff-only", ".", "ahead")
    else:
        bench.git("switch", "-q", "ahead")
    before = bench.here.at()
    counted = {}
    for reflog in ("warm", "kept", "none"):
        logs = bench.here.repo / ".git/logs"
        kept = bench.here.repo.parent / "logs"
        if reflog == "warm":
            shutil.copytree(logs, kept)
        bench.git("reset", "-q", "--soft", before)
        shutil.rmtree(logs)
        if reflog != "none":
            shutil.copytree(kept, logs)
        bench.write(NOTES, "Its reach is DEC-2.reach.\n")
        bench.git("add", "-A")
        write_lf(log, "")
        assert shown(bench.git("commit", "-m", "work")) == []
        counted[reflog] = processes(log)
    assert sum(counted["kept"].values()) == sum(counted["none"].values()), \
        f"{counted['kept'] - counted['none']} more, {counted['none'] - counted['kept']} less"
