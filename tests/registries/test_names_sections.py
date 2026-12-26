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


@pytest.mark.parametrize("synced", [False, pytest.param(True, marks=pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="the sections of a citation written before the change of names are asked "
    "about in the merge of a main whose sync has recorded and deleted the lines, which ADR-5.2 says still count"))],
    ids=["lines-in-the-tree", "recorded"])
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


def test_edited_in_the_same_squash_each_section_asks_for_its_confirmation(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    names = cited(world, "exchange")
    changed(names, "exchange")
    names.commit("the exchange")
    for name in ("old", "other"):
        names.append(name)
    names.commit("both edited")
    names.land("squash")
    found = names.errors("default")
    assert [error["code"] for error in found] == ["E-CITE-IDENTITY"] * 2, found
    assert {entry for entry in ("DEC-5.1", "DEC-6.1") if any(entry in error["message"] for error in found)} == \
        {"DEC-5.1", "DEC-6.1"}
    names.git("checkout", "-q", "-B", "work")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1", "DEC-6.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("both confirmed")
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


IN_THE_MERGE = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "the merge compares the citation with the document that took its file's name: check says that DEC-5.2 cites a section "
    "of DEC-6's document, and asks about both citations; a rebase and a squash answer right"))


@pytest.mark.parametrize("renamed, how", [
    *((False, how) for how in ("merge", "rebase", "squash")),
    pytest.param(True, "merge", marks=IN_THE_MERGE), (True, "rebase"), (True, "squash")])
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
