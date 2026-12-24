"""Turns the raw line hits of a suite run under whole_lines.py into one map: line -> tests, test -> seconds.

usage: python3 tools/mutation/whole_map.py share --tree COPY --hits DIR [--part list|build|modules]
       python3 tools/mutation/whole_map.py build --tree COPY --hits DIR [--hits DIR ...] --out map.sqlite
       python3 tools/mutation/whole_map.py show --map map.sqlite FILE:LINE

COPY is a private copy of the commit the hits were made on; FILE is relative to `src/tessr/`. The first --hits is the
whole suite's. whole_lines.py and whole_lines_plugin.py must be importable, from the site-packages (the first says how).

`share` makes a second, small set of hits for what the first charges to one test only: a fixture of a wider scope than a
function, and a repository built once a session (`World.from_template`). Its lines, and those of an engine such a
fixture leaves running, are charged to `shared:<key>`, and a file `shared` beside the hits says which tests use the key.
`build` then charges them to every user.

`build` answers for what the interpreter does not report:
- a statement over several lines: a line of it with no hit takes the hits of the whole statement;
- a statement that compiles to nothing (`continue` folded away, `pass`): it takes those of the statement around it;
- a line outside every function (a constant, a default, a decorator, a class body) runs at import, in every test. It is
  charged with the tests that reach a function which names what the statement binds, in any file, also through another
  constant; for a class body, a function of the class counts as naming it. `how` says `named` for those, `import` when
  nothing names them: then every test that imports the file stands;
- a test that failed in the coverage run enters no line, and is kept by name with `failed` set.

With `--left` the map may be made while the suite still runs: it counts the tests of that list that have no time yet,
and whole_run.py then calls no mutant survived or unreached that only they may meet.

The map is one sqlite file: `tests(id, node, seconds, failed)`; `lines(file, line, how, count, tests)`, the tests a zlib
bit set over the ids, little end first; `unreached(file, function, first, last, lines, whole, why)`, the statements that
no passing test reaches, by function. `whole_unreached.txt` beside the map prints that last table. `why` is `failing`
when a failing test reaches a line of it, `outside` when only code outside a test does, else empty. Tests marked `slow`
are not in the parallel suite: a line only they reach is listed as unreached.
"""

from __future__ import annotations

import argparse
import ast
import collections
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

