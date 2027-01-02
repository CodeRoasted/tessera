"""Document forms: what makes a position inside an entry addressable.

- The **default form**, applied when a registry declares no document form: top-level
  headings are sections addressed by sibling-unique slugs, list items by positions, and an opt-in
  `{#id}` anchor gives a node one stable address; rulings A1 to A17.
- A **declared form**: label rules (`on`, `shape`, `syntax`, `at`, `scope`, `required`) whose
  labels, with native nesting, are the entry's only addresses.

Both produce a `NodeTable`: the entry root and every addressable node with its address and its range
(A17: whole lines; bytes 0-based half-open, lines 1-based inclusive), or the form errors that make the
document unaddressable (`E-FORM-ANCHOR`, `E-FORM-LABEL`), located at `<path>:<line>:<col>`."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from ..foundation.errors import literal, pattern_in_next
from ..foundation.slug import DEFAULT_POLICY, SEGMENT_MAX, segment
from .address import cited_number
from .markdown import (Block, Document, SourceLine, TopHeadings, front_matter_title, front_matter_title_lines, parse,
                       plain_text, top_headings)

ANCHOR_GRAMMAR = re.compile(r"[A-Za-z][A-Za-z0-9-]{0,31}\Z")
_ANCHOR_SHAPED = re.compile(r"\{#\S*\}\Z")
_TOKEN = re.compile(r"\S+")
SHAPES = {
    "number": r"[1-9][0-9]*(?:\.[1-9][0-9]*)*",
    "section": r"[1-9][0-9]*[a-z]?(?:\.[1-9][0-9]*[a-z]?)*",
    "code": r"[A-Za-z]+[1-9][0-9]*",
    "token": r"[A-Za-z][A-Za-z0-9-]{0,31}",
}
_REVERSED = {
    "number": r"(?:[0-9]*[1-9]\.)*[0-9]*[1-9]",
    "section": r"(?:[a-z]?[0-9]*[1-9]\.)*[a-z]?[0-9]*[1-9]",
    "code": r"[0-9]*[1-9][A-Za-z]+",
    "token": r"[A-Za-z0-9-]{0,31}[A-Za-z]",
}
"""Each of `SHAPES`, read from its end."""


PARAGRAPH = "paragraph"
"""A label rule's `on` for a paragraph slot (ADR-4.2, ADR-26.2.26.5): a paragraph of a section, outside a list and a
block quote, that opens with a `code` label and `. `; a paragraph no rule matches is no node."""
PARAGRAPH_SHAPE, PARAGRAPH_SYNTAX = "code", "{label}. "
"""The one shape and the one syntax a paragraph rule takes (ADR-26.2.26.5): without the dot, `S3 stores…` would be a
label."""


# -- the result ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class FormError:
    code: str
    line: int
    column: int
    message: str
    expected: str
    found: str
    next: str


@dataclass
class Node:
    """One addressable node, or the entry root (`kind` = `root`)."""

    address: str
    kind: str
    line: int
    last_line: int
    start: int
    end: int
    label: str | None = None
    slug: str | None = None
    block: Block | None = field(default=None, repr=False, compare=False)
    text_line: int = 0
    text_column: int = 0
    text: str = ""
    slot: str = ""
    title: str = ""
    body_start: int = 0
    label_line: int = 0
    label_column: int = 0
    declared: tuple[tuple[int, int, int], ...] = ()
    """Under a declared form, the source span the label rule reads, identity fields included, as one (line, first
    column, end column) per line: a declaration of the node, never a Citation (ADR-7.2)."""


@dataclass
class NodeTable:
    entry_id: str
    root: Node
    nodes: list[Node]
    errors: list[FormError]
    document: Document = field(repr=False)
    unaddressed: list[Node] = field(default_factory=list)
    """The headings below the title that the form gives no Address, each with none."""

    def find(self, address: str) -> Node | None:
        if address == self.entry_id:
            return self.root
        return next((node for node in self.nodes if node.address == address), None)

    def titled(self) -> list[Node]:
        """Every node that has a title, in the order of the document, one with no Address included."""
        return sorted([*self.nodes, *self.unaddressed], key=lambda node: node.line)


@dataclass(frozen=True)
class LabelRule:
    on: str
    shape: str
    syntax: str
    at: str = "start"
    scope: str = "entry"
    required: bool = False

    def to_json(self) -> dict[str, Any]:
        return {"on": self.on, "shape": self.shape, "syntax": self.syntax, "at": self.at, "scope": self.scope,
                "required": self.required}


UNLABELLED_NONE = "none"
UNLABELLED_DEFAULT = "default"


@dataclass(frozen=True)
class DocumentForm:
    """A registry's declared document form; `None` stands for the default form everywhere. `unlabelled` says what a
    node no rule labels is: nothing (`none`), or its default-form Address (`default`, ADR-4.2). `formers` are the
    registry's former prefixes, which a `{PREFIX}` or `{id}` field reads as its declared one (ADR-1.2): read from its
    ledger, not declared, so two forms that differ in them alone are one form."""

    labels: tuple[LabelRule, ...]
    unlabelled: str = UNLABELLED_NONE
    formers: tuple[str, ...] = field(default=(), compare=False)

    def to_json(self) -> dict[str, Any]:
        unlabelled = {"unlabelled": self.unlabelled} if self.unlabelled != UNLABELLED_NONE else {}
        return {"kind": "markdown", **unlabelled, "labels": [rule.to_json() for rule in self.labels]}

    def reading(self, formers: tuple[str, ...]) -> "DocumentForm":
        return replace(self, formers=formers)

    @property
    def reads_prefix(self) -> bool:
        return any(isinstance(part, SyntaxField) and part.kind in ("PREFIX", "id")
                   for rule in self.labels for part in parse_syntax(rule.syntax))


ANCHOR_PAIR = "anchor"
SYNTAX_PAIR = "syntax"
SAME = "same"
MIGRATED_PAIRS = (ANCHOR_PAIR, SYNTAX_PAIR)
"""The changes of Document form `tessr registry migrate` rewrites: pair 1, the default form to one required heading
token, and pair 2, the same rules under another syntax or position."""


def supported_pair(source: DocumentForm | None, target: DocumentForm | None) -> str | None:
    """`anchor` (pair 1), `syntax` (pair 2), `same`, or None for a pair this version does not support."""
    if source == target:
        return SAME
    if source is None and target is not None:
        headings = [rule for rule in target.labels if rule.on == "heading"]
        if (len(headings) == 1 and headings[0].shape == "token" and headings[0].required
                and target.unlabelled == UNLABELLED_NONE):
            return ANCHOR_PAIR
        return None
    if (source is not None and target is not None and len(source.labels) == len(target.labels)
            and source.unlabelled == target.unlabelled):
        if all(replace(old, syntax=new.syntax, at=new.at) == new for old, new in zip(source.labels, target.labels)):
            return SYNTAX_PAIR
    return None


def form_key(form: DocumentForm | None, slugs: str, row: bool = False) -> str:
    """What a node table depends on besides the bytes: the default form and its slug option, or the declared form's
    label rules, and whether the bytes are a heading row of a file registry (`row`: GFM tables, the first heading as
    root). It names inputs alone, never a version: the build a record's directory names stands for the code
    (ADR-6.2)."""
    mode = ";row" if row else ""
    if form is None:
        return f"default;slugs={slugs}{mode}"
    rules = ";".join(f"{r.on},{r.shape},{r.syntax!r},{r.at},{r.scope},{int(r.required)}" for r in form.labels)
    unlabelled = f";unlabelled=default;slugs={slugs}" if form.unlabelled == UNLABELLED_DEFAULT else ""
    formers = f";formers={','.join(form.formers)}" if form.formers and form.reads_prefix else ""
    return f"declared;{rules}{unlabelled}{formers}{mode}"


# -- label syntax ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SyntaxField:
    """A field of a label syntax (ADR-4.2): `label`, or an identity field, `id`, `PREFIX` or `n`; `width` is W of
    `{n:0W}`, 0 for `{n}`."""

    kind: str
    width: int = 0


SyntaxPart = str | SyntaxField
_SYNTAX_FIELD = re.compile(r"\{(label|id|PREFIX|n|n:0([1-9]))\}")
_PREFIX_FIELD = r"[A-Z][A-Z0-9]{0,7}"
_NUMBER_FIELD = r"[1-9][0-9]*"


def parse_syntax(syntax: str) -> tuple[SyntaxPart, ...] | None:
    """The literals and fields of a label syntax, in order, or None when it is not acceptable: `{{` and `}}`
    are literal braces; exactly one `{label}`; at most one number field (`{n}`, `{n:0W}`) and at most one prefix field
    (`{PREFIX}`), `{id}` counting as one of each; a literal between every two fields; no other brace."""
    parts: list[SyntaxPart] = []
    literal: list[str] = []
    index = 0
    while index < len(syntax):
        if syntax.startswith("{{", index) or syntax.startswith("}}", index):
            literal.append(syntax[index])
            index += 2
            continue
        if syntax[index] == "{":
            match = _SYNTAX_FIELD.match(syntax, index)
            if match is None:
                return None
            if literal:
                parts.append("".join(literal))
                literal = []
            elif parts:
                return None
            kind = "n" if match.group(1).startswith("n") else match.group(1)
            parts.append(SyntaxField(kind, int(match.group(2) or 0)))
            index = match.end()
            continue
        if syntax[index] == "}":
            return None
        literal.append(syntax[index])
        index += 1
    if literal:
        parts.append("".join(literal))
    kinds = [part.kind for part in parts if isinstance(part, SyntaxField)]
    if (kinds.count("label") != 1 or kinds.count("n") + kinds.count("id") > 1
            or kinds.count("PREFIX") + kinds.count("id") > 1):
        return None
    return tuple(parts)


def _identity(entry_id: str) -> tuple[str, int]:
    prefix, _, number = entry_id.rpartition("-")
    return prefix, int(number)


def render_label(rule: LabelRule, label: str, entry_id: str) -> str:
    """`label` written in `rule`'s syntax for the entry `entry_id`, its identity fields rendered from that id."""
    prefix, number = _identity(entry_id)
    out = []
    for part in parse_syntax(rule.syntax):
        if isinstance(part, str):
            out.append(part)
        elif part.kind == "label":
            out.append(label)
        elif part.kind == "id":
            out.append(entry_id)
        elif part.kind == "PREFIX":
            out.append(prefix)
        else:
            out.append(f"{number:0{part.width}d}")
    return "".join(out)


