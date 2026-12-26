"""`tessr find` (ADR-36): one Registry a query, narrowed in four stages by what its configuration declares, or every
Registry for words or a pattern alone (ADR-36.2.1), each hit answered in its node with its Registry, its Address, its
state, its successor and its declared field values.

- **The query** (`parsed`) is read against the declarations alone, the rows `kinds` answers: a Registry, a field, a
  value, an operator or a section they do not declare is refused before any Entry is read (ADR-36.2.8), and so is a
  pattern outside the dialect (`foundation.pattern`). One parser serves every door.
- **The source** (`Source`) is what `find` reads of a Judged tree: the entries of one Registry, each with its parts,
  their passages and the values of its declared fields, and the counts the passage score weighs by. A clone answers it
  from its graph (`parts.Cloned`); nothing here reads git, a file or a configuration, so the same lines serve another
  source of the same records (ADR-30.2.6).
- **The four stages** (`_Run`): the Registry form keeps entries by number and title; the Document form keeps parts by
  section, heading, depth and kind; the Entry shape and the Ledger keep parts by a declared field's value, the state
  and the successor; the content keeps passages by words or one pattern. Each written filter leaves one row of counts.
- **The work budget** (`BUDGET`): before any pattern is matched, the bytes each pattern would read are counted as if
  no pattern had kept anything out, each times its pattern's expanded size; a sum over the budget is refused
  `E-FIND-BUDGET`.
- **Order and bounds** (`listed`, `page`, ADR-36.2.7): words are ranked by the count of the query's words a passage
  holds, then by the passage score, then in Address order; everything else stands in Address order. Across
  registries, Address order takes them in the order `kinds` lists them, then each one's numbers, then the bytes. The
  results, the bytes of one hit, the bytes of an answer and the passages of one Entry in rank order are each bounded,
  each cut a Truncation record.

The answer is a function of the source's records, the query and the caps: integers, bytes and exact fractions, no
clock, no order of a hash table, no floating-point number and no table of Unicode but the pinned one the slug
reads."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, replace
from typing import Any, Callable, Protocol, Sequence

from .. import quantity
from ..documents import address as grammar
from ..documents.markdown import SourceLine
from ..documents.passages import Passage, Weights, terms, text_of
from ..documents.shapes import ADDRESSES, DATE, ENUM, GRANTED, HEADINGS_CLOSED, TEXT, is_date
from ..foundation.errors import TesseraError, fail, in_next, listed_in_next, operand, sent
from ..foundation.numbers import number_of
from ..foundation.pattern import DIALECT, SIZE_MAX, Pattern, PatternError, compiled
from ..foundation.scope import SCOPE_NAME
from ..foundation.slug import nfc, slug
from ..foundation.wire import FIND_KINDS, FIND_LEDGER_NAMES, FIND_ORDERS

RESULTS = 12
"""The hits of one answer, by default."""
LIST_RESULTS = 100
"""The hits of one answer under `--list`, by default."""
RESULTS_MAX = 100
"""The most hits `--max-results` asks for."""
HIT_BYTES = 1500
"""The most bytes of one hit's text; a longer passage is cut to whole lines around its first matching line."""
ANSWER_BYTES = 12000
"""The most bytes of the hits' text in one answer, by default."""
ANSWER_BYTES_MAX = RESULTS_MAX * HIT_BYTES
"""The most `--max-bytes` asks for: what `RESULTS_MAX` hits hold at `HIT_BYTES` each."""
ENTRY_PASSAGES = 3
"""The most passages of one Entry that enter the list in rank order."""
BUDGET = 1 << 26
"""The work budget of one query (ADR-30.2.6): the most its patterns may be asked to do, counted as the bytes each
would read times its expanded size, 67 108 864. The matcher's steps never pass that product (`pattern.Pattern.steps`),
so no query runs the matcher longer than the budget allows; measured on the desk that built it (WSL2, Python 3.12.3,
2026-12-13), the slowest pattern found took 0.21 µs a unit, 14 s for the whole budget."""

KINDS = FIND_KINDS
ENTRY, HEADING, ITEM = KINDS
ORDERS = FIND_ORDERS
RANK, BY_ADDRESS = ORDERS
LEDGER_NAMES = FIND_LEDGER_NAMES
STATE, SUPERSEDED_BY = LEDGER_NAMES
"""The two names every Registry takes in a predicate, read from its Ledger; a declared field's name begins with an
upper-case letter (UGD-14.2), so neither collides with one."""
ACTIVE = "active"
ENDED = ("retired", "released", "removed")
"""The states an Entry that is not `active` has, in the Ledger and in a tree alike."""
STATES = (ACTIVE, "bound", "followed", "relinked", "other-kind", "pending", "unbound", *ENDED)
"""What a predicate on `state` compares with: the Ledger's four states and the tree's nine (UGD-9.1), each once."""
TABLE_ROWS = "table"
WRITTEN, NOT_WRITTEN = "written", "not written"
EQUALITY = ("=", "!=")
ORDERING = ("<", "<=", ">", ">=")
MEMBERSHIP = "in"
CITES = "cites"
MATCHING = ("~", "!~")
_SIGNS = ("!=", "<=", ">=", "!~", "=", "<", ">", "~")
_WORDS = (MEMBERSHIP, CITES)
FORMS = "<name> <operator> <value>, <name> (the field is written) or !<name> (the field is not written)"
LOCATION = "tessr find"
EVERY_OPTION = "--every-registry"
"""The command line's option of a query of every Registry (ADR-36.2.1): with it, every operand is a word."""
EVERY_FILTER = "every registry"
"""The filter of the first row of a query of every Registry (ADR-36.2.1)."""
DECLARING = ("n", "title", "section", "heading", "depth", "kind", "where")
"""The filters of stages 1 to 3, each read against one Registry's declarations, in the order a refusal names the
first written, with their command line's option (`--<name>`)."""


# -- the records a source answers ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Field:
    """A declared field as an Entry writes it: the value `check` judges (ADR-21.2), whether that value fits its kind,
    and the addresses its value cites."""

    value: str
    fits: bool
    cited: tuple[str, ...] = ()


@dataclass(frozen=True)
class Part:
    """One addressed node of an Entry with its own text (ADR-36.2.2): its Address; its kind, `entry` for the Entry's
    own part; its depth, 0 for the Entry; its title and its declared label, None where it has none; the titles from
    the Entry down to it; the place of its parent among the Entry's parts, None for the Entry; its first line; and
    its passages, in the order of their bytes."""

    address: str
    kind: str
    depth: int
    title: str | None
    label: str | None
    section: tuple[str | None, ...]
    parent: int | None
    line: int
    passages: tuple[Passage, ...]


