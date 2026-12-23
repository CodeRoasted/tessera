"""The prompt hint's matches and note (ADR-22): AC-201, AC-202 and AC-204's determinism. A hint
names addresses and titles, quotes the prompt, and never prints a node's text."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.hint import hook_answer, hook_printed
from support.hint_messages import note_of, printed
from support.refused import refused_repo
from support.world import local_repo_with, write_lf
from tessr.citations import brief
from tessr.citations import hints as hinting
from tessr.foundation.slug import slug, words
from tessr.engine.service import Service
from tessr.foundation import notes

REGISTRIES = """\
schema = 15

[project]
name = "hints"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
LONG_TITLE = ("Archive every rotated segment of the write-ahead journal before the compactor reclaims its space on "
              "the volume")
TITLES = {1: "Engine per clone thin doors", 2: "One ledger per registry", 3: "Shared title", 4: "Shared title",
          5: "Old title", 6: "New title", 7: LONG_TITLE, 8: "Cache channel export", 9: "Cache channel auth",
          12: "Cache channel window"}
SECTIONS = {1: ["Release cadence plan", "Decision"], 2: ["Release cadence plan", "Decision"]}
# Words other entries' bodies hold, so each title's anchor (ADR-22.2.1) is the run its test sends: "engine" for DEC-1,
# "cache channel" for DEC-8, DEC-9 and DEC-12, "quota mirror" for DEC-11 once retitled "Quota mirror cursor".
USED = {13: "thin doors export auth window cursor", 14: "export auth window", 15: "export auth window"}
TERMS = ["clone", "Ledger", "Garden door"]
TEXT = "a body no hint may print"
MEANING = "a meaning no hint may print"
HEADER = notes.HEADER


def documents() -> dict[str, str]:
    files = {}
    for number in range(1, 20):
        title = TITLES.get(number, f"Number {number}")
        body = "".join(f"## {section}\n\n{TEXT} ({section.lower()}).\n\n" for section in SECTIONS.get(number, []))
        used = f"Also {USED[number]}.\n\n" if number in USED else ""
        files[f"docs/dec/DEC-{number}.md"] = f"# DEC-{number} — {title}\n\n{TEXT}, decision {number}.\n\n{used}{body}"
    rows = "".join(f"| {term} | {MEANING} ({term.lower()}). |\n" for term in TERMS)
    files["docs/lexicon.md"] = f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n{rows}"
    return files


def hint_repo(world, name: str = "repo") -> Path:
    """DEC-1 to DEC-19 bound (DEC-3 and DEC-4 share a title; DEC-1 and DEC-2 hold a section titled alike; DEC-7's
    title is over 96 bytes), DEC-5 retired by DEC-6, and the global registry's names clone (LEX-1), Ledger (LEX-2) and
    Garden door (LEX-3), in local mode."""
    repo = local_repo_with(world, documents(), registries=REGISTRIES, adopt=("docs/dec",), name=name)
    retired = world.tessr(repo, "retire", "--now", "DEC-5", "--by", "DEC-6", "--reason", "replaced")
    assert retired.code == 0, retired.out + retired.err
    return repo


def hinted(world, repo: Path, text: str) -> dict:
    """`tessr system hint - --json` with `text` on standard input: a 32 KiB prompt is longer than a Windows command line."""
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=text.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {text!r}: exit {result.code}\n{result.out}{result.err}"
    return result.json()


def named(world, repo: Path, text: str) -> list[tuple[str, str, str | None]]:
    return [(item["address"], item["class"], item["why"]) for item in hinted(world, repo, text)["items"]]


def suggested(world, repo: Path, argument: str) -> list[str]:
    """The addresses "did you mean" offers for `tessr brief <argument>` (AC-293)."""
    result = world.tessr(repo, "brief", argument, "--json")
    assert result.code == 1, f"tessr brief {argument}: exit {result.code}, expected a refusal\n{result.out}"
    return [item["address"] for item in result.error().get("suggestions", [])]


