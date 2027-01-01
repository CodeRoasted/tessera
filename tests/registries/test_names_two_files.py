"""Two files that can each be the document of one Entry (AC-28, ADR-5.2, *Two files for one Entry*): the one that the tree
binds it to holds a text and a title recorded for no entry, and the other is where the Ledger or a line has it, or keeps
its title. `check` asks, and says what the Entry was. A document that went back and one that stayed leave one shape of tree, so each
answer is followed for the author who means it, to its landing and past `tessr sync`."""

from __future__ import annotations

import json

import pytest

from support.asked import told
from support.exchanged import (ADOPTING, REGISTRIES, SUBJECTS, UNTITLED, Names, at, beside, document, hooked, new_text,
                               own, plan, relink, title_of, unnumbered)
from tessr.foundation.errors import TesseraError

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"

BACK = [("back", "untitled", False), ("back", "untitled", True), ("back", "retitled", False), ("back", "retitled", True),
        ("back", "kept", True)]
"""The document goes back to `old.md`, edited, and a new page is written at `fresh.md`."""
STAYS = [("stays", "untitled", False), ("stays", "untitled", True), ("stays", "retitled", False),
         ("stays", "retitled", True), ("stays", "kept", False)]
"""The document stays at `fresh.md`, edited, and a new page is written at `old.md`."""
MOVES_NOW = [("moves", "kept", False)]
"""With no line, the document is renamed `fresh.md` and edited, and a new page is written at `old.md`."""
TREES = [*BACK, *STAYS, *MOVES_NOW]


def ids(tree: tuple[str, str, bool]) -> str:
    return "-".join([*tree[:2], "recorded" if tree[2] else "unrecorded"])


def moved_on_main(world, title: str, recorded: bool, **options) -> Names:
    """`main` holds DEC-5's document at `fresh.md`, edited with that move, and the line that says so; or `tessr sync` has
    recorded it."""
    first = UNTITLED[5] if title == "untitled" else document(5)
    names = Names(world, texts={"old": first, "other": document(6)}, **options)
    names.renamed([("old", "fresh")])
    names.append("fresh", "\nA line of the move.\n")
    names.git("add", "-A")
    names.run(relink(5, "fresh"))
    names.commit("the move, with its line")
    names.land("squash")
    assert names.errors("default") == [], "the premise: the move landed whole"
    if recorded:
        names.recorded()
    names.git("checkout", "-q", "-B", "work", "main")
    return names


def edited(names: Names, name: str, title: str) -> None:
    names.append(name)
    if title == "retitled":
        names.retitle(name, "Warm store")


def asking(world, tree: tuple[str, str, bool], page_text: str = new_text("Arrivals"), **options) -> tuple[Names, str, str, str]:
    """The tree, staged; the file that no entry holds, the one DEC-5 is bound at, and the one that is its document. DEC-5 is
    bound at its recorded place, where a file stands: at `old.md` until `tessr sync` has recorded the line."""
    act, title, recorded = tree
    if act == "moves":
        names = Names(world, **options)
        names.renamed([("old", "fresh")])
        own_file, page = "fresh", "old"
    else:
        names = moved_on_main(world, title, recorded, **options)
        own_file, page = ("old", "fresh") if act == "back" else ("fresh", "old")
        if act == "back":
            names.renamed([("fresh", "old")])
    edited(names, own_file, title)
    names.write(page, page_text)
    names.git("add", "-A")
    held, asked = ("fresh", "old") if recorded else ("old", "fresh")
    return names, asked, held, own_file


TITLED, BEGAN = f'DEC-5 was "{SUBJECTS[5]}", and ', f'DEC-5 began "{UNTITLED[5].strip()}", and '
"""What the Entry was, by the last text that the Ledger recorded: its title, else its first line."""


def said_of(title: str) -> str:
    return BEGAN if title == "untitled" else TITLED


def message(was: str, held: str, number: int = 5) -> str:
    return (f"the file may be DEC-{number}'s document: {was}its file {at(held)} holds another text; adopting it gives it a "
            "number for good")


def question(names: Names, asked: str, held: str, was: str, tree: str = "staged") -> None:
    """The one finding of `tree`: it names both files, gives both answers, and nothing else speaks of DEC-5."""
    answer = names.answer(tree)
    said = [(error["code"], error["location"], error["next"]) for error in answer["errors"]]
    assert said == [(UNREGISTERED, at(asked), beside(5, held, asked))], said
    assert answer["errors"][0]["message"] == message(was, held)
    told = [name for name, value in answer.items() if name != "errors" and "DEC-5" in json.dumps(value)]
    assert told == [], f"a notice names DEC-5: {[answer[name] for name in told]}"


