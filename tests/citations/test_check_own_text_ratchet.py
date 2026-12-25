"""Under `enforce = "new"`, an old text over `section_max_bytes` passes only while it is unchanged; once changed, it meets
the cap as new text does (AC-598, ADR-21.2).

Every clause starts from AC-598's history (`support.owntext`): P, where NOTE-1 holds own texts of 47, 309, 158, 48
and 258 bytes and NOTE-2 one line of 150 bytes; then B, `section_max_bytes = 100` under `enforce = "new"` and nothing
else. An edit is staged on B, and every finding of the tree is read: `support.owntext.read` refuses one that names a
baseline."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from support.capped import count
from support.drafted import drafted_fixture
from support.owntext import (ALPHA, BETA, ONE, REGISTRIES, TITLE, TWO, WHY_ALPHA, WHY_BETA, declare, default,
                             errors_of, filled, grandfathering, note, read, shape, staged, words, write_notes)
from support.restore import land
from support.view import ok
from support.world import write_lf
from tessr.engine.service import Service

CAP = 100
TEXT = "\n".join(ALPHA)
"""The two lines under `## Alpha`."""
FIRST, SECOND = ALPHA
AT_ALPHA = 3
"""The line of `## Alpha` at P."""


def edited(old: str, new: str, text: str = ONE) -> str:
    assert text.count(old) == 1, (old, text)
    return text.replace(old, new)


def line_of(text: str, heading: str, nth: int = 0) -> int:
    return [n for n, line in enumerate(text.split("\n"), 1) if line == heading][nth]


def notes_at_p(world, cap: int = CAP, one: str = ONE) -> Path:
    return grandfathering(world, {1: one, 2: TWO}, cap)


# -- What passes ------------------------------------------------------------------------------------------------------------

def refused_at(service: Service, world, repo: Path, cap: int, enforce: str = "new") -> list[str]:
    """Where the default branch is refused once it declares `cap`. Asked in this process, so that a test can ask at
    each cap of a range."""
    declare(world, repo, cap, enforce)
    return [error["location"] for error in service.check("default", False, None)["errors"]]


def test_ac598_both_old_notes_pass_as_they_are_at_each_cap_below_100(world):
    """From 100 to 309, `test_ac598_every_tree_that_passes_at_100_passes_at_each_larger_cap` holds both as well."""
    repo = notes_at_p(world, 1)
    service = Service(repo)
    assert {cap: found for cap in range(1, CAP) if (found := refused_at(service, world, repo, cap))} == {}
    assert refused_at(service, world, repo, 1, "all") != [], "the same question finds what the cap refuses"


PART_ALPHA = f"## Alpha\n{TEXT}\n### Why\n{WHY_ALPHA}\n"
PART_BETA = f"## Beta\n{BETA}\n### Why\n{WHY_BETA}\n"
BETA_HEADING = "## " + "B" * 97
"""A heading of 100 bytes."""
assert count(f"{BETA_HEADING}\n{BETA}") == 141
SETEXT = f"\nAlpha\n{'-' * 294}\n"
ALLOWED: dict[str, Callable[[], str]] = {
    "a-text-within-the-cap-edited": lambda: edited(BETA, words("hen", 60)),
    "crlf-line-endings": lambda: ONE.replace("\n", "\r\n"),
    "the-two-sections-swapped": lambda: edited(PART_ALPHA + PART_BETA, PART_BETA + PART_ALPHA),
    "alpha-retitled": lambda: edited("## Alpha", "## Omega chapter"),
    "betas-why-one-level-deeper": lambda: edited(f"### Why\n{WHY_BETA}", f"#### Why\n{WHY_BETA}"),
    "a-heading-put-between-alpha-and-its-text": lambda: edited("## Alpha\n", "## Alpha\n### New\n"),
    "alpha-divided-within-the-cap": lambda: edited(TEXT, divided()),
    "a-text-within-the-cap-copied-under-a-heading-of-100-bytes": lambda: ONE + f"{BETA_HEADING}\n{BETA}\n",
    "alphas-heading-of-300-bytes": lambda: edited("## Alpha", "## " + "A" * 297),
    "alpha-underlined-with-294-dashes": lambda: edited("## Alpha\n", SETEXT),
    "a-new-text-of-100-bytes": lambda: ONE + filled("## Gamma\n@", 100) + "\n",
}
"""Every edit of NOTE-1 that AC-598 passes."""


def divided() -> str:
    """Alpha's words, all of them in their order, in parts whose own text is within 100 bytes."""
    held, parts = TEXT.replace("\n", " ").split(" "), []
    part: list[str] = []
    for word in held:
        if len(" ".join([*part, word])) > 85:
            parts.append(part)
            part = []
        part.append(word)
    out = "\n".join(f"### Part {n}\n{' '.join(part)}" for n, part in enumerate([*parts, part], 1))
    assert max(count(piece) for piece in out.split("### ")) <= 100 - len("### ")
    return out


