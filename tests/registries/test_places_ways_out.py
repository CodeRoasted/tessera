"""Each line that the rule on places prints, run as printed to its landing (ADR-26.2.24.7, ADR-5.2): no number ends on
another document, none is given twice, and the citation that meant the second document follows it. Whatever the exit
code, every end is read as id, place and title, and `n.md` by the title it leads to: a citation left as it was leads to
the other document while every check passes."""

from __future__ import annotations

import re

import pytest

from support.before import package_at, setting_commit
from support.coins import (HERS, HIS, KINDS, MOVES, Clone, Coins, choice, edited_or_new, page, place, refusal, relink,
                           told, two_numbers, way_out)

every_kind = pytest.mark.parametrize("kind", KINDS)


def printed(clone: Clone, tree: str = "HEAD") -> str:
    """The one `next:` that every finding of the tree gives."""
    lines = {error["next"] for error in clone.errors(tree)}
    assert len(lines) == 1, lines
    return lines.pop()


def clean(clone: Clone, tree: str = "HEAD") -> None:
    assert clone.verdict(tree) == ([], [])


def both_landed(clone: Clone) -> None:
    """On `main`: COIN-3 is the first document, COIN-4 the second, whose citation leads to it."""
    clean(clone, "default")
    ends = clone.ends(3, 4, tree="default")
    assert {number: title for number, (_, title) in ends.items()} == {3: "Gamma", 4: "Delta"}
    assert clone.cited("default") == "Delta"
    assert clone.numbers() == [1, 2, 3, 4], "one new number, no more"


def merge_main(clone: Clone) -> None:
    """`main` merged, the rows of both sides kept, each number once."""
    own = {row[0]: row for row in clone.rows()}
    theirs = {row[0]: row for row in clone.rows("origin/main")}
    clone.merge("origin/main", [{**theirs, **own}[number] for number in sorted({**theirs, **own})])


# -- a number of its own, for the second document ------------------------------------------------------------------------

@pytest.mark.parametrize("how", ("merge", "squash"))
@every_kind
def test_a_number_of_its_own_taken_before_the_first_lands(world, kind, how):
    # refs: AC-draft-753603-1
    """In a second commit: the branch's own history held the key, and says nothing of whose it is."""
    a, b = two_numbers(world, kind)
    assert b.own_number(3, "Delta", printed(b)) == 4
    b.save("a number of its own")
    clean(b)
    a.land(how)
    b.fetch()
    clean(b)
    merge_main(b)
    clean(b)
    b.land(how)
    both_landed(b)


@every_kind
def test_a_number_of_its_own_taken_once_the_first_has_landed(world, kind):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    line = printed(b)
    assert line == way_out(kind, 3, "Delta")
    b.own_number(3, "Delta", line)
    b.save("a number of its own")
    clean(b)
    merge_main(b)
    clean(b)
    b.land("squash")
    both_landed(b)


@every_kind
def test_a_number_of_its_own_taken_after_a_merge_that_kept_the_wrong_side(world, kind):
    # refs: AC-draft-753603-1
    """The place is then empty, and the next finding says to restore the document that `main` holds there."""
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.merge("origin/main", "ours")
    b.own_number(3, "Delta", printed(b))
    b.save("a number of its own")
    line = printed(b)
    assert "tessr relink COIN-3 docs/coins/delta.md" not in line and place(kind, 4) not in line, line
    if kind == "file":
        restore = re.search(r"git (checkout origin/main -- \S+?);", line)
        assert restore, line
        b.git(*restore[1].split())
    else:
        assert line.startswith("to restore it, put its row back in docs/coins.md; "), line
        b.holds(sorted([*b.rows(), (3, "Gamma", HERS)]))
    b.save("the first document put back")
    clean(b)
    b.land("squash")
    both_landed(b)


@pytest.mark.parametrize("kind", ("table", "heading"))
def test_the_second_of_two_rows_takes_a_number_of_its_own(world, kind):
    # refs: AC-draft-753603-1, ADR-9.2
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.merge("origin/main", [*b.rows()[:2], (3, "Gamma", HERS), (3, "Delta", HIS)])
    line = next(error["next"] for error in b.errors() if error["code"] == "E-FORM-ROWS")
    assert line == edited_or_new(kind, 3, "Delta")
    b.own_number(3, "Delta", line)
    b.save("a number of its own")
    clean(b)
    b.land("squash")
    both_landed(b)


