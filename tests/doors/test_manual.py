"""The manual the package ships, read by `tessr explain` and every command's help (ADR-32.2.2 to ADR-32.2.7): the
words of a declaring table, the entries of the examples Registry and their shape (AC-399), the page a `see:` line names
(AC-401), and `explain`'s lookup and refusal (AC-404, AC-406, AC-407). Every function is fed a text written here, so
each rule is proved apart from the shipped files, which the criteria of the whole build read."""

from __future__ import annotations

import pytest

from tessr.doors.manual import (Page, cases, code_text, entries, help_tail, index_text, page, read_entry, repository_path,
                                unknown, word_text, written_names)
from tessr.foundation.errors import CATALOG
from tessr.foundation.words import Word, found, read_words

REPOSITORY = "https://github.com/CodeRoasted/tessera"
EXAMPLE_FILE = "EX" + "-007-tessr-mint.md"
"""An entry's file name, built in parts: written whole, an id of the examples Registry cites its entry."""
TABLE = """# Words

Some prose with a | pipe.

| Name | Aliases | Meaning |
|---|---|---|
| Coordinate stamp | Stamp | [The line](../../../docs/user-guide/004-brief.md) that ends an answer and says what it describes: its Coordinate, the default branch's commit, and the Digest of each Ledger head it read. |
| Coordinate | | What an answer describes: one commit, the staged content, or the working tree on top of `HEAD`. |
| Digest | | Twelve hexadecimal digits that name bytes, written `a\\|b` in a table. |
| Ledger | | A Registry's allocation record. |
| Ledger head | | The commit at the tip of a Ledger's ref. |
| Registry | | A declared, numbered collection of entries. |
| Registry form | | How a Registry's documents are named. |
| Document form | | How positions inside a document are addressed. |
| Row form | | How rows are found in a File registry's file. |
| Registry epoch | | The number of resets a Registry's Ledger has been through. |
| Reset witness | | A source of evidence: W1 histories, W2 high-water mark, W3 reset refs, W4 branch tips, W5 the `--floor` given. |
| Check arm | | One of six judgements: C1 configuration, C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes. |
| Retired | Withdrawn, Ended | An Entry state: superseded with a successor, withdrawn with none. |
| Withdrawn number | | A number withdrawn. |

After the table.
"""
WORDS = tuple(read_words(TABLE))


def by_name(name: str) -> Word:
    return next(word for word in WORDS if word.name == name)


# -- the words file -----------------------------------------------------------------------------------------------

def test_the_declaring_table_is_read_row_by_row_with_its_aliases_and_its_escaped_pipes():
    assert [word.name for word in WORDS][:4] == ["Coordinate stamp", "Coordinate", "Digest", "Ledger"], WORDS
    assert by_name("Coordinate stamp").aliases == ("Stamp",)
    assert by_name("Retired").aliases == ("Withdrawn", "Ended")
    assert by_name("Digest").meaning.endswith("written `a|b` in a table."), by_name("Digest")
    assert len(WORDS) == 14, [word.name for word in WORDS]


def test_a_text_with_no_declaring_table_declares_no_word():
    assert read_words("# Words\n\n| Term | Meaning |\n|---|---|\n| x | y |\n") == []


# -- explain: a word ------------------------------------------------------------------------------------------------

def test_ac404_a_word_prints_its_names_its_meaning_its_users_the_names_it_writes_and_its_pointers():
    pages = [Page("tessr brief", ("print the stamp in full",)), Page("tessr mint", ("take the next number",)),
             Page("tessr status", ("", "ledgers 68316fe73175\nstamp: worktree")),
             Page("tessr check", ("the coordinate-stamp of a tree",))]
    printed = word_text(by_name("Coordinate stamp"), pages, WORDS)
    assert printed == (
        "Coordinate stamp (also: Stamp)\n"
        "The line that ends an answer and says what it describes: its Coordinate, the\n"
        "default branch's commit, and the Digest of each Ledger head it read.\n"
        "used by: tessr brief, tessr status, tessr check\n"
        "see also: Coordinate, Digest, Ledger head\n"
        "see: docs/user-guide/004-brief.md in Tessera's source repository\n"), printed


def test_ac404_a_line_with_nothing_to_list_is_left_out_and_a_continued_line_takes_two_spaces():
    printed = word_text(by_name("Coordinate"), [Page(f"tessr system command{n}", ("a coordinate",)) for n in range(8)],
                        WORDS)
    lines = printed.splitlines()
    assert lines[0] == "Coordinate" and not any(line.startswith(("see also:", "see:")) for line in lines), printed
    used = lines[next(at for at, line in enumerate(lines) if line.startswith("used by:")):]
    assert used[0].startswith("used by: tessr system command0") and all(line.startswith("  ") for line in used[1:]), \
        printed
    assert len(used) > 1 and all(len(line) <= 79 for line in lines), printed


