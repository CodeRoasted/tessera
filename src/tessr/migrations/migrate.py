"""Form migrations: move a registry's documents from the document form the desired
state declares (source) to the one the working-tree declaration states (target), rewriting every
citation whose address changes, refusing one whose node has no address under the target.

The three pairs this version supports:
1. the default form -> a declared form whose one heading rule has `shape = "token"` and
   `required = true`: every heading without a label receives one (its slug if unique among the entry's
   headings, else its slug path joined by `-`, suffixed `-2`, `-3`… while taken, `s` before a leading
   digit), and a default-form anchor is rewritten into the target syntax with its own value (on an item,
   when a target item rule's shape accepts it);
2. two declared forms identical but for each rule's `syntax` and `at`: every label is rewritten in
   place, no address changes;
3. a directory registry -> a file registry with heading rows of level 2 whose syntax states the id first: one row per
   entry in id order, each the entry's document with its root heading written in the row syntax and every other
   top-level heading one level down, so no address changes; the entry files are deleted, and the entries bind by
   the numbers their rows state ("bound (other kind)").

Edits never add or remove a line, so a node keeps its line, and the address map pairs each source node
with the target node starting on the same line. A document the source form refuses refuses the plan with
that form's errors: its current addresses are unknown. Pair 1's output reads cleanly under the
default form (A12 does not compare an anchor with its own heading's slug), so a rerun before the
configuration lands is empty."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from ..citations.citations import Citation, rewrite
from ..config.detect import unified_diff
from ..config.template import name_title
from ..documents.forms import (ANCHOR_GRAMMAR, ANCHOR_PAIR, SHAPES, DocumentForm, LabelRule, Node, NodeTable,
                               compile_rule, declared_table, default_table, match_rule, render_label)
from ..documents.markdown import ContentLine, parse
from ..documents.rows import HEADING, ID_FIELD, RowForm, heading_row_bytes
from ..foundation.errors import Diagnostic, TesseraError, fail
from ..registries.moves import SectionMove

_HEADING_ANCHOR = re.compile(r"[ \t]*\{#[A-Za-z][A-Za-z0-9-]{0,31}\}[ \t]*\Z")
_ITEM_ANCHOR = re.compile(r"\{#[A-Za-z][A-Za-z0-9-]{0,31}\}(?:[ \t]+|\Z)")

Edit = tuple[int, int, int, str]


@dataclass
class DocumentChange:
    path: str
    entry_id: str
    before: bytes
    after: bytes
    address_map: dict[str, str | None]
    sections: tuple[SectionMove, ...] = ()
    """A section move for each heading the migration rewrites: the form step follows a node only by its
    heading line and body unchanged (ADR-6.2), so each rewritten heading is followed by its line in the moves file."""


FORM_CHANGE_NEXT = (
    "in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr fix "
    "renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix")
"""What follows a document form change no migration rewrites (UGD-2, UGD-7.1, AC-280): `detect`'s
form next and `migrate`'s refusal of the pair both name it; the form change is judged by the form it declares, so the
commit that makes it carries a renumber pair for each Citation whose section the form change left unproven
(`E-CITE-IDENTITY`), named first, since a `tessr fix` run before it rewrites a Citation on the same line into one the
renumber then refuses, then the citation rewrites its `E-CITE-STALE` findings plan."""

ROWS_NEXT = "keep the storage kind, or declare level-2 heading rows that state the id first, then plan again"
"""What follows a refused change of storage kind (pair 3 is the one a migration rewrites)."""


def form_error(location: str, message: str, found: str, next_action: str) -> TesseraError:
    """`E-MIGRATE-FORM` at `location`, its `next:` the remedy of that site (AC-280): never `tessr setup detect`,
    which writes the declaration that the refused migration reads."""
    return fail("E-MIGRATE-FORM", location, message, "a form migration this version supports (UG-16.3)", found,
                next_action)


def _content(node: Node) -> list[ContentLine]:
    """The source lines of the text a label rule reads in `node`: an item's first block if it is a paragraph, none
    otherwise; a heading's or a paragraph's own lines."""
    if node.kind != "item":
        return node.block.lines
    first = node.block.children[0] if node.block.children else None
    return first.lines if first is not None and first.kind == "paragraph" else []


def _end_of(line: ContentLine) -> int:
    return line.column + len(line.text.rstrip(" \t"))


def _write(lines: list[ContentLine], rule: LabelRule, label: str, removed: Edit | None, entry_id: str) -> list[Edit]:
    """Write `label` in `rule`'s syntax at the node's start or end, its identity fields those of `entry_id`, after
    `removed` (the old label's span). When the old label sat where the new one goes, the two are one replacement."""
    rendered = render_label(rule, label, entry_id)
    first, last = lines[0], lines[-1]
    if removed is not None:
        line_no, start, end, _ = removed
        at_start = line_no == first.line and start == first.column
        at_end = line_no == last.line and end >= _end_of(last)
        if (rule.at == "start" and at_start) or (rule.at == "end" and at_end):
            return [(line_no, start, end, rendered)]
    edits = [removed] if removed is not None else []
    if rule.at == "start":
        edits.append((first.line, first.column, first.column, rendered))
    else:
        position = _end_of(last)
        if removed is not None and removed[0] == last.line and removed[2] >= position:
            position = removed[1]
        edits.append((last.line, position, position, rendered))
    return edits


def _heading_labels(table: NodeTable) -> dict[int, str]:
    """Pair 1's generated label for every heading that has none, keyed by line."""
    headings = [node for node in table.nodes if node.kind == "heading"]
    paths: dict[int, list[str]] = {}
    stack: list[Node] = []
    for node in headings:
        while stack and stack[-1].block.level >= node.block.level:
            stack.pop()
        paths[node.line] = [parent.slug for parent in stack] + [node.slug]
        stack.append(node)
    counts: dict[str, int] = {}
    for node in headings:
        counts[node.slug] = counts.get(node.slug, 0) + 1
    taken = {node.label.lower() for node in table.nodes if node.label is not None}
    generated: dict[int, str] = {}
    for node in headings:
        if node.label is not None:
            continue
        base = node.slug if counts[node.slug] == 1 else "-".join(paths[node.line])
        base = "s" + base if base[:1].isdigit() else base
        label, suffix = base, 2
        while label.lower() in taken:
            label, suffix = f"{base}-{suffix}", suffix + 1
        taken.add(label.lower())
        generated[node.line] = label
    return generated


def _anchor_span(lines: list[ContentLine], kind: str) -> Edit:
    if kind == "heading":
        last = lines[-1]
        match = _HEADING_ANCHOR.search(last.text)
        return last.line, last.column + match.start(), last.column + len(last.text), ""
    first = lines[0]
    match = _ITEM_ANCHOR.match(first.text)
    return first.line, first.column, first.column + match.end(), ""


def _anchor_edits(path: str, old: NodeTable, target: DocumentForm) -> list[Edit]:
    rules = [compile_rule(rule) for rule in target.labels]
    heading_rule = next(rule.rule for rule in rules if rule.rule.on == "heading")
    generated = _heading_labels(old)
    edits: list[Edit] = []
    for node in old.nodes:
        lines = _content(node)
        own = [rule for rule in rules if rule.rule.on == node.kind]
        if not lines or any(match_rule(rule, node.text) is not None for rule in own):
            continue
        removed = _anchor_span(lines, node.kind) if node.label is not None else None
        if node.kind == "heading":
            label = node.label if node.label is not None else generated[node.line]
            if not ANCHOR_GRAMMAR.match(label):
                raise form_error(f"{path}:{node.text_line}:{node.text_column + 1}",
                                 "a generated label is not a token label of at most 32 characters", label,
                                 "give that heading a label of at most 32 characters by hand, then plan again")
            edits.extend(_write(lines, heading_rule, label, removed, old.entry_id))
        elif node.label is not None:
            fitting = next((rule.rule for rule in own if re.fullmatch(SHAPES[rule.rule.shape], node.label)), None)
            if fitting is not None:
                edits.extend(_write(lines, fitting, node.label, removed, old.entry_id))
    return edits


def _syntax_edits(old: NodeTable, source: DocumentForm, target: DocumentForm) -> list[Edit]:
    edits: list[Edit] = []
    pairs = list(zip([compile_rule(rule) for rule in source.labels], target.labels))
    for node in old.nodes:
        lines = _content(node)
        for old_rule, new_rule in pairs:
            if old_rule.rule.on != node.kind or match_rule(old_rule, node.text) is None:
                continue
            line = lines[0] if old_rule.rule.at == "start" else lines[-1]
            found = match_rule(old_rule, line.text.rstrip(" \t") if old_rule.rule.at == "end" else line.text)
            removed = (line.line, line.column + found.start, line.column + found.end, "")
            edits.extend(_write(lines, new_rule, found.label, removed, old.entry_id))
            break
    return edits


def migrate_document(path: str, entry_id: str, data: bytes, slugs: str, source: DocumentForm | None,
                     target: DocumentForm, pair: str, body_hash: Callable[[bytes], str]) -> DocumentChange:
    """The document at `path` migrated from `source` to `target`: its bytes after, where each address goes, and a
    `section` line per heading the migration rewrites, carrying the hash `body_hash` gives the heading's body before
    it (ADR-6.2's body identity)."""
    old = default_table(data, entry_id, slugs) if pair == ANCHOR_PAIR else declared_table(data, entry_id, source, slugs)
    if old.errors:
        raise TesseraError([Diagnostic(e.code, f"{path}:{e.line}:{e.column}", e.message, e.expected, e.found, e.next)
                            for e in old.errors])
    edits = _anchor_edits(path, old, target) if pair == ANCHOR_PAIR else _syntax_edits(old, source, target)
    after = rewrite(data, edits)
    new = declared_table(after, entry_id, target, slugs)
    if new.errors:
        first = new.errors[0]
        raise form_error(f"{path}:{first.line}:{first.column}",
                         f"the migrated document would break the target form ({first.message})", first.found,
                         "label that node by hand in the target syntax, then plan again")
    by_line = {(node.kind, node.line): node for node in new.nodes}
    address_map = {node.address: by_line[(node.kind, node.line)].address if (node.kind, node.line) in by_line
                   else None for node in old.nodes}
    sections = tuple(SectionMove(node.address, node.title, moved.address, moved.title,
                                 body_hash(data[min(node.body_start, node.end):node.end])) for node in old.nodes
                     if node.kind == "heading" and (moved := by_line.get((node.kind, node.line))) is not None
                     and data[node.start:node.body_start] != after[moved.start:moved.body_start])
    return DocumentChange(path, entry_id, data, after, address_map, sections)


def unified(path: str, before: bytes, after: bytes) -> str:
    """The unified diff of the file `path`, a text an answer holds: bytes that are not UTF-8 read U+FFFD in it, so the
    diff of a file holding some is read, and does not apply."""
    return unified_diff(path, before.decode("utf-8", "replace"), after.decode("utf-8", "replace"))


@dataclass(frozen=True)
class CitationRewrite:
    citation: Citation
    target: str

    def to_json(self) -> dict:
        return {"path": self.citation.path, "line": self.citation.line, "column": self.citation.column,
                "from": self.citation.address, "to": self.target}


def orphan_error(citation: Citation) -> Diagnostic:
    return Diagnostic("E-MIGRATE-ORPHAN", citation.location,
                      f"{citation.address} cites a node that has no address under the target form",
                      "every cited node addressable under the target form", f"no address for {citation.address}",
                      "label that node first (write a label a target rule matches), then plan again")


# -- pair 3: a directory registry -> a file registry with heading rows ---------------------------------

ROWS_PAIR = "rows"
DEEPEST_HEADING = 6


def supported_rows(form: RowForm | None) -> bool:
    """Pair 3's target row form: heading rows of level 2 whose syntax states the id first."""
    return form is not None and form.on == HEADING and form.level == 2 and form.syntax.startswith(ID_FIELD)


def row_text(path: str, entry_id: str, number: int, data: bytes, form: RowForm, prefixes: tuple[str, ...]) -> bytes:
    """An entry's document as a heading row: its root heading rewritten in the row syntax one level down, every
    other top-level heading one level down, so section paths, slugs and labels are unchanged inside the row
    (UGD-12: a row is read with its row heading as its root). The row's title is the document's name title (ADR-8.2):
    the root heading's text less an id lead for `number`, in one of `prefixes` or as digits alone."""
    document = parse(data)
    blocks = document.root.children
    headings = [block for block in blocks if block.kind == "heading"]
    root = blocks[0] if blocks else None
    if root is None or root.kind != "heading" or root.level != 1 or root.setext:
        raise form_error(path, "the document does not open with its one level-1 ATX title heading",
                         "no title heading first", "open it with one level-1 ATX title heading, then plan again")
    for heading in headings:
        line = document.source[heading.start_line - 1]
        where = f"{path}:{heading.start_line}:1"
        if heading.setext:
            raise form_error(where, "a setext heading cannot move down one level in place", line.text.strip(),
                             "write that heading as ATX, then plan again")
        if heading is not root and heading.level == 1:
            raise form_error(where, "a second level-1 heading would open a row", line.text.strip(),
                             "make it level 2 or deeper, then plan again")
        if heading.level == DEEPEST_HEADING:
            raise form_error(where, "a level-6 heading cannot move down one level", line.text.strip(),
                             "write that heading at level 5 or above and commit it, then plan again; to list each citation "
                             "its new address breaks: tessr check")
    if data[:document.source[root.start_line - 1].start].strip():
        raise form_error(path, "content before the title heading would fall into the previous row",
                         "content before the title heading", "move that content below the title, then plan again")
    title_text = root.text().strip(" \t")
    title = name_title(title_text, prefixes, number)
    if title == "":
        raise form_error(path, "the title heading holds no title to write in the row syntax", title_text,
                         "write a title after the id, then plan again")
    out = bytearray()
    first = document.source[root.start_line - 1]
    out += heading_row_bytes(form, entry_id, title)
    position = first.end_with_newline
    for heading in headings[1:]:
        line = document.source[heading.start_line - 1]
        offset = line.start + line.text.index("#")
        out += data[position:offset] + b"#"
        position = offset
    out += data[position:]
    if not out.endswith(b"\n"):
        out += b"\n"
    return bytes(out)


def rows_file(title: str, rows: list[bytes]) -> bytes:
    """The target file: the registry's title as its root heading, then each row, a blank line apart."""
    out = f"# {title}\n".encode("utf-8")
    for row in rows:
        out += b"\n" + row.rstrip(b"\n") + b"\n"
    return out
