"""What proves the rewrite of a foreign section (ADR-33.2.6.1): that its Scope's history holds one section at the cited
Address, step by step, in every version a commit of the tip's history held.

Each case is a history of `pub` that `priv` fetched once it cited `pub::@-1.2` (`support.foreign_history.followed`), and
each asserts its premise: `tessr check` offers the rewrite, so what `tessr fix` leaves it leaves for the history alone.
`judged` compares `tessr fix --plan` with what `tessr fix` then writes. Tokens are spelled with `@` for the fixture's
prefix (`support.scopes.spelled`)."""

from __future__ import annotations

import random

import pytest

from support import foreign_history as fh, foreign_rule as rule
from support.foreign_history import (BESIDE, ENGINE_FILE, FIRST, REPLACED, SECOND, Section, Step, book,
                                     configures, confirms, document, followed, goes, land, merges, moved, replaces,
                                     restores, row, synced)
from support.ledgerstates import set_ref
from support.scopes import NUMBERED, Scopes, configured, spelled
from support.stale import ALLOC, applied, cloned
from support.view import ok


def judged(world, scopes: Scopes, why: str | None, cites: str = "@-1.2", offered: str = "@-1.3") -> None:
    """`check` offers `pub::<offered>`; `fix` writes it where `why` is None, and else leaves the Citation, `why` being
    the reason it gives; and `fix --plan` planned what `fix` did."""
    cites, offered, before = spelled(cites), spelled(offered), fh.notes_of(scopes)
    (stale,) = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    assert stale["code"] == "E-CITE-STALE" and stale["next"].endswith("tessr fix"), stale
    assert (stale["found"], stale["expected"].split(",")[0]) == (f"pub::{cites}", f"pub::{offered}"), stale
    plan = world.tessr(scopes.priv, "fix", "--plan", "--json").json()["fix_plan"]
    assert fh.notes_of(scopes) == before, "tessr fix --plan wrote the file"
    fixed = world.tessr(scopes.priv, "fix")
    if why is None:
        fh.written(fixed, scopes, before.replace(cites, offered))
        ok(world.tessr(scopes.priv, "check"), "check of the rewrite")
    else:
        assert fh.notes_of(scopes) == before, f"tessr fix wrote pub::{offered}, though {spelled(why)}"
        fh.unproved(fixed, 1)
        assert f"from {cites} to {offered}, and {spelled(why)}, in scope pub at " in fixed.err, fixed.err
    assert [rewrite["planned"] for rewrite in plan["rewrites"]] == [why is None], f"the plan disagrees: {plan}"


def several(*titles: str, at: str = "@-1.2") -> str:
    return f"more than one section stood at {at} (" + ", ".join(f'"{title}"' for title in titles) + ")"


EDITED = SECOND._replace(words="The second section, edited.")
DEUX = SECOND._replace(title="Deux")
TROIS = SECOND._replace(title="Trois")
OTHER = DEUX._replace(words=EDITED.words)
"""`Second` with another title and another body."""
ANEW = SECOND._replace(words="A second section of the same title.")
"""Another section titled `Second`."""
LOWER = SECOND._replace(title="a second title")
EMPTY = SECOND._replace(words="")
TWICE = (Section(3, "One"), Section(3, "Two"))
"""A form error: one section number written twice, beside the section of the case."""
FOURTH, FIFTH = Section(4, "Fourth"), Section(5, "Fifth")
GONE = Step([SECOND._replace(number=3)])
LINKED = Section(2, "[Second](b.md)", EDITED.words)
"""`Second` edited, its title a link."""


# -- one section, step by step -------------------------------------------------------------------------------------

