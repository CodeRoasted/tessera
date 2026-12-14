"""Entry shapes (ADR-21): the written contract of a registry's entries, read through its form.

- **The declaration** (`Shape`, `shape_of`): a registry's `[registries.<key>.shape]` table, its fields, its
caps, `cited_from` and `enforce`.
- **The reading** (`fields_of`): the field lines of an entry's lead, each with its value (the rest of the line and
  the lines that continue its paragraph up to the next field-shaped line, each trimmed, joined with one space, one
  final full stop dropped; or the block below it up to the next field-shaped line when the rest is empty) and the
  lines the value spans. The outline the fields are read in is the document form's (`forms.outline`).
- **The judgement** (`judge_entry`): one entry's `E-SHAPE-SECTION`, `E-SHAPE-FIELD` and `E-SHAPE-LINES` findings,
  each located by its line and column in the bytes read; a section is a direct child heading of the root, matched by
  its title (label syntax removed, NFC) and its label as the document form reads them. A value's citations are the
  caller's: the citation scanner belongs to the
  citations domain.
- **The skeleton** (`skeleton`): what `mint` writes after the entry's heading.

Pure: bytes, a declaration and a form in, findings out."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Mapping

from .. import quantity
from .address import parse as parse_address, provisional_prefix
from .forms import SHAPES, DocumentForm, Outline, OutlineHeading, render_label

ENFORCE_ALL = "all"
ENFORCE_NEW = "new"
HEADINGS_OPEN = "open"
HEADINGS_CLOSED = "closed"
TEXT = "text"
DATE = "date"
GRANTED = "granted"
ENUM = "enum"
ADDRESSES = "addresses"
ADDRESS_SEPARATOR = ", "
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
KINDS = {TEXT: "a value, on its line or in the block below it",
         DATE: "a calendar date YYYY-MM-DD",
         ADDRESSES: 'one or more addresses separated by ", " and nothing else'}


@dataclass(frozen=True)
class FieldRule:
    """One `[[shape.fields]]`."""

    name: str
    value: str = TEXT
    values: tuple[str, ...] = ()
    cites: tuple[str, ...] = ()
    required: bool = True


@dataclass(frozen=True)
class SectionRule:
    """One `[[shape.sections]]`."""

    title: str | None
    label: str | None
    required: bool = True
    max_lines: int | None = None


@dataclass(frozen=True)
class Shape:
    """A registry's entry shape; `cited_from` None is the default policy."""

    enforce: str = ENFORCE_ALL
    headings: str = HEADINGS_OPEN
    max_lines: int | None = None
    max_entries: int | None = None
    cited_from: tuple[str, ...] | None = None
    sections: tuple[SectionRule, ...] = ()
    fields: tuple[FieldRule, ...] = ()

    @property
    def judges_entries(self) -> bool:
        """Whether the shape says anything about an entry's text (C6's per-entry rules)."""
        return bool(self.fields) or bool(self.sections) or self.max_lines is not None or self.headings == HEADINGS_CLOSED


def shape_of(table: dict[str, Any] | None) -> Shape | None:
    """The shape a (valid) `shape` table declares, None when the registry declares none."""
    if table is None:
        return None
    fields = tuple(FieldRule(field_name(item["name"]), item.get("value", TEXT), tuple(item.get("values", ())),
                             tuple(item.get("cites", ())), item.get("required", True))
                   for item in table.get("fields", ()))
    sections = tuple(SectionRule(item.get("title"), item.get("label"), item.get("required", True),
                                 item.get("max_lines"))
                     for item in table.get("sections", ()))
    cited_from = tuple(table["cited_from"]) if "cited_from" in table else None
    return Shape(table.get("enforce", ENFORCE_ALL), table.get("headings", HEADINGS_OPEN), table.get("max_lines"),
                 table.get("max_entries"), cited_from, sections, fields)


# -- a tightening (ADR-8.2) ----------------------------------------------------------------------------------

_SHAPE_KEYS = {"enforce", "headings", "max_lines", "max_entries", "cited_from", "sections", "fields"}
_SECTION_KEYS = {"title", "label", "required", "max_lines"}
_FIELD_KEYS = {"name", "value", "values", "cites", "required"}


def _strings(value: Any) -> frozenset[str] | None:
    """A list of strings as a set; None for anything else."""
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        return None
    return frozenset(value)