MISSING_LABEL = "a heading lacks a required label"
"""The message of the `E-FORM-LABEL` a heading without its required label gets (AC-49)."""


def _label_in_next(rule: LabelRule, entry_id: str) -> str:
    """The label of `rule` as a heading of `entry_id` holds it, empty where a `next:` does not repeat its syntax."""
    literals = [part for part in parse_syntax(rule.syntax) if isinstance(part, str)]
    return pattern_in_next(render_label(rule, "<label>", entry_id), literals, "", quotes=True)


def missing_label_next(rules: tuple[LabelRule, ...], entry_id: str) -> str:
    """That refusal's `next:` (AC-49, ADR-4.2): each required heading rule's label as a heading of `entry_id`
    holds it, in the order the form declares them, joined by `, ` and the last by ` or `; `{{` and `}}` as single
    braces, the identity fields as that entry's and the label field as `<label>`, so a reader copies the syntax rather
    than the configuration's escape."""
    written = [f"{_label_in_next(rule, entry_id) or 'the syntax named above'} ({rule.shape})" for rule in rules]
    listed = written[0] if len(written) == 1 else f"{', '.join(written[:-1])} or {written[-1]}"
    return f"write the label as {listed} in this heading"


@dataclass(frozen=True)
class _Compiled:
    rule: LabelRule
    pattern: re.Pattern[str]
    back: re.Pattern[str] | None = None
    """For a rule at the end of a text, its pattern read from there: it finds where the match starts in one read, where a
    search would read the text again from each character of it (ADR-40.2.2). None too where a digit of the
    syntax follows a padded number, whose width then says nothing from the end."""


