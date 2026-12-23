"""A declaration names the folder from which the refused links that start with `/` land, one line, and declares no site
(site-links C8, section 2.5; `studies/adoption/designs/site-links-contract.md`, not minted). The doors here are `tessr init`
over numbered records and `tessr setup declare`; those of links alone are `tests/doors/test_cli_links_alone_sites.py`'s.

The contract names no field of `--json`, so its test looks for one object that holds the folder and the two counts."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from support.sites import CONFIG, HOME, PAGES, RECORD, RECORD_TEXT, SITE, clone_of, configuration, home, ok, project, shown
from support.world import Result, World

LINKS = ("/faq", "/guide/", "/gone/")
NOTES = {f"notes/{letter}{letter}.md": f"# Note {letter}\n" for letter in "abcdefghijklmnopqrstuvwxyz"}
SITE_PAGES = {path: PAGES[path] for path in (f"{SITE}/faq.md", f"{SITE}/guide/_index.md")}
THIRTY = {**NOTES, **SITE_PAGES, HOME: home(*LINKS), "notes/more.md": "# More\n"}
RECORDS = {"docs/adr/0001-a.md": "# A\n", "docs/adr/0002-b.md": "# B\n"}
DECLARE = ("setup", "declare", SITE, "--prefix", "DOC", "--debt", SITE)


def held(folder: str, landing: int, all_of_them: int, when: str = "") -> str:
    return (f"held: {landing} of {all_of_them} refused links that start with / land from {folder}: if a site serves that "
            f'folder as its root, {when}write sites = ["{folder}"] under [links] in .tessera/registries.toml, then run '
            "tessr fix")


def held_lines(result: Result) -> list[str]:
    """The lines that name a site's folder; each stands after every `debt:` line and before the first `next:`."""
    lines = result.out.splitlines()
    found = [at for at, line in enumerate(lines) if line.startswith("held: ") and "refused links that start with /" in line]
    for at in found:
        assert not any(line.startswith("debt: ") for line in lines[at:]), shown(result)
        assert not any(line.startswith("next: ") for line in lines[:at]), shown(result)
    return [lines[at] for at in found]


def objects(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from objects(item)


def undeclared(repo: Path) -> None:
    assert "sites" not in (repo / CONFIG).read_text("utf-8").replace("site/", ""), (repo / CONFIG).read_text("utf-8")


def test_the_fixture_holds_thirty_documents_with_no_digit_in_a_name():
    assert len(THIRTY) == 30 and not any(character.isdigit() for path in THIRTY for character in path)


def test_a_declaration_names_the_folder_its_count_and_the_two_steps(world):
    """site-links C8: the write, then the plan and its `--json`, which write nothing."""
    repo = clone_of(world, THIRTY)
    planned = ok(world.tessr(repo, *DECLARE, "--plan"))
    assert held_lines(planned) == [held(SITE, 2, 3)], shown(planned)
    answer = ok(world.tessr(repo, *DECLARE, "--plan", "--json")).json()
    assert any(SITE in item.values() and {2, 3} <= {value for value in item.values() if type(value) is int}
               for item in objects(answer)), f"no object holds {SITE}, 2 and 3: {answer}"
    assert not (repo / ".tessera").exists(), "a plan writes nothing"
    declared = ok(world.tessr(repo, *DECLARE))
    assert held_lines(declared) == [held(SITE, 2, 3)], shown(declared)
    undeclared(repo)


@pytest.mark.parametrize("argv", [("init", "--defaults"), ("init", "--plan")], ids=["defaults", "plan"])
def test_init_that_declares_a_registry_names_it_too(world, argv):
    """site-links 2.5, "by a declaration"; no line in the configuration it drafts or shows."""
    repo = clone_of(world, {**THIRTY, **RECORDS})
    drafted = ok(world.tessr(repo, *argv))
    assert held_lines(drafted) == [held(SITE, 2, 3)], shown(drafted)
    if argv[1] == "--defaults":
        undeclared(repo)
    else:
        assert not (repo / ".tessera").exists() and "\nsites = " not in drafted.out, shown(drafted)


def test_over_a_landed_configuration_the_line_says_when_to_write_it(world):
    """site-links C8, `once this declaration has landed, write`. The home page is debt already: a landed configuration
    judges its links, so the declaration asks nothing of its folder and `--debt` would answer nothing."""
    repo = project(world, configuration(debt=[HOME]), {**THIRTY, f"docs/adr/{RECORD}": RECORD_TEXT})
    declared = ok(world.tessr(repo, "setup", "declare", SITE, "--prefix", "DOC"))
    assert held_lines(declared) == [held(SITE, 2, 3, "once this declaration has landed, ")], shown(declared)
    landed = project(world, configuration([SITE], debt=[HOME]), {**THIRTY, f"docs/adr/{RECORD}": RECORD_TEXT}, "landed")
    declared = ok(world.tessr(landed, "setup", "declare", SITE, "--prefix", "DOC"))
    assert held_lines(declared) == [], shown(declared)


def test_the_repository_root_is_written_as_a_dot(world):
    """site-links C8: the three pages at the root. `/guide/` is then a folder that holds a file, so a path, and no refused
    link: two are refused, and one lands."""
    pages = {path.removeprefix(f"{SITE}/"): text for path, text in THIRTY.items()}
    repo = clone_of(world, pages)
    declared = ok(world.tessr(repo, "setup", "declare", "notes", "--prefix", "DOC", "--debt", "home.md"))
    assert held_lines(declared) == [held(".", 1, 2)], shown(declared)


def planned(world: World, name: str, files: dict[str, str]) -> list[str]:
    return held_lines(ok(world.tessr(clone_of(world, {**RECORDS, **files}, name), "init", "--plan")))


def test_no_line_where_no_link_that_starts_with_a_slash_lands_from_a_folder_above_its_file(world):
    """site-links C8: `/gone/` alone, no link that starts with `/`, and a page under a folder that is not above the file
    that links it. The first repository has the line, so the silence of the others is theirs."""
    assert planned(world, "lands", {**SITE_PAGES, HOME: home("/faq")}) == [held(SITE, 1, 1)]
    assert planned(world, "gone", {**SITE_PAGES, HOME: home("/gone/")}) == []
    assert planned(world, "relative", {**SITE_PAGES, HOME: home("missing.md", "nowhere/")}) == []
    assert planned(world, "beside", {"other/faq.md": "# Questions\n", HOME: home("/faq")}) == []


def test_the_folder_named_is_the_one_from_which_most_land_and_the_deepest_of_equals(world):
    """site-links 2.5: one line, never two."""
    both = {f"site/{name}.md": "# Page\n" for name in ("faq", "terms")}
    assert planned(world, "equal", {**both, **{f"{SITE}/{name}.md": "# Page\n" for name in ("faq", "terms")},
                                    HOME: home("/faq", "/terms")}) == [held(SITE, 2, 2)]
    assert planned(world, "most", {**both, f"{SITE}/faq.md": "# Page\n", HOME: home("/faq", "/terms")}) == [
        held("site", 2, 2)]
