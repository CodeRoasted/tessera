"""Form migrations (UG-16.2): AC-36, the refusals of UG-16.3, and the citation tokens the rewriter
reads (UG-8.1–UG-8.1, the one definition)."""

from __future__ import annotations

import re
from pathlib import Path

from support.world import local_repo_with, write_lf
from tessr.citations.citations import scan_bytes, token_pattern

DEFAULT_REGISTRIES = """\
schema = 14

[project]
name = "migrate"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true

[[registries.dec.document.labels]]
on = "item"
shape = "token"
syntax = "{{#{label}}} "
"""
ENTRY = """# DEC-1

## Context

Some context.

## Options

### Option A

### Option B

## Decision {#d4}

- {#D1} first slot
- plain item
"""
NOTES = "See DEC-1.context, DEC-1.options.option-a and DEC-1.options.option-b, DEC-1.d4 and DEC-1.D1.\n"


def snapshot(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def without_function_context(diff: str) -> str:
    """git appends the nearest preceding line to a hunk header; difflib does not."""
    return "".join(re.sub(r"^(@@ [^@]* @@).*$", r"\1", line) + "\n" for line in diff.splitlines()
                   if not line.startswith(("diff --git", "index ")))


def migrate(world, repo, *mode: str):
    """`tessr registry migrate dec`, with `--plan` unless `mode` says otherwise (`()` writes)."""
    result = world.tessr(repo, "registry", "migrate", "dec", *(mode or ("--plan",)), "--json")
    return result.code, result.json()


def test_ac36_default_to_anchored(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": ENTRY, "docs/notes.md": NOTES + "Orphan: DEC-1.d4.2.\n"},
                           registries=DEFAULT_REGISTRIES, adopt=("docs/dec",))
    world.write_config(repo, DEFAULT_REGISTRIES + ANCHORED, remote="")
    code, payload = migrate(world, repo)
    assert code == 1 and payload["error"]["code"] == "E-MIGRATE-ORPHAN", payload
    assert payload["error"]["location"] == "docs/notes.md:2:9", payload
    write_lf(repo / "docs/notes.md", NOTES)
    world.git(repo, "commit", "-q", "-m", "drop the orphan citation", "--", "docs/notes.md")
    before = snapshot(world, repo)
    code, plan = migrate(world, repo)
    assert code == 0, plan
    assert snapshot(world, repo) == before, "the plan wrote"
    assert [(item["from"], item["to"]) for item in plan["rewrites"]] == [
        ("DEC-1.options.option-a", "DEC-1.option-a"), ("DEC-1.options.option-b", "DEC-1.option-b")]
    code, applied = migrate(world, repo, "--json")
    assert code == 0 and applied["diff"] == plan["diff"], applied
    git_diff = world.git(repo, "diff", "--no-color", "-U3", "--", "docs/dec/DEC-1.md", "docs/notes.md") + "\n"
    assert without_function_context(git_diff) == plan["diff"], git_diff
    text = (repo / "docs/dec/DEC-1.md").read_text("utf-8")
    assert "## Context {#context}" in text and "### Option A {#option-a}" in text and "## Decision {#d4}" in text
    assert "- {#D1} first slot" in text
    code, second = migrate(world, repo)
    assert code == 0 and (second["diff"], second["rewrites"]) == ("", []), second
    world.commit_all(repo, "migrated")
    for address in ("DEC-1.option-a", "DEC-1.option-b", "DEC-1.context", "DEC-1.d4", "DEC-1.D1"):
        assert world.tessr(repo, "resolve", address).code == 0, address


SYNTAX_SOURCE = DEFAULT_REGISTRIES + ANCHORED
SYNTAX_TARGET = SYNTAX_SOURCE.replace('syntax = "{{#{label}}} "', 'syntax = "{label}. "')


def test_ac36_label_syntax_change(world):
    entry = "# DEC-1\n\n## Context {#context}\n\n- {#D4} Ledger is per registry.\n- {#D5} Second.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": entry, "docs/notes.md": "See DEC-1.D4 and DEC-1.D5.\n"},
                           registries=SYNTAX_SOURCE, adopt=("docs/dec",))
    lines_before = {}
    for address in ("DEC-1.context", "DEC-1.D4", "DEC-1.D5"):
        lines_before[address] = world.tessr(repo, "resolve", address, "--json").json()["lines"]
    world.write_config(repo, SYNTAX_TARGET, remote="")
    code, applied = migrate(world, repo, "--json")
    assert code == 0, applied
    assert applied["rewrites"] == [] and applied["written"] == ["docs/dec/DEC-1.md"], applied
    assert (repo / "docs/dec/DEC-1.md").read_text("utf-8") == entry.replace("{#D4} ", "D4. ").replace("{#D5} ", "D5. ")
    assert migrate(world, repo)[1]["diff"] == ""
    world.commit_all(repo, "the new label syntax lands")
    for address, lines in lines_before.items():
        assert world.tessr(repo, "resolve", address, "--json").json()["lines"] == lines, address


