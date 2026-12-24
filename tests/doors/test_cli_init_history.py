"""What history changes is said before the draft lands (ADR-draft-77aa66-1.2.8): a number given to two documents is
asked, a next number set by a deleted file is said and never asked, and no answer of `tessr init` frees a number. The
prefixes are the fixtures' own; an id of a prefix this repository declares is built from its parts."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from support.appending import APPEND
from support.firstminute import (CONFIG, README, clone_of_steps, last_next, pasted, session, shown, state)
from support.terminal import POSIX_ONLY
from support.world import SRC, path_first, write_lf, write_sitecustomize

D = "docs/decisions"
A = "ADR"
QUESTION = "DEC-2 named another document in the past. Let it name the document that holds it today? [Y/n]"


def titled(number: int, word: str) -> str:
    return f"# {number}. {word.title()}\n\nThe decision on {word}.\n"


START = [("first", {**README, f"{D}/0001-a.md": titled(1, "alpha"), f"{D}/0002-old.md": titled(2, "old")}, ()),
         ("delete old", {}, (f"{D}/0002-old.md",)),
         ("second", {f"{D}/0002-new.md": titled(2, "another matter")}, ())]
"""The criterion's history: number 2 given to `0002-old.md`, deleted, then to `0002-new.md`."""
PLAIN = [("first", {**README, f"{D}/0001-a.md": titled(1, "alpha"), f"{D}/0002-b.md": titled(2, "beta")}, ())]
GONE = [("hold 40", {f"{D}/0040-gone.md": titled(40, "gone")}, ()), ("delete 40", {}, (f"{D}/0040-gone.md",)),
        ("hold 831", {f"{D}/0831-x.md": titled(831, "far")}, ()), ("delete 831", {}, (f"{D}/0831-x.md",))]


OTHER = [("other", {"docs/adr/0001-a.md": titled(1, "alpha")}, ()),
         ("hold 7", {"docs/adr/0007-b.md": titled(7, "beta")}, ()), ("delete 7", {}, ("docs/adr/0007-b.md",))]
"""A second folder, whose number 7 is long gone too."""


def drafted(repo: Path) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))


def history_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip().startswith("history:")]


@POSIX_ONLY
def test_a_number_given_twice_is_asked_after_the_folders_questions_and_enter_lands(world):
    # refs: AC-draft-77aa66-11
    repo, commits = clone_of_steps(world, START)
    twin = world.clone(world.root / "corpus.git", "twin/corpus")
    done = world.tessr(twin, "init", "--defaults")
    asked = session(world, repo)
    said = [question.strip() for question in asked.questions]
    assert asked.code == 0 and said.count(QUESTION) == 1, asked.shown()
    title = next(at for at, question in enumerate(said) if question.startswith("title ["))
    assert said.index(QUESTION) > title, asked.shown()
    table = drafted(repo)["registries"]["decisions"]
    assert table["reused"] == {"2": commits["delete old"]}, table
    assert done.code == 0 and (twin / CONFIG).read_bytes() == (repo / CONFIG).read_bytes(), shown(done)
    (twin / CONFIG).unlink()
    declared = world.tessr(twin, "setup", "declare", D, "--reused", "DEC-2")
    assert declared.code == 0 and drafted(twin)["registries"]["decisions"]["reused"] == table["reused"], shown(declared)
    pasted(world, repo, last_next("\n".join(asked.after)))
    assert world.git(repo, "show", f"origin/main:{CONFIG}"), "the printed commit passed the hook and landed"


@POSIX_ONLY
def test_a_no_leaves_the_folder_undeclared_with_its_history_line(world):
    # refs: AC-draft-77aa66-11
    repo, _ = clone_of_steps(world, START)
    asked = session(world, repo, [("named another document in the past", "n")])
    assert not (repo / CONFIG).exists() or "decisions" not in drafted(repo).get("registries", {}), asked.shown()
    assert len(history_lines("\n".join(asked.after))) == 1, asked.shown()


