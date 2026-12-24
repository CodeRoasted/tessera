"""A fork's clone, whose remote holds no ledger, is told which other remote of the clone holds it."""

from __future__ import annotations

from support.world import SRC, path_first, write_sitecustomize

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


def test_ac460_a_remote_that_does_not_answer_is_passed_over_and_the_first_that_holds_the_ledger_is_named(world):
    # refs: AC-460
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nBody.\n"})
    a = world.clone(remote, "a")
    assert world.tessr(a, "setup", "converge").code == 0
    assert world.tessr(a, "mint", "adr", "Two").code == 0
    world.commit_all(a, "DOC-2")
    world.git(a, "push", "-q", "origin", "main")
    fork, mirror = world.root / "fork.git", world.root / "mirror.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(fork))
    world.git(world.root, "clone", "-q", "--mirror", str(remote), str(mirror))
    clone = world.clone(fork, "clone")
    world.git(clone, "config", "core.sshCommand", "sleep 60; true")
    for name, url in (("away", "ssh://nowhere.invalid/acme.git"), ("team", str(mirror)), ("upstream", str(remote))):
        world.git(clone, "remote", "add", name, url)
    shim = world.root / "patience"
    write_sitecustomize(shim, "import tessr.registries.converge\ntessr.registries.converge.ASK_SECONDS = 1.0\n")
    refused = world.tessr(clone, "mint", "adr", "Three", "--json", env={"PYTHONPATH": path_first(shim, str(SRC))})
    assert (refused.code, refused.error()["code"], refused.error()["next"]) == (
        1, "E-ALLOC-ABSENT",
        "git remote rename origin fork && git remote rename team origin && tessr system fetch"), refused.out + refused.err