@dataclass(frozen=True)
class Entry:
    """One allocated number of a Registry, as `list` answers it: its number, Address, state in the tree, successor,
    title and path; its parts, the Entry's own first, in the order of their bytes; the first line of each declared
    field it writes; its file's bytes and lines; and whether those lines are its file's, which a source that serves
    a text cut from its file cannot state (ADR-30.2.5), its hits then naming no lines. An Entry the tree holds no
    text of has no part, no field, no path, no bytes and no lines."""

    number: int
    address: str
    state: str
    superseded_by: str | None
    title: str | None
    path: str | None
    parts: tuple[Part, ...]
    fields: dict[str, Field]
    data: bytes | None
    lines: Sequence[SourceLine] | None
    located: bool = True


class Source(Protocol):
    """What `find` reads of a Judged tree."""

    def entries(self, key: str) -> list[Entry]:
        """The entries of the Registry `key`, by number."""

    def count(self, key: str) -> int:
        """How many entries the Registry `key` holds."""

    def weights(self) -> Weights:
        """The passages of every declared document of the tree, counted for the passage score (ADR-35.2.3)."""

    def holds_path(self, text: str) -> bool:
        """Whether `text` names a file or a folder of the tree."""


# -- refusals ----------------------------------------------------------------------------------------------------

def _refused(code: str, message: str, expected: str, found: str, next_action: str) -> TesseraError:
    return fail(code, LOCATION, message, expected, found, next_action)


def _listed(rows: list[dict[str, Any]]) -> str:
    """The declared registries, each by key and prefix, as a refusal names them."""
    return ", ".join(f"{_declared(row['registry'])} ({_declared(row['prefix'])})" for row in rows)


def _no_registry(rows: list[dict[str, Any]], message: str, found: str, path: bool = False) -> TesseraError:
    """The refusal of a query that names no one declared Registry: its `next:` names the declared ones, each by key
    and prefix, and for a path, that grep searches code and undeclared files."""
    named = f"name one registry: {_listed(rows)}"
    return _refused("E-FIND-REGISTRY", message, "one declared registry, by its key or its prefix", found,
                    f"search code and undeclared files with grep; for a registry, {named}" if path else named)


def _declared(text: str) -> str:
    """A field's name or value in the words of a `next:`."""
    return in_next(text, "<one named above>")


def _field_text(rule: dict[str, Any], name: Callable[[str], str] = str) -> str:
    """A declared field as a refusal names it: its name, its kind, then its values or the registries it cites; each name and
    value as `name` writes it."""
    said = f"{name(rule['name'])} ({name(rule['value'])}"
    if rule["values"]:
        said += f": {', '.join(map(name, rule['values']))}"
    if rule["cites"]:
        said += f", cites {', '.join(map(name, rule['cites']))}"
    return said + ")"


def _pattern(text: str, option: str) -> Pattern:
    """`text` compiled as the pattern of `option`; one outside the dialect or over the size cap is refused
    `E-FIND-PATTERN`, its `next:` naming the dialect, or the cap."""
    try:
        return compiled(text)
    except PatternError as exc:
        over = "expanded size" in exc.reason
        raise _refused("E-FIND-PATTERN", f"the pattern of {option} holds {exc.reason}",
                       f"a pattern whose expanded size is at most {SIZE_MAX}" if over
                       else f"a pattern of the dialect: {DIALECT}", sent(text),
                       f"shorten the pattern or its repeats: its expanded size may be at most {SIZE_MAX}" if over
                       else f"write the pattern with {DIALECT}") from None


# -- ranges ------------------------------------------------------------------------------------------------------

Ranges = tuple[tuple[int, int | None], ...]


def _ranges(text: str, option: str) -> Ranges:
    """`10..20,35,40..` and `..20` as closed ranges of whole numbers, a missing end open; a number is read as a file
    name writes it, so `010` is 10 (ADR-36.2.3). Anything else is refused `E-FIND-RANGE`."""
    def refusal() -> TesseraError:
        return _refused("E-FIND-RANGE", f"{option} holds no ranges of numbers",
                        "numbers and ranges separated by commas: 10..20,35,40.. or ..20", sent(text),
                        f"write {option} as numbers and ranges: {option} 10..20,35,40..")

    def number(digits: str) -> int:
        read = number_of(digits)
        if read is None:
            raise refusal()
        return read

    out = []
    for piece in text.split(","):
        piece = piece.strip()
        low, dots, high = piece.partition("..")
        if not dots:
            out.append((number(low), number(low)))
        elif not low and not high:
            raise refusal()
        else:
            first, last = (number(low) if low else 0), (number(high) if high else None)
            if last is not None and last < first:
                raise refusal()
            out.append((first, last))
    return tuple(out)


def _within(ranges: Ranges, value: int) -> bool:
    return any(low <= value and (high is None or value <= high) for low, high in ranges)


def _count(value: Any, option: str, low: int, high: int | None, default: int) -> int:
    """A whole number an option takes, as an integer or its decimal digits; outside `low` to `high`, or no number,
    it is refused `E-FIND-RANGE`, its `next:` naming the bound."""
    if value is None:
        return default
    read = value if isinstance(value, int) and not isinstance(value, bool) else (
        number_of(value) if isinstance(value, str) else None)
    if read is None or read < low or (high is not None and read > high):
        bound = f"a whole number from {low} to {high}" if high is not None else f"a whole number, {low} or more"
        raise _refused("E-FIND-RANGE", f"{option} is out of range", bound, sent(value),
                       f"write {option} as {bound}")
    return read


# -- predicates --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Predicate:
    """One `--where`: the name it reads, the kind of that name, its operator (`WRITTEN` and `NOT_WRITTEN` for the two
    forms with none) and its value: a string, the strings of `in`, or a compiled pattern."""

    text: str
    name: str
    kind: str
    operator: str
    value: Any = None


def _operators(kind: str, cites: bool) -> tuple[str, ...]:
    if kind in (ENUM, STATE):
        return (*EQUALITY, MEMBERSHIP)
    if kind in (DATE, GRANTED):
        return (*EQUALITY, *ORDERING)
    if kind == ADDRESSES:
        return (CITES,)
    if kind == SUPERSEDED_BY:
        return EQUALITY
    return (CITES, *MATCHING) if cites else MATCHING


def _asked_name(body: str) -> str:
    """The name a predicate on no declared name reads: what stands before its first operator, else the whole of it."""
    cut = len(body)
    for sign in _SIGNS:
        at = body.find(sign)
        if at >= 0:
            cut = min(cut, at)
    for word in _WORDS:
        at = body.find(f" {word} ")
        if at >= 0:
            cut = min(cut, at)
    return body[:cut].strip()


