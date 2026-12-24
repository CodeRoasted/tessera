"""The first `tessr setup agents` of a project that already holds an `llms.txt` of its own, with no block of Tessera's.
A set-up that breaks ends in `pytest.fail` (`support.premises`), so it never reads as the failure expected."""

from __future__ import annotations

import pytest

from support.premises import premises
from support.world import local_repo_with, write_lf

OWN = "# My project\n\nMy own text for models.\n"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a project's own llms.txt counts as a file Tessera manages, so the first setup is taken for a later one and writes "
    "no AGENTS.md, no skill and no plugin, though its output says to load the plugin"))
@pytest.mark.parametrize("answer", ["--leave", "--edit"])
def test_a_first_setup_writes_the_agents_files_beside_the_projects_own_llms_txt(world, answer):
    with premises():
        repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, adopt=("docs/dec",))
        write_lf(repo / "llms.txt", OWN)
        world.commit_all(repo, "the project's own llms.txt")
        done = world.tessr(repo, "setup", "agents", answer, "llms.txt")
        assert done.code == 0 and OWN.strip() in (repo / "llms.txt").read_text("utf-8"), done.err
    missing = [path for path in ("AGENTS.md", ".claude/skills/tessera/SKILL.md",
                                 ".claude/plugins/tessera/.claude-plugin/plugin.json") if not (repo / path).is_file()]
    assert not missing, f"exit 0, and it wrote none of {missing}: {done.out}"
