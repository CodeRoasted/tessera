"""Prototype, row 2: is a number given to a second document, once a hand took a Ledger back? Each case prints what the next
mint does; `-rP` shows it."""

from __future__ import annotations

import re

import pytest

from support.held import mint, three
from support.installed import land
from support.ledgerstates import set_ref
from support.world import World, local_repo_with

LOCAL = "refs/tessera/alloc/dec"


def outcome(result, lost: str) -> str:
    found = re.search(r"\b((?:ADR|DEC)-\d+)\b", result.out) if result.code == 0 else None
    if found:
        return "TWICE" if found[1] == lost else f"passes over, gives {found[1]}"
    return "refused " + (re.search(r"E-[A-Z-]+", result.out + result.err) or ["?"])[0]


@pytest.mark.parametrize("twin", ["alone", "with its twin"])
@pytest.mark.parametrize("back", ["rewound", "deleted"])
@pytest.mark.parametrize("where", ["nowhere", "branch", "landed"])
@pytest.mark.parametrize("minter", ["never fetched", "git fetched", "read"])
def test_remote(world: World, minter: str, where: str, back: str, twin: str) -> None:
    held = three(world, granted=False)
    made = mint(held, held.a, "Four")
    assert "DEC-4" in made.out, made.out + made.err
    if where == "landed":
        land(world, held.a, "The fourth")
    elif where == "branch":
        world.git(held.a, "switch", "-q", "-c", "four")
        world.git(held.a, "add", "-A")
        world.git(held.a, "commit", "-q", "--no-verify", "-m", "The fourth")
        world.git(held.a, "push", "-q", "--no-verify", "origin", "four")
    if minter == "git fetched":
        held.fetched()
    elif minter == "read":
        world.tessr(held.b, "system", "fetch")
    held.set_to(held.base if back == "rewound" else None)
    if twin != "alone":
        set_ref(world, held.remote, "refs/tessera/seen/adr", held.base if back == "rewound" else None)
    if minter == "git fetched":
        held.fetched()
    done = mint(held)
    print(f"RESULT remote | {back} {twin} | doc {where} | minter {minter} | {outcome(done, 'DEC-4')}")
    print(done.out + done.err)


@pytest.mark.parametrize("twin", ["alone", "with its twin"])
@pytest.mark.parametrize("back", ["rewound", "deleted"])
@pytest.mark.parametrize("where", ["nowhere", "branch", "landed"])
def test_local(world: World, where: str, back: str, twin: str) -> None:
    repo = local_repo_with(world, {"docs/dec/.gitkeep": ""})
    first = world.tessr(repo, "mint", "dec", "One")
    assert first.code == 0, first.out + first.err
    world.commit_all(repo, "one")
    base = world.git(repo, "rev-parse", LOCAL).strip()
    made = world.tessr(repo, "mint", "dec", "Two")
    assert "DEC-2" in made.out, made.out + made.err
    if where == "nowhere":
        world.git(repo, "clean", "-fdq", "docs")
    elif where == "branch":
        world.git(repo, "switch", "-q", "-c", "two")
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "two")
        world.git(repo, "switch", "-q", "main")
    else:
        world.commit_all(repo, "two")
    for ref in (LOCAL, *(("refs/tessera/seen/dec",) if twin != "alone" else ())):
        world.git(repo, "update-ref", *((ref, base) if back == "rewound" else ("-d", ref)))
    done = world.tessr(repo, "mint", "dec", "Other")
    print(f"RESULT local | {back} {twin} | doc {where} | {outcome(done, 'DEC-2')}")
    print(done.out + done.err)


@pytest.mark.parametrize("back", ["rewound", "deleted"])
def test_the_printed_line_puts_it_back(world: World, back: str) -> None:
    """A clone that never saw the lost number puts the Ledger back from its twin, by the line it is given."""
    held = three(world, granted=False)
    mint(held, held.a, "Four")
    whole = held.head()
    held.set_to(held.base if back == "rewound" else None)
    done = mint(held)
    shown = done.out + done.err
    print(f"RESULT way out | {back} |", re.findall(r"next: .*", shown))
    line = re.search(r"git push \S+ [0-9a-f]{40}:refs/tessera/alloc/adr", shown)
    if back == "rewound":
        world.git(held.b, *line[0].split()[1:])
        assert held.head() == whole
        assert "DEC-5" in mint(held).out