ONE = {
    "moved with its line": [moved(SECOND)],
    "its body edited, then moved": [Step([EDITED]), moved(EDITED)],
    "its body edited and put back, then moved": [Step([EDITED]), Step([SECOND]), moved(SECOND)],
    "renamed with its body kept, then moved": [Step([DEUX]), moved(DEUX)],
    "renamed and edited with its confirm line, then moved": [Step([OTHER], [confirms(SECOND, "Deux")]), moved(OTHER)],
    "renamed with its confirm line and moved in one commit": [
        Step(moved(DEUX).held, [confirms(SECOND, "Deux"), goes(DEUX, 3)])],
    "renamed by two confirm lines and moved in one commit": [
        Step(moved(TROIS).held, [confirms(SECOND, "Deux"), confirms(DEUX, "Trois"), goes(TROIS, 3)])],
    "another section written beside it, then moved": [Step([SECOND, FOURTH]), moved(SECOND, beside=[FOURTH])],
    "its line landed before it left": [Step([SECOND, SECOND._replace(number=3)], [goes(SECOND, 3)]), GONE],
    "edited beside another of its title, then moved": [
        Step([SECOND, ANEW._replace(number=4)]), Step([EDITED, ANEW._replace(number=4)]),
        moved(EDITED, beside=[ANEW._replace(number=4)])],
    "renamed beside another that holds its body, then moved": [
        Step([SECOND, LOWER._replace(number=4)]), Step([DEUX, LOWER._replace(number=4)]),
        moved(DEUX, beside=[LOWER._replace(number=4)])],
    "edited as its new text is copied beside it, then moved": [
        Step([EDITED, EDITED._replace(number=4)]), moved(EDITED, beside=[EDITED._replace(number=4)])],
    "beside a copy of it while another section is written, then moved": [
        Step([SECOND, SECOND._replace(number=4)]), Step([SECOND, SECOND._replace(number=4), FIFTH]),
        moved(SECOND, beside=[SECOND._replace(number=4), FIFTH])],
    "gone, then its document as it was, then moved": [Step([FOURTH]), Step([SECOND]), moved(SECOND)],
    "beside a form error of its document, then moved": [Step([SECOND, *TWICE]), Step([SECOND]), moved(SECOND)],
    "two versions joined by a third that comes later": [Step([OTHER]), Step([EDITED]), Step([SECOND]), moved(SECOND)],
    "two versions joined by a third on a branch": [
        merges([Step([OTHER])], [Step([EDITED])], Step([OTHER])), moved(OTHER)],
    "edited as the link its title holds goes elsewhere, then moved": [
        Step([LINKED._replace(title="[Second](a.md)", words=SECOND.words)]), Step([LINKED]), moved(LINKED)],
}


@pytest.mark.parametrize("steps", ONE.values(), ids=ONE)
def test_a_section_that_its_history_shows_to_be_one_has_its_rewrite_written(world, steps):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    judged(world, followed(world, steps), None)


GRANTED = Section(2, "After @-3", EDITED.words)


def drafted(world, pub) -> None:
    """On a branch: the section titled with the Provisional id of an Entry drafted there, then the draft validated, which
    writes the final id in that title, and the body edited in the same commit."""
    ok(world.tessr(pub, "draft", "start"), "draft start")
    minted = ok(world.tessr(pub, "mint", "adr", "Beside", "--json"), "mint").json()
    assert minted["provisional"], minted
    land(world, pub, Step([SECOND._replace(title=f"After {minted['id']}")]), "pub: a title cites the draft")
    world.git(pub, "push", "-q", "origin", "side")
    ok(world.tessr(pub, "draft", "stop"), "draft stop")
    assert (pub / spelled(ENGINE_FILE)).read_text("utf-8") == spelled(document(GRANTED._replace(words=SECOND.words)))
    land(world, pub, Step([GRANTED]), "pub: the draft validated")


def test_a_title_that_wrote_a_provisional_id_is_the_one_that_writes_its_final_id(world):
    # refs: ADR-33.2.6.1, ADR-6.2
    judged(world, followed(world, [merges([], [drafted], Step([GRANTED])), moved(GRANTED)]), None)


