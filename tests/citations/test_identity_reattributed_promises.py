"""AC-53: an older version of a citing line keeps its older meaning, also where the clone has judged a newer version of
the line at another commit. Read with the newer line's commit, a citation of a section that changed would pass."""

from __future__ import annotations

from pathlib import Path

from support.identity import PLAN, RETITLED, commit, fixture

REWRITTEN = PLAN.replace("for naming.", "for how names are chosen.")


def refused(world, repo: Path) -> list[tuple[str, str]]:
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert checked.code in (0, 1), f"no verdict, exit {checked.code}: {checked.out}"
    return [(error["code"], error["location"]) for error in checked.json()["errors"]]


BROKEN = [("E-CITE-IDENTITY", "docs/plan.md:3:5")]


def test_a_commit_taken_back_takes_back_the_citing_line_it_rewrote(world):
    # refs: AC-53
    """The cited section changes title and body, then the citing line is written again, so its citation means the new
    section. That commit is then dropped with `git reset` for another one: the old line stands, and is refused."""
    repo = fixture(world)
    changed = commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 changes title and body")
    assert refused(world, repo) == BROKEN
    commit(world, repo, {"docs/plan.md": REWRITTEN}, "the citing line is written again")
    assert refused(world, repo) == []
    world.git(repo, "reset", "-q", "--hard", changed)
    commit(world, repo, {"docs/other.md": "# Other\n"}, "another commit in its place")
    assert refused(world, repo) == BROKEN, "the old line was read with the commit that was dropped"


def test_a_merge_that_brings_back_the_old_citing_line_brings_back_its_old_meaning(world):
    # refs: AC-53
    """The branch forks after the section changed, and keeps the old citing line. The main branch writes the line
    again and is judged. The merge takes the branch's line: it means the section as it was when that line was written,
    not as it was where the branch forked."""
    repo = fixture(world)
    fork = commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 changes title and body")
    commit(world, repo, {"docs/plan.md": REWRITTEN}, "main writes the citing line again")
    assert refused(world, repo) == []
    world.git(repo, "checkout", "-q", "-b", "side", fork)
    commit(world, repo, {"docs/other.md": "# Other\n"}, "the branch keeps the old line")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    commit(world, repo, {"docs/plan.md": PLAN}, "the merge takes the old line")
    assert len(world.git(repo, "rev-list", "--parents", "-1", "HEAD").split()) == 3, "the last commit is a merge"
    assert refused(world, repo) == BROKEN, "the old line was read with the commit the branch forked from"
