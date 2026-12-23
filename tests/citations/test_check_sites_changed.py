"""Under `--changed`, and so in the commit hook, a site address is judged when any file it could name is added, moved or
deleted (site-links C10, `studies/adoption/designs/site-links-contract.md`, not minted): the page that a link names is no path
the link holds, so a rule that compares paths alone skips it."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import HOME, SITE, check, commit, found, line_of, refused, site, write
from support.world import World

TARGET, ANCHOR = "E-LINK-TARGET", "E-LINK-ANCHOR"
FAQ, GUIDE = f"{SITE}/faq.md", f"{SITE}/guide"
LINKS = ("/faq", "/guide/start/", "/guide/#overview")


def removed(*paths: str):
    return lambda world, repo: world.git(repo, "rm", "-q", *paths)


def renamed(old: str, new: str):
    return lambda world, repo: world.git(repo, "mv", old, new)


def added(path: str, text: str):
    def act(world: World, repo: Path) -> None:
        write(repo, {path: text})
        world.git(repo, "add", path)
    return act


def both(*acts):
    def act(world: World, repo: Path) -> None:
        for one in acts:
            one(world, repo)
    return act


@pytest.mark.parametrize(("act", "code", "link", "named"), [
    (removed(FAQ), TARGET, 0, "faq"),
    (renamed(f"{GUIDE}/Start.md", f"{GUIDE}/Begin.md"), TARGET, 1, "guide/start"),
    (added(f"{SITE}/guide.md", "# The guide\n"), ANCHOR, 2, f"{SITE}/guide.md"),
    (added(f"{GUIDE}/index.md", "# The guide\n"), ANCHOR, 2, f"{GUIDE}/index.md"),
    (added(f"{SITE}/GUIDE.md", "# The guide\n"), None, 2, ""),
    (removed(f"{GUIDE}/_index.md"), TARGET, 2, "guide"),
    (both(removed(FAQ), added(f"{SITE}/faq/README.md", "# Questions\n")), None, 0, ""),
    (added(f"{SITE}/other.md", "# Other\n"), None, 0, ""),
], ids=["page-deleted", "page-renamed", "page-added-before-the-index", "index-added-before-the-index",
        "lower-case-name-added-after-the-index", "index-deleted", "page-replaced-by-a-folder", "another-page-added"])
def test_the_hook_and_changed_give_the_findings_of_the_full_check(world, act, code, link, named):
    """site-links C10: `home.md` is never edited, and each act is staged alone."""
    repo = site(world, *LINKS)
    act(world, repo)
    assert HOME not in world.git(repo, "diff", "--cached", "--name-only").splitlines()
    full, changed = check(world, repo).json()["errors"], check(world, repo, "staged", "--changed").json()["errors"]
    expected = [] if code is None else [(code, line_of(link))]
    assert [(error["code"], error["location"]) for error in full] == expected, full
    assert changed == full, f"--changed gives {changed}\nand the full check {full}"
    if code is None:
        made = commit(world, repo)
        assert made.returncode == 0, made.stdout + made.stderr
    else:
        assert named in full[0]["message"], full
        assert refused(world, repo) == expected


def test_changed_still_leaves_alone_a_dead_link_no_change_touches(world):
    """site-links 2.2, "Under `--changed`": what is judged is what the change can have affected, and no more."""
    repo = site(world, *LINKS, "/gone/")
    added(f"{SITE}/other.md", "# Other\n")(world, repo)
    assert found(check(world, repo)) == [(TARGET, line_of(3))]
    assert found(check(world, repo, "staged", "--changed")) == []