def _number_pattern(width: int) -> str:
    """`{n}`: a number with no leading zero; `{n:0W}`: a number rendered with at least W digits, as the file-name
    template renders it, so exactly W digits holding a non-zero one, or more than W with no leading zero."""
    if width == 0:
        return _NUMBER_FIELD
    return rf"(?=[0-9]{{{width}}}(?![0-9]))0*[1-9][0-9]*|[1-9][0-9]{{{width - 1},}}"


def compile_rule(rule: LabelRule) -> _Compiled:
    """The rule's pattern: its literals, the label in its shape, and each identity field read for any entry, so that
    a node naming another entry matches and is refused rather than left unlabelled (ADR-4.2)."""
    pieces, back = [], []
    for part in parse_syntax(rule.syntax):
        if isinstance(part, str):
            pieces.append(re.escape(part))
            back.append(re.escape(part[::-1]))
        elif part.kind == "label":
            pieces.append(f"(?P<label>{SHAPES[rule.shape]})")
            back.append(_REVERSED[rule.shape])
        elif part.kind == "id":
            pieces.append(f"(?P<prefix>{_PREFIX_FIELD})-(?P<n>{_NUMBER_FIELD})")
            back.append("[0-9]*[1-9]-[A-Z0-9]{0,7}[A-Z]")
        elif part.kind == "PREFIX":
            pieces.append(f"(?P<prefix>{_PREFIX_FIELD})")
            back.append("[A-Z0-9]{0,7}[A-Z]")
        else:
            pieces.append(f"(?P<n>{_number_pattern(part.width)})")
            back.append(f"(?:[0-9]{{{part.width - 1},}}[1-9]|(?=[0-9]*[1-9])[0-9]{{{part.width}}})" if part.width
                        else "[0-9]*[1-9]")
    body = "".join(pieces)
    if rule.at != "end":
        return _Compiled(rule, re.compile(body))
    return _Compiled(rule, re.compile(body + r"\Z"), None if re.search(r"\{n:0[1-9]\}[0-9]", rule.syntax)
                     else re.compile("".join(reversed(back))))


@dataclass(frozen=True)
class LabelMatch:
    """A rule's match in a node's text: the label, the span the syntax reads, where the label starts, and the prefix
    and number its identity fields read (None for a field the syntax lacks)."""

    label: str
    start: int
    end: int
    label_start: int
    prefix: str | None = None
    number: int | None = None


def match_rule(compiled: _Compiled, text: str) -> LabelMatch | None:
    """The rule's match in `text`, None for none; a label of more than `SEGMENT_MAX` characters is no label, since each
    Address below it repeats it (ADR-40.2.2)."""
    if compiled.back is not None:
        found = compiled.back.match(text[::-1])
        match = compiled.pattern.match(text, len(text) - found.end()) if found is not None else None
    elif compiled.rule.at == "end":
        match = compiled.pattern.search(text)
    else:
        match = compiled.pattern.match(text)
    if match is None or len(match.group("label")) > SEGMENT_MAX:
        return None
    fields = match.groupdict()
    number = fields.get("n")
    return LabelMatch(match.group("label"), match.start(), match.end(), match.start("label"), fields.get("prefix"),
                      cited_number(number) if number is not None else None)


def claimed_entry(found: LabelMatch, entry_id: str, formers: tuple[str, ...]) -> str | None:
    """The entry a label names when it is not `entry_id` (ADR-4.2): a prefix field reading neither the entry's prefix
    nor one of its `formers`, or a number field reading another number; None when the label names its own entry or
    holds no identity field."""
    prefix, number = _identity(entry_id)
    other_prefix = found.prefix is not None and found.prefix != prefix and found.prefix not in formers
    other_number = found.number is not None and found.number != number
    if not other_prefix and not other_number:
        return None
    return f"{found.prefix if found.prefix is not None else prefix}-{found.number if found.number is not None else number}"


# -- structure shared by both forms ---------------------------------------------------------------------

@dataclass
class _Heading:
    block: Block
    level: int
    text: str
    line: int
    column: int


@dataclass
class _Item:
    block: Block
    parent_item: "_Item | None"
    section: _Heading | None
    position: int
    text: str | None
    line: int
    column: int


def _heading_of(block: Block) -> _Heading:
    first = block.lines[0] if block.lines else None
    raw = block.text().strip(" \t")
    if first is None:
        return _Heading(block, block.level, "", block.start_line, 0)
    leading = len(first.text) - len(first.text.lstrip(" \t"))
    return _Heading(block, block.level, raw, first.line, first.column + leading)


def _title_heading(headings: list[_Heading]) -> _Heading | None:
    """The root title among a document's top-level headings: the first one, where it alone has the level 1."""
    return headings[0] if headings and headings[0].level == 1 and sum(h.level == 1 for h in headings) == 1 else None


