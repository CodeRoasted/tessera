"""`tessr check` refuses a bad citation whatever an earlier command saw: nothing git was made to answer about an object,
by a replace ref or a cut history, is remembered once it is taken away, and a replace ref that stands hides nothing.
Through the command line, on `support.hiding`'s fixture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.hiding import REFUSED, REPLACED, hidden, hiding_fixture
from support.world import World, index_root, package_copy, removed, write_lf

TREES = ("default", "HEAD", "staged", "worktree")
BRIEF = ("brief", "SPEC-1", "--tree", "default")
FIND = ("find", "spec", "body", "--tree", "default")
GRAPH = ("system", "graph", "--tree", "default")
CHECK = ("check", "--tree", "default")

REMEMBERED = [
    ("citing document", BRIEF), ("citing document", GRAPH),
    ("cited document", GRAPH),
    ("parents", GRAPH), ("introduction", GRAPH),
    ("older names", BRIEF), ("older names", FIND), ("older names", ("status", "global")),
    ("shallow", BRIEF), ("shallow", FIND),
    ("grafts", BRIEF), ("grafts", FIND), ("grafts", CHECK),
]
"""What hid an error, and the command that read git meanwhile. `find` and `status` read no document's citations, `brief`
judges no meaning, so each row pairs what is hidden with a command that reads it."""
KEPT_IN_MEMORY = [("citing document", BRIEF), ("older names", FIND)]
"""The rows tried again with the engine that read the clone left running: its memory is a second store."""


def refusals(world: World, repo: Path, tree: str) -> list[dict]:
    checked = world.tessr(repo, "check", "--tree", tree, "--json")
    found = checked.json()
    assert "errors" in found, f"check --tree {tree} gave no verdict: {checked.out}{checked.err}"
    return found["errors"]


def located(errors: list[dict]) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors]


def judged_as(world: World, repo: Path, tree: str, expected: dict[str, list[dict]], when: str) -> None:
    """`tessr check --tree <tree>` refuses exactly what it refuses with nothing hidden and nothing remembered."""
    found, wanted = located(refusals(world, repo, tree)), located(expected[tree])
    missed = [item for item in wanted if item not in found]
    assert not missed, f"check --tree {tree}, {when}, passes {missed}"
    assert found == wanted, f"check --tree {tree}, {when}"


def end_engine(world: World, repo: Path) -> None:
    world.tessr(repo, "system", "engine", "stop")


def truth(world: World, repo: Path) -> dict[str, list[dict]]:
    """Each tree's refusals with an empty Derived index and nothing hidden, the index emptied again: the fixture's
    errors are all among them."""
    found = {tree: refusals(world, repo, tree) for tree in TREES}
    for tree, errors in found.items():
        assert set(REFUSED) <= set(located(errors)), (tree, located(errors))
    end_engine(world, repo)
    removed(repo / ".git/tessera/index")
    return found


@pytest.mark.parametrize("what, command, engine", [
    *(pytest.param(what, command, "ended", id=f"{what}-{command[0]}") for what, command in REMEMBERED),
    *(pytest.param(what, command, "left running", id=f"{what}-{command[0]}-same engine")
      for what, command in KEPT_IN_MEMORY)])
def test_the_gate_refuses_what_an_earlier_command_could_not_see(world, what, command, engine):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    expected = truth(world, repo)
    lie = hidden(world, repo, what)
    lie.put()
    read = world.tessr(repo, *command)
    assert read.out and "E-ENGINE" not in read.out + read.err, f"{command}: {read.out}{read.err}"
    if engine == "ended":
        end_engine(world, repo)
    lie.taken()
    for tree in TREES:
        judged_as(world, repo, tree, expected, f"after {' '.join(command)} read the clone with its {what} hiding an error")


@pytest.mark.parametrize("what", REPLACED)
def test_a_replace_ref_that_stands_hides_nothing_from_the_gate(world, what):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    expected = truth(world, repo)
    lie = hidden(world, repo, what)
    lie.put()
    for tree in ("default", "HEAD"):
        judged_as(world, repo, tree, expected, f"with a replace ref over the {what}")
    end_engine(world, repo)
    lie.taken()


def falsified(root: Path) -> int:
    """Every record under `root` of what a file cites and of the names a history declared, rewritten to say none."""
    changed = 0
    for kind in ("citations", "name-history"):
        for path in sorted((root / kind).glob("*.json")):
            record = json.loads(path.read_text("utf-8"))
            value = record["value"]
            nothing = {name: [] if isinstance(held, list) else held for name, held in value.items()} \
                if isinstance(value, dict) else []
            if nothing != value:
                write_lf(path, json.dumps({**record, "value": nothing}, sort_keys=True, separators=(",", ":"),
                                          ensure_ascii=False) + "\n")
                changed += 1
    return changed


def test_an_index_an_earlier_build_filled_wrongly_does_not_deceive_this_one(world):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    expected = truth(world, repo)
    package = package_copy(world.root / "earlier") / "tessr"
    cli = package / "doors/cli.py"
    cli.write_bytes(cli.read_bytes() + b"\n")
    earlier = {"PYTHONPATH": str(package.parent)}
    lies = [hidden(world, repo, what) for what in ("citing document", "older names", "parents")]
    for lie in lies:
        lie.put()
    for command in (BRIEF, GRAPH, CHECK):
        world.tessr(repo, *command, env=earlier)
    world.tessr(repo, "system", "engine", "stop", env=earlier)
    for lie in lies:
        lie.taken()
    filled = [path for path in (repo / ".git/tessera/index").iterdir() if (path / "citations").is_dir()]
    assert len(filled) == 1 and filled[0] != index_root(repo), filled
    assert falsified(filled[0]) > 0
    deceived = world.tessr(repo, "check", "--tree", "default", "--json", env=earlier).json()["errors"]
    assert not set(REFUSED[:2]) & set(located(deceived)), "the false records deceive not even the build that reads them"
    world.tessr(repo, "system", "engine", "stop", env=earlier)
    for tree in TREES:
        judged_as(world, repo, tree, expected, "after the upgrade")


def test_an_upgrade_rebuilds_the_index_once(world):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    root = index_root(repo)

    def records() -> dict[str, int]:
        return {path.relative_to(root).as_posix(): path.stat().st_ino for path in root.glob("*/*.json")}

    for tree in TREES:
        refusals(world, repo, tree)
    end_engine(world, repo)
    built = records()
    assert built, "check filled no index"
    for tree in TREES:
        refusals(world, repo, tree)
    end_engine(world, repo)
    assert records() == built, "a second engine of the same build wrote records again"
