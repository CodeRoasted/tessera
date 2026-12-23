"""`tessr sync` renames a drafted Entry's file when it grants it, and lists the site addresses that name it (site-links C11,
section 2.2; `studies/adoption/designs/site-links-contract.md`, not minted)."""

from __future__ import annotations

from support.sites import HOME, PAGES, RECORD, RECORD_TEXT, SITE, configuration, home, line_of, ok, project, shown, write


def test_sync_lists_the_site_address_of_a_draft_it_renames(world):
    """site-links C11: the address is kept as written, and the line gives it with its place."""
    repo = project(world, configuration([SITE], storage=f"{SITE}/adr"),
                   {**PAGES, f"{SITE}/adr/{RECORD}": RECORD_TEXT, HOME: home("/faq")})
    drafted = ok(world.tessr(repo, "mint", "adr", "A second one", "--provisional", "--json")).json()
    name = drafted["path"].rpartition("/")[2].removesuffix(".md")
    assert drafted["path"] == f"{SITE}/adr/{name}.md" and "draft" in name, drafted
    address = f"/adr/{name.lower()}/"
    write(repo, {HOME: home("/faq", address)})
    synced = ok(world.tessr(repo, "sync"))
    assert not (repo / drafted["path"]).exists(), f"the draft is renamed:\n{shown(synced)}"
    line = f"stays: {line_of(1)} {address} (a site address: correct it before you commit)"
    lines = synced.out.splitlines()
    assert [text for text in lines if text.startswith("stays: ")] == [line], shown(synced)
    nexts = [at for at, text in enumerate(lines) if text.startswith("next: ")]
    assert not nexts or lines.index(line) < nexts[0], shown(synced)
    assert (repo / HOME).read_text("utf-8") == home("/faq", address)
