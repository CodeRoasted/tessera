"""Where the rule of a rewritten work (AC-640) meets the rule of a pending change (AC-646), both of ADR-6.2: a
row that the merge asks about and the check told the old tip decides, a right row that every later check asks about, and
the steps of one commit that a rewrite brings in two."""

from __future__ import annotations

import json

import pytest

from support.pending import next_of_rows
from support.rewritten import (CONFIGURATION, CITING, DEC_1, NOTES, SHIFTED, UNHOOKED, Desk, desk, listing, moved, right_yet_refused)

LETTERS = ("Alpha.", "Beta.", "Gamma.", "Delta.", "Epsilon.", "Zeta.")


def rows(*numbers: int) -> str:
    return "".join(f"- DEC-1.{number}\n" for number in numbers)


def parted(above: str, below: str) -> str:
    """Two lists of one file, far enough apart for git to merge them with no conflict."""
    return f"# Notes\n\n{above}\n" + "".join(f"Text {place}.\n" for place in range(8)) + f"\n{below}"


def findings(here: Desk, *argv: str) -> list[dict]:
    return here.tessr("check", *argv, "--json").json()["errors"]


# -- where the two may differ ----------------------------------------------------------------------------------------------

def test_a_row_for_one_item_on_each_side_is_repaired_when_told_and_asked_about_in_the_merge(world):
    # refs: AC-640, ADR-6.2, UGD-8.3.2.2.1
    """`main` moves Alpha and holds a row for it, `- DEC-1.2`; the branch adds its own, `- DEC-1.1`."""
    here = desk(world)
    here.land({NOTES: parted("", "")})
    old = here.topic({NOTES: parted("", rows(1))})
    here.land({DEC_1: SHIFTED}, {NOTES: parted(rows(2), "")})
    here.must("branch", "-f", "kept", old)
    here.must(*UNHOOKED, "rebase", "-q", "main")
    rebased, merge = here.at(), here.merged(old)
    assert here.must("diff", "--stat", rebased, merge) == "" and here.read() == parted(rows(2), rows(1))
    line = here.read().split("\n").index("- DEC-1.1") + 1
    told = ("E-CITE-STALE", f"{NOTES}:{line}:3", "DEC-1.2", "DEC-1.1")
    assert here.verdict("--tree", merge) == [told[:2] + ("a line that tells", "DEC-1.1")]
    assert here.told(old) == [told]
    done = here.tessr("fix", "--was", old)
    assert done.code == 0, done.out + done.err
    assert here.read() == parted(rows(2), rows(2))
    here.tessr("fix", "--was", old)
    assert here.read() == parted(rows(2), rows(2)), "a second run changes the file"
    assert here.verdict("--was", old) == []
    here.commit({}, "the repair")
    assert here.told(old) == here.verdict("--tree", "HEAD") == []


@pytest.mark.parametrize("staged", [False, True], ids=["rebased", "squashed"])
def test_the_hooks_give_the_finding_of_a_row_that_the_merge_asks_about(world, staged):
    # refs: AC-640, AC-641, AC-642, ADR-6.2
    here = desk(world)
    here.land({NOTES: parted("", "")})
    old = here.topic({NOTES: parted("", rows(1))})
    here.land({DEC_1: SHIFTED}, {NOTES: parted(rows(2), "")})
    if staged:
        here.must("switch", "-q", "main")
        here.must("merge", "-q", "--squash", "topic")
        printed = here.said("commit", "--no-edit", code=1)
    else:
        printed = here.said("rebase", "main")
    line = here.read().split("\n").index("- DEC-1.1") + 1
    assert printed[0] == moved("squash" if staged else "rebase", old, at=f"{NOTES}:{line}:3"), printed


def folded(here: Desk, count: int) -> str:
    """`git rebase -i main`, whose last `count` commits become one; no hook runs. The new tip."""
    keep = len(here.must("rev-list", "main..topic").split()) - count
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR=f"sed -i.bak -e '/^#/d' -e '/^$/d' -e '{keep + 2},$s/^pick/fixup/'")
    here.must(*UNHOOKED, "rebase", "-q", "-i", "main")
    return here.at()