@every_kind
def test_a_title_of_several_words_is_printed_as_a_shell_reads_it(world, kind):
    # refs: AC-draft-753603-1
    """A quote and a space in the title: the command gives the number to that title, whole."""
    _, b = two_numbers(world, kind)
    name = "Delta's  long $HOME" if kind == "file" else "Delta's long $HOME"
    b.did(3, name, HIS)
    line = printed(b)
    if kind == "file":
        assert line == choice(kind, 3, "Gamma", name)
        return
    b.run(line.rsplit(": ", 1)[1])
    assert [title for number, title, _ in b.rows() if number == 4] == [name]


@every_kind
def test_a_citation_left_as_it_was_leads_to_the_first_document_and_the_line_says_to_change_it(world, kind):
    # refs: AC-draft-753603-1, ADR-5.2
    """A limit that ADR-5.2 states: no input says which document a citation means. So the words are asserted."""
    a, b = two_numbers(world, kind)
    line = printed(b)
    assert "change each citation of COIN-3 that means it" in line
    b.own_number(3, "Delta", line)
    b.write("n.md", "His coin is COIN-3.\n")
    b.save("n.md left as it was")
    a.land()
    b.fetch()
    merge_main(b)
    clean(b)
    assert b.cited() == "Gamma"


# -- the relink line, for an author whose own document it is --------------------------------------------------------------

def retitled(world, kind: str, squash: bool) -> Clone:
    """COIN-3 "Gamma" minted, committed, retitled "Renamed" in a second commit; `squash` leaves one commit."""
    a = Coins(world, kind).a
    a.branch("work")
    a.minted()
    a.did(3, "Renamed", HERS)
    if squash:
        a.squash()
    return a


def line_of(kind: str) -> list[str]:
    return [f"relink\tCOIN-3\t{place(kind, 3)}"]


@pytest.mark.parametrize("how", ("merge", "squash"))
@every_kind
def test_the_relink_answers_the_question_once_and_goes_when_the_document_has_landed(world, kind, how):
    # refs: AC-draft-753603-2
    a = retitled(world, kind, squash=True)
    line = printed(a)
    assert line == choice(kind, 3, "Gamma", "Renamed")
    for _ in range(2):
        a.run(relink(kind, 3))
        assert a.moves() == line_of(kind), "typed again, it adds none"
    a.save("the line")
    answered = ([], [told(kind, 3, "Gamma", "Renamed", "line")[0]])
    assert (a.verdict(), a.ends(3)) == (answered, {3: (place(kind, 3), "Renamed")})
    before = world.git(a.repo.parent / "remote.git", "for-each-ref", "refs/tessera/")
    a.sync()
    assert a.moves() == line_of(kind), "sync keeps it on the branch"
    a.land(how)
    clean(a, "default")
    a.git("checkout", "-q", "main")
    synced = world.tessr(a.repo, "sync")
    assert f"deleted relink line COIN-3 {place(kind, 3)} (recorded)" in synced.out, synced.out + synced.err
    assert a.moves() == []
    a.save("what sync wrote")
    a.push("main")
    assert world.git(a.repo.parent / "remote.git", "for-each-ref", "refs/tessera/") == before
    clean(a, "default")
    assert a.ends(3, tree="default") == {3: (place(kind, 3), "Renamed")}


@every_kind
def test_the_line_run_on_the_notices_word_holds_before_the_squash_and_after_it(world, kind):
    # refs: AC-draft-753603-2
    a = retitled(world, kind, squash=False)
    a.run(relink(kind, 3))
    a.save("the line")
    answered = ([], [told(kind, 3, "Gamma", "Renamed", "line")[0]])
    assert a.verdict() == answered
    a.squash()
    assert a.verdict() == answered


@every_kind
def test_the_validation_of_a_drafting_branch_keeps_the_line(world, kind):
    # refs: AC-draft-753603-2
    a = retitled(world, kind, squash=True)
    a.service.draft_start()
    a.run(relink(kind, 3))
    a.write("docs/coins/extra.md" if kind == "file" else "beside.md", "# Extra\n\nOne more.\n")
    if kind == "file":
        a.adopt("docs/coins/extra.md")
    a.save("drafted")
    a.service.draft_stop()
    assert line_of(kind)[0] in a.moves()
    a.save("validated")
    found, notices = a.verdict()
    assert (found, [item["title"] for item in notices]) == ([], ["Renamed"])


@every_kind
def test_a_line_that_landed_gives_the_number_to_no_second_document(world, kind):
    # refs: AC-draft-753603-2
    """Merged with its own side kept, while the line is still on `main`."""
    a, b = two_numbers(world, kind)
    a.did(3, "Renamed", HERS)
    a.squash()
    a.run(relink(kind, 3))
    a.save("the line")
    a.land("squash")
    b.fetch()
    b.merge("origin/main", "ours")
    assert b.moves() == line_of(kind), "the premise: the line came with the merge"
    assert refusal(kind, 3, "landed", "Renamed", "Delta") in b.found()
    assert b.ends(3)[3][1] == ""


