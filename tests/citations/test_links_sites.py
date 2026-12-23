"""The links arm under `links.sites`: a link that is no path is read as an address of its site (site-links C1), which files
a site address names (C2), and the ids a heading states (C3). The criteria are those of
`studies/adoption/designs/site-links-contract.md`, by its labels: none is minted yet."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import (ADR, CONFIG, HOME, PAGES, RECORD, SITE, check, codes, configuration, found, home, judged,
                           lands_elsewhere, line_of, project, shown, site, write)
from support.world import World, write_lf

TARGET, ANCHOR = "E-LINK-TARGET", "E-LINK-ANCHOR"
START = f"{SITE}/guide/Start.md"
INDEX = f"{SITE}/guide/_index.md"


def staged_blob(world: World, repo: Path, path: str, text: str) -> None:
    """`path` holding `text` in the index alone: two paths that differ by case stand together there on every system."""
    write_lf(world.root / "blob", text)
    oid = world.git(repo, "hash-object", "-w", str(world.root / "blob"))
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{oid},{path}")


def in_index(world: World, repo: Path, *destinations: str) -> dict[str, str | None]:
    """The code of each link of `home.md`, staged alone, the rest of the index left as it is."""
    write_lf(repo / HOME, home(*destinations))
    world.git(repo, "add", HOME)
    at = dict(found_at(world, repo))
    return {destination: at.get(line_of(position)) for position, destination in enumerate(destinations)}


def found_at(world: World, repo: Path) -> list[tuple[str, str]]:
    return [(location, code) for code, location in found(check(world, repo))]


# -- C1: a link that is no path is an address of its site ------------------------------------------------------------

def test_a_site_address_lands_on_its_page(world):
    """site-links C1, its accepted links; and a relative link of a page below, read from that page's folder."""
    repo = site(world)
    assert codes(judged(world, repo, "/faq", "/faq/", "/guide/", "faq.html")) == {
        "/faq": None, "/faq/": None, "/guide/": None, "faq.html": None}
    write(repo, {START: PAGES[START] + "\n[up](../faq) and [in](/faq)\n\n[none](faq)\n"})
    world.git(repo, "add", "-A")
    assert found(check(world, repo)) == [(TARGET, f"{START}:13:1")], "a relative link starts at its own folder"


@pytest.mark.parametrize(("destination", "path", "page"), [
    ("/gone/", "gone", "gone.md"), ("/gone.html", "gone.html", "gone.md"), ("/gone.pdf", "gone.pdf", "gone.pdf")])
def test_a_site_address_that_lands_nowhere_is_refused_with_both_readings_and_the_page_to_add(world, destination, path,
                                                                                             page):
    """site-links C1: the whole message, its `next:`, and the page it names, once added, ends the finding."""
    repo = site(world)
    write_lf(repo / HOME, home(destination))
    world.git(repo, "add", "-A")
    refused = world.tessr(repo, "check", "--tree", "staged")
    assert refused.code == 1, shown(refused)
    assert refused.err == (
        f"tessr: error[E-LINK-TARGET]: {line_of(0)}: the link to {destination} resolves to {path}, no tracked path of the "
        f"staged tree, and to no page of the site {SITE}, read as {SITE}/{path}; expected a tracked path or a page of the "
        f"site, found {path}.\n  next: correct the link, or add the page it names: {SITE}/{page}\n"), refused.err
    write(repo, {f"{SITE}/{page}": "# The page\n"})
    world.git(repo, "add", "-A")
    assert found(check(world, repo)) == [], f"{SITE}/{page} added, as the next: line says"


def test_untracked_patterns_match_the_path_and_never_the_site_address(world):
    """site-links C1."""
    by_path = site(world, name="by-path", config=configuration([SITE], untracked=["gone"]))
    assert codes(judged(world, by_path, "/gone/")) == {"/gone/": None}
    assert [(item["destination"], item["resolved"], item["pattern"])
            for item in check(world, by_path).json()["untracked_links"]] == [("/gone/", "gone", "gone")]
    by_address = site(world, name="by-address", config=configuration([SITE], untracked=[f"{SITE}/gone"]))
    assert codes(judged(world, by_address, "/gone/")) == {"/gone/": TARGET}


