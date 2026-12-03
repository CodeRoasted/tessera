"""Schema 7's keys (UG-15.3, UG-14.1): `citations.history`, `max_age`, `check_links` and the entry shape are accepted,
and only what arms C5 and C6 judge is a finding; S10 to S13 and
the schema refuse their misuse, one error each (the configuration clauses of AC-160 to AC-163, AC-166, AC-171, AC-179
and AC-180)."""

from __future__ import annotations

import pytest

from support.world import local_repo_with

SHAPED_REGISTRIES = """\
schema = 14

[project]
name = "shapes"

[citations]
history = ["CHANGELOG.md", "docs/history/**"]

[registries.adr]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.adr.shape]
enforce = "new"
headings = "closed"
max_lines = 400
cited_from = ["notes", "unregistered"]

[[registries.adr.shape.sections]]
label = "1"
title = "Context"

[[registries.adr.shape.sections]]
label = "2"
title = "Decision"

[[registries.adr.shape.sections]]
title = "Notes"
required = false
max_lines = 40

[[registries.adr.shape.fields]]
name = "Status"
value = "enum"
values = ["accepted", "superseded"]

[[registries.adr.shape.fields]]
name = "Date"
value = "date"

[[registries.adr.shape.fields]]
name = "Minted"
value = "granted"
required = false

[[registries.adr.shape.fields]]
name = "Owner"
cites = ["notes"]

[[registries.adr.shape.fields]]
name = "Related"
value = "addresses"
cites = ["adr", "tasks"]
required = false

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1
check_links = true

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
lifetime = "temporary"
max_age = 30

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]
max_entries = 12

[[registries.tasks.shape.fields]]
name = "Done when"

[[registries.tasks.shape.fields]]
name = "After"
required = false
cites = ["tasks"]

[registries.glossary]
prefix = "TERM"
title = "Glossary"
counter_start = 1

[registries.glossary.storage]
kind = "file"
path = "docs/glossary.md"

[registries.glossary.rows]
on = "table"
column = "Term"
key = "text"

[registries.glossary.shape]
enforce = "all"
cited_from = ["adr"]
"""

# Entries the shapes above refuse, and a dead link C5 would refuse once it is built.
SHAPED_FILES = {
    "docs/adr/DEC-1.md": "# DEC-1 — First\n\nNo field and no section.\n",
    "docs/notes/NOTE-1.md": "# NOTE-1 — Note\n\nCites DEC-1 and [a dead link](missing.md).\n",
    "docs/tasks.md": "# Tasks\n\n## JOB-1 — One\n\nNo field.\n",
    "docs/glossary.md": "# Glossary\n\n| Term | Meaning |\n|---|---|\n| shape | what an entry holds |\n",
    "README.md": "See DEC-1.\n",
}


def shaped_repo(world, registries: str = SHAPED_REGISTRIES, name: str = "shaped"):
    return local_repo_with(world, SHAPED_FILES, registries, name=name, adopt=("docs/glossary.md",))


def errors_of(result) -> list[tuple[str, str]]:
    payload = result.json()
    assert "error" in payload, f"expected an error, got {payload}"
    errors = payload["error"] if isinstance(payload["error"], list) else [payload["error"]]
    return [(error["code"], error["location"]) for error in errors]


# The adr shape is enforced on new entries (UG-14.3), set by the fixture's one commit, a root that also declares adr:
# that root is adr's adoption commit and its baseline (ADR-21.2), so DEC-1, which it adopts, is grandfathered; the tasks
# shape judges every entry; notes declares check_links = true, so its dead link is C5's.
SHAPE_FINDINGS = [("E-LINK-TARGET", "docs/notes/NOTE-1.md:3:17",
                   "the link to missing.md resolves to docs/notes/missing.md, no tracked path of the default tree"),
                  ("E-SHAPE-FIELD", "docs/tasks.md:3:4", "JOB-1 lacks the required field Done when")]


def test_schema_7_accepts_every_key_and_only_the_links_and_shape_arms_judge(world):
    repo = shaped_repo(world)
    for argv in (("setup", "validate",), ("setup", "validate", "--worktree")):
        result = world.tessr(repo, *argv)
        assert (result.code, result.err) == (0, ""), f"tessr {' '.join(argv)}: {result.err}"
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    found = [(error["code"], error["location"], error["message"]) for error in checked.json()["errors"]]
    assert (checked.code, found) == (1, SHAPE_FINDINGS), \
        f"only arms C5 and C6 judge these keys, so their findings are the only ones: {checked.out}"
    root = world.git(repo, "rev-list", "--max-parents=0", "HEAD")
    assert checked.json()["baselines"] == {"adr": root}, f"set by the root that adopts adr, its baseline: {checked.out}"


