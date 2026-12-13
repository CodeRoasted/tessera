"""The exporter's unit tests' helpers. They run `tessr-kb export` in this process against a `tessr` of their own: a script first on
`PATH` that prints a canned graph (`tessr-kb/tests/fixtures/<name>.graph.json`, or a graph a test changed) and records
its arguments. So the export crosses its one boundary, a `tessr` process, where no `tessr` is installed."""

from __future__ import annotations

import json
import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from kbtest import FIXTURES, unzipped
from tessr_kb.cli import main

SHIM = """\
import json, os, sys
with open(os.environ["TESSR_KB_TEST_CALLS"], "a", encoding="utf-8") as calls:
    calls.write(json.dumps(sys.argv[1:]) + "\\n")
with open(os.environ["TESSR_KB_TEST_GRAPH"], "rb") as graph:
    sys.stdout.buffer.write(graph.read())
"""


def graph(name: str) -> dict[str, Any]:
    """A canned graph, parsed: a fresh copy a test may change."""
    return json.loads((FIXTURES / f"{name}.graph.json").read_bytes())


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
        """The shown root's text as `text.md` holds it, located by the `text_bytes` of the lines before it."""
        start = 0
        for node in self.nodes():
            if node["address"] == address:
                return self.members()["text.md"][start:start + node["text_bytes"]]
            start += node.get("text_bytes", 0)
        raise AssertionError(f"{address} has no line in nodes.jsonl: {[node['address'] for node in self.nodes()]}")


class Exporter:
    """`tessr-kb <argv>` run in this process, in `directory`, with the shim `tessr` answering `answer`."""

    def __init__(self, directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture):
        self.directory = directory
        self.capsys = capsys
        bin_directory = directory / "bin"
        bin_directory.mkdir()
        shim = bin_directory / "tessr"
        shim.write_text(f"#!{sys.executable}\n{SHIM}", encoding="utf-8")
        shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
        self.calls = directory / "calls.jsonl"
        monkeypatch.setenv("PATH", os.pathsep.join([str(bin_directory), os.environ.get("PATH", "")]))
        monkeypatch.setenv("TESSR_KB_TEST_CALLS", str(self.calls))
        monkeypatch.chdir(directory)

    def run(self, policy: str, *argv: str, answer: dict[str, Any] | str = "view", out: str = "out.kb.zip",
            policy_file: str = "views.toml") -> Run:
        """`tessr-kb export <argv>` with `policy` as the policy file, the shim answering the canned graph named
        `answer` or the graph `answer` itself; the file it writes is `out` unless `--out` is in `argv`."""
        answered = self.directory / "answer.graph.json"
        data = (FIXTURES / f"{answer}.graph.json").read_bytes() if isinstance(answer, str) else json.dumps(
            answer, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        answered.write_bytes(data)
        os.environ["TESSR_KB_TEST_GRAPH"] = str(answered)
        (self.directory / policy_file).write_text(policy, encoding="utf-8")
        args = ["export", *argv] + ([] if "--out" in argv or "--plan" in argv else ["--out", out])
        self.capsys.readouterr()
        code = main(args)
        captured = self.capsys.readouterr()
        named = argv[argv.index("--out") + 1] if "--out" in argv else out
        return Run(code, captured.out, captured.err, self.directory / named)


def public(dangling: str | None = None, **more: str) -> str:
    """AC-323's policy `public.toml`: `adr` and `lexicon` included, `ADR-2` and the Global entry `Vault` excluded."""
    lines = ["schema = 1", "", "[views.public]", 'include = ["adr", "lexicon"]', 'exclude = ["ADR-2", "Vault"]']
    lines += [f'dangling = "{dangling}"'] if dangling else []
    lines += [f"{key} = {value}" for key, value in more.items()]
    return "\n".join(lines) + "\n"
