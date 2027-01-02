"""A prefix is free until its Registry gives a number (ADR-1.2, AC-282): two Registries reach for one, or a clone gives the first
number under the prefix that another leaves. No number is two documents, whatever came between, or arrives at the same time."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.racing import raced
from support.unfetched import declared

HEAD = 'schema = 15\n\n[project]\nname = "later"\n' + declared("notes", "NOTE")
ALLOC = "refs/tessera/alloc/"
GUARDED = "E-CONVERGE-PREFIX"


class Scene:
    def __init__(self, world):
        self.world = world
        self.remote = world.seeded_remote(HEAD + declared("adr", "RFC"))
        self.a = world.clone(self.remote, "a")
        self.ok("setup", "converge")

    def ok(self, *argv: str, at: Path | None = None):
        result = self.world.tessr(at or self.a, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        return result

    def give(self, key: str, at: Path | None = None) -> str:
        """The id that a mint of `key` gives, its file not kept."""
        item = self.ok("mint", key, "A document", "--json", at=at).json()
        ((at or self.a) / item["path"]).unlink()
        return item["id"]

    def land(self, **prefixes: str) -> None:
        """`main` declares each key of `prefixes` with its prefix, beside `notes`."""
        self.world.write_config(self.a, HEAD + "".join(declared(key, prefix) for key, prefix in prefixes.items()))
        self.world.git(self.a, "add", "-A")
        self.world.git(self.a, "commit", "-q", "--allow-empty", "--no-verify", "-m", "another declaration")
        self.world.git(self.a, "push", "-q", "origin", "main")

    def becomes(self, prefix: str) -> None:
        self.land(adr=prefix)
        self.ok("setup", "converge")

    def keeps_its_last(self) -> str:
        """`adr` declared under the last prefix that its Ledger records (AC-282), which it returns."""
        last = (self.world.ledger_file(self.remote, ALLOC + "adr", "prefixes") or "").split()[-1]
        self.becomes(last)
        return last

    def withdrawn(self, *ids: str) -> None:
        """`adr`, its `ids` retired, is declared no more."""
        for entry in ids:
            self.ok("retire", "--now", entry, "--force", "--reason", "done")
        self.land()
        self.ok("setup", "converge")

    def guarded(self, *prefixes: str) -> None:
        """No other Registry takes one of `prefixes`, and nothing is written."""
        for prefix in prefixes:
            self.land(other=prefix)
            before = self.world.remote_refs(self.remote)
            for argv in (("setup", "converge"), ("mint", "other", "Another document")):
                refused = self.world.tessr(self.a, *argv, "--json")
                assert refused.code == 1, f"{prefix} is taken from the Ledger that held a number under it: {refused.out}"
                error = refused.error()
                assert (error["code"], error["location"]) == (GUARDED, "registries.other.prefix"), error
                assert ALLOC + "adr" in error["message"] + error["found"], error
            assert self.world.remote_refs(self.remote) == before


@pytest.fixture
def scene(world) -> Scene:
    return Scene(world)


def test_a_prefix_left_before_the_first_number_is_free(scene):
    # refs: AC-129, AC-282, ADR-1.2
    scene.land(adr="NEW")
    assert scene.world.tessr(scene.a, "check", "--tree", "HEAD").code == 0
    scene.ok("setup", "converge")
    assert scene.world.ledger_file(scene.remote, ALLOC + "adr", "prefixes") == "NEW\n", "the last prefix alone"
    assert scene.give("adr") == "NEW-1"
    scene.withdrawn("NEW-1")
    scene.guarded("NEW")
    scene.land(other="RFC")
    scene.ok("setup", "converge")
    assert scene.give("other") == "RFC-1"


def crossed(scene) -> tuple[Path, dict[str, str], dict[str, str]]:
    """`other` declares NEW and `adr` RFC, and neither gave a number. Then `other` leaves `main`, and `adr` takes NEW. A clone
    `slow` that read `main` before; the refs before the change, and after `adr` recorded NEW."""
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    slow = scene.world.clone(scene.remote, "slow")
    scene.ok("system", "fetch", at=slow)

    def held() -> dict[str, str]:
        return {name: scene.world.git(scene.remote, "rev-parse", name) for name in ("refs/heads/main", ALLOC + "adr")}
    before = held()
    scene.becomes("NEW")
    return slow, before, held()


def put(refs: dict[str, str]) -> list[list[str]]:
    return [["update-ref", name, oid] for name, oid in refs.items()]


def test_a_prefix_taken_while_another_ledger_gives_its_first_number_under_it_is_refused(scene):
    # refs: AC-132, ADR-1.2
    """`slow` gives NEW-1 just before the push that records NEW in the Ledger of `adr`, which would give NEW-1 too."""
    slow, before, after = crossed(scene)
    scene.world.git(scene.remote, "update-ref", "refs/heads/main", before["refs/heads/main"])
    scene.world.git(scene.remote, "update-ref", ALLOC + "adr", before[ALLOC + "adr"])
    other = ALLOC + "other"
    empty = scene.world.git(scene.remote, "rev-parse", other)
    assert scene.give("other", at=slow) == "NEW-1"
    gave = scene.world.git(scene.remote, "rev-parse", other)
    scene.world.git(scene.remote, "update-ref", other, empty)
    scene.world.git(scene.remote, "update-ref", "refs/heads/main", after["refs/heads/main"])
    late = scene.world.clone(scene.remote, "late")
    ran = raced(scene.world, late, scene.remote, "setup", "converge", at="push", steps=put({other: gave}))
    assert ran.acted, f"the premise: it pushed: {ran.network}"
    assert ran.result.code == 1 and GUARDED in ran.result.err, \
        f"NEW-1 is the document of other and that of adr: {ran.result.out}{ran.result.err}"
    assert "NEW" not in (scene.world.ledger_file(scene.remote, ALLOC + "adr", "prefixes") or ""), "adr took NEW out"
    assert scene.world.git(scene.remote, "merge-base", "--is-ancestor", before[ALLOC + "adr"], ALLOC + "adr") == ""
    scene.a = late  # the clone `a` saw the record of NEW that this test took back
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    assert [scene.give("adr"), scene.give("other")] == ["RFC-1", "NEW-2"]


def test_two_registries_that_gave_nothing_record_one_prefix_at_once_and_one_alone_gives_its_first_number(scene):
    # refs: AC-129, AC-130, ADR-1.2
    """`slow` reads a `main` where `adr` takes NEW, and gives its first number. Just before its push, `other` recorded NEW too,
    gave nothing, and then gave NEW-1."""
    scene.land(adr="NEW")
    slow = scene.world.clone(scene.remote, "slow")
    names = ("refs/heads/main", ALLOC + "other")
    main = scene.world.git(scene.remote, "rev-parse", "main")
    scene.land(other="NEW")
    scene.world.first_ledgers(scene.a, "other")
    assert scene.give("other") == "NEW-1"
    after = {name: scene.world.git(scene.remote, "rev-parse", name) for name in names}
    scene.world.git(scene.remote, "update-ref", "refs/heads/main", main)
    scene.world.git(scene.remote, "update-ref", "-d", ALLOC + "other")
    ran = raced(scene.world, slow, scene.remote, "mint", "adr", "Another document", at="push", steps=put(after))
    assert ran.acted, f"the premise: it pushed: {ran.network}"
    assert "NEW-1" not in ran.result.out, f"NEW-1 is two documents: {ran.result.out}"
    assert ran.result.code == 1 and GUARDED in ran.result.err, ran.result.err
    assert scene.world.ledger_file(scene.remote, ALLOC + "adr", "prefixes") == "RFC\n", "its own prefix stands"
    assert scene.give("other") == "NEW-2"


def test_a_prefix_of_a_history_that_a_reset_joined_is_held_too(scene):
    # refs: AC-129, ADR-1.2
    """`adr` gave RFC-1 and RFC-2 and its Ledger was lost. Another clone starts one, where `adr` is NEW, and gives NEW-1. A
    reset joins the two: RFC-2 is a document of `adr`."""
    assert [scene.give("adr"), scene.give("adr")] == ["RFC-1", "RFC-2"]
    scene.world.git(scene.remote, "update-ref", "-d", ALLOC + "adr")
    scene.land(adr="NEW")
    fresh = scene.world.clone(scene.remote, "fresh")
    scene.world.first_ledgers(fresh, "adr")
    assert scene.give("adr", at=fresh) == "NEW-1"
    plan = scene.ok("ledger", "reset", "adr", "--plan", "--json").json()
    assert plan["kept"] == ["NEW-2"], f"the premise: the reset keeps the second number of the lost Ledger: {plan}"
    scene.ok("ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"])
    scene.withdrawn(f"{scene.keeps_its_last()}-2")
    scene.guarded("RFC", "NEW")


def test_a_ledger_whose_every_number_a_reset_wrote_holds_its_prefix_against_one_that_recorded_it_before(scene):
    # refs: AC-129, ADR-1.2
    """`other` recorded NEW and gave nothing. `adr` lost its Ledger, gave NEW-1 on another and was joined by a reset, which
    releases NEW-1, for two documents have it, and keeps NEW-2. `other`, declared again, does not take NEW back."""
    assert [scene.give("adr"), scene.give("adr")] == ["RFC-1", "RFC-2"]
    scene.land(adr="RFC", other="NEW")
    scene.world.first_ledgers(scene.a, "other")
    scene.world.git(scene.remote, "update-ref", "-d", ALLOC + "adr")
    scene.land(adr="NEW")
    fresh = scene.world.clone(scene.remote, "fresh")
    scene.world.first_ledgers(fresh, "adr")
    assert scene.give("adr", at=fresh) == "NEW-1"
    plan = scene.ok("ledger", "reset", "adr", "--plan", "--json").json()
    assert (plan["kept"], [item["id"] for item in plan["released"]]) == (["NEW-2"], ["NEW-1"]), f"the premise: {plan}"
    scene.ok("ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"])
    scene.withdrawn(f"{scene.keeps_its_last()}-2")
    scene.guarded("NEW")


def test_a_first_number_records_the_prefix_it_is_told_under_alone(scene):
    # refs: AC-129, ADR-1.2
    """NEW is a slip that `adr`'s empty Ledger records just before a clone that read RFC pushes RFC-1. The slip corrected,
    NEW serves `other`: no number of `adr` was ever told under it."""
    slow = scene.world.clone(scene.remote, "slow")
    names = ("refs/heads/main", ALLOC + "adr")
    before = {name: scene.world.git(scene.remote, "rev-parse", name) for name in names}
    scene.becomes("NEW")
    after = {name: scene.world.git(scene.remote, "rev-parse", name) for name in names}
    for name, commit in before.items():
        scene.world.git(scene.remote, "update-ref", name, commit)
    ran = raced(scene.world, slow, scene.remote, "mint", "adr", "A document", "--json", at="push", steps=put(after))
    assert ran.acted and ran.result.code == 0 and ran.result.json()["id"] == "RFC-1", f"the premise: {ran.result}"
    recorded = scene.world.ledger_file(scene.remote, ALLOC + "adr", "prefixes")
    scene.land(adr="RFC", other="NEW")
    scene.world.first_ledgers(scene.a, "other")
    taken = scene.world.tessr(scene.a, "mint", "other", "Another document")
    assert (recorded, taken.code) == ("RFC\n", 0), taken.err


def test_a_reset_records_no_prefix_that_another_ledger_owns(scene):
    # refs: AC-129, ADR-1.2
    """`other` gave NEW-1 and is declared no more, and `main` then gives NEW to `adr`. Convergence refuses it; a reset of
    `adr`, which would name RFC-1 as NEW-1, refuses it too."""
    scene.land(adr="RFC", other="NEW")
    scene.world.first_ledgers(scene.a, "other")
    assert [scene.give("adr"), scene.give("other")] == ["RFC-1", "NEW-1"]
    scene.ok("retire", "--now", "NEW-1", "--force", "--reason", "done")
    scene.land(adr="NEW")
    before = scene.world.remote_refs(scene.remote)
    plan = scene.world.tessr(scene.a, "ledger", "reset", "adr", "--floor", "3", "--plan", "--json")
    refused = plan if plan.code else scene.world.tessr(
        scene.a, "ledger", "reset", "adr", "--floor", "3", "--confirm", "adr", "--digest", plan.json()["digest"], "--json")
    assert refused.code == 1 and refused.error()["code"] == GUARDED, f"NEW-1 is two documents: {refused.out}"
    assert scene.world.remote_refs(scene.remote) == before, "a refusal writes nothing"


def test_a_first_ledger_refused_its_prefix_leaves_by_the_lines_that_are_printed(scene):
    # refs: AC-129, ADR-1.2
    """`fresh` starts under NEW just after `other` gave NEW-1, so its Ledger records no prefix. Dropped at once, it is
    refused as AC-129 says; declared again, it is told to take another prefix, and then it leaves."""
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    empty = scene.world.git(scene.remote, "rev-parse", ALLOC + "other")
    assert scene.give("other") == "NEW-1"
    gave = scene.world.git(scene.remote, "rev-parse", ALLOC + "other")
    scene.land(adr="RFC", fresh="NEW")
    late = scene.world.clone(scene.remote, "late")
    scene.world.git(scene.remote, "update-ref", ALLOC + "other", empty)
    ran = raced(scene.world, late, scene.remote, "setup", "converge", "--new-ledger", "fresh", at="push",
                steps=put({ALLOC + "other": gave}))
    assert ran.acted and ran.result.code == 1 and GUARDED in ran.result.err, f"the premise: {ran.result}"
    assert ALLOC + "fresh" in scene.world.remote_refs(scene.remote), "the premise: its first Ledger stands"
    scene.a = late
    scene.land(adr="RFC", other="NEW")
    dropped = scene.world.tessr(late, "setup", "converge")
    assert dropped.code == 1 and "error[E-CONVERGE-REMOVED]" in dropped.err, dropped.err
    assert "next: restore [registries.fresh]" in dropped.err, dropped.err
    scene.land(adr="RFC", other="NEW", fresh="FRS")
    scene.ok("setup", "converge")
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    assert [scene.give("other"), scene.give("adr")] == ["NEW-2", "RFC-1"]


def test_a_published_ledger_whose_prefix_another_took_as_it_was_pushed_says_so(scene):
    # refs: AC-129, ADR-1.2
    """`adr` gave RFC-1 in Local mode. `other` gives RFC-1 on the remote just before the publication lands: two documents
    have it, so the publication is no success."""
    world, config = scene.world, HEAD + declared("adr", "RFC")
    scene.land(other="RFC")
    world.first_ledgers(scene.a, "other")
    assert scene.give("other") == "RFC-1"
    gave = world.git(scene.remote, "rev-parse", ALLOC + "other")
    for name in world.remote_refs(scene.remote):
        world.git(scene.remote, "update-ref", "-d", name)
    own = world.repo("own")
    world.write_config(own, config, "")
    world.commit_all(own, "Local mode")
    world.first_ledgers(own, "adr")
    assert scene.give("adr", at=own) == "RFC-1"
    world.git(own, "remote", "add", "origin", str(scene.remote))
    world.write_config(own, config)
    world.commit_all(own, "a remote")
    world.git(own, "push", "-q", "--force", "origin", "main")
    world.git(own, "remote", "set-head", "origin", "--auto")
    ran = raced(world, own, scene.remote, "setup", "converge", at="push", steps=put({ALLOC + "other": gave}))
    assert ran.acted and ALLOC + "adr" in world.remote_refs(scene.remote), f"the premise: the publication landed: {ran.result}"
    assert ran.result.code == 1 and GUARDED in ran.result.err, f"RFC-1 is two documents: {ran.result}"


@pytest.mark.parametrize("late", ["before its read", "before its push"])
def test_a_first_number_given_by_a_clone_that_is_behind_fixes_the_prefix_it_was_told_under(scene, late):
    # refs: AC-282, AC-132
    """`adr` gave nothing. NEW lands, and its Ledger records it, before a clone that still reads RFC mints. Where that mint is told
    to nobody, RFC stays free."""
    slow = scene.world.clone(scene.remote, "slow")
    scene.ok("system", "fetch", at=slow)
    names = ("refs/heads/main", ALLOC + "adr")
    before = {name: scene.world.git(scene.remote, "rev-parse", name) for name in names}
    scene.becomes("NEW")
    after = {name: scene.world.git(scene.remote, "rev-parse", name) for name in names}
    if late == "before its push":
        for name, commit in before.items():
            scene.world.git(scene.remote, "update-ref", name, commit)
        ran = raced(scene.world, slow, scene.remote, "mint", "adr", "A document", "--json", at="push", steps=put(after))
        assert ran.acted, f"the premise: it pushed: {ran.network}"
        told = ran.result
    else:
        told = scene.world.tessr(slow, "mint", "adr", "A document", "--json")
    if told.code:
        return
    assert told.json()["id"] == "RFC-1", told.out
    scene.ok("system", "fetch")
    judged = scene.world.tessr(scene.a, "check", "--tree", "default", "--json").json()["errors"]
    assert [(error["code"], error["location"]) for error in judged] == [(GUARDED, "registries.adr.prefix")], judged
    assert judged[0]["next"].startswith('write prefix = "RFC" under registries.adr;'), judged
    scene.becomes("RFC")
    scene.withdrawn("RFC-1")
    scene.guarded("RFC")
