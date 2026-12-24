"""The yes of `tessr init` (ADR-draft-77aa66-1.2.2): Enter declares a folder on three points, its prefix known, its
numbers shown to be its documents' own by three of them, half of its range used. Every id is built from its parts, so no
line of this file cites anything."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.firstminute import CONFIG, README, clone_of, named, session, shown, verdict
from support.terminal import POSIX_ONLY

P = "REC"
FOLDER = "notes/records"
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def record(number: int) -> str:
    return f"{FOLDER}/{number:04}-{LETTERS[number]}.md"


def records(numbers=range(1, 13), titled: tuple[int, ...] = ()) -> dict[str, str]:
    """The criterion's records, those of `titled` with a title that opens with their number."""
    files = named(record(n) for n in numbers)
    return {**files, **{record(n): f"# {n}. Subject\n\nText.\n" for n in titled}}


def linking(*links: tuple[str, int]) -> dict[str, str]:
    """A root README that links the record of each number under the text given."""
    return {"README.md": "# The project\n\n" + "\n".join(f"- [{text}]({record(n)})" for text, n in links) + "\n"}


THREE = ((f"{P} 2", 2), (f"{P}-3", 3), (f"{P} 0004", 4))
FITS = f"tessr fits {FOLDER}: 12 numbered documents; "
USED = "12 of the 12 numbers from 1 to 12 used (half is enough)."


def drafted(world, repo: Path) -> dict:
    """The registries `tessr init --defaults` drafts, none for a draft it refuses `E-INIT-EMPTY`."""
    done = world.tessr(repo, "init", "--defaults")
    if done.code != 0:
        assert "error[E-INIT-EMPTY]" in done.err and not (repo / CONFIG).exists(), shown(done)
        return {}
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]


@POSIX_ONLY
def test_three_links_prove_a_folder_and_enter_declares_it(world):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**records(), **linking(*THREE)})
    asked = session(world, repo)
    assert asked.first == f"{FITS}3 linked by it as {P} (3 are enough); {USED}", asked.shown()
    folder = [question for question in asked.questions if FOLDER in question]
    assert len(folder) == 1 and folder[0].endswith("[Y/n]"), asked.shown()
    assert f"prefix [{P}]" in [question.strip() for question in asked.questions], asked.shown()
    written = (repo / CONFIG).read_bytes()
    (repo / CONFIG).unlink()
    assert [table["prefix"] for table in drafted(world, repo).values()] == [P]
    assert (repo / CONFIG).read_bytes() == written, "Enter and --defaults write one configuration"


def test_three_titles_prove_a_folder_whose_prefix_one_link_gives(world):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**records(titled=(1, 2, 3)), **linking(THREE[1])})
    assert verdict(world, repo)["lines"][0] == \
        f"{FITS}3 titled with their number, 1 linked by it as {P} (3 are enough); {USED}"


UNPROVED = {
    "two links": {**records(), **linking(*THREE[:2])},
    "two titles, one link": {**records(titled=(1, 2)), **linking(THREE[1])},
    "three titles, no link": {**README, **records(titled=(1, 2, 3))},
    "tokens in prose": {**records(), "README.md": f"# The project\n\nSee {P}-{2:04}, {P}-{3:04} and {P}-{4:04}.\n"},
    "three links to one record": {**records(), **linking((f"{P} 2", 2), (f"{P}-2", 2), (f"{P} 0002", 2))},
    "links under a longer prefix": {**records(), **linking(*((f"WSTG-{P}-{n:04}", n) for n in (2, 3, 4)))},
    "titles whose number only begins with theirs": {**records(), **linking(THREE[1]), **{
        record(n): f"# {n}{n + 1}. Subject\n\nText.\n" for n in (1, 2, 3)}},
    "links of a hidden file": {**README, **records(), ".github/README.md": "# Notes\n\n" + " ".join(
        f"[{text}](../{record(n)})" for text, n in THREE) + "\n"},
    "a link of a file to itself": {**records(), **linking(*THREE[:2]), record(4): f"# On d\n\n[{P} 4](#a)\n\n## A\n"},
    "titles of another number": {**records(), **linking(THREE[1]), **{
        record(n): f"# {n + 1}. Subject\n\nText.\n" for n in (5, 6, 7)}},
}
"""What falls short of three, or is no proof of a number's owner, two of them at the bar's lower side."""


