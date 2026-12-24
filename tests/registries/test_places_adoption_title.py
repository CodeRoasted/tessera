"""The title that an adoption records in the Ledger (ADR-5.2, *What an adoption records*): its line and its place, what it
proves and what it does not, a title that holds a line separator, and an older build that reads and grants on top of
it."""

from __future__ import annotations

import re

import pytest

from support.before import package_at, setting_commit
from support.check import shim
from support.coins import HERS, HIS, KINDS, LEDGER, Clone, Coins, choice, place, refusal, storage
from support.world import run_bounded

every_kind = pytest.mark.parametrize("kind", KINDS)
NEW = "docs/coins/new.md"


def by_hand(clone: Clone, title: str = "Gamma") -> str:
    """A document written by hand on the branch at hand, a row under COIN-3 or a file with no number: what to adopt."""
    if clone.kind == "file":
        clone.write(NEW, f"# {title}\n\n{HERS}\n")
        return NEW
    clone.put(3, title, HERS)
    return storage(clone.kind)


def adopting(world, kind: str, title: str = "Gamma", push: bool = True) -> Coins:
    """The first author adopts her document on `first`, committed, and pushed."""
    coins = Coins(world, kind)
    coins.a.branch("first")
    coins.a.adopt(by_hand(coins.a, title))
    coins.a.save("adopted")
    if push:
        coins.a.push("first")
        coins.b.fetch()
    return coins


def recorded(coins: Coins) -> list[str]:
    """The `op` lines of the Ledger's head on the remote, split at line feeds alone, whatever a title holds."""
    text = run_bounded(["git", "show", f"{LEDGER}:op"], cwd=coins.bare, env=coins.world.env, capture_output=True)
    return text.stdout.decode("utf-8").split("\n")[:-1]


# -- the line ------------------------------------------------------------------------------------------------------------

@every_kind
def test_an_adoption_records_the_title_after_its_numbers(world, kind):
    # refs: AC-draft-753603-3
    assert recorded(adopting(world, kind)) == ["adopt 3", "title 3 Gamma"]


@every_kind
def test_each_number_of_one_adoption_has_its_line_and_a_document_with_no_title_has_none(world, kind):
    # refs: AC-draft-753603-3
    """Three documents in one commit, the second with no title: a heading row always has one."""
    coins = Coins(world, kind)
    a = coins.a
    a.branch("first")
    if kind == "file":
        a.write("docs/coins/a.md", "# Gamma\n\nx\n")
        a.write("docs/coins/b.md", "No title.\n")
        a.write("docs/coins/c.md", "# Delta\n\nx\n")
    else:
        a.holds([*a.rows(), (3, "Gamma", "x"), *([(4, "", "x")] if kind == "table" else []), (5, "Delta", "x")])
    a.adopt(storage(kind))
    given = {title: number for number in ((3, 5) if kind != "table" else (3, 4, 5))
             for _, title in a.ends(number, tree="worktree").values() if title in ("Gamma", "Delta")}
    assert recorded(coins) == [f"adopt {'3 5' if kind == 'heading' else '3 4 5'}", f"title {given['Gamma']} Gamma",
                               f"title {given['Delta']} Delta"]
    assert given == {"Gamma": 3, "Delta": 5}


@every_kind
def test_the_hooks_adoption_records_the_title(world, kind, tmp_path):
    # refs: AC-draft-753603-3
    coins = Coins(world, kind, configured=lambda text: text + "\n[policy]\nadopt_on_commit = true\n")
    a = coins.a
    a.branch("first")
    assert world.tessr(a.repo, "setup", "hooks").code == 0
    by_hand(a)
    a.stage()
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=a.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    assert commit.returncode == 0, commit.stdout + commit.stderr
    assert recorded(coins) == ["adopt 3", "title 3 Gamma"]


@every_kind
def test_the_validation_of_a_drafted_adoption_records_the_title_it_reads_then(world, kind):
    # refs: AC-draft-753603-3
    coins = Coins(world, kind)
    a = coins.a
    a.branch("first")
    a.service.draft_start()
    if kind == "file":
        a.adopt(by_hand(a))
    else:
        text = a.text(storage(kind))
        a.write(storage(kind), text + {"table": "| gamma | Gamma | x |\n", "heading": "\n## Gamma\n\nx\n"}[kind])
        a.adopt(storage(kind))
    a.save("drafted")
    a.service.draft_stop()
    lines = recorded(coins)
    assert [line for line in lines if line.startswith(("adopt", "title"))] == ["adopt 3", "title 3 Gamma"], lines


