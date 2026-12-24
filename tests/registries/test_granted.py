"""AC-165: every ledger row records its grant date (UGD-17's `granted` file, ADR-2.2, RUL-113).

A mint records the minting clone's UTC day, read once per group commit; a ledger's creation dates the rows it adopts
by the committer day of the default-branch commit it reads; `adopt` records the adopting clone's day; every other
write carries each date; and a head with rows and no `granted` file is no ledger head, refused for its own registry
only (ADR-1.2). Ledger commits keep the date `0 +0000`."""

from __future__ import annotations

import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

from support.granting import mint_in
from support.question import CONSOLE, QUESTION
from support.world import (COMMAND_SECONDS, SRC, WAIT_SECONDS, Result, check_only_errors, joined, path_first, run_bounded,
                           write_lf, write_sitecustomize)
from tessr.engine.service import Service
from tessr.registries.allocator import Allocator

REGISTRIES = """\
schema = 15

[project]
name = "granted"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "GRT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

CHORE_1 = "## CHORE-1 — Sweep\n\nSweep the floor.\n"
CHORE_2 = "\n## CHORE-2 — Dust\n\nDust the shelves.\n"
NOTES = "refs/tessera/alloc/notes"
CHORES = "refs/tessera/alloc/chores"


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def commit_at(world, repo: Path, when: str, message: str, *paths: str) -> str:
    """Commit `paths` (every change when none) with `when` as both the author and the committer date."""
    world.git(repo, "add", *(paths or ("-A",)))
    env = {**world.env, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    proc = run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, f"git commit in {repo}: {proc.stderr}"
    return world.git(repo, "rev-parse", "HEAD")


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def seed(world, repo: Path, remote: str, when: str) -> str:
    world.write_config(repo, REGISTRIES, remote=remote)
    write(repo, {"docs/notes/GRT-1.md": "# GRT-1 — First\n", "docs/chores.md": "# Chores\n\n" + CHORE_1})
    return commit_at(world, repo, when, "configuration and documents")


def granted(world, repo: Path, ref: str) -> dict[int, str] | None:
    text = world.ledger_file(repo, ref, "granted")
    if text is None:
        return None
    assert text == "".join(f"{line}\n" for line in text.splitlines()), f"granted is not LF-terminated lines: {text!r}"
    pairs = [line.split("\t") for line in text.splitlines()]
    numbers = [int(number) for number, _ in pairs]
    assert numbers == sorted(numbers), f"granted is not sorted by number: {text!r}"
    return {int(number): day for number, day in pairs}


def rows(world, repo: Path, ref: str) -> list[int]:
    text = world.ledger_file(repo, ref, "entries") or ""
    return [int(line.split("\t")[0]) for line in text.splitlines()]


def assert_dates_zero(world, repo: Path, ref: str) -> None:
    """No ledger commit's own date changes from `0 +0000`."""
    for commit in world.git(repo, "rev-list", ref).split():
        raw = world.git(repo, "cat-file", "commit", commit)
        stamps = [line for line in raw.splitlines() if line.startswith(("author ", "committer "))]
        assert stamps == ["author Tessera <tessera@invalid> 0 +0000", "committer Tessera <tessera@invalid> 0 +0000"], \
            f"ledger commit {commit} of {ref}: {stamps}"


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return result.json() if result.out.startswith("{") else result


def test_ac165_creation_dates_adopted_rows_by_the_commit_it_reads(world):
    """Committed at 22:30 at UTC-3, so the UTC day is the next calendar day: the adoption's day is the commit's,
    in UTC, never the clock's."""
    repo = world.repo("repo")
    seed(world, repo, "", "2026-09-01T22:30:00-0300")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    assert granted(world, repo, NOTES) == {1: "2026-09-02"}, world.ledger_file(repo, NOTES, "granted")
    assert granted(world, repo, CHORES) == {1: "2026-09-02"}, world.ledger_file(repo, CHORES, "granted")
    for ref in (NOTES, CHORES):
        assert_dates_zero(world, repo, ref)


