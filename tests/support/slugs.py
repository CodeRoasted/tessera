"""The heading texts of the slug fixture inputs: the template and slug tests share them."""

from __future__ import annotations

import re

from support.world import FIXTURES


FIXTURE = FIXTURES / "slugs"


def fixture_heading_texts() -> list[str]:
    """The raw text of every ATX and setext heading line of the AC-32 fixture's inputs that is a valid mint
    title (UG-1.2: 1-200 characters, one line, no surrounding whitespace), deduplicated in file order."""
    atx = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
    underline = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
    titles: list[str] = []
    for path in sorted((FIXTURE / "inputs").glob("*.md")):
        lines = path.read_text("utf-8").split("\n")
        for index, line in enumerate(lines):
            match = atx.match(line)
            if match:
                titles.append((match.group(1) or "").strip())
            elif index + 1 < len(lines) and underline.match(lines[index + 1]) and line.strip():
                titles.append(line.strip())
    valid = [title for title in titles if title and len(title) <= 200 and title == title.strip()]
    return list(dict.fromkeys(valid))
