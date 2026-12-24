"""AC-317: `check` refuses an unresolved git conflict in a markdown file of the Citation scope, `E-CHECK-CONFLICT`,
exit 1, in every tree, read outside markdown code (ADR-26.2.18)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.union import git_run, shown, union_remote
from support.check import located, shim
from support.world import write_lf

TASKS = "docs/tasks.md"
NOTES = "docs/notes.md"
OTHER_NEXT = ("keep what each side means between the markers, delete the marker lines, then stage the file: git add "
              "{path}")
HEADING_NEXT = ("keep both sides' rows, each heading with its own lines, delete the marker lines, then stage the file: "
                "git add {path}")


def message(path: str, opened: int, middle: int, closed: int) -> str:
    """The finding's first line (ADR-26.2.18)."""
    return (f"tessr: error[E-CHECK-CONFLICT]: {path}:{opened}:1: the file holds an unresolved merge conflict; expected "
            f"no conflict marker, found <<<<<<< at line {opened}, ======= at line {middle}, >>>>>>> at line {closed}.")


def markers(repo: Path, path: str) -> tuple[int, int, int]:
    """The lines of the one conflict `path` holds."""
    lines = (repo / path).read_text("utf-8").split("\n")
    return tuple(next(number for number, line in enumerate(lines, 1) if line.startswith(mark))
                 for mark in ("<<<<<<<", "=======", ">>>>>>>"))


def conflicted(world, tmp_path) -> tuple[Path, dict[str, str]]:
    """A clone of the union remote whose `git merge` stopped on a conflict in `docs/tasks.md`: a branch and `main`
    each minted one row into the File registry of heading rows; the hooks installed, and the environment that runs
    them."""
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "switch", "-q", "-c", "side")
    assert world.tessr(repo, "mint", "tasks", "Alpha task").code == 0
    world.git(repo, "commit", "-q", "-am", "Alpha task", "--no-verify")
    world.git(repo, "switch", "-q", "main")
    assert world.tessr(repo, "mint", "tasks", "Beta task").code == 0
    world.git(repo, "commit", "-q", "-am", "Beta task", "--no-verify")
    merged = git_run(repo, env, "merge", "side")
    assert merged.returncode == 1 and "CONFLICT" in merged.stdout, merged
    return repo, env


def test_ac317_check_refuses_the_conflict_in_the_working_tree_during_the_merge(world, tmp_path):
    repo, env = conflicted(world, tmp_path)
    opened, middle, closed = markers(repo, TASKS)
    result = world.tessr(repo, "check")
    assert result.code == 1 and result.out.splitlines()[0] == "1 finding in 1 file", shown(result)
    assert result.err.splitlines() == [message(TASKS, opened, middle, closed),
                                       f"  next: {HEADING_NEXT.format(path=TASKS)}"], shown(result)
    changed = world.tessr(repo, "check", "--changed")
    assert located(changed) == [("E-CHECK-CONFLICT", f"{TASKS}:{opened}:1")], shown(changed)
    with (repo / TASKS).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\nSee JOB-99.\n")
    cited = world.tessr(repo, "check")
    assert sorted(code for code, _ in located(cited)) == ["E-CHECK-CONFLICT", "E-CITE-UNKNOWN"], shown(cited)


def test_ac317_once_added_the_conflict_is_refused_in_the_staged_tree_by_the_hook_and_in_a_commit(world, tmp_path):
    repo, env = conflicted(world, tmp_path)
    opened, _, _ = markers(repo, TASKS)
    world.git(repo, "add", TASKS)
    for argv in (("--tree", "staged"), ("--tree", "staged", "--changed")):
        staged = world.tessr(repo, "check", *argv)
        assert ("E-CHECK-CONFLICT", f"{TASKS}:{opened}:1") in located(staged), (argv, shown(staged))
    refused = git_run(repo, env, "commit", "--no-edit")
    assert refused.returncode == 1 and f"error[E-CHECK-CONFLICT]: {TASKS}:{opened}:1" in refused.stdout + refused.stderr, \
        refused
    world.git(repo, "commit", "-q", "--no-edit", "--no-verify")
    committed = world.tessr(repo, "check", "--tree", "HEAD")
    assert ("E-CHECK-CONFLICT", f"{TASKS}:{opened}:1") in located(committed), shown(committed)


CONFLICT = "<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n"
DIFF3 = "<<<<<<< HEAD\nours\n||||||| base\nbase\n=======\ntheirs\n>>>>>>> side\n"
NOT_CONFLICTS = {
    "fenced": "```\n" + CONFLICT + "```\n",
    "indented": "".join(f"    {line}\n" for line in CONFLICT.splitlines()),
    "setext": "A heading\n=======\n",
    "unclosed": "<<<<<<< HEAD\nours\n=======\ntheirs\n",
    "eight": "<<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n",
}