def test_migrate_refusals(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": ENTRY, "docs/notes.md": NOTES},
                           registries=DEFAULT_REGISTRIES, adopt=("docs/dec",))
    numbered = DEFAULT_REGISTRIES + ANCHORED.replace('shape = "token"\nsyntax = " {{#{label}}}"',
                                                     'shape = "number"\nsyntax = "{label} "')
    world.write_config(repo, numbered, remote="")
    refused = migrate(world, repo)[1]["error"]
    assert refused["code"] == "E-MIGRATE-FORM", refused
    assert "tessr setup detect --apply" not in refused["next"], f"no E-MIGRATE-FORM names detect --apply (AC-280): {refused}"
    world.write_config(repo, DEFAULT_REGISTRIES + ANCHORED, remote="")
    write_lf(repo / "docs/notes.md", NOTES + "uncommitted\n")
    code, payload = migrate(world, repo)
    assert (code, payload["refusal"]["code"], payload["refusal"]["location"]) == (1, "E-REWRITE-DIRTY", "docs/notes.md")
    world.git(repo, "checkout", "-q", "--", "docs/notes.md")
    write_lf(repo / "docs/dec/draft.md", "draft\n")
    assert migrate(world, repo)[1]["error"]["code"] == "E-MIGRATE-STATE"
    (repo / "docs/dec/draft.md").unlink()
    write_lf(repo / "docs/dec/DEC-1.md", ENTRY + "\n## Elsewhere {#context}\n")
    world.git(repo, "commit", "-q", "-m", "an anchor equal to another heading's slug", "--", "docs/dec/DEC-1.md")
    code, payload = migrate(world, repo)
    assert code == 1 and [(item["code"], item["location"]) for item in payload["error"]] == [
        ("E-FORM-ANCHOR", "docs/dec/DEC-1.md:18:14")], payload


def test_citation_tokens_follow_the_one_definition():
    data = ("DEC-1 beside DEC-11, XDEC-1, DEC-1x, dec-1, DEC-1_x.\n"
            "See DEC-3. Also (DEC-4.d4). And DEC-12.md in prose, `DEC-12.md` in code.\n"
            "```\nDEC-5 in a fence\n```\n\n    DEC-6 indented\n\n<div>\nDEC-7 in html\n</div>\n").encode()
    found = [(c.line, c.column, c.address) for c in scan_bytes("doc.md", data, token_pattern(["DEC"], []))]
    assert found == [(1, 1, "DEC-1"), (1, 14, "DEC-11"), (2, 5, "DEC-3"), (2, 18, "DEC-4.d4"), (2, 33, "DEC-12.md")]
    assert [c.address for c in scan_bytes("code.py", b"# DEC-5 `DEC-6`\n", token_pattern(["DEC"], []))] == ["DEC-5", "DEC-6"]
