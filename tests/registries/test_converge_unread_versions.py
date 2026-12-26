"""A reader that fails on an older version which may state a number: no Ledger is started or reset beside it and no
number given, since one given twice names two documents. The refusal names the version, writes and asks nothing, and
its way out runs as printed. A number that a file's name states is read whatever the reader does."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.drafted import drafted_fixture
from support.lacking import ended, forgotten
from support.oddfiles import (CONFIG, FILES, HEADINGS, MASKED, PARSER, ROW_KEYS, ROWS, UNREADABLE, committed,
                              failing_reader, held, odd_repo)
from support.restore import LEXICON
from support.view import ok
from support.world import World, index_root, write_lf

INTERNAL = "E-ENGINE-INTERNAL"
MADE_AGAIN = "the Derived index was deleted"
"""What the engine's log says when it deletes the index and reads again."""
JOBS = "docs/jobs.md"
SEED = "# Jobs\n\n## JOB-1 — Seed\n\nOpen.\n"
REGISTRIES = """\
schema = 15

[project]
name = "numbers"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""
START = ("setup", "converge", "--new-ledger", "adr", "--new-ledger", "jobs")
RAISE = "; to keep the numbers that it states, raise counter_start above them"


def unstarted(world: World, *versions: dict[str, str | None]) -> tuple[Path, list[str]]:
    """A repository in Local mode that declares two registries, holds no Ledger, and has a commit for each of
    `versions`, a path given None deleted there; the commits."""
    repo, commits = world.repo("numbers", started=False), []
    world.write_config(repo, REGISTRIES, remote="")
    for files in versions:
        for path in [path for path, text in files.items() if text is None]:
            (repo / path).unlink()
        commits.append(committed(world, repo, {path: text for path, text in files.items() if text is not None}))
    return repo, commits


def refused_at(world, repo: Path, argv: tuple[str, ...], places: list[str], *others: Path) -> dict:
    """The refusal of `argv` at one of `places`, with nothing asked and nothing written."""
    before = held(world, repo, *others)
    refused = world.tessr(repo, *argv, "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (refused.code, error["code"]) == (2, INTERNAL) and error["location"] in places, refused.out[-900:]
    assert "[y/N]" not in refused.out + refused.err
    assert held(world, repo, *others) == before, "the refused command wrote"
    return error


def past_it(world, repo: Path, error: dict, commit: str) -> None:
    """The line that the refusal prints, run as printed, and what it wrote landed."""
    line = f"tessr setup horizon {commit}"
    assert error["next"] == f"move the horizon past it: {line}" and error["found"].endswith(RAISE), error
    ok(world.tessr(repo, *line.split()[1:]), line)
    world.commit_all(repo, "the horizon past a version that nobody can read")


def armed(world, *readers: str) -> Path:
    """The file whose presence makes `readers` fail (`failing_reader`), not there yet. Each case names the reader that
    its version goes through: another one's failure would change nothing."""
    flag = failing_reader(world, readers=readers)
    flag.unlink()
    return flag


def a_row_gone(world) -> tuple[Path, list[str]]:
    """JOB-7 stands in the second commit alone, whose version of the file fails."""
    return unstarted(world, {JOBS: SEED}, {JOBS: SEED + f"\n## JOB-7 — Gone since\n\n{UNREADABLE}\n"}, {JOBS: SEED})


@pytest.mark.parametrize("reader", [HEADINGS, ROWS], ids=["the-headings", "the-rows"])
@pytest.mark.parametrize("argv", [START, ("setup", "converge"), ("setup", "converge", "--plan")], ids=" ".join)
def test_no_ledger_starts_beside_an_old_version_of_a_file_registry_that_fails(world, argv, reader):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-2.2
    fails = armed(world, reader)
    repo, (_, old, mended) = a_row_gone(world)
    write_lf(fails, "RuntimeError")
    error = refused_at(world, repo, argv, [f"{JOBS} at {old[:12]}"])
    past_it(world, repo, error, mended)
    ok(world.tessr(repo, *START), "converge, past it")


