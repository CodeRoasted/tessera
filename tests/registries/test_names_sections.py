"""The sections of a document that changed names (AC-28, ADR-6.2): a Citation of a section follows the document its
Entry numbers, through the step where the names changed hands. Read in `HEAD` and in `main`, where the history is."""

from __future__ import annotations

import pytest

from support.exchanged import (ACTS, ENDS, EXCHANGE, REGISTRIES, SECTIONED, SUBJECTS, Names, at, document, new_text,
                               relinks, sectioned)

CITING = "See DEC-5.1 and DEC-6.1.\n"
CITED = {"docs/plan.md": CITING}
OF = {"old": 5, "other": 6, "last": 7}


def cited(world, act: str = "shift", where: str = "main") -> Names:
    texts = {name: sectioned(number) for name, number in OF.items() if act == "turn" or number < 7}
    names = Names(world, texts=texts, registries=SECTIONED, extra=CITED if where == "main" else {})
    if where == "branch":
        names.write("docs/plan.md", CITING)
        names.commit("a line that cites two sections")
    assert names.errors("HEAD") == [], "the premise: both sections are cited"
    return names


def changed(names: Names, act: str) -> None:
    names.renamed(ACTS[act])
    for line in relinks(act):
        names.run(line)


@pytest.mark.parametrize("act, where, how", [
    *((act, "main", how) for act in ("shift", "exchange") for how in ("fast-forward", "merge", "squash")),
    ("turn", "main", "squash"), ("shift", "branch", "merge"), ("exchange", "branch", "fast-forward")])
def test_a_cited_section_follows_its_document_through_a_change_of_names(world, act, where, how):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = cited(world, act, where)
    changed(names, act)
    names.commit("the change of names")
    assert names.errors("HEAD") == []
    assert not [line for line in names.moves() if "confirm" in line]
    names.lands(how, ENDS[act])
    names.on_main(lambda: names.append("docs/plan.md", "\nA later line.\n"))
    assert names.errors("default") == [], "the history read from a later commit"


@pytest.mark.parametrize("synced", [False, True], ids=["lines-in-the-tree", "recorded"])
@pytest.mark.parametrize("act", ["shift", "exchange", "turn"])
def test_a_branch_that_cited_before_the_change_merges_main_and_has_nothing_to_confirm(world, act, synced):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = cited(world, act, "none")
    names.git("checkout", "-q", "-b", "citing")
    names.write("docs/plan.md", CITING)
    names.commit("a line that cites two sections")
    names.git("checkout", "-q", "work")
    changed(names, act)
    names.commit("the change of names")
    names.land("squash")
    if synced:
        names.git("checkout", "-q", "main")
        names.service.sync()
        names.commit("what sync wrote")
    assert names.errors("default") == [], "the premise: main is right"
    names.git("checkout", "-q", "citing")
    names.git("merge", "-q", "--no-edit", "main")
    assert names.errors("HEAD") == []


UNTITLED = {name: sectioned(number).split("\n\n", 1)[1] for name, number in OF.items() if number < 7}
"""The two documents without their first line."""


def squashed(world, titles: str, edited: tuple[str, ...], section: str | None = None) -> Names:
    """An exchange with its lines, then edits of the files `edited` and, with `section`, of that file's section title, all
    landed in one squash upon a `main` that cites a section of each."""
    if titles == "untitled":
        names = Names(world, texts=UNTITLED, registries=SECTIONED, extra=CITED)
    else:
        names = cited(world, "exchange")
    changed(names, "exchange")
    names.commit("the exchange")
    for name in edited:
        names.append(name)
        if titles == "retitled":
            names.retitle(name)
    if section is not None:
        names.write(section, names.text(section).replace("## 1. Rules of", "## 1. Customs of"))
    names.commit("edited")
    names.land("squash")
    return names


@pytest.mark.parametrize("edited", [("old",), ("other",), ("old", "other")], ids=["one", "the-other", "both"])
@pytest.mark.parametrize("titles", ["kept", "retitled", "untitled"])
def test_edited_in_the_same_squash_the_sections_left_alone_ask_nothing(world, titles, edited):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = squashed(world, titles, edited)
    assert names.errors("default") == []
    names.recorded()
    assert names.errors("default") == [], "once recorded"


