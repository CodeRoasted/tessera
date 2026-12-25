"""One text in the two spellings of its emphasis (ADR-7.2): a test writes it once, `~` for each mark of emphasis, and
reads it with asterisks (`starred`), which the product has always read, and with underscores (`scored`).

Every id is of the prefixes `DEC` and `SPEC`, which this repository does not declare: a line of a test cites nothing
here."""

from __future__ import annotations

import re
from pathlib import Path

from support.world import write_lf

MARK = "~"
STAR, SCORE = "star", "score"
"""The two spellings, each the name of the folder its texts are written in."""


def starred(text: str) -> str:
    return text.replace(MARK, "*")


def scored(text: str) -> str:
    return text.replace(MARK, "_")


SPELLINGS = {STAR: starred, SCORE: scored}


def places(text: str, token: str) -> list[tuple[int, int]]:
    """The line and the column, both from 1, of each occurrence of `token` in `text`."""
    return [(number, column + 1) for number, line in enumerate(text.split("\n"), start=1)
            for column in range(len(line)) if line.startswith(token, column)]


def write_both(repo: Path, texts: dict[str, str], suffix: str = ".md") -> None:
    """Each text of `texts` in its two spellings, at `docs/star/<name>` and `docs/score/<name>`."""
    for folder, spell in SPELLINGS.items():
        (repo / "docs" / folder).mkdir(parents=True, exist_ok=True)
        for name, text in texts.items():
            write_lf(repo / "docs" / folder / f"{name}{suffix}", spell(text))


PLACE = re.compile(rf"docs/({STAR}|{SCORE})/(.+)\.md:(\d+):(\d+)")


def judged(errors: list[dict]) -> dict[str, dict[str, list[tuple]]]:
    """The errors of a `check --json` in the texts of `write_both`, by spelling and name of text, each its line, its
    column, its code, what it found and what it says to do, in order."""
    out: dict[str, dict[str, list[tuple]]] = {STAR: {}, SCORE: {}}
    for error in errors:
        place = PLACE.fullmatch(error["location"])
        if place is not None:
            folder, name, line, column = place.groups()
            out[folder].setdefault(name, []).append(
                (int(line), int(column), error["code"], error["found"], error["next"]))
    return {folder: {name: sorted(found) for name, found in names.items()} for folder, names in out.items()}


def everywhere(token: str) -> str:
    """A document that writes `token` in emphasis in each place of a markdown text."""
    return (f"# Everywhere\n\n~{token}~ and ~~{token}~~, ~~~{token}~~~: ~see {token} now~.\n\n## On ~{token}~\n\n"
            f"- ~{token}~\n\n> ~{token}~\n\n| a | ~{token}~ |\n|---|---|\n| b | ~~see {token}~~ |\n\n"
            f"[~{token}~](https://example.invalid/)\n\n~see\n{token}~ and ~{token}\nagain~\n")


def nowhere(token: str) -> str:
    """A document that writes `token` where an underscore beside it is a letter, or in code."""
    return (f"# Nowhere\n\nmy_{token}_file, _{token}_file, my_{token}_, \\_{token}\\_ and `_{token}_`.\n\n"
            f"```\n_{token}_\n```\n\n    _{token}_\n\n_{token}\n")


def write_everywhere(repo: Path, token: str) -> None:
    write_both(repo, {"everywhere": everywhere(token)})
    write_lf(repo / "docs/nowhere.md", nowhere(token))


def assert_everywhere(repo: Path, old: str, new: str) -> None:
    """Each document of `write_everywhere` holds `new` for `old`, its marks as they were, in both spellings; and where
    the underscores are letters nothing changed."""
    found = {folder: (repo / f"docs/{folder}/everywhere.md").read_text("utf-8") for folder in SPELLINGS}
    assert found == {folder: spell(everywhere(new)) for folder, spell in SPELLINGS.items()}
    assert (repo / "docs/nowhere.md").read_text("utf-8") == nowhere(old)