def test_an_address_that_has_a_page_is_judged_though_a_pattern_matches_its_path(world):
    """site-links C1, the order of section 2.2: path, site address, then patterns. So a page's lost fragment is seen."""
    repo = site(world, config=configuration([SITE], untracked=["guide", "faq"]))
    verdicts = judged(world, repo, "/faq", "/guide/#nothing")
    assert codes(verdicts) == {"/faq": None, "/guide/#nothing": ANCHOR}
    assert check(world, repo).json().get("untracked_links", []) == []


def test_a_gitignore_is_asked_for_the_path_and_never_for_the_site_address(world):
    """site-links 2.2: "The words about a `.gitignore` speak of the path too"."""
    repo = site(world, files={".gitignore": f"/built\n/{SITE}/lost.md\n/{SITE}/lost\n"})
    verdicts = judged(world, repo, "/built", "/lost")
    assert codes(verdicts) == {"/built": TARGET, "/lost": TARGET}
    assert ".gitignore" in verdicts["/built"]["message"], verdicts["/built"]
    assert ".gitignore" not in verdicts["/lost"]["message"], verdicts["/lost"]


def test_a_page_removed_refuses_each_link_to_it(world):
    """site-links C1: a dead address is seen, where `links.untracked` is blind."""
    repo = site(world, "/faq", "/faq/", "/guide/", "faq.html")
    world.git(repo, "rm", "-q", f"{SITE}/faq.md")
    assert found(check(world, repo)) == [(TARGET, line_of(0)), (TARGET, line_of(1)), (TARGET, line_of(3))]


def test_a_file_outside_the_site_has_no_site_address(world):
    """site-links C1; and a folder whose name only starts as the site's is outside it."""
    repo = site(world)
    write(repo, {"README.md": "[x](/faq)\n", f"{SITE}-old/page.md": "[x](/faq)\n"})
    world.git(repo, "add", "-A")
    assert found(check(world, repo)) == [(TARGET, "README.md:1:1"), (TARGET, f"{SITE}-old/page.md:1:1")]


def test_a_path_of_the_repository_is_accepted_first_with_and_without_the_key(world):
    """site-links C1. `bare/` is a folder that holds a file, so a path; `/docs/adr/` too, with no page of the site."""
    links = (f"/docs/adr/{RECORD}", "/docs/adr/", "bare/")
    for name, config in (("with", configuration([SITE])), ("without", configuration())):
        assert codes(judged(world, site(world, name=name, config=config), *links)) == dict.fromkeys(links), name


def test_a_path_that_lands_is_judged_on_its_own_file_and_not_on_a_page_of_the_site(world):
    """site-links C1, "the path comes first": `/faq.md` at the repository root hides the site's own page, its fragments
    included."""
    repo = site(world, files={"faq.md": "# At the root\n"})
    verdicts = judged(world, repo, "/faq.md#at-the-root", "/faq.md#questions", "/faq#questions")
    assert codes(verdicts) == {"/faq.md#at-the-root": None, "/faq.md#questions": ANCHOR, "/faq#questions": None}


def test_an_address_that_climbs_out_of_the_site_is_no_site_address(world):
    """site-links C1: read with `.md`, each would land on a file outside the site."""
    repo = site(world, files={"notes.md": "# Notes\n"})
    links = (f"/../../docs/adr/{ADR}-1", "../../notes", "/../../notes.html")
    assert codes(judged(world, repo, *links)) == dict.fromkeys(links, TARGET)


# -- C2: which files a site address names ----------------------------------------------------------------------------

