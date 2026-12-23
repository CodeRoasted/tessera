"""AC-draft-afeeb4-4 (ADR-33.2.3, ADR-33.2.4): a Scope's store counts only for the URL it was fetched from. What
`check` says while the table names another URL, what the next fetch brings, and what the records beside the store say.
The reads of the other commands are in `test_scopes_source_reads.py`, a store that records no URL in
`test_scopes_source_history.py`.

A test named `control` is green on the build before the criterion, and must stay so. Each test runs its commands
through one engine, which lives across the change of the URL, unless it says otherwise."""

from __future__ import annotations

import pytest

from support.scopes import CITING, landed, spelled
from support.scopesources import (ALL_RESOLVE, AT_OTHER, AT_PUB, CONFIG, DOWN, MIRROR, OTHER, PUB, SAME_REPOSITORY,
                                  UNFETCHED, back_in_reach, counts_as, failed_record, land, moved_past_every_build,
                                  never_fetched, offline, out_of_reach, point, said, scope_notices, sources_fixture,
                                  store_of, store_tip, table, tip_of, unpoint, with_table)
from support.view import ok
from support.world import remove_tree


@pytest.fixture
def sources(world):
    return sources_fixture(world)


def fetched(world, clone, *verb: str) -> str:
    return ok(world.tessr(clone, *(verb or ("system", "fetch"))), " ".join(verb) or "system fetch").out


def unread(tip: str) -> str:
    return f"its configuration at {tip[:12]} is schema 99, which this build does not read"


# -- offline ----------------------------------------------------------------------------------------------------------

def test_control_the_fixture_s_store_is_judged_at_pub_s_tip(world, sources):
    # refs: AC-draft-afeeb4-4
    counts_as(world, sources, PUB, offline(world, sources.priv))


@pytest.mark.parametrize("change", ["edited in place", "removed, landed and added again", *SAME_REPOSITORY, "a mirror"])
def test_a_store_of_another_url_is_no_store(world, sources, change):
    # refs: AC-draft-afeeb4-4, ADR-33.2.4
    """With no fetch since: the working tree, then the staged tree, which the hook judges, then a fresh engine."""
    assert offline(world, sources.priv).verdicts == AT_PUB, "one engine answers before the change and after it"
    if change.startswith("removed"):
        unpoint(world, sources.priv)
    point(world, sources.priv, {**SAME_REPOSITORY, "a mirror": MIRROR}.get(change, OTHER))
    never_fetched(world, sources.priv)
    never_fetched(world, sources.priv, "--tree", "staged")
    ok(world.tessr(sources.priv, "system", "engine", "stop"), "engine stop")
    never_fetched(world, sources.priv)
    assert store_tip(world, sources.priv) == tip_of(world, sources.remote(PUB)), "no check above fetched"