def _title_text(title: _Heading | None, source: Sequence[SourceLine]) -> str:
    """The text of the root title on one line, else the title the front matter states (UGD-8.1.6), else empty."""
    return _one_line(title.text) if title is not None else front_matter_title(source) or ""


def _structure(document: Document, row: bool = False) -> tuple[_Heading | None, list[_Heading], list[_Item]]:
    """The root title (if any), the top-level headings that are sections, and every addressable list item
    (top-level lists, and lists that are direct children of an item), in document order. A file registry's
    heading row (`row`) has its row heading, its first block, as its title whatever its level (UGD-12)."""
    headings = [_heading_of(block) for block in document.root.children if block.kind == "heading"]
    if row:
        first = document.root.children[0] if document.root.children else None
        title = headings[0] if headings and first is headings[0].block else None
    else:
        title = _title_heading(headings)
    sections = [heading for heading in headings if heading is not title]
    items: list[_Item] = []
    current: _Heading | None = None
    counters: dict[int, int] = {}
    by_block = {id(heading.block): heading for heading in headings}

    def walk_list(listing: Block, parent_item: _Item | None, section: _Heading | None, counter_key: int) -> None:
        for block in listing.children:
            counters[counter_key] = counters.get(counter_key, 0) + 1
            first = block.children[0] if block.children else None
            text = first.text() if first is not None and first.kind == "paragraph" else None
            line, column = (first.lines[0].line, first.lines[0].column) if text is not None else (block.start_line, 0)
            item = _Item(block, parent_item, section, counters[counter_key], text, line, column)
            items.append(item)
            for child in block.children:
                if child.kind == "list":
                    walk_list(child, item, section, id(block))

    for block in document.root.children:
        if block.kind == "heading":
            heading = by_block[id(block)]
            current = None if heading is title else heading
        elif block.kind == "list":
            walk_list(block, None, current, id(current.block) if current is not None else 0)
    return title, sections, items


def _section_parents(sections: list[_Heading]) -> dict[int, _Heading | None]:
    parents: dict[int, _Heading | None] = {}
    stack: list[_Heading] = []
    for heading in sections:
        while stack and stack[-1].level >= heading.level:
            stack.pop()
        parents[id(heading.block)] = stack[-1] if stack else None
        stack.append(heading)
    return parents


def _section_last_line(document: Document, sections: list[_Heading], index: int) -> int:
    heading = sections[index]
    end = len(document.source)
    for at in range(index + 1, len(sections)):
        if sections[at].level <= heading.level:
            end = sections[at].block.start_line - 1
            break
    return _trim_blank(document, heading.block.start_line, end)


def _trim_blank(document: Document, first: int, last: int) -> int:
    while last > first and document.source[last - 1].blank:
        last -= 1
    return last


def _source_at(block: Block, offset: int, leading: int = 0) -> tuple[int, int]:
    """The source line and 0-based character column of character `offset` of a block's text stripped of
    `leading` characters (a heading's text is stripped of its leading spaces and tabs)."""
    position = offset + leading
    for content in block.lines:
        if position <= len(content.text):
            return content.line, content.column + position
        position -= len(content.text) + 1
    last = block.lines[-1]
    return last.line, last.column + len(last.text)


def _leading(block: Block) -> int:
    raw = block.text()
    return len(raw) - len(raw.lstrip(" \t"))


def _node(document: Document, address: str, kind: str, first: int, last: int) -> Node:
    if not document.source:
        return Node(address, kind, 1, 1, 0, 0)
    return Node(address, kind, first, last, document.source[first - 1].start,
                document.source[last - 1].end_with_newline)


def _one_line(text: str) -> str:
    """A node's title (UGD-8.3) is one line: its source lines joined by one space, trimmed of spaces and tabs."""
    return " ".join(part.strip(" \t") for part in text.split("\n")).strip(" \t")


def _after_line(document: Document, line: int) -> int:
    """The byte offset after source line `line` and its terminator: where a node's body starts (UGD-8.3)."""
    return document.source[line - 1].end_with_newline if document.source else 0


def _root(document: Document, entry_id: str, title: _Heading | None, row: bool) -> Node:
    """The entry root; its title is the root title heading's text on one line, else, for a document (never a
    heading row), the title its front matter states (UGD-8.1.6), else empty; its `text_line`, the root title
    heading's first line (0 without one), where an entry declares its id (UGD-8.2): a front matter's title declares
    nothing."""
    if not document.source:
        return Node(entry_id, "root", 1, 0, 0, 0)
    root = Node(entry_id, "root", 1, len(document.source), 0, document.size)
    root.title = "" if row and title is None else _title_text(title, document.source)
    root.text_line = title.block.start_line if title is not None else 0
    return root


# -- the default form -------------------------------------------------------------------------------------

def _anchor_error(line: int, column: int, message: str, found: str) -> FormError:
    return FormError("E-FORM-ANCHOR", line, column, message,
                     "an anchor {#id} with id [A-Za-z][A-Za-z0-9-]{0,31}, unique in the entry and distinct from "
                     "every top-level slug, at most one per node, never on the title", found,
                     "rename or remove the anchor")


@dataclass
class _Anchor:
    value: str
    line: int
    column: int


