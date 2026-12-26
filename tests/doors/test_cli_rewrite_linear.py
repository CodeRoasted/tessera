"""What git gives of a branch is read in time proportional to its size, and starts no git process for each commit or
file of it (ADR-draft-32c1f8-13.2.2, AC-draft-b5b3dd-1): the commits a squash lists, the ids that a text names, the
message of a commit, and the names of many files."""

from __future__ import annotations

import itertools
import json
import random
import sys

import pytest

from support.recording_git import by_git
from support.rewritten import CITING, NOTES, STALE, UNHOOKED, moved
from support.spent import ON_LINUX, assert_linear, seconds_of
from support.strangers import Bench, processes, shown
from support.world import run_bounded, write_lf

HEADER = "Squashed commit of the following:\n"
WHO = "Test <test@example.invalid> 1750000000 +0000"
MARKS = itertools.count(1)


def fed(bench: Bench, stream: bytes) -> None:
    """The commits of `stream`, kept in a pack as those of a fetch are."""
    done = run_bounded(["git", "-c", "fastimport.unpackLimit=0", "fast-import", "--quiet", "--force"], cwd=bench.here.repo,
                       env=bench.here.world.env, input=stream, capture_output=True)
    assert done.returncode == 0, done.stderr


def _commit(branch: str, message: str, start: str = "", files: str = "") -> str:
    return (f"commit refs/heads/{branch}\ncommitter {WHO}\ndata {len(message.encode())}\n{message}\n"
            + (f"from {start}\n" if start else "") + files)


def chain(bench: Bench, count: int) -> str:
    """The branch `chain` of `count` commits from the fork of `topic`, whose last cites the first item: its tip. No commit
    is one of an earlier chain, which the engine may have read."""
    turn = next(MARKS)
    root = bench.here.at("topic~")
    note = f"M 100644 inline {NOTES}\ndata {len(CITING)}\n{CITING}\n"
    fed(bench, "".join(_commit("chain", f"work {turn}.{number}", root if number == 0 else "", note if number == count - 1 else "")
                       for number in range(count)).encode("utf-8"))
    return bench.here.at("chain")


def squash_of(bench: Bench, count: int) -> str:
    """`main` with the squash of `chain` staged, no hook run: O."""
    bench.git(*UNHOOKED, "reset", "-q", "--hard")
    bench.git("switch", "-q", "main")
    old = chain(bench, count)
    bench.git(*UNHOOKED, "merge", "-q", "--squash", "chain")
    return old


def plain_seconds(bench: Bench) -> float:
    """The time of the same command with nothing staged and no text."""
    bench.git(*UNHOOKED, "reset", "-q", "--hard")
    bench.git("switch", "-q", "main")
    bench.tessr("check", "--tree", "staged", code=0)
    return min(seconds_of(bench, "tessr", "check", "--tree", "staged", code=0, limit=60.0) for _ in range(2))


# -- the commits of a squash ----------------------------------------------------------------------------------------------------------------

