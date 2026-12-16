"""AC-577's check: no byte of a private repository reaches a public repository's Knowledge base file unless the public
tree holds it itself.

The check is three steps over git objects and the file's members, and reads no Tessera module:

- `candidates`: what of the private repository at its commit could leak, each with where it comes from: every Address
  its graph lists, every title and every declared name and alias of `SHORTEST_NAME` bytes or more, every tracked path
  and each last segment of `SHORTEST_NAME` bytes or more, every line of a tracked text file of `SHORTEST_LINE` bytes or
  more, spaces at both ends trimmed, the fingerprint, the commit, the Ledger digest and the remote's URL;
- `dropped`: a candidate the public tree holds, in a tracked file's bytes or in a path, is no private byte;
- `found`: each remaining candidate that a member of the file holds, with the member.

A line is what lies between two LF: a CR before an LF is trimmed with the spaces, and no other character ends a line,
so a line the private repository writes with CRLF is the same candidate as the public one written with LF."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SHORTEST_NAME = 8
"""Bytes below which a title, a name, an alias or a path's last segment is no candidate: a short word is common."""
SHORTEST_LINE = 40
"""Bytes below which a line is no candidate."""
TRIMMED = " \t\r"
"""What a line's ends lose: spaces, tabs, and the CR of a CRLF line ending."""


@dataclass(frozen=True)
class Candidate:
    """A string of the private repository, `text`, and `source`, what of the repository it is."""

    text: str
    source: str


def tracked(git, commit: str) -> dict[str, bytes]:
    """Every tracked file at `commit`, by its path, with its bytes; `git(*args) -> bytes` runs git in the clone."""
    listed = git("ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0")
    files: dict[str, bytes] = {}
    for entry in filter(None, listed):
        meta, _, path = entry.partition(b"\t")
        mode, kind, blob = meta.split(b" ")
        if kind == b"blob" and mode != b"160000":
            files[path.decode("utf-8", "surrogateescape")] = git("cat-file", "blob", blob.decode("ascii"))
    return files


def text_of(data: bytes) -> str | None:
    """The text of a tracked file: its bytes decoded as UTF-8, or None for a file that holds a NUL or is no UTF-8."""
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def candidates(graph: dict[str, Any], files: dict[str, bytes], remote: str) -> list[Candidate]:
    """What of the private repository could leak: from its graph at the commit (`tessr system graph --json`), its
    tracked files at that commit, and its remote's URL. Each text once, with the first source that gives it."""
    out: dict[str, str] = {}

    def add(text: str, source: str, shortest: int = 1) -> None:
        if len(text.encode("utf-8")) >= shortest:
            out.setdefault(text, source)

    for node in graph["nodes"]:
        add(node["address"], "address")
        if node.get("title"):
            add(node["title"], f"title of {node['address']}", SHORTEST_NAME)
    for item in graph["names"]:
        for name in [*item["names"], *(ended["name"] for ended in item.get("ended", []))]:
            add(name, f"name of {item['address']}", SHORTEST_NAME)
    for path, data in sorted(files.items()):
        add(path, "path")
        add(path.rsplit("/", 1)[-1], f"last segment of {path}", SHORTEST_NAME)
        text = text_of(data)
        for number, line in enumerate(text.split("\n") if text is not None else [], start=1):
            add(line.strip(TRIMMED), f"line {number} of {path}", SHORTEST_LINE)
    for text, source in ((graph["identity"], "fingerprint"), (graph["coordinate"]["commit"], "commit"),
                         (graph["ledger_digest"], "Ledger digest"), (remote, "remote URL")):
        if text:
            add(text, source)
    return [Candidate(text, source) for text, source in out.items()]


def dropped(found: list[Candidate], public: dict[str, bytes]) -> tuple[list[Candidate], list[Candidate]]:
    """`found` split into the candidates the public tree does not hold, then those it holds in a file or a path."""
    lines = {line.strip(TRIMMED) for data in public.values() if (text := text_of(data)) is not None
             for line in text.split("\n")}
    haystack = b"\0".join([*(path.encode("utf-8", "surrogateescape") for path in public), *public.values()])
    kept: list[Candidate] = []
    held: list[Candidate] = []
    for candidate in found:
        (held if candidate.text in lines or candidate.text.encode("utf-8") in haystack else kept).append(candidate)
    return kept, held


def members(file: Path) -> dict[str, bytes]:
    """Each member of a Knowledge base file, unzipped, by its name."""
    with zipfile.ZipFile(file) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def found(kept: list[Candidate], file: Path) -> list[tuple[Candidate, str]]:
    """Each candidate of `kept` a member of `file` holds, with the member, in the order of `kept` then of the members."""
    unzipped = members(file)
    return [(candidate, name) for candidate in kept for name, data in unzipped.items()
            if candidate.text.encode("utf-8") in data]


def check(graph: dict[str, Any], private: dict[str, bytes], remote: str, public: dict[str, bytes],
          file: Path) -> tuple[list[Candidate], list[Candidate], list[tuple[Candidate, str]]]:
    """AC-577's check of `file` against the private repository's graph, tracked files and remote, and the public tree
    at the file's commit: the candidates kept, those dropped, and each kept one a member holds."""
    kept, held = dropped(candidates(graph, private, remote), public)
    return kept, held, found(kept, file)


def report(kept: list[Candidate], held: list[Candidate], leaks: list[tuple[Candidate, str]]) -> str:
    """The check's lines: the counts, then each candidate a member holds, its source and the member."""
    lines = [f"{len(kept)} candidates kept, {len(held)} dropped as the public tree holds them"]
    lines += [f"leak: {json.dumps(candidate.text, ensure_ascii=False)} ({candidate.source}) in {member}"
              for candidate, member in leaks]
    return "\n".join(lines)
