"""The exporter's one boundary with Tessera (ADR-30.2.1): `tessr system graph --tree <rev> --json`, run as a process,
its answer read. This module is the package's only one that starts a process, and it starts `tessr` alone (AC-324):
`tessr` starts the engine, proves its key and sends its build, so the exporter does none of the three."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any

from ..errors import Refusal


FORMAT = 3
"""The graph format the export reads (ADR-30.2.1), apart from the file's own format number."""
AMENDED = ("committed", "verdict", "identity")
"""The graph's fields the export reads beside format 3's first ones (ADR-30.2.1, second amendment of 2026-12-13): the
commit's own date, the verdict `check` gives the tree, and the repository's fingerprint."""


@dataclass
class Relayed(Exception):
    """`tessr` refused the read: its exit status and its two streams. Its `--json` answer is printed as it is under
    `--json`, and otherwise written as `tessr` writes each refusal in text (`text`)."""

    exit: int
    stdout: str
    stderr: str

    def text(self) -> str:
        """Each refusal of the answer as `tessr` prints it without `--json`, then what `tessr` wrote on its standard
        error; the answer as printed when it is no refusal of `tessr`'s shape."""
        try:
            refused = json.loads(self.stdout)["error"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return self.stdout + self.stderr
        lines = []
        for error in refused if isinstance(refused, list) else [refused]:
            said = f"tessr: error[{error.get('code')}]: {error.get('location')}: {error.get('message')}"
            if "expected" in error or "found" in error:
                said += f"; expected {error.get('expected')}, found {error.get('found')}"
            lines.append(said + ".\n" + (f"  next: {error['next']}\n" if error.get("next") else ""))
        return "".join(lines) + self.stderr


def graph(tree: str) -> dict[str, Any]:
    """The graph answer at `tree`. `E-KB-GRAPH` when no `tessr` runs, when it ships no `system graph`, or when its answer
    is of a format this exporter does not read; `Relayed` when `tessr` refuses the tree (its findings, `E-CHECK-LEDGER`
    in a clone that never fetched, `E-ROOT-WRITE` at a folder above the clone)."""
    try:
        done = subprocess.run(["tessr", "system", "graph", "--tree", tree, "--json"], capture_output=True,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise Refusal("E-KB-GRAPH", "tessr", "no tessr command is on PATH", "a tessr that ships system graph",
                      "none", "install tessr in the environment that runs tessr-kb") from None
    if done.returncode != 0:
        if "E-CLI-USAGE" in done.stderr + done.stdout:
            raise Refusal("E-KB-GRAPH", "tessr", "this tessr ships no system graph", "a tessr that ships system graph",
                          "a tessr without it", "upgrade tessr")
        raise Relayed(done.returncode, done.stdout, done.stderr)
    try:
        answer = json.loads(done.stdout)
    except json.JSONDecodeError as cause:
        raise Refusal("E-KB-GRAPH", "tessr system graph", f"the answer is no JSON: {cause}") from None
    read = answer.get("format") if isinstance(answer, dict) else None
    lacking = [key for key in AMENDED if isinstance(answer, dict) and key not in answer]
    if read == FORMAT and lacking:
        raise Refusal("E-KB-GRAPH", "tessr system graph", f"this tessr's graph answers no {lacking[0]}",
                      f"a graph holding {', '.join(AMENDED)}", f"one without {', '.join(lacking)}",
                      "use a tessr whose system graph answers the commit's date, the verdict and the identity")
    if read != FORMAT:
        raise Refusal("E-KB-GRAPH", "tessr system graph", "this tessr-kb does not read the graph's format",
                      f"format {FORMAT}", f"format {json.dumps(read)}",
                      f"use the tessr-kb that reads format {json.dumps(read)}, or a tessr that answers format {FORMAT}")
    return answer
