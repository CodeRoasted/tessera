"""AC-369 (ADR-7.2, RUL-166.1): in text read whole, a script, a YAML file or a markdown file's front matter, no markup
exempts a token, so a padded id there may be a deliberate fixture: `E-CITE-PADDED` names the exclusion beside the
rewrite, and `tessr fix` plans no rewrite there, while `fix_plan.rewrites` still lists it. In a markdown file's body,
`E-CITE-PADDED` keeps `tessr fix`. `E-CITE-UNKNOWN`'s `next:` line is one action that names no exemption, wherever the
id stands: the fetch and the check above the Ledger view, else the correction; never a fixture, an example or a mint.

This file is in this repository's citation scope, which declares the fixture's prefix, so its source spells each token
with `@` for the prefix (`spelled`) and never holds one."""

from __future__ import annotations

from pathlib import Path

from support.check import offline
from support.fixing import offered
from support.paste import paste_defects
from support.world import local_repo_with, write_lf
from tessr.citations.directives import IGNORE

PREFIX = "ADR"
REGISTRIES = """\
schema = 14

[project]
name = "fixtures"

[registries.adr]
prefix = "@"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"
""".replace("@", PREFIX)
"""AC-369's registry `adr`, its files named `{n:03}-{title}.md`, so a token padded to 3 digits is `E-CITE-PADDED`."""
FIXTURE = f"if it is a fixture, write {IGNORE} <reason> on its line, or list its file in citations.exclude"


def spelled(text: str) -> str:
    return text.replace("@", PREFIX)


def entry(n: int) -> tuple[str, str]:
    return f"docs/adr/{n:03d}-d{n}.md", spelled(f"# @-{n} — D{n}\n\nBody.\n")


def granted(numbers: range | tuple[int, ...]) -> dict[str, str]:
    return dict(entry(n) for n in numbers)


