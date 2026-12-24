"""A defect that only the merge of a pull request holds: the head passes, the base passes, and their merge, the commit
GitHub checks out for a pull request, is refused."""

from __future__ import annotations

import pytest
import yaml

from support.world import REPO, write_lf

ENTRY = "# DEC-1 — One\n\n## Kept\n\nThe text of the section.\n\n## Other\n\nAnother text.\n"
CITING = "docs/note.md"


def test_a_section_removed_on_the_base_fails_the_merge_of_a_branch_that_cites_it_and_neither_side(world):
    # refs: AC-113
    remote = world.seeded_remote(extra={"docs/dec/DEC-1.md": ENTRY})
    clone = world.clone(remote, "clone")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.err
    world.git(clone, "checkout", "-q", "-b", "topic")
    write_lf(clone / CITING, "See DEC-1.kept.\n")
    head = world.commit_all(clone, "a note that cites the section")
    world.git(clone, "checkout", "-q", "main")
    write_lf(clone / "docs/dec/DEC-1.md", ENTRY.replace("## Kept\n\nThe text of the section.\n\n", ""))
    base = world.commit_all(clone, "the section is removed")
    world.git(clone, "push", "-q", "origin", "main")

    def judged(commit: str) -> tuple[int, list[tuple[str, str]]]:
        world.git(clone, "checkout", "-q", "--detach", commit)
        result = world.tessr(clone, "check", "--tree", "HEAD", "--fetched", "--json")
        return result.code, [(error["code"], error["location"]) for error in result.json()["errors"]]

    assert (judged(head), judged(base)) == ((0, []), (0, [])), "each side passes alone"
    world.git(clone, "merge", "-q", "--no-ff", "-m", "the merge a pull request is judged on", head)
    code, found = judged(world.git(clone, "rev-parse", "HEAD"))
    assert (code, [location for _, location in found]) == (1, [f"{CITING}:1:5"]), found


@pytest.mark.reads_repository
def test_the_actions_judge_step_judges_the_checked_out_commit_unless_the_workflow_names_another_tree():
    # refs: AC-113
    action = yaml.safe_load((REPO / "action.yml").read_text("utf-8"))
    judge = next(step for step in action["runs"]["steps"] if step["name"] == "judge")
    assert (action["inputs"]["tree"]["default"], judge["env"]["TESSERA_TREE"]) == ("HEAD", "${{ inputs.tree }}")
