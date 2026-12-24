"""The no of `tessr init` (ADR-draft-77aa66-1.2.3): one fact, its count and its bar, and two ways open. The trees copy
the shape of real projects, file names only. Each bar is tested just under and just over; where the contract leaves the
exact tenth or the count of repeats open, the trees stand clear of it on both readings."""

from __future__ import annotations

import shutil
import tomllib

import pytest

from support.firstminute import (CONFIG, DOORS_NEXT, NO, NOTHING, README, clone_of, last_next, named, pasted, prose,
                                 session, shown, state, verdict)
from support.terminal import POSIX_ONLY

BASE = {**README, **prose(30)}
"""The criterion's base: a root README and thirty documents with no digit in their names."""
LETTERS = "abcdefghijklmnopqrst"
CR = named(f"cr/CR-{n}-{LETTERS[n - 1]}.md" for n in range(1, 4))
TXT = {f"peps/pep-{n:04}.txt": "A proposal\n" for n in range(1, 21)}
CHAPTERS = named(f"en/0x{n + 15:02x}-V{n}-{LETTERS[n - 1]}.md" for n in range(1, 11))
HASHES = named(f"specs/#{n} - {LETTERS[n - 101].upper()}.md" for n in range(101, 121))
BOOK = named(f"book/{part}/{n:02}-{word}.md" for part in "abc" for n, word in enumerate(("t", "u", "v", "w", "x", "y"), 1))
FACTS = {
    "few": (CR, "3 of 34 have a number in their names (one in ten is needed)."),
    "format": (TXT, "20 numbered files ending in .txt, a format tessr does not read as documents (peps/pep-0001.txt …), "
                    "of 20 numbered (half is too many)."),
    "name": (CHAPTERS, "10 of 10 numbered names have a form tessr cannot read (en/0x10-V1-a.md …; half is too many)."),
    "name-hash": (HASHES, "20 of 20 numbered names have a form tessr cannot read (specs/#101 - A.md …; half is too "
                          "many)."),
    "repeat": (BOOK, "18 numbered documents share 6 numbers, so a number does not name one document (one repeat in ten "
                     "is too many)."),
}


@POSIX_ONLY
@pytest.mark.parametrize("case", FACTS)
def test_a_no_says_one_fact_with_its_count_and_its_bar_and_keeps_two_ways_open(world, case):
    # refs: AC-draft-77aa66-3
    files, words = FACTS[case]
    asked = session(world, clone_of(world, {**BASE, **files}))
    assert asked.first == NO + words, asked.shown()
    assert asked.questions == [NOTHING], asked.shown()
    offer = " ".join(" ".join(asked.answer).split())
    assert "Two parts of tessr work here all the same: adr begin decision records in docs/adr:" in offer, asked.shown()
    assert " links refuse a commit that adds a dead relative link" in offer, asked.shown()
    assert "A link that starts with / is judged as a path of the repository." in offer, asked.shown()
    assert "A file that holds a dead link today is kept as debt: its dead links are counted and never refuse a commit." \
        in offer, asked.shown()
    assert asked.code == 0 and [line for line in asked.after if line] == ["nothing written", DOORS_NEXT], asked.shown()


@pytest.mark.parametrize("case", FACTS)
def test_a_program_reads_the_fact_by_its_word(world, case):
    # refs: AC-draft-77aa66-3
    files, words = FACTS[case]
    said = verdict(world, clone_of(world, {**BASE, **files}))
    assert (said["answer"], said["fact"]) == ("no", case.partition("-")[0]) and said["lines"][0] == NO + words, said


NEAREST = "  nearest: cr, 3 numbered documents: 0 titled with their number, 0 linked by it (3 are needed)"


def test_the_nearest_folder_is_named_with_what_it_lacks_and_none_is_said(world):
    # refs: AC-draft-77aa66-3
    assert NEAREST in verdict(world, clone_of(world, {**BASE, **CR}))["lines"]
    assert "  nearest: none" in verdict(world, clone_of(world, {**BASE, **TXT}, "unread"))["lines"]


def readable(count: int, folder: str = "notes", start: int = 1) -> dict[str, str]:
    """`count` documents of one folder whose names a template reads, each with a number of its own."""
    return named(f"{folder}/{n:04}-{LETTERS[n % 20]}.md" for n in range(start, start + count))


