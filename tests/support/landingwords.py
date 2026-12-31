"""The command each text of the package names after a landing in words, `land … (merge or pull request)`, read from its
source: every string is read from its start to its end, each value it formats read in its place.

A value is followed through the names it is bound to, both sides of a choice, a concatenation, a join, and what each
function of the package returns. A parameter is what every call gives it; in a function that writes a landing, and in
each that is called after one, it is what the call being read gives it. The remote is there: a choice the remote decides
has one side, the words of Local mode land nothing, and of a choice between a fetch and nothing, the fetch is read. What
comes `once adopted: ` follows the adoption, which names its own fetch. A choice on a field, `x.field`, holds in the
functions its side hands `x` to. A value nothing gives is read as words that name
neither a landing nor a command."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from support.paste import judge

TOLD = re.compile(r"(?P<landing>\bland .*?\((?:merge or pull request)\)|\(merge or pull request\))|"
                  r"(?P<local>\(merge or cherry-pick\)|once adopted: )|(?:^|(?<=: )|(?<=&& ))(?P<command>(?:git|tessr) [a-z][a-z-]*(?: [a-z][a-z-]*)?)")
FETCH = "git fetch "
LANDS = "(merge or pull request)"
STRINGS = (ast.JoinedStr, ast.BinOp, ast.Call)
Function = ast.FunctionDef | ast.AsyncFunctionDef
Chosen = frozenset[tuple[str, str, bool]]
"""Each `(x, field, whether it holds)` that a choice on `x.field` decided."""


@dataclass(frozen=True)
class Given:
    """What one call gives a function: each argument by the parameter it fills, with the module and the call it is
    written in."""
    function: int
    values: tuple[tuple[str, int], ...]
    where: Path
    caller: Given | None


class Landings:
    """The commands named after a landing in the package under `source`: `after`, each `(where the landing is written,
    the command, the string that writes it with `{}` for each value it formats)`."""

    def __init__(self, source: Path):
        self.package = judge()._Package(source)
        self.nodes: dict[int, ast.AST] = {}
        self.functions: dict[int, Function] = {}
        self.named: dict[str, list[tuple[Path, Function]]] = {}
        self.calls: dict[str, list[tuple[Path, ast.Call]]] = {}
        self.after: set[tuple[str, str, str]] = set()
        self.lines: dict[int, str] = {}
        self.read: dict[tuple, set[str | None]] = {}
        self.chosen: Chosen = frozenset()
        """The fields a choice above what is being read decided."""
        self.entered: list[int] = []
        """The functions being read, one called within the other."""
        beneath: dict[int, Chosen] = {}
        within: set[int] = set()
        whole: list[tuple[Path, ast.AST]] = []
        for path, tree in self.package.modules.items():
            for node in ast.walk(tree):
                if isinstance(node, ast.JoinedStr):
                    self.lines.update({id(part): judge().literal(node) or "" for part in node.values})
                if isinstance(node, ast.IfExp):
                    for side, holds in ((node.body, True), (node.orelse, False)):
                        for part in ast.walk(side):
                            beneath[id(part)] = beneath.get(id(part), frozenset()) | fields(node.test, holds)
                if isinstance(node, Function):
                    self.functions[id(node)] = node
                    self.named.setdefault(node.name, []).append((path, node))
                elif isinstance(node, ast.Call):
                    self.calls.setdefault(called(node), []).append((path, node))
                if isinstance(node, STRINGS):
                    if id(node) not in within:
                        whole.append((path, node))
                    if not isinstance(node, ast.Call):
                        within.update(id(part) for part in ast.walk(node) if part is not node)
        self.writers = {id(node) for node in self.functions.values()
                        if any(isinstance(part, ast.Constant) and isinstance(part.value, str) and LANDS in part.value
                               for value, _ in returned(node) for part in ast.walk(value))
                        or any(isinstance(part, ast.Assign) and LANDS in ast.unparse(part) for part in ast.walk(node))}
        def of_a_writer(node: ast.AST) -> bool:
            return self.package.scope.get(id(node)) in self.writers

        for path, node in sorted(whole, key=lambda item: of_a_writer(item[1])):
            if not (of_a_writer(node) and any(key[0] == id(node) for key in self.read)):
                self.chosen = beneath.get(id(node), frozenset())
                self.through(path, node, None, None, ())  # a writer's text is read from its calls, else alone

    def through(self, path: Path, node: ast.AST, landed: str | None, given: Given | None,
                above: tuple) -> set[str | None]:
        """Where the landing not yet followed by a command is written, None for none, once `node` is read after
        `landed`: one for each way the source reads it."""
        key = (id(node), landed, given, self.chosen)
        if key in self.read:
            return self.read[key]
        if key in above or len(above) > 60:
            return {landed}
        self.read[key] = found = self._through(path, node, landed, given, (*above, key))
        return found

    def _through(self, path: Path, node: ast.AST, landed: str | None, given: Given | None,
                 above: tuple) -> set[str | None]:
        if isinstance(node, ast.Constant):
            return {self._words(path, node, landed) if isinstance(node.value, str) else landed}
        if isinstance(node, ast.JoinedStr):
            return self._in_turn(path, [part.value if isinstance(part, ast.FormattedValue) else part
                                        for part in node.values], landed, given, above)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self._in_turn(path, [node.left, node.right], landed, given, above)
        if isinstance(node, ast.IfExp):
            return set().union(*(self._beneath(self.chosen | fields(node.test, side is node.body), path, side, landed,
                                               given, above) for side in self._sides(node, given)))
        if isinstance(node, ast.BoolOp):
            return self._any([(path, value, given) for value in node.values], landed, above)
        if isinstance(node, (ast.List, ast.Tuple)):
            return self._in_turn(path, node.elts, landed, given, above)
        if isinstance(node, ast.Name):
            return self._any(self._bound(path, node, given), landed, above)
        if isinstance(node, ast.Call):
            return self._called(path, node, landed, given, above)
        return {landed}

    def _called(self, path: Path, node: ast.Call, landed: str | None, given: Given | None,
                above: tuple) -> set[str | None]:
        name = called(node)
        if name == "join" and node.args:
            joined = node.args[0]
            if isinstance(joined, (ast.GeneratorExp, ast.ListComp)):
                joined = joined.generators[0].iter
            return self.through(path, joined, landed, given, above)
        found: set[str | None] = set()
        for where, function in self.named.get(name, []):
            if id(function) in self.entered:
                continue  # a call is followed by its name alone, so it can go round; a function being read adds no text of its own
            inside = self._given(path, node, function, given) if landed is not None or id(function) in self.writers \
                else None
            chosen, handed = self.chosen, frozenset(
                (taken, field, holds) for taken, value in filled(node, function).items() if isinstance(value, ast.Name)
                for given_name, field, holds in self.chosen if given_name == value.id)
            self.entered.append(id(function))
            for value, guards in returned(function):
                self.chosen = handed
                read = all(self._holds(test, inside) is not (not side) for test, side in guards)
                self.chosen = chosen
                if read:
                    found |= self._beneath(handed, where, value, landed, inside, above)
            self.entered.pop()
        return found or {landed}

    def _beneath(self, chosen: Chosen, path: Path, node: ast.AST, landed: str | None, given: Given | None,
                 above: tuple) -> set[str | None]:
        """`through`, the fields `chosen` decided."""
        before, self.chosen = self.chosen, chosen
        try:
            return self.through(path, node, landed, given, above)
        finally:
            self.chosen = before

    def _given(self, path: Path, call: ast.Call, function: Function, caller: Given | None) -> Given:
        values = filled(call, function)
        self.nodes.update({id(value): value for value in values.values()})
        return Given(id(function), tuple(sorted((name, id(value)) for name, value in values.items())), path, caller)

    def _words(self, path: Path, node: ast.Constant, landed: str | None) -> str | None:
        for told in TOLD.finditer(node.value):
            if told["landing"]:
                landed = f"{path.relative_to(self.package.source.parent).as_posix()}:{node.lineno}"
            elif told["local"]:
                landed = None
            elif landed is not None:
                self.after.add((landed, told["command"], self.lines.get(id(node), node.value)))
                landed = None
        return landed

    def _in_turn(self, path: Path, parts: list[ast.AST], landed: str | None, given: Given | None,
                 above: tuple) -> set[str | None]:
        states = {landed}
        for part in parts:
            states = set().union(*(self.through(path, part, state, given, above) for state in states))
        return states

    def _any(self, values: list[tuple[Path, ast.AST, Given | None]], landed: str | None,
             above: tuple) -> set[str | None]:
        return set().union(*(self.through(path, value, landed, given, above) for path, value, given in values)) \
            or {landed}

    def _sides(self, node: ast.IfExp, given: Given | None) -> list[ast.AST]:
        """The sides of a choice that a clone with a remote reads."""
        holds = self._holds(node.test, given)
        if holds is not None:
            return [node.body if holds else node.orelse]
        sides = [node.body, node.orelse]
        fetching = [side for side in sides if (judge().literal(side) or "").startswith(FETCH)]
        return fetching if fetching and any(judge().literal(side) == "" for side in sides) else sides

    def _holds(self, test: ast.AST, given: Given | None) -> bool | None:
        """Whether `test` holds in a clone with a remote, None where neither the remote nor the call decides it."""
        if isinstance(test, ast.Constant):
            return bool(test.value)
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            held = self._holds(test.operand, given)
            return None if held is None else not held
        if isinstance(test, ast.BoolOp):
            ends = isinstance(test.op, ast.Or)
            held = [self._holds(value, given) for value in test.values]
            return ends if ends in held else None if None in held else not ends
        name = test.id if isinstance(test, ast.Name) else test.attr if isinstance(test, ast.Attribute) else ""
        if name == "remote":
            return True
        for holds in (True, False):
            if fields(test, holds) & self.chosen:
                return holds
        if isinstance(test, ast.Name) and given is not None:
            bound = self._parameter(test, given)
            if bound is not None and isinstance(bound[1], (ast.Constant, ast.Name)):
                return self._holds(bound[1], bound[2])
        return None

    def _bound(self, path: Path, node: ast.Name, given: Given | None) -> list[tuple[Path, ast.AST, Given | None]]:
        """What a name is given: by the call being read, else in the function it is read in and by every call of it, else
        at a module's top level."""
        function = self.package.scope.get(id(node))
        bound = self.package.bound.get(node.id, [])
        here = [(where, value, given) for where, value, scope in bound if function is not None and scope == function]
        if given is not None and given.function == function:
            taken = self._parameter(node, given)
            return [*([taken] if taken is not None else []), *here] or self._outer(bound)
        every = self._every(path, self.functions[function], node.id) if function in self.functions else []
        return [*((where, value, None) for where, value in every), *here] or self._outer(bound)

    @staticmethod
    def _outer(bound: list[tuple[Path, ast.AST, int | None]]) -> list[tuple[Path, ast.AST, None]]:
        return [(where, value, None) for where, value, scope in bound if scope is None]

    def _parameter(self, node: ast.Name, given: Given) -> tuple[Path, ast.AST, Given | None] | None:
        """What the call `given` gives the parameter `node` names, or its default."""
        if self.package.scope.get(id(node)) != given.function:
            return None
        value = dict(given.values).get(node.id)
        if value is not None:
            return given.where, self.nodes[value], given.caller
        default = defaults(self.functions[given.function]).get(node.id)
        return None if default is None else (given.where, default, None)

    def _every(self, path: Path, function: Function, name: str) -> list[tuple[Path, ast.AST]]:
        taken = [item.arg for item in (*function.args.posonlyargs, *function.args.args)]
        if name not in taken and name not in [item.arg for item in function.args.kwonlyargs]:
            return []
        default = defaults(function).get(name)
        found = [(path, default)] if default is not None else []
        bare = taken[1:] if taken[:1] in (["self"], ["cls"]) else taken
        for where, call in self.calls.get(function.name, []):
            found += [(where, keyword.value) for keyword in call.keywords if keyword.arg == name]
            if name in bare and bare.index(name) < len(call.args):
                found.append((where, call.args[bare.index(name)]))
        return found


