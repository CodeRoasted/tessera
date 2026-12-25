"""`tessr registry migrate` rewrites an address between underscores that markdown shows as emphasis as it does one
between asterisks, and leaves the marks (ADR-7.2)."""

from __future__ import annotations

from support.underscores import assert_everywhere, write_everywhere
from support.view import ok
from support.world import FORMS_REGISTRIES, local_repo_with

ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


def test_migrate_rewrites_an_address_between_underscores(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\n## 1. Bee\n\nText.\n"}, adopt=("docs/dec",))
    write_everywhere(repo, "DEC-1.1-bee")
    world.commit_all(repo, "documents that cite")
    ok(world.tessr(repo, "check"), "check")
    world.write_config(repo, FORMS_REGISTRIES + ANCHORED, remote="")
    ok(world.tessr(repo, "registry", "migrate", "dec"), "registry migrate")
    assert_everywhere(repo, "DEC-1.1-bee", "DEC-1.s1-bee")
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "check", "--tree", "staged"), "check")
