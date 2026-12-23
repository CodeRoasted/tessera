"""Where a node's title stands in its root's text, and the title once the view's edits are made there (ADR-30.2.5): one
title for each node, which every copy of it in the file takes."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from .edits import Edit, line_end

SETEXT = re.compile(rb" {0,3}(?:=+|-+)[ \t]*\Z")
FENCE = re.compile(rb" {0,3}(?:```|~~~)")
FRONT_MATTER = re.compile(rb"---[ \t]*\r?\n(?:.*\n)*?(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)")
STATED = re.compile(rb"^title:[^\r\n]*", re.MULTILINE)


def paragraph(text: bytes, at: int) -> int:
    """The end of the paragraph that starts at `at`: a heading written with `#` is its one line."""
    end = line_end(text, at)
    if text[at:end].lstrip(b" ").startswith(b"#"):
        return end
    while end < len(text) and text[end:line_end(text, end)].strip():
        end = line_end(text, end)
    return end


def headings(text: bytes, start: int, inner: list[list[int]]) -> Iterator[tuple[int, int]]:
    """Each heading of `text` from `start` that stands in no range of `inner` and in no fence, whole."""
    skipped = sorted(inner)
    at = opened = start
    fenced = False
    while at < len(text):
        while skipped and skipped[0][1] <= at:
            skipped.pop(0)
        if skipped and skipped[0][0] <= at:
            at = opened = skipped[0][1]
            continue
        end = line_end(text, at)
        line = text[at:end].rstrip(b"\r\n")
        if FENCE.match(line):
            fenced = not fenced
        if fenced or not line.strip():
            opened = end
        elif line.lstrip(b" ").startswith(b"#"):
            yield at, end
            opened = end
        elif opened < at and SETEXT.fullmatch(line):
            yield opened, at
            opened = end
        at = end


def regions(node: dict[str, Any], text: bytes, inner: list[list[int]]) -> Iterator[tuple[int, int]]:
    """Where the title of `node` may stand in its root's `text`, `inner` the root's sections: a section's first
    paragraph; a root's headings, then the title its front matter states, then its first line, a table's row."""
    if node["parent"] is not None:
        yield node["within"][0], paragraph(text, node["within"][0])
        return
    front = FRONT_MATTER.match(text)
    yield from headings(text, front.end() if front else 0, inner)
    if front is not None:
        yield from (stated.span() for stated in STATED.finditer(text, 0, front.end()))
    elif text.lstrip(b" ").startswith(b"|"):
        yield 0, line_end(text, 0)


def place(node: dict[str, Any], text: bytes, inner: list[list[int]]) -> tuple[int, int] | None:
    """The `[start, end)` of the title of `node` in its root's `text`, its words parted there by any blanks; None when
    no region of it holds them."""
    words = [re.escape(word).replace(rb"\|", rb"\\?\|") for word in (node["title"] or "").encode("utf-8").split()]
    pattern = re.compile(rb"\s+".join(words)) if words else None
    found = (pattern.search(text, *region) for region in regions(node, text, inner)) if pattern else ()
    return next((match.span() for match in found if match is not None), None)


def titled(node: dict[str, Any], text: bytes, inner: list[list[int]], edits: list[Edit]) -> tuple[str | None, bool]:
    """The title of `node` with the `edits` made in its root's `text` that meet it, sorted and apart, and whether it
    can be served: a title that no region holds as the graph writes it cannot be cut, and is not when an edit meets a
    region."""
    title = node["title"]
    if not edits or title is None:
        return title, True
    stands = place(node, text, inner)
    if stands is None:
        return title, not any(edit.meets(*region) for region in regions(node, text, inner) for edit in edits)
    met = [edit for edit in edits if edit.meets(*stands)]
    if not met:
        return title, True
    out = []
    at = min(stands[0], met[0].start)
    for edit in met:
        out += [text[at:edit.start], edit.new]
        at = edit.end
    return " ".join(b"".join([*out, text[at:stands[1]]]).decode("utf-8").split()), True


def last_title(node: dict[str, Any]) -> str | None:
    """The title of an Entry the tree no longer holds: the first heading of its last text, less its marks and the
    Entry's Address it opens with."""
    text = (node.get("text") or "").encode("utf-8")
    front = FRONT_MATTER.match(text)
    first = next(headings(text, front.end() if front else 0, []), None)
    if first is None:
        return None
    written = " ".join(text[slice(*first)].decode("utf-8").split())
    bare = re.sub(r"^#+ *| +#+$", "", written)
    prefix, _, number = node["address"].rpartition("-")
    return re.sub(rf"^{re.escape(prefix)}-0*{number}\b[\s—–:.-]*", "", bare) or None
