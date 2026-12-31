"""Does what a printed line says about a Registry's storage table, by its words alone, as a reader who knows TOML and not
Tessera would (ADR-26.2.24.7)."""

from __future__ import annotations

import re
import tomllib
from typing import Any

FILE = re.escape(".tessera/registries.toml")
PLACED = re.compile(rf"(add|set|take) (.*) (?:under \[([^\]]+)\] in|at the top of) {FILE}", re.S)
IN_FULL = re.compile(rf"add (.*) to (registries\.[\w.-]+) in {FILE}|set (registries\.[\w.-]+) to (.*) in {FILE}", re.S)
HEADER = re.compile(r"\s*\[.*\]\s*(#.*)?$")


def excluded(text: str, sentence: str, each: tuple[str, ...] = ()) -> str:
    """`text`, a configuration, once `sentence` is done where it says; `each`, the patterns of a line that leaves them to the
    reader. Comments and every other line stay as they are."""
    said = PLACED.fullmatch(listing(sentence, each))
    assert said, f"no place is said here: {sentence!r}"
    act, what, table = said.groups()
    lines = text.split("\n")
    start = 0 if table is None else 1 + next(
        at for at, line in enumerate(lines) if re.fullmatch(rf"\s*\[{re.escape(table)}\]\s*(#.*)?", line))
    end = next((at for at in range(start, len(lines)) if HEADER.fullmatch(lines[at])), len(lines))

    def written(key: str) -> int | None:
        return next((at for at in range(start, end) if re.match(rf"\s*{re.escape(key)}\s*=", lines[at])), None)

    def opened(at: int, key: str, items: str) -> None:
        found = re.search(rf"(?<![\w.-]){re.escape(key)}\s*=\s*\[", lines[at])
        lines[at] = f"{lines[at][:found.end()]}{items}, {lines[at][found.end():]}"

    if act == "take":
        item, key = re.fullmatch(r"(\S+) out of (\S+)", what, re.S).groups()
        at = written(key)
        assert item in lines[at]
        lines[at] = lines[at].replace(f"{item}, ", "").replace(f", {item}", "").replace(item, "")
    elif act == "set":
        inner, key, value = re.fullmatch(r"(?:the (\S+) of )?(\S+) to (.*)", what, re.S).groups()
        at = written(key)
        if inner and not re.search(rf"[{{,]\s*{inner}\s*=", lines[at]):
            lines[at] = f", {inner} = {value} }}".join(lines[at].rsplit(" }", 1))
        elif at is None:
            lines.insert(start, f"{key} = {value}")
        else:
            lines[at] = re.sub(rf'((?<![\w.-]){re.escape(inner or key)}\s*=\s*)"[^"]*"', lambda was: was[1] + value, lines[at], count=1)
    elif braces := re.fullmatch(r"(.*) inside the braces of (\S+)", what, re.S):
        at = written(braces[2])
        lines[at] = f", {braces[1]} }}".join(lines[at].rsplit(" }", 1))
    elif listed := re.fullmatch(r"(.*) to (?:the (\S+) of )?(\S+)", what, re.S):
        opened(written(listed[3]), listed[2] or listed[3], listed[1])
    else:
        lines.insert(start, what)
    return "\n".join(lines)


def followed(text: str, sentence: str, each: tuple[str, ...] = ()) -> dict[str, Any]:
    """The configuration read once `sentence` is done: at its place, or, where it names the key in full, by a reader who
    finds that key himself."""
    full = IN_FULL.fullmatch(listing(sentence, each))
    if full is None:
        return tomllib.loads(excluded(text, sentence, each))
    items, added, key, value = full.groups()
    document = tomllib.loads(text)
    *tables, name = (added or key).split(".")
    table = document
    for each_table in tables:
        table = table[each_table]
    if added:
        table[name] = [*tomllib.loads(f"it = [{items}]")["it"], *table[name]]
    else:
        table[name] = tomllib.loads(f"it = {value}")["it"]
    return document


def listing(sentence: str, each: tuple[str, ...]) -> str:
    return sentence.replace("the path of each", ", ".join(f'"{pattern}"' for pattern in each))


def exclusion(next_line: str) -> str:
    """The exclusion that a `next:` offers, with no word of when it is written."""
    route = next(clause.partition(": ")[2] for clause in next_line.split("; ")
                 if clause.startswith(("if it is not: ", "if none is: ", "if it is no record of ")))
    return route.removesuffix(", in the same commit")
