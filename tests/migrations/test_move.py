"""Relocating a registry's storage and turning a directory registry into a file registry, keeping every id
(GD-12.2 *A relocation*, GD-7.1 "bound (other kind)", GD-18.4, GD-18.2 pair 3; RUL-92): AC-125, AC-126,
and the gate that a citation with segments keeps its identity-judge verdict across both."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import stat
import sys
import tomllib
from pathlib import Path

import pytest

from support.check import stamp_block
from support.leading import CITES, PROSE, landing_place
from support.tense import assert_plan_then_write
from support.move import (AC_14, AC_DIRECTORY, CITING, GUIDE_FILES, GUIDE_NEW, GUIDE_README, GUIDE_REGISTRIES, SPEC_DOC,
                          criteria_repo, criterion, declare_file, errors, guide_repo, relocation_repo, write)
from support.strangers import MARK, unprinted
from support.world import local_repo_with, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

DEFAULT_CONFIGURATION = re.compile(r"configuration: default branch at [0-9a-f]{12}")


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def test_ac125_move_path_plans_and_applies(world):
    repo = relocation_repo(world)
    ledgers = refs(world, repo)
    status = world.git(repo, "status", "--porcelain")
    plan = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", "--plan", "--json")
    assert plan.code == 0, plan.err
    payload = plan.json()
    assert payload["moves"] == [{"from": "spec/PLN-1.md", "to": "docs/spec/PLN-1.md"}], payload
    changed = [line for line in payload["diff"].splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    assert changed == ['-path = "spec"', '+path = "docs/spec"'], f"no exclude names spec/: {payload['diff']}"
    assert (world.git(repo, "status", "--porcelain"), refs(world, repo)) == (status, ledgers), "a plan writes nothing"
    applied = world.tessr(repo, "registry", "move", "baseline", "--path", "docs/baseline", "--json")
    assert applied.code == 0, applied.err
    assert sorted(move["to"] for move in applied.json()["moves"]) == [
        "docs/baseline/RUN-1.md", "docs/baseline/b1/raw/out.txt"], applied.out
    registries = (repo / ".tessera/registries.toml").read_text("utf-8")
    assert 'exclude = ["docs/baseline/*/raw/**"]' in registries, registries
    assert tomllib.loads(registries)["registries"]["baseline"]["storage"] == {
        "kind": "directory", "path": "docs/baseline"}, registries
    assert not (repo / "baseline").exists() and (repo / "docs/baseline/b1/raw/out.txt").is_file()
    assert refs(world, repo) == ledgers, "move --apply touches no ledger ref"
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "main"), "never commits"
    again = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec")
    assert again.code == 0, f"a second move adds to the first's configuration change: {again.err}"
    staged = world.tessr(repo, "check", "--verbose", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), staged.err
    assert stamp_block(staged.out).configuration == "configuration: staged (relocates baseline, spec)", staged.out
    payload = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert payload["configuration"] == {"source": "tree", "tree": "staged", "relocates": ["baseline", "spec"],
                                        "baseline": None}, payload
    world.git(repo, "commit", "-q", "-m", "relocate spec and baseline")
    for tree in ("default", "HEAD"):
        landed = world.tessr(repo, "check", "--verbose", "--tree", tree)
        assert (landed.code, landed.err) == (0, ""), f"--tree {tree}: {landed.err}"
        stamped = stamp_block(landed.out)
        assert stamped.ledgers and DEFAULT_CONFIGURATION.fullmatch(stamped.configuration or ""), \
            f"--tree {tree}: the stamp names the default branch: {landed.out!r}"
    resolved = world.tessr(repo, "resolve", "PLN-1.storage", "--json")
    assert (resolved.code, resolved.json()["path"], resolved.json()["state"]) == (0, "docs/spec/PLN-1.md", "bound"), \
        resolved.out


def staged_relocation(world, name: str) -> Path:
    repo = relocation_repo(world, name)
    for key, target in (("spec", "docs/spec"), ("baseline", "docs/baseline")):
        assert world.tessr(repo, "registry", "move", key, "--path", target).code == 0
    return repo


def test_ac125_a_relocation_lands_alone(world):
    changes = {
        "a registry title": (".tessera/registries.toml", 'title = "Specifications"', 'title = "Specs"',
                             "registries.spec.title"),
        "another exclude": (".tessera/registries.toml", '"docs/baseline/*/raw/**"',
                            '"docs/baseline/*/raw/**", "notes/**"', "citations.exclude"),
        "a file name": (".tessera/registries.toml", 'path = "docs/spec"\n',
                        'path = "docs/spec"\nfile_name = "{PREFIX}-{n}.md"\n', "registries.spec.storage.file_name"),
    }
    for name, (label, old, new, what) in changes.items():
        repo = staged_relocation(world, name.replace(" ", "-"))
        text = (repo / label).read_text("utf-8")
        assert text.count(old) == 1, text
        write_lf(repo / label, text.replace(old, new))
        world.git(repo, "add", label)
        refused = world.tessr(repo, "check", "--tree", "staged", "--json")
        payload = refused.json()
        assert (refused.code, [(e["code"], e["location"]) for e in payload["errors"]], payload["arms_run"]) == (
            1, [("E-CHECK-RELOCATE", ".tessera/registries.toml")], ["C1"]), f"{name}: {refused.out}"
        assert what in payload["errors"][0]["message"], f"{name}: {payload['errors'][0]['message']}"
        human = world.tessr(repo, "check", "--tree", "staged")
        assert human.out.splitlines()[:2] == ["1 finding in 1 file",
                                              "not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (a relocation changes more than the storage)"], \
            f"{name}: {human.out}"


def test_ac125_a_relocation_never_combines_with_a_schema_bump(world):
    repo = relocation_repo(world, "bump")
    previous, current = f"schema = {SCHEMA_VERSION - 1}", f"schema = {SCHEMA_VERSION}"
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace(current, previous, 1))
    world.commit_all(repo, f"the default branch at schema {SCHEMA_VERSION - 1}")
    write_lf(path, path.read_text("utf-8").replace(previous, current, 1).replace('path = "spec"', 'path = "docs/spec"'))
    world.git(repo, "mv", "spec", "docs/spec")
    world.git(repo, "add", ".tessera")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = refused.json()
    assert (refused.code, [(e["code"], e["location"]) for e in payload["errors"]], payload["arms_run"]) == (
        1, [("E-CHECK-RELOCATE", ".tessera/registries.toml")], ["C1"]), refused.out
    assert f"the schema from {SCHEMA_VERSION - 1} to {SCHEMA_VERSION}" in payload["errors"][0]["message"], payload


def test_ac125_a_file_left_behind_reads_unbound(world):
    repo = relocation_repo(world, "behind")
    write(repo, {"spec/PLN-2.md": "# PLN-2 — Second\n\nBody.\n"})
    world.commit_all(repo, "a second specification")
    assert world.tessr(repo, "adopt", "spec/PLN-2.md").code == 0
    assert world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec").code == 0
    (repo / "spec").mkdir()
    world.git(repo, "mv", "docs/spec/PLN-2.md", "spec/PLN-2.md")
    result = world.tessr(repo, "check", "--tree", "staged")
    assert (result.code, errors(result)) == (1, [("E-ENTRY-UNBOUND", "docs/spec/PLN-2.md")]), result.err


def test_ac125_move_path_refusals(world):
    repo = relocation_repo(world, "refusals")
    inside = world.tessr(repo, "registry", "move", "spec", "--path", "baseline/spec", "--plan")
    assert (inside.code, errors(inside)) == (1, [("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.spec.storage.path")]), \
        inside.err
    assert "storage paths overlap" in inside.err, inside.err
    under = world.tessr(repo, "registry", "move", "spec", "--path", ".tessera/spec", "--plan")
    assert under.code == 1 and "E-CONFIG-" in under.err, under.err
    write(repo, {"spec/PLN-1.md": SPEC_DOC + "\nAn uncommitted line.\n"})
    dirty = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", "--plan")
    assert (dirty.code, [code for code, _ in errors(dirty)]) == (1, ["E-REWRITE-DIRTY"]), dirty.err
    world.git(repo, "checkout", "--", "spec/PLN-1.md")
    write(repo, {"spec/draft.md": "# A draft\n"})
    world.git(repo, "add", "--", "spec/draft.md")
    unregistered = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", "--plan")
    assert (unregistered.code, [code for code, _ in errors(unregistered)]) == (1, ["E-MIGRATE-STATE"]), \
        unregistered.err
    world.git(repo, "rm", "-q", "-f", "--", "spec/draft.md")
    write(repo, {"docs/spec/PLN-1.md": "# Another file\n"})
    world.commit_all(repo, "a tracked file at the target")
    occupied = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", "--plan")
    assert (occupied.code, errors(occupied)) == (1, [("E-MIGRATE-TARGET", "docs/spec/PLN-1.md")]), occupied.err
    assert "next: choose another target or move what is there" in occupied.err, occupied.err


def test_ac125_an_uncommitted_configuration_edit_refuses_the_move(world):
    """The move rewrites the storage table of `.tessera/registries.toml`, so an uncommitted edit of any other
    key of that file refuses it `E-REWRITE-DIRTY` at that file, writing nothing, whether or not an earlier move's
    uncommitted relocation is in the file beside it."""
    alone = relocation_repo(world, "edited")
    retitled = (".tessera/registries.toml", 'title = "Specifications"', 'title = "Specs"')
    for repo, earlier in ((alone, None), (relocation_repo(world, "relocated-and-edited"), ("baseline", "docs/baseline"))):
        if earlier is not None:
            assert world.tessr(repo, "registry", "move", earlier[0], "--path", earlier[1]).code == 0
        path, old, new = retitled
        text = (repo / path).read_text("utf-8")
        assert text.count(old) == 1, text
        write_lf(repo / path, text.replace(old, new))
        before = world.git(repo, "status", "--porcelain")
        for mode in (("--plan",), ()):
            dirty = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", *mode)
            assert (dirty.code, errors(dirty)) == (1, [("E-REWRITE-DIRTY", ".tessera/registries.toml")]), \
                f"earlier move {earlier}, {mode}: {dirty.err}"
            assert world.git(repo, "status", "--porcelain") == before, f"a refused {mode} wrote a file"


def test_ac125_resolve_brief_and_hover_judge_with_the_relocation(world):
    """During a relocation, before it lands, `resolve --tree staged` of a moved entry answers bound at its new path,
    as `check --tree staged` judges it; `brief` and the LSP door's hover of the working tree agree."""
    from support.lsp import Session
    repo = relocation_repo(world, "judged")
    assert world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec").code == 0
    assert world.tessr(repo, "check", "--tree", "staged").code == 0
    for tree in ("staged", "worktree"):
        resolved = world.tessr(repo, "resolve", "PLN-1.storage", "--tree", tree, "--json")
        assert (resolved.code, resolved.json().get("path"), resolved.json().get("state")) == (
            0, "docs/spec/PLN-1.md", "bound"), f"--tree {tree}: {resolved.out}{resolved.err}"
    briefed = world.tessr(repo, "brief", "PLN-1.storage", "--json")
    assert briefed.code == 0, briefed.err
    assert briefed.json()["node"]["path"] == "docs/spec/PLN-1.md", briefed.out
    session = Session(world, repo)
    hover = session.request("textDocument/hover", session.at("docs/plan.md", 2, 5))
    card = hover["contents"]["value"]
    assert card.split("\n")[2] == "`spec` (Specifications) · docs/spec/PLN-1.md:5 · bound", card
    session.close()


