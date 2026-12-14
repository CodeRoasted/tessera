"""The validation judges its working tree once per coordinate (ADR-34.2.11.1): `tessr draft stop` under
`policy.draft = "all"` plans, then applies, in one request, and the apply reuses the plan's judgement, and its stale
rewrites, only while nothing either reads has moved (`Service._judged_once`, `checking.Coordinate`). The coordinate is
read again immediately before the apply's first write; a judgement reused from a coordinate that no longer stands would
grant numbers to a tree no judgement saw.

Each input of the coordinate is changed in turn between the plan and the apply, by a change only that input sees: the
index alone, a working-tree file, the Moves file (a working-tree file the judgement reads from the tree's one listing,
as the coordinate does), the bytes of the configuration file under git's `assume-unchanged` (the judgement opens that
file whatever git's listing says, and so does the coordinate), a Ledger head on the remote, a scope's tip, `HEAD`, and
another ref. Each must make the apply judge again. A Moves file rewritten where git's listing does not see it is judged
from its index blob, by the judgement as by the coordinate: the apply reuses the plan's judgement. Each mutant drops one
input from the comparison, and the apply then reuses a judgement whose coordinate moved: the gate catches each. The
apply is stopped once its grants are laid out, before it writes anything but the fetch, so one fixture serves every
input."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from support.scopes import CITING, configured, landed, scopes_fixture, spelled
from support.view import ok
from support.world import write_lf

DRAFT_ALL = '\n[policy]\ndraft = "all"\n'
HELD = "# held a\n"
"""A comment line of the Moves file and of the configuration file, rewritten with its size kept (`HELD_AGAIN`)."""
HELD_AGAIN = "# held b\n"
STORE = "tessera/scopes/pub.git"
BRANCH = "work"
ADDED = "\nAdded between the plan and the apply.\n"
INPUTS = ("index", "worktree", "configuration", "scopes", "head", "refs", "ledgers")
"""Every input of `checking.Coordinate` the gate changes, `ledgers` last, since the Ledger head it moves on the remote
stays moved; `build` is the one it cannot change within a request, since a process holds one build."""
CHANGES = {"index": {"index"}, "worktree": {"worktree"}, "moves": {"worktree"}, "configuration": {"configuration"},
           "scopes": {"scopes"}, "head": {"head"}, "refs": {"refs"}, "ledgers": {"ledgers"}}
"""Each change the gate makes, by the inputs of the coordinate it moves: the Moves file is a working-tree file, read as
the judgement reads it, so its change moves `worktree`."""


class Stopped(Exception):
    """The apply stopped once its grants were laid out, before its first write past the fetch."""


@dataclasses.dataclass
class Fixture:
    priv: Path
    pub: Path
    pub_remote: Path
    other: Path


def fixture(world) -> Fixture:
    """The scopes fixture's `priv` drafting every act, its scope's store fetched, a Moves file and a configuration
    each holding a comment line, the configuration marked `assume-unchanged`, notes that cite only what `pub` holds,
    and one drafted Entry committed on a branch of its own, `BRANCH`; `other`, a clone of `priv`'s remote whose own
    validation moves its Ledger."""
    scopes = scopes_fixture(world)
    priv = scopes.priv
    configured(world, priv, DRAFT_ALL + HELD, "draft every act")
    write_lf(priv / ".tessera/moves", HELD)
    landed(world, priv, {CITING: "# Notes\n\nSee pub::@-1 and its section pub::@-1.2.\n"},
           "a held Moves file, and notes citing what pub holds")
    other = world.clone(scopes.priv_remote, "other-clone")
    ok(world.tessr(priv, "system", "fetch"), "fetch in priv")
    assert (Path(world.git(priv, "rev-parse", "--absolute-git-dir")) / STORE / "HEAD").is_file(), \
        "the fetch made no store of the scope pub"
    world.git(priv, "switch", "-q", "-c", BRANCH)
    ok(world.tessr(priv, "mint", "adr", "Drafted"), "mint in priv")
    world.commit_all(priv, "a drafted entry")
    world.git(priv, "update-index", "--assume-unchanged", ".tessera/registries.toml")
    world.tessr(priv, "system", "engine", "stop")
    return Fixture(priv, scopes.pub, scopes.pub_remote, other)


def held_again(path: Path) -> None:
    """The comment line `HELD` of the file at `path` rewritten as `HELD_AGAIN`, the file's size kept."""
    data = path.read_bytes()
    assert data.count(HELD.encode()) == 1, data
    path.write_bytes(data.replace(HELD.encode(), HELD_AGAIN.encode()))