def _written(table: Any) -> dict[str, Any] | None:
    """A shape table as ADR-8.2 compares it, each default written out, lists of strings as sets, sections by their
    `title` and `label` as written in declared order, fields by `name`; None when it is no shape this build reads."""
    if not isinstance(table, dict) or set(table) - _SHAPE_KEYS:
        return None
    sections, fields = table.get("sections", []), table.get("fields", [])
    if not isinstance(sections, list) or not isinstance(fields, list):
        return None
    out: dict[str, Any] = {"enforce": table.get("enforce", ENFORCE_ALL), "headings": table.get("headings", HEADINGS_OPEN),
                           "max_lines": table.get("max_lines"), "max_entries": table.get("max_entries"),
                           "cited_from": None, "sections": [], "fields": {}}
    if "cited_from" in table:
        out["cited_from"] = _strings(table["cited_from"])
        if out["cited_from"] is None:
            return None
    for section in sections:
        if not isinstance(section, dict) or set(section) - _SECTION_KEYS:
            return None
        out["sections"].append(((section.get("title"), section.get("label")),
                                {"required": section.get("required", True), "max_lines": section.get("max_lines")}))
    for item in fields:
        if not isinstance(item, dict) or set(item) - _FIELD_KEYS or not isinstance(item.get("name"), str) \
                or field_name(item["name"]) in out["fields"]:
            return None
        rule = {"value": item.get("value", TEXT), "required": item.get("required", True), "values": None, "cites": None}
        for name in ("values", "cites"):
            if name in item:
                rule[name] = _strings(item[name])
                if rule[name] is None:
                    return None
        out["fields"][field_name(item["name"])] = rule
    return out


def _cap(before: Any, after: Any) -> bool:
    """A cap kept, added or lowered."""
    return after == before or (isinstance(after, int) and (before is None or isinstance(before, int) and after < before))


def _raised(before: Any, after: Any) -> bool:
    """`required` kept, or raised from `false` to `true`."""
    return after == before or (before is False and after is True)


def _narrowed(before: frozenset[str] | None, after: frozenset[str] | None, added: bool) -> bool:
    """A list kept or reduced to a subset, or, where `added` allows it, given where none was."""
    if before is None:
        return after is None or added
    return after is not None and after <= before


def tightens(before: Any, after: Any, durable: bool) -> bool:
    """Whether the shape table `after` tightens `before` in every key (ADR-8.2), the two read as plain TOML: at least
    one key differs, and each is kept or tightened, `enforce` raised to `"all"`, `headings` closed, a cap added or
    lowered, `cited_from` a subset (or added where none was, on a durable registry), every section of `before` kept in
    the same relative order with its `required` kept or raised and its cap tightened, a section added only under
    `before`'s `headings = "open"`, every field of `before` kept with the same `value`, its `required` kept or raised,
    its `values` and `cites` a subset (or `cites` added where none was), a field added. Anything else is no
    tightening, and the shape is decided whole."""
    was, now = _written(before), _written(after)
    if was is None or now is None or was == now:
        return False
    if not (now["enforce"] == was["enforce"] or (was["enforce"], now["enforce"]) == (ENFORCE_NEW, ENFORCE_ALL)):
        return False
    if not (now["headings"] == was["headings"] or (was["headings"], now["headings"]) == (HEADINGS_OPEN, HEADINGS_CLOSED)):
        return False
    if not (_cap(was["max_lines"], now["max_lines"]) and _cap(was["max_entries"], now["max_entries"])):
        return False
    if not _narrowed(was["cited_from"], now["cited_from"], durable):
        return False
    places = {identity: index for index, (identity, _) in enumerate(now["sections"])}
    kept = [places.get(identity) for identity, _ in was["sections"]]
    if None in kept or kept != sorted(kept):
        return False
    for (_, rule), index in zip(was["sections"], kept):
        tighter = now["sections"][index][1]
        if not (_raised(rule["required"], tighter["required"]) and _cap(rule["max_lines"], tighter["max_lines"])):
            return False
    if len(now["sections"]) > len(was["sections"]) and was["headings"] != HEADINGS_OPEN:
        return False
    for name, rule in was["fields"].items():
        tighter = now["fields"].get(name)
        if tighter is None or tighter["value"] != rule["value"] or not _raised(rule["required"], tighter["required"]):
            return False
        if not (_narrowed(rule["values"], tighter["values"], False) and _narrowed(rule["cites"], tighter["cites"], True)):
            return False
    return True


