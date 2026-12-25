"""AC-431 (ADR-33.2.6): a foreign rename is refused at the next fetch with its rewrite, in a full check, which `tessr
fix` writes in the citing repository alone, and never in the commit hook for a file the commit does not change.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

import os

import pytest

from support.scopes import CITING, ENGINE, landed, scopes_fixture, spelled
from support.view import ok
from support.world import run_bounded, write_lf

MOVED = "section\t@-1.2\tSecond\t@-3.1\tFirst\n"
"""`pub`'s moves file line: its section `@-1.2` became `@-3.1`."""


def renamed(world):
    """The scopes fixture once `pub` retired `@-1` with `@-3` its successor, recording `@-1.2 → @-3.1` in its moves
    file, and `priv` fetched."""
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    minted = ok(world.tessr(scopes.pub, "mint", "adr", "New engine", "--json"), "mint").json()["id"]
    assert minted == spelled("@-3"), minted
    landed(world, scopes.pub, {"docs/adr/@-3.md": "# @-3 — New engine\n\n## 1. First\n\nThe second section, moved.\n",
                               ".tessera/moves": MOVED}, "pub: @-3 takes over @-1")
    ok(world.tessr(scopes.pub, "retire", "--now", spelled("@-1"), "--by", spelled("@-3")), "retire @-1")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch again")
    return scopes


def pub_state(world, scopes) -> tuple[str, str]:
    return (world.git(scopes.pub, "status", "--porcelain"),
            world.git(scopes.pub_remote, "for-each-ref", "--format=%(refname) %(objectname)"))


def test_ac431_check_refuses_the_moved_section_with_its_rewrite_and_fix_writes_it_in_priv_alone(world):
    scopes = renamed(world)
    before = pub_state(world, scopes)
    found = world.tessr(scopes.priv, "check", "--json")
    stale = [error for error in found.json()["errors"] if error["code"] == "E-CITE-STALE"]
    assert [(error["location"], error["found"]) for error in stale] == [
        (f"{CITING}:3:17", spelled("pub::@-1.2"))], found.out
    assert spelled("pub::@-3.1") in stale[0]["expected"] and stale[0]["next"] == "tessr fix", stale[0]
    fixed = world.tessr(scopes.priv, "fix")
    assert f"wrote {CITING}" in fixed.out, fixed.out
    assert spelled("pub::@-3.1,") in (scopes.priv / CITING).read_text("utf-8")
    assert pub_state(world, scopes) == before


def test_ac431_the_hook_passes_a_commit_of_another_file_and_refuses_the_citing_file_unrewritten(world):
    scopes = renamed(world)
    write_lf(scopes.priv / "docs/other.md", "# Other\n")
    world.git(scopes.priv, "add", "docs/other.md")
    world.git(scopes.priv, "commit", "-q", "-m", "an unrelated file")
    text = (scopes.priv / CITING).read_text("utf-8")
    write_lf(scopes.priv / CITING, text + "\nMore words.\n")
    world.git(scopes.priv, "add", CITING)
    refused = run_bounded(["git", "commit", "-q", "-m", "the citing file, unrewritten"], cwd=scopes.priv,
                          env=world.env, capture_output=True, encoding="utf-8")
    assert refused.returncode != 0 and "E-CITE-STALE" in refused.stdout + refused.stderr, refused.stdout


SHIFTED = ("# @-1 — Engine\n\n## 2. Preface\n\nA first word.\n\n## 3. Second\n\nThe second section, reworded.\n\n"
           "## 4. Third\n\nThe third section, reworded.\n")
"""`pub`'s `@-1` once a section went in above the two it held: `2` is new, and each section after it took the next
number."""
SHIFTS = "section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tThird\t@-1.4\tThird\n"


def test_a_foreign_section_that_stands_at_the_tip_is_verified_though_a_section_of_its_number_moved(world):
    # refs: ADR-33.2.4, ADR-33.2.6
    """The foreign Moves file is read only to propose a rewrite for an Address that no longer resolves: `@-1.3` is the
    section `Second` at the tip, whatever stood under that number before, so its Citation is verified and `tessr fix`
    leaves it."""
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {"docs/adr/@-1.md": SHIFTED, ".tessera/moves": SHIFTS}, "pub: a section goes in first")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    text = spelled("# Notes\n\nSee pub::@-1.3.\n")
    write_lf(scopes.priv / CITING, text)
    found = world.tessr(scopes.priv, "check", "--json")
    fixed = world.tessr(scopes.priv, "fix")
    assert (scopes.priv / CITING).read_text("utf-8") == text, f"fix rewrote a citation that resolves:\n{fixed.out}"
    assert found.json()["errors"] == [], found.out


BODY = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
"""The body hash of no section of these fixtures."""


def sections(*held: tuple[int, str]) -> str:
    return "# @-1 — Engine\n" + "".join(f"\n## {number}. {title}\n\nThe words under {title}.\n"
                                        for number, title in held)


