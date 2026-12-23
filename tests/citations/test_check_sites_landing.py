"""How a change of `links.sites` is judged: an item loosens once it lands, a removed one tightens at once (site-links C4),
and a change of that list and of `citations.debt` alone is judged by its own two lists (C9). The criteria are those of
`studies/adoption/designs/site-links-contract.md`, by its labels: none is minted yet. The landing by `tessr init --links`
is `tests/doors/test_cli_links_alone_sites.py`'s."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import (CONFIG, HOME, PAGES, SITE, check, clone_of, commit, configuration, debt_of, found, home,
                           lands, lands_elsewhere, line_of, nexts, ok, passes, refused, site, table)
from support.world import World, write_lf

TARGET = "E-LINK-TARGET"
LINKS = ("/faq", "/guide/")
DEAD = [(TARGET, line_of(0)), (TARGET, line_of(1))]
OTHER = "docs/other.md"
"""A file with a link dead on any reading: its debt is never paid by a site."""
UNPAID = {OTHER: "# Other\n\n[x](gone.md)\n"}
README = {"README.md": "# Readme\n"}


def configured(world: World, repo: Path, text: str) -> None:
    write_lf(repo / CONFIG, text)
    world.git(repo, "add", CONFIG)


def readme_edited(world: World, repo: Path) -> None:
    write_lf(repo / "README.md", "# Readme\n\nEdited.\n")
    world.git(repo, "add", "README.md")


def indebted(world: World, name: str = "clone") -> Path:
    """C9's fixture: the site's root undeclared, `home.md` listed as debt for two links that are right on the site, and
    another file for one that is not."""
    return site(world, *LINKS, name=name, config=configuration(debt=[OTHER, HOME]), files={**UNPAID, **README})


# -- C4: an item loosens once landed, and its removal tightens at once ------------------------------------------------

def test_an_item_added_beside_a_document_counts_once_it_lands(world):
    """site-links C4. The full check refuses the link; the hook, which judges what a commit changes, lets through a dead
    link the Default branch holds already, today as then."""
    repo = site(world, "/faq", config=configuration(), files=README)
    assert found(check(world, repo, "default")) == [(TARGET, line_of(0))]
    configured(world, repo, configuration([SITE]))
    readme_edited(world, repo)
    assert found(check(world, repo)) == [(TARGET, line_of(0))]
    world.git(repo, "reset", "-q", "--hard")
    lands_elsewhere(world, repo, {CONFIG: configuration([SITE]), "README.md": "# Readme\n\nEdited.\n"})
    assert found(check(world, repo, "default")) == []


def test_an_item_removed_counts_at_once_alone_or_beside_a_document(world):
    """site-links C4."""
    repo = site(world, "/faq", files=README)
    assert found(check(world, repo)) == []
    configured(world, repo, configuration())
    assert found(check(world, repo)) == [(TARGET, line_of(0))]
    readme_edited(world, repo)
    assert found(check(world, repo)) == [(TARGET, line_of(0))]


def test_a_sites_folder_is_renamed_in_three_commits_each_green(world):
    """site-links C4: the new name added while no file has it, the files moved, the old name removed."""
    repo = site(world, "/faq")
    configured(world, repo, configuration([SITE, "site/web"]))
    lands(world, repo, "the new name")
    world.git(repo, "mv", SITE, "site/web")
    lands(world, repo, "the files")
    assert (repo / "site/web/home.md").is_file() and not (repo / SITE).exists()
    configured(world, repo, configuration(["site/web"]))
    lands(world, repo, "the old name")
    world.git(repo, "rm", "-q", "site/web/faq.md")
    assert found(check(world, repo)) == [(TARGET, "site/web/home.md:3:1")], "the new name is the one that judges"


# -- C9: a site and the debt it pays land in one commit ---------------------------------------------------------------

@pytest.mark.parametrize("changed", [(), ("--changed",)], ids=["whole", "changed"])
def test_a_site_change_is_judged_by_its_own_lists(world, changed):
    """site-links C9 and section 2.1, "judged whole with its own two lists, under `--changed` too": the item alone, with
    the paid entry left, is refused for that entry and for nothing else."""
    repo = indebted(world)
    configured(world, repo, configuration([SITE], debt=[OTHER]))
    assert found(check(world, repo, "staged", *changed)) == []
    configured(world, repo, configuration([SITE], debt=[OTHER, HOME]))
    assert [code for code, _ in found(check(world, repo, "staged", *changed))] == ["E-DEBT-STALE"]


def test_fix_removes_the_debt_a_site_pays_and_the_commit_leaves_the_default_branch_green(world):
    """site-links C9: `tessr fix` over the declared site removes the entry it pays and keeps the other."""
    repo = indebted(world)
    write_lf(repo / CONFIG, configuration([SITE], debt=[OTHER, HOME]))
    ok(world.tessr(repo, "fix"))
    assert debt_of(repo) == [OTHER] and table(repo)["links"] == {"sites": [SITE]}, table(repo)
    assert world.git(repo, "status", "--porcelain").split() == ["M", CONFIG], "fix wrote the configuration alone"
    world.git(repo, "add", CONFIG)
    lands(world, repo, "the site and the debt it pays")
    assert ok(world.tessr(repo, "check", "--tree", "default")).code == 0


def test_the_entry_left_is_refused_by_the_hook_and_its_next_line_repairs_it(world):
    """site-links C9: `E-DEBT-STALE`, `next: tessr fix`, run as printed."""
    repo = indebted(world)
    configured(world, repo, configuration([SITE], debt=[OTHER, HOME]))
    made = commit(world, repo)
    assert made.returncode != 0, "the hook let a paid entry through"
    printed = made.stdout + made.stderr
    assert "error[E-DEBT-STALE]" in printed and "E-LINK" not in printed, printed
    assert nexts(printed) == ["tessr fix"], printed
    ok(world.tessr(repo, "fix"))
    world.git(repo, "add", CONFIG)
    lands(world, repo, "as the next: line says")


def test_a_site_change_beside_a_document_is_judged_by_the_default_branch(world):
    """site-links C9: in the same commit, then on a branch whose earlier commit edits the document."""
    repo = indebted(world)
    configured(world, repo, configuration([SITE], debt=[OTHER]))
    readme_edited(world, repo)
    assert refused(world, repo) == DEAD
    world.git(repo, "reset", "-q", "--hard")
    world.git(repo, "switch", "-q", "-c", "work")
    readme_edited(world, repo)
    passes(world, repo, "the document")
    configured(world, repo, configuration([SITE], debt=[OTHER]))
    assert refused(world, repo) == DEAD


@pytest.mark.parametrize("other", ["untracked", "title"])
def test_a_change_of_another_key_makes_it_no_site_change(world, other):
    """site-links C9: a pattern added to `links.untracked`; and section 2.1, "only by items of `links.sites` and entries
    of `citations.debt`", any other key."""
    more = {"untracked": {"untracked": ["dist"]}, "title": {"title": "The decisions"}}[other]
    repo = indebted(world)
    configured(world, repo, configuration([SITE], debt=[OTHER]))
    assert found(check(world, repo)) == [], "the site change alone passes"
    configured(world, repo, configuration([SITE], debt=[OTHER], **more))
    assert set(DEAD) <= set(found(check(world, repo)))


