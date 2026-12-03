"""The staged rollout of an entry shape (UG-14.3, ADR-21): AC-180. Under `shape.enforce = "new"` the entries bound or
followed in the baseline B's tree are not judged by C6, a citation whose line blame attributes to B or an ancestor is
not judged by `cited_from`, and `tessr status` prints one `notice[shape]` counting what the shape would refuse among
them at the default branch's commit."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "rollout"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"
"""

SHAPE = """
[registries.notes.shape]
enforce = "{enforce}"
cited_from = ["notes"]

[[registries.notes.shape.fields]]
name = "Owner"
"""

NOTE_1 = "docs/notes/NOTE-1-one.md"
NOTE_2 = "docs/notes/NOTE-2-two.md"
README = "# Readme\n\nSee NOTE-1.\n"
NEW_LINE = "\nsee NOTE-2.\n"


def shaped(enforce: str) -> str:
    return REGISTRIES + SHAPE.format(enforce=enforce)


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def rolled_out(world, name: str = "rollout") -> tuple[Path, str, str]:
    """P (NOTE-1 and NOTE-2 without Owner, README.md citing NOTE-1), B (the shape, `enforce = "new"`), then N's tree
    staged: NOTE-3 without Owner and a README.md line citing NOTE-2. Returns the repository, B and NOTE-3's path."""
    repo = local_repo_with(world, {NOTE_1: "# NOTE-1 — One\n\nFirst.\n", NOTE_2: "# NOTE-2 — Two\n\nSecond.\n",
                                   "README.md": README}, registries=REGISTRIES, name=name)
    world.write_config(repo, shaped("new"), remote="")
    base = world.commit_all(repo, "B: the notes shape, on new entries")
    minted = world.tessr(repo, "mint", "notes", "Three", "--json")
    assert minted.code == 0, minted.out
    path = minted.json()["path"]
    write_lf(repo / path, "# NOTE-3 — Three\n\nThird, without an owner.\n")
    write_lf(repo / "README.md", README + NEW_LINE)
    world.git(repo, "add", "-A")
    return repo, base, path


def test_ac180_only_what_was_written_after_the_baseline_is_judged(world):
    repo, base, path = rolled_out(world)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-CITE-FROM", "README.md:5:5"), ("E-SHAPE-FIELD", f"{path}:1:3")]), \
        f"NOTE-1, NOTE-2 and README.md's older line are grandfathered: {staged.out}"
    sha = world.commit_all(repo, "N: NOTE-3 and a new citation")
    write_lf(repo / NOTE_1, "# NOTE-1 — One\n\nFirst, edited after B.\n")
    world.git(repo, "mv", NOTE_2, "docs/notes/NOTE-2-moved.md")
    world.git(repo, "add", "-A")
    later = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (later.code, located(later)) == (1, [("E-CITE-FROM", "README.md:5:5"), ("E-SHAPE-FIELD", f"{path}:1:3")]), \
        f"NOTE-1 edited and NOTE-2 moved exactly stay grandfathered: {later.out}"
    committed = world.tessr(repo, "check", "--tree", sha, "--json")
    assert located(committed) == located(staged), committed.out


def test_ac180_two_clones_at_one_coordinate_give_byte_identical_output(world):
    repo, _, _ = rolled_out(world)
    sha = world.commit_all(repo, "N")
    other = world.root / "other"
    world.git(world.root, "clone", "-q", str(repo), str(other))
    world.git(other, "fetch", "-q", str(repo), "+refs/tessera/*:refs/tessera/*")
    first = world.tessr(repo, "check", "--tree", sha, "--json")
    second = world.tessr(other, "check", "--tree", sha, "--json")
    assert first.code == 1 and first.out == second.out, f"{first.out}\n!=\n{second.out}"
    assert world.tessr(repo, "status", "--json").json()["notices"] == \
        world.tessr(other, "status", "--json").json()["notices"]


