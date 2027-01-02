"""A change of Row form that gives a number to another row is refused at the row (ADR-8.2, *A form change is judged*): a table keyed by
the words of a row, whose column `Id` states what its author likes, then keyed by that column."""

from __future__ import annotations

from itertools import product
from pathlib import Path

import pytest

from support.keptmeaning import land
from support.landedrepo import commit, errors, landed, write
from support.world import local_repo_with

NAMES = ("Alpha", "Beta")
"""The rows that the Ledger gave the numbers 1 and 2."""
TABLES = [[(f"{{}}-{stated}" if stated else "", name) for stated, name in zip(ids, order)]
          for order in (NAMES, NAMES[::-1]) for ids in product((1, 2, 3, 0), repeat=2)]
BY_WORDS, BY_ID = 'column = "Name"\nkey = "text"\n', 'column = "Id"\nkey = "id"\ntitle_column = "Name"\n'


def registry(key: str, prefix: str, rows: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\ncounter_start = 1\n\n[registries.{key}.storage]\n'
            f'kind = "file"\npath = "docs/{key}.md"\n\n[registries.{key}.rows]\non = "table"\n{rows}')


def table(rows: list[tuple[str, str]]) -> str:
    return "# Coins\n\n| Id | Name |\n|---|---|\n" + "".join(f"| {stated} | {name} |\n" for stated, name in rows)


def test_each_row_of_every_small_table_that_states_another_number_is_told_its_own(world):
    # refs: AC-draft-bcc7b7-8
    """Every table of the two rows, in either order, each stating 1, 2, 3 or no number: a File registry each, in one repository.
    Its rows are adopted in the order of `NAMES`, so that the Ledger numbers them so, then take their places."""
    head = 'schema = 15\n\n[project]\nname = "tables"\n'
    prefixes = {f"docs/t{at}.md": f"T{at}X" for at in range(len(TABLES))}
    held = {file: [(stated.format(prefix), name) for stated, name in rows] for rows, (file, prefix) in zip(TABLES, prefixes.items())}

    def configured(rows: str) -> str:
        return head + "".join(registry(Path(file).stem, prefix, rows) for file, prefix in prefixes.items())

    def judged() -> tuple[dict[tuple[str, int], str], set[str]]:
        """What each row is told to write, by its file and its place, and the files with any finding."""
        found = world.tessr(repo, "check", "--json").json()["errors"]
        told = {}
        for error in found:
            if error["next"].startswith("write ") and error["next"].endswith(" in this row"):
                file, line, column = error["location"].split(":")
                assert (error["code"], column) == ("E-ENTRY-UNBOUND", "3"), error
                told[file, int(line) - 5] = error["next"].split()[1]
        return told, {error["location"].partition(".md")[0] + ".md" for error in found}
    repo = local_repo_with(world, {file: table([("", name) for name in NAMES]) for file in held}, configured(BY_WORDS), adopt=tuple(held))
    write(repo, {file: table(rows) for file, rows in held.items()})
    world.commit_all(repo, "the rows, with the ids of their author")
    world.write_config(repo, configured(BY_ID), remote="")
    own = {(file, place): f"{prefixes[file]}-{NAMES.index(name) + 1}" for file, rows in held.items() for place, (_, name) in enumerate(rows)}
    wrong = {(file, place): own[file, place] for file, rows in held.items() for place, (stated, _) in enumerate(rows)
             if stated not in ("", own[file, place]) and stated not in dict(rows[:place])}  # the second of two alike is E-FORM-ROWS
    told, refused = judged()
    assert told == wrong
    assert refused == {file for (file, place), number in own.items() if held[file][place][0] != number}
    while told:  # the second of two rows alike is told once the first is written
        for (file, place), number in told.items():
            assert number == own[file, place], (file, place)
            held[file][place] = (number, held[file][place][1])
        write(repo, {file: table(rows) for file, rows in held.items()})
        told, refused = judged()
    assert (told, refused) == ({}, {file for (file, place), number in own.items() if held[file][place][0] != number})


COINS = "docs/coins.md"
HEAD = 'schema = 15\n\n[project]\nname = "coins"\n\n[allocator]\nremote = "origin"\n'