def test_ac165_an_initial_commit_adopting_nothing_holds_an_empty_granted_file(world):
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES, remote="")
    commit_at(world, repo, "2026-09-01T10:00:00+0000", "configuration")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    assert world.ledger_file(repo, NOTES, "granted") == "", world.ledger_file(repo, NOTES, "granted")
    assert world.ledger_file(repo, NOTES, "entries") is None


def test_ac165_two_clones_creating_one_ledger_build_the_same_object(world):
    """Each owner answers `y` at a terminal, the word that starts a Ledger (ADR-2.2): the clone that comes second finds
    the ledgers started and uses them as they stand, asked or not."""
    remote = world.bare()
    first = world.repo("seed")
    seed(world, first, "origin", "2026-09-01T22:30:00-0300")
    world.git(first, "remote", "add", "origin", str(remote))
    world.git(first, "push", "-q", "origin", "main")
    clones = [world.clone(remote, name) for name in ("a", "b")]
    plans = [ok(world.tessr(clone, "setup", "converge", "--plan", "--json"), "converge --plan") for clone in clones]
    commits = [{action["registry"]: action["commit"] for action in plan["actions"] if action["action"] == "init-ledger"}
               for plan in plans]
    assert commits[0] == commits[1] and sorted(commits[0]) == ["chores", "notes"], commits
    results: dict[str, Result] = {}
    shim = world.root / "console-shim"
    write_sitecustomize(shim, CONSOLE)
    env = {**world.env, "PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_CONSOLE": "stdin,stderr", "NO_COLOR": "1"}

    def converge(clone: Path) -> None:
        argv = ("setup", "converge")  # `--json` asks nothing
        proc = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=clone, env=env, capture_output=True, input=b"y\n")
        results[clone.name] = Result(proc.returncode, proc.stdout.decode("utf-8"),
                                     QUESTION.sub("", proc.stderr.decode("utf-8"), count=1))
        check_only_errors(results[clone.name], argv)

    threads = [threading.Thread(target=converge, args=(clone,)) for clone in clones]
    for thread in threads:
        thread.start()
    for thread in threads:
        joined(thread, "a tessr setup converge", COMMAND_SECONDS + WAIT_SECONDS)
    world.clones.extend(clones)
    for name, result in sorted(results.items()):
        ok(result, f"converge in clone {name}")
    refs = world.remote_refs(remote)
    assert {key: refs[f"refs/tessera/alloc/{key}"] for key in commits[0]} == commits[0], refs
    assert granted(world, remote, NOTES) == {1: "2026-09-02"}


def test_ac165_a_mint_records_the_minting_clones_utc_day(world):
    repo = world.repo("repo")
    seed(world, repo, "", "2026-09-01T10:00:00+0000")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    before = today()
    minted = ok(world.tessr(repo, "mint", "notes", "Second", "--json"), "mint")
    after = today()
    assert minted["id"] == "GRT-2"
    dates = granted(world, repo, NOTES)
    assert dates[1] == "2026-09-01" and dates[2] in {before, after}, dates
    assert sorted(dates) == rows(world, repo, NOTES), (dates, rows(world, repo, NOTES))
    assert_dates_zero(world, repo, NOTES)


class CountingAllocator(Allocator):
    """Counts the wall-clock reads of the grant day, and holds its first push until the other minter has built."""

    def __init__(self, *args, barrier: threading.Barrier, day: str, **kwargs):
        self.reads = 0

        def read() -> str:
            self.reads += 1
            return day

        super().__init__(*args, today=read, **kwargs)
        self.barrier = barrier
        self.pushes = 0

    def push(self, writes):
        self.pushes += 1
        if self.pushes == 1:
            self.barrier.wait(timeout=30)
        return super().push(writes)


