"""The fourth hook in each clone it is written in (ADR-26.2.18, AC-320, AC-303, AC-463): beside a project's own, under
husky 9, beside the pre-commit framework's, in a clone whose hooks an earlier build wrote, in a linked worktree and in a
tree that drafts. What it prints there is what git prints at the end of a rebase. The four hooks written and kept as
bytes: test_cli_merge_hook.py."""

from __future__ import annotations

import re

import pytest

from support.managers import HUSKY_H, HUSKY_WRAPPER, PRE_COMMIT_FRAMEWORK
from support.rewritten import CITING, DEC_1, HOOKS, NOTES, SETTLE, SHIFTED, anchor, desk, either, forked, moved
from support.terminal import POSIX_ONLY, run
from support.world import write_lf

POST_REWRITE = ".git/hooks/post-rewrite"
ABSENT = ["tessr: notice[hook]: this clone has no post-rewrite hook: what a rebase moves is not checked",
          "  next: tessr setup hooks"]


def told(old: str) -> list[str]:
    return [moved("rebase", old), either(old), anchor(), f"tessr: the rebase is made, and {SETTLE}"]


def own(here, text: str) -> None:
    write_lf(here.repo / POST_REWRITE, text)
    (here.repo / POST_REWRITE).chmod(0o755)


def notices(here) -> list[str]:
    """The notices of `tessr setup hooks` at a hook it did not write, each with its `next:`."""
    done = here.tessr("setup", "hooks")
    assert (done.code, done.err) == (0, ""), done.out + done.err
    lines = done.out.splitlines()
    return [line for at, line in enumerate(lines) if "notice[hook]" in line or at and "notice[hook]" in lines[at - 1]]


def test_the_hook_with_no_tessr_on_its_path_says_that_what_moved_is_not_checked(world):
    # refs: AC-463, ADR-26.2.18
    here, old = forked(world)
    here.env["PATH"] = "/usr/bin:/bin"
    assert here.said("rebase", "main") == [
        "tessr: error[E-HOOK-TESSR]: post-rewrite: this hook runs tessr, which is not on the PATH git gave it, so what a "
        "rebase or an amend moved is not checked; expected tessr on PATH, or no Tessera hook in this clone, found the hook "
        "and no tessr.", "  next: uv tool install tessr"]
    assert here.at() != old, "the rebase is made"


# -- a project's own hook ------------------------------------------------------------------------------------------------------

def test_a_hook_of_the_projects_own_is_kept_and_named(world):
    # refs: AC-320, ADR-26.2.18
    here, old = forked(world)
    script = "#!/bin/sh\n# the team's\necho rewritten\n"
    own(here, script)
    assert notices(here) == [
        f"tessr: notice[hook]: {POST_REWRITE}: a post-rewrite hook Tessera did not write, and tessr cannot see whether it "
        "runs tessr system post-rewrite $1: rebases are checked here only if it does",
        "  next: make this line the first command of that hook, or add it to the configuration of the tool that runs it: "
        '"tessr system post-rewrite $1 || exit $?"']
    assert (here.repo / POST_REWRITE).read_text("utf-8") == script
    assert here.said("rebase", "main") == [], "and nothing is checked there"


@pytest.mark.parametrize("word", ["$1", '"$1"'])
def test_the_gate_line_first_in_a_projects_own_hook_is_recognised_and_speaks(world, word):
    # refs: AC-320, ADR-26.2.18
    here, old = forked(world)
    own(here, f"#!/bin/sh\n# the team's\ntessr system post-rewrite {word} || exit $?\necho rewritten\n")
    assert notices(here) == []
    assert f"unchanged {POST_REWRITE}" in here.tessr("setup", "hooks").out.splitlines()
    assert here.said("rebase", "main") == told(old)


def test_the_gate_line_without_gits_word_is_no_gate(world):
    # refs: AC-320, ADR-26.2.18
    here = desk(world)
    own(here, "#!/bin/sh\ntessr system post-rewrite || exit $?\n")
    said = notices(here)
    assert len(said) == 2 and POST_REWRITE in said[0] and '"tessr system post-rewrite $1 || exit $?"' in said[1], said


