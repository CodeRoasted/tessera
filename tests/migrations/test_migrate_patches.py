"""A diff `--plan` prints is one git applies, and applying it writes what the command writes, whatever ends the file's
last line and whatever its lines hold (ADR-23.2.4, ADR-26.2.8)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from support.installed import CONFIGURATION, configured, decision, edit, installed, land, ok, rename_row, with_names

NUMBERED = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
LAYOUTS = {"no-final-newline": "First.\n\n%s", "a-form-feed": "First\x0cpage.\n\n%s\n",
           "a-line-separator": "First\u2028page.\n\n%s\n", "crlf": "First.\r\n\r\n%s\r\n"}


def renamed_name(world, repo: Path, layout: str) -> tuple[str, ...]:
    with_names(world, repo, "Knowledge base")
    (repo / "page.md").write_bytes((layout % "The Knowledge base opens.").encode())
    (repo / "zone.md").write_bytes(b"The Knowledge base opens.\n")
    land(world, repo, "Two pages")
    ok(world, repo, "retire", "--name", "Knowledge base", "--by", "Knowledge Base", "--now")
    rename_row(repo, "Knowledge base", "Knowledge Base")
    return ("fix", "name")


def padded_id(world, repo: Path, layout: str) -> tuple[str, ...]:
    edit(repo / CONFIGURATION, "[registries.adr]\n", '[registries.adr]\ncite_policy = "strict"\n')
    edit(repo / CONFIGURATION, 'path = "docs/adr"', 'path = "docs/adr"\nfile_name = "{PREFIX}-{n:03}.md"')
    land(world, repo, "Padded file names")
    decision(world, repo, "One")
    (repo / "page.md").write_bytes((layout % "See DEC-001.").encode())
    (repo / "zone.md").write_bytes(b"See DEC-001.\n")
    land(world, repo, "Two pages")
    return ("fix",)


def moved_section(world, repo: Path, layout: str) -> tuple[str, ...]:
    configured(repo, NUMBERED)
    land(world, repo, "Numbered sections")
    decision(world, repo, "One", "## 1. Alpha\n\nA.\n\n## 2. Gamma\n\nG.")
    (repo / "page.md").write_bytes((layout % "See DEC-1.2.").encode())
    (repo / "zone.md").write_bytes(b"See DEC-1.2.\n")
    land(world, repo, "Two pages")
    edit(repo / "docs/adr/DEC-1.md", "## 2. Gamma\n\nG.", "## 2. New\n\nN.\n\n## 3. Delta\n\nD.")
    return ("fix", "renumber", "DEC-1.2=DEC-1.3")


@pytest.mark.parametrize("layout", LAYOUTS.values(), ids=LAYOUTS)
@pytest.mark.parametrize("stage", [renamed_name, padded_id, moved_section], ids=["fix-name", "fix", "fix-renumber"])
def test_the_diff_a_plan_prints_is_applied_by_git_and_is_what_the_command_writes(world, stage, layout):
    # refs: AC-289, ADR-23.2.4
    repo, _ = installed(world)
    argv = stage(world, repo, layout)
    pages = [repo / "page.md", repo / "zone.md"]
    before = [page.read_bytes() for page in pages]
    answer = world.tessr(repo, *argv, "--plan", "--json").json()
    diff = answer["diff"] if "diff" in answer else answer["fix_plan"]["diff"]
    assert "page.md" in diff and "zone.md" in diff, answer
    world.tessr(repo, *argv)
    wrote = [page.read_bytes() for page in pages]
    assert wrote[0] != before[0] and wrote[1] != before[1], "the command wrote neither page"
    for page, data in zip(pages, before):
        page.write_bytes(data)
    applied = subprocess.run(["git", "apply", "--include=*.md", "-"], cwd=repo, env=world.env, input=diff.encode(),
                             capture_output=True, timeout=60)
    assert applied.returncode == 0, f"{applied.stderr.decode()}\n{diff}"
    assert [page.read_bytes() for page in pages] == wrote
