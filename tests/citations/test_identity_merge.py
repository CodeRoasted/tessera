"""AC-243: a tree judged during a merge gets the verdict of the merge commit it becomes (UG-8.4, UGD-8.3, UG-19.2).
`main` holds SPEC-1 and docs/plan.md citing it (the identity fixture); a branch forked from `main` adds, in the
registry file DEC-3, a line citing SPEC-1.4.1; `main` moves; `git merge --no-commit` stops on a conflict in
docs/plan.md, which is resolved and staged. The staged check, the pre-commit hook and the working-tree check are then
compared with the check of the committed merge: exit code, and citation by citation the code and the address."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from support.check import shim
from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, commit, fixture, write
from support.world import git_shell, run_bounded

SIDE_LINE = "See SPEC-1.4.1 on the side."
"""The citing line a merged branch adds to DEC-3."""
DIAGNOSTIC = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: ([^:\n]+:\d+:\d+): ")
"""A diagnostic of a citation, as `tessr check` prints it: its code and its address in the tree."""


def verdict(result) -> tuple[int, list[tuple[str, str]]]:
    """A check's exit code and, citation by citation, its codes and addresses."""
    return result.code, sorted(match.groups() for line in result.err.splitlines()
                               if (match := DIAGNOSTIC.match(line)) is not None)


def run_hook(repo: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    return run_bounded([git_shell("sh"), str(repo / ".git/hooks/pre-commit")], cwd=repo, env=env,
                       capture_output=True, encoding="utf-8")


def plan_with(first: str, third: str = "See SPEC-1.4.1 for naming.") -> str:
    """docs/plan.md with its first line `# <first>` and its third line `third`: two sides changing the first line
    conflict there."""
    return PLAN.replace("# Plan", f"# {first}").replace("See SPEC-1.4.1 for naming.", third)


def branch(world, repo: Path, name: str, files: dict[str, str]) -> None:
    """A branch `name` forked from `main`'s tip, one commit writing `files`; `main` checked out again."""
    world.git(repo, "checkout", "-q", "-b", name, "main")
    commit(world, repo, files, f"{name} works")
    world.git(repo, "checkout", "-q", "main")


def judged_as_its_commit(world, repo: Path, tmp_path: Path, merge: list[str], resolved: dict[str, str],
                         merging: bool = True) -> tuple[int, list[tuple[str, str]]]:
    """`git merge --no-commit <merge>` stopped (on a conflict, or before committing), `resolved` written and staged:
    the staged check, the pre-commit hook and the working-tree check each give the verdict the committed result
    gets. That verdict."""
    heads = [word for word in merge if not word.startswith("-")]
    world.git(repo, "merge", "-q", *merge, check=False)
    merge_head = repo / ".git/MERGE_HEAD"
    assert merge_head.exists() is merging, f"git merge {' '.join(merge)} {'wrote no' if merging else 'wrote a'} MERGE_HEAD"
    if merging:
        assert len(merge_head.read_text("ascii").split()) == len(heads), merge_head.read_text("ascii")
    write(repo, resolved)
    world.git(repo, "add", "-A")
    assert world.git(repo, "diff", "--name-only") == "", "something is left unstaged"
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert "E-ENGINE-INTERNAL" not in staged.err, staged.err
    worktree = world.tessr(repo, "check", "--tree", "worktree")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    hooked = run_hook(repo, env)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the resolution, committed")
    if merging:
        parents = world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
        assert len(parents) == 1 + len(heads), f"the commit is not the merge it was to become: {parents}"
    committed = world.tessr(repo, "check", "--tree", "HEAD")
    assert verdict(staged) == verdict(committed), (
        f"the staged tree's verdict is not its commit's:\nstaged: {staged.err}\ncommitted: {committed.err}")
    assert verdict(worktree) == verdict(staged), (
        f"the working tree, nothing unstaged, is not judged as the staged tree:\nworktree: {worktree.err}\n"
        f"staged: {staged.err}")
    assert hooked.returncode == staged.code, (
        f"the pre-commit hook exited {hooked.returncode}, the staged check {staged.code}:\n{hooked.stdout}"
        f"{hooked.stderr}")
    return verdict(committed)


@pytest.mark.parametrize("retitled", [False, True], ids=("a-cited-section-unchanged", "b-cited-section-retitled"))
def test_ac243_a_b_a_merged_branchs_citing_line_means_its_title_at_the_branchs_commit(world, tmp_path, retitled):
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n", "docs/plan.md": plan_with("Side")})
    commit(world, repo, {"docs/plan.md": plan_with("Main"), **({"docs/spec/SPEC-1.md": RETITLED} if retitled else {})},
           "main moves")
    found = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", "side"],
                                 {"docs/plan.md": plan_with("Merged")})
    if retitled:
        assert found == (1, [("E-CITE-IDENTITY", "docs/dec/DEC-3.md:16:5"), ("E-CITE-IDENTITY", "docs/plan.md:3:5")]), \
            "the branch's line means SPEC-1.4.1's title at the branch's commit, retitled on main since"
    else:
        assert found == (0, []), found