# -- the identity gate (AC-125, AC-126) -----------------------------------------------------------------------

def verdicts(world, repo: Path, tree: str) -> list[tuple[str, str, str]]:
    payload = world.tessr(repo, "check", "--tree", tree, "--json").json()
    return [(error["code"], error["location"], error["message"]) for error in payload["errors"]]


def test_gate_a_relocation_keeps_every_identity_verdict(world):
    """A citation renamed in place since it was written (E-CITE-STALE) and one whose section lost its title and body
    (E-CITE-IDENTITY) keep the same verdict, word for word, across the relocation, staged and landed."""
    repo = relocation_repo(world, "gate")
    write(repo, {"spec/PLN-1.md": SPEC_DOC.replace("## Storage", "## Layout").replace(
        "## Naming\n\nNames are chosen by a template.", "## Templates\n\nA template renders names.")})
    world.commit_all(repo, "rename and rewrite two cited sections")
    before = verdicts(world, repo, "HEAD")
    assert [code for code, _, _ in before] == ["E-CITE-IDENTITY", "E-CITE-STALE"], before
    assert world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec").code == 0
    assert verdicts(world, repo, "staged") == before
    world.git(repo, "commit", "-q", "-m", "relocate spec")
    assert verdicts(world, repo, "HEAD") == before
    assert verdicts(world, repo, "default") == before


def test_ac126_a_directory_registry_becomes_a_file_registry(world):
    repo = criteria_repo(world)
    ledgers = refs(world, repo)
    declare_file(repo)
    plan = world.tessr(repo, "registry", "migrate", "acceptance", "--plan", "--json")
    assert plan.code == 0, plan.err
    payload = plan.json()
    diff = payload["diff"]
    rows = re.findall(r"^\+## (CRIT-\d+) — ", diff, re.M)
    assert rows == [f"CRIT-{number}" for number in range(1, 31)], f"rows in id order: {rows}"
    assert "+# Acceptance criteria\n" in diff and "+### Alpha {#a}\n" in diff and "+#### Beta detail\n" in diff, diff
    assert len(re.findall(r"^\+\+\+ /dev/null|^\+\+\+ b/docs/acceptance/CRIT-\d+\.md", diff, re.M)) == 30, diff
    assert payload["rewrites"] == [], payload
    assert refs(world, repo) == ledgers
    applied = world.tessr(repo, "registry", "migrate", "acceptance", "--json")
    assert applied.code == 0, applied.err
    assert not (repo / "docs/acceptance").exists(), "the 30 entry files are deleted"
    assert refs(world, repo) == ledgers, "migrate --apply touches no ledger ref"
    world.git(repo, "add", "-A", ".tessera", "docs")
    staged = world.tessr(repo, "check", "--verbose", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), staged.err
    assert stamp_block(staged.out).configuration == "configuration: staged (relocates acceptance)", staged.out
    world.git(repo, "commit", "-q", "-m", "acceptance becomes one file")
    assert world.tessr(repo, "check", "--tree", "default").code == 0
    anchored = world.tessr(repo, "resolve", "CRIT-14.a", "--json").json()
    assert (anchored["path"], anchored["row"], anchored["state"], anchored["recorded_as"]) == (
        "docs/acceptance-criteria.md", "CRIT-14", "other-kind", "CRIT-14.md"), anchored
    section = (repo / "docs/acceptance-criteria.md").read_bytes()[anchored["bytes"][0]:anchored["bytes"][1]]
    assert section.startswith(b"### Alpha {#a}"), section
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.err
    moves = synced.json()["moves"]
    assert [(move["id"], move["from"], move["to"]) for move in moves] == [
        (f"CRIT-{number}", f"CRIT-{number}.md", f"docs/acceptance-criteria.md#CRIT-{number}") for number in range(1, 31)], moves
    assert synced.json()["mappings"] == [], "sync grants no number"
    for number in range(1, 31):
        resolved = world.tessr(repo, "resolve", f"CRIT-{number}", "--json").json()
        assert (resolved["state"], resolved["row"]) == ("bound", f"CRIT-{number}"), resolved
    assert world.tessr(repo, "check", "--tree", "default").code == 0
    minted = world.tessr(repo, "mint", "acceptance", "Thirty-first", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "CRIT-31"), minted.out
    target = repo / "docs/acceptance-criteria.md"
    write_lf(target, target.read_text("utf-8") + "\n## CRIT-99 — Never allocated\n\nGhost.\n")
    world.git(repo, "add", "docs")
    ghost = world.tessr(repo, "check", "--tree", "staged")
    assert (ghost.code, errors(ghost)) == (1, [("E-ENTRY-UNREGISTERED", "docs/acceptance-criteria.md:137:4")]), \
        f"a never-allocated row is one defect, reported once: {ghost.err}"
    unfinished = world.tessr(repo, "check", "--tree", "worktree")
    assert (unfinished.code, unfinished.err) == (1, ghost.err.replace("tessr: error[E-ENTRY-UNREGISTERED]: ",
                                                                  "tessr: notice[unfinished]: E-ENTRY-UNREGISTERED: ")), \
        f"a never-allocated row is an unfinished finding in the working tree, its finding a notice (AC-350): {unfinished.err}"
    assert world.tessr(repo, "resolve", "CRIT-99").code == 1, "a row stating a number never allocated binds to nothing"


def test_ac126_refusals(world):
    unnumbered = criteria_repo(world, "unnumbered")
    write(unnumbered, {"docs/acceptance/notes.md": "# Notes on criteria\n\nBody.\n"})
    world.commit_all(unnumbered, "an unnumbered criterion")
    assert world.tessr(unnumbered, "adopt", "docs/acceptance/notes.md").code == 0
    declare_file(unnumbered)
    refused = world.tessr(unnumbered, "registry", "migrate", "acceptance", "--plan")
    assert (refused.code, [code for code, _ in errors(refused)]) == (1, ["E-MIGRATE-STATE"]), refused.err
    assert "docs/acceptance/notes.md" in refused.err, refused.err
    deep = criteria_repo(world, "deep", {"docs/acceptance/CRIT-7.md": "# CRIT-7 — Deep\n\n###### Six\n\nBody.\n"})
    declare_file(deep)
    refused = world.tessr(deep, "registry", "migrate", "acceptance", "--plan")
    assert (refused.code, errors(refused)) == (1, [("E-MIGRATE-FORM", "docs/acceptance/CRIT-7.md:3:1")]), refused.err
    assert refused.err.splitlines()[1] == ("  next: write that heading at level 5 or above and commit it, then plan "
                                           "again; to list each citation its new address breaks: tessr check"), refused.err
    for heading in ("# CRIT-7", "# CRIT-7 —", "# 7:"):
        untitled = criteria_repo(world, f"untitled-{len(heading)}", {"docs/acceptance/CRIT-7.md": f"{heading}\n\nBody.\n"})
        declare_file(untitled)
        refused = world.tessr(untitled, "registry", "migrate", "acceptance", "--plan")
        assert (refused.code, errors(refused)) == (1, [("E-MIGRATE-FORM", "docs/acceptance/CRIT-7.md")]), (
            f"{heading!r}, an empty name title: {refused.err}")
    occupied = criteria_repo(world, "occupied", {"docs/acceptance-criteria.md": "# Something else\n"})
    declare_file(occupied)
    refused = world.tessr(occupied, "registry", "migrate", "acceptance", "--plan")
    assert (refused.code, errors(refused)) == (1, [("E-MIGRATE-TARGET", "docs/acceptance-criteria.md")]), refused.err
    assert "next: choose another target or move what is there" in refused.err, refused.err


def test_gate_a_kind_change_keeps_every_identity_verdict(world):
    """A citation of a section renamed since it was written (E-CITE-STALE) keeps its verdict, word for word, across the
    change of kind, staged, landed and synced; the two citations that resolve stay clean."""
    repo = criteria_repo(world, "kind-gate")
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Gamma\n")})
    world.commit_all(repo, "rename a cited section")
    before = verdicts(world, repo, "HEAD")
    assert [(code, location) for code, location, _ in before] == [("E-CITE-STALE", "notes.md:3:16")], before
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A", ".tessera", "docs")
    assert verdicts(world, repo, "staged") == before
    world.git(repo, "commit", "-q", "-m", "acceptance becomes one file")
    assert verdicts(world, repo, "HEAD") == before
    assert world.tessr(repo, "sync").code == 0
    assert verdicts(world, repo, "default") == before


def test_gate_a_kind_change_in_the_working_tree_keeps_every_identity_verdict(world):
    """The same verdicts, word for word, with the change of kind in the working tree alone, nothing staged: the
    index's state of each cited entry is read under the index's own declaration, the directory, and the working
    tree's under its own, the file."""
    repo = criteria_repo(world, "kind-worktree")
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Gamma\n")})
    world.commit_all(repo, "rename a cited section")
    before = verdicts(world, repo, "HEAD")
    assert [(code, location) for code, location, _ in before] == [("E-CITE-STALE", "notes.md:3:16")], before
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    assert world.git(repo, "diff", "--cached", "--name-only") == "", "the premise: nothing staged"
    assert verdicts(world, repo, "worktree") == before



