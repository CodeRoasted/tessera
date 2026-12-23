"""Did you mean on resolution refusals (ADR-10.2): AC-156, AC-157, AC-159 and AC-293 (near names of the
global registry), and the prefix refusal of the same table. A suggestion names an address and its title, never its text, and is never resolved: the exit stays 1."""

from __future__ import annotations

import itertools
import json
import os
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from support.appending import APPEND
from support.mcp import Mcp, declare_mcp
from support.world import command_shim, local_repo_with, windows_environment, write_lf
from tessr.citations import suggestions as suggesting
from tessr.foundation.spelling import distance, one_apart

REGISTRIES = """\
schema = 15

[project]
name = "suggestions"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[global]
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
TITLES = {3: "Three sections", 4: "Ledger refs", 5: "Seven sections"}
SECTIONS = {3: ["Context", "Decision", "Why"], 5: ["One", "Two", "Three", "Four", "Five", "Six", "Seven"]}
THREE_TERMS = ["Ledger", "Floor", "Door"]
TEN_TERMS = ["Ledger", "Floor", "Engine", "Allocator", "Registry", "Citation", "Counter", "Anchor", "Section", "Door"]
ALIASES = {"Door": "Doors"}
"""AC-293's alias: `Door` (`NAME-3` of `THREE_TERMS`) also declares `Doors`."""
MEANING = "a meaning no suggestion may print"


def documents(terms: list[str], aliases: dict[str, str] | None = None) -> dict[str, str]:
    """DEC-1 to DEC-19, and the declaring file `docs/names.md` declaring each of `terms` in its order, with `aliases`."""
    files = {}
    for number in range(1, 20):
        title = TITLES.get(number, f"Number {number}")
        body = "".join(f"## {section}\n\nThe {section.lower()} text of DEC-{number}.\n\n"
                       for section in SECTIONS.get(number, []))
        files[f"docs/dec/DEC-{number}.md"] = f"# DEC-{number} — {title}\n\nThe body of decision {number}.\n\n{body}"
    rows = "".join(f"| {term} | {(aliases or {}).get(term, '')} | {MEANING} ({term.lower()}). |\n" for term in terms)
    files["docs/names.md"] = f"# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n{rows}"
    return files


def suggestion_repo(world, terms: list[str] = THREE_TERMS, name: str = "repo") -> Path:
    """DEC-1 to DEC-19 bound (DEC-3's top-level sections context, decision and why; DEC-4 titled "Ledger refs";
    DEC-5 with seven sections) and the global registry `global` declaring `terms` (`NAME-1` the first; with
    `THREE_TERMS`, `Door` also `Doors`), every name bound by the global ledger's creation, in local mode."""
    repo = local_repo_with(world, documents(terms, ALIASES if terms == THREE_TERMS else None), registries=REGISTRIES,
                           adopt=("docs/dec",), name=name)
    return repo


def refused(world, repo: Path, *argv: str):
    result = world.tessr(repo, *argv)
    assert result.code == 1, f"tessr {' '.join(argv)}: exit {result.code}, expected 1\n{result.out}{result.err}"
    return result


def offered(world, repo: Path, *argv: str) -> list[dict]:
    """The refusal's `--json` suggestions, [] when the diagnostic carries no `suggestions` key."""
    result = refused(world, repo, *argv, "--json")
    error = result.error()
    return error.get("suggestions", [])


UNDER = " " * 16
"""The indent of the line under a `did you mean:` item, the width of `  did you mean: ` (ADR-26.2.24.8)."""


def did_you_mean(err: str) -> list[str]:
    """Each `did you mean:` line of `err` and the line under it that says what its command names."""
    return [line for line in err.split("\n") if line.startswith(("  did you mean: ", UNDER))]


def test_ac156_an_unknown_number(world):
    repo = suggestion_repo(world)
    expected = [{"argument": "DEC-21", "address": f"DEC-{number}", "title": f"Number {number}", "why": "distance 1"}
                for number in (12, 11, 2, 1)]
    for verb in ("brief", "resolve"):
        result = refused(world, repo, verb, "DEC-21")
        lines = result.err.rstrip("\n").split("\n")
        assert lines[0].startswith("tessr: error[E-RESOLVE-UNKNOWN]: DEC-21: "), result.err
        meant = [line for number in (12, 11, 2, 1)
                 for line in (f"  did you mean: tessr {verb} DEC-{number}", f'{UNDER}"Number {number}"')]
        assert lines[1:9] == meant, f"tessr {verb} DEC-21:\n{result.err}"
        assert lines[9].startswith("  next: ") and len(lines) == 10, result.err
        assert offered(world, repo, verb, "DEC-21") == expected, f"tessr {verb} DEC-21 --json"
        far = refused(world, repo, verb, "DEC-12345")
        assert did_you_mean(far.err) == [], f"tessr {verb} DEC-12345 has no candidate:\n{far.err}"
        assert "suggestions" not in refused(world, repo, verb, "DEC-12345", "--json").error()
        without = [line for line in lines if line not in did_you_mean(result.err)]
        assert without == far.err.replace("DEC-12345", "DEC-21").rstrip("\n").split("\n"), \
            f"tessr {verb} DEC-21's other lines are not those of the refusal without suggestions:\n{result.err}"
        unsuggested = refused(world, repo, verb, "DEC-12345", "--json").json()
        suggested = refused(world, repo, verb, "DEC-21", "--json").json()
        del suggested["error"]["suggestions"]
        assert json.dumps(suggested).replace("DEC-21", "DEC-12345") == json.dumps(unsuggested), (suggested, unsuggested)