def rewritten(world, scopes, cited: str) -> str:
    """The Address `tessr fix` leaves in `priv` where it cited `pub::<cited>`, once it has fetched `pub`."""
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    write_lf(scopes.priv / CITING, spelled(f"# Notes\n\nSee pub::{cited}.\n"))
    world.tessr(scopes.priv, "fix")
    return (scopes.priv / CITING).read_text("utf-8").split("pub::")[1].rstrip(".\n")


@pytest.mark.parametrize("moves, held, expected", [
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tSecond\t@-1.5\tSecond\n",
     ((3, "Filler"), (5, "Second")), "@-1.5"),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tThird\t@-1.4\tThird\n",
     ((3, "Second"), (4, "Third")), "@-1.3"),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\n" * 2, ((3, "Second"),), "@-1.3"),
    ("section\t@-1.2\tExample\t@-1.3\tExample\nsection\t@-1.3\tExample\t@-1.4\tExample\n",
     ((3, "Example"), (4, "Example")), "@-1.3"),
    (f"confirm\t@-1.2\tSecond\tTwo\t{BODY}\nsection\t@-1.2\tTwo\t@-1.5\tTwo\t{BODY}\n", ((5, "Two"),), "@-1.5"),
    (f"section\t@-1.2\tSecond\t@-1.3\tSecond\t{BODY[::-1]}\nsection\t@-1.3\tSecond\t@-1.2\tSecond\t{BODY}\n"
     f"section\t@-1.2\tSecond\t@-1.5\tSecond\t{BODY}\n", ((5, "Second"),), "@-1.5"),
    ("section\t@-1.2\tSecond\t@-1\t\n", ((3, "Filler"),), "@-1"),
], ids=["moved twice", "another title left the target", "a move recorded twice", "two sections of one title moved at once",
        "renamed, then moved", "there and back and away", "merged into its Entry"])
def test_a_foreign_section_that_moved_again_is_followed_as_far_as_the_same_section_went(world, moves, held, expected):
    # refs: ADR-33.2.6
    scopes = scopes_fixture(world)
    if "Example" in moves:  # both stood in `pub` before they moved: the first is its `@-1.2` renamed with its body kept
        landed(world, scopes.pub, {"docs/adr/@-1.md": ENGINE.replace("## 2. Second", "## 2. Example")
                                   + "\n## 3. Example\n\nThe words under Example.\n"}, "pub: two sections of one title")
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections(*held), ".tessera/moves": moves}, "pub: sections move")
    assert rewritten(world, scopes, "@-1.2") == spelled(expected)


@pytest.mark.parametrize("moves, held", [
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tThird\t@-1.4\tThird\n", ((3, "Filler"), (4, "Third"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tDeux\t@-1.5\tDeux\n", ((3, "Filler"), (5, "Deux"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tSecond\t-\t\n", ((3, "Second"),)),
    (f"section\t@-1.2\tSecond\t@-1.3\tSecond\t{BODY}\nsection\t@-1.3\tSecond\t@-1.4\tSecond\t{BODY}\n",
     ((3, "Second"), (4, "Second"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.2\tOther\t@-1.9\tOther\n", ((3, "Second"), (9, "Other"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.7\tOther\t@-1.2\tOther\n", ((3, "Second"),)),
], ids=["another title stands at the target", "renamed with no line, then moved", "dropped, then its title written again",
        "moved on, then its title written again", "two sections left the Address", "another came to the Address and went"])
def test_a_foreign_section_whose_lines_do_not_prove_where_it_stands_is_refused_and_never_rewritten(world, moves, held):
    # refs: ADR-33.2.6
    """A section renamed with its body kept is followed with no line (rule R3), so the lines can stop before the section does:
    the one now at their last Address may be another, and a rewrite to it would pass."""
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections(*held), ".tessera/moves": moves}, "pub: sections move")
    left = rewritten(world, scopes, "@-1.2")
    found = [error["code"] for error in world.tessr(scopes.priv, "check", "--json").json()["errors"]]
    assert (left, len(found)) == (spelled("@-1.2"), 1), found


def test_a_foreign_section_moved_then_renamed_then_moved_again_is_rewritten_to_where_it_stands(world):
    # refs: ADR-33.2.6
    """`pub`'s own commands write these three lines: `fix renumber`, `fix confirm`, `fix renumber`. The section
    `@-1.2` stands at `@-1.5`; `@-1.3` is another one. A rewrite to `@-1.3` resolves, so nothing would refuse it."""
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {
        "docs/adr/@-1.md": sections((3, "Filler"), (5, "Queues")),
        ".tessera/moves": f"section\t@-1.2\tSecond\t@-1.3\tRequests\t{BODY}\n"
                          f"confirm\t@-1.3\tRequests\tMessages\t{BODY}\n"
                          f"section\t@-1.3\tMessages\t@-1.5\tQueues\t{BODY}\n"}, "pub: moved, renamed, moved")
    assert rewritten(world, scopes, "@-1.2") == spelled("@-1.5")


@pytest.mark.parametrize("retitled, line, cited", [
    ("A new title", "section\t@-1.2\tSecond\t@-3.1\tFirst\n", "@-1.2"),
    ("Second", "section\t@-1.2\tSecond\t@-1.4\tSecond\n", "@-1.2"),
], ids=["another title stands there", "the line stays in its Entry"])
def test_a_retired_foreign_entry_s_section_is_read_as_moved_only_as_its_line_gives_it_to_another_entry(
        world, retitled, line, cited):
    # refs: ADR-33.2.4, ADR-33.2.6
    """AC-431's two tests are the control: there the title is the line's and the target another Entry's."""
    scopes = renamed(world)
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections((2, retitled), (4, "Fourth")), ".tessera/moves": line},
           "pub: the retired Entry's section")
    assert rewritten(world, scopes, cited) == spelled(cited)