def _heading_anchor(heading: _Heading, errors: list[FormError]) -> tuple[_Anchor | None, str]:
    """The heading's anchor (its last token, on the raw source, A3-A6, A16) and its text without it."""
    block = heading.block
    if not block.lines:
        return None, ""
    last = block.lines[-1]
    tokens = list(_TOKEN.finditer(last.text))
    if not tokens or not _ANCHOR_SHAPED.match(tokens[-1].group(0)):
        return None, heading.text
    token = tokens[-1]
    value = token.group(0)[2:-1]
    column = last.column + token.start() + 1
    if not ANCHOR_GRAMMAR.match(value):
        errors.append(_anchor_error(last.line, column, "the anchor breaks the anchor grammar", token.group(0)))
        return None, heading.text
    if len(tokens) > 1 and _ANCHOR_SHAPED.match(tokens[-2].group(0)):
        errors.append(_anchor_error(last.line, last.column + tokens[-2].start() + 1,
                                    "two anchors on one node", f"{tokens[-2].group(0)} {token.group(0)}"))
        return None, heading.text
    lines = [line.text for line in block.lines]
    lines[-1] = last.text[:token.start()]
    return _Anchor(value, last.line, column), "\n".join(lines).strip(" \t\n")


def _item_anchor(item: _Item, errors: list[FormError]) -> _Anchor | None:
    """An item's anchor: the first token of a first block that is a paragraph (A14), on the raw source."""
    if item.text is None:
        return None
    first = item.block.children[0].lines[0]
    tokens = list(_TOKEN.finditer(item.text))
    if not tokens or not _ANCHOR_SHAPED.match(tokens[0].group(0)):
        return None
    token = tokens[0]
    value = token.group(0)[2:-1]
    column = first.column + token.start() + 1
    if not ANCHOR_GRAMMAR.match(value):
        errors.append(_anchor_error(first.line, column, "the anchor breaks the anchor grammar", token.group(0)))
        return None
    if len(tokens) > 1 and _ANCHOR_SHAPED.match(tokens[1].group(0)):
        errors.append(_anchor_error(first.line, column, "two anchors on one node",
                                    f"{token.group(0)} {tokens[1].group(0)}"))
        return None
    return _Anchor(value, first.line, column)


def default_table(data: bytes, entry_id: str, slugs: str = DEFAULT_POLICY, row: bool = False) -> NodeTable:
    document = parse(data, tables=row)
    title, sections, items = _structure(document, row)
    errors: list[FormError] = []
    nodes: list[Node] = []
    if title is not None:
        anchor, _ = _heading_anchor(title, errors)
        if anchor is not None:
            errors.append(_anchor_error(anchor.line, anchor.column, "an anchor on the entry's title",
                                        "{#" + anchor.value + "}"))
    parents = _section_parents(sections)
    final_slug: dict[int, str] = {}
    address_of: dict[int, str] = {}
    anchors: list[tuple[_Anchor, str | None]] = []
    slot_of: dict[int, str] = {}
    taken: dict[int, dict[str, int]] = {}
    for index, heading in enumerate(sections):
        anchor, text = _heading_anchor(heading, errors)
        base = segment(plain_text(text, document.refmap), slugs)
        parent = parents[id(heading.block)]
        siblings = taken.setdefault(id(parent.block) if parent is not None else 0, {})
        final = base
        suffix = siblings.get(base, 2)  # Every suffix below is taken: a slug, and the first one to try after it.
        while final in siblings:
            final = f"{base}-{suffix}"
            suffix += 1
        siblings[base] = suffix
        siblings.setdefault(final, 2)
        final_slug[id(heading.block)] = final
        parent_address = address_of[id(parent.block)] if parent is not None else entry_id
        address = f"{entry_id}.{anchor.value}" if anchor is not None else f"{parent_address}.{final}"
        address_of[id(heading.block)] = address
        if anchor is not None:
            anchors.append((anchor, final if parent is None else None))
        node = _node(document, address, "heading", heading.block.start_line,
                     _section_last_line(document, sections, index))
        node.label = anchor.value if anchor is not None else None
        if anchor is not None:
            node.label_line, node.label_column = anchor.line, anchor.column + 1
        node.slug = final
        node.block, node.text_line, node.text_column, node.text = heading.block, heading.line, heading.column, heading.text
        node.slot = f"a:{anchor.value}" if anchor is not None else f"h:{index + 1}"
        node.title = _one_line(text)
        node.body_start = _after_line(document, max(heading.block.end_line, heading.block.start_line))
        slot_of[id(heading.block)] = node.slot
        nodes.append(node)
    item_address: dict[int, str] = {}
    for item in items:
        anchor = _item_anchor(item, errors)
        if item.parent_item is not None:
            owner = item_address[id(item.parent_item.block)]
            owner_slot = slot_of[id(item.parent_item.block)]
        elif item.section is not None:
            owner = address_of[id(item.section.block)]
            owner_slot = slot_of[id(item.section.block)]
        else:
            owner = entry_id
            owner_slot = "r"
        address = f"{entry_id}.{anchor.value}" if anchor is not None else f"{owner}.{item.position}"
        item_address[id(item.block)] = address
        if anchor is not None:
            anchors.append((anchor, None))
        node = _node(document, address, "item", item.block.start_line,
                     _trim_blank(document, item.block.start_line, max(item.block.end_line, item.block.start_line)))
        node.label = anchor.value if anchor is not None else None
        if anchor is not None:
            node.label_line, node.label_column = anchor.line, anchor.column + 1
        node.block, node.text_line, node.text_column, node.text = item.block, item.line, item.column, item.text or ""
        node.slot = f"a:{anchor.value}" if anchor is not None else f"i:{owner_slot}/{item.position}"
        first = (item.text or "").split("\n", 1)[0]
        node.title = _one_line(_TOKEN.sub("", first, count=1) if anchor is not None else first)
        node.body_start = _after_line(document, item.line if item.text is not None else item.block.start_line)
        slot_of[id(item.block)] = node.slot
        nodes.append(node)
    top_slugs = {final_slug[id(h.block)] for h in sections if parents[id(h.block)] is None}
    seen: dict[str, _Anchor] = {}
    for anchor, own_slug in sorted(anchors, key=lambda pair: (pair[0].line, pair[0].column)):
        folded = anchor.value.lower()
        if folded in seen:
            errors.append(_anchor_error(anchor.line, anchor.column, "the anchor is not unique in the entry",
                                        f"{{#{anchor.value}}}, also {{#{seen[folded].value}}} at line {seen[folded].line}"))
        elif folded in top_slugs and folded != (own_slug or "").lower():
            errors.append(_anchor_error(anchor.line, anchor.column,
                                        "the anchor equals a top-level section's slug, so the address is ambiguous",
                                        f"{{#{anchor.value}}}"))
        seen.setdefault(folded, anchor)
    nodes.sort(key=lambda node: node.line)
    errors.sort(key=lambda error: (error.line, error.column))
    return NodeTable(entry_id, _root(document, entry_id, title, row), nodes, errors, document)