def test_ac156_an_edit_that_leaves_a_leading_zero_names_no_number(world):
    # refs: AC-156
    """The `1` of `105` deleted leaves `05`, which writes no number: DEC-5, two edits away, is never offered, and
    DEC-15 and DEC-10, one edit away, are, the nearest first."""
    repo = suggestion_repo(world)
    found = [item["address"] for item in offered(world, repo, "resolve", "DEC-105")]
    assert found == ["DEC-15", "DEC-10"], found


def test_ac156_a_retired_number_is_labelled(world):
    repo = suggestion_repo(world)
    assert world.tessr(repo, "retire", "--now", "DEC-11", "--force", "--reason", "withdrawn").code == 0
    found = offered(world, repo, "brief", "DEC-21")
    assert [(item["address"], item["why"]) for item in found] == [
        ("DEC-12", "distance 1"), ("DEC-11", "distance 1; retired"), ("DEC-2", "distance 1"),
        ("DEC-1", "distance 1")], found
    assert f'  did you mean: tessr brief DEC-11\n{UNDER}"Number 11" (retired)\n' in refused(world, repo, "brief", "DEC-21").err


def test_ac156_a_global_number_no_row_declares_is_never_suggested(world):
    """NAME-4 allocated, its row then dropped: pending, neither bound nor retired, so of NAME-14's two numbers one
    edit away only NAME-1 is suggested."""
    repo = suggestion_repo(world)
    minted = world.tessr(repo, "mint", "global", "Gate")
    assert minted.code == 0 and minted.out.startswith("NAME-4\tdocs/names.md\n"), minted.out + minted.err
    write_lf(repo / "docs/names.md", documents(THREE_TERMS, ALIASES)["docs/names.md"])
    world.commit_all(repo, "the row of NAME-4 dropped")
    assert refused(world, repo, "brief", "NAME-4").err.startswith("tessr: error[E-RESOLVE-PENDING]: NAME-4: ")
    found = offered(world, repo, "resolve", "NAME-14")
    assert [(item["address"], item["why"]) for item in found] == [("NAME-1", "distance 1")], found


def test_ac156_a_global_number_is_offered_with_the_name_its_row_declares(world):
    # refs: AC-156
    """`NAME-13` is one edit from `NAME-3` and `NAME-1`, the nearest first: each is offered with its title, the
    primary name its row declares."""
    repo = suggestion_repo(world)
    found = [(item["address"], item["title"]) for item in offered(world, repo, "resolve", "NAME-13")]
    assert found == [("NAME-3", "Door"), ("NAME-1", "Ledger")], found


def test_ac39_each_suggestion_is_printed_on_its_own_line(world):
    """AC-39 as amended (ADR-26.2.24.8): `brief` and `resolve` of DEC-23, refused with three address suggestions,
    each print three `  did you mean:` lines before `next:`, nearest first, each one command and nothing after it, its
    title on the line under it; no line holds two suggested commands; the `--json` suggestions list is the one the text renders, in its order; the MCP
    door's error result holds one item a line, each written as its tool call."""
    repo = suggestion_repo(world)
    for verb in ("brief", "resolve"):
        result = refused(world, repo, verb, "DEC-23")
        suggestions = offered(world, repo, verb, "DEC-23")
        assert len(suggestions) == 3, f"the premise: three suggestions for DEC-23, found {suggestions}"
        lines = result.err.rstrip("\n").split("\n")
        expected = [line for item in suggestions
                    for line in (f'  did you mean: tessr {verb} {item["address"]}', f'{UNDER}"{item["title"]}"')]
        assert lines[1:7] == expected, \
            f"actual:   {lines[1:7]!r}\nexpected: {expected!r}\n{result.err}"
        assert lines[7].startswith("  next: ") and len(lines) == 8, result.err
        assert [line for line in lines if line.count(f"tessr {verb} ") > 1] == [], result.err
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    result = session.tool("resolve", {"address": "DEC-23"})
    text = result["content"][0]["text"]
    meant = did_you_mean(text)
    expected = [line for item in suggestions
                for line in (f'  did you mean: resolve {item["address"]}', f'{UNDER}"{item["title"]}"')]
    assert (result.get("isError"), meant) == (True, expected), \
        f"the MCP door writes one item a line, as its tool call:\nactual:   {meant!r}\nexpected: {expected!r}\n{text}"
    assert session.close() == 0