def _replace(old: str, new: str) -> str:
    assert SHAPED_REGISTRIES.count(old) == 1, f"{old!r} occurs {SHAPED_REGISTRIES.count(old)} times"
    return SHAPED_REGISTRIES.replace(old, new)


R = ".tessera/registries.toml#registries."
MISUSES = [
    pytest.param(_replace('cited_from = ["notes", "unregistered"]', 'cited_from = ["notes", "ghosts"]'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.cited_from[1]", "S10"), id="S10-cited-from"),
    pytest.param(_replace('cites = ["adr", "tasks"]', 'cites = ["adr", "ghosts"]'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.fields[4].cites[1]", "S10"), id="S10-cites"),
    pytest.param(_replace('check_links = true\n', 'check_links = true\nmax_age = 30\n'),
                 ("E-CONFIG-SEMANTIC", R + "notes.max_age", "S11"), id="S11-max-age"),
    pytest.param(_replace('[registries.glossary.shape]\n', '[registries.glossary.shape]\nmax_entries = 3\n'),
                 ("E-CONFIG-SEMANTIC", R + "glossary.shape.max_entries", "S11"), id="S11-max-entries"),
    pytest.param(_replace('[registries.glossary.shape]\n', '[registries.glossary.shape]\nheadings = "closed"\n'),
                 ("E-CONFIG-SEMANTIC", R + "glossary.shape.headings", "S12"), id="S12-table-rows"),
    pytest.param(_replace('title = "Notes"\nrequired', 'title = "Decision"\nrequired'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.sections[2].title", "S13"), id="S13-section-title"),
    pytest.param(_replace('label = "2"', 'label = "1"'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.sections[1].label", "S13"), id="S13-section-label"),
    pytest.param(_replace('name = "Minted"', 'name = "Date"'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.fields[2].name", "S13"), id="S13-field-name"),
    pytest.param(_replace('value = "date"\n', 'value = "date"\nvalues = ["2026-10-28"]\n'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.fields[1].values", "S13"), id="S13-values-not-enum"),
    pytest.param(_replace('values = ["accepted", "superseded"]\n', ""),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.fields[0].values", "S13"), id="S13-enum-without-values"),
    pytest.param(_replace('value = "date"\n', 'value = "date"\ncites = ["notes"]\n'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.fields[1].cites", "S13"), id="S13-cites-on-date"),
    pytest.param(_replace('label = "2"', 'label = "D2"'),
                 ("E-CONFIG-SEMANTIC", R + "adr.shape.sections[1].label", "S13"), id="S13-label-no-rule-admits"),
    pytest.param(_replace("max_entries = 12\n", 'max_entries = 12\n\n[[registries.tasks.shape.sections]]\nlabel = "1"\n'),
                 ("E-CONFIG-SEMANTIC", R + "tasks.shape.sections[0].label", "S13"), id="S13-label-no-form"),
    pytest.param(_replace("check_links = false", 'check_links = "no"'),
                 ("E-CONFIG-SCHEMA", R + "adr.check_links", "type"), id="schema-check-links"),
    pytest.param(_replace('enforce = "new"', 'enforce = "some"'),
                 ("E-CONFIG-SCHEMA", R + "adr.shape.enforce", "pattern"), id="schema-enforce"),
    pytest.param(_replace('title = "Notes"\nrequired = false', "required = false"),
                 ("E-CONFIG-SCHEMA", R + "adr.shape.sections[2]", "required"), id="schema-section-unnamed"),
    pytest.param(_replace('history = ["CHANGELOG.md", "docs/history/**"]', 'history = ["/CHANGELOG.md"]'),
                 ("E-CONFIG-SCHEMA", ".tessera/registries.toml#citations.history[0]", "format"), id="schema-record"),
]


@pytest.mark.parametrize("registries,expected", MISUSES)
def test_schema_7_misuse_is_one_error(world, registries, expected):
    repo = world.repo("misused")
    world.write_config(repo, registries, remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    code, location, rule = expected
    assert (result.code, errors_of(result)) == (1, [(code, location)]), \
        f"expected exactly {(code, location)} (rule {rule}), exit 1; found exit {result.code}, {errors_of(result)}"
    human = world.tessr(repo, "setup", "validate", "--worktree")
    assert human.err.startswith(f"tessr: error[{code}]: {location}: "), human.err