def test_addresses_inside_code_too_and_a_retired_one_names_its_successor(world):
    # refs: AC-201
    repo = hint_repo(world)
    assert named(world, repo, "compare DEC-2 with `DEC-1` and DEC-1.release-cadence-plan") == [
        ("DEC-2", "address", None), ("DEC-1", "address", None), ("DEC-1.release-cadence-plan", "address", None)]
    [retired] = hinted(world, repo, "what did DEC-5 say?")["items"]
    assert (retired["address"], retired["title"], retired["why"]) == (
        "DEC-5", "Old title", 'retired; superseded by DEC-6 "New title"'), retired
    assert retired["superseded_by"] == [{"address": "DEC-6", "title": "New title", "state": "bound"}], retired


def test_a_declared_name_in_any_case_and_spacing(world):
    # refs: AC-201
    repo = hint_repo(world)
    assert named(world, repo, "the CLONE sits by the garden   DOOR") == [
        ("LEX-3", "name", 'name "garden DOOR"'), ("LEX-1", "name", 'name "CLONE"')]
    assert named(world, repo, "a Garden-door") == [("LEX-3", "name", 'name "Garden-door"')]


def test_a_title_by_a_run_of_half_its_tokens(world):
    # refs: AC-201
    repo = hint_repo(world)
    assert named(world, repo, "how is the Engine-per-clone started?") == [
        ("LEX-1", "name", 'name "clone"'), ("DEC-1", "title", 'title words "Engine-per-clone"')]
    assert named(world, repo, "the engine per day") == [], "a run of 2 of 5 tokens named DEC-1"
    assert named(world, repo, "one shared title for all") == [], "a title two entries share named one"
    assert named(world, repo, "our release cadence plan") == [], "a section's title named a node"
    assert named(world, repo, "a cache channel, then") == [
        ("DEC-12", "title", 'title words "cache channel"'), ("DEC-8", "title", 'title words "cache channel"'),
        ("DEC-9", "title", 'title words "cache channel"')], "ties are not by address bytes"


SECTION_TITLES = {1: "Hint design", 2: "Cadence", 3: "Checklist", 4: "Publish", 5: "Export a view",
                  6: "Archive the old meeting notes each quarter", 7: "Meeting notes", 8: "Key rotation vault",
                  9: "Leftovers", 10: "Margins", 11: "Corners"}
"""The last three hold no word of another title, so each word of a title but `a` is in less than half of the documents."""
SECTION_SECTIONS = {1: ["1. The hint", "2. Cost of the hint"], 2: ["1. Ship the release notes", "2. Decision"],
                    3: ["1. Ship the release notes"],
                    4: ["1. Sign the file", "2. Export without a key", "3. Vault key rotation"]}
SECTION_USED = {1: "view the old meeting notes each quarter", 2: "view the old meeting notes each quarter",
                3: "view a export the old notes each quarter", 7: "view export a the old each quarter"}
"""Words other bodies hold, so `Export a view`'s anchor is `export`, which a prompt on exporting holds, and `Archive
the old meeting notes each quarter`'s is `archive`, inside the run `archive the old meeting notes`."""


SECTION_REGISTRIES = REGISTRIES + """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""The fixture's configuration, its decisions' headings labelled by number, so `## 2. Export without a key` is
`DEC-4.2`."""


def section_documents() -> dict[str, str]:
    files = {}
    for number, title in SECTION_TITLES.items():
        body = "".join(f"## {section}\n\n{TEXT}.\n\n" for section in SECTION_SECTIONS.get(number, []))
        used = f"Also {SECTION_USED[number]}.\n\n" if number in SECTION_USED else ""
        files[f"docs/dec/DEC-{number}.md"] = f"# DEC-{number} — {title}\n\n{TEXT}.\n\n{used}{body}"
    files["docs/lexicon.md"] = "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Garden door | a door. |\n"
    return files


def section_repo(world) -> Path:
    """AC-201's section clauses: sections `DEC-4.2` titled `Export without a key` and `DEC-4.3` titled `Vault key
    rotation` in `DEC-4` titled `Publish`, an Entry `DEC-5` titled `Export a view`, `DEC-8` titled `Key rotation vault`
    retired by `DEC-4`, `DEC-6` titled `Archive the old meeting notes each quarter` and `DEC-7` titled `Meeting notes`,
    a section titled `The hint` (2 tokens), and a section title of 4 tokens two entries share, `Ship the release
    notes`, in local mode."""
    repo = local_repo_with(world, section_documents(), registries=SECTION_REGISTRIES, adopt=("docs/dec",),
                           name="sections")
    retired = world.tessr(repo, "retire", "--now", "DEC-8", "--by", "DEC-4", "--reason", "taken over")
    assert retired.code == 0, retired.out + retired.err
    return repo


