"""AC-draft-6e5bb0-1 (ADR-33.2.3, ADR-33.2.4, ADR-1.2, ADR-6.2): two repositories upgrade Tessera at different times.
This tool judges a foreign tip of a released schema as the release does, and the notice of a tip it cannot read names
what brings a verdict. The release is 0.1.0.dev6, recorded (`support.scopesrecorded`): none runs here.

A test named `control` holds what the build before the criterion already does: it is green there, and must stay so.
Tokens are spelled with `@` for the fixture's prefix (`support.scopes.spelled`)."""

from __future__ import annotations

import pytest

from support.scopesrecorded import (EMPTY_KEPT_OUT, FINDINGS, HELD, HELD_KEPT_OUT, N, NEWER, OLDER, SAID, T, UNVERIFIED,
                                    VERDICTS, after, checked, cites_only_what_holds, cloned, correct, fetched,
                                    fetched_by_another_build, moved_to, moved_to_the_kept_out_tip, notices,
                                    record_of, recorded_scopes, store_tip, tip_of, upgraded)
from support.scopes import spelled
from support.view import ok
from support.world import write_lf

FETCH = "tessr system fetch"
UPGRADE = f"upgrade tessr to a build that reads schema {NEWER}, then {FETCH}"
MOVE = f"move pub's configuration to schema {T} in its own repository, then {FETCH}"
BOTH_CLONES = pytest.mark.parametrize("store", [HELD, None], ids=["the-release-s-store", "fresh"])
"""The clone whose store the release fetched, and a fresh one."""
KEPT_OUT = pytest.mark.parametrize("store", [HELD_KEPT_OUT, EMPTY_KEPT_OUT])
"""The clone where the release kept out `pub` at T, its store holding `pub` at N, and the one whose store holds
nothing."""
READS = (("resolve", spelled("pub::@-1")), ("brief", spelled("pub::@-1")))


@pytest.fixture
def scopes(world):
    return recorded_scopes(world)


def unread(tip: str, schema: int) -> str:
    return f"its configuration at {tip[:12]} is schema {schema}, which this build does not read"


def not_said_unread(out: str, schema: int) -> None:
    assert f"is schema {schema}, which this build does not read" not in out, \
        f"this build reads schema {schema}, and says it does not:\n{out}"


def refused_unfetched(world, clone, following: str) -> list[dict]:
    """`resolve` and `brief` of a Citation of `pub`, each refused `E-SCOPE-UNFETCHED` ending on `following`."""
    out = []
    for argv in READS:
        error = world.tessr(clone, *argv, "--json").error()
        assert (error["code"], error["next"]) == ("E-SCOPE-UNFETCHED", following), (argv, error)
        out.append(error)
    return out


# -- what the release said --------------------------------------------------------------------------------------------

def test_control_the_recorded_release_refuses_the_wrong_id_alone():
    # refs: AC-draft-6e5bb0-1
    """The fixture is the one the criterion describes: a published release of schema N, its one finding at `pub`'s 9."""
    assert SAID["release"].startswith("tessr 0.1.0.dev6,") and N == 14 and N < T, SAID["release"]
    assert FINDINGS == [("E-CITE-UNKNOWN", "docs/notes.md:3:31")]
    assert [(item["token"], item["verdict"]) for item in VERDICTS] == [
        (spelled("pub::@-1"), "verified"), (spelled("pub::@-1.2"), "verified"), (spelled("pub::@-9"), "refused"),
        (spelled("pub::@-2"), "verified")]


