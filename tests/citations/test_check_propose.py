"""`tessr check --propose <path>` (UG-14.4, ADR-21): AC-182. The bytes on standard input are judged as the file `<path>`
would hold them, as `check --tree staged --changed` would judge them once written and staged, and nothing is
written."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.check import stamp_block
from support.mcp import engine_post
from support.world import local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "proposed"
{policy}
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]

[[registries.notes.shape.fields]]
name = "Owner"
"""

NOTE_1 = "docs/notes/NOTE-1.md"
NOTE_2 = "docs/notes/NOTE-2.md"
TEXT_1 = "# NOTE-1 — One\n\n**Owner:** Ana\n\n## Background\n\nWhy.\n"
TEXT_2 = "# NOTE-2 — Two\n\n**Owner:** Ben\n\nSee NOTE-1.background.\n"
POLICY = "\n[policy]\nadopt_on_commit = true\n"


def proposed_repo(world, policy: str = "", name: str = "proposed") -> Path:
    return local_repo_with(world, {NOTE_1: TEXT_1, NOTE_2: TEXT_2}, registries=REGISTRIES.format(policy=policy), name=name)


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def propose(world, repo: Path, path: str, text: str | bytes, *flags: str):
    data = text if isinstance(text, bytes) else text.encode("utf-8")
    before = snapshot(world, repo)
    result = world.tessr(repo, "check", "--propose", path, *flags, stdin=data)
    assert snapshot(world, repo) == before, f"--propose {path} changed the working tree, the index or a ref"
    return result


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def test_ac182_a_proposed_file_is_judged_as_its_commit_would_be(world):
    repo = proposed_repo(world)
    same = propose(world, repo, NOTE_1, TEXT_1, "--json")
    assert (same.code, same.json()["errors"]) == (0, []), same.out
    unowned = TEXT_1.replace("**Owner:** Ana\n\n", "")
    refused = propose(world, repo, NOTE_1, unowned, "--json")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-FIELD", f"{NOTE_1}:1:3")]), refused.out
    write_lf(repo / NOTE_1, unowned)
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (drafted.code, drafted.json()["errors"]) == (1, []), f"the working tree allows the draft: {drafted.out}"
    write_lf(repo / NOTE_1, TEXT_1)
    unknown = propose(world, repo, NOTE_1, TEXT_1 + "\nSee NOTE-99.\n", "--json")
    assert (unknown.code, [code for code, _ in located(unknown)]) == (1, ["E-CITE-UNKNOWN"]), unknown.out
    cut = TEXT_1.replace("\n## Background\n\nWhy.\n", "")
    section = propose(world, repo, NOTE_1, cut, "--json")
    write_lf(repo / NOTE_1, cut)
    world.git(repo, "add", NOTE_1)
    staged = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    world.git(repo, "checkout", "-q", "HEAD", "--", NOTE_1)
    assert section.code == 1 and located(section) == located(staged) == [("E-CITE-IDENTITY", f"{NOTE_2}:5:5")], \
        f"the section existed where NOTE-2's line was written, so the verdict is the identity judge's (UG-1.2), the " \
        f"one the staged tree gives: proposed: {section.out}\nstaged: {staged.out}"


def test_ac182_a_new_path_is_refused_unregistered_unless_the_commit_would_adopt_it(world):
    repo = proposed_repo(world)
    new = "docs/notes/new.md"
    refused = propose(world, repo, new, "# A new note\n\n**Owner:** Cy\n", "--json")
    assert (refused.code, located(refused)) == (1, [("E-ENTRY-UNREGISTERED", new)]), refused.out
    adopting = proposed_repo(world, POLICY, name="adopting")
    adopted = propose(world, adopting, new, "# A new note\n\n**Owner:** Cy\n", "--json")
    assert (adopted.code, adopted.json()["errors"]) == (0, []), \
        f"under adopt_on_commit the commit would adopt it: {adopted.out}"


def test_ac182_the_stamp_names_the_proposed_blob_and_json_is_the_engine_response(world):
    repo = proposed_repo(world)
    text = TEXT_1 + "\nMore.\n"
    blob = run_bounded(["git", "hash-object", "--stdin", f"--path={NOTE_1}"], cwd=repo, env=world.env,
                       input=text.encode("utf-8"), capture_output=True, check=True).stdout.decode("ascii").strip()
    human = propose(world, repo, NOTE_1, text, "--verbose")
    assert human.code == 0, human.err
    stamped = stamp_block(human.out)
    assert stamped.coordinate.startswith("coordinate: ") and stamped.coordinate.endswith(f"; proposed: {NOTE_1} {blob}") \
        and [line for line in human.out.splitlines() if "proposed:" in line] == [stamped.coordinate], \
        f"the proposed blob ends the coordinate line, and no other: {human.out!r}"
    payload = propose(world, repo, NOTE_1, text, "--json").json()
    assert payload["coordinate"]["proposed"] == {"path": NOTE_1, "blob": blob}, payload["coordinate"]
    status, direct = engine_post(world, repo, "POST", "/v1/check",
                                 {"tree": "worktree", "changed": True, "propose": {"path": NOTE_1, "text": text}},
                                 door=False)
    assert status == 200 and json.loads(direct) == payload, f"--json is POST /v1/check's response: {direct!r}"


@pytest.mark.parametrize("argv,data", [
    pytest.param(("--propose", NOTE_1, "--tree", "staged"), TEXT_1.encode("utf-8"), id="with-tree"),
    pytest.param(("--propose", ".git/config"), b"[core]\n", id="under-git"),
    pytest.param(("--propose", "../outside.md"), b"# Outside\n", id="outside"),
    pytest.param(("--propose", NOTE_1), b"# NOTE-1 \xff\n", id="not-utf-8"),
])
def test_ac182_a_misused_propose_is_a_usage_error(world, argv, data):
    repo = proposed_repo(world, name="misused")
    before = snapshot(world, repo)
    result = world.tessr(repo, "check", *argv, "--json", stdin=data)
    assert snapshot(world, repo) == before
    payload = result.json()
    error = payload["error"][0] if isinstance(payload["error"], list) else payload["error"]
    assert (result.code, error["code"]) == (1, "E-CLI-USAGE"), result.out