def test_a_section_whose_title_the_prompt_holds_close_together_is_named_and_a_title_of_one_rare_word_is_not(world):
    # refs: AC-201
    """AC-201: `Can the team export a bundle without a key?` names the section `DEC-4.2`, its `entry`
    `DEC-4`, titled by its own title, and not `DEC-5`, of whose title it holds one word that is not common; `export a key` names no
    section; every token of `The hint`, 2 tokens, or of a section title two entries share names no section."""
    repo = section_repo(world)
    items = hinted(world, repo, "Can the team export a bundle without a key?")["items"]
    found = [(item["address"], item["entry"], item["class"], item["title"], item["why"]) for item in items]
    assert found == [
        ("DEC-4.2", "DEC-4", "title", "Export without a key", 'section title "Export without a key"')], found
    assert not any(address.startswith("DEC-4.") for address, *_ in named(world, repo, "export a key")), \
        "a prompt that leaves a token of the section's title out named it"
    assert named(world, repo, "what does the hint cost?") == [], "a section title of 2 tokens named its section"
    assert named(world, repo, "how do we ship the release notes?") == [], \
        "a section title two entries share named a section"


def test_a_section_title_matches_each_token_as_written_or_plural_in_any_order(world):
    # refs: AC-201
    """ADR-22.2 class 3: a section's title of at least 3 tokens matches when the prompt holds every one of its tokens,
    each as written or plural, in any order."""
    repo = section_repo(world)
    found = named(world, repo, "keys, without exports? a question")
    assert ("DEC-4.2", "title", 'section title "Export without a key"') in found, found


def test_adr22_2_a_title_the_prompt_holds_whole_comes_before_a_longer_run_of_a_longer_title(world):
    # refs: AC-201
    """AC-201: `when do we archive the old meeting notes?` names `DEC-7` `Meeting notes`, held whole, before `DEC-6`
    `Archive the old meeting notes each quarter`, of which the prompt holds a run of 5 tokens that holds its anchor
    and leaves `each quarter` out: the whole title comes first though its Address is the later."""
    repo = section_repo(world)
    assert named(world, repo, "when do we archive the old meeting notes?") == [
        ("DEC-7", "title", 'title words "meeting notes"'),
        ("DEC-6", "title", 'title words "archive the old meeting notes"')]


def test_a_retired_entry_s_title_neither_matches_nor_keeps_a_section_s_title_from_matching(world):
    # refs: AC-201
    """AC-201: `vault key rotation?` names `DEC-4.3` `Vault key rotation`, and never `DEC-8` `Key rotation vault`,
    retired, whose title has the same tokens."""
    repo = section_repo(world)
    found = named(world, repo, "vault key rotation?")
    assert ("DEC-4.3", "title", 'section title "Vault key rotation"') in found, found
    assert not any(address == "DEC-8" for address, _, _ in found), found


def test_adr22_2_the_title_table_indexes_a_section_by_its_least_used_token_and_its_plurals():
    """ADR-22.2: each section's title is indexed by its token of least use, documents first, then titles, ties by
    bytes, and by that token's plurals, so a prompt reads only the sections whose rarest token it holds."""
    documents = [hinting.Sets(frozenset({"export", "a", "key"}), frozenset()),
                 hinting.Sets(frozenset({"export", "a"}), frozenset()),
                 hinting.Sets(frozenset({"export", "a", "without"}), frozenset())]
    table = hinting.Titles("ascii", [("DEC-1", "Publish")], documents,
                           [("DEC-1.2", "Export without a key"), ("DEC-1.3", "The hint")])
    assert [address for address, _, _ in table.sections] == ["DEC-1.2"], table.sections
    assert table.by_least == {"key": [0], "keys": [0]}, table.by_least


