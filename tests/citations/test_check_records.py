"""AC-160: the citations of a record (`citations.history`, ADR-7.2) are resolved and listed by `check`,
marked by `brief`, never a finding, never judged by a cite-from policy, and never rewritten by `sync`, `renumber`,
`migrate` or `move`; a path both excluded and a record is excluded."""

from __future__ import annotations

import json
from pathlib import Path

from support.fixing import offered
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "records"

[citations]
history = ["CHANGELOG.md", "docs/history/**"]
exclude = ["docs/history/skipped.md"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
cited_from = ["notes"]

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1
lifetime = "temporary"

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""
NOTE_1 = "# NOTE-1 — First\n\n## Kept\n\nKept text.\n"
NOTE_3 = "# NOTE-3 — Options\n\n## Options\n\n### Option A\n\nThe first.\n"
CHANGELOG = ("# Changelog\n\n- NOTE-1 landed.\n- NOTE-2 was retired.\n- NOTE-9 never was.\n"
             "- NOTE-draft-abc123-1 is a draft.\n")
HISTORY = "# v1\n\nSee NOTE-1.gone.\n"
LINE = "history: 5 citations in 2 files, 3 do not resolve (tessr check --json lists them)"
LISTED = [
    {"path": "CHANGELOG.md", "line": 3, "kind": "address", "address": "NOTE-1", "resolves": True, "code": None},
    {"path": "CHANGELOG.md", "line": 4, "kind": "address", "address": "NOTE-2", "resolves": True, "code": None},
    {"path": "CHANGELOG.md", "line": 5, "kind": "address", "address": "NOTE-9", "resolves": False,
     "code": "E-CITE-UNKNOWN"},
    {"path": "CHANGELOG.md", "line": 6, "kind": "address", "address": "NOTE-draft-abc123-1", "resolves": False,
     "code": "E-CITE-PROVISIONAL"},
    {"path": "docs/history/v1.md", "line": 3, "kind": "address", "address": "NOTE-1.gone", "resolves": False,
     "code": "E-CITE-SECTION"},
]


def records_repo(world, name: str = "records") -> Path:
    """NOTE-1 bound, NOTE-2 retired, NOTE-3 bound, JOB-1 a temporary row; the two records committed after."""
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": NOTE_1, "docs/notes/NOTE-2.md": "# NOTE-2 — Second\n",
                                   "docs/notes/NOTE-3.md": NOTE_3, "docs/jobs.md": "# Jobs\n\n## JOB-1 — Ship\n\nShip.\n"},
                           REGISTRIES, name=name)
    retired = world.tessr(repo, "retire", "--now", "NOTE-2", "--force")
    assert retired.code == 0, retired.err
    (repo / "docs/notes/NOTE-2.md").unlink()
    write_lf(repo / "CHANGELOG.md", CHANGELOG)
    (repo / "docs/history").mkdir(parents=True)
    write_lf(repo / "docs/history/v1.md", HISTORY)
    write_lf(repo / "docs/history/skipped.md", "NOTE-9 is excluded, not a record.\n")
    world.commit_all(repo, "the records")
    return repo


def test_ac160_records_are_resolved_listed_and_never_failed(world):
    repo = records_repo(world)
    for tree in ("worktree", "staged", "HEAD", "default"):
        human = world.tessr(repo, "check", "--tree", tree)
        assert (human.code, human.err) == (0, ""), f"--tree {tree}: a record's citation is never a finding: {human.err}"
        assert human.out.splitlines()[:2] == ["✓ 0 findings", LINE], f"--tree {tree}: {human.out!r}"
        payload = world.tessr(repo, "check", "--tree", tree, "--json").json()
        assert (payload["errors"], payload["history"]) == ([], LISTED), \
            f"--tree {tree}: expected the five record citations\n{json.dumps(LISTED, indent=1)}\nfound\n" \
            f"{json.dumps(payload['history'], indent=1)}"
    brief = world.tessr(repo, "brief", "NOTE-1", "--json")
    assert brief.code == 0, brief.err
    citers = {(item["path"], item["line"]): (group["address"], item["history"], item["outside_policy"])
              for group in brief.json()["cited_by"] for item in group["citers"]}
    assert citers == {("CHANGELOG.md", 3): ("NOTE-1", True, False),
                      ("docs/history/v1.md", 3): ("NOTE-1.gone", True, False)}, citers
    assert " · history" in world.tessr(repo, "brief", "NOTE-1").out


