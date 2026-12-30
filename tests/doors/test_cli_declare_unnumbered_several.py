"""`tessr setup declare` over unnumbered documents where the first commit must hold neither more nor less than what was
declared: one document at the repository root, beside files nobody declared, and several folders declared before any
landing, some of them numbered."""

from __future__ import annotations

import pytest

from support.check import shim
from support.declaring import CONFIG, Reader, commits, declared, project
from support.world import write_lf


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_one_document_at_the_root_lands_alone(world, tmp_path, branch):
    # refs: ADR-26.2.19, AC-318
    repo = project(world, tmp_path, True, True)
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    base = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / "ROADMAP.md", "# Roadmap\n")
    for undeclared in ("draft.md", "keys.txt", "notes/mine.md"):
        (repo / undeclared).parent.mkdir(exist_ok=True)
        write_lf(repo / undeclared, "mine\n")
    line = declared(world, tmp_path, repo, "ROADMAP.md", "--prefix", "PLAN")
    Reader(world, tmp_path, repo, True, False).follow(line)
    assert commits(world, repo, base) == [["ROADMAP.md"], [CONFIG]], line
    left = world.git(repo, "ls-files", "--others", "--exclude-standard").splitlines()
    assert left == ["draft.md", "keys.txt", "notes/mine.md"], line


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_every_unnumbered_folder_lands_first_and_a_numbered_one_with_the_declaration(world, tmp_path, branch):
    # refs: ADR-26.2.19, AC-318, AC-299
    repo = project(world, tmp_path, True, True)
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    base = world.git(repo, "rev-parse", "HEAD")
    folders = {"docs/specs": ("SPEC", "plan.md"), "my notes": ("NOTE", "a day.md"),
               "docs/tasks": ("TASK", f"TASK-{1}.md")}
    for folder, (_, name) in folders.items():
        (repo / folder).mkdir(parents=True, exist_ok=True)
        write_lf(repo / folder / name, "# A document\n")
    for folder, (prefix, _) in folders.items():
        line = declared(world, tmp_path, repo, folder, "--prefix", prefix)
        if branch != "main":
            quoted = f'"{folder}"' if " " in folder else folder
            assert line.endswith(f"git fetch origin && tessr setup declare {quoted}"), line
    reader = Reader(world, tmp_path, repo, True, False)
    reader.follow(line)
    assert commits(world, repo, base) == [
        ["docs/specs/plan.md", "my notes/a day.md"], [CONFIG, f"docs/tasks/TASK-{1}.md"]], "\n".join(reader.told)
    judged = world.tessr(repo, "check", "--tree", "default", env=shim(tmp_path))
    assert judged.code == 0, judged.out + judged.err


def test_a_numbered_document_led_by_a_year_lands_with_the_declaration(world, tmp_path):
    # refs: ADR-26.2.19, AC-299
    """The adoption reads `2024-notes.md` as the number 2024: the hook accepts it beside the declaration."""
    repo = project(world, tmp_path, True, True)
    base = world.git(repo, "rev-parse", "HEAD")
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/2024-notes.md", "# Notes\n")
    Reader(world, tmp_path, repo, True, False).follow(declared(world, tmp_path, repo, "docs/specs", "--prefix", "SPEC"))
    assert commits(world, repo, base) == [[CONFIG, "docs/specs/2024-notes.md"]]


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_numbered_documents_at_the_root_take_no_undeclared_file_with_them(world, tmp_path, branch):
    # refs: ADR-26.2.19, ADR-26.2.21, AC-299
    """The Registry at the root holds the files its template names; the rest of the working tree is not its own."""
    repo = project(world, tmp_path, True, True)
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    base = world.git(repo, "rev-parse", "HEAD")
    for path in (f"SPEC-{1}.md", "draft.md", "keys.txt"):
        write_lf(repo / path, "# A text\n")
    line = declared(world, tmp_path, repo, ".", "--prefix", "SPEC")
    Reader(world, tmp_path, repo, True, False).follow(line)
    assert commits(world, repo, base) == [[CONFIG, f"SPEC-{1}.md"]], line


def test_with_no_commit_the_one_commit_holds_the_configuration_and_the_documents(world, tmp_path):
    # refs: ADR-26.2.19, ADR-26.2.21, AC-299
    repo = world.repo("unborn", started=False)
    (repo / "notes").mkdir()
    write_lf(repo / "notes/a.md", "# A\n")
    line = declared(world, tmp_path, repo, "notes", "--prefix", "NOTE")
    assert line.startswith(f'git add {CONFIG} notes/a.md && git commit -m "Declare Tessera registries"'
                           f' -- {CONFIG} notes/a.md && '), line
