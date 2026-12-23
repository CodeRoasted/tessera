"""Every acceptance criterion has its test: a row of `docs/acceptance-criteria.md` is covered when a test function
states it, and a row with no such test is refused unless its first paragraph marks it `Decided, not built` or it is a
document, not a behaviour, which `DOCUMENTS` and the public cut name. A mark that outlives the build is refused too: a
criterion marked `Decided, not built` that a test states is built.

How a test states its criterion, read from every file pytest collects under `tests/` (`test_*.py`, `*_test.py`), for a
test at module level or in a class: by a refs line, or by its name.

A refs line is a comment line, the first one after the header of the test's `def`, or of a `class` for every test in it:

    def test_a_delay_shows(served):
        # refs: AC-<n>, AC-<n>
        '''Its docstring.'''

It holds `refs:`, one space, then one or more addresses separated by commas or spaces, and nothing else; consecutive
refs lines read as one. An Address of another Registry is taken and covers no criterion. A refs line anywhere else, one
that holds anything else, and one that names a criterion that is no row are refused, so none is silently without effect.
The id may be a Provisional one: it stands as text, so the validation of a draft writes the final id there as it does in
the criterion's row, and one pull request lands a criterion, its code and its tests, with no mark. A function's name is
never rewritten, so a test of a drafted criterion states it by a refs line.

The name opens with one or more `ac<n>` tokens, each followed by `_`, an optional sub-criterion letter (`test_ac14a`)
allowed, so `test_ac397_ac398_…` covers both and `test_ac3_…` never covers the criterion numbered 35.

A criterion written in a docstring, any other comment or a parameter id covers nothing: such text says a test is about
a criterion. A search of `tests/` for `refs:.*AC-<n>` or for `test_ac<n>_` leads from a criterion to its tests, and the
traceback of a failing test shows its name and its refs line.

The criteria are read from the working tree of the commit under test, as tests/system/test_dogfood.py reads their
shape (AC-88); the judge itself is proven on planted inputs first, so a gate that cannot fail is caught here."""

from __future__ import annotations

import ast
import io
import re
import tokenize
import tomllib
from collections.abc import Iterator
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
PREFIX = "AC"
HEADING = re.compile(r"^## ", re.M)
NUMBER = r"(?:[1-9][0-9]*|draft-[0-9a-f]{6}-[1-9][0-9]*)"
"""What follows the prefix in a criterion's id: its number, or, while it is drafted, its Provisional id's rest."""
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
    rows = list(re.finditer(rf"^## ({prefix}-{NUMBER}) — ", text, re.M))
    assert len(rows) == len(HEADING.findall(text)), "a level-2 heading of the criteria file is not a criterion row"
    return {row[1]: text[row.end():rows[at + 1].start() if at + 1 < len(rows) else len(text)]
            for at, row in enumerate(rows)}


def marked_not_built(body: str) -> bool:
    """Whether a criterion's body, its title line's rest included, opens its first paragraph with the mark."""
    paragraphs = body.partition("\n")[2].strip().split("\n\n")
    return paragraphs[0].startswith(NOT_BUILT)


ADDRESS = re.compile(rf"[A-Z][A-Z0-9]{{0,7}}-{NUMBER}(?:[.][0-9A-Za-z]+)*")
REFS = re.compile(rf"# refs: ({ADDRESS.pattern}(?:(?: *, *| +){ADDRESS.pattern})*)")
"""A refs line's comment, whole."""
MEANT_AS_REFS = re.compile(r"#+\s*refs?\s*:", re.I)
"""How a comment meant as a refs line opens, well written or not."""


def headers_in(body: list[ast.stmt]) -> Iterator[tuple[ast.stmt, list[str]]]:
    """Each test function and each class that `body` defines, nested classes included and what a function defines left
    out, with the names of the tests its header speaks for: the function's own, or every test of the class."""
    for node in body:
        if isinstance(node, ast.ClassDef):
            inner = list(headers_in(node.body))
            yield node, [name for each, names in inner if not isinstance(each, ast.ClassDef) for name in names]
            yield from inner
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                yield node, [node.name]
        else:
            for block in ("body", "orelse", "handlers", "finalbody"):
                yield from headers_in(getattr(node, block, []))


def refs(path: str, source: str) -> tuple[list[tuple[str, str]], list[str]]:
    """What the refs lines of a file state, each Address with the test it is stated of, and each refs line refused."""
    ends: dict[int, int] = {}
    comments: dict[int, tuple[str, bool]] = {}
    start = None
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        row = token.start[0]
        if token.type == tokenize.COMMENT and MEANT_AS_REFS.match(token.string):
            comments[row] = (token.string, not token.line[:token.start[1]].strip())
        if token.type == tokenize.NEWLINE:
            ends[start], start = row, None
        elif start is None and token.type not in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT, tokenize.DEDENT):
            start = row
    headed: dict[int, list[str]] = {}
    for node, names in headers_in(ast.parse(source, path).body):
        end = ends[node.lineno]
        if names and node.body[0].lineno > end:
            headed[end + 1] = names
    stated, refused = [], []
    for row, (comment, alone) in sorted(comments.items()):
        names = headed.get(row)
        found = REFS.fullmatch(comment)
        if names is None or not alone:
            refused.append(f"{path}:{row}: {comment!r} is not the first line after the header of a test or its class")
            continue
        headed[row + 1] = names
        if found is None:
            refused.append(f"{path}:{row}: {comment!r} is not `# refs: ` and addresses, separated by commas or spaces")
            continue
        stated += [(address, name) for address in ADDRESS.findall(found[1]) for name in names]
    return stated, refused