def test_control_both_repositories_at_this_schema_give_the_finding_of_the_release(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """What the red tests below ask for is reachable from this fixture: with `pub` upgraded too, the verdicts are the
    release's."""
    moved_to(world, scopes.priv, T)
    moved_to(world, scopes.pub, T)
    code, findings, citations, _ = checked(world, cloned(world, scopes, "fresh"))
    assert (code, findings, citations) == (1, FINDINGS, VERDICTS)


def test_control_a_citing_repository_not_yet_moved_is_still_refused_at_its_schema_key(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """ADR-1.2: a released schema is read at a foreign tip, and judges no tree of this repository."""
    refused = world.tessr(cloned(world, scopes, "old", HELD), "check", "--json")
    assert refused.code == 1, refused.out
    assert [(error["code"], error["location"]) for error in refused.json()["errors"]] == [
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#schema")], refused.out


# -- the citing repository upgrades first -----------------------------------------------------------------------------

@BOTH_CLONES
def test_the_citing_repository_upgrades_first_and_check_gives_the_finding_of_the_release(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    clone = cloned(world, scopes, "clone", store)
    code, findings, citations, pub = checked(world, clone)
    assert (code, findings) == (1, FINDINGS), f"pub's wrong id at schema {N}: exit {code}, findings {findings}, {pub}"
    assert citations == VERDICTS
    said = world.tessr(clone, "check")
    assert notices(said.out + said.err) == [] and said.code == 1, said.out


@BOTH_CLONES
def test_the_reads_answer_at_the_tip_of_a_released_schema(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    clone, tip = cloned(world, scopes, "clone", store), tip_of(world, scopes.pub)
    for argv in (("resolve", spelled("pub::@-1.2")), ("brief", spelled("pub::@-1"))):
        answer = ok(world.tessr(clone, *argv, "--json"), " ".join(argv)).json()
        assert answer["scope_stamp"].startswith(f"scope pub at {tip[:12]}, ledgers "), answer["scope_stamp"]
    error = world.tessr(clone, "resolve", spelled("pub::@-9"), "--json").error()
    assert error["code"] == "E-RESOLVE-UNKNOWN" and "in scope pub at " in error["message"], error


@BOTH_CLONES
def test_system_fetch_fetches_a_tip_of_a_released_schema(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    clone = cloned(world, scopes, "clone", store)
    said = fetched(world, clone)
    assert "scope pub: fetched" in said.splitlines(), said
    assert store_tip(world, clone) == tip_of(world, scopes.pub) and not record_of(clone).exists()


def test_the_next_of_the_wrong_id_is_run_and_ends_on_a_clean_check(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """The correction alone once the run fetched by itself; over a store fetched before it, two arms: the fetch, which
    `pub` has nothing newer for, then the correction."""
    moved_to(world, scopes.priv, T)
    clone, tip = cloned(world, scopes, "clone"), tip_of(world, scopes.pub)
    correction = "correct it to an address pub allocated"
    for argv, following in (((), correction),
                            (("--fetched",), spelled(f"if pub::@-9 was written in pub after its fetch at {tip[:12]}, "
                                                     f"{FETCH}; else {correction}"))):
        found = world.tessr(clone, "check", *argv, "--json").json()["errors"]
        assert [error["next"] for error in found] == [following], (argv, found)
    assert "scope pub: fetched" in fetched(world, clone).splitlines()
    assert checked(world, clone)[:2] == (1, FINDINGS), "the fetch brings no new address"
    correct(clone)
    code, findings, citations, _ = checked(world, clone)
    assert (code, findings, {item["verdict"] for item in citations}) == (0, [], {"verified"})


def test_a_foreign_configuration_of_a_released_schema_holds_its_defects_as_one_of_this_schema(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """ADR-6.2: once mapped, a configuration of N is read as any other. A key neither schema holds leaves the tip
    unreadable for that key, never for its number, and `check` says of N what it says of T. `pub` holds the key from
    its first move on."""
    moved_to(world, scopes.priv, T)
    said = {}
    for schema, defect in ((T, "\n[bogus]\nkey = 1\n"), (N, "")):
        moved_to(world, scopes.pub, schema, defect)
        clone = cloned(world, scopes, f"clone-{schema}")
        code, findings, citations, pub = checked(world, clone)
        assert (code, findings, citations) == (0, [], UNVERIFIED)
        said[schema] = pub["problem"], pub["unread"]
    assert said[T][1] is None and "bogus" in said[T][0], said
    assert said[N] == said[T]


# -- the scope upgrades first -----------------------------------------------------------------------------------------

def kept_out_with_no_tip(world, clone, tip: str, schema: int, following: str) -> None:
    """The four answers of a clone that holds no readable tip of `pub`: `check` exits 0 with the four Citations
    unverified, and its notice, the line of the fetch, `resolve` and `brief` each end on `following`."""
    code, findings, citations, _ = checked(world, clone)
    assert (code, findings, citations) == (0, [], UNVERIFIED)
    said = world.tessr(clone, "check")
    assert after(said.out, f"tessr: notice[scope]: pub: {unread(tip, schema)}; 4 citations unverified") == following
    assert "scope pub not fetched" in said.out.splitlines(), said.out
    assert after(fetched(world, clone), f"scope pub: {unread(tip, schema)}") == following
    refused_unfetched(world, clone, following)


def test_the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade(world, scopes):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, NEWER)
    kept_out_with_no_tip(world, cloned(world, scopes, "fresh"), tip, NEWER, UPGRADE)


def test_control_the_scope_upgrades_first_and_a_fresh_clone_leaves_its_citations_unverified(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """The half of the clause above that holds already: the exit, the verdicts, and the notice's line."""
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, NEWER)
    clone = cloned(world, scopes, "fresh")
    code, findings, citations, _ = checked(world, clone)
    assert (code, findings, citations) == (0, [], UNVERIFIED)
    said = world.tessr(clone, "check").out
    assert notices(said) == [f"tessr: notice[scope]: pub: {unread(tip, NEWER)}; 4 citations unverified"], said


@pytest.mark.parametrize("by", ["the-release", "this-tool"])
def test_the_scope_upgrades_first_and_a_clone_that_holds_a_readable_tip_judges_there(world, scopes, by):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    readable = tip_of(world, scopes.pub)
    clone = cloned(world, scopes, "clone", HELD if by == "the-release" else None)
    if by == "this-tool":
        said = fetched(world, clone)
        assert "scope pub: fetched" in said.splitlines(), said
    tip = moved_to(world, scopes.pub, NEWER)
    code, findings, citations, _ = checked(world, clone)
    assert (code, findings, citations) == (1, FINDINGS, VERDICTS), f"judged at the tip held, of schema {N}"
    said = world.tessr(clone, "check").out
    notice = f"tessr: notice[scope]: pub: {unread(tip, NEWER)}; judged at its last readable fetch, {readable[:12]}"
    assert after(said, notice) == UPGRADE
    assert after(fetched(world, clone), f"scope pub: kept at {readable[:12]}: {unread(tip, NEWER)}") == UPGRADE


def test_the_next_of_a_newer_scope_is_run_and_brings_the_verdict(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """The upgrade the `next:` asks for, a build that reads K, then the fetch it names, run as printed. `priv` is still
    at T there, and the criterion does not say what that fetch answers: it fetches, or it is refused for `priv`'s own
    schema and for nothing else. With `priv` moved to K too, the same fetch brings the verdict at `pub`'s new tip."""
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, NEWER)
    clone = cloned(world, scopes, "clone")
    said = world.tessr(clone, "check").out
    following = after(said, f"tessr: notice[scope]: pub: {unread(tip, NEWER)}; 4 citations unverified")
    assert following == UPGRADE
    build = upgraded(world, NEWER)
    first = world.tessr(clone, "system", "fetch", "--json", env=build)
    assert first.code == 0 or [error["code"] for error in first.error()] == ["E-CONFIG-SCHEMA"], first.out + first.err
    moved_to(world, scopes.priv, NEWER)
    world.git(clone, "pull", "-q", "--ff-only")
    assert "scope pub: fetched" in fetched(world, clone, build).splitlines()
    code, findings, citations, pub = checked(world, clone, env=build)
    assert (code, findings, citations, pub["tip"]) == (1, FINDINGS, VERDICTS, tip)


# -- the upgrade is enough: the record of a tip kept out ---------------------------------------------------------------

@KEPT_OUT
def test_the_upgrade_is_enough_and_the_first_check_judges_the_tip_the_release_kept_out(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    tip = moved_to_the_kept_out_tip(world, scopes)
    clone = cloned(world, scopes, "clone", store)
    assert record_of(clone).read_text("utf-8").split() == [tip, str(SAID["next"])], "the release's own record"
    said = world.tessr(clone, "check")
    not_said_unread(said.out, SAID["next"])
    assert said.code == 1 and "docs/notes.md:3:31" in said.err + said.out, said.out + said.err
    assert notices(said.out) == [] and f"scope pub at {tip[:12]}, ledgers " in said.out, said.out
    assert not record_of(clone).exists(), "the record outlived the upgrade"
    assert checked(world, clone)[:3] == (1, FINDINGS, VERDICTS)


def outlived_by_nothing(world, scopes, store: str, argv: tuple[str, ...]) -> None:
    """ADR-33.2.3: the first `check`, `brief` or `resolve` that cites the scope fetches it, whatever its store holds.
    `priv` holds no wrong id here, so no finding asks for the fetch: the record alone does."""
    cites_only_what_holds(world, scopes)
    moved_to(world, scopes.priv, T)
    tip = moved_to_the_kept_out_tip(world, scopes)
    clone = cloned(world, scopes, "clone", store)
    said = world.tessr(clone, *argv)
    assert said.code == 0, said.out + said.err
    not_said_unread(said.out + said.err, SAID["next"])
    assert store_tip(world, clone) == tip, f"{argv[0]} fetched nothing: the store is where the release left it"
    assert not record_of(clone).exists(), "the record outlived the upgrade"


@KEPT_OUT
def test_no_record_written_before_an_upgrade_outlives_its_first_check(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    outlived_by_nothing(world, scopes, store, ("check",))


@KEPT_OUT
@pytest.mark.parametrize("argv", READS, ids=lambda argv: argv[0])
def test_control_no_record_written_before_an_upgrade_outlives_its_first_read(world, scopes, store, argv):
    # refs: AC-draft-6e5bb0-1
    """Green before the criterion for a reason the criterion removes: a build with no reader of N refuses the store's
    tip, and that refusal asks for the fetch. A build that reads N answers at that tip, and must fetch all the same."""
    outlived_by_nothing(world, scopes, store, argv)


def test_the_record_of_a_build_that_did_not_read_the_released_schema_does_not_outlive_it(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """The same record, of the released schema N: the one a build of T with no reader of N writes for `pub`'s tip."""
    moved_to(world, scopes.priv, T)
    clone, tip = cloned(world, scopes, "clone"), tip_of(world, scopes.pub)
    record_of(clone).parent.mkdir(parents=True)
    write_lf(record_of(clone), f"{tip} {N}\n")
    said = world.tessr(clone, "check")
    not_said_unread(said.out, N)
    assert not record_of(clone).exists(), "the record outlived the upgrade"
    assert checked(world, clone)[:3] == (1, FINDINGS, VERDICTS)


@KEPT_OUT
def test_a_record_older_than_the_upgrade_is_not_told_when_the_fetch_fails(world, scopes, store):
    # refs: AC-draft-6e5bb0-1
    """ADR-33.2.3: the record holds only while this build cannot read that schema, so with the remote gone the notice
    names the failed fetch and never says of this build's own schema that the build does not read it."""
    moved_to(world, scopes.priv, T)
    clone = cloned(world, scopes, "clone", store)
    scopes.pub.rename(scopes.pub.with_name("gone.git"))
    for argv in (("check",), ("check", "--fetched")):
        said = world.tessr(clone, *argv).out
        not_said_unread(said, SAID["next"])
    assert checked(world, clone)[3]["unread"] is None
    (notice,) = notices(world.tessr(clone, "check").out)
    assert "fetching failed (" in notice, notice


# -- an older schema no release has carried ----------------------------------------------------------------------------

ANOTHER_BUILD = pytest.mark.parametrize("another", [False, True], ids=["fresh", "another-build-s-store"])


@ANOTHER_BUILD
def test_an_older_schema_no_release_carried_stays_unverified_and_names_the_scope_s_own_move(world, scopes, another):
    # refs: AC-draft-6e5bb0-1
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, OLDER)
    clone = cloned(world, scopes, "clone")
    if another:
        fetched_by_another_build(world, scopes, clone)
    kept_out_with_no_tip(world, clone, tip, OLDER, MOVE)


@ANOTHER_BUILD
def test_control_an_older_schema_no_release_carried_is_judged_by_no_reader(world, scopes, another):
    # refs: AC-draft-6e5bb0-1
    """The half of the clause above that holds already: a reader of N reads N alone."""
    moved_to(world, scopes.priv, T)
    moved_to(world, scopes.pub, OLDER)
    clone = cloned(world, scopes, "clone")
    if another:
        fetched_by_another_build(world, scopes, clone)
    assert checked(world, clone)[:3] == (0, [], UNVERIFIED)


@pytest.mark.parametrize("schema", [OLDER, NEWER])
def test_the_fetch_never_names_one_commit_twice(world, scopes, schema):
    # refs: AC-draft-6e5bb0-1
    """A tip in the store that this build cannot read counts as none: the fetch keeps nothing at it."""
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, schema)
    clone = cloned(world, scopes, "clone")
    fetched_by_another_build(world, scopes, clone)
    for verb in (("system", "fetch"), ("sync",)):
        said = ok(world.tessr(clone, *verb), " ".join(verb)).out
        (line,) = [line for line in said.splitlines() if line.startswith("scope pub:")]
        assert line.count(tip[:12]) == 1, f"tessr {' '.join(verb)}: {line}"


def test_a_newer_tip_another_build_fetched_counts_as_none(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """ADR-33.2.3: every answer over such a store is the one of a store with no readable tip."""
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, NEWER)
    clone = cloned(world, scopes, "clone")
    fetched_by_another_build(world, scopes, clone)
    kept_out_with_no_tip(world, clone, tip, NEWER, UPGRADE)


def test_the_next_of_an_older_scope_is_run_and_brings_the_verdict(world, scopes):
    # refs: AC-draft-6e5bb0-1
    """`pub`'s configuration moved to T in its own repository, then the fetch: `pub` is judged at its new tip."""
    moved_to(world, scopes.priv, T)
    tip = moved_to(world, scopes.pub, OLDER)
    clone = cloned(world, scopes, "clone")
    said = world.tessr(clone, "check").out
    assert after(said, f"tessr: notice[scope]: pub: {unread(tip, OLDER)}; 4 citations unverified") == MOVE
    moved = moved_to(world, scopes.pub, T)
    assert "scope pub: fetched" in fetched(world, clone).splitlines()
    code, findings, citations, pub = checked(world, clone)
    assert (code, findings, citations, pub["tip"]) == (1, FINDINGS, VERDICTS, moved)
