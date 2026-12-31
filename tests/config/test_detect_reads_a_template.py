"""AC-347 (ADR-26.2.21): `tessr setup detect` reads only what a template reads: the padding from the number field, no
date as a number, no number twice, and no proposal it would refuse.

Placement: `setup declare`, `setup detect` and `adopt` on a local-mode repository whose default branch declares one
other Registry, beside the other detect tests. Determinism: every file name and every byte is fixed."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import local_repo_with

REGISTRIES = """\
schema = 15

[project]
name = "adoption"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
NOTES = {"docs/notes/NOTE-1.md": "# One\n"}
DESIGN = "technical_docs/design_notes"
AUDITS = "technical_docs/audits"
DATED = ["2026-08-18-v1.md", "2026-08-22-v2.md", "2026-08-25-v3.md", "2026-08-28-v4.md", "2026-09-01-v5.md"]
BIBLES = "technical_docs/bibles"
RULES_TWICE = "# {title}\n\n## Rules\n\nOne.\n\n## Rules\n\nTwo.\n"


def repo_with(world, folder: str, names: list[str], text: str = "# {title}\n") -> Path:
    files = {f"{folder}/{name}": text.format(title=name.removesuffix(".md")) for name in names}
    return local_repo_with(world, {**NOTES, **files}, registries=REGISTRIES)


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def run(world, repo: Path, *argv: str):
    result = world.tessr(repo, *argv)
    assert result.code == 0, shown(result)
    return result


def report(result, key: str) -> dict:
    return next(item for item in result.json()["registries"] if item["registry"] == key)


def no_number_twice(rows: list[dict]) -> None:
    ids = [row["id"] for row in rows if row["id"] is not None]
    assert len(ids) == len(set(ids)), f"two files mapped to one number: {rows}"


def test_ac347_padding_is_read_from_the_number_field_never_from_a_run_in_the_title(world):
    repo = repo_with(world, DESIGN, ["DN-021-a.md", "DN-102-b.md", "DN-119-plan-v0.md"])
    argv = ("setup", "declare", DESIGN, "--key", "design-notes", "--prefix", "DN")
    planned = report(run(world, repo, *argv, "--plan", "--json"), "design-notes")
    assert planned["file_name"] == "{PREFIX}-{n:03}-{title}.md", planned
    assert [(row["path"].rsplit("/", 1)[1], row["id"]) for row in planned["files"]] == [
        ("DN-021-a.md", "DN-21"), ("DN-102-b.md", "DN-102"), ("DN-119-plan-v0.md", "DN-119")], planned["files"]
    plan = run(world, repo, *argv, "--plan")
    assert 'file_name = "{PREFIX}-{n:03}-{title}.md"' in plan.out and "rename:" not in plan.out, plan.out
    declared = run(world, repo, *argv)
    next_line = declared.out.splitlines()[-1]
    assert next_line.startswith("next: ") and not next_line.startswith("next: run each rename: line above"), \
        declared.out


def test_ac347_a_date_is_never_read_as_a_number_and_no_plan_maps_two_files_to_one_number(world):
    repo = repo_with(world, AUDITS, ["01-a.md", "02-b.md", *DATED])
    argv = ("setup", "declare", AUDITS, "--key", "audits", "--prefix", "REV")
    planned = report(run(world, repo, *argv, "--plan", "--json"), "audits")
    assert planned["file_name"] == "{n:02}-{title}.md", "the dated files bar no template; the two numbered ones win it"
    assert [(row["path"].rsplit("/", 1)[1], row["outcome"], row["id"]) for row in planned["files"]] == [
        ("01-a.md", "numbered", "REV-1"), ("02-b.md", "numbered", "REV-2"),
        *((name, "date", None) for name in DATED)], planned["files"]
    no_number_twice(planned["files"])
    plan = run(world, repo, *argv, "--plan", "--verbose").out.splitlines()
    for name in DATED:
        assert f"  {AUDITS}/{name}\tnot numbered (a date)" in plan, "\n".join(plan)
    run(world, repo, *argv)
    detected = report(run(world, repo, "setup", "detect", "audits", "--plan", "--json"), "audits")
    assert [row["id"] for row in detected["files"]] == ["REV-1", "REV-2", None, None, None, None, None], detected
    no_number_twice(detected["files"])
    world.commit_all(repo, "declare audits")
    created = run(world, repo, "setup", "converge", "--plan", "--json").json()["actions"]
    assert [(row["id"], row["path"]) for action in created if action["registry"] == "audits"
            for row in action.get("adopted", ())] == [("REV-1", f"{AUDITS}/01-a.md"), ("REV-2", f"{AUDITS}/02-b.md")], created
    run(world, repo, "setup", "converge")  # an adoption starts no Ledger (ADR-2.2)
    adopted = world.tessr(repo, "adopt", AUDITS, "--plan")
    expected = [*(f"would adopt REV-{number}\t{AUDITS}/{name}\t(not numbered: a date)"
                  for number, name in enumerate(DATED, start=3))]
    lines = [line for line in adopted.out.splitlines() if line.startswith("would adopt ")]
    assert (adopted.code, lines) == (0, expected), shown(adopted)


