"""AC-253: a declared name cites nothing inside an address token, before a dash and a digit, in a path, in code, in a
quotation or in a file read whole (rules N1 to N4 and the name scope, ADR-23.2.3, ADR-23.2.8).

Every clause runs the CLI against the names fixture of AC-252 (`support.names`). *No name citation* is read over every
entry: the briefs of the nine names together list no name citer, so a span cited to any entry fails. Each exemption
is written beside a line that does cite, so a scan that read nothing at all cannot pass."""

from __future__ import annotations

import pytest

from support.names import (ENTRIES, GLOBAL_REGISTRIES, NAMES_REGISTRIES, NUMBER, findings, names_fixture)
from support.world import write_lf

A = "docs/a.md"
CONTROL = "The Ledger records it."
"""The line that cites, written last in `docs/a.md` beside every exemption."""

ACC_REGISTRIES = """
[registries.acc]
prefix = "AC"
title = "Accepted"
names = ["Accepted"]
counter_start = 1
cite_policy = "strict"

[registries.acc.storage]
kind = "directory"
path = "docs/acc"
"""


def every_name_citer(world, repo) -> set[tuple[str, int, str]]:
    """The (path, line, span) of every name citer the nine entries' briefs list."""
    found = set()
    for name, _ in ENTRIES:
        answer = world.tessr(repo, "brief", name, "--json")
        assert answer.code == 0, f"brief {name!r}: {answer.out}{answer.err}"
        found |= {(citer["path"], citer["line"], citer["span"]) for group in answer.json()["cited_by"]
                  for citer in group["citers"] if citer["kind"] == "name"}
    return found


def address_citers(world, repo, address: str) -> set[tuple[str, int]]:
    answer = world.tessr(repo, "brief", address, "--json")
    assert answer.code == 0, f"brief {address}: {answer.out}{answer.err}"
    return {(citer["path"], citer["line"]) for group in answer.json()["cited_by"] for citer in group["citers"]
            if citer["kind"] == "address"}


def with_acc(world):
    """The names fixture with the registry `acc` (prefix `AC`, title and name "Accepted") added, its name bound to an
    entry of the global registry before the declaration lands (ADR-23.2.6), its Ledger started on the word typed
    (ADR-2.2), and its first entry bound."""
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + ACC_REGISTRIES + GLOBAL_REGISTRIES, remote="")
    adopted = world.tessr(repo, "adopt", ".tessera/registries.toml#Accepted", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    world.commit_all(repo, "the registry acc")
    for argv in (("setup", "converge", "--new-ledger", "acc"), ("mint", "acc", "First accepted")):
        result = world.tessr(repo, *argv, "--json")
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    world.commit_all(repo, "the first entry of acc")
    return repo


def body(text: str) -> tuple[str, int]:
    """`docs/a.md` holding `text` after a title, then the control line; and the control line's number."""
    content = f"# A\n\n{text}\n\n{CONTROL}\n"
    return content, content.count("\n")


# -- address tokens, a dash and a digit, paths, code and quotation ----------------------------------------------

ACC = "AC"
FIRST, PADDED, PROVISIONAL = f"{ACC}-1", f"{ACC}-01", f"{ACC}-draft-3f9a1c-2"
"""A provisional id of `acc`: the address token the address scan claims (N1) that no dash and digit follows, so "AC"
in it is refused by its claimed span alone. `acc`'s addresses are built from `ACC`, as this repository lexes its own
`AC` prefix in this file."""

EXEMPT = [
    FIRST, PADDED, PROVISIONAL, "Engine-2", "XY-3",
    "tools/Ledger.py", "docs/Ledger/x", "Ledger\\x", "Ledger.md", "Engine/Door",
    "`Ledger`", "```\nLedger\n```", "[x](Ledger.md)", "> The Ledger", "> [!NOTE] Ledger",
]
"""Each line of the criterion's lists, and `PROVISIONAL`."""


@pytest.mark.parametrize("text", EXEMPT)
def test_ac253_a_name_written_there_cites_nothing(world, text):
    repo = with_acc(world)
    content, control = body(text)
    write_lf(repo / A, content)
    world.commit_all(repo, "an exempt name")
    assert every_name_citer(world, repo) == {(A, control, "Ledger")}, content


def test_ac253_a_name_in_front_matter_cites_nothing(world):
    repo = with_acc(world)
    content = f"---\ntitle: Ledger\n---\n\n# A\n\n{CONTROL}\n"
    write_lf(repo / A, content)
    world.commit_all(repo, "a name in front matter")
    assert every_name_citer(world, repo) == {(A, 7, "Ledger")}, content


def test_ac253_an_address_stays_one_address_citation_and_a_padded_lookalike_is_reported_as_before(world):
    repo = with_acc(world)
    write_lf(repo / A, f"# A\n\n{FIRST}\n\n{PADDED}\n")
    world.commit_all(repo, "an address and its padded lookalike")
    assert address_citers(world, repo, FIRST) == {(A, 3)}, "the address cites its entry, and nothing else does"
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, findings(checked)) == (1, [("E-CITE-WIDTH", f"{A}:5:1")]), \
        f"acc's unpadded template pads to none, so its padded token is of another width (ADR-7.2): {checked.out}"