def test_ac126_a_change_of_kind_after_a_prefix_change_binds_every_row(world):
    """`acceptance` takes the prefix `REQ` (its tokens rewritten by `tessr fix`, converged, so the Ledger records `CRIT`
    as a former prefix), its files keeping their names `CRIT-n.md`; then it becomes one file, `registry migrate`
    writing each row as `## REQ-n — <title>`. Every row states its Entry's number, so the staged tree binds all 30, as
    it does with no prefix change; refused instead with `E-ENTRY-UNBOUND` for each, "the ledger records it as
    CRIT-n.md, a locator of the other storage kind, and no candidate states its number"."""
    repo = criteria_repo(world, "kind-after-prefix")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    assert world.tessr(repo, "fix", "--json").code == 0
    world.commit_all(repo, "CRIT becomes REQ")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (result.code, result.json()["errors"]) == (0, []), result.out


PREFIX_IN_FLIGHT = (1, [("E-MIGRATE-STATE", ".tessera/registries.toml#registries.acceptance.prefix")])
PREFIX_IN_FLIGHT_NEXT = "  next: land the prefix change alone first, then plan again"


def declare_prefix(repo: Path, prefix: str) -> None:
    registries = repo / ".tessera/registries.toml"
    text = registries.read_text("utf-8")
    assert text.count('prefix = "CRIT"') == 1, text
    write_lf(registries, text.replace('prefix = "CRIT"', f'prefix = "{prefix}"'))


def assert_refused_in_flight(world, repo: Path) -> None:
    """`registry migrate acceptance`, with `--plan` and without, refuses the prefix in flight and writes nothing: the
    working tree, the git index and every ref byte-unchanged."""
    for verb in (("--plan",), ()):
        before = git_state(world, repo)
        before["all refs"] = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
        refused = world.tessr(repo, "registry", "migrate", "acceptance", *verb)
        assert (refused.code, errors(refused)) == PREFIX_IN_FLIGHT, f"migrate {verb}: {refused.code}\n{refused.err}"
        assert refused.err.splitlines()[1] == PREFIX_IN_FLIGHT_NEXT, refused.err
        after = git_state(world, repo)
        after["all refs"] = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
        assert after == before, f"migrate {verb} wrote while it refused the prefix in flight"


def test_ac126_a_prefix_change_in_flight_refuses_the_migration(world):
    """The working tree declares `acceptance` under `REQ` beside its change of kind, the default branch under `CRIT`:
    the migration would write rows no gate passes (ADR-8.2), so it refuses, uncommitted and on a branch alike."""
    repo = criteria_repo(world, "prefix-in-flight")
    declare_file(repo)
    declare_prefix(repo, "REQ")
    assert_refused_in_flight(world, repo)
    world.git(repo, "checkout", "-q", "--", ".tessera/registries.toml")
    world.git(repo, "checkout", "-q", "-b", "prefix")
    declare_prefix(repo, "REQ")
    assert world.tessr(repo, "fix", "--json").code == 0
    world.commit_all(repo, "CRIT becomes REQ, on a branch the default branch does not hold")
    assert world.git(repo, "rev-parse", "main") != world.git(repo, "rev-parse", "HEAD"), "the premise: not landed"
    declare_file(repo)
    assert_refused_in_flight(world, repo)


def test_ac126_a_landed_prefix_not_converged_writes_rows_in_it_less_the_old_id(world):
    """`REQ` landed on the default branch, not converged, the Entry files still headed `# CRIT-<n> — Criterion <n>`
    and one `# CRIT-14: Criterion 14`: every row is `## REQ-<n> — Criterion <n>`, the old id dropped from its title,
    and the staged tree binds all 30 Entries."""
    repo = criteria_repo(world, "prefix-landed", {"docs/acceptance/CRIT-14.md": AC_14.replace(
        "# CRIT-14 — Criterion 14", "# CRIT-14: Criterion 14")})
    declare_prefix(repo, "REQ")
    world.commit_all(repo, "CRIT becomes REQ, landed and not converged")
    heading = (repo / "docs/acceptance/CRIT-3.md").read_text("utf-8").splitlines()[0]
    assert heading == "# CRIT-3 — Criterion 3", f"the premise: the files keep their old id lead, {heading!r}"
    declare_file(repo)
    plan = world.tessr(repo, "registry", "migrate", "acceptance", "--plan", "--json")
    assert plan.code == 0, plan.err
    rows = re.findall(r"^\+## (.*)$", plan.json()["diff"], re.M)
    expected = [f"REQ-{number} — Criterion {number}" for number in range(1, 31)]
    assert rows == expected, f"rows\n  {rows}\nexpected\n  {expected}"
    applied = world.tessr(repo, "registry", "migrate", "acceptance", "--json")
    assert applied.code == 0, applied.err
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    unbound = [error for error in staged.json()["errors"] if error["code"].startswith("E-ENTRY-")]
    assert unbound == [], f"every Entry binds in the staged tree: {unbound}"
    for number in range(1, 31):
        resolved = world.tessr(repo, "resolve", f"REQ-{number}", "--tree", "staged", "--json")
        assert resolved.code == 0 and resolved.json()["row"] == f"REQ-{number}", resolved.out + resolved.err


def test_ac126_a_change_of_kind_reads_the_ledger_s_files_under_the_declaration_that_named_them(world):
    """`acceptance` takes the prefix `MID` and the file names `{n:03}.md`, its files renamed, with no converge, so the
    Ledger still records `CRIT-n.md` and never `MID`; one commit then declares `REQ` and one file whose rows are
    `## REQ-n — <title>`; then a converge. Every Entry binds: the Ledger's `CRIT-n.md` is read by the template of the
    last directory declaration under a prefix the Ledger records, the one that named it, not by `MID`'s, which reads
    no number in it. The migration writes the rows under `MID`, the prefix the default branch declares, since it
    refuses a prefix in flight (ADR-8.2); the rows are then retitled `REQ` with the prefix, by hand."""
    repo = criteria_repo(world, "kind-after-unrecorded")
    registries = repo / ".tessera/registries.toml"
    mid = registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "MID"').replace(
        AC_DIRECTORY, AC_DIRECTORY + 'file_name = "{n:03}.md"\n')
    write_lf(registries, mid)
    for number in range(1, 31):
        (repo / f"docs/acceptance/CRIT-{number}.md").rename(repo / f"docs/acceptance/{number:03}.md")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "MID, files named by number alone, not converged")
    write_lf(registries, mid.replace('file_name = "{n:03}.md"\n', ""))
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "MID"', 'prefix = "REQ"'))
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, one.read_text("utf-8").replace("## MID-", "## REQ-"))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "REQ, one file")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert {error["code"] for error in found} == {"E-CITE-STALE"}, found
    assert all("a former prefix of registry acceptance" in error["message"] for error in found), found


def kind_and_rename(world, name: str, body: bool = False) -> Path:
    """AC-126's rooted-form fixture: `notes.md` cites `CRIT-14.beta`; the working tree makes `acceptance` one file and
    retitles that section `### Gamma` there, and with `body` rewrites `Beta body.` too, all staged."""
    repo = criteria_repo(world, name)
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    assert text.count("### Beta\n") == 1 and text.count("Beta body.") == 1, text
    text = text.replace("### Beta\n", "### Gamma\n")
    write_lf(one, text.replace("Beta body.", "Beta body, rewritten.") if body else text)
    world.git(repo, "add", "-A", ".tessera", "docs")
    return repo


def test_ac126_a_section_renamed_in_the_step_that_changes_the_kind_is_renamed_in_place(world):
    """Bytes compared counted from the Entry's root: the change of kind writes `### Beta detail` one level down, which
    changes no rooted form, so the rename made in the same step is followed as in a step of its own. Staged, the
    Citation is `E-CITE-STALE` naming your change; committed without the hook, `E-CITE-STALE` naming that commit,
    expecting `CRIT-14.gamma`, which `tessr fix` writes; `resolve CRIT-14.gamma` names `### Gamma` inside row
    `CRIT-14`."""
    repo = kind_and_rename(world, "kind-rename")
    assert verdicts(world, repo, "staged") == [
        ("E-CITE-STALE", "notes.md:3:16", 'CRIT-14.beta cites "Beta", which your change renames in place to "Gamma" '
                                          "at CRIT-14.gamma")]
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file, beta retitled gamma")
    step = world.git(repo, "rev-parse", "HEAD")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [(error["code"], error["location"], error["expected"], error["message"]) for error in found] == [
        ("E-CITE-STALE", "notes.md:3:16", "CRIT-14.gamma", f'CRIT-14.beta cites "Beta", which commit {step[:12]} '
                                                           '(Test) renamed in place to "Gamma" at CRIT-14.gamma')], found
    assert world.tessr(repo, "fix").code == 0
    assert (repo / "notes.md").read_text("utf-8") == CITING.replace("CRIT-14.beta", "CRIT-14.gamma")
    resolved = world.tessr(repo, "resolve", "CRIT-14.gamma", "--json").json()
    assert (resolved["path"], resolved["row"]) == ("docs/acceptance-criteria.md", "CRIT-14"), resolved
    section = (repo / "docs/acceptance-criteria.md").read_bytes()[resolved["bytes"][0]:resolved["bytes"][1]]
    assert section.startswith(b"### Gamma\n"), section


def test_ac126_a_rename_then_a_change_of_kind_merged_gives_the_branch_s_citation_the_chain_s_verdict(world):
    """The rename and the change of kind in two commits of the first-parent chain, and a Citation of `CRIT-14.beta`
    written on a branch forked before both, merged after them: the branch's Citation, compared in one step from its
    commit to the merge, gets the verdict and the rewrite of the one in `notes.md`, `E-CITE-STALE` expecting
    `CRIT-14.gamma`."""
    repo = branch_citing_beta(world, "kind-rename-merged")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A", ".tessera", "docs")
    world.git(repo, "commit", "-q", "-m", "acceptance becomes one file")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [(error["code"], error["location"], error["expected"]) for error in found] == [
        ("E-CITE-STALE", "branch.md:3:5", "CRIT-14.gamma"), ("E-CITE-STALE", "notes.md:3:16", "CRIT-14.gamma")], found


