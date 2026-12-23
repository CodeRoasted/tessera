"""AC-draft-9c0c28-1, the refusal of a schema bump that carries several changes, and the bump that repairs what it
raises (ADR-8.2). One change gives the finding and its `next:` names them all, the bump first and the start last; each
`next:` is walked as printed (`support.splitnext`), its commits through the commit hook."""

from __future__ import annotations

import pytest

from support.keyclasses import (TITLE, Change, base, changed, directory, held, judged, land, only, repository, stage)
from support.splitnext import BUMP, FIX_FIRST, follow, names, split
from support.upgrade import BASELINE_AT, CONFIG, RELEASED, TOOL, UNRELEASED, clean

OLD = RELEASED[-1]
START_AT = f"{CONFIG}#horizon.start"
BASELINE, START, POLICY = "identity.baseline", "horizon.start", "registries.firm.cite_policy"
STRICT_REMOVED = Change(POLICY)
MOVED = Change("registries.dec.storage.path", "docs/decisions")
FOLDER = {"dec": ("docs/dec", "docs/decisions")}
SPOKEN = {"the move of the horizon": START, "the cite_policy of registry firm": POLICY}
"""The words a part names a key in, where they are not the key."""


def raised(repo) -> dict:
    return {**held(repo), "schema": TOOL}


def spoken(line: str) -> list[list[str]]:
    """The parts of a `next:`, in order, each as the keys it names."""
    return [[SPOKEN.get(name, name) for name in names(part)] for part in split(line)[1]]


def one(repo, code: str, location: str) -> str:
    """The `next:` of the one finding of the staged tree, C2 not run."""
    error = only(repo, code, location)
    assert repo.check("--tree", "staged")["arms_run"] == ["C1"]
    return error["next"]


# -- One bump, one finding --------------------------------------------------------------------------------------------

def test_a_relocation_wins_over_every_other_change_and_names_them(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world, OLD)
    tip = repo.git("rev-parse", "HEAD")
    repo.git("mv", *FOLDER["dec"])
    stage(repo, changed(raised(repo), MOVED, STRICT_REMOVED, Change(BASELINE, tip), Change(START, tip)))
    line = one(repo, "E-CHECK-RELOCATE", CONFIG)
    named = spoken(line)
    assert named[0] == [BUMP] and named[-1] == [START], line
    assert sorted(name for part in named[1:-1] for name in part) == \
        sorted([POLICY, BASELINE, "the relocation of dec"]), line
    follow(repo, line, valid=base(OLD), moves=FOLDER)


def test_a_key_wins_over_the_baseline_and_the_start_and_names_them(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world, OLD)
    tip = repo.git("rev-parse", "HEAD")
    stage(repo, changed(raised(repo), STRICT_REMOVED, Change(BASELINE, tip), Change(START, tip)))
    line = one(repo, "E-CHECK-BUMP", CONFIG)
    assert spoken(line)[0] == [BUMP] and spoken(line)[-1] == [START], line
    assert sorted(name for part in spoken(line)[1:-1] for name in part) == sorted([POLICY, BASELINE]), line
    follow(repo, line, valid=base(OLD))


def test_the_baseline_wins_over_the_start_at_its_own_key(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world, OLD)
    tip = repo.git("rev-parse", "HEAD")
    stage(repo, changed(raised(repo), Change(BASELINE, tip), Change(START, tip)))
    line = one(repo, "E-CHECK-BUMP", BASELINE_AT)
    assert spoken(line) == [[BUMP], [BASELINE], [START]], line
    follow(repo, line, valid=base(OLD))


def test_a_bump_that_vouches_for_a_baseline_is_refused(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world, OLD)
    stage(repo, changed(raised(repo), Change("identity.vouched", "DEC-1")))
    assert [code for code, _ in judged(repo)] == ["E-CHECK-BUMP"]


def test_a_start_moved_forward_lands_after_the_bump(world):
    # refs: AC-draft-9c0c28-1, ADR-6.2
    repo = repository(world, OLD)
    stage(repo, changed(raised(repo), Change(START, repo.git("rev-parse", "HEAD"))))
    line = one(repo, "E-CHECK-START", START_AT)
    assert spoken(line) == [[BUMP], [START]], line
    follow(repo, line, valid=base(OLD))


