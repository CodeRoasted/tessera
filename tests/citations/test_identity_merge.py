"""AC-243: a tree judged during a merge gets the verdict of the merge commit it becomes (UGD-8.3).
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


def judged_as_its_commit(world, repo: Path, tmp_path: Path, merge: list[str], resolved: dict[str, str]
                         ) -> tuple[int, list[tuple[str, str]]]:
    """`git merge --no-commit <merge>` stopped (on a conflict, or before committing), `resolved` written and staged:
    the staged check, the pre-commit hook and the working-tree check each give the verdict the committed result
    gets. That verdict."""
    heads = [word for word in merge if not word.startswith("-")]
    world.git(repo, "merge", "-q", *merge, check=False)
    merge_head = repo / ".git/MERGE_HEAD"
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
    back to the blame with no revision, which gives the commit the committed merge's full blame gives."""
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


def squash_judged(world, repo: Path, tmp_path: Path, heads: list[str], resolved: dict[str, str]
                  ) -> tuple[int, list[tuple[str, str]]]:
    """`git merge --squash <heads>`, `resolved` written and staged: the verdict of the staged check, whose exit code the
    commit hook gives too."""
    world.git(repo, "merge", "-q", "--squash", *heads, check=False)
    assert not (repo / ".git/MERGE_HEAD").exists(), "a squash writes no MERGE_HEAD"
    write(repo, resolved)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert world.tessr(repo, "setup", "hooks").code == 0
    hooked = run_hook(repo, {**world.env, **shim(tmp_path)})
    assert hooked.returncode == staged.code, f"the hook: {hooked.stdout}{hooked.stderr}\nstaged: {staged.err}"
    return verdict(staged)


@pytest.mark.parametrize("case", ["a", "b", "d"])
def test_a_squash_gets_the_verdict_of_the_merge_of_the_same_branches(world, tmp_path, case):
    # refs: AC-243, AC-draft-0b0003-3
    repo = fixture(world)
    if case == "d":
        heads, resolved = ["first", "second"], {}
        branch(world, repo, "first", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n"})
        branch(world, repo, "second", {"docs/spec/SPEC-1.md": f"{SPEC_DOC}\nSee SPEC-1.4.1 from its own end.\n"})
        commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "main retitles 4.1")
    else:
        heads, resolved = ["side"], {"docs/plan.md": plan_with("Merged")}
        branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n",
                                     "docs/plan.md": plan_with("Side")})
        commit(world, repo, {"docs/plan.md": plan_with("Main"),
                             **({"docs/spec/SPEC-1.md": RETITLED} if case == "b" else {})}, "main moves")
    main = world.git(repo, "rev-parse", "HEAD")
    merged = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", *heads], resolved)
    assert merged[0] == (0 if case == "a" else 1), merged
    world.git(repo, "reset", "-q", "--hard", main)
    assert squash_judged(world, repo, tmp_path, heads, resolved) == merged


def test_a_line_put_back_by_the_author_of_a_squash_is_his_writing(world, tmp_path):
    # refs: AC-243
    """Case (c): `main` reworded the plan's line and the resolution puts the branch's back, older than the fork. The
    merge refuses it; in the squash it is written now, and the branch's own line alone is refused."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n", "docs/plan.md": plan_with("Side")})
    commit(world, repo, {"docs/plan.md": plan_with("Main", "See SPEC-1.4.1 for names."),
                         "docs/spec/SPEC-1.md": RETITLED}, "main moves and rewords the line")
    assert squash_judged(world, repo, tmp_path, ["side"], {"docs/plan.md": plan_with("Merged")}) == (
        1, [("E-CITE-IDENTITY", "docs/dec/DEC-3.md:16:5")])


def test_a_branch_merging_main_in_lands_over_the_newest_main_commit_its_merge_holds(world, tmp_path):
    """ADR-6.2's landing step during a merge: a branch forked from `main` edits DEC-3; `main` then edits the same line,
    adds a line citing SPEC-1.4.1 to DEC-3 and changes SPEC-1's intro; the branch merges `main` in, the conflict in
    DEC-3 resolved by hand. The merge commit holds `main`'s tip, so B, where the branch's landing step starts, is
    that tip and not the fork point; `main`'s citing line, an ancestor of `MERGE_HEAD` alone, is no engine error, and
    the staged tree, the hook and the working tree get the committed merge's verdict."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "feature", "main")
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC.replace("Some context.", "Feature context.")}, "feature works")
    world.git(repo, "checkout", "-q", "main")
    tip = commit(world, repo, {"docs/dec/DEC-3.md": f"{DEC_DOC.replace('Some context.', 'Main context.')}\n{SIDE_LINE}\n",
                               "docs/spec/SPEC-1.md": SPEC_DOC.replace("Intro.", "An intro.")}, "main moves")
    world.git(repo, "checkout", "-q", "feature")
    found = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", "main"],
                                 {"docs/dec/DEC-3.md": f"{DEC_DOC.replace('Some context.', 'Merged context.')}\n"
                                                       f"{SIDE_LINE}\n"})
    assert found == (0, []), found
    assert world.git(repo, "rev-parse", "HEAD^2") == tip, "the merge's second parent is not main's tip"
    after = world.tessr(repo, "check")
    assert after.code == 0, f"the working tree over the committed merge, on the branch:\n{after.out}{after.err}"