def test_ac126_a_section_renamed_and_rewritten_in_the_step_that_changes_the_kind_breaks(world):
    """`Beta body.` also rewritten in that one commit: the Citation is `E-CITE-IDENTITY` with the named choice, as in
    a commit that changes no kind, and the `<body>` the line `tessr fix` then records for it is the body hash of
    `## Beta` as written in `CRIT-14.md` before the commit. The Address leaves with the title, so the choice named is
    `renumber`, and `tessr fix confirm CRIT-14.beta` is refused `E-CONFIRM-STATE` as in such a commit with no change
    of kind."""
    repo = kind_and_rename(world, "kind-rename-body", body=True)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file, beta retitled and rewritten")
    step = world.git(repo, "rev-parse", "HEAD")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [(error["code"], error["location"], error["message"], error["next"]) for error in found] == [
        ("E-CITE-IDENTITY", "notes.md:3:16",
         f'CRIT-14.beta cites "Beta"; commit {step[:12]} (Test) removes it and no section is proven to be it',
         "if the section moved: tessr fix renumber --plan CRIT-14.beta=<its new address>; "
         "if it was taken out: take this citation out")], found
    refused = world.tessr(repo, "fix", "confirm", "CRIT-14.beta")
    assert refused.code == 1 and "E-CONFIRM-STATE" in refused.err, refused.err
    assert world.tessr(repo, "fix", "renumber", "CRIT-14.beta=CRIT-14.gamma").code == 0
    written = AC_14[AC_14.index("## Beta\n") + len("## Beta\n"):].encode("utf-8")
    body = hashlib.sha1(b"blob %d\0" % len(written) + written).hexdigest()
    lines = (repo / ".tessera/moves").read_text("utf-8").splitlines()
    assert lines == [f"section\tCRIT-14.beta\tBeta\tCRIT-14.gamma\tGamma\t{body}"], (lines, body)


def test_ac126_a_section_rewritten_in_the_step_that_changes_the_kind_keeps_its_citation(world):
    """Its title stands once before and after, whatever the change of kind and the author did to its text."""
    repo = kind_and_rename(world, "kind-rewrite", body=True)
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, one.read_text("utf-8").replace("### Gamma\n", "### Beta\n"))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file, beta rewritten")
    assert verdicts(world, repo, "HEAD") == []


def test_ac126_a_section_moved_in_the_step_that_changes_the_kind_is_followed_by_r1(world):
    """`## Alpha {#a}` holds `### Alpha detail`; one commit makes `acceptance` one file and renames the anchor `{#a}`
    to `{#first}`: the section, its title and its rooted body unchanged, is followed by R1 to its new Address, and
    `CRIT-14.a` is `E-CITE-STALE`, "moved unchanged to CRIT-14.first". Compared as written, its body shifted by the
    change of kind would match no node, and the Citation would break."""
    alpha = AC_14.replace("Alpha body.\n", "Alpha body.\n\n### Alpha detail\n\nMore.\n")
    repo = criteria_repo(world, "kind-anchor", {"docs/acceptance/CRIT-14.md": alpha})
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    assert text.count("{#a}") == 1, text
    write_lf(one, text.replace("{#a}", "{#first}"))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file, its anchor renamed")
    step = world.git(repo, "rev-parse", "HEAD")
    assert verdicts(world, repo, "HEAD") == [
        ("E-CITE-STALE", "notes.md:3:5", f'CRIT-14.a cites "Alpha", which commit {step[:12]} (Test) moved unchanged to '
                                         "CRIT-14.first")]


def test_ac126_a_break_in_a_file_registry_names_only_what_changed(world):
    """After the change of kind, a commit puts a section before `### Beta` and retitles it `Beta!`, its body, holding
    `#### Beta detail`, unchanged: the message gives the title alone. The body hashes it compares are both rooted,
    never the hash as written beside a rooted one."""
    repo = criteria_repo(world, "kind-wording")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A", ".tessera", "docs")
    world.git(repo, "commit", "-q", "-m", "acceptance becomes one file")
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, one.read_text("utf-8").replace("### Beta\n", "### Preface\n\nA preface.\n\n### Beta!\n", 1))
    step = world.commit_all(repo, "a preface, beta retitled")
    assert verdicts(world, repo, "HEAD") == [
        ("E-CITE-IDENTITY", "notes.md:3:16", f'CRIT-14.beta cites "Beta"; commit {step[:12]} (Test) gives CRIT-14.beta '
                                             'the title "Beta!", so Tessera cannot prove it is the same section')]


def test_ac126_a_setext_heading_stays_as_written(world):
    """`CRIT-14`'s `Beta` written as a setext heading, its body then edited: the rooted form leaves a setext heading
    as written, and the edit in place is followed silently."""
    setext = AC_14.replace("## Beta\n", "Beta\n----\n")
    repo = criteria_repo(world, "setext", {"docs/acceptance/CRIT-14.md": setext})
    write(repo, {"docs/acceptance/CRIT-14.md": setext.replace("Beta body.", "Beta body, edited.")})
    world.commit_all(repo, "beta edited")
    assert verdicts(world, repo, "HEAD") == []


def branch_citing_beta(world, name: str, rename: bool = True) -> Path:
    """`criteria_repo`, then a branch `b` whose one commit adds `branch.md` citing `CRIT-14.beta`, then on main the
    rename of that section (with `rename`) or an edit of another entry: the branch's Citation enters main's history
    at a merge."""
    repo = criteria_repo(world, name)
    world.git(repo, "switch", "-q", "-c", "b")
    write(repo, {"branch.md": "# Branch\n\nSee CRIT-14.beta.\n"})
    world.commit_all(repo, "the branch cites beta")
    world.git(repo, "switch", "-q", "main")
    if rename:
        write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Gamma\n")})
    else:
        write(repo, {"docs/acceptance/CRIT-2.md": criterion(2).replace("Body of 2.", "Body of 2, edited.")})
    world.commit_all(repo, "rename a cited section" if rename else "edit an uncited entry")
    return repo


def test_gate_a_kind_change_after_a_merge_keeps_the_merged_citations_verdict(world):
    """A Citation written on a merged branch enters main's history at the merge, before the change of kind: it is
    read there under the declaration of that point of the chain, the directory, and keeps its verdict, word for word,
    once the change of kind lands."""
    repo = branch_citing_beta(world, "kind-merged")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    before = verdicts(world, repo, "HEAD")
    assert [(code, location) for code, location, _ in before] == [
        ("E-CITE-STALE", "branch.md:3:5"), ("E-CITE-STALE", "notes.md:3:16")], before
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A", ".tessera", "docs")
    world.git(repo, "commit", "-q", "-m", "acceptance becomes one file")
    assert verdicts(world, repo, "HEAD") == before


def test_gate_a_kind_change_during_a_merge_keeps_the_merged_citations_verdict(world):
    """During a merge, a Citation of the merged branch enters the judged tree at the index: with the change of kind in
    the working tree alone, the entry's state there is read under the index's declaration, the directory, and the
    Citation still resolves, as every other does. A rename on main as well is followed too: the rename and the change
    of kind meet in the one step from the merged commit to the working tree, and bytes compared counted from the
    Entry's root see the rename alone."""
    repo = branch_citing_beta(world, "kind-merging", rename=False)
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    assert verdicts(world, repo, "worktree") == []
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    assert verdicts(world, repo, "worktree") == []



def tracked(world, repo: Path) -> list[str]:
    return world.git(repo, "ls-files").split("\n")


@pytest.mark.skipif(sys.platform != "linux", reason="a file of such a name")
@pytest.mark.parametrize("act", [("--plan",), ()], ids=["plan", "apply"])
@pytest.mark.parametrize("name, shown", [(f"a\n{MARK} b.md", f"a\\n{MARK} b.md"), (f"a\n{MARK}:7:b.md", f"a\\n{MARK}:7:b.md"),
                                         (f"a\x1b{MARK}.md", f"a\\x1b{MARK}.md"), (f"a\udc9b{MARK}.md", f"a\\udc9b{MARK}.md")],
                         ids=["line-feed", "line-feed-and-a-number", "escape", "no-utf-8"])
def test_a_file_that_names_an_old_path_is_told_whole_and_on_one_line_whatever_its_name_holds(world, act, name, shown):
    # refs: AC-131, ADR-26.2.24.14
    argv = ("registry", "move", "guide", "--path", GUIDE_NEW, *act)
    told = []
    for number, form in enumerate(((), ("--json",))):
        repo = guide_repo(world, f"named-{number}")
        write_lf(repo / name, "A page\n\nSee docs/registries/user-guide-001-overview.md there.\n")
        world.commit_all(repo, "a page")
        done = run_bounded(["tessr", *argv, *form], cwd=repo, env=world.env, capture_output=True)
        assert done.returncode == 0, done
        told.append(done)
    lines = told[0].stdout.decode("utf-8").split("\n")
    assert f"{shown}:3 names an old path (not rewritten)" in lines and not unprinted(told[0].stdout + told[0].stderr), lines
    assert not [line for line in lines if line.startswith(MARK)], lines
    assert {"path": name, "line": 3} in json.loads(told[1].stdout)["mentions"], json.loads(told[1].stdout)["mentions"]