def test_edited_in_the_same_squash_a_section_under_a_new_title_alone_asks_for_its_confirmation(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """DEC-5's document stands at `other.md`."""
    names = squashed(world, "kept", ("old", "other"), section="other")
    [error] = names.errors("default")
    assert error["code"] == "E-CITE-IDENTITY" and "DEC-5.1" in error["message"], error
    names.git("checkout", "-q", "-B", "work")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("confirmed")
    names.lands("squash", ENDS["exchange"])


def test_the_section_of_a_page_that_no_file_holds_is_never_followed_to_the_text_put_there(world):
    # refs: AC-28, ADR-6.2
    """`old.md`'s text put over `other.md`, whose own is lost: DEC-6 names the other page, and its section says so."""
    names = cited(world)
    names.holds({"other": sectioned(5), "old": new_text("Arrivals") + "\n## 1. Rules of the arrivals\n\nNone yet.\n"})
    names.commit("the act")
    found = names.errors("HEAD")
    assert {error["code"] for error in found} == {"E-CITE-IDENTITY"}, found
    assert any("DEC-6.1" in error["message"] for error in found), found
    assert names.ends(6, tree="HEAD") == {"DEC-6": (at("other"), SUBJECTS[5])}


# -- a number that stays ---------------------------------------------------------------------------------------------

LATER = "Later, see DEC-5.1 and DEC-6.1 again.\n"


def landed_unchecked(world) -> Names:
    """An exchange that landed with no line, then a later commit of `main` that cites both sections again."""
    names = cited(world)
    names.on_main(lambda: names.renamed(EXCHANGE))
    names.on_main(lambda: names.write("docs/later.md", LATER))
    return names


def titled(names: Names) -> None:
    for path in ("old", "other"):
        names.retitle(path)
    names.git("add", "-A")


STAYS = {"DEC-5": (at("old"), f"{SUBJECTS[6]}, as numbered"), "DEC-6": (at("other"), f"{SUBJECTS[5]}, as numbered")}


@pytest.mark.parametrize("how", ["squash", "rebase"])
def test_after_new_titles_the_citations_from_before_the_exchange_alone_ask_for_a_confirmation(world, how):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """Landed by a squash upon a main that held the exchange, or with it, as commits of one rebase."""
    if how == "squash":
        names = landed_unchecked(world)
        titled(names)
        names.commit("new titles")
    else:
        names = cited(world)
        names.renamed(EXCHANGE)
        names.commit("the exchange")
        names.write("docs/later.md", LATER)
        names.commit("a later line that cites both")
        titled(names)
        names.commit("new titles")
    names.land(how)
    found = names.errors("default")
    assert [(error["code"], error["location"].split(":")[0]) for error in found] == \
        [("E-CITE-IDENTITY", "docs/plan.md")] * 2, found
    names.git("checkout", "-q", "-B", "work", "main")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1", "DEC-6.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("both confirmed")
    names.lands("squash", STAYS)


def test_the_two_lines_leave_no_citation_from_before_the_exchange_to_confirm(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = landed_unchecked(world)
    for line in relinks("exchange"):
        names.run(line)
    names.commit("the lines")
    names.land("squash")
    assert [error for error in names.errors("default") if error["location"].startswith("docs/plan.md")] == []


def first_exchange_landed(world) -> Names:
    names = cited(world)
    changed(names, "exchange")
    names.commit("the first exchange")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    assert names.moves() and names.errors("default") == [], "the premise: its lines are in the tree"
    return names


@pytest.mark.parametrize("synced", ["before", "between", "after"])
def test_old_lines_never_move_the_sections_of_a_number_that_stays(world, synced):
    # refs: AC-28, ADR-5.2
    """A first exchange landed with its lines; a second, landed with none, is answered by new titles."""
    names = first_exchange_landed(world)
    if synced == "before":
        names.recorded()
    names.on_main(lambda: names.renamed(EXCHANGE))
    names.on_main(lambda: names.write("docs/later.md", LATER))
    if synced == "between":
        names.on_main(lambda: names.service.sync(), "what sync wrote")
    titled(names)
    names.commit("each number where it stands")
    ends = {"DEC-5": (at("other"), f"{SUBJECTS[6]}, as numbered"), "DEC-6": (at("old"), f"{SUBJECTS[5]}, as numbered")}
    names.land("squash")
    found = names.errors("default")
    assert names.ends(5, 6, tree="default") == ends, found
    assert [(error["code"], error["location"].split(":")[0]) for error in found] == \
        [("E-CITE-IDENTITY", "docs/plan.md")] * 2, found
    names.git("checkout", "-q", "-B", "work", "main")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1", "DEC-6.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("both confirmed")
    names.lands("squash", ends)


@pytest.mark.parametrize("undone", ["by-its-lines", "by-a-deletion"])
def test_an_exchange_undone_leaves_no_citation_to_confirm(world, undone):
    # refs: AC-28, ADR-5.2
    names = first_exchange_landed(world)
    home = {"DEC-5": (at("old"), SUBJECTS[5]), "DEC-6": (at("other"), SUBJECTS[6])}
    if undone == "by-its-lines":
        names.recorded()
        names.renamed(EXCHANGE)
        for entry, (path, _) in home.items():
            names.run(f"tessr relink {entry} {path}")
    else:
        names.renamed(EXCHANGE)
        names.untyped(5, 6)
    names.commit("the exchange undone")
    assert (names.errors("HEAD"), names.ends(5, 6, tree="HEAD")) == ([], home)
    names.lands("squash", home)


# -- cited on a branch, while `main` changes names more than once -----------------------------------------------------------------

LINES = "See DEC-5.1 for the doors.\n\nSee DEC-6.1 for the pairs.\n"


def citing_beside(world, synced: bool) -> Names:
    """`citing` forked from `main` with two citations; then three landings of `main`: the exchange, DEC-6's document moved
    on, and both documents edited. `tessr sync` runs after each, or never."""
    names = cited(world, "exchange", "none")
    names.git("checkout", "-q", "-b", "citing")
    names.write("docs/plan.md", LINES)
    names.commit("two lines that cite")

    def moved_on() -> None:
        names.untyped(6)
        names.renamed([("old", "third")])
        names.run(relinked)

    relinked = f"tessr relink DEC-6 {at('third')}"
    for act in (lambda: changed(names, "exchange"), moved_on,
                lambda: [names.append("third"), names.append("other"), names.git("add", "-A")]):
        names.git("checkout", "-q", "-B", "work", "main")
        act()
        names.commit("an act")
        assert names.errors("HEAD") == [], "the premise: each act is answered"
        names.land("squash")
        if synced:
            names.recorded()
    names.git("checkout", "-q", "citing")
    return names


@pytest.mark.parametrize("synced", [False, True], ids=["never-recorded", "recorded-between"])
@pytest.mark.parametrize("when", ["before-the-merge", "after-it", "never"])
def test_after_three_landings_the_merge_asks_nothing_of_a_citation_edited_or_not(world, when, synced):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = citing_beside(world, synced)

    def edits() -> None:
        names.write("docs/plan.md", LINES.replace("for the doors", "for the doors and the key"))
        names.commit("one of the two lines edited")

    if when == "before-the-merge":
        edits()
    names.git("merge", "-q", "--no-edit", "main")
    if when == "after-it":
        edits()
    assert names.errors("HEAD") == []
    names.git("checkout", "-q", "main")
    names.git("merge", "-q", "--ff-only", "citing")
    assert names.errors("default") == [], "landed"


def test_the_answer_of_a_merge_stays_once_sync_has_moved_the_ledger_under_the_same_commit(world):
    # refs: AC-28, ADR-6.2
    """What `check` kept of the merge's history was read under an older record."""
    names = citing_beside(world, False)
    names.git("merge", "-q", "--no-edit", "main")
    before, tip = names.errors("HEAD"), names.git("rev-parse", "HEAD")
    row = names.row(5)
    names.git("checkout", "-q", "main")
    names.service.sync()
    names.git("checkout", "-q", "-f", "citing")
    assert names.row(5) != row and names.git("rev-parse", "HEAD") == tip, "the premise: the Ledger alone moved"
    assert (before, names.errors("HEAD")) == ([], [])


def test_a_cut_history_gives_no_verdict_on_a_merge_of_changed_names_and_the_whole_one_gives_none_to_confirm(world, tmp_path):
    # refs: AC-28, ADR-6.2
    names = citing_beside(world, True)
    names.git("merge", "-q", "--no-edit", "main")
    cut = tmp_path / "cut"
    world.git(tmp_path, "clone", "-q", "--depth", "2", "--branch", "citing", names.repo.as_uri(), str(cut))
    world.clones.append(cut)
    world.git(cut, "fetch", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    told = world.tessr(cut, "check", "--tree", "HEAD", "--json")
    assert told.code != 0 and {error["code"] for error in told.json()["errors"]} == {"E-CHECK-SHALLOW"}, told.out
    world.git(cut, "fetch", "-q", "--unshallow", "origin", "main:main")
    told = world.tessr(cut, "check", "--tree", "HEAD", "--json")
    assert (told.code, told.json()["errors"]) == (0, []), told.out


# -- then a list that shifts: one answer, whatever git operation brings the citation ------------------------------------------

ITEMS = {5: ["Shut the doors.", "Hand over the key.", "Call the porter."],
         6: ["Work in pairs.", "Rest a day.", "Sign the book."]}
SHAPES = {"headings": SECTIONED, "items": REGISTRIES}


def numbered(number: int, items: list[str], shape: str) -> str:
    """DEC-`number`'s document, whose sections are `items`: numbered headings, or the items of one list."""
    parts = [f"## {place}. {item}\n\nSo it is done: {item.lower()}\n" for place, item in enumerate(items, 1)] \
        if shape == "headings" else ["".join(f"- {item}\n" for item in items)]
    return f"{document(number)}\n" + "\n".join(parts)


def brought(names: Names, how: str) -> list[tuple[str, str, str]]:
    """`citing` brought to where `main` is, and what `check` finds in the citing file: told of the tip that a rebase or a
    squash rewrote, as the hooks tell it."""
    old = names.git("rev-parse", "citing")
    names.git("checkout", "-q", *(("main",) if how == "squash" else ("citing",)))
    if how == "squash":
        names.git("merge", "-q", "--squash", "citing")
        names.commit("the squash")
    else:
        names.git(*{"merge": ("merge", "-q", "--no-edit"), "rebase": ("rebase", "-q")}[how], "main")
    told = [] if how == "merge" else ["--was", old]
    answer = names.world.tessr(names.repo, "check", "--tree", "HEAD", *told, "--json").json()
    return sorted((error["code"], error["expected"], error["found"]) for error in answer["errors"])


@pytest.mark.parametrize("renamed, how", [
    (renamed, how) for renamed in (False, True) for how in ("merge", "rebase", "squash")])
@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("where", ["branch", "main"])
def test_a_list_that_shifts_after_an_exchange_moves_the_citation_from_before_both(world, where, shape, renamed, how):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """DEC-5.2 and DEC-6.1 are cited; `main` exchanges the two files with their lines, then a new item opens DEC-5's list.
    The one finding is the move of DEC-5.2, as with no exchange: DEC-6.1 is where it was, in DEC-6's document."""
    texts = {name: numbered(number, ITEMS[number], shape) for name, number in OF.items() if number in ITEMS}
    names = Names(world, texts=texts, registries=SHAPES[shape])

    def cites() -> None:
        names.write("docs/plan.md", "See DEC-5.2 and DEC-6.1.\n")

    if where == "main":
        names.on_main(cites)
    names.git("checkout", "-q", "-b", "citing")
    names.write("docs/apart.md", "Apart.\n") if where == "main" else cites()
    names.commit("work beside main")
    names.git("checkout", "-q", "main")
    if renamed:
        changed(names, "exchange")
        names.commit("the exchange, with its lines")
    names.write("other" if renamed else "old", numbered(5, ["Knock first.", *ITEMS[5]], shape))
    names.commit("a new first item")
    assert brought(names, how) == [("E-CITE-STALE", "DEC-5.3", "DEC-5.2")]


@pytest.mark.parametrize("renamed", [False, True], ids=["no-exchange", "exchange"])
@pytest.mark.parametrize("shape", SHAPES)
def test_of_two_citations_the_one_written_again_after_the_merge_is_the_authors_and_the_other_is_stale(world, shape, renamed):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = Names(world, texts={name: numbered(number, ITEMS[number], shape) for name, number in OF.items()
                                if number in ITEMS}, registries=SHAPES[shape])
    names.git("checkout", "-q", "-b", "citing")
    names.write("docs/plan.md", "First, see DEC-5.2.\n\nThen, see DEC-5.2 again.\n")
    names.commit("two lines that cite one item")
    names.git("checkout", "-q", "main")
    if renamed:
        changed(names, "exchange")
        names.commit("the exchange, with its lines")
    names.write("other" if renamed else "old", numbered(5, ["Knock first.", *ITEMS[5]], shape))
    names.commit("a new first item")
    names.git("checkout", "-q", "citing")
    names.git("merge", "-q", "--no-edit", "main")
    names.write("docs/plan.md", "First, see DEC-5.3.\n\nThen, see DEC-5.2 again.\n")
    names.commit("one of the two citations written again")
    [error] = names.errors("HEAD")
    assert (error["code"], error["expected"], error["found"], error["location"].split(":")[:2]) == (
        "E-CITE-STALE", "DEC-5.3", "DEC-5.2", ["docs/plan.md", "3"]), error