def test_ac165_a_group_commit_reads_the_day_once_even_when_it_retries(world):
    remote = world.bare()
    first = world.repo("seed")
    seed(world, first, "origin", "2026-09-01T10:00:00+0000")
    world.git(first, "remote", "add", "origin", str(remote))
    world.git(first, "push", "-q", "origin", "main")
    clones = [world.clone(remote, name) for name in ("p", "q")]
    for clone in clones:
        ok(world.tessr(clone, "setup", "converge"), "converge")
        world.tessr(clone, "system", "engine", "stop")
    barrier = threading.Barrier(2)
    allocators: dict[str, CountingAllocator] = {}
    minted: dict[str, list] = {}

    def mint(clone: Path, day: str) -> None:
        service = Service(clone)
        state = service.desired()
        allocator = CountingAllocator(service.git, service.runtime, state, barrier=barrier, day=day,
                                      sleep=lambda _: None)
        allocators[clone.name] = allocator
        minted[clone.name] = mint_in(allocator, state.registries["notes"], ["one", "two", "three"])

    threads = [threading.Thread(target=mint, args=item) for item in ((clones[0], "2026-10-01"),
                                                                       (clones[1], "2026-10-02"))]
    for thread in threads:
        thread.start()
    for thread in threads:
        joined(thread, "a clone's mint")
    attempts = sorted(grant[0].attempts for grant in minted.values())
    assert attempts == [1, 2], f"one first-attempt win and one retry, got {minted}"
    assert {name: allocator.reads for name, allocator in allocators.items()} == {"p": 1, "q": 1}, \
        "the day is read once per group commit, a retry included"
    dates = granted(world, remote, NOTES)
    by_day = {day: sorted(number for number, found in dates.items() if found == day) for day in set(dates.values())}
    winner, loser = sorted(minted, key=lambda name: minted[name][0].attempts)
    days = {"p": "2026-10-01", "q": "2026-10-02"}
    assert by_day == {"2026-09-01": [1], days[winner]: [2, 3, 4], days[loser]: [5, 6, 7]}, by_day


def test_ac165_adopt_records_the_adopting_clones_day_and_other_writes_carry_every_date(world):
    repo = world.repo("repo")
    seed(world, repo, "", "2026-09-01T10:00:00+0000")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    write(repo, {"docs/notes/later.md": "# Later\n"})
    commit_at(world, repo, "2026-09-03T10:00:00+0000", "an unnumbered note")
    before = today()
    ok(world.tessr(repo, "adopt", "docs/notes/later.md", "--json"), "adopt")
    after = today()
    dates = granted(world, repo, NOTES)
    assert dates[1] == "2026-09-01" and dates[2] in {before, after}, dates
    kept = {NOTES: granted(world, repo, NOTES), CHORES: granted(world, repo, CHORES)}

    def unchanged(what: str) -> None:
        for ref, expected in kept.items():
            assert granted(world, repo, ref) == expected, f"{what} changed the dates of {ref}"
            assert sorted(expected) == rows(world, repo, ref), f"after {what}: {ref} dates {expected}"

    ok(world.tessr(repo, "retire", "--now", "GRT-1", "--force", "--json"), "retire")
    assert world.ledger_file(repo, NOTES, "op").startswith("retire 1")
    unchanged("retire")
    world.git(repo, "mv", "docs/notes/later.md", "docs/notes/renamed.md")
    write_lf(repo / "docs/notes/renamed.md", "# Later, rewritten\n")
    commit_at(world, repo, "2026-09-05T10:00:00+0000", "move and edit the second note in one step")
    ok(world.tessr(repo, "relink", "GRT-2", "docs/notes/renamed.md", "--json"), "relink")
    commit_at(world, repo, "2026-09-05T11:00:00+0000", "the relink line")
    ok(world.tessr(repo, "sync", "--json"), "sync")
    assert world.ledger_file(repo, NOTES, "op") == "relink 2\n", "sync records the landed relink line (UG-9.2)"
    unchanged("relink")
    write_lf(repo / "docs/chores.md", "# Chores\n")
    commit_at(world, repo, "2026-09-06T10:00:00+0000", "CHORE-1 done")
    ok(world.tessr(repo, "sync", "--json"), "sync")
    assert world.ledger_file(repo, CHORES, "op") == "remove 1\n", world.ledger_file(repo, CHORES, "op")
    unchanged("sync")
    plan = ok(world.tessr(repo, "ledger", "reset", "notes", "--plan", "--json"), "reset --plan")
    ok(world.tessr(repo, "ledger", "reset", "notes", "--confirm", "notes", "--digest", plan["digest"], "--json"), "reset")
    assert world.ledger_file(repo, NOTES, "op").startswith("reset 1\n"), world.ledger_file(repo, NOTES, "op")
    unchanged("reset")
    for ref in (NOTES, CHORES):
        assert_dates_zero(world, repo, ref)


