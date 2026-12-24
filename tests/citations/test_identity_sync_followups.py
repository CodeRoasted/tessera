"""Two histories where the lines `tessr sync` writes for a branch's landing do not serve it yet (ADR-6.2), red until their
repair: a section renamed in a file the branch renames too, and a title that holds an Address in code."""

from __future__ import annotations

import re

from support.landed import FIRST, MOVES, SECOND, document, errors, landed, unhooked, write

TWO = ("Two", "Text two.")


def moves(repo) -> list[str]:
    full = repo / MOVES
    return full.read_text("utf-8").splitlines() if full.exists() else []


def topic(world, files: dict[str, str]):
    repo = landed(world, files)
    world.git(repo, "switch", "-q", "-c", "topic")
    return repo


def step(world, repo, files: dict[str, str]) -> None:
    write(repo, files)
    unhooked(world, repo, "A step of the branch")


def lands(world, repo) -> list[tuple[str, str]]:
    """The findings of the merge commit that lands `topic` as it stands, everything committed."""
    unhooked(world, repo, "What sync wrote") if world.git(repo, "status", "--porcelain") else None
    assert errors(world, repo, "--tree", "HEAD") == []
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic")
    return errors(world, repo, "--tree", "HEAD")


def synced(world, repo) -> tuple[dict, dict]:
    """The plan, then the apply of its digest."""
    plan = world.tessr(repo, "sync", "--plan", "--json").json()
    done = world.tessr(repo, "sync", "--digest", plan["digest"], "--json")
    assert done.code == 0, done.out
    return plan, done.json()


def test_a_section_renamed_in_a_file_the_branch_renames_lands(world):
    # refs: ADR-5.2, ADR-6.2, AC-57
    """One commit renames the cited section in place, the next renames its file: the merge breaks the Citation, so `sync`
    writes its line beside the `relink`."""
    second = SECOND, "docs/dec/DEC-002-moved.md"
    repo = topic(world, {"plan.md": "Cites DEC-2.1.\n", second[0]: document(("One", "Text one."), TWO, title="Second")})
    step(world, repo, {second[0]: document(("Uno", "Text one."), TWO, title="Second")})
    world.git(repo, "mv", *second)
    unhooked(world, repo, "Rename the file")
    assert world.tessr(repo, "sync").code == 0
    assert lands(world, repo) == [], moves(repo)


def test_a_section_line_states_the_title_as_sync_leaves_it(world):
    # refs: ADR-6.2, AC-57
    """The title holds a stale Address twice, once in code, which `sync` never rewrites."""
    third = "docs/dec/DEC-003-third.md"
    alpha, beta = ("Alpha", "Text alpha."), ("Beta", "Text beta.")
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n", third: document(alpha, beta, title="Third")})
    step(world, repo, {FIRST: document(("One", "Edited."), TWO)})
    step(world, repo, {FIRST: document(TWO, ("One", "Edited."))})
    step(world, repo, {FIRST: document(TWO, ("One of DEC-3.1, `DEC-3.1`", "Edited."))})
    step(world, repo, {third: document(beta, alpha, title="Third")})
    _, done = synced(world, repo)
    title = re.search(r"^## 2\. (.*)$", (repo / FIRST).read_text("utf-8"), re.M)[1]
    assert title == "One of DEC-3.2, `DEC-3.1`"
    assert [item["line"].split("\t")[4] for item in done["landing"]] == [title]
