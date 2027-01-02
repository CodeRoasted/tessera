"""The newest version of an Entry does not read (ADR-5.2, ADR-40.2.5; AC-draft-495df9-1, AC-654): its text is known by its id and
its title is not, so beside another change `check` asks at the Entry's own place, and the answer is a line."""

from __future__ import annotations

import pytest

from support.asked import question as unnumbered
from support.exchanged import Names, at, document, item_of, new_text, relink
from support.filenames import RENAME, UNBOUND, UNREGISTERED, landed
from support.oddfiles import HEADINGS, PARSER, UNREADABLE, failing_reader


@pytest.fixture
def names(world) -> Names:
    """`main` holds at `old.md` a version titled "Cold room" that a reader fails on; each command is another process's."""
    names = Names(world)
    landed(names, lambda: names.holds({"old": document(5).replace("# Cold store", "# Cold room") + f"\n{UNREADABLE}\n"}))
    failing_reader(world, readers=(PARSER, HEADINGS))
    return names


def told(names: Names) -> dict[tuple[str, str], tuple[str, str]]:
    ran = names.world.tessr(names.repo, "check", "--tree", "staged", "--json").json()
    return {(one["code"], one["location"]): (one["message"], one["next"]) for one in ran["errors"]}


def edited() -> str:
    return document(5).replace("# Cold store", "# Cold room") + "\nMended, and a line more.\n"


QUESTION = (f"if {at('old')} is DEC-5's document: {relink(5, 'old')}; if it is not: tessr relink DEC-5 <its file>")


def asks(names: Names) -> None:
    commit = names.git("rev-parse", "main")[:12]
    message, line = told(names)[UNBOUND, at("old")]
    assert message.endswith(f"the version of DEC-5 at {commit} was not read"), message
    assert line == QUESTION


def test_edited_where_it_stands_alone_nothing_is_asked(names):
    # refs: AC-draft-495df9-1, AC-654
    names.holds({"old": edited()})
    assert told(names) == {}


@pytest.mark.parametrize("at_old", ["a new page", "the old copy"])
def test_moved_and_edited_the_question_is_at_the_entrys_own_place(names, at_old):
    # refs: AC-draft-495df9-1, AC-654
    names.holds({"fresh": edited(), "old": new_text("Arrivals") if at_old == "a new page" else document(5)})
    asks(names)
    ran = names.world.tessr(names.repo, "relink", "DEC-5", at("fresh"))
    assert ran.code == 0, ran.err
    names.git("add", "-A")
    [(key, (_, line))] = told(names).items()
    assert key == (UNREGISTERED, at("old")) and line.startswith("if it is DEC-5: ") and RENAME in line, line


def test_edited_beside_a_new_page_the_line_to_its_own_place_answers_and_sync_deletes_it(names):
    # refs: AC-draft-495df9-1, AC-654
    names.holds({"old": edited(), "fresh": new_text("Arrivals")})
    asks(names)
    ran = names.world.tessr(names.repo, "relink", "DEC-5", at("old"))
    assert ran.code == 0, ran.err
    names.git("add", "-A")
    assert {key: line for key, (_, line) in told(names).items()} == {
        (UNREGISTERED, at("fresh")): unnumbered("adr", at("fresh"), item_of("fresh"))}
    names.holds({"fresh": None})
    names.commit("edited, with its line")
    names.land("squash")
    names.git("checkout", "-q", "main")
    assert names.world.tessr(names.repo, "sync").code == 0
    assert names.moves() == []


def test_a_copy_of_another_document_over_its_place_is_not_offered_to_it(names):
    # refs: AC-draft-495df9-1, AC-draft-495df9-2
    """The record gives the file to DEC-6, so `relink` would refuse DEC-5 there."""
    names.holds({"old": document(6), "fresh": edited()})
    commit = names.git("rev-parse", "main")[:12]
    message, line = told(names)[UNBOUND, at("old")]
    assert message.endswith(f"the version of DEC-5 at {commit} was not read"), message
    assert line == (f"if DEC-5's document is in another file: tessr relink DEC-5 <its file>; if it is in none: put {at('old')} back "
                    f"as {commit} holds it")
    names.git("add", "-A")
    ran = names.world.tessr(names.repo, "relink", "DEC-5", at("fresh"))
    assert ran.code == 0, ran.err
    names.git("add", "-A")
    assert UNBOUND not in {code for code, _ in told(names)}


def test_a_document_put_back_over_the_copy_of_another_ends_the_question(names):
    # refs: AC-draft-495df9-1
    names.holds({"old": document(6), "beside": new_text("Arrivals")})
    commit = names.git("rev-parse", "main")[:12]
    assert told(names)[UNBOUND, at("old")][1].endswith(f"if it is in none: put {at('old')} back as {commit} holds it")
    names.git("checkout", commit, "--", at("old"))
    assert {key for key in told(names)} == {(UNREGISTERED, at("beside"))}


def test_the_judged_trees_own_file_that_fails_is_said_at_it_and_never_passes(world):
    # refs: AC-draft-495df9-1, AC-draft-495df9-2, AC-654
    names = Names(world)
    failing_reader(world, readers=(PARSER, HEADINGS))
    names.holds({"fresh": new_text("Arrivals") + f"\n{UNREADABLE}\n"})
    ran = names.world.tessr(names.repo, "check", "--json")
    assert ran.code == 2
    assert any(one["code"] == "E-ENGINE-INTERNAL" and one["location"].startswith(at("fresh")) for one in ran.json()["errors"])
    refused = names.world.tessr(names.repo, "adopt", at("fresh"))
    assert refused.code == 2, refused.err
    names.holds({"beside": new_text("Departures")})
    done = names.world.tessr(names.repo, "adopt", at("beside"))
    assert done.code == 0, done.err
