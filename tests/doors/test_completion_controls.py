"""What a title or a path may write on a terminal: a control character of it is no character the terminal obeys.

- ADR-31.2.3 decides it for a completion's description: a tab, a line break or any other control character is written as
  one space. Unicode's control characters are U+0000 to U+001F and U+007F to U+009F (its category Cc); U+009B starts
  the same sequences as ESC `[` on a terminal that reads C1 controls.
- AC-300 decides it for the escape byte of the text commands: none is printed under `--color=never`.

No record says what these commands write for the other control characters of a title, nor whether the bytes of a document
that `brief`, `find` and `mint --plan` print fall under AC-300: no test here judges them."""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest

from support.view import ok
from support.world import World, local_repo_with, write_lf
from tessr.doors import completion

CONTROLS = [chr(code) for code in range(sys.maxunicode + 1) if unicodedata.category(chr(code)) == "Cc"]
CSI = "\u009b"
ESCAPE = "\x1b"
REGISTRIES = """\
schema = 15

[project]
name = "controls"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""


def titled(world: World, title: str) -> Path:
    """A repository in Local mode whose `DOC-1`, and its one section, have `title`."""
    return local_repo_with(world, {"docs/adr/DOC-1.md": f"# DOC-1 — {title}\n\n## {title}\n\nText.\n"}, REGISTRIES,
                           adopt=("docs/adr",))


def test_every_control_character_of_a_description_is_written_as_one_space():
    # refs: ADR-31.2.3, AC-358
    assert len(CONTROLS) == 65, len(CONTROLS)
    raw = [f"U+{ord(char):04X}" for char in CONTROLS
           if completion.Answer("words", None, (("DOC-1", "word", f"a{char}b"),)).text() != "words\nDOC-1\tword\ta b\n"]
    assert not raw, f"{len(raw)} control characters reach the terminal: {', '.join(raw)}"


@pytest.mark.parametrize("typed", ["DOC-1", "DOC-1."], ids=["an entry", "a section"])
def test_a_title_holding_a_c1_control_is_completed_with_a_space_in_its_place(world, typed):
    # refs: ADR-31.2.3, AC-358
    repo = titled(world, f"Bad {CSI}31m title")
    ok(world.tessr(repo, "status"), "an engine that answers in time")
    answer = ok(world.tessr(repo, "system", "complete", "--", "brief", typed), "complete").out
    assert "Bad  31m title" in answer or CSI in answer, answer
    assert CSI not in answer, ascii(answer)


@pytest.mark.parametrize("words", [("status", "adr"), ("brief", "DOC-1", "--short")], ids=["status", "brief"])
def test_no_escape_byte_of_a_title_is_printed_without_colour(world, words):
    # refs: AC-300
    """`status` and a short brief print the title alone, never the Entry's own text."""
    repo = titled(world, f"Bad {ESCAPE}[31m title")
    done = ok(world.tessr(repo, words[0], "--color=never", *words[1:]), " ".join(words))
    assert "title" in done.out, done.out
    assert ESCAPE not in done.out, ascii(done.out)


def test_no_escape_byte_of_a_path_is_printed_in_a_refusal_without_colour(world):
    # refs: AC-300
    repo = titled(world, "Good title")
    write_lf(repo / f"note{ESCAPE}[31m.md", "See DOC-9.\n")
    world.git(repo, "add", "-A")
    done = world.tessr(repo, "check", "--color=never")
    assert done.code == 1 and "E-CITE-UNKNOWN" in done.err, done.out + done.err
    assert ESCAPE not in done.out + done.err, ascii(done.err)
