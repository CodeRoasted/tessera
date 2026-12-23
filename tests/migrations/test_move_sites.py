"""An act that renames a page lists the site addresses that name it and rewrites none (site-links C11, section 2.2;
`studies/adoption/designs/site-links-contract.md`, not minted). `tessr sync`'s rename is `tests/registries/
test_converge_sites.py`'s, a reader's list `tests/citations/test_brief_sites.py`'s."""

from __future__ import annotations

from pathlib import Path

from support.sites import (HOME, PAGES, RECORD, RECORD_TEXT, SITE, check, configuration, found, home, lands, line_of, ok,
                           project, refused, shown, write)
from support.world import World

BY_ADDRESS, BY_PATH = "/adr/adr-1/", f"adr/{RECORD}"


def stored_in_the_site(world: World, *more: str) -> Path:
    """`adr` stored at `site/content/adr`, its record named by a site address on line 3 and by a path on line 4."""
    return project(world, configuration([SITE], storage=f"{SITE}/adr"),
                   {**PAGES, f"{SITE}/adr/{RECORD}": RECORD_TEXT, HOME: home(BY_ADDRESS, BY_PATH, *more)})


def stays(position: int, destination: str) -> str:
    return f"stays: {line_of(position)} {destination} (a site address: correct it before you commit)"


def test_a_registry_move_lists_the_site_address_and_rewrites_the_path(world):
    """site-links C11: every link to the record by its address is listed, a link to another page is not, and the commit
    passes once the listed ones are corrected."""
    repo = stored_in_the_site(world, "/faq", "/adr/adr-1/#one")
    assert found(check(world, repo)) == []
    moved = ok(world.tessr(repo, "registry", "move", "adr", "--path", f"{SITE}/records"))
    lines = moved.out.splitlines()
    assert [line for line in lines if line.startswith("stays: ")] == [stays(0, BY_ADDRESS), stays(3, "/adr/adr-1/#one")], \
        shown(moved)
    nexts = [at for at, line in enumerate(lines) if line.startswith("next: ")]
    assert not nexts or max(lines.index(line) for line in lines if line.startswith("stays: ")) < nexts[0], shown(moved)
    new = f"records/{RECORD}"
    assert (repo / HOME).read_text("utf-8") == home(BY_ADDRESS, new, "/faq", "/adr/adr-1/#one"), "the address is kept"
    assert refused(world, repo) == [("E-LINK-TARGET", line_of(0)), ("E-LINK-TARGET", line_of(3))]
    write(repo, {HOME: home("/records/adr-1/", new, "/faq", "/records/adr-1/#one")})
    world.git(repo, "add", HOME)
    lands(world, repo, "the move, its site addresses corrected")
