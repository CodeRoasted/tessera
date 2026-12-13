"""The exporter's one boundary (ADR-30.2.1, ADR-30.2.2): the graph `POST /v1/graph` answers, asked of the engine as
`tessr system graph` asks it, for the tree `--tree` names. A refusal of that read is printed as every refusal of
`tessr` is; a tree that names no commit is refused `E-KB-TREE`; and no module of the exporter runs git or any other
process: it reads judgements from the graph alone."""

from __future__ import annotations

import ast
import json

import pytest

from support.kb import graph, public
from support.world import REPO
from tessr.foundation.errors import Diagnostic, TesseraError

KB = REPO / "src/tessr/kb"


def test_the_export_asks_the_engine_for_the_graph_of_the_tree_it_names_and_the_default_branch_by_default(exporter):
    named = exporter.run(public("remove"), "public", "--tree", "HEAD")
    assert named.code == 0, named.err
    assert exporter.calls == [("POST", "/v1/graph", {"tree": "HEAD"})], exporter.calls
    exporter.calls.clear()
    default = exporter.run(public("remove"), "public", out="default.kb.zip")
    assert default.code == 0, default.err
    assert exporter.calls == [("POST", "/v1/graph", {"tree": "default"})], exporter.calls


def test_a_refused_read_is_printed_as_tessr_prints_a_refusal_and_writes_nothing(exporter):
    refusal = TesseraError(Diagnostic("E-CHECK-LEDGER", "refs/tessera/alloc/adr", "the ledger of registry adr is not "
                                      "in this clone", "a fetched ledger", "no ref", "tessr system fetch"))
    run = exporter.run(public("remove"), "public", answer=refusal)
    assert run.code == refusal.exit_code and run.err == (
        "tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/adr: the ledger of registry adr is not in this clone; "
        "expected a fetched ledger, found no ref.\n  next: tessr system fetch\n"), run.err
    assert not run.file.exists()
    as_json = exporter.run(public("remove"), "public", "--json", answer=refusal)
    assert as_json.code == refusal.exit_code, as_json.err
    assert json.loads(as_json.out) == {"error": refusal.to_json(), "exit": refusal.exit_code}, as_json.out


def test_a_tree_that_names_no_commit_is_refused_e_kb_tree(exporter):
    answer = graph("view")
    answer["coordinate"] = {"tree": "worktree", "commit": answer["coordinate"]["commit"]}
    run = exporter.run(public("remove"), "public", "--tree", "worktree", answer=answer)
    assert run.code == 1 and "error[E-KB-TREE]" in run.err, run.err
    assert "next: export --tree default, HEAD or a commit" in run.err, run.err
    assert not run.file.exists()


STARTS = {("os", "system"), ("os", "popen"), ("os", "fork"), ("os", "execv"), ("os", "execvp"), ("os", "execve"),
          ("os", "spawnv"), ("os", "spawnl"), ("os", "posix_spawn"), ("os", "startfile")}
"""The calls of `os` that start or replace a process."""
IMPORTS = ("subprocess", "multiprocessing", "pty")
"""The modules that run a process; `gitio`, the one module of `tessr` that runs git, is matched by its name."""


def runs(source: str) -> list[str]:
    """Every place in `source` that imports a module of `IMPORTS` or `gitio`, or calls an `os` function of
    `STARTS`."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [f"{node.lineno}: import {alias.name}" for alias in node.names
                      if alias.name in IMPORTS or alias.name.endswith("gitio")]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module in IMPORTS or module.endswith("gitio") or any(alias.name == "gitio" for alias in node.names):
                found.append(f"{node.lineno}: from {'.' * node.level}{module} import "
                             f"{', '.join(alias.name for alias in node.names)}")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and \
                (node.value.id, node.attr) in STARTS:
            found.append(f"{node.lineno}: {node.value.id}.{node.attr}")
    return found


def test_no_module_of_the_exporter_runs_git_or_any_other_process():
    modules = sorted(KB.rglob("*.py"))
    assert len(modules) >= 8, f"src/tessr/kb holds {len(modules)} modules: {modules}"
    found = {str(path.relative_to(REPO)): runs(path.read_text("utf-8")) for path in modules}
    assert not any(found.values()), f"the exporter runs a process at: { {k: v for k, v in found.items() if v} }"


@pytest.mark.parametrize(("source", "said"), [
    ("import subprocess\nsubprocess.run(['git', 'status'])\n", "1: import subprocess"),
    ("from ..foundation import gitio\n", "1: from ..foundation import gitio"),
    ("from ..foundation.gitio import Git\n", "1: from ..foundation.gitio import Git"),
    ("import os\nos.system('git status')\n", "2: os.system"),
])
def test_the_guard_finds_each_way_of_running_a_process(source, said):
    assert said in runs(source), runs(source)