def test_a_branch_merging_main_in_is_told_to_sync_only_for_what_main_does_not_hold(world):
    """A branch renames SPEC-1.4.1 in place, a step its walk follows; `main` then edits that section's body; the branch
    merges `main` in. The merge commit holds `main`'s tip, so B is that tip and the landing step is the rename alone,
    followed as the branch's walk follows it: no landing notice. From the fork point, the landing step would be the
    rename and `main`'s edit in one step, a break the pull request's merge commit never meets, and its `tessr sync`
    would write a line for it (ADR-6.2)."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "feature", "main")
    renamed = SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Register form")
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed}, "rename 4.1 in place")
    world.git(repo, "checkout", "-q", "main")
    clause = ("It has two lines.", "It has two lines, and a clause.")
    tip = commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace(*clause)}, "edit 4.1")
    world.git(repo, "checkout", "-q", "feature")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "main")
    assert (repo / ".git/MERGE_HEAD").read_text("ascii").split() == [tip], "git merge --no-commit main stopped short"
    assert (repo / "docs/spec/SPEC-1.md").read_text("utf-8") == renamed.replace(*clause), "the merge is not clean"
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0 and "notice[move]" not in staged.out, f"exit {staged.code}\n{staged.out}{staged.err}"


def test_a_branch_merging_another_branch_lands_that_branchs_commits_at_its_merge(world, tmp_path):
    """A branch forked from `main` merges `side`, another branch forked from `main` that adds a line citing SPEC-1.4.1
    to DEC-3 and changes SPEC-1's intro: `side`'s commits, ancestors of `MERGE_HEAD` alone and of no commit of `main`,
    enter the landing step at the judged tree as they enter the branch's own walk, no engine error (ADR-6.2), and the
    staged tree, the hook and the working tree get the committed merge's verdict."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n",
                                 "docs/spec/SPEC-1.md": SPEC_DOC.replace("Intro.", "An intro.")})
    world.git(repo, "checkout", "-q", "-b", "feature", "main")
    commit(world, repo, {"docs/plan.md": plan_with("Feature")}, "feature works")
    found = judged_as_its_commit(world, repo, tmp_path, ["--no-ff", "--no-commit", "side"], {})
    assert found == (0, []), found


CI_REFUSES = "tessr: CI will refuse this merge commit; undo or repair it before you push"
UNDO_NEXT = "next: undo the merge: git reset --merge ORIG_HEAD; or repair the finding and commit the repair"
"""The two lines the `post-merge` hook prints after the findings of a merge commit CI will refuse (ADR-26.2.18)."""


def merged_cleanly(world, repo: Path, tmp_path: Path, *merge: str) -> tuple[subprocess.CompletedProcess, list[str]]:
    """`git merge --no-edit <merge>` through the three hooks `tessr setup hooks` writes, `tessr` on the hooks' PATH:
    git's answer and every line it and the hooks printed, standard output then standard error, git sending a hook's
    output to its standard error."""
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    merged = run_bounded(["git", "merge", "--no-edit", *merge], cwd=repo, env=env, capture_output=True,
                         encoding="utf-8")
    return merged, (merged.stdout + merged.stderr).splitlines()


def said(lines: list[str]) -> list[tuple[str, str]]:
    """The codes and addresses of the diagnostics among `lines`, as `verdict` reads them."""
    return sorted(match.groups() for line in lines if (match := DIAGNOSTIC.match(line)) is not None)