def test_ac202_the_note_and_the_notice_label_a_section_by_its_own_title(world):
    """AC-202: an item of a section, by its title or by its Address, is labelled with the section's own title."""
    repo = section_repo(world)
    note = hook_answer(world, repo, "Can the team export a bundle without a key?")
    context = note["hookSpecificOutput"]["additionalContext"]
    assert '- DEC-4.2 "Export without a key" (section title "Export without a key")' in context.splitlines(), context
    notice = hook_notice(world, repo, "see DEC-4.2")
    assert 'DEC-4.2 "Export without a key"' in notice, notice


def test_near_on_address_shapes_and_quoted_spans_only(world):
    # refs: AC-201
    repo = hint_repo(world)
    found = named(world, repo, "is DEC-21 right?")
    expected = suggested(world, repo, "DEC-21")
    assert [address for address, _, _ in found] == expected and expected, (found, expected)
    assert {(kind, why) for _, kind, why in found} == {("near", 'did you mean, for "DEC-21"')}, found
    assert named(world, repo, 'is "DEC-21" right?') == found, "an address in quotes is read as one"
    assert named(world, repo, "about dec-2") == [("DEC-2", "near", 'did you mean, for "dec-2"')]
    assert [item[0] for item in named(world, repo, "see `ledgr` here")] == suggested(world, repo, "ledgr") == ["LEX-2"]
    assert [item[0] for item in named(world, repo, 'see "ledgr" here')] == ["LEX-2"]
    # AC-551 amends this criterion's prose clause: a prose word is a near item only with 6 code points or more,
    # one edit from a name of 6 or more with its first code point. "ledgr" and "close" have 5, and `clone` has 5.
    assert named(world, repo, "the ledgr is late") == []
    assert named(world, repo, "please close the door") == []


def test_ac551_a_misspelling_inside_a_name_of_two_words(world):
    """AC-551 on a name of two tokens, `Garden door` (LEX-3), whose first token has 6 code points: one misspelt token, the other as written or
    plural, is offered with the name's words in the prompt as its span; the other token missing, or two tokens
    misspelt, offers nothing; a word inside a match of the name class is no misspelling."""
    repo = hint_repo(world)
    assert named(world, repo, "the gardne door") == [("LEX-3", "near", 'did you mean, for "gardne door"')]
    assert named(world, repo, "the gardne doors") == [("LEX-3", "near", 'did you mean, for "gardne doors"')]
    assert named(world, repo, "the gardne window") == []
    assert named(world, repo, "gardne") == [], "a name's other token missing at the prompt's end"
    assert named(world, repo, "the gardne dorr") == []
    assert named(world, repo, "see garden door/notes") == [], \
        "a name N4 refuses inside a path is no misspelling: its words are written as the name writes them"
    assert named(world, repo, "the garden door and the ledgre") == [
        ("LEX-3", "name", 'name "garden door"'), ("LEX-2", "near", 'did you mean, for "ledgre"')]


def test_one_item_per_address_in_class_order(world):
    # refs: AC-201
    repo = hint_repo(world)
    found = named(world, repo, 'the clone of "ledgr" and LEX-1, then DEC-22 and one ledger per registry')
    assert found == [("LEX-1", "address", None), ("LEX-2", "name", 'name "ledger"'),
                     ("DEC-2", "title", 'title words "one ledger per registry"'),
                     ("DEC-12", "near", 'did you mean, for "DEC-22"')], found


EIGHT = "DEC-7 DEC-1 DEC-2 DEC-6 DEC-8 DEC-9 DEC-10 DEC-11"
GOLDEN = (HEADER + "\n"
          '- DEC-7 "Archive every rotated segment of the write-ahead journal before the compactor reclaims its space…"\n'
          '- DEC-1 "Engine per clone thin doors"\n'
          '- DEC-2 "One ledger per registry"\n'
          '- DEC-6 "New title"\n'
          '- DEC-8 "Cache channel export"\n'
          "(+3 not shown)")
FIVE = 'tessr: 5 relevant: DEC-7 "Archive every rotated segment of…"; DEC-6 "New title" (+3 more)'
"""The notice of `EIGHT`, 91 bytes: it counts the 5 matches of the note, `(+3 not shown)` standing in the note only,
and shows DEC-7 and DEC-6, tried in the note's order: DEC-1 would take it to 109 bytes, DEC-2 to 105 and DEC-8 to
121."""
SIX = EIGHT.rsplit(" ", 2)[0]
"""Six addresses: the note shows the same 5 as for `EIGHT`, `(+1 not shown)`, and the notice is `FIVE`, its count of
the matches it leaves out never the note's."""