def called(node: ast.Call) -> str:
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")


def fields(test: ast.AST, holds: bool) -> Chosen:
    """The field that `test`, `x.field` or its negation, decides where it `holds`; none for any other test."""
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return fields(test.operand, not holds)
    if isinstance(test, ast.Attribute) and isinstance(test.value, ast.Name):
        return frozenset({(test.value.id, test.attr, holds)})
    return frozenset()


def filled(call: ast.Call, function: Function) -> dict[str, ast.AST]:
    """Each argument of `call` by the parameter of `function` it fills."""
    taken = [item.arg for item in (*function.args.posonlyargs, *function.args.args)]
    bare = taken[1:] if taken[:1] in (["self"], ["cls"]) else taken
    return {**dict(zip(bare, call.args)), **{keyword.arg: keyword.value for keyword in call.keywords if keyword.arg}}


def defaults(function: Function) -> dict[str, ast.AST]:
    taken = [item.arg for item in (*function.args.posonlyargs, *function.args.args)]
    only = [item.arg for item in function.args.kwonlyargs]
    return {**dict(zip(taken[len(taken) - len(function.args.defaults):], function.args.defaults)),
            **{name: value for name, value in zip(only, function.args.kw_defaults) if value is not None}}


def returned(function: Function) -> list[tuple[ast.AST, tuple[tuple[ast.AST, bool], ...]]]:
    """Each value `function` returns, with the tests above it and the side of each it stands on."""
    found = []

    def read(body: list[ast.stmt], guards: tuple[tuple[ast.AST, bool], ...]) -> None:
        for statement in body:
            if isinstance(statement, ast.Return) and statement.value is not None:
                found.append((statement.value, guards))
            elif isinstance(statement, ast.If):
                read(statement.body, (*guards, (statement.test, True)))
                read(statement.orelse, (*guards, (statement.test, False)))
            elif not isinstance(statement, (*Function.__args__, ast.ClassDef)):
                for name in ("body", "orelse", "finalbody"):
                    read(getattr(statement, name, []), guards)
                for handler in getattr(statement, "handlers", []):
                    read(handler.body, guards)
    read(function.body, ())
    return found