def numbered_in(form: str, count: int) -> dict[str, str]:
    return {form.format(n=n, h=n + 15): "# A page\n" for n in range(1, count + 1)}


BARS = {
    # one in ten is needed, among 40 and 41 documents, then the criterion's own 34 and 35
    "tenth-met": ({**README, **prose(35), **readable(4)}, None),
    "tenth-missed": ({**README, **prose(36), **readable(4)}, "few"),
    "tenth-35": ({**BASE, **CR, **named(["cr/CR-4-d.md"])}, None),
    # half is too many, so the half itself is a no
    "format-half": ({**README, **readable(10), **numbered_in("peps/pep-{n:04}.rst", 10)}, "format"),
    "format-under": ({**README, **readable(11), **numbered_in("peps/pep-{n:04}.rst", 10)}, None),
    "name-half": ({**README, **readable(10), **numbered_in("en/0x{h:02x}-V{n}-Page.md", 10)}, "name"),
    "name-under": ({**README, **readable(11), **numbered_in("en/0x{h:02x}-V{n}-Page.md", 10)}, None),
    # one repeat in ten is too many: 1 pair in 24 is under and 3 pairs in 26 over, whether a pair counts as one or two
    "repeat-under": ({**README, **readable(23), **named(["other/0001-z.md"])}, None),
    "repeat-over": ({**README, **readable(23), **named(["other/0001-z.md", "other/0002-z.md", "other/0003-z.md"])},
                    "repeat"),
}


@pytest.mark.parametrize("bar", BARS)
def test_each_bar_holds_just_under_and_just_over(world, bar):
    # refs: AC-draft-77aa66-3, AC-draft-77aa66-4
    files, fact = BARS[bar]
    said = verdict(world, clone_of(world, files))
    if fact is not None:
        assert (said["answer"], said["fact"]) == ("no", fact), said
    else:
        assert said["answer"] == "choose" and said["fact"] in ("own", "prefix", "folders", "range"), said


def test_the_first_fact_that_holds_is_the_one_printed(world):
    # refs: AC-draft-77aa66-3
    """Two numbered `.rst` files among thirty documents are few before they are a format; ten of them with ten names no
    template reads are a format before they are a name."""
    few = {**BASE, **numbered_in("peps/pep-{n:04}.rst", 2)}
    both = {**README, **numbered_in("peps/pep-{n:04}.rst", 10), **numbered_in("en/0x{h:02x}-V{n}-Page.md", 10)}
    assert verdict(world, clone_of(world, few, "few"))["fact"] == "few"
    assert verdict(world, clone_of(world, both, "both"))["fact"] == "format"


SHAPES = {
    "a-table-of-data": (["README.md", "table.csv", "validate.py", ".github/workflows/stale.yml"], "few",
                        "0 of 1 have a number in their names (one in ten is needed)."),
    "a-role": (["CONTRIBUTING.md", "Changelog.md", "README.md", "molecule/README_Molecule_QuickStart.md",
                "tasks/section_1/cis_1.1.1.x.yml"], "few", "0 of 4 have a number in their names (one in ten is needed)."),
    "dated-minutes": (["README.md", *(f"src/en/admin-meetings/admin-meeting-2024-{m:02}-{d:02}.md"
                                      for m in range(1, 7) for d in (3, 17))], "few",
                      "0 of 13 have a number in their names (one in ten is needed)."),
    "month-minutes": (["README.md", *(f"notes/2021-{m:02}-notes.md" for m in range(1, 13))], "few",
                      "0 of 13 have a number in their names (one in ten is needed)."),
    "proposals-in-rst": (["README.rst", *(f"peps/pep-{n:04}.rst" for n in range(1, 13))], "format",
                         "12 numbered files ending in .rst, a format tessr does not read as documents (peps/pep-0001.rst "
                         "…), of 12 numbered (half is too many)."),
    "a-folder-each-in-asciidoc": (["README.adoc", *(f"jep/{n}/README.adoc" for n in range(1, 10)), "jep/1/workflow.png"],
                                  "format",
                                  "9 numbered files ending in .adoc, a format tessr does not read as documents "
                                  "(jep/1/README.adoc …), of 9 numbered (half is too many)."),
    "chapters": (["README.md", *(f"5.0/en/0x{n + 15:02x}-V{n}-Page.md" for n in range(1, 18))], "name",
                 "17 of 17 numbered names have a form tessr cannot read (5.0/en/0x10-V1-Page.md …; half is too many)."),
    "a-specification-by-issue": (["README.md", "doc/specs/#1142 - Keybinding Arguments.md",
                                  "doc/specs/#1043 - Set the initial position/spec.md",
                                  "doc/specs/#1235 - Azure/spec.md", "doc/specs/#1235 - Azure/images/a1.png"], "name",
                                 "3 of 3 numbered names have a form tessr cannot read (doc/specs/#1043 - Set the initial "
                                 "position/spec.md …; half is too many)."),
    "a-testing-guide": (["README.md", *(f"document/{c:02}-Part_{w}/{n:02}-Test.md"
                                        for c, w in ((5, "Gathering"), (6, "Management"), (7, "Identity"))
                                        for n in range(1, 8))], "repeat",
                        "21 numbered documents share 7 numbers, so a number does not name one document (one repeat in "
                        "ten is too many)."),
}
"""Names of real projects' files, cut to their smallest shape."""


