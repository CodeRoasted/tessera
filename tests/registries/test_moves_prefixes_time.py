"""The time `check` takes on a Moves file whose lines name as many prefixes as the Ledger records: in proportion to both
together (`support.linear`)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.linear import ON_LINUX, assert_linear, judged_in
from support.oddfiles import MOVES, commit_of, tree_with

LEDGER = "refs/tessera/alloc/records"
LINE_BYTES = 34
"""About what one prefix takes: its `relink` line, and its line of the Ledger's `prefixes`."""


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("prefixes-linear")) as made:
        yield made


@ON_LINUX
def test_relink_lines_and_prefixes_four_times_as_many_take_about_four_times_as_long(judged):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    world, repo = judged.world, judged.repo

    def measured(size: bytes) -> Callable[[], float]:
        numbers = range(1, int(size or 0) // LINE_BYTES + 1)
        prefixes = "REC\n" + "".join(f"P{number}\n" for number in numbers)
        lines = "".join(f"relink\tP{number}-1\tdocs/records/a{number}.md\n" for number in numbers)
        runs = 0

        def once() -> float:
            nonlocal runs
            runs += 1
            head = world.git(repo, "rev-parse", LEDGER)
            tree = tree_with(world, repo, {"prefixes": prefixes.encode()}, head)
            world.git(repo, "update-ref", LEDGER, commit_of(world, repo, tree, head))
            judged.write(MOVES, f"# run {runs}\n{lines}".encode())
            used, code, said = judged.run("check", "--json")
            assert code in (0, 1), said[-2000:]
            return used
        return once

    assert_linear(measured, lambda size: str(size).encode("ascii"), judged=640_000)
