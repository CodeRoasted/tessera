"""File names that no line can carry (ADR-26.2.24.14), and what a refusal over one does that the contract forbids.

Each name is two words with the character between them, so a line that holds either word tells of the file."""

from __future__ import annotations

import re

from support.paste import grammar_defects

CHARACTERS = {"a line feed": "\n", "an escape character": "\x1b", "U+200F": "\u200f", "U+202E": "\u202e",
              "U+2028": "\u2028", "byte 0xFF": "\udcff"}
"""`\\udcff` is how Python writes the byte 0xFF in a file's name."""
ESCAPES = {"\n": r"n|x0a|u000a", "\x1b": r"x1b|u001b|033", "\u200f": r"u200f", "\u202e": r"u202e", "\u2028": r"u2028",
           "\udcff": r"xff|udcff|377"}
"""The ways an escape of each is written, after its backslash."""
LEFT, RIGHT = "tangerine", "marmalade"


def named(char: str, suffix: str = "") -> str:
    return f"{LEFT}{char}{RIGHT}{suffix}"


def escaped(char: str) -> str:
    """A pattern of the name with the character as its escape."""
    return rf"(?i:{LEFT}\\(?:{ESCAPES[char]}){RIGHT})"


def line_defects(line: str) -> list[str]:
    """What a `next:` or an undo does over such a name that the contract forbids."""
    out = [f"the line holds a raw {char!r}" for char in sorted(set(line)) if not char.isprintable()]
    out += [f"the line holds a part of the name, {word}" for word in (LEFT, RIGHT) if word in line]
    if not re.search(r"<[^<>]+>", line):
        out.append("the line holds no placeholder")
    if re.match(r"(tessr|git|mv|mkdir|cd) ", line):
        out.append("the line starts with a command")
    return [*out, *grammar_defects(line, None)]


def next_defects(err: str) -> list[str]:
    """`line_defects` of the refusal's `next:`."""
    return line_defects(err.split("\n  next: ", 1)[1].split("\n")[0])


def found_defects(err: str, char: str) -> list[str]:
    """What the refusal's `found`, and the places it lists after its `next:`, do with the name that the contract
    forbids."""
    found, after = err.split("found ", 1)[1].split("\n  next: ", 1)
    found += "\n" + after.partition("\n")[2]
    out = [f"found holds a raw {one!r}" for one in sorted(set(found)) if one != "\n" and not one.isprintable()]
    if not re.search(escaped(char), found):
        out.append("found does not hold the name with the character as its escape")
    return out