@pytest.mark.parametrize("case", UNPROVED)
def test_enter_declares_nothing_on_less_than_three_proofs_or_on_another_kind_of_proof(world, case):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, UNPROVED[case])
    said = verdict(world, repo)
    facts = {"three titles, no link": ("prefix",), "links under a longer prefix": ("own", "prefix"),
             "links of a hidden file": ("own", "prefix")}.get(case, ("own",))
    assert said["answer"] == "choose" and said["fact"] in facts, said
    assert drafted(world, repo) == {}


@pytest.mark.parametrize(("last", "answer"), [(22, "yes"), (24, "yes"), (25, "choose")])
def test_half_of_the_range_is_enough_and_one_number_less_is_not(world, last, answer):
    # refs: AC-draft-77aa66-5
    """Twelve numbers, 1 to 11 and the last: 12 of 22, 12 of 24, which is half, and 12 of 25."""
    repo = clone_of(world, {**records((*range(1, 12), last)), **linking(*THREE)})
    said = verdict(world, repo)
    assert said["answer"] == answer and said["fact"] == (None if answer == "yes" else "range"), said
    counted = f"12 of the {last} numbers from 1 to {last} "
    assert any(counted in line for line in said["lines"]), said
    assert [table["prefix"] for table in drafted(world, repo).values()] == ([P] if answer == "yes" else [])


def test_a_recognised_name_is_proof_and_prefix_and_says_no_count_of_nought(world):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**README, **named(["docs/decisions/0001-a.md", "docs/decisions/0002-b.md"])})
    line = verdict(world, repo)["lines"][0]
    assert line.startswith("tessr fits docs/decisions: 2 numbered documents;") and "a folder name tessr knows" in line \
        and "; 0 " not in line and " 0 " not in line, line
    assert [table["storage"]["path"] for table in drafted(world, repo).values()] == ["docs/decisions"]


@pytest.mark.parametrize("folder", ["architecture-decision-record", "architecture-decision-records",
                                    "docs/architecture-decisions"])
def test_the_three_names_of_a_real_project_are_recognised_as_decision_records(world, folder):
    # refs: AC-draft-77aa66-5
    tables = drafted(world, clone_of(world, {**README, **named([f"{folder}/0001-a.md"])}))
    assert [(key, table["prefix"], table["storage"]["path"]) for key, table in tables.items()] == [("adr", "ADR", folder)]


def test_an_empty_collection_passes_and_a_page_is_no_record(world):
    # refs: AC-draft-77aa66-5
    empty = clone_of(world, {**README, "docs/decisions/README.md": "# Decisions\n"}, "empty")
    assert [table["storage"]["path"] for table in drafted(world, empty).values()] == ["docs/decisions"]
    pages = {f"a/{x}{y}/index.md": "# A law\n" for x in LETTERS[:4] for y in LETTERS[:10]}
    laws = clone_of(world, {**README, **pages, "a/adr/index.md": "# Dangerous goods\n"}, "laws")
    said = verdict(world, laws)
    assert said["answer"] == "no", said
    assert any("a/adr has a name tessr knows and holds one page, index.md" in line for line in said["lines"]), said
    assert drafted(world, laws) == {}


def test_a_page_named_as_a_section_is_no_record_either(world):
    # refs: AC-draft-77aa66-5
    said = verdict(world, clone_of(world, {**README, **named(f"content/{x}.md" for x in LETTERS),
                                           "content/adr/_index.md": "# A section\n"}))
    assert said["answer"] == "no", said


def linked(folder: str, prefix: str, names: list[str], at: str = "README.md") -> dict[str, str]:
    """A tree of `names` in `folder`, three of them linked from the root under `prefix` and their number."""
    rows = [f"- [{prefix}-{name[:4]}]({folder}/{name})" for name in names[1:4]]
    return {**named(f"{folder}/{name}" for name in names), at: "# The project\n\n" + "\n".join(rows) + "\n"}


