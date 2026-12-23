"""Rows that share a key, withheld from adoption while every other row of the file is adopted (AC-draft-4b6ca5-3)."""

from __future__ import annotations

import pytest

from support.rowrepo import ALLOC, FILE, coins, findings, ran, refused, registry, told
from support.rows import file_repo
from support.world import write_lf

HEADER = ("Type", "Symbol")
TEXT = registry('on = "table"\ncolumn = "Type"\nkey = "text"')
BITCOIN, ZENO, ZENO_AGAIN, ETHER = ("Bitcoin", "BTC"), ("Zeno", "ZEN"), ("Zeno", "ZNO"), ("Ether", "ETH")
ROWS = (BITCOIN, ZENO, ZENO_AGAIN, ETHER)
IGNORED = f"""[[ignore]]
code = "E-FORM-ROWS"
path = "{FILE}"
count = 1
reason = "two coins took one name long ago"
"""
HEADINGS = "# Coins\n\n## Bitcoin\n\nb\n\n## Zeno\n\nz\n\n## Zeno\n\ny\n\n## Ether\n\ne\n"


def repo_of(world, text: str, config: str = TEXT):
    return file_repo(world, {FILE: text}, registries=config)


def held(world, repo) -> dict[int, str]:
    """The Ledger's active rows, each number with its locator."""
    text = world.ledger_file(repo, ALLOC, "entries") or ""
    fields = [line.split("\t") for line in text.splitlines()]
    return {int(row[0]): row[2] for row in fields if row[1] == "active"}


def withheld(answer) -> list[str]:
    return [line for line in answer.out.splitlines() if line.startswith("withheld")]


def found_at(answer) -> list[tuple[str, str]]:
    """Every finding of a check, the unfinished ones it prints as notices with them."""
    return [(item.code, item.at) for item in findings(answer.err.replace("tessr: notice[unfinished]: E-ENTRY-UNREGISTERED",
                                                                         "tessr: error[E-ENTRY-UNREGISTERED]"))]


@pytest.mark.parametrize("form", ["text-keys", "headings"])
def test_a_repeated_key_withholds_its_rows_alone(world, form):
    # refs: AC-draft-4b6ca5-3
    if form == "text-keys":
        repo, lines, second = repo_of(world, coins(ROWS, HEADER)), ("6", "7"), f"{FILE}:7:3"
    else:
        repo = repo_of(world, HEADINGS, TEXT.replace('on = "table"\ncolumn = "Type"\nkey = "text"', 'on = "heading"\nlevel = 2'))
        lines, second = ("7", "11"), f"{FILE}:11:4"
    answer = ran(world.tessr(repo, "adopt", FILE), "adopt a file with a repeated key")
    assert held(world, repo) == {1: "#bitcoin", 2: "#ether"}, told(answer)
    [line] = withheld(answer)
    words = line.replace(",", " ").replace(":", " ").split()
    assert "zeno" in line and all(number in words for number in lines), line
    judged = world.tessr(repo, "check")
    assert judged.code == 1 and found_at(judged) == [("E-FORM-ROWS", second)], told(judged)


def test_another_row_named_alone_is_adopted_and_one_of_the_pair_refused(world):
    # refs: AC-draft-4b6ca5-3
    repo = repo_of(world, coins(ROWS, HEADER))
    ran(world.tessr(repo, "adopt", f"{FILE}#bitcoin"), "adopt a row beside the pair")
    head = world.git(repo, "rev-parse", ALLOC)
    refused(world.tessr(repo, "adopt", f"{FILE}#zeno"), ("E-ADOPT-DUPLICATE", f"{FILE}:6:3"),
            ("E-ADOPT-DUPLICATE", f"{FILE}:7:3"))
    assert world.git(repo, "rev-parse", ALLOC) == head


def test_an_ignore_item_lifts_one_pair_and_no_second(world):
    # refs: AC-draft-4b6ca5-3
    repo = repo_of(world, coins(ROWS, HEADER))
    ran(world.tessr(repo, "adopt", FILE), "adopt")
    write_lf(repo / ".tessera/ignore.toml", IGNORED)
    world.commit_all(repo, "the pair is accepted")
    ran(world.tessr(repo, "check", "--tree", "HEAD"), "the check with the pair ignored")
    write_lf(repo / FILE, coins((*ROWS, ("Ether", "ETX")), HEADER))
    world.commit_all(repo, "a second pair")
    answer = world.tessr(repo, "check", "--tree", "HEAD")
    assert answer.code == 1 and "E-FORM-ROWS" in answer.err, told(answer)


def test_a_pair_told_apart_is_adopted_whole(world):
    # refs: AC-draft-4b6ca5-3
    repo = repo_of(world, coins(ROWS, HEADER))
    ran(world.tessr(repo, "adopt", FILE), "adopt beside the pair")
    write_lf(repo / FILE, coins((BITCOIN, ZENO, ("Zenotta", "ZNO"), ETHER), HEADER))
    answer = ran(world.tessr(repo, "adopt", FILE), "adopt once the pair is told apart")
    assert held(world, repo) == {1: "#bitcoin", 2: "#ether", 3: "#zeno", 4: "#zenotta"} and not withheld(answer)


ID = """on = "table"
column = "Type"
key = "id"
title_column = "Symbol"
"""
OTHER = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
BY_ID = registry(ID) + OTHER


@pytest.mark.parametrize("cell", ["", "NOTE-3"], ids=["empty", "another-registrys-id"])
def test_a_cell_that_makes_no_key_withholds_its_own_row_alone(world, cell):
    # refs: AC-draft-4b6ca5-3
    rows = (("Bitcoin", "BTC"), (cell, "ODD"), ("Ether", "ETH"))
    repo = repo_of(world, coins(rows, HEADER), BY_ID)
    answer = world.tessr(repo, "adopt", FILE)
    assert held(world, repo) == {1: "#bitcoin", 2: "#ether"}, told(answer)
    judged = [item for item in found_at(world.tessr(repo, "check")) if item[0] in ("E-FORM-ROWS", "E-ENTRY-UNREGISTERED")]
    assert [code for code, _ in judged] == ["E-FORM-ROWS"] and judged[0][1].startswith(f"{FILE}:6:"), judged


def test_a_repeated_id_still_refuses_the_ledgers_creation(world):
    # refs: AC-draft-4b6ca5-3
    """Unchanged: Tessera writes those ids, so a repeat is damage. It passes before the change as after it."""
    repo = world.repo("damaged")
    world.write_config(repo, BY_ID, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / FILE, coins((("COIN-1", "ONE"), ("COIN-1", "TWO"), ("COIN-2", "SEC")), HEADER))
    world.commit_all(repo, "a repeated id")
    answer = world.tessr(repo, "setup", "converge")
    assert answer.code == 1 and [item.code for item in findings(answer.err)] == ["E-CONVERGE-DUPLICATE"], told(answer)
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc") == ""


def test_a_heading_of_a_lower_level_still_refuses_the_file(world):
    # refs: AC-draft-4b6ca5-3
    """Unchanged: such a file is misread, not merely repeated. It passes before the change as after it."""
    config = TEXT.replace('on = "table"\ncolumn = "Type"\nkey = "text"', 'on = "heading"\nlevel = 2')
    repo = repo_of(world, HEADINGS.replace("## Ether", "# Part two\n\n## Ether"), config)
    answer = world.tessr(repo, "adopt", FILE)
    assert answer.code == 1 and "E-FORM-ROWS" in [item.code for item in findings(answer.err)], told(answer)
    assert held(world, repo) == {}
