"""AC-draft-afeeb4-4 (ADR-33.2.3): a store that records no URL, as every store fetched before the record existed. It
counts while no commit of the Default branch's history, as far as the clone holds it and down to the horizon, gave its
Scope another URL, so an upgrade changes no verdict; where one did, it is as never fetched until a fetch succeeds.

The record is deleted by the test (`support.scopesources.forget_url`). A test named `control` is green on the build
before the criterion, which records nothing and counts every store."""

from __future__ import annotations

import pytest

from support.scopesources import (AT_PUB, CONFIG, OTHER, PUB, UNFETCHED, counts_as, failed_record, forget_url, land,
                                  moved_past_every_build, never_fetched, offline, out_of_reach, point,
                                  released_records, said, sources_fixture, store_of, store_tip, table, tip_of, unpoint,
                                  unread_record, with_table)
from support.scopes import spelled
from support.view import ok
from support.world import remove_tree, write_lf


@pytest.fixture
def sources(world):
    """The fixture, its store recording no URL."""
    found = sources_fixture(world)
    forget_url(world, found.priv)
    return found


TOKEN = spelled("pub::@-1")


def fetched(world, clone) -> str:
    return ok(world.tessr(clone, "system", "fetch"), "system fetch").out


def rewritten(clone, old: str, new: str) -> None:
    path = clone / CONFIG
    text = path.read_text("utf-8")
    assert text.count(old) == 1, text
    write_lf(path, text.replace(old, new))


def there_and_back(world, clone) -> None:
    point(world, clone, OTHER)
    point(world, clone, PUB)


# -- no commit gave another URL ----------------------------------------------------------------------------------------

def nothing(world, clone) -> None:
    pass


def removed_and_added_again(world, clone) -> None:
    unpoint(world, clone)
    point(world, clone, PUB)


def written_in_another_form(world, clone) -> None:
    """The same URL as an inline table, `OTHER` standing in a comment: the file's lines change, the URL does not."""
    rewritten(clone, table(PUB), f"\n[scopes]\npub = {{ url = '{PUB}' }}  # not {OTHER}\n")
    land(world, clone, "the table in another form")


def another_scope_s(world, clone) -> None:
    """`lib` is given one URL, then another: no word of `pub`'s."""
    with_table(clone, table(OTHER, "lib"), "lib")
    land(world, clone, "lib is at other")
    with_table(clone, table(PUB, "lib"), "lib")
    land(world, clone, "lib is at pub's URL")


def on_a_branch_alone(world, clone) -> None:
    """A commit of a branch that never landed, and one of the local `main` the remote does not hold."""
    world.git(clone, "switch", "-q", "-c", "side")
    with_table(clone, table(OTHER))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "the branch names other")
    world.git(clone, "push", "-q", "origin", "side")
    world.git(clone, "switch", "-q", "main")
    with_table(clone, table(OTHER))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "not pushed: other")
    with_table(clone, table(PUB))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "not pushed: back")


@pytest.mark.parametrize("change", [nothing, removed_and_added_again, written_in_another_form, another_scope_s,
                                    on_a_branch_alone], ids=lambda change: change.__name__.replace("_", " "))
def test_control_a_store_with_no_url_counts_while_the_history_shows_one_url(world, sources, change):
    # refs: AC-draft-afeeb4-4
    change(world, sources.priv)
    counts_as(world, sources, PUB, offline(world, sources.priv))
    ok(world.tessr(sources.priv, "system", "engine", "stop"), "engine stop")
    counts_as(world, sources, PUB, offline(world, sources.priv))


# -- a commit gave another URL -------------------------------------------------------------------------------------------

def changed(world, clone) -> None:
    point(world, clone, OTHER)


def undone_in_another_form(world, clone) -> None:
    """The other URL stood in an inline table alone."""
    rewritten(clone, table(PUB), f"\n[scopes]\npub = {{ url = '{OTHER}' }}\n")
    land(world, clone, "other, in another form")
    rewritten(clone, f"\n[scopes]\npub = {{ url = '{OTHER}' }}\n", table(PUB))
    land(world, clone, "back")


def landed_by_merges(world, clone) -> None:
    """The change, then its undoing, each landed by the merge of a branch."""
    for name, url in (("away", OTHER), ("back", PUB)):
        world.git(clone, "switch", "-q", "-c", name)
        with_table(clone, table(url))
        world.git(clone, "commit", "-q", "--no-verify", "-am", name)
        world.git(clone, "switch", "-q", "main")
        world.git(clone, "merge", "-q", "--no-ff", "--no-verify", "-m", f"merge {name}", name)
        world.git(clone, "push", "-q", "origin", "main")


@pytest.mark.parametrize("change", [changed, there_and_back, undone_in_another_form, landed_by_merges],
                         ids=lambda change: change.__name__.replace("_", " "))
def test_a_store_with_no_url_is_none_once_a_commit_gave_another(world, sources, change):
    # refs: AC-draft-afeeb4-4
    """Until a fetch succeeds, which ends it: the history is then read no more."""
    assert offline(world, sources.priv).verdicts == AT_PUB, "one engine answers before the change and after it"
    change(world, sources.priv)
    never_fetched(world, sources.priv)
    fetched(world, sources.priv)
    counts_as(world, sources, OTHER if change is changed else PUB, offline(world, sources.priv))


