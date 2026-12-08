"""The `next:` lines an adopter meets before a Registry holds its documents (ADR-26.2.21): AC-341, a Citation of a
Registry that holds no Entry names the Registry's place, never a correction of the id; AC-349, an Address in a prefix
no Registry declares is refused as such, its `next:` the declaration. Each `next:` a bullet prints is run once as
printed (AC-39)."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from support.check import NEXT_FETCH, offline
from support.mcp import declare_mcp, engine_post
from support.world import local_repo_with

ADR_ONLY = """\
schema = 14

[project]
name = "adopter"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

EMPTY_ADR = {"docs/adr/.gitkeep": "", "technical_docs/adr/006-a.md": "# ADR-6 — A\n\nThe sixth record.\n",
             "README.md": "# Readme\n\nSee ADR-6.\n"}
"""AC-341's fixture: `adr` declared at `docs/adr`, a folder holding no markdown file, its Ledger at counter 0 with no
row, while the records live in `technical_docs/adr`."""

MOVE_NEXT = ("registry adr holds no entry at docs/adr: if ADR documents live in another folder, move the registry "
             "there: tessr registry move adr --path {folder}")

WRONG_ID = "correct the id"
"""The `next:` of an unknown id of a Registry that holds an Entry, in Local mode (UG-1.2, ADR-26.2.24.7)."""


def unknown_findings(world, repo: Path) -> tuple[int, list[dict]]:
    """The exit of a full check of the working tree, and its `E-CITE-UNKNOWN` findings in `README.md`: the records'
    own headings cite their ids too, from a folder no Registry holds."""
    result = world.tessr(repo, "check", "--json")
    return result.code, [error for error in result.json()["errors"]
                         if error["code"] == "E-CITE-UNKNOWN" and error["location"].startswith("README.md:")]


def every_next(world, repo: Path) -> list[str]:
    """Every `next` of a full check of the working tree, its findings and its unfinished findings."""
    payload = world.tessr(repo, "check", "--json").json()
    return [error["next"] for error in payload["errors"] + payload.get("unfinished", [])]


def command_of(next_line: str) -> list[str]:
    """The command a `next:` line names after its last `: `, as a shell reads it."""
    return shlex.split(next_line.rsplit(": ", 1)[1])


def test_ac341_a_citation_of_a_registry_holding_no_entry_names_the_registrys_place(world):
    repo = local_repo_with(world, EMPTY_ADR, ADR_ONLY, name="vacant")
    code, unknown = unknown_findings(world, repo)
    assert code == 1, unknown
    assert [(error["location"], error["next"]) for error in unknown] == [
        ("README.md:3:5", MOVE_NEXT.format(folder="technical_docs/adr"))], json.dumps(unknown, indent=2)
    assert not [line for line in every_next(world, repo) if "correct the id" in line], every_next(world, repo)
    printed = world.tessr(repo, "check")
    assert f"  next: {MOVE_NEXT.format(folder='technical_docs/adr')}" in printed.err.splitlines(), printed.err

    moved = world.tessr(repo, *command_of(unknown[0]["next"])[1:])
    assert moved.code == 0, f"the next: as printed was refused:\n{moved.out}\n{moved.err}"


def test_ac341_two_folders_recognised_as_the_key_leave_the_folder_to_the_user(world):
    repo = local_repo_with(world, {**EMPTY_ADR, "legacy/adr/001-x.md": "# ADR-1 — X\n\nOlder.\n"}, ADR_ONLY,
                           name="two-folders")
    _, unknown = unknown_findings(world, repo)
    assert [error["next"] for error in unknown] == [MOVE_NEXT.format(folder="<folder>")], json.dumps(unknown, indent=2)
    assert not [line for line in every_next(world, repo) if "correct the id" in line], every_next(world, repo)


def test_ac341_once_the_registry_holds_an_entry_the_next_is_the_wrong_ids(world):
    repo = local_repo_with(world, EMPTY_ADR, ADR_ONLY, name="held")
    minted = world.tessr(repo, "mint", "adr", "First")
    assert minted.code == 0, minted.err
    world.commit_all(repo, "the first record")
    _, unknown = unknown_findings(world, repo)
    assert [error["next"] for error in unknown] == [WRONG_ID], json.dumps(unknown, indent=2)


def test_ac341_a_storage_holding_a_document_is_no_empty_registry(world):
    """The storage holds a markdown file no Ledger row resolves to: the Registry is where its documents are, so the
    unknown id is a wrong id, not a misplaced Registry."""
    repo = local_repo_with(world, {**EMPTY_ADR, "docs/adr/notes.md": "# Notes\n\nNot numbered yet.\n"}, ADR_ONLY,
                           name="holding-markdown")
    _, unknown = unknown_findings(world, repo)
    assert [error["next"] for error in unknown] == [WRONG_ID], json.dumps(unknown, indent=2)


def test_ac341_a_ledger_holding_a_row_is_no_empty_registry(world):
    """The Ledger holds a row whose file is gone from the storage: the Registry holds an Entry, retired, so the next is
    the wrong id's."""
    repo = local_repo_with(world, EMPTY_ADR, ADR_ONLY, name="holding-row")
    minted = world.tessr(repo, "mint", "adr", "First", "--json")
    assert minted.code == 0, minted.err
    world.commit_all(repo, "the first record")
    retired = world.tessr(repo, "retire", "--now", "ADR-1", "--force")
    assert retired.code == 0, retired.err
    world.git(repo, "rm", "-q", minted.json()["path"])
    world.commit_all(repo, "the first record retired, its file removed")
    _, unknown = unknown_findings(world, repo)
    assert [error["next"] for error in unknown] == [WRONG_ID], json.dumps(unknown, indent=2)


