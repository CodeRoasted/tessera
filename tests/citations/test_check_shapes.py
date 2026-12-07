"""Arm C6, the entry shape (UG-14.1, ADR-21): AC-162 (required fields and their values, and the skeleton `mint` writes),
AC-163 (the entry cap and `E-MINT-COUNT`), AC-164 (the entry and section line caps) and AC-179 (required sections,
their order and closed headings). A shape finding is refused in
a staged tree and in a commit and allowed in the working tree."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import local_repo_with, run_bounded, write_lf

FIELDS = """
[[registries.{key}.shape.fields]]
name = "Owner"

[[registries.{key}.shape.fields]]
name = "Minted"
value = "granted"

[[registries.{key}.shape.fields]]
name = "Due"
value = "date"
required = false

[[registries.{key}.shape.fields]]
name = "Size"
value = "enum"
values = ["S", "M"]
required = false

[[registries.{key}.shape.fields]]
name = "After"
value = "addresses"
cites = ["tasks"]
required = false

[[registries.{key}.shape.fields]]
name = "Done when"
cites = ["acceptance"]

[[registries.{key}.shape.fields]]
name = "Words"
required = false
"""

REGISTRIES = """\
schema = 14

[project]
name = "shapes"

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
""" + FIELDS.format(key="tasks") + """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
""" + FIELDS.format(key="notes") + """
[registries.acceptance]
prefix = "CRIT"
title = "Criteria"
counter_start = 1