WIDE = re.compile(r"fixture\(.*scope=.(module|session|class|package)")
wide: dict[str, bool] = {}
LEFT_OUT = {"foundation/unicode15.py"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
SHARE = os.environ.get("WHOLE_SHARE")


# ------------------------------------------------------------------------- the plugin `share` runs the suite's files under

if SHARE:
    import pytest

    _now = {"test": ""}

    def _shared(key: str, tests) -> None:
        with open(os.environ["WHOLE_LINES_OUT"] + "/shared", "a", encoding="utf-8") as told:
            for test in tests:
                told.write(json.dumps([key, test]) + "\n")

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_setup(item):
        _now["test"] = item.nodeid

    def pytest_collection_modifyitems(session, config, items):
        from support.world import World
        build_of = World.from_template

        def from_template(self, name, key, build):
            _shared(f"shared:template:{key}", [_now["test"]])
            if SHARE == "list":
                pytest.skip("the template's key is known")

            def switched(world, at):
                import whole_lines
                whole_lines.switch(f"shared:template:{key}")
                try:
                    return build(world, at)
                finally:
                    whole_lines.switch(_now["test"])
            return build_of(self, name, key, switched)

        World.from_template = from_template
        if SHARE == "modules":
            for item in items:
                for definitions in item._fixtureinfo.name2fixturedefs.values():
                    for found in definitions:
                        if found.scope != "function" and found.baseid not in ("", "tests"):
                            _shared(f"shared:fixture:{found.baseid}::{found.argname}", [item.nodeid])

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_fixture_setup(fixturedef, request):
        if SHARE != "modules" or fixturedef.scope == "function" or fixturedef.baseid in ("", "tests"):
            yield
            return
        import whole_lines
        whole_lines.switch(f"shared:fixture:{fixturedef.baseid}::{fixturedef.argname}")
        yield
        whole_lines.switch(_now["test"])


def template_files(tree: Path) -> list[str]:
    """The test files that reach a `from_template` call, by their own text or through a module of tests/support."""
    support = {path.stem: path.read_text("utf-8") for path in (tree / "tests/support").glob("*.py")}
    using = {name for name, text in support.items() if name != "world" and ".from_template(" in text}
    while True:
        more = {name for name, text in support.items()
                if name not in using and any(re.search(rf"support(\.| import .*\b){used}\b", text) for used in using)}
        if not more:
            break
        using |= more
    found = []
    for path in sorted((tree / "tests").rglob("test_*.py")):
        text = path.read_text("utf-8")
        if ".from_template(" in text or any(re.search(rf"support(\.| import .*\b){used}\b", text) for used in using):
            found.append(str(path.relative_to(tree)))
    return found


def share(args) -> int:
    tree, hits = args.tree.resolve(), args.hits[0].resolve()
    hits.mkdir(parents=True, exist_ok=True)

    def run(mode: str, tests: list[str]) -> int:
        with tempfile.TemporaryDirectory(prefix="whole-share-", dir=args.scratch) as scratch:
            return subprocess.call(
                ["slot", sys.executable, "-m", "pytest", "-q", "-m", "not slow", "-p", "no:cacheprovider", "-p",
                 "whole_lines_plugin", "-p", "whole_map", "--tb=line", f"--basetemp={scratch}/t", *tests], cwd=tree,
                env={**os.environ, "WHOLE_SHARE": mode, "WHOLE_LINES_OUT": str(hits), "WHOLE_LINES_SRC": f"{tree}/src/tessr/",
                     "PYTHONPATH": str(Path(__file__).resolve().parent)})

    if args.part in (None, "list"):
        run("list", template_files(tree))
    if args.part in (None, "build"):
        one: dict[str, str] = {}
        for row in (hits / "shared").read_text("utf-8").splitlines():
            key, test = json.loads(row)
            if key.startswith("shared:template:") and "test_world_teardown" not in test:
                one.setdefault(key, test)
        run("build", sorted(set(one.values())))
    if args.part in (None, "modules"):
        wide = [str(path.relative_to(tree)) for path in sorted((tree / "tests").rglob("test_*.py"))
                if WIDE.search(path.read_text("utf-8"))
                and path.parent.name not in ("harness", "measure")]
        run("modules", wide + [str(path.relative_to(tree)) for path in sorted((tree / "tests/kb").glob("test_*.py"))
                               if str(path.relative_to(tree)) not in wide])
    return 0


# ------------------------------------------------------------------------------------------------------ reading the hits


def segments(folder: Path):
    """Each (test, lines) a process wrote; a line cut by a kill is dropped by the caller, which knows the files."""
    for path in folder.iterdir():
        if not path.name.isdigit():
            continue
        for part in ("\n" + path.read_text("utf-8", "replace")).split("\nT ")[1:]:
            test, _, rows = part.partition("\n")
            yield test, rows


def read(folders: list[Path], failed_first: set[str]):
    """test -> the ids of its lines, the lines, seconds, the failed tests."""
    line_ids: dict[str, int] = {}
    reached: dict[str, set[int]] = collections.defaultdict(set)
    seconds: dict[str, float] = {}
    failed: set[str] = set()
    for rank, folder in enumerate(folders):
        for test, rows in segments(folder):
            if rank and not test.startswith("shared:"):
                continue
            reached[test].update([line_ids.setdefault(row, len(line_ids)) for row in set(rows.split("\n"))])
        if rank == 0:
            for row in (folder / "times").read_text("utf-8").splitlines():
                test, took = json.loads(row)
                seconds[test] = took
            if (folder / "failed").exists():
                failed = set((folder / "failed").read_text("utf-8").splitlines())
            runs = collections.Counter(json.loads(row)[0] for row in (folder / "times").read_text("utf-8").splitlines())
            failed |= {test for test in failed_first if runs[test] == 1}  # not run again yet
        if (folder / "shared").exists():
            users = collections.defaultdict(set)
            for row in (folder / "shared").read_text("utf-8").splitlines():
                key, test = json.loads(row)
                users[key].add(test)
            for key, tests in users.items():
                for test in tests:
                    if test in seconds and key in reached:
                        reached[test] |= reached[key]
    for key in [key for key in reached if key.startswith("shared:")]:
        del reached[key]
    return line_ids, reached, seconds, failed


# ------------------------------------------------------------------------------------------------------ reading the source


class Module:
    """One file of the package: its statements, the function each line stands in, and the names it binds and reads."""

    def __init__(self, root: Path, name: str):
        self.name = name
        self.text = (root / name).read_text("utf-8")
        self.tree = ast.parse(self.text)
        self.compiled = set()
        pending = [compile(self.text, name, "exec")]
        while pending:
            code = pending.pop()
            self.compiled |= {line for _, _, line in code.co_lines() if line}
            pending += [constant for constant in code.co_consts if hasattr(constant, "co_code")]
        self.parent: dict[ast.AST, ast.AST] = {}
        for node in ast.walk(self.tree):
            for child in ast.iter_child_nodes(node):
                self.parent[child] = node
        self.functions = [node for node in ast.walk(self.tree) if isinstance(node, FUNCTIONS)]
        self.statements = [node for node in ast.walk(self.tree) if isinstance(node, ast.stmt)]

    def within(self, node: ast.AST) -> ast.AST | None:
        """The innermost function `node` is evaluated in: a default, a decorator and an annotation belong outside."""
        child = node
        while child in self.parent:
            up = self.parent[child]
            if isinstance(up, FUNCTIONS) and child in up.body:
                return up
            child = up
        return None

    def qualified(self, node: ast.AST | None) -> str:
        names = []
        while node is not None and node in self.parent:
            if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
                names.append(node.name)
            node = self.parent[node]
        return ".".join(reversed(names))


def head(node: ast.stmt) -> range:
    """The lines that a statement itself runs, less the blocks in it."""
    first = min([node.lineno, *(mark.lineno for mark in getattr(node, "decorator_list", ()))])
    if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.If, ast.While, ast.For, ast.AsyncFor, ast.With, ast.AsyncWith)):
        return range(first, max(first, node.body[0].lineno - 1) + 1)
    if isinstance(node, (ast.Try, ast.TryStar, ast.Match)):
        return range(first, first + 1)
    return range(first, node.end_lineno + 1)