@pytest.mark.parametrize("edit", ALLOWED)
def test_ac598_an_edit_that_changes_no_old_text_over_the_cap_passes(world, edit):
    text = ALLOWED[edit]()
    assert text != ONE
    assert read(staged(world, notes_at_p(world), {1: text}), CAP) == {}


# -- A changed text is refused ------------------------------------------------------------------------------------------------------

CHANGED = {
    "a-letter-added": (lambda: edited(FIRST, FIRST[:20] + "q" + FIRST[20:]), 310),
    "a-letter-taken-out": (lambda: edited(FIRST, FIRST[:20] + FIRST[21:]), 308),
    "its-two-lines-swapped": (lambda: edited(TEXT, f"{SECOND}\n{FIRST}"), 309),
    "a-blank-line-added-between-them": (lambda: edited(TEXT, f"{FIRST}\n\n{SECOND}"), 310),
    "a-letter-made-a-capital": (lambda: edited(FIRST, FIRST[0].upper() + FIRST[1:]), 309),
    "a-blank-line-added-below-its-heading": (lambda: edited("## Alpha\n", "## Alpha\n\n"), 310),
    "its-second-line-deleted": (lambda: edited(f"{SECOND}\n", ""), 168),
    "the-heading-below-it-deleted": (lambda: edited(f"### Why\n{WHY_ALPHA}", WHY_ALPHA), 460),
}


@pytest.mark.parametrize("edit", CHANGED)
def test_ac598_an_old_text_over_the_cap_once_changed_is_refused_at_its_heading_alone(world, edit):
    text, size = CHANGED[edit][0](), CHANGED[edit][1]
    assert read(staged(world, notes_at_p(world), {1: text}), CAP) == {1: [(AT_ALPHA, 4, size)]}


def test_ac598_an_old_opening_text_over_the_cap_once_changed_is_refused_at_line_1(world):
    assert read(staged(world, notes_at_p(world), {2: "q" + TWO}), CAP) == {2: [(1, 1, 151)]}


def test_ac598_a_later_commit_that_puts_the_old_texts_back_passes(world):
    repo = notes_at_p(world)
    write_notes(repo, {1: CHANGED["a-letter-added"][0](), 2: "q" + TWO})
    world.commit_all(repo, "a letter added to each note")
    assert read(default(world, repo), CAP) == {1: [(AT_ALPHA, 4, 310)], 2: [(1, 1, 151)]}
    write_notes(repo, {1: ONE, 2: TWO})
    world.commit_all(repo, "both put back")
    assert read(default(world, repo), CAP) == {}


def test_ac598_the_refusal_of_a_changed_old_text_is_the_one_a_new_entry_gets(world):
    """Word for word the finding of the same text in an Entry added after B, its place and its number aside."""
    repo = notes_at_p(world)
    minted = ok(world.tessr(repo, "mint", "notes", TITLE.split(" — ")[1], "--json"), "mint NOTE-3").json()
    text = CHANGED["a-letter-added"][0]()
    write_lf(repo / minted["path"], text.replace("NOTE-1", "NOTE-3"))
    found = {error["location"].split(":")[0]: [] for error in errors_of(staged(world, repo, {1: text}))}
    for error in errors_of(staged(world, repo, {1: text})):
        path, line, _ = error["location"].split(":")
        if int(line) == AT_ALPHA:
            found[path].append({key: str(error[key]).replace("NOTE-3", "NOTE-1")
                                for key in ("code", "message", "expected", "found", "next")})
    assert found[note(1)] == found[minted["path"]] != [], found
    assert found[note(1)][0]["next"] == 'shorten "Alpha" and the text under it to at most 100 bytes', found