def adopted(names: Names, name: str, spare: str) -> str:
    """The adoption of `name`; at a name that the Ledger still records for DEC-5, its refusal gives the file another."""
    try:
        names.run(plan(name))
    except TesseraError as refused:
        assert refused.diagnostics[0].code == "E-ADOPT-KNOWN", refused
        assert "if it is another document" in refused.diagnostics[0].next, refused
        names.renamed([(name, spare)])
        names.run(plan(spare))
        return spare
    return name


def answers(names: Names, asked: str, held: str, own_file: str, page: str) -> dict[str, tuple[str, str]]:
    """The answer of the author who means `own_file`, run to a tree with no finding; where each number then is."""
    if own_file == asked:
        if page == "renamed":
            names.renamed([(held, "spare")])
        else:
            names.git("rm", "-q", "-f", at(held))
        names.run(relink(5, asked))
        if page == "renamed":
            [((code, place), line)] = names.lines().items()
            assert (code, place) == (UNREGISTERED, at("spare")) and plan("spare") in line, line
            names.run(plan("spare"))
            page = "spare"
    else:
        page = adopted(names, asked, "spare")
    if [error["code"] for error in names.errors()] == ["E-MOVES-LINE"]:
        names.untyped(5)
    ends = {"DEC-5": (at(own_file), title_of(names.text(own_file))), **own(_6="other")}
    if page != "deleted":
        ends["DEC-7"] = (at(page), title_of(names.text(page)))
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends)
    return ends


@pytest.mark.parametrize("tree", TREES, ids=ids)
def test_two_files_that_can_be_one_entrys_are_both_named_and_each_answer_lands(world, tree):
    # refs: AC-28, ADR-5.2
    names, asked, held, own_file = asking(world, tree)
    was = said_of(tree[1])
    question(names, asked, held, was)
    names.commit("the two files")
    question(names, asked, held, was, "HEAD")
    ends = answers(names, asked, held, own_file, "renamed")
    names.commit("answered")
    names.lands("squash", ends)


@pytest.mark.parametrize("tree", TREES, ids=ids)
def test_landed_with_no_check_sync_records_nothing_of_the_entry_until_the_answer_lands(world, tree):
    # refs: AC-28, ADR-5.2
    names, asked, held, own_file = asking(world, tree)
    was = said_of(tree[1])
    names.commit("the two files")
    names.land("squash")
    question(names, asked, held, was, "default")
    row, lines = names.row(5), names.moves()
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert (names.row(5), names.moves()) == (row, lines), "sync recorded a place of DEC-5, or took its line"
    names.commit("what sync wrote")
    question(names, asked, held, was, "default")
    names.git("checkout", "-q", "-B", "work", "main")
    ends = answers(names, asked, held, own_file, "deleted")
    names.commit("answered")
    names.lands("squash", ends)
    assert names.row(5) != row or at(own_file).endswith(row.split("\t")[2]), "once landed, sync records it"


# -- the title of the new page --------------------------------------------------------------------------------------------

NO_TITLE = "Written today, with no title.\n"


LINED = [tree for tree in TREES if tree[1:] == ("untitled", False)]
"""Neither file has a title: the line holds though a file stands at the recorded place (ADR-5.2)."""


@pytest.mark.parametrize("tree", [tree for tree in TREES if tree not in LINED], ids=ids)
def test_a_new_page_with_no_title_is_asked_about_as_one_with_a_title(world, tree):
    # refs: AC-28, ADR-5.2
    names, asked, held, own_file = asking(world, tree, NO_TITLE)
    question(names, asked, held, said_of(tree[1]))
    ends = answers(names, asked, held, own_file, "renamed")
    names.commit("answered")
    names.lands("squash", ends)