# -- the field lines of a lead ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FieldLine:
    """A `**<Name>:**` line of the lead naming a declared field: its line and 1-based column, its value, whether
    the value is the block below the line, and where the value lies (`first`..`last` lines; for a value on the
    line, the 0-based character range `start`..`end` of the field line, every line after it up to `last` whole)."""

    name: str
    line: int
    column: int
    value: str
    block: bool
    first: int
    last: int
    start: int = 0
    end: int = 0

    def holds(self, line: int, start: int, end: int) -> bool:
        """Whether a token at `line`, characters `start`..`end`, lies in the value."""
        if self.block:
            return self.first <= line <= self.last
        if line == self.line:
            return self.start <= start and end <= self.end
        return self.line < line <= self.last


_TRAILING = r"[^\S\n]*"
"""The white space a field name drops before its colon (ADR-26.2.21): any, U+00A0 and U+202F included, on its line."""


def field_name(name: str) -> str:
    """A field name as detect and the shape judge read it: its trailing white space removed (ADR-26.2.21)."""
    return name.rstrip()


def _marker(names: list[str]) -> re.Pattern[str] | None:
    if not names:
        return None
    alternatives = "|".join(re.escape(name) for name in sorted(names, key=lambda name: (-len(name), name)))
    return re.compile(rf"\*\*({alternatives}){_TRAILING}:\*\*(?=[ \t]|\Z)")


_ANY_MARKER = re.compile(rf"\*\*([A-Z](?:[A-Za-z0-9 '-]{{0,30}}[A-Za-z0-9'-])?){_TRAILING}:\*\*(?=[ \t]|\Z)")


def field_names(outline: Outline) -> list[str]:
    """The names of every `**<Name>:**` line of the lead that a field name could be, in line
    order, each once: what `detect` observes before any field is declared."""
    first_line, lead_end = outline.root_end_line + 1, outline.lead_end
    out: list[str] = []
    for block in outline.document.root.children:
        if block.kind != "paragraph" or not first_line <= block.start_line <= lead_end:
            continue
        for content in block.lines:
            match = _ANY_MARKER.match(content.text.lstrip(" \t")) if content.line <= lead_end else None
            if match is not None and match.group(1) not in out:
                out.append(match.group(1))
    return out


def fields_of(outline: Outline, names: list[str]) -> list[FieldLine]:
    """Every line of the lead that names one of `names`, in line order: a line of a top-level paragraph
    between the root heading and the first heading after it; a line in a code block, a block quote or a list item
    is not one. A value on the line continues over the next lines of its paragraph, the parser's paragraph block
    (which a blank line or a line starting another block ends), up to the next field-shaped line, declared or not; a
    block value runs from the line below to the next field-shaped line of the lead, or the lead's end."""
    marker = _marker(names)
    if marker is None:
        return []
    first_line = outline.root_end_line + 1
    lead_end = outline.lead_end

    def shaped(text: str) -> bool:
        stripped = text.lstrip(" \t")
        return marker.match(stripped) is not None or _ANY_MARKER.match(stripped) is not None

    paragraphs = [[content for content in block.lines if content.line <= lead_end]
                  for block in outline.document.root.children
                  if block.kind == "paragraph" and first_line <= block.start_line <= lead_end]
    boundaries = [content.line for lines in paragraphs for content in lines if shaped(content.text)]
    out = []
    for lines in paragraphs:
        for index, content in enumerate(lines):
            stripped = content.text.lstrip(" \t")
            match = marker.match(stripped)
            if match is None:
                continue
            name, line = match.group(1), content.line
            offset = content.column + len(content.text) - len(stripped)
            rest = stripped[match.end():]
            written = rest.strip(" \t")
            if not written:
                last = next((boundary - 1 for boundary in boundaries if boundary > line), lead_end)
                text = "\n".join(source.text for source in outline.document.source[line:last])
                out.append(FieldLine(name, line, offset + 1, text, True, line + 1, last))
                continue
            continued = []
            for following in lines[index + 1:]:
                if shaped(following.text):
                    break
                continued.append(following)
            joined = " ".join([written] + [following.text.strip(" \t") for following in continued])
            value = joined[:-1] if joined.endswith(".") else joined
            start = offset + match.end() + len(rest) - len(rest.lstrip(" \t"))
            last = continued[-1].line if continued else line
            out.append(FieldLine(name, line, offset + 1, value, False, line, last, start, start + len(written)))
    return out


