"""AC-347: a number a Ledger row binds to one of two files that state it is that file's, and `detect` proposes to
exclude neither."""

from __future__ import annotations

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "bound"
default_branch = "main"

[allocator]
remote = ""

[registries.rfc]
prefix = "RFC"
title = "Texts"
counter_start = 1

[registries.rfc.storage]
kind = "directory"
path = "text"
"""


def test_detect_never_proposes_to_exclude_the_file_a_ledger_row_binds_beside_another_of_its_number(world):
    # refs: AC-347
    repo = world.repo("bound")
    world.write_config(repo, REGISTRIES + 'file_name = "{n:04}-{title}.md"\n', remote=None)
    (repo / "text").mkdir()
    for name in ("0001-one", "2071-a"):
        write_lf(repo / f"text/{name}.md", f"# {name}\n")
    world.commit_all(repo, "two texts")
    assert world.tessr(repo, "setup", "converge").code == 0
    bound = world.tessr(repo, "resolve", "RFC-2071", "--json")
    assert bound.code == 0 and bound.json()["path"] == "text/2071-a.md", bound.out + bound.err
    write_lf(repo / "text/2071-b.md", "# Another\n")
    planned = world.tessr(repo, "setup", "detect", "rfc", "--plan")
    assert planned.code == 0, planned.out + planned.err
    assert "duplicate: " not in planned.out and "exclude" not in planned.out, planned.out
