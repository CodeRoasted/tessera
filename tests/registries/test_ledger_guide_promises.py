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


def test_a_ledger_commit_keeps_every_earlier_row_day_and_act_and_names_the_git_author_nowhere_when_it_binds_no_name(world):
    """A mint, an adoption, a retirement, the validation of a draft and a reset, by a person whose clone names an author:
    each commit holds the numbers, the grant days, the acts and the grants of drafts that the one before it held."""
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
    plan = world.tessr(clone, "ledger", "reset", "dec", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    reset = world.tessr(clone, "ledger", "reset", "dec", "--confirm", "dec", "--digest", plan.json()["digest"])
    assert reset.code == 0, reset.out + reset.err
    chain = world.git(remote, "rev-list", "--reverse", REF).splitlines()
    held = {name: [(world.ledger_file(remote, commit, name) or "").splitlines() for commit in chain]
            for name in ("entries", "granted", "acts", "map")}
    rows = [[line.split("\t")[0] for line in lines] for lines in held.pop("entries")]
    assert rows == [[], ["1"], ["1", "2"], ["1", "2"], ["1", "2", "3"], ["1", "2", "3"]], rows
    assert all(kept[-1] for kept in held.values()), f"the last commit lacks a record: {held}"
    lost = [(name, at, line) for name, kept in held.items() for at, (earlier, later) in enumerate(zip(kept, kept[1:]), 1)
            for line in earlier if line not in later]
    assert lost == [], f"a Ledger commit dropped what the one before it held: {lost}"
    pushed = pushed_bytes(world, remote)
    assert b"mint 1 Minted" in pushed and b"Minted by mistake" in pushed, "the read of the remote's Ledgers is short"
    assert b"ebraquartz" not in pushed, "a Ledger commit that binds no name carries who made it"