@POSIX_ONLY
def test_six_numbers_given_twice_are_one_question(world):
    # refs: AC-draft-77aa66-11
    old = {f"{D}/{n:04}-old.md": titled(n, f"old matter {'abcdefgh'[n]}") for n in range(2, 8)}
    new = {f"{D}/{n:04}-new.md": titled(n, f"new subject {'abcdefgh'[n]}") for n in range(2, 8)}
    repo, commits = clone_of_steps(world, [("first", {**README, f"{D}/0001-a.md": titled(1, "alpha"), **old}, ()),
                                           ("delete", {}, tuple(old)), ("again", new, ())])
    asked = session(world, repo)
    assert "DEC-2, DEC-3 and 4 more named another document in the past. Let each name the document that holds it today? " \
        "[Y/n]" in [question.strip() for question in asked.questions], asked.shown()
    assert drafted(repo)["registries"]["decisions"]["reused"] == {str(n): commits["delete"] for n in range(2, 8)}


@POSIX_ONLY
def test_a_next_number_set_by_a_deleted_file_is_said_and_never_asked(world):
    # refs: AC-draft-77aa66-11
    repo, commits = clone_of_steps(world, [*PLAIN, *GONE])
    asked = session(world, repo)
    assert asked.code == 0 and not any("horizon" in question for question in asked.questions), asked.shown()
    lines = history_lines("\n".join(asked.after))
    assert len(lines) == 1, asked.shown()
    assert lines[0].startswith(f"history: the next number will be DEC-832, not DEC-3: {D}/0831-x.md"), asked.shown()
    named = re.search(r"tessr setup horizon ([0-9a-f]{7,40}) --plan$", lines[0])
    assert named and commits["delete 831"].startswith(named[1]), f"{lines[0]}\n{commits}"
    at = [line.strip() for line in asked.after]
    assert at.index(lines[0]) > next(n for n, line in enumerate(at) if line.startswith("drafted ")), asked.shown()
    plain, _ = clone_of_steps(world, PLAIN, "plain")
    done = world.tessr(plain, "init", "--defaults")
    assert done.code == 0 and history_lines(done.out) == [], shown(done)
    assert drafted(repo).get("horizon") == drafted(plain).get("horizon"), drafted(repo)


def test_the_command_it_names_lists_every_number_a_move_would_free_in_every_folder(world):
    # refs: AC-draft-77aa66-11
    """The Horizon is one for the repository: the move past 831 frees 40 of the same folder and 7 of another, so the
    line leads to a plan that names all three, and the plan writes nothing."""
    repo, _ = clone_of_steps(world, [*PLAIN, *OTHER, *GONE])
    done = world.tessr(repo, "init", "--defaults")
    assert done.code == 0, shown(done)
    lines = history_lines(done.out)
    assert len(lines) == 2, shown(done)
    assert any(line.startswith(f"history: the next number will be {A}-{8}, not {A}-{2}: docs/adr/0007-b.md")
               for line in lines), shown(done)
    far = next(line for line in lines if "DEC-832" in line)
    before = state(world, repo)
    planned = pasted(world, repo, far[far.rindex("tessr setup horizon "):])
    assert state(world, repo) == before, "the plan wrote something"
    for freed in ("DEC-40", "DEC-831", f"{A}-{7}"):
        assert re.search(rf"\b{freed}\b", planned.stdout), f"{freed} is freed and not named:\n{planned.stdout}"


def test_the_commit_that_declares_with_the_move_prints_what_the_move_said(world):
    # refs: AC-draft-77aa66-11
    """The first landing is no exception: the hook names the numbers freed, in the words of `setup horizon`."""
    repo, commits = clone_of_steps(world, [*PLAIN, *OTHER, *GONE])
    done = world.tessr(repo, "init", "--defaults")
    assert done.code == 0, shown(done)
    moved = world.tessr(repo, "setup", "horizon", commits["delete 831"])
    assert moved.code == 0, shown(moved)
    notices = [line for line in moved.out.splitlines() if "notice[horizon]" in line]
    assert notices, shown(moved)
    world.git(repo, "add", "-A")
    committed = pasted(world, repo, 'git commit -m "Declare Tessera registries"')
    assert [line for line in (committed.stdout + committed.stderr).splitlines() if "notice[horizon]" in line] == notices, \
        f"{committed.stdout}{committed.stderr}"


