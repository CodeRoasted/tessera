"""What ADR-5.2's rule on names that change hands costs in git processes (AC-28): none where no name changed hands, none
for an exchange whose lines are written, at most two for one whose lines are missing."""

from __future__ import annotations

import json
import sys

import pytest

from support.exchanged import Names, exchanged, relinks
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"
BEFORE = {"check-staged-cold": 20, "check-staged-warm1": 20, "check-staged-warm": 20, "check-worktree-cold": 17,
          "check-worktree-warm1": 16, "check-worktree-warm": 16}
"""The git processes each pass of `check` started on `both_edited` in the build before the rule, main at 9d125bac."""


def counted(world, names: Names) -> dict[str, int]:
    """The git processes each pass of a whole `check` starts on the clone of `names`."""
    out = world.root / f"census-{len(list(world.root.glob('census-*.answers.json')))}"
    ran = run_bounded([sys.executable, str(SCRIPT), str(names.repo), "--src", str(SRC), "--out", str(out),
                       "--address", "DEC-5"], cwd=world.root, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    found = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    return {key: sum(found[key]["by_subcommand"].values()) for key in BEFORE}


def both_edited(world, name: str) -> Names:
    names = Names(world, at_root=name)
    for page in ("old", "other"):
        names.append(page)
    names.git("add", "-A")
    return names


def over(counts: dict[str, int], bound: dict[str, int], more: int = 0) -> dict[str, tuple[int, int]]:
    return {key: (number, bound[key] + more) for key, number in counts.items() if number > bound[key] + more}


@pytest.mark.reads_repository
def test_a_check_starts_no_git_process_for_names_that_did_not_change_hands(world):
    # refs: AC-28
    assert over(counted(world, both_edited(world, "edited")), BEFORE) == {}


@pytest.mark.reads_repository
def test_an_exchange_adds_no_git_process_with_its_lines_and_at_most_two_without(world):
    # refs: AC-28
    """Against the same two files edited in place, a tree of as many changed paths."""
    edited = counted(world, both_edited(world, "edited"))
    names = exchanged(world, "exchange", at_root="exchange")
    assert len(names.errors()) == 2, "the premise: both lines are missing"
    assert over(counted(world, names), edited, 2) == {}
    for line in relinks("exchange"):
        names.run(line)
    assert names.errors() == [], "the premise: both lines are written"
    assert over(counted(world, names), edited) == {}