def test_two_clones_at_once(world: World) -> None:
    from registries.test_allocator_concurrency import two_clones_minting
    remote = world.seeded_remote()
    clones, results, elapsed = two_clones_minting(world, remote, ("left", "right"), count=30)
    numbers = results[clones[0]][0] + results[clones[1]][0]
    refs = world.remote_refs(remote)
    print(f"RESULT race | {len(numbers)} mints, {len(set(numbers))} numbers, {elapsed:.1f} s, failed "
          f"{[results[clone][2][:1] for clone in clones]}, twin level {refs.get('refs/tessera/seen/dec') == refs['refs/tessera/alloc/dec']}")


OLD_LINES = [f"+refs/tessera/{ours}/*:refs/tessera/{theirs}/origin/*" for ours, theirs in (
    ("alloc", "fetched"), ("reset", "fetched-reset"), ("floor", "fetched-floor"))]


@pytest.mark.parametrize("seen", ["read", "git fetched"])
def test_the_lines_of_a_dev7_clone(world: World, seen: str) -> None:
    """git's own fetch still has dev7's lines: they set the view back after Tessera read the number."""
    held = three(world, granted=False)
    for line in OLD_LINES:
        if line not in world.git(held.b, "config", "--get-all", "remote.origin.fetch"):
            world.git(held.b, "config", "--add", "remote.origin.fetch", line)
    mint(held, held.a, "Four")
    if seen == "read":
        world.tessr(held.b, "status")
        world.tessr(held.b, "system", "fetch") if world.git(held.b, "rev-parse", held.view) != held.head() else None
    else:
        held.fetched()
    held.set_to(held.base)
    for line in OLD_LINES:
        if line not in world.git(held.b, "config", "--get-all", "remote.origin.fetch"):
            world.git(held.b, "config", "--add", "remote.origin.fetch", line)
    held.fetched()
    print(f"RESULT dev7 lines | {seen} | view back {world.git(held.b, 'rev-parse', held.view) == held.base} |", outcome(mint(held), "DEC-4"))


def test_the_remote_renamed(world: World) -> None:
    held = three(world, granted=False)
    mint(held, held.a, "Four")
    world.tessr(held.b, "system", "fetch")
    world.git(held.b, "remote", "rename", "origin", "up")
    path = held.b / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    path.write_text(text.replace('remote = "origin"', 'remote = "up"') if 'remote = "origin"' in text else text + '\n[allocator]\nremote = "up"\n')
    land(world, held.b, "The remote's new name", "up")
    world.git(held.b, "fetch", "-q", "up")
    held.set_to(held.base)
    done = mint(held)
    print("RESULT renamed |", outcome(done, "DEC-4"), (done.out + done.err)[:300])


def test_a_head_that_tessera_fetched_and_refused(world: World) -> None:
    """The remote goes back, another clone gives DEC-4 and DEC-5 again, this one is refused, and the first Ledger is put back by force."""
    held = three(world, granted=False)
    mint(held, held.a, "Four")
    world.tessr(held.b, "system", "fetch")
    first = held.head()
    held.set_to(held.base)
    from support.stale import cloned
    c = cloned(world, held.remote, "c")
    for title in ("Other four", "Other five"):
        mint(held, c, title)
    refused = world.tessr(held.b, "system", "fetch")
    held.set_to(first)
    print("RESULT refused head |", refused.code, outcome(mint(held), "DEC-5"))


def test_local_memory_deleted(world: World) -> None:
    repo = local_repo_with(world, {"docs/dec/.gitkeep": ""})
    world.tessr(repo, "mint", "dec", "One")
    base = world.git(repo, "rev-parse", LOCAL).strip()
    world.tessr(repo, "mint", "dec", "Two")
    world.git(repo, "clean", "-fdq", "docs")
    world.git(repo, "update-ref", LOCAL, base)
    first = outcome(world.tessr(repo, "status"), "none")
    print("RESULT local, a read then a mint |", first, outcome(world.tessr(repo, "mint", "dec", "Other"), "DEC-2"))

