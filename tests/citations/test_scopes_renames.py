"""AC-431 (ADR-33.2.6): a foreign rename is refused at the next fetch with its rewrite, in a full check, which `tessr
fix` writes in the citing repository alone, and never in the commit hook for a file the commit does not change.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

import pytest

from support.scopes import CITING, landed, scopes_fixture, spelled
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
    assert spelled("pub::@-3.1") in stale[0]["next"], stale[0]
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
], ids=["moved twice", "another title left the target", "a move recorded twice", "two sections of one title moved at once"])
def test_a_foreign_section_that_moved_again_is_followed_as_far_as_the_same_section_went(world, moves, held, expected):
    # refs: ADR-33.2.6
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections(*held), ".tessera/moves": moves}, "pub: sections move")
    assert rewritten(world, scopes, "@-1.2") == spelled(expected)


@pytest.mark.parametrize("moves, held", [
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tThird\t@-1.4\tThird\n", ((3, "Filler"), (4, "Third"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tDeux\t@-1.5\tDeux\n", ((3, "Filler"), (5, "Deux"))),
    ("section\t@-1.2\tSecond\t@-1.3\tSecond\nsection\t@-1.3\tSecond\t-\t\n", ((3, "Second"),)),
], ids=["another title stands at the target", "renamed with no line, then moved", "dropped, then its title written again"])
def test_a_foreign_section_whose_lines_do_not_prove_where_it_stands_is_refused_and_never_rewritten(world, moves, held):
    # refs: ADR-33.2.6
    """A section renamed with its body kept is followed with no line (rule R3), so the lines can stop before the section does:
    the one now at their last Address may be another, and a rewrite to it would pass."""
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {"docs/adr/@-1.md": sections(*held), ".tessera/moves": moves}, "pub: sections move")
    left = rewritten(world, scopes, "@-1.2")
    found = [error["code"] for error in world.tessr(scopes.priv, "check", "--json").json()["errors"]]
    assert (left, len(found)) == (spelled("@-1.2"), 1), found


def test_a_foreign_section_moved_then_renamed_then_moved_again_is_never_rewritten_to_the_section_in_its_old_place(world):
    # refs: ADR-33.2.6
    """`pub`'s own commands write these three lines: `fix renumber`, `fix confirm`, `fix renumber`. The section
    `@-1.2` stands at `@-1.5`; `@-1.3` is another one. A rewrite to `@-1.3` resolves, so nothing would refuse it."""
    scopes = scopes_fixture(world)
    body = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
    landed(world, scopes.pub, {
        "docs/adr/@-1.md": sections((3, "Filler"), (5, "Queues")),
        ".tessera/moves": f"section\t@-1.2\tSecond\t@-1.3\tRequests\t{body}\n"
                          f"confirm\t@-1.3\tRequests\tMessages\t{body}\n"
                          f"section\t@-1.3\tMessages\t@-1.5\tQueues\t{body}\n"}, "pub: moved, renamed, moved")
    left = rewritten(world, scopes, "@-1.2")
    found = [error["code"] for error in world.tessr(scopes.priv, "check", "--json").json()["errors"]]
    assert left == spelled("@-1.5") or found, f"fix wrote pub::{left}, another section, and check passes it"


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