def test_a_right_row_that_every_later_check_asks_about_is_named_with_its_way_out(world):
    # refs: AC-640, ADR-6.2
    """The branch adds two rows, inserts an item and repairs them, then adds a row for it. The last two folded into one
    commit, the three rows are asked about by every check; told the old tip, `check` knows that they are right."""
    here = desk(world)
    old = here.topic({NOTES: rows(1, 2)}, {DEC_1: SHIFTED, NOTES: rows(2, 3)}, {NOTES: rows(1, 2, 3)})
    assert here.verdict("--tree", "HEAD") == []
    here.land({"other.md": "Not cited.\n"})
    tip = folded(here, 2)
    assert here.must("rev-list", "--count", f"main..{tip}") == "2"
    assert [(error["location"], error["next"]) for error in findings(here, "--tree", "HEAD")] == [
        (f"{NOTES}:{line}:3", next_of_rows(3, committed=True)) for line in (1, 2, 3)]
    assert here.told(old) == []
    assert here.check_lines("--tree", "HEAD", "--was", old) == [word for line, title in ((1, "New."), (2, "Alpha."), (3, "Beta."))
                                                                for word in asked_later(old, line, title)]
    here.commit({NOTES: "".join(f"- DEC-1.{number}, {word}\n" for number, word in ((1, "new"), (2, "first"), (3, "second")))})
    assert here.verdict("--tree", "HEAD") == here.told(old) == []
    here.write({DEC_1: listing("Newer.", "New.", "Alpha.", "Beta.")})
    assert here.tessr("fix").code == 0
    assert here.read() == "- DEC-1.2, new\n- DEC-1.3, first\n- DEC-1.4, second\n"


def test_a_right_row_is_told_so_across_a_commit_that_changes_the_configuration(world):
    # refs: AC-640, ADR-6.2
    """As above, with a commit of the configuration between the first rows and the item: it is a version of the page too."""
    here = desk(world)
    declared = here.read(CONFIGURATION)
    old = here.topic({NOTES: rows(1, 2)}, {CONFIGURATION: declared.replace('"Decisions"', '"Choices"')},
                     {DEC_1: SHIFTED, NOTES: rows(2, 3)}, {NOTES: rows(1, 2, 3)})
    here.land({"other.md": "Not cited.\n"})
    folded(here, 2)
    assert here.must("log", "--format=%H", "main..HEAD", "--", CONFIGURATION) == here.at("HEAD~1")
    assert here.told(old) == []


def asked_later(old: str, line: int, title: str) -> list[str]:
    """The notice of a right line that every later check asks about."""
    return [f'tessr: notice[rewrite]: {NOTES}:{line}:3: DEC-1.{line} still names "{title}", as in {old[:12]}, but every later '
            "check asks about it: nothing in your rewrite tells which section it means",
            right_yet_refused(old, "rewrite")[1]]


def test_a_finding_on_a_row_that_every_check_asks_about_says_how_to_keep_the_row(world):
    # refs: AC-640, ADR-6.2
    """The branch cites Epsilon and Zeta; it inserts an item above them and repairs, then takes Zeta's row out. `main`
    puts Zero above them too. Folded, the row left is asked about; told the old tip, it is Epsilon's. An author who means
    Zero has to write a word, since a line kept as it is would be asked about again."""
    here = desk(world)
    here.land({DEC_1: listing(*LETTERS)})
    old = here.topic({NOTES: rows(5, 6)}, {DEC_1: listing(LETTERS[0], "New.", *LETTERS[1:]), NOTES: rows(6, 7)}, {NOTES: rows(6)})
    here.land({DEC_1: listing(*LETTERS[:4], "Zero.", *LETTERS[4:])})
    folded(here, 2)
    assert here.read(DEC_1) == listing(LETTERS[0], "New.", *LETTERS[1:4], "Zero.", *LETTERS[4:]) and here.read() == rows(6)
    (plain,) = findings(here, "--tree", "HEAD")
    assert (plain["expected"], plain["next"]) == ("a line that tells", next_of_rows(1, committed=True))
    (told,) = findings(here, "--tree", "HEAD", "--was", old)
    assert (told["code"], told["expected"], told["found"]) == ("E-CITE-STALE", "DEC-1.7", "DEC-1.6")
    assert told["next"] == (f'if you meant "Epsilon.": tessr fix --was {old[:12]}; if you meant "Zero.": add to this line a word '
                            "that no such line holds")
    here.write({NOTES: "- DEC-1.6, kept\n"})
    assert here.verdict("--was", old) == here.verdict() == []
    here.write({NOTES: rows(6)})
    here.tessr("fix", "--was", old)
    assert here.read() == rows(7)


# -- where they may not ------------------------------------------------------------------------------------------------------

def test_a_row_left_alone_after_a_repair_is_followed_to_its_own_item(world):
    # refs: AC-640, ADR-6.2
    """The branch cites Alpha and Beta, inserts an item above them with the repair, then takes Beta's row out. Git's blame
    gives the row left to the first commit, where these bytes were Beta's. `main` puts an item above them all: told and
    merged, the row is expected at Alpha's address."""
    here = desk(world)
    here.land({DEC_1: listing(*LETTERS)})
    after = listing(*LETTERS[2:4], "New.", "Alpha.", "Beta.", *LETTERS[4:])
    before = listing(*LETTERS[2:4], "Alpha.", "Beta.", *LETTERS[4:])
    here.land({DEC_1: before})
    old = here.topic({NOTES: rows(3, 4)}, {DEC_1: after, NOTES: rows(4, 5)}, {NOTES: rows(4)})
    assert here.verdict("--tree", "HEAD") == []
    here.land({DEC_1: "# DEC-1 — Rules\n\n- Zero.\n" + before.split("\n\n", 1)[1]})
    merge = here.verdict("--tree", here.merged(old))
    here.must(*UNHOOKED, "rebase", "-q", "main")
    held = here.read(DEC_1).split("\n\n", 1)[1].split("\n")
    right = f"DEC-1.{held.index('- Alpha.') + 1}"
    assert here.told(old) == merge == [("E-CITE-STALE", f"{NOTES}:1:3", right, "DEC-1.4")]
    here.tessr("fix", "--was", old)
    assert here.read() == f"- {right}\n"


