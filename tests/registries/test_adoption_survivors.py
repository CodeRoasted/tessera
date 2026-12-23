"""Two refusals of an adoption: a row the file does not hold is refused `E-ADOPT-MISSING`, never passed as an adoption of
nothing (AC-39); and the commit hook's adoption that loses its push to another clone's adoption of the same path names
`git mv`, since the git index holds the staged file (AC-25). The remote is a local bare repository."""

from __future__ import annotations

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.view import ok
from support.world import write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError
from tessr.registries.allocator import Allocator

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[policy]
adopt_on_commit = true

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


def test_ac25_a_staged_file_another_clone_adopted_meanwhile_is_moved_with_git_mv(world, monkeypatch):
    # refs: AC-25
    remote = world.seeded_remote(REGISTRIES, {"docs/readme.md": "# Acme\n"})
    clone, other = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    for repo in (clone, other):
        (repo / "docs/doc").mkdir(exist_ok=True)
        write_lf(repo / "docs/doc/cache.md", "# Cache\n")
    world.git(clone, "add", "docs/doc/cache.md")
    push, raced = Allocator.push, []

    def beaten(self, writes):
        if not raced:
            raced.append(ok(world.tessr(other, "adopt", "docs/doc/cache.md"), "the other clone's adoption"))
        return push(self, writes)

    monkeypatch.setattr(Allocator, "push", beaten)
    with pytest.raises(TesseraError) as refused:
        Service(clone).adopt_staged(None)
    (error,) = refused.value.diagnostics
    assert raced and error.code == "E-ADOPT-KNOWN", error
    assert "git mv docs/doc/cache.md <new name>" in error.next, error


def test_ac39_a_row_no_key_of_the_file_names_is_refused_missing(world):
    # refs: AC-39
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    before = world.remote_refs(remote)
    refused = world.tessr(clone, "adopt", "docs/notes.md#absent", "--json")
    assert refused.code == 1, refused.out
    assert (refused.error()["code"], refused.error()["location"]) == ("E-ADOPT-MISSING", "docs/notes.md#absent")
    assert world.remote_refs(remote) == before, "a refused adoption writes nothing"