SEVERAL = {
    "deleted with no line, then another written there": (REPLACED, ("First", "Second")),
    "replaced with no line": ([Step([FIRST]), moved(FIRST)], ("First", "Second")),
    "moved, then another written there and deleted with no line": (
        [moved(SECOND), Step([*GONE.held, Section(2, "Third")]), GONE], ("Second", "Third")),
    "renamed and edited with no confirm line": ([Step([OTHER]), moved(OTHER)], ("Deux", "Second")),
    "renamed and edited with a confirm line of another body": (
        [Step([OTHER], [confirms(ANEW, "Deux")]), moved(OTHER)], ("Deux", "Second")),
    "renamed and edited, then its title over a third body": (
        [Step([OTHER]), Step([ANEW]), moved(ANEW)], ("Deux", "Second")),
    "renamed over an empty body": (
        [Step([EMPTY]), Step([EMPTY._replace(title="Deux")]), moved(EMPTY._replace(title="Deux"), body=False)],
        ("Deux", "Second")),
    "moved as another took its place under its title": (
        [moved(SECOND, beside=[ANEW]), GONE], ("Second",)),
    "moved as another took its place over its body": (
        [moved(SECOND, beside=[LOWER]), GONE], ("Second", "a second title")),
    "moved by a branch as it stood before an edit": (
        [merges([Step([EDITED])], [moved(SECOND)], Step([EDITED._replace(number=3)], [goes(SECOND, 3)]))],
        ("Second",)),
    "deleted as another takes its number, with a confirm line": (
        [Step([SECOND, OTHER._replace(number=3)]), Step([OTHER], [confirms(SECOND, "Deux")]), moved(OTHER)],
        ("Deux", "Second")),
    "gone, then written again in another document": (
        [Step([FOURTH]), Step([SECOND, FOURTH]), moved(SECOND, beside=[FOURTH])], ("Second",)),
    "another in a commit of a merged branch": (
        [merges([], [Step([FIRST])], Step([SECOND])), moved(SECOND)], ("First", "Second")),
    "another in a commit of the Default branch, the merged one keeping it": (
        [merges([Step([FIRST])], [Step([SECOND, FOURTH])], Step([SECOND, FOURTH])), moved(SECOND, beside=[FOURTH])],
        ("First", "Second")),
    "two in one version": ([Step([SECOND, Section(2, "Third")]), Step([SECOND]), moved(SECOND)], ("Second", "Third")),
    "two of one title and one body in one version": (
        [Step([SECOND, SECOND]), Step([SECOND]), moved(SECOND)], ("Second",)),
    "another beside a form error of its document": (
        [Step([FIRST, *TWICE]), Step([SECOND]), moved(SECOND)], ("First", "Second")),
    "another in a version whose heading states another id": (
        [Step(files={ENGINE_FILE: document(FIRST, entry="@-7 — Engine")}), Step([SECOND]), moved(SECOND)],
        ("First", "Second")),
    "taken from a nested section": (
        [Step([SECOND, Section(4, "Top", f"Some words.\n\n### 4.1. Second\n\n{ANEW.words}")]), Step([ANEW]), moved(ANEW)],
        ("Second",)),
}


@pytest.mark.parametrize("steps, titles", SEVERAL.values(), ids=SEVERAL)
def test_an_address_where_more_than_one_section_stood_is_left_as_written(world, steps, titles):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1, ADR-33.2.6.3
    judged(world, followed(world, steps), several(*titles))


TAKEN = {"deleted": ((), ()), "given the other's number": ((), (SECOND._replace(number=3),)),
         "deleted, the other's number given twice": ((Section(3, "Other"),), ())}
"""What stands beside the two sections before the second takes the number of the first, and beside it after."""


@pytest.mark.parametrize("before, after", TAKEN.values(), ids=TAKEN)
@pytest.mark.parametrize("taker, titles", [(ANEW, ("Second",)), (LOWER, ("Second", "a second title"))],
                         ids=["one title, two bodies", "two titles, one body"])
def test_more_than_one_section_stood_where_the_next_one_took_its_number_with_no_line(
        world, taker, titles, before, after):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    judged(world, followed(world, [Step([SECOND, taker._replace(number=3), *before]), Step([taker, *after]),
                                   moved(taker, to=4, beside=after)]), several(*titles), offered="@-1.4")


GHOST = Section(2, "Ghost")
UNNAMED = "no line of it names the section that stood at @-1.2"
WHICH = 'its line does not say which "Second" left @-1.2'
UNTOLD = {
    "its line names a title that never stood there": (
        [Step(GONE.held, [goes(GHOST, 3, title="Second")])], UNNAMED),
    "its confirm lines start at a title that never stood there": (
        [Step(GONE.held, [confirms(Section(2, "Phantom"), "Ghost"), goes(GHOST, 3, title="Second")])], UNNAMED),
    "edited, then moved by a line with no body": ([Step([EDITED]), moved(EDITED, body=False)], WHICH),
    "moved by a line with no body as another took its place under its title": (
        [moved(SECOND, beside=[ANEW], body=False), GONE], WHICH),
}


@pytest.mark.parametrize("steps, why", UNTOLD.values(), ids=UNTOLD)
def test_a_line_that_does_not_tell_which_section_left_has_its_citation_left_as_written(world, steps, why):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1, ADR-33.2.6.3
    judged(world, followed(world, steps), why)