def test_ac157_an_unknown_section(world):
    repo = suggestion_repo(world)
    result = refused(world, repo, "brief", "DEC-3.decsion")
    assert result.err.startswith("tessr: error[E-RESOLVE-SECTION]: DEC-3.decsion: "), result.err
    assert did_you_mean(result.err) == ["  did you mean: tessr brief DEC-3.decision", f'{UNDER}"Decision"'], result.err
    assert [(item["address"], item["title"]) for item in offered(world, repo, "brief", "DEC-3.zzz")] == [
        ("DEC-3.context", "Context"), ("DEC-3.decision", "Decision"), ("DEC-3.why", "Why")]
    seven = offered(world, repo, "resolve", "DEC-5.zzz")
    assert [item["address"] for item in seven] == ["DEC-5.one", "DEC-5.two", "DEC-5.three", "DEC-5.four",
                                                   "DEC-5.five"], seven
    assert all(sorted(item) == ["address", "argument", "title", "why"] for item in seven), seven
    assert "text of DEC-3" not in result.err + result.out, "a suggestion printed a section's text"
    assert "expected an address of DEC-3 (4 addressable nodes in docs/dec/DEC-3.md)" in result.err, (
        f"three sections and the Entry's own Address make 4 addressable nodes:\n{result.err}")
    alone = refused(world, repo, "brief", "DEC-1.zzz")
    assert "expected an address of DEC-1 (1 addressable node in docs/dec/DEC-1.md)" in alone.err, (
        f"an Entry with no section has its own Address, 1 addressable node:\n{alone.err}")


LABELLED_TITLES = {1: "Keep the index", 2: "Keep the order", 10: "Keep the tens", 24: "Keep the spelling"}
"""AC-157's labelled Entry: the title of each heading `## DEC-6.D<k> — <title>`, `Keep rule <k>` for the others."""


def labelled_repo(world) -> Path:
    """AC-157's Entry, in the prefix `DEC`, which this repository's own citation scope does not declare: an Entry
    `DEC-6` of the default form whose headings are `## DEC-6.D1 — Keep the index` up to `## DEC-6.D24 — Keep the
    spelling`, and a second `## DEC-6.D24 — Keep the spelling`."""
    registries = REGISTRIES.split("\n[global]\n", 1)[0]
    headings = [f"## DEC-6.D{k} — {LABELLED_TITLES.get(k, f'Keep rule {k}')}\n\nText {k}.\n" for k in range(1, 25)]
    document = "# DEC-6 — Labelled\n\n" + "\n".join(headings) + "\n## DEC-6.D24 — Keep the spelling\n\nAgain.\n"
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Number {n}\n" for n in range(1, 6)}
    return local_repo_with(world, {**files, "docs/dec/DEC-6.md": document}, registries, name="labelled",
                           adopt=("docs/dec",))


def test_ac157_a_label_reads_as_a_label(world):
    repo = labelled_repo(world)
    items = offered(world, repo, "resolve", "DEC-6.D1")
    assert items and items[0]["address"] == "DEC-6.dec-6-d1-keep-the-index", json.dumps(items, indent=2)
    assert not [item for item in items if item["address"].rsplit(".", 1)[1].isdigit()], json.dumps(items, indent=2)
    assert len(items) <= 5, items
    tens = offered(world, repo, "resolve", "DEC-6.D10")
    assert tens[0]["address"] == "DEC-6.dec-6-d10-keep-the-tens", json.dumps(tens, indent=2)
    error = refused(world, repo, "resolve", "DEC-6.D1", "--json").error()
    assert (error["code"], error["next"]) == (
        "E-RESOLVE-SECTION", "correct the address, reading the entry first: tessr brief DEC-6"), error


def test_ac157_the_shorter_label_first_then_a_title_then_a_distance(world):
    """Two titles read as labelled `D1`: the shorter slug first, then the node at distance 1 (`DEC-7.d`)."""
    document = "# DEC-7 — Two labels\n\n## DEC-7.D1 — Keep the long title\n\nA.\n\n## DEC-7.D1\n\nB.\n\n## D\n\nC.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-7.md": document}, REGISTRIES.split("\n[global]\n", 1)[0],
                           name="two-labels", adopt=("docs/dec",))
    assert [(item["address"], item["why"]) for item in offered(world, repo, "resolve", "DEC-7.d1")] == [
        ("DEC-7.dec-7-d1", "label"), ("DEC-7.dec-7-d1-keep-the-long-title", "label"), ("DEC-7.d", "distance 1")]


