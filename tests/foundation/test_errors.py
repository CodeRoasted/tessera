"""A message's first line ends `found <y>.` with one period, and an operand of a command a message suggests is written
so that a POSIX shell reads it back as
one word, the word itself: bare when no character of it is special, between double quotes, the form a declared name
takes in a suggestion, when nothing in it stays special there, and in `shlex.quote`'s single-quoted form otherwise.
`shlex.split` reads a suggestion as a POSIX shell does."""

from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path

import pytest

from tessr.foundation.errors import Diagnostic, literal, operand, quoted, sent, worded

BARE = ["docs/adr", ".tessera/registries.toml#JR", "ADR-12.3", "HEAD^:docs/a.md", "origin", "Décisions", "a=b,c%d"]
"""Words a shell reads as written: a `#` or `~` inside a word is literal."""
DOUBLE = ["Field notes", ".tessera/registries.toml#Field notes", "Founder's notes", "R&D", "a;b", "*.md", "#x", "~x", ""]
"""Words a shell would split, expand or comment out, and nothing in them is special between double quotes."""
SINGLE = ["a$b", 'say "x"', "a`b`", "a\\b", "it's $HOME", "now!"]
"""Words holding a character that stays special between double quotes."""


@pytest.mark.parametrize("word", BARE)
def test_a_word_no_shell_reads_differently_stays_bare(word):
    assert operand(word) == word, f"{word!r} rendered {operand(word)!r}"


@pytest.mark.parametrize("word", DOUBLE)
def test_a_word_a_shell_would_split_is_double_quoted(word):
    assert operand(word) == f'"{word}"', f"{word!r} rendered {operand(word)!r}"


@pytest.mark.parametrize("word", SINGLE)
def test_a_word_special_between_double_quotes_is_single_quoted(word):
    assert operand(word) == shlex.quote(word), f"{word!r} rendered {operand(word)!r}, expected {shlex.quote(word)!r}"


@pytest.mark.parametrize("word", BARE + DOUBLE + SINGLE)
def test_every_operand_reads_back_as_the_one_word(word):
    for render in (operand, quoted):
        line = f"tessr adopt {render(word)} --plan"
        assert shlex.split(line) == ["tessr", "adopt", word, "--plan"], (render.__name__, word, line, shlex.split(line))


@pytest.mark.parametrize("word", ["a\tb", "a\nb", "a\u0085b", "a\udcffb"], ids=ascii)
def test_no_command_holds_a_word_that_a_line_cannot_show(word):
    # refs: ADR-26.2.24
    for render in (operand, quoted):
        assert worded(f"tessr adopt {render(word)} --plan") == (
            "rename what is written above with an escape, then run the command again")


@pytest.mark.parametrize("word", BARE)
def test_quoted_quotes_even_a_bare_word(word):
    assert quoted(word) == f'"{word}"', f"{word!r} rendered {quoted(word)!r}"


@pytest.mark.parametrize(("text", "written"), [
    ("cahce", '"cahce"'), ("Field notes", '"Field notes"'), ("it's", '"it\'s"'), ("Décisions", '"Décisions"'),
    ('say "x"', '"say \\"x\\""'), ("a\\b", '"a\\\\b"'), ("a\tb\n", '"a\\tb\\n"'), ("\x01", '"\\x01"'),
    ("\udcff", '"\\udcff"'), ("", '""'),
])
def test_a_quoted_value_stands_between_double_quotes_on_one_line(text, written):
    """A message quotes a value between double quotes, whatever it holds: never between single quotes, a
    double quote and a backslash escaped, and a character that is not printable written as its escape, so a value
    read from a file never breaks the message's one line."""
    assert literal(text) == written, f"{text!r} rendered {literal(text)}, expected {written}"
    assert "\n" not in literal(text) and literal(text).isprintable(), literal(text)


@pytest.mark.parametrize(("value", "written"), [
    ("adx", '"adx"'), (None, "null"), (True, "true"), (7, "7"), (-1.5, "-1.5"), (["a", 1], '["a", 1]'),
    ({"max_results": "x"}, '{"max_results": "x"}'),
])
def test_a_sent_value_is_written_as_a_string_in_double_quotes_or_as_json(value, written):
    assert sent(value) == written, f"{value!r} rendered {sent(value)}, expected {written}"


SOURCE = Path(__file__).resolve().parents[2] / "src" / "tessr"
PYTHONS_OWN = {
    "foundation/deal/_exceptions.py": "the copy of deal: the arguments of a broken contract, which a defect's report shows",
    "documents/forms.py": "a form's digest hashes its label rules as Python writes them; no reader sees that text",
    "documents/rows.py": "a row form's digest, likewise",
    "doors/manual.py": "a manual page's defects, read by the page's writer through the manual's replay",
}
"""The files that write a value as Python's `repr` does outside a message a user reads, each with what that text
is."""
INVARIANTS = frozenset({"ValueError"})
"""The exceptions that state a defect of the package itself, raised while it loads or by a caller inside it: their
text is a developer's, in a traceback."""


