"""Lists the tests that may prove nothing, read from the syntax trees of the tests, one line for each finding.

usage: python3 tools/measure/suite_audit.py [--root TREE] [--kind KIND]... [--count] [--json] [--weak]

A finding is `file:line: kind: test: what`. The kinds:

    no-assertion    a path through the test reaches no assertion; a helper that asserts counts, however deep it stands
    always-true     an assertion that no run can fail: a literal, `x or True`, a thing compared with itself, a generator
                    already read
    maybe-empty     every assertion of the test stands in a loop, or in an `all()`, `not any()` or empty filter, over a
                    collection that nothing in the test shows to hold an element
    guarded         the test's only assertions stand under an `if` that has no other branch
    negative-only   every assertion says that something is absent, so an empty output passes
    mock-answer     an assertion on the value that the test gave to its own mock
    raises-broad    `pytest.raises` of Exception, BaseException or TesseraError, whose exception nothing reads
    raises-many     a `pytest.raises` block in which two or more statements call something
    swallowed       an assertion under an `except` that catches AssertionError and ends quietly
    no-parameters   a parametrization over an empty list
    sleep           a fixed wait of at least 0.2 s in a test or a helper that this process runs
    duplicate       two tests whose bodies are the same but for the names of their variables

With --weak, two more: `one-maybe-empty` (one assertion of several is over a collection that may be empty) and
`same-shape` (two tests whose bodies are the same but for names and literal values).

The reading is static: a finding is a candidate, to be proved by a planted fault (tools/mutation/plant.py).

It misses three shapes, so a test that is not listed is not thereby sound: a mock whose answer is set by
`Mock(return_value=...)`; assertions that stand only inside a `while` that never runs; an early `return` before the
only assertion.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
SCOPES = (*FUNCTIONS, ast.Lambda, ast.ClassDef)
HARNESS = "tests/support/world.py"
"""The module whose helpers build a test's world and wait for it: what they assert is that the setup worked, or that
a command's output has its form, never what a test says."""
KEEPS_SIZE = {"sorted", "list", "tuple", "set", "frozenset", "reversed", "enumerate", "dict", "iter"}
LAZY = {"map", "filter", "zip", "iter"}
WEAK = {"one-maybe-empty", "same-shape"}
SHORTEST_WAIT = 0.2


def name_of(node: ast.AST) -> str:
    """The last part of a dotted name, or of the function a call calls."""
    if isinstance(node, ast.Call):
        node = node.func
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def dotted(node: ast.AST) -> str:
    return ast.unparse(node) if isinstance(node, (ast.Name, ast.Attribute)) else ""