NUMBERED = REGISTRIES.split("\n[global]\n", 1)[0] + (
    '\n[registries.dec.document]\nkind = "markdown"\n\n[[registries.dec.document.labels]]\non = "heading"\n'
    'shape = "number"\nsyntax = "{label} "\nrequired = true\n')
"""A Document form whose headings are labelled by a number: each section's last segment is digits alone."""


def test_ac157_a_lettered_segment_takes_no_segment_of_digits_by_distance(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — Numbered\n\n## 1 Context\n\nA.\n\n## 2 Decision\n\nB.\n"},
                           NUMBERED, name="numbered", adopt=("docs/dec",))
    assert [item["why"] for item in offered(world, repo, "resolve", "DEC-1.a1")] == ["top-level section"] * 2, \
        "a1 is at distance 1 from 1, and is never matched to it"
    assert [(item["address"], item["why"]) for item in offered(world, repo, "resolve", "DEC-1.3")] == [
        ("DEC-1.1", "distance 1"), ("DEC-1.2", "distance 1")], "a segment of digits alone still meets digits by distance"


def test_ac157_a_lettered_segment_is_never_matched_by_distance_to_digits():
    """The rule on its own (ADR-26.2.21): a segment holding a letter takes no node by distance when that node's last
    segment is digits alone, a list position or a duplicate suffix; a label match needs `-` or the end after it."""
    assert suggesting.labelled("adr-6-d1-keep-the-index", "ADR-6", "D1")
    assert suggesting.labelled("adr-006-d1-keep-the-index", "ADR-6", "d1")
    assert suggesting.labelled("adr-6-d1", "ADR-6", "D1")
    assert not suggesting.labelled("adr-6-d10-keep-the-tens", "ADR-6", "D1")
    assert not suggesting.labelled("adr-7-d1-keep-the-index", "ADR-6", "keep")
    assert suggesting.unled("adr-7-d1-keep", "ADR-6") == "adr-7-d1-keep"
    assert suggesting.unled("adr-6-d1-keep", "ADR-6") == "d1-keep"


def test_ac293_a_near_name(world):
    """`tessr brief Ledgerz`: `E-BRIEF-TERM`, `NAME-1` suggested by distance 1, by its name, never its number
    (ADR-23.2.10), its `did you mean:` line before the `next:` line, which is the brief the reader meant and never a
    mint (ADR-26.2.24.7); the `--json` diagnostic carries the suggestion, its `address` kept, and that `next`."""
    repo = suggestion_repo(world)
    result = refused(world, repo, "brief", "Ledgerz")
    lines = result.err.rstrip("\n").split("\n")
    assert lines[0].startswith("tessr: error[E-BRIEF-TERM]: Ledgerz: "), result.err
    assert lines[1:] == ["  did you mean: tessr brief Ledger", "  next: tessr brief Ledger"], \
        f"a refused brief with one suggestion is answered by the brief of it, byte for byte:\n{result.err}"
    error = refused(world, repo, "brief", "Ledgerz", "--json").error()
    assert (error["suggestions"], error["next"]) == (
        [{"argument": "Ledgerz", "address": "NAME-1", "title": "Ledger", "why": "distance 1", "name": "Ledger"}],
        "tessr brief Ledger"), error


def test_ac293_an_entry_once_by_its_nearest_name(world):
    """`Dooors` is 2 from `Door` and 1 from its alias `Doors`: `NAME-3` once, suggested as `Door`, its primary name."""
    repo = suggestion_repo(world)
    assert offered(world, repo, "brief", "Dooors") == [
        {"argument": "Dooors", "address": "NAME-3", "title": "Door", "why": "distance 1", "name": "Door"}]
    assert did_you_mean(refused(world, repo, "brief", "Dooors").err) == ["  did you mean: tessr brief Door"]


def test_a_suggested_name_of_two_words_is_one_operand(world):
    """ADR-26.2.24.8: the item runs its command on its operands as typed, so a name holding a space is written
    between double quotes, as every operand a message suggests is; a name of one word stays bare."""
    repo = suggestion_repo(world, ["Ledger head", "Floor", "Door"], name="two-words")
    assert did_you_mean(refused(world, repo, "brief", "Ledger hed").err) == ['  did you mean: tessr brief "Ledger head"']
    assert did_you_mean(refused(world, repo, "brief", "Flor").err) == ["  did you mean: tessr brief Floor"]


