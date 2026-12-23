"""`section_max_bytes` caps each heading's own text, up to the next heading of any level (AC-597, ADR-21.2): what the
cap counts, where it refuses, what the refusal says, and the edits that bring a text within it. Every size is
`support.capped.count`, the contract's, and each fixture is built to its size before the build reads it."""

from __future__ import annotations

import re

import pytest

from support.capped import block, count, names
from support.owntext import REGISTRIES, errors_of, filled, note, read, shape, staged
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

CAP = 120
AT, OVER = 120, 121
"""The cap, and one byte past it."""
TITLE = "# NOTE-1 — One"
BELOW = "\n\n### Below\n\n" + "b" * 60 + "\n"
"""A subsection of its own within the cap, which takes a count of the whole section over it."""


def capped(world, name: str = "own-text", more: str = "", cap: int = CAP):
    """`notes` under `section_max_bytes` and nothing else but `more`, NOTE-1 committed within it."""
    return local_repo_with(world, {note(1): TITLE + "\n\nShort.\n"}, registries=REGISTRIES + shape(cap, more=more),
                           name=name)


def line_of(text: str, heading: str) -> int:
    return text.split("\n").index(heading) + 1


def judged(world, repo, text: str, cap: int = CAP) -> list[tuple[int, int, int]]:
    """NOTE-1's refusals once `text` is staged: line, column, size; nothing else is refused."""
    found = read(staged(world, repo, {1: text}), cap)
    assert set(found) <= {1}, found
    return found.get(1, [])


# -- Every depth --------------------------------------------------------------------------------------------------------

DEPTHS = {
    "a-section": (TITLE + "\n\nLead.\n\n", "## Notes", BELOW),
    "a-subsection": (TITLE + "\n\nLead.\n\n## Notes\n\nShort.\n\n", "### Detail", "\n\n#### Deeper\n\n" + "b" * 60 + "\n"),
    "a-level-four-directly-below-a-level-two": (TITLE + "\n\nLead.\n\n## Notes\n\nShort.\n\n", "#### Deep", "\n"),
    "a-title-with-a-heading-below-it": ("", TITLE, "\n\n## Notes\n\n" + "b" * 60 + "\n"),
    "a-title-with-none": ("", TITLE, "\n"),
}


@pytest.mark.parametrize("size", [AT, OVER])
@pytest.mark.parametrize("depth", DEPTHS)
def test_ac597_own_text_is_capped_at_every_depth_whatever_stands_under_the_subheadings(world, depth, size):
    before, heading, after = DEPTHS[depth]
    text = before + block(heading, size) + after
    refused = [(line_of(text, heading), heading.index(" ") + 2, OVER)] if size == OVER else []
    assert judged(world, capped(world), text) == refused


ROWS = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "rows"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]
section_max_bytes = {CAP}
"""
TASKS = "docs/tasks.md"


@pytest.mark.parametrize("size", [AT, OVER])
def test_ac597_own_text_of_a_heading_row_is_capped_at_the_rows_heading(world, size):
    def table(row: str) -> str:
        return f"# Tasks\n\n{row}\n\n### Part\n\n{'b' * 60}\n\n## JOB-2 — Two\n\nShort.\n"

    row = block("## JOB-1 — One", size)
    repo = local_repo_with(world, {TASKS: table("## JOB-1 — One\n\nShort.")}, registries=ROWS, name="rows")
    write_lf(repo / TASKS, table(row))
    world.git(repo, "add", "-A")
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"]) for error in errors_of(result)]
    if size == AT:
        assert (result.code, found) == (0, []), result.out
        return
    assert (result.code, found) == (1, [("E-SHAPE-BYTES", f"{TASKS}:3:4")]), result.out
    assert names(errors_of(result)[0], "section_max_bytes", CAP, OVER), result.out


# -- Above the headings -----------------------------------------------------------------------------------------------------

def test_ac597_a_line_over_the_cap_above_the_title_passes(world):
    """A control: an Entry starts at its title, before the rule and after it."""
    assert judged(world, capped(world), "a" * OVER + f"\n\n{TITLE}\n\nShort.\n") == []


@pytest.mark.parametrize("size", [AT, OVER])
@pytest.mark.parametrize("after", ["\n", "\n\n## Notes\n\n" + "b" * 60 + "\n"], ids=["alone", "before-a-heading"])
def test_ac597_an_opening_text_with_no_title_is_capped_at_line_1(world, after, size):
    text = filled("Opening words.\n\n@", size) + after
    assert judged(world, capped(world), text) == ([(1, 1, OVER)] if size == OVER else [])


# -- What counts --------------------------------------------------------------------------------------------------------------

OWNER = '\n[[registries.notes.shape.fields]]\nname = "Owner"\nrequired = false\n'
LEAD = TITLE + "\n\nLead.\n\n"
COUNTED = {
    "a-code-fence": (LEAD, "## Notes\n\n```\ncode\n```\n\n@"),
    "a-heading-in-a-code-fence": (LEAD, "## Notes\n\n```\n## Aside\n```\n\n@"),
    "a-heading-in-a-block-quote": (LEAD, "## Notes\n\n> ## Aside\n\n@"),
    "a-heading-in-a-list-item": (LEAD, "## Notes\n\n- ## Aside\n\n@"),
    "a-heading-in-a-comment": (LEAD, "## Notes\n\n<!--\n## Aside\n-->\n\n@"),
    "a-comment": (LEAD, "## Notes\n\n<!-- aside -->\n\n@"),
    "a-link-definition": (LEAD, "## Notes\n\n@\n\n[a]: https://example.invalid/a"),
    "a-declared-field": ("", TITLE + "\n\n**Owner:** Ana\n\n@"),
    "every-line-of-an-underlined-heading": (LEAD, "Notes on\ntwo lines\n---\n\n@"),
}


@pytest.mark.parametrize("size", [AT, OVER])
@pytest.mark.parametrize("piece", COUNTED)
def test_ac597_every_line_of_an_own_text_counts_and_a_heading_inside_a_block_is_text(world, piece, size):
    before, own = COUNTED[piece]
    text = before + filled(own, size) + BELOW
    first = own.split("\n")[0]
    column = first.index(" ") + 2 if first.startswith("#") else 1
    refused = [(line_of(text, first), column, OVER)] if size == OVER else []
    assert judged(world, capped(world, more=OWNER), text) == refused


def test_ac597_a_heading_underlined_with_dashes_ends_the_text_above_it(world):
    """Two texts at the cap, the second under a Setext heading: neither holds the other's bytes."""
    text = block("## Notes", AT) + "\n\n" + filled("Aside\n---\n\n@", AT) + "\n"
    assert judged(world, capped(world), LEAD + text) == []


