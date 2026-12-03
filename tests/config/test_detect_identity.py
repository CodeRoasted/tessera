"""AC-340 (ADR-4.2): `tessr setup detect` proposes a heading rule holding the Entry's own id, with `unlabelled =
"default"` when other headings stand beside it, and the proposal drops no Address.

Placement: `setup detect` on a local-mode repository, beside the other detect tests. The fixture is AC-339's, its
prefix spelled apart from the contract's, since this file is in this repository's citation scope, which declares the
contract's own `ADR`: `PROP` stands for `ADR`. Determinism: every file and every number is fixed."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "labels"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"
"""
SIX = "docs/adr/006-a.md"
SEVEN = "docs/adr/007-b.md"
SIX_TEXT = ("# PROP-6 — A\n\n## Context\n\nWhy.\n\n## PROP-6.D1 — Keep the index\n\nKept.\n\n"
            "## PROP-6.D2 — Keep the order\n\nKept.\n\n## PROP-6.O1 — Open\n\nOpen.\n")
SEVEN_TEXT = "# PROP-7 — B\n\n## PROP-7.D1 — Only\n\nOnly.\n"
FILES = {SIX: SIX_TEXT, SEVEN: SEVEN_TEXT}
NOTES = "Read PROP-6.D1, PROP-6.O1, PROP-7.D1 and PROP-6.context.\n"
ID_RULE = {"on": "heading", "shape": "code", "syntax": "{id}.{label} — "}


def repo_with(world, files: dict[str, str], name: str = "repo") -> Path:
    """AC-339's registry adopted over `files`, with no `document` table, and a note citing four sections."""
    return local_repo_with(world, {**files, "NOTES.md": NOTES}, registries=REGISTRIES, name=name, adopt=("docs/adr",))


def detect(world, repo: Path, *argv: str):
    result = world.tessr(repo, "setup", "detect", "adr", *argv)
    assert result.code == 0, f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    return result


def proposed_document(world, repo: Path) -> dict:
    """The `document` table `detect adr --plan` proposes, read from its answer."""
    report = next(item for item in detect(world, repo, "--plan", "--json").json()["registries"]
                  if item["registry"] == "adr")
    return report["document"]


def written_document(repo: Path) -> dict:
    return tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]["adr"]["document"]


def section_errors(world, repo: Path, tree: str) -> list[tuple[str, str]]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return [(error["code"], error["found"]) for error in result.json().get("errors", [])]


def test_ac340_detect_proposes_the_id_rule_beside_the_default_form_and_its_write_resolves_every_label(world):
    repo = repo_with(world, FILES)
    cited = {"PROP-6.D1", "PROP-6.O1", "PROP-7.D1"}
    before = section_errors(world, repo, "HEAD")
    assert cited <= {found for code, found in before if code == "E-CITE-SECTION"}, \
        f"under the default form the three labels resolve to nothing: {before}"
    plan = detect(world, repo, "--plan")
    assert ('  document heading code "{id}.{label} — ": 4 matched, 1 unlabelled, kept by the default form'
            in plan.out.splitlines()), plan.out
    assert proposed_document(world, repo) == {"kind": "markdown", "unlabelled": "default",
                                              "labels": [{**ID_RULE, "at": "start", "scope": "entry",
                                                          "required": False}]}
    detect(world, repo)
    assert written_document(repo) == {"kind": "markdown", "unlabelled": "default", "labels": [ID_RULE]}, \
        (repo / ".tessera/registries.toml").read_text("utf-8")
    world.commit_all(repo, "adr's labels hold the entry's own id")
    after = section_errors(world, repo, "HEAD")
    assert [item for item in after if item[0] == "E-CITE-SECTION" and item[1] in cited] == [], \
        f"no E-CITE-SECTION remains for the three labels once the form lands: {after}"
    resolved = world.tessr(repo, "resolve", "PROP-6.context", "--json")
    assert resolved.code == 0 and resolved.json()["lines"][0] == 3, \
        f"PROP-6.context still resolves to ## Context at line 3: {resolved.out}{resolved.err}"


def test_ac340_with_every_heading_labelled_the_rule_is_required_and_the_table_has_no_unlabelled_key(world):
    six = SIX_TEXT.replace("## Context\n\nWhy.\n\n", "")
    repo = repo_with(world, {SIX: six, SEVEN: SEVEN_TEXT})
    document = proposed_document(world, repo)
    assert "unlabelled" not in document and document["labels"] == [
        {**ID_RULE, "at": "start", "scope": "entry", "required": True}], document
    detect(world, repo)
    assert written_document(repo) == {"kind": "markdown", "labels": [{**ID_RULE, "required": True}]}


def test_ac340_padded_ids_in_headings_are_proposed_the_padded_number_field(world):
    files = {SIX: "# PROP-6 — A\n\n## PROP-006.D1 — Keep\n\nKept.\n",
             SEVEN: "# PROP-7 — B\n\n## PROP-007.D1 — Only\n\nOnly.\n"}
    repo = repo_with(world, files)
    document = proposed_document(world, repo)
    assert [rule["syntax"] for rule in document["labels"]] == ["{PREFIX}-{n:03}.{label} — "], document


def test_ac340_a_heading_stating_another_entry_bars_the_id_rule_and_the_coverage_names_it(world):
    repo = repo_with(world, {SIX: SIX_TEXT + "\n## PROP-7.D1 — x\n\nCopied.\n", SEVEN: SEVEN_TEXT})
    assert proposed_document(world, repo) is None, "no identity rule is proposed, and no plain rule fits"
    plan = detect(world, repo, "--plan")
    assert (f'  document heading code "{{id}}.{{label}} — ": 5 matched, not proposed: {SIX}:19 states PROP-7'
            in plan.out.splitlines()), plan.out


def test_ac340_two_runs_print_the_same_bytes(world):
    repo = repo_with(world, FILES)
    for argv in (("--plan",), ("--plan", "--json")):
        first, second = detect(world, repo, *argv), detect(world, repo, *argv)
        assert first.out == second.out, f"{argv}: two runs differ\n{first.out}\n---\n{second.out}"


def test_ac340_a_written_proposal_is_stable_the_next_plan_changes_nothing(world):
    repo = repo_with(world, FILES)
    detect(world, repo)
    assert detect(world, repo, "--plan").out.splitlines()[0] == "no change to the configuration"


def test_ac340_init_drafts_the_document_table_detect_proposes(world):
    """AC-340's init bullet at the folder `tessr init` recognises today, `docs/adr`; the bullet's own folder,
    `technical_docs/adr`, waits on init's discovery by folder name (ADR-26.2.21)."""
    prefix = "ADR"
    repo = world.repo("drafted")
    for rel, text in FILES.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text.replace("PROP", prefix))
    world.commit_all(repo, "documents")
    drafted = world.tessr(repo, "init", "--defaults")
    assert drafted.code == 0, drafted.out + drafted.err
    document = tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]["adr"]["document"]
    assert document == {"kind": "markdown", "unlabelled": "default", "labels": [ID_RULE]}, document
