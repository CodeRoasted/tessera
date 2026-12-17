"""A file registry's version read as keys (ADR-3.2): `row_keys` gives the key and number of each row `read_rows` gives,
in its order, by the same reading and key function, on files holding every case the key function decides: duplicate
keys, a heading starting with another registry's id, an id in a former prefix, a heading holding a link its row
defines, a heading in a fence, a setext heading, a lower heading ending a row; and table rows keyed by text and by id,
with a duplicate, an empty key cell and another registry's id."""

from __future__ import annotations

import pytest

from tessr.documents.rows import RowForm, read_rows, row_keys

HEADINGS = """# Tasks

## JOB-1 — First

Body.

## JOB-2 — Second [the plan][plan]

[plan]: ./plan.md

## JOB-1 — First again

## ADR-4 — Not ours

## J-7 — In the former prefix

```
## JOB-9 — In a fence
```

Setext row
----------

# A lower heading

## JOB-3 — Third

## A text heading [with a link](./x.md)

## A glossary [entry][ref]

[ref]: ./entry.md
"""

TABLES = """# Lexicon

| Term | Id | Meaning |
|---|---|---|
| Engine | LEX-1 | The process. |
| Allocator | LEX-2 | Numbers. |
| Engine | LEX-3 | Twice. |
|  | LEX-4 | No key. |
| Ledger | DEC-2 | Another registry's id. |
| **Vault** | LEX-5 | Emphasised. |
"""

CASES = [
    ("headings", HEADINGS, RowForm("heading", level=2, syntax="{id} — {title}"), "JOB", ("J",)),
    ("table-text", TABLES, RowForm("table", column="Term", key="text"), "LEX", ()),
    ("table-id", TABLES, RowForm("table", column="Id", key="id", title_column="Term"), "LEX", ()),
]


@pytest.mark.parametrize("data, form, prefix, former", [case[1:] for case in CASES], ids=[case[0] for case in CASES])
def test_the_keys_and_numbers_of_a_version_are_those_of_its_full_row_table(data, form, prefix, former):
    inputs = (form, prefix, ["ADR", "DEC"], "ascii", former)
    table = read_rows(data.encode("utf-8"), *inputs)
    keys = row_keys(data.encode("utf-8"), *inputs)
    assert table.rows, f"the fixture holds no row under {form}"
    assert table.duplicates or table.errors, f"the fixture exercises no duplicate or refused row under {form}"
    assert list(keys) == [(row.key, row.number) for row in table.rows], (
        f"the keys read alone differ from the full table's:\nkeys:  {list(keys)}\n"
        f"table: {[(row.key, row.number) for row in table.rows]}\nerrors: {table.errors}")


def test_an_absent_file_holds_no_key():
    assert row_keys(None, RowForm("heading", level=2), "JOB", [], "ascii") == ()
