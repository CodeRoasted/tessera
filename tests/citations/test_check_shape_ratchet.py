"""AC-592: under `enforce = "new"`, a cap judges an old Entry against the larger of the cap and its size at the
baseline, P (AC-180). Each clause runs on the criterion's history: P, where NOTE-1 holds 600 bytes in 30 lines with
`## Context` of 300 bytes and `## Notes` of 250, and NOTE-2 four direct child sections; then B, the shape with its five
caps and a required field `Owner` that neither Entry holds. Every size is `support.capped.count`, the contract's."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from support.capped import HEADING_COLUMN, TITLE_COLUMN, block, count, entry, lines_of, names, names_no_baseline
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "ratchet"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
"""

SHAPE = """
[registries.notes.shape]
enforce = "{enforce}"
max_bytes = 400
section_max_bytes = 200
max_sections = 3
max_lines = 20

[[registries.notes.shape.fields]]
name = "Owner"
"""

NOTE_1 = "docs/notes/NOTE-1-one.md"
NOTE_2 = "docs/notes/NOTE-2-two.md"
TITLE = "# NOTE-1 — One"
PREAMBLE_LINE = 3
CONTEXT = block("## Context", 300, lines=13)
NOTES = block("## Notes", 250, lines=12)
ONE = entry(TITLE, 600, CONTEXT, NOTES).replace("ppp", "p p", 1)
"""NOTE-1 at P: its title, a preamble of one line holding one space, `## Context` and `## Notes`."""
TWO = "# NOTE-2 — Two\n\n## A\na\n## B\nb\n## C\nc\n## D\nd\n"
CONTEXT_LINE = ONE.split("\n").index("## Context") + 1
NOTES_LINE = ONE.split("\n").index("## Notes") + 1
AT_TITLE = f"{NOTE_1}:1:{TITLE_COLUMN}"
AT_CONTEXT = f"{NOTE_1}:{CONTEXT_LINE}:{HEADING_COLUMN}"
AT_NOTES = f"{NOTE_1}:{NOTES_LINE}:{HEADING_COLUMN}"


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in errors_of(result))


def at(result, code: str, location: str) -> dict:
    found = [error for error in errors_of(result) if (error["code"], error["location"]) == (code, location)]
    assert len(found) == 1, f"one {code} at {location}: {result.out}"
    return found[0]


def ratchet(world, name: str = "ratchet", two: str = TWO) -> tuple[Path, str, str]:
    """P, then B on it. Returns the repository, P and B."""
    sections = lines_of(ONE)
    notes_start = sections.index("## Notes")
    assert (count(ONE), len(sections), count(CONTEXT), count(NOTES)) == (600, 30, 300, 250)
    assert count("\n".join(sections[sections.index("## Context"):notes_start])) == 300
    assert count("\n".join(sections[notes_start:])) == 250
    assert ONE.count("## ") == 2 and TWO.count("\n## ") == 4
    repo = local_repo_with(world, {NOTE_1: ONE, NOTE_2: two}, registries=REGISTRIES, name=name)
    p = world.git(repo, "rev-parse", "HEAD").strip()
    world.write_config(repo, REGISTRIES + SHAPE.format(enforce="new"), remote="")
    b = world.commit_all(repo, "B: the notes shape and its caps, on new entries")
    return repo, p, b


def staged(world, repo: Path, rel: str, text: str):
    write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def body_lines(text: str, heading: str | None) -> list[int]:
    """The indices of the body lines of `heading`'s section of `text` (the preamble's for None): its non-blank lines
    that are no heading."""
    lines = text.split("\n")
    start = 2 if heading is None else lines.index(heading) + 1
    out = []
    for n in range(start, len(lines)):
        if lines[n].startswith("#"):
            break
        if lines[n].strip():
            out.append(n)
    return out


def grown(text: str, heading: str | None, at_line: int = 0, offset: int = 0) -> str:
    """`text` with one byte, `g`, written into a body line of `heading`'s section."""
    lines = text.split("\n")
    n = body_lines(text, heading)[at_line]
    lines[n] = lines[n][:offset] + "g" + lines[n][offset:]
    return "\n".join(lines)