@pytest.mark.parametrize("shape", SHAPES)
def test_the_shape_of_a_real_project_that_tessera_does_not_fit_is_told_no(world, shape):
    # refs: AC-draft-77aa66-3
    paths, fact, words = SHAPES[shape]
    said = verdict(world, clone_of(world, {path: "# A page\n" for path in paths}))
    assert (said["answer"], said["fact"], said["lines"][0]) == ("no", fact, NO + words), said


@POSIX_ONLY
def test_enter_changes_nothing_and_each_command_of_its_next_runs(world):
    # refs: AC-draft-77aa66-3
    repo = clone_of(world, {**BASE, **CR})
    before = state(world, repo)
    asked = session(world, repo)
    assert asked.code == 0 and [line for line in asked.after if line] == ["nothing written", DOORS_NEXT], asked.shown()
    after = state(world, repo)
    assert after == before, f"changed: {[key for key in before if before[key] != after[key]]}"
    clauses = [clause.partition(": ")[2] for clause in last_next("\n".join(asked.after)).split("; ")]
    assert len(clauses) == 3, clauses
    for at, line in enumerate(clauses):
        fresh = world.root / f"fresh-{at}" / "corpus"
        world.git(world.root, "clone", "-q", str(world.root / "corpus.git"), str(fresh))
        pasted(world, fresh, line.replace("<folder>", "cr").replace("<PREFIX>", "CR"))
        assert (fresh / CONFIG).is_file(), f"{line} wrote no configuration"


@POSIX_ONLY
def test_the_answer_adr_writes_what_its_declaration_writes(world):
    # refs: AC-draft-77aa66-3
    repo = clone_of(world, {**BASE, **CR})
    twin = world.root / "twin" / "corpus"
    shutil.copytree(repo, twin, symlinks=True)
    asked = session(world, repo, [("Type adr, links, or a folder", "adr")])
    assert asked.code == 0, asked.shown()
    pasted(world, twin, "mkdir -p docs/adr && tessr setup declare docs/adr")
    assert (repo / CONFIG).read_bytes() == (twin / CONFIG).read_bytes(), (repo / CONFIG).read_text("utf-8")
    assert "[registries.adr]" in (repo / CONFIG).read_text("utf-8")


def test_a_format_of_the_build_is_never_a_fact(world):
    # refs: AC-draft-77aa66-3
    """The formats come from the build: over twenty `.rst` proposals numbered from 1 to 20, a no by format is said
    exactly while a declaration of their folder is refused for its format."""
    repo = clone_of(world, {**README, **numbered_in("peps/pep-{n}.rst", 20)})
    refused = world.tessr(repo, "setup", "declare", "peps", "--prefix", "PEP", "--plan")
    said = verdict(world, repo)
    if "E-DECLARE-FORMAT" in refused.err:
        assert (said["answer"], said["fact"]) == ("no", "format"), said
    else:
        assert refused.code == 0 and said["fact"] != "format", f"{said}\n{shown(refused)}"


