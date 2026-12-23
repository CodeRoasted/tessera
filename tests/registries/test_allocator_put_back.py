"""A clone puts a Ledger back as its refusal's `next:` line says, after `git fetch` alone brought it a newer head than
its High-water mark. Whatever the line says, no number is granted twice."""

from __future__ import annotations

import re
import shlex

import pytest

from support.paste import printed_nexts
from support.world import Result

REF = "refs/tessera/alloc/dec"


def ran(result: Result) -> str:
    if result.code != 0:
        pytest.fail(f"the premise is refused: {result.out}{result.err}")
    return result.out.split("\t")[0]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "the refusal's next: pushes the head of the High-water mark, older than the head git fetch had brought and its "
    "prune took away, so the number another clone was granted since is granted again"))
def test_the_printed_line_that_puts_a_pruned_ledger_back_never_grants_a_number_another_clone_holds(world):
    remote = world.seeded_remote()
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ran(world.tessr(a, "setup", "converge"))
    held = [ran(world.tessr(a, "mint", "dec", title)) for title in ("One", "Two")]
    ran(world.tessr(b, "setup", "hooks"))
    ran(world.tessr(b, "system", "fetch"))
    held.append(ran(world.tessr(a, "mint", "dec", "Three")))
    world.git(b, "fetch", "-q", "origin")
    newest = world.remote_refs(remote)[REF]
    if newest not in world.git(b, "for-each-ref", "refs/tessera/fetched"):
        pytest.fail("git fetch did not bring the clone the newest head")
    world.git(remote, "update-ref", "-d", REF)
    world.git(b, "fetch", "-q", "--prune", "origin")
    minted = world.tessr(b, "mint", "dec", "Mine")
    if minted.code != 0:
        for push in re.findall(r"git (push [^;&]+)", " ".join(printed_nexts(minted.err))):
            world.git(b, *shlex.split(push), check=False)
        minted = world.tessr(b, "mint", "dec", "Mine")
    assert minted.code != 0 or minted.out.split("\t")[0] not in held, \
        f"granted twice: {minted.out.split(chr(9))[0]}, held by the other clone: {held}"