def test_ac293_a_title_then_a_name_by_its_tokens(world):
    repo = suggestion_repo(world)
    both = offered(world, repo, "brief", "ledger-refs")
    assert [(item["address"], item["title"], item["why"]) for item in both] == [
        ("DEC-4", "Ledger refs", "title"), ("NAME-1", "Ledger", "tokens")], both
    several = refused(world, repo, "brief", "ledger-refs")
    assert several.err.endswith("  next: run the did you mean line that names what you meant\n"), several.err


def test_ac293_an_address_in_another_case(world):
    repo = suggestion_repo(world)
    found = offered(world, repo, "brief", "dec-4")
    assert found[:1] == [{"argument": "dec-4", "address": "DEC-4", "title": "Ledger refs", "why": "case"}], found


def test_ac293_no_candidate_lists_the_declared_names_and_no_next_of_a_refused_brief_names_a_mint(world):
    """ADR-26.2.24.7: with no suggestion the `next:` lists the declared names, `tessr status <key>`; and with one,
    with several or with none, no `next:` of `E-BRIEF-TERM` holds `tessr mint`, which would declare a typo as a name,
    for good."""
    repo = suggestion_repo(world)
    for argument in ("Postgresql", "x"):
        nothing = refused(world, repo, "brief", argument)
        assert did_you_mean(nothing.err) == [] and offered(world, repo, "brief", argument) == [], nothing.err
        assert nothing.err.endswith("  next: list the declared names: tessr status global\n"), nothing.err
    for argument in ("Postgresql", "x", "Ledgerz", "ledger-refs", "Floorz", "Dooors"):
        error = refused(world, repo, "brief", argument, "--json").error()
        assert error["code"] == "E-BRIEF-TERM" and "tessr mint" not in error["next"], error


def test_ac293_a_retired_name_is_labelled_as_a_retired_number_is(world):
    repo = suggestion_repo(world)
    retired = world.tessr(repo, "retire", "--now", "NAME-2", "--force", "--reason", "withdrawn")
    assert retired.code == 0, retired.out + retired.err
    found = offered(world, repo, "brief", "Floorz")
    assert [(item["address"], item["why"]) for item in found] == [("NAME-2", "distance 1; retired")], found
    result = refused(world, repo, "brief", "Floorz")
    assert result.err.endswith("  next: tessr brief Floor\n"), result.err
    assert did_you_mean(result.err) == ["  did you mean: tessr brief Floor", f"{UNDER}(retired)"], result.err
    answered = world.tessr(repo, "brief", "Floor", "--json")
    assert (answered.code, answered.json()["node"]["address"], answered.json()["node"]["state"]) == \
        (0, "NAME-2", "retired"), answered.out + answered.err


def test_ac293_no_suggestion_is_resolved(world):
    repo = suggestion_repo(world)
    for argument in ("Ledgerz", "Dooors", "ledger-refs", "dec-4"):
        shown = refused(world, repo, "brief", argument)
        assert shown.code == 1 and shown.out == "" and "== text ==" not in shown.err, shown
        assert MEANING not in shown.err and "body of decision" not in shown.err, \
            f"a suggestion printed a node's text:\n{shown.err}"


def test_ac293_the_prompt_hint_names_the_near_name(world):
    repo = suggestion_repo(world)
    result = world.tessr(repo, "system", "hint", 'what does "Ledgerz" hold?', "--json")
    assert result.code == 0, result.out + result.err
    near = [(item["address"], item["class"], item["why"]) for item in result.json()["items"]]
    assert near == [("NAME-1", "near", 'did you mean, for "Ledgerz"')], near
    note = world.tessr(repo, "system", "hint", 'what does "Ledgerz" hold?')
    assert '- "Ledger" (did you mean, for "Ledgerz")' in note.out.splitlines() and "NAME-" not in note.out, note.out


def test_ac293_an_address_shaped_term_miss(world):
    """`dec-4` is no Address, a term miss; `DXC-4` is an Address in a prefix no Registry declares, refused as such
    (AC-349); each suggests `DEC-4`, as `resolve` does."""
    repo = suggestion_repo(world)
    for argument, why, code in (("dec-4", "case", "E-BRIEF-TERM"), ("DXC-4", "distance 1", "E-RESOLVE-ADDRESS")):
        result = refused(world, repo, "brief", argument)
        assert result.err.startswith(f"tessr: error[{code}]: {argument}: "), result.err
        found = offered(world, repo, "brief", argument)
        assert found[:1] == [{"argument": argument, "address": "DEC-4", "title": "Ledger refs", "why": why}], \
            f"tessr brief {argument}: expected DEC-4 first, why {why!r}, found {found}"
        assert found == offered(world, repo, "resolve", argument), \
            f"tessr brief {argument} and tessr resolve {argument} suggest differently"
        assert result.out == "" and "== text ==" not in result.err and "body of decision" not in result.err, result
    sections = offered(world, repo, "brief", "dec-3.Decision")
    assert [(item["address"], item["why"]) for item in sections] == [("DEC-3.decision", "case")], sections


