"""A verdict on the printed lines: a path that git reads as a pattern, a path that starts with a dash, an advice that
its command does not take. Then a file in the place of a folder, a series of reverts stopped between two, a file with
both of the marks that hide its changes, a move staged alone in a merge that brings no file, a clear run on another
branch than the default one, and a declared folder of an odd name."""

from __future__ import annotations

import shlex
import shutil
from pathlib import Path

import pytest

from support.drafted import drafted_fixture
from support.printed import ACTS, CONFIG, TOKEN, Scene, commands, printed
from support.restore import DEC3, decisions_fixture, land
from support.view import ok
from support.world import write_lf

NAME = "docs/[ab]/DEC-3.md"
"""A path that every system can hold, and that git reads as a pattern where nothing says that it is none."""
BESIDE = "docs/a/DEC-3.md"
"""A file of no registry, which the pattern matches."""


def next_line(done, code: str) -> str:
    """The `next:` of the finding `code` of DEC-3."""
    said = (done.out + done.err).splitlines()
    at = [number for number, text in enumerate(said) if f"error[{code}]" in text and "DEC-3" in text]
    assert len(at) == 1, done.out + done.err
    return next(text for text in said[at[0]:] if text.strip().startswith("next: ")).strip().removeprefix("next: ")


def moved(world) -> Path:
    """The documents of `decisions` moved to the folder of `NAME`, the move landed, then the file that the pattern
    matches, landed too."""
    _, repo = drafted_fixture(world)
    ok(world.tessr(repo, "registry", "move", "decisions", "--path", "docs/[ab]"), "registry move")
    land(world, repo, "Move decisions")
    ok(world.tessr(repo, "sync"), "sync")
    (repo / BESIDE).parent.mkdir()
    write_lf(repo / BESIDE, "A note beside the decision.\n")
    land(world, repo, "A note")
    return repo


def retired(world) -> Path:
    """DEC-3 retired there, and its document deleted."""
    repo = moved(world)
    ok(world.tessr(repo, "retire", "DEC-3", "--force", "--now"), "retire")
    world.git(repo, "--literal-pathspecs", "rm", "-q", "--", NAME)
    land(world, repo, "DEC-3's file deleted")
    return repo


def put_back(at: Scene, line: str) -> None:
    """The one command that puts the document back, run beside an unsaved edit of the other file."""
    [put] = [command for command in commands(line) if command.startswith("git checkout ")]
    write_lf(at.repo / BESIDE, f"{TOKEN}\n")
    done = at.run(put)
    assert done.returncode == 0 and (at.repo / NAME).is_file(), at.story()
    assert (at.repo / BESIDE).read_text("utf-8") == f"{TOKEN}\n", at.story()


