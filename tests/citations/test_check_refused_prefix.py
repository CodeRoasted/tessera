"""AC-draft-afeeb4-1 (ADR-1.2, ADR-8.2): while a Registry's prefix is refused, no rewrite writes a Citation in it, and the
finding says what settles it."""

from __future__ import annotations

import pytest

from support.landed import DEC, HEAD, config, land, ran
from support.prefixes import (MOVED, NOTED, ONE, OPENING, PLAN, RELAXED, TWO, at, commit, drafted, green, judged, prefix,
                              prefixed, read, verdicts, withdrawn)
from support.scratch import scratch_ledgers, transplanted
from support.world import write_lf

BOTH = "See DEC-1.\n\nSee NOTE-1.\n"
REFUSED = "registries.dec.prefix"
SETTLE = f"settle {REFUSED} first, as its own finding says, then check again: tessr check"
MAY_TAKE = "an address in a prefix registry dec may take"
WAITS = ("E-CITE-STALE", f"{PLAN}:1:5", ())
OTHERS = ("E-CITE-STALE", f"{PLAN}:3:5", ("MEMO-1",))


def refused(world, plan: str = BOTH, **options):
    """The prefix fixture under the refused change: `note` given `MEMO`, and `dec` the `NOTE` it leaves, uncommitted."""
    repo = prefixed(world, plan, **options)
    prefix(repo, "note", "MEMO")
    prefix(repo, "dec", "NOTE")
    return repo


def test_a_citation_waits_while_its_registry_s_prefix_is_refused(world):
    # refs: AC-draft-afeeb4-1, ADR-1.2, ADR-8.2
    repo = refused(world)
    found = judged(world, repo)
    assert ("E-CONVERGE-PREFIX", REFUSED) in [(each.code, each.location) for each in found]
    assert [each.verdict for each in found if each.location.startswith(PLAN)] == [WAITS, OTHERS]
    said = found[0]
    assert (said.message, said.expected, said.next) == (
        "DEC-1 is written in DEC, a former prefix of registry dec, whose prefix NOTE is refused at "
        "registries.dec.prefix", MAY_TAKE, SETTLE)


def test_fix_writes_the_other_registry_s_rewrite_alone(world):
    # refs: AC-draft-afeeb4-1
    repo = refused(world)
    planned = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert [item["new"] for each in planned["rewrites"] for item in each["rewrites"]] == ["MEMO-1"]
    for _ in range(2):
        assert world.tessr(repo, "fix").code == 1
        assert read(repo) == "See DEC-1.\n\nSee MEMO-1.\n"


@pytest.mark.parametrize("chosen", ["LAW", "DEC"])
def test_another_prefix_leads_out(world, chosen):
    # refs: AC-draft-afeeb4-1
    repo = refused(world)
    world.tessr(repo, "fix")
    prefix(repo, "dec", chosen)
    if chosen == "LAW":
        assert verdicts(world, repo) == [("E-CITE-STALE", f"{PLAN}:1:5", ("LAW-1",))]
        ran(world.tessr(repo, "fix"))
    green(world, repo)
    assert read(repo) == f"See {chosen}-1.\n\nSee MEMO-1.\n"


@pytest.mark.parametrize("chosen", ["NOTE", "LAW"])
def test_a_token_in_the_refused_prefix_is_its_owner_s(world, chosen):
    # refs: AC-draft-afeeb4-1
    """Written during the refused change, and read then, or once another prefix is chosen."""
    repo = refused(world)
    write_lf(repo / PLAN, BOTH + "\nSee NOTE-1.\n")
    prefix(repo, "dec", chosen)
    first = () if chosen == "NOTE" else ("LAW-1",)
    assert verdicts(world, repo) == [("E-CITE-STALE", f"{PLAN}:1:5", first), OTHERS,
                                     ("E-CITE-STALE", f"{PLAN}:5:5", ("MEMO-1",))]