def own(node: ast.AST) -> Iterator[ast.AST]:
    """The nodes under one, without those of the functions and classes defined in it."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, SCOPES):
            yield child
            yield from own(child)


def names_in(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def is_raises(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and dotted(node.func) in ("pytest.raises", "raises")


def fails(stmt: ast.stmt) -> bool:
    """Whether the statement is a failure by itself: `raise AssertionError`, `pytest.fail()`."""
    if isinstance(stmt, ast.Raise) and stmt.exc is not None:
        return name_of(stmt.exc) == "AssertionError"
    return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and dotted(stmt.value.func) == "pytest.fail"


class Module:
    def __init__(self, path: Path, root: Path):
        self.path, self.name = path, path.relative_to(root).as_posix()
        self.tree = ast.parse(path.read_text("utf-8"))
        self.functions: dict[str, ast.AST] = {}
        self.methods: dict[str, list[ast.AST]] = defaultdict(list)
        self.values: dict[str, ast.expr] = {}
        self.imports: dict[str, tuple[str, str]] = {}
        for node in self.tree.body:
            if isinstance(node, FUNCTIONS):
                self.functions[node.name] = node
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                self.values[node.targets[0].id] = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
                self.values[node.target.id] = node.value
            elif isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, FUNCTIONS):
                        self.methods[item.name].append(item)
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    self.imports[alias.asname or alias.name] = (node.module, alias.name)


class Suite:
    def __init__(self, root: Path):
        self.root = root
        self.modules = {path: Module(path, root) for path in sorted((root / "tests").rglob("*.py"))}
        self.known: dict[str, Module] = {}
        for path, module in self.modules.items():
            self.known[".".join(path.relative_to(root / "tests").with_suffix("").parts)] = module
        for path in sorted((root / "src").rglob("*.py")):
            parts = path.relative_to(root / "src").with_suffix("").parts
            self.known[".".join(parts)] = Module(path, root)
        self.support_methods: dict[str, list[tuple[Module, ast.AST]]] = defaultdict(list)
        for name, module in self.known.items():
            if name.startswith("support."):
                for method, nodes in module.methods.items():
                    self.support_methods[method] += [(module, node) for node in nodes]
        self.asserting: dict[int, bool] = {}

    def value(self, module: Module, name: str) -> tuple[Module, ast.expr] | None:
        """The expression a module-level name is bound to, through one import."""
        if name in module.values:
            return module, module.values[name]
        source, original = module.imports.get(name, ("", ""))
        found = self.known.get(source)
        return (found, found.values[original]) if found and original in found.values else None

    def called(self, module: Module, call: ast.Call, local: dict[str, ast.AST]) -> list[tuple[Module, ast.AST]]:
        """The functions of the tests that a call may run: one by its name, several for a method."""
        if isinstance(call.func, ast.Name):
            name = call.func.id
            if name in local:
                return [(module, local[name])]
            if name in module.functions:
                return [(module, module.functions[name])]
            source, original = module.imports.get(name, ("", ""))
            found = self.known.get(source)
            if found and found.name.startswith("tests/") and original in found.functions:
                return [(found, found.functions[original])]
        elif isinstance(call.func, ast.Attribute):
            method = call.func.attr
            base = module.imports.get(name_of(call.func.value), ("", ""))
            found = self.known.get(f"{base[0]}.{base[1]}")
            if found and found.name.startswith("tests/") and method in found.functions:
                return [(found, found.functions[method])]
            return [(module, node) for node in module.methods.get(method, [])] or self.support_methods.get(method, [])
        return []

    def helper_asserts(self, module: Module, node: ast.AST) -> bool:
        key = id(node)
        if key not in self.asserting:
            self.asserting[key] = False
            self.asserting[key] = Reader(self, module, node).asserts(node.body)
        return self.asserting[key]


class Reader:
    """What one function of the tests asserts."""

    def __init__(self, suite: Suite, module: Module, node: ast.AST):
        self.suite, self.module, self.node = suite, module, node
        self.local = {n.name: n for n in ast.walk(node) if isinstance(n, FUNCTIONS) and n is not node}
        self.bound: dict[str, list[ast.expr]] = defaultdict(list)
        self.parameters = {a.arg for a in [*node.args.args, *node.args.kwonlyargs, *node.args.posonlyargs]}
        for n in own(node):
            if isinstance(n, ast.Assign):
                for target in n.targets:
                    if isinstance(target, ast.Name):
                        self.bound[target.id].append(n.value)
                    elif isinstance(target, (ast.Tuple, ast.List)):
                        for part in names_in(target):
                            self.bound[part].append(n)
            elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and isinstance(n.target, ast.Name) and n.value:
                self.bound[n.target.id].append(n.value)

    # Whether every path asserts.

    def asserts(self, body: list[ast.stmt]) -> bool:
        for stmt in body:
            if self.stmt_asserts(stmt):
                return True
            if isinstance(stmt, (ast.Return, ast.Continue, ast.Break)):
                return False
        return False

    def stmt_asserts(self, stmt: ast.stmt) -> bool:
        if isinstance(stmt, ast.Assert) or fails(stmt):
            return True
        if isinstance(stmt, ast.Raise):
            return True
        if isinstance(stmt, ast.If):
            if any(fails(inner) for inner in stmt.body):
                return True
            return self.expr_asserts(stmt.test) or (self.asserts(stmt.body) and self.asserts(stmt.orelse))
        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            return self.expr_asserts(stmt.iter) or self.asserts(stmt.body) or self.asserts(stmt.orelse)
        if isinstance(stmt, ast.While):
            return self.expr_asserts(stmt.test) or self.asserts(stmt.body) or self.asserts(stmt.orelse)
        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            return any(is_raises(item.context_expr) or self.expr_asserts(item.context_expr)
                       for item in stmt.items) or self.asserts(stmt.body)
        if isinstance(stmt, ast.Try):
            quiet = [h for h in stmt.handlers if not self.asserts(h.body)]
            return self.asserts(stmt.finalbody) or self.asserts(stmt.orelse) or (
                self.asserts(stmt.body) and not any(catches_assertion(h) for h in quiet))
        if isinstance(stmt, ast.Match):
            return bool(stmt.cases) and all(self.asserts(case.body) for case in stmt.cases)
        if isinstance(stmt, (*FUNCTIONS, ast.ClassDef)):
            return False
        return any(self.expr_asserts(child) for child in ast.iter_child_nodes(stmt) if isinstance(child, ast.expr))

    def expr_asserts(self, expr: ast.expr) -> bool:
        for node in [expr, *own(expr)]:
            if not isinstance(node, ast.Call):
                continue
            if is_raises(node) or name_of(node).startswith("assert_"):
                return True
            if dotted(node.func) in ("pytest.skip", "pytest.exit"):
                return True
            found = self.suite.called(self.module, node, self.local)
            if found and all(module.name != HARNESS and self.suite.helper_asserts(module, helper)
                             for module, helper in found):
                return True
        return False

    # Whether a collection holds an element.

    def filled(self, expr: ast.AST | None, depth: int = 0, module: Module | None = None) -> bool:
        """Whether the expression surely holds an element, as far as a reading can tell."""
        module = module or self.module
        if expr is None or depth > 8:
            return False
        if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
            return any(not isinstance(e, ast.Starred) or self.filled(e.value, depth + 1, module) for e in expr.elts)
        if isinstance(expr, ast.Dict):
            return bool(expr.keys)
        if isinstance(expr, ast.Constant):
            return bool(expr.value)
        if isinstance(expr, ast.JoinedStr):
            return any(isinstance(v, ast.Constant) and v.value for v in expr.values)
        if isinstance(expr, ast.BinOp):
            if isinstance(expr.op, (ast.Add, ast.BitOr)):
                return self.filled(expr.left, depth + 1, module) or self.filled(expr.right, depth + 1, module)
            return isinstance(expr.op, ast.Mult) and (
                self.filled(expr.left, depth + 1, module) or self.filled(expr.right, depth + 1, module))
        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            return all(not g.ifs and self.filled(g.iter, depth + 1, module) for g in expr.generators)
        if isinstance(expr, ast.IfExp):
            return self.filled(expr.body, depth + 1, module) and self.filled(expr.orelse, depth + 1, module)
        if isinstance(expr, ast.Call):
            name = name_of(expr)
            if name == "range":
                numbers = [a.value if isinstance(a, ast.Constant) else None for a in expr.args]
                if None in numbers:
                    return True
                return len(range(*numbers)) > 0
            if name in KEEPS_SIZE and expr.args:
                return self.filled(expr.args[0], depth + 1, module)
            if name in ("zip", "product"):
                return all(self.filled(a, depth + 1, module) for a in expr.args)
            if name in ("map", "chain"):
                return any(self.filled(a, depth + 1, module) for a in expr.args[1 if name == "map" else 0:])
            if name in ("items", "values", "keys", "copy") and isinstance(expr.func, ast.Attribute):
                return self.filled(expr.func.value, depth + 1, module)
            if name in ("split", "splitlines", "encode") and isinstance(expr.func, ast.Attribute):
                return name == "split" or self.filled(expr.func.value, depth + 1, module)
            return name in ("permutations", "combinations")
        if isinstance(expr, ast.Name):
            if module is self.module and expr.id in self.bound:
                return all(isinstance(v, ast.expr) and self.filled(v, depth + 1) for v in self.bound[expr.id])
            if module is self.module and expr.id in self.parameters:
                return True
            found = self.suite.value(module, expr.id)
            return bool(found) and self.filled(found[1], depth + 1, found[0])
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            source, original = module.imports.get(expr.value.id, ("", ""))
            found = self.suite.known.get(f"{source}.{original}" if source else expr.value.id)
            return bool(found) and expr.attr in found.values and self.filled(found.values[expr.attr], depth + 1, found)
        return False

    def shown(self) -> set[str]:
        """The names that an assertion of the test reads outside a loop over them: `assert rows`, `len(rows) == 3`."""
        out: set[str] = set()
        for node in own(self.node):
            if isinstance(node, ast.Assert) and self.vacuous(node.test) is None and not absence(node.test):
                out |= {ast.unparse(n) for n in ast.walk(node.test) if isinstance(n, (ast.Name, ast.Attribute, ast.Subscript, ast.Call))}
        return out

    def vacuous(self, test: ast.expr) -> ast.expr | None:
        """The collection an assertion says nothing about when it is empty."""
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            inner = test.operand
            if isinstance(inner, ast.Call) and name_of(inner) == "any" and inner.args:
                return self.source(inner.args[0])
            if isinstance(inner, (ast.ListComp, ast.SetComp, ast.DictComp)):
                return self.source(inner)
        if isinstance(test, ast.Call) and dotted(test.func) == "all" and test.args:
            return self.source(test.args[0])
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
            left, right = test.left, test.comparators[0]
            if isinstance(left, (ast.ListComp, ast.SetComp, ast.DictComp)) and isinstance(
                    right, (ast.List, ast.Dict, ast.Tuple)) and not (getattr(right, "elts", None) or getattr(right, "keys", None)):
                return self.source(left)
        return None

    @staticmethod
    def source(expr: ast.expr) -> ast.expr:
        return expr.generators[0].iter if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)) else expr

    def proven(self, expr: ast.expr, shown: set[str]) -> bool:
        """Whether the test shows, by a literal or by another assertion, that the collection holds something."""
        if self.filled(expr) or ast.unparse(expr) in shown:
            return True
        seen: set[str] = set()
        todo = names_in(expr)
        while todo:
            name = todo.pop()
            if name in shown:
                return True
            if name not in seen:
                seen.add(name)
                for value in self.bound.get(name, []):
                    if isinstance(value, ast.expr) and not isinstance(value, ast.Call):
                        todo |= names_in(value)
        return False


def catches_assertion(handler: ast.ExceptHandler) -> bool:
    kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(kind is None or name_of(kind) in ("Exception", "BaseException", "AssertionError") for kind in kinds)


def absence(test: ast.expr) -> bool:
    """Whether an assertion passes on an empty text or an empty list."""
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
        return all(absence(value) for value in test.values)
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        inner = test.operand
        return isinstance(inner, ast.Compare) and all(isinstance(op, ast.In) for op in inner.ops) or (
            isinstance(inner, ast.Call) and name_of(inner) in ("startswith", "endswith", "search", "match", "findall", "any"))
    return isinstance(test, ast.Compare) and all(isinstance(op, ast.NotIn) for op in test.ops)


def always_true(test: ast.expr) -> str:
    if isinstance(test, ast.Tuple) and test.elts:
        return "a tuple that is never empty"
    if isinstance(test, (ast.Constant, ast.JoinedStr)) and (isinstance(test, ast.JoinedStr) or test.value):
        return "a literal"
    if isinstance(test, (ast.List, ast.Set, ast.Dict)) and (getattr(test, "elts", None) or getattr(test, "keys", None)):
        return "a literal that is never empty"
    if isinstance(test, (ast.Lambda, ast.GeneratorExp)):
        return "an object that is always true"
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        return next((f"one side is {why}" for value in test.values if (why := always_true(value))), "")
    if isinstance(test, ast.BoolOp):
        return ""
    if isinstance(test, ast.Compare) and len(test.ops) == 1:
        left, op, right = test.left, test.ops[0], test.comparators[0]
        same = ast.dump(left) == ast.dump(right) and not any(isinstance(n, ast.Call) for n in ast.walk(left))
        if same and isinstance(op, (ast.Eq, ast.Is, ast.LtE, ast.GtE)):
            return "a thing compared with itself"
        if isinstance(left, ast.Call) and name_of(left) == "len" and isinstance(right, ast.Constant) and (
                (isinstance(op, ast.GtE) and right.value == 0) or (isinstance(op, ast.Gt) and right.value == -1)):
            return "a length is never below zero"
    return ""


def calls_in(stmt: ast.stmt) -> bool:
    return any(isinstance(n, ast.Call) for n in [stmt, *own(stmt)])


class Renamed(ast.NodeTransformer):
    """A body with its variables numbered in their order of appearance, and its literals blanked when asked."""

    def __init__(self, names: set[str], blank: bool):
        self.names, self.blank, self.numbers = names, blank, {}

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id in self.names:
            node.id = f"v{self.numbers.setdefault(node.id, len(self.numbers))}"
        return node

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        return ast.Constant(type(node.value).__name__) if self.blank else node


def shape(test: ast.AST, blank: bool) -> str:
    """What a test does, whatever its variables are called; its name, its docstring and its marks are left out."""
    body = test.body[1:] if ast.get_docstring(test) else test.body
    copy = ast.parse("\n".join(ast.unparse(stmt) for stmt in body))
    names = {n.id for n in ast.walk(copy) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    marks = sorted(ast.unparse(d) for d in test.decorator_list if "parametrize" in ast.unparse(d))
    fixed = ast.dump(ast.Module([Renamed(names, blank).visit(stmt) for stmt in copy.body], []))
    return repr(([a.arg for a in test.args.args], [] if blank else marks, fixed))


def tests_of(module: Module) -> Iterator[ast.AST]:
    for node in module.tree.body:
        if isinstance(node, FUNCTIONS) and node.name.startswith("test_"):
            yield node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            yield from (item for item in node.body if isinstance(item, FUNCTIONS) and item.name.startswith("test_"))


def read_test(suite: Suite, module: Module, test: ast.AST) -> Iterator[tuple[int, str, str]]:
    reader = Reader(suite, module, test)
    if not reader.asserts(test.body):
        nodes = [n for n in own(test) if isinstance(n, ast.Assert)]
        under = [n for n in own(test) if isinstance(n, ast.If) and any(isinstance(i, ast.Assert) for i in own(n))]
        if under and nodes:
            yield under[0].lineno, "guarded", f"the assertions stand under `if {ast.unparse(under[0].test)}`"
        else:
            yield test.lineno, "no-assertion", "a path reaches no assertion"
    yield from empties(reader, test)
    asserted = [n for n in own(test) if isinstance(n, ast.Assert)]
    for node in asserted:
        if why := always_true(node.test):
            yield node.lineno, "always-true", why
    yield from consumed(reader, test)
    calls = any(is_raises(n) or (isinstance(n, ast.Call) and reader.expr_asserts(n)) for n in own(test))
    if asserted and not calls and all(absence(node.test) for node in asserted):
        yield asserted[0].lineno, "negative-only", ast.unparse(asserted[0].test)[:100]
    yield from raising(test)
    yield from mocks(test, asserted)
    for node in own(test):
        if isinstance(node, ast.Try) and any(isinstance(i, ast.Assert) for s in node.body for i in [s, *own(s)]):
            for handler in node.handlers:
                if catches_assertion(handler) and not any(isinstance(i, (ast.Raise, ast.Assert)) for i in own(handler)):
                    yield handler.lineno, "swallowed", "an assertion of the block above ends here"


def empties(reader: Reader, test: ast.AST) -> Iterator[tuple[int, str, str]]:
    """The assertions that say nothing when a collection is empty: one finding for the test when all of them do."""
    shown, solid, hollow = reader.shown(), False, []

    def walk(body: list[ast.stmt], over: ast.expr | None) -> None:
        nonlocal solid
        for stmt in body:
            if isinstance(stmt, ast.Assert):
                collection = over or reader.vacuous(stmt.test)
                if collection is not None and not reader.proven(collection, shown):
                    hollow.append((stmt.lineno, ast.unparse(collection)[:100]))
                else:
                    solid = True
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                bare = over or (None if reader.proven(stmt.iter, shown) else stmt.iter)
                walk(stmt.body, bare)
            elif isinstance(stmt, SCOPES):
                continue
            else:
                if over is None and not isinstance(stmt, (ast.If, ast.With, ast.Try, ast.While)) \
                        and reader.stmt_asserts(stmt):
                    solid = True
                if isinstance(stmt, ast.With) and any(is_raises(i.context_expr) or reader.expr_asserts(i.context_expr)
                                                      for i in stmt.items):
                    solid = solid or over is None
                for field in ("body", "orelse", "finalbody"):
                    walk(getattr(stmt, field, []) or [], over)

    walk(test.body, None)
    for line, what in hollow[:1] if not solid else hollow:
        yield line, "one-maybe-empty" if solid else "maybe-empty", f"nothing shows that `{what}` holds an element"


def consumed(reader: Reader, test: ast.AST) -> Iterator[tuple[int, str, str]]:
    """The reads of a generator after its first full read."""
    for name, values in reader.bound.items():
        if len(values) == 1 and (isinstance(values[0], ast.GeneratorExp) or (
                isinstance(values[0], ast.Call) and isinstance(values[0].func, ast.Name) and values[0].func.id in LAZY)):
            loads = sorted((n for n in own(test) if isinstance(n, ast.Name) and n.id == name
                            and isinstance(n.ctx, ast.Load)), key=lambda n: (n.lineno, n.col_offset))
            nexts = {id(n.args[0]) for n in own(test) if isinstance(n, ast.Call) and name_of(n) == "next" and n.args}
            if len(loads) > 1 and not any(id(n) in nexts for n in loads):
                yield loads[1].lineno, "always-true", f"the generator `{name}` was already read"


def raising(test: ast.AST) -> Iterator[tuple[int, str, str]]:
    for node in own(test):
        if not isinstance(node, (ast.With, ast.AsyncWith)):
            continue
        for item in node.items:
            call = item.context_expr
            if not is_raises(call):
                continue
            kinds = call.args[0].elts if call.args and isinstance(call.args[0], ast.Tuple) else call.args[:1]
            kind = next((name_of(k) for k in kinds if name_of(k) in ("Exception", "BaseException", "TesseraError")), "")
            kept = item.optional_vars.id if isinstance(item.optional_vars, ast.Name) else ""
            read = kept and any(isinstance(n, ast.Name) and n.id == kept and isinstance(n.ctx, ast.Load) for n in own(test))
            if kind and not read and not any(k.arg in ("match", "check") for k in call.keywords):
                yield node.lineno, "raises-broad", f"any {kind} passes"
            several = [stmt for stmt in node.body if calls_in(stmt)]
            if len(several) > 1 and not read:
                yield node.lineno, "raises-many", f"{len(several)} statements of the block may raise"


def mocks(test: ast.AST, asserted: list[ast.Assert]) -> Iterator[tuple[int, str, str]]:
    """A name bound to a mock whose `return_value` the test sets and then reads by calling the mock itself."""
    given = {dotted(t.value) for n in own(test) if isinstance(n, ast.Assign) for t in n.targets
             if isinstance(t, ast.Attribute) and t.attr == "return_value"}
    for node in own(test):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Lambda) and isinstance(node.targets[0], ast.Name):
            given.add(node.targets[0].id)
    for node in asserted:
        for part in [node.test, *own(node.test)]:
            if isinstance(part, ast.Call) and dotted(part.func) in given:
                yield node.lineno, "mock-answer", f"`{dotted(part.func)}` answers what the test gave it"


def parameters(module: Module, suite: Suite) -> Iterator[tuple[int, str, str, str]]:
    for test in tests_of(module):
        for mark in test.decorator_list:
            if isinstance(mark, ast.Call) and dotted(mark.func).endswith("mark.parametrize") and len(mark.args) > 1:
                values = mark.args[1]
                if isinstance(values, ast.Name) and (found := suite.value(module, values.id)):
                    values = found[1]
                if isinstance(values, (ast.List, ast.Tuple)) and not values.elts:
                    yield mark.lineno, "no-parameters", test.name, "the list is empty"


def sleeps(module: Module, suite: Suite) -> Iterator[tuple[int, str, str, str]]:
    """The fixed waits in the tests' own code; a text given to a child process is not read here."""
    def walk(node: ast.AST, inside: str, looped: bool) -> Iterator[tuple[int, str, str, str]]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, FUNCTIONS):
                yield from walk(child, child.name, False)
                continue
            if isinstance(child, ast.Call) and dotted(child.func) in ("time.sleep", "sleep") and child.args:
                value = child.args[0]
                if isinstance(value, ast.Name) and (found := suite.value(module, value.id)):
                    value = found[1]
                seconds = value.value if isinstance(value, ast.Constant) else None
                if not looped and (seconds is None or seconds >= SHORTEST_WAIT):
                    yield child.lineno, "sleep", inside, f"waits {ast.unparse(child.args[0])} s"
            yield from walk(child, inside, looped or isinstance(child, ast.While))
    yield from walk(module.tree, "", False)


