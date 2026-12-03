"""The warm-graph instrument (tools/measure/warm_graph_budget.py, AC-225, AC-226, AC-230) times a
request only at a position that holds a citation in the tree it measures. Each document's position is read at run
time from that tree's semantic tokens, and read again from the document's bytes: a document holding no citation that
opens, or a position whose bytes start no citation's token, stops the instrument, naming the position or the document
and the tree. The instrument is a measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util
import re

import pytest

from support.world import REPO, write_lf

INSTRUMENT = REPO / "tools" / "measure" / "warm_graph_budget.py"


def load_instrument():
    spec = importlib.util.spec_from_file_location("warm_graph_budget", INSTRUMENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


warm_graph_budget = load_instrument()
DECLARATION, DEPRECATED, REFUSED = 1, 2, 4
"""The LSP door's token modifier bits, in its legend's order (`doors/lsp.py`, `TOKEN_MODIFIERS`)."""


def tokens(*rows: tuple[int, int, int, int]) -> list[int]:
    """LSP semantic tokens (UG-5.1) from absolute (line, character, length, modifiers) rows, in order."""
    data, line, start = [], 0, 0
    for at_line, at_start, length, modifiers in rows:
        data += [at_line - line, at_start - start if at_line == line else at_start, length, 0, modifiers]
        line, start = at_line, at_start
    return data


@pytest.mark.reads_repository
def test_the_position_is_the_first_token_with_no_modifier():
    data = tokens((0, 3, 5, DECLARATION), (2, 4, 6, REFUSED), (2, 20, 6, DEPRECATED), (2, 30, 6, 0), (5, 1, 6, 0))
    assert warm_graph_budget.first_opening(data) == (2, 30)


@pytest.mark.reads_repository
def test_a_document_whose_every_token_is_modified_has_no_position():
    data = tokens((0, 3, 5, DECLARATION), (4, 0, 6, REFUSED | DEPRECATED))
    assert warm_graph_budget.first_opening(data) is None
    assert warm_graph_budget.first_opening([]) is None


@pytest.fixture
def measured(world):
    repo = world.repo("measured")
    (repo / "docs").mkdir()
    write_lf(repo / "docs/notes.md", "# Notes\n\nNothing here.\nSee UG-5.2 and ADR-3 — ünïcode before AC-2.\n")
    commit = world.commit_all(repo, "notes")
    return repo, commit


@pytest.mark.reads_repository
def test_a_position_holding_a_citation_is_timed_and_printed_with_its_tree(measured, capsys):
    repo, commit = measured
    line = "See UG-5.2 and ADR-3 — ünïcode before AC-2."
    character = len(line[:line.index("AC-2")].encode("utf-16-le")) // 2
    assert warm_graph_budget.cited_at(repo, "docs/notes.md", (3, character)) == (3, character)
    printed = capsys.readouterr().out
    assert f"zero-based line 3, character {character} (UTF-16), in {repo} at {commit}, clean" in printed, printed


@pytest.mark.reads_repository
@pytest.mark.parametrize("position", [(2, 0), (3, 1), (3, 200), (40, 0)],
                         ids=["a line of prose", "inside a word", "past the line's end", "past the document's end"])
def test_a_position_holding_no_citation_stops_the_instrument_naming_it_and_the_tree(measured, position):
    repo, commit = measured
    with pytest.raises(SystemExit) as stopped:
        warm_graph_budget.cited_at(repo, "docs/notes.md", position)
    said = str(stopped.value)
    expected = (rf"docs/notes\.md, zero-based line {position[0]}, character {position[1]} \(UTF-16\), holds no "
                rf"citation in the tree measured, {re.escape(str(repo))} at {commit}, clean: it reads .*; no row of it "
                r"is timed")
    assert re.fullmatch(expected, said), said


@pytest.mark.reads_repository
def test_a_document_holding_no_citation_that_opens_stops_the_instrument_naming_it_and_the_tree(measured):
    repo, commit = measured
    write_lf(repo / "docs/notes.md", "# Notes\n\nEdited.\n")
    with pytest.raises(SystemExit) as stopped:
        warm_graph_budget.cited_at(repo, "docs/notes.md", None)
    assert str(stopped.value) == (f"docs/notes.md holds no citation that opens in the tree measured, {repo} at "
                                  f"{commit}, its working tree differing from it: no row of it is timed"), stopped.value