def pythons_quotes(path: Path) -> list[tuple[int, str]]:
    """Where `path` writes a value as Python quotes it, line and what: a `!r` conversion or a `repr()` call, which put
    a string between single quotes, and a formatted value an f-string sets between single quotes itself; those inside
    a `raise` of an invariant's exception (`INVARIANTS`) aside."""
    tree = ast.parse(path.read_text("utf-8"))
    inside: dict[ast.AST, ast.AST] = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def invariant(node: ast.AST) -> bool:
        while node in inside:
            node = inside[node]
            if isinstance(node, ast.Raise):
                raised = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                return isinstance(raised, ast.Name) and raised.id in INVARIANTS
        return False

    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FormattedValue) and node.conversion == ord("r"):
            what = "a !r conversion"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "repr":
            what = "a repr() call"
        elif isinstance(node, ast.JoinedStr) and "'{}'" in "".join(
                part.value if isinstance(part, ast.Constant) else "{}" for part in node.values):
            what = "a value between single quotes"
        else:
            continue
        if not invariant(node):
            found.append((node.lineno, what))
    return found


def test_no_message_quotes_a_value_as_python_does():
    """One quoting style for a value in a message: double quotes, written by the message itself, by
    `literal` for a value read from a file, or by `sent` for one a request gave. Python's own quoting, single quotes
    around a string, is written by no file of the package but those of `PYTHONS_OWN`, which the scan must find doing
    so: it reads them."""
    found = {path.relative_to(SOURCE).as_posix(): pythons_quotes(path) for path in sorted(SOURCE.rglob("*.py"))}
    assert len(found) > 60, f"the scan read {len(found)} files of {SOURCE}"
    assert sorted(file for file in found if found[file]) == sorted(PYTHONS_OWN), "\n".join(
        f"tessr/{file}:{line}: {what}" for file, places in found.items() if file not in PYTHONS_OWN
        for line, what in places) or f"a file of PYTHONS_OWN no longer quotes as Python does: {sorted(PYTHONS_OWN)}"


CAPITAL = re.compile(r"\b(?:Address(?:es)?|Citations?)\b")
CATALOGUE = "foundation/errors.py"
"""The file of the catalogue, whose explanations `tessr explain` prints: prose, where a declared name takes its capital
as it does in the guide (ADR-23.2.5.1)."""
README = "kb/readme.py"
"""The file of the paragraphs a Knowledge base file's `README.md` carries for the agent that reads it (ADR-30.2.3):
prose too, where a declared name takes its capital."""
PROSE = frozenset({CATALOGUE, README})


def strings(path: Path) -> list[tuple[int, str]]:
    """Each string of `path` that is no docstring, with its line: a string that is a statement of its own is a
    docstring, a module's, a function's or a constant's."""
    tree = ast.parse(path.read_text("utf-8"))
    docstrings = {id(node.value) for node in ast.walk(tree)
                  if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]


def capitals(path: Path) -> list[tuple[int, str]]:
    """Each string of `path` that is no docstring and writes "Address" or "Citation" with a capital, with its line."""
    return [(line, text) for line, text in strings(path) if CAPITAL.search(text)]


def test_no_message_writes_address_or_citation_with_a_capital():
    """A message writes "address" and "citation" in lower case, as it writes "registry", "ledger" and "entry": one
    case for one word, whichever refusal says it. The catalogue's explanations are prose and keep the capital, which
    the scan must find there, as in the paragraphs of a Knowledge base file's `README.md`: it reads them."""
    found = {path.relative_to(SOURCE).as_posix(): capitals(path) for path in sorted(SOURCE.rglob("*.py"))}
    assert len(found) > 60 and all(found[file] for file in PROSE), \
        f"the scan read {len(found)} files and one of {sorted(PROSE)} holds no capital"
    assert [f"tessr/{file}:{line}: {text!r}" for file, places in found.items() if file not in PROSE
            for line, text in places] == []


UNQUOTED_LINE = re.compile(r"\bline drafting\b")
"""The Moves file's line `drafting` named with no quotes: on a terminal, where no code span marks it, "the line drafting"
reads as a noun phrase."""


def test_every_message_quotes_the_line_drafting():
    """A message names the Moves file's line as it quotes any value it read, between double quotes: `the line
    "drafting"` (ADR-34.2.11.3). The scan reads every string of the package that is no docstring, the catalogue's
    explanations and the commands' helps included, and must find the quoted form: it reads them."""
    texts = [(path.relative_to(SOURCE).as_posix(), line, text) for path in sorted(SOURCE.rglob("*.py"))
             for line, text in strings(path)]
    assert any('line "drafting"' in text for _, _, text in texts), f"the scan read {len(texts)} strings of {SOURCE}"
    assert [f"tessr/{file}:{line}: {text!r}" for file, line, text in texts if UNQUOTED_LINE.search(text)] == []


GIT_SAID = "git: 'remote-nosuch' is not a git command. See 'git --help'."
"""What git 2.43 prints, on one line, when `tessr mint` fetches from a remote of an unknown transport (`nosuch://x`): a
text ending in a period that E-ALLOC-REMOTE carries as `found`, as git's text, to the CLI."""


@pytest.mark.parametrize("found", [GIT_SAID, GIT_SAID.removesuffix(".")])
def test_the_first_line_ends_with_one_period_whatever_found_ends_with(found):
    diagnostic = Diagnostic("E-ALLOC-REMOTE", "origin", "fetching the counter refs failed",
                            "a reachable remote that accepts refs/tessera/*", found, "pass --provisional")
    first = diagnostic.render().splitlines()[0]
    assert first == ("tessr: error[E-ALLOC-REMOTE]: origin: fetching the counter refs failed; expected a reachable "
                     "remote that accepts refs/tessera/*, found git: 'remote-nosuch' is not a git command. "
                     "See 'git --help'."), first