def test_every_token_of_the_registry_waits(world):
    # refs: AC-draft-afeeb4-1
    """A section's, a padded one, an Entry's own id in its title, and a Provisional id."""
    repo = prefixed(world, "See DEC-1.2, and DEC-001.\n", registries=RELAXED,
                    base={TWO: "# DEC-2 — Second\n\nOf no section.\n"})
    world.git(repo, "switch", "-q", "-c", "work")
    draft = drafted(world, repo, "dec", "Third")
    write_lf(repo / "draft.md", f"See {draft}.\n")
    commit(world, repo)
    prefix(repo, "note", "MEMO")
    prefix(repo, "dec", "NOTE")
    stale = sorted(each.verdict for each in judged(world, repo) if each.code == "E-CITE-STALE")
    assert stale == sorted([("E-CITE-STALE", place, ()) for place in (
        f"{PLAN}:1:5", f"{PLAN}:1:18", f"{TWO}:1:3", "draft.md:1:5", f"docs/dec/{draft}.md:1:3")])
    world.tessr(repo, "fix")
    assert world.git(repo, "status", "--porcelain") == "M .tessera/registries.toml"


def test_the_refused_change_is_refused_wherever_it_stands(world):
    # refs: AC-draft-afeeb4-1
    repo = refused(world)
    ran(world.tessr(repo, "setup", "hooks"))
    world.git(repo, "add", "-A")
    before = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "commit", "-q", "-m", "Refused", check=False)
    assert world.git(repo, "rev-parse", "HEAD") == before, "the hook let the refused change through"
    commit(world, repo)
    found = judged(world, repo, "--tree", "HEAD")
    assert ("E-CONVERGE-PREFIX", REFUSED) in [(each.code, each.location) for each in found]
    assert [each.verdict for each in found if each.location.startswith(PLAN)] == [WAITS, OTHERS]


def test_a_prefix_only_a_withdrawn_registry_records_is_written_nowhere(world):
    # refs: AC-draft-afeeb4-1
    repo = prefixed(world, BOTH)
    withdrawn(world, repo)
    prefix(repo, "dec", "NOTE")
    found = judged(world, repo)
    assert [each.verdict for each in found] == [WAITS, ("E-CONVERGE-PREFIX", REFUSED, ())]
    assert found[0].next == SETTLE
    world.tessr(repo, "fix")
    assert read(repo) == BOTH


def test_a_prefix_a_floor_holds_is_refused_as_convergence_refuses_it(world):
    # refs: AC-draft-afeeb4-1, ADR-1.2
    repo = prefixed(world, "See DEC-1.\n")
    withdrawn(world, repo, purged=True)
    prefix(repo, "dec", "NOTE")
    here = judged(world, repo)
    world.git(repo, "add", "-A")
    staged = judged(world, repo, "--tree", "staged")
    world.tessr(repo, "fix")
    assert read(repo) == "See DEC-1.\n"
    land(world, repo)
    error = world.tessr(repo, "setup", "converge", "--json").error()
    assert (error["code"], error["location"]) == ("E-CONVERGE-PREFIX", REFUSED)
    for found in (here, staged):
        assert [each.verdict for each in found] == [WAITS, ("E-CONVERGE-PREFIX", REFUSED, ())]
        assert (found[1].message, found[1].next) == (error["message"], error["next"])
        assert found[0].next == SETTLE


def test_a_moved_section_in_a_prefix_two_ledgers_own_gets_no_rewrite(world):
    # refs: AC-draft-afeeb4-1, ADR-1.2
    """Each Ledger granted `DEC-1` under `DEC` in a repository of its own, and `dec` still declares it."""
    other = DEC.replace("registries.dec", "registries.old").replace("docs/dec", "docs/old")
    ledgers = {key: scratch_ledgers(world, key, HEAD + form, (("mint", key, "One"),))
               for key, form in (("dec", DEC), ("old", other))}
    _, repo = transplanted(world, {ONE: OPENING, "docs/old/OLD-1.md": "# Old\n", PLAN: "See DEC-1.2.\n"},
                           HEAD + DEC + other.replace('"DEC"', '"OLD"'), ledgers)
    write_lf(repo / ONE, MOVED)
    said = at(world, repo, PLAN)
    assert (said.verdict, said.next) == (WAITS, SETTLE)
    world.tessr(repo, "fix")
    assert read(repo) == "See DEC-1.2.\n"


def test_a_prefix_no_ledger_records_is_written_at_once(world):
    # refs: AC-draft-afeeb4-1
    """The control: nothing refuses `LAW`, whatever `note` is given beside it."""
    repo = prefixed(world, BOTH)
    prefix(repo, "note", "MEMO")
    prefix(repo, "dec", "LAW")
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See LAW-1.\n\nSee MEMO-1.\n"
    green(world, repo)
    assert (repo / NOTED).is_file() and 'prefix = "LAW"' in config(repo).read_text("utf-8")
