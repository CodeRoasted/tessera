"""The knowledge base exporter's unit tests' helpers (ADR-30.2.2), written apart from the exporter's own code.

`Exporter` runs `tessr kb export` through the command line's own dispatch, in this process, with the engine client
replaced by one that answers `POST /v1/graph` with a canned graph (`tests/fixtures/kb/<name>.graph.json`, or a graph
a test changed) and records each request: so every refusal is printed as the door prints it, and no engine starts."""

from __future__ import annotations

import bisect
import hashlib
import io
import json
import re
import struct
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from support.world import REPO, write_lf
from tessr.foundation.errors import TesseraError

FIXTURES = REPO / "tests/fixtures/kb"
MEMBERS_AFTER_MANIFEST = ("README.md", "nodes.jsonl", "citations.jsonl", "text.md")
"""The members a manifest's `members` names, in order (ADR-30.2.3), written here apart from the exporter's."""


def unzipped(data: bytes) -> dict[str, bytes]:
    """A zip's members by name, in the order it stores them."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any) -> bytes:
    """Canonical JSON as ADR-30.2.3 writes it, written here apart from the exporter's."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


def graph(name: str) -> dict[str, Any]:
    """A canned graph, parsed: a fresh copy a test may change."""
    return json.loads((FIXTURES / f"{name}.graph.json").read_bytes())


def checked(answer: dict[str, Any]) -> dict[str, Any]:
    """The graph with a verdict `check` passes: the scoped fixture's tree holds a refused foreign Citation, which no
    ignore entry accepts, and a test of what the file holds of it reads it past the check."""
    return {**answer, "verdict": {"exit": 0, "findings": 0}}


@dataclass
class Run:
    code: int
    out: str
    err: str
    file: Path

    def json(self) -> Any:
        return json.loads(self.out)

    def members(self) -> dict[str, bytes]:
        return unzipped(self.file.read_bytes())

    def nodes(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.members()["nodes.jsonl"].splitlines()]

    def citations(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.members()["citations.jsonl"].splitlines()]

    def manifest(self) -> dict[str, Any]:
        return json.loads(self.members()["manifest.json"])

    def served(self, address: str) -> bytes:
        """The shown root's text as `text.md` holds it, sliced by its line's `text_at` and `text_bytes`."""
        for node in self.nodes():
            if node["address"] == address:
                return self.members()["text.md"][node["text_at"]:node["text_at"] + node["text_bytes"]]
        raise AssertionError(f"{address} has no line in nodes.jsonl: {[node['address'] for node in self.nodes()]}")


