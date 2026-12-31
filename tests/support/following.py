"""Does what a printed line says about a Registry's storage table, by its words alone, as a reader who knows TOML and not
Tessera would (ADR-26.2.24.7)."""

from __future__ import annotations

import re
import tomllib
from typing import Any

FILE = re.escape(".tessera/registries.toml")
STRING = r'(?:"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\')'
ITEMS = rf"{STRING}(?:, {STRING})*|the path of each"
KEY = r"(?:the [\w-]+ of )?[\w.-]+"
WHERE = re.compile(rf"(?P<acts>.*?) (?:under \[(?P<table>[^\]]+)\] in|(?P<top>at the top of)|in) {FILE}", re.S)
ACT = re.compile(rf"take (?P<out>{ITEMS}) out of (?P<from>{KEY})|take those that (?P<lists>{KEY}) lists out of it"
                 rf"|add (?P<new>{KEY}) = \[(?P<value>{ITEMS})\](?: inside the braces of (?P<braces>[\w.-]+))?"
                 rf"|add (?P<into>{ITEMS}) to (?P<to>{KEY})|set (?P<set>{KEY}) to (?P<whole>\[(?:{ITEMS})\]|{STRING})")
HEADER = re.compile(r"\s*\[.*\]\s*(#.*)?$")
IN_A_LIST = re.compile(rf"(?P<item>{STRING})(?P<after>\s*,[ \t]*)?|#[^\n]*|(?P<end>\])|[^\"'#\]]")


def acts(sentence: str) -> tuple[list[dict[str, str | None]], str | None, bool]:
    """What `sentence` tells to do, in its order; the table that it names, None at the top; and whether it names no place,
    so that each key is named in full."""
    said = WHERE.fullmatch(sentence)
    assert said, f"no file is said here: {sentence!r}"
    told, at, words = [], 0, said["acts"]
    while True:
        act = ACT.match(words, at)
        assert act, f"no act is read at {words[at:]!r} in {sentence!r}"
        told.append(act.groupdict())
        at = act.end()
        if at == len(words):
            return told, said["table"], not (said["table"] or said["top"])
        assert words.startswith(" and ", at), f"no act is read at {words[at:]!r} in {sentence!r}"
        at += len(" and ")


def strings(items: str, each: tuple[str, ...]) -> list[str]:
    return list(each) if items == "the path of each" else tomllib.loads(f"it = [{items}]")["it"]


def spelled(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def taken(act: dict[str, str | None], listed: list[str], each: tuple[str, ...]) -> set[str]:
    """The items of `listed` that `act` takes out."""
    out = {*each} & {*listed} if act["lists"] else {*strings(act["out"], each)}
    assert out and out <= {*listed}, f"{sorted(out)} is not in the list {listed}"
    return out


def excluded(text: str, sentence: str, each: tuple[str, ...] = ()) -> str:
    """`text`, a configuration, once `sentence` is done where it says; `each`, the paths of the files that it is about, for
    words that leave them to the reader. Comments and every other line stay as they are."""
    told, table, in_full = acts(sentence)
    assert not in_full, f"no place is said here: {sentence!r}"
    for act in told:
        text = placed(text, act, table, each)
    return text


def placed(text: str, act: dict[str, str | None], table: str | None, each: tuple[str, ...]) -> str:
    lines = text.split("\n")
    first = 0 if table is None else 1 + next(
        (at for at, line in enumerate(lines) if re.fullmatch(rf"\s*\[{re.escape(table)}\]\s*(#.*)?", line)), len(lines))
    assert first <= len(lines), f"no line is [{table}]"
    last = next((at for at in range(first, len(lines)) if HEADER.fullmatch(lines[at])), len(lines))

    def line_of(key: str) -> int:
        found = [at for at in range(first, last) if re.match(rf"\s*{re.escape(key)}\s*=", lines[at])]
        assert len(found) == 1, f"{key} is on {len(found)} lines of [{table}]"
        return found[0]

    def opened(key: str) -> tuple[str, str]:
        """The file up to the first character of the list `key`, and from there on."""
        inner = re.fullmatch(r"the (\S+) of (\S+)", key)
        at = line_of(inner[2] if inner else key)
        found = re.search(rf"(?<![\w.\"'-]){re.escape(inner[1] if inner else key)}\s*=\s*\[", lines[at])
        assert found, f"{key} is no list on its line"
        return "\n".join([*lines[:at], lines[at][:found.end()]]), "\n".join([lines[at][found.end():], *lines[at + 1:]])

    def added(key: str, value: str, braces: str | None) -> str:
        if braces:
            at = line_of(braces)
            lines[at] = f", {key} = {value} }}".join(lines[at].rsplit(" }", 1))
        else:
            lines.insert(first, f"{key} = {value}")
        return "\n".join(lines)

    if act["new"]:
        return added(act["new"], f"[{', '.join(map(spelled, strings(act['value'], each)))}]", act["braces"])
    if act["set"]:
        inner = re.fullmatch(r"the (\S+) of (\S+)", act["set"])
        key, braces = (inner[1], inner[2]) if inner else (act["set"], None)
        value = re.compile(rf"(?<![\w.\"'-])({re.escape(key)}\s*=\s*)(?:{STRING}|\[[^\]]*\])")
        there = [at for at in range(first, last) if value.search(lines[at]) and not lines[at].lstrip().startswith("#")]
        if not there:
            return added(key, act["whole"], braces)
        lines[there[0]] = value.sub(lambda was: was[1] + act["whole"], lines[there[0]], count=1)
        return "\n".join(lines)
    if act["into"]:
        before, after = opened(act["to"])
        return f"{before}{', '.join(map(spelled, strings(act['into'], each)))}, {after}"
    before, after = opened(act["from"] or act["lists"])
    parts, at = [], 0
    while not (part := IN_A_LIST.match(after, at))["end"]:
        parts.append((tomllib.loads(f"it = {part['item']}")["it"] if part["item"] else None, part[0]))
        at = part.end()
    out = taken(act, [item for item, _ in parts if item is not None], each)
    return before + "".join(written for item, written in parts if item not in out) + after[at:]


def followed(text: str, sentence: str, each: tuple[str, ...] = ()) -> dict[str, Any]:
    """The configuration read once `sentence` is done: at its place, or, where it names the keys in full, by a reader who
    finds them himself."""
    told, _, in_full = acts(sentence)
    if not in_full:
        return tomllib.loads(excluded(text, sentence, each))
    document = tomllib.loads(text)
    for act in told:
        key = act["from"] or act["lists"] or act["to"] or act["set"]
        assert key and key.startswith("registries."), f"no place is said here: {sentence!r}"
        *tables, name = key.split(".")
        table = document
        for each_table in tables:
            table = table[each_table]
        if act["set"]:
            whole = act["whole"]
            table[name] = strings(whole[1:-1], each) if whole.startswith("[") else tomllib.loads(f"it = {whole}")["it"]
        elif act["to"]:
            table[name] = [*strings(act["into"], each), *table[name]]
        else:
            out = taken(act, table[name], each)
            table[name] = [item for item in table[name] if item not in out]
    return document


def exclusion(next_line: str) -> str:
    """The exclusion that a `next:` offers, with no word of when it is written."""
    route = next(clause.partition(": ")[2] for clause in next_line.split("; ")
                 if clause.startswith(("if it is not: ", "if none is: ", "if it is no record of ")))
    return route.removesuffix(", in the same commit")
