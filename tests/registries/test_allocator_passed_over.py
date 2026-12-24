"""No grant gives a number that a file of a format the Registry does not hold states (ADR-draft-77aa66-1.2.7): it passes
over it, says so, and the number stays free for its file. The piece `formats` proves the same rule, in a file of this
name, over every ending."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.firstminute import CONFIG, README, clone_of, last_next, pasted, shown
from support.world import World, write_lf

NINE = {f"peps/pep-{n:04}.txt": "A proposal\n" for n in range(1, 10)}
LINES = [f"passed over PEP-{n}: peps/pep-{n:04}.txt states it" for n in range(1, 10)]
NOTES = {"peps/notes.md": "# Notes\n"}


def landed(world: World, files: dict[str, str], name: str = "corpus") -> Path:
    """`peps` declared by `tessr setup declare` and landed by its own `next:`, the Ledger there and empty."""
    repo = clone_of(world, {**README, **files}, name)
    declared = world.tessr(repo, "setup", "declare", "peps", "--prefix", "PEP")
    assert declared.code == 0, shown(declared)
    pasted(world, repo, last_next(declared.out))
    return repo


def passed(result) -> list[str]:
    return [line for line in (result.out + result.err).splitlines() if line.startswith("passed over ")]


def test_a_mint_passes_over_nine_numbers_and_names_each_as_its_plan_does(world):
    # refs: AC-draft-77aa66-10
    repo = landed(world, {**NINE, **NOTES})
    planned = world.tessr(repo, "mint", "peps", "New", "--plan")
    assert planned.code == 0 and "would mint PEP-10" in planned.out and passed(planned) == LINES, shown(planned)
    minted = world.tessr(repo, "mint", "peps", "New")
    assert minted.code == 0 and minted.out.startswith("PEP-10\t") and passed(minted) == LINES, shown(minted)


def test_the_adoption_of_a_file_that_states_none_takes_the_number_after_theirs(world):
    # refs: AC-draft-77aa66-10
    repo = landed(world, {**NINE, **NOTES})
    adopted = world.tessr(repo, "adopt", "peps/notes.md")
    assert adopted.code == 0 and "adopted PEP-10\tpeps/notes.md" in adopted.out, shown(adopted)


def test_files_of_the_default_branch_that_the_working_tree_lacks_are_passed_over(world):
    # refs: AC-draft-77aa66-10
    repo = landed(world, {**NINE, **NOTES})
    world.git(repo, "switch", "-q", "-c", "work")
    world.git(repo, "rm", "-q", *NINE)
    minted = world.tessr(repo, "mint", "peps", "New")
    assert minted.code == 0 and minted.out.startswith("PEP-10\t"), shown(minted)


def by_hand(world: World) -> Path:
    """`peps` declared by a configuration written by hand over the nine files alone, and its Ledger created."""
    held = ('schema = 15\n\n[project]\nname = "corpus"\n\n[allocator]\nremote = "origin"\n\n[registries.peps]\n'
            'prefix = "PEP"\ntitle = "Proposals"\ncounter_start = 1\n\n[registries.peps.storage]\nkind = "directory"\n'
            'path = "peps"\n')
    repo = clone_of(world, {**README, **NINE, CONFIG: held})
    for argv in (("setup", "converge"), ("setup", "hooks")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, shown(done)
    return repo


def test_a_folder_declared_by_hand_keeps_the_rule(world):
    # refs: AC-draft-77aa66-10
    minted = world.tessr(by_hand(world), "mint", "peps", "New")
    assert minted.code == 0 and minted.out.startswith("PEP-10\t"), shown(minted)


def test_a_draft_is_given_the_number_after_theirs_when_it_is_validated(world):
    # refs: AC-draft-77aa66-10
    repo = by_hand(world)
    world.git(repo, "switch", "-q", "-c", "work")
    started = world.tessr(repo, "draft", "start")
    assert started.code == 0, shown(started)
    minted = world.tessr(repo, "mint", "peps", "New", "--json")
    assert minted.code == 0, shown(minted)
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "draft")
    world.git(repo, "push", "-q", "origin", "work")
    planned = world.tessr(repo, "draft", "stop", "--plan")
    assert planned.code == 0, shown(planned)
    stopped = world.tessr(repo, "draft", "stop", "--digest", re.search(r"--digest (\S+)", planned.out)[1])
    assert stopped.code == 0 and f"granted {minted.json()['id']} -> PEP-10 " in stopped.out, shown(stopped)


@pytest.mark.parametrize("file", ["2024-05-01-a.txt", "0010-a.png", "eip-10.txt"])
def test_a_file_that_states_no_number_of_the_registry_passes_nothing_over(world, file):
    # refs: AC-draft-77aa66-10
    """Green before the rule, and to stay so."""
    repo = landed(world, NOTES)
    write_lf(repo / "peps" / file, "Text\n")
    minted = world.tessr(repo, "mint", "peps", "New")
    assert minted.code == 0 and minted.out.startswith("PEP-1\t") and passed(minted) == [], shown(minted)