def test_ac131_move_plans_and_applies(world):
    repo = guide_repo(world, "move")
    ledgers, status = refs(world, repo), world.git(repo, "status", "--porcelain")
    argv = ("registry", "move", "guide", "--path", GUIDE_NEW, "--template", "{n:03}-{title}.md")
    plan = world.tessr(repo, *argv, "--plan", "--json")
    assert plan.code == 0, plan.err
    payload = plan.json()
    assert payload["moves"] == [
        {"from": "docs/registries/img/fig.png", "to": f"{GUIDE_NEW}/img/fig.png"},
        {"from": "docs/registries/user-guide-001-overview.md", "to": f"{GUIDE_NEW}/001-overview.md"},
        {"from": "docs/registries/user-guide-002-forms.md", "to": f"{GUIDE_NEW}/002-forms.md"},
        {"from": "docs/registries/user-guide-003-ledger.md", "to": f"{GUIDE_NEW}/003-ledger.md"}], payload["moves"]
    diff = payload["diff"]
    assert {f'+path = "{GUIDE_NEW}"', '+file_name = "{n:03}-{title}.md"'} <= set(diff.splitlines()), diff
    assert f'+exclude = ["{GUIDE_NEW}/img/**"]' in diff, diff
    assert payload["links"] == [{"path": "README.md", "line": 5, "column": 5, "rewritten": True,
                                 "from": "docs/registries/user-guide-002-forms.md#storage",
                                 "to": f"{GUIDE_NEW}/002-forms.md#storage"}], payload["links"]
    assert payload["mentions"] == [{"path": "README.md", "line": 7}], "the prose mention is listed, the link is not"
    assert payload["written"] == [], payload
    assert (world.git(repo, "status", "--porcelain"), refs(world, repo)) == (status, ledgers), "a plan writes nothing"
    human = world.tessr(repo, *argv, "--plan")
    assert f"git mv docs/registries/user-guide-002-forms.md {GUIDE_NEW}/002-forms.md" in human.out, human.out
    assert (f"would rewrite link README.md:5:5: docs/registries/user-guide-002-forms.md#storage -> {GUIDE_NEW}/"
            "002-forms.md#storage") in human.out.splitlines(), human.out
    assert "README.md:7 names an old path (not rewritten)" in human.out, human.out
    applied = world.tessr(repo, *argv, "--json")
    assert applied.code == 0, applied.err
    assert refs(world, repo) == ledgers, "move --apply touches no ledger ref"
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "main"), "never commits"
    assert (repo / "README.md").read_text("utf-8") == GUIDE_README.replace(
        "(docs/registries/user-guide-002-forms.md#storage)", f"({GUIDE_NEW}/002-forms.md#storage)"), \
        "the link is rewritten, the prose mention never"
    assert "README.md" in applied.json()["written"], applied.out
    assert not (repo / "docs/registries").exists() and (repo / GUIDE_NEW / "img/fig.png").is_file()
    staged = world.tessr(repo, "check", "--verbose", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), staged.err
    assert stamp_block(staged.out).configuration == "configuration: staged (relocates guide)", staged.out
    for number, name in ((1, "001-overview.md"), (2, "002-forms.md"), (3, "003-ledger.md")):
        resolved = world.tessr(repo, "resolve", f"GD-{number}", "--tree", "staged", "--json")
        assert (resolved.code, resolved.json().get("path")) == (0, f"{GUIDE_NEW}/{name}"), resolved.out + resolved.err
    world.git(repo, "commit", "-q", "-m", "move the guide")
    landed = world.tessr(repo, "check", "--tree", "default")
    assert (landed.code, landed.err) == (0, ""), landed.err
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.err
    assert [(move["id"], move["to"]) for move in synced.json()["moves"]] == [
        ("GD-1", f"{GUIDE_NEW}/001-overview.md"), ("GD-2", f"{GUIDE_NEW}/002-forms.md"),
        ("GD-3", f"{GUIDE_NEW}/003-ledger.md")], synced.out
    assert synced.json()["mappings"] == [], "sync grants no number"
    resolved = world.tessr(repo, "resolve", "GD-2.naming", "--json").json()
    assert (resolved["path"], resolved["state"]) == (f"{GUIDE_NEW}/002-forms.md", "bound"), resolved
    assert world.tessr(repo, "check", "--tree", "default").code == 0


def test_ac131_a_template_change_keeps_every_identity_verdict(world):
    repo = guide_repo(world, "move-gate")
    write(repo, {"docs/registries/user-guide-002-forms.md": GUIDE_FILES["docs/registries/user-guide-002-forms.md"]
                 .replace("## Naming", "## Names")})
    world.commit_all(repo, "rename a cited section")
    before = verdicts(world, repo, "HEAD")
    assert [code for code, _, _ in before] == ["E-CITE-STALE"], before
    assert world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md").code == 0
    assert verdicts(world, repo, "staged") == before
    world.git(repo, "commit", "-q", "-m", "rename the guide's files")
    assert verdicts(world, repo, "HEAD") == before
    assert verdicts(world, repo, "default") == before
    assert world.tessr(repo, "sync").code == 0
    assert verdicts(world, repo, "default") == before


def test_ac131_template_alone_and_path_alone(world):
    repo = guide_repo(world, "template-alone")
    applied = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--json")
    assert applied.code == 0, applied.err
    assert [move["to"] for move in applied.json()["moves"]] == [
        "docs/registries/001-overview.md", "docs/registries/002-forms.md", "docs/registries/003-ledger.md"], applied.out
    assert (repo / "docs/registries/img/fig.png").is_file(), "files that are not entries stay"
    assert world.tessr(repo, "check", "--tree", "staged").code == 0
    repo = guide_repo(world, "path-alone")
    applied = world.tessr(repo, "registry", "move", "guide", "--path", GUIDE_NEW, "--json")
    assert applied.code == 0, applied.err
    assert [move["to"] for move in applied.json()["moves"]] == [
        f"{GUIDE_NEW}/img/fig.png", f"{GUIDE_NEW}/user-guide-001-overview.md",
        f"{GUIDE_NEW}/user-guide-002-forms.md", f"{GUIDE_NEW}/user-guide-003-ledger.md"], applied.out
    assert f'+path = "{GUIDE_NEW}"' in applied.json()["diff"].splitlines(), applied.json()["diff"]
    assert world.tessr(repo, "check", "--tree", "staged").code == 0


def test_ac131_a_template_with_a_directory_part_moves_the_entry_directory(world):
    registries = GUIDE_REGISTRIES.replace('file_name = "user-guide-{n:03}-{title}.md"', 'file_name = "{n}-{title}/README.md"')
    files = {"docs/registries/1-overview/README.md": "# GD-1 — Overview\n\nIntro.\n",
             "docs/registries/1-overview/fig.png": "an image\n",
             "docs/registries/2-forms/README.md": "# GD-2 — Forms\n\nIntro.\n",
             "docs/notes.md": "# Notes\n"}
    repo = local_repo_with(world, files, registries, "directory-part")
    assert world.tessr(repo, "adopt", "docs/registries").code == 0
    applied = world.tessr(repo, "registry", "move", "guide", "--template", "{n:02}-{title}/README.md", "--json")
    assert applied.code == 0, applied.err
    assert applied.json()["moves"] == [
        {"from": "docs/registries/1-overview/README.md", "to": "docs/registries/01-overview/README.md"},
        {"from": "docs/registries/1-overview/fig.png", "to": "docs/registries/01-overview/fig.png"},
        {"from": "docs/registries/2-forms/README.md", "to": "docs/registries/02-forms/README.md"}], applied.out
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), staged.err


def test_ac131_a_template_without_a_directory_part_leaves_the_files_beside_each_entry(world):
    # refs: AC-131
    """`--template` alone moves only the Entry files: the image in the Entry's old directory stays."""
    registries = GUIDE_REGISTRIES.replace('file_name = "user-guide-{n:03}-{title}.md"', 'file_name = "{n}-{title}/README.md"')
    files = {"docs/registries/1-overview/README.md": "# GD-1 — Overview\n\nIntro.\n",
             "docs/registries/1-overview/fig.png": "an image\n"}
    repo = local_repo_with(world, files, registries, "flattened", adopt=("docs/registries",))
    applied = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--json")
    assert applied.code == 0, applied.err
    assert applied.json()["moves"] == [
        {"from": "docs/registries/1-overview/README.md", "to": "docs/registries/001-overview.md"}], applied.out


def test_ac131_an_old_name_without_title_text_takes_the_title_slug(world):
    repo = relocation_repo(world, "slug")
    applied = world.tessr(repo, "registry", "move", "spec", "--template", "{n:03}-{title}.md", "--json")
    assert applied.code == 0, applied.err
    assert applied.json()["moves"] == [{"from": "spec/PLN-1.md", "to": "spec/001-registries.md"}], applied.out
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), staged.err


def test_ac131_refusals(world):
    repo = guide_repo(world, "move-refusals")
    usage = world.tessr(repo, "registry", "move", "guide", "--plan")
    assert (usage.code, [code for code, _ in errors(usage)]) == (1, ["E-CLI-USAGE"]), usage.err
    kind = world.tessr(repo, "registry", "move", "notes", "--template", "{n}-{title}.md", "--plan")
    assert (kind.code, [code for code, _ in errors(kind)]) == (1, ["E-MOVE-KIND"]), kind.err
    broken = world.tessr(repo, "registry", "move", "guide", "--template", "{title}.md", "--plan")
    assert (broken.code, [code for code, _ in errors(broken)]) == (1, ["E-CONFIG-SCHEMA"]), broken.err
    write(repo, {"docs/registries/user-guide-002-forms.md": "# GD-2 — Forms\n\nAn uncommitted edit.\n"})
    dirty = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--plan")
    assert (dirty.code, [code for code, _ in errors(dirty)]) == (1, ["E-REWRITE-DIRTY"]), dirty.err
    world.git(repo, "checkout", "--", "docs/registries/user-guide-002-forms.md")
    write(repo, {"docs/registries/draft.md": "# A draft\n"})
    world.git(repo, "add", "--", "docs/registries/draft.md")
    state = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--plan")
    assert (state.code, [code for code, _ in errors(state)]) == (1, ["E-MIGRATE-STATE"]), state.err
    world.git(repo, "rm", "-q", "-f", "--", "docs/registries/draft.md")
    write(repo, {f"{GUIDE_NEW}/002-forms.md": "# Something else\n"})
    world.commit_all(repo, "a tracked file at the target")
    occupied = world.tessr(repo, "registry", "move", "guide", "--path", GUIDE_NEW, "--template", "{n:03}-{title}.md", "--plan")
    assert (occupied.code, errors(occupied)) == (1, [("E-MIGRATE-TARGET", f"{GUIDE_NEW}/002-forms.md")]), occupied.err


def test_ac131_relocate_is_no_verb(world):
    repo = guide_repo(world, "no-relocate")
    refused = world.tessr(repo, "relocate", "guide", GUIDE_NEW, "--plan")
    assert refused.code != 0 and "relocate" in refused.err, refused.err