def remote_clone(world) -> Path:
    """A clone of a remote whose `adr` Ledger grants `@-1` to `@-6`, its view fetched at counter 6."""
    remote = world.seeded_remote(REGISTRIES, granted(range(1, 7)))
    clone = world.clone(remote, "clone")
    adopted = world.tessr(clone, "adopt", "docs/adr", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    return clone


def written(world, repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, spelled(text))
        world.git(repo, "add", rel)


def by_location(world, repo: Path) -> dict[str, dict]:
    """The working tree's findings, by location, each with the rewrites `fix_plan.rewrites` lists for it."""
    return {error["location"]: error for error in offered(world, repo)}


READ_WHOLE = {"scripts/fixtures.py": 'PADDED = "@-006"\nSECTION = "@-006.2"\n',
              "config/fixtures.yaml": "padded: @-006\n",
              "docs/front.md": "---\nsee: @-006\n---\n# Front\n\nBody.\n"}
"""`@-006` in a script, a YAML file and a markdown file's front matter, and `@-006.2` in the script."""
PADDED_NEXT = spelled(f"if it means @-6, write @-6; {FIXTURE}")


def test_ac369_a_padded_id_in_text_read_whole_names_the_exclusion_and_fix_plans_no_rewrite(world):
    clone = remote_clone(world)
    written(world, clone, READ_WHOLE)
    found = by_location(world, clone)
    for location in ("scripts/fixtures.py:1:11", "config/fixtures.yaml:1:9", "docs/front.md:2:6"):
        assert (found[location]["code"], found[location]["next"]) == ("E-CITE-PADDED", PADDED_NEXT), found
        assert [(item["old"], item["new"]) for item in found[location]["rewrites"]] == [
            (spelled("@-006"), spelled("@-6"))], \
            f"fix_plan.rewrites lists the finding with its one rewrite:\n{found[location]}"
    section = found["scripts/fixtures.py:2:12"]
    assert section["code"] == "E-CITE-PADDED" and section["next"].endswith(f"; {FIXTURE}"), section
    plan = world.tessr(clone, "fix", "--plan", "--json").json()["fix_plan"]
    assert (plan["diff"], plan["planned"]) == ("", 0), f"tessr fix plans no rewrite in text read whole:\n{plan}"
    listed = {item["location"]: item["planned"] for item in plan["rewrites"]}
    assert listed["scripts/fixtures.py:1:11"] is False, plan["rewrites"]
    text = world.tessr(clone, "fix", "--plan").out
    assert "not planned (each offers a choice or no rewrite: tessr check lists them)" in text, text
    for error in found.values():
        assert paste_defects(error["next"]) == [], error["next"]


def test_ac369_a_padded_id_in_a_markdown_body_keeps_tessr_fix_which_rewrites_it(world):
    clone = remote_clone(world)
    written(world, clone, {"docs/notes.md": "# Notes\n\nAs @-006 says.\n"})
    found = by_location(world, clone)
    assert [(error["code"], error["next"]) for error in found.values()] == [("E-CITE-PADDED", "tessr fix")], found
    assert world.tessr(clone, "fix").code == 0
    assert (clone / "docs/notes.md").read_text("utf-8") == spelled("# Notes\n\nAs @-6 says.\n")


UNKNOWN_ABOVE = "tessr system fetch && tessr check --fetched"
"""The one action of an id above the Ledger view before a fetch, from a `check` of the working tree (ADR-26.2.24.7,
AC-369 as amended): the fetch, then the check that states it."""
GRANTS = ("fixture", "example", "tessr mint")
"""What no `next:` of `E-CITE-UNKNOWN` names (AC-369 as amended): the exemptions and the grant are in the code's
meaning, which `tessr explain E-CITE-UNKNOWN` prints."""


def assert_one_action(error: dict, expected: str) -> None:
    assert (error["code"], error["next"]) == ("E-CITE-UNKNOWN", expected), \
        f"code and next:\n  actual:   {(error['code'], error['next'])!r}\n  expected: {('E-CITE-UNKNOWN', expected)!r}"
    named = [word for word in GRANTS if word in error["next"]]
    assert named == [], f"the next: names {named}, which only tessr explain E-CITE-UNKNOWN names:\n{error['next']}"
    assert paste_defects(error["next"]) == [], error["next"]


def test_ac369_a_fake_id_above_the_view_in_text_read_whole_is_fetched_and_checked_again(world):
    clone = remote_clone(world)
    written(world, clone, {"scripts/fixtures.py": 'FAKE = "@-9999"\n'})
    with offline(world, clone):
        found = by_location(world, clone)
    assert_one_action(found["scripts/fixtures.py:1:9"], UNKNOWN_ABOVE)


def test_ac369_an_id_never_granted_below_the_counter_in_local_mode_is_corrected(world):
    repo = local_repo_with(world, granted((1, 2, 3, 4, 6)), REGISTRIES, "local", adopt=("docs/adr",))
    written(world, repo, {"scripts/fixtures.py": 'NEVER = "@-5"\n'})
    found = by_location(world, repo)
    assert list(found) == ["scripts/fixtures.py:1:10"], found
    assert_one_action(found["scripts/fixtures.py:1:10"], "correct the id")


def test_ac369_a_fake_id_above_the_view_in_a_markdown_body_is_fetched_and_checked_again(world):
    clone = remote_clone(world)
    written(world, clone, {"docs/notes.md": "# Notes\n\nSee @-9999 here.\n"})
    with offline(world, clone):
        found = by_location(world, clone)
    assert_one_action(found["docs/notes.md:3:5"], UNKNOWN_ABOVE)


def test_ac369_with_the_scripts_excluded_no_file_of_them_gives_a_finding(world):
    excluded = REGISTRIES + '\n[citations]\nexclude = ["scripts/**"]\n'
    repo = local_repo_with(world, granted(range(1, 7)), excluded, "excluded", adopt=("docs/adr",))
    written(world, repo, {"scripts/fixtures.py": 'PADDED = "@-006"\nFAKE = "@-9999"\n'})
    judged = world.tessr(repo, "check", "--json")
    assert (judged.code, judged.json()["errors"]) == (0, []), judged.out


UNKNOWN_ABOVE_IN_DEBT = UNKNOWN_ABOVE + " --debt"
"""The one action of an id above the Ledger view in a debt file before a fetch (ADR-26.2.24.7, AC-369 as amended on
2026-12-07): the fetch, then the check that states it and lists debt, the one listing that names the finding."""


def test_ac369_a_fake_id_above_the_view_in_a_debt_file_is_fetched_and_listed_as_debt_again(world):
    debt = REGISTRIES + '\n[citations]\ndebt = ["scripts/fixtures.py"]\n'
    remote = world.seeded_remote(debt, {**granted(range(1, 7)), "scripts/fixtures.py": spelled('FAKE = "@-9999"\n')})
    clone = world.clone(remote, "clone")
    adopted = world.tessr(clone, "adopt", "docs/adr", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    with offline(world, clone):
        listed = world.tessr(clone, "check", "--debt")
        payload = world.tessr(clone, "check", "--debt", "--json").json()
        staged = world.tessr(clone, "check", "--tree", "staged", "--debt", "--json").json()
    assert listed.code == 0, f"debt never refuses:\n{listed.out}{listed.err}"
    shown = listed.out + listed.err
    assert spelled("debt[E-CITE-UNKNOWN]: scripts/fixtures.py:1:9") in shown, shown
    nexts = [line.strip() for line in shown.splitlines() if line.strip().startswith("next: ")]
    assert nexts == [f"next: {UNKNOWN_ABOVE_IN_DEBT}"], \
        f"the debt finding's one next: ends --fetched --debt:\n  actual:   {nexts!r}\n{shown}"
    items = [(item["code"], item["location"], item["next"]) for item in payload["debt"]]
    assert items == [("E-CITE-UNKNOWN", "scripts/fixtures.py:1:9", UNKNOWN_ABOVE_IN_DEBT)], \
        f"--json's debt item holds the same next:\n  actual:   {items!r}"
    assert payload["errors"] == [], payload["errors"]
    routes = [item["next"] for item in staged["debt"]]
    assert routes == ["tessr system fetch && tessr check --tree staged --fetched --debt"], \
        f"the route keeps the --tree of the run:\n  actual:   {routes!r}"
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    again = world.tessr(clone, "check", "--fetched", "--debt", "--json")
    assert again.code == 0, f"the route, run as printed, exits 0:\n{again.out}{again.err}"
    after = [(item["code"], item["location"], item["message"], item["next"]) for item in again.json()["debt"]]
    assert after == [("E-CITE-UNKNOWN", "scripts/fixtures.py:1:9",
                      spelled("@-9999 was never allocated, though the ledgers were just fetched"), "correct the id")], \
        f"the route ends on the same finding, as fetched:\n  actual: {after!r}"