def _predicate(text: str, row: dict[str, Any], rows: list[dict[str, Any]], scope: str | None) -> Predicate:
    """One `--where` read against what the Registry of `row` declares (ADR-36.2.3): its name is the longest declared
    name that opens it, so a name that holds spaces is never split. An Address it compares with, written after
    `scope`, the scope of the repository that declares the Registry, is read bare, and the predicate as if written so
    (`_unscoped`)."""
    key = row["registry"]
    rules = {rule["name"]: rule for rule in row["declared"]["fields"]}
    names = [*rules, *LEDGER_NAMES]

    def where() -> TesseraError:
        return _refused("E-FIND-WHERE", "the predicate does not parse", FORMS, sent(text),
                        f"write the predicate as one of the three forms: {FORMS}")

    written = text.strip()
    negated = written.startswith("!")
    body = written[1:] if negated else written
    if not body.strip():
        raise where()
    name = max((name for name in names if body.startswith(name)
                and (len(body) == len(name) or body[len(name)].isspace() or body[len(name)] in "=!<>~")),
               key=len, default=None)
    if name is None:
        asked = _asked_name(body)
        if not asked:
            raise where()
        spelled = next((name for name in names if name.lower() == asked.lower()), None)
        declared, typed = ("; ".join([*(_field_text(rule, name) for rule in rules.values()), "state", "superseded-by"])
                           for name in (str, _declared))
        if spelled is not None:
            next_action = f"write the name as declared: {_declared(spelled)}"
        elif not rules:
            next_action = (f"{_declared(key)} declares no field, so a predicate reads state or superseded-by alone; to propose a "
                           f"shape from what its documents hold: tessr setup detect {operand(key)} --shape --plan")
        else:
            next_action = f"write a predicate on a declared name: {typed}"
        raise _refused("E-FIND-FIELD", f"{key} declares no field {asked}", f"one of {declared}", sent(asked),
                       next_action)
    rest = body[len(name):].strip()
    kind = name if name in LEDGER_NAMES else rules[name]["value"]
    cites = name not in LEDGER_NAMES and bool(rules[name]["cites"])
    if negated:
        if rest:
            raise where()
        return Predicate(written, name, kind, NOT_WRITTEN)
    if not rest:
        return Predicate(written, name, kind, WRITTEN)
    operator = next((sign for sign in _SIGNS if rest.startswith(sign)), None)
    if operator is None:
        operator = next((word for word in _WORDS if rest.startswith(word)
                         and (len(rest) == len(word) or rest[len(word)].isspace())), None)
    if operator is None:
        raise where()
    value = rest[len(operator):].strip()
    taken = _operators(kind, cites)
    if operator not in taken:
        raise _refused("E-FIND-OP", f"{name} takes no operator {operator}",
                       f"one of {', '.join(taken)}, the operators of {_kind_text(kind, cites)}", sent(operator),
                       f"write the predicate with one of {', '.join(taken)}")
    if not value:
        raise where()
    if operator == CITES or kind == SUPERSEDED_BY:
        bare = _unscoped(name, value, scope, row, rows, None if kind == SUPERSEDED_BY else rules.get(name))
        written, value = written[:len(written) - len(value)] + bare, bare
    return Predicate(written, name, kind, operator, _value(name, kind, operator, value, row, rows, rules.get(name)))


def _unscoped(name: str, value: str, scope: str | None, row: dict[str, Any], rows: list[dict[str, Any]],
              rule: dict[str, Any] | None) -> str:
    """An Address a predicate compares with, as its Registry's repository reads it (ADR-30.2.6): written after
    `scope`, what follows `::`; written after another scope, refused `E-FIND-VALUE`, its `next:` naming the registries
    the field cites (`_cited`) and never the value bare, another repository's number read in this one's registries,
    since a declared field cites the registries of its own repository (ADR-21); else as written."""
    written_scope, separator, rest = value.partition("::")
    if not separator or SCOPE_NAME.match(written_scope) is None:
        return value
    if written_scope == scope:
        return rest
    cited = _cited(row, rows, rule)
    own = f" or after {scope}::" if scope is not None else ""
    raise _refused("E-FIND-VALUE", f"{name} takes no value {value}: a field cites the registries of its own "
                   "repository, never another's", f"{cited}, written bare{own}", sent(value),
                   f"write the value as {_cited(row, rows, rule, _declared)}")


def _kind_text(kind: str, cites: bool) -> str:
    if kind == STATE:
        return "the state"
    if kind == SUPERSEDED_BY:
        return "the successor"
    return f"a field of kind {kind}" + (" that cites" if cites and kind == TEXT else "")


def _cited(row: dict[str, Any], rows: list[dict[str, Any]], rule: dict[str, Any] | None,
           name: Callable[[str], str] = str) -> str:
    """What a value citing an Address is written as: for `superseded-by` (no `rule`), an Entry of the Registry of
    `row`; else an Address of a Registry the field's `cites` lists, every Registry when it lists none; each
    key and prefix as `name` writes it."""
    if rule is None:
        return f"the address of an entry of {name(row['registry'])}, {name(row['prefix'])}-<n>"
    listed = tuple(rule["cites"]) or tuple(other["registry"] for other in rows)
    prefixes = ", ".join(f"{name(other['prefix'])}-<n>" for other in rows if other["registry"] in listed)
    return f"an address of {', '.join(map(name, listed))}: {prefixes}"


def _value(name: str, kind: str, operator: str, value: str, row: dict[str, Any], rows: list[dict[str, Any]],
           rule: dict[str, Any] | None) -> Any:
    """A predicate's value, checked against the declaration: one outside a declared enum, no date, an Address of a
    Registry the field's `cites` does not list, or no state, is refused `E-FIND-VALUE`, naming the declared values."""
    def refusal(expected: str, typed: str | None = None) -> TesseraError:
        return _refused("E-FIND-VALUE", f"{name} takes no value {value}", expected, sent(value),
                        f"write the value as {typed or expected}")

    if operator in MATCHING:
        return _pattern(value, f"--where {name} {operator}")
    if kind in (ENUM, STATE):
        allowed = STATES if kind == STATE else tuple(rule["values"])
        expected = f"one of {', '.join(allowed)}"
        asked = tuple(piece.strip() for piece in value.split(",")) if operator == MEMBERSHIP else (value,)
        if any(piece not in allowed for piece in asked):
            raise refusal(expected, f"one of {', '.join(map(_declared, allowed))}")
        return asked if operator == MEMBERSHIP else value
    if kind in (DATE, GRANTED):
        if not is_date(value):
            raise refusal("a calendar date YYYY-MM-DD")
        return value
    parsed = grammar.parse(value)
    owner = next((other for other in rows if parsed is not None and other["prefix"] == parsed.prefix), None)
    if kind == SUPERSEDED_BY:
        if owner is None or owner["registry"] != row["registry"] or parsed.segments:
            raise refusal(_cited(row, rows, None), _cited(row, rows, None, _declared))
        return value
    listed = tuple(rule["cites"]) or tuple(other["registry"] for other in rows)
    if owner is None or owner["registry"] not in listed:
        raise refusal(_cited(row, rows, rule), _cited(row, rows, rule, _declared))
    return value


# -- the query ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Word:
    """One word of the query: as written; its bytes to look for, lowered under smart case, each run of white space
    one space; and whether it ignores ASCII case."""

    written: str
    sought: bytes
    fold: bool
    phrase: bool