def test_ac598_old_texts_kept_in_the_index_excuse_the_same_ones_in_a_new_engine(world):
    """The first engine measures the baseline and keeps it; the second reads what was kept, under each way to excuse."""
    repo = notes_at_p(world)
    assert read(staged(world, repo, {1: edited(BETA, words("hen", 60))}), CAP) == {}
    ok(world.tessr(repo, "system", "engine", "stop"), "engine stop")
    assert read(staged(world, repo, {1: edited("## Alpha", "## Omega")}), CAP) == {}
    assert read(staged(world, repo, {1: CHANGED["a-letter-added"][0]()}), CAP) == {1: [(AT_ALPHA, 4, 310)]}


# -- Divided part of the way ------------------------------------------------------------------------------------------------------------

def test_ac598_an_old_text_divided_part_of_the_way_is_refused_at_each_part_over_the_cap(world):
    text = edited(TEXT, f"{FIRST}\n### More\n{SECOND}")
    assert read(staged(world, notes_at_p(world), {1: text}), CAP) == {1: [(3, 4, 168), (5, 5, 149)]}


# -- A copy is refused -------------------------------------------------------------------------------------------------------------------

GAMMA = f"## Gamma\n{TEXT}\n"
COPIES = {
    "under-gamma-before-alpha": (lambda: edited("## Alpha", GAMMA + "## Alpha"), [("## Gamma", 0)]),
    "under-gamma-after-alpha": (lambda: ONE + GAMMA, [("## Gamma", 0)]),
    "under-a-deeper-alpha-before-alpha": (lambda: edited("## Alpha", f"### Alpha\n{TEXT}\n## Alpha"), [("### Alpha", 0)]),
    "under-a-second-alpha": (lambda: ONE + f"## Alpha\n{TEXT}\n", [("## Alpha", 1)]),
    "twice-after-alpha-retitled-omega": (
        lambda: edited("## Alpha", "## Omega") + GAMMA + f"## Delta\n{TEXT}\n", [("## Gamma", 0), ("## Delta", 0)]),
}


@pytest.mark.parametrize("copy", COPIES)
def test_ac598_a_copy_of_an_old_text_over_the_cap_is_refused_at_the_copy(world, copy):
    text, places = COPIES[copy][0](), COPIES[copy][1]
    expected = [(line_of(text, heading, nth), heading.index(" ") + 2, count(f"{heading}\n{TEXT}"))
                for heading, nth in places]
    assert read(staged(world, notes_at_p(world), {1: text}), CAP) == {1: sorted(expected)}


# -- The heading is free up to 300 bytes ----------------------------------------------------------------------------------------------------

LONG = {"on-one-line": ("## " + "A" * 298 + "\n", AT_ALPHA, 4), "underlined": (f"\nAlpha\n{'-' * 295}\n", AT_ALPHA + 1, 1),
        "of-152-characters": ("## " + "é" * 149 + "\n", AT_ALPHA, 4)}


@pytest.mark.parametrize("written", LONG)
def test_ac598_a_changed_heading_of_301_bytes_over_an_unchanged_text_is_refused(world, written):
    heading, line, column = LONG[written]
    assert count(heading.lstrip("\n")) == 301
    found = read(staged(world, notes_at_p(world), {1: edited("## Alpha\n", heading)}), CAP)
    assert found == {1: [(line, column, 301 + 1 + len(TEXT))]}


