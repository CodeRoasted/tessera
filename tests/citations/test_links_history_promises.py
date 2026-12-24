"""A history file is a record: its dead link is no finding, where the same link in any other file is one."""

from __future__ import annotations

from support.world import EXAMPLE_REGISTRIES, local_repo_with

DEAD = "# Text\n\n[gone](docs/gone.md)\n"


def test_a_dead_link_in_a_history_file_is_no_finding_and_the_same_one_elsewhere_is(world):
    # refs: AC-160
    repo = local_repo_with(world, {"CHANGELOG.md": DEAD, "README.md": DEAD},
                           EXAMPLE_REGISTRIES + '\n[citations]\nhistory = ["CHANGELOG.md"]\n', name="history")
    for tree in ("worktree", "default"):
        judged = world.tessr(repo, "check", "--tree", tree, "--json")
        assert (judged.code, [(error["code"], error["location"]) for error in judged.json()["errors"]]) == (
            1, [("E-LINK-TARGET", "README.md:3:1")]), (tree, judged.out)
