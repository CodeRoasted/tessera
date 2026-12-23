"""What a reader lists does not depend on `links.sites` (site-links C11, section 2.2, by RUL-200;
`studies/adoption/designs/site-links-contract.md`, not minted): a site address that lands on an Entry is judged, never
followed."""

from __future__ import annotations

from typing import Any

from support.sites import ADR, HOME, PAGES, RECORD, RECORD_TEXT, SITE, check, configuration, found, home, line_of, ok, project
from support.world import World

FILES = {**PAGES, f"{SITE}/adr/{RECORD}": RECORD_TEXT, HOME: home("/adr/adr-1/", f"adr/{RECORD}")}


def citers(world: World, sites: list[str] | None, name: str, blocking: int) -> Any:
    repo = project(world, configuration(sites, storage=f"{SITE}/adr"), FILES, name)
    assert len(found(check(world, repo, "default"))) == blocking
    return ok(world.tessr(repo, "brief", f"{ADR}-1", "--json")).json()["cited_by"]


def test_brief_lists_the_link_by_path_alone_with_and_without_the_site(world):
    """site-links C11: `home.md` once, for its second link."""
    plain, declared = citers(world, None, "plain", 1), citers(world, [SITE], "declared", 0)
    listed = [(citer["path"], citer["line"]) for item in declared for citer in item["citers"]]
    assert listed == [(HOME, int(line_of(1).split(":")[1]))], declared
    assert declared == plain