@every_kind
def test_a_line_whose_path_is_the_recorded_place_is_no_moves_line_finding(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    """On the branch, on `main` before `sync`, and beside a document that nobody retitled."""
    a = Coins(world, kind).a
    a.branch("work")
    a.minted()
    a.write(MOVES, line_of(kind)[0] + "\n")
    a.save("the line, of no need")
    clean(a)
    a.land("squash")
    clean(a, "default")


@pytest.mark.reads_repository
def test_a_sync_of_an_older_build_deletes_the_line_and_the_question_comes_back(world):
    # refs: AC-draft-753603-2, ADR-5.2
    """A limit that ADR-5.2 states. The older build is the first of schema 15."""
    a = retitled(world, "table", squash=False)
    a.run(relink("table", 3))
    a.save("the line")
    older = {"PYTHONPATH": str(package_at(setting_commit(15), world.root / "older"))}
    assert world.tessr(a.repo, "sync", env=older).code == 0
    assert a.moves() == []
    a.save("what the older build's sync wrote")
    assert a.found() == []
    a.squash()
    assert a.found() == [refusal("table", 3, "given", "Gamma", "Renamed")]


# -- a relink offered to a document that has the entry's title, and to no other ------------------------------------------------

def titled(text: str) -> str:
    return text.replace("{PREFIX}-{n}.md", "{PREFIX}-{n}-{title}.md")


def lost(world, name: str, text: str) -> tuple[Coins, list[dict]]:
    """In a folder whose names hold the title too, COIN-2's file deleted and `text` written at `name`."""
    coins = Coins(world, "file", at_root="titled", configured=titled, rows=[],
                  files={"docs/coins/COIN-1-alpha.md": page(1, "Alpha", "a"),
                         "docs/coins/COIN-2-beta.md": page(2, "Beta", "The old text.")})
    b = coins.b
    b.branch("work")
    b.git("rm", "-q", "docs/coins/COIN-2-beta.md")
    b.write(f"docs/coins/{name}", text)
    b.save("another file in its place")
    return coins, b.errors()


def test_an_unbound_entry_is_offered_the_file_that_has_its_title(world):
    # refs: ADR-26.2.24.7
    _, errors = lost(world, "COIN-2-beta-two.md", page(2, "Beta", "A text written anew."))
    line = "tessr relink COIN-2 docs/coins/COIN-2-beta-two.md"
    assert all(line in error["next"] for error in errors) and len(errors) == 2, errors


def test_an_unbound_entry_is_offered_no_file_that_has_another_title(world):
    # refs: ADR-26.2.24.7
    """A renumbering by hand: the number is in the name and on the first line of another document."""
    _, errors = lost(world, "COIN-2-delta.md", page(2, "Delta", "A text written anew."))
    by_code = {error["code"]: error["next"] for error in errors}
    assert "tessr relink COIN-2 <its file>" in by_code["E-ENTRY-UNBOUND"]
    assert not [line for line in by_code.values() if "relink COIN-2 docs/coins/COIN-2-delta.md" in line
                and "if it is" not in line], by_code


def test_the_line_of_a_file_that_states_a_landed_number_under_another_title_offers_no_relink(world):
    # refs: ADR-26.2.24.7
    a, b = two_numbers(world, "file")
    b.git("mv", place("file", 3), "docs/coins/delta.md")
    b.save("the second document under a name of its own")
    before = f'if it is COIN-3, "Gamma": tessr relink COIN-3 docs/coins/delta.md; if it is a new document: {way_out("file", 3, "Delta")}'
    stated = {error["location"]: error["next"] for error in b.errors()}
    assert stated["docs/coins/delta.md"] == before
    a.land()
    b.fetch()
    stated = {error["location"]: error["next"] for error in b.errors()}
    assert stated["docs/coins/delta.md"] == way_out("file", 3, "Delta")
    path = "docs/coins/delta.md"
    b.write(path, b.text(path).replace("COIN-3 — ", ""))
    b.write("n.md", "His coin is COIN-4.\n")
    b.run(stated[path].rsplit(": ", 1)[1].replace("<its path>", path))
    b.save("adopted, as the line says")
    clean(b)
    assert (b.ends(4), b.cited()) == ({4: (path, "Delta")}, "Delta")