# -- Beside a declared section's cap -------------------------------------------------------------------------------------------

CONTEXT = '\n[[registries.notes.shape.sections]]\ntitle = "Context"\nrequired = false\nmax_bytes = 200\n'


def test_ac597_a_declared_section_over_both_caps_is_refused_twice_at_its_heading_once_by_each_key(world):
    own = block("## Context", OVER)
    section = own + "\n\n" + block("### Part", 201 - count(own) - 2)
    assert count(section) == 201
    text = LEAD + section + "\n"
    result = staged(world, capped(world, more=CONTEXT), {1: text})
    at = f"{note(1)}:{line_of(text, '## Context')}:4"
    assert (result.code, [(e["code"], e["location"]) for e in errors_of(result)]) == \
        (1, [("E-SHAPE-BYTES", at)] * 2), result.out
    said = {key: [names(e, key, cap, size) for e in errors_of(result)]
            for key, cap, size in (("max_bytes", 200, 201), ("section_max_bytes", CAP, OVER))}
    assert all(sorted(which) == [False, True] for which in said.values()), result.out


# -- The refusal ------------------------------------------------------------------------------------------------------------------

def refusal(at: str, what: str, following: str) -> str:
    return (f"tessr: error[E-SHAPE-BYTES]: {note(1)}:{at}: {what} holds 121 bytes, over its shape's section_max_bytes; "
            "expected at most 120 bytes up to the next heading of any level, found 121 bytes.\n"
            f"  next: {following} to at most 120 bytes\n")


REFUSALS = {
    "a-heading": (TITLE + "\n\nOne.\n\nTwo.\n\nThree.\n\n" + block("## Notes", OVER) + "\n",
                  refusal("9:4", 'the own text of "Notes" in NOTE-1', 'shorten "Notes" and the text under it')),
    "a-heading-underlined-below-three-lines": (
        LEAD + filled("Notes on\n  three\nlines\n---\n\n@", OVER) + "\n",
        refusal("5:1", 'the own text of "Notes on three lines" in NOTE-1',
                'shorten "Notes on three lines" and the text under it')),
    "a-title-underlined-below-two-lines": (
        filled("NOTE-1 — One\nand more\n===\n\n@", OVER) + "\n",
        refusal("1:1", "the own text of the title of NOTE-1", "shorten the title of NOTE-1 and the text under it")),
    "a-title": (block(TITLE, OVER) + "\n",
                refusal("1:3", "the own text of the title of NOTE-1",
                        "shorten the title of NOTE-1 and the text under it")),
    "an-opening-text": ("o" * OVER + "\n",
                        refusal("1:1", "the opening text of NOTE-1", "shorten the opening text of NOTE-1")),
}


@pytest.mark.parametrize("place", REFUSALS)
def test_ac597_the_refusal_of_an_own_text_names_it_and_says_to_shorten_it(world, place):
    text, expected = REFUSALS[place]
    repo = capped(world)
    write_lf(repo / note(1), text)
    world.git(repo, "add", "-A")
    result = world.tessr(repo, "check", "--tree", "staged")
    assert (result.code, result.err[:len(expected)]) == (1, expected), result.err


