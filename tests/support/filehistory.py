"""A repository whose two file registries, one of heading rows and one of a table, hold a history of `VERSIONS` seeded
versions each, `COMMITS` commits with the one that declares them, for the tests that read every version of a file two ways (tests/registries/test_index_history.py,
tests/registries/test_entries_history_keys.py). It never grows, and holds on purpose what a memo or a fold can read
wrong: a row added, reworded, retitled, moved, removed and put back; the same row at the end of its file and before another; the
same heading over other bytes, whose link reference resolves in one version and not in the next; an underlined heading,
an unnumbered one that opens several rows, one of another registry's id, one right under another, one inside a fence,
open or closed; a whole version put back; a file deleted and put back; versions a merge brought, on no first-parent
step.

Determinism: one seed, dates written in the stream."""

from __future__ import annotations

import random
from pathlib import Path

from support.world import World, run_bounded

NOTES, NAMES = "docs/notes.md", "docs/names.md"
REGISTRIES = f"""\
schema = 15

[project]
name = "history"

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "file"
path = "{NOTES}"

[registries.note.rows]
on = "heading"
level = 2
syntax = "{{id}} — {{title}}"

[registries.name]
prefix = "NAME"
title = "Names"
counter_start = 1

[registries.name.storage]
kind = "file"
path = "{NAMES}"

[registries.name.rows]
on = "table"
column = "Name"
key = "text"
"""
COMMITS = 40
VERSIONS = COMMITS - 1
SIDE = range(12, 16)
"""The steps made on a branch, whose merge leaves main's own file as the fifth of them would."""
DELETED, REVERTED = 24, 30
"""The step that deletes both files, and the one that puts back the version of ten steps before."""

HEADINGS = ("## NOTE-{n} — Gate {n}", "## NOTE-{n} — The [gate][g] of *{n}*", "## [NOTE-{n}][g] — Linked",
            "NOTE-{n} — Underlined\n---", "## An unnumbered gate", "## NAME-{n} — Another registry's",
            "# A lower heading {n}")
BODIES = ("Text of {n}.", "Text of {n}.\n\n[g]: /gate", "### One\n\nSee NOTE-1.\n\n#### Two\n\n- **a** — item\n\n### One",
          "```\n## NOTE-9{n} — in a fence\n```", "Two\nlines", "")
UNCLOSED = "```\n## NOTE-9{n} — in a fence never closed"
"""A body that takes every row after it into its fence, so drawn seldom."""
NUMBERED = 3
"""The first of `HEADINGS`, drawn more often than the rest."""


def _heading_row(rng: random.Random, number: int) -> str:
    heading = rng.choice(HEADINGS[:NUMBERED] if rng.random() < 0.7 else HEADINGS)
    body = UNCLOSED if rng.random() < 0.05 else rng.choice(BODIES)
    return (f"{heading}\n\n{body}\n" if body else heading).replace("{n}", str(number))


def _table_row(rng: random.Random, number: int) -> str:
    name = rng.choice(["Gate {n}", "`gate {n}`", "[Gate {n}](/gate)", "Gate {n} \\| post",
                       "A gate"]).replace("{n}", str(number))
    return f"| {name} | {rng.choice(['', 'Door', 'Way'])} | Text {rng.randint(1, 3)}. |"


def _edited(rng: random.Random, rows: dict[int, str], gone: dict[int, str], write) -> None:
    """One step: a new row, then another reworded, removed, put back or moved, the last two above every other."""
    rows[max([*rows, *gone], default=0) + 1] = write(rng, max([*rows, *gone], default=0) + 1)
    number, act = rng.choice(sorted(rows)), rng.random()
    if act < 0.45:
        rows[number] = write(rng, number)
    elif act < 0.7:
        gone[number] = rows.pop(number)
    else:
        moved = rng.choice(sorted(gone)) if gone and act < 0.85 else number
        text = gone.pop(moved) if moved in gone else rows.pop(moved)
        held = dict(rows)
        rows.clear()
        rows.update({moved: text, **held})


def _notes(rows: dict[int, str], step: int) -> str:
    """The rows, under one whose heading's link reference resolves at every other step."""
    return f"# Notes\n\n## NOTE-900 — The [gate][g]\n\n{'[g]: /gate' if step % 2 else 'No gate.'}\n\n" + "\n".join(rows.values()) + "\n"


def _names(rows: dict[int, str]) -> str:
    return "# Names\n\n| Name | Kind | Text |\n|---|---|---|\n" + "".join(f"{row}\n" for row in rows.values())


def seeded_versions() -> list[tuple[str, str] | None]:
    """Each step's two files; None where the step deletes them."""
    rng = random.Random("a file's history")
    notes, names, lost_notes, lost_names = {}, {}, {}, {}
    out: list[tuple[str, str] | None] = []
    for step in range(VERSIONS):
        _edited(rng, notes, lost_notes, _heading_row)
        _edited(rng, names, lost_names, _table_row)
        out.append((_notes(notes, step), _names(names)))
    out[DELETED] = None
    out[REVERTED] = out[REVERTED - 10]
    return out


def file_history(world: World, name: str = "history") -> Path:
    """The repository, its `HEAD` on main at the newest version. Its working tree is left at the first commit."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    first = world.commit_all(repo, "configuration")
    stream: list[bytes] = []

    def commit(branch: str, step: int, parents: list[str], files: tuple[str, str] | None) -> None:
        said = f"step {step}".encode()
        stream.append(f"commit refs/heads/{branch}\nmark :{step + 1}\ncommitter Ada <ada@example.com> "
                      f"{1_800_000_000 + 60 * step} +0000\ndata {len(said)}\n".encode() + said + b"\n")
        stream.extend(f"{word} {parent}\n".encode() for word, parent in zip(("from", "merge"), parents))
        for path, text in zip((NOTES, NAMES), files or (None, None)):
            data = None if text is None else text.encode()
            stream.append(f"D {path}\n".encode() if data is None else
                          f"M 100644 inline {path}\ndata {len(data)}\n".encode() + data + b"\n")

    main = first
    for step, files in enumerate(seeded_versions()):
        side = step in SIDE
        parents = [f":{step}" if side and step != SIDE.start else main]
        if step == SIDE.stop:
            parents.append(f":{step}")
        commit("side" if side else "main", step, parents, files)
        main = main if side else f":{step + 1}"
    done = run_bounded(["git", "fast-import", "--quiet", "--force"], cwd=repo, env=world.env, input=b"".join(stream),
                       capture_output=True)
    assert done.returncode == 0, done.stderr.decode()
    return repo