def test_a_page_is_its_file_its_html_name_or_its_lower_case_path(world):
    """site-links C2. The lower case is the tracked path's, never the link's."""
    repo = site(world)
    assert codes(judged(world, repo, "/guide/start/", "/guide/Start", "/guide/start.html", "/guide/START/", "/bare/",
                        "/bare/x.txt")) == {
        "/guide/start/": None, "/guide/Start": None, "/guide/start.html": None, "/guide/START/": TARGET,
        "/bare/": TARGET, "/bare/x.txt": None}


def test_the_lower_case_is_compared_below_the_root_alone(world):
    """site-links 2.2, "below the root": a site whose own folder is written in capitals has lower-case addresses."""
    repo = project(world, configuration(["Docs/Site"]), {
        "Docs/Site/FAQ.md": "# Questions\n", "Docs/Site/index.md": "[x](/faq/)\n[y](/Faq/)\n"})
    assert found(check(world, repo)) == [(TARGET, "Docs/Site/index.md:2:1")]


def test_a_folder_is_judged_on_its_index_file(world):
    """site-links C2: `/guide/` lands on `_index.md`, and the finding names it."""
    repo = site(world)
    verdicts = judged(world, repo, "/guide/#overview", "/guide/#nothing")
    assert codes(verdicts) == {"/guide/#overview": None, "/guide/#nothing": ANCHOR}
    assert INDEX in verdicts["/guide/#nothing"]["message"], verdicts["/guide/#nothing"]


def test_a_folder_with_no_index_file_is_no_page_whatever_it_holds(world):
    """site-links C2: `guide.md` beside the folder is the page of `/guide/`, and nothing is once it is gone."""
    repo = site(world, files={f"{SITE}/guide.md": "# The guide\n"})
    world.git(repo, "rm", "-q", INDEX)
    assert codes(judged(world, repo, "/guide/")) == {"/guide/": None}
    world.git(repo, "rm", "-q", f"{SITE}/guide.md")
    assert codes(judged(world, repo, "/guide/")) == {"/guide/": TARGET}
    assert (repo / START).is_file()


def test_the_names_are_tried_in_order_and_the_first_page_is_the_one_judged(world):
    """site-links 2.2: `a.md`, then `index.md`, `_index.md` and `README.md` of the folder. Each file holds one heading of
    its own, so the fragment tells which was read; the first is removed at each step."""
    names = {f"{SITE}/guide.md": "beside", f"{SITE}/guide/index.md": "first", INDEX: "second",
             f"{SITE}/guide/README.md": "third"}
    repo = site(world, files={path: f"# {heading.title()}\n" for path, heading in names.items()})
    links = [f"/guide/#{heading}" for heading in names.values()]
    for path, heading in names.items():
        assert codes(judged(world, repo, *links)) == {
            link: None if link.endswith(heading) else ANCHOR for link in links}, f"{path} is the page"
        world.git(repo, "rm", "-q", path)


def test_every_name_as_written_comes_before_any_name_in_lower_case(world):
    """site-links 2.2, "then the same names compared with the tracked paths put in lower case": `x/index.md` as written
    is the page of `/x/`, `X.md` beside it is not; `y.md` is, and `Y.md`, first in byte order, is not."""
    repo = site(world)
    for path, text in ((f"{SITE}/X.md", "# Capital\n"), (f"{SITE}/x/index.md", "# Folder\n"),
                       (f"{SITE}/Y.md", "# Capital\n"), (f"{SITE}/y.md", "# Small\n")):
        staged_blob(world, repo, path, text)
    assert in_index(world, repo, "/x/#folder", "/x/#capital", "/y/#small", "/y/#capital") == {
        "/x/#folder": None, "/x/#capital": ANCHOR, "/y/#small": None, "/y/#capital": ANCHOR}


