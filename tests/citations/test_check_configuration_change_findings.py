"""A tree that changes the configuration in a way the gate accepts, and cites an id no Ledger granted (ADR-8.2): the
tree is judged by the configuration the change's rule names, and the finding shows. No refusal of the change itself
stands in its place."""

from __future__ import annotations

from support.landed import config, findings, land, landed_repo
from support.world import write_lf

UNKNOWN = "DEC-88"
CITING = "notes.md"
EXPECTED = [("E-CITE-UNKNOWN", f"{CITING}:1:5")]


def test_a_repair_shows_the_unknown_citation_its_tree_holds(world):
    # refs: ADR-8.2, AC-381
    repo = landed_repo(world)
    valid = config(repo).read_text("utf-8")
    land(world, repo, {CITING: f"See {UNKNOWN}.\n",
                       ".tessera/registries.toml": valid.replace('title = "Decisions"', "title = 7")})
    write_lf(config(repo), valid)
    world.git(repo, "add", "-A")
    assert findings(world.tessr(repo, "check", "--tree", "staged", "--fetched", "--json")) == EXPECTED
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == EXPECTED, judged.out


def test_a_move_to_local_mode_shows_the_unknown_citation_its_tree_holds(world):
    # refs: ADR-8.2
    repo = landed_repo(world)
    land(world, repo, {CITING: f"See {UNKNOWN}.\n"})
    remote = config(repo).read_text("utf-8")
    local = remote.replace('remote = "origin"', 'remote = ""').replace(
        'name = "landed"\n', 'name = "landed"\ndefault_branch = "main"\n')
    assert local.count('remote = ""') == 1 and "default_branch" in local, local
    write_lf(config(repo), local)
    world.git(repo, "add", "-A")
    assert findings(world.tessr(repo, "check", "--tree", "staged", "--fetched", "--json")) == EXPECTED
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == EXPECTED, judged.out
