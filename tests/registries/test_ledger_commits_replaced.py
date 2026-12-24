"""ADR-2.2 and ADR-5.2: a replace ref over a commit that records numbers (a Ledger's head, a purge's floor, a clear's
witness) changes nothing of what a grant reads: no recorded number is given again. Every remote is a local bare
repository, and only the clone that grants holds the replace ref, so what the remote holds is read as it is."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from support.ledgerlanded import ADR, CLEARED, CONFIG, FLOOR, REGISTRIES, configured, intact, land, mint, write_lf
from support.recovery import cleared, raw_commit
from support.view import ok

FETCHED = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",)
TABLE = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
LOOSE = "docs/adr/loose.md"


def counter(world, remote: Path) -> str:
    return world.git(remote, "show", f"{ADR}:counter")


def by_mint(world, repo: Path) -> str:
    return ok(world.tessr(repo, "mint", "adr", "Six"), "mint").out


def by_adoption(world, repo: Path) -> str:
    write_lf(repo / LOOSE, "# Loose\n")
    return ok(world.tessr(repo, "adopt", LOOSE), "adopt").out


def by_validation(world, repo: Path) -> str:
    return ok(world.tessr(repo, "draft", "stop"), "the validation").out


@pytest.mark.parametrize("replaced", [False, True], ids=["control", "replaced"])
@pytest.mark.parametrize("grant", [by_mint, by_adoption, by_validation], ids=lambda grant: grant.__name__)
def test_a_replaced_ledger_head_gives_the_next_number_not_the_last_again(world, grant, replaced):
    # refs: AC-draft-32b49e-1, ADR-2.2, ADR-5.2
    """DOC-5 is granted and never landed; in the clone that grants next, the Ledger's head reads as its parent, whose
    counter is 4."""
    remote, a = intact(world)
    assert mint(world, a, "Five") == ["DOC-5"]
    b = world.clone(remote, "b")
    if grant is by_validation:
        world.git(b, "checkout", "-q", "-b", "work")
        ok(world.tessr(b, "draft", "start"), "draft start")
        assert "-draft-" in mint(world, b, "Six")[0], "the premise: a draft"
        world.commit_all(b, "a draft")
    world.git(b, "fetch", "-q", "origin", *FETCHED)
    head = world.git(remote, "rev-parse", ADR)
    if replaced:
        world.git(b, "replace", head, f"{head}^")
    assert world.git(b, "show", f"{head}:counter") == ("4" if replaced else "5"), "the premise: what plain git reads"
    said = grant(world, b)
    assert "DOC-6" in said and "DOC-5" not in said, said
    assert counter(world, remote) == "6"
    assert world.git(remote, "merge-base", head, ADR) == head, "the grant follows DOC-5's"


def lowered(world, repo: Path, commit: str) -> str:
    """A commit that records what `commit` does, but for its counter, 1."""
    names = world.git(repo, "ls-tree", "--name-only", commit).split()
    files = {name: f"{world.git(repo, 'show', f'{commit}:{name}')}\n" for name in names}
    for name, pattern in (("counter", r"^6$"), ("purged", r"\t6\t"), ("counters", r"\t6\t")):
        if name in files:
            files[name], found = re.subn(pattern, lambda held: held[0].replace("6", "1"), files[name], flags=re.M)
            assert found == 1, (name, files)
    return raw_commit(world, repo, files, "lowered")


@pytest.mark.parametrize("replaced", [False, True], ids=["control", "replaced"])
@pytest.mark.parametrize("end", ["purge", "clear"])
def test_a_replaced_floor_or_witness_gives_no_number_it_records(world, end, replaced):
    # refs: ADR-2.2, ADR-5.2, ADR-13.2
    """DOC-5 and DOC-6 are granted and never landed, so once their Ledger is purged or cleared only the floor or the
    witness, at 6, holds them; in the clone that starts the next Ledger, that commit reads as one at 1."""
    remote, a = intact(world)
    assert mint(world, a, "Five", "Six") == ["DOC-5", "DOC-6"]
    declaring = {CONFIG: (a / CONFIG).read_text("utf-8")}
    without = configured(a, TABLE, "")
    shutil.rmtree(a / "docs/adr")
    if end == "purge":
        land(world, a, "adr is removed", without)
        plan = ok(world.tessr(a, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    else:
        land(world, a, "the documents are removed")
        cleared(world, a, remote)
    land(world, a, "adr is declared again", declaring)
    ref = {"purge": FLOOR, "clear": CLEARED}[end]
    recording = world.git(remote, "rev-parse", ref)
    b = world.clone(remote, "b")
    world.git(b, "fetch", "-q", "origin", ref)
    if replaced:
        world.git(b, "replace", recording, lowered(world, b, recording))
    name = {"purge": "counter", "clear": "counters"}[end]
    read = re.search(r"^(?:DOC\t)?(\d+)", world.git(b, "show", f"{recording}:{name}"), re.M)
    assert read is not None and read[1] == ("1" if replaced else "6"), "the premise: what plain git reads"
    ok(world.tessr(b, "setup", "converge", "--new-ledger", "adr"), "the next Ledger")
    assert mint(world, b, "Seven") == ["DOC-7"]
    assert counter(world, remote) == "7"