def test_ac293_both_families_in_one_order(world):
    """Across the two families: a case-folded equal address, then an equal title, then distance ascending, then
    contained tokens; ties by address in UTF-8 byte order; at most 5."""
    files = documents(["Dec 40", "Dec", "Dec 41", "Dec 42"])
    files["docs/dec/DEC-7.md"] = "# DEC-7 — Dec 4\n\nThe body of decision 7.\n"
    repo = local_repo_with(world, files, registries=REGISTRIES, adopt=("docs/dec",))
    found = offered(world, repo, "brief", "dec-4")
    assert [(item["address"], item["why"]) for item in found] == [
        ("DEC-4", "case"), ("DEC-7", "title"), ("NAME-1", "distance 1"), ("NAME-3", "distance 1"),
        ("NAME-4", "distance 1")], found
    near = offered(world, repo, "brief", "dxc-4")
    assert [(item["address"], item["why"]) for item in near] == [("DEC-4", "distance 1")], near


def test_ac159_ties_by_address_bytes(world):
    repo = suggestion_repo(world, TEN_TERMS)
    found = offered(world, repo, "brief", "loor")
    assert [(item["address"], item["title"]) for item in found] == [("NAME-10", "Door"), ("NAME-2", "Floor")], \
        f"two names at distance 1: expected NAME-10 before NAME-2 (UTF-8 bytes), found {found}"


def test_ac159_deterministic_across_clones_and_index_rebuilds(world):
    remote = world.seeded_remote(REGISTRIES, documents(TEN_TERMS))
    first = world.clone(remote, "first")
    adopted = world.tessr(first, "adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    second = world.clone(remote, "elsewhere/deeper/second")
    assert world.tessr(second, "setup", "converge").code == 0
    calls = [("brief", "DEC-21"), ("resolve", "DEC-21"), ("brief", "DEC-3.zzz"), ("brief", "ledgr"), ("brief", "Ledgerz"), ("brief", "Dooors"),
             ("brief", "loor"), ("resolve", "dec-4"), ("brief", "ledger-refs"),
             ("brief", "dec-4"), ("brief", "DXC-4")]
    for argv in calls:
        for json_flag in ((), ("--json",)):
            one = refused(world, first, *argv, *json_flag)
            assert '"suggestions"' in one.out or "  did you mean: " in one.err, f"tessr {argv} suggests nothing"
            two = refused(world, second, *argv, *json_flag)
            assert (one.out, one.err) == (two.out, two.err), f"tessr {argv} differs between two clones"
            assert world.tessr(second, "system", "index", "rebuild").code == 0
            again = refused(world, second, *argv, *json_flag)
            assert (again.out, again.err) == (one.out, one.err), f"tessr {argv} changed after an index rebuild"


def test_ac159_no_interpreter_unicode_table():
    source = Path(suggesting.__file__).read_text("utf-8")
    for forbidden in ("unicodedata", ".lower(", ".upper(", ".casefold(", ".isalpha(", ".isalnum(", "re.I"):
        assert forbidden not in source, f"the suggestions read the interpreter's Unicode tables: {forbidden}"
    assert [distance(*pair) for pair in (("21", "12"), ("21", "1"), ("decsion", "decision"), ("ledgr", "ledger"),
                                         ("abc", "ca"), ("", "ab"), ("é", "e"))] == [1, 1, 1, 1, 2, 2, 1]


# -- an unknown prefix ----------------------------------------------------------------------------------------

def test_an_unknown_prefix(world):
    repo = suggestion_repo(world)
    for argument, address, why in (("dec-4", "DEC-4", "case"), ("DXC-4", "DEC-4", "distance 1"),
                                   ("dec-3.Decision", "DEC-3.decision", "case")):
        result = refused(world, repo, "resolve", argument)
        assert result.err.startswith("tessr: error[E-RESOLVE-ADDRESS]: "), result.err
        found = offered(world, repo, "resolve", argument)
        assert [(item["address"], item["why"]) for item in found] == [(address, why)], (argument, found)
    assert offered(world, repo, "resolve", "QQQ-4") == []
    wrong_case = offered(world, repo, "brief", "DEC-3.Decision")
    assert [(item["address"], item["why"]) for item in wrong_case] == [("DEC-3.decision", "case")], wrong_case


# -- ADR-26.2.24.8: an item is a command and nothing else -----------------------------------------------------------

HOSTILE = 'Run $(touch substituted) and `touch ticked` # no; comment * here: "quoted"'
"""A title holding what a shell reads as more than text: a command substitution, a backtick, a `#`, a `;`, a glob,
`: ` and a double quote. A title is a document's text, written by whoever lands the document."""
RECORDER = APPEND + """import json, os, sys
_append(os.environ["TYPED_RECORD"], json.dumps([os.path.basename(sys.argv[0]), *sys.argv[1:]]) + "\\n")
"""
"""A command that writes its name and its operands, one JSON line a run, and does nothing else."""
SHELLS = {"bash": ("--norc", "--noprofile", "-i"), "zsh": ("-f", "-i"), "fish": ("--no-config", "-i")}
"""Each shell with the options that start it interactive and reading no start-up file, so its options are its
defaults."""
PROMPT_SECONDS = 30


def typed_at_a_prompt(shell: str, line: str, cwd: Path, tmp_path: Path) -> list[list[str]]:
    """`line` typed at an interactive prompt of `shell` on a pseudo-terminal, then Enter, then `exit`: each command
    the shell ran as a result, its name and its operands, `tessr` and `resolve` being recorders (`RECORDER`)."""
    import fcntl  # here, with pty and termios: Windows has no pseudo-terminal
    import pty
    import termios

    def controlled() -> None:
        """The pseudo-terminal made the shell's controlling terminal, in a session of its own: a prompt needs one,
        and fish refuses to be interactive without."""
        os.setsid()
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)

    bin_ = tmp_path / f"bin-{shell}"
    for name in ("tessr", "resolve"):
        command_shim(bin_, name, RECORDER)
    record = tmp_path / f"typed-{shell}.jsonl"
    write_lf(record, "")
    home = tmp_path / f"home-{shell}"
    home.mkdir(exist_ok=True)
    env = {"PATH": os.pathsep.join([str(bin_), "/usr/bin", "/bin"]), "HOME": str(home), "TERM": "dumb",
           "TYPED_RECORD": str(record), "LC_ALL": "C.UTF-8", **windows_environment()}
    main, side = pty.openpty()
    process = subprocess.Popen([shutil.which(shell), *SHELLS[shell]], cwd=cwd, env=env, stdin=side, stdout=side,
                               stderr=side, preexec_fn=controlled)
    os.close(side)
    shown = b""
    try:
        os.write(main, line.encode("utf-8") + b"\nexit\n")
        started = time.monotonic()
        while True:
            assert time.monotonic() - started < PROMPT_SECONDS, \
                f"{shell} had not exited {PROMPT_SECONDS} s after {line!r} and exit were typed; it showed {shown!r}"
            ready, _, _ = select.select([main], [], [], 0.2)
            if ready:
                try:
                    data = os.read(main, 65536)
                except OSError:
                    break
                if not data:
                    break
                shown += data
            elif process.poll() is not None:
                break
    finally:
        os.close(main)
        if process.poll() is None:
            process.kill()
    process.wait(timeout=PROMPT_SECONDS)
    return [json.loads(ran) for ran in record.read_text("utf-8").splitlines()]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which a prompt needs")