@pytest.mark.parametrize("held", ["a-heading-of-301-bytes", "one-text-twice"])
def test_ac598_an_old_entry_that_holds_a_long_heading_or_one_text_twice_passes_untouched(world, held):
    one = edited("## Alpha\n", LONG["on-one-line"][0]) if held == "a-heading-of-301-bytes" else ONE + GAMMA
    repo = notes_at_p(world, one=one)
    assert read(default(world, repo), CAP) == {}
    beta = edited(BETA, words("hen", 60), one)
    assert read(staged(world, repo, {1: beta}), CAP) == {}, "nor once a text beside it is edited within the cap"


# -- An empty text is a text ----------------------------------------------------------------------------------------------

EMPTY = ONE + "## Void\n"
"""NOTE-1 at P with one heading more, which has nothing under it."""
FIRST_LONG, SECOND_LONG = "## " + "F" * 197, "## " + "S" * 197
"""Two headings of 200 bytes, over the cap alone."""


def test_ac598_an_old_heading_of_200_bytes_with_nothing_under_it_passes_untouched(world):
    one = ONE + f"{FIRST_LONG}\n"
    repo = notes_at_p(world, one=one)
    assert read(default(world, repo), CAP) == {}
    assert read(staged(world, repo, {1: edited(BETA, words("hen", 60), one)}), CAP) == {}


@pytest.mark.parametrize("void", ["kept", "retitled"])
def test_ac598_one_old_heading_with_nothing_under_it_excuses_one_such_heading_over_the_cap(world, void):
    text = EMPTY + f"{FIRST_LONG}\n" if void == "kept" else edited("## Void", FIRST_LONG, EMPTY)
    assert read(staged(world, notes_at_p(world, one=EMPTY), {1: text}), CAP) == {}


@pytest.mark.parametrize("held", ["one-at-p", "none-at-p"])
def test_ac598_a_heading_over_the_cap_with_nothing_under_it_and_no_old_one_left_is_refused(world, held):
    """With one empty text at P, the second in the document is refused; with none, the first is too."""
    text = ONE + f"{FIRST_LONG}\n{SECOND_LONG}\n"
    first, second = line_of(text, FIRST_LONG), line_of(text, SECOND_LONG)
    places = [(second, 4, 200)] if held == "one-at-p" else [(first, 4, 200), (second, 4, 200)]
    repo = notes_at_p(world, one=EMPTY if held == "one-at-p" else ONE)
    assert read(staged(world, repo, {1: text}), CAP) == {1: places}


# -- A new text takes the cap ------------------------------------------------------------------------------------------------------------------

def test_ac598_a_new_text_of_101_bytes_in_an_old_entry_is_refused(world):
    text = ONE + filled("## Gamma\n@", 101) + "\n"
    assert read(staged(world, notes_at_p(world), {1: text}), CAP) == {1: [(line_of(text, "## Gamma"), 4, 101)]}


# -- A larger cap refuses nothing more --------------------------------------------------------------------------------------------------------------

UNTOUCHED = {"alphas-heading-of-301-bytes-at-p": lambda: edited("## Alpha\n", LONG["on-one-line"][0]),
             "one-text-twice-at-p": lambda: ONE + GAMMA}
"""NOTE-1 at P in the two histories of their own that AC-598 passes untouched."""


@pytest.mark.parametrize("caps", [range(100, 170), range(170, 240), range(240, 310)],
                         ids=lambda caps: f"{caps[0]}-to-{caps[-1]}")
def test_ac598_every_tree_that_passes_at_100_passes_at_each_larger_cap(world, caps):
    """NOTE-1 and NOTE-2 as they are at P, each allowed edit made to an old note of its own, and each untouched note, all
    judged in one tree. A note past the ninth has a title one byte longer, 48, still within every cap."""
    held = [ONE, TWO, *[ONE] * len(ALLOWED), *(text() for text in UNTOUCHED.values())]
    now = [ONE, TWO, *(edit() for edit in ALLOWED.values()), *held[-len(UNTOUCHED):]]
    repo = grandfathering(world, {n: text.replace("NOTE-1", f"NOTE-{n}") for n, text in enumerate(held, 1)}, CAP)
    for n, text in enumerate(now, 1):
        (repo / note(n)).write_bytes(text.replace("NOTE-1", f"NOTE-{n}").encode("utf-8"))
    world.commit_all(repo, "every allowed edit")
    service = Service(repo)
    assert {cap: found for cap in caps if (found := refused_at(service, world, repo, cap))} == {}, \
        f"notes: NOTE-1, NOTE-2, {[*ALLOWED, *UNTOUCHED]}"
    assert refused_at(service, world, repo, CAP, "all") != [], "the same question finds what the cap refuses"