[registries.acceptance.storage]
kind = "directory"
path = "docs/criteria"
"""

TASKS = "docs/tasks.md"


def fields_repo(world) -> Path:
    """`tasks` and `notes` declaring the AC-162 fields, `acceptance` holding CRIT-1, no entry yet in the two shaped
    registries."""
    return local_repo_with(world, {TASKS: "# Tasks\n", "docs/notes/.keep": "",
                                   "docs/criteria/CRIT-1.md": "# CRIT-1 — Shipped\n\nIt ships.\n"},
                           registries=REGISTRIES, name="fields")


def granted_day(world, repo: Path, key: str, number: int) -> str:
    text = world.ledger_file(repo, f"refs/tessera/alloc/{key}", "granted") or ""
    days = dict(line.split("\t") for line in text.splitlines())
    assert str(number) in days, f"the ledger of {key} records no grant day for {number}: {text!r}"
    return days[str(number)]


def refusal(result) -> dict:
    payload = result.json()
    assert "error" in payload, f"expected a refusal, got {payload}"
    return payload["error"][0] if isinstance(payload["error"], list) else payload["error"]


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def staged(world, repo: Path, *paths: str):
    world.git(repo, "add", "--", *paths)
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def write(repo: Path, rel: str, text: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / rel, text)


# -- AC-162: the skeleton, unfilled then filled ----------------------------------------------------------------

def test_ac162_mint_writes_the_required_field_lines_and_the_unfilled_skeleton_is_refused_at_commit(world):
    repo = fields_repo(world)
    minted = world.tessr(repo, "mint", "tasks", "Ship it", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "JOB-1"), minted.out
    day = granted_day(world, repo, "tasks", 1)
    expected = f"# Tasks\n\n## JOB-1 — Ship it\n\n**Owner:**\n**Minted:** {day}\n**Done when:**\n"
    assert (repo / TASKS).read_text("utf-8") == expected, (repo / TASKS).read_text("utf-8")
    note = world.tessr(repo, "mint", "notes", "Ship it", "--json")
    assert (note.code, note.json()["id"]) == (0, "NOTE-1"), note.out
    path = note.json()["path"]
    note_day = granted_day(world, repo, "notes", 1)
    assert (repo / path).read_text("utf-8") == \
        f"# NOTE-1 — Ship it\n\n**Owner:**\n**Minted:** {note_day}\n**Done when:**\n", (repo / path).read_text("utf-8")
    refused = staged(world, repo, TASKS, path)
    assert (refused.code, located(refused)) == (1, [
        ("E-SHAPE-FIELD", f"{path}:3:1"), ("E-SHAPE-FIELD", f"{path}:5:1"),
        ("E-SHAPE-FIELD", f"{TASKS}:5:1"), ("E-SHAPE-FIELD", f"{TASKS}:7:1")]), refused.out
    assert all("no value" == error["found"] for error in errors_of(refused)), errors_of(refused)
    assert [error["message"] for error in errors_of(refused)] == [
        "NOTE-1's field Owner holds no value", "NOTE-1's field Done when holds no value",
        "JOB-1's field Owner holds no value", "JOB-1's field Done when holds no value"], errors_of(refused)
    assert [error["next"] for error in errors_of(refused)] == 2 * [
        "write the value after the field's name, or in the lines below it: **Owner:** <text>",
        "write the value after the field's name, or in the lines below it: **Done when:** <text>"], errors_of(refused)
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (drafted.code, errors_of(drafted)) == (1, []), f"a draft holds no finding, its commit refused: {drafted.out}"
    for rel in (TASKS, path):
        text = (repo / rel).read_text("utf-8")
        write(repo, rel, text.replace("**Owner:**\n", "**Owner:** Ana\n")
              .replace("**Done when:**\n", "**Done when:** CRIT-1 passes\n"))
    filled = staged(world, repo, TASKS, path)
    assert (filled.code, errors_of(filled)) == (0, []), filled.out
    committed = world.commit_all(repo, "two filled entries")
    assert world.tessr(repo, "check", "--tree", committed).code == 0


def test_ac162_sync_writes_the_grant_day_on_a_drafts_empty_granted_line(world):
    repo = fields_repo(world)
    drafted = world.tessr(repo, "mint", "tasks", "--provisional", "Ship it", "--json")
    assert drafted.code == 0, drafted.out + drafted.err
    draft = drafted.json()["id"]
    assert (repo / TASKS).read_text("utf-8") == f"# Tasks\n\n## {draft} — Ship it\n\n**Owner:**\n**Minted:**\n**Done when:**\n"
    noted = world.tessr(repo, "mint", "notes", "--provisional", "A note", "--json")
    assert noted.code == 0, noted.out + noted.err
    note = repo / noted.json()["path"]
    write_lf(note, note.read_text("utf-8").replace("**Minted:**\n", "**Minted:** 2001-01-01\n"))
    plan = world.tessr(repo, "sync", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    [day] = {item["day"] for item in plan.json()["days"]}
    assert [(item["name"], item["path"], item["line"]) for item in plan.json()["days"]] == [("Minted", TASKS, 6)], \
        f"one write, the draft row's empty line; the note's filled line is the author's: {plan.out}"
    text = world.tessr(repo, "sync", "--plan")
    assert f"would write Minted: {day} {TASKS}:6" in text.out.splitlines(), text.out
    synced = world.tessr(repo, "sync")
    assert synced.code == 0, synced.out + synced.err
    assert f"  wrote Minted: {day} in {TASKS}" in synced.out.splitlines(), synced.out
    assert day == granted_day(world, repo, "tasks", 1), "the day the ledger's granted file records for the row"
    assert (repo / TASKS).read_text("utf-8") == f"# Tasks\n\n## JOB-1 — Ship it\n\n**Owner:**\n**Minted:** {day}\n**Done when:**\n"
    granted_note = next((repo / "docs/notes").glob("NOTE-1*.md"))
    assert "**Minted:** 2001-01-01\n" in granted_note.read_text("utf-8"), "a filled line is left as written"
    write(repo, TASKS, (repo / TASKS).read_text("utf-8").replace("**Owner:**\n", "**Owner:** Ana\n")
          .replace("**Done when:**\n", "**Done when:** CRIT-1 passes\n"))
    passed = staged(world, repo, TASKS)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


def test_ac162_a_draft_is_judged_by_its_shape_as_the_entry_its_grant_makes_it(world):
    """A draft is judged as its final id will be (ADR-34.2.11.1): a provisional row and a provisional file, their
    skeletons unfilled, are refused at commit as JOB-1 and NOTE-1 are, but for their empty `granted` line, which the
    grant fills (UGD-14.4); filled, they pass. A `granted` value written in a draft is the author's, and no grant day is
    recorded yet, so it is refused."""
    repo = fields_repo(world)
    row = world.tessr(repo, "mint", "tasks", "--provisional", "Ship it", "--json")
    note = world.tessr(repo, "mint", "notes", "--provisional", "A note", "--json")
    assert (row.code, note.code) == (0, 0), row.out + note.out
    task, path = row.json()["id"], note.json()["path"]
    shape_codes = ("E-SHAPE-FIELD", "E-SHAPE-LINES", "E-SHAPE-SECTION", "E-SHAPE-COUNT")

    def shaped(result) -> list[tuple[str, str, str]]:
        return [(error["code"], error["location"], error["message"]) for error in errors_of(result)
                if error["code"] in shape_codes]

    refused = staged(world, repo, TASKS, path)
    note_id = note.json()["id"]
    assert shaped(refused) == [
        ("E-SHAPE-FIELD", f"{path}:3:1", f"{note_id}'s field Owner holds no value"),
        ("E-SHAPE-FIELD", f"{path}:5:1", f"{note_id}'s field Done when holds no value"),
        ("E-SHAPE-FIELD", f"{TASKS}:5:1", f"{task}'s field Owner holds no value"),
        ("E-SHAPE-FIELD", f"{TASKS}:7:1", f"{task}'s field Done when holds no value")], refused.out
    for rel in (TASKS, path):
        text = (repo / rel).read_text("utf-8")
        write(repo, rel, text.replace("**Owner:**\n", "**Owner:** Ana\n")
              .replace("**Done when:**\n", "**Done when:** CRIT-1 passes\n"))
    filled = staged(world, repo, TASKS, path)
    assert shaped(filled) == [], f"the empty Minted line is the grant's to write: {filled.out}"
    write(repo, path, (repo / path).read_text("utf-8").replace("**Minted:**\n", "**Minted:** 2001-01-01\n"))
    dated = staged(world, repo, path)
    assert [(code, location) for code, location, _ in shaped(dated)] == [("E-SHAPE-FIELD", f"{path}:4:1")], dated.out


def test_ac162_a_drafted_adoption_is_judged_by_its_shape_but_for_its_granted_line(world):
    """A drafted adoption is judged by its shape as the entry its grant makes it (ADR-34.2.11.1), but its `granted`
    line, which the grant never edits and whose day only the grant records (UGD-14.4), is not judged before it."""
    repo = fields_repo(world)
    loose = "docs/notes/loose.md"
    write(repo, loose, "# Loose\n\n**Owner:**\n**Minted:** 2001-01-01\n**Done when:** CRIT-1 passes\n")
    adopted = world.tessr(repo, "adopt", "--provisional", loose, "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    refused = staged(world, repo, loose, ".tessera")
    assert [(error["code"], error["location"]) for error in errors_of(refused) if error["code"].startswith("E-SHAPE")] \
        == [("E-SHAPE-FIELD", f"{loose}:3:1")], f"Owner holds no value; Minted is the grant's: {refused.out}"


def test_ac164_a_draft_in_the_tree_standing_for_the_adoption_commit_is_grandfathered_with_every_entry(world):
    """In the tree that first declares a registry under `enforce = "new"`, every entry is grandfathered (ADR-21.2), and
    so is a draft, the entry its grant makes it: under `"all"` both are judged."""
    repo = world.repo("first")
    found = {}
    for enforce in ("new", "all"):
        write(repo, ".tessera/registries.toml", "schema = 14\n\n[allocator]\nremote = \"\"\n\n[project]\nname = \"first\"\n"
              "default_branch = \"main\"\n\n[registries.adr]\nprefix = \"DEC\"\ntitle = \"Decisions\"\n"
              "counter_start = 1\n\n[registries.adr.storage]\nkind = \"directory\"\npath = \"docs/adr\"\n\n"
              f"[registries.adr.shape]\nmax_lines = 2\nenforce = \"{enforce}\"\n")
        write(repo, "docs/adr/DEC-1.md", "# DEC-1 — One\n\na\nb\nc\n")
        write(repo, "docs/adr/DEC-draft-0a1b2c-1.md", "# DEC-draft-0a1b2c-1 — Two\n\na\nb\nc\n")
        checked = staged(world, repo, ".")
        found[enforce] = [location for code, location in located(checked) if code == "E-SHAPE-LINES"]
    assert found == {"new": [], "all": ["docs/adr/DEC-1.md:1:3", "docs/adr/DEC-draft-0a1b2c-1.md:1:3"]}, found


def test_ac163_a_draft_counts_as_the_entry_its_grant_makes_it(world):
    """At the cap of 3, a fourth entry that is a draft, a file or a row, is refused `E-SHAPE-COUNT` at itself, as the
    entry its grant makes it (ADR-34.2.11.1)."""
    repo = capped_repo(world)
    draft_file = "docs/drafts/DRAFT-draft-0a1b2c-1.md"
    write(repo, draft_file, "# DRAFT-draft-0a1b2c-1 — Fourth\n\nText.\n")
    write(repo, TASKS, (repo / TASKS).read_text("utf-8") + "## JOB-draft-0a1b2c-2 — Fourth\n\nDo it.\n")
    over = staged(world, repo, draft_file, TASKS)
    counted = [(error["location"], error["found"]) for error in errors_of(over) if error["code"] == "E-SHAPE-COUNT"]
    assert counted == [(draft_file, "4 entries"), (f"{TASKS}:15:4", "4 entries")], over.out


# -- AC-162: each value kind, its address type and the field rules ----------------------------------------------

ROW = ("## JOB-1 — Ship it\n\n**Owner:** Ana\n**Minted:** {day}\n**Done when:** CRIT-1 passes\n\nThe body.\n\n"
       "### Steps\n\nNone yet.\n")
SECOND = "\n## JOB-2 — Then\n\n**Owner:** Ben\n**Minted:** {day}\n**Done when:** it ships\n"


def filled_repo(world) -> tuple[Path, str]:
    """`tasks` holding JOB-1 and JOB-2, `notes` holding NOTE-1, every entry fitting its shape, all committed."""
    repo = fields_repo(world)
    for title in ("Ship it", "Then"):
        assert world.tessr(repo, "mint", "tasks", title, "--json").code == 0
    assert world.tessr(repo, "mint", "notes", "A note", "--json").code == 0
    day = granted_day(world, repo, "tasks", 1)
    assert granted_day(world, repo, "tasks", 2) == day
    write(repo, TASKS, "# Tasks\n\n" + ROW.format(day=day) + SECOND.format(day=day))
    note = next((repo / "docs/notes").glob("NOTE-1*.md"))
    note_day = granted_day(world, repo, "notes", 1)
    write_lf(note, f"# NOTE-1 — A note\n\n**Owner:** Ana\n**Minted:** {note_day}\n**Done when:** CRIT-1 passes\n")
    world.commit_all(repo, "filled entries")
    clean = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (clean.code, errors_of(clean)) == (0, []), clean.out
    return repo, day


REFUSED = [
    pytest.param("**Done when:** CRIT-1 passes\n", "", (3, 4), "lacks the required field Done when", id="missing"),
    pytest.param("**Owner:** Ana\n", "**Owner:** Ana\n**Owner:** Ben\n", (6, 1), "the first at line 5", id="twice"),
    pytest.param("**Minted:** {day}\n", "**Minted:** 2001-01-01\n", (6, 1), "the grant day the ledger records",
                 id="granted"),
    pytest.param("\n\nThe body.", "\n**Due:** 2026-02-30\n\nThe body.", (8, 1), "a calendar date", id="date"),
    pytest.param("\n\nThe body.", "\n**Size:** XL\n\nThe body.", (8, 1), "one of S, M", id="enum"),
    pytest.param("\n\nThe body.", "\n**After:** JOB-1 and JOB-2\n\nThe body.", (8, 1), "addresses separated",
                 id="addresses"),
    pytest.param("\n\nThe body.", "\n**After:** NOTE-1\n\nThe body.", (8, 1), "citations of registry tasks only",
                 id="after-cites"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** NOTE-1 passes", (7, 1),
                 "citations of registry acceptance only", id="done-when-cites"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** CRIT-1 passes with\nNOTE-1 too", (7, 1),
                 "a citation of NOTE-1", id="cites-on-a-wrapped-line"),
    pytest.param("\n\nThe body.", "\n**Due:** 2026-10-28\nor later\n\nThe body.", (8, 1), '"2026-10-28 or later"',
                 id="date-continued"),
    pytest.param("\n\nThe body.", "\n**Size:** S\nM\n\nThe body.", (8, 1), '"S M"', id="enum-continued"),
]


@pytest.mark.parametrize("old,new,position,said", REFUSED)
def test_ac162_a_value_that_does_not_fit_is_refused_at_its_line(world, old, new, position, said):
    repo, day = filled_repo(world)
    text = (repo / TASKS).read_text("utf-8")
    old, new = old.format(day=day), new.format(day=day)
    assert text.count(old) >= 1, f"{old!r} is not in the fixture"
    write(repo, TASKS, text.replace(old, new, 1))
    refused = staged(world, repo, TASKS)
    line, column = position
    shape = [error for error in errors_of(refused) if error["code"] == "E-SHAPE-FIELD"]
    assert (refused.code, [(error["code"], error["location"]) for error in shape]) == \
        (1, [("E-SHAPE-FIELD", f"{TASKS}:{line}:{column}")]), refused.out
    error = shape[0]
    assert said in " ".join((error["message"], error["expected"], error["found"])), error
    assert error["expected"] and error["found"] and error["next"], error
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert not [error for error in errors_of(drafted) if error["code"].startswith("E-SHAPE-")], drafted.out


PASSING = [
    pytest.param("\n\nThe body.", "\n**Due:** 2026-10-28.\n\nThe body.", id="date-with-stop"),
    pytest.param("\n\nThe body.", "\n**After:** JOB-1, JOB-2.\n\nThe body.", id="addresses"),
    pytest.param("\n\nThe body.", "\n**Size:** M\n\nThe body.", id="enum"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships", id="text-without-citation"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** `NOTE-1` passes", id="code-span-is-an-example"),
    pytest.param("\n\nThe body.", "\n**Words:**\n\nA paragraph of words.\n\nThe body.", id="block-value"),
    pytest.param("\n\nThe body.", "\n**After:** JOB-1,\nJOB-2.\n\nThe body.", id="addresses-wrapped"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n\nA paragraph naming NOTE-1.",
                 id="blank-line-ends-the-value"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n**Size:** S", id="declared-field-ends-it"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n**Note:** NOTE-1",
                 id="undeclared-field-ends-it"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:**\nCRIT-1 passes\n**Note:** NOTE-1",
                 id="field-shaped-line-ends-a-block-value"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n> NOTE-1 quoted", id="block-quote-ends-it"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n- NOTE-1 listed", id="list-item-ends-it"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n```\nNOTE-1\n```", id="fence-ends-it"),
    pytest.param("**Done when:** CRIT-1 passes", "**Done when:** it ships\n***\nNOTE-1 below", id="break-ends-it"),
]


@pytest.mark.parametrize("old,new", PASSING)
def test_ac162_a_value_that_fits_passes(world, old, new):
    repo, _ = filled_repo(world)
    text = (repo / TASKS).read_text("utf-8")
    write(repo, TASKS, text.replace(old, new, 1))
    passed = staged(world, repo, TASKS)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


NO_VALUE = [
    pytest.param("**Done when:**", "**Size:**\n**Done when:**", 7, "no value",
                 "write one of S, M after the field's name: **Size:** S", id="enum"),
    pytest.param("\n\nThe body.", "\n**Size:**\nS\n\nThe body.", 8,
                 "no value; the lines below are read only for a text field",
                 "write one of S, M after the field's name: **Size:** S", id="enum-above-a-block"),
    pytest.param("**Owner:** Ana\n", "**Owner:**\n", 5, "no value",
                 "write the value after the field's name, or in the lines below it: **Owner:** <text>", id="text"),
    pytest.param("**Done when:**", "**Due:**\n**Done when:**", 7, "no value",
                 "write the date after the field's name: **Due:** YYYY-MM-DD", id="date"),
    pytest.param("**Minted:** {day}\n", "**Minted:**\n", 6, "no value",
                 "write the grant day after the field's name: **Minted:** {day}", id="granted"),
    pytest.param("**Done when:**", "**After:**\n**Done when:**", 7, "no value",
                 'write the addresses after the field\'s name, separated by ", ": **After:** JOB-<n>', id="addresses"),
]


@pytest.mark.parametrize("old,new,line,found,next_", NO_VALUE)
def test_ac162_a_field_line_with_nothing_after_its_label_holds_no_value(world, old, new, line, found, next_):
    repo, day = filled_repo(world)
    text = (repo / TASKS).read_text("utf-8")
    old, new = old.format(day=day), new.format(day=day)
    assert text.count(old) >= 1, f"{old!r} is not in the fixture"
    write(repo, TASKS, text.replace(old, new, 1))
    refused = staged(world, repo, TASKS)
    shape = [error for error in errors_of(refused) if error["code"] == "E-SHAPE-FIELD"]
    assert (refused.code, [error["location"] for error in shape]) == (1, [f"{TASKS}:{line}:1"]), refused.out
    error = shape[0]
    name = new.strip("\n").split(":**")[0].lstrip("*")
    assert (error["message"], error["found"], error["next"]) == \
        (f"JOB-1's field {name} holds no value", found, next_.format(day=day)), error
    assert "an empty rest of the line" not in " ".join(str(value) for value in error.values()), error


NOT_A_FIELD_LINE = [
    pytest.param("### Steps\n\nNone yet.\n", id="under-a-child-heading"),
    pytest.param("```\n**Owner:** Cy\n```\n", id="in-a-code-block"),
    pytest.param("> **Owner:** Cy\n", id="in-a-block-quote"),
    pytest.param("- **Owner:** Cy\n", id="in-a-list-item"),
]


@pytest.mark.parametrize("planted", NOT_A_FIELD_LINE)
def test_ac162_a_field_line_outside_the_lead_paragraphs_does_not_count(world, planted):
    repo, day = filled_repo(world)
    text = (repo / TASKS).read_text("utf-8")
    moved = text.replace("**Owner:** Ana\n", "", 1)
    if planted.startswith("###"):
        moved = moved.replace("### Steps\n\nNone yet.\n", "### Steps\n\n**Owner:** Cy\n", 1)
    else:
        moved = moved.replace("The body.\n", "The body.\n\n" + planted, 1)
    write(repo, TASKS, moved)
    refused = staged(world, repo, TASKS)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-FIELD", f"{TASKS}:3:4")]), refused.out
    assert "lacks the required field Owner" in errors_of(refused)[0]["message"], errors_of(refused)


# -- AC-163: the entry cap --------------------------------------------------------------------------------------

CAPPED_REGISTRIES = """\
schema = 14