# -- the judgement of one entry ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    """One shape finding, and the rule that gives it: `fields.<name>`, `sections.<name>`, `sections.<name>.max_lines`,
    `headings` or `max_lines`."""

    code: str
    line: int
    column: int
    message: str
    expected: str
    found: str
    next: str
    rule: str = ""
    rewrite: tuple[int, int, int, str, str] | None = None
    """The one rewrite its `next:` names (`tessr fix`): (line, start, end, old, new), characters of the
    decoded line; a `granted` field's day only."""


DRAFT_FILLED = "filled"
"""`EntryFacts.drafted` of a draft its validation grants: the grant writes the day on each empty `granted` line."""
DRAFT_ADOPTED = "adopted"
"""`EntryFacts.drafted` of a drafted adoption: its file is never edited, and only its grant records a day."""


@dataclass(frozen=True)
class EntryFacts:
    """What judging an entry needs besides its bytes: its id, its registry key, the grant day its ledger records
    (None when it records none), the citations of its bytes as (line, start, end, address), each declared
    prefix's registry key (`owners`), and, for a draft judged as the entry its grant makes it (ADR-34.2.11.1), what its
    grant does to its `granted` field lines (`drafted`): `DRAFT_FILLED`, a draft its validation grants writes the day
    on each empty one (UGD-14.4); `DRAFT_ADOPTED`, a drafted adoption's file is never edited and its day is recorded
    only by the grant, so no such line is judged before it."""

    entry_id: str
    registry: str
    granted: str | None
    citations: tuple[tuple[int, int, int, str], ...]
    owners: Mapping[str, str]
    drafted: str | None = None

    def prefix_of(self, key: str) -> str | None:
        """The prefix registry `key` declares, None when no declared prefix is its."""
        return next((prefix for prefix, owner in self.owners.items() if owner == key), None)


def _quoted(value: str) -> str:
    return '"' + value.replace("\n", "\\n") + '"'


def cited_registry(address: str, registry_of: Callable[[str], str | None]) -> str | None:
    """The registry a citation's token belongs to: its prefix's, a provisional id's included."""
    head = address.split(".", 1)[0]
    prefix = provisional_prefix(head)
    if prefix is None:
        parsed = parse_address(address)
        prefix = parsed.prefix if parsed is not None else None
    return registry_of(prefix) if prefix is not None else None


NO_VALUE = "no value"
BLOCK_IGNORED = "; the lines below are read only for a text field"


def _empty(field: FieldLine, rule: FieldRule) -> str | None:
    """`found` for a field line holding no value, None when it holds one: nothing after the label and, for a
    `text` field, no block below it either; for any other kind, whatever follows, the lines below named as unread
    when a block does."""
    if not field.block:
        return None
    below = field.value.strip(" \t\n") != ""
    if rule.value == TEXT:
        return None if below else NO_VALUE
    return NO_VALUE + (BLOCK_IGNORED if below else "")


def write_one(rule: FieldRule, facts: EntryFacts) -> str:
    """The `next:` of a field holding no value: how to write one, by kind."""
    label = f"**{rule.name}:**"
    if rule.value == TEXT:
        return f"write the value after the field's name, or in the lines below it: {label} <text>"
    if rule.value == DATE:
        return f"write the date after the field's name: {label} YYYY-MM-DD"
    if rule.value == GRANTED:
        return f"write the grant day after the field's name: {label} {facts.granted or 'YYYY-MM-DD'}"
    if rule.value == ENUM:
        return f"write one of {', '.join(rule.values)} after the field's name: {label} {rule.values[0]}"
    prefix = facts.prefix_of(rule.cites[0]) if rule.cites else None
    return (f'write the addresses after the field\'s name, separated by ", ": {label} '
            f"{prefix or facts.prefix_of(facts.registry)}-<n>")


