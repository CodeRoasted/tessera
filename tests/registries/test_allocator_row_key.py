"""One row key holds one active id (AC-draft-4b6ca5-8): a second mint of a row another clone minted is refused, whatever
the order of the pushes, and a Ledger that already holds two is told by `check`."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from support.rowrepo import ALLOC, FILE, MOVES, Repo, coins, findings, ran, refused, registry, rowrepo, told
from support.world import World, run_bounded, write_lf

HEADER = ("Name", "Symbol")
CONFIG = registry('on = "table"\ncolumn = "Name"\nkey = "text"')
BITCOIN = ("Bitcoin", "BTC")
ETHER = ("Ether", "")
WITH_ETHER = coins((BITCOIN, ETHER), HEADER)
LEDGER_IDENTITY = {"GIT_AUTHOR_NAME": "Tessera", "GIT_AUTHOR_EMAIL": "tessera@invalid", "GIT_AUTHOR_DATE": "@0 +0000",
                   "GIT_COMMITTER_NAME": "Tessera", "GIT_COMMITTER_EMAIL": "tessera@invalid",
                   "GIT_COMMITTER_DATE": "@0 +0000"}


def bitcoin(world: World) -> Repo:
    """Bitcoin, adopted as `COIN-1` and landed; `a` and `b` each on a branch of its own, the ledgers fetched."""
    fixture = rowrepo(world, CONFIG, {FILE: coins((BITCOIN,), HEADER)}, ("adopt", FILE))
    for clone, name in ((fixture.a, "fa"), (fixture.b, "fb")):
        world.git(fixture.on_main(clone), "switch", "-q", "-c", name)
    return fixture


def pushed(fixture: Repo, clone: Path) -> None:
    fixture.commit(clone, {}, "Ether")
    fixture.world.git(clone, "push", "-q", "origin", "HEAD")


def bound(fixture: Repo, clone: Path, number: int) -> str:
    """`tessr status coins`' line of `COIN-<number>`."""
    status = ran(fixture.tessr(clone, "status", "coins"), "status coins").out
    return next((line for line in status.splitlines() if line.startswith(f"COIN-{number} ")), "")


def test_a_second_mint_of_the_row_is_refused_and_the_row_written_by_hand_binds(world):
    # refs: AC-draft-4b6ca5-8
    fixture = bitcoin(world)
    ran(fixture.tessr(fixture.a, "mint", "coins", "Ether"), "the first mint")
    pushed(fixture, fixture.a)
    head, held = fixture.head(), (fixture.b / FILE).read_bytes()
    answer = fixture.tessr(fixture.b, "mint", "coins", "Ether")
    [finding] = findings(answer.err)
    assert answer.code == 1 and finding.code == "E-MINT-EXISTS" and "COIN-2" in finding.message, told(answer)
    assert "Ether" in finding.next and FILE in finding.next, finding
    assert (fixture.head(), (fixture.b / FILE).read_bytes()) == (head, held)
    write_lf(fixture.b / FILE, WITH_ETHER)
    ran(fixture.tessr(fixture.b, "check"), "the check with the row written by hand")
    assert "bound" in bound(fixture, fixture.b, 2) and '"Ether"' in bound(fixture, fixture.b, 2)


def test_an_adoption_of_the_row_names_its_id_and_grants_nothing(world):
    # refs: AC-draft-4b6ca5-8
    """It passes before the change as after it."""
    fixture = bitcoin(world)
    ran(fixture.tessr(fixture.a, "mint", "coins", "Ether"), "the mint")
    head = fixture.head()
    write_lf(fixture.b / FILE, WITH_ETHER)
    answer = fixture.tessr(fixture.b, "adopt", f"{FILE}#ether")
    assert "COIN-2" in answer.out + answer.err and fixture.head() == head, told(answer)


@pytest.mark.slow
def test_of_two_mints_at_once_one_is_granted_in_each_of_20_runs(world):
    # refs: AC-draft-4b6ca5-8
    fixture = bitcoin(world)
    files = {clone: (clone / FILE).read_bytes() for clone in (fixture.a, fixture.b)}
    for run in range(20):
        title, before = f"Coin of run {run}", len(fixture.rows())
        for clone, data in files.items():
            (clone / FILE).write_bytes(data)
        with ThreadPoolExecutor(2) as pool:
            answers = list(pool.map(lambda clone: fixture.tessr(clone, "mint", "coins", title), files))
        assert sorted(answer.code for answer in answers) == [0, 1], f"run {run}: {[told(answer) for answer in answers]}"
        [lost] = [answer for answer in answers if answer.code == 1]
        assert [item.code for item in findings(lost.err)] == ["E-MINT-EXISTS"], told(lost)
        assert len(fixture.rows()) == before + 1, f"run {run}: {fixture.rows()}"