@pytest.mark.parametrize("dropped", [False, True], ids=["renamed in place", "dropped as another took its place"])
def test_a_section_dropped_with_its_line_is_not_the_one_that_took_its_place_over_its_body(world, dropped):
    # refs: ADR-33.2.6.1
    """`@-1` is retired, its successor `@-3` holding what stood at `@-1.2`. A drop line keeps `check` from offering a
    rewrite unless a section of the retired Entry still stands at the Address, so this is where one can decide."""
    def successor(world, pub):
        minted = ok(world.tessr(pub, "mint", "adr", "New engine", "--json"), "mint").json()["id"]
        assert minted == spelled("@-3"), minted
        land(world, pub, Step(files={"docs/adr/@-3.md": document(Section(1, "First"), entry="@-3 — New engine")},
                              lines=[goes(DEUX, "@-3.1", "First")]), "pub: @-3 takes over @-1")
        world.git(pub, "push", "-q", "origin", "main")
        ok(world.tessr(pub, "retire", "--now", spelled("@-1"), "--by", spelled("@-3")), "retire @-1")

    scopes = followed(world, [Step([DEUX], [goes(SECOND, "-", "")] * dropped), successor])
    judged(world, scopes, several("Deux", "Second") if dropped else None, offered="@-3.1")


def test_a_history_that_holds_a_file_too_large_to_read_proves_nothing(world):
    # refs: ADR-33.2.6.2, ADR-33.2.6.3
    """The same section stands in the version of more than 8 MB."""
    large = Section(4, "Fourth", "x" * 79 + ("\n" + "x" * 79) * ((8 << 20) // 80))
    judged(world, followed(world, [Step([SECOND, large]), Step([SECOND]), moved(SECOND)]),
           "pub's history cannot be read whole (it is past the limits of fix)")


# -- every path of the document ------------------------------------------------------------------------------------

def place(folder: str) -> str:
    return f"docs/adr/{folder}/@-1.md"


def relinks(source: str, target: str, *held: Section) -> Step:
    """The document at `source` moved to `target` and holding `held`, with the line that says so."""
    return Step(files={source: None, target: document(*held)}, lines=[f"relink\t@-1\t{target}\n"])


def stood(path: str, *held: Section) -> list[Step]:
    """Another section at the Address of the document at `path`, in one commit, then `held` there again."""
    return [Step(files={path: document(FIRST, FOURTH)}), Step(files={path: document(*held)})]


def places_recorded(world, scopes: Scopes, *options: str) -> set[str]:
    """Each path under the Registry's folder that a commit of `pub`'s Ledger holds for `@-1`; with `--first-parent`,
    that a commit of its first-parent chain holds."""
    remote = scopes.pub_remote
    rows = [world.ledger_file(remote, commit, "entries") or "" for commit in
            world.git(remote, "rev-list", *options, ALLOC).split()]
    return {line.split("\t")[2] for text in rows for line in text.splitlines() if line.split("\t")[0] == "1"}


@pytest.mark.parametrize("stranger", [None, "b", "c", "d"], ids=[
    "nowhere", "where a first exact move put it", "where a second exact move put it", "where a relink line put it"])
def test_a_section_is_read_at_each_path_that_exact_moves_chain_to_the_one_it_has(world, stranger):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The Ledger holds the first path alone, and the Moves file the last."""
    b, c, d = place("b"), place("c"), place("d")
    steps = [Step(files={ENGINE_FILE: None, b: document(SECOND)}), *(stood(b, SECOND) if stranger == "b" else ()),
             Step(files={b: None, c: document(SECOND)}), *(stood(c, SECOND) if stranger == "c" else ()),
             relinks(c, d, SECOND, FIFTH), *(stood(d, SECOND, FIFTH) if stranger == "d" else ()),
             Step(files={d: document(SECOND._replace(number=3), FIFTH)}, lines=[goes(SECOND, 3)])]
    scopes = followed(world, steps)
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, several("First", "Second") if stranger else None)


@pytest.mark.parametrize("stranger", [False, True], ids=["the same section", "another section"])
def test_a_section_is_read_at_a_path_that_only_a_later_exact_move_links(world, stranger):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The document was moved to b/ and edited in one commit, with no line, then moved on to c/ as it was."""
    b, c = place("b"), place("c")
    scopes = followed(world, [
        Step(files={ENGINE_FILE: None, b: document(SECOND, FOURTH)}), *(stood(b, SECOND, FOURTH) if stranger else ()),
        relinks(b, c, SECOND, FOURTH),
        Step(files={c: document(SECOND._replace(number=3), FOURTH)}, lines=[goes(SECOND, 3)])])
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, several("First", "Second") if stranger else None)


@pytest.mark.parametrize("stranger", [False, True], ids=["the same section", "another section"])
def test_a_section_is_read_at_an_earlier_path_that_the_ledger_alone_records(world, stranger):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The document was moved and edited in one commit, twice, and each `relink` line went once `tessr sync` recorded
    it: no exact move and no line leads to the path between."""
    b, c = place("b"), place("c")
    scopes = followed(world, [
        relinks(ENGINE_FILE, b, SECOND, FOURTH), synced, *(stood(b, SECOND, FOURTH) if stranger else ()),
        relinks(b, c, SECOND, FIFTH), synced,
        Step(files={c: document(SECOND._replace(number=3), FIFTH)}, lines=[goes(SECOND, 3)])])
    assert "relink" not in (scopes.pub / fh.MOVES).read_text("utf-8")
    assert places_recorded(world, scopes) == {spelled(path) for path in ("@-1.md", "b/@-1.md", "c/@-1.md")}
    judged(world, scopes, several("First", "Second") if stranger else None)


@pytest.mark.parametrize("stranger", [False, True], ids=["the same section", "another section"])
def test_a_section_is_read_at_a_path_that_only_a_history_joined_by_a_reset_records(world, stranger):
    # refs: ADR-33.2.6.1
    """`pub`'s clone recorded the move to b/; its remote then lost that Ledger commit, another clone recorded the move
    on to c/, and a reset joined the two, b/ on the side that no first parent leads to."""
    b, c = place("b"), place("c")

    def joined(world, pub):
        remote = world.root / "pub.git"
        old, first = cloned(world, remote, "old"), world.remote_refs(remote)[ALLOC]
        land(world, pub, relinks(ENGINE_FILE, b, SECOND, FOURTH), "pub: to b/")
        synced(world, pub)
        for step in stood(b, SECOND, FOURTH) if stranger else ():
            land(world, pub, step, "pub: at b/")
        set_ref(world, remote, ALLOC, first)
        land(world, pub, relinks(b, c, SECOND, FIFTH), "pub: to c/")
        world.git(pub, "push", "-q", "origin", "main")
        world.git(old, "pull", "-q")
        ok(world.tessr(old, "sync"), "the other clone's sync")
        applied(world, pub)
        land(world, pub, Step(files={c: document(SECOND._replace(number=3), FIFTH), fh.MOVES: goes(SECOND, 3)}),
             "pub: the section moved")

    scopes = followed(world, [joined])
    everywhere, chain = places_recorded(world, scopes), places_recorded(world, scopes, "--first-parent")
    assert everywhere - chain == {spelled("b/@-1.md")}, (everywhere, chain)
    judged(world, scopes, several("First", "Second") if stranger else None)


def test_a_section_is_read_at_a_path_that_only_a_line_left_behind_names(world):
    # refs: ADR-33.2.6.1
    """The document was moved to b/ with its line, then back, edited each time and with no `tessr sync` between, the line
    left: `tessr check` refuses that line in `pub`, where a commit made with no hook lands it."""
    b = place("b")
    scopes = followed(world, [relinks(ENGINE_FILE, b, FIRST, FOURTH),
                              Step(files={b: None, ENGINE_FILE: document(SECOND)}), moved(SECOND)])
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, several("First", "Second"))


NOTES = """
[registries.note]
prefix = "NOTE"
title = "Notes at the root"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "."
file_name = "{PREFIX}-{n}-{title}.md"
candidates = "named"
"""


@pytest.mark.parametrize("stranger", [False, True], ids=["the same section", "another section"])
def test_a_section_is_read_at_an_earlier_path_at_the_root_of_the_repository(world, stranger):
    # refs: ADR-33.2.6.1
    """The Ledger alone records the earlier path: the document was moved and edited in one commit."""
    def note(*held: Section) -> str:
        return document(*held, entry="NOTE-1 — Note")

    def declared(world, pub):
        configured(world, pub, NOTES + NUMBERED.replace("registries.adr", "registries.note"), "pub: notes")
        ok(world.tessr(pub, "setup", "converge"), "converge")
        minted = ok(world.tessr(pub, "mint", "note", "Note", "--json"), "mint").json()
        assert minted["path"] == first, minted

    first, then = "NOTE-1-note.md", "NOTE-1-other.md"
    judged(world, followed(world, [
        declared, *([Step(files={first: note(FIRST, FOURTH)})] if stranger else []),
        Step(files={first: note(SECOND, FOURTH)}), Step(files={first: None, then: note(SECOND, FIFTH)}),
        Step(files={then: note(SECOND._replace(number=3), FIFTH)},
             lines=[f"relink\tNOTE-1\t{then}\n", goes(SECOND, 3, entry="NOTE-1")])], "NOTE-1.2"),
        several("First", "Second", at="NOTE-1.2") if stranger else None, "NOTE-1.2", "NOTE-1.3")


# -- every configuration of the history ----------------------------------------------------------------------------

DOCUMENT, STORAGE, ROWS = "[registries.adr.document]", "[registries.adr.storage]", "[registries.book.rows]"
FOLDER = 'path = "docs/adr"\n'


def under(change) -> list:
    """The document under `change` of the configuration for one commit, then moved under the configuration it had."""
    return [configures(change), restores()]


def older(text: str) -> str:
    schema = int(text.partition("schema = ")[2].split("\n")[0])
    return text.replace(f"schema = {schema}\n", f"schema = {schema - 1}\n")


def undeclared(text: str) -> str:
    """The configuration without the Registry `adr`, its other tables kept."""
    start = text.index("[registries.adr]")
    return text[:start] + text[text.index("[registries.book]"):]


def unparsable(text: str) -> str:
    return text + "[registries.adr\n"


KEPT = {
    "a pattern that excludes other files": [configures(replaces(FOLDER, FOLDER + 'exclude = ["other.md"]\n', STORAGE))],
    "a pattern that excludes other files, for one commit": under(
        replaces(FOLDER, FOLDER + 'exclude = ["other.md"]\n', STORAGE)),
    "another title of its Registry": under(replaces('title = "Arch', 'title = "Some arch', "[registries.adr]")),
    "another folder of another Registry": under(replaces("docs/design-notes", "docs/notes-of-design")),
    "another file name": under(replaces(FOLDER, FOLDER + 'file_name = "{PREFIX}-{n:03}.md"\n', STORAGE)),
    "an older schema": under(older),
    "a commit whose configuration declares no such Registry, with another section": [
        configures(undeclared, [FIRST]), restores([SECOND])],
    "a commit whose configuration does not parse, with another section": [
        configures(unparsable, [FIRST]), restores([SECOND])],
}


@pytest.mark.parametrize("steps", KEPT.values(), ids=KEPT)
def test_a_configuration_that_does_not_change_what_its_address_names_stops_no_rewrite(world, steps):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    judged(world, followed(world, [*steps, moved(SECOND)]), None)


ELSEWHERE = "docs/decisions/@-1.md"
CHANGED = {
    "another heading label": under(replaces('"{label}. "', '"{label}) "', DOCUMENT)),
    "no document table": under(lambda text: text.replace(
        text[text.index(DOCUMENT):text.index("[registries.book]")], "")),
    "another folder, its document in it": [
        configures(replaces(FOLDER, 'path = "docs/decisions"\n', STORAGE),
                   files={ENGINE_FILE: None, ELSEWHERE: document(SECOND)}),
        restores(files={ELSEWHERE: None, ENGINE_FILE: document(SECOND)})],
    "another folder, another section in it": [
        configures(replaces(FOLDER, 'path = "docs/decisions"\n', STORAGE),
                   files={ENGINE_FILE: None, ELSEWHERE: document(FIRST)}),
        restores(files={ELSEWHERE: None, ENGINE_FILE: document(SECOND)})],
    "another kind": under(replaces('kind = "directory"', 'kind = "file"', STORAGE)),
    "another slugs": under(replaces("[project]\n", '[project]\nslugs = "unicode"\n')),
}


@pytest.mark.parametrize("steps", CHANGED.values(), ids=CHANGED)
def test_a_section_that_stood_under_another_storage_or_form_is_left_as_written(world, steps):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1, ADR-33.2.6.3
    judged(world, followed(world, [*steps, moved(SECOND)]), "@-1 stood under another storage or form")


def test_more_than_one_section_is_the_reason_given_before_another_form(world):
    # refs: ADR-33.2.6.3
    judged(world, followed(world, [Step([FIRST]), Step([SECOND]), *CHANGED["another heading label"], moved(SECOND)]),
           several("First", "Second"))


def test_another_form_is_the_reason_given_where_the_one_of_the_tip_never_held_the_address(world):
    # refs: ADR-33.2.6.3
    """The commit that changes the heading label moves the section, so no line names a section read under that label."""
    tip = document(SECOND._replace(number=3)).replace("## 3. ", "## 3) ")
    judged(world, followed(world, [configures(replaces('"{label}. "', '"{label}) "', DOCUMENT),
                                              files={ENGINE_FILE: tip, fh.MOVES: goes(SECOND, 3)})]),
           "@-1 stood under another storage or form")


# -- a row of a File registry --------------------------------------------------------------------------------------

def leaves(section: Section, entry: str = "BOOK-1 — Engine") -> Step:
    """`section` moved to `.3` in its row, headed `entry`."""
    return Step(files=book(row(section._replace(number=3), entry=entry), BESIDE),
                lines=[goes(section, 3, entry="BOOK-1")])


MINE = book(row(SECOND), BESIDE)
BOOK_STORAGE = "BOOK-1 stood under another storage or form"
NEXT = "BOOK-2 — Beside"
MOTOR = "Motor"
"""The heading of a row that states no id: its key is `motor`."""
RENAMED = [Step(files=book(row(SECOND, entry=MOTOR), BESIDE), lines=[f"relink\tBOOK-1\t{fh.BOOK_FILE}#motor\n"])]
DEEP = Section(2, "Second", "The second section.\n\n#### 2.1. Below\n\nSome words.")
DEEPER = Section(2, "Deux", "Another text.\n\n#### 2.1. Below\n\nSome words.")
IN_ROWS = {
    "another section in another row": ([leaves(SECOND)], None),
    "another section in its row": (
        [Step(files=book(row(FIRST), BESIDE)), Step(files=MINE), leaves(SECOND)],
        several("First", "Second", at="BOOK-1.2")),
    "edited to the text of a section of another row": (
        [Step(files=book(row(SECOND), row(ANEW._replace(number=3), entry=NEXT))),
         Step(files=book(row(ANEW), row(ANEW._replace(number=3), entry=NEXT))), leaves(ANEW)], None),
    "deleted as another of its row takes its number": (
        [Step(files=book(row(SECOND, ANEW._replace(number=3)), BESIDE)), Step(files=book(row(ANEW), BESIDE)),
         leaves(ANEW)], several("Second", at="BOOK-1.2")),
    "two rows of its key": (
        [Step(files=book(row(SECOND), row(FIRST), BESIDE)), Step(files=MINE), leaves(SECOND)],
        several("First", "Second", at="BOOK-1.2")),
    "one section under each key its row had": ([*RENAMED, leaves(SECOND, MOTOR)], None),
    "another section under the key its row had before": (
        [Step(files=book(row(FIRST), BESIDE)), Step(files=MINE), *RENAMED, leaves(SECOND, MOTOR)],
        several("First", "Second", at="BOOK-1.2")),
    "gone, then as it was beside another row": (
        [Step(files=book(BESIDE)), Step(files=book(row(SECOND), row(Section(2, "Another one"), entry=NEXT))),
         leaves(SECOND)], None),
    "renamed and edited with its confirm line, a deeper heading in it": (
        [Step(files=book(row(DEEP), BESIDE)),
         Step(files=book(row(DEEPER), BESIDE), lines=[confirms(DEEP, "Deux", "BOOK-1")]), leaves(DEEPER)], None),
    "another level of row heading": (
        [*under(replaces("level = 2", "level = 3", ROWS)), leaves(SECOND)], BOOK_STORAGE),
    "another syntax of row heading": (
        [*under(replaces("{id} — {title}", "{id}: {title}", ROWS)), leaves(SECOND)], BOOK_STORAGE),
}


@pytest.mark.parametrize("steps, why", IN_ROWS.values(), ids=IN_ROWS)
def test_a_section_of_a_row_is_read_in_its_own_row_alone(world, steps, why):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    judged(world, followed(world, steps, "BOOK-1.2"), why, "BOOK-1.2", "BOOK-1.3")


# -- a former prefix -----------------------------------------------------------------------------------------------

REC = "REC-1 — Engine"
ADR_PREFIX, REC_PREFIX = spelled('prefix = "@"'), 'prefix = "REC"'
IN_REC = {ENGINE_FILE: document(SECOND, entry=REC)}
TO_REC = [configures(replaces(ADR_PREFIX, REC_PREFIX), files=IN_REC), synced]
REC_LEAVES = Step(files={ENGINE_FILE: document(SECOND._replace(number=3), entry=REC)},
                  lines=[goes(SECOND, 3, entry="REC-1")])


@pytest.mark.parametrize("stranger", [False, True], ids=["one section", "another section under the other prefix"])
@pytest.mark.parametrize("back", [False, True], ids=["changed", "changed and changed back"])
def test_a_section_is_read_under_a_former_prefix_too(world, back, stranger):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    if back:
        between = [Step(files={ENGINE_FILE: document(FIRST, entry=REC)}), Step(files=IN_REC)] if stranger else []
        steps = [*TO_REC, *between, configures(replaces(REC_PREFIX, ADR_PREFIX), [SECOND]), synced, moved(SECOND)]
        cites, offered = "@-1.2", "@-1.3"
    else:
        between = [Step([FIRST]), Step([SECOND])] if stranger else []
        steps = [*between, *TO_REC, REC_LEAVES]
        cites, offered = "REC-1.2", "REC-1.3"
    scopes = followed(world, steps, cites)
    recorded = (world.ledger_file(scopes.pub_remote, ALLOC, "prefixes") or "").split()
    assert {"REC", spelled("@")} <= set(recorded), f"the Ledger records {recorded}"
    judged(world, scopes, several("First", "Second", at=cites) if stranger else None, cites, offered)


def test_a_section_that_stood_under_another_form_and_a_former_prefix_is_left_as_written(world):
    # refs: ADR-33.2.6.1, ADR-33.2.6.3
    judged(world, followed(world, [*CHANGED["another heading label"], *TO_REC, REC_LEAVES], "REC-1.2"),
           "REC-1 stood under another storage or form", "REC-1.2", "REC-1.3")


def test_a_section_is_read_in_its_row_headed_in_a_former_prefix(world):
    # refs: ADR-33.2.6.1
    def tomes(section: Section) -> dict[str, str]:
        return book(row(section, entry="TOME-1 — Engine"), row(Section(2, "Another"), entry="TOME-2 — Beside"))

    judged(world, followed(world, [
        Step(files=book(row(FIRST), BESIDE)), Step(files=MINE),
        configures(replaces('prefix = "BOOK"', 'prefix = "TOME"'), files=tomes(SECOND)), synced,
        Step(files=tomes(SECOND._replace(number=3)), lines=[goes(SECOND, 3, entry="TOME-1")])], "TOME-1.2"),
        several("First", "Second", at="TOME-1.2"), "TOME-1.2", "TOME-1.3")


# -- random histories, against an oracle ---------------------------------------------------------------------------

ENTRIES, COMMITS = 300, 9


@pytest.mark.parametrize("seed", [1, 2])
def test_fix_proves_what_an_oracle_of_the_rule_proves_over_random_histories(world, seed):
    # refs: ADR-33.2.6.1
    """One `pub` whose Entries each have a history of their own in the same commits, and one `tessr fix` over a file
    that cites the section `.2` of each: `ENTRIES` histories judged by one read."""
    rng = random.Random(seed)
    parents = rule.graph(rng, COMMITS)
    histories = {number: rule.drawn(rng, parents, Section(2, rng.choice(rule.TITLES), rng.choice(rule.BODIES)))
                 for number in range(3, 3 + ENTRIES)}
    scopes = fh.many(world, parents, {f"@-{number}": history for number, history in histories.items()})
    cited = {f"pub::{spelled('@')}-{number}.2": history for number, history in histories.items()}
    refused = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    offered = {error["found"]: error["location"] for error in refused
               if error["code"] == "E-CITE-STALE" and error["next"].endswith("tessr fix")}
    expected = {address for address in offered if rule.unproved(cited[address]) is None}
    assert len(offered) > ENTRIES / 2 and len(offered) / 5 < len(expected) < len(offered) * 4 / 5, \
        f"{len(offered)} rewrites offered, {len(expected)} proved: the histories do not tell a rule from another"
    plan = world.tessr(scopes.priv, "fix", "--plan", "--json").json()["fix_plan"]
    planned = {address for address in offered for rewrite in plan["rewrites"]
               if rewrite["planned"] and rewrite["location"] == offered[address]}
    world.tessr(scopes.priv, "fix")
    after = fh.notes_of(scopes)
    rewritten = {address for address in cited if f"{address}." not in after}
    wrong = ["\n    ".join([f"{address}: {rule.unproved(cited[address]) or 'proved'}", *map(str, cited[address].lines),
                           *(f"{number} {own} {held}" for number, (own, held)
                             in enumerate(zip(parents, cited[address].held)))])
             for address in sorted(rewritten ^ expected)]
    assert not wrong, f"{len(wrong)} of {len(offered)} answers are not the rule's:\n" + "\n".join(wrong[:4])
    assert planned == rewritten, f"the plan disagrees on {sorted(planned ^ rewritten)}"
