"""Every acceptance criterion has its test: a row of `docs/acceptance-criteria.md` is covered when a test
function's name states its number, `test_ac<n>_…`, and a row with no such test is refused unless its first paragraph
marks it `Decided, not built` or it is a document, not a behaviour, which `DOCUMENTS` and the public cut name. A mark
that outlives the build is refused too: a criterion marked `Decided, not built` that a test states is built.

How a test states its criterion: its function name, read from the syntax tree of every file pytest collects under
`tests/` (`test_*.py`, `*_test.py`), at module level or in a class. The name opens with one or more `ac<n>` tokens,
each followed by `_`, an optional sub-criterion letter (`test_ac14a`) allowed, so `test_ac397_ac398_…` covers both
and `test_ac3_…` never covers the criterion numbered 35. A criterion written in a docstring, a comment or a parameter id covers nothing:
text says a test is about a criterion, a name is what pytest reports and what a reader greps for.

The criteria are read from the working tree of the commit under test, as tests/system/test_dogfood.py reads their
shape (AC-88); the judge itself is proven on planted inputs first, so a gate that cannot fail is caught here."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

import pytest

from support.world import REPO

pytestmark = pytest.mark.reads_repository

CRITERIA = REPO / "docs/acceptance-criteria.md"
CUT = REPO / "private/cut.toml"
"""The public cut's declaration (ADR-33.2.10). Its `entries` are the private half's own documents, the published
baselines and their decision (RUL-177): a criterion it leaves out is a document, and the public repository holds
neither the criterion nor this file."""
TESTS = REPO / "tests"
PACKAGE_TESTS = REPO / "tessr-kb" / "tests"
"""The second floor's package's tests, whose criteria are this repository's too (AC-324 to AC-331)."""
PREFIX = "AC"
HEADING = re.compile(r"^## ", re.M)
NOT_BUILT = "Decided, not built"
"""The mark, opening a criterion's first paragraph, of a criterion whose contract is decided and whose build is not
done; a mark inside a clause marks that clause alone, and the criterion still needs its test."""

DOCUMENTS = {
    "AC-77": "the edit-time budget is a percentile of wall time on the reference machine, published as a measurement; "
             "a test that read the clock would judge the desk it ran on",
    "AC-89": "the migration's findings are a measurement document, each place the registries did not fit with its "
             "disposition",
    "AC-205": "the Prompt hint's latency is a published measurement on an idle desk, the hook's release its condition",
    "AC-262": "the name scan's cost is a measurement document committed before the scan landed, against its budget",
}
"""The criteria that are documents, not behaviours, which the public repository keeps: each is met by the document it
names, and a test of it would be a measurement of the machine running the suite."""


def criteria(text: str, prefix: str = PREFIX) -> dict[str, str]:
    """Each criterion row of `text`, a criteria file whose rows are numbered `prefix`, by its address: the row's body,
    to the next row."""
    rows = list(re.finditer(rf"^## ({prefix}-[1-9][0-9]*) — ", text, re.M))
    assert len(rows) == len(HEADING.findall(text)), "a level-2 heading of the criteria file is not a criterion row"
    return {row[1]: text[row.end():rows[at + 1].start() if at + 1 < len(rows) else len(text)]
            for at, row in enumerate(rows)}


def marked_not_built(body: str) -> bool:
    """Whether a criterion's body, its title line's rest included, opens its first paragraph with the mark."""
    paragraphs = body.partition("\n")[2].strip().split("\n\n")
    return paragraphs[0].startswith(NOT_BUILT)