def test_a_padded_id_of_the_global_registry_is_of_another_width(world):
    """The Global registry has no file-name template, so it pads to none: its padded id is `E-CITE-WIDTH`, never
    rewritten (ADR-7.2, RUL-163.1), under `global.cite_policy = "strict"`."""
    repo = names_fixture(world)
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("[global]\n", '[global]\ncite_policy = "strict"\n', 1))
    write_lf(repo / A, "# A\n\nSee GLOBAL-002.\n")
    world.commit_all(repo, "a padded id of the global registry")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    errors = checked.json()["errors"]
    assert [(error["code"], error["location"], error["message"]) for error in errors] == [
        ("E-CITE-WIDTH", f"{A}:3:5", "GLOBAL-002 reads as GLOBAL-2 but for a padding of 3 digits, where registry global "
                                     "pads no number, so it may cite another numbering of GLOBAL")], checked.out


# -- a file read whole -----------------------------------------------------------------------------------------

def test_ac253_a_file_read_whole_holds_no_name_citation_and_keeps_its_address_citations(world):
    repo = names_fixture(world)
    write_lf(repo / "notes.txt", "the Ledger\nDEC-1\n")
    write_lf(repo / "tool.py", "# the Ledger\n# DEC-1\n")
    write_lf(repo / A, f"# A\n\n{CONTROL}\n")
    world.commit_all(repo, "a text file and a script")
    assert every_name_citer(world, repo) == {(A, 3, "Ledger")}
    assert address_citers(world, repo, "DEC-1") == {("notes.txt", 2), ("tool.py", 2)}


# -- a record ----------------------------------------------------------------------------------------------------

def test_ac253_a_name_in_a_record_is_listed_under_records_and_is_no_finding(world):
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES.replace("[registries.dec]", '[citations]\nhistory = ["docs/log.md"]\n\n'
                                                      "[registries.dec]") + GLOBAL_REGISTRIES, remote="")
    write_lf(repo / "docs/log.md", "# Log\n\nThe Ledger was minted.\n")
    world.commit_all(repo, "a record naming the Ledger")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, findings(checked)) == (0, []), checked.out
    names = [(item["path"], item["line"], item["span"], item["address"]) for item in checked.json()["history"]
             if item["kind"] == "name"]
    assert names == [("docs/log.md", 3, "Ledger", f"GLOBAL-{NUMBER['Ledger']}")], checked.out


# -- a field whose address type names registries alone ------------------------------------------------------------

def test_ac253_a_name_in_a_field_typed_for_registries_alone_is_no_shape_finding(world):
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + '\n[registries.dec.shape]\n\n[[registries.dec.shape.fields]]\n'
                       'name = "Informs"\ncites = ["dec"]\nrequired = false\n' + GLOBAL_REGISTRIES, remote="")
    entry = repo / "docs/dec/DEC-1.md"
    lines = entry.read_text(encoding="utf-8").splitlines(keepends=True)
    write_lf(entry, lines[0] + "\n**Informs:** DEC-1, the Ledger\n" + "".join(lines[1:]))
    world.commit_all(repo, "DEC-1 informs the Ledger by name")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, findings(checked)) == (0, []), checked.out
    assert ("docs/dec/DEC-1.md", 3, "Ledger") in every_name_citer(world, repo), \
        "the name is a citation, judged by no address type"