# -- New entries, drafts and enforce = "all" ----------------------------------------------------------------------------------------------------------

AS_NEW = [(AT_ALPHA, 4, 309), (6, 5, 158), (10, 5, 258)]
"""Alpha and the two `### Why` of NOTE-1's text, over the plain cap."""


def shaped(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result) if error["code"].startswith("E-SHAPE-")]


def test_a_new_entry_holding_an_exact_copy_of_an_old_file_passes(world):
    # refs: AC-598, AC-612
    repo = notes_at_p(world)
    minted = ok(world.tessr(repo, "mint", "notes", TITLE.split(" — ")[1], "--json"), "mint NOTE-3").json()
    assert minted["path"] == note(3)
    assert shaped(staged(world, repo, {3: ONE})) == []


def test_ac598_a_new_entry_holding_the_text_of_an_old_one_is_refused_at_each_text_over_the_cap(world):
    repo = notes_at_p(world)
    minted = ok(world.tessr(repo, "mint", "notes", TITLE.split(" — ")[1], "--json"), "mint NOTE-3").json()
    assert minted["path"] == note(3)
    assert read(staged(world, repo, {3: ONE.replace("NOTE-1", "NOTE-3")}), CAP) == {3: AS_NEW}


def drafting(world) -> tuple[Path, dict]:
    """A clone on the branch `work`, where every act is drafted, over P and B; and a draft that `tessr mint` wrote."""
    _, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    notes = REGISTRIES[REGISTRIES.index("[registries.notes]"):]

    def insert(table: str) -> None:
        write_lf(config, config.read_text("utf-8").replace("\n[global]\n", f"\n{table}\n[global]\n", 1))

    insert(notes)
    land(world, a, "the notes")
    ok(world.tessr(a, "setup", "converge"), "converge")
    old = ok(world.tessr(a, "mint", "notes", "One", "--json"), "mint NOTE-1").json()["path"]
    write_lf(a / old, ONE)
    land(world, a, "P: NOTE-1")
    insert(shape(CAP, "new"))
    land(world, a, "B: the cap, on new entries")
    write_lf(config, config.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    land(world, a, "draft every act")
    world.git(a, "checkout", "-q", "-b", "work")
    draft = ok(world.tessr(a, "mint", "notes", "Draft", "--json"), "mint a draft").json()
    assert draft["provisional"] is True, draft
    return a, draft


def test_a_draft_holding_an_exact_copy_of_an_old_file_passes(world):
    # refs: AC-598, AC-594, AC-612
    a, draft = drafting(world)
    write_lf(a / draft["path"], ONE)
    world.git(a, "add", "-A")
    assert shaped(world.tessr(a, "check", "--tree", "staged", "--json")) == []


def test_ac598_a_draft_holding_the_text_of_an_old_entry_is_refused_at_each_text_over_the_cap(world):
    a, draft = drafting(world)
    write_lf(a / draft["path"], ONE.replace(TITLE, f"# {draft['id']} — Draft"))
    world.git(a, "add", "-A")
    result = world.tessr(a, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"], error["found"]) for error in errors_of(result)]
    assert (result.code, sorted(found)) == (1, sorted(
        ("E-SHAPE-BYTES", f"{draft['path']}:{line}:{column}", f"{size} bytes") for line, column, size in AS_NEW)), \
        result.out
    assert "baseline" not in str(errors_of(result)), result.out


def test_ac598_under_enforce_all_the_old_entries_are_refused_at_each_text_over_the_cap(world):
    repo = notes_at_p(world)
    assert read(default(world, repo), CAP) == {}, "under new, neither is"
    declare(world, repo, CAP, enforce="all")
    assert read(default(world, repo), CAP) == {1: AS_NEW, 2: [(1, 1, 150)]}
