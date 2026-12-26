"""A reader that fails on an older version of a file, one that a landed commit, a base or a branch's old tip holds,
while the file reads now. Nobody can edit history, so no command is refused for it and `check` never exits 2; and what
it hides is never hidden in silence, with the Derived index cold or warm."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from support.check import located
from support.drafted import drafted_fixture, rows
from support.lacking import ended, forgotten
from support.oddfiles import (FILES, HEADINGS, NODES, NOTES, PARSER, ROW_KEYS, TWO, UNREADABLE, committed,
                              failing_reader, item, odd_repo, put, unchecked)
from support.restore import LEXICON, land
from support.rewritten import CITING, UNHOOKED, forked
from support.rewritten import NOTES as WORK
from support.scopes import ENGINE, landed, scopes_fixture, spelled
from support.view import ok
from support.world import Result, World, index_root, run_bounded, write_lf

INTERNAL = "E-ENGINE-INTERNAL"
JOBS = "docs/jobs.md"
BEFORE, SHIFTED = "# DEC-2 — Two\n\n- Alpha.\n- Beta.\n", "# DEC-2 — Two\n\n- New.\n- Alpha.\n- Beta.\n"
warmths = pytest.mark.parametrize("warm", [False, True], ids=["cold", "warm"])


def versions(world, repo: Path, path: str) -> list[str]:
    """The commits whose version of `path` fails, the newest first: several can hold one."""
    return [commit for commit in world.git(repo, "log", "--all", "--reflog", "--format=%H").splitlines()
            if UNREADABLE in world.git(repo, "show", f"{commit}:{path}", check=False)]


def named(world, repo: Path, path: str, text: str) -> bool:
    """Whether a notice of `text` names an older version of `path` that fails, by its commit, and why."""
    said = text.splitlines()
    return any(unchecked(path, commit) in said for commit in versions(world, repo, path))


def hooked(world, repo: Path, argv: tuple[str, ...], stdin: bytes) -> Result:
    """`tessr <argv>` as git runs a hook, whose notices no rule of the harness reads."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, input=stdin,
                       capture_output=True)
    return Result(done.returncode, done.stdout.decode(), done.stderr.decode())


def compared(world, repo: Path, fails: Path, warm: bool, argv: tuple[str, ...], stdin: bytes | None = None):
    """What `argv` answers of an index that the same command filled, or of none, with every version read; then with the
    old one failing."""
    def run() -> Result:
        return world.tessr(repo, *argv) if stdin is None else hooked(world, repo, argv, stdin)

    error = fails.read_text("utf-8")
    fails.unlink()
    forgotten(world, repo)
    healthy = run()
    (ended if warm else forgotten)(world, repo)
    write_lf(fails, error)
    return healthy, run()


def goes_on(world, repo: Path, path: str, healthy, found, always: bool) -> None:
    """`found` is no refusal for the old version, and says that it left it out: always, or where the answer is another
    one."""
    said = found.out + found.err
    assert found.code in (0, healthy.code) and INTERNAL not in said, (found.code, said[-600:])
    if always or (found.code, found.out) != (healthy.code, healthy.out):
        assert named(world, repo, path, found.err), f"silent on the old {path}: {said[-600:]}"


Old = tuple[Path, str]
"""A repository, and a path that a commit of its history holds in a version the reader fails on."""


def an_entry(world) -> Old:
    repo = odd_repo(world)
    committed(world, repo, {TWO: BEFORE.replace("- Alpha", f"{UNREADABLE}\n\n- Alpha")})
    committed(world, repo, {NOTES: "See DEC-2.1 for it.\n"})
    committed(world, repo, {TWO: SHIFTED})
    return repo, TWO


def a_citer(world) -> Old:
    repo = odd_repo(world)
    committed(world, repo, {TWO: BEFORE})
    committed(world, repo, {NOTES: f"{UNREADABLE}\n\nSee DEC-2.1 for it.\n"})
    committed(world, repo, {TWO: SHIFTED})
    put(world, repo, {NOTES: "Fine.\n\nSee DEC-2.1 for it.\n"})
    return repo, NOTES