def shrunk(text: str, heading: str | None, at_line: int = 0, size: int = 1) -> str:
    lines = text.split("\n")
    n = body_lines(text, heading)[at_line]
    assert len(lines[n]) >= size
    lines[n] = lines[n][size:]
    return "\n".join(lines)


# -- Old entries stay as they were ------------------------------------------------------------------------------------

def test_ac592_old_entries_over_every_cap_stay_as_they_were_and_p_is_the_baseline(world):
    repo, p, _ = ratchet(world)
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed), landed.json().get("baselines")) == (0, [], {"notes": p}), landed.out


# -- An old Entry does not grow ---------------------------------------------------------------------------------------

def test_ac592_one_byte_added_to_notes_is_refused_at_the_title_and_at_notes_each_naming_its_baseline(world):
    repo, _, _ = ratchet(world)
    refused = staged(world, repo, NOTE_1, grown(ONE, "## Notes"))
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_NOTES), ("E-SHAPE-BYTES", AT_TITLE)]), \
        refused.out
    assert names(at(refused, "E-SHAPE-BYTES", AT_TITLE), "max_bytes", 400, 600, 601), refused.out
    assert names(at(refused, "E-SHAPE-BYTES", AT_NOTES), "section_max_bytes", 200, 250, 251), refused.out


def test_ac592_one_byte_moved_from_context_into_notes_is_refused_at_notes_alone(world):
    repo, _, _ = ratchet(world)
    moved = grown(shrunk(ONE, "## Context"), "## Notes")
    assert count(moved) == 600
    refused = staged(world, repo, NOTE_1, moved)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_NOTES)]), refused.out
    assert names(errors_of(refused)[0], 200, 250, 251), refused.out


# -- An old Entry may shrink ------------------------------------------------------------------------------------------

def test_ac592_a_shrunk_old_entry_may_grow_back_to_its_size_at_the_baseline(world):
    repo, _, _ = ratchet(world)
    smaller = shrunk(ONE, "## Context", size=10)
    assert count(smaller) == 590
    passed = staged(world, repo, NOTE_1, smaller)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
    world.commit_all(repo, "NOTE-1 shrunk by 10 bytes")
    back = staged(world, repo, NOTE_1, ONE)
    assert (back.code, errors_of(back)) == (0, []), f"the bound is the size at the baseline: {back.out}"
    sha = world.commit_all(repo, "NOTE-1 grown back to 600 bytes")
    committed = world.tessr(repo, "check", "--tree", sha, "--json")
    assert (committed.code, errors_of(committed)) == (0, []), committed.out


DRAWS = 12


def test_ac592_over_seeded_edits_any_shrink_passes_and_any_one_byte_growth_fails(world):
    """Seed 592: twelve shrinks, each removing bytes from one to three body lines, pass; twelve growths, one byte
    written into a body line of the preamble, `## Context` or `## Notes`, are refused at the title naming 601, and
    at the section they grew naming its size at the baseline plus one."""
    repo, _, b = ratchet(world)
    draw = random.Random(592)
    sections = (None, "## Context", "## Notes")
    for n in range(DRAWS):
        text = ONE
        for _ in range(draw.randint(1, 3)):
            heading = draw.choice(sections)
            if not body_lines(text, heading):
                continue
            line = draw.randrange(len(body_lines(text, heading)))
            width = len(text.split("\n")[body_lines(text, heading)[line]])
            text = shrunk(text, heading, line, draw.randint(1, width))
        passed = staged(world, repo, NOTE_1, text)
        assert (passed.code, errors_of(passed)) == (0, []), f"draw {n}, {count(text)} bytes: {passed.out}"
        heading = draw.choice(sections)
        line = draw.randrange(len(body_lines(ONE, heading)))
        offset = draw.randint(0, len(ONE.split("\n")[body_lines(ONE, heading)[line]]))
        refused = staged(world, repo, NOTE_1, grown(ONE, heading, line, offset))
        sized = {None: [], "## Context": [("E-SHAPE-BYTES", AT_CONTEXT, 301)], "## Notes": [("E-SHAPE-BYTES", AT_NOTES, 251)]}
        expected = sorted([("E-SHAPE-BYTES", AT_TITLE)] + [(code, where) for code, where, _ in sized[heading]])
        assert (refused.code, located(refused)) == (1, expected), f"draw {n}, grown in {heading}: {refused.out}"
        assert names(at(refused, "E-SHAPE-BYTES", AT_TITLE), 600, 601), refused.out
        for code, where, size in sized[heading]:
            assert names(at(refused, code, where), size - 1, size), refused.out
        world.git(repo, "checkout", "-q", b, "--", NOTE_1)


