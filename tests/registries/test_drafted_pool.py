"""A cold validation in the scan pool (ADR-3.2): in a clone of a branch holding three drafts, its Derived index deleted,
`tessr draft stop` grants the same numbers, writes the same tree and the same `citations` and `scope` records with the
engine's pool at one worker as at one per CPU. The engine is a real process restricted to one CPU, or to every CPU
available, its pool sized by them (`support.limited`); Linux only, where the affinity is set. The ledger commits are
compared by what they grant, since each carries a nonce of its own (ADR-2)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from support.limited import limited_engine
from support.world import write_lf
from tessr.registries.index import INDEX_DIR

DECISIONS = 30
NOTES = 120
DRAFTS = 3
RECORDS = ("citations", "scope")

linux = pytest.mark.skipif(sys.platform != "linux", reason="the engine's CPUs are set by its affinity, Linux's")


def drafted(world) -> tuple[Path, Path]:
    """A remote of `DECISIONS` adopted decisions and `NOTES` notes citing them, and a clone drafting `DRAFTS` more on
    the branch `work`, each cited by a note; its engine stopped."""
    files = {f"docs/dec/DEC-{k}.md": f"# DEC-{k} — Decision {k}\n\nIt follows DEC-{k % DECISIONS + 1}.\n"
             for k in range(1, DECISIONS + 1)}
    files.update({f"notes/note-{k:03}.md": f"# Note {k}\n\nNote {k} follows DEC-{k % DECISIONS + 1}.\n"
                  for k in range(NOTES)})
    remote = world.seeded_remote(extra=files)
    world.record_default(world.root / "seed", remote)
    adopted = world.tessr(world.root / "seed", "adopt", "docs/dec")
    assert adopted.code == 0, f"the adoption: exit {adopted.code}\n{adopted.out}{adopted.err}"
    world.tessr(world.root / "seed", "system", "engine", "stop")
    drafter = world.clone(remote, "drafter")
    world.git(drafter, "switch", "-q", "-c", "work")
    started = world.tessr(drafter, "draft", "start")
    assert started.code == 0, f"tessr draft start: exit {started.code}\n{started.out}{started.err}"
    world.commit_all(drafter, "Draft every act")
    for number in range(DRAFTS):
        minted = world.tessr(drafter, "mint", "dec", f"Drafted decision {number}", "--json")
        assert minted.code == 0, f"the drafted mint: exit {minted.code}\n{minted.out}{minted.err}"
        write_lf(drafter / f"notes/drafted-{number}.md", f"# Drafted {number}\n\nIt cites {minted.json()['id']}.\n")
    world.commit_all(drafter, "the drafted entries")
    world.tessr(drafter, "system", "engine", "stop")
    return remote, drafter


def copied(world, remote: Path, clone: Path, name: str) -> Path:
    """A copy of `clone` and of its remote, the copy's remote the remote's copy, its Derived index deleted."""
    shutil.copytree(remote, world.root / f"{name}.git", symlinks=True)
    shutil.copytree(clone, world.root / name, symlinks=True)
    copy = world.root / name
    world.git(copy, "remote", "set-url", "origin", str(world.root / f"{name}.git"))
    shutil.rmtree(copy / ".git/tessera" / INDEX_DIR, ignore_errors=True)
    world.git(copy, "update-index", "-q", "--refresh", check=False)
    return copy


def validated(world, copy: Path, cpus: set[int]) -> dict[str, object]:
    """`tessr draft stop` in `copy`, its engine restricted to `cpus`: the numbers it granted, the branch's tree, the
    working tree's status and every `citations` and `scope` record."""
    engine, _ = limited_engine(world, copy, None, cpus)
    try:
        stopped = world.tessr(copy, "draft", "stop", "--json")
    finally:
        world.tessr(copy, "system", "engine", "stop")
        engine.wait(60)
    assert stopped.code == 0, f"tessr draft stop on {len(cpus)} CPUs: exit {stopped.code}\n{stopped.out}{stopped.err}"
    mappings = stopped.json()["sync"]["mappings"]
    assert len(mappings) == DRAFTS, f"the validation granted {len(mappings)} numbers: {stopped.out}"
    return {"granted": mappings, "tree": world.git(copy, "rev-parse", "HEAD^{tree}").strip(),
            "status": world.git(copy, "status", "--porcelain", "-uall"),
            "records": {f"{kind}/{path.name}": path.read_bytes() for kind in RECORDS
                        for path in sorted((copy / ".git/tessera" / INDEX_DIR).glob(f"*/{kind}/*.json"))}}


@linux
@pytest.mark.slow
def test_ac589_a_cold_validation_grants_and_writes_the_same_bytes_at_one_worker_and_at_one_per_cpu(world):
    remote, drafter = drafted(world)
    every = os.sched_getaffinity(0)
    assert len(every) >= 2, f"the comparison needs two CPUs at least, this machine gives {len(every)}"
    one = validated(world, copy=copied(world, remote, drafter, "one"), cpus={min(every)})
    each = validated(world, copy=copied(world, remote, drafter, "each"), cpus=every)
    assert len(one["records"]) >= NOTES, sorted(one["records"])[:5]
    for part in ("granted", "tree", "status"):
        assert one[part] == each[part], f"the {part} at one worker differs from one per CPU:\n{one[part]}\n{each[part]}"
    differ = sorted(name for name in set(one["records"]) | set(each["records"])
                    if one["records"].get(name) != each["records"].get(name))
    assert not differ, f"{len(differ)} records differ between one worker and one per CPU: {differ[:10]}"
