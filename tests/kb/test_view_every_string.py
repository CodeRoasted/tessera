"""ADR-30.2.5's gate reads each string by itself, any text, in a time its length gives; and what a view cuts from a
retired Entry's successors leaves no mark. On the view fixture's canned graph, one string of it changed at a time."""

from __future__ import annotations

import time
from typing import Any

import pytest

from support.kb import graph, public, rewritten
from support.planned import planned
from support.withheld import POLICIES


def reasoned(reason: str, text: str) -> dict[str, Any]:
    """The view fixture with `ADR-3`, whose file is gone, retired for `reason`, its last text holding `text`."""
    answer = rewritten(graph("view"), {}, {"ADR-3": f"\n{text}\n"})
    next(node for node in answer["nodes"] if node["address"] == "ADR-3")["resolve"]["reason"] = reason
    return answer


@pytest.mark.parametrize("dangling", POLICIES)
@pytest.mark.parametrize(("reason", "text", "literal", "every"), [
    ("Replaced by ADR-2", "Replaced by ADR-21 in part.", "ADR-2", False),
    ("Vault", "The Vaults are many.", "Vault", False),
    ("ADR-002-secret-plan.md", "It is XADR-002-secret-plan.mdx now.", "ADR-002-secret-plan.md", True),
], ids=["an Address", "a name", "a file"])
def test_a_reason_is_read_though_a_longer_word_of_its_entry_s_text_holds_it(exporter, reason, text, literal, every, dangling):
    # refs: AC-645, ADR-30.2.5
    """The text, that of an Entry that is gone, is read for words too, and may hold the slug of the withheld title."""
    places = planned(exporter, public(dangling, history="true"), reasoned(reason, text)).places
    meant = [("ADR-3", "reason", literal, "history")] if every or dangling in ("block", "redact") else []
    assert [(place.root, place.field, place.literal, place.group) for place in places
            if place.field != "text"] == meant, places


def test_a_declared_name_that_holds_a_withheld_title_s_slug_is_listed_as_the_name_and_not_at_its_row(exporter):
    # refs: AC-645, ADR-30.2.5
    """An edit of the row's line would be refused, so the way out is to exclude the Entry."""
    answer = rewritten(graph("view"), {"Ledgers book": "secret-plan board"})
    places = planned(exporter, public("redact"), answer).places
    assert [(place.root, place.path, place.line, place.field, place.literal, place.group) for place in places] == [
        ("WORD-1", None, None, "names", "Secret plan", "name")], places
    run = exporter.run(public("redact"), "public", answer=answer)
    assert run.code == 1 and 'next: add "Ledger" to exclude under [views.public] in views.toml, then run: ' in run.err, run.err


@pytest.mark.parametrize("reference", ["&#" + "9" * 5000 + ";", "&#x" + "F" * 5000 + ";", "&#" + "0" * 5000 + "45;", "&#0;",
                                       "&#1114112;", "&#xD800;"], ids=lambda text: f"{text[:6]} of {len(text)}")
def test_no_character_reference_ends_the_export_in_a_traceback(exporter, reference):
    # refs: AC-645, ADR-30.2.5
    """What stands beside the reference is still read."""
    answer = rewritten(graph("view"), {}, {"ADR-1": f"\nA {reference} number.\n"})
    run = exporter.run(public("remove"), "public", answer=answer)
    assert run.code == 0 and reference.encode() in run.served("ADR-1"), run.err
    answer = rewritten(graph("view"), {}, {"ADR-1": f"\nA {reference}ADR-002-secret-plan.md there.\n"})
    assert [place.literal for place in planned(exporter, public("remove"), answer).places] == ["ADR-002-secret-plan.md"]


@pytest.mark.parametrize(("start", "again", "end"), [
    ("&", "amp;", ""), ("%", "25", ""), ("&", "#38;", ""), ("[", "[", ""), ("a", "a", "ADR-2a"), ("ADR-2", ".1", "x"),
], ids=["&amp;amp;", "%2525", "&#38;#38;", "[[[", "a long word before an Address", "a long number after an Address"])
def test_the_time_to_read_a_text_grows_with_its_length(exporter, start, again, end):
    # refs: AC-645, ADR-30.2.5
    """Four times the text in fewer than eight times the time: a reading that goes over the whole text for each of its
    rounds takes sixteen. A pause of the machine only adds to a measure, so each length counts the least of three, taken
    in turn. The shorter is long enough for Windows, whose clock of a process ticks every 15.6 ms."""
    def spent(length: int) -> float:
        answer = rewritten(graph("view"), {}, {"ADR-1": f"\n`{start}{again * (length // len(again))}{end}`\n"})
        began = time.process_time()
        run = exporter.run(public("redact"), "public", "--plan", answer=answer)
        assert run.code == 0, run.err
        return time.process_time() - began

    spent(1000)
    measures = [(spent(24_000), spent(96_000)) for _ in range(3)]
    short, long = map(min, zip(*measures))
    assert long < 8 * short, measures


@pytest.mark.parametrize("dangling", ["remove", "redact"])
def test_a_successor_the_view_withholds_leaves_the_line_of_an_entry_that_has_none(exporter, dangling):
    # refs: AC-329, ADR-30.2.5
    """`ADR-3`'s one successor is withheld; in the second graph it never had one."""
    without = graph("view")
    ended = next(node for node in without["nodes"] if node["address"] == "ADR-3")
    del ended["superseded_by"], ended["resolve"]["superseded_by"]
    lines = []
    for at, answer in enumerate((graph("view"), without)):
        run = exporter.run(public(dangling), "public", answer=answer, out=f"{at}.kb.zip")
        assert run.code == 0, run.err
        lines.append(next(node for node in run.nodes() if node["address"] == "ADR-3"))
    assert lines[0] == lines[1] and "superseded_by" not in lines[0], lines


def test_the_part_of_a_withheld_title_before_its_colon_is_listed_as_a_part(exporter):
    # refs: AC-645, ADR-30.2.5, ADR-30.2.8
    """In its own case, on lines that do not hold the whole title; the export prints it and is no terminal, so it goes on."""
    answer = rewritten(graph("view"), {"Secret plan": "Secret plan: how we pay"}, {
        "ADR-1": "\nThe Secret plan is told.\n\nA Secret\nplan again.\n\nNo secret plan, nor how we pay.\n"})
    listed = planned(exporter, public("redact"), answer).unrefused
    assert listed == [{"address": "ADR-2", "title": "Secret plan", "file": None, "lines": 2}], listed
    run = exporter.run(public("redact"), "public", answer=answer)
    assert run.code == 0 and "  ADR-2  Secret plan (part of a title)  2 lines\n" in run.err, run.err
    assert not planned(exporter, public("remove"), answer).unrefused
    answer = rewritten(answer, {}, {"ADR-1": "\nThe Secret plan: how we pay.\n"})
    assert planned(exporter, public("redact"), answer).unrefused == listed