LEDGER_IDENTITY = {"GIT_AUTHOR_NAME": "Tessera", "GIT_AUTHOR_EMAIL": "tessera@invalid", "GIT_AUTHOR_DATE": "@0 +0000",
                   "GIT_COMMITTER_NAME": "Tessera", "GIT_COMMITTER_EMAIL": "tessera@invalid",
                   "GIT_COMMITTER_DATE": "@0 +0000"}


def plumbing(world, repo: Path, argv: list[str], stdin: str) -> str:
    proc = run_bounded(["git", *argv], cwd=repo, env={**world.env, **LEDGER_IDENTITY}, input=stdin.encode("utf-8"),
                       capture_output=True)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return proc.stdout.decode("utf-8").strip()


def strip_granted(world, repo: Path, ref: str, target: str | None = None) -> str:
    """A commit after `ref`'s head as a version that recorded no grant date writes it: the same tree without
    `granted`, under the ledger's identity and date. Moves `target` (default `ref`) to it and returns it."""
    head = world.git(repo, "rev-parse", ref)
    listing = world.git(repo, "ls-tree", ref)
    kept = "\n".join(line for line in listing.splitlines() if not line.endswith("\tgranted")) + "\n"
    tree = plumbing(world, repo, ["mktree"], kept)
    commit = plumbing(world, repo, ["commit-tree", tree, "-p", head, "-m", "a ledger commit without grant dates"], "")
    world.git(repo, "update-ref", target or ref, commit, *(() if target else (head,)))
    return commit


def stripped_notes(world) -> tuple[Path, str]:
    """A converged repository whose notes Ledger head holds GRT-1's row and no `granted` file; the head."""
    repo = world.repo("repo")
    seed(world, repo, "", "2026-08-01T10:00:00+0000")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    return repo, strip_granted(world, repo, NOTES)


def no_ledger_head(world, repo: Path, result, stripped: str, reader: str) -> None:
    """`result` refused the stripped head as one that holds something else (ADR-1.2), and wrote nothing."""
    error = result.error()
    assert (result.code, error["code"], error["location"], error["found"]) == (
        1, "E-ALLOC-REGRESSION", NOTES, f"{stripped}, which is not a Tessera ledger commit"), f"{reader}: {result.out}"
    assert world.git(repo, "rev-parse", NOTES) == stripped, f"{reader} wrote a commit after the stripped head"


@pytest.mark.parametrize("argv", [("check", "--tree", "HEAD", "--json"), ("setup", "converge", "--plan", "--json"),
                                  ("setup", "converge", "--json")], ids=["check", "converge-plan", "converge"])
def test_ac165_a_head_with_rows_and_no_granted_file_is_refused_by_each_reader(world, argv):
    """ADR-1.2 item 6: no stamp is kept for a head written before the record; `check`, `converge` and its `--plan`
    refuse its registry as one whose ref holds no ledger, `E-ALLOC-REGRESSION` at its ref, naming it no Tessera ledger
    commit."""
    repo, stripped = stripped_notes(world)
    no_ledger_head(world, repo, world.tessr(repo, *argv), stripped, " ".join(argv[:2]))