@pytest.mark.parametrize("others", [["other/0001-z.md", "other/0002-z.md"], ["other/0001-z.md", "last/0001-z.md"]],
                         ids=["two pairs", "three of one number"])
def test_one_repeat_in_ten_is_a_no_and_one_document_more_is_none(world, others):
    # refs: AC-draft-77aa66-3
    """Exactly one in ten: twenty documents of eighteen numbers, where three documents of one number are two repeats. The
    nineteenth number of the first folder makes two in twenty-one."""
    said = verdict(world, clone_of(world, {**README, **readable(18), **named(others)}, "tenth"))
    assert (said["answer"], said["fact"]) == ("no", "repeat"), said
    assert said["lines"][0].startswith(NO + "20 numbered documents share 18 numbers,"), said
    under = verdict(world, clone_of(world, {**README, **readable(19), **named(others)}, "under"))
    assert under["fact"] != "repeat", under


LINKS_ONLY = "Type links, or a folder to declare; Enter writes nothing [nothing]"
RECORDS = named(["adr/0001-a.md", "adr/0021-b.md", "adr/0102-c.md"])


@POSIX_ONLY
def test_where_records_stand_adr_is_their_folder_and_the_next_number_is_theirs(world):
    # refs: AC-draft-77aa66-3
    """The counterexample of the judge: an empty Registry at `docs/adr`, beside `adr/0001-a.md`, gave number 1 again."""
    repo = clone_of(world, {**BASE, **RECORDS})
    asked = session(world, repo, [("a folder to declare", "adr"), ("prefix", "")])
    assert asked.questions[0] == LINKS_ONLY and asked.code == 0, asked.shown()
    assert "One part of tessr works here all the same:" in asked.answer, asked.shown()
    assert not any(line.strip().startswith("adr ") for line in asked.answer), asked.shown()
    tables = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]
    assert [table["storage"]["path"] for table in tables.values()] == ["adr"], tables
    pasted(world, repo, last_next("\n".join(asked.after)))
    minted = world.tessr(repo, "mint", next(iter(tables)), "Next one")
    assert minted.code == 0 and minted.out.startswith(f"{'ADR'}-{103}\t"), shown(minted)


STANDING = {
    "adr with numbers": (RECORDS, False),
    "decisions without a number": (named(["docs/decisions/a.md", "docs/decisions/b.md"]), False),
    "names that state it": (named(f"notes/ADR-{n}-{LETTERS[n - 1]}.md" for n in range(1, 4)), False),
    "a page named adr": ({"a/adr/index.md": "# Dangerous goods\n"}, True),
}


@pytest.mark.parametrize("tree", STANDING)
def test_adr_is_offered_only_where_no_decision_record_stands(world, tree):
    # refs: AC-draft-77aa66-3
    files, offered = STANDING[tree]
    planned = world.tessr(clone_of(world, {**BASE, **files}), "init", "--plan")
    lines = [line.strip() for line in planned.out.splitlines()]
    assert planned.code == 0 and (NOTHING if offered else LINKS_ONLY) in lines, shown(planned)
    assert any(line.startswith("adr  ") for line in lines) == offered, shown(planned)
    assert ("docs/adr" in last_next(planned.out)) == offered, shown(planned)
    assert any(line.startswith("links ") and "to a .md file, and number nothing." in line for line in lines), shown(planned)


@POSIX_ONLY
def test_a_folder_named_links_is_what_the_word_means(world):
    # refs: AC-draft-77aa66-3
    repo = clone_of(world, {**BASE, "links/a.md": "# A list\n"})
    asked = session(world, repo, [("a folder to declare", "links"), ("prefix", "LNK")])
    assert asked.code == 0 and not any(line.strip().startswith("links ") for line in asked.answer), asked.shown()
    held = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert "links" not in held and [table["storage"]["path"] for table in held["registries"].values()] == ["links"], held


def test_with_both_words_taken_a_folder_alone_is_asked(world):
    # refs: AC-draft-77aa66-3
    planned = world.tessr(clone_of(world, {**BASE, **RECORDS, "links/a.md": "# A list\n"}), "init", "--plan")
    assert any(line.strip().startswith("Type a folder to declare;") for line in planned.out.splitlines()), shown(planned)
    assert "of tessr work" not in planned.out and "tessr init --links" in last_next(planned.out), shown(planned)
