"""What this repository asks of its own files and `tessr check` does not judge, on the commit checked out.

    python3 ci/own_documents.py [<commit>]

It reads the tree of `<commit>` (`HEAD` by default) from git and nothing else: no network, no secret, no `tessr`. It is
a step of the `tessera` job, the check branch protection requires, on every pull request, a fork's included, and on
every push to the default branch. The rules, each named in its refusals:

- `private id` (AC-422): no tracked file, nor its path, holds an id of a private registry, Provisional or not, and the
  configuration declares none. The prefixes and the token are those of `ci/private_ids.py`, the one source.
- `order` (ADR-17.2): the heading rows of each File registry stand in the order of their numbers.
- `ended entry` (RUL-209.1): no row or Entry file is kept beside the line of the same tree's Moves file that retires it.
- `home` (ADR-17.2): each criterion, and each labelled part of one, is named by exactly one list item
  `- AC-<n> — <title>` of the ADRs or the user guide, and no such item names a criterion that has no row.
- `criterion's citation` (ADR-17.2): a criterion cites no registry but its own and the global one. Markdown code cites
  nothing.

Each refusal is a workflow error that names the file, the line, the rule and what to do. A private id is shown up to
its first digit, and a path that holds one is cut there: what follows it may be a private title. Exit 0: nothing
refused. Exit 1: refused. Exit 2: the tree cannot be read as these rules need it."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))  # absent from the path under `python3 -I`

from private_ids import PRIVATE_PREFIXES, TOKEN, escaped

TITLE = "own documents"
CONFIG = ".tessera/registries.toml"
MOVES = ".tessera/moves"
CRITERIA = "acceptance"
HOMES = ("adr", "user-guide", "user-guide-depth")
"""The registries whose documents may be a criterion's home (ADR-17.2)."""
DRAFTED = r"draft-[0-9a-f]{6}-"
PRIVATE_DRAFTED = re.compile(rf"(?<![A-Za-z0-9_-])(?:{'|'.join(PRIVATE_PREFIXES)})-{DRAFTED}[0-9]")
"""A private registry's Provisional id, which `TOKEN` does not read."""
PRIVATE_DECLARED = re.compile(rf"\s*prefix\s*=\s*[\"'](?:{'|'.join(PRIVATE_PREFIXES)})[\"']")
FENCE = re.compile(r" {0,3}(?:[-*+] +)?(`{3,}|~{3,})")
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
PART = re.compile(r"### [^ ]+ — .*[{]#([0-9a-z]+)[}]$")
"""The heading of a criterion's labelled part, `{#<label>}` at its end."""


class Unjudged(Exception):
    """The tree cannot be judged: exit 2, with this message."""


class Finding(NamedTuple):
    path: str
    line: int
    rule: str
    text: str


class Row(NamedTuple):
    line: int
    entry: str
    number: int | None
    """None for a Provisional id, whose number the validation gives."""


def git(*args: str, given: bytes | None = None) -> bytes:
    run = subprocess.run(["git", *args], input=given, capture_output=True)
    if run.returncode != 0:
        raise Unjudged(f"git {args[0]}: {run.stderr.decode('utf-8', 'replace').strip()}")
    return run.stdout


def tree(commit: str) -> dict[str, str]:
    """Each path `commit` tracks, with its blob; a submodule holds no file of this repository."""
    listed = git("ls-tree", "-r", "-z", "--full-tree", commit).decode("utf-8", "replace").split("\0")
    entries = [entry.split("\t", 1) for entry in listed if entry]
    return {path: head.split()[2] for head, path in entries if head.split()[1] == "blob"}


def contents(blobs: list[str]) -> list[str]:
    """The text of each blob, in order."""
    answered = git("cat-file", "--batch", given="".join(f"{blob}\n" for blob in blobs).encode())
    texts, at = [], 0
    for _ in blobs:
        end = answered.index(b"\n", at)
        size = int(answered[at:end].split()[2])
        texts.append(answered[end + 1:end + 1 + size].decode("utf-8", "replace"))
        at = end + size + 2
    return texts


def private(text: str) -> Iterator[re.Match[str]]:
    yield from TOKEN.finditer(text)
    yield from PRIVATE_DRAFTED.finditer(text)


def shown(path: str) -> str:
    """`path`, cut after the first private id it holds."""
    ends = [match.end() for match in private(path)]
    return f"{path[:min(ends)]}…" if ends else path


