"""A new file at the path of a drafted adoption that a validation has granted."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

MOVES = ".tessera/moves"


def test_a_draft_line_already_granted_never_covers_another_file_put_at_its_path(world):
    """A merge brings back the line of a drafted adoption that a validation granted. The adopted file has moved since,
    and a new file stands at its old path: no line drafts that one, so the hook refuses it as unregistered."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, adopt=("docs/dec",))
    world.git(repo, "checkout", "-q", "-b", "work")
    assert world.tessr(repo, "draft", "start").code == 0
    write_lf(repo / "docs/dec/plan.md", "# Plan\n\nThe first plan, whole.\n")
    assert world.tessr(repo, "adopt", "docs/dec/plan.md").code == 0
    world.commit_all(repo, "a drafted adoption")
    [line] = [line for line in (repo / MOVES).read_text("utf-8").splitlines() if line.startswith("draft\t")]
    stopped = world.tessr(repo, "draft", "stop", "--json")
    assert stopped.code == 0, stopped.out + stopped.err
    world.commit_all(repo, "granted")
    world.git(repo, "mv", "docs/dec/plan.md", "docs/dec/first-plan.md")
    write_lf(repo / "docs/dec/first-plan.md", "# First plan\n\nWritten again from nothing.\n")
    relinked = world.tessr(repo, "relink", "--now", "DEC-2", "docs/dec/first-plan.md")
    assert relinked.code == 0, relinked.out + relinked.err
    write_lf(repo / MOVES, line + "\n")
    world.commit_all(repo, "the plan renamed, its line merged back")
    write_lf(repo / "docs/dec/plan.md", "# Another plan\n\nNothing of the first.\n")
    world.git(repo, "add", "docs/dec/plan.md")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [(error["code"], error["location"]) for error in judged.json()["errors"]] == [
        ("E-ENTRY-UNREGISTERED", "docs/dec/plan.md")], judged.out