# -- declared forms ---------------------------------------------------------------------------------------

def _label_error(line: int, column: int, message: str, found: str, next_action: str) -> FormError:
    return FormError("E-FORM-LABEL", line, column, message,
                     "every node at most one label, every address unique, every required label present, "
                     "no label on the root title, every label naming its own entry", found, next_action)


def _declared_spans(block: Block, start: int, end: int, leading: int = 0) -> tuple[tuple[int, int, int], ...]:
    """The source span of characters `start` to `end` of a block's text stripped of `leading` characters, as one
    (line, first column, end column) per source line it covers, columns 0-based and the end exclusive."""
    first_line, first_column = _source_at(block, start, leading)
    last_line, last_column = _source_at(block, end, leading)
    return tuple((content.line, first_column if content.line == first_line else content.column,
                  last_column if content.line == last_line else content.column + len(content.text))
                 for content in block.lines if first_line <= content.line <= last_line)


def declared_table(data: bytes, entry_id: str, form: DocumentForm, slugs: str, row: bool = False) -> NodeTable:
    return _declared(parse(data, tables=row), data, entry_id, form, slugs, row)


def heading_table(data: bytes, entry_id: str, form: DocumentForm | None, known: TopHeadings | None = None) -> NodeTable | None:
    """`node_table` of a document whose form reads its headings alone, its segments an earlier document held not read again
    (`top_headings`, `known`); None under a form that reads more."""
    if form is None or form.unlabelled != UNLABELLED_NONE or any(rule.on != "heading" for rule in form.labels):
        return None
    found = top_headings(data, tables=False, known=known)
    root = Block("document", 1)
    root.children = found.headings
    return _declared(Document(found.source, root, {}), data, entry_id, form, DEFAULT_POLICY, False)


