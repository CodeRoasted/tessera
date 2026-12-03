"""AC-281: a count a command writes into its text output, an error message included, takes its noun in the singular
when it is 1 and in the plural otherwise. Each site is driven at 1 and at 2, on a fixture that makes that one count
1 or 2; the line read is the command's text output (stdout, or stderr for an error)."""

from __future__ import annotations

import pytest

from support.brief import brief_repo
from support.names import NAMES_REGISTRIES, names_configuration, names_fixture
from support.world import local_repo_with, write_lf

HEAD = """\
schema = 14

[project]
name = "counts"
"""


def dec(table: str = "") -> str:
    return (HEAD + '\n[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n'
            '[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + table)


def lines(result) -> list[str]:
    assert result.code == 0, result.out + result.err
    return result.out.splitlines()


def detected(world, name: str, registries: str, files: dict[str, str]) -> list[str]:
    repo = local_repo_with(world, files, registries=registries, name=name)
    return lines(world.tessr(repo, "setup", "detect", "--shape", "--plan"))


# -- detect ------------------------------------------------------------------------------------------------------

DECLARED_FORM = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.dec.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
"""
UNLABELLED = "- plain\n- second\n- third\n- fourth\n- fifth\n"


def dropping(count: int) -> dict[str, str]:
    """Under DECLARED_FORM, DEC-2's unlabelled heading is refused, so the declared form is not kept; DEC-1's `count`
    labelled items are fewer than half the items, so the proposal keeps the heading rule alone and each loses its
    address."""
    items = "".join(f"- D{n}. Item {n}.\n" for n in range(1, count + 1))
    return {"docs/dec/DEC-1.md": f"# DEC-1 — One\n\n## 1 Context\n\n{items}",
            "docs/dec/DEC-2.md": f"# DEC-2 — Two\n\n## Context\n\n{UNLABELLED}"}


@pytest.mark.parametrize("count, line", [
    (1, "  1 node addressable today would have no address under the proposal"),
    (2, "  2 nodes addressable today would have no address under the proposal")])
def test_ac281_detect_nodes_dropped(world, count, line):
    out = detected(world, f"dropped-{count}", dec(DECLARED_FORM), dropping(count))
    assert line in out, "\n".join(out)


@pytest.mark.parametrize("count, line", [
    (1, "  shape: 1 entry, the longest 1 line"),
    (2, "  shape: 2 entries, the longest 2 lines")])
def test_ac281_detect_shape_entries_and_lines(world, count, line):
    body = "" if count == 1 else "Body.\n"
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Entry {n}\n{body}" for n in range(1, count + 1)}
    out = detected(world, f"entries-{count}", dec(), files)
    assert line in out, "\n".join(out)


@pytest.mark.parametrize("count, line", [
    (1, "  shape: section Context, the longest 1 line"),
    (2, "  shape: section Context, the longest 2 lines")])
def test_ac281_detect_shape_section_lines(world, count, line):
    section = "## Context\n" + ("" if count == 1 else "Why.\n")
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Entry {n}\n\n{section}" for n in (1, 2)}
    out = detected(world, f"section-{count}", dec(), files)
    assert line in out, "\n".join(out)


# -- brief and a name's preview ----------------------------------------------------------------------------------

@pytest.mark.parametrize("count, line", [
    (1, "excluded from citation scope: 1 file, 1 holds case variants"),
    (2, "excluded from citation scope: 2 files, 2 hold case variants")])
def test_ac281_brief_files_excluded_from_citation_scope(world, count, line):
    """The brief fixture's scope excludes `vendor/**`, whose `vendor/notes.md` writes `ledger`, a case variant of the
    global entry's name; a second vendored file holding one makes 2."""
    repo = brief_repo(world, extended=True)
    if count == 2:
        write_lf(repo / "vendor/more.md", "ledger, in a second vendored file.\n")
        world.commit_all(repo, "a second vendored file")
    excluded = [line for line in lines(world.tessr(repo, "brief", "Ledger"))
                if line.startswith("excluded from citation scope: ")]
    assert excluded == [line], f"the count is of files, and `holds` its verb: {excluded}"


@pytest.mark.parametrize("count, line", [
    (1, '"Gate" would make 1 citation in 1 file'), (2, '"Gate" would make 2 citations in 2 files')])
def test_ac281_a_names_preview(world, count, line):
    repo = names_fixture(world)
    for n in range(1, count + 1):
        write_lf(repo / f"docs/gate-{n}.md", f"# Note {n}\n\nIt passes the Gate here.\n")
        world.git(repo, "add", f"docs/gate-{n}.md")
    assert line in [text.strip() for text in lines(world.tessr(repo, "mint", "global", "Gate", "--plan"))]


# -- refusals ------------------------------------------------------------------------------------------------------

DRAFTS = """
[registries.drafts]
prefix = "DRAFT"
title = "Drafts"
counter_start = 1
lifetime = "temporary"

[registries.drafts.storage]
kind = "directory"
path = "docs/drafts"

[registries.drafts.shape]
max_entries = {cap}
"""


def drafts(n: int) -> dict[str, str]:
    return {f"docs/drafts/DRAFT-{k}.md": f"# DRAFT-{k} — Draft {k}\n\nText.\n" for k in range(1, n + 1)}


def refusal_line(result, code: str) -> str:
    assert result.code == 1, result.out + result.err
    found = [line for line in result.err.splitlines() if line.startswith(f"tessr: error[{code}]: ")]
    assert len(found) == 1, result.err
    return found[0]


@pytest.mark.parametrize("cap, words", [
    (1, "already holds 1 entry in the working tree, its shape's max_entries; expected fewer than 1 entry before a "
        "mint, found 1 entry."),
    (2, "already holds 2 entries in the working tree, its shape's max_entries; expected fewer than 2 entries before a "
        "mint, found 2 entries.")])
def test_ac281_a_max_entries_refusal_of_a_mint(world, cap, words):
    repo = local_repo_with(world, drafts(cap), registries=HEAD + DRAFTS.format(cap=cap), name=f"mint-{cap}")
    line = refusal_line(world.tessr(repo, "mint", "drafts", "One more"), "E-MINT-COUNT")
    assert line.endswith(words), line


@pytest.mark.parametrize("cap, words", [
    (1, "holds 2 entries in the staged tree, over its shape's max_entries; expected at most 1 entry, found 2 entries."),
    (2, "holds 3 entries in the staged tree, over its shape's max_entries; expected at most 2 entries, found 3 entries.")])
def test_ac281_a_max_entries_refusal_of_a_tree(world, cap, words):
    repo = local_repo_with(world, drafts(cap), registries=HEAD + DRAFTS.format(cap=cap), name=f"count-{cap}")
    write_lf(repo / f"docs/drafts/DRAFT-{cap + 1}.md", f"# DRAFT-{cap + 1} — Over\n\nText.\n")
    world.git(repo, "add", "-A")
    line = refusal_line(world.tessr(repo, "check", "--tree", "staged"), "E-SHAPE-COUNT")
    assert words in line, line


NOTES_SECTION = """
[registries.dec.shape]

[[registries.dec.shape.sections]]
title = "Notes"
max_lines = {cap}
"""


@pytest.mark.parametrize("cap, words", [
    (1, "expected at most 1 line, from its heading to its last non-blank line"),
    (2, "expected at most 2 lines, from its heading to its last non-blank line")])
def test_ac281_a_section_over_its_max_lines(world, cap, words):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"},
                           registries=dec(NOTES_SECTION.format(cap=cap)), name=f"lines-{cap}")
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1 — One\n\n## Notes\n\nOne.\nTwo.\n")
    world.git(repo, "add", "-A")
    line = refusal_line(world.tessr(repo, "check", "--tree", "staged"), "E-SHAPE-LINES")
    assert words in line, line



