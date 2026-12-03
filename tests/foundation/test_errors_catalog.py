"""AC-405, the catalog half: the build's code catalog (`tessr.foundation.errors.CATALOG`) holds, for every code a
refusal can carry, its exit, a meaning of one to three sentences that names no address of Tessera's own documents,
and the path, with the anchor of its section, of the user guide's text that details it; its codes and exits are
exactly those the user guide's error tables list (UG-20.1, UG-20.3)."""

from __future__ import annotations

import ast
import re

import pytest

from support.world import REPO
from tessr.documents.anchors import markdown_anchors
from tessr.foundation.errors import CATALOG, EXIT_ENVIRONMENT, EXIT_REFUSED

GUIDE = REPO / "docs/user-guide-depth/020-errors-by-code.md"
GUIDE_ROW = re.compile(r"^\| `(E-[A-Z0-9-]+)` \|.*\| ([0-9])(?:; [^|]*)? \|$")
"""A row of one of the guide's error tables: the code in its first cell, the exit in its last, that cell's first
number when it states another exit after `; ` (`E-CHECK-START`: `1; 2 when …`), which a finding's own exit gives."""
CODE = re.compile(r"E-[A-Z0-9]+(?:-[A-Z0-9]+)+")
"""A whole code, as a refusal carries it: never a family written `E-CITE-*`, nor a prefix `E-CITE-`."""
ADDRESS = re.compile(r"\b(?:ADR|UG|AC|RUL|MEAS|AUD|BASE|TASK)-[0-9]")
"""An id of a Registry of Tessera's repository that does not ship (ADR-32.2.1)."""
SENTENCE_END = re.compile(r"[.?!](?:\s|$)")


def guide_codes() -> dict[str, int]:
    """Every code the guide's error tables list, with its exit; a code listed twice fails, naming its lines."""
    found: dict[str, list[tuple[int, int]]] = {}
    for number, line in enumerate(GUIDE.read_text("utf-8").split("\n"), 1):
        match = GUIDE_ROW.match(line)
        if match:
            found.setdefault(match.group(1), []).append((number, int(match.group(2))))
    twice = {code: rows for code, rows in found.items() if len(rows) > 1}
    assert not twice, f"{GUIDE} lists these codes more than once (line, exit): {twice}"
    return {code: rows[0][1] for code, rows in found.items()}


def source_codes() -> dict[str, list[str]]:
    """Every whole code written as a string in `src/tessr/`, a refusal's first argument or a code a refusal is built
    from (a tuple, a mapping, a constant), with each place it is written, `<path>:<line>`."""
    found: dict[str, list[str]] = {}
    for path in sorted((REPO / "src/tessr").rglob("*.py")):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and CODE.fullmatch(node.value):
                found.setdefault(node.value, []).append(f"{path.relative_to(REPO)}:{node.lineno}")
    return found


@pytest.mark.reads_repository
def test_ac405_the_catalogs_codes_and_exits_are_exactly_the_user_guides_error_tables():
    guide = guide_codes()
    catalog = {code: entry.exit for code, entry in CATALOG.items()}
    assert guide, f"no error table row read from {GUIDE}"
    only_catalog = sorted(set(catalog) - set(guide))
    only_guide = sorted(set(guide) - set(catalog))
    exits = {code: (catalog[code], guide[code]) for code in sorted(set(catalog) & set(guide))
             if catalog[code] != guide[code]}
    assert not (only_catalog or only_guide or exits), (
        f"the catalog and {GUIDE.relative_to(REPO)} disagree: in the catalog alone {only_catalog}; in the guide alone "
        f"{only_guide}; exits differing (catalog, guide) {exits}")


def test_ac405_every_code_a_refusal_in_the_source_carries_is_in_the_catalog():
    written = source_codes()
    assert "E-CLI-USAGE" in written, f"the scan of src/tessr found no E-CLI-USAGE: {sorted(written)[:10]}"
    missing = {code: places for code, places in sorted(written.items()) if code not in CATALOG}
    assert not missing, f"codes written in src/tessr that the catalog does not hold, with where: {missing}"


@pytest.mark.parametrize("code", sorted(CATALOG))
def test_ac405_each_meaning_is_one_to_three_sentences_naming_no_address(code):
    entry = CATALOG[code]
    assert entry.exit in (EXIT_REFUSED, EXIT_ENVIRONMENT), f"{code}: exit {entry.exit}"
    meaning = entry.meaning
    sentences = len(SENTENCE_END.findall(meaning))
    assert meaning == meaning.strip() and meaning.endswith("."), f"{code}: meaning not one trimmed text: {meaning!r}"
    assert 1 <= sentences <= 3, f"{code}: {sentences} sentences in {meaning!r}"
    assert ADDRESS.search(meaning) is None, f"{code}: its meaning writes an address: {meaning!r}"
    assert "\n" not in meaning and "  " not in meaning, f"{code}: a line break or a double blank: {meaning!r}"


@pytest.mark.reads_repository
@pytest.mark.parametrize("code", sorted(CATALOG))
def test_ac405_each_see_is_a_file_of_the_tree_and_its_anchor_a_heading_of_that_file(code):
    path, _, anchor = CATALOG[code].see.partition("#")
    target = REPO / path
    assert path.startswith(("docs/user-guide/", "docs/user-guide-depth/")) and target.is_file(), f"{code}: see {path!r} is no file of the guide"
    if anchor:
        anchors = markdown_anchors(target.read_bytes())
        assert anchor in anchors, (f"{code}: see anchor #{anchor} is no anchor of {path}; its headings' anchors "
                                   f"start {anchors[:20]}")
