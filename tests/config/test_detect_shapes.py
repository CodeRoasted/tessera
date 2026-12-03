"""`tessr setup detect` proposes an entry shape (UG-14.1, ADR-21): AC-181. The fields and sections the entries already hold,
the narrowest value kind, `cites` when one registry covers every citation, `headings = "closed"` when nothing else
stands and `enforce = "new"` when the proposal refuses an entry; never a cap, an `enum`, a `granted` field or
`cited_from`. A file registry is read through its declared rows; a declared shape is reported against, never
changed."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.world import local_repo_with

ROWS_REGISTRIES = """\
schema = 14

[project]
name = "detected"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "heading"
level = 2

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

def row(number: int, after: int | None = None, date_twice: bool = False) -> str:
    lines = [f"## NOTE-{number} — Note {number}", "", f"**Date:** 2026-10-0{number}."]
    if after is not None:
        lines.append(f"**After:** NOTE-{after}.")
    if date_twice:
        lines.append(f"**Date:** 2026-10-0{number}.")
    lines += [f"**Done when:** note {number} is read", "", f"Body {number}.", ""]
    return "\n".join(lines) + "\n"


NOTES = "# Notes\n\n" + row(1) + row(2, after=1) + row(3, after=2) + row(4) + "More of note 4.\n"
ADDED = [
    "+[registries.notes.shape]",
    '+headings = "closed"',
    "+",
    "+[[registries.notes.shape.fields]]",
    '+name = "Date"',
    '+value = "date"',
    "+",
    "+[[registries.notes.shape.fields]]",
    '+name = "After"',
    "+required = false",
    '+value = "addresses"',
    '+cites = ["notes"]',
    "+",
    "+[[registries.notes.shape.fields]]",
    '+name = "Done when"',
    "+",
]


def repo_with(world, files: dict[str, str], registries: str = ROWS_REGISTRIES, name: str = "detected") -> Path:
    return local_repo_with(world, {"docs/adr/.keep": "", **files}, registries=registries, name=name)


def added(diff: str) -> list[str]:
    return [line for line in diff.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))]


def report_of(payload: dict, key: str) -> dict:
    return next(item for item in payload["registries"] if item["registry"] == key)


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def test_ac181_a_file_registry_of_heading_rows_gets_its_shape_proposed(world):
    repo = repo_with(world, {"docs/notes.md": NOTES})
    untouched = snapshot(world, repo)
    plan = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert snapshot(world, repo) == untouched, "--plan writes nothing"
    payload = plan.json()
    assert added(payload["diff"]) == ADDED, payload["diff"]
    shape = report_of(payload, "notes")["shape"]
    assert (shape["entries"], shape["longest"], shape["declared"], shape["refused"]) == (4, 8, False, []), shape
    text = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan").out
    assert "  shape: 4 entries, the longest 8 lines" in text, text
    for word in ("max_lines", "max_entries", "enum", "granted", "cited_from", "enforce"):
        assert word not in payload["diff"], f"{word} is a policy, never proposed: {payload['diff']}"
    applied = world.tessr(repo, "setup", "detect", "notes", "--shape", "--json")
    assert (applied.code, applied.json()["diff"]) == (0, payload["diff"]), applied.out
    declared = tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]["notes"]["shape"]
    assert [field["name"] for field in declared["fields"]] == ["Date", "After", "Done when"], declared
    again = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert (again.code, again.json()["diff"]) == (0, ""), again.out
    world.commit_all(repo, "the proposed shape")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, checked.json()["errors"]) == (0, []), f"every row fits its proposed shape: {checked.out}"


def test_ac181_a_proposal_that_refuses_an_entry_adds_enforce_new_and_names_it(world):
    notes = NOTES.replace(row(3, after=2), row(3, after=2, date_twice=True))
    repo = repo_with(world, {"docs/notes.md": notes}, name="twice")
    payload = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json").json()
    assert added(payload["diff"])[:3] == ["+[registries.notes.shape]", '+enforce = "new"', '+headings = "closed"'], \
        payload["diff"]
    refused = report_of(payload, "notes")["shape"]["refused"]
    assert [(item["entry"], item["code"]) for item in refused] == [("NOTE-3", "E-SHAPE-FIELD")], refused
    assert "written twice" in refused[0]["message"], refused
    text = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan").out
    assert 'shape: enforce = "new" proposed, it refuses NOTE-3: E-SHAPE-FIELD' in text, text


DOCUMENT = "# DEC-{n} — Decision {n}\n\n## Context\n\nWhy {n}.\n\n## Decision\n\nWhat {n}.\n"