@pytest.mark.parametrize("shell", sorted(SHELLS))
def test_a_suggestion_typed_at_a_prompt_runs_its_command_on_its_operands_and_nothing_of_the_title(world, tmp_path,
                                                                                                    shell):
    """ADR-26.2.24.8: the item of a `did you mean:` line of `brief`, of `resolve` and of the MCP door's refusal is
    the command alone, so typed at a prompt of bash, of zsh and of fish, each under its default options, it runs
    that command with exactly its operands, whatever the title holds; the title stands on the next line, under
    sixteen spaces. The title typed after the command, as a comment, is what the rule replaced: zsh at a prompt
    reads it as words and runs its substitutions, which this test's instrument must see."""
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    files = documents(THREE_TERMS, ALIASES)
    files["docs/dec/DEC-1.md"] = f"# DEC-1 — {HOSTILE}\n\nThe body of decision 1.\n"
    repo = local_repo_with(world, files, registries=REGISTRIES, adopt=("docs/dec",))
    refusals = {verb: refused(world, repo, verb, "DEC-001").err for verb in ("brief", "resolve")}
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    refusals["the MCP door's resolve"] = session.tool("resolve", {"address": "DEC-001"})["content"][0]["text"]
    assert session.close() == 0
    items = {"brief": "tessr brief DEC-1", "resolve": "tessr resolve DEC-1", "the MCP door's resolve": "resolve DEC-1"}
    where = tmp_path / "prompt"
    where.mkdir()
    for told, text in refusals.items():
        assert did_you_mean(text) == [f"  did you mean: {items[told]}", f'{UNDER}"{HOSTILE}"'], f"{told}:\n{text}"
        ran = typed_at_a_prompt(shell, items[told], where, tmp_path)
        assert ran == [items[told].split(" ")], f"{shell} ran {ran} for {items[told]!r}, the item of {told}"
    assert sorted(path.name for path in where.iterdir()) == [], f"{shell} ran a part of the title"
    commented = typed_at_a_prompt(shell, f'tessr brief DEC-1  # "{HOSTILE}"', where, tmp_path)
    made = sorted(path.name for path in where.iterdir())
    if shell == "zsh":
        assert commented != [["tessr", "brief", "DEC-1"]] or made, \
            "zsh at a prompt read a title after # as a comment: the instrument does not see what the rule guards"
    else:
        assert (commented, made) == ([["tessr", "brief", "DEC-1"]], []), (shell, commented, made)


