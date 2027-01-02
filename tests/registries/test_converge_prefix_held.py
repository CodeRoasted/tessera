"""A prefix is free until its Registry gives a number (ADR-1.2, AC-282): two Registries reach for one, or a clone gives the first
number under the prefix that another leaves. A first number also moves `refs/tessera/prefix/<PREFIX>`, in the same push
(ADR-draft-bcc7b7-1.2.6, AC-132), so no number is two documents. `models/first-number` tries every order of two such pushes;
here, each place that makes one is asked once."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.oldrecords import follow
from support.racing import raced
from support.unfetched import declared
from support.world import write_lf

HEAD = 'schema = 15\n\n[project]\nname = "later"\n' + declared("notes", "NOTE")
ALLOC, PREFIX = "refs/tessera/alloc/", "refs/tessera/prefix/"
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

    def held(self) -> dict[str, str]:
        """Every ref of the remote."""
        return dict(line.split() for line in self.world.git(self.remote, "for-each-ref", "--format=%(refname) %(objectname)").splitlines())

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


# -- two first numbers under one prefix ----------------------------------------------------------------------------------

def put(refs: dict[str, str]) -> list[list[str]]:
    return [["update-ref", name, oid] for name, oid in refs.items()]


def rewound(scene: Scene, before: dict[str, str]) -> list[list[str]]:
    """The remote put back at `before`, and the steps that bring again what it holds now."""
    after = scene.held()
    for name in after:
        scene.world.git(scene.remote, "update-ref", *((name, before[name]) if name in before else ("-d", name)))
    return put(after)


@pytest.fixture
def met(scene) -> tuple[Path, list[list[str]]]:
    """Neither `adr`, under RFC, nor `other`, under NEW, gave a number. `slow` reads that `main`. Then `other` leaves it, `adr`
    takes NEW and gives NEW-1: the steps that do so on the remote, where nothing of it stands yet."""
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    slow = scene.world.clone(scene.remote, "slow")
    scene.ok("system", "fetch", at=slow)
    before = scene.held()
    scene.becomes("NEW")
    assert scene.give("adr") == "NEW-1"
    return slow, rewound(scene, before)


@pytest.mark.parametrize("lies", [False, True], ids=["git's report", "GitHub's report"])
def test_the_second_of_two_first_numbers_under_a_prefix_is_refused_whole(scene, met, lies):
    # refs: AC-132, AC-129, AC-130
    slow, steps = met
    ran = raced(scene.world, slow, scene.remote, "mint", "other", "Late", "--json", at="push", steps=steps, lies=lies)
    assert ran.acted, f"the premise: it pushed: {ran.network}"
    assert (ran.result.code, ran.result.error()["code"]) == (1, GUARDED), f"NEW-1 is two documents: {ran.result}"
    assert ALLOC + "adr" in ran.result.out and "NEW-1" not in ran.result.out, ran.result.out
    assert not list(slow.glob("docs/other/*")), "a file was written for a number that was not given"
    assert put(scene.held()) == steps, "the remote took something of the second push"
    assert scene.give("adr") == "NEW-2"


def test_a_reset_that_gives_the_second_first_number_is_refused_whole(scene, met):
    # refs: AC-132, AC-129
    """`adr` gives NEW-1 just before the push of the reset, on a `main` that stands where the reset read it."""
    slow, steps = met
    steps = [step for step in steps if step[1] != "refs/heads/main"]
    plan = scene.ok("ledger", "reset", "other", "--floor", "3", "--plan", "--json", at=slow).json()
    ran = raced(scene.world, slow, scene.remote, "ledger", "reset", "other", "--floor", "3", "--confirm", "other",
                "--digest", plan["digest"], at="push", steps=steps)
    assert ran.acted and ran.result.code == 1, f"NEW-1 to NEW-3 are two documents: {ran.result}"
    assert [step for step in put(scene.held()) if step[1] != "refs/heads/main"] == steps, "the remote took something of the reset"


@pytest.mark.skipif(os.name == "nt", reason="the kill is a signal")
def test_an_engine_killed_after_the_push_that_lost_leaves_one_ledger_with_a_number(scene, met):
    # refs: AC-132
    slow, steps = met
    ran = raced(scene.world, slow, scene.remote, "mint", "other", "Late", at="push", steps=steps, kills=True)
    assert ran.acted and "E-ENGINE-LOST" in ran.result.err, f"the premise: {ran.result}"
    assert not scene.world.ledger_file(scene.remote, ALLOC + "other", "entries"), "two Ledgers hold a number under NEW"


def test_a_step_that_writes_several_ledgers_gives_all_of_its_numbers_or_none(scene):
    # refs: AC-132
    """`slow` gives the next number of `notes` and the first of `other` in one sync. Just before its push, `adr` gives NEW-1."""
    assert scene.give("notes") == "NOTE-1"
    scene.land(adr="RFC", other="NEW")
    scene.ok("setup", "converge")
    for key in ("notes", "other"):
        scene.ok("mint", key, "A draft", "--provisional")
    scene.land(adr="RFC", other="NEW")
    slow = scene.world.clone(scene.remote, "slow")
    scene.ok("system", "fetch", at=slow)
    before = scene.held()
    scene.becomes("NEW")
    assert scene.give("adr") == "NEW-1"
    steps = rewound(scene, before)
    ran = raced(scene.world, slow, scene.remote, "sync", at="push", steps=steps)
    assert ran.acted and ran.result.code == 1 and GUARDED in ran.result.err, ran.result
    assert put(scene.held()) == steps, "a Ledger of the step landed without the other"


def test_a_prefix_recorded_with_no_number_as_another_ledger_gives_its_first_harms_nobody(scene, met):
    # refs: AC-132, AC-129
    """`adr` takes NEW by a convergence that reaches the remote just after `other` gave NEW-1."""
    slow, steps = met
    assert scene.give("other", at=slow) == "NEW-1"
    gave = {name: oid for name, oid in scene.held().items() if name.endswith(("/other", "/NEW"))}
    main = scene.world.git(scene.remote, "rev-parse", "main")
    taken = next(oid for _, name, oid in steps if name == "refs/heads/main")
    for name in gave:
        scene.world.git(scene.remote, "update-ref", "-d", name)
    scene.world.git(scene.remote, "update-ref", "refs/heads/main", taken)
    late = scene.world.clone(scene.remote, "late")
    assert raced(scene.world, late, scene.remote, "setup", "converge", at="push", steps=put(gave)).acted, "the premise"
    scene.ok("system", "fetch", at=late)
    judged = scene.world.tessr(late, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [(error["code"], error["location"]) for error in judged] == [(GUARDED, "registries.adr.prefix")], judged
    scene.world.git(scene.remote, "update-ref", "refs/heads/main", main)
    last = scene.world.clone(scene.remote, "last")
    scene.ok("setup", "converge", at=last)
    assert [scene.give("adr", at=last), scene.give("other", at=last)] == ["RFC-1", "NEW-2"]


def test_a_prefix_whose_ref_names_a_ledger_that_the_remote_does_not_show_is_not_given(scene):
    # refs: AC-132, ADR-draft-bcc7b7-1
    """`adr` gave RFC-1 and its Ledger is lost; `other` then declares RFC."""
    assert scene.give("adr") == "RFC-1"
    scene.world.git(scene.remote, "update-ref", "-d", ALLOC + "adr")
    scene.land(other="RFC")
    fresh = scene.world.clone(scene.remote, "fresh")
    scene.world.first_ledgers(fresh, "other")
    before = scene.held()
    refused = scene.world.tessr(fresh, "mint", "other", "A document", "--json")
    assert (refused.code, refused.error()["code"]) == (1, GUARDED), f"RFC-1 is two documents: {refused.out}"
    assert scene.held() == before


ACTS = ("a mint", "a first Ledger that adopts", "a reset", "a publication", "Local mode")


@pytest.mark.parametrize("act", ACTS)
def test_each_act_that_gives_a_first_number_moves_the_ref_of_its_prefix_to_that_commit(scene, act):
    # refs: AC-132
    world, store = scene.world, scene.remote
    if act == "a mint":
        scene.give("adr")
    elif act == "a first Ledger that adopts":
        (scene.a / "docs/other").mkdir(parents=True)
        write_lf(scene.a / "docs/other/NEW-4.md", "# NEW-4 — Fourth\n")
        scene.land(adr="RFC", other="NEW")
        world.first_ledgers(scene.a, "other")
    elif act == "a reset":
        plan = scene.ok("ledger", "reset", "adr", "--floor", "3", "--plan", "--json").json()
        scene.ok("ledger", "reset", "adr", "--floor", "3", "--confirm", "adr", "--digest", plan["digest"])
    else:
        store = local(scene)
        if act == "a publication":
            published(scene, store)
            scene.ok("setup", "converge", at=store)
            store = scene.remote
    key, prefix = ("other", "NEW") if "adopts" in act else ("adr", "RFC")
    refs = world.remote_refs(store)
    assert refs.get(PREFIX + prefix) == refs[ALLOC + key], f"{act}: {refs}"


def test_a_remote_that_refuses_the_ref_gives_no_first_number_and_stops_no_other_registry(scene):
    # refs: AC-132
    """So a Ledger that already gave a number, by an earlier build, goes on with no ref."""
    assert scene.give("notes") == "NOTE-1"
    for name in scene.held():
        if name.startswith(PREFIX):
            scene.world.git(scene.remote, "update-ref", "-d", name)
    hook = scene.remote / "hooks/update"
    write_lf(hook, f"#!/bin/sh\ncase $1 in {PREFIX}*) echo 'ask the owner of this place' >&2; exit 1;; esac\n")
    hook.chmod(0o755)
    before = scene.held()
    refused = scene.world.tessr(scene.a, "mint", "adr", "A document", "--json")
    assert refused.error()["code"] == "E-ALLOC-REMOTE", refused.out
    assert "ask the owner of this place" in refused.out and scene.held() == before, refused.out
    assert scene.give("notes") == "NOTE-2"


def test_a_prefix_whose_only_number_was_released_serves_another_registry(scene):
    # refs: AC-132
    """`adr` gave RFC-1 and released it, by git alone here. The ref of RFC names its commit still, and moves on."""
    assert scene.give("adr") == "RFC-1"
    follow(scene.world, scene.remote, ALLOC + "adr", {"entries": "1\treleased\t\t\n", "op": "release 1\n"}, "Release in adr")
    scene.land(other="RFC")
    scene.world.first_ledgers(scene.a, "other")
    assert scene.give("other") == "RFC-1"


# -- a reset, a publication, a clone that is behind ----------------------------------------------------------------------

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
    scene.withdrawn("NEW-2")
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
    scene.withdrawn("NEW-2")
    scene.guarded("NEW")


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


def local(scene: Scene) -> Path:
    """A clone in Local mode, where `adr` gave RFC-1."""
    own = scene.world.repo("own")
    scene.world.write_config(own, HEAD + declared("adr", "RFC"), "")
    scene.world.commit_all(own, "Local mode")
    scene.world.first_ledgers(own, "adr")
    assert scene.give("adr", at=own) == "RFC-1"
    return own


def published(scene: Scene, own: Path) -> None:
    """The remote, its Ledgers gone, becomes that of `own`, which has published nothing yet."""
    world = scene.world
    for name in world.remote_refs(scene.remote):
        world.git(scene.remote, "update-ref", "-d", name)
    world.git(own, "remote", "add", "origin", str(scene.remote))
    world.write_config(own, HEAD + declared("adr", "RFC"))
    world.commit_all(own, "a remote")
    world.git(own, "push", "-q", "--force", "origin", "main")
    world.git(own, "remote", "set-head", "origin", "--auto")


def test_a_publication_whose_prefix_another_takes_as_it_is_pushed_is_refused_whole(scene):
    # refs: AC-132, AC-129
    """`adr` gave RFC-1 in Local mode. `other` gives RFC-1 on the remote just before the publication lands."""
    scene.land(other="RFC")
    scene.world.first_ledgers(scene.a, "other")
    assert scene.give("other") == "RFC-1"
    gave = {name: oid for name, oid in scene.held().items() if name.endswith(("/other", "/RFC"))}
    own = local(scene)
    published(scene, own)
    ran = raced(scene.world, own, scene.remote, "setup", "converge", at="push", steps=put(gave))
    assert ran.acted and ran.result.code == 1 and GUARDED in ran.result.err, f"RFC-1 is two documents: {ran.result}"
    assert ALLOC + "adr" not in scene.held(), "the publication landed in part"


@pytest.mark.parametrize("late", ["before its read", "before its push"])
def test_a_first_number_given_by_a_clone_that_is_behind_fixes_the_prefix_it_was_told_under(scene, late):
    # refs: AC-282, AC-132
    """`adr` gave nothing. NEW lands, and its Ledger records it, before a clone that still reads RFC mints. Where that mint is told
    to nobody, RFC stays free."""
    slow = scene.world.clone(scene.remote, "slow")
    scene.ok("system", "fetch", at=slow)
    before = scene.held()
    scene.becomes("NEW")
    if late == "before its push":
        steps = rewound(scene, before)
        ran = raced(scene.world, slow, scene.remote, "mint", "adr", "A document", "--json", at="push", steps=steps)
        assert ran.acted, f"the premise: it pushed: {ran.network}"
        told = ran.result
    else:
        told = scene.world.tessr(slow, "mint", "adr", "A document", "--json")
    if told.code:
        return
    assert told.json()["id"] == "RFC-1", told.out
    assert scene.world.ledger_file(scene.remote, ALLOC + "adr", "prefixes") == "RFC\n", "NEW, which told no number, is free"
    scene.ok("system", "fetch")
    judged = scene.world.tessr(scene.a, "check", "--tree", "default", "--json").json()["errors"]
    assert [(error["code"], error["location"]) for error in judged] == [(GUARDED, "registries.adr.prefix")], judged
    assert judged[0]["next"] == 'write prefix = "RFC" under registries.adr', judged
    scene.becomes("RFC")
    scene.withdrawn("RFC-1")
    scene.guarded("RFC")
