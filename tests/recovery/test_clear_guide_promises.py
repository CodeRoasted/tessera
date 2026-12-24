"""What the cases promise of a clone whose colleague cleared Tessera (UC-7.4): until the clear runs there, its hooks
refuse a merge that brings the clear into a branch that still holds `.tessera/`. No criterion states it."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, run_bounded, write_lf


def test_the_hooks_of_another_clone_refuse_a_merge_that_brings_the_clear_into_a_branch_that_holds_the_configuration(
        world):
    """The default branch's pull fast-forwards and runs no hook; the branch's merge is a commit, and is not made."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clearing, colleague = world.clone(remote, "clearing"), world.clone(remote, "colleague")
    assert world.tessr(clearing, "setup", "converge").code == 0
    for argv in (("system", "fetch"), ("setup", "hooks")):
        assert world.tessr(colleague, *argv).code == 0
    world.git(colleague, "checkout", "-q", "-b", "feature")
    write_lf(colleague / "notes.md", "# Notes\n")
    world.commit_all(colleague, "Work of the branch")
    plan = world.tessr(clearing, "setup", "clear", "--plan", "--json").json()
    cleared = world.tessr(clearing, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    assert cleared.code == 0, cleared.out + cleared.err
    world.git(clearing, "commit", "-q", "-m", "Clear Tessera")
    world.git(clearing, "push", "-q", "origin", "main")
    world.git(colleague, "checkout", "-q", "main")
    world.git(colleague, "pull", "-q")
    assert not (colleague / ".tessera/registries.toml").exists(), "the pull took the clear"
    world.git(colleague, "checkout", "-q", "feature")
    tip = world.git(colleague, "rev-parse", "HEAD")
    merge = run_bounded(["git", "merge", "--no-edit", "main"], cwd=colleague, env=world.env, capture_output=True,
                        encoding="utf-8")
    assert merge.returncode != 0 and "error[E-CONFIG-SOURCE]" in merge.stdout + merge.stderr, merge.stdout + merge.stderr
    assert world.git(colleague, "rev-parse", "HEAD") == tip, "the merge was made"
