"""What the User guide and the cases promise of the commits Tessera pushes, where no criterion says it whole: a Ledger
commit deletes nothing an earlier one recorded (UC-6), and carries the git author's name and email only when it binds or
changes a name (UG-17.3)."""

from __future__ import annotations

from pathlib import Path

from support.world import FORMS_REGISTRIES, write_lf

REF = "refs/tessera/alloc/dec"
NAME, EMAIL = "Ada Zebraquartz", "ada@zebraquartz.invalid"


def pushed_bytes(world, remote: Path) -> bytes:
    """Every commit, tree and file reachable from the remote's `refs/tessera/*`, as git stores it."""
    listed = world.git(remote, "rev-list", "--objects", "--glob=refs/tessera/*").splitlines()
    assert listed, "the remote holds no Ledger commit"
    return b"\n".join(world.git(remote, "cat-file", "-p", line.split(" ", 1)[0]).encode("utf-8") for line in listed)


def test_a_ledger_commit_keeps_every_earlier_row_and_names_the_git_author_nowhere_when_it_binds_no_name(world):
    """A mint, an adoption, a retirement and the validation of a draft, by a person whose clone names an author."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone = world.clone(remote, "clone")
    world.git(clone, "config", "user.name", NAME)
    world.git(clone, "config", "user.email", EMAIL)
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "docs/dec/notes.md", "# Notes\n")
    for argv in (("mint", "dec", "Minted"), ("adopt", "docs/dec/notes.md"),
                 ("retire", "DEC-1", "--now", "--reason", "Minted by mistake"),
                 ("mint", "dec", "Drafted", "--provisional"), ("sync",)):
        done = world.tessr(clone, *argv)
        assert done.code == 0, f"tessr {' '.join(argv)}:\n{done.out}{done.err}"
    chain = world.git(remote, "rev-list", "--reverse", REF).splitlines()
    rows = [[line.split("\t")[0] for line in (world.ledger_file(remote, commit, "entries") or "").splitlines()]
            for commit in chain]
    assert rows == [[], ["1"], ["1", "2"], ["1", "2"], ["1", "2", "3"]], rows
    pushed = pushed_bytes(world, remote)
    assert b"mint 1 Minted" in pushed and b"Minted by mistake" in pushed, "the read of the remote's Ledgers is short"
    assert b"ebraquartz" not in pushed, "a Ledger commit that binds no name carries who made it"