def test_a_folder_of_dated_files_alone_reads_each_as_a_date_under_the_template_kept(world):
    # refs: AC-347
    repo = repo_with(world, AUDITS, DATED)
    planned = report(run(world, repo, "setup", "declare", AUDITS, "--key", "audits", "--prefix", "REV", "--plan",
                         "--json"), "audits")
    assert [row["outcome"] for row in planned["files"]] == ["date"] * len(DATED), planned["files"]


def test_ac347_two_files_stating_one_number_are_proposed_no_template_numbering_both(world):
    repo = repo_with(world, "technical_docs/three", ["3-a.md", "3-b.md"])
    planned = report(run(world, repo, "setup", "declare", "technical_docs/three", "--key", "three", "--prefix", "THR",
                         "--plan", "--json"), "three")
    no_number_twice(planned["files"])
    assert [row["id"] for row in planned["files"]].count("THR-3") < 2, planned


def test_ac347_a_shape_with_two_sections_of_one_title_is_not_proposed_and_the_declaration_validates(world):
    repo = repo_with(world, BIBLES, ["style.md", "voice.md"], RULES_TWICE)
    argv = ("setup", "declare", BIBLES, "--key", "bibles", "--prefix", "BIB")
    run(world, repo, *argv)
    plan = run(world, repo, "setup", "detect", "bibles", "--shape", "--plan")
    assert '  shape: not proposed: two sections share the title "Rules"' in plan.out.splitlines(), plan.out
    assert "[registries.bibles.shape]" not in plan.out, plan.out
    run(world, repo, "setup", "detect", "bibles", "--shape")
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert (validated.code, validated.out.strip()) == (0, "valid (worktree)"), shown(validated)


# -- the rules read directly, one name at a time ------------------------------------------------------------------

def proposed(names: list[str], prefix: str = "REV") -> str | None:
    from tessr.config.config import make_registry
    from tessr.config.detect import propose

    registry = make_registry("audits", prefix, "Audits", 1, AUDITS, None, "ascii")
    return propose(registry, [f"{AUDITS}/{name}" for name in names]).file_name


def test_ac347_a_dated_file_is_not_numbered_and_bars_no_template():
    assert proposed(["01-a.md", "02-b.md"]) == "{n:02}-{title}.md", "the fixture without a date"
    assert proposed(["01-a.md", "02-b.md", "2026-08-18-v1.md"]) == "{n:02}-{title}.md", \
        "no template reads the date lead as a number (ADR-4.2): the dated file is simply not numbered"
    assert proposed(["2026-08-18-v1.md", "2026-08-22-v2.md"]) is None, \
        "{n}-{title}.md numbers no dated file, so it beats nothing"


@pytest.mark.parametrize(("name", "dated"), [
    ("2026-08-18-v1.md", True), ("2026-08.md", True), ("1900-01-x.md", True), ("2099-12-x.md", True),
    ("2026-13-01-x.md", False), ("2026-00-x.md", False), ("1899-01-x.md", False), ("2100-01-x.md", False),
    ("2026-1-x.md", False), ("2026-123-x.md", False), ("20260-08-x.md", False), ("2026-notes.md", False)])
def test_ac347_a_date_lead_is_a_year_1900_to_2099_then_a_month_01_to_12(name, dated):
    from tessr.config.template import NOT_NUMBERED, NUMBERED, parse_template

    for source in ("{n}-{title}.md", "{n:04}-{title}.md", "{n:02}-{title}.md"):
        outcome = parse_template(source).bind("REV").parse(name)
        assert outcome.dated is dated, (source, name, outcome)
        if dated:
            assert (outcome.kind, outcome.number) == (NOT_NUMBERED, None), (source, name, outcome)
    if not dated and name[0].isdigit() and "-" in name[:6]:
        assert parse_template("{n}-{title}.md").bind("REV").parse(name).kind == NUMBERED, name


def test_ac347_two_files_of_one_number_bar_the_template_and_one_file_does_not():
    assert proposed(["3-a.md", "4-b.md"]) == "{n}-{title}.md"
    assert proposed(["3-a.md", "3-b.md", "4-c.md"]) is None


def test_ac347_each_padded_candidate_reads_its_own_width_from_its_own_number_field():
    from tessr.config.detect import candidates

    bare = ["{n}.md", "{PREFIX}-{n}/README.md", "{n}/README.md"]

    assert candidates(["DN-021-a.md", "DN-102-b.md", "DN-119-plan-v0.md"], "DN") == [
        "{PREFIX}-{n}.md", "{PREFIX}-{n:03}-{title}.md", "{PREFIX}-{n}-{title}.md", "{n}-{title}.md", "dn-{n}.md",
        "dn-{n}-{title}.md", "{n}-{title}/README.md", *bare]
    assert candidates(["DN-07.md", "0003-x.md"], "DN") == [
        "{PREFIX}-{n}.md", "{PREFIX}-{n:02}.md", "{PREFIX}-{n}-{title}.md", "{n:04}-{title}.md", "{n}-{title}.md",
        "dn-{n}.md", "dn-{n}-{title}.md", "{n}-{title}/README.md", *bare]
    assert candidates(["dn-021-a.md", "dn-07.md"], "DN") == [
        "{PREFIX}-{n}.md", "{PREFIX}-{n}-{title}.md", "{n}-{title}.md", "dn-{n}.md", "dn-{n:02}.md",
        "dn-{n:03}-{title}.md", "dn-{n}-{title}.md", "{n}-{title}/README.md", *bare]
