"""A Ledger rewound past a number whose High-water mark was not written (ADR-2.2, *The next command moves the mark
before it fetches*): each command that fetches before it writes is refused, an adoption and another Registry's mint
among them. An adoption that did not move the mark first would give that number a second time. A read
whose lazy fetch the unwritable mark stops answers all the same."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.drafts import ADR, DRAFTS_REGISTRIES, FILES
from support.failingwrites import WRITE
from support.pairs import pairs
from support.world import write_lf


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