@pytest.mark.parametrize("tree", LINED, ids=ids)
def test_where_neither_file_has_a_title_the_line_holds_and_the_question_stands_at_the_other_one(world, tree):
    # refs: AC-28, ADR-5.2
    names, _, _, own_file = asking(world, tree, NO_TITLE)
    assert names.lines() == {(UNREGISTERED, at("old")): (
        "if it is DEC-5, moved: edit or delete the line of .tessera/moves that says where it is; "
        f"if it is a new document: {plan('old')}")}
    if own_file == "old":
        names.untyped(5)
        assert [(path, plan("fresh") in line) for path, line in told(names.answer())] == [(at("fresh"), True)], \
            "main holds a file at that name, so the page is told and not refused (ADR-8.2)"
        page = adopted(names, "fresh", "spare")
        assert relink(5, "old") in names.lines()[UNBOUND, at("fresh")], names.lines()
        names.run(relink(5, "old"))
    else:
        page = adopted(names, "old", "spare")
    ends = {"DEC-5": (at(own_file), title_of(names.text(own_file))), **own(_6="other"),
            "DEC-7": (at(page), NO_TITLE.strip())}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


SAME = f"# {SUBJECTS[5]}\n\nAnother page, under the title that the document had.\n"


@pytest.mark.parametrize("tree", [("stays", "retitled", True), ("back", "retitled", False)], ids=ids)
def test_a_new_page_under_the_title_the_document_had_is_asked_about_where_no_entry_holds_it(world, tree):
    # refs: AC-28, ADR-5.2
    names, asked, held, own_file = asking(world, tree, SAME)
    assert own_file == held, "the premise: DEC-5 is bound at its document"
    question(names, asked, held, TITLED)
    ends = answers(names, asked, held, own_file, "renamed")
    names.commit("answered")
    names.lands("squash", ends)


@pytest.mark.parametrize("tree", [("back", "retitled", True), ("moves", "kept", False)], ids=ids)
def test_a_new_page_under_the_documents_title_in_the_entrys_own_file_is_taken_for_an_edit_of_it(world, tree):
    # refs: AC-28, ADR-5.2
    """A limit: DEC-5's file has DEC-5's title, so nothing says that it is another document."""
    names, asked, held, own_file = asking(world, tree, SAME)
    assert own_file == asked, "the premise: DEC-5 is bound at the new page"
    assert names.lines() == {(UNREGISTERED, at(asked)): unnumbered(asked)}
    assert names.ends(5) == {"DEC-5": (at(held), SUBJECTS[5])}


# -- what the message says that the Entry was -------------------------------------------------------------------------------

SIXTY = "The porter alone holds the key of the store, from dusk to six"[:60]
FRONT = "---\nowner: the porter\n---\n"
FIRST_TEXTS = {
    "sixty-characters": (f"{SIXTY}\n\nMore of it.\n", f'DEC-5 began "{SIXTY}", and '),
    "sixty-one": (f"{SIXTY}x\n\nMore of it.\n", f'DEC-5 began "{SIXTY}…", and '),
    "front-matter": (f"{FRONT}\nThe porter alone holds the key.\n", 'DEC-5 began "The porter alone holds the key.", and '),
    "front-matter-alone": (FRONT, "DEC-5 was a page with no text, and "),
}


@pytest.mark.parametrize("text, was", FIRST_TEXTS.values(), ids=list(FIRST_TEXTS))
def test_the_message_says_how_a_page_with_no_title_began(world, text, was):
    # refs: AC-28, ADR-5.2
    assert len(SIXTY) == 60
    names = Names(world, texts={"old": text, "other": document(6)})
    names.renamed([("old", "fresh")])
    names.run(relink(5, "fresh"))
    names.commit("the move, with its line")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed([("fresh", "old")])
    names.write("old", "Another first line, of a later day.\n\nAnd more.\n")
    names.write("fresh", new_text("Arrivals"))
    names.git("add", "-A")
    question(names, "fresh", "old", was)


def test_in_a_clone_that_lacks_the_recorded_text_the_message_starts_at_the_file(world):
    # refs: AC-28, ADR-5.2
    """DEC-7 was adopted under a text that no commit ever held."""
    author = Names(world, remote=True)
    author.write("last", "A first line that is written again before any commit.\n")
    author.service.adopt([at("last")], False)
    recorded = author.row(7).split("\t")[3]
    author.write("last", "The harbour gate opens at high water.\n\nWhatever the hour.\n")
    author.commit("adopted, then written again")
    author.land("squash")
    names = author.colleague("reader")
    held = world.git(names.repo, "rev-parse", "--verify", "--quiet", f"{recorded}^{{blob}}", check=False)
    assert len(recorded) == 40 and held == "", "the premise: this clone lacks the recorded text"
    names.renamed([("last", "fresh")])
    names.run(relink(7, "fresh"))
    names.commit("the move, with its line")
    names.land("squash")
    assert names.errors("default") == [], "the premise: the move landed whole"
    names.git("checkout", "-q", "-B", "work", "main")
    names.renamed([("fresh", "last")])
    names.append("last")
    names.write("fresh", new_text("Arrivals"))
    names.git("add", "-A")
    [error] = names.errors()
    assert (error["location"], error["next"]) == (at("fresh"), beside(7, "last", "fresh"))
    assert error["message"] == message("", "last", 7)


