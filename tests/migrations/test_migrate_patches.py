"""AC-289 (ADR-8.2, ADR-23.2.4, ADR-26.2.8): the diff `tessr fix --plan`, `tessr fix renumber --plan` and `tessr fix name
--plan` print is one git applies, and applying it writes what the command writes, whatever ends the file's last line and
whatever its lines hold. In a file that is not UTF-8 the command writes the same rewrites and keeps the other bytes, and
the diff is only to be read."""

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
           "a-line-separator": "First\u2028page.\n\n%s\n", "a-next-line": "First\u0085page.\n\n%s\n",
           "crlf": "First.\r\n\r\n%s\r\n"}


def laid(layout: str, text: str) -> bytes:
    """`text` in `layout`, whose lone surrogates are the bytes that are not UTF-8."""
    return (layout % text).encode("utf-8", "surrogateescape")


def renamed_name(world, repo: Path, layout: str) -> tuple[str, ...]:
    with_names(world, repo, "Knowledge base")
    (repo / "page.md").write_bytes(laid(layout, "The Knowledge base opens."))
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
    (repo / "page.md").write_bytes(laid(layout, "See DEC-001."))
    (repo / "zone.md").write_bytes(b"See DEC-001.\n")
    land(world, repo, "Two pages")
    return ("fix",)


def moved_section(world, repo: Path, layout: str) -> tuple[str, ...]:
    configured(repo, NUMBERED)
    land(world, repo, "Numbered sections")
    decision(world, repo, "One", "## 1. Alpha\n\nA.\n\n## 2. Gamma\n\nG.")
    (repo / "page.md").write_bytes(laid(layout, "See DEC-1.2."))
    (repo / "zone.md").write_bytes(b"See DEC-1.2.\n")
    land(world, repo, "Two pages")
    edit(repo / "docs/adr/DEC-1.md", "## 2. Gamma\n\nG.", "## 2. New\n\nN.\n\n## 3. Delta\n\nD.")
    return ("fix", "renumber", "DEC-1.2=DEC-1.3")


stages = pytest.mark.parametrize("stage", [renamed_name, padded_id, moved_section],
                                 ids=["fix-name", "fix", "fix-renumber"])


def planned(world, repo: Path, argv: tuple[str, ...]) -> str:
    """The diff `tessr <argv> --plan` prints."""
    answer = world.tessr(repo, *argv, "--plan", "--json").json()
    assert "diff" in answer or "fix_plan" in answer, f"no plan: {answer}"
    return answer["diff"] if "diff" in answer else answer["fix_plan"]["diff"]


@pytest.mark.parametrize("layout", LAYOUTS.values(), ids=LAYOUTS)
@stages
def test_the_diff_a_plan_prints_is_applied_by_git_and_is_what_the_command_writes(world, stage, layout):
    # refs: AC-289, ADR-23.2.4
    repo, _ = installed(world)
    argv = stage(world, repo, layout)
    pages = [repo / "page.md", repo / "zone.md"]
    before = [page.read_bytes() for page in pages]
    diff = planned(world, repo, argv)
    assert "a/page.md" in diff and "a/zone.md" in diff, diff
    assert [page.read_bytes() for page in pages] == before, "the plan wrote a page"
    world.tessr(repo, *argv)
    wrote = [page.read_bytes() for page in pages]
    assert wrote[0] != before[0] and wrote[1] != before[1], "the command wrote neither page"
    for page, data in zip(pages, before):
        page.write_bytes(data)
    applied = subprocess.run(["git", "apply", "--include=*.md", "-"], cwd=repo, env=world.env, input=diff.encode(),
                             capture_output=True, timeout=60)
    assert applied.returncode == 0, f"{applied.stderr.decode()}\n{diff}"
    assert [page.read_bytes() for page in pages] == wrote


@stages
def test_each_side_of_a_last_line_without_an_ending_is_followed_by_gits_marker(world, stage):
    # refs: AC-289
    repo, _ = installed(world)
    argv = stage(world, repo, LAYOUTS["no-final-newline"])
    page = planned(world, repo, argv).split("--- a/page.md\n")[1].split("--- a/")[0].split("\n")
    removed = next(at for at, line in enumerate(page) if line.startswith("-"))
    assert [line[:1] for line in page[removed:removed + 4]] == ["-", "\\", "+", "\\"], page
    assert page[removed + 1] == page[removed + 3] == "\\ No newline at end of file", page


@stages
def test_a_file_that_is_not_utf_8_is_rewritten_its_other_bytes_kept_and_its_diff_is_read(world, stage):
    # refs: AC-289
    repo, _ = installed(world)
    argv = stage(world, repo, "Caf\udce9.\n\nna\udcefve %s\n")
    page = repo / "page.md"
    before = page.read_bytes()
    diff = planned(world, repo, argv)
    old, new = [next(line for line in diff.split("--- a/page.md\n")[1].split("\n") if line.startswith(sign)
                     and not line.startswith("+++")) for sign in "-+"]
    assert old.startswith("-na\ufffdve ") and new.startswith("+na\ufffdve ") and old != new, diff
    assert page.read_bytes() == before, "the plan wrote the page"
    world.tessr(repo, *argv)
    lines = before.split(b"\n")
    assert lines[0] == b"Caf\xe9."
    assert old.encode()[1:].replace("\ufffd".encode(), b"\xef") == lines[2], (old, lines)
    lines[2] = new.encode()[1:].replace("\ufffd".encode(), b"\xef")
    assert page.read_bytes() == b"\n".join(lines), "the command writes the planned rewrite and keeps every other byte"