def _declared(document: Document, data: bytes, entry_id: str, form: DocumentForm, slugs: str, row: bool) -> NodeTable:
    title, sections, items = _structure(document, row)
    compiled = [compile_rule(rule) for rule in form.labels]
    heading_rules = [rule for rule in compiled if rule.rule.on == "heading"]
    item_rules = [rule for rule in compiled if rule.rule.on == "item"]
    paragraph_rules = [rule for rule in compiled if rule.rule.on == PARAGRAPH]
    # The heading rules marked `required`, one set (ADR-4.2): every heading below the title carries one's label.
    required = tuple(rule.rule for rule in heading_rules if rule.rule.required)
    errors: list[FormError] = []

    def labels_of(text: str, rules: list[_Compiled]) -> list[tuple[_Compiled, LabelMatch]]:
        return [(rule, found) for rule in rules if (found := match_rule(rule, text)) is not None]

    if title is not None:
        for rule, found in labels_of(title.text, heading_rules):
            errors.append(_label_error(title.line, title.column + found.start + 1,
                                       "a heading label on the root title", title.text,
                                       "remove the label from the title: the root is addressed by the id alone"))
    parents = _section_parents(sections)
    labelled: dict[int, tuple[str, str]] = {}
    read: set[tuple[str, int]] = set()
    nodes: list[Node] = []
    candidates: list[tuple[Node, int]] = []

    def chosen(text: str | None, matches: list[tuple[_Compiled, LabelMatch]], line: int, column: int
               ) -> tuple[_Compiled, LabelMatch] | None:
        if len(matches) > 1:
            errors.append(_label_error(line, column + 1, "two label rules match one node", text,
                                       "change the node's text so that one rule matches, or narrow a rule"))
            return None
        return matches[0] if matches else None

    def contradicts(found: LabelMatch, kind: str, line: int, column: int) -> bool:
        """Whether the label names another entry, refused at its line (ADR-4.2): never left unlabelled."""
        other = claimed_entry(found, entry_id, form.formers)
        if other is None:
            return False
        node, place = {"heading": ("heading", "section"), PARAGRAPH: ("paragraph", "paragraph")}.get(kind, ("item", "item"))
        errors.append(_label_error(line, column + found.start + 1, "a label names another entry",
                                   f"{other}.{found.label} in {entry_id}",
                                   f"write {entry_id} in this {node}'s label, or move the {place} to {other}"))
        return True

    def nearest_labelled_heading(heading: _Heading | None) -> str | None:
        while heading is not None:
            if id(heading.block) in labelled:
                return labelled[id(heading.block)][0]
            heading = parents[id(heading.block)]
        return None

    for index, heading in enumerate(sections):
        matches = labels_of(heading.text, heading_rules) if heading.text is not None else []
        match = chosen(heading.text, matches, heading.line, heading.column)
        if required and not any(rule.rule.required for rule, _ in matches):
            errors.append(_label_error(heading.line, heading.column + 1, MISSING_LABEL,
                                       (heading.text or "an empty heading") + "".join(
                                           f"; the label's syntax is {literal(rule.syntax)}" for rule in required
                                           if not _label_in_next(rule, entry_id)), missing_label_next(required, entry_id)))
        if match is None:
            continue
        rule, found = match
        read.add(("heading", heading.block.start_line))
        if contradicts(found, "heading", heading.line, heading.column):
            continue
        owner = nearest_labelled_heading(parents[id(heading.block)]) if rule.rule.scope == "parent" else None
        address = f"{owner or entry_id}.{found.label}"
        labelled[id(heading.block)] = (address, found.label)
        node = _node(document, address, "heading", heading.block.start_line,
                     _section_last_line(document, sections, index))
        node.label, node.block = found.label, heading.block
        node.label_line, node.label_column = _source_at(heading.block, found.label_start, _leading(heading.block))
        node.text_line, node.text_column, node.text = heading.line, heading.column, heading.text
        node.declared = _declared_spans(heading.block, found.start, found.end, _leading(heading.block))
        node.slot = f"l:{address}"
        node.title = _one_line(heading.text[:found.start] + heading.text[found.end:])
        node.body_start = _after_line(document, max(heading.block.end_line, heading.block.start_line))
        nodes.append(node)
        candidates.append((node, heading.column + found.start))
    item_labelled: dict[int, str] = {}
    for item in items:
        match = chosen(item.text, labels_of(item.text, item_rules) if item.text is not None else [], item.line,
                       item.column)
        if match is None:
            continue
        rule, found = match
        read.add(("item", item.block.start_line))
        if contradicts(found, "item", item.line, item.column):
            continue
        owner = None
        if rule.rule.scope == "parent":
            walker = item.parent_item
            while walker is not None and id(walker.block) not in item_labelled:
                walker = walker.parent_item
            owner = item_labelled[id(walker.block)] if walker is not None else nearest_labelled_heading(item.section)
        address = f"{owner or entry_id}.{found.label}"
        item_labelled[id(item.block)] = address
        node = _node(document, address, "item", item.block.start_line,
                     _trim_blank(document, item.block.start_line, max(item.block.end_line, item.block.start_line)))
        node.label, node.block = found.label, item.block
        node.label_line, node.label_column = _source_at(item.block.children[0], found.label_start)
        node.text_line, node.text_column, node.text = item.line, item.column, item.text or ""
        node.declared = _declared_spans(item.block.children[0], found.start, found.end)
        node.slot = f"l:{address}"
        node.title = _one_line((item.text[:found.start] + item.text[found.end:]).split("\n", 1)[0])
        node.body_start = _after_line(document, item.line)
        nodes.append(node)
        candidates.append((node, item.column + found.start))
    if paragraph_rules:
        by_block = {id(heading.block): heading for heading in sections}
        section: _Heading | None = None
        for block in document.root.children:
            if block.kind == "heading":
                section = by_block.get(id(block))
                continue
            if block.kind != "paragraph" or not block.lines:
                continue
            text = block.text()
            first = block.lines[0]
            match = chosen(text, labels_of(text, paragraph_rules), first.line, first.column)
            if match is None:
                continue
            rule, found = match
            if contradicts(found, PARAGRAPH, first.line, first.column):
                continue
            owner = nearest_labelled_heading(section) if rule.rule.scope == "parent" else None
            address = f"{owner or entry_id}.{found.label}"
            node = _node(document, address, PARAGRAPH, block.start_line,
                         _trim_blank(document, block.start_line, max(block.end_line, block.start_line)))
            node.label, node.block = found.label, block
            node.label_line, node.label_column = _source_at(block, found.label_start)
            node.text_line, node.text_column, node.text = first.line, first.column, text
            node.declared = _declared_spans(block, found.start, found.end)
            node.slot = f"l:{address}"
            node.title = _one_line((text[:found.start] + text[found.end:]).split("\n", 1)[0])
            node.body_start = _after_line(document, first.line)
            nodes.append(node)
            candidates.append((node, first.column + found.start))
    if form.unlabelled == UNLABELLED_DEFAULT:
        _keep_default(default_table(data, entry_id, slugs, row), read, nodes, errors)
    seen: dict[str, Node] = {}
    for node, column in sorted(candidates, key=lambda pair: (pair[0].line, pair[1])):
        folded = node.address.lower()
        if folded in seen:
            errors.append(_label_error(node.text_line, column + 1, "two nodes reach one address",
                                       f"{node.address}, also reached at line {seen[folded].line}",
                                       "give one of the two nodes a different label"))
        seen.setdefault(folded, node)
    nodes.sort(key=lambda node: node.line)
    errors.sort(key=lambda error: (error.line, error.column))
    addressed = {node.line for node in nodes if node.kind == "heading"}
    unaddressed = []
    for index, heading in enumerate(sections):
        if heading.block.start_line not in addressed:
            node = _node(document, "", "heading", heading.block.start_line, _section_last_line(document, sections, index))
            node.title = _one_line(heading.text or "")
            node.body_start = _after_line(document, max(heading.block.end_line, heading.block.start_line))
            unaddressed.append(node)
    return NodeTable(entry_id, _root(document, entry_id, title, row), nodes, errors, document, unaddressed)