def test_of_two_paths_with_one_lower_case_name_the_first_in_byte_order_is_the_page(world):
    """site-links 2.2."""
    repo = site(world)
    staged_blob(world, repo, f"{SITE}/Zed.md", "# Later\n")
    staged_blob(world, repo, f"{SITE}/ZED.md", "# Earlier\n")
    assert in_index(world, repo, "/zed#earlier", "/zed#later") == {"/zed#earlier": None, "/zed#later": ANCHOR}


# -- C3: the ids a heading states ------------------------------------------------------------------------------------

@pytest.mark.parametrize("stated", ["{#caps}", "{ #caps }", "{: #caps .wide }"])
def test_an_id_its_heading_states_is_an_anchor_of_the_page(world, stated):
    """site-links C3: by a site address and by a path, the anchor of the heading's text still one."""
    repo = site(world, files={START: PAGES[START].replace("{#caps}", stated)})
    verdicts = judged(world, repo, "/guide/start/#caps", "guide/Start.md#caps", "/guide/start/#first-run",
                      "/guide/start/#nothing", "guide/Start.md#nothing")
    assert codes(verdicts) == {"/guide/start/#caps": None, "guide/Start.md#caps": None, "/guide/start/#first-run": None,
                               "/guide/start/#nothing": ANCHOR, "guide/Start.md#nothing": ANCHOR}


def test_a_bare_fragment_is_judged_on_the_file_itself_and_never_on_its_folders_index(world):
    """site-links C3: `#overview` is an anchor of the index beside it alone."""
    repo = site(world, files={START: PAGES[START] + "\n[a](#caps)\n[b](#overview)\n"})
    assert found(check(world, repo)) == [(ANCHOR, f"{START}:12:1")]


def test_without_a_site_a_heading_states_no_id(world):
    """site-links C3; one clone and one engine, before the key and after it, since the anchors of a file are kept by its
    bytes and those did not change."""
    repo = site(world, config=configuration())
    link = "guide/Start.md#caps"
    assert codes(judged(world, repo, link)) == {link: ANCHOR}
    world.git(repo, "reset", "-q", "--hard")
    lands_elsewhere(world, repo, {CONFIG: configuration([SITE])})
    assert codes(judged(world, repo, link)) == {link: None}
    world.git(repo, "reset", "-q", "--hard")
    lands_elsewhere(world, repo, {CONFIG: configuration()})
    assert codes(judged(world, repo, link)) == {link: ANCHOR}


@pytest.mark.parametrize("first", ["inside", "outside"])
def test_a_stated_id_is_no_anchor_for_a_link_from_outside_the_site(world, first):
    """site-links C3: from the root `README.md` the page has its headings' anchors alone. Both readings are asked of one
    engine, in either order, since they share the anchors kept for the page's bytes."""
    repo = site(world)
    texts = {"inside": {HOME: home("guide/Start.md#caps"), "README.md": "# Readme\n"},
             "outside": {HOME: home(), "README.md": f"[a]({START}#caps)\n[b]({START}#first-run)\n"}}
    expected = {"inside": [], "outside": [(ANCHOR, "README.md:1:1")]}
    for side in (first, *(side for side in texts if side != first)):
        write(repo, texts[side])
        world.git(repo, "add", "-A")
        assert found(check(world, repo)) == expected[side], side


@pytest.mark.parametrize("body", ["Text {#caps}\n", "```\n## Limits {#caps}\n```\n", "## Limits {#caps} and more\n",
                                  "## Limits {.caps}\n", "## Limits `{#caps}` ends\n"],
                         ids=["paragraph", "code-block", "not-at-the-end", "a-class", "in-code"])
def test_braces_elsewhere_than_at_the_end_of_a_heading_give_no_anchor(world, body):
    """site-links C3 and its grammar, section 2.2."""
    repo = site(world, files={START: f"# Start\n\n## Real {{#real}}\n\n{body}"})
    assert codes(judged(world, repo, "/guide/start/#real", "/guide/start/#caps")) == {
        "/guide/start/#real": None, "/guide/start/#caps": ANCHOR}