def test_ac180_status_counts_what_the_shape_would_refuse_among_the_grandfathered(world):
    repo, base, path = rolled_out(world)
    world.commit_all(repo, "N")
    before = world.git(repo, "rev-parse", f"{base}^")
    status = world.tessr(repo, "status")
    assert status.code == 0, status.err
    lines = [line for line in status.out.splitlines() if line.startswith("notice[") or line.startswith("  next:")]
    assert lines == [
        "notice[shape]: notes: 2 grandfathered entries and 1 citation would be refused",
        '  next: list them: tessr status --json; fix each, then set enforce = "all" in [registries.notes.shape]'], \
        status.out
    notice, = status_notices(world, repo)
    assert (notice["kind"], notice["registry"], notice["path"], notice["baseline"], notice["refused"]) == \
        ("shape", "notes", "docs/notes", before, {"entries": 2, "citations": 1}), \
        f"the baseline is P, the commit before B: {notice}"
    assert [(finding["code"], finding["location"]) for finding in notice["findings"]] == [
        ("E-CITE-FROM", "README.md:3:5"), ("E-SHAPE-FIELD", f"{NOTE_1}:1:3"), ("E-SHAPE-FIELD", f"{NOTE_2}:1:3")], \
        json.dumps(notice, indent=1)
    for rel, text in ((NOTE_1, "# NOTE-1 — One\n\n**Owner:** Ana\n\nFirst.\n"),
                      (NOTE_2, "# NOTE-2 — Two\n\n**Owner:** Ben\n\nSecond.\n"),
                      ("README.md", "# Readme\n" + NEW_LINE)):
        write_lf(repo / rel, text)
    world.commit_all(repo, "the grandfathered fixed")
    fixed = world.tessr(repo, "status")
    assert fixed.code == 0 and \
        "notice[shape]: notes: no grandfathered entry or citation would be refused\n" in fixed.out, fixed.out
    assert '  next: set enforce = "all" in [registries.notes.shape]: every entry fits' in fixed.out, fixed.out


def status_notices(world, repo: Path) -> list[dict]:
    result = world.tessr(repo, "status", "--json")
    assert result.code == 0, result.out
    return [notice for notice in result.json()["notices"] if notice["kind"] == "shape"]


def test_ac180_enforce_all_landed_after_the_baseline_judges_everything_and_ends_the_notice(world):
    repo, _, path = rolled_out(world)
    world.commit_all(repo, "N")
    world.write_config(repo, shaped("all"), remote="")
    world.commit_all(repo, "enforce = all")
    committed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (committed.code, located(committed)) == (1, [
        ("E-CITE-FROM", "README.md:3:5"), ("E-CITE-FROM", "README.md:5:5"), ("E-SHAPE-FIELD", f"{NOTE_1}:1:3"),
        ("E-SHAPE-FIELD", f"{NOTE_2}:1:3"), ("E-SHAPE-FIELD", f"{path}:1:3")]), committed.out
    assert status_notices(world, repo) == [], "no notice once enforce = all lands"