def test_a_check_of_a_squash_of_thousands_of_commits_starts_as_many_git_processes_as_of_five(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.2
    bench = Bench(world)
    bench.forked()
    log = by_git(bench.here)
    counted = []
    for count in (5, 5, 5000, 5):  # what the engine keeps of the clone is written by the first, which is not counted
        old = squash_of(bench, count)
        bench.tessr("system", "engine", "stop", code=0)
        write_lf(log, "")
        assert shown(bench.tessr("check", "--tree", "staged", code=1))[0] == moved("squash", old)
        counted.append(processes(log))
    totals = [sum(started.values()) for started in counted[1:]]
    print(totals)
    assert len(set(totals)) == 1, f"5, 5000 and 5 commits: {totals}, {counted[2] - counted[1]} more for 5000"


@ON_LINUX
def test_a_squash_of_four_times_the_commits_takes_about_four_times_as_long(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.2
    bench = Bench(world)
    bench.forked()

    def measured(count: int, limit: float) -> float:
        bench.tessr("check", code=None)
        squash_of(bench, count)
        return seconds_of(bench, "tessr", "check", "--tree", "staged", code=1, limit=limit)

    assert_linear(measured, 5000, lambda: plain_seconds(bench))


@ON_LINUX
def test_a_text_that_names_four_times_the_commits_a_clone_lacks_takes_about_four_times_as_long(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.2
    bench = Bench(world)
    bench.squashed()
    text = bench.here.repo / ".git/SQUASH_MSG"
    text.unlink()

    def measured(count: int, limit: float) -> float:
        first = next(MARKS) * 10 ** 9
        write_lf(text, HEADER + "".join(f"\ncommit {first + number:040x}\n\n    lost\n" for number in range(count)))
        return seconds_of(bench, "tessr", "check", "--tree", "staged", code=0, limit=limit)

    def empty() -> float:
        text.unlink(missing_ok=True)
        bench.tessr("check", "--tree", "staged")
        return seconds_of(bench, "tessr", "check", "--tree", "staged", limit=60.0)

    assert_linear(measured, 25_000, empty)


@ON_LINUX
def test_a_message_that_names_four_times_the_separate_works_takes_about_four_times_as_long(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.2
    bench = Bench(world)
    bench.squashed()
    (bench.here.repo / ".git/SQUASH_MSG").unlink()
    text, root = bench.here.repo / ".git/MERGE_MSG", bench.here.at("topic~")

    def measured(count: int, limit: float) -> float:
        round_ = next(MARKS)
        fed(bench, "".join(_commit(f"apart/{number}", f"work {round_}.{number}", root)
                           for number in range(count)).encode("utf-8"))
        commits = bench.git("for-each-ref", "--format=%(objectname)", "refs/heads/apart/").decode("ascii").split()
        assert len(commits) == count
        gone = "".join(f"delete refs/heads/apart/{number}\n" for number in range(count)).encode("ascii")
        assert run_bounded(["git", "update-ref", "--stdin"], cwd=bench.here.repo, env=bench.here.world.env,
                           input=gone).returncode == 0
        write_lf(text, HEADER + "".join(f"\ncommit {commit}\n\n    work\n" for commit in commits))
        return seconds_of(bench, "tessr", "check", "--tree", "staged", code=0, limit=limit)

    def empty() -> float:
        text.unlink(missing_ok=True)
        bench.tessr("check", "--tree", "staged")
        return seconds_of(bench, "tessr", "check", "--tree", "staged", limit=60.0)

    assert_linear(measured, 2000, empty)


# -- the message of a commit -------------------------------------------------------------------------------------------------------------------

@ON_LINUX
def test_a_commit_after_a_reset_over_a_message_of_four_times_the_size_takes_about_four_times_as_long(world):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.2
    """The commit reset to is packed, as one that was fetched, and its message holds no two parts alike."""
    bench = Bench(world)
    bench.git("switch", "-q", "-c", "work")
    root = bench.here.at()

    def measured(size: int, limit: float) -> float:
        bench.git("switch", "-q", "--detach", "-f", root)
        bench.git("reflog", "expire", "--expire=now", "--all")
        seed = next(MARKS)
        text = random.Random(seed).randbytes(size).replace(b"\0", b"a")
        if size:
            fed(bench, b"commit refs/heads/big\ncommitter " + WHO.encode("ascii") + b"\ndata %d\n" % size + text
                + b"\nfrom " + root.encode("ascii") + b"\n")
            commit = bench.here.at("big")
            assert not (bench.here.repo / ".git/objects" / commit[:2] / commit[2:]).exists(), "the commit is packed"
        else:
            bench.git("branch", "-f", "big", root)
        bench.git("switch", "-q", "-C", "work", "big")
        bench.commit({"work.md": f"Not cited, {seed}.\n"})
        bench.git("reset", "-q", "--soft", "HEAD~")
        bench.write("more.md", f"More, {seed}.\n")
        bench.git("add", "-A")
        bench.tessr("check", "--tree", "staged", code=0)
        return seconds_of(bench, "git", "commit", "-q", "-m", "again", code=0, limit=limit)

    assert_linear(measured, 4_000_000, lambda: measured(0, 60.0))


# -- the names of many files ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.skipif(sys.platform != "linux", reason="another system takes no path so long")
def test_a_thousand_files_of_long_names_are_each_judged(world):
    # refs: AC-draft-b5b3dd-1, AC-640, ADR-draft-32c1f8-13.2.2
    bench = Bench(world)
    folder = "/".join(["d" * 240] * 10)
    names = [f"{folder}/{number:04}{'n' * 81}.md" for number in range(1000)]
    assert all(2490 <= len(name) <= 2510 for name in names)
    old = bench.brought_back(dict.fromkeys(names, CITING), dict.fromkeys(names, "Alpha is DEC-1.2.\n"))
    bench.git(*UNHOOKED, "rebase", "-q", "--force-rebase", "main")
    answer = json.loads(bench.tessr("check", "--was", old, "--json"))
    assert "errors" in answer, str(answer)[:900]
    code, place, expected, found = STALE
    assert {(one["code"], one["location"], one["expected"], one["found"]) for one in answer["errors"]} == \
        {(code, f"{name}:{place.partition(':')[2]}", expected, found) for name in names}
