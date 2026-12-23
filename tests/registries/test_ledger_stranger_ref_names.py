"""ADR-29.2.4: no ref's name stops a command. Whoever may push names a ref, and git lets the name hold U+0085, U+2028,
U+2029, which Python cuts lines at, and bytes that are no UTF-8.

A stranger's ref is pushed under one of the two namespaces every clone fetches; each command is judged against the same
command over a ref named `x;y` in its place, holding the same commit: a commit of the default branch, or that of a Ledger
which granted no number, which makes the ref a copy of it."""

from __future__ import annotations

import re
import sys

import pytest

from support.view import ok
from support.world import World

HARMLESS = "x;y"
NAMES = {"U+0085": "a\u0085b", "U+2028": "a\u2028b", "U+2029": "a\u2029b", "byte 0xFF": "a\udcffb"}
"""`\\udcff` is how Python writes the byte 0xFF in an argument."""
LEDGERS, FLOORS = "refs/tessera/alloc/", "refs/tessera/floor/"
PUSHED = {"a commit under alloc": (LEDGERS, "refs/heads/main"), "a commit under floor": (FLOORS, "refs/heads/main"),
          "a Ledger's copy under alloc": (LEDGERS, LEDGERS + "rulings")}
COMMANDS = {"fetch": ("system", "fetch"), "status": ("status",), "status --json": ("status", "--json"),
            "check": ("check",), "mint": ("mint", "dec", "Two"), "clear": ("setup", "clear", "--plan"),
            "converge": ("setup", "converge")}


def pushed(world: World, where: str, name: str) -> tuple[dict[str, tuple[int, list[str]]], str]:
    """The exit and the refusals of each command, in a clone that had converged before the ref was pushed; `converge` is
    the first command of a clone made after. Then what `status` printed."""
    namespace, held = PUSHED[where]
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "mint", "dec", "One"), "mint")
    commit = world.git(remote, "rev-parse", held)
    world.git(remote, "update-ref", namespace + name, commit)
    late = world.clone(remote, "late")
    found, shown = {}, ""
    for title, argv in COMMANDS.items():
        run = world.tessr(late if title == "converge" else clone, *argv)
        found[title] = (run.code, re.findall(r"error\[([A-Z-]+)\]", run.err + run.out))
        shown = run.out if title == "status" else shown
    assert world.git(remote, "rev-parse", "--verify", namespace + name) == commit, "the stranger's ref was written"
    return found, shown


@pytest.fixture(scope="module")
def harmless(tmp_path_factory: pytest.TempPathFactory):
    """A function: what `pushed` answers over a ref named `x;y`, run once for each place it is pushed at."""
    kept = {}

    def of(where: str):
        if where not in kept:
            world = World(tmp_path_factory.mktemp("harmless"))
            try:
                kept[where] = pushed(world, where, HARMLESS)
            finally:
                world.stop_all()
        return kept[where]

    return of


@pytest.mark.parametrize("where", PUSHED)
@pytest.mark.parametrize("name", NAMES)
def test_a_stranger_s_ref_stops_no_command(world, harmless, where, name):
    # refs: AC-draft-055d29-1, ADR-29.2.4
    if name == "byte 0xFF" and sys.platform != "linux":
        pytest.skip("this system's files have no name that is not UTF-8")
    meant, listed = harmless(where)
    assert {code for code, _ in meant.values()} == {0}, meant
    found, shown = pushed(world, where, NAMES[name])
    assert found == meant
    assert all(char.isprintable() or char == "\n" for char in shown), repr(shown)
    assert shown.count("refs/tessera/") == listed.count("refs/tessera/"), shown
