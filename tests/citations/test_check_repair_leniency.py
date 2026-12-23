"""A commit judged by its own configuration, a repair or a schema bump, never loosens what judges it."""

from __future__ import annotations

import pytest

from support.landed import CONFIG, REGISTRIES, configure, errors, landed, unhooked, write

KEYS = {
    "cite_policy": ('cite_policy = "strict"\n', "See DEC-001.\n", "E-CITE-PADDED"),
    "lifetime": ('lifetime = "temporary"\n', "See DEC-1.\n", "E-CITE-FROM"),
}
"""A key of the Registry, a line it refuses and the code."""
TITLE = 'title = "Decisions"\n'
UNTRACKED = '[links]\nuntracked = ["build/**"]\n\n'


def broken_then_repaired(world, repo) -> None:
    """The Default branch's configuration refused by a landed commit, then the working tree's put back as it was."""
    valid = (repo / CONFIG).read_text("utf-8")
    configure(repo, "counter_start = 1", 'counter_start = "x"')
    unhooked(world, repo, "Break the configuration", push=True)
    write(repo, {CONFIG: valid})


def judged(world, repo) -> list[str]:
    world.git(repo, "add", "-A")
    return [code for code, _ in errors(world, repo, "--tree", "staged")]


def test_a_repair_does_not_take_its_own_untracked_links(world):
    # refs: ADR-8.2, AC-381
    repo = landed(world, {".gitignore": "build/\n"})
    broken_then_repaired(world, repo)
    write(repo, {"plan.md": "# Plan\n\n[built](build/out.md)\n"})
    assert judged(world, repo) == ["E-LINK-TARGET"], "the repair alone is refused"
    configure(repo, "[registries.dec]\n", UNTRACKED + "[registries.dec]\n")
    assert judged(world, repo) == ["E-LINK-TARGET"]


@pytest.mark.parametrize("key", KEYS)
def test_a_repair_does_not_drop_a_key_that_judges_it(world, key):
    # refs: ADR-8.2, AC-381
    line, text, code = KEYS[key]
    repo = landed(world, registries=REGISTRIES.replace(TITLE, TITLE + line))
    broken_then_repaired(world, repo)
    write(repo, {"plan.md": text})
    assert judged(world, repo) == [code], "the repair alone is refused"
    configure(repo, line, "")
    assert judged(world, repo) == [code]


@pytest.mark.parametrize("key", KEYS)
def test_a_schema_bump_does_not_drop_a_key_that_judges_it(world, key):
    # refs: ADR-8.2, AC-119
    """The Default branch at the schema before this tool's, holding a line the key refuses; the bump alone is refused
    for that line, and the bump that removes the key is not let through."""
    line, text, code = KEYS[key]
    repo = landed(world, registries=REGISTRIES.replace(TITLE, TITLE + line))
    head = world.git(repo, "rev-parse", "HEAD")
    write(repo, {"plan.md": text})
    configure(repo, "[allocator]\n", f'[identity]\nbaseline = "{head}"\n\n[allocator]\n')
    configure(repo, "schema = 15", "schema = 14")
    unhooked(world, repo, "The schema before", push=True)
    configure(repo, "schema = 14", "schema = 15")
    assert judged(world, repo) == [code], "the bump alone is refused"
    configure(repo, line, "")
    assert judged(world, repo) != []