@every_kind
def test_a_ledger_that_is_created_records_no_title(world, kind):
    # refs: AC-draft-753603-3
    """The default branch holds its documents: the first Ledger of `Coins` adopted COIN-1 and COIN-2."""
    lines = recorded(Coins(world, kind))
    assert lines and not [line for line in lines if line.startswith("title")], lines


# -- what it proves --------------------------------------------------------------------------------------------------------

def second(coins: Coins) -> Clone:
    """The second author writes "Delta" at the place that COIN-3 is recorded at."""
    b = coins.b
    b.branch("second")
    if b.kind == "file":
        b.write(NEW, f"# Delta\n\n{HIS}\n")
    else:
        b.did(3, "Delta", HIS)
        return b
    b.save("COIN-3, typed by hand")
    return b


@pytest.mark.parametrize("kind", ("table", "heading"))
def test_an_adopted_number_not_landed_takes_no_second_document(world, kind):
    # refs: AC-draft-753603-3, AC-draft-753603-1
    b = second(adopting(world, kind))
    assert b.found() == [refusal(kind, 3, "given", "Gamma", "Delta")]


def test_an_adopted_file_named_by_its_number_not_landed_takes_no_second_document(world):
    # refs: AC-draft-753603-3, AC-draft-753603-1
    """Its name states the number, which the adoption takes as it stands."""
    coins = Coins(world, "file")
    a, b = coins.a, coins.b
    a.branch("first")
    a.put(3, "Gamma", HERS)
    a.adopt(place("file", 3))
    a.save("adopted")
    a.push("first")
    b.fetch()
    b.branch("second")
    b.did(3, "Delta", HIS)
    assert b.found() == [refusal("file", 3, "given", "Gamma", "Delta")]


def test_a_file_that_states_a_number_adopted_at_another_path_gets_the_choice_that_names_its_title(world):
    # refs: AC-draft-753603-3, AC-30
    b = adopting(world, "file").b
    b.branch("second")
    b.did(3, "Delta", HIS)
    assert [(error["code"], error["location"].split(":")[0], error["next"]) for error in b.errors()] == [
        ("E-ENTRY-UNREGISTERED", place("file", 3), choice("file", 3, "Gamma", "Delta"))]


def untitled(coins: Coins) -> None:
    """The Ledger's head as a build that records no title leaves it: the same commit, its `op` less the title."""
    world, bare = coins.world, coins.bare
    head = world.git(bare, "rev-parse", LEDGER)
    op = "".join(f"{line}\n" for line in recorded(coins) if not line.startswith("title ")).encode()
    blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=bare, env=world.env, input=op,
                       capture_output=True).stdout.decode().strip()
    listed = [line.partition("\t") for line in world.git(bare, "ls-tree", head).split("\n")]
    tree = "".join(f"100644 blob {blob}\top\n" if name == "op" else f"{facts}\t{name}\n" for facts, _, name in listed)
    made = run_bounded(["git", "mktree"], cwd=bare, env=world.env, input=tree.encode(),
                       capture_output=True).stdout.decode().strip()
    raw = run_bounded(["git", "cat-file", "commit", head], cwd=bare, env=world.env, capture_output=True).stdout
    commit = run_bounded(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=bare, env=world.env,
                         input=b"tree " + made.encode() + raw[raw.index(b"\n"):], capture_output=True).stdout.decode()
    world.git(bare, "update-ref", LEDGER, commit.strip())


@pytest.mark.parametrize("kind", ("table", "heading"))
def test_a_number_adopted_with_no_title_is_judged_only_once_it_has_landed(world, kind):
    # refs: AC-draft-753603-3, ADR-5.2
    """A limit that ADR-5.2 states."""
    coins = adopting(world, kind, push=False)
    untitled(coins)
    assert recorded(coins) == ["adopt 3"]
    other = world.clone(coins.bare, "fresh")
    b = Clone(world, other, kind)
    b.fetch()
    b.branch("second")
    b.did(3, "Delta", HIS)
    assert b.verdict() == ([], [])
    coins.a.git("push", "-q", "origin", "first:main")
    b.fetch()
    assert b.found() == [refusal(kind, 3, "landed", "Gamma", "Delta")]


