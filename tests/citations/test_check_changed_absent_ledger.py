"""`check --changed` and the commit hook over a Registry whose Ledger is absent, judged from the files alone (ADR-8.2,
AC-74): the full check's findings less the old ones, as where the Ledger is there."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landedrepo import REGISTRIES, SECOND, commit, directory, landed, unhooked, write

OLD = ("E-LINK-TARGET", "broken.md:1:5")


def without_ledger(world, registries: str) -> Path:
    """A clone that fetched once the remote's Ledger of `dec` was gone; `main` holds a dead link and a Citation of
    `DEC-2`."""
    author = landed(world, {"cites.md": "See DEC-2.\n", "plain.md": "Text.\n"}, registries)
    write(author, {"broken.md": "See [it](gone.md).\n"})
    unhooked(world, author, "an old finding", push=True)
    remote = world.root / "remote.git"
    world.git(remote, "update-ref", "-d", "refs/tessera/alloc/dec")
    clone = world.clone(remote, "clone")
    for argv in (("system", "fetch"), ("setup", "hooks")):
        done = world.tessr(clone, *argv)
        assert done.code == 0, done.err
    return clone


def found(world, clone: Path, *argv: str) -> list[tuple[str, str]]:
    world.git(clone, "add", "-A")
    answer = world.tessr(clone, "check", "--tree", "staged", *argv, "--json").json()
    return [(error["code"], error["location"]) for error in answer["errors"]]


@pytest.mark.parametrize("stated", [(), ("--fetched",)], ids=["lazy-fetch", "stated-fetch"])
def test_an_old_finding_is_left_out_where_the_sole_ledger_is_absent(world, stated):
    clone = without_ledger(world, REGISTRIES)
    write(clone, {"plain.md": "Other text.\n"})
    assert found(world, clone, *stated) == [OLD]
    assert found(world, clone, "--changed", *stated) == []


@pytest.mark.parametrize("others", ["", directory("job", "JOB", "docs/job")], ids=["sole", "beside-another"])
def test_a_deletion_that_breaks_a_citation_is_refused_where_the_ledger_is_absent(world, others):
    clone = without_ledger(world, REGISTRIES + others)
    (clone / SECOND).unlink()
    caused = ("E-CITE-REMOVED", "cites.md:1:5")
    assert found(world, clone) == [OLD, caused]
    assert found(world, clone, "--changed") == [caused]
    assert commit(world, clone, "delete a cited decision").returncode == 1