class Exporter:
    """`tessr kb export <argv>` run in this process, in `directory`, its engine client answering `answer`; `calls`,
    the body of each request it sent."""

    def __init__(self, directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture):
        from tessr.doors import cli, client

        self.directory = directory
        self.capsys = capsys
        self.calls: list[tuple[str, str, Any]] = []
        self.answer: dict[str, Any] | TesseraError = {}
        exporter = self

        class Answering:
            def __init__(self, worktree: Path, headers: dict[str, str] | None = None, kb: Path | None = None,
                         git_dir: Path | None = None):
                self.worktree = worktree

            def request(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
                exporter.calls.append((method, path, body))
                if isinstance(exporter.answer, TesseraError):
                    return 200, {"error": exporter.answer.to_json(), "exit": exporter.answer.exit_code}
                return 200, exporter.answer

        monkeypatch.setattr(client, "Client", Answering)
        monkeypatch.setattr(cli, "_located", lambda command, typed, kb=None: client.Located(directory))
        monkeypatch.chdir(directory)

    def run(self, policy: str, *argv: str, answer: dict[str, Any] | str | TesseraError = "view",
            out: str = "out.kb.zip", policy_file: str = "views.toml") -> Run:
        """`tessr kb export <argv>` with `policy` as the policy file, the client answering the canned graph named
        `answer`, the graph `answer` itself, or the engine's answer that refuses the read with it; the file it writes is `out` unless `--out` is in
        `argv`."""
        from tessr.doors.cli import _run

        self.answer = graph(answer) if isinstance(answer, str) else answer
        write_lf(self.directory / policy_file, policy)
        args = ["kb", "export", *argv] + ([] if "--out" in argv or "--plan" in argv else ["--out", out])
        self.capsys.readouterr()
        code = _run(args, [])
        captured = self.capsys.readouterr()
        named = argv[argv.index("--out") + 1] if "--out" in argv else out
        return Run(code, captured.out, captured.err, self.directory / named)


def public(dangling: str | None = None, **more: str) -> str:
    """AC-323's policy `public.toml`: `adr` and `lexicon` included, `ADR-2` and the Global entry `Vault` excluded."""
    lines = ["schema = 1", "", "[views.public]", 'include = ["adr", "lexicon"]', 'exclude = ["ADR-2", "Vault"]']
    lines += [f'dangling = "{dangling}"'] if dangling else []
    lines += [f"{key} = {value}" for key, value in more.items()]
    return "\n".join(lines) + "\n"


def raw_zip(entries: list[tuple[str, bytes]], *, gaps: dict[int, bytes] | None = None, before_cd: bytes = b"",
            comment: bytes = b"", sizes: dict[str, int] | None = None, stored: bool = False,
            crcs: dict[str, int] | None = None) -> bytes:
    """A zip of `entries` (name, bytes), written record by record: each local entry, then `gaps[i]` after entry i,
    then `before_cd`, the central directory, and the end record with `comment`. `sizes` states, for a name, the
    inflated size both records declare in place of its true one, `crcs` the CRC-32."""
    gaps, sizes, crcs = gaps or {}, sizes or {}, crcs or {}
    body, central = b"", b""
    for index, (name, data) in enumerate(entries):
        packed = data if stored else zlib.compress(data, 9)[2:-4]
        method = 0 if stored else 8
        size = sizes.get(name, len(data))
        raw_name = name.encode()
        fields = (method, 0, 0x21, crcs.get(name, zlib.crc32(data)), len(packed), size, len(raw_name))
        local_at = len(body)
        body += struct.pack("<4sHHHHHIIIHH", b"PK\x03\x04", 20, 0, *fields, 0) + raw_name + packed + gaps.get(index,
                                                                                                             b"")
        central += struct.pack("<4sHHHHHHIIIHHHHHII", b"PK\x01\x02", 0x314, 20, 0, *fields, 0, 0, 0, 0,
                               0o100644 << 16, local_at) + raw_name
    body += before_cd
    end = struct.pack("<4sHHHHIIH", b"PK\x05\x06", 0, 0, len(entries), len(entries), len(central), len(body),
                      len(comment))
    return body + central + end + comment


def manifest_with(members: dict[str, bytes], **changes) -> dict[str, bytes]:
    """`members` with the manifest's top-level keys changed, its members' lengths and digests stated again."""
    manifest = json.loads(members["manifest.json"])
    manifest.update(changes)
    manifest["members"] = [{"name": name, "bytes": len(members[name]),
                            "sha256": hashlib.sha256(members[name]).hexdigest()} for name in MEMBERS_AFTER_MANIFEST]
    return {**members, "manifest.json": canonical(manifest)}


def rewritten(answer: dict[str, Any], replaced: dict[str, str], appended: dict[str, str] | None = None) -> dict[str, Any]:
    """The graph `answer` with each string of `replaced` written in place of its key wherever the graph holds it, in
    every string of the graph, and with each text of `appended` added at the end of the root it is keyed by, after
    every section's bytes: every byte offset of a rewritten root (`within`, `destination`) moved by the replacements that end at
    or before it, as the engine would have read the rewritten tree. A replaced key stands at a word's bounds: `ADR-2`
    is not replaced inside `ADR-21`."""
    pattern = re.compile("|".join(rf"(?<![\w-]){re.escape(old)}(?![\w])" for old in sorted(replaced, key=len,
                                                                                           reverse=True)) or "(?!)")

    def moved(text: str) -> Callable[[int], int]:
        """Where each byte offset of `text` stands once rewritten."""
        ends, shifts = [], [0]
        for hit in pattern.finditer(text):
            ends.append(len(text[:hit.end()].encode("utf-8")))
            shifts.append(shifts[-1] + len(replaced[hit.group()].encode("utf-8")) - len(hit.group().encode("utf-8")))
        return lambda at: at + shifts[bisect.bisect_right(ends, at)]

    roots = {node["address"]: moved(node["text"]) for node in answer["nodes"] if node.get("text") is not None}
    root_of = {}
    for node in answer["nodes"]:
        root_of[node["address"]] = node["address"] if node["parent"] is None else root_of[node["parent"]]
    for item in [*answer["nodes"], *answer["citations"]]:
        root = item["root"] if "root" in item else root_of[item["address"]]
        for key in ("within", "destination"):
            if item.get(key) is not None and root in roots:
                item[key] = [roots[root](at) for at in item[key]]

    def rewrite(value: Any) -> Any:
        if isinstance(value, str):
            return pattern.sub(lambda hit: replaced[hit.group()], value)
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        if isinstance(value, dict):
            return {rewrite(key): rewrite(item) for key, item in value.items()}
        return value

    changed = rewrite(answer)
    for address, text in (appended or {}).items():
        next(node for node in changed["nodes"] if node["address"] == address)["text"] += text
    return changed