def documents(node: ast.AST) -> bool:
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)


def loads(node: ast.AST) -> set[str]:
    found = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    return found | {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}


def charged(modules: list[Module], lines: dict[tuple[str, int], int]) -> dict[tuple[str, int], str]:
    """Completes `lines` (a bit set of tests for each line) and says how each completed line was."""
    how: dict[tuple[str, int], str] = {}
    body_tests: dict[ast.AST, int] = {}
    for module in modules:
        for node in module.statements:  # a statement stands before those in it: ast.walk goes level by level
            if documents(node):
                continue
            rows = head(node)
            whole = 0
            for row in rows:
                whole |= lines.get((module.name, row), 0)
            if not whole and not any(row in module.compiled for row in rows):
                up = module.parent.get(node)
                while up is not None and not isinstance(up, ast.stmt):
                    up = module.parent.get(up)
                if up is not None:
                    whole = lines.get((module.name, up.lineno), 0)
            for row in rows:
                if whole and not lines.get((module.name, row)):
                    lines[module.name, row] = whole
                    how[module.name, row] = "statement"
        for function in module.functions:
            found = 0
            for row in range(function.body[0].lineno, function.end_lineno + 1):
                found |= lines.get((module.name, row), 0)
            body_tests[function] = found
    # who names what: the functions, and the statements outside them, which pass on what names them
    naming: dict[str, set] = collections.defaultdict(set)
    outside = []
    for module in modules:
        for function in module.functions:
            for name in loads(function):
                naming[name].add(function)
        for node in module.statements:
            if module.within(node) is None and not documents(node) and not isinstance(node, (ast.Import, ast.ImportFrom)):
                outside.append((module, node))
    binds: dict[ast.AST, set[str]] = {}
    for module, node in outside:
        if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
            names = {node.name}
        else:
            names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        binds[node] = names
    tests_of: dict[ast.AST, int] = {}
    for module, node in outside:
        found = 0
        if isinstance(node, FUNCTIONS):
            found = body_tests[node]
        elif isinstance(node, ast.ClassDef):
            for function in module.functions:
                if module.parent[function] is node:
                    found |= body_tests[function]
        for name in binds[node]:
            for function in naming.get(name, ()):
                found |= body_tests[function]
        tests_of[node] = found
    users = collections.defaultdict(list)
    for module, node in outside:
        if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
            read = set().union(*map(loads, [*node.decorator_list, *getattr(node, "bases", ()),
                                            *([node.args] if isinstance(node, FUNCTIONS) else ())]), set())
        else:
            read = loads(node) - binds[node]
        for name in read:
            users[name].append(node)
        up = module.parent.get(node)
        if isinstance(up, ast.ClassDef):  # a class body's statement is used with its class
            for name in binds[node]:
                users[name].append(up)
            if not isinstance(node, FUNCTIONS):
                tests_of[node] |= tests_of.get(up, 0)
    for _ in range(4):
        moved = False
        for module, node in outside:
            found = tests_of[node]
            for name in binds[node]:
                for user in users.get(name, ()):
                    found |= tests_of[user]
            if found != tests_of[node]:
                tests_of[node], moved = found, True
        if not moved:
            break
    for module, node in outside:
        for row in head(node):
            if tests_of[node]:
                lines[module.name, row], how[module.name, row] = tests_of[node], "named"
            elif lines.get((module.name, row)):
                how[module.name, row] = "import"
    return how


