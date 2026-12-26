"""The rename that a refused file name is offered never leads to a name that states a number of its own."""

from __future__ import annotations

import pytest

from support.world import local_repo_with, write_lf

CONFIG = """\
schema = 15

[project]
name = "titles"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""


@pytest.mark.parametrize("name", ["0001-DEC-7.md", "0001-DEC-0.md", "0001-2-more.md"])
def test_ac174_a_title_that_states_a_number_itself_is_never_the_name_offered(world, name):
    # refs: AC-174
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# One\n"}, CONFIG)
    write_lf(repo / "docs/dec" / name, "# Another\n")
    refused = world.tessr(repo, "adopt", f"docs/dec/{name}", "--json")
    assert refused.error()["code"] == "E-ADOPT-NAME-NUMBER", refused.out
    assert refused.error()["next"].split("; ")[0] == (
        f"rename it to a name stating no number, then adopt it there: mv -n docs/dec/{name} <new path> && tessr adopt "
        "<new path> --plan"), refused.out


def test_ac174_a_drafted_first_adoption_offers_the_number_and_the_template_that_the_name_states(world):
    # refs: AC-174
    """No ledger exists yet, so no row holds the number."""
    repo = world.repo("first")
    world.write_config(repo, CONFIG, remote="")
    (repo / "docs/dec").mkdir(parents=True)
    write_lf(repo / "docs/dec/0003-cache.md", "# Cache\n")
    world.commit_all(repo, "configuration and a document")
    refused = world.tessr(repo, "adopt", "docs/dec/0003-cache.md", "--provisional", "--json")
    assert refused.error()["code"] == "E-ADOPT-NAME-NUMBER", refused.out
    assert refused.error()["next"].startswith(
        "to adopt it as DEC-3, the number its name states: git mv docs/dec/0003-cache.md docs/dec/DEC-3.md && tessr adopt "
        "docs/dec/DEC-3.md --plan; to number every such file by its name: declare {n:04}-{title}.md as "), refused.out
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/") == ""