def test_ac243_c_a_line_main_changed_kept_as_the_branch_holds_it_keeps_its_commit_before_the_fork(world, tmp_path):
    """The resolution keeps plan.md's third line as the branch holds it, unchanged since the fork, which `main`
    changed after it: the range call stops at a commit of `HEAD`'s history reached through `MERGE_HEAD` and falls
    back to the blame with no revision, which gives the commit the committed merge's full blame gives (UG-19.2)."""
    repo = fixture(world)
    introduced = world.git(repo, "rev-parse", "HEAD")
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n", "docs/plan.md": plan_with("Side")})
    commit(world, repo, {"docs/plan.md": plan_with("Main", "See SPEC-1.4.1 for names."),
                         "docs/spec/SPEC-1.md": RETITLED}, "main moves and rewords the line")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "side", check=False)
    write(repo, {"docs/plan.md": plan_with("Merged")})
    world.git(repo, "add", "-A")
    staged_blame = run_bounded(["git", "blame", "--porcelain", "-L", "3,3", "--contents", "-", "--", "docs/plan.md"],
                               cwd=repo, env=world.env, input=(repo / "docs/plan.md").read_bytes(),
                               capture_output=True, check=True).stdout.split()[0].decode("ascii")
    world.git(repo, "merge", "--abort")
    found = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", "side"],
                                 {"docs/plan.md": plan_with("Merged")})
    committed_blame = world.git(repo, "blame", "--porcelain", "-L", "3,3", "HEAD", "--", "docs/plan.md").split()[0]
    assert staged_blame == committed_blame == introduced, (
        f"the line kept from the fork: staged blame {staged_blame}, committed merge's blame {committed_blame}, "
        f"introduced at {introduced}")
    assert found == (1, [("E-CITE-IDENTITY", "docs/dec/DEC-3.md:16:5"), ("E-CITE-IDENTITY", "docs/plan.md:3:5")]), \
        "the kept line means SPEC-1.4.1's title at its commit before the fork"


def test_ac243_d_an_octopus_merge_judges_each_branchs_line_at_its_own_commit(world, tmp_path):
    """Two branches, each adding a citing line; `MERGE_HEAD` names both. An octopus merge stops for no conflict (git
    refuses one it cannot resolve), so it stops before committing, `--no-commit`; SPEC-1.4.1 is retitled on `main`."""
    repo = fixture(world)
    branch(world, repo, "first", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n"})
    branch(world, repo, "second", {"docs/spec/SPEC-1.md": f"{SPEC_DOC}\nSee SPEC-1.4.1 from its own end.\n"})
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "main retitles 4.1")
    found = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", "first", "second"], {})
    assert found == (1, [("E-CITE-IDENTITY", "docs/dec/DEC-3.md:16:5"), ("E-CITE-IDENTITY", "docs/plan.md:3:5"),
                         ("E-CITE-IDENTITY", f"docs/spec/SPEC-1.md:{SPEC_DOC.count(chr(10)) + 2}:5")]), found


def test_ac243_a_squash_merge_writes_no_merge_head_and_its_lines_are_the_judged_trees(world, tmp_path):
    """A squash merge makes a commit of one parent: the branch's lines are uncommitted and mean what their address
    holds in the judged tree, as they will at that commit (UG-8.4)."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n", "docs/plan.md": plan_with("Side")})
    commit(world, repo, {"docs/plan.md": plan_with("Main"), "docs/spec/SPEC-1.md": RETITLED}, "main moves")
    found = judged_as_its_commit(world, repo, tmp_path, ["--squash", "side"], {"docs/plan.md": plan_with("Merged")},
                                 merging=False)
    assert found == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")]), \
        "the squashed line resolves at the commit that introduces it; the plan's line keeps its refusal"