def rekeyed(world, *stated: int) -> Path:
    """`coins`, its rows `Alpha`, `Beta` and any others numbered by the Ledger for the first two, each with an id that its author
    wrote, landed; on the branch `work`, its key is the id, not committed."""
    rows = [(f"COIN-{number}", name) for number, name in zip(stated, (*NAMES, "Gamma"))]
    repo = landed(world, {COINS: table(rows[:2])}, HEAD + registry("coins", "COIN", BY_WORDS))
    adopted = world.tessr(repo, "adopt", COINS)
    assert adopted.code == 0, adopted.out + adopted.err
    world.git(repo, "switch", "-q", "-c", "work")
    write(repo, {COINS: table(rows), ".tessera/registries.toml": HEAD + registry("coins", "COIN", BY_ID)})
    return repo


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
def test_a_key_changed_to_the_ids_exchanges_no_numbers_and_its_way_out_lands(world, how):
    # refs: AC-draft-bcc7b7-8
    repo = rekeyed(world, 2, 1)
    checked = world.tessr(repo, "check")
    assert checked.code == 1 and "tessr relink" not in checked.err and "E-ENTRY-UNREGISTERED" not in checked.err, checked.err
    found = world.tessr(repo, "check", "--json").json()["errors"]
    words = "docs/coins.md:{}:3: this row is COIN-{}, as its Ledger records it (#{}), and states COIN-{} under the Row form this tree declares"
    assert [(error["code"], f"{error['location']}: {error['message']}", error["next"]) for error in found] == [
        ("E-ENTRY-UNBOUND", words.format(5, 1, "alpha", 2), "write COIN-1 in this row"),
        ("E-ENTRY-UNBOUND", words.format(6, 2, "beta", 1), "write COIN-2 in this row")]
    refused = commit(world, repo, "the key is the id")
    assert refused.returncode == 1 and "E-ENTRY-UNBOUND" in refused.stdout, refused.stdout
    write(repo, {COINS: table([("COIN-1", "Alpha"), ("COIN-2", "Beta")])})
    assert errors(world, repo) == []
    done = commit(world, repo, "the key is the id")
    assert done.returncode == 0, done.stdout
    land(world, repo, how)
    world.git(repo, "push", "-q", "origin", "main")
    synced = world.tessr(repo, "sync")
    assert synced.code == 0 and errors(world, repo) == [], synced.out + synced.err
    recorded = world.ledger_file(repo, "refs/tessera/fetched/origin/coins", "entries")
    for number, name in enumerate(NAMES, 1):
        told = world.tessr(repo, "brief", f"COIN-{number}")
        assert told.code == 0 and name in told.out and f"\t#COIN-{number}" in recorded, told.out + recorded


@pytest.mark.parametrize("stated", [(1, 2), (1, 2, 3)], ids=["the two rows", "a new row beside them"])
def test_a_key_changed_to_ids_that_agree_asks_nothing_of_the_rows_it_numbered(world, stated):
    # refs: AC-draft-bcc7b7-8
    assert errors(world, rekeyed(world, *stated)) == []


def test_a_brief_of_a_row_that_states_another_number_says_what_the_check_says(world):
    # refs: AC-draft-bcc7b7-8
    """It offers no relink: relinked to the key that the row states, the number would pass to the other row."""
    repo = rekeyed(world, 2, 1)
    for number in (1, 2):
        answer = world.tessr(repo, "brief", f"COIN-{number}")
        assert answer.code == 1, answer.out
        assert f"write COIN-{number} in this row" in answer.err and "relink" not in answer.err, answer.err


def test_a_key_changed_to_other_words_that_name_each_other_s_row_is_refused(world):
    # refs: AC-draft-bcc7b7-8
    """A row that states no number is unbound until it is relinked, where the earlier key named another row."""
    repo = landed(world, {COINS: table([("Beta", "Alpha"), ("Alpha", "Beta")])}, HEAD + registry("coins", "COIN", BY_WORDS))
    adopted = world.tessr(repo, "adopt", COINS)
    assert adopted.code == 0 and errors(world, repo) == [], adopted.out + adopted.err
    write(repo, {".tessera/registries.toml": HEAD + registry("coins", "COIN", BY_WORDS.replace('"Name"', '"Id"'))})
    assert [code for code, _ in errors(world, repo)] == ["E-ENTRY-UNBOUND"] * 2


def test_rows_relinked_to_the_other_words_keep_their_numbers_once_landed_and_edited(world):
    # refs: AC-draft-bcc7b7-8
    """Each new key is the former key of the other row: what the Ledger recorded last says whose it is."""
    repo = landed(world, {COINS: table([("Beta", "Alpha"), ("Alpha", "Beta")])}, HEAD + registry("coins", "COIN", BY_WORDS))
    adopted = world.tessr(repo, "adopt", COINS)
    assert adopted.code == 0, adopted.out + adopted.err
    write(repo, {".tessera/registries.toml": HEAD + registry("coins", "COIN", BY_WORDS.replace('"Name"', '"Id"'))})
    numbered = {"COIN-1": "beta", "COIN-2": "alpha"}
    for number, key in numbered.items():
        tied = world.tessr(repo, "relink", number, f"{COINS}#{key}")
        assert tied.code == 0, tied.out + tied.err

    def kept(*names: str) -> None:
        assert errors(world, repo) == []
        for number, name in zip(numbered, names):
            assert f" | {name} |" in world.tessr(repo, "brief", number).out, number
    kept("Alpha", "Beta")
    done = commit(world, repo, "the key is the other column")
    assert done.returncode == 0, done.stdout
    world.git(repo, "push", "-q", "origin", "main")
    assert world.tessr(repo, "sync").code == 0
    kept("Alpha", "Beta")
    spaced = table([("Beta", "Alpha"), ("Alpha", "Beta")]).replace("| Beta | Alpha |", "| Beta  | Alpha |")
    write(repo, {COINS: spaced.replace("| Alpha | Beta |", "| Alpha  | Beta |")})
    kept("Alpha", "Beta")
    write(repo, {COINS: table([("Beta", "Alpha again"), ("Alpha", "Beta again")])})
    kept("Alpha again", "Beta again")


