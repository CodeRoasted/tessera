"""The global registry's names, in process (UG-12.1): the name grammar, collision, the declaring rows of a file, and the
ledger's names record."""

from __future__ import annotations

import pytest

from tessr.config.config import GlobalRegistry
from tessr.registries import ledger
from tessr.registries.names import declaring_rows, name_key, row_bytes, shape_refusal, table_header

PREFIXES = ["DEC", "GLOBAL"]
NAMES = GlobalRegistry("global", "GLOBAL", "Names", ("docs/names.md",), "Name", "Aliases")


@pytest.mark.parametrize("name", ["Ledger", "ubCode", "Node.js", "Acceptance criteria", "adr-tools", "AT&T", "R+D",
                                  "O'Neil", "TCP/IP", "Ångström", "DEC-3a", "AC"])
def test_a_name_the_grammar_admits(name):
    assert shape_refusal(name, PREFIXES) is None, f"{name!r} keeps the grammar of UG-12.1"


@pytest.mark.parametrize("name, why", [
    ("C++", "word character"), (".NET", "word character"), ("-Engine", "word character"), ("X", "1 code points"),
    ("id / address", "space"), ("Page-Hinkley (PH)", "word character"), ("Page (PH) x", "space"), ("two  spaces", "space"), ("a\tb", '"\\t"'),
    ("DEC-3", "address"), ("DEC-03", "address"), ("DEC-draft-0a1b2c-4", "address"), ("GLOBAL-1.x", "address"),
    ("A" * 65, "65 code points"), ("Café", "NFC"),
])
def test_a_name_the_grammar_refuses_says_why(name, why):
    refusal = shape_refusal(name, PREFIXES)
    assert refusal is not None and why in refusal, f"{name!r}: expected a refusal naming {why!r}, found {refusal!r}"


def test_names_collide_under_case_folding_only():
    assert name_key("Ledger", "ascii") == name_key("LEDGER", "ascii") == name_key("ledger", "ascii")
    assert name_key("Acceptance criteria", "ascii") == name_key("Acceptance Criteria", "ascii")
    assert name_key("Ledger", "ascii") != name_key("Ledgers", "ascii")


def test_declaring_rows_read_the_name_and_aliases_cells():
    data = ("# Names\n\n| Kind | Meaning |\n|---|---|\n| x | not a declaring table |\n\n"
            "| Name | Aliases | Meaning |\n|---|---|---|\n| Ledger | | A record. |\n"
            "| Acceptance criteria | AC, Acceptance Criteria | What a design proves. |\n| | EC | empty name |\n").encode()
    rows, errors = declaring_rows("docs/names.md", data, NAMES)
    assert [[(item.name, item.primary) for item in row.names] for row in rows] == [
        [("Ledger", True)], [("Acceptance criteria", True), ("AC", False), ("Acceptance Criteria", False)]], rows
    assert [row.line for row in rows] == [9, 10]
    first, alias = rows[1].names[0], rows[1].names[1]
    assert first.location == "docs/names.md:10:3", first
    assert alias.location == "docs/names.md:10:25", alias
    assert rows[1].cells == ((2, 21), (24, 47)), rows[1].cells
    assert [(error.code, error.location) for error in errors] == [("E-FORM-ROWS", "docs/names.md:11:2")], errors


def test_each_alias_is_located_where_it_is_written():
    """A finding about an alias carries the alias's own column (`DeclaredName.location`), not its cell's first one: in
    `| Ledger | Engine, Motor |` "Motor" starts at column 20. Markup around an alias (emphasis, a code span) is not part
    of it: the alias starts at its first character and ends past its last."""
    data = "| Name | Aliases |\n|---|---|\n| Ledger | Engine, Motor |\n| Gate | *Gates*, `Gt` |\n".encode()
    rows, errors = declaring_rows("n.md", data, NAMES)
    assert not errors, errors
    found = [[(declared.name, declared.location, declared.end) for declared in row.names[1:]] for row in rows]
    assert found == [[("Engine", "n.md:3:12", 17), ("Motor", "n.md:3:20", 24)],
                     [("Gates", "n.md:4:11", 15), ("Gt", "n.md:4:20", 21)]], found


def test_a_declaring_row_without_an_aliases_column_has_no_aliases():
    bare = GlobalRegistry("global", "GLOBAL", "Names", ("n.md",), "Name")
    rows, _ = declaring_rows("n.md", b"| Name | Aliases |\n|---|---|\n| Gate | Gates |\n", bare)
    assert [declared.name for declared in rows[0].names] == ["Gate"], rows


def test_a_minted_row_fills_the_name_and_aliases_columns():
    data = b"| Name | Meaning | Aliases |\n|---|---|---|\n| Ledger | x | |\n"
    header, line = table_header(data, NAMES)
    assert (header, line) == (["Name", "Meaning", "Aliases"], 3)
    assert row_bytes(NAMES, header, "Engine core", ["EC", "Core"]) == b"| Engine core |  | EC, Core |\n"
    assert table_header(b"# no table\n", NAMES) is None


def test_the_names_record_round_trips_sorted_by_bytes():
    bindings = (ledger.NameBinding("ubCode", 3, ledger.ACTIVE), ledger.NameBinding("Ledger", 1, ledger.RETIRED, "Log"),
                ledger.NameBinding("Ångström", 2, ledger.RELEASED))
    text = ledger.names_text(bindings)
    assert text == "Ledger\t1\tretired\tLog\nubCode\t3\tactive\t\nÅngström\t2\treleased\t\n".encode(), text
    assert ledger.parse_names(text) == tuple(sorted(bindings, key=lambda bound: bound.name.encode()))
    updated = ledger.with_names(ledger.parse_names(text), [ledger.NameBinding("Ledger", 1, ledger.ACTIVE)])
    assert [bound.state for bound in updated] == ["active", "active", "released"], updated


def test_a_restored_names_fifth_field_round_trips_and_only_its_line_holds_one():
    """ADR-34.2.3: an active name a restore returned while the Default branch did not declare it keeps the state it
    was restored from, a fifth field; every other line keeps four."""
    bindings = (ledger.NameBinding("Horizon", 3, ledger.ACTIVE, "", ledger.RELEASED),
                ledger.NameBinding("Gate", 2, ledger.ACTIVE, "", ledger.RETIRED), ledger.NameBinding("Floor", 3, ledger.ACTIVE))
    text = ledger.names_text(bindings)
    assert text == b"Floor\t3\tactive\t\nGate\t2\tactive\t\tretired\nHorizon\t3\tactive\t\treleased\n", text
    assert ledger.parse_names(text) == tuple(sorted(bindings, key=lambda bound: bound.name.encode()))


@pytest.mark.parametrize("data", [b"Ledger\t1\tactive\n", b"Ledger\t01\tactive\t\n", b"Ledger\t1\tbound\t\n",
                                  b"Ledger\t1\tactive\t\nLedger\t2\tactive\t\n", b"\t1\tactive\t\n",
                                  b"Ledger\t1\tactive\t", b"Ledger\t1\tretired\t\treleased\n",
                                  b"Ledger\t1\tactive\t\tactive\n", b"Ledger\t1\tactive\t\t\n",
                                  b"Ledger\t1\tactive\t\tretired\tx\n"])
def test_a_malformed_names_record_reads_as_no_ledger(data):
    assert ledger.parse_names(data) is None, f"{data!r} is no names record"
