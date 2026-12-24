"""The plan of a name's act reads the remote as the act does (ADR-26.2.24.3), and the plan of a row's adoption ends on
the command that applies it (ADR-26.2.24.7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.names import NAMES, names_fixture
from support.scopes import LEXICON, global_declared, initialised
from support.view import ok
from support.world import write_lf


def two_clones(world) -> tuple[Path, Path]:
    """A clone whose Global registry binds `Cache`, its alias `Cachette`, and `Store`, landed; and a second clone."""
    remote = world.bare("names.git")
    clone = initialised(world, remote, "clone")
    global_declared(world, clone, LEXICON, "docs/lexicon.md", "Lexicon")
    ok(world.tessr(clone, "mint", "lexicon", "Cache", "--alias", "Cachette"), "mint Cache")
    ok(world.tessr(clone, "mint", "lexicon", "Store"), "mint Store")
    world.commit_all(clone, "two names")
    world.git(clone, "push", "-q", "origin", "main")
    other = world.clone(remote, "other")
    ok(world.tessr(other, "system", "fetch"), "the other clone fetches")
    return clone, other


ACTS = {"the successor was minted elsewhere": (("mint", "lexicon", "Zeta"),
                                              ("retire", "--name", "Cachette", "--by", "Zeta")),
        "the name was retired elsewhere": (("retire", "--now", "--name", "Cachette"),
                                           ("retire", "--name", "Cachette", "--by", "Alcove")),
        "the name was released elsewhere": (("retire", "--now", "--name", "Cachette"),
                                            ("retire", "--name", "Cachette", "--release"))}


@pytest.mark.parametrize("case", ["the successor was minted elsewhere", "the name was retired elsewhere"])
def test_the_plan_of_a_names_retirement_is_judged_at_the_remotes_ledger(world, case):
    # refs: AC-373, ADR-26.2.24.3
    clone, other = two_clones(world)
    elsewhere, act = ACTS[case]
    ok(world.tessr(other, *elsewhere), "the other clone's act")
    before = world.git(clone, "for-each-ref")
    plan = world.tessr(clone, *act, "--plan", "--json")
    assert world.git(clone, "for-each-ref") == before, "a plan moves no ref"
    applied = world.tessr(clone, *act, "--now", "--json")
    assert applied.code == 1, applied.out
    assert plan.code == 1, f"the plan exits {plan.code}, and its command is refused {applied.error()['code']}"
    assert plan.error()["code"] == applied.error()["code"], plan.out


def test_the_plan_of_a_rows_adoption_ends_on_the_command_that_applies_it(world):
    # refs: ADR-26.2.24.7
    repo = names_fixture(world)
    text = (repo / NAMES).read_text("utf-8")
    write_lf(repo / NAMES, text + "| Gate |  | A door. |\n")
    planned = ok(world.tessr(repo, "adopt", f"{NAMES}#Gate", "--plan"), "the plan")
    assert planned.out.splitlines()[-1].strip() == f"next: tessr adopt {NAMES}#Gate", planned.out
    ok(world.tessr(repo, "adopt", f"{NAMES}#Gate"), "the apply")