def test_two_stores_with_no_url_whose_scopes_exchanged_theirs_are_none(world, sources):
    # refs: AC-draft-afeeb4-4
    with_table(sources.priv, table(OTHER, "lib"), "lib")
    write_lf(sources.priv / "docs/lib.md", "# Lib\n\nSee lib::Ledger.\n")
    land(world, sources.priv, "priv cites lib")
    fetched(world, sources.priv)
    for url in (PUB, OTHER):
        forget_url(world, sources.priv, url)
    with_table(sources.priv, table(PUB, "lib"), "lib")
    with_table(sources.priv, table(OTHER))
    land(world, sources.priv, "lib and pub exchange their repositories")
    found = offline(world, sources.priv)
    assert (found.verdicts, [found.answer["scopes"][scope]["tip"] for scope in ("lib", "pub")]) == \
        (UNFETCHED, [None, None]), found.answer["scopes"]


def test_control_a_store_that_records_its_url_reads_no_history(world):
    # refs: AC-draft-afeeb4-4
    """The same change and undoing, over a store whose record names the URL in force."""
    sources = sources_fixture(world)
    there_and_back(world, sources.priv)
    counts_as(world, sources, PUB, offline(world, sources.priv))


# -- how far the history goes ----------------------------------------------------------------------------------------------

def horizon(world, clone, commit: str) -> None:
    write_lf(clone / CONFIG, (clone / CONFIG).read_text("utf-8") + f'\n[horizon]\nstart = "{commit}"\n')
    land(world, clone, "the horizon")


def empty(world, clone) -> str:
    world.git(clone, "commit", "-q", "--allow-empty", "--no-verify", "-m", "nothing")
    world.git(clone, "push", "-q", "origin", "main")
    return world.git(clone, "rev-parse", "HEAD")


def test_control_a_url_given_behind_the_horizon_is_not_read(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-6.2
    there_and_back(world, sources.priv)
    horizon(world, sources.priv, empty(world, sources.priv))
    counts_as(world, sources, PUB, offline(world, sources.priv))


def test_a_url_given_after_the_horizon_is_read(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-6.2
    horizon(world, sources.priv, empty(world, sources.priv))
    there_and_back(world, sources.priv)
    never_fetched(world, sources.priv)


@pytest.mark.parametrize("held", [False, True], ids=["cut after the change", "cut before the change"])
def test_a_shallow_clone_reads_the_history_it_holds(world, sources, held):
    # refs: AC-draft-afeeb4-4
    """`check` refuses a shallow clone (`E-CHECK-SHALLOW`), so the read is `resolve` of the staged tree, which fetches
    nothing. Cut after the change, the case is green on the build before the criterion."""
    there_and_back(world, sources.priv)
    empty(world, sources.priv)
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "4" if held else "2", (sources.remotes / "priv.git").as_uri(),
              str(shallow))
    world.clones.append(shallow)
    log = world.git(shallow, "log", "--format=%s").splitlines()
    assert (f"pub is at {OTHER}" in log) == held, log
    ok(world.tessr(shallow, "system", "fetch"), "the shallow clone fetches")
    forget_url(world, shallow)
    found = world.tessr(shallow, "resolve", TOKEN, "--tree", "staged", "--json")
    if held:
        assert found.error()["code"] == "E-SCOPE-UNFETCHED", found.out
    else:
        assert found.code == 0 and found.json()["scope"] == "pub", found.out


# -- the records a build that recorded no URL left --------------------------------------------------------------------------

STORE = pytest.mark.parametrize("held", [True, False], ids=["a store held", "no store"])


@STORE
@pytest.mark.parametrize("record", ["failed", "unread"])
def test_an_older_build_s_record_is_told_by_none_once_a_commit_gave_another_url(world, sources, held, record):
    # refs: AC-draft-afeeb4-4
    """The records of 0.1.0.dev6 name no URL either: as their store, they are of the old one, delay no fetch and are
    told by no command."""
    if not held:
        remove_tree(store_of(world, sources.priv))
    if record == "failed":
        out_of_reach(sources.remote(PUB))
    else:
        moved_past_every_build(world, sources.remote(PUB))
    fetched(world, sources.priv)
    forget_url(world, sources.priv)
    released_records(world, sources.priv)
    assert (failed_record if record == "failed" else unread_record)(world, sources.priv).exists()
    point(world, sources.priv, OTHER)
    never_fetched(world, sources.priv)
    counts_as(world, sources, OTHER, said(world, sources.priv))
    assert store_tip(world, sources.priv) == tip_of(world, sources.remote(OTHER))


@pytest.mark.parametrize("record", ["failed", "unread"])
def test_control_an_older_build_s_record_holds_while_the_history_shows_one_url(world, sources, record):
    # refs: AC-draft-afeeb4-4
    """An upgrade tells what the older build told: the failure, or the tip kept out, beside the verdicts it gave."""
    if record == "failed":
        out_of_reach(sources.remote(PUB))
    else:
        moved_past_every_build(world, sources.remote(PUB))
    fetched(world, sources.priv)
    forget_url(world, sources.priv)
    released_records(world, sources.priv)
    found = offline(world, sources.priv)
    assert found.verdicts == AT_PUB and found.item[record], found.item