def covered(sources: dict[str, str], prefix: str = PREFIX) -> dict[str, list[str]]:
    """Each criterion a test function of `sources` (path: Python source) names, with the tests that name it."""
    token = rf"{prefix.lower()}([1-9][0-9]*)[a-z]?"
    name = re.compile(rf"test_((?:{token}(?:_|$))+)")
    named: dict[str, list[str]] = {}
    for path, source in sorted(sources.items()):
        for node in ast.walk(ast.parse(source, path)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (match := name.match(node.name)):
                for number in re.findall(token, match[1]):
                    named.setdefault(f"{prefix}-{number}", []).append(f"{path}::{node.name}")
    return named


def untested(rows: dict[str, str], named: dict[str, list[str]], documents: set[str]) -> list[str]:
    return [address for address, body in rows.items()
            if address not in named and address not in documents and not marked_not_built(body)]


def stale_marks(rows: dict[str, str], named: dict[str, list[str]]) -> list[str]:
    """The criteria marked not built that a test names: built, their mark outlived."""
    return [address for address, body in rows.items() if marked_not_built(body) and address in named]


def collected_sources(root: Path) -> dict[str, str]:
    """Every file pytest collects under `root`, by its path from the repository's root."""
    files = {*root.rglob("test_*.py"), *root.rglob("*_test.py")}
    return {path.relative_to(REPO).as_posix(): path.read_text("utf-8") for path in files}


def cut_documents() -> set[str]:
    """The criteria the public cut leaves out; none where the cut's declaration is absent, as in the public half."""
    if not CUT.exists():
        return set()
    return {entry for entry in tomllib.loads(CUT.read_text("utf-8"))["entries"] if entry.startswith("AC-")}


# -- the judge, on planted inputs --------------------------------------------------------------------------------------

PLANTED_PREFIX = "ZZ"
"""The planted criteria's prefix, which no Registry declares, so the planted rows below cite nothing."""
PLANTED = """\
# Acceptance criteria

## ZZ-3 — Three

Built.

## ZZ-35 — Thirty-five

Built.

## ZZ-36 — Thirty-six

Decided, not built: the contract of a later build.

## ZZ-37 — Thirty-seven

- a clause (decided, not built);
- a clause built.

## ZZ-38 — Thirty-eight

A document.
"""


def judged(source: str) -> list[str]:
    rows = criteria(PLANTED, PLANTED_PREFIX)
    return untested(rows, covered({"tests/test_planted.py": source}, PLANTED_PREFIX), {"ZZ-38"})


@pytest.mark.parametrize("source, uncovered", [
    ("def test_zz3_x(): pass\ndef test_zz35_x(): pass\ndef test_zz37_x(): pass", []),
    ("def test_zz3_x(): pass\ndef test_zz37_x(): pass", ["ZZ-35"]),
    ("def test_zz35_x(): pass\ndef test_zz37_x(): pass", ["ZZ-3"]),
    ("def test_zz3_zz35_x(): pass\nclass TestX:\n    def test_zz37a(self): pass", []),
    ("def test_zz3_x(): pass\ndef test_zz37_x(): pass\ndef test_x():\n    'ZZ-35'\n# def test_zz35_x", ["ZZ-35"]),
    ("def test_zz3_x(): pass\ndef test_zz37_x(): pass\ndef test_zz353_x(): pass\ndef test_x_zz35(): pass", ["ZZ-35"]),
    ("def test_zz3_x(): pass\ndef test_zz35_x(): pass", ["ZZ-37"]),
    ("def test_zz35_x(): pass\nasync def test_zz3_x(): pass\ndef test_zz37_x(): pass", []),
    ("def test_zz3_x(): pass\ndef test_zz37_x(): pass\nx = 'def test_zz35_x(): pass'", ["ZZ-35"]),
], ids=["all-named", "one-missing", "a-prefix-is-no-match", "a-chain-and-a-class", "a-mention-is-no-test",
        "a-longer-number-or-a-later-token-is-no-match", "a-clause-mark-still-needs-its-test", "an-async-test",
        "a-name-in-a-string-is-no-test"])
def test_the_judge_refuses_a_criterion_no_test_names(source, uncovered):
    assert judged(source) == uncovered


def test_the_judge_refuses_a_mark_a_test_outlived():
    rows = criteria(PLANTED, PLANTED_PREFIX)
    assert stale_marks(rows, covered({"tests/test_planted.py": "def test_zz36_x(): pass"}, PLANTED_PREFIX)) == ["ZZ-36"]
    assert stale_marks(rows, covered({"tests/test_planted.py": "def test_zz3_x(): pass"}, PLANTED_PREFIX)) == []


def test_the_judge_refuses_a_heading_that_is_no_criterion_row():
    with pytest.raises(AssertionError, match="is not a criterion row"):
        criteria(PLANTED + "\n## ZZ-39 - a hyphen, not the dash\n", PLANTED_PREFIX)


# -- this repository ---------------------------------------------------------------------------------------------------

def test_every_criterion_has_its_test():
    rows = criteria(CRITERIA.read_text("utf-8"))
    named = covered({**collected_sources(TESTS), **collected_sources(PACKAGE_TESTS)})
    documents = set(DOCUMENTS) | cut_documents()
    assert set(DOCUMENTS) <= set(rows), f"DOCUMENTS names criteria that are no row: {sorted(set(DOCUMENTS) - set(rows))}"
    missing = untested(rows, named, documents)
    assert missing == [], (
        f"{len(missing)} criteria no test names (test_ac<n>_…), neither marked {NOT_BUILT!r} nor a document: "
        f"{', '.join(missing)}")


def test_no_criterion_marked_not_built_has_a_test():
    rows = criteria(CRITERIA.read_text("utf-8"))
    stale = stale_marks(rows, covered({**collected_sources(TESTS), **collected_sources(PACKAGE_TESTS)}))
    assert stale == [], (
        f"{len(stale)} criteria are marked {NOT_BUILT!r} and a test names each: built, their mark outlived: "
        f"{', '.join(stale)}")