def a_debt_file(world) -> Old:
    repo = odd_repo(world, f'debt = ["{NOTES}"]')
    committed(world, repo, {NOTES: f"DEC-998\n\n{UNREADABLE}\n"})
    put(world, repo, {NOTES: "DEC-998\n\nDEC-997\n"})
    return repo, NOTES


def the_names(world) -> Old:
    """A name's row stood in a version of the names file that fails, and is gone, its name retired."""
    _, repo = drafted_fixture(world)
    ok(world.tessr(repo, "retire", "--name", "Wall", "--now"), "retire Wall")
    ok(world.tessr(repo, "retire", "LEX-2", "--force", "--now"), "retire LEX-2")
    write_lf(repo / LEXICON, (repo / LEXICON).read_text("utf-8") + f"\n{UNREADABLE}\n")
    land(world, repo, "a version that fails")
    rows(repo, "Gate | Door")
    write_lf(repo / "docs/prose.md", "The Gate.\n")
    land(world, repo, "a row gone")
    return repo, LEXICON


def the_rows(world) -> Old:
    """A row of a File registry stood in a version that fails, and is gone, its Entry unbound."""
    repo = odd_repo(world)
    committed(world, repo, {JOBS: FILES[JOBS] + f"\n## JOB-2 — Next\n\n{UNREADABLE}\n"})
    ok(world.tessr(repo, "adopt", JOBS), "adopt")
    committed(world, repo, {JOBS: FILES[JOBS]})
    return repo, JOBS


CHECKS = {
    "of an Entry": (an_entry, ("check",)),
    "of an Entry, a commit": (an_entry, ("check", "--tree", "HEAD")),
    "of a citing file": (a_citer, ("check",)),
    "of a citing file, a change": (a_citer, ("check", "--changed")),
    "of a citing file, the staged change": (a_citer, ("check", "--tree", "staged", "--changed")),
    "of a debt file": (a_debt_file, ("check",)),
    "of the names": (the_names, ("check",)),
}


@warmths
@pytest.mark.parametrize(("built", "argv"), CHECKS.values(), ids=CHECKS)
def test_check_goes_on_beside_an_old_version_that_fails_and_names_it(world, built, argv, warm):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world)
    error = fails.read_text("utf-8")
    fails.unlink()
    repo, path = built(world)
    write_lf(fails, error)
    healthy, found = compared(world, repo, fails, warm, argv)
    goes_on(world, repo, path, healthy, found, always=not warm)


@warmths
@pytest.mark.parametrize("reader", [ROW_KEYS, HEADINGS], ids=["the-rows", "the-headings"])
@pytest.mark.parametrize("argv", [("check",), ("brief", "DEC-1"), ("status", "jobs")], ids=" ".join)
def test_an_old_version_of_a_file_registry_stops_nothing(world, reader, argv, warm):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world, readers=(reader,))
    fails.unlink()
    repo, path = the_rows(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, warm, argv)
    goes_on(world, repo, path, healthy, found, always=argv == ("check",) and reader == HEADINGS and not warm)


@pytest.mark.parametrize("argv", [("brief", "DEC-1"), ("status",), ("status", "lexicon"), ("find", "decisions", "body"),
                                  ("system", "graph"), ("resolve", "DEC-1"), ("mint", "decisions", "Seven", "--plan"),
                                  ("sync", "--plan")], ids=" ".join)
def test_an_old_version_of_the_names_stops_no_command(world, argv):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo, path = the_names(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, False, argv)
    goes_on(world, repo, path, healthy, found, always=False)


