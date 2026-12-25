"""The anchors a link's `#fragment` may name (UGD-7.1, ADR-8.2), computed from the carried Unicode 15.0.0 tables
(`foundation.slug.lowercase`), never from the runtime, so every supported Python release gives the same set.

- **A markdown file** (read as GitHub renders it, CommonMark with the table extension): each heading's anchor by
  GitHub's rule, in document order: its plain text in lower case (the full lower-case mapping), every character that
  is not a letter, a mark, a number, a space, `-` or `_` dropped, each space a `-`; an anchor already given to an
  earlier heading gets `-1`, the next `-2`. Then every `id` and `name` attribute of its raw HTML, in HTML blocks and
  inline. Markdown code holds no anchor.
- **Any other text file**: its line count, which `#L<n>` and `#L<n>-L<m>` are judged against (`line_fragment`); any
  other fragment on it is not judged."""

from __future__ import annotations

import re

from ..foundation.numbers import number_of
from ..foundation.slug import category_class, lowercase
from .markdown import Block, inline, parse, plain_text, split_row

ANCHOR_KEPT = frozenset("LnceNd")
ANCHOR_KEPT_CHARACTERS = frozenset(" -_")
LINE_FRAGMENT = re.compile(r"L([0-9]+)(?:-L([0-9]+))?")
_OPEN_TAG = re.compile(r"<[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>")
_ID_ATTRIBUTE = re.compile(r"""\s(?:id|name)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.IGNORECASE)


def heading_anchor(text: str) -> str:
    """GitHub's anchor of a heading whose plain text is `text`, before the suffix a repeated anchor takes."""
    kept = [char for char in lowercase(text)
            if char in ANCHOR_KEPT_CHARACTERS or category_class(ord(char)) in ANCHOR_KEPT]
    return "".join(kept).replace(" ", "-")


def _html_ids(html: str) -> list[str]:
    out = []
    for tag in _OPEN_TAG.findall(html):
        for match in _ID_ATTRIBUTE.finditer(tag):
            out.append(next(group for group in match.groups() if group is not None))
    return out


def markdown_anchors(data: bytes) -> list[str]:
    """Every anchor of a markdown file: the headings' anchors in document order, then the HTML ids and names."""
    headings, ids = _anchors(data)
    return [anchor for _, anchor in headings] + ids


def heading_anchors(data: bytes) -> list[tuple[int, str]]:
    """Each heading's anchor of a markdown file, in document order, with the heading's first line: the anchors of
    `markdown_anchors` a heading gives, and where."""
    return _anchors(data)[0]


def _anchors(data: bytes) -> tuple[list[tuple[int, str]], list[str]]:
    """A markdown file's heading anchors, each with its heading's first line, and its HTML ids and names."""
    document = parse(data, tables=True)
    headings: list[tuple[int, str]] = []
    ids: list[str] = []
    used: dict[str, int] = {}

    def visit(block: Block) -> None:
        if block.kind == "heading":
            base = heading_anchor(plain_text(block.text(), document.refmap))
            count = used.get(base, 0)
            used[base] = count + 1
            headings.append((block.start_line, base if count == 0 else f"{base}-{count}"))
        if block.kind == "html_block":
            ids.extend(_html_ids(block.text()))
        if block.kind in ("paragraph", "heading") and block.lines:
            for tag in inline(block.text(), document.refmap).html:
                ids.extend(_html_ids(tag))
        if block.kind == "table":
            for content in block.lines:
                for cell in split_row(content.text):
                    for tag in inline(cell.text, document.refmap).html:
                        ids.extend(_html_ids(tag))
        for child in block.children:
            visit(child)

    visit(document.root)
    return headings, ids


def line_count(data: bytes) -> int:
    """The lines of a text file as git counts them: a line feed ends a line, and a last line needs none."""
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def line_fragment(fragment: str) -> tuple[int, int] | None:
    """The first and last line `#L<n>` or `#L<n>-L<m>` names, 0 for a number too long to be one (`number_of`); None for
    any other fragment."""
    match = LINE_FRAGMENT.fullmatch(fragment)
    if match is None:
        return None
    first = number_of(match.group(1)) or 0
    return first, (number_of(match.group(2)) or 0) if match.group(2) is not None else first