def test_ac181_a_directory_registry_gets_its_sections_proposed_in_their_agreed_order(world):
    repo = repo_with(world, {f"docs/adr/DEC-{n}.md": DOCUMENT.format(n=n) for n in (1, 2, 3)}, name="sections")
    payload = world.tessr(repo, "setup", "detect", "adr", "--shape", "--plan", "--json").json()
    assert added(payload["diff"]) == ["+[registries.adr.shape]", '+headings = "closed"', "+",
                                      "+[[registries.adr.shape.sections]]", '+title = "Context"', "+",
                                      "+[[registries.adr.shape.sections]]", '+title = "Decision"', "+"], payload["diff"]
    shape = report_of(payload, "adr")["shape"]
    assert [(item["section"], item["longest"]) for item in shape["sections"]] == [("Context", 3), ("Decision", 3)], shape


def test_ac181_sections_whose_order_is_not_agreed_are_not_proposed_and_the_documents_are_named(world):
    swapped = "# DEC-3 — Decision 3\n\n## Decision\n\nWhat 3.\n\n## Context\n\nWhy 3.\n"
    files = {f"docs/adr/DEC-{n}.md": DOCUMENT.format(n=n) for n in (1, 2)}
    repo = repo_with(world, {**files, "docs/adr/DEC-3.md": swapped}, name="unordered")
    payload = world.tessr(repo, "setup", "detect", "adr", "--shape", "--plan", "--json").json()
    assert added(payload["diff"]) == [], f"no section has an agreed place, so no shape is proposed: {payload['diff']}"
    unordered = report_of(payload, "adr")["shape"]["unordered"]
    assert [(item["section"], item["entries"]) for item in unordered] == [
        ("Context", ["DEC-1", "DEC-2", "DEC-3"]), ("Decision", ["DEC-1", "DEC-2", "DEC-3"])], unordered
    text = world.tessr(repo, "setup", "detect", "adr", "--shape", "--plan").out
    assert "  shape: section Context has no agreed place: DEC-1, DEC-2, DEC-3 disagree" in text, text


DECLARED = ROWS_REGISTRIES + """
[registries.notes.shape]
max_lines = 7

[[registries.notes.shape.fields]]
name = "Owner"
"""


def test_ac181_a_declared_shape_gets_no_diff_and_each_rule_names_the_entries_it_refuses(world):
    repo = repo_with(world, {"docs/notes.md": NOTES}, registries=DECLARED, name="declared")
    payload = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json").json()
    assert payload["diff"] == "", payload["diff"]
    shape = report_of(payload, "notes")["shape"]
    assert (shape["declared"], shape["proposed"]) == (True, None), shape
    assert [(item["rule"], item["refused"]) for item in shape["rules"]] == [
        ("fields.Owner", ["NOTE-1", "NOTE-2", "NOTE-3", "NOTE-4"]), ("max_lines", ["NOTE-4"])], shape["rules"]
    text = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan").out
    assert "  shape rule max_lines: refuses NOTE-4" in text, text


NAMED = ROWS_REGISTRIES + """
[global]
files = ["docs/names.md"]
prefix = "TERM"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""


def test_a_field_citing_the_global_registry_alone_gets_no_cites_and_the_written_proposal_validates(world):
    """A field whose every Citation is a number of the Global registry: `cites` lists registries whose addresses a
    field must hold, and `setup validate` refuses the Global registry's key there (S10), so the proposal declares
    the field with no `cites`, and the configuration `setup detect` writes is one `setup validate` accepts. A field
    citing one other registry keeps its `cites`."""
    term = "TERM" + "-1"
    notes = "# Notes\n\n" + "".join(
        f"## NOTE-{n} — Note {n}\n\n**Term:** {term}.\n**After:** NOTE-1.\n\nBody {n}.\n\n" for n in (1, 2, 3))
    repo = repo_with(world, {"docs/notes.md": notes, "docs/names.md": "# Names\n\n| Name |\n|---|\n| Ledger |\n"},
                     registries=NAMED, name="named")
    plan = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    lines = added(plan.json()["diff"])
    assert '+name = "Term"' in lines and '+cites = ["notes"]' in lines, lines
    assert [line for line in lines if "cites" in line] == ['+cites = ["notes"]'], \
        f"the Global registry's key is never proposed in cites: {lines}"
    applied = world.tessr(repo, "setup", "detect", "notes", "--shape")
    assert applied.code == 0, applied.out + applied.err
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert validated.code == 0, f"setup detect wrote a configuration setup validate refuses:\n{validated.err}"
