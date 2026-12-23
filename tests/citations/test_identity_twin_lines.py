"""Twin lines: two committed lines that differ by a section number alone, such as `See DEC-1.1 for it.` and `See
DEC-1.2 for it.`. An item added before both renumbers both, and `tessr fix` then writes on the first line the very
bytes that the second one held. The promise tested is AC-55's, for each line: doing what `next:` prints, until `check`
is green, leaves every line naming the item that its writer meant.

A step that fails before that comparison raises `RuntimeError`, never `AssertionError`, so that no failure of the
set-up reads as the failure expected."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf

RULES = "docs/dec/DEC-1.md"
NEW, ALPHA, BETA = "A new rule comes first.", "Alpha is the first rule.", "Beta is the second rule."
TWIN = "See {} for it."
ROUNDS = 5
"""Far above the two that the defect takes and the one that a right repair takes."""
REASON = ("`git blame` credits the line `tessr fix` wrote to the committed twin that held the same bytes, so the next "
          "`check` refuses a right citation and `tessr fix` makes it wrong")
twins_are_confused = pytest.mark.xfail(strict=True, raises=AssertionError, reason=REASON)


@contextmanager
def arranging(what: str) -> Iterator[None]:
    """An assertion that fails inside, one of the harness's own included, is a failure of `what`."""
    try:
        yield
    except AssertionError as error:
        raise RuntimeError(f"{what} failed: {error}") from error


def rules(*items: str) -> str:
    return "# DEC-1 — Rules\n\n" + "".join(f"- {item}\n" for item in items)


def notes(*lines: str) -> str:
    return "# Notes\n" + "".join(f"\n{line}\n" for line in lines)


def table(*cells: str) -> str:
    return "# Notes\n\n| rule | state |\n|---|---|\n" + "".join(f"| {cell} | done |\n" for cell in cells)


def cited(number: int) -> str:
    return f"DEC-1.{number}"


def committed(world, before: str, text: str) -> Path:
    """A repository whose one commit holds the rules `before` and `text` in `notes.md`, its check green."""
    with arranging("the set-up"):
        repo = local_repo_with(world, {RULES: before, "notes.md": text}, adopt=("docs/dec",))
        checked = world.tessr(repo, "check", "--tree", "HEAD")
        assert checked.code == 0, checked.err
    return repo


def told_until_green(world, repo: Path, commit: bool = False) -> str:
    """`notes.md` once `check` is green, after `tessr fix` as often as `check` prints it as its `next:`, each result
    staged, and committed too with `commit`: the staged tree is judged, or the commit."""
    with arranging("following `next:`"):
        for _ in range(ROUNDS):
            world.git(repo, "add", "-A")
            if commit:
                world.git(repo, "commit", "-q", "--allow-empty", "-m", "as told")
            checked = world.tessr(repo, "check", "--tree", "HEAD" if commit else "staged")
            if checked.code == 0:
                return (repo / "notes.md").read_text("utf-8")
            told = {line.strip() for line in checked.err.splitlines() if line.strip().startswith("next:")}
            assert checked.code == 1 and told == {"next: tessr fix"}, checked.err
            world.tessr(repo, "fix")
        raise AssertionError(f"check is not green after {ROUNDS} rounds: {checked.err}")


@twins_are_confused
def test_twin_lines_each_keep_their_item_when_one_is_added_before_both(world):
    # refs: AC-55
    repo = committed(world, rules(ALPHA, BETA), notes(TWIN.format(cited(1)), TWIN.format(cited(2))))
    with arranging("the edit"):
        write_lf(repo / RULES, rules(NEW, ALPHA, BETA))
    assert told_until_green(world, repo) == notes(TWIN.format(cited(2)), TWIN.format(cited(3)))


@twins_are_confused
def test_twin_lines_each_keep_their_item_when_every_fix_is_committed_at_once(world):
    # refs: AC-55
    repo = committed(world, rules(ALPHA, BETA), notes(TWIN.format(cited(1)), TWIN.format(cited(2))))
    with arranging("the edit"):
        write_lf(repo / RULES, rules(NEW, ALPHA, BETA))
    assert told_until_green(world, repo, commit=True) == notes(TWIN.format(cited(2)), TWIN.format(cited(3)))


@twins_are_confused
def test_table_rows_that_are_twins_each_keep_their_item_when_one_is_removed_before_both(world):
    # refs: AC-55
    repo = committed(world, rules(NEW, ALPHA, BETA), table(cited(2), cited(3)))
    with arranging("the edit"):
        write_lf(repo / RULES, rules(ALPHA, BETA))
    assert told_until_green(world, repo) == table(cited(1), cited(2))


def test_lines_that_differ_by_a_word_each_keep_their_item_when_one_is_added_before_both(world):
    # refs: AC-55
    first, second = "First see {} for it.", "Then see {} for it."
    repo = committed(world, rules(ALPHA, BETA), notes(first.format(cited(1)), second.format(cited(2))))
    with arranging("the edit"):
        write_lf(repo / RULES, rules(NEW, ALPHA, BETA))
    assert told_until_green(world, repo) == notes(first.format(cited(2)), second.format(cited(3)))
