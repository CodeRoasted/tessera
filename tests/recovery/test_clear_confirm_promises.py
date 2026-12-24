"""AC-354's clauses on what a clear may delete: nothing without the project's name typed, a digest given or not; the
remote's refs in one atomic push, so that a ref the remote refuses keeps every other one; and each Ledger at the head
the plan read alone, so that a mint that lands before the push is kept (AC-462)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.recovery import first_run
from support.world import write_lf

CONFIG = """\
schema = 15

[project]
name = "acme"
""" + "".join(f"""
[registries.{key}]
prefix = "{prefix}"
title = "{key}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
""" for key, prefix in (("adr", "ADR"), ("dec", "DEC")))


def at_the_second_run(world) -> tuple[Path, Path, dict]:
    """A clone whose first clear has landed, with its remote and the second run's plan, which deletes two Ledgers."""
    remote = world.seeded_remote(CONFIG, {f"docs/{key}/{key.upper()}-1.md": f"# {key.upper()}-1 — One\n"
                                          for key in ("adr", "dec")})
    clone = world.clone(remote, "a")
    assert world.tessr(clone, "setup", "converge").code == 0
    plan = first_run(world, clone, remote)
    assert [item["ref"] for item in plan["remote_refs"]] == ["refs/tessera/alloc/adr", "refs/tessera/alloc/dec"], plan
    return remote, clone, plan


def test_a_clear_given_its_plans_digest_and_no_name_is_refused_and_deletes_no_ledger(world):
    # refs: AC-354
    remote, clone, plan = at_the_second_run(world)
    before = world.remote_refs(remote)
    refused = world.tessr(clone, "setup", "clear", "--digest", plan["digest"], "--json")
    assert refused.code == 1, f"exit {refused.code}: {refused.out}{refused.err}"
    assert (refused.error()["code"], refused.error()["found"]) == ("E-CLEAR-CONFIRM", "no name"), refused.out
    assert world.remote_refs(remote) == before


def test_a_remote_that_refuses_one_ref_of_the_clear_keeps_every_ledger(world):
    # refs: AC-354
    remote, clone, plan = at_the_second_run(world)
    before = world.remote_refs(remote)
    hook = remote / "hooks/update"
    write_lf(hook, '#!/bin/sh\n[ "$1" != refs/tessera/alloc/dec ]\n')
    hook.chmod(0o755)
    cleared = world.tessr(clone, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"], "--json")
    assert world.remote_refs(remote) == before, "one refused ref, and another was deleted"
    assert cleared.code != 0 and cleared.error()["code"] == "E-ALLOC-REMOTE", cleared.out + cleared.err


@pytest.mark.parametrize("key", ["adr", "dec"])
def test_a_mint_that_lands_between_the_plans_read_and_the_push_makes_the_clear_delete_nothing(world, key):
    # refs: AC-354, AC-462
    remote = world.seeded_remote(CONFIG, {f"docs/{name}/{name.upper()}-1.md": f"# {name.upper()}-1 — One\n"
                                          for name in ("adr", "dec")})
    clone, other = world.clone(remote, "a"), world.clone(remote, "b")
    assert world.tessr(clone, "setup", "converge").code == 0
    ledger, read = f"refs/tessera/alloc/{key}", world.remote_refs(remote)
    assert world.tessr(other, "mint", key, "Two").code == 0
    minted = world.remote_refs(remote)[ledger]
    assert minted != read[ledger]
    world.git(remote, "update-ref", ledger, read[ledger])
    plan = first_run(world, clone, remote)
    assert {item["ref"]: item["head"] for item in plan["remote_refs"]} == {
        ref: oid for ref, oid in read.items() if ref.startswith("refs/tessera/alloc/")}, plan
    late = world.root / "late-mint"  # the push's own connection: the plan and its second read came before it
    write_lf(late, f"#!/bin/sh\ngit --git-dir='{remote.as_posix()}' update-ref {ledger} {minted} || exit 1\n"
                   'exec git receive-pack "$@"\n')
    late.chmod(0o755)
    world.git(clone, "config", "remote.origin.receivepack", late.as_posix())
    before = {**world.remote_refs(remote), ledger: minted}
    refused = world.tessr(clone, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"], "--json")
    assert world.remote_refs(remote) == before, "the clear deleted a Ledger that had moved since its plan"
    assert refused.code != 0 and refused.error()["code"] == "E-CLEAR-MOVED", refused.out + refused.err
