"""What ADR-5.2's rule on file names costs in git processes: none where no name changed, at most two where names did."""

from __future__ import annotations

import json
import sys

import pytest

from support.exchanged import Names, exchanged
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"
BEFORE = {"check-staged-cold": 20, "check-staged-warm1": 20, "check-staged-warm": 20, "check-worktree-cold": 17,
          "check-worktree-warm1": 16, "check-worktree-warm": 16}
"""The git processes each pass of `check` started on `both_edited` in the build before the rule, main at 9d125bac, and
again at 3f8fe2c0."""
BEFORE_AHEAD = {**BEFORE, "check-staged-cold": 22, "check-staged-warm1": 21, "check-staged-warm": 21}
"""The same on `ahead`, main at 3f8fe2c0."""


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


def ahead(world, name: str) -> Names:
    """A branch that has two commits of its own beside one of `main`, a file edited in each and one staged."""
    names = Names(world, at_root=name)
    names.append("old")
    names.commit("DEC-5 edited")
    names.append("other")
    names.commit("DEC-6 edited")
    names.git("checkout", "-q", "main")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of main's own")
    names.git("checkout", "-q", "work")
    names.append("old")
    names.git("add", "-A")
    return names


def over(counts: dict[str, int], bound: dict[str, int], more: int = 0) -> dict[str, tuple[int, int]]:
    return {key: (number, bound[key] + more) for key, number in counts.items() if number > bound[key] + more}


@pytest.mark.reads_repository
def test_a_check_starts_no_git_process_for_names_that_did_not_change_hands(world):
    # refs: AC-draft-90a03e-1
    assert over(counted(world, both_edited(world, "edited")), BEFORE) == {}


@pytest.mark.reads_repository
def test_a_check_on_a_branch_with_commits_of_its_own_starts_as_many_git_processes_as_before_the_rule(world):
    # refs: AC-draft-90a03e-1, ADR-5.2
    assert over(counted(world, ahead(world, "ahead")), BEFORE_AHEAD) == {}


@pytest.mark.reads_repository
def test_two_files_that_exchange_their_names_add_two_git_processes_at_most(world):
    # refs: AC-draft-90a03e-1
    """Against the same two files edited in place, a tree of as many changed paths."""
    edited = counted(world, both_edited(world, "edited"))
    names = exchanged(world, "exchange", at_root="exchange")
    assert len(names.errors()) == 2, "the premise: each is at the name of the other"
    assert over(counted(world, names), edited, 2) == {}
