"""The unified diff `tessr fix --plan` prints for a file whose last line, rewritten, has no final newline: `git apply`
applies it (ADR-8.2)."""

from __future__ import annotations

from support.landed import FILES, ONE, land, landed_repo
from support.world import run_bounded, write_lf


def test_git_applies_the_planned_diff_of_a_last_line_with_no_final_newline(world):
    # refs: ADR-8.2, AC-289
    repo = landed_repo(world)
    land(world, repo, {"a.md": "See DEC-1.2, with no final newline", "b.md": "See DEC-1.2.\n"})
    write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 3. Second"))
    diff = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["diff"]
    assert "a/a.md" in diff and "a/b.md" in diff, diff
    applied = run_bounded(["git", "apply"], cwd=repo, env=world.env, input=diff.encode(), capture_output=True)
    assert applied.returncode == 0, f"git apply refuses the plan: {applied.stderr.decode()}\n{diff}"
    assert (repo / "a.md").read_bytes() == b"See DEC-1.3, with no final newline"
    assert (repo / "b.md").read_bytes() == b"See DEC-1.3.\n"