def test_ac131_sync_names_the_path_a_template_move_left(world):
    old = {1: "docs/registries/user-guide-001-overview.md", 2: "docs/registries/user-guide-002-forms.md",
           3: "docs/registries/user-guide-003-ledger.md"}
    new = {1: f"{GUIDE_NEW}/001-overview.md", 2: f"{GUIDE_NEW}/002-forms.md", 3: f"{GUIDE_NEW}/003-ledger.md"}
    outputs = {}
    for form in ("json", "human"):
        repo = guide_repo(world, f"sync-{form}")
        moved = world.tessr(repo, "registry", "move", "guide", "--path", GUIDE_NEW, "--template", "{n:03}-{title}.md")
        assert moved.code == 0, moved.err
        world.git(repo, "commit", "-q", "-m", "move the guide")
        resolved = world.tessr(repo, "resolve", "GD-2", "--tree", "default", "--json").json()
        assert (resolved["state"], resolved["followed_from"]) == ("followed", old[2]), resolved
        synced = world.tessr(repo, "sync", *(["--json"] if form == "json" else []))
        assert synced.code == 0, synced.err
        outputs[form] = synced
    assert outputs["json"].json()["moves"] == [
        {"id": f"GD-{number}", "from": old[number], "to": new[number]} for number in (1, 2, 3)], outputs["json"].out
    expected = [f"recorded move GD-{number} {old[number]} -> {new[number]}" for number in (1, 2, 3)]
    assert outputs["human"].out.splitlines() == expected, outputs["human"].out


# -- AC-178: move leaves untracked candidates where they are --------------------------------

DRAFT = "# A draft\n\nNot yet an entry.\n"


def drafted_repo(world, name: str) -> Path:
    """Registry `dec` holding two tracked bound entries and the untracked candidate `docs/dec/draft.md`."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n", "docs/dec/DEC-2.md": "# DEC-2 — Second\n"},
                           name=name)
    write(repo, {"docs/dec/draft.md": DRAFT})
    return repo


def test_ac178_move_leaves_an_untracked_draft_where_it_is(world):
    for flag, value, moved in (("--path", "docs/decisions", ["docs/decisions/DEC-1.md", "docs/decisions/DEC-2.md"]),
                               ("--template", "{n:04}-{title}.md", ["docs/dec/0001-first.md", "docs/dec/0002-second.md"])):
        repo = drafted_repo(world, flag.strip("-"))
        plan = world.tessr(repo, "registry", "move", "dec", flag, value, "--plan", "--json")
        assert plan.code == 0, (flag, plan.err)
        payload = plan.json()
        assert payload["untracked"] == ["docs/dec/draft.md"], (flag, payload)
        assert [move["to"] for move in payload["moves"]] == moved, (flag, payload["moves"])
        assert "docs/dec/draft.md" not in [move["from"] for move in payload["moves"]], (flag, payload["moves"])
        human = world.tessr(repo, "registry", "move", "dec", flag, value, "--plan")
        assert human.code == 0 and "docs/dec/draft.md" in human.out, (flag, human.out)
        assert "git mv -- docs/dec/draft.md" not in human.out, (flag, human.out)
        applied = world.tessr(repo, "registry", "move", "dec", flag, value, "--json")
        assert applied.code == 0, (flag, applied.err)
        assert (repo / "docs/dec/draft.md").read_bytes() == DRAFT.encode("utf-8"), flag
        assert world.git(repo, "ls-files", "--", "docs/dec/draft.md") == "", f"{flag}: the draft is never staged"
        assert all((repo / path).is_file() for path in moved), (flag, moved)
        assert not (repo / "docs/dec/DEC-1.md").exists() and not (repo / "docs/dec/DEC-2.md").exists(), flag


def test_ac178_a_tracked_draft_and_an_unbound_entry_still_refuse(world):
    repo = drafted_repo(world, "tracked-draft")
    world.git(repo, "add", "--", "docs/dec/draft.md")
    for how in ("staged", "committed"):
        for flag, value in (("--path", "docs/decisions"), ("--template", "{n:04}-{title}.md")):
            refused = world.tessr(repo, "registry", "move", "dec", flag, value, "--plan")
            assert (refused.code, errors(refused)) == (1, [("E-MIGRATE-STATE", "dec")]), (how, flag, refused.err)
            assert "found docs/dec/draft.md." in refused.err, (how, flag, refused.err)
        if how == "staged":
            world.commit_all(repo, "the draft committed")
    unbound = drafted_repo(world, "unbound")
    (unbound / "docs/dec/DEC-2.md").unlink()
    refused = world.tessr(unbound, "registry", "move", "dec", "--path", "docs/decisions", "--plan")
    assert (refused.code, errors(refused)) == (1, [("E-MIGRATE-STATE", "dec")]), refused.err
    assert "found DEC-2." in refused.err, refused.err


# -- AC-214: the name title, and a move with no title refused --------------------------------------------------

TITLE_REGISTRIES = """\
schema = 15

[project]
name = "titles"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
HEADED = {"docs/dec/DEC-1.md": "# DEC-1 — Use Postgres\n", "docs/dec/DEC-2.md": "# DEC-2: Cache policy\n",
          "docs/dec/DEC-3.md": "# 3. Retry budget\n", "docs/dec/DEC-4.md": "# DEC-004 Export\n",
          "docs/dec/DEC-5.md": "# DEC-17: Other\n", "docs/dec/DEC-6.md": "# DEC-6-export\n"}
NAMED = ["DEC-1-use-postgres.md", "DEC-2-cache-policy.md", "DEC-3-retry-budget.md", "DEC-4-export.md",
         "DEC-5-dec-17-other.md", "DEC-6-dec-6-export.md"]
TITLED_TEMPLATE = "{PREFIX}-{n}-{title}.md"


def git_state(world, repo: Path) -> dict[str, object]:
    files = {str(path.relative_to(repo)): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(), "refs": refs(world, repo),
            "head": world.git(repo, "rev-parse", "HEAD")}


def test_ac214_the_name_title_drops_the_id_lead(world):
    repo = local_repo_with(world, HEADED, TITLE_REGISTRIES, "titles")
    before = git_state(world, repo)
    plan = world.tessr(repo, "registry", "move", "dec", "--template", TITLED_TEMPLATE, "--plan", "--json")
    assert plan.code == 0, plan.err
    expected = [{"from": f"docs/dec/DEC-{number}.md", "to": f"docs/dec/{name}"} for number, name in enumerate(NAMED, 1)]
    assert plan.json()["moves"] == expected, f"actual\n  {plan.json()['moves']}\nexpected\n  {expected}"
    assert git_state(world, repo) == before, "move --plan wrote"
    briefed = world.tessr(repo, "brief", "DEC-2", "--json")
    assert briefed.code == 0 and briefed.json()["node"]["title"] == "DEC-2: Cache policy", briefed.out


def test_ac214_an_entry_with_no_title_refuses_the_whole_move(world):
    repo = local_repo_with(world, HEADED, TITLE_REGISTRIES, "untitled")
    write(repo, {"docs/dec/DEC-7.md": "# DEC-7 —\n", "docs/dec/DEC-8.md": "No heading, only text.\n"})
    world.commit_all(repo, "two entries without a name title")
    adopted = world.tessr(repo, "adopt", "docs/dec/DEC-7.md", "docs/dec/DEC-8.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    before = git_state(world, repo)
    for verb in (("--plan",), ()):
        refused = world.tessr(repo, "registry", "move", "dec", "--template", TITLED_TEMPLATE, *verb)
        assert (refused.code, errors(refused)) == (1, [("E-MOVE-TITLE", "docs/dec/DEC-7.md"),
                                                       ("E-MOVE-TITLE", "docs/dec/DEC-8.md")]), refused.err
        assert git_state(world, repo) == before, f"move {verb} wrote while refusing"
    write(repo, {"docs/dec/DEC-7.md": "# DEC-7 — Window\n", "docs/dec/DEC-8.md": "# Seal\n\nNow headed.\n"})
    world.commit_all(repo, "the two entries titled")
    plan = world.tessr(repo, "registry", "move", "dec", "--template", TITLED_TEMPLATE, "--plan", "--json")
    assert plan.code == 0, plan.err
    moves = {move["from"]: move["to"] for move in plan.json()["moves"]}
    assert (moves["docs/dec/DEC-7.md"], moves["docs/dec/DEC-8.md"]) == ("docs/dec/DEC-7-window.md",
                                                                        "docs/dec/DEC-8-seal.md"), moves


def test_ac126_a_section_unchanged_at_its_address_in_the_step_that_changes_the_kind_keeps_its_node(world):
    """`CRIT-14` holds two sections `## Twin`, the same title and body, each with `### Inner`; `notes` cite the second,
    `CRIT-14.twin-2`. One commit makes `acceptance` one file and puts `### Preface` before `### Alpha`; a later one
    renames the first twin in place, so the second's Address becomes `CRIT-14.twin`. In the change of kind the second
    twin, its rooted body unchanged, stays the node at its Address, and the Citation is `E-CITE-STALE`, "moved
    unchanged to CRIT-14.twin". Compared as written, its body shifted by the change of kind, it is no node unchanged
    at its Address: R1 then finds two copies, and the slot it held, shifted by the preface, holds another node, so
    the lineage would break there."""
    twins = AC_14 + "\n## Twin\n\nSame.\n\n### Inner\n\nIn.\n\n## Twin\n\nSame.\n\n### Inner\n\nIn.\n"
    repo = criteria_repo(world, "kind-twins", {"docs/acceptance/CRIT-14.md": twins})
    write(repo, {"twins.md": "# Twins\n\nSee CRIT-14.twin-2.\n"})
    world.commit_all(repo, "cite the second twin")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    assert text.count("### Twin\n") == 2 and "#### Inner\n" in text, "the premise: the twins written a level down"
    write_lf(one, text.replace("### Alpha {#a}\n", "### Preface\n\nP.\n\n### Alpha {#a}\n", 1))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file, a preface before alpha")
    write_lf(one, one.read_text("utf-8").replace("### Twin\n", "### Twin one\n", 1))
    step = world.commit_all(repo, "the first twin renamed in place")
    assert [verdict for verdict in verdicts(world, repo, "HEAD") if verdict[1].startswith("twins.md")] == [
        ("E-CITE-STALE", "twins.md:3:5", f'CRIT-14.twin-2 cites "Twin", which commit {step[:12]} (Test) moved unchanged '
                                         "to CRIT-14.twin")]


def demoted(text: str) -> str:
    """`text` with every ATX heading of level 2 to 5 written a level down."""
    return re.sub(r"(?m)^(#{2,5}) ", r"#\1 ", text)


def test_ac126_a_row_form_level_change_renaming_a_section_in_the_same_step_is_followed(world):
    """`acceptance` made one file, rows at level 2 (R = 2); then one commit declares rows at level 3 (R = 3), writes
    every row and section a level down under `## All`, and renames `Beta` to `Gamma` in place, its body kept. A Row
    form alone changes no node (ADR-8.2) and the rooted bodies are equal, so the Citation is `E-CITE-STALE`, renamed
    in place, staged and committed, as in the same rename without the level change. The row's timeline is read under
    the new Row form alone, which finds no level-3 row in the older file: the chain starts at that commit, and the
    Citation is `E-CITE-SECTION` staged ("did not where the line was written") and `E-CITE-IDENTITY` committed."""
    repo = criteria_repo(world, "row-level")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace("level = 2\n", "level = 3\n"))
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    rows = demoted(text[text.index("## CRIT-1 "):]).replace("#### Beta\n", "#### Gamma\n", 1)
    write_lf(one, "# Acceptance criteria\n\n## All\n\n" + rows)
    world.git(repo, "add", "-A")
    expected = 'CRIT-14.beta cites "Beta", which {} in place to "Gamma" at CRIT-14.gamma'
    staged = [v for v in verdicts(world, repo, "staged") if v[1] == "notes.md:3:16"]
    assert staged == [("E-CITE-STALE", "notes.md:3:16", expected.format("your change renames"))], staged
    step = world.commit_all(repo, "rows a level down, beta renamed in place")
    for judgement in ("cold", "warm"):
        committed = [v for v in verdicts(world, repo, "HEAD") if v[1] == "notes.md:3:16"]
        assert committed == [("E-CITE-STALE", "notes.md:3:16",
                              expected.format(f"commit {step[:12]} (Test) renamed"))], f"{judgement}: {committed}"