@pytest.fixture
def plain(world) -> Path:
    """A clone of the union remote, its hooks absent, where a commit holds what a test writes."""
    remote, _ = union_remote(world)
    return world.clone(remote, "plain")


def committed_check(world, repo: Path, files: dict[str, str]) -> list[tuple[str, str]]:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "markers")
    worktree, head = world.tessr(repo, "check"), world.tessr(repo, "check", "--tree", "HEAD")
    assert located(worktree) == located(head), (shown(worktree), shown(head))
    return located(head)


def test_ac317_a_diff3_conflict_is_one_finding_and_two_conflicts_are_two(world, plain):
    body = "# Notes\n\n" + DIFF3 + "\nBetween.\n\n" + CONFLICT
    assert committed_check(world, plain, {NOTES: body}) == [("E-CHECK-CONFLICT", f"{NOTES}:3:1"),
                                                            ("E-CHECK-CONFLICT", f"{NOTES}:13:1")]
    result = world.tessr(plain, "check")
    assert message(NOTES, 3, 7, 9) in result.err.splitlines(), shown(result)
    assert f"  next: {OTHER_NEXT.format(path=NOTES)}" in result.err.splitlines(), shown(result)
    assert "conflict=diff3" not in result.err, shown(result)


@pytest.mark.parametrize("case", sorted(NOT_CONFLICTS))
def test_ac317_markers_in_code_a_setext_underline_and_an_unclosed_or_long_marker_are_no_conflict(world, plain, case):
    assert committed_check(world, plain, {NOTES: "# Notes\n\nA paragraph.\n\n" + NOT_CONFLICTS[case]}) == [], case


def test_ac317_markers_outside_markdown_or_outside_the_scope_are_no_conflict(world, plain):
    config = plain / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("[global]", '[citations]\nexclude = ["docs/kept/**"]\n\n[global]'))
    world.commit_all(plain, "exclude docs/kept")
    world.git(plain, "push", "-q", "origin", "main")
    assert committed_check(world, plain, {"notes.txt": CONFLICT, "docs/kept/merge.md": CONFLICT}) == []


ACROSS_CODE = {
    "each side opens a fence": "<<<<<<< HEAD\n```js\n=======\n```ts\n>>>>>>> side\nx = 1\n```\n",
    "one side opens a fence": "<<<<<<< HEAD\n```js\nx = 1\n=======\nText.\n>>>>>>> side\n",
    "each side is indented code": "<<<<<<< HEAD\n\n    ours\n\n=======\n\n    theirs\n\n>>>>>>> side\n",
    "each side opens a comment": "<<<<<<< HEAD\n<!-- ours\n=======\n<!-- theirs\n>>>>>>> side\n-->\n",
}
"""Conflicts whose first marker stands in prose, and whose sides hold or open markdown code."""


@pytest.mark.parametrize("case", sorted(ACROSS_CODE))
def test_a_conflict_that_opens_in_prose_is_refused_whatever_code_its_sides_hold(world, plain, case):
    # refs: AC-317, ADR-26.2.18
    """Only a conflict shown in a code block is text: here the file outside the conflict opens none, so the markers are
    git's."""
    assert committed_check(world, plain, {NOTES: "# Notes\n\n" + ACROSS_CODE[case]}) == [
        ("E-CHECK-CONFLICT", f"{NOTES}:3:1")], case


def test_a_conflict_that_closes_the_fence_it_opens_in_is_refused(world, plain):
    # refs: AC-317, ADR-26.2.18
    """A conflict is text where one code block shows it whole, from its first line to its last."""
    text = "# Notes\n\n```js\nx\n<<<<<<< HEAD\n```\n=======\n```\n\nMore.\n>>>>>>> side\n"
    assert committed_check(world, plain, {NOTES: text}) == [("E-CHECK-CONFLICT", f"{NOTES}:5:1")]


def test_a_merge_that_conflicts_on_the_line_opening_a_fence_is_refused_by_the_hook(world, tmp_path):
    # refs: AC-317, ADR-26.2.18
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    for branch, language in (("main", "py"), ("side", "ts"), ("main", "js")):
        world.git(repo, "switch", "-q", *(["-c"] if branch == "side" else []), branch)
        write_lf(repo / NOTES, f"# Notes\n\n```{language}\nx = 1\n```\n")
        world.git(repo, "add", NOTES)
        world.git(repo, "commit", "-q", "--no-verify", "-m", language)
    assert git_run(repo, env, "merge", "side").returncode == 1
    world.git(repo, "add", NOTES)
    committed = git_run(repo, env, "commit", "--no-edit")
    assert "<<<<<<<" not in world.git(repo, "show", f"HEAD:{NOTES}"), f"the hook let the markers land:\n{committed.stdout}"
    assert committed.returncode == 1 and "E-CHECK-CONFLICT" in committed.stdout + committed.stderr, committed
