"""The MCP door judges its knowledge folder at each call (ADR-draft-32c1f8-13.2.9), in each revision of the protocol that it
serves: a checkout can bring a link while the door is open, after its start as after its last answer. The engine of the
folder that the link leads to runs already, for the account that serves it: the door reaches none that it did not judge."""

from __future__ import annotations

import os
import shutil

import pytest

from support.kbfolders import OTHER, OURS, PRIVATE, SWAP, TRUST, Files, ended, refusal
from support.kblinks import FOUND, NAMED, OUTSIDE, UNREACHABLE, Tree, refused
from support.mcp import CLIENT, LEGACY, MODERN, Mcp
from support.world import SYMLINKS, write_sitecustomize

pytestmark = SYMLINKS

BRIEF = ("brief", {"address": "ADR-1"})


@pytest.fixture
def tree(world, monkeypatch, capsys):
    made = Tree(world, Files(world.root / "exported", monkeypatch, capsys))
    for folder in (FOUND, NAMED):
        made.files.put(made.path / folder, OURS)
    made.commit()
    made.world.git(made.path, "switch", "-q", "-c", "pull")
    private = made.private(OUTSIDE)
    served = world.tessr(world.root, *("brief", "ADR-1"), env={"TESSR_KB_DIR": str(private)})
    assert served.code == 0 and PRIVATE in served.out, f"the premise: its engine serves it: {served}"
    yield made
    ended(world)


def bring(tree: Tree, what: str) -> None:
    """The branch `pull` checked out, on which `what` is a link to the private folder's, and `main` left for it."""
    private = tree.world.root / "outside"
    for folder in (FOUND, NAMED):
        if what == TRUST:
            (tree.path / folder / TRUST).unlink()
            os.symlink(private / TRUST, tree.path / folder / TRUST)
        else:
            shutil.rmtree(tree.path / folder)
            os.symlink(private, tree.path / folder)
    tree.commit()
    tree.world.git(tree.path, "switch", "-q", "main")


def handshake(door: Mcp) -> dict:
    said = door.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                    "clientInfo": {"name": CLIENT, "version": "0"}})
    door.notify("notifications/initialized", {})
    return said


def refuses(tree: Tree, door: Mcp, said: dict) -> None:
    """`said`, a reply of the door, is the refusal, and nothing it wrote holds the private word."""
    error = said["error"]["data"]["error"]["code"] if "error" in said else \
        refusal(said["result"]["content"][0]["text"])["code"] if said["result"].get("isError") else None
    transcript = b"".join(door.transcript).decode()
    assert (error, PRIVATE in transcript) == (UNREACHABLE, False), said
    tree.said.append(transcript)
    tree.silent()


@pytest.mark.parametrize("options", [(), ("--kb", NAMED)], ids=["found", "named"])
@pytest.mark.parametrize("era", [LEGACY, MODERN])
@pytest.mark.parametrize("what", ["the folder", TRUST])
def test_a_link_that_comes_between_two_calls_is_refused_at_the_next(tree, what, era, options):
    # refs: AC-draft-32c1f8-15
    bring(tree, what)
    door = Mcp(tree.world, tree.path, era=era, options=options)
    first = door.tool(*BRIEF)
    assert not first.get("isError") and OURS in first["content"][0]["text"], first
    tree.before = tree.held()
    tree.world.git(tree.path, "switch", "-q", "pull")
    refuses(tree, door, door.call("tools/call", {"name": BRIEF[0], "arguments": BRIEF[1]}))
    tree.world.git(tree.path, "switch", "-q", "main")
    back = door.tool(*BRIEF)
    assert not back.get("isError") and OURS in back["content"][0]["text"], f"with no link there again: {back}"


@pytest.mark.parametrize("options", [(), ("--kb", NAMED)], ids=["found", "named"])
@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_a_link_that_comes_before_the_first_call_is_refused_there(tree, era, options):
    # refs: AC-draft-32c1f8-15
    """The door has started: it answered a `ping`."""
    bring(tree, "the folder")
    door = Mcp(tree.world, tree.path, era=MODERN, options=options)
    door.call("ping", {}, meta=era == MODERN)
    tree.before = tree.held()
    tree.world.git(tree.path, "switch", "-q", "pull")
    if era == LEGACY:
        door.era = LEGACY
        begun = handshake(door)
        if "error" in begun:
            return refuses(tree, door, begun)
    refuses(tree, door, door.call("tools/call", {"name": BRIEF[0], "arguments": BRIEF[1]}))


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_a_link_outside_any_tree_that_leads_elsewhere_since_is_followed_there_at_the_next_call(world, monkeypatch, capsys, era):
    # refs: AC-draft-32c1f8-15
    """As a deployment turns its `current` to the next release: the engine of the first still runs, and answers nothing."""
    files = Files(world.root / "exported", monkeypatch, capsys)
    files.put(world.root / "first", OURS)
    files.put(world.root / "second", OTHER)
    os.symlink("first", world.root / "current")
    try:
        door = Mcp(world, world.root, era=era, options=("--kb", "current"))
        before = door.tool(*BRIEF)
        os.unlink(world.root / "current")  # Windows puts nothing in the place of a link to a folder that stands
        os.symlink("second", world.root / "current")
        after = door.tool(*BRIEF)
        assert OURS in str(before) and OTHER in str(after) and OURS not in str(after), (before, after)
    finally:
        ended(world)


def test_a_folder_that_a_link_replaces_before_its_engine_starts_is_refused_for_the_link(tree):
    # refs: AC-draft-32c1f8-15
    """It comes once the door has judged the folder and looks for its engine, of which none runs."""
    place = tree.path / FOUND
    os.symlink(tree.world.root / "outside", f"{place}.next")
    tree.before = tree.held()
    write_sitecustomize(tree.world.root / "engine-starts-shim", SWAP.format(at=str(place), moment="engine.json", where=(False,)))
    said = refused(tree.run("brief", "ADR-1"), FOUND, str(tree.world.root / "outside"))
    assert (tree.path / f"{FOUND}.was").is_dir() and said["location"].endswith(FOUND), f"the premise: it was replaced: {said}"
    tree.silent()