def test_a_draft_of_a_row_granted_meanwhile_is_refused_and_its_line_deleted_passes(world):
    # refs: AC-draft-4b6ca5-8
    """It passes before the change as after it. The validation answers `E-DRAFT-FINDINGS`, and the check that its `next:`
    names, once the Ledger is fetched, the conflict."""
    fixture = bitcoin(world)
    clone = fixture.b
    ran(fixture.tessr(clone, "draft", "start"), "draft start")
    ran(fixture.tessr(clone, "mint", "coins", "Ether"), "a drafted mint")
    pushed(fixture, clone)
    ran(fixture.tessr(fixture.a, "mint", "coins", "Ether"), "the mint of the other clone")
    head = fixture.head()
    assert fixture.tessr(clone, "draft", "stop", "--plan").code == 1
    assert fixture.head() == head
    ran(fixture.tessr(clone, "system", "fetch"), "system fetch")
    [conflict] = [item for item in findings(fixture.tessr(clone, "check").err) if item.code == "E-DRAFT-CONFLICT"]
    assert "COIN-2" in conflict.message and "delete that line" in conflict.next, conflict
    line = int(re.search(r"line (\d+) of", conflict.next)[1])
    lines = (clone / MOVES).read_text("utf-8").splitlines(keepends=True)
    write_lf(clone / MOVES, "".join(lines[:line - 1] + lines[line:]))
    ran(fixture.tessr(clone, "check"), "the check without the drafted line")
    assert "bound" in bound(fixture, clone, 2)


def two_ids(fixture: Repo) -> None:
    """The Ledger as a build before this change could leave it: `COIN-2` and `COIN-3`, both active at `#ether`, written
    to the remote by git alone, since no command of the repaired build writes it."""
    world, remote = fixture.world, fixture.remote

    def git(*argv: str, stdin: str = "") -> str:
        done = run_bounded(["git", *argv], cwd=remote, env={**world.env, **LEDGER_IDENTITY}, input=stdin.encode("utf-8"),
                           capture_output=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.decode("utf-8").strip()

    entries = world.ledger_file(remote, ALLOC, "entries")
    granted = world.ledger_file(remote, ALLOC, "granted")
    second, day = entries.splitlines()[1].split("\t", 1)[1], granted.splitlines()[1].split("\t", 1)[1]
    written = {"entries": f"{entries}3\t{second}\n", "granted": f"{granted}3\t{day}\n", "counter": "3\n",
               "op": "mint 3 Ether\n"}
    listing = git("ls-tree", ALLOC).splitlines()
    kept = [line for line in listing if line.split("\t")[1] not in written]
    kept += [f"100644 blob {git('hash-object', '-w', '--stdin', stdin=text)}\t{name}" for name, text in written.items()]
    tree = git("mktree", stdin="".join(f"{line}\n" for line in kept))
    git("update-ref", ALLOC, git("commit-tree", tree, "-p", fixture.head(), "-m", "Mint COIN-3"))


def test_a_ledger_that_holds_two_ids_for_a_row_is_told(world):
    # refs: AC-draft-4b6ca5-8
    fixture = bitcoin(world)
    ran(fixture.tessr(fixture.a, "mint", "coins", "Ether"), "the mint")
    fixture.land({FILE: WITH_ETHER})
    two_ids(fixture)
    assert fixture.rows() == {1: ("active", "#bitcoin"), 2: ("active", "#ether"), 3: ("active", "#ether")}
    clone = fixture.on_main(fixture.b)
    world.git(clone, "switch", "-q", "-C", "repair")
    [finding] = refused(fixture.check(clone), ("E-ENTRY-SHARED", f"{FILE}:6:3"))
    assert "COIN-2" in finding.message and "COIN-3" in finding.message, finding
    assert finding.next == "tessr retire COIN-3 --by COIN-2", finding
    ran(fixture.tessr(clone, *finding.next.split()[1:]), finding.next)
    fixture.commit(clone, {}, "one id for one row")
    ran(fixture.check(clone), "the check once the later id is retired")


def test_a_retired_rows_key_is_free_again(world):
    # refs: AC-draft-4b6ca5-8
    fixture = bitcoin(world)
    ran(fixture.tessr(fixture.a, "mint", "coins", "Ether"), "the mint")
    fixture.land({FILE: WITH_ETHER})
    clone = fixture.on_main(fixture.b)
    world.git(clone, "switch", "-q", "-C", "gone")
    write_lf(clone / FILE, coins((BITCOIN,), HEADER))
    refusal = fixture.tessr(clone, "mint", "coins", "Ether")
    assert refusal.code == 1 and "E-MINT-EXISTS" in refusal.err, f"COIN-2 is still active: {told(refusal)}"
    ran(fixture.tessr(clone, "retire", "COIN-2", "--force"), "retire")
    pushed(fixture, clone)
    fixture.merge("gone")
    fixture.record()
    ran(fixture.tessr(fixture.on_main(fixture.b), "mint", "coins", "Ether"), "a mint of the freed key")
    assert fixture.rows()[2][0] == "retired" and fixture.rows()[3] == ("active", "#ether")