@dataclass(frozen=True)
class Section:
    """One `--section`: `selector`, what follows the id in the Address of the node it names, or the title of a
    declared section that declares no label; `rule`, the place of that section among the declared ones, None for a
    selector of an Address. A declared title whose section declares a label is read as that label, so the two
    spellings of one section are one filter."""

    selector: str
    rule: int | None


@dataclass(frozen=True)
class Query:
    """A query read against the declarations, each filter None or empty where it is not written. `row` is None for a
    plan of every Registry, and for a query of words or a pattern alone over every Registry (`every`)."""

    row: dict[str, Any] | None
    numbers: Ranges | None = None
    numbers_text: str = ""
    title: Pattern | None = None
    sections: tuple[Section, ...] = ()
    heading: Pattern | None = None
    depths: Ranges | None = None
    depths_text: str = ""
    kinds: tuple[str, ...] = ()
    predicates: tuple[Predicate, ...] = ()
    words: tuple[Word, ...] = ()
    regex: Pattern | None = None
    any: bool = False
    plan: bool = False
    listed: bool = False
    order: str = BY_ADDRESS
    offset: int = 0
    max_results: int = RESULTS
    max_bytes: int = ANSWER_BYTES
    every: bool = False

    @property
    def key(self) -> str:
        return self.row["registry"]

    def command(self, **changed: Any) -> str:
        """The query as a command line a shell reads back, with `registry`, `numbers_text`, `order` or `any` changed:
        what a `next` names. A query of every Registry is written `--every-registry` unless `registry` names one."""
        numbers = changed.get("numbers_text", self.numbers_text)
        order = changed.get("order")
        words = [word.written for word in self.words]
        registry = changed.get("registry", self.key if self.row is not None else None)
        said = ["tessr", "find", registry if registry is not None else EVERY_OPTION]
        said += ["--n", numbers] if numbers else []
        said += ["--title", self.title.source] if self.title is not None else []
        for section in self.sections:
            said += ["--section", section.selector]
        said += ["--heading", self.heading.source] if self.heading is not None else []
        said += ["--depth", self.depths_text] if self.depths_text else []
        for kind in self.kinds:
            said += ["--kind", kind]
        for predicate in self.predicates:
            said += ["--where", predicate.text]
        said += ["--regex", self.regex.source] if self.regex is not None else []
        said += ["--order", order] if order is not None else []
        said += ["--any"] if changed.get("any", self.any) else []
        said += ["--"] if any(word.startswith("-") for word in words) else []
        return " ".join(operand(word) for word in [*said, *words])


def _collapsed(raw: bytes) -> bytes:
    """`raw` with each run of ASCII white space written as one space, the runs at its two ends included."""
    pieces = raw.split()
    if not pieces:
        return b" " if raw else b""
    head = b" " if raw[:1].isspace() else b""
    tail = b" " if raw[-1:].isspace() else b""
    return head + b" ".join(pieces) + tail


def _word(written: str) -> Word:
    try:
        raw = written.encode("utf-8")
    except UnicodeEncodeError:
        raw = b""
    if not raw.strip():
        raise _refused("E-FIND-QUERY", "a word of the query holds no character", "words that each hold a character",
                       sent(written), "write each word with a character, or leave it out")
    fold = not any(65 <= byte <= 90 for byte in raw)
    phrase = len(raw.split()) > 1 or raw != raw.strip()
    return Word(written, _collapsed(raw) if phrase else raw, fold, phrase)


def _registry(asked: Any, rows: list[dict[str, Any]], source: Source) -> dict[str, Any] | None:
    """The row of the Registry a query names by its key or its prefix, None when it names none, which `parsed` judges;
    a second Registry, an undeclared key and a path are refused `E-FIND-REGISTRY` (ADR-36.2.8)."""
    if asked is None or asked == "":
        return None
    if not isinstance(asked, str):
        raise _no_registry(rows, "a query reads one registry", sent(asked))
    found = next((row for row in rows if asked in (row["registry"], row["prefix"])), None)
    if found is not None:
        return found
    if "," in asked:
        raise _no_registry(rows, "a query reads one registry, and names several", sent(asked))
    if "/" in asked or "\\" in asked or asked.startswith(".") or source.holds_path(asked):
        raise _no_registry(rows, f"{asked} is a path, and a query reads a registry", sent(asked), path=True)
    raise _no_registry(rows, f"no registry {asked} is declared", sent(asked))


def _sections(asked: list[str], row: dict[str, Any], slugs: str) -> tuple[Section, ...]:
    """The `--section` selectors read against the declared sections: a selector that is a declared title stands for
    that section; under a closed shape, one whose first component is neither a declared label nor the slug of a
    declared title is refused `E-FIND-SECTION`, naming the declared sections."""
    declared = row["declared"]
    rules = declared["sections"]
    titles = {rule["title"]: at for at, rule in enumerate(rules) if rule["title"] is not None}
    firsts = {rule["label"] for rule in rules if rule["label"] is not None} | {
        slug(rule["title"], slugs) for rule in rules if rule["title"] is not None}
    out = []
    for selector in asked:
        if selector in titles:
            label = rules[titles[selector]]["label"]
            out.append(Section(selector, titles[selector]) if label is None else Section(label, None))
            continue
        if declared["headings"] == HEADINGS_CLOSED and selector.split(".", 1)[0] not in firsts:
            sections = [" ".join(part for part in (rule["label"], rule["title"]) if part is not None) for rule in rules]
            named = ", ".join(sections)
            raise _refused("E-FIND-SECTION", f"{row['registry']} declares no section {selector}",
                           f"one of its declared sections, since its headings are closed: {named}", sent(selector),
                           f"write --section with a declared section: {listed_in_next(sections, 'section')}")
        out.append(Section(selector, None))
    return tuple(out)


def _strings(value: Any, option: str) -> list[str]:
    """A repeated option's values: a list of strings, or none."""
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _refused("E-FIND-QUERY", f"{option} is no list of strings", "a list of strings", sent(value),
                       f"send {option} as a list of strings")
    return value


