"""What the `tessera` job rests on when it judges Tessera's own documents (AC-17), and what stands on the Default branch
beside work that has not landed (AC-88): `tessr check` over a small repository of its own, a directory Registry `adr`
and a File registry `notes` of heading rows, each holding landed Entries, one planted change at a time."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "own-documents"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "heading"
level = 2
"""
GLOBAL = """
[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "TERM"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
NOTES, STORAGE = "docs/notes.md", "docs/adr"
TITLES = ("One", "Two", "Three")


def fixture(world, named: bool = False) -> Path:
    """`ADR-1` to `ADR-3` and `NOTE-1` to `NOTE-3`, landed; with `named`, a Global registry that declares `Registry`."""
    files = {NOTES: "# Notes\n", **({"docs/lexicon.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"}
                                    if named else {})}
    repo = local_repo_with(world, files, REGISTRIES + (GLOBAL if named else ""), "own-documents")
    for argv in [("adr", title) for title in TITLES] + [("notes", title) for title in TITLES] \
            + ([("lexicon", "Registry")] if named else []):
        minted = world.tessr(repo, "mint", *argv)
        assert minted.code == 0, (argv, minted.out, minted.err)
    world.commit_all(repo, "the entries")
    return repo


def verdict(world, repo: Path, *argv: str) -> tuple[int, list[tuple[str, str]]]:
    """The exit of `tessr check`, and each finding's code and the file it names."""
    result = world.tessr(repo, "check", *argv, "--json")
    return result.code, sorted((error["code"], error["location"]) for error in result.json()["errors"])


def entry(repo: Path, number: int) -> Path:
    return next((repo / STORAGE).glob(f"ADR-{number:03}-*.md"))


def edited(repo: Path, old: str, new: str) -> None:
    path = repo / NOTES
    text = path.read_text("utf-8")
    assert text.count(old) == 1, (old, text)
    write_lf(path, text.replace(old, new))


def row(text: str, number: int) -> str:
    """The row of `NOTE-<number>`, from its heading to the next."""
    start = text.index(f"## NOTE-{number} ")
    end = text.find("\n## ", start)
    return text[start:] if end < 0 else text[start:end + 1]


def row_removed(repo: Path) -> None:
    edited(repo, row((repo / NOTES).read_text("utf-8"), 2), "")


def two_rows(repo: Path) -> None:
    text = (repo / NOTES).read_text("utf-8")
    write_lf(repo / NOTES, text + "\n" + row(text, 2))


NEVER = f"{STORAGE}/ADR-009-never.md"
UNNUMBERED = f"{STORAGE}/a-thought.md"
CHANGES = {
    "the file of an active Entry removed": (
        lambda repo: entry(repo, 2).unlink(), {("E-ENTRY-UNBOUND", f"{STORAGE}/ADR-002")}),
    "the row of an active Entry removed": (row_removed, {("E-ENTRY-UNBOUND", NOTES)}),
    "a file renamed to another number": (
        lambda repo: entry(repo, 2).rename(repo / STORAGE / "ADR-007-two.md"), {("E-ENTRY-NAME", f"{STORAGE}/ADR-007")}),
    "a row's number changed": (lambda repo: edited(repo, "## NOTE-2 ", "## NOTE-8 "),
                                {("E-ENTRY-UNREGISTERED", NOTES), ("E-ENTRY-UNBOUND", NOTES)}),
    "a file with no number in the storage": (lambda repo: write_lf(repo / UNNUMBERED, "# A thought\n"),
                                              {("E-ENTRY-UNREGISTERED", UNNUMBERED)}),
    "a file of a number never granted": (lambda repo: write_lf(repo / NEVER, "# ADR-9 — Never\n\nText.\n"),
                                          {("E-ENTRY-UNREGISTERED", NEVER)}),
    "a row of a number never granted": (
        lambda repo: write_lf(repo / NOTES, (repo / NOTES).read_text("utf-8") + "\n## NOTE-9 — Never\n\nText.\n"),
        {("E-ENTRY-UNREGISTERED", NOTES)}),
    "two rows of one id": (two_rows, {("E-FORM-ROWS", NOTES)}),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_planted_change_is_refused_naming_the_file_or_the_row(world, change):
    # refs: AC-17
    """On a branch: the tree passes before the change, and its findings after it are those of the change and no other."""
    repo = fixture(world)
    assert verdict(world, repo) == (0, [])
    plant, expected = CHANGES[change]
    world.git(repo, "switch", "-q", "-c", "change")
    plant(repo)
    world.commit_all(repo, change)
    code, found = verdict(world, repo, "--tree", "HEAD")
    assert code == 1 and len(found) == len(expected), found
    assert all(any(code == wanted and location.startswith(where) for code, location in found)
               for wanted, where in expected), found


def test_a_file_moved_within_its_storage_is_no_finding_before_the_move_is_recorded_nor_after(world):
    # refs: AC-17
    repo = fixture(world)
    moved = f"{STORAGE}/older/{entry(repo, 2).name}"
    (repo / moved).parent.mkdir()
    world.git(repo, "mv", entry(repo, 2).relative_to(repo).as_posix(), moved)
    world.git(repo, "commit", "-q", "-m", "a decision filed with the older ones")
    assert verdict(world, repo) == (0, [])
    synced = world.tessr(repo, "sync")
    assert synced.code == 0, synced.out + synced.err
    assert world.tessr(repo, "resolve", "ADR-2", "--json").json()["path"] == moved
    assert verdict(world, repo) == (0, [])


def test_an_entry_of_a_branch_not_landed_is_no_finding_on_the_default_branch_and_a_citation_of_it_is(world):
    # refs: AC-88
    repo = fixture(world)
    world.git(repo, "switch", "-q", "-c", "lane")
    minted = world.tessr(repo, "mint", "adr", "Four")
    assert minted.code == 0 and minted.out.startswith("ADR-4\t"), minted.out + minted.err
    world.commit_all(repo, "the lane's decision, not landed")
    world.git(repo, "switch", "-q", "main")
    assert verdict(world, repo, "--tree", "default") == (0, [])
    for number, code in ((4, "E-CITE-PENDING"), (9, "E-CITE-UNKNOWN")):
        write_lf(repo / "docs/readme.md", f"# Readme\n\nSee ADR-{number}.\n")
        world.commit_all(repo, f"a citation of ADR-{number}")
        assert verdict(world, repo, "--tree", "default") == (1, [(code, "docs/readme.md:3:5")])


def test_brief_answers_a_declared_name_typed_in_lowercase(world):
    # refs: AC-88
    repo = fixture(world, named=True)
    briefed = world.tessr(repo, "brief", "registry")
    assert briefed.code == 0, briefed.err
    assert [line for line in briefed.out.splitlines() if not line.startswith("stamp: ")][0] == \
        'resolved: name "Registry"', briefed.out


def test_brief_of_a_name_with_no_global_registry_is_refused_naming_explain(world):
    # refs: AC-88
    refused = world.tessr(fixture(world), "brief", "registry")
    assert refused.code == 1 and "error[E-BRIEF-TERM]" in refused.err, (refused.code, refused.err)
    assert "  next: tessr explain registry" in refused.err.splitlines(), refused.err