def private_ids(files: dict[str, str]) -> Iterator[Finding]:
    todo = ("write the public entry it stands for, or describe it without its id; then rewrite the commit that brought "
            "it, since a merge publishes every commit of the branch")
    for path, text in files.items():
        if shown(path) != path:
            yield Finding(shown(path), 1, "private id", "the file's path holds a private registry's id; rename the "
                          "file without it, then rewrite the commit that brought it")
        for match in private(text):
            yield Finding(shown(path), text.count("\n", 0, match.start()) + 1, "private id",
                          f"{match[0].rpartition('::')[2]}… is a private registry's id; {todo}")
    for number, line in enumerate(files[CONFIG].split("\n"), 1):
        if PRIVATE_DECLARED.match(line):
            yield Finding(CONFIG, number, "private id", "a private registry is declared here; remove its tables, "
                          "then rewrite the commit that brought them")


def prose(text: str) -> list[str]:
    """The lines of a markdown text with its fences and code spans blanked, line for line."""
    lines, fence = [], ""
    for line in text.split("\n"):
        mark = FENCE.match(line)
        if fence:
            if mark and mark[1].startswith(fence) and not line[mark.end():].strip():
                fence = ""
            lines.append("")
        elif mark:
            fence = mark[1]
            lines.append("")
        else:
            lines.append(line)
    blocks = re.split(r"(\n[ \t]*\n|\n(?=#))", "\n".join(lines))
    return "".join(SPAN.sub(lambda span: re.sub(r"[^\n]", " ", span[0]), block) for block in blocks).split("\n")


def heading_rows(registry: dict, text: str) -> list[Row]:
    """The heading rows of a File registry's file, in file order."""
    syntax = re.escape(registry["rows"]["syntax"]).replace(re.escape("{title}"), ".*").replace(
        re.escape("{id}"), rf"({re.escape(registry['prefix'])}-(?:{DRAFTED})?0*([1-9][0-9]*))")
    heading = re.compile("#" * registry["rows"]["level"] + " " + syntax)
    return [Row(line, match[1], None if "-draft-" in match[1] else int(match[2]))
            for line, source in enumerate(prose(text), 1) if (match := heading.match(source))]


def order(path: str, rows: list[Row]) -> Iterator[Finding]:
    numbered = [row for row in rows if row.number is not None]
    for before, row in zip(numbered, numbered[1:]):
        if row.number < before.number:
            yield Finding(path, row.line, "order", f"the row of {row.entry} stands after the row of {before.entry}; "
                          "put the rows in the order of their numbers")


def entry_files(registry: dict, paths: list[str]) -> dict[str, str]:
    """Each numbered Entry of a directory registry with its file, by the registry's `file_name`."""
    storage = registry["storage"]
    name = re.sub(r"\\{n(?::[0-9]+)?\\}", "([0-9]+)", re.escape(storage["file_name"])
                  .replace(re.escape("{PREFIX}"), re.escape(registry["prefix"]))
                  .replace(re.escape("{title}"), "[^/]+"))
    pattern = re.compile(re.escape(storage["path"].rstrip("/") + "/") + name)
    return {f"{registry['prefix']}-{int(match[1])}": path for path in paths if (match := pattern.fullmatch(path))}


def retired(moves: str) -> dict[str, int]:
    """Each Entry the Moves file retires, with its line; a later `restore` of it undoes the act."""
    ended: dict[str, int] = {}
    for number, line in enumerate(moves.split("\n"), 1):
        kind, _, rest = line.partition("\t")
        entry = rest.partition("\t")[0]
        if kind == "retire":
            ended[entry] = number
        elif kind == "restore":
            ended.pop(entry, None)
    return ended


def ended_entries(held: dict[str, tuple[str, int]], moves: str) -> Iterator[Finding]:
    """`held` is each Entry's id with the file and the line of its row, or its own file and line 1."""
    for entry, number in retired(moves).items():
        if entry in held:
            path, line = held[entry]
            yield Finding(path, line, "ended entry", f"{entry} is kept beside {MOVES}:{number}, which retires it; "
                          "remove its row or file in the same pull request, or delete that line to keep the entry")


