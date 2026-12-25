"""A commit-graph changes no answer, whatever it holds (AC-draft-5017b5-1): git checks its header and trusts the rest."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from support.damage import object_damaged, one_pack
from support.hiding import hiding_fixture, whole_clone
from support.lacking import CHECKS, ask, egit, ended, forgotten, loose, repaired
from support.world import World, removed, run_bounded, write_lf, deletable

from tessr.engine.service import Service
from tessr.foundation import gitio
from tessr.foundation.wire import canonical_json

PLACES = 100
SHARDS = 4


def zeros(start: float, end: float) -> Callable[[bytes], bytes]:
    def damage(data: bytes) -> bytes:
        first, last = int(len(data) * start), int(len(data) * end)
        return data[:first] + bytes(last - first) + data[last:]
    return damage


def one_byte(place: int) -> Callable[[bytes], bytes]:
    """The byte at one of 100 places spread from the first to the last."""
    def damage(data: bytes) -> bytes:
        at = (len(data) - 1) * place // (PLACES - 1)
        return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:]
    return damage


LOST = {"empty": lambda data: b"", "cut to two thirds": lambda data: data[:len(data) * 2 // 3], "zeros": zeros(0, 1),
        **{f"quarter {at + 1} of zeros": zeros(at / 4, (at + 1) / 4) for at in range(4)}}


def no_parent(data: bytes) -> bytes:
    """Each commit's first parent at a place that the file does not have: git stops there, and says so."""
    table = {data[at:at + 4]: int.from_bytes(data[at + 4:at + 12], "big") for at in range(8, 8 + 12 * (data[6] + 1), 12)}
    first, last, changed = table[b"CDAT"], min(end for end in table.values() if end > table[b"CDAT"]), bytearray(data)
    for at in range(first + 20, last, 36):
        changed[at:at + 4] = (0x6FFFFFFF).to_bytes(4, "big")
    return bytes(changed)


DAMAGE = {**LOST, "no parent": no_parent, **{f"one byte, place {at}": one_byte(at) for at in range(PLACES)}}


def replaced(path: Path, data: bytes | None) -> None:
    deletable(path).unlink(missing_ok=True)  # git writes it read-only
    if data is not None:
        path.write_bytes(data)


def misled(world: World, repo: Path, of: str = "--all") -> bytes:
    """What git itself says of the history of `of`, reading the commit-graph as a user's git does."""
    done = run_bounded(["git", "log", "--format=%H %T %P %ct", of], cwd=repo, env=world.env, capture_output=True)
    return done.stdout + done.stderr


def answers(repo: Path) -> dict[str, bytes]:
    """What an engine that starts now answers, asked in this process: 100 places would start a thousand others."""
    service = Service(repo)
    asks = {**{f"check {tree}": lambda tree=tree: service.check(tree, False, None) for tree in ("default", "worktree", "staged")},
            "brief": lambda: service.brief("SPEC-1", "worktree"), "status": service.status,
            "find": lambda: service.find({"words": ["spec", "body"]})}

    def served(ask: Callable[[], object]) -> object:
        service.begin_operation()
        return ask()

    return {name: canonical_json(gitio.serve(lambda ask=ask: served(ask))) for name, ask in asks.items()}


def with_a_graph(world: World, whose: str) -> tuple[Path, Path]:
    """A whole clone whose only commit-graph is its own, or that of a repository it borrows from; and the file."""
    source = hiding_fixture(world)
    repo = lender = whole_clone(world, source, "lossy")
    if whose == "a lender's":
        repo = world.root / "shared"
        world.git(world.root, "clone", "-q", "--shared", str(lender), str(repo))
        world.git(repo, "fetch", "-q", source.as_uri(), "+refs/tessera/*:refs/tessera/*")
        world.clones.append(repo)
    world.git(lender, "commit-graph", "write", "--reachable")
    return repo, lender / ".git/objects/info/commit-graph"


@pytest.mark.parametrize("shard", range(SHARDS))
@pytest.mark.parametrize("whose", ["the clone's", "a lender's"])
def test_a_commit_graph_changes_no_answer_whatever_it_holds(world, monkeypatch, whose, shard):
    # refs: AC-draft-5017b5-1
    """From an empty index, then with that index once the file is gone: no record was made from it."""
    repo, graph = with_a_graph(world, whose)
    whole, index = graph.read_bytes(), repo / ".git/tessera/index"
    world.sandbox_this_process(monkeypatch)
    replaced(graph, None)
    wanted, true = answers(repo), misled(world, repo)
    assert b"E-CITE-IDENTITY" in wanted["check default"], wanted["check default"]
    bad, bites = [], 0
    for name in list(DAMAGE)[shard::SHARDS]:
        replaced(graph, DAMAGE[name](whole))
        bites += misled(world, repo) != true
        for state in ("damaged", "deleted, the index kept"):
            if state == "damaged":
                removed(index)
            else:
                replaced(graph, None)
            found = answers(repo)
            bad += [f"{name}, {state}: {ask}: {found[ask][:200]!r}" for ask in wanted if found[ask] != wanted[ask]]
    assert bad == [], "\n".join(bad)
    assert bites > 5, "git itself reads every damaged file as a whole one: the damage proves nothing"


@pytest.mark.parametrize("how", ["zeros", "quarter 3 of zeros", "no parent"])
def test_a_damaged_pack_beside_a_damaged_commit_graph_is_repaired_by_its_line(world, how):
    # refs: AC-draft-5017b5-1
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    world.git(repo, "commit-graph", "write", "--reachable")
    graph = repo / ".git/objects/info/commit-graph"
    ended(world, repo)
    forgotten(world, repo)
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", "HEAD:docs/bad.md"))
    replaced(graph, DAMAGE[how](graph.read_bytes()))
    errors = [error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer))]
    assert errors and pack.stem in errors[0]["found"], errors
    repaired(world, repo, errors[0]["next"])
    assert ask(world, repo, CHECKS) == wanted


@pytest.mark.parametrize("beside", ["whole refs", "a ref whose object is lost"])
def test_a_lost_object_beside_a_damaged_commit_graph_is_brought_by_its_line(world, beside):
    # refs: AC-draft-5017b5-1
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    world.git(repo, "commit-graph", "write", "--reachable")
    if beside != "whole refs":
        write_lf(repo / ".git/refs/heads/gone", "0123456789" * 4 + "\n")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    graph = repo / ".git/objects/info/commit-graph"
    deletable(loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]).unlink()
    replaced(graph, no_parent(graph.read_bytes()))
    assert b"invalid parent position" in misled(world, repo, "HEAD"), "git reads the damaged file as a whole one"
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    assert ("no-refs" in line) is (beside != "whole refs"), line
    repaired(world, repo, line)
    assert ask(world, repo, CHECKS) == wanted
