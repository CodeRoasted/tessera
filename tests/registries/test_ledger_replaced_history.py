"""ADR-2.2 and ADR-5.2: a replace ref that hides from plain git the commit a number landed at hides nothing from the
answer about a missing Ledger: it stays refused `E-ALLOC-ABSENT` as a lost one, and nobody is asked to start a new one.
Every remote is a local bare repository.

`Lost`: DOC-1 to DOC-4 minted and landed, a commit landed after them, then the Ledger of `adr` deleted on the remote and
in the view of `b`, a clone no `tessr` ran in, so that no High-water mark of it says that the Ledger existed."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.ledgerlanded import ADR, intact, land
from support.question import at_a_console
from support.world import Result

VIEW = "refs/tessera/fetched/origin/adr"
ANSWER = "[y/N]"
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
