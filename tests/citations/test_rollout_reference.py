"""Every Registry's baseline (ADR-21.2) against a naive reading of the same history, over generated ones: at each
first-parent commit, in a full clone and in shallow ones, all asked of one process.

`support.manyregistries.reference` reads the baseline from `git log` and `git show`, one version and one Registry at a
time. A history draws, at each commit, whether the configuration changes; then what it says of each Registry (absent, no
shape, `"all"`, `"new"`), or that it does not parse, or that it goes away, or that an earlier version comes back; and
whether a merged branch brings the change. Its seed names it."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from support.manyregistries import (ABSENT, ALL, CONFIGURATION, NEW, PLAIN, TREE, contents_said, declared, key_of,
                                    reference)
from support.world import run_bounded
from tessr.citations import rollout
from tessr.foundation import gitio
from tessr.foundation.gitio import Git

SEEDS = (1, 2, 3, 4)
COMMITS = 24
REGISTRIES = 7
KEYS = [key_of(number) for number in range(REGISTRIES + 1)]
"""Every Registry a version may declare, and one that none does."""
DEPTHS = (3, 10)
BROKEN = (b"\n[broken\n", b"\xff\xfe")
"""What ends a version that does not parse: no TOML, and no UTF-8."""


def drawn(world, seed: int) -> Path:
    """The repository of `seed`, written by one `git fast-import`: `COMMITS` first-parent commits on `main`."""
    rng = random.Random(seed)
    states = {number: rng.choice((ABSENT, PLAIN, NEW)) for number in range(REGISTRIES)}
    stream: list[bytes] = []
    held: list[bytes] = []
    mark = 0

    def commit(parents: list[int], change: bytes) -> int:
        nonlocal mark
        mark += 1
        stream.append(b"commit refs/heads/main\nmark :%d\ncommitter Test <test@example.invalid> %d +0000\n"
                      b"data 1\nx\n" % (mark, 1700000000 + mark * 60))
        stream.extend(b"%s :%d\n" % (word, parent) for word, parent in zip((b"from", b"merge"), parents))
        stream.append(change)
        return mark

    def written(path: str, data: bytes) -> bytes:
        return b"M 100644 inline %s\ndata %d\n%s\n" % (path.encode(), len(data), data)

    tip = 0
    for number in range(COMMITS):
        kind = rng.choices(("states", "other", "broken", "gone", "back"), (60, 20, 8, 5, 7))[0] if number else "states"
        if kind == "states":
            for chosen in rng.sample(sorted(states), rng.randint(1, 2)):
                states[chosen] = rng.choices((ABSENT, PLAIN, ALL, NEW), (2, 1, 1, 6))[0]
            held.append(declared(states, f"edition {number}").encode())
            change = written(CONFIGURATION, held[-1])
        elif kind == "broken":
            change = written(CONFIGURATION, held[-1] + rng.choice(BROKEN) + b"# %d\n" % number)
        elif kind == "back":
            change = written(CONFIGURATION, rng.choice(held))
        elif kind == "gone":
            change = b"D %s\n" % CONFIGURATION.encode()
        else:
            change = written("notes.txt", b"%d\n" % number)
        parents = [tip] if tip else []
        if tip and rng.random() < 0.25:
            parents.append(commit([tip], change))
        tip = commit(parents, change)
    stream.append(b"done\n")
    repo = world.repo(f"drawn-{seed}")
    ran = run_bounded(["git", "fast-import", "--quiet", "--done"], cwd=repo, env=world.env, input=b"".join(stream),
                      capture_output=True)
    assert ran.returncode == 0, ran.stderr
    return repo


def compared(world, repo: Path, newest: int = COMMITS) -> dict[str, dict[str, str]]:
    """The reference's baselines at each of the `newest` last first-parent commits of `main` that `repo` holds, each
    equal to the product's, the newest commit first."""
    out = {}
    said = contents_said(repo, "main", world.env)
    for commit in list(said)[:newest]:
        out[commit] = reference(repo, commit, KEYS, world.env, said)
        found = gitio.serve(lambda: {key: rollout.baseline(Git(repo), commit, key) for key in KEYS})
        assert found == out[commit], f"{repo.name} at {commit}"
    return out


def test_every_baseline_of_the_drawn_histories_is_the_naive_one(world):
    # refs: AC-draft-ca41c2-1
    kinds = set()
    for seed in SEEDS:
        repo = drawn(world, seed)
        found = compared(world, repo)
        assert len(found) == COMMITS
        kinds |= {TREE if base == TREE else "itself" if base == commit else "older"
                  for commit, bases in found.items() for base in bases.values()}
    assert kinds == {TREE, "itself", "older"}, "the drawn histories miss a kind of baseline"


@pytest.mark.parametrize("depth", DEPTHS)
def test_every_baseline_of_a_shallow_clone_is_the_naive_one_of_what_it_holds(world, depth):
    # refs: AC-draft-ca41c2-1
    """A shallow clone and the full one asked in turn at the same commits, by one process. A run that ends inside the
    shallow clone has the full clone's baseline; one that reaches its boundary starts there, as `git log` shows it."""
    differ = 0
    for seed in SEEDS:
        full = drawn(world, seed)
        clone = world.root / f"shallow-{seed}"
        world.git(world.root, "clone", "-q", "--depth", str(depth), full.as_uri(), str(clone))
        known = compared(world, full, depth)
        found = compared(world, clone)
        assert len(found) == depth
        differ += sum(found[commit] != known[commit] for commit in found)
        compared(world, full, depth)
    assert differ, "no run reaches a boundary, so this proves nothing"