def _value_error(rule: FieldRule, field: FieldLine, facts: EntryFacts) -> tuple[str, str] | None:
    """(expected, found) when the field's value does not fit its kind or its `cites`, else None."""
    cited = [address for line, start, end, address in facts.citations if field.holds(line, start, end)]
    if rule.value == DATE and not is_date(field.value):
        return KINDS[DATE], _quoted(field.value)
    if rule.value == GRANTED and field.value != facts.granted:
        return _expected(rule, facts), _quoted(field.value)
    if rule.value == ENUM and field.value not in rule.values:
        return _expected(rule, facts), _quoted(field.value)
    if rule.value == ADDRESSES and (not cited or field.value != ADDRESS_SEPARATOR.join(cited)):
        return KINDS[ADDRESSES], _quoted(field.value)
    if rule.cites:
        for address in cited:
            owner = cited_registry(address, facts.owners.get)
            if owner not in rule.cites:
                return (f"citations of {_listed(rule.cites)} only",
                        f"a citation of {address}" + (f", an entry of {owner}" if owner else ""))
    return None


def _listed(keys: tuple[str, ...]) -> str:
    return ("registry " if len(keys) == 1 else "registries ") + ", ".join(keys)


def _expected(rule: FieldRule, facts: EntryFacts) -> str:
    if rule.value == GRANTED:
        return (f"{facts.granted}, the grant day the ledger records for {facts.entry_id}" if facts.granted
                else f"the grant day the ledger records for {facts.entry_id} (it records none)")
    if rule.value == ENUM:
        return "one of " + ", ".join(rule.values)
    return KINDS[rule.value]


def is_date(value: str) -> bool:
    """Whether `value` is `YYYY-MM-DD` and a calendar date that exists."""
    if not _DATE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def section_name(rule: SectionRule) -> str:
    """A declared section as a reader writes it: its label then its title, either alone when the other is absent."""
    if rule.label is not None and rule.title is not None:
        return f"{rule.label}. {rule.title}"
    return rule.label if rule.label is not None else rule.title


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def matches_section(rules: tuple[SectionRule, ...], heading: OutlineHeading) -> int | None:
    """The first declared section a heading matches: its title, and its label, each where the rule names one."""
    for index, rule in enumerate(rules):
        if rule.title is not None and _nfc(heading.title) != _nfc(rule.title):
            continue
        if rule.label is not None and heading.label != rule.label:
            continue
        return index
    return None


def _sections(shape: Shape, outline: Outline, facts: EntryFacts, shift: int, root: tuple[int, int]) -> list[Finding]:
    """The `E-SHAPE-SECTION` rules 1-5 and a section's `E-SHAPE-LINES`, over the direct child headings."""
    out: list[Finding] = []
    rules = shape.sections
    order = ", ".join(section_name(rule) for rule in rules)
    seen: dict[int, OutlineHeading] = {}
    previous: int | None = None
    for heading in (heading for heading in outline.headings if heading.direct):
        line = heading.line + shift
        index = matches_section(rules, heading)
        if index is None:
            if shape.headings == HEADINGS_CLOSED:
                out.append(Finding("E-SHAPE-SECTION", line, heading.column,
                                   f'the heading "{heading.text}" of {facts.entry_id} is no section the shape of '
                                   f"{facts.registry} declares", f"one of its declared sections ({order}), since "
                                   'headings = "closed"', f'"{heading.text}"',
                                   "rename the heading to a declared section, make it a heading below one, or set "
                                   f'headings = "open" in [registries.{facts.registry}.shape]', "headings"))
            continue
        rule, name = rules[index], section_name(rules[index])
        if index in seen:
            out.append(Finding("E-SHAPE-SECTION", line, heading.column,
                               f"the section {name} is written twice in {facts.entry_id}", "the section once",
                               f"a second heading of {name}, the first at line {seen[index].line + shift}",
                               "merge the two sections into one", f"sections.{name}"))
            continue
        seen[index] = heading
        if previous is not None and index < previous:
            out.append(Finding("E-SHAPE-SECTION", line, heading.column,
                               f"the section {name} of {facts.entry_id} stands after {section_name(rules[previous])}, "
                               "which its shape declares after it", f"the declared order: {order}",
                               f"{name} after {section_name(rules[previous])}",
                               f"move the section {name} above {section_name(rules[previous])}", f"sections.{name}"))
        previous = index
        if rule.required and heading.last_line <= heading.end_line:
            out.append(Finding("E-SHAPE-SECTION", line, heading.column,
                               f"the section {name} of {facts.entry_id} holds nothing", "a non-blank line below its heading",
                               "only blank lines", f"write the content of {name}", f"sections.{name}"))
        lines = heading.last_line - heading.line + 1
        if rule.max_lines is not None and lines > rule.max_lines:
            out.append(Finding("E-SHAPE-LINES", line, heading.column,
                               f"the section {name} of {facts.entry_id} runs {quantity(lines, 'line', 'lines')}, "
                               "over its max_lines",
                               f"at most {quantity(rule.max_lines, 'line', 'lines')}, from its heading to its last "
                               "non-blank line", quantity(lines, "line", "lines"),
                               f"shorten {name}, or raise its max_lines in [registries.{facts.registry}.shape]",
                               f"sections.{name}.max_lines"))
    for index, rule in enumerate(rules):
        if rule.required and index not in seen:
            out.append(Finding("E-SHAPE-SECTION", root[0], root[1],
                               f"{facts.entry_id} lacks the required section {section_name(rule)}",
                               f"a heading of {section_name(rule)} directly below the entry's root", "no such heading",
                               f"add the section {section_name(rule)} to {facts.entry_id}, in the declared order "
                               f"({order})", f"sections.{section_name(rule)}"))
    return out