def test_a_line_repaired_in_a_squash_is_not_moved_again_by_a_second_fix(world):
    # refs: ADR-6.2, AC-640, AC-642
    """`main` wrote the line for Alpha, at `DEC-1.2`; the branch means Beta, at `DEC-1.1`, and the conflict is answered with
    its line. The branch's tip tells: `tessr fix` writes `DEC-1.2`, right. These are now the bytes of `HEAD`'s line, whose
    Alpha is at `DEC-1.3`: whatever is said of it, a second run changes no file."""
    def text(number: int) -> str:
        return f"Text.\n\nThe rule is DEC-1.{number}.\n"

    here = desk(world)
    here.land({DEC_1: listing("Alpha.", "Beta.", "Gamma."), NOTES: text(2)})
    here.topic({DEC_1: listing("Beta.", "Alpha.", "Gamma."), NOTES: text(1)})
    here.land({NOTES: text(1)}, {DEC_1: listing("New.", "Alpha.", "Beta.", "Gamma."), NOTES: text(2)})
    here.must("switch", "-q", "main")
    assert here.git("merge", "--squash", "topic").returncode == 1, "no conflict"
    here.write({DEC_1: listing("New.", "Beta.", "Alpha.", "Gamma."), NOTES: text(1)})
    here.must("add", "-A")
    assert here.verdict("--tree", "staged") == [("E-CITE-STALE", f"{NOTES}:3:13", "DEC-1.2", "DEC-1.1")]
    here.tessr("fix")
    assert here.read() == text(2)
    here.tessr("fix")
    assert here.read() == text(2), "a second run moves Beta's line to Alpha"


# -- the mark that ends a line -----------------------------------------------------------------------------------------------

def test_the_rule_of_a_rewritten_work_keeps_the_mark_that_ends_a_line(world):
    # refs: ADR-6.2
    """In a JSON list, the row with no comma is no row of the others' shape there. A row added below after the rebase
    gives it one: the two rows that end with a comma are not judged, and the notice counts no other."""
    def data(*numbers: int) -> str:
        return "[\n" + ",\n".join(f'  "DEC-1.{number}"' for number in numbers) + "\n]\n"

    here = desk(world)
    old = here.topic({"rules.json": data(1, 2)})
    json.loads(data(1, 2))
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.told(old) == [("E-CITE-STALE", "rules.json:2:4", "DEC-1.2", "DEC-1.1"),
                              ("E-CITE-STALE", "rules.json:3:4", "DEC-1.3", "DEC-1.2")]
    here.commit({"rules.json": data(1, 2, 3)})
    answer = here.tessr("check", "--tree", "HEAD", "--was", old, "--json").json()
    assert answer["errors"] == []
    assert [(item["path"], item["lines"]) for item in answer["rewritten"]["alike"]] == [("rules.json", [2, 3])]


# -- one commit that a rewrite brings in two -----------------------------------------------------------------------------------

@pytest.mark.parametrize("first, second", [("a.md", "b.md"), ("b.md", "a.md")])
def test_each_line_of_a_commit_split_in_two_is_told_the_step_that_moved_its_own_item(world, first, second):
    # refs: AC-640, ADR-6.2
    """One old commit cites Alpha in two files. The rewrite brings the first file, then an item above Alpha, then the
    second file: between the old commit and the tree, the item moved in that later commit for the one, and in the commit
    that brings the line for the other. Another old tip that holds the same commit is told in between, and changes
    nothing."""
    here = desk(world)
    whole = here.topic({"a.md": CITING, "b.md": CITING})
    other = here.topic({"c.md": "Not cited.\n"}, name="other", start=whole)
    here.topic({first: CITING}, {DEC_1: SHIFTED}, {second: CITING}, name="split", start="main")
    moving = here.at("HEAD~1")

    def told(tip: str) -> dict[str, str]:
        found = findings(here, "--tree", "HEAD", "--was", tip)
        assert {error["expected"] for error in found} == {"DEC-1.2"} and len(found) == 2, found
        return {error["location"].split(":")[0]: error["message"] for error in found}

    said = told(whole)
    assert moving[:12] in said[first] and whole[:12] not in said[first], said
    assert whole[:12] in said[second] and moving[:12] not in said[second], said
    assert told(other) == {path: words.replace(whole[:12], other[:12]) for path, words in said.items()}
    assert told(whole) == said