def test_ac160_a_record_is_judged_by_no_cite_from_policy_and_excluded_wins(world):
    repo = records_repo(world, "policy")
    write_lf(repo / "CHANGELOG.md", CHANGELOG + "- JOB-1 shipped.\n")
    world.git(repo, "add", "CHANGELOG.md")
    for tree in ("worktree", "staged"):
        payload = world.tessr(repo, "check", "--tree", tree, "--json").json()
        assert payload["errors"] == [], \
            f"--tree {tree}: a record citing a temporary entry or outside notes' cited_from is no finding: {payload}"
        assert {"path": "CHANGELOG.md", "line": 7, "kind": "address", "address": "JOB-1", "resolves": True,
                "code": None} in payload["history"], payload["history"]
        assert all(record["path"] != "docs/history/skipped.md" for record in payload["history"]), payload["history"]
    write_lf(repo / "README.md", "JOB-1 is cited from outside every temporary entry.\n")
    world.git(repo, "add", "README.md")
    rooted = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert [(error["code"], error["location"]) for error in rooted["errors"]] == [
        ("E-CITE-FROM", "README.md:1:1")], f"outside a record the same citation is still rooted: {rooted}"


def test_ac160_records_are_never_rewritten(world):
    repo = records_repo(world, "rewrites")
    record = CHANGELOG + "- NOTE-1.kept held, NOTE-3.options.option-a chosen.\n"
    write_lf(repo / "CHANGELOG.md", record)
    write_lf(repo / "README.md", "See NOTE-3.options.option-a.\n")
    write_lf(repo / "docs/notes/NOTE-3.md", NOTE_3 + "\nSee NOTE-1.kept.\n")
    world.commit_all(repo, "citations of two sections, in a record and elsewhere")
    records = {path: (repo / path).read_bytes() for path in ("CHANGELOG.md", "docs/history/v1.md")}

    def unchanged(verb: str) -> None:
        now = {path: (repo / path).read_bytes() for path in records}
        assert now == records, f"{verb} rewrote a record: {now}"

    synced = world.tessr(repo, "sync")
    assert synced.code == 0, synced.err
    unchanged("sync")

    write_lf(repo / "docs/notes/NOTE-1.md", NOTE_1.replace("## Kept", "## Held\n\n### Kept"))
    world.commit_all(repo, "the section Kept goes under Held")
    planned = [(error["location"].split(":")[0], error["found"], error["expected"]) for error in offered(world, repo)
               if error["rewrites"]]
    assert planned == [("docs/notes/NOTE-3.md", "NOTE-1.kept", "NOTE-1.held.kept")], planned
    fixed = world.tessr(repo, "fix", "--json")
    assert fixed.code == 0, fixed.out
    unchanged("fix")
    world.commit_all(repo, "renumbered")

    anchored = REGISTRIES.replace('[registries.notes.shape]', '[registries.notes.document]\nkind = "markdown"\n\n'
                                  '[[registries.notes.document.labels]]\non = "heading"\nshape = "token"\n'
                                  'syntax = " {{#{label}}}"\nat = "end"\nrequired = true\n\n[registries.notes.shape]')
    world.write_config(repo, anchored, remote="")
    migrated = world.tessr(repo, "registry", "migrate", "notes", "--json")
    assert migrated.code == 0, migrated.out
    assert [(item["path"], item["from"], item["to"]) for item in migrated.json()["rewrites"]] == [
        ("README.md", "NOTE-3.options.option-a", "NOTE-3.option-a"),
        ("docs/notes/NOTE-3.md", "NOTE-1.held.kept", "NOTE-1.kept")], migrated.out
    unchanged("migrate --apply")
    world.git(repo, "checkout", "-q", "--", ".")

    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/kept-notes", "--json")
    assert moved.code == 0, moved.out
    unchanged("move --apply")