def changed(world, at: Fixture, kind: str) -> None:
    """Between the plan and the apply: one input of the coordinate changed, and no other."""
    priv = at.priv
    store = Path(world.git(priv, "rev-parse", "--absolute-git-dir")) / STORE
    if kind == "index":
        citing = priv / spelled(CITING)
        kept = citing.read_bytes()
        citing.write_bytes(kept + ADDED.encode())
        world.git(priv, "add", spelled(CITING))
        citing.write_bytes(kept)
    elif kind == "worktree":
        citing = priv / spelled(CITING)
        citing.write_bytes(citing.read_bytes() + ADDED.encode())
    elif kind == "moves":
        held_again(priv / ".tessera/moves")
    elif kind == "unlisted moves":
        world.git(priv, "update-index", "--assume-unchanged", ".tessera/moves")
        held_again(priv / ".tessera/moves")
    elif kind == "configuration":
        held_again(priv / ".tessera/registries.toml")
    elif kind == "scopes":
        landed(world, at.pub, {"docs/more.md": "# More\n"}, "pub moves")
        world.git(store, "fetch", "-q", "--depth=1", str(at.pub_remote), "+refs/heads/main:refs/tessera/tip")
    elif kind == "head":
        commit = world.git(priv, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "the same tree")
        world.git(priv, "update-ref", "--no-deref", "HEAD", commit)
    elif kind == "refs":
        world.git(priv, "update-ref", "refs/heads/elsewhere", "HEAD")
    elif kind == "ledgers":
        world.git(at.other, "switch", "-q", "-c", "elsewhere")
        ok(world.tessr(at.other, "mint", "adr", "Drafted elsewhere"), "mint in another clone")
        ok(world.tessr(at.other, "draft", "stop"), "the validation of another clone")
        world.tessr(at.other, "system", "engine", "stop")
    else:
        raise AssertionError(f"no change for the input {kind}")


def undone(world, at: Fixture, kind: str, kept: str) -> None:
    """The change of `kind` undone, so the next input is changed from the fixture as it was; `kept`, the scope's tip
    as the fixture left it."""
    priv = at.priv
    store = Path(world.git(priv, "rev-parse", "--absolute-git-dir")) / STORE
    if kind == "index":
        world.git(priv, "reset", "-q", "--", spelled(CITING))
    elif kind == "worktree":
        world.git(priv, "checkout", "-q", "--", spelled(CITING))
    elif kind in ("moves", "unlisted moves", "configuration"):
        path = priv / (".tessera/registries.toml" if kind == "configuration" else ".tessera/moves")
        path.write_bytes(path.read_bytes().replace(HELD_AGAIN.encode(), HELD.encode()))
        if kind == "unlisted moves":
            world.git(priv, "update-index", "--no-assume-unchanged", ".tessera/moves")
    elif kind == "scopes":
        world.git(store, "update-ref", "refs/tessera/tip", kept)
    elif kind == "head":
        world.git(priv, "symbolic-ref", "HEAD", f"refs/heads/{BRANCH}")
    elif kind == "refs":
        world.git(priv, "update-ref", "-d", "refs/heads/elsewhere")


def validated(world, at: Fixture, monkeypatch, kind: str | None) -> dict:
    """`tessr draft stop` served in-process as the engine serves one request, `kind` changed between its plan and its
    apply, the apply stopped once its grants are laid out: how often the request judged the working tree
    (`validation`) and planned its stale rewrites (`stale rewrites`), and the coordinate each judgement read, in
    order."""
    from tessr.citations import check as checking
    from tessr.engine import service as served
    from tessr.foundation import gitio

    counts = {"validation": 0, "stale rewrites": 0}
    read: dict[str, list] = {"validation": [], "stale rewrites": []}
    applying = []
    real_run, real_sync, real_layout = checking.run, served.Service.sync, served.Service._sync_layout
    real_planned, real_once = served.Service._stale_planned, served.Service._judged_once

    def run(*args, **kwargs):
        if kwargs.get("validating"):
            counts["validation"] += 1
        return real_run(*args, **kwargs)

    def planned(self, state, heads, tree):
        counts["stale rewrites"] += 1
        return real_planned(self, state, heads, tree)

    def once(self, judged, git, tree, state, inputs, judge):
        read[judged].append(checking.judged_coordinate(git, tree, state))
        return real_once(self, judged, git, tree, state, inputs, judge)

    def sync(self, plan_only=False, digest=None, validate=False, judge=None):
        if validate:
            applying.append(True)
        answer = real_sync(self, plan_only, digest, validate, judge)
        if plan_only and kind is not None:
            changed(world, at, kind)
        return answer

    def layout(self, state, tree, heads):
        laid = real_layout(self, state, tree, heads)
        if applying:
            raise Stopped
        return laid

    with monkeypatch.context() as patch:
        patch.setattr(checking, "run", run)
        patch.setattr(served.Service, "_stale_planned", planned)
        patch.setattr(served.Service, "_judged_once", once)
        patch.setattr(served.Service, "sync", sync)
        patch.setattr(served.Service, "_sync_layout", layout)
        with pytest.raises(Stopped):
            gitio.serve(lambda: served.Service(at.priv).draft_stop())
    assert applying, f"{kind}: the validation never reached its apply"
    return {"counts": counts, "read": read}


