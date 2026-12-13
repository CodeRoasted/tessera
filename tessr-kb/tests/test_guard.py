"""AC-324: the exporter starts no process but the `tessr` command (ADR-30.2.2). The guard is construction and one
check. The check reads the package's syntax trees: one module, `tessr_kb/export/tessera.py`, starts processes, and each
it starts has `tessr` as its first argument; it is proved on planted sources first. The construction: the unit suite
runs where no `tessr` is installed (the workflow's `unit` step)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "src"
STARTER = "tessr_kb/export/tessera.py"
"""The one module that may start a process."""
CALLS = {("subprocess", name) for name in ("run", "Popen", "call", "check_call", "check_output", "getoutput",
                                           "getstatusoutput")}
OS_CALLS = ("system", "popen", "exec", "spawn", "posix_spawn", "fork")


def started(tree: ast.AST) -> list[tuple[int, str, ast.Call | None]]:
    """Each place a module names a way to start a process: its line, what it names, and the call when it is one."""
    found: list[tuple[int, str, ast.Call | None]] = []
    calls = {id(node.func): node for node in ast.walk(tree) if isinstance(node, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            found += [(node.lineno, f"import {name}", None) for name in names if name.split(".")[0] == "subprocess"]
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            named = (node.value.id, node.attr)
            if named in CALLS or node.value.id == "os" and node.attr.startswith(OS_CALLS):
                found.append((node.lineno, f"{named[0]}.{named[1]}", calls.get(id(node))))
    return found


def findings(sources: dict[str, str]) -> list[str]:
    """`<file>:<line>: <what>` for each place outside `STARTER` that names a way to start a process, and each
    process `STARTER` starts whose first argument is not the literal `tessr`."""
    said = []
    for path, source in sorted(sources.items()):
        for line, what, call in started(ast.parse(source, path)):
            if path != STARTER:
                said.append(f"{path}:{line}: {what}")
            elif call is not None and not tessr_first(call):
                said.append(f"{path}:{line}: {what} starts no tessr")
            elif call is None and what.startswith("os."):
                said.append(f"{path}:{line}: {what}")
    return said


def tessr_first(call: ast.Call) -> bool:
    argv = call.args[0] if call.args else next((word.value for word in call.keywords if word.arg == "args"), None)
    return isinstance(argv, (ast.List, ast.Tuple)) and bool(argv.elts) and isinstance(argv.elts[0], ast.Constant) \
        and argv.elts[0].value == "tessr"


def package_sources() -> dict[str, str]:
    return {path.relative_to(SOURCE).as_posix(): path.read_text("utf-8") for path in SOURCE.rglob("*.py")}


@pytest.mark.parametrize(("planted", "path", "finding"), [
    ("import subprocess\nsubprocess.run(['git', 'status'])\n", "tessr_kb/export/view.py", "import subprocess"),
    ("import subprocess\nsubprocess.run(['git', 'status'])\n", STARTER, "subprocess.run starts no tessr"),
    ("import os\nos.system('git status')\n", "tessr_kb/container.py", "os.system"),
    ("import os\nos.execvp('git', ['git'])\n", STARTER, "os.execvp starts no tessr"),
    ("import subprocess\nsubprocess.Popen(argv)\n", STARTER, "subprocess.Popen starts no tessr"),
], ids=["git-in-another-module", "git-in-the-starter", "os-system", "exec-in-the-starter", "argv-not-literal"])
def test_ac324_the_check_names_each_planted_process(planted, path, finding):
    sources = {**package_sources(), path: package_sources().get(path, "") + "\n" + planted}
    found = findings(sources)
    assert any(item.startswith(f"{path}:") and item.endswith(finding) for item in found), found


def test_ac324_the_package_starts_no_process_but_tessr():
    sources = package_sources()
    assert STARTER in sources and "subprocess.run" in sources[STARTER]
    assert findings(sources) == [], findings(sources)
