"""A branch that takes `check_links = false` off a registry is judged with its links, before it lands."""

from __future__ import annotations

import pytest

from support.asked import loosened
from support.world import local_repo_with

UNJUDGED = """\
schema = 15

[project]
name = "links"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1
check_links = false

[registries.notes.storage]
kind = "directory"
path = "notes"
"""


@pytest.mark.parametrize("judged", ["", "check_links = true\n"], ids=["removed", "set true"])
def test_a_branch_that_has_the_links_of_a_registry_judged_again_is_refused_its_dead_link_at_once(world, judged):
    # refs: AC-171
    repo = local_repo_with(world, {"notes/NOTE-1.md": "# NOTE-1 — One\n\n[x](missing.md)\n"}, UNJUDGED, name="links")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, landed.json()["errors"]) == (0, []), landed.out
    world.write_config(repo, UNJUDGED.replace("check_links = false\n", judged), remote="")
    world.git(repo, "add", ".tessera")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = staged.json()
    assert (staged.code, [(error["code"], error["location"]) for error in payload["errors"]]) == (
        1, [("E-LINK-TARGET", "notes/NOTE-1.md:3:1")]), staged.out
    assert loosened(payload) == [] and payload["configuration"]["changes"] == ["registries.notes.check_links"], \
        payload["configuration"]