def _string(value: Any, option: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise _refused("E-FIND-QUERY", f"{option} is no string", "a string", sent(value),
                       f"send {option} as a string")
    return value


def parsed(body: dict[str, Any], rows: list[dict[str, Any]], slugs: str, source: Source,
           scope: str | None = None) -> Query:
    """The query of a request's `body`, read against `rows`, the rows `kinds` answers, in the order of its stages:
    the first thing a declaration proves empty or malformed is refused, before any Entry is read. A query that names no
    Registry reads every one when it writes words or a pattern, and is then refused a filter of stages 1 to 3, which
    reads one Registry's declarations (ADR-36.2.1); with neither, it is a plan of every Registry, or refused.
    `scope`, the scope of the repository that declares the rows: an Address of a `where` value written after it is
    read bare."""
    plan, listed = body.get("plan") is True, body.get("list") is True
    row = _registry(body.get("registry"), rows, source)
    words = body.get("words")
    if isinstance(words, str):
        try:
            words = shlex.split(words)
        except ValueError:
            raise _refused("E-FIND-QUERY", "the words hold a quote that nothing closes",
                           "words separated by white space, a phrase between quotes", sent(words),
                           "close the quote, or send words as a list of strings") from None
    words = _strings(words, "words")
    filters = {name: body.get(name) for name in (*DECLARING, "regex")}
    if row is None:
        declaring = next((name for name in DECLARING if filters[name] not in (None, [], "")), None)
        if declaring is not None:
            raise _no_registry(rows, f"--{declaring} reads one registry's declarations, and no registry is named",
                               f"no registry, with --{declaring}")
        if not words and filters["regex"] in (None, ""):
            if plan:
                return Query(None, plan=True)
            raise _no_registry(rows, "a query reads one registry, or every registry for words or a pattern, and "
                               "names no registry and no word", "no registry and no word")
    key = row["registry"] if row is not None else None
    table = row is not None and (row["declared"]["rows"] or {}).get("on") == TABLE_ROWS
    numbers_text = _string(filters["n"], "n") or ""
    numbers = _ranges(numbers_text, "--n") if numbers_text else None
    title = _string(filters["title"], "title")
    sections_asked = _strings(filters["section"], "section")
    heading = _string(filters["heading"], "heading")
    depths_text = _string(filters["depth"], "depth") or ""
    kinds = tuple(_strings(filters["kind"], "kind"))
    second = next((name for name, value in (("--section", sections_asked), ("--heading", heading),
                                             ("--depth", depths_text), ("--kind", kinds)) if value), None)
    if table and second is not None:
        raise _refused("E-FIND-SECTION", f"an entry of {key} is a table row, which holds no part below it",
                       "no filter of the Document form: a row is one node", second,
                       f"leave {second} out: a row is one node")
    for kind in kinds:
        if kind not in KINDS:
            raise _refused("E-FIND-KIND", f"{kind} is no kind of part", f"one of {', '.join(KINDS)}", sent(kind),
                           f"write --kind as one of {', '.join(KINDS)}")
    title_pattern = _pattern(title, "--title") if title is not None else None
    sections = _sections(sections_asked, row, slugs) if row is not None else ()
    heading_pattern = _pattern(heading, "--heading") if heading is not None else None
    depths = _ranges(depths_text, "--depth") if depths_text else None
    predicates = tuple(_predicate(text, row, rows, scope) for text in _strings(filters["where"], "where"))
    regex = _string(filters["regex"], "regex")
    if regex is not None and words:
        raise _refused("E-FIND-QUERY", "a query takes words or one pattern, and holds both",
                       "words, or --regex with no word", f"--regex with {quantity(len(words), 'word', 'words')}",
                       "leave the words out, or --regex")
    any_word = body.get("any") is True
    if any_word and not words:
        raise _refused("E-FIND-QUERY", "--any keeps a passage that holds one of the words, and no word is written",
                       "--any with words", "--any with no word", "write the words, or leave --any out")
    order = _string(body.get("order"), "order")
    if order is not None and order not in ORDERS:
        raise _refused("E-FIND-ORDER", f"{order} is no order", f"one of {', '.join(ORDERS)}", sent(order),
                       f"write --order as one of {', '.join(ORDERS)}")
    if order == RANK and not words:
        raise _refused("E-FIND-ORDER", "only words are ranked, and no word is written", "--order rank with words",
                       "--order rank with no word", "write the words, or leave --order out")
    regex_pattern = _pattern(regex, "--regex") if regex is not None else None
    return Query(row, numbers, numbers_text, title_pattern, sections, heading_pattern, depths, depths_text, kinds,
                 predicates, tuple(_word(word) for word in words), regex_pattern, any_word, plan, listed,
                 order or (RANK if words else BY_ADDRESS),
                 _count(body.get("offset"), "--offset", 0, None, 0),
                 _count(body.get("max_results"), "--max-results", 1, RESULTS_MAX,
                        LIST_RESULTS if listed else RESULTS),
                 _count(body.get("max_bytes"), "--max-bytes", HIT_BYTES, ANSWER_BYTES_MAX, ANSWER_BYTES),
                 every=row is None)


# -- the four stages ---------------------------------------------------------------------------------------------

Kept = list[tuple[Entry, int]]
"""The parts a stage keeps: each an Entry and the place of the part among its parts, in Address order."""


@dataclass
class _Found:
    """One passage the content stage keeps: its Entry, the place of its part, the passage, and the words it holds, in
    the query's order."""

    entry: Entry
    part: int
    passage: Passage
    matched: tuple[str, ...]


def _raw(entry: Entry, passage: Passage) -> bytes:
    return entry.data[passage.start:passage.end]


def _holds(word: Word, raw: bytes, lowered: bytes, collapsed: Callable[[bool], bytes]) -> bool:
    """Whether a passage holds `word`: anywhere in its bytes, by smart case; a phrase with each of its runs of white
    space matching any run of the passage."""
    if word.phrase:
        return word.sought in collapsed(word.fold)
    return word.sought in (lowered if word.fold else raw)


class _Run:
    """One pass of a query over the entries of its Registry, or of every Registry (`registries`, each key with its
    entries, in the order `kinds` lists them). `dry`: every pattern keeps everything and matches nothing, and `work`
    sums, for each, the bytes it would read times its expanded size (the work budget). A dry run reads no byte of a
    passage: a passage's size is its bounds' (AC-580), and words, no pattern, are not matched."""

    def __init__(self, query: Query, registries: list[tuple[str, list[Entry]]], dry: bool):
        self.query, self.dry = query, dry
        self.entries = [entry for _, entries in registries for entry in entries]
        self.places = {id(entry): (place, key) for place, (key, entries) in enumerate(registries)
                       for entry in entries}
        """Each Entry's Registry, by the Entry's identity: its place among the registries, and its key."""
        self.work = 0
        self.rows: list[dict[str, Any]] = []
        self.found: list[_Found] | None = None

    def matches(self, pattern: Pattern, text: bytes) -> bool:
        if self.dry:
            self.work += len(text) * pattern.size
            return True
        return pattern.matches_a_line(text)

    def row(self, stage: int, said: str, kept: Kept, **counted: Any) -> None:
        self.rows.append({"stage": stage, "filter": said, "entries": len({id(entry) for entry, _ in kept}),
                          "parts": len(kept),
                          "passages": sum(len(entry.parts[part].passages) for entry, part in kept), **counted})

    def run(self) -> Kept:
        query = self.query
        kept: Kept = [(entry, at) for entry in self.entries for at in range(len(entry.parts))]
        states: dict[str, int] = {}
        for entry in self.entries:
            states[entry.state] = states.get(entry.state, 0) + 1
        self.row(0, EVERY_FILTER if query.every else f"registry {query.key}", kept, by_state=states)
        self.rows[0]["entries"] = len(self.entries)
        if query.numbers is not None:
            kept = [(entry, at) for entry, at in kept if _within(query.numbers, entry.number)]
            self.row(1, f"--n {query.numbers_text}", kept)
        if query.title is not None:
            untitled = len({entry.number for entry, _ in kept if entry.title is None})
            titled: dict[int, bool] = {}
            for entry, _ in kept:
                if entry.number not in titled:
                    titled[entry.number] = entry.title is not None and self.matches(
                        query.title, entry.title.encode("utf-8"))
            kept = [(entry, at) for entry, at in kept if titled[entry.number]]
            self.row(1, f"--title {query.title.source}", kept, untitled=untitled)
        if query.sections:
            kept = self.under(kept, self.selected)
            self.row(2, " ".join(f"--section {section.selector}" for section in query.sections), kept)
        if query.heading is not None:
            kept = self.under(kept, lambda entry, part: part.kind == HEADING and part.title is not None
                              and self.matches(query.heading, part.title.encode("utf-8")))
            self.row(2, f"--heading {query.heading.source}", kept)
        if query.depths is not None:
            kept = [(entry, at) for entry, at in kept if _within(query.depths, entry.parts[at].depth)]
            self.row(2, f"--depth {query.depths_text}", kept)
        if query.kinds:
            kept = [(entry, at) for entry, at in kept if entry.parts[at].kind in query.kinds]
            self.row(2, " ".join(f"--kind {kind}" for kind in query.kinds), kept)
        for predicate in query.predicates:
            unwritten = sum(1 for entry, _ in kept if not self.writes(entry, predicate))
            off_shape = sum(1 for entry, _ in kept if predicate.name in entry.fields
                            and not entry.fields[predicate.name].fits)
            kept = [(entry, at) for entry, at in kept if self.satisfies(entry, predicate)]
            self.row(3, f"--where {predicate.text}", kept, not_written=unwritten, off_shape=off_shape)
        if query.words:
            kept = self.worded(kept)
        elif query.regex is not None:
            kept = self.patterned(kept)
        return kept

    def selected(self, entry: Entry, part: Part) -> bool:
        """Whether a `--section` names `part`: the part whose Address the selector ends, or the direct child heading
        that bears the title of a declared section with no label."""
        rules = self.query.row["declared"]["sections"]
        for section in self.query.sections:
            if section.rule is None:
                if part.address == f"{entry.address}.{section.selector}":
                    return True
            elif (part.kind == HEADING and part.depth == 1 and part.title is not None
                    and nfc(part.title) == nfc(rules[section.rule]["title"])):
                return True
        return False

    @staticmethod
    def under(kept: Kept, named: Callable[[Entry, Part], bool]) -> Kept:
        """The parts of `kept` that `named` names, with everything under them."""
        out: Kept = []
        inside: dict[int, set[int]] = {}
        for entry, at in kept:
            held = inside.get(entry.number)
            if held is None:
                held = inside[entry.number] = set()
                for place, part in enumerate(entry.parts):
                    if part.parent in held or named(entry, part):
                        held.add(place)
            if at in held:
                out.append((entry, at))
        return out

    @staticmethod
    def writes(entry: Entry, predicate: Predicate) -> bool:
        if predicate.name == STATE:
            return True
        if predicate.name == SUPERSEDED_BY:
            return entry.superseded_by is not None
        return predicate.name in entry.fields

    def satisfies(self, entry: Entry, predicate: Predicate) -> bool:
        """Whether an Entry's value satisfies `predicate`; a part's value is its Entry's (ADR-36.2.3). A field not
        written satisfies `!=`, `!~` and the not-written form, and nothing else."""
        operator, wanted = predicate.operator, predicate.value
        if operator == WRITTEN:
            return self.writes(entry, predicate)
        if operator == NOT_WRITTEN:
            return not self.writes(entry, predicate)
        if predicate.name == STATE:
            def holds(value: str) -> bool:
                return entry.state not in ENDED if value == ACTIVE else entry.state == value
            if operator == MEMBERSHIP:
                return any(holds(value) for value in wanted)
            return holds(wanted) == (operator == "=")
        if predicate.name == SUPERSEDED_BY:
            return (entry.superseded_by == wanted) == (operator == "=")
        written = entry.fields.get(predicate.name)
        if written is None:
            return operator in ("!=", "!~")
        value = written.value
        if operator == "=":
            return value == wanted
        if operator == "!=":
            return value != wanted
        if operator == MEMBERSHIP:
            return value in wanted
        if operator == CITES:
            return any(cited == wanted or cited.startswith(wanted + ".") for cited in written.cited)
        if operator in MATCHING:
            held = self.matches(wanted, value.encode("utf-8"))
            return self.dry or held == (operator == "~")
        if not is_date(value):
            return False
        return {"<": value < wanted, "<=": value <= wanted, ">": value > wanted, ">=": value >= wanted}[operator]

    def worded(self, kept: Kept) -> Kept:
        """Stage 4 by words: the passages that hold every word, or one under `--any`, and their row; in a dry run,
        every passage, none read."""
        if self.dry:
            return kept
        query = self.query
        per_word = {word.written: 0 for word in query.words}
        holding = 0
        found: list[_Found] = []
        for entry, at in kept:
            for passage in entry.parts[at].passages:
                raw = _raw(entry, passage)
                lowered = raw.lower()
                collapses: dict[bool, bytes] = {}

                def collapsed(fold: bool) -> bytes:
                    if fold not in collapses:
                        collapses[fold] = _collapsed(lowered if fold else raw)
                    return collapses[fold]

                matched = tuple(word.written for word in query.words if _holds(word, raw, lowered, collapsed))
                for written in dict.fromkeys(matched):
                    per_word[written] += 1
                holding += 1 if matched else 0
                if matched and (query.any or len(matched) == len(query.words)):
                    found.append(_Found(entry, at, passage, matched))
        self.found = found
        return self.content_row(" ".join(operand(word.written) for word in query.words)
                                + (" --any" if query.any else ""), found, any_word=holding, per_word=per_word)

    def patterned(self, kept: Kept) -> Kept:
        """Stage 4 by one pattern: the passages one of whose lines matches; in a dry run, every passage, its size
        weighed from its bounds and none read."""
        if self.dry:
            self.work += self.query.regex.size * sum(passage.end - passage.start for entry, at in kept
                                                     for passage in entry.parts[at].passages)
            return kept
        found = [_Found(entry, at, passage, ()) for entry, at in kept for passage in entry.parts[at].passages
                 if self.matches(self.query.regex, _raw(entry, passage))]
        self.found = found
        return self.content_row(f"--regex {self.query.regex.source}", found)

    def content_row(self, said: str, found: list[_Found], **counted: Any) -> Kept:
        parts: Kept = []
        for item in found:
            if not parts or parts[-1][0] is not item.entry or parts[-1][1] != item.part:
                parts.append((item.entry, item.part))
        self.rows.append({"stage": 4, "filter": said, "entries": len({id(entry) for entry, _ in parts}),
                          "parts": len(parts), "passages": len(found), **counted})
        return parts


# -- the answer --------------------------------------------------------------------------------------------------

def _first_match(query: Query, entry: Entry, passage: Passage) -> int:
    """The place, among a passage's lines, of the first that holds a word of the query, the first piece of a phrase,
    or a match of its pattern; 0 where none does, and for a query with no content."""
    lines = entry.lines[passage.first - 1:passage.last]
    for at, line in enumerate(lines):
        raw = entry.data[line.start:line.end]
        if query.regex is not None and query.regex.matches(raw):
            return at
        lowered = raw.lower()
        for word in query.words:
            piece = word.sought.split()[0] if word.phrase else word.sought
            if piece in (lowered if word.fold else raw):
                return at
    return 0


def _shown(query: Query, entry: Entry, passage: Passage) -> tuple[str, list[int], bool]:
    """A passage as a hit shows it: its text, the lines that hold it and whether it was cut. A passage over
    `HIT_BYTES` is cut to whole lines: its first matching line, then the lines after it while the text stays within
    the cap, then the lines before it, nearest first, while it still does. A matching line over the cap alone is cut
    to the cap, at a character."""
    whole = text_of(entry.lines, passage.first, passage.last)
    if len(whole.encode("utf-8")) <= HIT_BYTES:
        return whole, [passage.first, passage.last], False
    lines = entry.lines[passage.first - 1:passage.last]
    sizes = [len(line.text.encode("utf-8")) for line in lines]
    first = last = _first_match(query, entry, passage)
    size = sizes[first]
    if size > HIT_BYTES:
        cut = lines[first].text.encode("utf-8")[:HIT_BYTES].decode("utf-8", "ignore")
        return cut, [lines[first].number, lines[first].number], True
    while last + 1 < len(lines) and size + 1 + sizes[last + 1] <= HIT_BYTES:
        last += 1
        size += 1 + sizes[last]
    while first > 0 and size + 1 + sizes[first - 1] <= HIT_BYTES:
        first -= 1
        size += 1 + sizes[first]
    return ("\n".join(line.text for line in lines[first:last + 1]), [lines[first].number, lines[last].number], True)


def _fields(query: Query, entry: Entry, row: dict[str, Any]) -> dict[str, Any]:
    """A hit's `fields` (ADR-36.2.6): each declared field of kind `enum`, `date`, `granted` or `addresses`, and any
    field a predicate named, with its value, `null` where the Entry does not write it. A value is read at the Entry
    and no field declares a default, so `from` is `null` and `default` false on every one."""
    named = {predicate.name for predicate in query.predicates}
    out = {}
    for rule in row["declared"]["fields"]:
        if rule["value"] in (ENUM, DATE, GRANTED, ADDRESSES) or rule["name"] in named:
            written = entry.fields.get(rule["name"])
            out[rule["name"]] = {"value": written.value if written is not None else None, "from": None,
                                 "default": False, "off_shape": written is not None and not written.fits}
    return out


def _hit(query: Query, key: str, entry: Entry, at: int, passage: Passage | None, matched: tuple[str, ...] | None,
         row: dict[str, Any]) -> dict[str, Any]:
    """One hit, less its place in the list: its Registry's key, the part's Address, kind and depth, its Entry's state,
    successor and declared values (`row`'s fields), the titles down to it, and its passage's file, lines and text. A
    hit of a query with no content shows the part's opening passage; a part that holds no passage shows no text, at its
    own first line."""
    part = entry.parts[at]
    hit = {"registry": key, "address": part.address, "entry": entry.address, "kind": part.kind, "depth": part.depth,
           "state": entry.state, "superseded_by": entry.superseded_by, "fields": _fields(query, entry, row),
           "section": list(part.section), "path": entry.path}
    if matched is not None:
        hit["matched"] = list(matched)
    if passage is None:
        shown: dict[str, Any] = {"lines": [part.line, part.line], "text": None if query.listed else "", "cut": False}
    elif query.listed:
        shown = {"lines": [passage.first, passage.last], "text": None, "cut": False}
    else:
        text, lines, cut = _shown(query, entry, passage)
        shown = {"lines": lines, "text": text, "cut": cut}
    return {**hit, **shown, **({} if entry.located else {"lines": None})}


@dataclass(frozen=True)
class Listed:
    """One item of the list an answer pages through (`page`): its place in the query's order (`order`), its
    Registry's key and row, its Entry, the place of its part among the Entry's parts, the passage it shows (None for a
    part that holds none) and the words it holds (None for a query with no words)."""

    order: tuple[Any, ...]
    key: str
    row: dict[str, Any]
    entry: Entry
    part: int
    passage: Passage | None
    matched: tuple[str, ...] | None


@dataclass(frozen=True)
class Capped:
    """What the cap of `ENTRY_PASSAGES` an Entry left out in rank order: how many passages, and the first Entry it held
    one back of, by its place in the query's order, its Registry's key and its number; None when it held none."""

    left_out: int = 0
    held_back: tuple[tuple[Any, ...], str, int] | None = None


def listed(query: Query, run: _Run, kept: Kept, source: Source, rows: dict[str, dict[str, Any]]
           ) -> tuple[list[Listed], Capped]:
    """The items of the answer in the query's order (ADR-36.2.7), each Entry holding at most `ENTRY_PASSAGES` of them
    in rank order, and what that cap left out. Rank is the count of the query's words a passage holds, then its score,
    then Address order; Address order is the Registry's place, then the number, then the part and the bytes. The score
    is `source`'s, counted over every document it holds, so two registries' passages compare as one's do."""
    def item(order: tuple[Any, ...], entry: Entry, at: int, passage: Passage | None,
             matched: tuple[str, ...] | None) -> Listed:
        key = run.places[id(entry)][1]
        return Listed(order, key, rows[key], entry, at, passage, matched)

    def place(entry: Entry) -> int:
        return run.places[id(entry)][0]

    if run.found is None:
        return [item((place(entry), entry.number, at, 0), entry, at,
                     entry.parts[at].passages[0] if entry.parts[at].passages else None, None)
                for entry, at in kept], Capped()
    matched = (lambda found: found.matched) if query.words else (lambda found: None)
    if query.order != RANK:
        return [item((place(found.entry), found.entry.number, found.part, found.passage.start), found.entry,
                     found.part, found.passage, matched(found)) for found in run.found], Capped()
    subject = frozenset().union(*(terms(word.written.encode("utf-8")) for word in query.words))
    score = source.weights().scorer(subject)
    scored = sorted((item((-len(found.matched), -score(terms(_raw(found.entry, found.passage))), place(found.entry),
                           found.entry.number, found.passage.start), found.entry, found.part, found.passage,
                          matched(found)) for found in run.found), key=lambda ranked: ranked.order)
    kept_items: list[Listed] = []
    taken: dict[tuple[int, int], int] = {}
    left_out, held_back = 0, None
    for ranked in scored:
        entry = (place(ranked.entry), ranked.entry.number)
        if taken.get(entry, 0) >= ENTRY_PASSAGES:
            left_out += 1
            held_back = (ranked.order, ranked.key, ranked.entry.number) if held_back is None else held_back
            continue
        taken[entry] = taken.get(entry, 0) + 1
        kept_items.append(ranked)
    return kept_items, Capped(left_out, held_back)


def page(query: Query, items: list[Listed], capped: Capped,
         shaped: Callable[[Listed, dict[str, Any]], dict[str, Any]] = lambda item, hit: hit) -> dict[str, Any]:
    """The hits of one answer and its bounds: `items` from `offset`, then the hits whose text fits `max_bytes`, each
    as `shaped` gives it; every cut a Truncation record (ADR-36.2.7). The cap's record names the query on the Registry
    of the first Entry it held a passage back of, by its number, in Address order."""
    truncated: list[dict[str, Any]] = []
    if capped.left_out:
        _, key, number = capped.held_back
        truncated.append({"field": "hits", "cap": "entry", "left_out": capped.left_out,
                          "next": query.command(registry=key, numbers_text=str(number), order=BY_ADDRESS)})
    hits = []
    size = 0
    for place, item in enumerate(items[query.offset:query.offset + query.max_results]):
        hit = shaped(item, _hit(query, item.key, item.entry, item.part, item.passage, item.matched, item.row))
        size += len((hit["text"] or "").encode("utf-8"))
        if size > query.max_bytes:
            break
        hits.append({"n": query.offset + place + 1, **hit})
    following = query.offset + len(hits)
    if query.offset > 0 or following < len(items):
        truncated.insert(0, {"field": "hits", "total": len(items), "offset": query.offset, "returned": len(hits),
                             "next_offset": following if following < len(items) else None})
    return {"hits": hits, "bounds": {"max_results": query.max_results, "max_bytes": query.max_bytes,
                                     "truncated": truncated}}


def fitted(answer: dict[str, Any], max_bytes: int, size: Callable[[dict[str, Any]], int]) -> dict[str, Any] | None:
    """`answer` within a door's byte bound, the outer one (ADR-36.2.7): its last hits left out, one by one, until
    `size` of it is at most `max_bytes`, the Truncation record of its hits saying where to read on. None when it
    passes the bound with one hit, or with none to leave out: an answer cut to no hit would name its own offset as
    the next, and a reader that follows it would never end."""
    if size(answer) <= max_bytes or "hits" not in answer:
        return answer if size(answer) <= max_bytes else None
    hits = list(answer["hits"])
    others = [record for record in answer["bounds"]["truncated"] if "cap" in record]
    paged = next((record for record in answer["bounds"]["truncated"] if "cap" not in record), None)
    offset = paged["offset"] if paged is not None else 0
    total = paged["total"] if paged is not None else len(hits)
    while len(hits) > 1:
        hits.pop()
        record = {"field": "hits", "total": total, "offset": offset, "returned": len(hits),
                  "next_offset": offset + len(hits)}
        cut = {**answer, "hits": hits, "bounds": {**answer["bounds"], "truncated": [record, *others]}}
        if size(cut) <= max_bytes:
            return cut
    return None


def _budget(query: Query, registries: list[tuple[str, list[Entry]]]) -> None:
    """Refuse `E-FIND-BUDGET`, before any pattern is matched, a query whose patterns would be asked more than
    `BUDGET`: the bytes each would read with no pattern keeping anything out, times its expanded size."""
    patterns = [query.title, query.heading, query.regex,
                *(predicate.value for predicate in query.predicates if predicate.operator in MATCHING)]
    if not any(pattern is not None for pattern in patterns):
        return
    dry = _Run(query, registries, dry=True)
    dry.run()
    if dry.work > BUDGET:
        raise _refused("E-FIND-BUDGET", "the query's patterns would read more than its work budget allows",
                       f"at most {BUDGET} bytes read times the pattern's expanded size",
                       f"{dry.work}, over the entries --n and the filters of the Document form keep",
                       "narrow what the pattern reads with --n <ranges> or --section <selector>, write words in "
                       "place of the pattern, or shorten the pattern")


def plan_of_all(rows: list[dict[str, Any]], source: Source) -> dict[str, Any]:
    """`tessr find --plan` with no Registry (ADR-36.2.5): every declared Registry as `kinds` lists it, with the count
    of its entries."""
    return {"registries": [{**row, "entries": source.count(row["registry"])} for row in rows]}


def run(query: Query, source: Source, rows: list[dict[str, Any]]) -> tuple[_Run, Kept]:
    """The stages of `query` over its Registry, or over every Registry of `rows` in their order, its budget judged
    first (`_budget`)."""
    named = rows if query.every else [query.row]
    registries = [(row["registry"], source.entries(row["registry"])) for row in named]
    _budget(query, registries)
    done = _Run(query, registries, dry=False)
    return done, done.run()


def head(query: Query, done: _Run) -> dict[str, Any]:
    """An answer's Registry, `null` for every Registry, the rows of its stages and its total (ADR-36.2.6)."""
    row = query.row
    return {"registry": None if row is None else {"key": row["registry"], "prefix": row["prefix"],
                                                   "title": row["title"]},
            "stages": done.rows, "total": {name: done.rows[-1][name] for name in ("entries", "parts", "passages")}}


def unmatched(query: Query, done: _Run) -> str | None:
    """The `next` of a query of several words that no passage holds all of: the same query under `--any`."""
    if len(query.words) > 1 and not query.any and not done.found:
        counts = ", ".join(f"{operand(word)} {count}" for word, count in done.rows[-1]["per_word"].items())
        return (f"no passage holds every word ({counts}); to keep a passage that holds one of them: "
                f"{query.command(any=True)}")
    return None


def left_out(query: Query, answer: dict[str, Any], unnumbered: list[Entry]) -> list[Entry] | None:
    """Those of `unnumbered`, rows that no number names, that `answer` leaves out though `query` asks for them
    (ADR-23.2.6): its filters keep them, `--n` aside, which asks for one only where the answer finds nothing. None where
    the budget does not allow the search, made for a notice alone, which refuses no query."""
    if not unnumbered or query.numbers is not None and answer["total"]["entries"]:
        return []
    asked = replace(query, numbers=None)
    registries = [("", unnumbered)]
    try:
        _budget(asked, registries)
    except TesseraError:
        return None
    kept = {id(entry) for entry, _ in _Run(asked, registries, dry=False).run()}
    return [entry for entry in unnumbered if id(entry) in kept]


def find(query: Query, source: Source, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The answer of a query on one Registry, or on every Registry of `rows`, the rows `kinds` answers (ADR-36.2.6),
    less the stamp its caller adds: the rows of its stages, the total, then its hits and their bounds, or under
    `--plan` the declarations and no text, every Registry's for a query of every Registry."""
    done, kept = run(query, source, rows)
    answer = head(query, done)
    if query.plan:
        if query.every:
            return {**plan_of_all(rows, source), **answer}
        return {**answer, "declared": query.row["declared"], "kind": query.row}
    items, capped = listed(query, done, kept, source, {row["registry"]: row for row in rows})
    answer.update(page(query, items, capped))
    said = unmatched(query, done)
    if said is not None:
        answer["next"] = said
    return answer