def test_the_answer_as_json_tells_the_path_and_the_commit(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo, path = an_entry(world)
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    answer = world.tessr(repo, "check", "--json").json()
    told = answer.get("unread_files", [])
    assert told and all(one in [item(path, commit) for commit in versions(world, repo, path)] for one in told), \
        (answer["exit"], told)


def test_seven_old_versions_are_named_five_at_most_the_newest_first(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo = odd_repo(world)
    paths = [f"docs/adr/DEC-{number}.md" for number in range(3, 10)]
    committed(world, repo, {path: f"# {path[9:-3]} — One of seven\n\n- Alpha.\n- Beta.\n" for path in paths})
    ok(world.tessr(repo, "adopt", "docs/adr"), "adopt")
    text = {path: (repo / path).read_text("utf-8") for path in paths}
    olds = {path: committed(world, repo, {path: text[path].replace("- Alpha", f"{UNREADABLE}\n\n- Alpha")})
            for path in paths}
    committed(world, repo, {NOTES: "".join(f"See {path[9:-3]}.1 for it.\n" for path in paths)})
    committed(world, repo, {path: text[path].replace("- Alpha", "- New.\n- Alpha") for path in paths})
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    found = world.tessr(repo, "check")
    said = [line for line in found.err.splitlines() if "notice[unread]" in line]
    assert len(said) == 6 and said[-1] == "tessr: notice[unread]: and 2 more (--json lists every one)", said
    assert {line.split(" at ")[0].split(": ")[-1] for line in said[:5]} <= set(olds), said
    assert len(world.tessr(repo, "check", "--json").json()["unread_files"]) == 7


def rebased_then_amended(world) -> tuple[Path, str]:
    """A branch rebased on a change that moved the section it cites, then amended so that its file reads; the repository
    and the branch's old tip, whose version fails."""
    here, old = forked(world, CITING + f"\n{UNREADABLE}\n")
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.write({WORK: CITING})
    here.must("add", "-A")
    here.must(*UNHOOKED, "commit", "-q", "--amend", "--no-edit")
    return here.repo, old


def squashed_and_mended(world) -> tuple[Path, str]:
    """The same branch squashed on `main`, staged, its file mended there."""
    here, old = forked(world, CITING + f"\n{UNREADABLE}\n")
    here.must("switch", "-q", "main")
    here.must(*UNHOOKED, "merge", "-q", "--squash", "topic")
    here.write({WORK: CITING})
    here.must("add", "-A")
    return here.repo, old


Rewrite = Callable[[World], tuple[Path, str]]
WAS: dict[str, tuple[Rewrite, tuple[str, ...]]] = {
    "rebased": (rebased_then_amended, ("check",)),
    "rebased, a commit": (rebased_then_amended, ("check", "--tree", "HEAD")),
    "squashed, staged": (squashed_and_mended, ("check", "--tree", "staged")),
}


@warmths
@pytest.mark.parametrize(("built", "argv"), WAS.values(), ids=WAS)
def test_work_written_again_from_a_tip_that_fails_is_never_passed_in_silence(world, built, argv, warm):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-640
    fails = failing_reader(world)
    fails.unlink()
    repo, old = built(world)
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, repo, fails, warm, (*argv, "--was", old))
    assert healthy.code == 1 and "E-CITE-STALE" in healthy.err, "the premise: the section moved"
    goes_on(world, repo, WORK, healthy, found, always=not warm)


@warmths
def test_the_hook_of_a_rewrite_names_the_old_tip_that_fails(world, warm):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-640
    fails = failing_reader(world)
    fails.unlink()
    repo, old = rebased_then_amended(world)
    write_lf(fails, "RuntimeError")
    pair = f"{old} {world.git(repo, 'rev-parse', 'HEAD')}\n".encode()
    healthy, found = compared(world, repo, fails, warm, ("system", "post-rewrite", "rebase"), pair)
    said = found.out + found.err
    assert "E-CITE-STALE" in healthy.out + healthy.err, "the premise: the hook tells the section that moved"
    assert found.code in (0, healthy.code) and INTERNAL not in said, (found.code, said[-600:])
    assert "E-CITE-STALE" in said or named(world, repo, WORK, said), f"silent: {said[-600:]}"


@warmths
@pytest.mark.parametrize("reader", [PARSER, NODES], ids=["the-parser", "the-nodes"])
def test_a_file_that_fails_at_the_tip_of_a_scope_refuses_nothing_and_is_named(world, reader, warm):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-33.2.5
    """Who cites a Scope cannot edit it: a section that no Entry there holds is a finding while the file reads, and not
    checked while it fails."""
    fails = failing_reader(world, readers=(reader,))
    fails.unlink()
    scopes = scopes_fixture(world)
    entry = spelled("docs/adr/@-1.md")
    landed(world, scopes.pub, {entry: f"{ENGINE}\n{UNREADABLE}\n"}, "a version that fails")
    landed(world, scopes.priv, {"docs/more.md": "See pub::@-1.7.\n"}, "a section that no Entry holds")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    tip = world.git(scopes.pub, "rev-parse", "HEAD")
    write_lf(fails, "RuntimeError")
    healthy, found = compared(world, scopes.priv, fails, warm, ("check",))
    dead = ("E-CITE-SECTION", "docs/more.md:1:5")
    said = located(found)
    assert dead in located(healthy) and found.code == healthy.code == 1 and INTERNAL not in found.err, found.err[-900:]
    assert said in (located(healthy), [one for one in located(healthy) if one != dead]), (said, located(healthy))
    if not warm or dead not in said:
        assert unchecked(f"pub::{entry}", tip) in found.err.splitlines(), found.err[-900:]
    for argv in (("brief", spelled("@-1")), ("status",)):
        ok(world.tessr(scopes.priv, *argv), " ".join(argv))


MADE_AGAIN = "the Derived index was deleted"
"""What the engine's log says when it deletes the index and reads again."""


def records(repo: Path) -> dict[str, tuple[int, int]]:
    """Each record of the Derived index, and when it was written: one read again is another file."""
    root = index_root(repo)
    return {path.relative_to(root).as_posix(): (path.stat().st_ino, path.stat().st_mtime_ns)
            for path in root.glob("*/*.json")}


@pytest.mark.parametrize(("built", "reader"), [(an_entry, PARSER), (the_names, PARSER), (the_rows, HEADINGS)],
                         ids=["an-entry", "the-names", "the-rows"])
def test_an_old_version_that_fails_costs_no_engine_the_index(world, built, reader):
    # refs: ADR-draft-32c1f8-13.2.5, ADR-29.2.5
    """The next engine reads again what the failure kept out of the index, and none of what it holds."""
    fails = failing_reader(world, readers=(reader,))
    fails.unlink()
    repo, path = built(world)
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    log = repo / ".git/tessera/engine.log"
    before = log.read_text("utf-8").count(MADE_AGAIN)
    first = world.tessr(repo, "check")
    assert named(world, repo, path, first.err), first.err[-600:]
    kept = records(repo)
    ended(world, repo)
    world.tessr(repo, "check")
    now = records(repo)
    again = sorted(name for name, written in kept.items() if now.get(name) != written)
    assert kept and again == [], f"{len(again)} of {len(kept)} records read again: {again[:5]}"
    assert log.read_text("utf-8").count(MADE_AGAIN) == before


@pytest.mark.parametrize("command", ["brief", "resolve"])
def test_an_entry_whose_version_fails_is_never_said_to_wait_on_a_branch(world, command):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    """What the failure hides is that the document was here, and is gone: no branch holds it."""
    fails = failing_reader(world, readers=(HEADINGS,))
    fails.unlink()
    repo, path = the_rows(world)
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    refused = world.tessr(repo, command, "JOB-2")
    assert refused.code == 1 and INTERNAL not in refused.err, refused.err[-600:]
    assert "merge the branch" not in refused.err and "the history could not be read" in refused.err, refused.err[-600:]
    assert named(world, repo, path, refused.err), refused.err[-600:]