def _keep_default(default: NodeTable, read: set[tuple[str, int]], nodes: list[Node], errors: list[FormError]) -> None:
    """`unlabelled = "default"` (ADR-4.2): every node no rule reads keeps the Address the default form gives it,
    computed as with no declared form, with the default form's errors located on such a node or on the root title; a
    node a rule reads has its label's Address alone (RUL-30). A default Address equal to a label's, compared as A11
    compares anchors, is refused at the unlabelled node."""
    kept = [node for node in default.nodes if (node.kind, node.line) not in read]
    lines = {line for node in kept for line in range(node.text_line, _text_end(node) + 1)}
    errors.extend(error for error in default.errors if error.line in lines or error.line == default.root.text_line)
    labels = {node.address.lower(): node for node in nodes}
    for node in kept:
        label = labels.get(node.address.lower())
        if label is not None:
            errors.append(_label_error(node.text_line, node.text_column + 1,
                                       "an unlabelled node's default address equals a label's address",
                                       f"{node.address}, also the label {label.address} at line {label.line}",
                                       f"retitle or label this node, so that its address differs from {label.address}"))
            continue
        nodes.append(node)


def _text_end(node: Node) -> int:
    """The last source line of a node's own text: a heading's, or an item's first paragraph's."""
    block = node.block.children[0] if node.kind == "item" and node.block.children else node.block
    return max(block.end_line, node.text_line)


def structure_nodes(data: bytes) -> list[tuple[str, str]]:
    """Every non-root heading, every addressable list item and every paragraph a paragraph rule is matched against
    (ADR-26.2.26.5: the document's own, outside a list and a block quote) of a document, as (kind, raw text), in
    document order, from its one parse: the nodes a label rule is matched against, whatever the form."""
    document = parse(data)
    _, sections, items = _structure(document)
    nodes = [(heading.block.start_line, "heading", heading.text) for heading in sections]
    nodes += [(item.block.start_line, "item", item.text or "") for item in items]
    nodes += [(block.start_line, PARAGRAPH, block.text()) for block in document.root.children
              if block.kind == "paragraph" and block.lines]
    return [(kind, text) for _, kind, text in sorted(nodes)]


def root_title(document: Document) -> str:
    """The root title of the entry `document` holds, parsed already, as `default_table` reads it: its root title
    heading's text on one line, else the title its front matter states, else empty."""
    return _root(document, "X-1", _structure(document)[0], False).title


def document_title(data: bytes) -> str:
    """`root_title` of the document that `data` holds, its headings read by the segments that its versions share
    (`top_headings`)."""
    document = top_headings(data)
    return _title_text(_title_heading([_heading_of(block) for block in document.headings]), document.source) \
        if len(document.source) else ""


def body_text(data: bytes) -> str:
    """A document's text less the lines of its root title (`root_title`), what is blank at the end of a line and around the
    text left out."""
    document = parse(data)
    title = _structure(document)[0]
    said = range(title.block.start_line - 1, title.block.end_line) if title is not None \
        else front_matter_title_lines(document.source)
    return "\n".join(line.text.rstrip() for at, line in enumerate(document.source) if at not in said).strip()


def node_table(data: bytes, entry_id: str, form: DocumentForm | None, slugs: str = DEFAULT_POLICY,
               row: bool = False) -> NodeTable:
    if form is None:
        return default_table(data, entry_id, slugs, row)
    return declared_table(data, entry_id, form, slugs, row)


# -- the outline an entry shape reads --------------------------------------------------

@dataclass(frozen=True)
class OutlineHeading:
    """A top-level heading other than the root title: where its text starts (1-based column), its own last line,
    the last non-blank line of its range (deeper headings included), its raw text, its title
    and label as the form's heading label rules read them (the label syntax removed from the title; no label when
    no rule, or more than one, matches), and whether it is a direct child of the root."""

    line: int
    column: int
    end_line: int
    last_line: int
    text: str
    title: str
    label: str | None
    direct: bool


@dataclass(frozen=True)
class Outline:
    """An entry read for its shape: the document, its root title heading's line, column and last line (0 when it
    has none: the root then starts at line 1), the entry's last non-blank line (0 for an empty document), every
    top-level heading other than the title, in document order, and the bytes read."""

    document: Document
    root_line: int
    root_column: int
    root_end_line: int
    last_line: int
    headings: tuple[OutlineHeading, ...]
    data: bytes

    @property
    def lead_end(self) -> int:
        """The last line of the entry's lead: the line before its first heading after the root, or its last line."""
        return self.headings[0].line - 1 if self.headings else len(self.document.source)


def outline(data: bytes, form: DocumentForm | None, row: bool = False) -> Outline:
    """`data` read as an entry (a document, or a heading row's own bytes with `row`) for its shape."""
    document = parse(data, tables=row)
    title, sections, _ = _structure(document, row)
    parents = _section_parents(sections)
    rules = [compile_rule(rule) for rule in form.labels if rule.on == "heading"] if form is not None else []
    headings = []
    for index, heading in enumerate(sections):
        matches = [found for rule in rules if (found := match_rule(rule, heading.text)) is not None]
        found = matches[0] if len(matches) == 1 else None
        text = heading.text if found is None else heading.text[:found.start] + heading.text[found.end:]
        headings.append(OutlineHeading(heading.line, heading.column + 1,
                                       max(heading.block.end_line, heading.block.start_line),
                                       _section_last_line(document, sections, index), heading.text, _one_line(text),
                                       found.label if found is not None else None,
                                       parents[id(heading.block)] is None))
    last = _trim_blank(document, 1, len(document.source)) if document.source else 0
    if last == 1 and document.source and document.source[0].blank:
        last = 0
    if title is None:
        return Outline(document, 0, 0, 0, last, tuple(headings), data)
    return Outline(document, title.line, title.column + 1, max(title.block.end_line, title.block.start_line), last,
                   tuple(headings), data)