def test_under_husky_9_the_line_in_its_script_speaks(world):
    # refs: AC-320, UGD-7
    here, old = forked(world)
    wrappers = here.repo / ".husky/_"
    wrappers.mkdir(parents=True)
    write_lf(wrappers / "h", HUSKY_H)
    for hook in HOOKS:
        write_lf(wrappers / hook, HUSKY_WRAPPER)
        (wrappers / hook).chmod(0o755)
    here.must("config", "core.hooksPath", ".husky/_")
    write_lf(here.repo / ".husky/post-rewrite", "tessr system post-rewrite $1\n")
    said = notices(here)
    assert any(line.startswith("tessr: notice[hook]: .husky/_/post-rewrite: a post-rewrite hook Tessera did not write") for
               line in said), said
    assert (wrappers / "post-rewrite").read_text("utf-8") == HUSKY_WRAPPER
    assert here.said("rebase", "main") == told(old)


def test_beside_the_pre_commit_frameworks_hook_setup_writes_the_one_it_has_no_stage_for(world):
    # refs: ADR-26.2.18, UGD-7
    here, old = forked(world)
    for hook in HOOKS:
        (here.repo / ".git/hooks" / hook).unlink(missing_ok=True)
    write_lf(here.repo / ".git/hooks/pre-commit", PRE_COMMIT_FRAMEWORK)
    assert not any(line in _plain(here.tessr("check").err) for line in ABSENT), "the notice is for the hooks an earlier build wrote"
    assert len(notices(here)) == 2 and (here.repo / ".git/hooks/pre-commit").read_text("utf-8") == PRE_COMMIT_FRAMEWORK
    assert here.said("rebase", "main") == told(old)


# -- written, and removed --------------------------------------------------------------------------------------------------------

@POSIX_ONLY
def test_a_clone_with_the_three_older_hooks_is_told_until_setup_writes_the_fourth(world):
    # refs: AC-320, AC-303, ADR-26.2.18
    here, old = forked(world)
    (here.repo / POST_REWRITE).unlink(missing_ok=True)
    assert here.said("rebase", "main") == [], "the clone of an earlier build hears nothing"
    for argv in (("status",), ("check",)):
        printed = run(world, here.repo, *argv).err.decode("utf-8")
        assert [line for line in _plain(printed) if line][-2:] == ABSENT, printed
    assert not any(line in _plain(here.tessr("check").err) for line in ABSENT), "a read says nothing in a pipe"
    fixed = here.tessr("fix", "--was", old)
    assert fixed.err.splitlines()[-2:] == ABSENT, fixed.out + fixed.err
    written = here.tessr("setup", "hooks")
    assert written.out.splitlines()[:4] == [*(f"unchanged .git/hooks/{hook}" for hook in HOOKS[:3]), f"wrote {POST_REWRITE}"]
    for argv in (("status",), ("check",)):
        assert "notice[hook]" not in run(world, here.repo, *argv).err.decode("utf-8")


def _plain(text: str) -> list[str]:
    return re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines()


def test_the_plan_to_clear_lists_it_and_the_guides_line_removes_the_four(world):
    # refs: AC-320, ADR-13.2, UG-7
    here = desk(world)
    plan = here.tessr("setup", "clear", "--plan").out
    assert [line for line in plan.splitlines() if line.startswith("delete ") and POST_REWRITE in line], plan
    removed = here.sh('cd "$(git rev-parse --git-path hooks)" && rm -f pre-commit pre-merge-commit post-merge post-rewrite')
    assert removed.returncode == 0 and not any((here.repo / ".git/hooks" / hook).exists() for hook in HOOKS)


# -- each kind of clone ----------------------------------------------------------------------------------------------------------

def test_a_rebase_in_a_linked_worktree_speaks_and_its_command_repairs_there(world):
    # refs: AC-draft-0b0003-2, AC-draft-0b0003-1
    here, old = forked(world)
    here.must("switch", "-q", "main")
    beside = here.repo.parent / "beside"
    here.must("worktree", "add", "-q", str(beside), "topic")
    world.clones.append(beside)
    here.repo = beside
    assert here.said("rebase", "main") == told(old)
    done = here.sh(f"tessr fix --was {old[:12]}")
    assert done.returncode == 0 and here.read() == "Alpha is DEC-1.2.\n", done.stdout + done.stderr


def test_a_rebase_in_a_tree_that_drafts_speaks_and_a_citation_of_a_draft_keeps_its_verdict(world):
    # refs: AC-draft-0b0003-2, ADR-6.2
    here = desk(world)
    here.must("switch", "-q", "-c", "topic")
    for argv in (("draft", "start"), ("mint", "dec", "Later")):
        done = here.tessr(*argv)
        assert done.code == 0, done.out + done.err
    drafted = done.out.split("\t")[0]
    assert drafted.startswith("DEC-draft-"), done.out
    old = here.commit({NOTES: CITING, "own.md": f"Its own is {drafted}.\n"})
    here.land({DEC_1: SHIFTED})
    assert here.said("rebase", "main") == told(old)