def test_a_key_beside_a_start_removed_writes_the_start_back_and_lands_none(world):
    # refs: AC-draft-9c0c28-1, AC-352
    repo = repository(world, OLD)
    good = changed(base(OLD), Change(START, repo.git("rev-parse", "HEAD")))
    land(repo, good, "the start declared")
    stage(repo, changed({**good, "schema": TOOL}, STRICT_REMOVED, Change(START)))
    line = one(repo, "E-CHECK-BUMP", CONFIG)
    assert (split(line)[0], spoken(line)) == ([FIX_FIRST], [[BUMP], [POLICY]]), line
    assert follow(repo, line, valid=good)[-1]["horizon"] == good["horizon"]


@pytest.mark.parametrize("schema", [OLD, UNRELEASED], ids=["released", "unreleased"])
@pytest.mark.parametrize("back", ["removed", "moved back"])
def test_a_start_removed_or_moved_back_alone_is_given_tessr_fix_which_leaves_the_bump(world, back, schema):
    # refs: AC-draft-9c0c28-1, AC-352
    repo = repository(world, schema)
    older, start = repo.git("rev-parse", "HEAD~1" if schema != OLD else "HEAD"), \
        land(repo, held(repo), "a later commit", {"later.txt": "later\n"})
    without = held(repo) if schema == OLD else changed(held(repo), Change(BASELINE, start))
    good = changed(without, Change(START, start))
    land(repo, good, "the start declared")
    stage(repo, {**(without if back == "removed" else changed(without, Change(START, older))), "schema": TOOL})
    assert one(repo, "E-CHECK-START", START_AT) == "tessr fix"
    fixed = repo.tessr("fix")
    assert fixed.code == 0 and held(repo) == {**good, "schema": TOOL}, fixed.out + fixed.err
    repo.git("add", "-A")
    repo.passes_hook()


# -- A bump repairs the configuration it raises -----------------------------------------------------------------------

LIFETIME = "registries.dec.lifetime"
LOG = Change("registries.log", directory("LOG", "log"))


def refused(world, *more: Change):
    """The fixture at the released schema, its tip setting a title to 7 and a lifetime to `"temp"`, and `more`; its
    first parent validated with no `lifetime`."""
    repo = repository(world, OLD)
    valid = repo.git("rev-parse", "HEAD")
    if MOVED in more:
        repo.git("mv", *FOLDER["dec"])
    land(repo, changed(base(OLD), TITLE, Change(LIFETIME, "temp"), *more), "two values no schema admits")
    return repo, valid


def test_a_bump_carries_the_repair_of_the_configuration_it_raises(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, _ = refused(world)
    stage(repo, base())
    assert judged(repo) == []
    repo.passes_hook("the bump and the repair")
    repo.push()
    clean(repo.check("--tree", "default"), "landed")


def test_a_bump_that_repairs_and_loosens_names_the_last_valid_configuration_and_its_bump_first(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, valid = refused(world)
    stage(repo, changed(base(), Change(LIFETIME, "temporary")))
    error = only(repo, "E-CHECK-BUMP", CONFIG)
    assert "lifetime" in error["message"] and valid[:7] in error["message"] + error["next"], error
    opening, parts = split(error["next"])
    assert not opening and parts[0].startswith(BUMP) and len(parts) == 2 and "lifetime" in parts[1], error
    follow(repo, error["next"], valid=base(OLD))


def test_a_bump_over_a_refused_commit_that_declared_and_moved_says_what_to_take_out_first(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, _ = refused(world, LOG, MOVED)
    stage(repo, changed(base(), LOG, MOVED))
    error = only(repo, "E-CHECK-RELOCATE", CONFIG)
    assert error["next"].startswith("take the declaration of log and the relocation of dec out of the tree, its files "
                                    "moved back to docs/dec; "), error
    assert spoken(error["next"])[0] == [BUMP], error
    assert sorted(name for part in spoken(error["next"])[1:] for name in part) == \
        ["the declaration of log", "the relocation of dec"], error
    follow(repo, error["next"], valid=base(OLD), moves=FOLDER)


def test_a_bump_that_keeps_the_broken_keys_gives_the_trees_own_findings(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, _ = refused(world)
    stage(repo, {**held(repo), "schema": TOOL})
    assert sorted(judged(repo)) == [("E-CONFIG-SCHEMA", f"{CONFIG}#{LIFETIME}"),
                                    ("E-CONFIG-SCHEMA", f"{CONFIG}#{TITLE.key}")]
