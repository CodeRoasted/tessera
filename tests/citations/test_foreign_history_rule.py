"""What proves the rewrite of a foreign section (ADR-33.2.6.1): that its Scope's history holds one section at the cited
Address, step by step, in every version a commit of the tip's history held.

Each case is a history of `pub` that `priv` fetched once it cited `pub::@-1.2` (`support.foreign_history.followed`), and
each asserts its premise: `tessr check` offers the rewrite, so what `tessr fix` leaves it leaves for the history alone.
`judged` compares `tessr fix --plan` with what `tessr fix` then writes. Tokens are spelled with `@` for the fixture's
prefix (`support.scopes.spelled`)."""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence

import pytest

from support import foreign_history as fh, foreign_rule as rule
from support.foreign_history import (BESIDE, ENGINE_FILE, FIRST, REPLACED, SECOND, Kind, Section, Step, book, commits,
                                     configures, confirms, document, followed, goes, land, merges, moved, replaces,
                                     restores, row, synced)
from support.ledgerstates import set_ref
from support.scopes import NUMBERED, Scopes, configured, spelled
from support.stale import ALLOC, applied, cloned
from support.view import ok
from support.world import write_lf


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


PAST_LIMITS = "pub's history cannot be read whole (it is past the limits of fix)"
HEAD = document(SECOND, Section(4, "Fourth", ""))
LARGE = {"more than 8 MB": (("x" * 79 + "\n") * ((8 << 20) // 80 + 1), PAST_LIMITS),
         "100,001 lines": ("x\n" * (100_001 - HEAD.count("\n")), PAST_LIMITS),
         "100,000 lines": ("x\n" * (100_000 - HEAD.count("\n")), None)}


@pytest.mark.parametrize("more, why", LARGE.values(), ids=LARGE)
def test_a_history_that_holds_a_file_too_large_to_read_proves_nothing(world, more, why):
    # refs: AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    """The same section stands in that version."""
    judged(world, followed(world, [Step(files={ENGINE_FILE: HEAD + more}), Step([SECOND]), moved(SECOND)]), why)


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


def verified(cites: str) -> Callable:
    """The step after which `priv` fetches `pub` and verifies its Citation of `First` at `cites`."""
    def act(world, pub):
        world.git(pub, "push", "-q", "origin", "main")
        priv = world.root / "priv-clone"
        ok(world.tessr(priv, "system", "fetch"), "priv fetches pub while First stands there")
        ok(world.tessr(priv, "check"), "priv's check while First stands there")
        read = ok(world.tessr(priv, "brief", spelled(f"pub::{cites}")), "priv's brief of what it cites").out
        assert spelled(f'node: {cites} "First"') in read, read
    return act


def tied(entry: str, target: str, step: Step) -> Callable:
    """`step`, then the line of `tessr relink` that ties `entry` to `target`, landed in a commit of its own."""
    def act(world, pub):
        land(world, pub, step, "pub: moved and edited")
        ok(world.tessr(pub, "relink", spelled(entry), spelled(target)), "relink")
        world.commit_all(pub, "pub: its relink line")
    return act


def merged(step: Callable) -> Callable:
    def act(world, pub):
        world.git(pub, "switch", "-q", "-c", "side")
        step(world, pub)
        world.git(pub, "switch", "-q", "main")
        world.git(pub, "merge", "-q", "--no-ff", "-m", "pub: the branch merged", "side")
    return act


def reverted(*which: str) -> Callable:
    return lambda world, pub: world.git(pub, "revert", "--no-edit", *which)


def tied_again(world, pub) -> None:
    """The document moved on to c/, where `tessr relink` refuses a second line until the first is deleted by hand."""
    target = spelled(place("c"))
    land(world, pub, Step(files={place("b"): None, target: document(SECOND)}), "pub: moved and edited again")
    refused = world.tessr(pub, "relink", spelled("@-1"), target)
    assert refused.code == 1 and "next: keep the one line that says where" in refused.err, refused.out + refused.err
    moves = pub / fh.MOVES
    kept = [line for line in moves.read_text("utf-8").splitlines(True) if not line.startswith("relink\t")]
    write_lf(moves, "".join(kept))
    ok(world.tessr(pub, "relink", spelled("@-1"), target), "relink once the line is deleted")
    world.commit_all(pub, "pub: its relink line")
    synced(world, pub)


TO_B = tied("@-1", place("b"), Step(files={ENGINE_FILE: None, place("b"): document(FIRST)}))
TAKEN_AWAY = {
    "reverted": ([TO_B, verified("@-1.2"), reverted("HEAD~1..HEAD"), moved(SECOND)], "@-1"),
    "reverted with the merge that brought it": (
        [merged(TO_B), verified("@-1.2"), reverted("-m", "1", "HEAD"), moved(SECOND)], "@-1"),
    "deleted by hand": (
        [TO_B, verified("@-1.2"), tied_again,
         Step(files={place("c"): document(SECOND._replace(number=3))}, lines=[goes(SECOND, 3)])], "@-1"),
    "a row's, reverted": (
        [tied("BOOK-1", f"{fh.BOOK_FILE}#turbine", Step(files=book(row(FIRST, entry="Turbine"), BESIDE))),
         verified("BOOK-1.2"), reverted("HEAD~1..HEAD"),
         Step(files=book(row(SECOND._replace(number=3)), BESIDE), lines=[goes(SECOND, 3, entry="BOOK-1")])], "BOOK-1"),
}


@pytest.mark.parametrize("steps, entry", TAKEN_AWAY.values(), ids=TAKEN_AWAY)
def test_a_section_is_read_where_a_relink_line_that_a_later_commit_took_away_named_it(world, steps, entry):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The document was renamed and edited in one commit, so that the line of `tessr relink` alone ever named its place,
    and `priv` verified its Citation there."""
    cites = f"{entry}.2"
    scopes = followed(world, steps, cites)
    assert spelled("b/@-1.md") not in places_recorded(world, scopes)
    line = "#turbine" if entry == "BOOK-1" else spelled(place("b"))
    assert line not in (scopes.pub / fh.MOVES).read_text("utf-8"), "the tip still holds the line"
    judged(world, scopes, several("First", "Second", at=cites), cites, f"{entry}.3")


@pytest.mark.parametrize("side", [0, 1, None], ids=["the first branch", "the second branch", "neither"])
def test_a_section_is_read_at_the_path_that_each_of_two_branches_moved_its_document_to(world, side):
    # refs: ADR-33.2.6.1
    """Each branch moves the document from one path to one of its own that nothing records. Where the document stood
    before, both make the same change: only the commit of each tells where it went."""
    b, c = place("b"), place("c")
    ours, theirs = ([Step(files={ENGINE_FILE: None, path: document(SECOND)}),
                     *(stood(path, SECOND) if at == side else ())] for at, path in enumerate((b, c)))
    scopes = followed(world, [merges(ours, theirs, Step(files={b: None, ENGINE_FILE: document(SECOND, FIFTH)})),
                              moved(SECOND, beside=[FIFTH])])
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, None if side is None else several("First", "Second"))


@pytest.mark.parametrize("left", [None, Kind(fh.LINK, "b/@-1.md"), Kind(fh.MODULE, "1" * 40)],
                         ids=["nothing", "a symbolic link", "a submodule"])
@pytest.mark.parametrize("back", [False, True], ids=["where it left", "where it came back"])
def test_a_section_is_read_at_a_path_that_an_exact_move_links_whatever_stood_at_the_other_end(world, left, back):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The document went from its one recorded path to b/ and back, one way as it was and the other edited. What stood
    at the recorded path meanwhile, a link or a submodule in the document's place, is no file: the document was gone."""
    b, came, went = place("b"), document(SECOND), document(SECOND, FOURTH)
    if back:
        came, went = went, came
    scopes = followed(world, [
        commits({ENGINE_FILE: left, b: came}, {b: document(FIRST, FOURTH)}, {b: went},
                {b: None, ENGINE_FILE: document(SECOND)}), moved(SECOND)])
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, several("First", "Second"))


KINDS = {"an executable file, another section in it": (fh.EXECUTABLE, several("First", "Second")),
         "a symbolic link whose target reads as another section": (fh.LINK, None)}


@pytest.mark.parametrize("mode, why", KINDS.values(), ids=KINDS)
def test_a_document_is_read_in_a_file_whether_or_not_it_can_be_run_and_in_no_link(world, mode, why):
    # refs: ADR-33.2.6.1
    judged(world, followed(world, [commits({ENGINE_FILE: Kind(mode, document(FIRST))}, {ENGINE_FILE: None},
                                           {ENGINE_FILE: document(SECOND)}), moved(SECOND)]), why)


@pytest.mark.parametrize("name, why", [
    ("odd.md\r", PAST_LIMITS),
    ("odd\r.md", PAST_LIMITS),
    ("odd.md", several("First", "Second"))], ids=["at its end", "within it", "nowhere"])
def test_a_document_that_stood_at_a_path_with_a_carriage_return_is_past_the_limits(world, name, why):
    # refs: AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    """`pub` moved the document to such a path, wrote another section there, then the first again, and moved it back."""
    odd, text = f"docs/adr/{name}", document(SECOND)
    judged(world, followed(world, [
        commits({ENGINE_FILE: None, odd: text}, {odd: document(FIRST)}, {odd: text}, {odd: None, ENGINE_FILE: text}),
        moved(SECOND)]), why)


@pytest.mark.parametrize("mode, why", [
    ("0100644", "pub's history cannot be read whole (its read failed, as the engine log says)"),
    ("100644", several("First", "Second"))], ids=["a mode with a zero before it", "whole"])
def test_a_folder_list_that_does_not_parse_is_a_history_not_read_whole(world, mode, why):
    # refs: ADR-33.2.6.1, ADR-33.2.6.3
    """The document went to b/ as it was, and came back edited: only the folder lists say so. Git reads such a mode, and
    writes none."""
    def at_b(*held: Section) -> dict:
        return {"docs/adr/b": fh.Listed(mode, {"@-0.md": "Beside.\n", "@-1.md": document(*held)})}

    scopes = followed(world, [
        commits({ENGINE_FILE: None, **at_b(SECOND)}, at_b(FIRST), at_b(SECOND, FOURTH),
                {"docs/adr/b": None, ENGINE_FILE: document(SECOND)}), moved(SECOND)])
    judged(world, scopes, why)


DAMAGE = {"a line with no locator": lambda rows: rows + "9\tactive\n", "its last line cut": lambda rows: rows[:-1],
          "whole": lambda rows: rows}


@pytest.mark.parametrize("damage", DAMAGE.values(), ids=DAMAGE)
def test_a_list_of_the_ledger_that_does_not_parse_is_a_history_not_read_whole(world, damage):
    # refs: AC-draft-17c682-3, ADR-33.2.6.1, ADR-33.2.6.3
    """The list of a former commit of `pub`'s Ledger is alone to record b/, where another section stood."""
    b = place("b")

    def recorded(world, pub):
        land(world, pub, relinks(ENGINE_FILE, b, FIRST, FOURTH), "pub: to b/")
        land(world, pub, Step(files={b: None, ENGINE_FILE: document(SECOND), fh.MOVES: ""}), "pub: back")
        rows = world.ledger_file(world.root / "pub.git", ALLOC, "entries").rstrip("\n") + "\n"
        fh.lists(world, ALLOC, damage(rows.replace(spelled("\t@-1.md\t"), spelled("\tb/@-1.md\t"))), rows)

    scopes = followed(world, [recorded, moved(SECOND)])
    if damage is DAMAGE["whole"]:
        assert places_recorded(world, scopes) == {spelled("@-1.md"), spelled("b/@-1.md")}
    judged(world, scopes, several("First", "Second") if damage is DAMAGE["whole"] else
           "pub's history cannot be read whole (its read failed, as the engine log says)")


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


NOTED = "NOTE-1-note.md"


def note(*held: Section) -> str:
    return document(*held, entry="NOTE-1 — Note")


def declares_notes(labels: str) -> Callable:
    """The step that declares a Registry whose sections `labels` label, and mints its first Entry."""
    def act(world, pub):
        configured(world, pub, NOTES + labels.replace("registries.adr", "registries.note"), "pub: notes")
        ok(world.tessr(pub, "setup", "converge"), "converge")
        minted = ok(world.tessr(pub, "mint", "note", "Note", "--json"), "mint").json()
        assert minted["path"] == NOTED, minted
    return act


@pytest.mark.parametrize("stranger", [False, True], ids=["the same section", "another section"])
def test_a_section_is_read_at_an_earlier_path_at_the_root_of_the_repository(world, stranger):
    # refs: ADR-33.2.6.1
    """The Ledger alone records the earlier path: the document was moved and edited in one commit."""
    first, then = NOTED, "NOTE-1-other.md"
    judged(world, followed(world, [
        declares_notes(NUMBERED), *([Step(files={first: note(FIRST, FOURTH)})] if stranger else []),
        Step(files={first: note(SECOND, FOURTH)}), Step(files={first: None, then: note(SECOND, FIFTH)}),
        Step(files={then: note(SECOND._replace(number=3), FIFTH)},
             lines=[f"relink\tNOTE-1\t{then}\n", goes(SECOND, 3, entry="NOTE-1")])], "NOTE-1.2"),
        several("First", "Second", at="NOTE-1.2") if stranger else None, "NOTE-1.2", "NOTE-1.3")


SECOND_RULE = """
[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. Old "
"""
BODY = Section(2, "Second", "The words.")


def one_heading(written: str) -> str:
    before, _, heading = written.rpartition("\n")
    return f"# NOTE-1 — Note\n\n{before}\n## {heading}\n\n{BODY.body}\n"


UNTOLD_LABELS = {
    "one that a rule reads": (NUMBERED, "2. Second", "2. Deux", "2"),
    "one that two rules match": (NUMBERED + SECOND_RULE, "2. Second", "2. Old words", "2"),
    "one that names another Entry": (
        NUMBERED.replace("{label}. ", "{id}.{label} "), "NOTE-1.2 Second", "NOTE-7.2 First", "2"),
    "one of two anchors": ("", "Second {#two}", "First {#two} {#x}", "two"),
    "one whose Address a node with no label has": (
        NUMBERED.replace('kind = "markdown"', 'kind = "markdown"\nunlabelled = "default"'), "2. Second",
        "- An item\n- First\n2. Second", "2"),
}
"""The labels that a Registry declares; a heading; the one that stood in its place in one commit, a list before it in the
last case; and the label that both write."""


@pytest.mark.parametrize("name", UNTOLD_LABELS)
def test_a_version_with_a_label_that_cannot_be_told_proves_nothing(world, name):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1, ADR-33.2.6.3
    """Such a heading has no label, so its version holds no section at the Address that it writes."""
    labels, written, untold, label = UNTOLD_LABELS[name]
    cites, offered = f"NOTE-1.{label}", f"NOTE-1.{'three' if label == 'two' else 3}"
    left = f"section\t{cites}\tSecond\t{offered}\tSecond\t{fh.body_hash(BODY)}\n"
    judged(world, followed(world, [
        declares_notes(labels), *(Step(files={NOTED: one_heading(held)}) for held in (written, untold, written)),
        Step(files={NOTED: one_heading(written.replace(label, offered.partition(".")[2]))}, lines=[left])], cites),
        None if name == "one that a rule reads" else "NOTE-1 stood under another storage or form", cites, offered)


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
    "another folder, written with a slash too many, another section in it": [
        configures(replaces(FOLDER, 'path = "docs//decisions"\n', STORAGE),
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


def renames(*held: Section, entry: str, key: str, number: int = 1, beside: Sequence[str] = (BESIDE,)) -> Step:
    """The row `BOOK-<number>` headed `entry`, of the Row key `key`, with the line that says so."""
    return Step(files=book(row(*held, entry=entry), *beside),
                lines=[f"relink\tBOOK-{number}\t{fh.BOOK_FILE}#{key}\n"])


RENAMED = [renames(SECOND, entry=MOTOR, key="motor")]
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
    "two rows of its key, one without the Address": (
        [Step(files=book(row(SECOND), row(FIFTH), BESIDE)), Step(files=MINE), leaves(SECOND)],
        several("Second", at="BOOK-1.2")),
    "two rows of its key, the other with the section that takes its number": (
        [Step(files=book(row(SECOND), row(LOWER._replace(number=3)), BESIDE)), Step(files=book(row(LOWER), BESIDE)),
         leaves(LOWER)], several("Second", "a second title", at="BOOK-1.2")),
    "another section under a key that a line left behind alone names": (
        [renames(FIRST, entry=MOTOR, key="motor"), Step(files=MINE), leaves(SECOND)],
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


@pytest.mark.parametrize("declared", [False, True], ids=["no such prefix", "a prefix declared later"])
def test_a_section_is_read_in_its_row_whose_heading_a_later_prefix_would_read_as_an_id(world, declared):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """`pub` adopts the row headed `HTTP-2 support`, then declares the prefix `HTTP`, is refused that heading by `tessr
    check`, and heads the row otherwise, as told."""
    old, new = "HTTP-2 support", "Support of requests"

    def holds(section: Section, entry: str) -> dict[str, str]:
        return book(row(SECOND), BESIDE, row(section, entry=entry))

    def adopted(world, pub):
        world.git(pub, "push", "-q", "origin", "main")
        said = ok(world.tessr(pub, "adopt", fh.BOOK_FILE), "adopt")
        assert "BOOK-3" in said.out and "#http-2-support" in said.out, said.out
        if world.git(pub, "status", "--porcelain"):
            world.commit_all(pub, "pub: what tessr adopt wrote")

    def declares(world, pub):
        configured(world, pub, fh.HTTP, "pub: a Registry of requests")
        ok(world.tessr(pub, "setup", "converge"), "converge")
        told = world.tessr(pub, "check")
        assert told.code == 1 and "HTTP-2 was never allocated in registry http" in told.err, told.out + told.err

    judged(world, followed(world, [
        Step(files=holds(FIRST, old)), adopted, Step(files=holds(SECOND, old)), *([declares] if declared else []),
        renames(SECOND, entry=new, key="support-of-requests", number=3, beside=[row(SECOND), BESIDE]), synced,
        Step(files=holds(SECOND._replace(number=3), new), lines=[goes(SECOND, 3, entry="BOOK-3")])], "BOOK-3.2"),
        several("First", "Second", at="BOOK-3.2"), "BOOK-3.2", "BOOK-3.3")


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


def tomes(section: Section) -> dict[str, str]:
    return book(row(section, entry="TOME-1 — Engine"), row(Section(2, "Another"), entry="TOME-2 — Beside"))


TO_TOME = [configures(replaces('prefix = "BOOK"', 'prefix = "TOME"'), files=tomes(SECOND)), synced,
           Step(files=tomes(SECOND._replace(number=3)), lines=[goes(SECOND, 3, entry="TOME-1")])]


def test_a_section_is_read_in_its_row_headed_in_a_former_prefix(world):
    # refs: ADR-33.2.6.1
    judged(world, followed(world, [Step(files=book(row(FIRST), BESIDE)), Step(files=MINE), *TO_TOME], "TOME-1.2"),
           several("First", "Second", at="TOME-1.2"), "TOME-1.2", "TOME-1.3")


@pytest.mark.parametrize("changed", [False, True], ids=["the prefix kept", "the prefix changed to it"])
def test_a_section_is_read_in_its_row_whose_heading_its_own_later_prefix_would_read_as_an_id(world, changed):
    # refs: AC-draft-17c682-1, ADR-33.2.6.1
    """The row was headed `TOME-7 — support`, a text while the prefix was `BOOK`."""
    text = "TOME-7 — support"
    steps = [renames(SECOND, entry=text, key="tome-7-support"), synced,
             Step(files=book(row(FIRST, entry=text), BESIDE)), Step(files=book(row(SECOND, entry=text), BESIDE)),
             renames(SECOND, entry="BOOK-1 — Engine", key="BOOK-1"), synced]
    entry = "TOME-1" if changed else "BOOK-1"
    judged(world, followed(world, [*steps, *(TO_TOME if changed else [leaves(SECOND)])], f"{entry}.2"),
           several("First", "Second", at=f"{entry}.2"), f"{entry}.2", f"{entry}.3")


@pytest.mark.parametrize("taken", [False, True], ids=["a confirm line", "a section line"])
def test_a_line_written_in_a_former_prefix_still_speaks_of_its_section(world, taken):
    # refs: ADR-33.2.6.1
    """The section was renamed and edited under the first prefix, with its `confirm` line; or replaced by another of its
    title, its `section` line saying that it was dropped. The Moves file still holds the line as it was written."""
    now, line = (ANEW, goes(SECOND, "-", "")) if taken else (OTHER, confirms(SECOND, "Deux"))
    in_rec = {ENGINE_FILE: document(now, entry=REC)}
    scopes = followed(world, [
        Step([now], [line]), configures(replaces(ADR_PREFIX, REC_PREFIX), files=in_rec), synced,
        Step(files={ENGINE_FILE: document(now._replace(number=3), entry=REC),
                    fh.MOVES: line + goes(now, 3, entry="REC-1")})], "REC-1.2")
    judged(world, scopes, several("Second", at="REC-1.2") if taken else None, "REC-1.2", "REC-1.3")


def test_a_section_is_read_at_a_path_that_only_a_relink_line_written_in_a_former_prefix_names(world):
    # refs: ADR-33.2.6.1
    """The line was left behind, as `tessr sync` had not recorded it, and is there again after the prefix changed."""
    b = place("b")
    line = f"relink\t@-1\t{b}\n"
    scopes = followed(world, [
        relinks(ENGINE_FILE, b, FIRST, FOURTH), Step(files={b: None, ENGINE_FILE: document(SECOND), fh.MOVES: ""}),
        *TO_REC, REC_LEAVES._replace(lines=[line, *REC_LEAVES.lines])], "REC-1.2")
    assert places_recorded(world, scopes) == {spelled("@-1.md")}
    judged(world, scopes, several("First", "Second", at="REC-1.2"), "REC-1.2", "REC-1.3")


# -- random histories, against an oracle ---------------------------------------------------------------------------

FILES, ROWS, COMMITS = 200, 100, 9


@pytest.mark.parametrize("seed, former", [(1, ()), (2, (3, 4))], ids=["one prefix", "a former prefix between"])
def test_fix_proves_what_an_oracle_of_the_rule_proves_over_random_histories(world, seed, former):
    # refs: ADR-33.2.6.1
    """One `pub` whose Entries, `FILES` with a file and `ROWS` in rows of one, each have a history of their own in the
    same commits, and one `tessr fix` over a file that cites the section `.2` of each: all judged by one read."""
    rng = random.Random(seed)
    parents = rule.graph(rng, COMMITS)
    histories = {entry: rule.drawn(rng, parents, Section(2, rng.choice(rule.TITLES), rng.choice(rule.BODIES)), row,
                                   bool(former) and not row)
                 for prefix, count, row in (("@", FILES, False), ("BOOK", ROWS, True))
                 for entry in (f"{prefix}-{number}" for number in range(3, 3 + count))}
    scopes = rule.many(world, parents, histories, former)
    cited = {spelled(f"pub::{entry}.2"): history for entry, history in histories.items()}
    refused = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    offered = {error["found"]: error["location"] for error in refused
               if error["code"] == "E-CITE-STALE" and error["next"].endswith("tessr fix")}
    expected = {address for address in offered if rule.unproved(cited[address]) is None}
    for rows, count in ((False, FILES), (True, ROWS)):
        part = {address for address in offered if cited[address].row is rows}
        assert len(part) / 5 < len(part & expected) < len(part) * 4 / 5 and len(part) > count / 3, \
            f"{len(part)} rewrites offered, {len(part & expected)} proved: the histories tell no rule from another"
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
