"""What a declaration says and asks of the numbers that a folder's names hold (ADR-26.2.21): one question for a folder, its
facts on one line where nobody answers, and nothing taken without an answer. And what a first convergence says of a number
that the history alone bears."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import pytest

from support.question import at_a_console
from support.terminal import POSIX_ONLY, Asked, interrupted_at_the_question
from support.view import ok
from support.world import Result, write_lf

CONFIG = ".tessera/registries.toml"
BACKSTAGE = {f"docs/adr/adr00{n}-{name}.md": f"# {name}\n" for n, name in ((2, "x"), (3, "y"), (5, "z"))}
QUESTION = ("docs/adr: 3 files hold a number that {{PREFIX}}-{{n}}.md does not read: adr002-x.md as 2, adr003-y.md as 3, "
            "adr005-z.md as 5. Take each number from its name? The next document would be {}-6. [y/N]")
DECLARED = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
DECLARE = ("setup", "declare", "docs/adr", "--prefix", "DOC")


def project(world, files: dict[str, str]) -> Path:
    repo = world.repo("acme")
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "documents")
    return repo


def storages(repo: Path) -> dict[str, dict]:
    declared = tomllib.loads((repo / CONFIG).read_text("utf-8")).get("registries", {})
    return {registry["storage"]["path"]: registry["storage"] for registry in declared.values()}


def words(result: Result) -> str:
    return result.out + result.err


def names_line(result: Result) -> str:
    line, = [line.strip() for line in words(result).splitlines() if line.strip().startswith("names: ")]
    return line


@pytest.mark.parametrize("typed", ["y\n", "\n"], ids=["y", "Enter"])
def test_a_declaration_asks_once_whether_the_names_give_the_numbers(world, typed):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    said = at_a_console(world, repo, *DECLARE, typed=typed)
    assert said.code == 0 and words(said).count("[y/N]") == 1 and QUESTION.format("DOC") in words(said), words(said)
    assert storages(repo)["docs/adr"].get("candidates") == ("numbered" if typed == "y\n" else None)
    if typed == "\n":
        assert names_line(said).endswith('to take them: candidates = "numbered" in [registries.adr.storage]')


@POSIX_ONLY
def test_init_asks_the_same_question(world):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    terminal, asked = Asked(world, repo, "init"), ""
    while "Take each number" not in asked:
        asked = terminal.expect("] ")
        os.write(terminal.master, b"y\n" if "Take each number" in asked else b"\n")
    os.write(terminal.master, b"\n" * 8)
    done = terminal.finish()
    assert QUESTION.format("ADR") in asked, asked
    assert storages(repo)["docs/adr"].get("candidates") == "numbered", done.shown()


def test_detect_asks_it_of_a_registry_that_declares_no_answer_and_of_no_other(world):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    world.write_config(repo, DECLARED, remote="")
    world.commit_all(repo, "declared with no word on the names")
    said = at_a_console(world, repo, "setup", "detect", typed="y\n")
    assert QUESTION.format("DOC") in words(said) and storages(repo)["docs/adr"]["candidates"] == "numbered", words(said)
    before = (repo / CONFIG).read_bytes()
    again = at_a_console(world, repo, "setup", "detect", typed="\n")
    assert "Take each number" not in words(again) and (repo / CONFIG).read_bytes() == before, words(again)


@pytest.mark.parametrize("command", ["declare", "detect"])
def test_an_input_that_ends_at_the_question_on_the_names_is_refused_with_the_question_and_writes_nothing(world, command):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    if command == "detect":
        world.write_config(repo, DECLARED, remote="")
        world.commit_all(repo, "declared with no word on the names")
    said = at_a_console(world, repo, *(DECLARE if command == "declare" else ("setup", "detect")), typed="")
    assert said.code == 1 and "error[E-DECLARE-ASK]: docs/adr: " in said.err, words(said)
    assert "expected an answer to " + QUESTION.format("DOC").removesuffix(". [y/N]") in said.err, words(said)
    assert world.git(repo, "status", "--porcelain") == "", words(said)


def test_a_run_that_nobody_answers_takes_no_number_and_says_what_it_read(world):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    said = ok(world.tessr(repo, "init", "--defaults"), "the defaults")
    line = names_line(said)
    assert "adr002-x.md as 2, adr003-y.md as 3, adr005-z.md as 5" in line, line
    assert line.endswith('to take them: candidates = "numbered" in [registries.adr.storage]'), line
    assert "candidates" not in storages(repo)["docs/adr"]


def test_the_answer_given_on_the_command_line_asks_nothing(world):
    # refs: AC-673
    repo = project(world, BACKSTAGE)
    said = at_a_console(world, repo, *DECLARE, "--candidates", "numbered", typed="\n")
    assert said.code == 0 and "Take each number" not in words(said), words(said)
    assert storages(repo)["docs/adr"]["candidates"] == "numbered"


@pytest.mark.parametrize("typed", ["y\n", "\n"], ids=["y", "Enter"])
def test_dates_are_asked_about_before_they_become_numbers(world, typed):
    # refs: AC-673
    repo = project(world, {"docs/adr/20240901-a.md": "# A\n", "docs/adr/20250131-c.md": "# C\n"})
    said = at_a_console(world, repo, *DECLARE, typed=typed)
    assert "20240901-a.md as 20240901" in words(said) and "DOC-20250132" in words(said), words(said)
    assert storages(repo)["docs/adr"].get("file_name", "{PREFIX}-{n}.md") == (
        "{n}-{title}.md" if typed == "y\n" else "{PREFIX}-{n}.md")


@pytest.mark.parametrize("files", [("doc002-x.md",), ("CIP-0001/README.md", "CIP-0001/CIP-0001.md")],
                         ids=["one file", "one number twice"])
def test_a_folder_that_the_names_do_not_settle_is_not_asked_about(world, files):
    # refs: AC-673
    repo = project(world, {f"docs/adr/{name}": f"# {name}\n" for name in files})
    said = at_a_console(world, repo, *DECLARE, typed="\n\n")
    assert "Take each number" not in words(said) and files[0] in names_line(said), words(said)
    assert "candidates" not in storages(repo)["docs/adr"]


@pytest.mark.parametrize(("names", "template"), [
    (("01.md", "02.md"), "{n:02}.md"),
    (("CIP-0001/README.md", "CIP-0002/README.md"), "{PREFIX}-{n:04}/README.md"),
    (("0001/README.md", "0002/README.md"), "{n:04}/README.md")])
def test_a_folder_of_one_shape_is_proposed_its_template(world, names, template):
    # refs: AC-673
    repo = project(world, {f"docs/cips/{name}": f"# {name}\n" for name in names})
    said = ok(world.tessr(repo, "setup", "declare", "docs/cips", "--prefix", "CIP"), "declare")
    assert storages(repo)["docs/cips"].get("file_name") == template, words(said)


def test_folders_of_one_numbered_document_share_one_line(world):
    # refs: AC-673
    repo = project(world, {"docs/adr/0001-record-architecture-decisions.md": "# Record\n",
                           "docs/notes/0001-first.md": "# First\n", "docs/plans/0001-a.md": "# A\n"})
    said = ok(world.tessr(repo, "init", "--defaults"), "init")
    assert words(said).count("not proposed: ") == 1 and (
        "not proposed: 2 folders hold one numbered document each (docs/notes, docs/plans); to declare one: tessr setup "
        "declare <folder> --prefix <PREFIX>") in words(said), words(said)
    assert {path: storage["file_name"] for path, storage in storages(repo).items()} == {"docs/adr": "{n:04}-{title}.md"}


def test_the_files_that_hold_a_number_and_get_no_entry_are_said_once(world):
    # refs: AC-673
    repo = project(world, {f"proposals/{name}": f"# {name}\n" for name in (
        "0001-a.md", "0002-b.md", "0003-c.rst", "0004-d.mediawiki", "archive/0005-e.md")})
    said = ok(world.tessr(repo, "setup", "declare", "proposals", "--prefix", "PRO", "--candidates", "named"), "declare")
    assert words(said).count("no entry: ") == 1 and (
        "no entry: 3 files hold a number and get none: proposals/0003-c.rst, proposals/0004-d.mediawiki, "
        "proposals/archive/0005-e.md (2 are not markdown, 1 lies outside the naming); no new document gets these numbers"
    ) in words(said), words(said)


def test_an_agent_is_told_to_ask_whose_a_number_is(world):
    # refs: AC-673
    repo = project(world, {"docs/adr/0001-a.md": "# A\n", "docs/adr/0002-b.md": "# B\n"})
    ok(world.tessr(repo, *DECLARE), "declare")
    world.commit_all(repo, "declared")
    ok(world.tessr(repo, "setup", "agents"), "the instructions")
    assert ('Before you write candidates = "numbered" or a line of registries.<key>.reused, or run tessr relink, ask the '
            "human, even where a next: line prints it: each says for good whose a number is."
            ) in " ".join((repo / "AGENTS.md").read_text("utf-8").replace("`", "").split())


@pytest.mark.parametrize("mistake", [False, True], ids=["it counts", "it was a mistake"])
def test_a_number_that_the_history_alone_bears_is_said_before_the_numbers_start(world, mistake):
    # refs: AC-674
    repo = project(world, {**{f"docs/adr/000{n}-{t}.md": f"# {t}\n" for n, t in enumerate("abcd", 1)},
                           "docs/adr/0400-x.md": "# X\n"})
    (repo / "docs/adr/0400-x.md").unlink()
    commit = world.commit_all(repo, "0400 removed")
    ok(world.tessr(repo, *DECLARE), "declare")
    world.commit_all(repo, "declared")
    world.owned.discard(repo)  # the harness gives no word here: the question itself is judged
    line = f"the next number of adr will be 401: docs/adr/0400-x.md stated 400 until commit {commit[:12]}"
    way = f'if 400 was a mistake, land [registries.adr.reused] 400 = "{commit}" in {CONFIG} first'
    unasked = world.tessr(repo, "setup", "converge")
    assert unasked.code != 0 and line in words(unasked), words(unasked)
    asked = at_a_console(world, repo, "setup", "converge", typed="n\n" if mistake else "y\n", terminals="stdin,stderr")
    assert line in asked.err.split("[y/N]")[0] and way in words(asked), words(asked)
    if mistake:
        write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + f'\n[registries.adr.reused]\n400 = "{commit}"\n')
        world.commit_all(repo, "400 was a mistake")
        after = at_a_console(world, repo, "setup", "converge", typed="y\n", terminals="stdin,stderr")
        assert after.code == 0 and "the next number of adr will be" not in words(after), words(after)
    minted = ok(world.tessr(repo, "mint", "adr", "New", "--json"), "mint").json()
    assert minted["id"] == ("DOC-5" if mistake else "DOC-401")


ONE_TERMINAL = ("sh", "-c", 'exec "$@" 2>&1', "sh")
"""Runs a command with its standard error on the terminal too, where a Ledger's question is asked."""


