"""A Ledger rewound past a number whose High-water mark was not written (ADR-2.2, *The next command moves the mark
before it fetches*): each command that fetches before it writes is refused, an adoption and another Registry's mint
among them. An adoption that did not move the mark first would give that number a second time. A read
whose lazy fetch the unwritable mark stops answers all the same."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.drafts import ADR, DRAFTS_REGISTRIES, FILES, TASKS_REF
from support.failingwrites import WRITE
from support.pairs import pairs
from support.world import run_bounded, write_lf


def prepare(world, clone: Path) -> None:
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.tessr(clone, "mint", "adr", "One").code == 0
    world.commit_all(clone, "one decision")
    world.git(clone, "push", "-q", "origin", "main")


@pytest.mark.parametrize("argv", [("adopt", "docs/adr/foundations.md"), ("setup", "converge"),
                                  ("mint", "tasks", "Oil the hinges")], ids=["adopt", "converge", "other-registry"])
def test_a_command_that_fetches_refuses_a_ledger_rewound_past_an_unwritten_mark(world, argv):
    # refs: AC-draft-fd2ea1-5
    pair = pairs(world, "unmarked-rewound", DRAFTS_REGISTRIES, FILES, prepare)()
    before = pair.shared()
    write_lf(pair.clone / "docs/adr/foundations.md", "# Foundations\n")
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name="high-water.json", after_push=True)
    pair.run("mint", "adr", "Use Postgres")
    assert pair.faults.fired() and pair.shared()[ADR] != before[ADR]
    pair.faults.disarm()
    pair.world.git(pair.remote, "update-ref", ADR, before[ADR])
    refused = pair.run(*argv, "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-ALLOC-REGRESSION", refused.out
    assert refused.error()["location"] == ADR and pair.shared() == before


@pytest.mark.parametrize("error", ["ENOSPC", "EIO"])
def test_a_read_whose_lazy_fetch_the_mark_stops_answers_from_the_view(world, error):
    # refs: AC-draft-fd2ea1-5
    """Another clone minted `CHORE-1`, which the view does not hold, so each read asks for the lazy fetch."""
    pair = pairs(world, "unmarked-rewound", DRAFTS_REGISTRIES, FILES, prepare)()
    pair.faults.arm(pair.clone, error, WRITE, name="high-water.json", after_push=True)
    pair.run("mint", "adr", "Use Postgres")
    assert pair.faults.fired()
    pair.faults.arm(pair.clone, error, WRITE, name="high-water.json")
    assert world.tessr(world.clone(pair.remote, "other"), "mint", "tasks", "Another clone's").code == 0
    write_lf(pair.clone / "notes.md", "# Notes\n\nCHORE-1 says.\n")
    world.git(pair.clone, "add", "notes.md")
    view = pair.view()
    for argv, code in ((("check",), "E-CITE-UNKNOWN"), (("resolve", "CHORE-1"), "E-RESOLVE-UNKNOWN")):
        read = pair.run(*argv)
        assert read.code == 1 and f"error[{code}]" in read.err and "E-ENGINE" not in read.err, (argv, read)
    assert pair.faults.fired() and pair.view() == view


TWO_MINTS = """
from pathlib import Path
from tessr.engine.service import MintRequest, Service
for answer in Service(Path(".")).mint([MintRequest("adr", "Four", provisional=False),
                                       MintRequest("tasks", "Four", provisional=False)]):
    print(",".join(error.code for error in answer.diagnostics), answer.diagnostics[0].message)
"""


def test_a_ledger_a_first_push_lost_is_not_built_again_while_the_mark_cannot_be_written(world):
    # refs: AC-draft-fd2ea1-5
    """Two mints wait in the queue together, so one operation serves them, here in a process of its own. This clone wrote
    the last two heads of both Ledgers, so the operation pushes before it fetches (ADR-2.2, *When a mint pushes
    first*); `adr` lands and `tasks` loses to another clone."""
    pair = pairs(world, "unmarked-rewound", DRAFTS_REGISTRIES, FILES, prepare)()
    for title in ("Two", "Three"):  # in the copy, whose clone id is not the template's
        for registry in ("adr", "tasks"):
            assert pair.run("mint", registry, title).code == 0
    world.commit_all(pair.clone, "more")
    world.git(pair.clone, "push", "-q", "origin", "main")
    assert pair.run("system", "fetch").code == 0
    before = pair.shared()
    assert world.tessr(world.clone(pair.remote, "other"), "mint", "tasks", "Another clone's").code == 0
    theirs = pair.shared()[TASKS_REF]
    world.git(pair.remote, "update-ref", TASKS_REF, before[TASKS_REF])
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name="high-water.json", after_push=True,
                    race=(pair.remote, TASKS_REF, theirs))
    done = run_bounded([sys.executable, "-c", TWO_MINTS], cwd=pair.clone, capture_output=True, encoding="utf-8",
                       env={**os.environ, **pair.faults.env})
    assert pair.faults.fired() and done.returncode == 0, done.stderr
    assert pair.shared()[ADR] != before[ADR], done.stdout
    assert pair.shared()[TASKS_REF] == theirs, f"the lost Ledger was built again: {done.stdout}"
    first, second = done.stdout.splitlines()
    assert first.startswith("E-ALLOC-MARK DEC-4 is granted"), done.stdout
    assert second.startswith("E-ALLOC-MARK ") and "not landed: tasks" in second, done.stdout