def test_ac341_a_clone_of_a_remote_names_the_place_too_never_the_fetch_of_a_wrong_id(world):
    """The shape of a real documentation repository: a remote whose `adr` Ledger exists at counter 0 with no row; the clone's view of it is
    level, so the number above it is no number to fetch: the Registry is in the wrong place, and the message says the id
    was never allocated, never that it stands above the view."""
    remote = world.seeded_remote(ADR_ONLY, EMPTY_ADR)
    first = world.clone(remote, "first")
    assert world.tessr(first, "setup", "converge").code == 0
    clone = world.clone(remote, "second")
    assert world.tessr(clone, "sync", "--plan").code == 0
    _, unknown = unknown_findings(world, clone)
    assert [(error["message"], error["next"]) for error in unknown] == [
        ("ADR-6 was never allocated in registry adr", MOVE_NEXT.format(folder="technical_docs/adr"))], \
        f"the message of a Registry holding no Entry is as before ADR-26.2.24.7, never above the view:\n" \
        f"{json.dumps(unknown, indent=2)}"
    resolved = world.tessr(clone, "resolve", "ADR-6", "--json").error()
    assert (resolved["code"], resolved["next"]) == ("E-RESOLVE-UNKNOWN", MOVE_NEXT.format(folder="technical_docs/adr")), \
        resolved


def test_ac341_a_clone_that_fetched_no_ledger_is_told_to_fetch_first(world):
    """A clone holding no fetched Ledger at all cannot know the Registry's rows: the fetch comes first, never the
    move; offline, so the lazy fetch gives up and the answer is the unfetched clone's, the finding `check` gives that
    Ledger, `E-CHECK-LEDGER`, its `next:` the fetch and then the read as typed (ADR-8.2 as amended on 2026-12-08)."""
    remote = world.seeded_remote(ADR_ONLY, EMPTY_ADR)
    assert world.tessr(world.clone(remote, "first"), "setup", "converge").code == 0
    unfetched = world.clone(remote, "unfetched")
    with offline(world, unfetched):
        error = world.tessr(unfetched, "resolve", "ADR-6", "--json").error()
    assert (error["code"], error["next"]) == (
        "E-CHECK-LEDGER", f"{NEXT_FETCH} && tessr resolve ADR-6"), error


NOTES = {"technical_docs/design_notes/DN-108-a.md": "# DN-108 — A\n\nA note.\n",
         "technical_docs/design_notes/DN-109-b.md": "# DN-109 — B\n\nB note.\n"}
"""AC-349's fixture: design notes numbered `DN-<n>` in a folder no Registry declares."""

UNDECLARED = ("tessr: error[E-RESOLVE-ADDRESS]: DN-108: DN is a prefix no registry declares; expected an address with "
              "a declared prefix (ADR), found DN.")
DECLARE_NEXT = ("declare the registry of DN first, its key permanent and its prefix taken for good once its ledger "
                "exists: tessr setup declare {folder} --prefix DN")


def test_ac349_an_address_in_an_undeclared_prefix_is_refused_as_such(world):
    repo = local_repo_with(world, NOTES, ADR_ONLY, name="undeclared")
    resolved = world.tessr(repo, "resolve", "DN-108")
    assert (resolved.code, resolved.err) == (
        1, f"{UNDECLARED}\n  next: {DECLARE_NEXT.format(folder='technical_docs/design_notes')}\n"), resolved.err
    declared = world.tessr(repo, *command_of(DECLARE_NEXT.format(folder="technical_docs/design_notes"))[1:])
    assert declared.code == 0, f"the next: as printed was refused:\n{declared.out}\n{declared.err}"


def test_ac349_brief_and_the_mcp_doors_resolve_give_the_same_next(world):
    repo = local_repo_with(world, NOTES, ADR_ONLY, name="doors")
    expected = DECLARE_NEXT.format(folder="technical_docs/design_notes")
    briefed = world.tessr(repo, "brief", "DN-108", "--json").error()
    assert (briefed["code"], briefed["next"]) == ("E-RESOLVE-ADDRESS", expected), briefed
    declare_mcp(world, repo)
    status, body = engine_post(world, repo, "POST", "/v1/resolve", {"address": "DN-108", "tree": "worktree"})
    error = json.loads(body)["error"]
    assert (error["code"], error["next"]) == ("E-RESOLVE-ADDRESS", expected), (status, error)


def test_ac349_with_no_folder_stating_the_prefix_the_command_leaves_the_folder(world):
    repo = local_repo_with(world, {"README.md": "# Readme\n"}, ADR_ONLY, name="nofolder")
    resolved = world.tessr(repo, "resolve", "DN-108", "--json").error()
    assert resolved["next"] == DECLARE_NEXT.format(folder="<folder>"), resolved


def test_ac349_text_that_is_no_address_still_does_not_parse(world):
    repo = local_repo_with(world, NOTES, ADR_ONLY, name="noparse")
    resolved = world.tessr(repo, "resolve", "ADR 6", "--json").error()
    assert resolved["code"] == "E-RESOLVE-ADDRESS" and "it does not parse" in resolved["message"], resolved
    assert "a prefix no registry declares" not in resolved["message"], resolved