def refused_refs(rows: dict[str, str], sources: dict[str, str], prefix: str = PREFIX) -> list[str]:
    """Each refs line of `sources` that is out of place or ill written, and each criterion one names that is no row."""
    out = []
    for path, source in sorted(sources.items()):
        stated, refused = refs(path, source)
        out += refused
        out += [f"{path}: a refs line names {address}, which is no criterion" for address in dict.fromkeys(
            address for address, _ in stated) if address.startswith(f"{prefix}-") and address.split(".")[0] not in rows]
    return out


def covered(sources: dict[str, str], prefix: str = PREFIX) -> dict[str, list[str]]:
    """Each criterion a test function of `sources` (path: Python source) states, with the tests that state it."""
    token = rf"{prefix.lower()}([1-9][0-9]*)[a-z]?"
    name = re.compile(rf"test_((?:{token}(?:_|$))+)")
    named: dict[str, list[str]] = {}
    for path, source in sorted(sources.items()):
        for node in ast.walk(ast.parse(source, path)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (match := name.match(node.name)):
                for number in re.findall(token, match[1]):
                    named.setdefault(f"{prefix}-{number}", []).append(f"{path}::{node.name}")
        for address, test in refs(path, source)[0]:
            if address.startswith(f"{prefix}-"):
                named.setdefault(address.split(".")[0], []).append(f"{path}::{test}")
    return named


def untested(rows: dict[str, str], named: dict[str, list[str]], documents: set[str]) -> list[str]:
    return [address for address, body in rows.items()
            if address not in named and address not in documents and not marked_not_built(body)]


def stale_marks(rows: dict[str, str], named: dict[str, list[str]]) -> list[str]:
    """The criteria marked not built that a test states: built, their mark outlived."""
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
DRAFTED = PLANTED + """
## ZZ-draft-0a1b2c-3 — A drafted criterion

Built.

## ZZ-draft-0a1b2c-35 — A drafted criterion of a later build

Decided, not built: the contract of a later build.
"""
"""The planted criteria of a tree that drafts two."""
OTHERS = "def test_zz3_x(): pass\ndef test_zz37_x(): pass\n"
"""The planted criteria's tests, ZZ-35's left out."""


def judged(source: str, text: str = PLANTED) -> list[str]:
    rows = criteria(text, PLANTED_PREFIX)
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


@pytest.mark.parametrize("source", [
    "def test_x():\n    # refs: ZZ-35\n    pass",
    "def test_x():\n    # refs: ZZ-3, ZZ-35 ADR-4.2\n    pass",
    "def test_x():\n    # refs: ZZ-3\n    # refs: ZZ-35\n    '''A docstring.'''",
    "@pytest.mark.slow\ndef test_x(\n        a, b=':'):  # a note\n    # refs: ZZ-35\n    pass",
    "class TestX:\n    async def test_x(self):\n        # refs: ZZ-35\n        pass",
    "class TestX:\n    # refs: ZZ-35\n    def test_x(self): pass",
    "if True:\n    def test_x():\n        # refs: ZZ-35.2\n        pass",
    "def test_zz3_x():\n    # refs: ZZ-35\n    pass",
], ids=["one", "several", "consecutive-lines", "a-header-of-several-lines", "an-async-method", "a-class", "a-section",
        "beside-a-name"])
def test_the_judge_reads_a_refs_line(source):
    assert judged(OTHERS + source) == []
    assert refused_refs(criteria(PLANTED, PLANTED_PREFIX), {"tests/test_planted.py": source}, PLANTED_PREFIX) == []


def test_a_class_s_refs_line_speaks_for_every_test_in_it_and_no_other():
    source = ("class TestX:\n    # refs: ZZ-35\n    def test_a(self): pass\n    def helper(self): pass\n"
              "    class TestY:\n        def test_b(self): pass\ndef test_c(): pass")
    assert covered({"t.py": source}, PLANTED_PREFIX) == {"ZZ-35": ["t.py::test_a", "t.py::test_b"]}


@pytest.mark.parametrize("source", [
    "def test_x():\n    # ZZ-35\n    pass",
    "'''ZZ-35'''\ndef test_x():\n    '''\n    # refs: ZZ-35\n    '''",
    "@pytest.mark.parametrize('x', [1], ids=['ZZ-35'])\ndef test_x(x): pass",
], ids=["a-comment", "docstrings", "a-parameter-id"])
def test_the_judge_refuses_a_criterion_only_mentioned(source):
    assert judged(OTHERS + source) == ["ZZ-35"]
    assert refused_refs(criteria(PLANTED, PLANTED_PREFIX), {"tests/test_planted.py": source}, PLANTED_PREFIX) == []


@pytest.mark.parametrize("source", [
    "# refs: ZZ-35\ndef test_x(): pass",
    "def test_x():\n\n    # refs: ZZ-35\n    pass",
    "def test_x():\n    '''A docstring.'''\n    # refs: ZZ-35",
    "def test_x():  # refs: ZZ-35\n    pass",
    "def test_x(): pass\n# refs: ZZ-35",
    "def helper():\n    # refs: ZZ-35\n    pass",
    "class Helper:\n    # refs: ZZ-35\n    def helper(self): pass",
    "def helper():\n    def test_x():\n        # refs: ZZ-35\n        pass",
    "def test_x():\n    # refs: ZZ-35 as decided\n    pass",
    "def test_x():\n    # refs: not ZZ-35\n    pass",
    "def test_x():\n    # refs: ZZ-35,\n    pass",
    "def test_x():\n    # refs:ZZ-35\n    pass",
    "def test_x():\n    # Refs: ZZ-35\n    pass",
    "def test_x():\n    # ref: ZZ-35\n    pass",
    "def test_x():\n    # refs:\n    pass",
    "def test_x():\n    # refs: ZZ-035\n    pass",
    "def test_x():\n    # refs: ZZ-353\n    pass",
    "def test_x():\n    # refs: ZZ-draft-0a1b2c-35\n    pass",
], ids=["before-the-def", "after-a-blank-line", "after-the-docstring", "on-the-header", "after-a-one-line-test",
        "a-helper", "a-class-of-no-test", "a-nested-function", "prose-after", "prose-before", "a-comma-left",
        "no-space", "a-capital", "a-singular", "no-address", "a-padded-number", "no-such-criterion", "no-such-draft"])
def test_the_judge_refuses_a_refs_line_that_states_nothing(source):
    assert judged(OTHERS + source) == ["ZZ-35"]
    refused = refused_refs(criteria(PLANTED, PLANTED_PREFIX), {"tests/test_planted.py": source}, PLANTED_PREFIX)
    assert len(refused) == 1, refused


def test_the_judge_reads_a_tree_that_drafts():
    """A drafted criterion needs its test and its mark's end as a numbered one does, and is still judged, its tests with
    it, once the validation has written its number."""
    others = OTHERS + "def test_zz35_x(): pass\n"
    source = others + "def test_x():\n    # refs: ZZ-draft-0a1b2c-3\n    pass"
    assert judged(others, DRAFTED) == ["ZZ-draft-0a1b2c-3"]
    assert judged(source, DRAFTED) == []
    final = {"ZZ-draft-0a1b2c-35": "ZZ-40", "ZZ-draft-0a1b2c-3": "ZZ-39"}
    granted, landed = DRAFTED, source
    for provisional, number in final.items():
        granted, landed = granted.replace(provisional, number), landed.replace(provisional, number)
    assert judged(others, granted) == ["ZZ-39"]
    assert judged(landed, granted) == []


@pytest.mark.parametrize("address", ["ZZ-36", "ZZ-draft-0a1b2c-35"])
def test_the_judge_refuses_a_mark_a_refs_line_outlived(address):
    source = f"def test_x():\n    # refs: {address}\n    pass"
    assert stale_marks(criteria(DRAFTED, PLANTED_PREFIX),
                       covered({"tests/test_planted.py": source}, PLANTED_PREFIX)) == [address]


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
    named = covered(collected_sources(TESTS))
    documents = set(DOCUMENTS) | cut_documents()
    assert set(DOCUMENTS) <= set(rows), f"DOCUMENTS names criteria that are no row: {sorted(set(DOCUMENTS) - set(rows))}"
    missing = untested(rows, named, documents)
    assert missing == [], (
        f"{len(missing)} criteria no test states, neither marked {NOT_BUILT!r} nor a document: {', '.join(missing)}. "
        f"Write `# refs: <id>` on the first line after the header of the test that proves one, its Provisional id "
        f"while it is drafted")


def test_every_refs_line_states_a_criterion_of_its_test():
    refused = refused_refs(criteria(CRITERIA.read_text("utf-8")), collected_sources(TESTS))
    assert refused == [], "\n".join(refused)


def test_no_criterion_marked_not_built_has_a_test():
    rows = criteria(CRITERIA.read_text("utf-8"))
    stale = stale_marks(rows, covered(collected_sources(TESTS)))
    assert stale == [], (
        f"{len(stale)} criteria are marked {NOT_BUILT!r} and a test states each: built, their mark outlived: "
        f"{', '.join(stale)}")
