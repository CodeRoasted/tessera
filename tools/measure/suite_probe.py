"""Says which assertions of the tests ran on nothing: a pytest plugin, for what `suite_audit.py` can only suspect.

usage: PYTHONPATH=tools/measure SUITE_PROBE_OUT=FILE python3 -m pytest -p suite_probe ... TESTS

It writes one JSON object a line for each place of the test files that the run reached and that held nothing: `loop`,
a `for` or a comprehension that belongs to an assertion and never held an element, and `unreached`, an assertion of a
test that ran and whose line never did. Each names the file, the line, the function and the source line. A place is
judged over every test of its file that the run selects, so a parametrized test counts once, and a place that one case
reaches is left out. It watches this process's own code only, with one worker, and needs Python 3.12 or later.

A pass can be stopped and started again: a test file whose last selected test has ended is judged at once, written to
FILE, and named in FILE.met; a later run with the same FILE leaves the files named there out. A file cut in its middle
is run again whole.
"""

from __future__ import annotations

import ast
import dis
import json
import os
import sys
from collections import Counter
from pathlib import Path
from types import CodeType

TESTS = f"{Path(__file__).resolve().parents[2]}/tests/"
WATCH = sys.monitoring
TOOL = 4
ran: set[CodeType] = set()
lines: set[tuple[str, int]] = set()
filled: set[tuple[CodeType, int]] = set()
loops: dict[CodeType, set[int]] = {}
failed: set[str] = set()
left: Counter[str] = Counter()
"""How many selected tests of each test file have still to end."""
sources: dict[str, str] = {}
"""Each test file as it stood when its first function ran: an edit during the run would shift the lines reported."""


def loops_of(code: CodeType) -> set[int]:
    if code not in loops:
        loops[code] = {i.offset for i in dis.get_instructions(code) if i.opname == "FOR_ITER"}
    return loops[code]


def on_start(code: CodeType, _offset: int):
    if code.co_filename.startswith(TESTS):
        ran.add(code)
        if code.co_filename not in sources:
            sources[code.co_filename] = Path(code.co_filename).read_text("utf-8")
        WATCH.set_local_events(TOOL, code, WATCH.events.LINE | WATCH.events.BRANCH)
    return WATCH.DISABLE


def on_line(code: CodeType, line: int):
    lines.add((code.co_filename, line))
    return WATCH.DISABLE


def on_branch(code: CodeType, offset: int, destination: int):
    if offset not in loops_of(code):
        return WATCH.DISABLE
    if 0 < destination - offset <= 8:  # an element: the loop falls through to its body, past the instruction's cache
        filled.add((code, offset))
        return WATCH.DISABLE
    return None


def pytest_configure(config) -> None:
    WATCH.use_tool_id(TOOL, "suite_probe")
    WATCH.register_callback(TOOL, WATCH.events.PY_START, on_start)
    WATCH.register_callback(TOOL, WATCH.events.LINE, on_line)
    WATCH.register_callback(TOOL, WATCH.events.BRANCH, on_branch)
    WATCH.set_events(TOOL, WATCH.events.PY_START)


def pytest_runtest_logreport(report) -> None:
    if report.failed or report.skipped:
        failed.add(report.nodeid.split("::")[-1].partition("[")[0])


def of_assertions(tree: ast.AST) -> tuple[set[tuple[int, int]], dict[int, str]]:
    """The place of each loop's collection that an assertion depends on, and each assertion's line and function."""
    places: set[tuple[int, int]] = set()
    asserts: dict[int, str] = {}

    def walk(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            inside = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function
            if isinstance(child, ast.Assert):
                asserts[child.lineno] = inside
                places.update((g.iter.lineno, g.iter.col_offset) for n in ast.walk(child.test)
                              for g in getattr(n, "generators", []))
            if isinstance(child, ast.For) and any(isinstance(n, ast.Assert) for n in ast.walk(child)):
                places.add((child.iter.lineno, child.iter.col_offset))
            walk(child, inside)

    walk(tree, "")
    return places, asserts


def out_file() -> Path:
    return Path(os.environ.get("SUITE_PROBE_OUT", "suite_probe.jsonl"))


def file_of(item) -> str:
    return item.nodeid.partition("::")[0]


def pytest_collection_modifyitems(config, items: list) -> None:
    met_file = Path(f"{out_file()}.met")
    met = set(met_file.read_text("utf-8").splitlines()) if met_file.exists() else set()
    gone = [item for item in items if file_of(item) in met]
    if gone:
        config.hook.pytest_deselected(items=gone)
        items[:] = [item for item in items if file_of(item) not in met]
    left.update(file_of(item) for item in items)


def pytest_runtest_logfinish(nodeid: str) -> None:
    name = nodeid.partition("::")[0]
    left[name] -= 1
    if left[name] == 0:
        found = judged(f"{TESTS}{name.removeprefix('tests/')}")
        with out_file().open("a", encoding="utf-8") as out:
            out.writelines(json.dumps(item, ensure_ascii=False) + "\n" for item in found)
        with Path(f"{out_file()}.met").open("a", encoding="utf-8") as out:
            out.write(name + "\n")


def pytest_unconfigure(config) -> None:
    WATCH.set_events(TOOL, 0)
    WATCH.free_tool_id(TOOL)


def judged(file: str) -> list[dict]:
    """The places of one test file that ran on nothing."""
    if file not in sources:
        return []
    source = sources[file]
    places, asserts = of_assertions(ast.parse(source))
    text = source.splitlines()
    name = file.removeprefix(TESTS.removesuffix("tests/"))
    full: set[tuple[int, int]] = set()
    empty: dict[tuple[int, int], str] = {}
    for code in (code for code in ran if code.co_filename == file):
        for item in dis.get_instructions(code):
            at = item.positions
            if item.opname == "FOR_ITER" and (at.lineno, at.col_offset) in places:
                here = (at.lineno, at.col_offset)
                if (code, item.offset) in filled:
                    full.add(here)
                elif (file, at.lineno) in lines:
                    empty[here] = code.co_qualname
    found = [{"file": name, "line": line, "kind": "loop", "function": function, "text": text[line - 1].strip()}
             for (line, column), function in sorted(empty.items()) if (line, column) not in full]
    called = {code.co_name for code in ran if code.co_filename == file}
    return found + [{"file": name, "line": line, "kind": "unreached", "function": function,
                     "text": text[line - 1].strip()} for line, function in sorted(asserts.items())
                    if function in called and function not in failed and (file, line) not in lines]
