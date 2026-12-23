"""The rule of `section_max_bytes` as ADR-21.2 states it, and the texts its tests share: each heading's own text, up to
the next heading of any level, and, under `enforce = "new"`, an old text over the cap that passes only while it is
unchanged. `own_texts` and `refused` are the contract's judge of the texts the generated tests draw, whose headings are
written `# ` to `###### ` at the start of a line, and whose other lines hold plain words; never the build's."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from support.capped import count, names
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "own-text"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
KEY = "section_max_bytes"
FREE_HEADING = 300
"""The most bytes the lines of a changed heading may hold over an unchanged text (ADR-21.2)."""


def shape(cap: int | None, enforce: str = "all", more: str = "") -> str:
    """`notes`' shape: `enforce`, `section_max_bytes = cap`, and nothing else but `more`."""
    capped = "" if cap is None else f"{KEY} = {cap}\n"
    return f'\n[registries.notes.shape]\nenforce = "{enforce}"\n{capped}{more}'


def note(n: int) -> str:
    return f"docs/notes/NOTE-{n}.md"


def words(stem: str, width: int) -> str:
    """One line of exactly `width` bytes of words no other stem writes: `stem0 stem1 …`, its last word lengthened."""
    line = stem + "0"
    for n in range(1, width):
        if len(line) + len(f" {stem}{n}") > width:
            break
        line += f" {stem}{n}"
    line += "z" * (width - len(line))
    assert len(line.encode("utf-8")) == width and not line.endswith(" "), (stem, width, line)
    return line


def filled(text: str, size: int) -> str:
    """`text`, its one `@` replaced by as many `x` as bring it to `size` bytes by the contract's count."""
    assert text.count("@") == 1, text
    fill = size - count(text) + 1
    assert fill >= 1, f"{size} bytes cannot hold {text!r}"
    out = text.replace("@", "x" * fill)
    assert count(out) == size, (count(out), size)
    return out


# -- the contract's judge ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class OwnText:
    """One heading's own text: its line, the column of the heading's text, the heading's line as written (empty for an
    opening text), the bytes the cap counts, and the lines under the heading, to the last non-blank one."""

    line: int
    column: int
    heading: str
    size: int
    under: tuple[str, ...]


_HEADING = re.compile(r"#{1,6} ")


def own_texts(text: str) -> list[OwnText]:
    lines = text.replace("\r\n", "\n").split("\n")
    starts = [n for n, line in enumerate(lines) if _HEADING.match(line)]
    title = bool(starts) and lines[starts[0]].startswith("# ")
    out = []
    if not title:
        starts = [0, *starts]
    for at, start in enumerate(starts):
        opening = not title and at == 0
        end = starts[at + 1] if at + 1 < len(starts) else len(lines)
        held = lines[start:end]
        while held and not held[-1].strip():
            held.pop()
        if not held:
            continue
        heading = "" if opening else held[0]
        out.append(OwnText(start + 1, 1 if opening else heading.index(" ") + 2, heading, count("\n".join(held)),
                           tuple(held if opening else held[1:])))
    return out


def refused(new: str, cap: int, old: str | None = None) -> list[tuple[int, int, int]]:
    """The (line, column, size) of each own text of `new` the cap refuses: every one over it, less, for an Entry that
    held `old` at the baseline, one for each text of `old` that is the same: first those under the same heading, then
    the others, in document order, a heading over 300 bytes excused by its own text alone."""
    over = [text for text in own_texts(new) if text.size > cap]
    left = own_texts(old) if old is not None else []
    for same_heading in (True, False):
        kept = []
        for text in over:
            twin = next((was for was in left if was.under == text.under and
                         (was.heading == text.heading if same_heading
                          else len(text.heading.encode("utf-8")) <= FREE_HEADING)), None)
            if twin is None:
                kept.append(text)
            else:
                left.remove(twin)
        over = kept
    return sorted((text.line, text.column, text.size) for text in over)


# -- a repository of many notes, judged at once ----------------------------------------------------------------------------

def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def read(result, cap: int, key: str = KEY) -> dict[int, list[tuple[int, int, int]]]:
    """The refusals of a check that reports nothing but texts over `key`, by note: each one's line, column and size,
    every one a new Entry's finding, which names the key, the cap and the size, and no baseline."""
    out: dict[int, list[tuple[int, int, int]]] = {}
    for error in errors_of(result):
        place = re.fullmatch(r"docs/notes/NOTE-(\d+)\.md:(\d+):(\d+)", error["location"])
        found = re.fullmatch(r"([\d ]+) bytes", error["found"])
        assert error["code"] == "E-SHAPE-BYTES" and place and found, error
        size = int(found[1].replace(" ", ""))
        assert names(error, key, cap, size) and "baseline" not in str(error), error
        out.setdefault(int(place[1]), []).append((int(place[2]), int(place[3]), size))
    assert result.code == int(bool(out)), result.out
    return {number: sorted(found) for number, found in out.items()}


def declare(world, repo: Path, cap: int, enforce: str = "new", more: str = "") -> None:
    """The shape landed on the default branch, with the notes as the working tree holds them."""
    world.write_config(repo, REGISTRIES + shape(cap, enforce, more), remote="")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--allow-empty", "-m", f"{KEY} = {cap}, enforce = {enforce}")


def grandfathering(world, notes: Mapping[int, str], cap: int, name: str = "own-text", more: str = "") -> Path:
    """P, holding `notes` with no shape declared, then B, declaring the cap under `enforce = "new"`."""
    repo = local_repo_with(world, {note(n): text for n, text in notes.items()}, registries=REGISTRIES, name=name)
    declare(world, repo, cap, more=more)
    return repo


def staged(world, repo: Path, notes: Mapping[int, str]):
    """The staged tree with `notes` written, checked."""
    for n, text in notes.items():
        (repo / note(n)).write_bytes(text.encode("utf-8"))
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def default(world, repo: Path):
    return world.tessr(repo, "check", "--tree", "default", "--json")


def write_notes(repo: Path, notes: Mapping[int, str]) -> None:
    for n, text in notes.items():
        write_lf(repo / note(n), text)


# -- the Entry the ratchet's criterion holds at P -----------------------------------------------------------------------------

TITLE = "# NOTE-1 — One"
ALPHA = (words("ant", 159), words("bee", 140))
WHY_ALPHA, BETA, WHY_BETA = words("cat", 150), words("dog", 40), words("elk", 250)
ONE = "\n".join([TITLE, words("fox", 30), "## Alpha", *ALPHA, "### Why", WHY_ALPHA, "## Beta", BETA, "### Why",
                 WHY_BETA]) + "\n"
"""NOTE-1 at P: no blank line, own texts of 47, 309, 158, 48 and 258 bytes."""
TWO = words("gnu", 150) + "\n"
"""NOTE-2 at P: one line of 150 bytes and no heading."""
SIZES = (47, 309, 158, 48, 258)
assert tuple(text.size for text in own_texts(ONE)) == SIZES and [text.size for text in own_texts(TWO)] == [150]