def _day_rewrite(rule: FieldRule, field: FieldLine, outline: Outline, facts: EntryFacts, shift: int
                 ) -> tuple[int, int, int, str, str] | None:
    """The one rewrite of a `granted` field line that does not hold the day its ledger records (ADR-8.2's fix
    plan): the rest of the line after the label becomes one space and the day, as `mint` and `sync` write it. None
    for any other kind, when the ledger records no day, and for a value continued onto later lines, which has no
    one-line rewrite."""
    if rule.value != GRANTED or facts.granted is None or (not field.block and field.last != field.line):
        return None
    text = outline.document.source[field.line - 1].text
    start = _marker([field.name]).search(text).end()
    return field.line + shift, start, len(text), text[start:], f" {facts.granted}"


def _left_to_the_draft(rule: FieldRule, facts: EntryFacts, empty: str | None) -> bool:
    """Whether a `granted` field's value is not judged: its Entry is a draft's, adopted, or filled with the line
    still empty."""
    return rule.value == GRANTED and (facts.drafted == DRAFT_ADOPTED or
                                      facts.drafted == DRAFT_FILLED and empty is not None)


def fits(rule: FieldRule, field: FieldLine, facts: EntryFacts) -> bool:
    """Whether `judge_entry` refuses nothing in the value of `field` (ADR-21.2), by the tests it refuses by: the
    value is left to a draft (`_left_to_the_draft`), or it holds one (`_empty`) that `_value_error` finds nothing in.
    The graph answers it as a field's `fits` (ADR-30.2.1)."""
    empty = _empty(field, rule)
    return _left_to_the_draft(rule, facts, empty) or (empty is None and _value_error(rule, field, facts) is None)


def read_fields(shape: Shape, outline: Outline, facts: EntryFacts) -> list[tuple[FieldLine, bool]]:
    """Every line of a declared field of the Entry's lead, in line order (`fields_of`), each with whether its value
    fits (`fits`): the lines `judge_entry` reads (`fields_of`), judged by the tests it refuses by."""
    rules = {rule.name: rule for rule in shape.fields}
    return [(field, fits(rules[field.name], field, facts)) for field in fields_of(outline, list(rules))]


