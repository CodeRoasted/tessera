"""AC-379 (ADR-8.2, RUL-167.3): the marker lines of a merge conflict (ADR-26.2.18's definition) are read as blank lines by
every markdown reader of the tree, so a conflict gives `E-CHECK-CONFLICT` and no finding made of git's markers: the
`=======` line after a line of text is never a setext underline, and a marker line never ends a row, a section or a
paragraph. Each side's lines are read as written."""

from __future__ import annotations

from pathlib import Path

from support.check import located, shim
from support.union import git_run, shown, union_remote
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

TASKS = "docs/tasks.md"


def body(repo: Path, text: str) -> None:
    """A body line appended to the last row of `docs/tasks.md`."""
    with (repo / TASKS).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"\n{text}\n")


def conflicted(world, tmp_path, alpha: str = "Alpha's body.", beta: str = "Beta's body.") -> Path:
    """AC-317's fixture, each side's row given a body line: `git merge` stops on the conflict, and its `=======` line
    follows a body line."""
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "switch", "-q", "-c", "side")
    assert world.tessr(repo, "mint", "tasks", "Alpha task").code == 0
    body(repo, alpha)
    world.git(repo, "commit", "-q", "-am", "Alpha task", "--no-verify")
    world.git(repo, "switch", "-q", "main")
    assert world.tessr(repo, "mint", "tasks", "Beta task").code == 0
    body(repo, beta)
    world.git(repo, "commit", "-q", "-am", "Beta task", "--no-verify")
    merged = git_run(repo, env, "merge", "side")
    assert merged.returncode == 1 and "CONFLICT" in merged.stdout, merged
    lines = (repo / TASKS).read_text("utf-8").split("\n")
    middle = lines.index("=======")
    assert lines[middle - 1].strip(), f"the premise: ======= follows a body line\n{lines}"
    return repo


def test_ac379_a_conflict_in_heading_rows_is_one_finding_and_no_form_rows(world, tmp_path):
    repo = conflicted(world, tmp_path)
    result = world.tessr(repo, "check")
    assert result.out.splitlines()[0] == "1 finding in 1 file", shown(result)
    assert [code for code, _ in located(result)] == ["E-CHECK-CONFLICT"], shown(result)


def test_ac379_each_sides_lines_are_read_as_written(world, tmp_path):
    repo = conflicted(world, tmp_path, alpha="See JOB-1.", beta="See JOB-99.")
    result = world.tessr(repo, "check", "--json")
    codes = sorted((error["code"], error["found"]) for error in result.json()["errors"])
    unknown = [found for code, found in codes if code == "E-CITE-UNKNOWN"]
    assert [code for code, _ in codes].count("E-CHECK-CONFLICT") == 1, codes
    assert any("99" in found for found in unknown), f"the citation on one side is judged: {codes}"
    assert not any(found.endswith("-1") for found in unknown), f"the citation of a row of the other side resolves: {codes}"


CONFLICTED = """# DN-1 — Note

Intro.

<<<<<<< HEAD
A paragraph line
=======
Another line
>>>>>>> side
"""
REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "markers"

[registries.dn]
prefix = "DN"
title = "Notes"
counter_start = 1

[registries.dn.storage]
kind = "directory"
path = "docs/dn"
"""


def test_ac379_a_paragraph_then_equals_between_markers_is_no_heading(world):
    repo = local_repo_with(world, {"docs/dn/DN-1.md": "# DN-1 — Note\n\nIntro.\n"}, REGISTRIES, adopt=("docs/dn",))
    write_lf(repo / "docs/dn/DN-1.md", CONFLICTED)
    resolved = world.tessr(repo, "resolve", "DN-1.a-paragraph-line")
    assert resolved.code == 1, f"no heading is read from the markers:\n{resolved.out}{resolved.err}"


def test_ac379_seven_equals_under_a_paragraph_outside_a_conflict_is_still_a_setext_underline(world):
    repo = local_repo_with(world, {"docs/dn/DN-1.md": "# DN-1 — Note\n\nA paragraph line\n=======\n\nBody.\n"},
                           REGISTRIES, adopt=("docs/dn",))
    resolved = world.tessr(repo, "resolve", "DN-1.a-paragraph-line")
    assert resolved.code == 0, resolved.out + resolved.err