def test_a_validation_does_not_read_the_title_of_a_file_drafted_for_adoption(world):
    # refs: AC-draft-753603-3, ADR-2.2
    """Another clone validated the draft; its title then changes here, its path kept: one number, no second."""
    coins = Coins(world, "file")
    a, b = coins.a, coins.b
    a.branch("work")
    a.service.draft_start()
    a.adopt(by_hand(a))
    a.save("drafted")
    a.push("work")
    b.fetch()
    b.branch("work", "origin/work")
    b.service.draft_stop()
    assert recorded(coins)[-2:] == ["adopt 3", "title 3 Gamma"]
    a.write(NEW, f"# Renamed\n\n{HERS}\n")
    a.save("retitled here")
    a.fetch()
    a.service.draft_stop()
    a.save("validated here too")
    assert (a.numbers(), a.ends(3)) == ([1, 2, 3], {3: (NEW, "Renamed")})


# -- a title is one line -------------------------------------------------------------------------------------------------------

SEPARATORS = {"a tab": "\t", "U+0085": "\x85", "U+2028": "\u2028", "U+2029": "\u2029", "a run of them": " \u2028\t "}


@pytest.mark.parametrize("name", SEPARATORS)
@every_kind
def test_a_line_separator_in_an_adopted_title_is_one_space_in_the_ledger(world, kind, name):
    # refs: AC-draft-753603-3
    """The tail of the title reads as an act: COIN-1 stays active."""
    coins = adopting(world, kind, title=f"Gam{SEPARATORS[name]}retire 1")
    assert recorded(coins) == ["adopt 3", "title 3 Gam retire 1"]
    for clone in (coins.a, coins.b):
        assert clone.service.resolve("COIN-1", "HEAD")["state"] == "bound"
    assert coins.a.verdict() == ([], [])


@pytest.mark.parametrize("name", ("a tab", "U+2028", "U+2029"))
@every_kind
def test_a_line_separator_in_a_minted_title_leaves_no_finding_and_no_notice(world, kind, name):
    # refs: AC-draft-753603-3
    a = Coins(world, kind).a
    a.branch("work")
    title = f"Gam{SEPARATORS[name]}retire 1"
    minted = world.tessr(a.repo, "mint", "coins", title)
    if minted.code != 0:  # a title the mint refuses reaches no document
        assert "E-MINT-TITLE" in minted.err, minted.err
        return
    a.save("minted")
    assert a.verdict() == ([], [])
    assert a.service.resolve("COIN-1", "HEAD")["state"] == "bound"


# -- an older build -------------------------------------------------------------------------------------------------------------

@pytest.mark.reads_repository
@pytest.mark.parametrize("title", ("Gamma", "Gam\u2028retire 1"))
@every_kind
def test_the_first_build_of_schema_15_reads_the_title_line_and_grants_on_top_of_it(world, kind, title):
    # refs: AC-draft-753603-3
    coins = adopting(world, kind, title)
    assert recorded(coins) == ["adopt 3", f"title 3 {title.replace(chr(0x2028), ' ')}"]
    older = {"PYTHONPATH": str(package_at(setting_commit(15), world.root / "older"))}
    other = world.clone(coins.bare, "older-clone")
    world.git(other, "checkout", "-q", "first")
    assert world.tessr(other, "system", "fetch", env=older).code == 0
    checked = world.tessr(other, "check", "--tree", "HEAD", env=older)
    assert checked.code == 0, checked.out + checked.err
    listed = world.tessr(other, "status", "coins", env=older).out
    assert re.search(r'^\s*COIN-1 .*· bound · ', listed, re.M) and " 0 retired" in listed, listed
    minted = world.tessr(other, "mint", "coins", "Eps", "--json", env=older)
    assert (minted.code, minted.json()["id"]) == (0, "COIN-4"), minted.out