def test_a_site_is_given_up_in_the_commit_that_lists_its_dead_links(world):
    """site-links C9, "Given up"."""
    repo = site(world, *LINKS)
    configured(world, repo, configuration())
    assert refused(world, repo) == DEAD
    configured(world, repo, configuration(debt=[HOME]))
    lands(world, repo, "the site given up")
    write_lf(repo / HOME, home(*LINKS) + "\nMore.\n")
    world.git(repo, "add", HOME)
    assert [item["code"] for item in check(world, repo).json()["debt"]] == [TARGET, TARGET]


def test_the_same_two_edits_pass_before_the_first_landing(world):
    """site-links C9: a drafted configuration, the site written into it, `tessr fix`, then the draft's own `next:`."""
    repo = clone_of(world, {**PAGES, HOME: home(*LINKS), "docs/adr/0001-a.md": "# A\n", "docs/adr/0002-b.md": "# B\n"})
    ok(world.tessr(repo, "init", "--defaults"))
    assert debt_of(repo) == [HOME]
    with (repo / CONFIG).open("ab") as file:
        file.write(f'\n[links]\nsites = ["{SITE}"]\n'.encode())
    ok(world.tessr(repo, "fix"))
    assert debt_of(repo) == [], table(repo)
    world.git(repo, "add", ".tessera")
    lands(world, repo, "Declare Tessera registries")