[project]
name = "capped"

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
max_entries = 3

[registries.drafts]
prefix = "DRAFT"
title = "Drafts"
counter_start = 1
lifetime = "temporary"

[registries.drafts.storage]
kind = "directory"
path = "docs/drafts"

[registries.drafts.shape]
max_entries = 3
"""

def row(number: int) -> str:
    return f"## JOB-{number} — Task {number}\n\nDo it.\n\n"


def capped_repo(world) -> Path:
    files = {TASKS: "# Tasks\n\n" + "".join(row(number) for number in (1, 2, 3))}
    files.update({f"docs/drafts/DRAFT-{number}.md": f"# DRAFT-{number} — Draft {number}\n\nText.\n" for number in (1, 2, 3)})
    return local_repo_with(world, files, registries=CAPPED_REGISTRIES, name="capped")


def counter(world, repo: Path, key: str) -> str:
    return (world.ledger_file(repo, f"refs/tessera/alloc/{key}", "counter") or "").strip()


def test_ac163_a_fourth_row_is_refused_once_at_its_heading_and_mint_refuses_before_allocating(world):
    repo = capped_repo(world)
    clean = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (clean.code, errors_of(clean)) == (0, []), f"3 rows pass: {clean.out}"
    refused = world.tessr(repo, "mint", "tasks", "Fourth", "--json")
    assert (refused.code, refusal(refused)["code"]) == (1, "E-MINT-COUNT"), refused.out
    assert (refusal(refused)["expected"], refusal(refused)["found"]) == ("fewer than 3 entries before a mint",
                                                                         "3 entries"), refused.out
    assert counter(world, repo, "tasks") == "3", "a refused mint allocates no number"
    write(repo, TASKS, (repo / TASKS).read_text("utf-8") + row(4))
    over = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert over.code == 0, "an unstaged fourth row is not in the staged tree"
    over = staged(world, repo, TASKS)
    counted = [error for error in errors_of(over) if error["code"] == "E-SHAPE-COUNT"]
    assert [(error["code"], error["location"]) for error in counted] == [("E-SHAPE-COUNT", f"{TASKS}:15:4")], over.out
    assert (counted[0]["expected"], counted[0]["found"]) == ("at most 3 entries", "4 entries"), counted[0]
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert not [error for error in errors_of(drafted) if error["code"] == "E-SHAPE-COUNT"], drafted.out
    write(repo, TASKS, "# Tasks\n\n" + row(1) + row(3))
    world.git(repo, "add", TASKS)
    minted = world.tessr(repo, "mint", "tasks", "Fourth", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "JOB-4"), f"after one row is removed, the mint succeeds: {minted.out}"


def test_ac163_a_temporary_directory_registry_counts_its_files_in_path_order(world):
    repo = capped_repo(world)
    refused = world.tessr(repo, "mint", "drafts", "Fourth", "--json")
    assert (refused.code, refusal(refused)["code"]) == (1, "E-MINT-COUNT"), refused.out
    assert counter(world, repo, "drafts") == "3"
    write(repo, "docs/drafts/DRAFT-0-extra.md", "# A fourth draft\n")
    over = staged(world, repo, "docs/drafts/DRAFT-0-extra.md")
    counted = [(error["code"], error["location"]) for error in errors_of(over) if error["code"] == "E-SHAPE-COUNT"]
    assert counted == [("E-SHAPE-COUNT", "docs/drafts/DRAFT-3.md")], over.out
    world.git(repo, "rm", "-q", "--cached", "docs/drafts/DRAFT-0-extra.md")
    (repo / "docs/drafts/DRAFT-0-extra.md").unlink()
    world.git(repo, "rm", "-q", "docs/drafts/DRAFT-2.md")
    minted = world.tessr(repo, "mint", "drafts", "Fourth", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DRAFT-4"), minted.out


def test_ac163_the_count_is_judged_under_changed_on_every_change_of_the_entry_set(world):
    repo = capped_repo(world)
    write(repo, "docs/drafts/DRAFT-0-extra.md", "# A fourth draft\n")
    over = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    assert over.code == 0, "an untracked file is not staged"
    world.git(repo, "add", "docs/drafts/DRAFT-0-extra.md")
    over = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    counted = [(error["code"], error["location"]) for error in errors_of(over) if error["code"] == "E-SHAPE-COUNT"]
    assert counted == [("E-SHAPE-COUNT", "docs/drafts/DRAFT-3.md")], \
        f"--changed keeps the count finding though DRAFT-3.md did not change: {over.out}"


def test_ac163_under_changed_a_draft_added_at_the_cap_is_a_change_of_the_entry_set(world):
    """A draft staged at the cap changes the entry set its grant makes (ADR-34.2.11.1), so `--changed` keeps the count
    finding though the first entry past the cap, `zz.md` after the draft in path order, did not change."""
    files = {f"docs/drafts/DRAFT-{number}.md": f"# DRAFT-{number} — Draft {number}\n\nText.\n" for number in (1, 2)}
    files["docs/drafts/zz.md"] = "# Last\n\nText.\n"
    repo = local_repo_with(world, files, registries=CAPPED_REGISTRIES, name="cap-changed", adopt=("docs/drafts",))
    draft_file = "docs/drafts/DRAFT-draft-0a1b2c-1.md"
    write(repo, draft_file, "# DRAFT-draft-0a1b2c-1 — Fourth\n\nText.\n")
    world.git(repo, "add", draft_file)
    over = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    counted = [(error["location"], error["found"]) for error in errors_of(over) if error["code"] == "E-SHAPE-COUNT"]
    assert counted == [("docs/drafts/zz.md", "4 entries")], over.out


# -- AC-164: the entry line cap ---------------------------------------------------------------------------------

LINES_REGISTRIES = CAPPED_REGISTRIES.replace("[registries.tasks.shape]\nmax_entries = 3\n",
                                             "[registries.tasks.shape]\nmax_lines = 6\n")


def test_ac164_a_row_longer_than_max_lines_is_refused_at_its_heading(world):
    six = "## JOB-1 — Six\n\nOne.\nTwo.\nThree.\nFour.\n\n\n\n"
    seven = "## JOB-2 — Seven\n\nOne.\nTwo.\nThree.\nFour.\nFive.\n"
    repo = local_repo_with(world, {TASKS: "# Tasks\n\n" + six + seven}, registries=LINES_REGISTRIES, name="lines")
    committed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (committed.code, located(committed)) == (1, [("E-SHAPE-LINES", f"{TASKS}:12:4")]), committed.out
    error = errors_of(committed)[0]
    assert ("7 lines" in error["found"], "at most 6 lines" in error["expected"]) == (True, True), error
    assert "JOB-2" in error["message"], error
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (drafted.code, errors_of(drafted)) == (1, []), drafted.out


# -- AC-179: required sections, their order and closed headings ---------------------------------------------------

SECTIONS_REGISTRIES = """\
schema = 14