# -- The way out ------------------------------------------------------------------------------------------------------------------

CLOSED = '\n[[registries.notes.shape.sections]]\ntitle = "Notes"\nrequired = false\n'
REQUIRED = '\n[[registries.notes.shape.fields]]\nname = "Owner"\n'
SHORTENED = {
    "a-code-block": ("open", LEAD + "@S", "## Notes\n\n```\n@\n```"),
    "a-table": ("open", LEAD + "@S", "## Notes\n\n| a | b |\n|---|---|\n| c | @ |"),
    "a-list-item": ("open", LEAD + "@S", "## Notes\n\n- one\n- @"),
    "a-heading-with-nothing-under-it": ("open", LEAD + "@S", "## @"),
    "a-paragraph-under-the-title-closed": ("closed", "@S\n\n## Notes\n\nShort.", TITLE + "\n\n@"),
    "a-required-field": ("field", "@S", TITLE + "\n\n**Owner:** @"),
}
FORMS = {"open": "", "closed": CLOSED, "field": REQUIRED}


def of_form(world, form: str):
    more = ('headings = "closed"\n' if form == "closed" else "") + FORMS[form]
    text = TITLE + "\n\n" + ("**Owner:** Ana\n" if form == "field" else "Short.\n")
    return local_repo_with(world, {note(1): text}, registries=REGISTRIES + shape(CAP, more=more), name=form)


@pytest.mark.parametrize("where", SHORTENED)
def test_ac597_one_byte_taken_out_of_an_own_text_of_121_bytes_passes_the_tree(world, where):
    form, around, own = SHORTENED[where]
    repo = of_form(world, form)
    over = around.replace("@S", filled(own, OVER)) + "\n"
    line = 1 if own.startswith("# ") else line_of(over, "## Notes" if "Notes" in own else filled(own, OVER))
    assert judged(world, repo, over) == [(line, 3 if line == 1 else 4, OVER)]
    assert judged(world, repo, around.replace("@S", filled(own, AT)) + "\n") == []


@pytest.mark.parametrize("form", ["open", "closed"])
def test_ac597_an_own_text_divided_by_headings_into_parts_within_the_cap_passes_the_tree(world, form):
    first, second = "f" * 80, "s" * 80
    repo = of_form(world, form)
    whole = f"## Notes\n{first}\n{second}"
    assert count(whole) == 170
    assert judged(world, repo, LEAD + whole + "\n") == [(5, 4, 170)]
    assert judged(world, repo, LEAD + f"## Notes\n### One\n{first}\n### Two\n{second}\n") == []


# -- A line longer than the cap -----------------------------------------------------------------------------------------------------

def required_enum(value: str) -> str:
    return f'\n[[registries.notes.shape.fields]]\nname = "State"\nvalue = "enum"\nvalues = ["{value}"]\n'


def test_ac597_a_required_line_longer_than_the_cap_is_refused_however_short_the_title_and_passes_a_larger_cap(world):
    """An `enum` value holds at most 64 characters, so only one of longer characters makes a line of 121 bytes."""
    value = "é" * ((OVER - len("**State:** ")) // 2)
    line = f"**State:** {value}"
    assert (len(line.encode("utf-8")), count(f"{TITLE}\n{line}")) == (OVER, 138)
    repo = local_repo_with(world, {note(1): f"{TITLE}\n{line}\n"}, registries=REGISTRIES, name="enum")
    for cap in (CAP, 137, 138):
        world.write_config(repo, REGISTRIES + shape(cap, more=required_enum(value)), remote="")
        world.commit_all(repo, f"section_max_bytes = {cap}")
        found = read(world.tessr(repo, "check", "--tree", "default", "--json"), cap)
        assert found == ({} if cap == 138 else {1: [(1, 3, 138)]}), cap
    world.write_config(repo, REGISTRIES + shape(CAP, more=required_enum(value)), remote="")
    world.commit_all(repo, "section_max_bytes = 120 again")
    for title in ("# NOTE-1 — O", "# O"):
        text = f"{title}\n{line}\n"
        assert judged(world, repo, text) == [(1, 3, count(text))], title
    assert judged(world, repo, f"{TITLE}\n\n{line}\n") == [(1, 3, 139)], "a blank line between the two counts"


# -- tessr explain -------------------------------------------------------------------------------------------------------------------

def test_ac597_explain_names_dividing_the_text_with_headings_then_raising_the_cap(world):
    """The order is the contract's; its words are the build's, so each act is read by its verb and its object."""
    explained = world.tessr(world.root, "explain", "E-SHAPE-BYTES")
    assert explained.code == 0, explained.err
    said = " ".join(explained.out.split())
    divide = re.search(r"\b(divid\w*|split\w*)\b[^.;]*\bheadings?\b", said, re.I)
    raising = re.search(r"\brais\w*\b[^.;]*\b(cap|section_max_bytes|max_bytes)\b", said, re.I)
    assert divide and raising and divide.start() < raising.start(), said