def judge_entry(shape: Shape, outline: Outline, facts: EntryFacts, shift: int = 0) -> list[Finding]:
    """The `E-SHAPE-SECTION`, `E-SHAPE-FIELD` and `E-SHAPE-LINES` findings of one entry, in line
    order, every line `shift` lines below the bytes read (a heading row's lines are the file's); a missing section,
    a missing field and the entry's length are located at the root."""
    out: list[Finding] = []
    root_line, root_column = (outline.root_line, outline.root_column) if outline.root_line else (1, 1)
    root_line += shift
    out += _sections(shape, outline, facts, shift, (root_line, root_column))
    rules = {rule.name: rule for rule in shape.fields}
    seen: dict[str, FieldLine] = {}
    for field in fields_of(outline, list(rules)):
        rule = rules[field.name]
        if field.name in seen:
            out.append(Finding("E-SHAPE-FIELD", field.line + shift, field.column,
                               f"the field {field.name} of {facts.entry_id} is written twice", "the field once",
                               f"a second **{field.name}:** line, the first at line {seen[field.name].line + shift}",
                               "remove one of the two lines", f"fields.{field.name}"))
            continue
        seen[field.name] = field
        empty = _empty(field, rule)
        if _left_to_the_draft(rule, facts, empty):
            continue
        if empty is not None:
            out.append(Finding("E-SHAPE-FIELD", field.line + shift, field.column,
                               f"{facts.entry_id}'s field {field.name} holds no value", _expected(rule, facts), empty,
                               write_one(rule, facts), f"fields.{field.name}",
                               _day_rewrite(rule, field, outline, facts, shift)))
            continue
        broken = _value_error(rule, field, facts)
        if broken is not None:
            expected, found = broken
            out.append(Finding("E-SHAPE-FIELD", field.line + shift, field.column,
                               f"the field {field.name} of {facts.entry_id} does not fit its shape", expected, found,
                               f"write the value of **{field.name}:** as {expected}", f"fields.{field.name}",
                               _day_rewrite(rule, field, outline, facts, shift)))
    for rule in shape.fields:
        if rule.required and rule.name not in seen:
            out.append(Finding("E-SHAPE-FIELD", root_line, root_column,
                               f"{facts.entry_id} lacks the required field {rule.name}",
                               f"a line **{rule.name}:** in the entry's lead, before its first heading",
                               "no such line",
                               f"write **{rule.name}:** <value> in the lead of {facts.entry_id}", f"fields.{rule.name}"))
    if shape.max_lines is not None and outline.last_line:
        lines = outline.last_line - (outline.root_line or 1) + 1
        if lines > shape.max_lines:
            out.append(Finding("E-SHAPE-LINES", root_line, root_column,
                               f"{facts.entry_id} runs {quantity(lines, 'line', 'lines')}, over its shape's max_lines",
                               f"at most {quantity(shape.max_lines, 'line', 'lines')}, from its heading to its last "
                               "non-blank line", quantity(lines, "line", "lines"),
                               f"shorten {facts.entry_id}, or raise max_lines in [registries.{facts.registry}.shape]",
                               "max_lines"))
    return sorted(out, key=lambda finding: (finding.line, finding.column))


# -- the skeleton a mint writes -------------------------------------------------------------------

def section_heading(rule: SectionRule, form: DocumentForm | None, entry_id: str) -> str:
    """A declared section's heading text as a mint writes it in the entry `entry_id`: a labelled section
    rendered through the first heading label rule of the form whose shape admits its label, its identity fields
    rendered from `entry_id`, then its title; a rule reading its label at the end of the heading writes the title
    first, since that is where it reads it."""
    if rule.label is None:
        return rule.title
    found = next(candidate for candidate in form.labels if candidate.on == "heading"
                 and re.fullmatch(SHAPES[candidate.shape], rule.label))
    if found.at == "end":
        return (rule.title or "") + render_label(found, rule.label, entry_id)
    return render_label(found, rule.label, entry_id) + (rule.title or "")


def skeleton(shape: Shape | None, granted: str | None, entry_id: str, form: DocumentForm | None = None,
             level: int = 1) -> str:
    """What follows the heading line of `level` of a minted entry, `entry_id`: a blank line, then one `**<Name>:**` line per required
    field in the declared order (a `granted` field filled with `granted`, when the grant day is known), a blank line,
    then one heading per required section, one level below, each followed by a blank line; nothing when the shape
    requires neither."""
    if shape is None:
        return ""
    lines = []
    for rule in shape.fields:
        if not rule.required:
            continue
        value = granted if rule.value == GRANTED and granted is not None else ""
        lines.append(f"**{rule.name}:**" + (f" {value}" if value else ""))
    headings = [f"{'#' * (level + 1)} {section_heading(rule, form, entry_id)}" for rule in shape.sections if rule.required]
    out = "\n" + "".join(line + "\n" for line in lines) if lines else ""
    if headings:
        out += "\n" + "".join(heading + "\n\n" for heading in headings)
    return out
