"""ADR-2.2 and ADR-5.2: a replace ref that hides from plain git the commit a number landed at hides nothing from the
answer about a missing Ledger: it stays refused `E-ALLOC-ABSENT` as a lost one, and nobody is asked to start a new one.
Every remote is a local bare repository.

`Lost`: DOC-1 to DOC-4 minted and landed, a commit landed after them, then the Ledger of `adr` deleted on the remote and
in the view of `b`, a clone no `tessr` ran in, so that no High-water mark of it says that the Ledger existed.
`restarted`: those numbers ended by a purge or a clear and freed by a horizon moved past it, then DOC-1 minted and landed
again and that second Ledger lost the same way."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.ledgerlanded import ADR, REGISTRIES, configured, intact, land, mint
from support.question import at_a_console
from support.recovery import cleared
from support.view import ok
from support.world import Result

VIEW = "refs/tessera/fetched/origin/adr"
ANSWER = "[y/N]"
TABLE = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
COMMANDS = [("setup", "converge", "--plan"), ("mint", "adr", "Five"), ("setup", "converge")]


@dataclass
class Lost:
    remote: Path
    b: Path
    declared: str
    landed: str
    tip: str
    number: str = "DOC-4"


def lost(world) -> Lost:
    remote, a = intact(world)
    landed = world.git(a, "rev-parse", "HEAD")
    tip = land(world, a, "a note of no registry", {"NOTES.md": "Nothing numbered.\n"})
    return Lost(remote, without_its_ledger(world, remote), world.git(a, "rev-parse", f"{landed}^"), landed, tip)


def without_its_ledger(world, remote: Path) -> Path:
    """`b`, once the Ledger of `adr` is deleted on `remote` and in its view."""
    b = world.clone(remote, "b")
    world.git(b, "fetch", "-q", "origin", f"+{ADR}:{VIEW}")
    world.git(remote, "update-ref", "-d", ADR)
    world.git(b, "update-ref", "-d", VIEW)
    assert not (b / ".git/tessera/high-water.json").exists(), "the premise: `b` never saw the Ledger"
    return b


def restarted(world, end: str) -> tuple[Lost, str]:
    """The second Ledger lost, and the horizon, a commit after the one the purge or the clear read."""
    remote, a = intact(world)
    without = configured(a, TABLE, "")
    shutil.rmtree(a / "docs/adr")
    if end == "purge":
        land(world, a, "adr is removed", without)
        plan = ok(world.tessr(a, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    else:
        land(world, a, "the documents are removed")
        cleared(world, a, remote)
        land(world, a, "installed again", without)
    horizon = land(world, a, "a note of no registry", {"NOTES.md": "Nothing numbered.\n"})
    ok(world.tessr(a, "setup", "horizon", horizon), "horizon")
    land(world, a, "the horizon")
    declared = land(world, a, "adr is declared again", configured(a, "", f"\n{TABLE}"))
    ok(world.tessr(a, "setup", "converge", "--new-ledger", "adr"), "the second Ledger")
    assert mint(world, a, "Again") == ["DOC-1"], "the premise: the horizon freed the numbers"
    landed = land(world, a, "DOC-1 again")
    b = without_its_ledger(world, remote)
    kept = {"purge": "refs/tessera/floor/DOC", "clear": "refs/tessera/cleared"}[end]
    assert kept in world.remote_refs(remote), "the premise: the record of the counter 4 stands"
    world.owned.discard(remote)  # the harness gives no word for a Ledger a purge or a clear ended
    return Lost(remote, b, declared, landed, landed, "DOC-1"), horizon


def nothing(world, fx: Lost) -> None:
    """The control: no replace ref."""


def rootless(world, fx: Lost) -> None:
    """The landing reads as a root, so as the commit that declared the Registry, whose tree states every number."""
    world.git(fx.b, "replace", "--graft", fx.landed)


def skipped(world, fx: Lost) -> None:
    """The landing is no commit of the history: the numbers read as added by the next one."""
    world.git(fx.b, "replace", "--graft", fx.tip, fx.declared)


def emptied(world, fx: Lost) -> None:
    """The tip reads as the declaring commit, whose tree states no number."""
    world.git(fx.b, "replace", fx.tip, fx.declared)


def refs_and_files(world, fx: Lost) -> tuple[str, str]:
    return world.git(fx.remote, "for-each-ref"), world.git(fx.b, "status", "--porcelain")


def refused_as_lost(fx: Lost, result: Result) -> str | None:
    """What differs, in one line, from the refusal that names the landing; None when nothing does."""
    said = result.err + result.out
    named = (f"though the default branch added {fx.number} at {fx.landed[:12]} after declaring the registry at "
             f"{fx.declared[:12]}: ")
    if ANSWER in said:
        return f"exit {result.code}, offered as a new Ledger: {said}"
    if result.code != 1 or said.count("error[E-ALLOC-ABSENT]") != 1:
        return f"exit {result.code}: {said}"
    return None if named in said else f"no {named!r}: {said}"


def every_command_refuses(world, fx: Lost) -> None:
    before = refs_and_files(world, fx)
    found = {}
    for argv in COMMANDS:
        for how, result in (("no terminal", world.tessr(fx.b, *argv)),
                            ("y typed", at_a_console(world, fx.b, *argv, typed="y\n"))):
            found[f"{' '.join(argv)}, {how}"] = refused_as_lost(fx, result) or (
                None if refs_and_files(world, fx) == before else "refused, and it wrote")
    assert not {told: why for told, why in found.items() if why}, json.dumps(found, indent=1)


@pytest.mark.parametrize("hide", [nothing, rootless, skipped, emptied], ids=lambda hide: hide.__name__)
def test_a_lost_ledger_is_refused_whatever_a_replace_ref_hides(world, hide):
    # refs: AC-460, ADR-2.2, ADR-5.2
    fx = lost(world)
    hide(world, fx)
    first = world.git(fx.b, "rev-list", "--first-parent", "origin/main").split()
    assert first == {nothing: [fx.tip, fx.landed, fx.declared], rootless: [fx.tip, fx.landed],
                     skipped: [fx.tip, fx.declared], emptied: [fx.tip]}[hide], "the premise: what plain git reads"
    every_command_refuses(world, fx)


@pytest.mark.parametrize("grafted", [False, True], ids=["control", "grafted"])
@pytest.mark.parametrize("end", ["purge", "clear"])
def test_a_counter_the_horizon_freed_stays_freed_whatever_a_replace_ref_hides(world, end, grafted):
    # refs: AC-460, ADR-2.2, ADR-5.2
    """The horizon is grafted to a root, so plain git no longer finds the commit the purge or the clear read behind it:
    read so, their counter 4 is in force again, and DOC-1, below it, shows no lost Ledger."""
    fx, horizon = restarted(world, end)
    if grafted:
        world.git(fx.b, "replace", "--graft", horizon)
    behind = world.git(fx.b, "rev-list", horizon).split()[1:]
    assert bool(behind) != grafted, "the premise: what plain git reads behind the horizon"
    every_command_refuses(world, fx)