def test_ac180_enforce_takes_all_or_new_only(world):
    repo = world.repo("enforce")
    world.write_config(repo, shaped("some"), remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    payload = refused.json()
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    assert (refused.code, [(error["code"], error["location"]) for error in errors]) == \
        (1, [("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.notes.shape.enforce")]), refused.out


COUNTED = """\
schema = 14

[project]
name = "counted"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]
enforce = "{enforce}"
max_entries = 1
"""


def test_ac180_the_entry_count_is_never_grandfathered(world):
    found = {}
    for enforce in ("new", "all"):
        repo = local_repo_with(world, {"docs/tasks.md": "# Tasks\n\n## JOB-1 — One\n\nA.\n\n## JOB-2 — Two\n\nB.\n"},
                               registries=COUNTED.format(enforce=enforce), name=f"count-{enforce}")
        checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
        found[enforce] = (checked.code, located(checked))
    assert found["new"] == found["all"] == (1, [("E-SHAPE-COUNT", "docs/tasks.md:7:4")]), found


def test_ac180_the_shape_and_the_entries_it_refuses_land_in_one_commit(world):
    """B's configuration and NOTE-3 staged together on P: the tree reads the added shape as a tightening, its baseline
    is P, the desired state's commit, and the default branch has the same baseline once the commit lands."""
    repo = local_repo_with(world, {NOTE_1: "# NOTE-1 — One\n\nFirst.\n", NOTE_2: "# NOTE-2 — Two\n\nSecond.\n",
                                   "README.md": README}, registries=REGISTRIES, name="onecommit")
    before = world.git(repo, "rev-parse", "HEAD")
    minted = world.tessr(repo, "mint", "notes", "Three", "--json")
    assert minted.code == 0, minted.out
    path = minted.json()["path"]
    write_lf(repo / path, "# NOTE-3 — Three\n\nThird, without an owner.\n")
    world.write_config(repo, shaped("new"), remote="")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-SHAPE-FIELD", f"{path}:1:3")]), \
        f"NOTE-1 and NOTE-2 are grandfathered on the branch: {staged.out}"
    assert staged.json()["configuration"]["tightened"] == ["registries.notes.shape"], staged.out
    assert staged.json()["baselines"] == {"notes": before}, f"the branch's baseline is P: {staged.out}"
    world.commit_all(repo, "B and N in one commit")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert located(landed) == located(staged), f"the default branch grandfathers the same entries: {landed.out}"
    assert landed.json()["baselines"] == {"notes": before}, f"and the same baseline once landed: {landed.out}"
    notice, = status_notices(world, repo)
    assert notice["baseline"] == before, f"the baseline is P, the commit before the one that set enforce: {notice}"


def test_ac180_a_root_commit_declaring_the_registry_under_new_is_its_adoption(world):
    """The root commit declares `notes` under `enforce = "new"` with NOTE-1 and NOTE-2, neither holding `Owner`: it is
    the adoption, so both are grandfathered, the baseline `"tree"` before it lands and the root commit once it has,
    and `tessr status` names that commit in its notice (ADR-21.2)."""
    repo = world.repo("rooted")
    world.write_config(repo, shaped("new"), remote="")
    for rel, text in ((NOTE_1, "# NOTE-1 — One\n\nFirst.\n"), (NOTE_2, "# NOTE-2 — Two\n\nSecond.\n"),
                      ("README.md", README)):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged), staged.json()["baselines"]) == (0, [], {"notes": "tree"}), staged.out
    root = world.commit_all(repo, "the root: notes adopted under enforce = new")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, located(landed), landed.json()["baselines"]) == (0, [], {"notes": root}), landed.out
    notice, = status_notices(world, repo)
    assert (notice["baseline"], notice["refused"]["entries"]) == (root, 2), notice



DECISIONS = """
[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n}-{title}.md"
"""
DEC_1 = "docs/decisions/DEC-1-queue.md"


def test_ac180_a_renumber_keeps_a_grandfathered_citation_on_the_line_it_rewrites(world):
    """P's README.md line cites NOTE-1, which B's `cited_from` grandfathers, and DEC-1's section `decision`. A change
    rewrites that section's heading and text, and `tessr fix renumber` rewrites its Citation on that line: NOTE-1, left
    as written, keeps the line's commit and stays grandfathered."""
    repo = local_repo_with(world, {NOTE_1: "# NOTE-1 — One\n\nFirst.\n", NOTE_2: "# NOTE-2 — Two\n\nSecond.\n",
                                   DEC_1: "# DEC-1 — Queue\n\n## Decision\n\nA table.\n",
                                   "README.md": "# Readme\n\nSee NOTE-1, as DEC-1.decision says.\n"},
                           registries=REGISTRIES + DECISIONS, name="renumbered")
    world.write_config(repo, shaped("new") + DECISIONS, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    write_lf(repo / DEC_1, "# DEC-1 — Queue\n\n## Outcome\n\nA broker.\n")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-CITE-IDENTITY", "README.md:3:16")]), staged.out
    renumbered = world.tessr(repo, "fix", "renumber", "DEC-1.decision=DEC-1.outcome")
    assert renumbered.code == 0, renumbered.out
    assert (repo / "README.md").read_text("utf-8") == "# Readme\n\nSee NOTE-1, as DEC-1.outcome says.\n"
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (0, []), \
        f"NOTE-1 stays grandfathered on the line the renumber rewrote: {staged.out}"
