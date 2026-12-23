"""The name `check` tells a writer to put in place of a name's number is a name of the entry that succeeded it, never of
another entry that happens to carry the successor's number (ADR-23.2.10); and a name's citation is given as the file
writes it (ADR-23.2.1)."""

from __future__ import annotations

import re

from support.installed import CONFIGURATION, decision, drop_row, edit, findings, installed, land, ok, with_names
from support.scopes import TERM, global_declared, landed, scopes_fixture, spelled
from support.scopes import LEXICON as FOREIGN_LEXICON
from support.world import write_lf


def test_a_successor_in_another_registry_is_never_read_as_a_name(world):
    # refs: AC-432, ADR-23.2.10
    repo, _ = installed(world)
    with_names(world, repo, "Ledger", "Alpha")
    assert decision(world, repo, "Use Postgres") == "DEC-1"
    land(world, repo)
    ok(world, repo, "retire", "WORD-2", "--by", "DEC-1", "--now")
    drop_row(repo, "Alpha")
    write_lf(repo / "page.md", "See WORD-2.\n")
    world.git(repo, "add", "-A")
    [error] = world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
    assert error["code"] == "E-CITE-NAME-NUMBER", error
    assert "Ledger" not in error["next"] + error["expected"], \
        f"WORD-2 was succeeded by DEC-1; Ledger is WORD-1, which nobody named: {error}"
    assert "DEC-1" in error["next"], f"the entry that succeeded it has an address, and nothing names it: {error}"


def test_a_name_replaced_twice_is_corrected_to_the_name_that_stands(world):
    # refs: ADR-23.2.10, ADR-10.2
    repo, _ = installed(world)
    with_names(world, repo, "Buffer", "Cache", "Store")
    for old, number, by in (("Buffer", 1, 2), ("Cache", 2, 3)):
        ok(world, repo, "retire", f"WORD-{number}", "--by", f"WORD-{by}", "--now")
        drop_row(repo, old)
        land(world, repo, f"{old} replaced")
    write_lf(repo / "page.md", "See WORD-1.\n")
    world.git(repo, "add", "-A")
    [error] = world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
    assert error["code"] == "E-CITE-NAME-NUMBER", error
    assert "Store" in error["next"], f"Buffer was replaced by Cache, and Cache by Store, which stands: {error}"


def test_a_successor_in_another_registry_of_a_scope_is_never_read_as_a_name(world):
    # refs: ADR-23.2.10, ADR-33.2.11
    scopes = scopes_fixture(world)
    global_declared(world, scopes.pub, FOREIGN_LEXICON, "docs/lexicon.md", "Lexicon")
    for name in ("Ledger", "Alpha"):
        ok(world, scopes.pub, "mint", "lexicon", name)
    land(world, scopes.pub, "pub's names")
    ok(world, scopes.pub, "retire", f"{TERM}-2", "--by", spelled("@-1"), "--now")
    drop_row(scopes.pub, "Alpha")
    land(world, scopes.pub, "Alpha withdrawn")
    landed(world, scopes.priv, {"docs/page.md": f"# Page\n\nSee pub::{TERM}-2.\n"}, "priv cites a number of pub")
    ok(world, scopes.priv, "system", "fetch")
    errors = [error for error in world.tessr(scopes.priv, "check", "--tree", "HEAD", "--json").json()["errors"]
              if error["location"].startswith("docs/page.md")]
    assert [error["code"] for error in errors] == ["E-CITE-NAME-NUMBER"], errors
    assert "Ledger" not in errors[0]["next"] + errors[0]["expected"], errors
    assert f"pub::{spelled('@-1')}" in errors[0]["next"], errors


def test_a_name_split_over_a_line_is_given_with_the_line_ending_its_file_holds(world):
    # refs: ADR-23.2.1
    repo, _ = installed(world)
    with_names(world, repo, "Read cache")
    (repo / "page.md").write_bytes(b"The Read\r\ncache.\r\n")
    world.git(repo, "add", "-A")
    answer = ok(world, repo, "brief", "Read cache", "--json").json()
    spans = [citer["span"] for group in answer["cited_by"] for citer in group["citers"]]
    assert spans == ["Read\r\ncache"], spans


def test_a_name_removed_from_a_registrys_table_judges_the_files_the_commit_leaves_alone(world):
    # refs: AC-259, ADR-23.2.8
    repo, _ = installed(world)
    edit(repo / CONFIGURATION, "[registries.adr]\n", '[registries.adr]\nnames = ["Decisions", "Records"]\n')
    with_names(world, repo)
    write_lf(repo / "page.md", "The Records hold it.\n")
    land(world, repo, "A page")
    ok(world, repo, "retire", "--name", "Records", "--now")
    edit(repo / CONFIGURATION, 'names = ["Decisions", "Records"]', 'names = ["Decisions"]')
    world.git(repo, "add", "-A")
    changed = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    assert findings(changed) == [("E-CITE-NAME-RETIRED", "page.md")], changed.out


def test_a_names_number_in_a_debt_file_blocks_nothing(world):
    # refs: ADR-23.2.10, ADR-7.2
    repo, _ = installed(world)
    with_names(world, repo, "Ledger")
    text = (repo / CONFIGURATION).read_text("utf-8")
    write_lf(repo / CONFIGURATION, re.sub(r"\n\[registries\.adr\]", '\n[citations]\ndebt = ["old.md"]\n\n[registries.adr]',
                                          text, count=1))
    write_lf(repo / "old.md", "See WORD-1.\n")
    land(world, repo, "An old page, its citations a debt")
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    answer = judged.json()
    assert (judged.code, answer["errors"]) == (0, []), judged.out
    assert [item["code"] for item in answer["debt"]] == ["E-CITE-NAME-NUMBER"], answer["debt"]