@pytest.mark.parametrize("moves, held", [
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.2\tSecond\t@-1.4\tSecond\n",
     ((3, "Second"), (4, "Second"))),
    (MOVED, ((2, "Preface"), (3, "One"), (3, "Two"))),
], ids=["one section given two places", "a form error in the document"])
def test_a_tip_the_foreign_repository_s_own_hook_refuses_gives_no_rewrite(world, moves, held):
    # refs: ADR-33.2.4, ADR-33.2.6
    """A merge made where no hook runs lands such a tip: two lines that clash, or a section number written twice."""
    scopes = renamed(world)
    world.git(scopes.pub, "config", "core.hooksPath", os.devnull)
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections(*held), ".tessera/moves": moves}, "pub: refused by its hook")
    assert rewritten(world, scopes, "@-1.2") == spelled("@-1.2")
    assert world.tessr(scopes.priv, "check", "--json").json()["errors"], "the citation is refused"


def test_a_foreign_section_given_away_by_two_retired_entries_in_turn_is_rewritten_once_to_the_last(world):
    # refs: ADR-33.2.6
    scopes = scopes_fixture(world)
    ids = [ok(world.tessr(scopes.pub, "mint", "adr", title, "--json"), "mint").json()["id"] for title in ("Three", "Four")]
    assert ids == [spelled("@-3"), spelled("@-4")]
    landed(world, scopes.pub, {"docs/adr/@-3.md": "# @-3 — Three\n\n## 1. First\n\nText.\n",
                               "docs/adr/@-4.md": "# @-4 — Four\n\n## 1. First\n\nText.\n", ".tessera/moves":
                               "section\t@-1.2\tSecond\t@-3.1\tFirst\nsection\t@-3.1\tFirst\t@-4.1\tFirst\n"}, "pub: two moves")
    for entry, successor in ((1, 3), (3, 4)):
        ok(world.tessr(scopes.pub, "retire", "--now", spelled(f"@-{entry}"), "--by", spelled(f"@-{successor}")), "retire")
    assert rewritten(world, scopes, "@-1.2") == spelled("@-4.1")


def test_a_foreign_section_of_a_retired_entry_that_left_and_came_back_is_verified(world):
    # refs: ADR-33.2.4
    scopes = renamed(world)
    landed(world, scopes.pub, {"docs/adr/@-3.md": "# @-3 — New engine\n\n## 1. Guest\n\nText.\n",
                               ".tessera/moves": "section\t@-1.2\tSecond\t@-3.1\tFirst\n"
                                                 "section\t@-3.1\tFirst\t@-1.2\tSecond\n"}, "pub: back again")
    assert rewritten(world, scopes, "@-1.2") == spelled("@-1.2")
    assert world.tessr(scopes.priv, "check", "--json").json()["errors"] == []


def test_a_foreign_section_moved_to_a_draft_is_rewritten_to_the_number_the_draft_was_granted(world):
    # refs: ADR-6.2, ADR-33.2.6
    scopes = scopes_fixture(world)
    world.git(scopes.pub, "config", "core.hooksPath", os.devnull)
    drafted = ok(world.tessr(scopes.pub, "mint", "adr", "Three", "--provisional", "--json"), "mint").json()["id"]
    landed(world, scopes.pub, {f"docs/adr/{drafted}.md": f"# {drafted} — Three\n\n## 1. First\n\nText.\n",
                               "docs/adr/@-1.md": sections((3, "Filler")),
                               ".tessera/moves": f"section\t@-1.2\tSecond\t{drafted}.1\tFirst\n"}, "pub: to a draft")
    ok(world.tessr(scopes.pub, "sync"), "sync")
    landed(world, scopes.pub, {}, "pub: granted")
    assert rewritten(world, scopes, "@-1.2") == spelled("@-3.1")