def homes(criteria: str, rows: list[Row], text: str, files: dict[str, str], folders: list[str],
          prefix: str) -> Iterator[Finding]:
    addresses = {row.entry: row.line for row in rows}
    starts = {row.line: row.entry for row in rows}
    entry = None
    for number, line in enumerate(text.split("\n"), 1):
        entry = starts.get(number, entry)
        if entry and (part := PART.match(line)):
            addresses[f"{entry}.{part[1]}"] = number
    item = re.compile(rf"- ({re.escape(prefix)}-(?:{DRAFTED})?[1-9][0-9]*(?:[.][0-9a-z]+)?) — ")
    named: dict[str, str] = {}
    for path in sorted(files):
        if not path.endswith(".md") or not any(path.startswith(f"{folder}/") for folder in folders):
            continue
        for number, line in enumerate(prose(files[path]), 1):
            if not (match := item.match(line)):
                continue
            address = match[1]
            if address not in addresses:
                yield Finding(path, number, "home", f"this item names {address}, which has no row in {criteria}; "
                              "remove the item, or name the criterion that replaces it")
            elif address in named:
                yield Finding(path, number, "home", f"{address} has its home at {named[address]} already; keep one of "
                              "the two items, and cite the criterion in a sentence elsewhere")
            named.setdefault(address, f"{path}:{number}")
    for address, line in addresses.items():
        if address not in named:
            yield Finding(criteria, line, "home", f"{address} has no home; write the item `- {address} — <title>` in "
                          "the criteria list of the ADR whose decision it proves, or of the user guide's chapter")


def citations(path: str, rows: list[Row], text: str, prefixes: list[str]) -> Iterator[Finding]:
    named = "|".join(map(re.escape, prefixes))
    token = re.compile(rf"(?<![A-Za-z0-9_-])(?<!::)(?:{named})-(?:{DRAFTED})?0*[1-9][0-9]*")
    starts = {row.line: row.entry for row in rows}
    entry = None
    for number, line in enumerate(prose(text), 1):
        entry = starts.get(number, entry)
        for match in token.finditer(line) if entry else ():
            yield Finding(path, number, "criterion's citation", f"{entry} cites {match[0]}; a criterion stands alone: "
                          f"say here what it needs of {match[0]}, or show the id as code when it is only an example")


def judged(files: dict[str, str]) -> list[Finding]:
    """Every finding of a tree, given as each path's text."""
    try:
        registries = tomllib.loads(files[CONFIG])["registries"]
        findings = list(private_ids(files))
        held: dict[str, tuple[str, int]] = {}
        rows: dict[str, list[Row]] = {}
        for key, registry in registries.items():
            path = registry["storage"]["path"]
            if registry["storage"]["kind"] == "directory":
                held |= {entry: (name, 1) for entry, name in entry_files(registry, list(files)).items()}
            elif registry["rows"]["on"] == "heading":
                rows[key] = heading_rows(registry, files[path])
                if not rows[key]:
                    raise Unjudged(f"{path}: no row of the registry {key} is read, so nothing would be judged")
                held |= {row.entry: (path, row.line) for row in rows[key]}
                findings += order(path, rows[key])
        findings += ended_entries(held, files.get(MOVES, ""))
        criteria = registries[CRITERIA]
        path = criteria["storage"]["path"]
        folders = [registries[key]["storage"]["path"].rstrip("/") for key in HOMES]
        findings += homes(path, rows[CRITERIA], files[path], files, folders, criteria["prefix"])
        findings += citations(path, rows[CRITERIA], files[path],
                              [registry["prefix"] for key, registry in registries.items() if key != CRITERIA])
    except KeyError as error:
        raise Unjudged(f"the commit holds no {error}, which these rules read") from None
    except tomllib.TOMLDecodeError as error:
        raise Unjudged(f"{CONFIG}: {error}") from None
    return findings


def property_of(text: str) -> str:
    """A workflow command's property escaping."""
    return escaped(text).replace(":", "%3A").replace(",", "%2C")


def main(argv: list[str]) -> int:
    try:
        blobs = tree(argv[0] if argv else "HEAD")
        findings = judged(dict(zip(blobs, contents(list(blobs.values())))))
    except Unjudged as error:
        print(f"::error title={TITLE}::{escaped(str(error))}")
        return 2
    for path, line, rule, text in findings:
        print(f"::error file={property_of(path)},line={line},title={TITLE}::"
              + escaped(f"{path}:{line}: {rule}: {text}"))
    if findings:
        print(f"{TITLE}: refused: {len(findings)} found")
        return 1
    print(f"{TITLE}: {len(blobs)} files read; passes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the runner reads workflow commands as UTF-8, whatever the code page
    sys.exit(main(sys.argv[1:]))
