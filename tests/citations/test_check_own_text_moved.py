"""An old text over `section_max_bytes` under `enforce = "new"` (AC-598, ADR-21.2), where its Entry's file, its storage or a
command changes it rather than an author's edit: `tessr registry move`, `tessr registry migrate` and `tessr fix` rewrite
a link or a Citation in it, and the tree is refused (UG-14.3, UGD-14.5.4); a renamed file, a heading row and a change of
storage kind keep it; another Entry, or a second title, does not.

In the commands' fixture, `## Alpha` of NOTE-1 is over the cap at the baseline, and holds what the command rewrites."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import count
from support.owntext import (ALPHA, ONE, REGISTRIES, TWO, errors_of, note, shape, words, write_notes)
from support.view import ok
from support.world import local_repo_with, write_lf

CAP = 100
LONG = words("ant", 140)
NUMBERED = """
[registries.notes.document]
kind = "markdown"
unlabelled = "default"

[[registries.notes.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
at = "start"
"""
ANCHORED = """
[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def check(world, repo: Path, tree: str = "staged"):
    return world.tessr(repo, "check", "--tree", tree, "--json")


def landed(world, repo: Path, message: str) -> None:
    """The working tree committed on the default branch, which `check` passes."""
    world.commit_all(repo, message)
    result = check(world, repo, "default")
    assert (result.code, located(result)) == (0, []), result.out


# -- A command's rewrite ------------------------------------------------------------------------------------------------

def note_1(held: str, body: str = LONG) -> str:
    return f"# NOTE-1 — One\n\nShort.\n\n## Alpha\n\n{held}\n{body}\n"


def moving(world, repo: Path) -> str:
    ok(world.tessr(repo, "registry", "move", "notes", "--path", "docs/deep/notes"), "registry move")
    return "docs/deep/notes/NOTE-1.md"


def migrating(world, repo: Path) -> str:
    world.write_config(repo, REGISTRIES + ANCHORED + shape(CAP, "new"), remote="")
    ok(world.tessr(repo, "registry", "migrate", "notes"), "registry migrate")
    return note(1)


def fixing(world, repo: Path) -> str:
    write_lf(repo / note(2), "# NOTE-2 — Two\n\n## 1. Ant\n\ny\n\n## 2. Bee\n\nx\n")
    world.git(repo, "add", "-A")
    stale = check(world, repo)
    assert located(stale) == [("E-CITE-STALE", f"{note(1)}:7:5")], stale.out
    ok(world.tessr(repo, "fix"), "fix")
    return note(1)


COMMANDS = {
    "registry-move": ("", "Read [the plan](../../plan.md).", "Read [the plan](../../../plan.md).", moving),
    "registry-migrate": ("", "See NOTE-2.1-bee.", "See NOTE-2.s1-bee.", migrating),
    "fix": (NUMBERED, "See NOTE-2.1.", "See NOTE-2.2.", fixing),
}
"""By command: the document form at the baseline, what Alpha holds there, what the command makes of it, and the run."""


def ran(world, command: str, body: str, held: str | None = None) -> tuple[Path, str]:
    """The command run on NOTE-1, Alpha holding the line it rewrites, or `held`, over `LONG` at the baseline and `body`
    since; and the path of NOTE-1 after it."""
    form, before, after, run = COMMANDS[command]
    files = {note(1): note_1(held or before), note(2): "# NOTE-2 — Two\n\n## 1. Bee\n\nx\n", "plan.md": "# Plan\n"}
    repo = local_repo_with(world, files, registries=REGISTRIES + form)
    world.write_config(repo, REGISTRIES + form + shape(CAP, "new"), remote="")
    landed(world, repo, "B: the cap, on new entries")
    if body != LONG:
        write_notes(repo, {1: note_1(held or before, body)})
        landed(world, repo, "Alpha brought within the cap")
    path = run(world, repo)
    text = (repo / path).read_text("utf-8")
    assert (after in text) == (held is None) and body in text, text
    world.git(repo, "add", "-A")
    return repo, path


@pytest.mark.parametrize("command", COMMANDS)
def test_ac598_a_command_that_rewrites_an_old_text_and_leaves_it_over_the_cap_is_refused(world, command):
    repo, path = ran(world, command, LONG)
    refused = check(world, repo)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{path}:5:4")]), refused.out
    text = (repo / path).read_text("utf-8")
    assert errors_of(refused)[0]["found"] == f"{count(text[text.index('## Alpha'):])} bytes", refused.out


@pytest.mark.parametrize("command", COMMANDS)
def test_ac598_the_same_command_passes_once_a_commit_has_brought_the_text_within_the_cap(world, command):
    repo, _ = ran(world, command, "Short.")
    passed = check(world, repo)
    assert (passed.code, located(passed)) == (0, []), passed.out


@pytest.mark.parametrize("command", ["registry-move", "registry-migrate"])
def test_ac598_a_command_that_rewrites_nothing_under_the_heading_leaves_the_old_text_excused(world, command):
    """`migrate` writes a label on the heading's own line, which is free to change."""
    repo, _ = ran(world, command, LONG, held="Read nothing.")
    passed = check(world, repo)
    assert (passed.code, located(passed)) == (0, []), passed.out


# -- A renamed file, and another Entry -------------------------------------------------------------------------------------

TITLED = REGISTRIES.replace('path = "docs/notes"', 'path = "docs/notes"\nfile_name = "{PREFIX}-{n}-{title}.md"')
OLD, NEW = "docs/notes/NOTE-1-one.md", "docs/notes/NOTE-1-uno.md"
CHANGED = ONE.replace(ALPHA[0], "q" + ALPHA[0])


def titled(world, one: str = ONE) -> Path:
    repo = local_repo_with(world, {OLD: one, "docs/notes/NOTE-2-two.md": TWO}, registries=TITLED)
    world.write_config(repo, TITLED + shape(CAP, "new"), remote="")
    landed(world, repo, "B: the cap, on new entries")
    return repo


def test_ac598_an_old_text_keeps_its_excuse_in_a_renamed_file_and_loses_it_once_changed_there(world):
    repo = titled(world)
    world.git(repo, "mv", OLD, NEW)
    landed(world, repo, "NOTE-1's file renamed")
    write_lf(repo / NEW, CHANGED)
    world.git(repo, "add", "-A")
    refused = check(world, repo)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{NEW}:3:4")]), refused.out


def test_ac598_a_new_entry_added_as_an_old_one_is_removed_takes_none_of_its_excuses(world):
    """One commit removes NOTE-1's file and adds NOTE-3 with its text."""
    repo = titled(world)
    path = ok(world.tessr(repo, "mint", "notes", "Three", "--json"), "mint NOTE-3").json()["path"]
    (repo / OLD).unlink()
    write_lf(repo / path, ONE.replace("NOTE-1 — One", "NOTE-3 — Three"))
    world.git(repo, "add", "-A")
    refused = check(world, repo)
    assert sorted(located(refused)) == [("E-ENTRY-UNBOUND", OLD)] + sorted(
        ("E-SHAPE-BYTES", f"{path}:{place}") for place in ("3:4", "6:5", "10:5")), refused.out


# -- A second title ---------------------------------------------------------------------------------------------------------

def test_ac598_a_second_title_leaves_no_title_so_what_stood_above_the_first_is_the_opening_text(world):
    above = words("ape", 150)
    repo = titled(world, f"{above}\n\n{ONE}")
    write_lf(repo / OLD, f"{above}\n\n{ONE}# Second\nShort.\n")
    world.git(repo, "add", "-A")
    refused = check(world, repo)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{OLD}:1:1")]), refused.out
    assert errors_of(refused)[0]["found"] == "150 bytes", refused.out


# -- Heading rows, and a change of storage kind -----------------------------------------------------------------------------

ROWS = REGISTRIES.replace('kind = "directory"\npath = "docs/notes"\n', 'kind = "file"\npath = "docs/notes.md"\n\n'
                          '[registries.notes.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n')
FILE = "docs/notes.md"


def table(one: str) -> str:
    """The file of heading rows that holds `one`, each heading a level deeper, and NOTE-2."""
    row = "".join("#" + line if line.startswith("#") else line for line in one.splitlines(keepends=True))
    return f"# Notes\n\n{row}\n## NOTE-2 — Two\n\nShort.\n"


@pytest.mark.parametrize("text, places", [(ONE, []), (CHANGED, ["5:5"])], ids=["unchanged", "changed"])
def test_ac598_an_old_text_of_a_heading_row_passes_only_while_it_is_unchanged(world, text, places):
    repo = local_repo_with(world, {FILE: table(ONE)}, registries=ROWS)
    world.write_config(repo, ROWS + shape(CAP, "new"), remote="")
    landed(world, repo, "B: the cap, on new entries")
    write_lf(repo / FILE, table(text).replace("Short.", "Short still."))
    world.git(repo, "add", "-A")
    result = check(world, repo)
    assert (result.code, located(result)) == (int(bool(places)), [("E-SHAPE-BYTES", f"{FILE}:{at}") for at in places]), \
        result.out


@pytest.mark.parametrize("text, places", [(ONE, []), (CHANGED, ["3:4"])], ids=["unchanged", "changed"])
def test_ac598_an_old_text_moved_from_a_heading_row_to_a_document_passes_only_while_it_is_unchanged(world, text, places):
    """The move changes the level of every heading, and no line under one."""
    repo = local_repo_with(world, {FILE: table(ONE)}, registries=ROWS)
    world.write_config(repo, ROWS + shape(CAP, "new"), remote="")
    landed(world, repo, "B: the cap, on new entries")
    (repo / FILE).unlink()
    (repo / "docs/notes").mkdir(parents=True)
    write_notes(repo, {1: text, 2: "# NOTE-2 — Two\n\nShort.\n"})
    world.write_config(repo, REGISTRIES + shape(CAP, "new"), remote="")
    world.git(repo, "add", "-A")
    result = check(world, repo)
    assert (result.code, located(result)) == (int(bool(places)), [("E-SHAPE-BYTES", f"{note(1)}:{at}") for at in places]), \
        result.out
