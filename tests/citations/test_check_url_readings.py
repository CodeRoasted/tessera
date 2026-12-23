"""The gate reads the two URL keys as the judged tree and as the Default branch write them, and a finding of either stands
(AC-draft-4ba790-8); each change of a key lands apart from a relocation, a declaration and a bump."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.bump import at_schema
from support.check import stamp_block
from support.urls import declaring, edited, errors, landed, located
from support.world import local_repo_with

BASE = """\
schema = 15

[project]
name = "readings"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
PLANS = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"
"""
P, N = "https://git.example/blob/{path}", "https://git.example/issues/{n}"
OLD = {"old.md": "# Old\n\n[a](https://git.example/blob/docs/lost.md)\n"}
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n"}
WITH_P, WITH_N, WITH_BOTH = declaring(BASE, [P]), declaring(BASE, notes=[N]), declaring(BASE, [P], notes=[N])
STAGED = ("check", "--tree", "staged")
DEAD, UNKNOWN = "E-LINK-TARGET", "E-CITE-UNKNOWN"
CONFIG = ".tessera/registries.toml"


def base_repo(world, files: dict[str, str] = OLD, name: str = "readings") -> Path:
    return local_repo_with(world, {**FILES, **files}, BASE, name=name, adopt=("docs/notes",))


def staged(world, repo: Path, registries: str | None = None, **files: str) -> Path:
    if registries is not None:
        world.write_config(repo, registries, remote="")
    for name, text in files.items():
        edited(repo, f"{name}.md", text)
    world.git(repo, "add", "-A")
    return repo


def judged(world, repo: Path, *options: str) -> list[tuple[str, str]]:
    result = world.tessr(repo, *STAGED, *options, "--json")
    assert result.code == (1 if errors(result) else 0), result.out
    return located(result)


def configuration_line(world, repo: Path, *argv: str) -> str:
    return stamp_block(world.tessr(repo, *(argv or STAGED), "--verbose").out).configuration or ""


def test_a_template_of_paths_shows_its_dead_links_on_the_branch_that_adds_it(world):
    # refs: AC-draft-4ba790-8
    repo = staged(world, base_repo(world), WITH_P)
    assert judged(world, repo, "--changed") == [(DEAD, "old.md:3")]
    line = configuration_line(world, repo)
    assert line.endswith("; both configurations read for links.urls"), line


def test_its_debt_lands_in_the_same_commit_and_with_nothing_else(world):
    # refs: AC-draft-4ba790-8
    repo = staged(world, base_repo(world), WITH_P + '\n[citations]\ndebt = ["old.md"]\n')
    result = world.tessr(repo, *STAGED, "--json")
    assert (result.code, errors(result), len(result.json().get("debt") or [])) == (0, [], 1), result.out
    staged(world, repo, other="# Other\n")
    assert judged(world, repo) == [(DEAD, "old.md:3")], "one more file, and the debt is not its own"
    world.git(repo, "rm", "-q", "--cached", "other.md")
    (repo / "other.md").unlink()
    world.git(repo, "commit", "-q", "-m", "the URLs and their debt")
    assert world.tessr(repo, "check", "--tree", "default").code == 0


def test_the_debt_of_a_first_landing_holds_no_finding_its_templates_did_not_give(world):
    # refs: AC-draft-4ba790-8
    """The record's 2.6: the tree's own debt entries hold for the findings its added templates alone give."""
    files = {"old.md": OLD["old.md"] + "\nNOTE-77\n"}
    repo = staged(world, base_repo(world, files), WITH_P + '\n[citations]\ndebt = ["old.md"]\n')
    assert judged(world, repo) == [(UNKNOWN, "old.md:5")]


def test_a_template_of_a_registry_places_no_id_elsewhere_until_it_has_landed(world):
    # refs: AC-draft-4ba790-8
    text = "# New\n\n[NOTE-41](https://git.example/issues/41)\n"
    repo = staged(world, base_repo(world, {}), WITH_N, new=text)
    assert judged(world, repo) == [(UNKNOWN, "new.md:3")]
    line = configuration_line(world, repo)
    assert line.endswith("; both configurations read for registries.notes.urls"), line
    world.git(repo, "rm", "-q", "--cached", "new.md")
    assert judged(world, repo) == []
    world.git(repo, "commit", "-q", "-m", "the URLs alone")
    world.git(repo, "add", "new.md")
    result = world.tessr(repo, *STAGED, "--json")
    assert (result.code, len(result.json().get("named_elsewhere", []))) == (0, 1), result.out


def test_a_template_removed_ends_its_excuses_at_once_and_its_findings_once_it_has_landed(world):
    # refs: AC-draft-4ba790-8
    repo = base_repo(world, {"plan.md": "# Plan\n\n[NOTE-40](https://git.example/issues/40)\n"})
    landed(world, repo, WITH_BOTH)
    assert judged(world, repo) == []
    staged(world, repo, WITH_P)
    assert judged(world, repo, "--changed") == [(UNKNOWN, "plan.md:3")]
    staged(world, repo, WITH_N, dead=OLD["old.md"])
    assert judged(world, repo) == [(DEAD, "dead.md:3")]
    staged(world, repo, BASE)
    line = configuration_line(world, repo)
    assert line.endswith("; both configurations read for links.urls, registries.notes.urls"), line


def test_a_new_registry_carries_its_own_templates(world):
    # refs: AC-draft-4ba790-8
    declared = declaring(BASE + PLANS, plans=["https://git.example/plans/{n}"])
    repo = staged(world, base_repo(world, {}), declared, plan="# Plan\n\n[PLAN-9](https://git.example/plans/9)\n")
    result = world.tessr(repo, *STAGED, "--json")
    assert (result.code, errors(result)) == (0, []), result.out
    assert [item["written"] for item in result.json().get("named_elsewhere", [])] == ["PLAN-9"], result.out


def test_with_both_configurations_equal_the_stamp_says_nothing_of_them(world):
    # refs: AC-draft-4ba790-8
    repo = base_repo(world, {})
    landed(world, repo, WITH_BOTH)
    for argv in (STAGED, ("check",), ("check", "--tree", "default")):
        assert "both configurations" not in world.tessr(repo, *argv, "--verbose").out
    edited(repo, "more.md", "# More\n")
    assert "both configurations" not in world.tessr(repo, "check", "--verbose").out


def test_a_change_of_a_key_beside_a_relocation_is_refused_and_its_next_lands(world):
    # refs: AC-draft-4ba790-8
    repo = base_repo(world, {})
    world.git(repo, "mv", "docs/notes", "docs/records")
    moved = BASE.replace('path = "docs/notes"', 'path = "docs/records"')
    both = declaring(moved, notes=[N])
    staged(world, repo, both)
    apart(world, repo, "E-CHECK-RELOCATE", "registries.notes.urls", "the relocation of notes", moved, both)


def test_a_change_of_a_key_beside_a_declaration_is_refused_and_its_next_lands(world):
    # refs: AC-draft-4ba790-8
    repo = staged(world, base_repo(world, {}), declaring(BASE + PLANS, [P]))
    apart(world, repo, "E-CHECK-DECLARE", "links.urls", "the declaration of plans", BASE + PLANS,
          declaring(BASE + PLANS, [P]))


def apart(world, repo: Path, code: str, key: str, part: str, first: str, both: str) -> None:
    """The refusal of two changes in one commit names both, and the two commits its `next:` names pass one by one."""
    result = world.tessr(repo, *STAGED, "--json")
    assert [(error["code"], error["location"]) for error in errors(result)] == [(code, CONFIG)], result.out
    said = errors(result)[0]["next"]
    assert key in said and part in said and said.index(part) < said.index(key), f"the order that lands: {said}"
    for registries in (first, both):
        staged(world, repo, registries)
        assert judged(world, repo) == [], said
        world.git(repo, "commit", "-q", "-m", "one part")


@pytest.mark.parametrize("text, key", [(WITH_P, "links.urls"), (WITH_N, "registries.notes.urls")],
                         ids=["a-path", "a-number"])
def test_a_change_of_a_key_beside_a_schema_bump_is_refused(world, text, key):
    # refs: AC-draft-4ba790-8
    repo = base_repo(world, {})
    at_schema(repo, 14)
    identity = f'\n[identity]\nbaseline = "{world.commit_all(repo, "the schema before")}"\n'
    world.write_config(repo, BASE + identity, remote="")
    at_schema(repo, 14)
    world.commit_all(repo, "the identity baseline")
    assert judged(world, staged(world, repo, BASE + identity)) == [], "the bump alone passes"
    staged(world, repo, text + identity)
    result = world.tessr(repo, *STAGED, "--json")
    assert [error["code"] for error in errors(result)] == ["E-CHECK-BUMP"], result.out
    assert key in errors(result)[0]["message"], errors(result)[0]