def test_ac280_a_break_at_a_form_step_names_what_changed(world):
    """One commit declares `slugs = "unicode"` (a form step; the ASCII Addresses unchanged) and closes `## Beta` as
    `## Beta ##`, title and body unchanged; a later commit renames it in place. The lineage breaks at the form step,
    the heading line not byte-identical; the message names what changed there, the heading line."""
    repo = criteria_repo(world, "form-break-wording")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('name = "criteria"\n',
                                                                'name = "criteria"\nslugs = "unicode"\n'))
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Beta ##\n")})
    world.commit_all(repo, "unicode slugs, beta's heading closed")
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Gamma ##\n")})
    world.commit_all(repo, "beta renamed in place")
    step = world.git(repo, "rev-parse", "HEAD~1")
    for judgement in ("cold", "warm"):
        found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "notes.md:3:16"]
        assert found == [("E-CITE-IDENTITY", "notes.md:3:16", f'CRIT-14.beta cites "Beta"; commit {step[:12]} (Test) '
                          "gives CRIT-14.beta a different heading line, so Tessera cannot prove it is the same "
                          "section")], f"{judgement}: {found}"


def test_ac280_a_break_at_a_form_step_between_two_copies_names_them(world):
    """`CRIT-14` holds `## Beta` twice, the same body under each; a commit declares `slugs = "unicode"`, a form step
    that changes no byte; a later commit renames the first in place and removes the second. Two nodes of the new form match the cited one,
    so the lineage breaks at the form step, and the message says so rather than naming a change there is none of."""
    beta = AC_14[AC_14.index("## Beta\n"):]
    copied = AC_14 + "\n" + beta
    repo = criteria_repo(world, "form-break-copies", {"docs/acceptance/CRIT-14.md": copied})
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('name = "criteria"\n',
                                                                'name = "criteria"\nslugs = "unicode"\n'))
    step = world.commit_all(repo, "unicode slugs")
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Gamma\n")})
    world.commit_all(repo, "the first beta renamed in place, the second removed")
    found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "notes.md:3:16"]
    assert found == [("E-CITE-IDENTITY", "notes.md:3:16", f'CRIT-14.beta cites "Beta"; commit {step[:12]} (Test) gives '
                      "CRIT-14.beta a section another section copies, so Tessera cannot prove it is the same "
                      "section")], found


def test_ac126_a_row_form_level_change_brought_before_a_merge_keeps_a_branch_s_citation(world):
    """`acceptance` one file, rows at level 2; a branch cites `CRIT-14.beta`; main then declares rows at level 3
    under `## All` and renames Beta to Gamma in place in one commit; the branch is merged. The branch's introducing
    commit declares the level-2 Row form: its row is read in that commit's own file under that Row form, and the
    Citation is `E-CITE-STALE` renamed in place, as the one written on main is."""
    repo = criteria_repo(world, "row-level-merged")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    world.git(repo, "switch", "-q", "-c", "b")
    write(repo, {"branch.md": "# Branch\n\nSee CRIT-14.beta.\n"})
    world.commit_all(repo, "the branch cites beta")
    world.git(repo, "switch", "-q", "main")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace("level = 2\n", "level = 3\n"))
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    write_lf(one, "# Acceptance criteria\n\n## All\n\n" + demoted(text[text.index("## CRIT-1 "):]).replace(
        "#### Beta\n", "#### Gamma\n", 1))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "rows a level down, beta renamed in place")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    found = [(code, location) for code, location, _ in verdicts(world, repo, "HEAD")
             if location in ("branch.md:3:5", "notes.md:3:16")]
    assert found == [("E-CITE-STALE", "branch.md:3:5"), ("E-CITE-STALE", "notes.md:3:16")], found


def test_ac126_a_row_syntax_change_renaming_a_section_in_the_same_step_is_followed(world):
    """`acceptance` made one file, its rows `## CRIT-n — title`; then one commit declares the row syntax
    `{id}: {title}`, writes every row heading so, and renames `Beta` to `Gamma` in place, its body kept. The Row form
    alone changes no node (ADR-8.2): the row is found by its key in the older file under the syntax that file was
    written in, and the Citation is `E-CITE-STALE` renamed in place, staged and committed. Read under the new syntax
    alone, the older file holds no row, the chain would start at that commit and the Citation would break there."""
    repo = criteria_repo(world, "row-syntax")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    registries = repo / ".tessera/registries.toml"
    text = registries.read_text("utf-8")
    assert text.count('syntax = "{id} — {title}"') == 1, text
    write_lf(registries, text.replace('syntax = "{id} — {title}"', 'syntax = "{id}: {title}"'))
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, re.sub(r"(?m)^## (CRIT-\d+) — ", r"## \1: ", one.read_text("utf-8")).replace(
        "### Beta\n", "### Gamma\n", 1))
    world.git(repo, "add", "-A")
    expected = 'CRIT-14.beta cites "Beta", which {} in place to "Gamma" at CRIT-14.gamma'
    staged = [v for v in verdicts(world, repo, "staged") if v[1] == "notes.md:3:16"]
    assert staged == [("E-CITE-STALE", "notes.md:3:16", expected.format("your change renames"))], staged
    step = world.commit_all(repo, "the row syntax changed, beta renamed in place")
    committed = [v for v in verdicts(world, repo, "HEAD") if v[1] == "notes.md:3:16"]
    assert committed == [("E-CITE-STALE", "notes.md:3:16", expected.format(f"commit {step[:12]} (Test) renamed"))], \
        committed


def test_ac282_a_prefix_change_in_a_file_registry_keeps_its_rows_timeline(world):
    """`acceptance` made one file; `early.md` cites `REQ-14.beta` in the prefix to come; one commit changes the prefix
    to `REQ`, writes every row heading `## REQ-n — …` and renames `Beta` to `Gamma` in place. Staged, the Citation is
    `E-CITE-STALE` renamed in place; committed it must stay so. The row's key changes with its prefix, the older file
    holds no `REQ-14` row, and the committed verdict is `E-CITE-SECTION`, "did not where the line was written"."""
    repo = criteria_repo(world, "file-prefix")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    write(repo, {"early.md": "# Early\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "a line in the prefix to come")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, re.sub(r"(?m)^(#+) CRIT-", r"\1 REQ-", one.read_text("utf-8")).replace("### Beta\n", "### Gamma\n", 1))
    world.git(repo, "add", "-A")
    expected = 'REQ-14.beta cites "Beta", which {} in place to "Gamma" at REQ-14.gamma'
    staged = [v for v in verdicts(world, repo, "staged") if v[1] == "early.md:3:5"]
    assert staged == [("E-CITE-STALE", "early.md:3:5", expected.format("your change renames"))], staged
    step = world.commit_all(repo, "prefix REQ, beta renamed in place")
    for judgement in ("cold", "warm"):
        committed = [v for v in verdicts(world, repo, "HEAD") if v[1] == "early.md:3:5"]
        assert committed == [("E-CITE-STALE", "early.md:3:5",
                              expected.format(f"commit {step[:12]} (Test) renamed"))], f"{judgement}: {committed}"


def test_ac280_a_break_at_a_form_step_on_an_empty_section_claims_no_copy(world):
    """`CRIT-14` holds an empty heading `##` (title "", no body, `CRIT-14.section`), cited; a commit declares
    `slugs = "unicode"`, a form step that changes no byte; a later one titles it `## Named`. The form step's one rule
    follows no untitled empty node, so the lineage breaks there; but no other section copies it, and the message
    must not say one does."""
    repo = criteria_repo(world, "form-break-empty", {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n",
                                                                                                "##\n\n## Beta\n")})
    write(repo, {"empty.md": "# Empty\n\nSee CRIT-14.section.\n"})
    world.commit_all(repo, "cite the empty heading")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('name = "criteria"\n',
                                                                'name = "criteria"\nslugs = "unicode"\n'))
    step = world.commit_all(repo, "unicode slugs")
    write(repo, {"docs/acceptance/CRIT-14.md": AC_14.replace("## Beta\n", "## Named\n\n## Beta\n")})
    world.commit_all(repo, "the empty heading titled")
    for judgement in ("cold", "warm"):
        found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "empty.md:3:5"]
        assert found == [("E-CITE-IDENTITY", "empty.md:3:5", f'CRIT-14.section cites ""; commit {step[:12]} (Test) '
                          "gives CRIT-14.section an untitled, empty section in another form, so Tessera cannot prove "
                          "it is the same section")], f"{judgement}: {found}"


