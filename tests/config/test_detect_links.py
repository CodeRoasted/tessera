"""AC-172: discovered registries are drafted with their links unjudged (UG-1.2, UGD-2). `tessr init` writes
`check_links = false` for every registry it drafts at a folder a markdown file of which holds a link C5 would refuse, and
no line otherwise (ADR-26.2.21); `tessr setup detect` proposes it by the same rule for a registry the default branch does
not declare yet, and never touches a value written by hand. With it, `detect`'s
configuration line names the default branch the declared set was read from (AC-141's amended detect clause)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.world import local_repo_with, remove_tree, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "drafted"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
SPECS = ('\n[registries.specs]\nprefix = "SPX"\ntitle = "Specifications"\ncounter_start = 1\n\n'
         '[registries.specs.storage]\nkind = "directory"\npath = "docs/specs"\n')
PROPOSED = "+check_links = false"


def declared(repo: Path) -> dict:
    return tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]


def test_ac172_init_drafts_check_links_false_over_existing_documents_only(world):
    repo = world.repo("init-links")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# First\n\n[x](missing.md)\n")
    world.git(repo, "add", "docs")  # before a first commit, init finds its folders in the index (ADR-26.2.21)
    init = world.tessr(repo, "init", "--defaults", "--preset", "full", "--json")
    assert init.code == 0, init.out
    registries = declared(repo)
    assert registries["adr"].get("check_links") is False, registries["adr"]
    assert [key for key, table in registries.items() if "check_links" in table] == ["adr"], \
        f"a preset registry drafted over a folder holding no markdown file has no check_links line: {registries}"
    proposals = {item["registry"]: item for item in init.drafted()["proposals"]}
    assert proposals["adr"]["check_links"] is False, proposals
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    assert 'counter_start = 1\ncheck_links = false\n' in text.split("[registries.adr]", 1)[1], text
    (repo / ".tessera").rename(repo / "first-draft")
    human = world.tessr(repo, "init", "--defaults", "--preset", "full")
    assert "drafted adr at docs/adr: 1 file, {n:04}-{title}.md, links not judged" in human.out.splitlines(), human.out


@pytest.mark.parametrize("document", ["# First\n", "# First\n\n[this](0001-first.md) and [the web](https://example.org)\n"],
                         ids=["no-link", "links-that-land"])
def test_ac172_with_no_link_c5_would_refuse_init_drafts_no_check_links_line(world, document):
    """AC-172: with the dead link removed, the draft holds no `check_links` line, its headline does not end `links not
    judged`, and `tessr status` after the landing prints no `notice[links]` for `adr`; a link that lands, or an
    external one, is no link C5 would refuse."""
    repo = world.repo("init-no-links")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", document)
    world.git(repo, "add", "docs")
    init = world.tessr(repo, "init", "--defaults", "--preset", "full", "--json")
    assert init.code == 0, init.out
    assert [key for key, table in declared(repo).items() if "check_links" in table] == [], declared(repo)
    proposals = {item["registry"]: item for item in init.drafted()["proposals"]}
    assert proposals["adr"]["check_links"] is True, proposals["adr"]
    (repo / ".tessera").rename(repo / "first-draft")
    human = world.tessr(repo, "init", "--defaults", "--preset", "full")
    assert "drafted adr at docs/adr: 1 file, {n:04}-{title}.md" in human.out.splitlines(), human.out
    assert "links not judged" not in human.out, human.out
    remove_tree(repo / "first-draft")
    world.git(repo, "add", ".tessera", "docs")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    landed = world.tessr(repo, "init")
    assert landed.code == 0, landed.out + landed.err
    status = world.tessr(repo, "status")
    assert status.code == 0 and "notice[links]" not in status.out + status.err, status.out + status.err


def specs_repo(world, name: str, document: str = "# SPX-1 — One\n\n[x](missing.md)\n") -> tuple[Path, str]:
    """`notes` declared on the default branch; the working tree also declares `specs` over docs/specs/ holding one
    markdown file, `document`, not committed."""
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n"}, REGISTRIES, name=name)
    commit = world.git(repo, "rev-parse", "HEAD")
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/SPX-1.md", document)
    world.write_config(repo, REGISTRIES + SPECS, remote="")
    return repo, commit


def test_ac172_detect_proposes_check_links_for_a_declaration_in_flight(world):
    repo, commit = specs_repo(world, "detect-links")
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out
    added = [line for line in plan.json()["diff"].splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert added == [PROPOSED], f"only check_links is proposed, for specs alone: {plan.json()['diff']}"
    assert plan.json()["configuration"] == {"source": "worktree", "declared_from": commit}, plan.json()["configuration"]
    human = world.tessr(repo, "setup", "detect", "--plan")
    assert human.out.splitlines()[-1] == ("configuration: working tree (detect proposes against it); declared set from "
                                          f"default branch at {commit[:12]}"), human.out
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0 and declared(repo)["specs"]["check_links"] is False, applied.out
    assert "check_links" not in declared(repo)["notes"], declared(repo)
    assert world.tessr(repo, "setup", "detect", "--plan", "--json").json()["diff"] == "", "a second plan is empty"
    world.write_config(repo, REGISTRIES + SPECS, remote="")
    again = world.tessr(repo, "setup", "detect", "--plan", "--json").json()["diff"]
    assert [line for line in again.splitlines() if line.startswith("+") and not line.startswith("+++")] == [PROPOSED], \
        f"the line deleted by hand is proposed again until the declaration lands: {again}"


def test_ac172_detect_proposes_no_check_links_for_a_declaration_in_flight_holding_no_link_c5_would_refuse(world):
    """AC-172 by ADR-26.2.21's one rule: `specs` in flight over a document whose one link lands is proposed no line."""
    repo, _ = specs_repo(world, "detect-landing-link", "# SPX-1 — One\n\n[the note](../notes/NOTE-1.md)\n")
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert (plan.code, plan.json()["diff"]) == (0, ""), plan.out


def test_ac172_detect_never_proposes_it_for_a_declared_registry_nor_changes_a_hand_written_value(world):
    repo, _ = specs_repo(world, "detect-declared")
    world.write_config(repo, REGISTRIES + SPECS.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = true\n"),
                       remote="")
    assert world.tessr(repo, "setup", "detect", "--plan", "--json").json()["diff"] == "", "check_links = true written by hand"
    world.write_config(repo, REGISTRIES + SPECS, remote="")
    world.commit_all(repo, "declare specs")
    landed = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert (landed.json()["diff"], landed.json()["configuration"]["declared_from"]) == (
        "", world.git(repo, "rev-parse", "HEAD")), f"the default branch declares specs now: {landed.out}"