def build(args) -> int:
    root = args.tree.resolve() / "src/tessr"
    first = set(args.failed_first.read_text("utf-8").splitlines()) if args.failed_first else set()
    line_ids, reached, seconds, failed = read([folder.resolve() for folder in args.hits], first)
    left = [test for test in args.left.read_text("utf-8").splitlines() if test not in seconds or test in failed & first] \
        if args.left else []
    longest = collections.defaultdict(float)
    for test, took in seconds.items():
        longest[test.partition("::")[0]] = max(longest[test.partition("::")[0]], took)
    for test in seconds:  # alone, a test pays for its module's fixture, which the run charged to the first one
        path = test.partition("::")[0]
        text = wide.setdefault(path, bool(WIDE.search((args.tree / path).read_text("utf-8"))))
        seconds[test] = longest[path] if text else seconds[test]
    names = sorted(str(path.relative_to(root)) for path in root.rglob("*.py"))
    modules = [Module(root, name) for name in names if name not in LEFT_OUT]
    known = {module.name for module in modules}
    order = sorted(seconds)
    number = {test: at for at, test in enumerate(order)}
    places: list[tuple[str, int] | None] = [None] * len(line_ids)
    for row, at in line_ids.items():
        name, _, line = row.rpartition(":")
        if name in known and line.isdigit():
            places[at] = name, int(line)
    bits = [bytearray(len(order) // 8 + 1) for _ in places]
    ailing, elsewhere = set(), set()
    for test, found in reached.items():
        if test in failed:
            ailing |= found
        elif test not in number:
            elsewhere |= found
        else:
            at, bit = number[test] >> 3, 1 << (number[test] & 7)
            for line in found:
                bits[line][at] |= bit
    lines = {place: int.from_bytes(bits[at], "little") for at, place in enumerate(places) if place}
    raw = {place for place, tests in lines.items() if tests}
    also = [{places[at] for at in found if places[at]} for found in (ailing, elsewhere)]
    how = charged(modules, lines)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fresh = args.out.with_suffix(".new")
    fresh.unlink(missing_ok=True)
    base = sqlite3.connect(fresh)
    base.executescript("create table tests(id integer primary key, node text, seconds real, failed integer);"
                       "create table lines(file text, line integer, how text, count integer, tests blob,"
                       " primary key(file, line));"
                       "create table unreached(file text, function text, first integer, last integer, lines text,"
                       " whole integer, why text);"
                       "create table waiting(tests integer);")
    base.execute("insert into waiting values(?)", (len(left),))
    base.executemany("insert into tests values(?,?,?,?)",
                     [(at, test, seconds[test], test in failed) for test, at in number.items()])
    base.executemany("insert into lines values(?,?,?,?,?)", [
        (name, line, how.get((name, line), "hit"), tests.bit_count(),
         zlib.compress(tests.to_bytes(len(order) // 8 + 1, "little"), 1))
        for (name, line), tests in lines.items() if tests])
    told, counted, total = [], collections.Counter(), collections.Counter()
    for module in modules:
        missed = collections.defaultdict(list)
        for node in module.statements:
            if documents(node) or isinstance(node, (ast.Global, ast.Nonlocal, ast.Pass)):
                continue
            total[module.name] += 1
            if not any(lines.get((module.name, row)) for row in head(node)):
                missed[module.within(node) or module.tree].append(node)
        for function, nodes in missed.items():
            rows = sorted({row for node in nodes for row in head(node) if row in module.compiled} or
                          {node.lineno for node in nodes})
            inside = [node for node in module.statements if module.within(node) is function and not documents(node)]
            why = next((word for word, found in zip(("failing", "outside"), also)
                        if any((module.name, row) in found for row in rows)), "")
            whole = function is not module.tree and len(inside) == len([n for n in nodes if n in inside])
            told.append((module.name, module.qualified(function) if function is not module.tree else "<module>", rows[0],
                         rows[-1], json.dumps(rows), whole, why))
            counted[module.name] += len(nodes)
    base.executemany("insert into unreached values(?,?,?,?,?,?,?)", sorted(told))
    base.commit()
    base.close()
    os.replace(fresh, args.out)
    with open(args.out.parent / "whole_unreached.txt", "w", encoding="utf-8") as out:
        out.write(f"Statements no passing test of the parallel suite reaches: {sum(counted.values())} of "
                  f"{sum(total.values())}, in {len(told)} functions, {sum(row[5] for row in told)} of them whole.\n")
        for name, function, first, last, rows, whole, why in sorted(told):
            out.write(f"{name}:{first}\t{function}\t{'WHOLE' if whole else ''}\t{why}\t{rows}\n")
    print(f"{len(order)} tests, {len(left)} not run yet, {len(failed & set(order))} failed; {sum(seconds.values()):.0f} s of tests; "
          f"{len(raw)} lines hit, {len(lines)} charged; {sum(counted.values())} of {sum(total.values())} statements "
          f"unreached in {len(told)} functions")
    return 0


class Map:
    """The map as `whole_draw` and `whole_run` read it."""

    def __init__(self, path: Path):
        base = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = base.execute("select node, seconds, failed from tests order by id").fetchall()
        self.nodes = [row[0] for row in rows]
        self.seconds = {row[0]: row[1] for row in rows}
        self.failed = {row[0] for row in rows if row[2]}
        self.sets = {(name, line): tests for name, line, tests in base.execute("select file, line, tests from lines")}
        self.how = {(name, line): how for name, line, how in base.execute("select file, line, how from lines")}
        self.waiting = base.execute("select tests from waiting").fetchone()[0]
        base.close()

    def bits(self, name: str, line: int) -> int:
        held = self.sets.get((name, line))
        return int.from_bytes(zlib.decompress(held), "little") if held else 0

    def tests(self, bits: int) -> list[str]:
        found = []
        while bits:
            low = bits & -bits
            found.append(self.nodes[low.bit_length() - 1])
            bits ^= low
        return found


def show(args) -> int:
    name, _, line = args.place.rpartition(":")
    kept = Map(args.map)
    tests = kept.tests(kept.bits(name, int(line)))
    print(f"{args.place}: {len(tests)} tests ({kept.how.get((name, int(line)), 'unreached')})")
    for test in sorted(tests, key=kept.seconds.get)[:40]:
        print(f"{kept.seconds[test]:8.2f}  {test}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    acts = parser.add_subparsers(required=True)
    for name, call in (("share", share), ("build", build)):
        act = acts.add_parser(name)
        act.set_defaults(call=call)
        act.add_argument("--tree", type=Path, required=True)
        act.add_argument("--hits", type=Path, action="append", required=True)
        if name == "build":
            act.add_argument("--out", type=Path, required=True)
            act.add_argument("--left", type=Path, help="the tests the run still has to meet, one a line")
            act.add_argument("--failed-first", type=Path, help="failures of a first part, run again in the second")
        else:
            act.add_argument("--part", choices=("list", "build", "modules"))
            act.add_argument("--scratch", default="/work/tmp", help="the parent of pytest's directories")
    act = acts.add_parser("show")
    act.set_defaults(call=show)
    act.add_argument("--map", type=Path, required=True)
    act.add_argument("place")
    args = parser.parse_args()
    return args.call(args)


if __name__ == "__main__":
    sys.exit(main())