def moved(read: list) -> set[str]:
    """The inputs of the coordinate the apply's judgement read that differ from the plan's."""
    plan, apply = read[0], read[-1]
    return {field.name for field in dataclasses.fields(plan) if getattr(plan, field.name) != getattr(apply, field.name)}


def test_the_apply_reuses_the_plans_judgement_while_its_coordinate_stands_and_judges_again_once_any_input_moves(
        world, monkeypatch):
    at = fixture(world)
    still = validated(world, at, monkeypatch, None)
    assert still["counts"] == {"validation": 1, "stale rewrites": 1}, (
        f"with nothing changed between the plan and the apply, the request judged its tree and planned its stale "
        f"rewrites as {still['counts']}, where the apply reuses the plan's: once each; inputs the apply's coordinate "
        f"read differently from the plan's: validation {moved(still['read']['validation'])}, stale rewrites "
        f"{moved(still['read']['stale rewrites'])}")
    tip = world.git(Path(world.git(at.priv, "rev-parse", "--absolute-git-dir")) / STORE, "rev-parse", "refs/tessera/tip")
    for kind, inputs in CHANGES.items():
        found = validated(world, at, monkeypatch, kind)
        assert moved(found["read"]["validation"]) == inputs, (
            f"the change of {kind} between the plan and the apply moved the inputs "
            f"{sorted(moved(found['read']['validation']))} of the coordinate, where it moves {sorted(inputs)} alone")
        assert found["counts"]["validation"] == 2, (
            f"{kind} changed between the plan and the apply, and the request judged its tree "
            f"{found['counts']['validation']} time(s): the apply reused the plan's judgement of a coordinate that no "
            f"longer stands, where it judges again")
        assert found["counts"]["stale rewrites"] == 2, (
            f"{kind} changed between the plan and the apply, and the request planned its stale rewrites "
            f"{found['counts']['stale rewrites']} time(s), where the apply plans them again")
        undone(world, at, kind, tip)
    unlisted = validated(world, at, monkeypatch, "unlisted moves")
    assert moved(unlisted["read"]["validation"]) == set() and unlisted["counts"] == still["counts"], (
        f"a Moves file rewritten where git's listing does not see it, which the judgement reads from its index blob, "
        f"moved the inputs {sorted(moved(unlisted['read']['validation']))} and judged as {unlisted['counts']}, where "
        f"the coordinate stands, as the judgement's reading does, and the apply reuses the plan's judgement")
    undone(world, at, "unlisted moves", tip)


def test_each_input_dropped_from_the_comparison_lets_the_apply_reuse_a_judgement_the_gate_then_refuses(
        world, monkeypatch):
    """The gate's mutants: the coordinate read with one input blanked, so a change of that input alone is not seen.
    Each must let the apply reuse the plan's judgement, the failure the gate above refuses; an input whose mutant the
    apply still judges again is one the gate does not hold."""
    from tessr.citations import check as checking

    at = fixture(world)
    tip = world.git(Path(world.git(at.priv, "rev-parse", "--absolute-git-dir")) / STORE, "rev-parse", "refs/tessera/tip")
    real = checking.judged_coordinate
    uncaught = {}
    for kind in INPUTS:
        with monkeypatch.context() as patch:
            patch.setattr(checking, "judged_coordinate",
                          lambda git, tree, state, kind=kind: dataclasses.replace(real(git, tree, state), **{kind: None}))
            found = validated(world, at, monkeypatch, kind)
        if found["counts"]["validation"] != 1:
            uncaught[kind] = found["counts"]
        undone(world, at, kind, tip)
    assert uncaught == {}, (
        f"with each input dropped from the coordinate in turn, the apply still judged again after a change of that "
        f"input alone, so the gate does not hold it: {uncaught}")