def test_control_the_same_url_removed_and_added_again_keeps_its_store(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.4
    unpoint(world, sources.priv)
    gone = world.tessr(sources.priv, "check", "--fetched", "--json").json()
    assert {error["code"] for error in gone["errors"]} == {"E-CITE-SCOPE"}, gone["errors"]
    point(world, sources.priv, PUB)
    counts_as(world, sources, PUB, offline(world, sources.priv))


def test_the_url_written_back_with_no_fetch_between_counts_again(world, sources):
    # refs: AC-draft-afeeb4-4
    point(world, sources.priv, OTHER)
    never_fetched(world, sources.priv)
    point(world, sources.priv, PUB)
    counts_as(world, sources, PUB, offline(world, sources.priv))


def test_a_url_written_back_after_the_other_was_fetched_finds_no_store(world, sources):
    # refs: AC-draft-afeeb4-4
    """The first fetch that succeeds replaces the store: what it held of `pub` answers no more."""
    point(world, sources.priv, OTHER)
    fetched(world, sources.priv)
    counts_as(world, sources, OTHER, offline(world, sources.priv))
    point(world, sources.priv, PUB)
    never_fetched(world, sources.priv)
    counts_as(world, sources, PUB, said(world, sources.priv))


def test_control_a_table_edited_with_its_url_unchanged_keeps_its_store(world, sources):
    # refs: AC-draft-afeeb4-4
    """The URL alone is compared: the table written in another form, in a commit that changes another key too."""
    with_table(sources.priv, "")
    path = sources.priv / CONFIG
    path.write_bytes(path.read_bytes() + f"\n[scopes]\npub = {{ url = '{PUB}' }}  # {OTHER}\n".encode())
    land(world, sources.priv, "the table in another form")
    counts_as(world, sources, PUB, offline(world, sources.priv))


# -- the next command that may fetch -------------------------------------------------------------------------------------

def test_the_first_check_after_the_change_fetches_the_other_repository(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.4
    """No finding at the old store asks for the fetch: every Citation resolves in `pub`, and one is refused in `other`.
    The answer is a fresh clone's."""
    landed(world, sources.priv, {CITING: ALL_RESOLVE}, "every id resolves in pub")
    assert offline(world, sources.priv).verdicts[0] == 0
    point(world, sources.priv, OTHER)
    found = said(world, sources.priv)
    tip = tip_of(world, sources.remote(OTHER))
    assert (found.verdicts[1], found.tip) == ([("E-CITE-SECTION", spelled("pub::@-1.2"))], tip), found.item
    fresh = world.clone(sources.remotes / "priv.git", "fresh")
    first = said(world, fresh)
    assert (first.verdicts, first.item) == (found.verdicts, found.item)
    text = world.tessr(sources.priv, "check")
    assert f"scope pub at {tip[:12]}, ledgers {found.item['ledgers']}" in text.out.splitlines(), text.out


@pytest.mark.parametrize("url", [OTHER, MIRROR], ids=["other", "a mirror"])
@pytest.mark.parametrize("verb", [("check",), ("system", "fetch"), ("sync",)], ids=" ".join)
def test_control_a_fetch_from_the_new_url_counts_for_it(world, sources, verb, url):
    # refs: AC-draft-afeeb4-4
    """`mirror` moves no ref of the store, and is recorded all the same."""
    point(world, sources.priv, url)
    before = world.git(store_of(world, sources.priv), "for-each-ref", "refs/tessera/")
    world.tessr(sources.priv, *verb)
    assert (world.git(store_of(world, sources.priv), "for-each-ref", "refs/tessera/") == before) == (url == MIRROR)
    counts_as(world, sources, url, offline(world, sources.priv))
    ok(world.tessr(sources.priv, "system", "engine", "stop"), "engine stop")
    counts_as(world, sources, url, offline(world, sources.priv))


@pytest.mark.parametrize("verb", [("check",), ("system", "fetch"), ("resolve", spelled("pub::@-1")),
                                  ("brief", spelled("pub::@-1"))], ids=lambda verb: verb[0])
def test_a_mirror_answers_an_engine_that_said_never_fetched(world, sources, verb):
    # refs: AC-draft-afeeb4-4
    """The one thing the fetch changes is the record: the answer kept before it is given no more."""
    point(world, sources.priv, MIRROR)
    never_fetched(world, sources.priv)
    world.tessr(sources.priv, *verb)
    counts_as(world, sources, MIRROR, offline(world, sources.priv))


# -- a fetch that brings nothing ----------------------------------------------------------------------------------------

FAILING = "tessr: notice[scope]: pub: 4 citations unverified: fetching failed ("


def test_a_fetch_that_fails_leaves_no_tip_of_the_old_url(world, sources):
    # refs: AC-draft-afeeb4-4
    point(world, sources.priv, DOWN)
    first = world.tessr(sources.priv, "check")
    assert first.code == 0, first.out + first.err
    for out in (first.out, world.tessr(sources.priv, "check", "--fetched").out):
        (notice,) = scope_notices(out)
        assert notice.startswith(FAILING) and "judged at its last" not in out, out
        assert "scope pub not fetched" in out.splitlines(), out
    found = offline(world, sources.priv)
    assert (found.verdicts, found.tip) == (UNFETCHED, None), found.item
    assert found.item["failed"] and found.item["retry"], "the failure is the new URL's own"
    for verb in (("system", "fetch"), ("sync",)):
        out = fetched(world, sources.priv, *verb)
        assert "judged at its last" not in out and "kept at" not in out, out


def test_a_tip_of_the_new_url_this_build_cannot_read_leaves_no_tip_of_the_old_one(world, sources):
    # refs: AC-draft-afeeb4-4
    tip = moved_past_every_build(world, sources.remote(OTHER))
    point(world, sources.priv, OTHER)
    first = world.tessr(sources.priv, "check")
    assert first.code == 0, first.out + first.err
    assert scope_notices(first.out) == [f"tessr: notice[scope]: pub: {unread(tip)}; 4 citations unverified"], first.out
    found = offline(world, sources.priv)
    assert (found.verdicts, found.tip, found.item["unread"]["tip"]) == (UNFETCHED, None, tip), found.item
    for verb in (("system", "fetch"), ("sync",)):
        out = fetched(world, sources.priv, *verb)
        assert f"scope pub: {unread(tip)}" in out.splitlines() and "kept at" not in out, out
    (item,) = ok(world.tessr(sources.priv, "system", "fetch", "--json"), "fetch").json()["scopes"]
    assert item["kept"] is None, item


@pytest.mark.parametrize("brings", ["nothing", "a tip kept out"])
def test_a_fetch_that_replaced_nothing_leaves_the_record_to_the_old_url(world, sources, brings):
    # refs: AC-draft-afeeb4-4
    """The new URL never counts; the old one, written back, counts at once, and nothing of the other URL's fetch is
    told."""
    if brings == "a tip kept out":
        moved_past_every_build(world, sources.remote(OTHER))
    else:
        out_of_reach(sources.remote(OTHER))
    point(world, sources.priv, OTHER)
    for _ in range(2):
        fetched(world, sources.priv)
    assert (offline(world, sources.priv).verdicts, offline(world, sources.priv).tip) == (UNFETCHED, None)
    point(world, sources.priv, PUB)
    found = offline(world, sources.priv)
    counts_as(world, sources, PUB, found)
    assert (found.item["failed"], found.item["unread"]) == (None, None), found.item
    text = world.tessr(sources.priv, "check", "--fetched")
    assert scope_notices(text.out) == [], text.out


# -- the records beside the store ---------------------------------------------------------------------------------------

STORE = pytest.mark.parametrize("held", [True, False], ids=["a store held", "no store"])
READS = pytest.mark.parametrize("verb", [("check",), ("resolve", spelled("pub::@-1")), ("brief", spelled("pub::@-1"))],
                                ids=lambda verb: verb[0])


@STORE
@READS
def test_a_failure_of_the_old_url_delays_no_fetch_of_the_new_one(world, sources, held, verb):
    # refs: AC-draft-afeeb4-4
    if not held:
        remove_tree(store_of(world, sources.priv))
    out_of_reach(sources.remote(PUB))
    fetched(world, sources.priv)
    assert failed_record(world, sources.priv).exists(), "the failure is recorded, seconds ago"
    point(world, sources.priv, OTHER)
    never_fetched(world, sources.priv)
    world.tessr(sources.priv, *verb)
    assert store_tip(world, sources.priv) == tip_of(world, sources.remote(OTHER)), f"{verb[0]} waited for the old URL"
    counts_as(world, sources, OTHER, offline(world, sources.priv))


@STORE
@READS
def test_a_tip_of_the_old_url_kept_out_is_told_by_no_command_and_delays_none(world, sources, held, verb):
    # refs: AC-draft-afeeb4-4
    if not held:
        remove_tree(store_of(world, sources.priv))
    tip = moved_past_every_build(world, sources.remote(PUB))
    assert unread(tip) in fetched(world, sources.priv)
    point(world, sources.priv, OTHER)
    never_fetched(world, sources.priv)
    first = world.tessr(sources.priv, *verb)
    assert "schema 99" not in first.out + first.err, first.out + first.err
    assert store_tip(world, sources.priv) == tip_of(world, sources.remote(OTHER)), f"{verb[0]} fetched nothing"
    counts_as(world, sources, OTHER, offline(world, sources.priv))


def test_control_a_failure_of_the_url_in_force_still_delays_and_ends_with_the_next_fetch(world, sources):
    # refs: AC-draft-afeeb4-4
    """The record is dropped for its URL alone: after the change, the new URL's own failure holds for its ten minutes."""
    point(world, sources.priv, OTHER)
    out_of_reach(sources.remote(OTHER))
    fetched(world, sources.priv)
    back_in_reach(sources.remote(OTHER))
    held = world.tessr(sources.priv, "check")
    assert "not fetched again until " in "".join(scope_notices(held.out)), held.out
    assert store_tip(world, sources.priv) == tip_of(world, sources.remote(PUB)), "a check fetched within ten minutes"
    fetched(world, sources.priv)
    counts_as(world, sources, OTHER, offline(world, sources.priv))


# -- several scopes, several worktrees ------------------------------------------------------------------------------------

def test_two_scopes_that_exchange_their_urls_are_both_fetched_again(world, sources):
    # refs: AC-draft-afeeb4-4
    """Each URL is still one the configuration declares, and one a store was fetched from: only of the other scope."""
    with_table(sources.priv, table(OTHER, "lib"), "lib")
    landed(world, sources.priv, {"docs/lib.md": "# Lib\n\nSee lib::@-1.2.\n", CITING: ALL_RESOLVE}, "priv cites lib")
    fetched(world, sources.priv)
    assert [offline(world, sources.priv).answer["scopes"][scope]["tip"] for scope in ("lib", "pub")] == \
        [tip_of(world, sources.remote(url)) for url in (OTHER, PUB)]
    with_table(sources.priv, table(PUB, "lib"), "lib")
    with_table(sources.priv, table(OTHER))
    land(world, sources.priv, "lib and pub exchange their repositories")
    found = offline(world, sources.priv)
    assert (found.verdicts[:2], len(found.answer["unverified"])) == ((0, []), 4), found.answer["scopes"]
    assert [found.answer["scopes"][scope]["tip"] for scope in ("lib", "pub")] == [None, None], found.answer["scopes"]
    again = said(world, sources.priv)
    assert again.verdicts[1] == [("E-CITE-SECTION", spelled("pub::@-1.2"))], again.answer["errors"]
    assert [again.answer["scopes"][scope]["tip"] for scope in ("lib", "pub")] == \
        [tip_of(world, sources.remote(url)) for url in (PUB, OTHER)]


def linked(world, sources, url: str):
    """A linked worktree of `priv` on a branch whose one commit, not landed, gives `pub` the URL `url`; its store
    fetched."""
    side = sources.remotes / "linked"
    world.git(sources.priv, "worktree", "add", "-q", "-b", "side", str(side))
    world.clones.append(side)
    with_table(side, table(url))
    world.git(side, "add", "-A")
    world.git(side, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "the branch names another repository")
    fetched(world, side)
    return side


def test_control_a_branch_s_own_url_moves_no_store(world, sources):
    # refs: AC-draft-afeeb4-4
    """The table is the Default branch's (ADR-1.2): a linked worktree whose branch names `other` fetches, records and
    judges at the landed URL, and so does the clone beside it."""
    side = linked(world, sources, OTHER)
    for clone in (side, sources.priv):
        found = offline(world, clone)
        assert (found.verdicts[2], found.tip) == (AT_PUB[2], tip_of(world, sources.remote(PUB))), (clone, found.item)


def test_a_change_landed_from_one_worktree_ends_the_store_of_the_other(world, sources):
    # refs: AC-draft-afeeb4-4
    side = linked(world, sources, OTHER)
    world.git(side, "push", "-q", "origin", "side:main")
    for clone in (side, sources.priv):
        assert (offline(world, clone).verdicts, offline(world, clone).tip) == (UNFETCHED, None), clone
    fetched(world, side)
    assert offline(world, side).verdicts == AT_OTHER
    assert offline(world, sources.priv).verdicts == UNFETCHED, "each worktree holds a store of its own"