def test_ac243_a_clean_merge_is_made_and_the_post_merge_hook_gives_ci_s_verdict_and_how_to_undo_it(world, tmp_path):
    """Case (b), the merge completing with no conflict: the `pre-merge-commit` hook gives no verdict of a section's
    identity, so the merge is made; the `post-merge` hook prints what `tessr check --tree HEAD` gives, Citation by
    Citation, then CI's line and the undo; `git reset --merge ORIG_HEAD` restores `main`'s commit."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n"})
    before = commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "main retitles 4.1")
    merged, lines = merged_cleanly(world, repo, tmp_path, "--no-ff", "side")
    assert merged.returncode == 0, "\n".join(lines)
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "no merge commit"
    committed = world.tessr(repo, "check", "--tree", "HEAD")
    assert ("E-CITE-IDENTITY", "docs/dec/DEC-3.md:16:5") in verdict(committed)[1], committed.err
    assert said(lines) == verdict(committed)[1], (
        f"the post-merge hook is not CI's verdict:\nhook: {lines}\ncommitted: {committed.err}")
    assert lines[-2:] == [CI_REFUSES, UNDO_NEXT], "\n".join(lines)
    world.git(repo, "reset", "-q", "--merge", "ORIG_HEAD")
    assert world.git(repo, "rev-parse", "HEAD") == before, "git reset --merge ORIG_HEAD did not restore main's commit"


def test_ac243_a_clean_merge_citing_a_section_no_node_holds_is_made_and_named_by_ci_s_code(world, tmp_path):
    """A branch adds a line citing a section no node of the merged tree holds: every history refuses it, and the
    `pre-merge-commit` hook, which reads no history, gives it no verdict, so the merge is made; the `post-merge` hook
    names it with the code `tessr check --tree HEAD` gives at that line."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\nSee SPEC-1.9.9 on the side.\n"})
    commit(world, repo, {"docs/plan.md": plan_with("Main")}, "main moves")
    merged, lines = merged_cleanly(world, repo, tmp_path, "--no-ff", "side")
    assert merged.returncode == 0, "\n".join(lines)
    committed = world.tessr(repo, "check", "--tree", "HEAD")
    at_line = [found for found in verdict(committed)[1] if found[1] == "docs/dec/DEC-3.md:16:5"]
    assert committed.code != 0 and at_line, committed.err
    assert said(lines) == verdict(committed)[1], (
        f"the post-merge hook is not CI's verdict:\nhook: {lines}\ncommitted: {committed.err}")
    assert lines[-2:] == [CI_REFUSES, UNDO_NEXT], "\n".join(lines)


def test_ac243_a_clean_merge_of_case_a_and_a_fast_forward_print_nothing_from_the_post_merge_hook(world, tmp_path):
    """Case (a), made the same way: the merge commit holds no finding, and the `post-merge` hook prints nothing. A
    fast-forward makes no merge commit: the hook runs and prints nothing, a finding in the tree it reaches included,
    and so does a fast-forward to a merge commit made elsewhere, whose first parent is not `ORIG_HEAD`."""
    repo = fixture(world)
    branch(world, repo, "side", {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\n"})
    commit(world, repo, {"docs/plan.md": plan_with("Main")}, "main moves")
    merged, lines = merged_cleanly(world, repo, tmp_path, "--no-ff", "side")
    assert merged.returncode == 0 and not [line for line in lines if line.startswith(("tessr", "next:"))], \
        "\n".join(lines)
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0
    world.git(repo, "checkout", "-q", "-b", "ahead", "main")
    write(repo, {"docs/dec/DEC-3.md": f"{DEC_DOC}\n{SIDE_LINE}\nSee SPEC-1.9.9 too.\n"})
    world.git(repo, "commit", "-q", "--no-verify", "-am", "ahead cites a section no node holds")
    world.git(repo, "checkout", "-q", "-b", "aside", "main")
    write(repo, {"docs/plan.md": plan_with("Aside")})
    world.git(repo, "commit", "-q", "--no-verify", "-am", "aside retitles the plan")
    world.git(repo, "checkout", "-q", "ahead")
    world.git(repo, "merge", "-q", "--no-ff", "--no-edit", "--no-verify", "aside")
    world.git(repo, "checkout", "-q", "main")
    forward, lines = merged_cleanly(world, repo, tmp_path, "--ff-only", "ahead")
    assert forward.returncode == 0 and not [line for line in lines if line.startswith(("tessr", "next:"))], \
        "\n".join(lines)
    assert world.tessr(repo, "check", "--tree", "HEAD").code != 0, "the fast-forward reached no finding"
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "not a merge commit"
    assert world.git(repo, "rev-parse", "HEAD^1") != world.git(repo, "rev-parse", "ORIG_HEAD"), "ORIG_HEAD is its parent"


def test_ac243_the_merge_hook_runs_no_landing_step_that_would_read_the_merge_as_a_squash(world, tmp_path):
    """The fixture of the branch told to sync only for what `main` does not hold, merged through the hooks: git runs
    `pre-merge-commit` before it writes `MERGE_HEAD`, so a landing step there would start at the fork point and name a
    line for the rename and `main`'s edit in one step. The hook runs none, and the merge prints no landing notice."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "feature", "main")
    renamed = SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Register form")
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed}, "rename 4.1 in place")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("It has two lines.", "It has two lines, and a clause.")},
           "edit 4.1")
    world.git(repo, "checkout", "-q", "feature")
    merged, lines = merged_cleanly(world, repo, tmp_path, "--no-ff", "main")
    assert merged.returncode == 0, "\n".join(lines)
    assert not [line for line in lines if "notice[move]" in line], "\n".join(lines)