def test_counter_start_keeps_the_numbers_that_the_version_states(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = armed(world, HEADINGS)
    repo, (_, old, mended) = a_row_gone(world)
    write_lf(fails, "RuntimeError")
    past_it(world, repo, refused_at(world, repo, START, [f"{JOBS} at {old[:12]}"]), mended)
    declared = (repo / CONFIG).read_text("utf-8")
    jobs = declared.index("[registries.jobs]")
    write_lf(repo / CONFIG, declared[:jobs] + declared[jobs:].replace("counter_start = 1", "counter_start = 8", 1))
    world.commit_all(repo, "the numbers stated are kept")
    ok(world.tessr(repo, *START), "converge")
    assert ok(world.tessr(repo, "mint", "jobs", "Next", "--json"), "mint").json()["id"] == "JOB-8"


def test_init_says_the_refusal_and_does_the_rest(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = armed(world, HEADINGS)
    repo, (_, old, _) = a_row_gone(world)
    write_lf(fails, "RuntimeError")
    done = ok(world.tessr(repo, "init"), "init")
    assert [line for line in done.out.splitlines()
            if line.startswith(f"tessr: notice[ledger]: {JOBS} at {old[:12]}: ")], done.out[-900:]
    assert "refs/tessera/alloc/jobs" not in world.git(repo, "for-each-ref")


def document(title: str, more: str = "") -> str:
    return f"# DEC-3 — {title}\n\n## Scope\n\nThe same words, long enough to be told again.\n{more}"


@pytest.mark.parametrize("side", ["before", "after"])
def test_no_ledger_starts_where_a_document_beside_a_numbers_gap_fails(world, side):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    fails = armed(world, MASKED)
    path, bad = "docs/adr/DEC-3.md", f"\n{UNREADABLE}\n"
    first, second = (document("Three", bad if side == one else "") for one in ("before", "after"))
    repo, commits = unstarted(world, {JOBS: SEED, path: first}, {path: None}, {path: second}, {path: None})
    write_lf(fails, "RuntimeError")
    stood, gone = commits[:2] if side == "before" else commits[2:]
    error = refused_at(world, repo, START, [f"{path} at {stood[:12]}"])
    past_it(world, repo, error, gone)
    ok(world.tessr(repo, *START), "converge, past it")


def test_any_other_deleted_document_that_fails_keeps_its_number_and_stops_nothing(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = armed(world, PARSER, HEADINGS, ROWS, ROW_KEYS, MASKED)
    path = "docs/adr/DEC-5.md"
    repo, _ = unstarted(world, {JOBS: SEED, path: f"# DEC-5 — Five\n\n{UNREADABLE}\n"}, {path: None})
    write_lf(fails, "RuntimeError")
    ok(world.tessr(repo, *START), "converge")
    assert ok(world.tessr(repo, "mint", "adr", "Next", "--json"), "mint").json()["id"] == "DEC-6"


def beside_a_tip_that_fails(world) -> tuple[Path, str]:
    """`topic`, checked out, where the File registry's file reads, and the tip of `main`, where it fails."""
    repo = odd_repo(world)
    world.git(repo, "switch", "-q", "-c", "topic")
    world.git(repo, "switch", "-q", "main")
    tip = committed(world, repo, {JOBS: FILES[JOBS] + f"\n## JOB-2 — By hand\n\n{UNREADABLE}\n"})
    world.git(repo, "switch", "-q", "topic")
    forgotten(world, repo)
    return repo, tip


@pytest.mark.parametrize("argv", [("mint", "jobs", "Next"), ("mint", "jobs", "Next", "--plan"),
                                  ("ledger", "reset", "jobs", "--plan")], ids=" ".join)
def test_no_number_is_given_beside_a_file_that_fails_at_the_default_branch(world, argv):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = armed(world, HEADINGS)
    repo, tip = beside_a_tip_that_fails(world)
    write_lf(fails, "RuntimeError")
    error = refused_at(world, repo, argv, [f"{JOBS} at {tip[:12]}"])
    assert error["next"] == f"commit a version of {JOBS} that reads on main, then run the command again", error
    ok(world.tessr(repo, "mint", "adr", "Another"), "a mint in another registry")
    world.git(repo, "stash", "-q", "-u")
    world.git(repo, "switch", "-q", "main")
    committed(world, repo, {JOBS: FILES[JOBS]})
    world.git(repo, "switch", "-q", "topic")
    ok(world.tessr(repo, *argv), "the command again")


def test_a_reset_planned_before_the_tip_failed_is_refused_when_it_is_applied(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-13.2
    fails = armed(world, HEADINGS)
    repo, tip = beside_a_tip_that_fails(world)
    plan = ok(world.tessr(repo, "ledger", "reset", "jobs", "--plan", "--json"), "the plan, read").json()
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    refused_at(world, repo, ("ledger", "reset", "jobs", "--confirm", "jobs", "--digest", plan["digest"]),
               [f"{JOBS} at {tip[:12]}"])


def test_the_names_are_not_reset_beside_a_branch_whose_names_file_fails(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = armed(world, PARSER)
    remote, repo = drafted_fixture(world)
    world.git(repo, "switch", "-q", "-c", "other")
    tip = committed(world, repo, {LEXICON: (repo / LEXICON).read_text("utf-8") + f"\n{UNREADABLE}\n"})
    world.git(repo, "push", "-q", "origin", "other")
    world.git(repo, "switch", "-q", "main")
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    error = refused_at(world, repo, ("ledger", "reset", "lexicon", "--plan"), [f"{LEXICON} at {tip[:12]}"], remote)
    assert error["next"].startswith(f"commit a version of {LEXICON} that reads on ") and "other" in error["next"], error


def test_of_two_old_versions_that_fail_the_newest_is_named(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    """The way out of the newest passes both."""
    fails = armed(world, HEADINGS)
    repo, commits = unstarted(world, {JOBS: SEED}, {JOBS: f"{SEED}\n## JOB-7 — Gone\n\n{UNREADABLE}\n"}, {JOBS: SEED},
                              {JOBS: f"{SEED}\n## JOB-9 — Gone too\n\n{UNREADABLE}\n"}, {JOBS: SEED})
    write_lf(fails, "RuntimeError")
    error = refused_at(world, repo, START, [f"{JOBS} at {commits[3][:12]}"])
    past_it(world, repo, error, commits[4])
    ok(world.tessr(repo, *START), "converge, past both")


@pytest.mark.parametrize("plan", [True, False], ids=["the-plan", "the-act"])
def test_the_horizon_moved_past_a_version_that_fails_never_says_that_it_frees_no_number(world, plan):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-352
    fails = armed(world, HEADINGS)
    repo, (_, _, mended) = a_row_gone(world)
    write_lf(fails, "RuntimeError")
    moved = ok(world.tessr(repo, "setup", "horizon", mended, *(("--plan",) if plan else ())), "horizon")
    assert "frees no number" not in moved.out + moved.err, moved.out + moved.err


@pytest.mark.parametrize("row", ["", "\n## Next\n\nOpen.\n"], ids=["nothing-to-adopt", "a-row-to-adopt"])
def test_an_adoption_and_its_plan_answer_alike_beside_a_tip_that_fails(world, row):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-30
    fails = armed(world, HEADINGS)
    repo, tip = beside_a_tip_that_fails(world)
    if row:
        write_lf(repo / JOBS, FILES[JOBS] + row)
    write_lf(fails, "RuntimeError")
    said = []
    for argv in (("adopt", JOBS, "--plan"), ("adopt", JOBS)):
        before = held(world, repo)
        answered = world.tessr(repo, *argv)
        said.append((answered.code, f"error[{INTERNAL}]: {JOBS} at {tip[:12]}" in answered.err))
        assert held(world, repo) == before, f"{' '.join(argv)} wrote"
    assert said[0] == said[1] and said[0] in ((0, False), (2, True)), said
    assert not row or said[0] == (2, True), f"a number would be given: {said}"


def damaged(repo: Path, row: str) -> int:
    """How many records of the Derived index hold `row`, one of an old version alone; each is whole and wrong from here
    on."""
    count = 0
    for path in index_root(repo).glob("*/*.json"):
        record = json.loads(path.read_text("utf-8"))
        if row in json.dumps(record["value"]):
            record["value"] = dict.fromkeys(record["value"], "damaged")
            write_lf(path, json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            count += 1
    return count


def test_a_damaged_record_of_an_old_version_is_no_version_that_nobody_can_read(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-29.2.5
    """The version is read again without its record: the Ledger starts with every number, and the index stays."""
    repo, _ = a_row_gone(world)
    planned = ok(world.tessr(repo, *START, "--plan"), "the plan").out
    ended(world, repo)
    assert damaged(repo, "JOB-7"), "the index holds nothing of the old version"
    log = repo / ".git/tessera/engine.log"
    before = log.read_text("utf-8").count(MADE_AGAIN)
    assert ok(world.tessr(repo, *START, "--plan"), "the plan, beside a damaged record").out == planned
    ok(world.tessr(repo, *START), "converge")
    assert ok(world.tessr(repo, "mint", "jobs", "Next", "--json"), "mint").json()["id"] == "JOB-8"
    assert log.read_text("utf-8").count(MADE_AGAIN) == before, "the index was deleted for an old version"
