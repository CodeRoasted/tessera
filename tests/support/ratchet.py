"""AC-592's history, which the tests of the ratchet share: P, where NOTE-1 holds 600 bytes in 30 lines with `## Context`
of 300 bytes and `## Notes` of 250, and NOTE-2 four direct child sections; then B, the shape with its caps, `max_bytes =
200` on each of the two declared sections among them, and a required field `Owner` that neither Entry holds. And the edits of an Entry, and the reading of a verdict."""

from __future__ import annotations

from pathlib import Path

from support.capped import block, count, entry, lines_of
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "ratchet"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
"""
SHAPE = """
[registries.notes.shape]
enforce = "{enforce}"
max_bytes = 400
max_sections = 3
max_lines = 20

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200

[[registries.notes.shape.sections]]
title = "Notes"
required = false
max_bytes = 200

[[registries.notes.shape.fields]]
name = "Owner"
"""
NOTE_1 = "docs/notes/NOTE-1-one.md"
NOTE_2 = "docs/notes/NOTE-2-two.md"
TITLE = "# NOTE-1 — One"
CONTEXT = block("## Context", 300, lines=13)
NOTES = block("## Notes", 250, lines=12)
ONE = entry(TITLE, 600, CONTEXT, NOTES).replace("ppp", "p p", 1)
"""NOTE-1 at P: its title, a preamble of one line holding one space, `## Context` and `## Notes`."""
TWO = "# NOTE-2 — Two\n\n## A\na\n## B\nb\n## C\nc\n## D\nd\n"


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in errors_of(result))


def ratchet(world, name: str = "ratchet", two: str = TWO) -> tuple[Path, str, str]:
    """P, then B on it. Returns the repository, P and B."""
    sections = lines_of(ONE)
    notes_start = sections.index("## Notes")
    assert (count(ONE), len(sections), count(CONTEXT), count(NOTES)) == (600, 30, 300, 250)
    assert count("\n".join(sections[sections.index("## Context"):notes_start])) == 300
    assert count("\n".join(sections[notes_start:])) == 250
    assert ONE.count("## ") == 2 and TWO.count("\n## ") == 4
    repo = local_repo_with(world, {NOTE_1: ONE, NOTE_2: two}, registries=REGISTRIES, name=name)
    p = world.git(repo, "rev-parse", "HEAD").strip()
    world.write_config(repo, REGISTRIES + SHAPE.format(enforce="new"), remote="")
    b = world.commit_all(repo, "B: the notes shape and its caps, on new entries")
    return repo, p, b


def staged(world, repo: Path, rel: str, text: str):
    write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def body_lines(text: str, heading: str | None) -> list[int]:
    """The indices of the body lines of `heading`'s section of `text` (the preamble's for None): its non-blank lines
    that are no heading."""
    lines = text.split("\n")
    start = 2 if heading is None else lines.index(heading) + 1
    out = []
    for n in range(start, len(lines)):
        if lines[n].startswith("#"):
            break
        if lines[n].strip():
            out.append(n)
    return out


def grown(text: str, heading: str | None, at_line: int = 0, offset: int = 0) -> str:
    """`text` with one byte, `g`, written into a body line of `heading`'s section."""
    lines = text.split("\n")
    n = body_lines(text, heading)[at_line]
    lines[n] = lines[n][:offset] + "g" + lines[n][offset:]
    return "\n".join(lines)