def test_ac202_the_hook_prints_the_note_within_its_bounds(world):
    repo = hint_repo(world)
    printed = hook_answer(world, repo, f"look at {EIGHT}")
    assert sorted(printed) == ["hookSpecificOutput", "systemMessage"], printed
    context = printed["hookSpecificOutput"]["additionalContext"]
    assert context == GOLDEN, f"the note:\n{context}\nexpected:\n{GOLDEN}"
    assert len(context.encode("utf-8")) <= notes.MAX_BYTES, len(context.encode("utf-8"))
    assert printed["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit", printed
    assert printed["systemMessage"] == FIVE, printed
    assert len(FIVE.encode("utf-8")) == 91, FIVE
    six = hook_answer(world, repo, f"look at {SIX}")
    assert six["hookSpecificOutput"]["additionalContext"] == GOLDEN.replace("(+3 not shown)", "(+1 not shown)"), six
    assert six["systemMessage"] == FIVE, six
    assert TEXT not in json.dumps(printed) and MEANING not in json.dumps(printed), "the hint printed a node's text"
    [seventh] = [item for item in hinted(world, repo, EIGHT)["items"] if item["address"] == "DEC-7"]
    assert seventh["cut"] is True and len(seventh["title"].encode("utf-8")) <= notes.TITLE_BYTES + len("…".encode()), \
        seventh
    assert hook_printed(world, repo, "nothing declared here") == "", "the hook printed for a prompt naming nothing"
    assert world.tessr(repo, "system", "hint", "nothing declared here").out == "", "the human form printed a no-match line"


def hook_notice(world, repo: Path, prompt: str) -> str:
    return hook_answer(world, repo, prompt)["systemMessage"]


def test_ac202_the_notice_names_near_misses_apart(world):
    repo = hint_repo(world)
    near = suggested(world, repo, "DEC-21")
    assert near, "the fixture offers no suggestion for DEC-21"
    alone = hook_notice(world, repo, "is DEC-21 right?")
    expected = f'tessr: did you mean {", ".join(near)} (for "DEC-21")'
    assert alone == expected, f"near misses alone:\nactual:   {alone!r}\nexpected: {expected!r}"
    mixed = hook_notice(world, repo, 'the clone of "ledgr" and LEX-1, then DEC-22 and one ledger per registry')
    expected = 'tessr: 3 relevant: "clone"; "ledger" (+1 more); did you mean DEC-12 (for "DEC-22")'
    assert len(expected.encode("utf-8")) == 82, expected
    assert mixed == expected, f"exact matches and near misses:\nactual:   {mixed!r}\nexpected: {expected!r}"
    spans = hook_notice(world, repo, 'is DEC-21 like "ledgr"?')
    expected = f'tessr: did you mean {", ".join(near)} (for "DEC-21"), "Ledger" (for "ledgr")'
    assert spans == expected, f"near misses of two spans:\nactual:   {spans!r}\nexpected: {expected!r}"
    exact = hook_notice(world, repo, f"look at {EIGHT}")
    assert exact == FIVE, exact


def test_ac202_the_notice_stays_within_the_note_bound():
    """Near-miss groups of 64-byte spans take the notice past 96 bytes: they are never cut nor left out, and the notice
    still holds no more than the note; a match beside them is counted and never shown, since a notice longer than 96
    bytes shows no match."""
    near = [{"address": f"DEC-{number}", "title": "t" * 96, "class": "near", "span": f"{number:02d}" + "s" * 62,
             "why": f'did you mean, for "{number:02d}{"s" * 62}"'} for number in range(1, 9)]
    match = {"address": "DEC-20", "title": "Short", "class": "address", "span": "DEC-20", "why": None}
    for items, head in ((near, "tessr: did you mean "), ([match, *near], "tessr: 1 relevant; did you mean ")):
        shown, left = notes.fitted(items)
        line = notes.notice(shown)
        assert "\n" not in line and len(line.encode("utf-8")) <= len(notes.note(shown, left).encode("utf-8")) <= \
            notes.MAX_BYTES, (len(line.encode("utf-8")), line)
        groups = [item for item in shown if item["class"] == "near"]
        assert len(groups) >= 2 and line.startswith(head + 'DEC-1 (for "01s'), line
        assert line.count("(for ") == len(groups) and all(f'(for "{item["span"]}")' in line for item in groups), line
    assert "DEC-20" not in line and len(line.encode("utf-8")) > notes.NOTICE_BYTES, line


def test_ac202_the_byte_bound_leaves_items_out():
    items = [{"address": f"DEC-{number}", "title": "t" * 96, "why": f'title words "{"w" * 60}"'}
             for number in range(1, 9)]
    shown, left = notes.fitted(items)
    text = notes.note(shown, left)
    assert len(text.encode("utf-8")) <= notes.MAX_BYTES < len(notes.note(items[:len(shown) + 1], left - 1).encode())
    assert left == len(items) - len(shown) and text.endswith(f"(+{left} not shown)"), text
    assert notes.cut_title("é" * 60) == ("é" * 48 + "…", True)


# -- AC-548: a brief is where to read, not what to answer (ADR-22.2) ---------------------------------------

WHERE_TO_READ = ("tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address "
                 "or name> shows where each is written; read those lines before you answer.")
"""The hint's header, byte for byte as AC-548 fixes it: 174 bytes."""


def test_ac548_the_hint_header_says_a_brief_is_where_to_read(world):
    """AC-548: the note's header is `WHERE_TO_READ`, 174 bytes, through the hook and the command line; the
    note of AC-202's prompt changes in that line alone (its other lines are `GOLDEN`'s), and its notice not at all."""
    assert HEADER == WHERE_TO_READ and len(WHERE_TO_READ.encode("utf-8")) == 174, HEADER
    repo = hint_repo(world)
    printed = hook_answer(world, repo, f"look at {EIGHT}")
    note = printed["hookSpecificOutput"]["additionalContext"].split("\n")
    assert note[0] == WHERE_TO_READ and note[1:] == GOLDEN.split("\n")[1:], "\n".join(note)
    assert printed["systemMessage"] == FIVE, printed["systemMessage"]
    assert world.tessr(repo, "system", "hint", f"look at {EIGHT}").out.split("\n")[0] == WHERE_TO_READ


LONG_NAMES = {alias: f"{alias.capitalize()} αρχείο κάθε τμήματος του ημερολογίου πριν τη συμπίεση"
              for alias in ("alpha", "bravo", "charlie", "delta", "echo")}
"""Five Global entries, each named with more than 96 bytes of UTF-8 within a name's 64 code points, and matched by an
alias of at most 32 bytes."""


def test_ac548_five_items_titled_over_96_bytes_still_fit_the_note(world):
    """AC-548, the note still fits: a prompt naming five entries, each titled with more than 96 bytes and
    matched by a name of at most 32 bytes, prints a note of at most 1 024 bytes of UTF-8 that shows all five items,
    with no `(+<k> not shown)` line."""
    assert all(len(name.encode("utf-8")) > notes.TITLE_BYTES for name in LONG_NAMES.values())
    assert all(len(alias.encode("utf-8")) <= 32 for alias in LONG_NAMES)
    registries = REGISTRIES.replace('column = "Term"\n', 'column = "Term"\naliases = "Aliases"\n')
    rows = "".join(f"| {name} | {alias} | A long name. |\n" for alias, name in LONG_NAMES.items())
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n",
                                   "docs/lexicon.md": f"# Lexicon\n\n| Term | Aliases | Meaning |\n|---|---|---|\n{rows}"},
                           registries=registries, adopt=("docs/dec",), name="long-names")
    printed = hook_answer(world, repo, "compare " + " and ".join(LONG_NAMES))
    note = printed["hookSpecificOutput"]["additionalContext"]
    lines = note.split("\n")
    assert len(note.encode("utf-8")) <= notes.MAX_BYTES and lines[0] == WHERE_TO_READ, (len(note.encode()), note)
    assert len(lines) == 6 and not any("not shown" in line for line in lines), note
    assert all(line.startswith(f'- "{alias.capitalize()} αρχείο') and line.endswith(f'(name "{alias}")')
               for line, alias in zip(lines[1:], LONG_NAMES)), note