def test_ac165_a_mint_is_refused_by_the_head_with_no_granted_file(world):
    """A mint of that registry, with its own preconditions passing (no file at the path of the number it would grant),
    reaches the head and is refused `E-ALLOC-REGRESSION`, granting nothing."""
    repo, stripped = stripped_notes(world)
    (repo / "docs/notes/GRT-1.md").unlink()
    no_ledger_head(world, repo, world.tessr(repo, "mint", "notes", "Second", "--json"), stripped, "mint")

def test_ac165_the_head_with_no_granted_file_refuses_no_other_registry(world):
    """ADR-1.2 item 6: the refusal's scope is the registry, never the verb. In the clone that saw the stripped notes head
    as its last-seen one, a mint of chores exits 0 and grants CHORE-2, and the notes ref keeps the stripped head."""
    repo, stripped = stripped_notes(world)
    chores = world.git(repo, "rev-parse", CHORES)
    minted = ok(world.tessr(repo, "mint", "chores", "Dust", "--json"), "mint of chores beside the stripped notes head")
    assert minted["id"] == "CHORE-2", minted
    assert world.git(repo, "rev-parse", CHORES) != chores, "the mint of chores wrote no chores ledger commit"
    assert world.git(repo, "rev-parse", NOTES) == stripped, "the mint of chores wrote a commit after the stripped head"


def test_ac165_converge_converges_every_other_registry_and_refuses_the_head_with_no_granted_file(world):
    """`tessr setup converge` creates the ledger of a registry declared after the head was stripped, then refuses notes at
    its ref, writing nothing to it."""
    repo, stripped = stripped_notes(world)
    world.write_config(repo, REGISTRIES + '\n[registries.memos]\nprefix = "MEMO"\ntitle = "Memos"\ncounter_start = 1\n'
                       '\n[registries.memos.storage]\nkind = "directory"\npath = "docs/memos"\n', remote="")
    commit_at(world, repo, "2026-08-02T10:00:00+0000", "declare memos")
    memos = "refs/tessera/alloc/memos"
    no_ledger_head(world, repo, world.tessr(repo, "setup", "converge", "--json"), stripped, "converge")
    created = world.git(repo, "for-each-ref", "--format=%(refname)", memos)
    assert created == memos, f"converge left the memos registry unconverged beside the stripped notes head: {created!r}"
    assert (repo / "docs/memos").is_dir(), "converge created no storage directory for memos"


# -- AC-165: a granted file that does not date each row once is no Ledger head -------------------------------------

def regrant(world, repo: Path, ref: str, rewrite) -> str:
    """A commit after `ref`'s head identical to it but for its `granted` file, `rewrite(lines)` of the head's lines, under
    the ledger's identity and date; moves `ref` to it and returns it."""
    head = world.git(repo, "rev-parse", ref)
    lines = world.ledger_file(repo, ref, "granted").splitlines()
    blob = plumbing(world, repo, ["hash-object", "-w", "--stdin"], "".join(f"{line}\n" for line in rewrite(lines)))
    listing = world.git(repo, "ls-tree", ref).splitlines()
    kept = "\n".join(line if not line.endswith("\tgranted") else f"100644 blob {blob}\tgranted"
                     for line in listing) + "\n"
    tree = plumbing(world, repo, ["mktree"], kept)
    commit = plumbing(world, repo, ["commit-tree", tree, "-p", head, "-m", "a ledger commit Tessera did not write"], "")
    world.git(repo, "update-ref", ref, commit, head)
    return commit


TAMPERED_DAY = "1999-12-31"
"""The day a tampered `granted` file gives a row, which no output may state."""
DEFECTS = {
    "row-2-left-out": lambda lines: [line for line in lines if not line.startswith("2\t")],
    "row-2-twice": lambda lines: [*lines, f"2\t{TAMPERED_DAY}"],
    "a-number-no-row": lambda lines: [*lines, f"9\t{TAMPERED_DAY}"],
}


