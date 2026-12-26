"""AC-371 (ADR-26.2.24.1, RUL-167.1): a rewrite whose new text names an Entry the Judged tree reads removed or retired is
one of a choice, whatever finding offers it. `tessr fix` and `tessr sync` never write it, the finding's message names
the target's state, its `next:` offers the rewrite (and a retired Entry's recorded successor) for a person to choose,
and `fix_plan.rewrites` lists it `"planned": false`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.fixing import offered
from support.paste import paste_defects
from support.strangers import KINDS, WRITTEN, amended, loose
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.citations.directives import IGNORE

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "withheld"

[registries.dn]
prefix = "DN"
title = "Notes"
counter_start = 1
cite_policy = "strict"

[registries.dn.storage]
kind = "directory"
path = "docs/dn"
file_name = "{PREFIX}-{n:03}.md"
"""
NOTE = "# DN-{n} — Note {n}\n\nBody of note {n}.\n"
BODY = "# Notes\n\nSee DN-001, DN-002 and DN-003.\n"
LEFT = "(each offers a choice or no rewrite: tessr check lists them)"


def fixture(world) -> tuple[Path, str]:
    """AC-371's fixture in Local mode: `docs/dn` holds DN-1 to DN-3, a commit `<c>` deletes DN-1, then `dn` is declared
    and its Ledger created, which records DN-1 removed by `<c>`; DN-3 is retired with DN-2 as its successor. Returns
    the repository and `<c>`."""
    repo = world.repo("withheld")
    for n in (1, 2, 3):
        written(world, repo, f"docs/dn/DN-{n:03d}.md", NOTE.format(n=n))
    world.commit_all(repo, "three notes")
    world.git(repo, "rm", "-q", "docs/dn/DN-001.md")
    removing = world.commit_all(repo, "remove DN-1")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "declare dn")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    retired = world.tessr(repo, "retire", "--now", "DN-3", "--by", "DN-2")
    assert retired.code == 0, retired.out + retired.err
    return repo, removing


def written(world, repo: Path, rel: str, text: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / rel, text)
    world.git(repo, "add", rel)


def test_ac371_a_padded_id_onto_a_removed_or_retired_entry_names_its_state_and_is_never_planned(world):
    repo, removing = fixture(world)
    written(world, repo, "notes.md", BODY)
    found = offered(world, repo)
    assert [(error["code"], error["location"]) for error in found] == [
        ("E-CITE-PADDED", "notes.md:3:5"), ("E-CITE-PADDED", "notes.md:3:13"), ("E-CITE-PADDED", "notes.md:3:24")], found
    removed, granted, retired = found
    assert removed["message"] == (f"DN-001 reads as DN-1 but for the zeros of its number, so it cites nothing, and DN-1 "
                                  f"was removed by commit {removing[:12]}"), removed
    assert removed["next"] == ("if it means the removed DN-1, read it first, then write DN-1: tessr brief DN-1; if it "
                               "is an example, write it in a code span"), removed
    assert [item["new"] for item in removed["rewrites"]] == ["DN-1"], removed
    assert granted["next"] == "tessr fix", granted
    assert retired["message"].endswith(", and DN-3 is retired, superseded by DN-2"), retired
    assert retired["next"] == ("if it means the retired DN-3, write DN-3; if it means its successor, write DN-2; read "
                               "them first: tessr brief DN-3"), retired
    assert [item["new"] for item in retired["rewrites"]] == ["DN-3", "DN-2"], retired
    for error in found:
        assert paste_defects(error["next"]) == [], error["next"]


def test_ac371_fix_plans_the_granted_rewrite_alone_and_lists_the_others_unplanned(world):
    repo, _ = fixture(world)
    written(world, repo, "notes.md", BODY)
    plan = world.tessr(repo, "fix", "--plan")
    assert "-See DN-001, DN-002 and DN-003.\n+See DN-001, DN-2 and DN-003." in plan.out, plan.out
    assert f"fix: 1 planned, 2 not planned {LEFT}" in plan.out.splitlines(), plan.out
    listed = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["rewrites"]
    assert [(item["location"], [rewrite["new"] for rewrite in item["rewrites"]], item["planned"]) for item in listed] == [
        ("notes.md:3:5", ["DN-1"], False), ("notes.md:3:13", ["DN-2"], True),
        ("notes.md:3:24", ["DN-3", "DN-2"], False)], listed
    fixed = world.tessr(repo, "fix")
    assert f"fixed: 1 rewritten, 2 left {LEFT}" in fixed.out.splitlines(), fixed.out
    assert (repo / "notes.md").read_text("utf-8") == "# Notes\n\nSee DN-001, DN-2 and DN-003.\n"
    after = world.tessr(repo, "check", "--json").json()
    assert "E-CITE-REMOVED" not in {error["code"] for error in after["errors"]}, after["errors"]