def test_a_document_whose_path_is_a_pattern_comes_back_alone(world, tmp_path):
    # refs: AC-305, ADR-26.2.24.2
    repo = moved(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    world.git(repo, "--literal-pathspecs", "rm", "-q", "--", NAME)
    put_back(at, next_line(at.tessr("check", "--tree", "staged"), "E-ENTRY-UNBOUND"))


def test_a_retired_document_whose_path_is_a_pattern_comes_back_alone(world, tmp_path):
    # refs: AC-445, ADR-26.2.24.2
    repo = retired(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    put_back(at, next_line(at.tessr("ledger", "restore", "DEC-3", "--plan"), "E-RESTORE-UNBOUND"))


def test_the_line_of_a_document_whose_path_is_a_pattern_publishes_no_other_file(world, tmp_path):
    # refs: AC-445, ADR-26.2.24.2
    repo = retired(world)
    write_lf(repo / BESIDE, "The words of a colleague.\n")
    land(world, repo, "The note rewritten")
    at = Scene(world, tmp_path, repo, strangers=False)
    line = next_line(at.tessr("ledger", "restore", "DEC-3", "--plan"), "E-RESTORE-UNBOUND")
    for command in commands(line):
        at.run(command)
    assert at.commits() == [[NAME]], at.story()
    assert (repo / BESIDE).read_text("utf-8") == "The words of a colleague.\n", at.story()


def test_a_move_to_a_folder_that_starts_with_a_dash_is_run_again_as_typed(world, tmp_path):
    # refs: ADR-26.2.24.2
    _, repo = decisions_fixture(world)
    write_lf(repo / "docs/decisions/DEC-1.md", "# DEC-1 — Decision 1\n\nEdited.\n")
    at = Scene(world, tmp_path, repo, strangers=False)
    refused = at.tessr("registry", "move", "decisions", "--path=-moved")
    assert refused.code != 0 and "then run it again: " in refused.err, refused.out + refused.err
    again = refused.err.split("then run it again: ")[1].splitlines()[0]
    land(world, repo, "The edit committed")
    assert at.run(again).returncode == 0, at.story()
    assert (repo / "-moved/DEC-1.md").is_file()


def test_a_converge_with_no_network_advises_no_option_that_it_refuses(world, tmp_path):
    # refs: ADR-26.2.24.2
    remote, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    remote.rename(remote.with_name("away.git"))
    refused = at.tessr("setup", "converge")
    assert refused.code != 0 and "next: " in refused.err, refused.out + refused.err
    for option in (word.strip(".,;") for word in shlex.split(refused.err.split("next: ")[1].splitlines()[0])):
        if option.startswith("--"):
            tried = at.tessr("setup", "converge", option)
            assert "E-CLI-USAGE" not in tried.err, refused.err + tried.err


def test_a_document_is_put_back_in_words_where_a_file_stands_in_the_place_of_its_folder(world, tmp_path):
    # refs: AC-305, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    world.git(repo, "rm", "-r", "-q", "--cached", "--", "docs/decisions")
    shutil.rmtree(repo / "docs/decisions")
    write_lf(repo / "docs/decisions", TOKEN)
    line = next_line(at.tessr("check", "--tree", "staged"), "E-ENTRY-UNBOUND")
    assert "put its document there and stage it, keeping the work that stands there; " in line, line
    for command in commands(line):
        if "<" not in command:
            at.run(command)
    assert (repo / "docs/decisions").is_file() and (repo / "docs/decisions").read_text("utf-8") == TOKEN, at.story()


def test_the_line_waits_for_a_series_of_reverts_between_two_of_them(world, tmp_path):
    # refs: AC-296, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    note = at.repo / "note.txt"
    for text in ("one", "two", "three"):
        write_lf(note, f"{text}\n")
        world.git(at.repo, "add", "--", "note.txt")
        world.git(at.repo, "commit", "-q", "-m", text)
    world.git(at.repo, "revert", "--no-edit", "HEAD~1", "HEAD~2", check=False)
    write_lf(note, "one\n")
    world.git(at.repo, "commit", "-q", "-a", "-m", "The first revert, by hand")
    folder = at.repo / ".git"
    assert (folder / "sequencer/todo").exists() and not (folder / "REVERT_HEAD").exists(), "the premise: a series between two"
    line = printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon"))
    assert line.startswith("finish the revert first; then: git add "), line


def test_the_line_takes_both_marks_off_one_file(world, tmp_path):
    # refs: AC-462, ADR-26.2.24.2
    _, repo = decisions_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    path = "docs/decisions/DEC-1.md"
    for mark in ("--assume-unchanged", "--skip-worktree"):
        world.git(repo, "update-index", mark, "--", path)
    assert world.git(repo, "ls-files", "-v", "--", path) == f"s {path}", "the premise: both marks"
    refused = at.tessr("registry", "move", "decisions", "--path", "docs/adr")
    first, *rest = commands(next(text for text in refused.err.splitlines() if "next: " in text).split("next: ")[1])
    assert at.run(first).returncode == 0, at.story()
    assert world.git(repo, "ls-files", "-v", "--", path) == f"H {path}", at.story()
    assert rest and all(at.run(command).returncode == 0 for command in rest), at.story()


def test_a_move_staged_alone_in_a_merge_that_brings_no_file_ends_no_merge(world, tmp_path):
    # refs: AC-383, ADR-8.2, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    world.git(repo, "switch", "-q", "-c", "side")
    write_lf(repo / "side.md", "# Side\n")
    world.commit_all(repo, "side")
    world.git(repo, "switch", "-q", "main")
    at = Scene(world, tmp_path, repo, strangers=False)
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "-s", "ours", "side")
    stood = world.git(repo, "rev-parse", "HEAD", "MERGE_HEAD")
    assert world.git(repo, "status", "--porcelain") == "", "the premise: the merge brings nothing"
    new = "docs/decisions/DEC-3-three.md"
    world.git(repo, "mv", DEC3, new)
    write_lf(repo / new, f"# Another body entirely\n\n{TOKEN}\n")
    line = next_line(at.tessr("check"), "E-ENTRY-UNBOUND")
    assert line.startswith("to keep the move git proves, commit it alone, then the edit; "), line
    for command in commands(line):
        at.run(command)
    assert world.git(repo, "rev-parse", "HEAD", "MERGE_HEAD") == stood, at.story()


def test_a_clear_run_on_another_branch_prints_its_commit_and_pushes_nothing(world, tmp_path):
    # refs: AC-450, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "a commit of main that nobody pushed")
    world.git(repo, "switch", "-q", "-c", "topic")
    at = Scene(world, tmp_path, repo, strangers=False)
    remote = world.git(repo, "ls-remote", "origin", "refs/heads/main")
    plan = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
    line = printed(ok(at.tessr("setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear"))
    assert "; then land that commit on main (merge or pull request)" in line and "git push" not in line, line
    first = commands(line)[0]
    assert at.run(first).returncode == 0, at.story()
    assert [CONFIG] == [path for paths in at.commits() for path in paths if path == CONFIG], at.story()
    assert world.git(repo, "ls-remote", "origin", "refs/heads/main") == remote, at.story()


@pytest.mark.parametrize("folder", ["-specs", "[ab]"], ids=["dash", "pattern"])
def test_the_first_document_of_a_folder_of_an_odd_name_lands_alone_with_its_declaration(world, tmp_path, folder):
    # refs: AC-318, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    document, beside = f"{folder}/SPEC-1.md", "a/SPEC-1.md"
    for path in (document, beside):
        (repo / path).parent.mkdir()
    write_lf(repo / beside, "A note.\n")
    land(world, repo, "A note")
    at = Scene(world, tmp_path, repo, strangers=False)
    write_lf(repo / beside, f"{TOKEN}\n")
    write_lf(repo / document, "# SPEC-1 — Spec\n")
    line = printed(ok(at.tessr("setup", "declare", "--prefix", "SPEC", "--", folder), "declare"))
    assert at.run(commands(line)[0].partition(" && git push ")[0]).returncode == 0, at.story()
    assert at.commits() == [sorted([document, CONFIG])], at.story()
    at.nothing_leaked()


def test_a_folder_that_starts_with_an_equals_sign_is_quoted_for_zsh(world):
    # refs: AC-318, ADR-26.2.24.2
    """zsh reads a bare word that starts with `=` as the file of a command, and runs nothing."""
    _, repo = drafted_fixture(world)
    (repo / "=specs").mkdir()
    write_lf(repo / "=specs/SPEC-1.md", "# SPEC-1 — Spec\n")
    line = printed(ok(world.tessr(repo, "setup", "declare", "=specs", "--prefix", "SPEC"), "declare"))
    assert line.count("=specs") == line.count('"=specs') >= 3, line


def test_a_mint_with_no_network_advises_the_provisional_one(world):
    # refs: ADR-26.2.24.2
    remote, repo = drafted_fixture(world)
    remote.rename(remote.with_name("away.git"))
    argv = ("mint", "decisions", "Offline")
    assert "if you work offline: run the command again with --provisional" in world.tessr(repo, *argv).err
    ok(world.tessr(repo, *argv, "--provisional"), "mint --provisional")
    assert "--provisional" not in world.tessr(repo, "setup", "converge").err, "the advice of the mint before it"
