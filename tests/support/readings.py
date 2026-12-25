"""What markdown texts are read as, digested, so that a reader made linear is compared with the one before it, which no
test can import beside it. `tests/fixtures/readings.json` holds the digests that the reader of `RECORDED_AT` gave.
Its texts are drawn from a hash, never from `random`, whose draws a Python version may change.

No text nests past 32 levels or holds an id beside an underscore: the same change reads both otherwise, on purpose."""

from __future__ import annotations

import hashlib
import json
import re

from support.world import FIXTURES
from tessr.citations.citations import padded_pattern, scan, token_pattern
from tessr.citations.directives import IGNORE, NEXT_LINE
from tessr.config import wildmatch
from tessr.documents.anchors import heading_anchors, markdown_anchors
from tessr.documents.forms import node_table, outline
from tessr.documents.rows import RowForm, read_rows
from tessr.foundation.slug import DEFAULT_POLICY

RECORDED_AT = "9fdc7dc7"
RECORDED = FIXTURES / "readings.json"
GROUP = 10
"""How many texts one digest stands for."""
TEXTS = 6_000
PATTERNS = 3_000

_ID, _PADDED = "REC-" + "1", "REC-" + "01"
_MARKS = ["[", "](", ")", "[a](b)", "![", "[a][", "]", "][a]", "[a]: b", "[a]: <b> 'c'", "(", "<", ">", "<!--", "-->",
          "<?", "?>", "<!A", "<![CDATA[", "]]>", '<a id="', '"', "'", "/>", "&", "&amp;", "&#35;", ";", "`", "``", "```",
          "~~~", "*", "**", "***", "\\", "|", "|a|b|", "|---|---|", "|-|", ":", "=", "===", "---", "#", "##", "# a", "- ", "+ ",
          "1. ", "2) ", "> ", "a", "b", "é", "  ", "    ", "\t", " ", ".", "https://a.b/c", "<https://a.b>"]
_LINES = ["\n", "\n", "\n", "\n\n", "\r\n", "  \n", "\\\n", "\n    ", "\n  ", "\n> ", "\n- ", "\n```\n", "\n---\n", "\n===\n",
          "\n| a | b |\n|---|---|\n", "\n" + "<" * 7 + " a\n", "\n" + "=" * 7 + "\n", "\n" + ">" * 7 + " b\n", "\n# ", "\n## "]
_IDS = [_ID, _ID + ".1.a", _PADDED, "x:" + f":{_ID}", f"[{_ID}](b.md#c)", f"`{_ID}`", f" {IGNORE} a ", f"<!-- {IGNORE} a -->",
        f" {NEXT_LINE} a\n"]
ALPHABETS = (_MARKS + _LINES + _IDS, _MARKS + _LINES + ["_", "__", "_a_", "*a_", "a_b"])
"""The pieces of a text: marks and ids, then marks and underscores."""
_NESTS = re.compile(r">|(?:[-+*]|[0-9][.)])(?=\s|$)", re.MULTILINE)
"""What can open a level."""
_FORMS = (RowForm("heading", level=2), RowForm("table", column="a", key="text"))
_TOKEN, _TOKEN_PADDED = token_pattern(["REC"], []), padded_pattern(["REC"])


def _drawn(seed: str, pieces: list[str], most: int) -> list[str]:
    """Up to `most` of `pieces`, as `seed` draws them."""
    stream = hashlib.shake_256(seed.encode("utf-8")).digest(2 + 2 * most)
    numbers = [int.from_bytes(stream[at:at + 2], "big") for at in range(0, len(stream), 2)]
    return [pieces[number % len(pieces)] for number in numbers[1:2 + numbers[0] % most]]


def text(number: int) -> bytes:
    """Text `number`: 40 pieces or fewer, cut before one that could open a level past the 32nd; one text in eight stands
    below as many as 28 levels of its own."""
    written = "".join(_drawn(f"levels {number}", ["> ", "- "], 1)) * (1 + number // 8 % 28) if number % 8 == 0 else ""
    for piece in _drawn(f"text {number}", ALPHABETS[number % len(ALPHABETS)], 40):
        if len(_NESTS.findall(written + piece)) > 32:
            break
        written += piece
    return written.encode("utf-8")


def reading(data: bytes, prefixes: tuple[str, ...] = ()) -> str:
    """What `data` is read as: its citations, padded ids, foreign citations, links, conflicts, directives, anchors,
    headings, parts and rows."""
    token, padded = (token_pattern(prefixes, []), padded_pattern(prefixes)) if prefixes else (_TOKEN, _TOKEN_PADDED)
    found = scan("a.md", data, token, padded, DEFAULT_POLICY)
    table = node_table(data, _ID, None)
    rows = [read_rows(data, form, "REC", ["RULE"], DEFAULT_POLICY) for form in _FORMS]
    return repr((
        [[(item.line, item.start, item.end, item.written) for item in listed]
         for listed in (found.citations, found.lookalikes, found.exempt, found.foreign)],
        [(link.line, link.start, link.destination, link.end_line, link.end, link.destination_line,
          link.destination_start, link.destination_end) for link in found.links],
        [tuple(conflict) for conflict in found.conflicts],
        [(line, one.start, one.form, one.reason, one.end, target) for line, one, target in found.directives],
        markdown_anchors(data), heading_anchors(data),
        [(heading.line, heading.end_line, heading.last_line, heading.text, heading.title) for heading in outline(data, None).headings],
        [(node.address, node.title, node.line, node.last_line, node.start, node.end) for node in table.nodes],
        [[(row.key, row.number, row.title, row.line, row.last_line, row.start, row.end) for row in rows_.rows]
         for rows_ in rows]))


def digest(parts: list[str], length: int = 10) -> str:
    return hashlib.sha256("\0".join(parts).encode("utf-8", "surrogatepass")).hexdigest()[:length]


def group(first: int) -> str:
    """The digest of the `GROUP` texts from `first`."""
    return digest([reading(text(number)) for number in range(first, first + GROUP)])


_PATTERN = ["*", "**", "?", "a", "b", "/", "**/", "/**", "[ab]", "[!a]", ".", "*a", "*b"]
_NAMES = ["".join(_drawn(f"name {number}", ["a", "b", "ab", "/", ".", "a.b", "c"], 8)) for number in range(60)]


def pattern(number: int) -> str:
    return "".join(_drawn(f"pattern {number}", _PATTERN, 7))


def matched(first: int) -> str:
    """The digest of what the patterns from `first`, as many as `GROUP`, match among `_NAMES`."""
    return digest([repr([wildmatch.matches(pattern(number), name) for name in _NAMES])
                   for number in range(first, first + GROUP) if wildmatch.check(pattern(number)) is None])


def recorded() -> dict:
    return json.loads(RECORDED.read_text("utf-8"))
