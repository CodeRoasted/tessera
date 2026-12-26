"""No date of a commit keeps the hook from telling what a `git reset` moved, or costs a git process more
(ADR-draft-32c1f8-13.2.3, ADR-draft-32c1f8-13.2.10, AC-draft-b5b3dd-1): a commit is read by its parents, whatever its
date says. After a pull and after a switch, where nothing went back, the hook starts as many git processes as in a
clone with no reflog."""

from __future__ import annotations

import shutil
import time
from collections import Counter

import pytest

from support.recording_git import by_git, subcommands
from support.rewritten import CITING, DEC_1, LEFT_COMMITTED, NOTES, UNHOOKED, choice, left, listing
from support.strangers import Bench, shown
from support.world import run_bounded, write_lf

WHO = "Test <test@example.invalid>"
NOW = int(time.time())
DAY = 86_400
YEARS = 3_652 * DAY
"""Ten years, in seconds."""
ORDINARY = [str(NOW - days * DAY) for days in (5, 4, 3, 2)]
DATES = {"ordinary": ORDINARY,
         "out-of-order": [str(NOW - days * DAY) for days in (2, 3, 4, 5)],
         "the-middle-one-old": [ORDINARY[0], ORDINARY[1], "315532800", ORDINARY[3]],
         "the-last-one-old": [*ORDINARY[:3], "315532800"],
         "the-one-reset-to-ahead": [str(NOW + YEARS), *ORDINARY[1:]],
         "all-ahead": [str(NOW + YEARS + days) for days in range(4)],
         "the-middle-one-long": [*ORDINARY[:2], "9" * 5000, ORDINARY[3]],
         "the-last-one-long": [*ORDINARY[:3], "9" * 5000],
         "the-one-reset-to-long": ["9" * 5000, *ORDINARY[1:]],
         "past-64-bits": [*ORDINARY[:2], "18446744073709551617", ORDINARY[3]],
         "no-digits": [*ORDINARY[:2], "never", ORDINARY[3]], "negative": [*ORDINARY[:2], "-1", ORDINARY[3]],
         "empty": [*ORDINARY[:2], "", ORDINARY[3]]}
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


def told(bench: Bench, log, dates: list[str]) -> tuple[str, list[str], Counter]:
    """`topic` of three commits over one, of `dates`, reset to the first and committed again beside the item inserted: O, what
    the hook printed, and the git processes of that commit."""
    bench.git("switch", "-q", "-f", "main")
    bench.git("switch", "-q", "-C", "topic", bench.base)
    base = dated(bench, bench.base, dates[0], {"first.md": "Not cited.\n"}, "the one reset to")
    commit = base
    for number, (date, files) in enumerate(zip(dates[1:], ({"a.md": "One.\n"}, {"a.md": "Two.\n"}, {NOTES: CITING}))):
        commit = dated(bench, commit, date, files, f"work {number}")
    bench.git("reflog", "expire", "--expire=now", "--all")
    bench.git("reset", "-q", "--soft", base)
    bench.write(DEC_1, listing("New.", "Alpha.", "Beta."))
    bench.git("add", "-A")
    write_lf(log, "")
    lines = shown(bench.git("commit", "-m", "again"))
    return commit, lines, subcommands(log)


@pytest.mark.parametrize("kind", DATES)
def test_the_commit_after_a_reset_is_told_the_same_at_the_same_cost_whatever_the_dates(world, kind):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.3, ADR-draft-32c1f8-13.2.10
    bench = Bench(world)
    log = by_git(bench.here)
    bench.tessr("check", code=0)
    counted = []
    for dates in (ORDINARY, ORDINARY, DATES[kind]):  # the first starts what the engine keeps
        old, lines, processes = told(bench, log, dates)
        assert lines[:2] == [left(old), choice()] and lines[-1] == LEFT_COMMITTED, lines
        assert not any("is not checked" in line for line in lines), lines
        counted.append(processes)
    assert sum(counted[2].values()) == sum(counted[1].values()), f"{counted[2] - counted[1]} more, {counted[1] - counted[2]} less"


# -- where nothing went back ------------------------------------------------------------------------------------------------------------------------

PULLED = 900


@pytest.mark.parametrize("step", ["pull", "switch"])
def test_a_commit_after_a_pull_or_a_switch_starts_as_many_git_processes_as_with_no_reflog(world, step):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.10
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
        counted[reflog] = subcommands(log)
    assert sum(counted["kept"].values()) == sum(counted["none"].values()), \
        f"{counted['kept'] - counted['none']} more, {counted['none'] - counted['kept']} less"