def twins(suite: Suite, blank: bool) -> Iterator[tuple[str, int, str, str, str]]:
    groups: dict[str, list[tuple[Module, ast.AST]]] = defaultdict(list)
    for module in suite.modules.values():
        for test in tests_of(module):
            groups[shape(test, blank)].append((module, test))
    for group in groups.values():
        first = group[0]
        for module, test in group[1:]:
            helpers = names_in(test) & (set(module.functions) | set(module.values))
            if module is not first[0] and any(
                    ast.dump(module.functions.get(h) or module.values.get(h)) !=
                    ast.dump(first[0].functions.get(h) or first[0].values.get(h) or ast.Pass()) for h in helpers):
                continue
            yield (module.name, test.lineno, "same-shape" if blank else "duplicate", test.name,
                   f"as {first[0].name}:{first[1].lineno} {first[1].name}")


def findings(root: Path, weak: bool = False) -> list[tuple[str, int, str, str, str]]:
    suite = Suite(root)
    out: list[tuple[str, int, str, str, str]] = []
    for module in suite.modules.values():
        for test in tests_of(module):
            out += [(module.name, line, kind, test.name, what) for line, kind, what in read_test(suite, module, test)]
        out += [(module.name, *found) for found in (*parameters(module, suite), *sleeps(module, suite))]
    out += twins(suite, False)
    if weak:
        exact = {(name, line) for name, line, kind, *_ in out if kind == "duplicate"}
        out += [found for found in twins(suite, True) if found[:2] not in exact]
    return sorted(found for found in out if weak or found[2] not in WEAK)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--kind", action="append", default=[])
    parser.add_argument("--count", action="store_true", help="print how many of each kind, and no line")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--weak", action="store_true", help="add the two kinds that hold more false alarms")
    args = parser.parse_args()
    found = [f for f in findings(args.root.resolve(), args.weak or bool(WEAK & set(args.kind)))
             if not args.kind or f[2] in args.kind]
    if args.count:
        for kind, count in Counter(f[2] for f in found).most_common():
            print(f"{count:5} {kind}")
    elif args.json:
        print(json.dumps([dict(zip(("file", "line", "kind", "test", "what"), f)) for f in found], indent=1))
    else:
        for name, line, kind, test, what in found:
            print(f"{name}:{line}: {kind}: {test}: {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
