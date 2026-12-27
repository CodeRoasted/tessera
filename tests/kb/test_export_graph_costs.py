"""What the graph an export reads costs in git processes, by the number of its ended entries (ADR-30.2.1)."""

from __future__ import annotations

import json
import shutil

import pytest

from support.kbrepos import Sandbox
from support.withheld import A, B, declared, granted
from support.world import one_start

FEW, MANY = 5, 40


@pytest.fixture(scope="module")
def counted(tmp_path_factory: pytest.TempPathFactory):
    """The git processes of one `tessr system graph` in a new engine, with `FEW` entries retired and gone, then `MANY`."""
    root = tmp_path_factory.mktemp("costs")
    box = Sandbox(root / "sandbox")
    box.env |= one_start(root / "one-start")
    trace = root / "trace"

    def processes() -> int:
        box.tessr(clone, "system", "engine", "stop")
        box.env["GIT_TRACE2_EVENT"] = str(trace)
        try:
            answer = json.loads(box.graph(clone, box.git(clone, "rev-parse", "HEAD")))
        finally:
            box.tessr(clone, "system", "engine", "stop")
            del box.env["GIT_TRACE2_EVENT"]
        ended = [node for node in answer["nodes"] if node["parent"] is None and node["state"] == "retired"]
        assert ended and all(node["title"] is None and node["last_title"] == f"Entry {node['address']}" for node in ended)
        started = [line for line in trace.read_text("utf-8").splitlines() if json.loads(line)["event"] == "start"]
        trace.unlink()
        return len(started)

    try:
        clone = declared(box, [])
        for number in range(1, MANY + 2):
            box.write(clone / f"docs/adr/ADR-{number:03}.md", f"# ADR-{number} — Entry ADR-{number}\n")
        for secret in (A, B):
            box.write(clone / secret.path, f"# {secret.address} — {secret.title}\n")
        granted(box, clone, [])
        counts = []
        for first, last in ((1, FEW), (FEW + 1, MANY)):
            for number in range(first, last + 1):
                box.tessr(clone, "retire", "--now", f"ADR-{number}", "--force", "--reason", "it ended")
                box.git(clone, "rm", "-q", f"docs/adr/ADR-{number:03}.md")
            box.commit_all(clone, f"{last} gone", "--no-verify")
            box.push(clone)
            box.tessr(clone, "system", "fetch")
            counts.append(processes())
        yield counts
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


def test_an_ended_entry_costs_one_git_process_at_most(counted):
    # refs: ADR-30.2.1, AC-323
    """The one its last text is found by: its last title is read from that text, and starts none."""
    few, many = counted
    assert few > 0 and many - few <= MANY - FEW, counted