def test_ac282_a_row_id_rewritten_in_a_former_prefix_keeps_its_rows_timeline(world):
    """`acceptance` one file takes the prefix `REQ`, converged, its rows still `## CRIT-n — …` (a former prefix); a
    later commit, the declaration unchanged, rewrites every row id to `REQ-n` and renames `Beta` to `Gamma` in place.
    The row is the Entry's by its number, so its timeline reaches the `CRIT-14` row before that commit, and the
    Citation is `E-CITE-STALE` renamed in place, cold and warm."""
    repo = criteria_repo(world, "file-prefix-rewritten")
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    world.commit_all(repo, "prefix REQ, rows kept")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    write(repo, {"early.md": "# Early\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "a line in the new prefix")
    one = repo / "docs/acceptance-criteria.md"
    write_lf(one, re.sub(r"(?m)^(#+) CRIT-", r"\1 REQ-", one.read_text("utf-8")).replace("### Beta\n", "### Gamma\n", 1))
    step = world.commit_all(repo, "row ids rewritten, beta renamed in place")
    for judgement in ("cold", "warm"):
        found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "early.md:3:5"]
        assert found == [("E-CITE-STALE", "early.md:3:5", f'REQ-14.beta cites "Beta", which commit {step[:12]} (Test) '
                          'renamed in place to "Gamma" at REQ-14.gamma')], f"{judgement}: {found}"


def file_registry_committed(world, name: str) -> Path:
    repo = criteria_repo(world, name)
    declare_file(repo)
    assert world.tessr(repo, "registry", "migrate", "acceptance").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "acceptance becomes one file")
    return repo


def rows_in(repo: Path, prefix: str, rename: bool = False) -> None:
    """Every row id of `acceptance`'s file written in `prefix`, and with `rename` Beta renamed Gamma in place."""
    one = repo / "docs/acceptance-criteria.md"
    text = re.sub(r"(?m)^(#+) [A-Z]+-(?=\d)", rf"\1 {prefix}-", one.read_text("utf-8"))
    write_lf(one, text.replace("### Beta\n", "### Gamma\n", 1) if rename else text)


def test_ac282_a_prefix_no_converge_recorded_keeps_its_rows_timeline(world):
    """The prefix becomes `MID` with its rows, never converged, so the Ledger never records `MID`; then one commit
    makes it `REQ`, rewrites the rows and renames Beta to Gamma in place. Under `REQ` no row of the older file states
    the Entry's number; the commit's parent declares `MID`, another prefix of the same Registry, so the chain crosses
    into it and finds the `MID-14` row by its number. The Citation is `E-CITE-STALE` renamed in place."""
    repo = file_registry_committed(world, "file-prefix-unrecorded")
    write(repo, {"early.md": "# Early\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "a line in the prefix to come")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "MID"'))
    rows_in(repo, "MID")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "prefix MID, not converged")
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "MID"', 'prefix = "REQ"'))
    rows_in(repo, "REQ", rename=True)
    world.git(repo, "add", "-A")
    step = world.commit_all(repo, "prefix REQ, beta renamed in place")
    found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "early.md:3:5"]
    assert found == [("E-CITE-STALE", "early.md:3:5", f'REQ-14.beta cites "Beta", which commit {step[:12]} (Test) '
                      'renamed in place to "Gamma" at REQ-14.gamma')], found


def test_ac282_a_branch_s_row_in_a_former_prefix_is_its_entry_s_by_number(world):
    """The prefix becomes `REQ` and is converged, the rows still `## CRIT-n`; a branch cites `REQ-14.beta`; main then
    rewrites the row ids and renames Beta to Gamma in place; the branch is merged. The branch's commit holds the row
    as `CRIT-14`, the Entry's by its number, and the Citation is `E-CITE-STALE` renamed in place."""
    repo = file_registry_committed(world, "file-prefix-merged")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    world.commit_all(repo, "prefix REQ, rows kept")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    world.git(repo, "switch", "-q", "-c", "b")
    write(repo, {"branch.md": "# Branch\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "the branch cites beta")
    world.git(repo, "switch", "-q", "main")
    rows_in(repo, "REQ", rename=True)
    world.commit_all(repo, "row ids rewritten, beta renamed in place")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    found = [(code, location) for code, location, _ in verdicts(world, repo, "HEAD") if location == "branch.md:3:5"]
    assert found == [("E-CITE-STALE", "branch.md:3:5")], found


def test_ac282_a_row_the_chain_does_not_reach_is_read_by_its_number(world):
    """The prefix becomes `REQ` and is converged, the rows still `## CRIT-n`; `early.md` cites `REQ-14.beta`; a commit
    removes the row; the next adds it back as `## REQ-14 — …`, Beta renamed Gamma. The Entry's chain starts at that
    addition, so the Citation's meaning is read at its own commit, whose row states the Entry's number as `CRIT-14`:
    it held `Beta`, and the Citation is `E-CITE-IDENTITY` at the addition, not left unjudged."""
    repo = file_registry_committed(world, "file-prefix-unreached")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    world.commit_all(repo, "prefix REQ, rows kept")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    write(repo, {"early.md": "# Early\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "a line in the new prefix")
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    start, end = text.index("## CRIT-14 "), text.index("## CRIT-15 ")
    row = text[start:end]
    write_lf(one, text[:start] + text[end:])
    world.commit_all(repo, "row 14 removed")
    write_lf(one, text[:start] + row.replace("## CRIT-14 ", "## REQ-14 ").replace("### Beta\n", "### Gamma\n")
             + text[end:])
    added = world.commit_all(repo, "row 14 added back, beta renamed")
    found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "early.md:3:5"]
    assert found == [("E-CITE-IDENTITY", "early.md:3:5", f'REQ-14.beta cites "Beta"; commit {added[:12]} (Test) removes '
                      "it and no section is proven to be it")], found


def test_ac282_a_row_form_change_crossed_finds_a_row_written_in_a_former_prefix(world):
    """The prefix becomes `REQ` and is converged, the rows still `## CRIT-n`; `early.md` cites `REQ-14.beta`; one
    commit declares rows at level 3 under `## All`, its ids kept, and renames Beta to Gamma in place. The chain
    crosses the Row form change into the level-2 declaration, whose row 14 is written `CRIT-14`, a prefix that
    declaration does not hold but the Registry does: the Citation is `E-CITE-STALE` renamed in place."""
    repo = file_registry_committed(world, "file-level-former-prefix")
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('prefix = "CRIT"', 'prefix = "REQ"'))
    world.commit_all(repo, "prefix REQ, rows kept")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    write(repo, {"early.md": "# Early\n\nSee REQ-14.beta.\n"})
    world.commit_all(repo, "a line in the new prefix")
    write_lf(registries, registries.read_text("utf-8").replace("level = 2\n", "level = 3\n"))
    one = repo / "docs/acceptance-criteria.md"
    text = one.read_text("utf-8")
    write_lf(one, "# Acceptance criteria\n\n## All\n\n" + demoted(text[text.index("## CRIT-1 "):]).replace(
        "#### Beta\n", "#### Gamma\n", 1))
    step = world.commit_all(repo, "rows a level down, beta renamed in place")
    found = [v for v in verdicts(world, repo, "HEAD") if v[1] == "early.md:3:5"]
    assert found == [("E-CITE-STALE", "early.md:3:5", f'REQ-14.beta cites "Beta", which commit {step[:12]} (Test) '
                      'renamed in place to "Gamma" at REQ-14.gamma')], found


# -- AC-290: a plan says would, a write says what it did ---------------------------------------------------------

def test_ac290_registry_move_plans_would_rewrite_link_and_writes_rewrote(world):
    """ADR-26.2.24.9: `registry move --plan` prints `would rewrite link …` for the README's link; the write prints it as
    `rewrote link …`, its `lists (…) link` and `git mv` lines unchanged, and adds its `staged` lines."""
    repo = guide_repo(world, "tense")
    argv = ("registry", "move", "guide", "--path", GUIDE_NEW, "--template", "{n:03}-{title}.md")
    plan = world.tessr(repo, *argv, "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert (f"would rewrite link README.md:5:5: docs/registries/user-guide-002-forms.md#storage -> {GUIDE_NEW}/"
            "002-forms.md#storage") in plan.out.splitlines(), plan.out
    written = world.tessr(repo, *argv)
    assert written.code == 0, written.out + written.err
    body, then = written.out.removesuffix("\n").rsplit("\n", 1)
    head, _, files = then.partition(" -- ")
    assert head == f'next: git commit -m "Move guide to {GUIDE_NEW}"', "the write's own last line (AC-348)"
    assert sorted(shlex.split(files)) == world.git(repo, "diff", "--cached", "--no-renames", "--name-only").splitlines(), then
    assert_plan_then_write(plan.out, body)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such mode")
def test_a_file_whose_link_a_move_rewrites_keeps_its_mode(world):
    # refs: ADR-40.2.6, AC-125
    clone = landing_place(world, {f"{PROSE}/{name}": "See [the first](../dec/DEC-001-first.md).\n" for name in ("own.md", "run.md")})
    modes = {CITES: 0o640, f"{PROSE}/own.md": 0o600, f"{PROSE}/run.md": 0o755}
    for path, mode in modes.items():
        (clone.path / path).chmod(mode)
    clone.commit()
    ran = clone.run("registry", "move", "dec", "--path", "docs/far/dec")
    assert ran.code == 0, ran
    assert ["far/dec/DEC-001" in (clone.path / path).read_text("utf-8") for path in modes] == [True] * 3, "the premise"
    assert {path: stat.S_IMODE((clone.path / path).stat().st_mode) for path in modes} == modes
