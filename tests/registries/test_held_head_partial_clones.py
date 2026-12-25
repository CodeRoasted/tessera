"""A partial clone, `git clone --filter=…`, whose git brought a Ledger head that the remote's Ledger lost since: its commit
is here, its files may not be, and the remote may no longer have them. A head that cannot be read counts for nothing, and
stops nobody (ADR-2.2, *A Ledger head that git holds is on record too*).

What the clone asks for is read at the remote's own door: every object id that a `git-upload-pack` was asked for, git's
own fetches of a missing file included, which no recording `git` on `PATH` sees."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

from support.held import Held, claimed, drafting, given, mint, number, passed, said, three, validated, withdraw
from support.installed import decision, land, ok
from support.stale import RESET, cloned
from support.world import write_lf

posix = pytest.mark.skipif(sys.platform == "win32", reason="the remote's door is a shell script that git starts")
filters = pytest.mark.parametrize("kept", ["blob:none", "tree:0"])
served = pytest.mark.parametrize("cleans", [False, True], ids=["still served", "thrown away"])
WANT = re.compile(rb"want ([0-9a-f]{40})")


def partial(held: Held, kept: str = "blob:none", *, grants: bool) -> Path:
    """A partial clone of the remote, held as B. Where it `grants`, it was given `DEC-4`, on which `S` is then built: that
    grant made git's log of its view, which names each head that git brings from then on."""
    held.world.git(held.remote, "config", "uploadpack.allowFilter", "true")
    held.b = cloned(held.world, held.remote, "partial", f"--filter={kept}")
    ok(held.world, held.b, "setup", "hooks")
    held.fetched()
    if grants:
        assert number(mint(held, title="Of the partial clone")) == "DEC-4"
        held.base = held.head()
    return held.b


def cleaned(held: Held) -> None:
    """The host throws away what no ref of the remote names."""
    held.world.git(held.remote, "gc", "-q", "--prune=now")
    assert held.world.git(held.remote, "cat-file", "-t", held.s, check=False) == "", "the premise: the remote has no S"


def ids_of(held: Held, head: str) -> set[str]:
    """The objects that `head` alone brings beside the Ledger as it was set back: its commit, its tree, its files."""
    listed = held.world.git(held.remote, "rev-list", "--objects", head, f"^{held.base}")
    return {line.split(" ")[0] for line in listed.splitlines()}


class Door:
    """What B asks the remote for from now on."""

    def __init__(self, held: Held):
        self.directory = held.world.root / "asked"
        self.directory.mkdir()
        door = held.world.root / "door"
        write_lf(door, f'#!/bin/sh\ntee "{self.directory}/$$" | git-upload-pack "$@"\n')
        door.chmod(0o755)
        held.world.git(held.b, "config", "remote.origin.uploadpack", str(door))

    def wanted(self) -> set[str]:
        """Every object asked for since the last call."""
        out: set[str] = set()
        for path in sorted(self.directory.iterdir()):
            out |= {one.decode("ascii") for one in WANT.findall(path.read_bytes())}
            os.unlink(path)
        return out


# -- a head that git's log names --------------------------------------------------------------------------------------

@filters
def test_a_head_whose_files_the_remote_still_gives_is_passed_over(world, kept):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    partial(held, kept, grants=True)
    s = held.lost(given("DEC-5"))
    answer = ok(world, held.b, "mint", "adr", "Of B", "--json").json()
    assert (answer["id"], answer.get("passed_over")) == ("DEC-6", [passed(s, "DEC-5")]), answer


@filters
def test_a_head_that_the_remote_threw_away_hides_no_other(world, kept):
    # refs: AC-draft-592518-1, ADR-2.2
    """Two heads are lost, and the host still has the files of one."""
    held = three(world, granted=False)
    partial(held, kept, grants=True)
    whole = held.lost(given("DEC-5"))
    world.git(held.remote, "update-ref", "refs/keep/whole", whole)
    held.a = cloned(world, held.remote, "c")
    held.lost(claimed(6))
    cleaned(held)
    first, second = (ok(world, held.b, "mint", "adr", title, "--json").json() for title in ("One more", "Another"))
    assert (first["id"], first.get("passed_over")) == ("DEC-6", [passed(whole, "DEC-5")]), first
    assert (second["id"], second.get("passed_over")) == ("DEC-7", None), second


def minted(held: Held) -> None:
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-5", []), done.err


def adopted(held: Held) -> None:
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    for options in (("--plan",), ()):
        done = ok(held.world, held.b, "adopt", "docs/adr/loose.md", *options)
        assert "DEC-5" in done.out and said(done) == [], done.out + done.err


def drafts_validated(held: Held) -> None:
    for done in validated(held, held.b):
        assert "DEC-5" in done.out and said(done) == [], done.out + done.err