def test_ac404_see_also_names_each_declared_name_once_in_its_case_the_longest_at_each_place():
    assert written_names("a Registry form and a Registry, then registry and `Ledger` and Ledger head.",
                         [name for word in WORDS for name in word.names]) == ["Registry form", "Registry",
                                                                             "Ledger head"]


# -- explain: lookup --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("asked, name", [
    ("stamp", "Coordinate stamp"), ("STAMP", "Coordinate stamp"), ("Coordinate stamp", "Coordinate stamp"),
    ("coordinate-stamp", "Coordinate stamp"), ("ledger head", "Ledger head"), ("withdrawn", "Retired"),
    ("epoch", "Registry epoch"), ("witness", "Reset witness"), ("Withdrawn", "Retired"),
])
def test_ac404_ac407_a_name_an_alias_or_the_one_name_holding_the_word_is_found_by_slug(asked, name):
    assert found(asked, WORDS) == by_name(name)


@pytest.mark.parametrize("asked", ["e-cite-identity", "E-CITE-IDENTITY", "E-Cite-Identity"])
def test_ac405_a_code_is_found_whatever_its_case(asked):
    assert found(asked, WORDS) == "E-CITE-IDENTITY"


@pytest.mark.parametrize("asked", ["form", "ledgr", "W3", "frob", "E-NO-SUCH", "head ledger"])
def test_a_word_several_names_hold_or_none_defines_is_not_found(asked):
    assert found(asked, WORDS) is None


def suggested(asked: str, command: bool = False) -> list[str]:
    refused = unknown(asked, WORDS, command)
    diagnostic = refused.diagnostics[0]
    assert (diagnostic.code, refused.exit_code, diagnostic.next) == \
        ("E-EXPLAIN-UNKNOWN", 1, "list every word and code tessr explains: tessr explain"), diagnostic
    return [item["address"] for item in diagnostic.suggestions]


def test_ac406_a_word_several_names_hold_names_each_of_them():
    assert suggested("form") == ['tessr explain "Document form"', 'tessr explain "Registry form"',
                                 'tessr explain "Row form"']


@pytest.mark.parametrize("asked, first", [("W3", 'tessr explain "Reset witness"'),
                                          ("C2", 'tessr explain "Check arm"'),
                                          ("ledgr", "tessr explain Ledger")])
def test_ac406_a_word_a_meaning_writes_or_a_name_spelled_near_it_is_named(asked, first):
    assert suggested(asked)[0] == first


def test_ac406_a_command_of_that_name_comes_first_and_five_commands_at_most():
    assert suggested("mint", command=True)[0] == "tessr help mint"
    assert len(suggested("registry form", command=False)) <= 5
    many = suggested("e", command=True)
    assert many[0] == "tessr help e" and len(many) <= 5, many


def test_ac406_no_did_you_mean_names_more_than_five_commands():
    many = tuple(Word(f"Kind {n} form", (), "A form.") for n in range(8))
    assert len(unknown("form", many, True).diagnostics[0].suggestions) == 5


def test_ac404_see_also_leaves_out_the_words_own_names():
    word = Word("Ledger", ("Allocation ledger",), "A Registry's record: each Ledger, its Allocation ledger, grants.")
    assert "see also: Registry\n" in word_text(word, [], (*WORDS, word))


def test_ac406_explain_alone_lists_every_primary_name_by_slug_then_every_code():
    lines = index_text(WORDS).splitlines()
    names = lines[:len(WORDS)]
    assert names == sorted(names, key=str.lower) and "Stamp" not in names and "Check arm" == names[0], names
    held = cases()
    assert lines[len(WORDS):len(lines) - len(held)] == sorted(CATALOG), lines[len(WORDS):][:5]
    assert lines[len(lines) - len(held):] == [f"{case.id} {case.title}" for case in held], lines[-len(held):]


@pytest.mark.parametrize("code", sorted(CATALOG))
def test_ac405_a_code_prints_its_exit_its_meaning_and_its_page(code):
    lines = code_text(code).splitlines()
    assert lines[0] == f"{code}, exit {CATALOG[code].exit}", lines
    assert lines[-1] == f"see: {CATALOG[code].see} in Tessera's source repository", lines
    assert " ".join(lines[1:-1]) == CATALOG[code].meaning and all(len(line) <= 79 for line in lines[:-1]), lines


# -- the see line -------------------------------------------------------------------------------------------------

def test_ac401_a_page_at_the_tag_for_a_release_of_a_published_repository_and_a_path_otherwise():
    path = f"src/tessr/manual/examples/{EXAMPLE_FILE}"
    assert page(path, "", "0.2.0") == f"{path} in Tessera's source repository"
    assert page(path, REPOSITORY, "0.2.0") == f"{REPOSITORY}/blob/v0.2.0/{path}"
    assert page(path, REPOSITORY, "0.2.0.dev1") == f"{REPOSITORY}/blob/v0.2.0.dev1/{path}"
    for version in ("0.2.0+local", "0.2.0.dev1+unreleased"):
        assert page(path, REPOSITORY, version) == f"{path} in Tessera's source repository", version