def test_ac204_byte_identical_in_two_clones_and_after_an_index_rebuild(world):
    first = hint_repo(world, "first")
    second = hint_repo(world, "elsewhere/deeper/second")
    prompts = ["DEC-5 and the CLONE", f"look at {EIGHT}", 'is DEC-21 like "ledgr"?', "a cache channel"]
    for prompt in prompts:
        one, two = hook_printed(world, first, prompt), hook_printed(world, second, prompt)
        assert one and one == two, f"{prompt!r} differs between two clones:\n{one}\n{two}"
        assert world.tessr(second, "system", "index", "rebuild").code == 0
        assert hook_printed(world, second, prompt) == one, f"{prompt!r} changed after an index rebuild"


WORDY = "Nothing here names a thing, whatever its length may be. "
"""Prose that names nothing in the fixture, for a prompt of any length."""


@pytest.mark.parametrize("filler", [WORDY, "x ", "é "], ids=["prose", "letters", "two-byte letters"])
def test_a_prompt_is_judged_whole_whatever_its_length(world, filler):
    # refs: AC-204
    """400 000 bytes whose only Address ends them: `--json` answers it, and so does the hook with no deadline."""
    repo, end = hint_repo(world), "\nDEC-2"
    size = 400_000 - len(end)
    head = filler * (size // len(filler.encode("utf-8")))
    prompt = head + "x" * (size - len(head.encode("utf-8"))) + end
    assert len(prompt.encode("utf-8")) == 400_000
    assert named(world, repo, prompt) == [("DEC-2", "address", None)]
    assert "\n- DEC-2 " in hook_answer(world, repo, prompt)["hookSpecificOutput"]["additionalContext"]


def test_the_hook_never_answers_a_long_prompt_that_ends_with_an_address_with_nothing(world):
    # refs: AC-204
    """The hook keeps its own deadline: it prints the Address, or the line that says no answer came by it."""
    repo, end = hint_repo(world), "\nDEC-2"
    prompt = (WORDY * 8_000)[:400_000 - len(end)] + end
    said = note_of(printed(world, repo, prompt, env={}))
    assert "\n- DEC-2 " in said or "no hint for this prompt" in said, said


def test_the_title_table_follows_the_tree(world):
    """The engine keeps a title table per judged tree (ADR-22): a retitled entry is matched by its new title at
    once."""
    repo = hint_repo(world)
    assert named(world, repo, "the quota mirror") == []
    path = repo / "docs/dec/DEC-11.md"
    write_lf(path, path.read_text("utf-8").replace("Number 11", "Quota mirror cursor"))
    assert named(world, repo, "the quota mirror") == [("DEC-11", "title", 'title words "quota mirror"')]


def test_words_are_the_slug_tokens_with_their_spans():
    for policy in ("ascii", "unicode"):
        for text in ("Engine-per-clone, thin doors!", "Ærø ﬁle ½ é́x  _a_b", "ŞEHİR 42 1-2", "áb c"):
            found = words(text, policy)
            assert "-".join(token for token, _, _ in found) == slug(text, policy), (policy, text, found)
            assert all(0 <= start < end <= len(text) for _, start, end in found), found
    assert [(text[start:end]) for text in ["see Engine-per-clone now"] for _, start, end in words(text)] == [
        "see", "Engine", "per", "clone", "now"]


def test_an_address_removed_from_a_temporary_registry_is_named_unresolved_and_its_removing_commit_is_never_read(
        world, monkeypatch):
    """The hint names a removed entry unresolved (ADR-22.2, AC-380) by what its Ledger row records, and never walks
    history for the commit that removed it: the walk is `brief.removing_commit`, the one way a graph reads that commit,
    here made to count its calls. Sent in process to a `Service` over AC-223's fixture (`support.refused`), where
    `ITEM-2` is removed and `ITEM-1` bound."""
    asked = []
    walk = brief.removing_commit
    monkeypatch.setattr(brief, "removing_commit", lambda *args: asked.append(args[2].number) or walk(*args))
    answer = Service(refused_repo(world)).hint("Is ITEM-2 gone, and ITEM-1?", "worktree")
    assert [(item["address"], item["class"], item["why"]) for item in answer["items"]] == [
        ("ITEM-1", "address", None), ("ITEM-2", "unresolved", "removed")], answer
    assert asked == [], "the hint asked for the commit that removed ITEM-2"
