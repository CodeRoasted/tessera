"""Which tests reach which line of the mutated packages, the processes the tests start included.

usage: python3 reach.py install --venv VENV --clone CLONE --hits DIR
       python3 reach.py map --clone CLONE --hits DIR --out map.json
       python3 reach.py uninstall --venv VENV

`install` writes a hook into VENV that every Python process of it loads: `sys.monitoring` reports each line of the
mutated packages once per process (once per test in the process that runs pytest), appended to a file per process under
DIR. Then run the tests in CLONE with VENV's Python and `-p tessera_reach_plugin`, and `uninstall` before the campaign.
A process a test started is charged to the test whose `tmp_path` holds its `HOME`; one that runs with another `HOME`,
a session template's build among them, is charged to none. Only tests that passed enter the map."""
import argparse
import ast
import collections
import json
import os
from pathlib import Path

DOMAINS = ("registries", "recovery", "migrations")

HOOK = '''import os, sys
HITS, SRC, DOMAINS = {hits!r}, {src!r}, {domains!r}
KEEP = tuple(SRC + d + "/" for d in DOMAINS)
state = [0, None]
def out(text):
    if state[0] != os.getpid():
        state[0] = os.getpid()
        state[1] = os.open(f"{{HITS}}/{{state[0]}}-{{os.urandom(4).hex()}}", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        os.write(state[1], f"H {{os.environ.get('HOME', '')}}\\n".encode())
    os.write(state[1], text.encode())
def line(code, number):
    if code.co_filename.startswith(KEEP) and code.co_flags & 1:
        try:
            out(f"L {{code.co_filename[len(SRC):]}}:{{number}}\\n")
        except OSError:
            pass
    return sys.monitoring.DISABLE
sys.monitoring.use_tool_id(3, "tessera-reach")
sys.monitoring.register_callback(3, sys.monitoring.events.LINE, line)
sys.monitoring.set_events(3, sys.monitoring.events.LINE)
'''
PLUGIN = '''import sys, pytest, tessera_reach as reach
@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    reach.out(f"T {item.nodeid}\\n"); sys.monitoring.restart_events()
    yield
@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_call(item):
    reach.out(f"P {getattr(item, 'funcargs', {}).get('tmp_path')}\\n")
    yield
@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logreport(report):
    reach.out(f"D {report.nodeid}\\t{report.when}\\t{report.duration}\\t{report.outcome}\\n")
'''
FILES = ("tessera_reach.py", "tessera_reach_plugin.py", "tessera_reach.pth")


def site(venv: str) -> Path:
    return next(Path(venv).glob("lib/python*/site-packages"))


def spread(lines: dict, tree: ast.Module, name: str) -> None:
    """A statement's tests on each of its lines, and a module constant charged with the tests that reach a function
    naming it: the interpreter reports neither."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While)):
            span = node.test
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr, ast.Raise, ast.Return)):
            span = node
        else:
            continue
        rows = range(span.lineno, span.end_lineno + 1)
        found = set().union(*(lines[f"{name}:{row}"] for row in rows))
        for row in rows:
            lines[f"{name}:{row}"] |= found
    functions = [(node, set().union(*(lines[f"{name}:{row}"] for row in range(node.lineno, node.end_lineno + 1))))
                 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            bound = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            found = set().union(*(tests for function, tests in functions
                                  if any(isinstance(n, ast.Name) and n.id in bound for n in ast.walk(function))))
            for row in range(node.lineno, node.end_lineno + 1):
                lines[f"{name}:{row}"] |= found


def written(clone: str, hits: str) -> dict:
    lines, cost, home = collections.defaultdict(set), collections.defaultdict(float), {}
    later, bad, whole = [], set(), set()
    for path in Path(hits).iterdir():
        test, root = None, ""
        for record in path.read_text("utf-8", "replace").splitlines():
            kind, _, value = record.partition(" ")
            if kind == "H":
                root = os.path.dirname(value)
            elif kind == "T":
                test = value
            elif kind == "P":
                home[value] = test
            elif kind == "L" and test:
                lines[value].add(test)
            elif kind == "L":
                later.append((root, value))
            elif kind == "D" and test:
                name, when, seconds, outcome = value.split("\t")
                cost[name] += float(seconds)
                if outcome != "passed":
                    bad.add(name)
                elif when == "teardown":
                    whole.add(name)
    for root, value in later:
        if root in home:
            lines[value].add(home[root])
    source = Path(clone) / "src/tessr"
    for domain in DOMAINS:
        for path in sorted((source / domain).glob("*.py")):
            spread(lines, ast.parse(path.read_text("utf-8")), f"{domain}/{path.name}")
    passed = whole - bad
    return {"lines": {line: sorted(tests & passed) for line, tests in lines.items()},
            "cost": {test: cost[test] for test in sorted(passed)}, "bad": sorted(bad)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("act", choices=("install", "map", "uninstall"))
    for option in ("--venv", "--clone", "--hits", "--out"):
        parser.add_argument(option)
    args = parser.parse_args()
    if args.act == "map":
        Path(args.out).write_text(json.dumps(written(args.clone, args.hits)), "utf-8")
    elif args.act == "uninstall":
        for name in FILES:
            (site(args.venv) / name).unlink(missing_ok=True)
    else:
        hits = Path(args.hits).resolve()
        hits.mkdir(parents=True, exist_ok=True)
        source = f"{Path(args.clone).resolve()}/src/tessr/"
        texts = (HOOK.format(hits=str(hits), src=source, domains=DOMAINS), PLUGIN, "import tessera_reach\n")
        for name, text in zip(FILES, texts):
            (site(args.venv) / name).write_text(text, "utf-8")


if __name__ == "__main__":
    main()