# -- the trees beside these -----------------------------------------------------------------------------------------------

def test_beside_an_entry_with_no_file_the_choice_offers_that_entry_too_and_its_finding_names_no_file(world):
    # refs: AC-28, AC-30, ADR-5.2
    """`other.md`, with no title, stands renamed and edited in the place of the new page."""
    names = Names(world, texts={"old": UNTITLED[5], "other": UNTITLED[6]})
    names.renamed([("old", "fresh")])
    names.append("fresh", "\nA line of the move.\n")
    names.git("add", "-A")
    names.run(relink(5, "fresh"))
    names.commit("the move, with its line")
    names.land("squash")
    names.recorded()
    names.renamed([("fresh", "old"), ("other", "fresh")])
    names.append("old")
    names.append("fresh")
    names.git("add", "-A")
    lines = names.lines()
    first, _, last = beside(5, "fresh", "old").partition("; if it is a new document: ")
    assert lines[UNREGISTERED, at("old")] == (
        f"{first}; if it is that entry: {relink(6, 'old')}; if it is a new document: {last}")
    unbound = lines[UNBOUND, at("other")]
    assert "tessr relink DEC-6 <its file>" in unbound and at("old") not in unbound, unbound
    resolved = names.ends(6)["DEC-6"][1]
    assert "tessr relink DEC-6 <its file>" in resolved and at("old") not in resolved, resolved
    assert set(lines) == {(UNREGISTERED, at("old")), (UNBOUND, at("other"))}


@pytest.mark.parametrize("title", ["untitled", "retitled", "kept"])
def test_a_new_page_where_the_document_was_is_adopted_alone_once_main_holds_the_document_where_it_is(world, title):
    # refs: AC-28, ADR-5.2
    """The document stands on `main` where it is recorded, and the branch left it so: nothing is asked."""
    names = moved_on_main(world, title, recorded=True)
    names.holds({"old": new_text("Arrivals")})
    assert names.lines() == {(UNREGISTERED, at("old")): unnumbered("old")}
    names.run(plan("old"))
    ends = {"DEC-5": (at("fresh"), title_of(names.text("fresh"))), **own(_6="other"), "DEC-7": (at("old"), "Arrivals")}
    names.commit("adopted")
    names.lands("squash", ends)


@pytest.mark.parametrize("text, asks", [("", False), ("One line, with no title.\n", True)], ids=["empty", "a-line"])
def test_an_empty_file_where_the_document_was_is_no_question(world, text, asks):
    # refs: AC-28, ADR-5.2
    names = moved_on_main(world, "untitled", recorded=True)
    names.append("fresh")
    names.holds({"old": text})
    assert names.lines() == {(UNREGISTERED, at("old")): beside(5, "fresh", "old") if asks else unnumbered("old")}


# -- what adopts files by itself ---------------------------------------------------------------------------------------

REASON = f"withheld\t{at('old')}\t(it may be DEC-5, whose file {at('fresh')} holds another text)"


def test_the_adoption_of_the_folder_withholds_the_file_it_asks_about(world):
    # refs: AC-28, AC-30
    names, *_ = asking(world, ("stays", "untitled", True))
    told = world.tessr(names.repo, "adopt", "docs/adr", "--plan")
    assert [line for line in told.out.splitlines() if line.startswith("withheld")] == [REASON], told.out + told.err
    answer = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert answer["withheld"] == [{"registry": "adr", "path": at("old"), "text": "DEC-5", "file": at("fresh")}]


@pytest.mark.parametrize("tree", [("back", "untitled", True), ("stays", "retitled", True)], ids=ids)
def test_the_commit_hook_withholds_the_file_it_asks_about(world, tmp_path, tree):
    # refs: AC-28, AC-30
    names, *_ = asking(world, tree, registries=REGISTRIES + ADOPTING)
    assert REASON in hooked(world, names, tmp_path)


# -- a number that another branch gave ------------------------------------------------------------------------------------