def test_a_row_that_either_form_keys_alike_stays_bound_once_it_is_edited(world):
    # refs: AC-draft-bcc7b7-8
    """Its columns hold the same words, so the change of the key moves no number, whatever the other row does."""
    repo = landed(world, {COINS: table([("Alpha", "Alpha"), ("Beta", "Beta")])}, HEAD + registry("coins", "COIN", BY_WORDS))
    adopted = world.tessr(repo, "adopt", COINS)
    assert adopted.code == 0, adopted.out + adopted.err
    write(repo, {".tessera/registries.toml": HEAD + registry("coins", "COIN", BY_WORDS.replace('"Name"', '"Id"')),
                 COINS: table([("Alpha", "Alpha"), ("Beta", "Beta, the second")]).replace("| Alpha |", "| Alpha  |", 1)})
    assert errors(world, repo) == []


NEVER_COMMITTED = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a row whose recorded text no commit of the history holds is called unbound, and the relink that the message prints changes nothing"))


@pytest.mark.parametrize("born", [
    "as recorded", "edited since", pytest.param("edited before its commit", marks=NEVER_COMMITTED),
    pytest.param("edited before its squash", marks=NEVER_COMMITTED), pytest.param("minted, then filled in", marks=NEVER_COMMITTED)])
def test_a_row_added_under_the_new_key_keeps_it_where_the_old_key_read_it_in_another_row(world, born):
    # refs: AC-draft-bcc7b7-8
    rows, edited = [("one", "Alpha"), ("two", "Beta")], ("Alpha", "Gamma, said again")
    repo = landed(world, {COINS: table(rows)}, HEAD + registry("coins", "COIN", BY_WORDS))

    def done(*argv: str) -> None:
        ran = world.tessr(repo, *argv)
        assert ran.code == 0, ran.out + ran.err

    def landing(message: str) -> None:
        made = commit(world, repo, message)
        assert made.returncode == 0, made.stdout
        world.git(repo, "push", "-q", "origin", "main")
    done("adopt", COINS)
    write(repo, {".tessera/registries.toml": HEAD + registry("coins", "COIN", BY_WORDS.replace('"Name"', '"Id"'))})
    for number, (key, _) in enumerate(rows, 1):
        done("relink", f"COIN-{number}", f"{COINS}#{key}")
    landing("the key is the other column")
    if born == "minted, then filled in":
        done("mint", "coins", "Alpha")
    else:
        write(repo, {COINS: table([*rows, ("Alpha", "Gamma")])})
        done("adopt", COINS)
    if born == "edited since":
        landing("a third row")
        done("sync")
    if born == "edited before its squash":
        world.git(repo, "switch", "-q", "-c", "work")
        assert commit(world, repo, "a third row").returncode == 0
    if born != "as recorded":
        write(repo, {COINS: table([*rows, edited])})
    if born == "edited before its squash":
        assert commit(world, repo, "said again").returncode == 0
        world.git(repo, "switch", "-q", "main")
        world.git(repo, "merge", "-q", "--squash", "work")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "a third row")
    assert errors(world, repo) == []
    assert "Gamma" in world.tessr(repo, "brief", "COIN-3").out


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="each row whose text is not the recorded one reads every version of the table")
def test_a_check_reads_a_version_of_the_table_as_often_whatever_the_number_of_rows(world, monkeypatch):
    # refs: AC-draft-bcc7b7-8
    """A column is added to a table keyed by text, so that no row has its recorded text; no change of the key was ever made."""
    from tessr.engine.service import Service
    from tessr.registries.index import DerivedIndex

    read, rows_of = [], DerivedIndex.rows
    counts = []
    for size in (2, 20):
        rows = [(f"c{n}", f"Coin {n}") for n in range(size)]
        repo = local_repo_with(world, {COINS: table(rows)}, HEAD.split("\n[allocator]")[0] + registry("coins", "COIN", BY_WORDS),
                               adopt=(COINS,), name=f"rows{size}")
        for n in range(3):
            write(repo, {COINS: table([(f"{key} | {n}", name) for key, name in rows]).replace("| Id |", "| Id | N |").replace(
                "|---|---|", "|---|---|---|")})
            world.commit_all(repo, f"column {n}")
        service = Service(repo)
        with monkeypatch.context() as patch:
            patch.setattr(DerivedIndex, "rows", lambda self, *given: read.append(1) or rows_of(self, *given))
            assert service.check("worktree", False, None)["errors"] == []
        counts.append(len(read))
        read.clear()
    assert counts[0] and counts[1] == counts[0], counts