# -- Every cap ratchets ------------------------------------------------------------------------------------------------

def test_ac592_a_space_made_a_line_break_is_refused_by_max_lines_naming_20_30_and_31(world):
    repo, _, _ = ratchet(world)
    broken = ONE.replace("p p", "p\np", 1)
    assert (count(broken), len(lines_of(broken))) == (600, 31)
    refused = staged(world, repo, NOTE_1, broken)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-LINES", AT_TITLE)]), refused.out
    assert names(errors_of(refused)[0], 20, 30, 31), refused.out


def test_ac592_a_fifth_direct_child_section_of_note_2_is_refused_naming_3_4_and_5(world):
    repo, _, _ = ratchet(world)
    refused = staged(world, repo, NOTE_2, TWO + "## E\ne\n")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-SECTIONS", f"{NOTE_2}:1:{TITLE_COLUMN}")]), refused.out
    assert names(errors_of(refused)[0], "max_sections", 3, 4, 5), refused.out


def test_ac592_an_old_entry_below_the_cap_at_the_baseline_grown_past_it_takes_the_plain_cap(world):
    """NOTE-2 of 300 bytes at P, grown to 401 after B: its size at the baseline is below the cap, so the cap alone
    bounds it, and the finding names 400 and 401 and no size at the baseline."""
    two = entry("# NOTE-2 — Two", 300)
    repo, _, _ = ratchet(world, two=two)
    refused = staged(world, repo, NOTE_2, entry("# NOTE-2 — Two", 401))
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{NOTE_2}:1:{TITLE_COLUMN}")]), refused.out
    error = errors_of(refused)[0]
    assert names(error, "max_bytes", 400, 401) and names_no_baseline(error, 300), error


# -- A new section takes the plain cap --------------------------------------------------------------------------------

def test_ac592_a_section_note_1_did_not_hold_at_the_baseline_takes_the_plain_cap(world):
    """`## Appendix` of 201 bytes, room made for it in `## Context`, so NOTE-1 keeps its 600 bytes and its 30 lines."""
    repo, _, _ = ratchet(world)
    preamble = ONE.split("\n")[PREAMBLE_LINE - 1]
    text = "\n\n".join([TITLE, preamble, block("## Context", 97, lines=8), NOTES, block("## Appendix", 201)]) + "\n"
    assert (count(text), len(lines_of(text)) <= 30) == (600, True)
    line = text.split("\n").index("## Appendix") + 1
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{NOTE_1}:{line}:{HEADING_COLUMN}")]), \
        refused.out
    error = errors_of(refused)[0]
    assert names(error, 200, 201) and names_no_baseline(error, 250, 300), error


def test_ac592_notes_retitled_ideas_is_a_new_section_naming_200_and_250(world):
    repo, _, _ = ratchet(world)
    retitled = ONE.replace("## Notes", "## Ideas")
    assert count(retitled) == 600
    refused = staged(world, repo, NOTE_1, retitled)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_NOTES)]), refused.out
    error = errors_of(refused)[0]
    assert names(error, 200, 250) and names_no_baseline(error), error


# -- A new Entry takes the plain caps ---------------------------------------------------------------------------------