# -- the Coordinate stamp ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("tree", ["worktree", "staged"])
@pytest.mark.parametrize("count, words", [(0, "0 paths differ"), (1, "1 path differs"), (2, "2 paths differ")])
def test_ac281_the_coordinate_stamp(world, tree, count, words):
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Entry {n}\n" for n in (1, 2)}
    repo = local_repo_with(world, files, registries=dec(), name=f"stamp-{tree}-{count}")
    head = world.git(repo, "rev-parse", "HEAD")
    for n in range(1, count + 1):
        write_lf(repo / f"docs/dec/DEC-{n}.md", f"# DEC-{n} — Entry {n}\n\nEdited.\n")
    if tree == "staged":
        world.git(repo, "add", "-A")
    stamps = [line for line in lines(world.tessr(repo, "check", "--tree", tree, "--verbose"))
              if line.startswith("coordinate: ")]
    assert len(stamps) == 1, stamps
    expected = f"coordinate: {tree} at {head}, {words}"
    assert stamps[0] == expected or stamps[0].startswith(f"{expected} (digest "), stamps
    line = lines(world.tessr(repo, "check", "--tree", tree))[-1]
    part = f"stamp: {tree} {head[:12]}" + (f", {words} (" if count else " · ")
    assert line.startswith(part), (part, line)


@pytest.mark.parametrize("count, line", [(1, "excluded from citation scope: 1 file, 1 holds case variants"),
                                         (2, "excluded from citation scope: 2 files, 2 hold case variants")])
def test_ac281_brief_of_a_global_entry_counts_the_excluded_files_holding_case_variants(world, count, line):
    """The names fixture with `vendor/**` out of citation scope and `count` vendored files writing "the ledger", a case
    variant of the name "Ledger" (`GLOBAL-2`)."""
    repo = names_fixture(world)
    names_configuration(world, repo, registries=NAMES_REGISTRIES + '\n[citations]\nexclude = ["vendor/**"]\n')
    (repo / "vendor").mkdir()
    for n in range(1, count + 1):
        write_lf(repo / f"vendor/notes-{n}.md", "# Notes\n\nthe ledger, in a vendored file.\n")
    world.commit_all(repo, "vendored files out of citation scope")
    excluded = [text for text in lines(world.tessr(repo, "brief", "GLOBAL-2"))
                if text.startswith("excluded from citation scope: ")]
    assert excluded == [line], excluded
