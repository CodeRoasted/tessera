"""AC-23: a number may be a timestamp, and no step of an adoption or of a creation is taken once per skipped number
(ADR-5.2). A run that took one would not end: the numbers skipped are over 2 x 10^11."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.recording_git import recorded, recording
from support.view import ok
from support.world import write_lf as _write_lf

ZK = "refs/tessera/alloc/zk"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.zk]
prefix = "ZK"
title = "Notes"
counter_start = 1

[registries.zk.storage]
kind = "directory"
path = "docs/zk"
file_name = "{PREFIX}-{n}.md"
"""
STAMP = 202612231507
SKIPPED = f"ZK-2 to ZK-{STAMP - 1}: tessr mint never grants them; a file that states one is still adopted at it"
NEAR = "ZK-2: tessr mint never grants it; a file that states it is still adopted at it"


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def ready(world, remote: Path, name: str, number: int) -> Path:
    clone = world.clone(remote, name)
    write_lf(clone / f"docs/zk/ZK-{number}.md", "# A note\n")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    world.tessr(clone, "system", "engine", "stop")
    return clone


def test_a_timestamp_is_adopted_with_one_line_and_the_work_of_a_near_number(world):
    # refs: AC-23
    remote = world.seeded_remote(REGISTRIES)
    first = world.clone(remote, "first")
    assert ok(world.tessr(first, "mint", "zk", "One", "--json"), "mint").json()["id"] == "ZK-1"
    head, runs = world.git(remote, "rev-parse", ZK), {}
    for number, skipped in ((3, NEAR), (STAMP, SKIPPED)):
        world.git(remote, "update-ref", ZK, head)
        clone, path = ready(world, remote, f"n{number}", number), f"docs/zk/ZK-{number}.md"
        planned = ok(world.tessr(clone, "adopt", path, "--plan"), "the plan")
        assert planned.out.count("skip") == 1 and f"would skip {skipped}" in planned.out.splitlines(), planned.out
        world.tessr(clone, "system", "engine", "stop")
        env, log = recording(world, f"git-{number}")
        adopted = ok(world.tessr(clone, "adopt", path, env=env), "the adoption")
        world.tessr(clone, "system", "engine", "stop")
        assert f"adopted ZK-{number}\t{path}" in adopted.out.splitlines(), adopted.out
        assert adopted.out.count("skip") == 1 and f"skipped {skipped}" in adopted.out.splitlines(), adopted.out
        runs[number] = len(recorded(log))
        rows = world.ledger_file(remote, ZK, "entries").splitlines()
        assert [line.split("\t")[0] for line in rows] == ["1", str(number)], rows
    assert 0 < runs[STAMP] == runs[3], runs


@pytest.mark.parametrize("number, skipped", [(STAMP, SKIPPED), (3, NEAR)], ids=["a-timestamp", "a-near-number"])
def test_a_convergence_starts_a_ledger_over_a_timestamp(world, number, skipped):
    # refs: AC-23
    remote = world.seeded_remote(REGISTRIES, {"docs/zk/ZK-1.md": "# One\n", f"docs/zk/ZK-{number}.md": "# A note\n"})
    clone = world.clone(remote, "a")
    created = ok(world.tessr(clone, "setup", "converge"), "converge")
    assert f"skipped {skipped}" in created.out.splitlines(), created.out + created.err
    assert ok(world.tessr(clone, "mint", "zk", "Next", "--json"), "mint").json()["id"] == f"ZK-{number + 1}"