@pytest.mark.parametrize("tree", [tree for tree in TREES if tree[1] != "untitled"], ids=ids)
def test_a_page_numbered_by_an_answer_that_has_not_landed_hides_the_question_from_nobody(world, tree):
    # refs: AC-28, ADR-5.2
    names, asked, held, own_file = asking(world, tree)
    names.commit("the two files, with no check")
    names.land("squash")
    question(names, asked, held, said_of(tree[1]), "default")
    names.git("checkout", "-q", "-B", "work", "main")
    page = held if own_file == asked else asked
    names.renamed([(page, "spare")])
    if own_file == asked:
        names.run(relink(5, own_file))
    names.run(plan("spare"))
    names.commit("the page's number, not landed")
    offered = [error["next"] for error in names.errors("default")]
    assert unnumbered(own_file) not in offered, offered


@pytest.mark.parametrize("given", [False, True], ids=["no-other-branch", "given-there-by-another-branch"])
def test_a_new_page_at_the_old_name_leaves_the_document_that_main_moved_its_number(world, given):
    # refs: AC-28, ADR-5.2
    """`main` renamed `old.md` to `fresh.md`, unedited. A branch writes a new page at `old.md`; another one had moved the
    document on, and adopted a page of its own at `fresh.md`."""
    names = Names(world)
    names.on_main(lambda: names.renamed([("old", "fresh")]))
    if given:
        names.git("checkout", "-q", "-b", "another")
        names.renamed([("fresh", "far")])
        names.write("fresh", new_text("Tide table"))
        names.git("add", "-A")
        names.run(relink(5, "far"))
        names.run(plan("fresh"))
        names.commit("the document moved on, and a page at its name")
    names.git("checkout", "-q", "-B", "work", "main")
    names.write("old", new_text("Arrivals"))
    names.git("add", "-A")
    assert names.errors() != [], names.ends(5, 6, *([7] if given else []))


# -- that number, for a third author ----------------------------------------------------------------------------------------

def a_branch_of(names: Names, name: str) -> Names:
    """A colleague's clone, on a branch from `main` with a commit of its own."""
    other = names.colleague(name)
    other.write("docs/apart.md", "# Apart\n")
    other.commit("work beside")
    return other


def settled(names: Names, ends: dict[str, tuple[str, str]]) -> None:
    assert (names.errors(), names.ends(*(int(entry[4:]) for entry in ends))) == ([], ends)
    names.commit("answered")
    names.lands("squash", ends)


@pytest.mark.parametrize("fate", ["landed", "abandoned"])
@pytest.mark.parametrize("tree", [("back", "retitled", True), ("stays", "retitled", True), ("stays", "kept", False),
                                  ("moves", "kept", False)], ids=ids)
def test_a_third_author_is_asked_as_before_whether_the_branch_that_gave_the_number_lands_or_not(world, tree, fate):
    # refs: AC-28, ADR-5.2
    """Where the page takes its number at the very path that `main` holds it at, the adoption itself is the answer."""
    names, asked, held, own_file = asking(world, tree, remote=True)
    names.commit("the two files, with no check")
    names.land("squash")
    names.git("checkout", "-q", "-B", "work", "main")
    third, was = a_branch_of(names, "third"), said_of(tree[1])
    for judged in ("default", "HEAD"):
        question(third, asked, held, was, judged)
    ends = answers(names, asked, held, own_file, "renamed")
    names.commit("answered, not landed")
    assert names.row(7), "the premise: the Ledger holds the number"
    third.fetch()
    left = {(UNREGISTERED, at(asked)): beside(5, held, asked)} if own_file == asked else {}
    assert [third.lines(judged) for judged in ("default", "HEAD")] == [left] * 2
    if fate == "landed":
        names.lands("squash", ends)
        third.fetch()
        third.git("merge", "-q", "--no-edit", third.main)
        assert (third.errors("HEAD"), third.ends(5, 6, 7, tree="HEAD")) == ([], ends)
        return
    names.git("checkout", "-q", "main")
    names.git("branch", "-q", "-D", "work")
    if own_file == asked:
        third.renamed([(held, "aside")])
        third.run(relink(5, asked))
        [((code, place), line)] = third.lines().items()
        assert (code, place) == (UNREGISTERED, at("aside")) and line.endswith(relink(7, "aside")), line
        third.run(relink(7, "aside"))
        ends["DEC-7"] = (at("aside"), "Arrivals")
    settled(third, ends)


