"""`links.sites` where a repository checks links alone: the key beside `alone = true` (site-links C4), the line that names
the site's folder (C8) and the site declared after `tessr init --links` (C9), of
`studies/adoption/designs/site-links-contract.md`, not minted.

**These tests need another piece.** `tessr init --links`, the answer `links` and the key `links.alone` are those of the
piece `first-minute`, whose contract is on its own branch. Without it they fail at that door, for that reason, and prove
nothing of this one; the same three criteria are proved through the doors that exist by
`tests/doors/test_cli_sites_held.py`, `tests/config/test_config_sites.py` and `tests/citations/test_check_sites_landing.py`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import (CONFIG, HOME, PAGES, SITE, check, clone_of, debt_of, found, home, lands, nexts, ok, refused, shown,
                           table)
from support.terminal import POSIX_ONLY, Asked
from support.world import World, write_lf

NOTES = {f"notes/{letter}{letter}.md": f"# Note {letter}\n" for letter in "abcdefghijklmnopqrstuvwxyz"}
SITE_PAGES = {path: PAGES[path] for path in (f"{SITE}/faq.md", f"{SITE}/guide/_index.md")}
HELD = (f"held: 2 of 3 refused links that start with / land from {SITE}: if a site serves that folder as its root, write "
        f'sites = ["{SITE}"] under [links] in .tessera/registries.toml, then run tessr fix')
QUESTION = "Type adr, links, or a folder to declare; Enter writes nothing [nothing]"
"""The one question of `tessr init` where no folder holds numbered documents, by the contract of `first-minute`."""


def documents(*links: str) -> dict[str, str]:
    """C8's thirty documents, no digit in a name, the home page holding `links`."""
    return {**NOTES, "notes/more.md": "# More\n", **SITE_PAGES, HOME: home(*links)}


def links_door(world: World, repo: Path, *more: str):
    result = world.tessr(repo, "init", "--links", *more)
    assert "--links is no option of tessr init" not in result.err, "this build has no `tessr init --links`: see the module"
    return ok(result)


def placed(text: str) -> None:
    """`HELD` once in `text`, after the `debt:` line and before the `next:`."""
    lines = text.splitlines()
    assert lines.count(HELD) == 1, text
    at = lines.index(HELD)
    assert any(line.startswith("debt: ") for line in lines[:at]), text
    assert not any(line.startswith("next: ") for line in lines[:at]), text


def site_added(repo: Path) -> None:
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count("alone = true\n") == 1, text
    write_lf(repo / CONFIG, text.replace("alone = true\n", f'alone = true\nsites = ["{SITE}"]\n'))


def test_init_links_and_its_plan_name_the_folder_and_draft_no_site(world):
    """site-links C8, its first point."""
    repo = clone_of(world, documents("/faq", "/guide/", "/gone/"))
    placed(links_door(world, repo, "--plan").out)
    assert not (repo / ".tessera").exists()
    placed(links_door(world, repo).out)
    assert table(repo)["links"] == {"alone": True} and debt_of(repo) == [HOME], table(repo)


@POSIX_ONLY
def test_the_answer_links_prints_the_line_and_enter_prints_none_and_writes_nothing(world):
    """site-links C8, its first two points."""
    repo = clone_of(world, documents("/faq", "/guide/", "/gone/"))
    for answer in ("", "links"):
        terminal = Asked(world, repo, "init")
        terminal.answer(QUESTION, answer)
        done = terminal.finish()
        assert done.code == 0, done.shown()
        whole = bytes(terminal.shown).decode("utf-8")
        if answer:
            placed(whole)
        else:
            assert "refused links that start with /" not in whole and not (repo / ".tessera").exists(), whole


def test_the_key_beside_links_alone_is_valid(world):
    """site-links C4."""
    repo = clone_of(world, documents("/faq"))
    links_door(world, repo)
    site_added(repo)
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert (valid.code, valid.err) == (0, ""), shown(valid)


@pytest.mark.parametrize("landed", [False, True], ids=["before-the-first-landing", "once-landed"])
def test_a_site_declared_with_the_debt_it_pays(world, landed):
    """site-links C9 on its own fixture, that of C8 less `/gone/`, landed by `tessr init --links`; and given up again."""
    repo = clone_of(world, documents("/faq", "/guide/"))
    drafted = links_door(world, repo)
    assert debt_of(repo) == [HOME]
    if landed:
        assert nexts(drafted.out), shown(drafted)
        world.git(repo, "add", ".tessera")
        lands(world, repo, "links alone")
    site_added(repo)
    ok(world.tessr(repo, "fix"))
    assert debt_of(repo) == [], table(repo)
    world.git(repo, "add", ".tessera")
    lands(world, repo, "the site and the debt it pays")
    text = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, text.replace(f'sites = ["{SITE}"]\n', ""))
    world.git(repo, "add", CONFIG)
    assert [code for code, _ in refused(world, repo)] == ["E-LINK-TARGET", "E-LINK-TARGET"]
    assert found(check(world, repo, "default")) == []