def reset_planned(held: Held) -> None:
    answer = ok(held.world, held.b, *RESET, "--plan", "--json").json()
    assert (answer["floor"], [one["commit"] for one in answer["parents"]]) == (4, [held.base]), answer


@pytest.mark.parametrize("act", [minted, adopted, drafts_validated, reset_planned], ids=lambda act: act.__name__)
def test_a_head_that_the_remote_threw_away_stops_no_act_and_says_nothing(world, act):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    partial(held, grants=True)
    if act is drafts_validated:
        drafting(held, held.b)
    held.lost(given("DEC-5"))
    cleaned(held)
    act(held)


@posix
@filters
def test_the_remote_is_asked_once_for_the_files_it_threw_away(world, kept):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    partial(held, kept, grants=True)
    s = held.lost(given("DEC-5"))
    its = ids_of(held, s)
    cleaned(held)
    door = Door(held)
    assert number(mint(held)) == "DEC-5"
    assert door.wanted() & its, "git's log names S, so its files are asked for"
    for title, gave in (("The next", "DEC-6"), ("In another engine", "DEC-7")):
        assert number(mint(held, title=title)) == gave
        assert not door.wanted() & its, f"{title}: S could not be read, and is asked for again"
        ok(world, held.b, "system", "engine", "stop")


CUT = """#!{python}
import os, subprocess, sys
served = subprocess.Popen(["git-upload-pack", *sys.argv[1:]], stdin=subprocess.PIPE)
while asked := os.read(0, 65536):
    if os.path.exists({flag!r}) and any(one in asked for one in {ids!r}):
        os.unlink({flag!r})
        served.kill()
        sys.exit(1)
    served.stdin.write(asked)
    served.stdin.flush()
served.stdin.close()
sys.exit(served.wait())
"""
"""The remote's door, whose line breaks once, as it is asked for one of `ids`, and holds from then on."""


@posix
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a fetch that broke, and an ls-remote that answers after it, "
                                                              "have S taken for thrown away")
@pytest.mark.parametrize("act", [("adopt", "docs/adr/loose.md", "--plan"), ("mint", "adr", "As it breaks")],
                         ids=["a plan", "a mint"])
def test_a_line_that_broke_once_does_not_have_the_head_taken_for_thrown_away(world, act):
    # refs: AC-draft-592518-1, ADR-2.2
    """What the act that met the break may answer is not judged here: the next one is, in another engine after the mint."""
    held = three(world, granted=False)
    partial(held, grants=True)
    s = held.lost(given("DEC-5", "DEC-6"))
    flag, door = world.root / "break-once", world.root / "door"
    flag.touch()
    write_lf(door, CUT.format(python=sys.executable, flag=str(flag), ids=[one.encode("ascii") for one in ids_of(held, s)]))
    door.chmod(0o755)
    world.git(held.b, "config", "remote.origin.uploadpack", str(door))
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    world.tessr(held.b, *act)
    if flag.exists():
        pytest.fail("the premise: the act asks for the files of S", pytrace=False)
    if act[0] == "mint":
        ok(world, held.b, "system", "engine", "stop")
    done = mint(held)
    assert number(done) not in ("DEC-5", "DEC-6"), f"{number(done)} is given twice"


# -- a head that no log names -----------------------------------------------------------------------------------------

@posix
@filters
@served
def test_the_search_of_the_objects_asks_the_remote_for_nothing(world, kept, cleans):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    partial(held, kept, grants=False)
    s = held.lost(given("DEC-4"))
    assert not world.git(held.b, "log", "-g", "--format=%H", held.view, check=False), "the premise: no log of the view"
    its = ids_of(held, s)
    if cleans:
        cleaned(held)
    door = Door(held)
    done = mint(held)
    assert not door.wanted() & its, "the search fetched a file of S"
    assert (number(done), said(done)) == ("DEC-4", []), "no log names S, and its files are not in the clone"


@served
def test_a_registry_purged_and_declared_again_stops_no_mint_of_a_partial_clone(world, cleans):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True, notes=True)
    repo = partial(held, grants=False)
    assert decision(world, held.a, "Four") == "DEC-4"
    held.s = held.head()
    held.fetched()
    owner = cloned(world, held.remote, "owner")
    world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    withdraw(owner)
    land(world, owner, "adr is withdrawn")
    plan = ok(world, owner, "ledger", "purge", "adr", "--plan", "--json").json()
    ok(world, owner, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"])
    world.git(owner, "revert", "--no-edit", "HEAD")
    world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    land(world, owner, "adr is declared again")
    ok(world, owner, "setup", "converge")
    if cleans:
        cleaned(held)
    held.fetched("--prune")
    world.git(repo, "merge", "-q", "--ff-only", "origin/main")
    assert number(mint(held)) == "DEC-5", "the floor of the purge stands at DEC-4"
