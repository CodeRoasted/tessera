"""`tessr setup detect` prints the debt a Registry in flight brings by its dead links, and writes none of it (site-links C7,
section 2.4; `studies/adoption/designs/site-links-contract.md`, not minted): the owner decides."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import CONFIG, configuration, ok, project, shown, table
from support.world import World, write_lf

FILES = {"docs/rfc/0001-a.md": "# A\n\nSee [b](0002-b.md).\n", "docs/rfc/0002-b.md": "# B\n\nText.\n",
         "docs/rfc/0003-c.md": "# C\n\nSee [gone](gone.md).\n"}
IN_FLIGHT = """
[registries.rfc]
prefix = "RFC"
title = "Requests"
counter_start = 1

[registries.rfc.storage]
kind = "directory"
path = "docs/rfc"
"""


def in_flight(world: World, files: dict[str, str], name: str = "clone") -> Path:
    """`adr` declared on the Default branch, and `rfc` in the working tree alone, over `files`."""
    repo = project(world, configuration(), files, name)
    write_lf(repo / CONFIG, configuration() + IN_FLIGHT)
    return repo


@pytest.mark.parametrize("plan", [("--plan",), ()], ids=["plan", "write"])
def test_detect_prints_the_folder_and_its_finding_and_writes_neither_key(world, plan):
    """site-links C7."""
    repo = in_flight(world, FILES)
    detected = ok(world.tessr(repo, "setup", "detect", "rfc", *plan))
    lines = detected.out.splitlines()
    debt = [at for at, line in enumerate(lines) if line.startswith("debt: ")]
    assert len(debt) == 1 and "1 finding in 1 file" in lines[debt[0]], shown(detected)
    assert any(line.startswith("docs/rfc: 1 finding in 1 file (E-LINK-TARGET 1)") for line in lines[debt[0] + 1:]), \
        shown(detected)
    assert "check_links" not in detected.out, shown(detected)
    assert "check_links" not in table(repo)["registries"]["rfc"] and "citations" not in table(repo), table(repo)
    changed = table(repo)["registries"]["rfc"]["storage"].get("file_name")
    assert changed == (None if plan else "{n:04}-{title}.md"), "detect still writes the forms it finds"


def test_detect_prints_no_debt_where_every_link_lands(world):
    """site-links C7, "With `gone.md` present": beside the folder that has one, so the silence is the link's doing."""
    dead = in_flight(world, FILES, "dead")
    assert "\ndebt: " in ok(world.tessr(dead, "setup", "detect", "rfc", "--plan")).out
    alive = in_flight(world, {**FILES, "docs/rfc/gone.md": "# Here\n"}, "alive")
    detected = ok(world.tessr(alive, "setup", "detect", "rfc", "--plan"))
    assert "debt: " not in detected.out and "check_links" not in detected.out, shown(detected)