@pytest.mark.parametrize("size", [400, 401, 600])
def test_ac592_a_new_entry_takes_the_plain_caps_naming_no_size_at_the_baseline(world, size):
    repo, _, _ = ratchet(world)
    minted = world.tessr(repo, "mint", "notes", "Three", "--json")
    assert minted.code == 0, minted.out
    path = minted.json()["path"]
    text = entry("# NOTE-3 — Three\n\n**Owner:** Ana", size)
    refused = staged(world, repo, path, text)
    if size == 400:
        assert (refused.code, errors_of(refused)) == (0, []), refused.out
        return
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{path}:1:{TITLE_COLUMN}")]), refused.out
    error = errors_of(refused)[0]
    assert names(error, 400, size) and names_no_baseline(error), error


# -- A move keeps the size --------------------------------------------------------------------------------------------

def test_ac592_a_move_keeps_the_size_at_the_baseline(world):
    """The commit moving NOTE-1's file, its bytes unchanged, passes; one byte added to it after the move is refused
    naming 600, its size at the baseline. A move and an edit in one commit unbind the entry (AC-180's exact move), so
    the byte lands in the commit after the move."""
    repo, _, _ = ratchet(world)
    moved = "docs/notes/NOTE-1-renamed.md"
    world.git(repo, "mv", NOTE_1, moved)
    sha = world.commit_all(repo, "NOTE-1 moved")
    passed = world.tessr(repo, "check", "--tree", sha, "--json")
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
    write_lf(repo / moved, grown(ONE, None))
    sha = world.commit_all(repo, "one byte more in the moved NOTE-1")
    refused = world.tessr(repo, "check", "--tree", sha, "--json")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{moved}:1:{TITLE_COLUMN}")]), refused.out
    assert names(errors_of(refused)[0], 400, 600, 601), refused.out


# -- The rest stays grandfathered, and enforce = "all" -----------------------------------------------------------------

def test_ac592_under_enforce_all_landed_after_b_note_1_is_refused_at_400_naming_no_size_at_the_baseline(world):
    repo, _, _ = ratchet(world)
    world.write_config(repo, REGISTRIES + SHAPE.format(enforce="all"), remote="")
    world.commit_all(repo, "enforce = all")
    landed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    error = at(landed, "E-SHAPE-BYTES", AT_TITLE)
    assert landed.code == 1 and names(error, 400, 600) and names_no_baseline(error), error


# -- One verdict, and the notice ----------------------------------------------------------------------------------------

def test_ac592_two_clones_at_one_coordinate_print_the_same_bytes(world):
    repo, _, _ = ratchet(world)
    write_lf(repo / NOTE_1, grown(ONE, "## Notes"))
    sha = world.commit_all(repo, "NOTE-1 grows")
    other = world.root / "other"
    world.git(world.root, "clone", "-q", str(repo), str(other))
    world.git(other, "fetch", "-q", str(repo), "+refs/tessera/*:refs/tessera/*")
    first = world.tessr(repo, "check", "--tree", sha, "--json")
    second = world.tessr(other, "check", "--tree", sha, "--json")
    assert first.code == 1 and ("E-SHAPE-BYTES", AT_NOTES) in located(first), first.out
    assert first.out == second.out, f"{first.out}\n!=\n{second.out}"


def test_ac592_status_counts_note_1_and_note_2_among_what_enforce_all_would_refuse_for_their_caps(world):
    repo, p, _ = ratchet(world)
    status = world.tessr(repo, "status", "--json")
    assert status.code == 0, status.out
    notice, = [notice for notice in status.json()["notices"] if notice["kind"] == "shape"]
    findings = {(finding["code"], finding["location"]) for finding in notice["findings"]}
    assert (notice["baseline"], notice["refused"]["entries"]) == (p, 2), notice
    assert {("E-SHAPE-BYTES", AT_TITLE), ("E-SHAPE-BYTES", AT_CONTEXT), ("E-SHAPE-BYTES", AT_NOTES),
            ("E-SHAPE-LINES", AT_TITLE), ("E-SHAPE-SECTIONS", f"{NOTE_2}:1:{TITLE_COLUMN}")} <= findings, notice
    text = world.tessr(repo, "status")
    assert "notice[shape]: notes: 2 grandfathered entries" in text.out, text.out