[project]
name = "sections"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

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
headings = "closed"

[[registries.adr.shape.sections]]
label = "1"
title = "Context"

[[registries.adr.shape.sections]]
label = "2"
title = "Decision"

[[registries.adr.shape.sections]]
title = "Notes"
required = false
max_lines = 3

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

[registries.tasks.document]
kind = "markdown"

[[registries.tasks.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.tasks.shape]
headings = "closed"

[[registries.tasks.shape.sections]]
label = "1"
title = "Context"

[[registries.tasks.shape.sections]]
label = "2"
title = "Decision"
"""

ADR = "docs/adr/DEC-1.md"
GOOD = "# DEC-1 — One\n\n## 1. Context\n\nWhy.\n\n## 2. Decision\n\nWhat.\n"
GOOD_ROW = "# Tasks\n\n## JOB-1 — One\n\n### 1. Context\n\nWhy.\n\n### 2. Decision\n\nWhat.\n"


def sections_repo(world) -> Path:
    return local_repo_with(world, {ADR: GOOD, TASKS: GOOD_ROW}, registries=SECTIONS_REGISTRIES, name="sections")


SECTIONS_PASS = [
    pytest.param(GOOD, id="both"),
    pytest.param(GOOD + "\n## 3. Notes\n\nMore.\n", id="with-notes"),
    pytest.param(GOOD.replace("What.\n", "What.\n\n### Detail\n\nDeeper.\n"), id="subheading"),
    pytest.param(GOOD + "\n## Notes\n\nOne.\n", id="notes-at-its-cap"),
]


@pytest.mark.parametrize("text", SECTIONS_PASS)
def test_ac179_a_document_holding_its_sections_in_order_passes(world, text):
    repo = sections_repo(world)
    write(repo, ADR, text)
    passed = staged(world, repo, ADR)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


SECTIONS_REFUSED = [
    pytest.param(GOOD.split("## 2.")[0].rstrip("\n") + "\n", [(1, 3, "lacks the required section 2. Decision")],
                 id="absent"),
    pytest.param(GOOD + "\n## 2. Decision\n\nAgain.\n", [(11, 4, "the section 2. Decision is written twice")],
                 id="twice"),
    pytest.param("# DEC-1 — One\n\n## 2. Decision\n\nWhat.\n\n## 1. Context\n\nWhy.\n",
                 [(7, 4, "stands after 2. Decision")], id="order"),
    pytest.param(GOOD.replace("## 1. Context", "## 1. Background"),
                 [(1, 3, "lacks the required section 1. Context"), (3, 4, "no section the shape of adr declares")],
                 id="renamed"),
    pytest.param(GOOD.replace("Why.\n", "\n"), [(3, 4, "the section 1. Context of DEC-1 holds nothing")], id="empty"),
    pytest.param(GOOD + "\n## 4. Extra\n\nMore.\n", [(11, 4, "no section the shape of adr declares")], id="undeclared"),
]


@pytest.mark.parametrize("text,expected", SECTIONS_REFUSED)
def test_ac179_a_section_out_of_its_shape_is_refused(world, text, expected):
    repo = sections_repo(world)
    write(repo, ADR, text)
    refused = staged(world, repo, ADR)
    shaped = [error for error in errors_of(refused) if error["code"] != "E-FORM-LABEL"]
    assert (refused.code, [(error["code"], error["location"]) for error in shaped]) == \
        (1, [("E-SHAPE-SECTION", f"{ADR}:{line}:{column}") for line, column, _ in expected]), refused.out
    labels = [error["location"] for error in errors_of(refused) if error["code"] == "E-FORM-LABEL"]
    assert labels == ([f"{ADR}:11:4"] if "twice" in expected[0][2] else []), \
        f"only a section written twice is also two nodes reaching one address: {refused.out}"
    for error, (_, _, said) in zip(shaped, expected):
        assert said in error["message"], error
        assert error["expected"] and error["found"] and error["next"], error
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert [error["location"] for error in errors_of(drafted) if error["code"] != "E-FORM-LABEL"] == [], \
        f"a draft is never red by its shape: {drafted.out}"


def test_ac179_open_headings_admit_any_heading_and_still_judge_the_declared_ones(world):
    repo = local_repo_with(world, {ADR: GOOD, TASKS: GOOD_ROW},
                           registries=SECTIONS_REGISTRIES.replace('headings = "closed"', 'headings = "open"', 1), name="open")
    write(repo, ADR, "# DEC-1 — One\n\n## 4. Extra\n\nMore.\n\n## 1. Context\n\nWhy.\n\n## 2. Decision\n\nWhat.\n")
    passed = staged(world, repo, ADR)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
    write(repo, ADR, "# DEC-1 — One\n\n## 4. Extra\n\nMore.\n\n## 2. Decision\n\nWhat.\n\n## 1. Context\n\nWhy.\n")
    refused = staged(world, repo, ADR)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-SECTION", f"{ADR}:11:4")]), refused.out


def test_ac179_mint_writes_the_required_section_headings_and_the_unfilled_file_is_refused_twice(world):
    repo = sections_repo(world)
    minted = world.tessr(repo, "mint", "adr", "New", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DEC-2"), minted.out
    path = minted.json()["path"]
    assert (repo / path).read_text("utf-8") == "# DEC-2 — New\n\n## 1. Context\n\n## 2. Decision\n\n", \
        (repo / path).read_text("utf-8")
    refused = staged(world, repo, path)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-SECTION", f"{path}:3:4"),
                                                    ("E-SHAPE-SECTION", f"{path}:5:4")]), refused.out
    row = world.tessr(repo, "mint", "tasks", "New", "--json")
    assert row.code == 0, row.out
    assert (repo / TASKS).read_text("utf-8") == GOOD_ROW + "\n## JOB-2 — New\n\n### 1. Context\n\n### 2. Decision\n\n", \
        (repo / TASKS).read_text("utf-8")


def test_ac179_a_heading_row_is_judged_by_its_child_headings(world):
    repo = sections_repo(world)
    write(repo, TASKS, GOOD_ROW.replace("### 1. Context\n\nWhy.\n\n", ""))
    refused = staged(world, repo, TASKS)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-SECTION", f"{TASKS}:3:4")]), refused.out
    assert "lacks the required section 1. Context" in errors_of(refused)[0]["message"], errors_of(refused)


# -- AC-164: the section line cap -----------------------------------------------------------------------------

def test_ac164_a_section_longer_than_its_max_lines_is_refused_at_its_heading(world):
    repo = sections_repo(world)
    write(repo, ADR, GOOD + "\n## Notes\n\nOne.\n### Two\n")
    refused = staged(world, repo, ADR)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-LINES", f"{ADR}:11:4")]), refused.out
    error = errors_of(refused)[0]
    assert ("4 lines" in error["found"], "at most 3 lines" in error["expected"]) == (True, True), error


def test_ac162_an_empty_addresses_field_is_shown_with_the_prefix_its_first_cites_key_declares(world):
    """`notes`' After cites `tasks`: its `next:` writes a JOB address, never one of the note's own prefix."""
    repo, _ = filled_repo(world)
    note = next((repo / "docs/notes").glob("NOTE-1*.md"))
    write_lf(note, note.read_text("utf-8").replace("**Done when:**", "**After:**\n**Done when:**"))
    refused = staged(world, repo, str(note.relative_to(repo)))
    [error] = [error for error in errors_of(refused) if error["code"] == "E-SHAPE-FIELD"]
    assert (error["found"], error["next"]) == (
        "no value", 'write the addresses after the field\'s name, separated by ", ": **After:** JOB-<n>'), error


@pytest.mark.parametrize("written", ["**Minted:**\n", "**Minted:** 2001-01-01\n"], ids=["empty", "another-day"])
def test_ac162_fix_plan_plans_a_granted_fields_day_on_the_working_tree(world, written):
    repo, day = filled_repo(world)
    write(repo, TASKS, (repo / TASKS).read_text("utf-8").replace(f"**Minted:** {day}\n", written, 1))
    plan = world.tessr(repo, "fix", "--plan", "--json")
    payload = plan.json()
    assert (plan.code, world.tessr(repo, "check", "--json").json()["errors"]) == (0, []), \
        f"check's own findings stay the working tree's: {plan.out}"
    [shape] = payload["fix_plan"]["shapes"]
    assert (shape["code"], shape["location"], len(shape["rewrites"])) == ("E-SHAPE-FIELD", f"{TASKS}:6:1", 1), shape
    assert (payload["fix_plan"]["planned"], payload["fix_plan"]["not_planned"]) == (1, 0), payload["fix_plan"]
    assert f"+**Minted:** {day}" in payload["fix_plan"]["diff"].splitlines(), payload["fix_plan"]["diff"]
    human = world.tessr(repo, "fix", "--plan")
    assert "fix: 1 planned, 0 not planned" in human.out.splitlines(), human.out
    applied = run_bounded(["git", "apply"], cwd=repo, env=world.env, input=payload["fix_plan"]["diff"].encode("utf-8"),
                          capture_output=True)
    assert applied.returncode == 0, applied.stderr.decode("utf-8")
    passed = staged(world, repo, TASKS)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


@pytest.mark.parametrize("written", ["\n**Due:** 2026-02-30\n\nThe body.", "\n**Size:** XL\n\nThe body."],
                         ids=["date", "enum"])
def test_ac162_fix_plan_plans_no_other_kind_and_names_the_shape_finding(world, written):
    repo, _ = filled_repo(world)
    write(repo, TASKS, (repo / TASKS).read_text("utf-8").replace("\n\nThe body.", written, 1))
    plan = world.tessr(repo, "fix", "--plan", "--json")
    payload = plan.json()
    assert (plan.code, world.tessr(repo, "check", "--json").json()["errors"]) == (0, []), plan.out
    [shape] = payload["fix_plan"]["shapes"]
    assert (shape["code"], shape["rewrites"]) == ("E-SHAPE-FIELD", []), shape
    assert (payload["fix_plan"]["diff"], payload["fix_plan"]["planned"], payload["fix_plan"]["not_planned"]) == \
        ("", 0, 1), payload["fix_plan"]
    human = world.tessr(repo, "fix", "--plan")
    assert "fix: 0 planned, 1 not planned (each offers a choice or no rewrite: tessr check lists them, tessr check --tree " \
           "staged the 1 shape finding)" in human.out.splitlines(), human.out
    worktree = world.tessr(repo, "check", "--json")
    assert (worktree.code, errors_of(worktree)) == (1, []), "the working tree still allows the shape findings"
