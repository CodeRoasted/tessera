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

import pytest

from support.interjecting import Interjecting
from support.recording_git import by_git, recorded, recording, subcommands
from support.rewritten import CITING, DEC_1, NOTES, SHIFTED, UNHOOKED, corrected, desk, left, listing, moved
from support.world import write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="a folder of links stands for git's folder of programs")
ORDINARY = {"commit": 1, "rev-parse": 9, "ls-files": 3, "remote": 2, "symbolic-ref": 4, "cat-file": 2, "for-each-ref": 4,
            "diff-index": 3, "ls-tree": 4, "rev-list": 2, "blame": 1, "log": 1}
"""The git processes of the ordinary commit below, by subcommand, without this contract: git's own and those of the commit
hook and of its engine (measured on the object view alone, 74806838, whose fourth `ls-tree` proves the trees of `HEAD`)."""
EVERY_LINE_ITS_OWN = 37
"""The git processes of the engine for the rebase below, before an earlier commit of the old work was ever read (measured
on 2b8126ab)."""
REFTABLE = 2
"""The git processes more that read whether the branch went back, in a clone whose reflogs are no files (ADR-6.2)."""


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
    here.topic({"n0.md": None, "n1.md": None}, {NOTES: CITING})
    for number in range(2):
        old = here.at()
        here.must("reset", "-q", "--soft", "HEAD~")
        here.write({"plain.md": "Not cited.\n"} if number == 0 else {DEC_1: SHIFTED})
        here.must("add", "-A")
        lines = here.said("commit", "-m", "again")
        assert lines[:1] == ([] if number == 0 else [left(old)]), lines


def test_a_reftable_clone_whose_branch_keeps_no_reflog_is_told_nothing_and_the_command_asks(world):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """`HEAD` keeps one, so the step back is seen and nothing proves it: no error, and no word."""
    here = desk(world)
    if here.git("refs", "migrate", "--ref-format=reftable").returncode != 0:
        pytest.skip("this git keeps no reflog in a reftable")
    here.must("config", "core.logAllRefUpdates", "false")
    here.must("switch", "-q", "-c", "topic")
    assert (here.git("reflog", "exists", "HEAD").returncode, here.git("reflog", "exists", "refs/heads/topic").returncode) == (0, 1)
    for name, text in (("plain.md", "Not cited.\n"), (NOTES, CITING)):
        here.write({name: text})
        here.must("add", "-A")
        assert here.said("commit", "-m", name) == []
    old = here.at()
    here.must("reset", "-q", "--soft", "HEAD~")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    assert here.said("commit", "-m", "again") == []
    assert len(here.told(old)) == 1


OTHER_WORK, WHERE_A_DOCUMENT_MOVED = 10, 40
"""The git processes more that a commit after a reset can start: one that writes none of the lines left, or writes them
where no document moved; one that writes them where a document they cite has changed (AC-draft-0b0003-3)."""


def after_resets(world, resets: int, kind: str) -> tuple[Counter, int]:
    """The git processes of one commit on a branch reset `resets` times, and how many lines it is told of. Before each
    reset, a commit writes `again.md`, and with `documents` the list too, one item more; the commit counted writes a line
    of its own (`other`), the same line (`same`), or that line with one more item (`documents`). With no reset, it is the
    same commit on a branch that never went back."""
    here = desk(world)
    here.topic({"plain.md": "Not cited.\n"})
    log = by_git(here, f"{kind}-{resets}")
    here.write({"first.md": "Its reach is DEC-2.reach.\n"})
    here.must("add", "-A")
    here.must("commit", "-q", "-m", "the engine starts")
    items = ["Alpha.", "Beta."]

    def work() -> dict[str, str]:
        if kind == "documents":
            items.insert(0, f"New, {len(items)}.")
        return {"again.md": CITING, **({DEC_1: listing(*items)} if kind == "documents" else {})}

    for number in range(resets):
        here.commit(work(), f"work {number}")
        here.must("reset", "-q", "--hard" if kind == "other" else "--soft", "HEAD~")
    here.write({"other.md": "Beta is DEC-1.2.\n"} if kind == "other" else work())
    here.must("add", "-A")
    write_lf(log, "")
    told = sum("which you left" in line for line in here.said("commit", "-m", "counted"))
    counted = subcommands(log)
    shutil.rmtree(here.repo.parent)
    return counted, told


