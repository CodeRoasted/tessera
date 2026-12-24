"""What the User guide and the cases promise of the state a working tree keeps to itself (`$GIT_DIR/tessera/`): each
linked worktree of one clone has a clone id of its own, so its drafts never collide with another's (UC-4.18, UG-10.5),
and a switch of its own for the MCP door (UC-5.9, UG-6.5). No criterion states either."""

from __future__ import annotations

from pathlib import Path

from support.world import FORMS_REGISTRIES


def clone_and_worktree(world) -> tuple[Path, Path]:
    """A clone, its ledgers converged, and a linked worktree of it on the branch `side`."""
    clone = world.clone(world.seeded_remote(FORMS_REGISTRIES), "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", "-b", "side", str(linked))
    world.clones.append(linked)
    return clone, linked


def test_two_worktrees_of_one_clone_never_draft_one_provisional_id_twice(world):
    """Each worktree's first draft, and each one's second: four ids, all different, so no Citation of one worktree's
    draft reads as the other's once both branches meet. Their numbers, taken on the remote, differ too."""
    clone, linked = clone_and_worktree(world)
    drafted = [world.tessr(tree, "mint", "dec", f"Draft {k}", "--provisional", "--json").json()["id"]
               for k in (1, 2) for tree in (clone, linked)]
    assert len(set(drafted)) == 4, f"two worktrees drafted one id: {drafted}"
    minted = [world.tessr(tree, "mint", "dec", "Numbered", "--json").json()["id"] for tree in (clone, linked)]
    assert minted == ["DEC-1", "DEC-2"], minted


def test_closing_the_mcp_door_in_one_worktree_leaves_the_door_of_another_as_it_was(world):
    """The clone's door closes first, while the linked worktree has no switch of its own to read. Read by an engine
    started since, too: an engine holds the switch it read when it started."""
    clone, linked = clone_and_worktree(world)

    def doors() -> tuple[str, str]:
        for tree in (clone, linked):
            assert world.tessr(tree, "system", "engine", "stop").code == 0
        return tuple(world.tessr(tree, "system", "mcp", "status").out.strip() for tree in (clone, linked))

    assert doors() == ("open", "open")
    assert world.tessr(clone, "system", "mcp", "close").code == 0
    assert doors() == ("closed", "open"), "closing the clone's door reached the linked worktree's, or not its own"
    assert world.tessr(linked, "system", "mcp", "close").code == 0
    assert world.tessr(clone, "system", "mcp", "open").code == 0
    assert doors() == ("open", "closed"), "one of the two switches reached the other worktree"
