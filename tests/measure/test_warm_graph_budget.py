"""The warm-graph instrument (tools/measure/warm_graph_budget.py, AC-225, AC-226, AC-230) times a
request only at an Address citation that opens in the tree it measures. Each document's position is read at run time
from that tree's semantic tokens and from the document's bytes: the first unmodified token that starts an Address,
never a declared name's. A document the tree does not hold, or one holding no such citation, stops the instrument,
naming the document and the tree. The instrument is a measurement script, not a module of the package, so it is loaded
from its path."""

from __future__ import annotations

import importlib.util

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
    """LSP semantic tokens from absolute (line, character, length, modifiers) rows, in order."""
    data, line, start = [], 0, 0
    for at_line, at_start, length, modifiers in rows:
        data += [at_line - line, at_start - start if at_line == line else at_start, length, 0, modifiers]
        line, start = at_line, at_start
    return data


NAMED = "# Acceptance criteria\n\nThe Ledger, then ADR-3 retired, AC-9 refused and ünïcode before UG-5.2 and AC-2.\n"
"""A document whose first unmodified token is a declared name (`Acceptance criteria`, then `Ledger`), as in Tessera's
criteria: the first Address that opens is `UG-5.2`, after a retired and a refused one."""


def utf16(line: str, needle: str) -> int:
    return len(line[:line.index(needle)].encode("utf-16-le")) // 2


@pytest.mark.reads_repository
def test_the_position_is_the_first_unmodified_token_that_starts_an_address_never_a_declared_name():
    line = NAMED.split("\n")[2]
    data = tokens((0, 2, 19, 0), (2, 4, 6, 0), (2, utf16(line, "ADR-3"), 5, DEPRECATED),
                  (2, utf16(line, "AC-9"), 4, REFUSED), (2, utf16(line, "UG-5.2"), 6, 0), (2, utf16(line, "AC-2"), 4, 0))
    assert warm_graph_budget.first_address(data, NAMED) == (2, utf16(line, "UG-5.2"))


@pytest.mark.reads_repository
def test_a_document_whose_tokens_are_names_or_modified_has_no_position():
    line = NAMED.split("\n")[2]
    data = tokens((0, 2, 19, 0), (2, 4, 6, 0), (2, utf16(line, "ADR-3"), 5, DEPRECATED),
                  (2, utf16(line, "UG-5.2"), 6, DECLARATION | REFUSED))
    assert warm_graph_budget.first_address(data, NAMED) is None
    assert warm_graph_budget.first_address([], NAMED) is None


@pytest.mark.reads_repository
@pytest.mark.parametrize("line, character, starts", [
    ("Before \U0001d518 AC-2.", 10, True), ("Before \U0001d518 AC-2.", 9, False), ("Before \U0001d518 AC-2.", 5, False),
    ("The Ledger", 4, False), ("", 0, False)],
    ids=["after an astral letter", "at its characters' count", "half its code units", "a name", "an empty line"])
def test_an_address_starts_at_a_utf16_character_of_the_documents_bytes(line, character, starts):
    """The position is in UTF-16 code units, as the LSP door counts: an astral letter is two."""
    assert warm_graph_budget.addressed(f"# Title\n{line}\n", 1, character) is starts
    assert warm_graph_budget.addressed("# Title\n", 5, 0) is False


@pytest.mark.reads_repository
def test_each_document_measured_holds_an_address_in_this_repository():
    """The instrument runs to its last row on this repository only if each of `DOCUMENTS` exists and writes an
    Address: a document renamed, or stripped of every Address, fails here before a night run stops on it."""
    for path in warm_graph_budget.DOCUMENTS:
        text = warm_graph_budget.document_text(REPO, path)
        assert any(warm_graph_budget.TOKEN.match(text, at) for at in range(len(text))), f"{path} writes no Address"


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
    assert (f"docs/notes.md: timed at its first Address citation that opens, zero-based line 3, character {character} "
            f"(UTF-16), in {repo} at {commit}, clean") in printed, printed


@pytest.mark.reads_repository
def test_a_document_the_tree_does_not_hold_stops_the_instrument_naming_it_and_the_tree(measured):
    repo, commit = measured
    with pytest.raises(SystemExit) as stopped:
        warm_graph_budget.document_text(repo, "docs/lexicon.md")
    assert str(stopped.value) == (f"docs/lexicon.md is no file of the tree measured, {repo} at {commit}, clean: no row "
                                  "of it is timed"), stopped.value


@pytest.mark.reads_repository
def test_a_document_holding_no_citation_that_opens_stops_the_instrument_naming_it_and_the_tree(measured):
    repo, commit = measured
    write_lf(repo / "docs/notes.md", "# Notes\n\nEdited.\n")
    with pytest.raises(SystemExit) as stopped:
        warm_graph_budget.cited_at(repo, "docs/notes.md", None)
    assert str(stopped.value) == (f"docs/notes.md holds no Address citation that opens in the tree measured, {repo} at "
                                  f"{commit}, its working tree differing from it: no row of it is timed"), stopped.value