@POSIX_ONLY
@pytest.mark.parametrize("where", ["shown", "waiting"])
@pytest.mark.parametrize("command", ["detect", "converge"])
def test_an_interrupt_at_a_question_on_the_numbers_exits_130_writing_nothing(world, command, where):
    # refs: AC-673, AC-674
    repo = project(world, {**BACKSTAGE, "docs/adr/DOC-9.md": "# Nine\n"} if command == "converge" else BACKSTAGE)
    if command == "converge":
        (repo / "docs/adr/DOC-9.md").unlink()
        world.commit_all(repo, "9 removed")
    world.write_config(repo, DECLARED, remote="")
    world.commit_all(repo, "declared")
    world.owned.discard(repo)  # the harness gives no word here: the question itself is judged
    question = QUESTION.format("DOC") if command == "detect" else "Start their numbers here?"

    def state() -> tuple[str, str, bytes]:
        return world.git(repo, "for-each-ref"), world.git(repo, "status", "--porcelain"), (repo / CONFIG).read_bytes()

    before, argv = state(), ("setup", command)
    done = Asked(world, repo, *argv, launcher=(*ONE_TERMINAL, *interrupted_at_the_question(where, *argv))).finish()
    shown = done.out.decode("utf-8")
    assert done.code == 130 and question in shown and shown.endswith("[y/N] \n"), done.shown()
    assert command == "detect" or "docs/adr/DOC-9.md stated 9" in shown.split(question)[0], shown
    assert state() == before, done.shown()