@pytest.mark.parametrize("fate", ["landed", "abandoned"])
def test_a_number_given_at_the_documents_name_is_pending_for_a_third_author_until_it_lands(world, fate):
    # refs: AC-28, ADR-5.2
    """`main` renamed `old.md` to `fresh.md`. One author moves it on to `far.md` and numbers a page at `fresh.md`; the third
    writes a page at `old.md`. Abandoned, the Ledger still has that number at `fresh.md`, and DEC-5's landed line stays in the moves file."""
    names = Names(world, remote=True)
    names.on_main(lambda: names.renamed([("old", "fresh")]))
    third = a_branch_of(names, "third")
    third.holds({"old": new_text("Arrivals")})
    left = {(UNREGISTERED, at("fresh")): beside(5, "old", "fresh")}
    assert third.lines() == left, "the premise: what is asked with no such number"
    names.renamed([("fresh", "far")])
    names.write("fresh", new_text("Tide table"))
    names.git("add", "-A")
    names.run(relink(5, "far"))
    names.run(plan("fresh"))
    names.commit("the document moved on, and a page at its name")
    third.fetch()
    assert third.lines() == left
    assert third.ends(7)["DEC-7"][0] == "E-RESOLVE-PENDING"
    third.commit("a page at the old name")
    if fate == "landed":
        ends = {**own(_5="far", _6="other"), "DEC-7": (at("fresh"), "Tide table")}
        names.lands("squash", ends)
        third.fetch()
        third.git("merge", "-q", "--no-edit", third.main)
        assert third.lines("HEAD") == {(UNREGISTERED, at("old")): unnumbered("old")}
        third.run(plan("old"))
        third.git("branch", "-q", "-f", "main", third.main)
        settled(third, {**ends, "DEC-8": (at("old"), "Arrivals")})
        return
    names.git("checkout", "-q", "main")
    names.git("branch", "-q", "-D", "work")
    third.renamed([("old", "aside")])
    third.run(relink(5, "fresh"))
    assert third.lines() == {(UNREGISTERED, at("aside")): unnumbered("aside")}
    third.run(plan("aside"))
    ends = {**own(_5="fresh", _6="other"), "DEC-8": (at("aside"), "Arrivals")}
    assert (third.errors(), third.ends(5, 6, 8)) == ([], ends)
    third.commit("answered")
    third.land("squash")
    for state in ("landed", "after a sync"):
        assert (third.errors("default"), third.ends(5, 6, 8, tree="default")) == ([], ends), state
        third.on_main(lambda: third.service.sync(), "what sync wrote")


@pytest.mark.parametrize("committed", [False, True], ids=["before-its-commit", "committed"])
@pytest.mark.parametrize("act", ["moved", "moved-and-edited", "retitled", "edited"])
def test_a_page_numbered_on_the_branch_and_changed_there_is_never_offered_a_second_number_alone(world, act, committed):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.holds({"page": new_text("Arrivals")})
    names.run(plan("page"))
    if committed:
        names.commit("a page, with its number")
    name = "elsewhere" if act.startswith("moved") else "page"
    if act.startswith("moved"):
        names.renamed([("page", name)])
    if act.endswith("edited"):
        names.append(name)
    if act == "retitled":
        names.retitle(name, "Departures")
    names.git("add", "-A")
    lines = names.lines()
    assert unnumbered(name) not in lines.values(), lines
    if name == "page":
        assert lines == {}
        assert names.ends(7)["DEC-7"][0] == at("page")


def test_a_new_file_at_the_path_of_a_number_that_has_not_landed_reads_as_that_number(world):
    # refs: AC-28, ADR-5.2
    """A limit that ADR-5.2 states: nothing says that the file may be another Entry's. Git's merge conflicts there."""
    names = Names(world)
    names.git("checkout", "-q", "-b", "another")
    names.holds({"page": new_text("Tide table")})
    names.run(plan("page"))
    names.commit("a page, with its number, not landed")
    names.git("checkout", "-q", "work")
    names.holds({"page": new_text("Arrivals")})
    assert (names.errors(), names.ends(5, 6, 7)) == (
        [], {**own(_5="old", _6="other"), "DEC-7": (at("page"), "Arrivals")})
    names.holds({"page": None, "beside": new_text("Arrivals")})
    assert names.lines() == {(UNREGISTERED, at("beside")): unnumbered("beside")}, "the pair: at a path of its own it is new"
    names.holds({"beside": None, "page": new_text("Arrivals")})
    names.commit("another page at that name")
    names.world.git(names.repo, "merge", "-q", "--no-edit", "another", check=False)
    assert names.git("diff", "--name-only", "--diff-filter=U") == at("page")