SHAPES = {
    "architecture decisions": ({**linked("docs/architecture/decisions", "ADR",
                                         [f"{n:04}-record-{LETTERS[n]}.md" for n in range(1, 9)])},
                               "docs/architecture/decisions", "ADR"),
    "decisions from nought": ({**linked("docs/decisions", "ADR",
                                        [f"{n:04}-use-{LETTERS[n]}.md" for n in range(0, 9)])}, "docs/decisions", "ADR"),
    "names that state the prefix": (
        {**README, "docs/architecture/PROCESS.md": "# Process\n", "docs/architecture/README.md": "# Architecture\n",
         **{f"docs/architecture/adr-{n:03}-x.md": f"# ADR {n:03}: X\n" for n in (2, 3, 4, 6, 7, 8, 9)}},
        "docs/architecture", "ADR"),
    "proposals": (linked("proposals", "SE", [f"{n:04}-x.md" for n in range(1, 13)]), "proposals", "SE"),
}
"""Names of real projects' files, cut to their smallest shape, whose first Enter is right."""


@pytest.mark.parametrize("shape", SHAPES)
def test_the_shape_of_a_real_project_that_fits_is_declared_by_enter(world, shape):
    # refs: AC-draft-77aa66-5
    files, folder, prefix = SHAPES[shape]
    repo = clone_of(world, files)
    said = verdict(world, repo)
    assert said["answer"] == "yes" and said["lines"][0].startswith(f"tessr fits {folder}: "), said
    assert [(table["prefix"], table["storage"]["path"]) for table in drafted(world, repo).values()] == [(prefix, folder)]


def test_the_links_of_a_file_to_itself_bar_no_prefix(world):
    # refs: AC-draft-77aa66-5
    """The shape of a real project: seven links of a file to its own sections, under another number, turned a yes away."""
    itself = f"# On b\n\n[{P} 1: goals](#goals) and [{P} 1](0002-b.md#goals)\n\n## Goals\n\nText.\n"
    repo = clone_of(world, {**records(), **linking(*THREE), record(2): itself})
    assert verdict(world, repo)["lines"][0] == f"{FITS}3 linked by it as {P} (3 are enough); {USED}"
    assert [table["prefix"] for table in drafted(world, repo).values()] == [P]


def test_a_link_under_another_prefix_than_the_folders_counts_for_nothing(world):
    # refs: AC-draft-77aa66-5
    names = {n: f"{FOLDER}/{P}-{n:04}-{LETTERS[n]}.md" for n in range(1, 13)}
    links = " ".join(f"[{text}]({names[n]})" for text, n in ((f"{P} 1", 1), (f"{P} 2", 2), ("XY 3", 3)))
    repo = clone_of(world, {**named(names.values()), "README.md": f"# The project\n\n{links}\n"})
    said = verdict(world, repo)
    assert said["answer"] == "choose", said
    assert any("0 titled with their number, 2 linked by it (3 are needed)" in line for line in said["lines"]), said
    assert drafted(world, repo) == {}


PAGES = named(f"docs/design/page-{x}.md" for x in LETTERS[:10])
UNNUMBERED = "docs/design has a name tessr knows and holds 10 documents, none numbered in a way tessr reads"


@pytest.mark.parametrize("index", [{}, {"docs/design/README.md": "# Design\n"}], ids=["alone", "with a README"])
def test_a_recognised_folder_of_pages_without_numbers_is_no_yes(world, index):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**README, **PAGES, **index})
    said = verdict(world, repo)
    assert said["answer"] != "yes" and any(UNNUMBERED in line for line in said["lines"]), said
    assert drafted(world, repo) == {}
    declared = world.tessr(repo, "setup", "declare", "docs/design")
    assert declared.code == 0 and (repo / CONFIG).is_file(), shown(declared)


def test_pages_beside_records_are_left_when_the_records_are_declared(world):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**README, **PAGES, **named(f"docs/adr/{n:04}-{LETTERS[n - 1]}.md" for n in range(1, 12))})
    said = verdict(world, repo)
    assert said["answer"] == "yes" and any(UNNUMBERED in line for line in said["lines"]), said
    assert [table["storage"]["path"] for table in drafted(world, repo).values()] == ["docs/adr"]


def test_a_recognised_folder_of_another_format_alone_is_no_yes(world):
    # refs: AC-draft-77aa66-5
    repo = clone_of(world, {**README, **{f"docs/adr/{n:04}-{LETTERS[n - 1]}.txt": "Text\n" for n in range(1, 11)}})
    said = verdict(world, repo)
    assert (said["answer"], said["fact"]) == ("no", "format"), said
    assert any(UNNUMBERED.replace("docs/design", "docs/adr") in line for line in said["lines"]), said
    assert drafted(world, repo) == {}