def test_ac401_a_link_of_a_shipped_file_is_its_path_in_tesseras_repository():
    link = "../../../docs/user-guide/004-brief.md"
    assert repository_path("words.md", link) == "docs/user-guide/004-brief.md"
    assert repository_path("examples/x.md", "../../../../docs/a.md#b-c") == "docs/a.md#b-c"
    assert page(repository_path("words.md", link), REPOSITORY, "0.2.0") == \
        f"{REPOSITORY}/blob/v0.2.0/docs/user-guide/004-brief.md"


# -- the examples Registry ------------------------------------------------------------------------------------------

ENTRY = """# {id} — tessr mint

## 1. Setup

```sh
git init -q
tessr init --defaults
```

## 2. Number a new decision record

When a decision is taken.

```sh
mkdir -p docs/adr
```

```console
$ tessr mint adr "Use Postgres"
DEC-1	docs/dec/DEC-1.md
```

## 3. Refuse an unknown registry

```console
$ tessr mint ard "Title"  # exits 1
```

```stderr
tessr: error[E-MINT-REGISTRY]: ard: unknown registry
```
""".replace("{id}", "EX" + "-7")


def test_ac399_an_entry_of_the_shape_is_read_whole():
    entry = read_entry(EXAMPLE_FILE, ENTRY)
    assert entry.defects == () and entry.title == "tessr mint" and entry.setup == ("git init -q",
                                                                                     "tessr init --defaults"), entry
    first, second = entry.examples
    assert (first.title, first.paragraph, first.steps, first.command, first.exits, first.stdout, first.stderr) == (
        "Number a new decision record", "When a decision is taken.", ("mkdir -p docs/adr",),
        'tessr mint adr "Use Postgres"', 0, ("DEC-1\tdocs/dec/DEC-1.md",), ())
    assert (second.command, second.exits, second.stdout, second.stderr) == (
        'tessr mint ard "Title"', 1, (), ("tessr: error[E-MINT-REGISTRY]: ard: unknown registry",))


@pytest.mark.parametrize("change, defect", [
    (("## 1. Setup", "## 1. Prepare"), "section 1 is not titled Setup"),
    (("```console\n$ tessr mint adr", "```console\n$ tessr init adr"), "does not start with 'tessr mint'"),
    (("```console\n$ tessr mint adr", "```text\nx\n```\n\n```console\n$ tessr mint adr"), "holds ['paragraph', 'sh', 'text', 'console']"),
    (("```stderr\n", "```console\n$ tessr mint x\n```\n\n```stderr\n"), "exactly one console block"),
    (("```stderr\ntessr", "```sh\nx\n```\n\n```stderr\ntessr"), "in that order"),
    (("## 3. Refuse an unknown registry", "## 3. " + "x" * 76), "its title is 76 characters"),
    (('$ tessr mint ard "Title"', "$ tessr mint " + "y" * 67), "its command is 78 characters"),
    (("$ tessr mint adr", "tessr mint adr"), "does not start with `$ `"),
    (("git init -q\n", "git init -q\n```\n\n```sh\n"), "its Setup holds ['sh', 'sh']"),
])
def test_ac399_an_entry_off_its_shape_names_each_defect(change, defect):
    entry = read_entry(EXAMPLE_FILE, ENTRY.replace(*change, 1))
    assert any(defect in each for each in entry.defects), entry.defects


def test_ac398_the_help_prints_the_first_three_examples_their_commands_without_prompt_or_exit_then_the_page(
        tmp_path, monkeypatch):
    sections = "".join(f"\n## {n}. Example {n}\n\n```console\n$ tessr mint adr \"T{n}\"  # exits {n % 2}\n```\n"
                       for n in range(2, 7))
    examples = tmp_path / "examples"
    examples.mkdir()
    (examples / EXAMPLE_FILE).write_bytes(ENTRY.split("\n## 2.")[0].encode("utf-8") + sections.encode("utf-8"))
    monkeypatch.setattr("tessr.doors.manual.MANUAL", tmp_path)
    assert [entry.title for entry in entries()] == ["tessr mint"]
    assert help_tail("tessr mint") == (
        "examples:\n"
        '  # Example 2\n  tessr mint adr "T2"\n\n'
        '  # Example 3\n  tessr mint adr "T3"\n\n'
        '  # Example 4\n  tessr mint adr "T4"\n\n'
        f"see: src/tessr/manual/examples/{EXAMPLE_FILE} in Tessera's source repository\n")
    assert help_tail("tessr retire") == ""