def test_ac371_a_former_prefix_onto_a_removed_entry_is_withheld_and_the_granted_one_rewritten(world):
    repo, removing = fixture(world)
    world.write_config(repo, REGISTRIES.replace('prefix = "DN"', 'prefix = "NOTE"'), remote="")
    world.commit_all(repo, "rename the prefix")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    written(world, repo, "notes.md", "# Notes\n\nSee DN-1 and DN-2.\n")
    found = {error["location"]: error for error in offered(world, repo)}
    removed = found["notes.md:3:5"]
    assert removed["code"] == "E-CITE-STALE", removed
    assert removed["message"].endswith(f", and NOTE-1 was removed by commit {removing[:12]}"), removed
    assert removed["next"] == ("if it means the removed NOTE-1, read it first, then write NOTE-1: tessr brief "
                               "NOTE-1"), removed
    assert paste_defects(removed["next"]) == [], removed["next"]
    world.tessr(repo, "fix")
    assert (repo / "notes.md").read_text("utf-8") == "# Notes\n\nSee DN-1 and NOTE-2.\n"


def test_ac371_in_text_read_whole_the_example_clause_is_the_fixture_clause(world):
    repo, _ = fixture(world)
    written(world, repo, "config/notes.yaml", "see: DN-001\n")
    (error,) = offered(world, repo)
    assert error["code"] == "E-CITE-PADDED", error
    assert error["next"].endswith(f": tessr brief DN-1; if it is a fixture, write {IGNORE} <reason> on its line, or list "
                                  "its file in citations.exclude"), error
    assert paste_defects(error["next"]) == [], error["next"]


def test_ac371_sync_never_writes_a_former_prefix_onto_a_removed_entry(world):
    """`tessr sync` rewrites stale citations as `tessr fix` does (ADR-26.2.24.1): it leaves the one onto a removed
    entry."""
    repo, _ = fixture(world)
    world.write_config(repo, REGISTRIES.replace('prefix = "DN"', 'prefix = "NOTE"'), remote="")
    world.commit_all(repo, "rename the prefix")
    assert world.tessr(repo, "setup", "converge").code == 0
    written(world, repo, "notes.md", "# Notes\n\nSee DN-1 and DN-2.\n")
    synced = world.tessr(repo, "sync")
    assert synced.code == 0, synced.out + synced.err
    assert (repo / "notes.md").read_text("utf-8") == "# Notes\n\nSee DN-1 and NOTE-2.\n"


def test_ac371_a_retired_entrys_own_heading_is_never_withheld(world):
    """With the prefix changed, the retired DN-3's own title heading is `E-CITE-STALE` with the one rewrite `NOTE-3`,
    planned, the `next:` every `E-CITE-STALE` has; `tessr fix` rewrites it, and no finding offers `NOTE-2` there."""
    repo, _ = fixture(world)
    world.write_config(repo, REGISTRIES.replace('prefix = "DN"', 'prefix = "NOTE"'), remote="")
    world.commit_all(repo, "rename the prefix")
    assert world.tessr(repo, "setup", "converge").code == 0
    found = {error["location"]: error for error in offered(world, repo)}
    heading = found["docs/dn/DN-003.md:1:3"]
    assert (heading["code"], heading["next"], [item["new"] for item in heading["rewrites"]]) == (
        "E-CITE-STALE", "tessr fix", ["NOTE-3"]), heading
    listed = {item["location"]: item for item in world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["rewrites"]}
    assert listed["docs/dn/DN-003.md:1:3"]["planned"] is True, listed
    world.tessr(repo, "fix")
    assert (repo / "docs/dn/DN-003.md").read_text("utf-8").startswith("# NOTE-3 — Note 3\n")


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_the_successor_that_a_pushed_ledger_records_is_a_word_of_a_next(world, text):
    # refs: AC-draft-f3c4e1-1, AC-371, ADR-26.2.24.14
    """A Ledger's line of a successor holds no blank, and nothing else is asked of it, since anybody who can push writes it.
    It stops nothing: each command ends as it does with a successor of the usual kind."""
    repo, _ = fixture(world)
    written(world, repo, "notes.md", BODY)
    ref, commands = "refs/tessera/alloc/dn", (("check",), ("status",), ("fix", "--plan"), ("brief", "DN-3"), ("resolve", "DN-3"))
    codes = [world.tessr(repo, *argv).code for argv in commands]
    odd = "".join(text.split())
    world.git(repo, "update-ref", ref, amended(world, repo, world.git(repo, "rev-parse", ref), superseded=f"3\t{odd}\n"))
    assert [world.tessr(repo, *argv).code for argv in commands] == codes
    retired = offered(world, repo)[2]
    assert retired["next"].startswith("if it means the retired DN-3, write DN-3; ") and not loose(retired["next"]), retired
