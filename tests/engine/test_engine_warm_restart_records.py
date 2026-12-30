"""A restarted engine over a warm Derived index writes no record on its first check (ADR-3.3.4): every record its check
reads is held, and a `walks` record, whose key holds no tip, is written only when the walk advanced past the tip it
records. The tree walks: its remote moved `DEC-1`'s file by a commit before the clone, so a check follows that row
through history."""

from __future__ import annotations

import os
from pathlib import Path

FILES = {f"docs/dec/DEC-{k}.md": f"# DEC-{k} — Decision {k}\n\nIt follows DEC-{k % 3 + 1}.\n" for k in (1, 2, 3)}


def moved_clone(world, name: str) -> Path:
    """A fresh clone of a remote whose three entries were adopted, then `DEC-1`'s file moved by a commit."""
    remote = world.seeded_remote(extra=FILES)
    seed = world.root / "seed"
    world.record_default(seed, remote)
    adopted = world.tessr(seed, "adopt", "docs/dec")
    assert adopted.code == 0, f"the adoption: exit {adopted.code}\n{adopted.out}{adopted.err}"
    world.git(seed, "mv", "docs/dec/DEC-1.md", "docs/dec/DEC-1-moved.md")
    world.commit_all(seed, "Move DEC-1, so that a check follows its row by a history walk")
    world.git(seed, "push", "-q", "origin", "HEAD")
    world.tessr(seed, "system", "engine", "stop")
    return world.clone(remote, name)


def written(clone: Path) -> dict[str, tuple[int, bytes]]:
    """Every record of the clone's Derived index, of whatever build, by path: its inode and its bytes. A record is
    written to a temporary file moved over its path, so a rewrite of the same bytes changes its inode; a read touches
    its modification time, which is not compared."""
    out = {}
    for path in sorted((clone / ".git/tessera/index").glob("*/*/*.json")):
        out[path.relative_to(clone).as_posix()] = (os.stat(path).st_ino, path.read_bytes())
    return out


def test_a_restarted_engine_over_a_warm_index_writes_no_record_on_its_first_check(world):
    clone = moved_clone(world, "warm")
    cold = world.tessr(clone, "check", "--json")
    assert cold.code == 0, f"the cold check: exit {cold.code}\n{cold.out}{cold.err}"
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert stopped.code == 0, f"the cold engine's stop: exit {stopped.code}\n{stopped.out}{stopped.err}"
    before = written(clone)
    assert any("/walks/" in path for path in before), f"the cold check walked nothing: {sorted(before)}"
    warm = world.tessr(clone, "check", "--json")
    assert warm.code == 0, f"the warm check: exit {warm.code}\n{warm.out}{warm.err}"
    after = written(clone)
    changed = sorted(path for path in after if before.get(path) != after[path])
    assert not changed, f"the restarted engine's first check wrote {len(changed)} record(s) it held or did not: {changed}"