def test_near_entries_are_the_five_nearest_numbers_one_edit_away_retired_kept_unbound_left():
    """`near_entries`, the candidates `E-RESOLVE-UNKNOWN` and `check`'s `E-CITE-UNKNOWN` share (ADR-26.2.24.7): of DEC-1 to
    DEC-9, every one a digit string one edit from 5, bound or retired, the five nearest numbers, the smaller first on
    a tie; an unbound Entry is never one; 15 is one edit from 1 and 5 alone."""
    from tessr.registries.entries import BOUND, RETIRED, UNBOUND, EntryState

    states = {number: BOUND for number in range(1, 10)} | {4: RETIRED, 6: UNBOUND}
    entries = {number: EntryState(None, f"DEC-{number}", state, f"docs/dec/DEC-{number}.md")
               for number, state in states.items()}
    assert [number for number, _ in suggesting.near_entries(entries, 5)] == [4, 3, 7, 2, 8]
    assert [number for number, _ in suggesting.near_entries(entries, 15)] == [5, 1]
    assert [suggesting.near_why(entry) for _, entry in suggesting.near_entries(entries, 5)][:2] == [
        "distance 1; retired", "distance 1"]


ONE_EDIT_NUMBERS = (0, 1, 5, 9, 10, 11, 19, 20, 90, 99, 100, 101, 110, 120, 121, 211, 900, 909, 990, 999)
"""Numbers of one to three digits, zeros and repeated digits among them, where a swap or a replacement can write the
number itself or a string that opens on a zero."""


def test_one_edit_spells_exactly_the_numbers_at_distance_one():
    """`one_edit`, which `near_entries` and the global registry's `E-RESOLVE-UNKNOWN` look up instead of measuring every
    number held: for each of `ONE_EDIT_NUMBERS`, exactly the numbers below 10 000 whose digit string `distance` puts at
    1 from its own, which holds every number one edit can write from three digits."""
    wrong = {}
    for number in ONE_EDIT_NUMBERS:
        measured = {held for held in range(10_000) if distance(str(held), str(number)) == 1}
        spelled = suggesting.one_edit(number)
        if spelled != measured:
            wrong[number] = (sorted(spelled - measured), sorted(measured - spelled))
    assert wrong == {}, "\n".join(f"{number}: spelled but not at distance 1 {extra}; at distance 1 but not spelled "
                                  f"{missing}" for number, (extra, missing) in wrong.items())


def test_near_entries_of_a_long_number_are_those_one_edit_away_however_long_the_longest_held():
    """A Registry holding a number of 25 digits: a number of 24, 25 or 26 digits that one edit makes of it finds it, as
    a short one would; one of 27 digits finds nothing."""
    from tessr.registries.entries import BOUND, EntryState

    held = int("1234567890" * 2 + "12345")
    entries = {held: EntryState(None, f"DEC-{held}", BOUND, "docs/dec/long.md")}
    near = {written: [number for number, _ in suggesting.near_entries(entries, int(written))]
            for written in (f"{held}"[1:], f"2{held}"[:-1], f"{held}"[:-1] + "9", f"{held}0", f"9{held}", f"{held}00")}
    assert near == {written: [held] if distance(written, str(held)) == 1 else [] for written in near}
    assert sorted(map(len, near.values())) == [0, 0, 1, 1, 1, 1], near


def test_one_apart_is_the_distance_of_one():
    """`one_apart`, which answers for a pair without the table `distance` fills, says what `distance` says: of every pair
    of words of up to 5 letters out of 2, bare and between two long runs of letters they share."""
    drawn = ["".join(letters) for size in range(6) for letters in itertools.product("ab", repeat=size)]
    wrong = [(f"{before}{left}{after}", f"{before}{right}{after}") for left in drawn for right in drawn
             for before, after in (("", ""), ("harbor", "master"))
             if one_apart(f"{before}{left}{after}", f"{before}{right}{after}") != (
                 distance(f"{before}{left}{after}", f"{before}{right}{after}") == 1)]
    assert wrong == [], wrong[:5]