def three_notes(world) -> Path:
    """A converged repository whose notes Ledger grants GRT-1 to GRT-3, each row dated once."""
    repo = world.repo("repo")
    seed(world, repo, "", "2026-08-01T10:00:00+0000")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    for title in ("Second", "Third"):
        ok(world.tessr(repo, "mint", "notes", title, "--json"), f"mint {title}")
    commit_at(world, repo, "2026-08-02T10:00:00+0000", "two more notes")
    assert rows(world, repo, NOTES) == [1, 2, 3], rows(world, repo, NOTES)
    return repo


@pytest.mark.parametrize("defect", list(DEFECTS))
@pytest.mark.parametrize("argv", [("check", "--tree", "HEAD", "--json"), ("setup", "converge", "--plan", "--json"),
                                  ("setup", "converge", "--json"), ("mint", "notes", "Fourth", "--json")],
                         ids=["check", "converge-plan", "converge", "mint"])
def test_ac165_a_granted_file_that_does_not_date_each_row_once_is_refused_by_each_reader(world, defect, argv):
    """ADR-2.2: a head whose `granted` file leaves row 2 out, dates it twice, or dates a number that is no row is no
    Ledger head: each reader refuses it `E-ALLOC-REGRESSION` at its ref, naming it no Tessera ledger commit, exit 1,
    writing nothing, never `E-ENGINE-INTERNAL`; no output states the tampered day. The mint has its own preconditions
    passing: no file at the path of the number a Registry with no Ledger head would grant."""
    repo = three_notes(world)
    tampered = regrant(world, repo, NOTES, DEFECTS[defect])
    if argv[0] == "mint":
        (repo / "docs/notes/GRT-1.md").unlink()
    result = world.tessr(repo, *argv)
    no_ledger_head(world, repo, result, tampered, " ".join(argv[:2]))
    assert "E-ENGINE-INTERNAL" not in result.out + result.err and TAMPERED_DAY not in result.out + result.err, \
        f"{defect}, {' '.join(argv[:2])}:\n{result.out}{result.err}"


@pytest.mark.parametrize("defect", list(DEFECTS))
def test_ac165_a_tampered_granted_file_refuses_no_other_registry(world, defect):
    """ADR-2.2: beside the tampered notes head, a mint of chores exits 0, and converge creates a Registry declared
    after, refusing notes alone."""
    repo = three_notes(world)
    tampered = regrant(world, repo, NOTES, DEFECTS[defect])
    minted = ok(world.tessr(repo, "mint", "chores", "Dust", "--json"), "mint of chores beside the tampered notes head")
    assert minted["id"] == "CHORE-2", minted
    world.write_config(repo, REGISTRIES + '\n[registries.memos]\nprefix = "MEMO"\ntitle = "Memos"\ncounter_start = 1\n'
                       '\n[registries.memos.storage]\nkind = "directory"\npath = "docs/memos"\n', remote="")
    commit_at(world, repo, "2026-08-03T10:00:00+0000", "declare memos")
    no_ledger_head(world, repo, world.tessr(repo, "setup", "converge", "--json"), tampered, "converge")
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/alloc/memos") == \
        "refs/tessera/alloc/memos", "converge left memos unconverged beside the tampered notes head"


def test_ac165_the_order_of_the_granted_lines_is_not_judged(world):
    """ADR-2.2: the head's three lines written in another order, nothing else changed: check, the convergence plan
    and a mint answer as on the head itself."""
    repo = three_notes(world)
    answers = {}
    for label in ("head", "reordered"):
        if label == "reordered":
            regrant(world, repo, NOTES, lambda lines: list(reversed(lines)))
        checked = world.tessr(repo, "check", "--tree", "HEAD")
        planned = world.tessr(repo, "setup", "converge", "--plan")
        answers[label] = (checked.code, checked.err, planned.code, planned.out)
    assert answers["reordered"] == answers["head"], answers
    minted = ok(world.tessr(repo, "mint", "notes", "Fourth", "--json"), "mint on the reordered head")
    assert minted["id"] == "GRT-4", minted