def test_a_shallow_clone_is_told_and_drafts(world):
    # refs: AC-draft-77aa66-11
    repo, _ = clone_of_steps(world, [*PLAIN, *GONE], depth=1)
    done = world.tessr(repo, "init", "--defaults")
    assert done.code == 0 and (repo / CONFIG).is_file(), shown(done)
    assert history_lines(done.out) == ["history: not read, this clone is shallow: git fetch --unshallow"], shown(done)


def test_with_no_history_or_none_that_matters_nothing_is_printed(world):
    # refs: AC-draft-77aa66-11
    """Green before the build, and to stay so: a repository with no commit, and one whose deleted file stated a number
    below the highest held and no other document took it."""
    fresh = world.repo("fresh")
    for path, text in PLAIN[0][1].items():
        (fresh / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(fresh / path, text)
    world.git(fresh, "add", "-A")
    done = world.tessr(fresh, "init", "--defaults")
    assert done.code == 0 and history_lines(done.out) == [], shown(done)
    quiet, _ = clone_of_steps(world, [("first", {**PLAIN[0][1], f"{D}/0003-c.md": titled(3, "gamma"),
                                                 f"{D}/0004-d.md": titled(4, "delta")}, ()),
                                      ("delete 3", {}, (f"{D}/0003-c.md",))])
    done = world.tessr(quiet, "init", "--defaults")
    assert done.code == 0 and history_lines(done.out) == [], shown(done)


JUDGED_SHIM = APPEND + '''import os

from tessr.engine import service

_judged = service.Service._judged_draft


def _counted(self, *args, **kwargs):
    _append(os.environ["TESSR_TEST_JUDGED_LOG"], "judged\\n")
    return _judged(self, *args, **kwargs)


service.Service._judged_draft = _counted
'''
"""Counts each judgement of a draft that an engine makes: a class attribute, so a bound name changes nothing."""
FINDINGS = {f"{folder}/x.md": "# X\n\nSee [gone](gone.md).\n" for folder in ("guide", "howto", "reference")}


@POSIX_ONLY
@pytest.mark.parametrize(("answers", "judgements"), [((), 2), ((("named another document in the past", "n"),), 3)],
                         ids=["enter", "a no"])
def test_a_run_judges_its_draft_twice_whatever_it_asks(world, tmp_path, answers, judgements):
    # refs: AC-draft-77aa66-11
    """One number given twice and findings in three folders: four questions come after the last title, in one answer. A
    `n` leaves one folder of two out, and builds the draft once more."""
    steps = [*START, ("others", {"docs/adr/0001-a.md": titled(1, "alpha"), **FINDINGS}, ())]
    repo, _ = clone_of_steps(world, steps)
    twin = world.clone(world.root / "corpus.git", "twin/corpus")
    planned = world.tessr(twin, "init", "--plan")
    defaults = world.tessr(twin, "init", "--defaults")
    assert planned.code == defaults.code == 0, shown(planned) + shown(defaults)
    shim, log = tmp_path / "judged-shim", tmp_path / "judged.log"
    write_sitecustomize(shim, JUDGED_SHIM)
    world.env.update({"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_JUDGED_LOG": str(log)})
    asked = session(world, repo, answers)
    assert asked.code == 0 and sum("Keep it as debt" in question for question in asked.questions) == 3, asked.shown()
    if not answers:
        lines = iter([line.strip() for line in planned.out.splitlines()])
        assert all(question.strip() in lines for question in asked.questions), f"{asked.questions}\n{planned.out}"
        assert (repo / CONFIG).read_bytes() == (twin / CONFIG).read_bytes(), asked.shown()
    counted = len(log.read_text("utf-8").splitlines())
    assert counted == judgements, f"{counted} judgements of the draft, {judgements} needed"