@pytest.mark.parametrize("kind, bound", [("other", OTHER_WORK), ("same", OTHER_WORK), ("documents", WHERE_A_DOCUMENT_MOVED)])
def test_a_commit_after_ten_resets_costs_what_it_costs_after_one(world, kind, bound):
    # refs: AC-draft-0b0003-3, ADR-6.2
    counted = {resets: after_resets(world, resets, kind) for resets in (0, 1, 10)}
    totals = {resets: sum(found.values()) for resets, (found, _) in counted.items()}
    print(kind, totals)
    assert [told for _, told in counted.values()] == [0, *([int(kind == "documents")] * 2)], "each commit is of its kind"
    assert max(totals[1], totals[10]) <= totals[0] + bound, f"{totals}: {counted[10][0] - counted[0][0]} beyond the same commit"
    assert totals[10] == totals[1], f"{totals}: ten resets cost {counted[10][0] - counted[1][0]} more than one"


def _switches(here) -> None:
    """To an older branch and back, twice, as one does who looks at another work."""
    here.topic({"plain.md": "Not cited.\n"}, {"plain.md": "Not cited, again.\n"})
    for name in ("main", "topic", "main", "topic"):
        here.must("switch", "-q", name)


def _pulls(here) -> None:
    here.land({"a.md": "One.\n"}, {"a.md": "Two.\n"})
    here.must("switch", "-q", "-c", "work", "main~2")
    here.must("pull", "-q", "--ff-only", "origin", "main")


def _merges(here) -> None:
    here.topic({"plain.md": "Not cited.\n"})
    here.land({"a.md": "One.\n"})
    here.must(*UNHOOKED, "merge", "-q", "--no-edit", "main")


def _packs(here) -> None:
    """Forty commits of one long message, packed: git keeps most as the difference from another."""
    here.must("switch", "-q", "-c", "topic")
    for number in range(40):
        here.must("commit", "-q", "--no-verify", "--allow-empty", "-m", "The same words, again and again.\n\n" * 20 + str(number))
    for name in ("main", "topic"):
        here.must("switch", "-q", name)
    here.must("repack", "-q", "-a", "-d", "-f", "--depth=50", "--window=50")
    here.must("prune-packed")
    pack = next((here.repo / ".git/objects/pack").glob("*.idx"))
    kinds = [line.split() for line in here.must("verify-pack", "-v", str(pack)).splitlines()]
    assert any(line[1:2] == ["commit"] and len(line) == 7 for line in kinds), "no commit is kept as a difference"


@pytest.mark.parametrize("life", [_switches, _pulls, _merges, _packs], ids=lambda life: life.__name__.strip("_"))
def test_who_never_rewrites_pays_nothing_whatever_the_reflog_holds(world, life):
    # refs: AC-draft-0b0003-3, ADR-6.2
    """The same commit, after the same life, costs what it costs in a clone that keeps no reflog."""
    counted = {}
    for kept in ("true", "false"):
        here = desk(world)
        here.must("config", "core.logAllRefUpdates", kept)
        if kept == "false":
            shutil.rmtree(here.repo / ".git/logs")
        life(here)
        log = by_git(here, f"reflog-{kept}")
        for number in range(2):  # the first starts the engine
            here.write({f"n{number}.md": CITING})
            here.must("add", "-A")
            write_lf(log, "")
            assert here.said("commit", "-m", "cite") == []
        counted[kept] = subcommands(log)
        shutil.rmtree(here.repo.parent)
    assert sum(counted["false"].values()) > 0 and counted["true"] == counted["false"], \
        f"beyond a clone with no reflog: {counted['true'] - counted['false']}"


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
