"""Where the source builds a `next:`, and what it writes there (ADR-26.2.24.14): the syntax trees of `src/tessr` and
`ci` read, each expression that becomes a `next:` followed through the names, the functions and the constants it is made
of, down to its literal text, its numbers, the helpers of `foundation/errors.py`, and whatever is none of these: a leak.

A value is followed as far as the source alone tells: an attribute, an item of a mapping and a call of another library
are not, so each such value is a leak until a helper writes it or an exemption names it."""

from __future__ import annotations

import ast
import builtins
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

ERRORS = "tessr.foundation.errors"
HELPERS = ("operand", "file_operand", "command", "flagged", "adoption", "renaming", "declaration", "quoted", "in_next",
           "pattern_in_next", "file_in_next", "key_in_next", "files_in_next", "listed_in_next", "branch_in_next", "name_in_next",
           "title_in_next", "toml_in_next", "place_in_next", "label_in_next")
"""The functions of `foundation/errors.py` that make a value fit for a `next:`: `tests/foundation/test_errors_nexts.py` calls
each on texts of every kind. Any other that gives a text writes it for a message, or as it is."""
FORMS = frozenset({"operand", "quoted"})
"""The helpers that another may be given to write a value it has found plain (`form`, `write`): any other gives it back raw."""
FIELDS = frozenset({"next", "apply"})
"""The keys of an answer, and the attributes and options of a finding, that hold a `next:` built elsewhere."""
CARRIED = frozenset({*FIELDS, "next_action"})
"""The names under which a class or a function is given a `next:`: whatever declares one of them carries one."""
PRINTED = re.compile(r"next: [^\n]*\Z")
"""The end of the words that write a `next:` in a text: each value after them, up to a line feed, stands in one."""
SPOKEN = ("remedy", "next", "instructions", "header")
"""The functions, beside those that end in `_next`, whose text an agent acts on: a door's instructions and the header of the
hint's note are read as a `next:` is."""
OTHERWISE = {"in_next": 1, "title_in_next": 1, "toml_in_next": 1, "listed_in_next": 1, "pattern_in_next": 2}
"""By helper, the place of the words it gives where its text is not plain: they are ours."""
KNOWN = frozenset({*dir(str), *dir(dict), *dir(list), *dir(Path), "line"})
"""The methods of a text, a mapping, a list, a path and a record, which a method of the same name in the source says nothing of."""
NUMBERS = frozenset({"len", "int", "sum", "round", "ord"})
KEEPING = frozenset({"strip", "lstrip", "rstrip", "removesuffix", "removeprefix", "rstrip", "lower", "upper", "capitalize", "split",
                     "splitlines", "partition", "rpartition", "copy"})
"""The methods of a text that write nothing new in it."""
PASSING = frozenset({"sorted", "list", "tuple", "set", "frozenset", "dict", "reversed", "str", "iter", "next", "enumerate", "zip", "min",
                     "max"})
"""The builtins whose result holds what they are given and nothing else."""


@dataclass(frozen=True, order=True)
class Leak:
    """A value written in a `next:` that nothing makes fit for one: where it is written, and its source."""

    path: str
    line: int
    value: str
    function: str = ""
    written: bool = False
    """Whether it stands in a text, beside words of ours or other values: not one that is the whole `next:` and was built
    elsewhere, where it is read."""

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.value}, in {self.function or 'the module'}"


@dataclass
class Module:
    name: str
    path: str
    tree: ast.Module
    functions: dict[str, ast.AST] = field(default_factory=dict)
    constants: dict[str, ast.expr] = field(default_factory=dict)
    imports: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    """By name here: the module, and the name in it, None for the module itself."""
    nodes: list[ast.AST] = field(default_factory=list)
    """Each call, dictionary, assignment and function of the tree, in the order of one walk of it."""


@dataclass
class Scope:
    """A function being read: its node, the one around it, its class, and what each parameter was given."""

    module: Module
    node: ast.AST | None = None
    around: "Scope | None" = None
    owner: str | None = None
    given: dict[str, tuple[Leak, ...]] = field(default_factory=dict)


Places = Mapping[str, Mapping[str, Sequence[str]]]
"""By file, by function, each value as its source writes it."""
Function = (ast.FunctionDef, ast.AsyncFunctionDef)


def written(leaks: Iterable[Leak]) -> tuple[Leak, ...]:
    return tuple(replace(leak, written=True) for leak in leaks)


def places_of(held: Places) -> set[tuple[str, str, str]]:
    return {(path, function, value) for path, functions in held.items() for function, values in functions.items() for value in values}


CONTEXT = (ast.expr_context, ast.operator, ast.cmpop, ast.unaryop, ast.boolop)
"""The nodes that hold nothing, one of each shared by a whole tree."""


PLAIN = (ast.Name, ast.Constant, ast.arg, ast.alias)
"""The nodes, half of all, that hold no value."""
NOTHING: list[ast.AST] = []


def under(node: ast.AST) -> list[ast.AST]:
    """The nodes right under `node`, as `ast.iter_child_nodes` gives them, less those of `CONTEXT`."""
    if node.__class__ in PLAIN:
        return NOTHING
    out = []
    for value in node.__dict__.values():
        kind = value.__class__
        if kind is list:
            out += [each for each in value if isinstance(each, ast.AST) and not isinstance(each, CONTEXT)]
        elif kind is not int and value is not None and isinstance(value, ast.AST) and not isinstance(value, CONTEXT):
            out.append(value)
    return out


class Sources:
    def __init__(self, root: Path, exemptions: Mapping[str, Places] = {}, closed: Places = {}) -> None:
        self.exempt = {each for held in exemptions.values() for each in places_of(held)}
        self.closed = places_of(closed)
        self.used: set[tuple[str, str, str]] = set()
        self.written: dict[int, str] = {}
        self.scopes: dict[int, Scope] = {}
        self.modules: dict[str, Module] = {}
        self.owners: dict[tuple[str, str], dict[str, ast.AST]] = {}
        """By module and class, its methods."""
        self.methods: dict[str, list[tuple[Scope, ast.AST]]] = {}
        """By name, each method of a class."""
        self.carriers: dict[str, list[int]] = {}
        """By name of a class or of a function that is given a `next:`, the places of it, those of the class's fields."""
        self.numbered: dict[str, bool] = {}
        """By name of a class's field, whether each class that has one says that it is a number."""
        self.parents: dict[int, ast.AST] = {}
        self.made: list[ast.AST] = []
        """The nodes made here, held so that no other takes the identity of one."""
        self.below: dict[int, list[ast.AST]] = {}
        """By node, those right under it."""
        self.bound: dict[int, dict[str, list[tuple[ast.expr, str]]]] = {}
        self.known: dict[tuple, tuple[Leak, ...]] = {}
        self.reading: set[tuple] = set()
        self.within: dict[int, list[ast.AST]] = {}
        """By function, the nodes that are its own."""
        self.inner: dict[int, dict[str, ast.AST]] = {}
        self.asked: dict[int, list[tuple[Module, ast.Call]]] | None = None
        """By function, each call of it."""
        for path in sorted([*(root / "src/tessr").rglob("*.py"), *(root / "ci").glob("*.py")]):
            self._load(root, path)

    def _load(self, root: Path, path: Path) -> None:
        shown = path.relative_to(root).as_posix()
        parts = list(path.relative_to(root / "src" if shown.startswith("src/") else root).with_suffix("").parts)
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        module = Module(name, shown, ast.parse(path.read_text("utf-8")))
        self.modules[name] = module
        package = parts[:-1]
        walked: list[ast.AST] = [module.tree]
        for node in walked:
            children = self.below[id(node)] = under(node)
            for child in children:
                self.parents[id(child)] = node
            walked += children
            if isinstance(node, (ast.Call, ast.Dict, ast.Assign, ast.JoinedStr, ast.BinOp, *Function)):
                module.nodes.append(node)
            if isinstance(node, Function) and self._given(node):
                self.carriers.setdefault(node.name, [])
            if isinstance(node, ast.ImportFrom):
                start = package[:len(package) - node.level + 1] if node.level else []
                source = ".".join([*start, *([node.module] if node.module else [])])
                for alias in node.names:
                    module.imports[alias.asname or alias.name] = (source, alias.name)
            elif isinstance(node, ast.ClassDef):
                methods = self.owners.setdefault((name, node.name), {})
                named = [each.target.id for each in node.body if isinstance(each, ast.AnnAssign) and isinstance(each.target, ast.Name)]
                made = next((each for each in node.body if isinstance(each, Function) and each.name == "__init__"), None)
                held = self._given(made) if made is not None else [at for at, each in enumerate(named) if each in CARRIED]
                if held:
                    self.carriers[node.name] = held
                for each in node.body:
                    if isinstance(each, Function):
                        methods[each.name] = each
                    if isinstance(each, Function) and not each.decorator_list:
                        self.methods.setdefault(each.name, []).append((Scope(module, owner=node.name), each))
                    elif isinstance(each, ast.AnnAssign) and isinstance(each.target, ast.Name):
                        said = ast.unparse(each.annotation) in ("int", "int | None", "bool")
                        self.numbered[each.target.id] = said and self.numbered.get(each.target.id, True)
        for node in module.tree.body:
            if isinstance(node, Function):
                module.functions[node.name] = node
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        module.constants[target.id] = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
                module.constants[node.target.id] = node.value

    def _own(self, node: ast.AST) -> list[ast.AST]:
        """The nodes of a function, those of the functions and classes in it left out."""
        if id(node) not in self.within:
            held, todo = [], list(self.below[id(node)])
            while todo:
                each = todo.pop()
                held.append(each)
                if not isinstance(each, (*Function, ast.ClassDef, ast.Lambda)):
                    todo += self.below[id(each)]
            self.within[id(node)] = held
        return self.within[id(node)]

    # -- names ------------------------------------------------------------------------------------------------------------

    def _bindings(self, node: ast.AST) -> dict[str, list[tuple[ast.expr, str]]]:
        """By name bound in a function, each value it takes: the expression, and `is` for its value, `in` for an item of it,
        `of` for a part that is not told apart."""
        if id(node) in self.bound:
            return self.bound[id(node)]
        out: dict[str, list[tuple[ast.expr, str]]] = {}

        def bind(target: ast.AST, value: ast.expr, how: str) -> None:
            if isinstance(target, ast.Name):
                out.setdefault(target.id, []).append((value, how))
            elif isinstance(target, ast.Starred):
                bind(target.value, value, how)
            elif isinstance(target, (ast.Tuple, ast.List)):
                if how == "is" and isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                    for each, part in zip(target.elts, value.elts):
                        bind(each, part, "is")
                else:
                    for at, each in enumerate(target.elts):
                        bind(each, value, f"{at} of {how}")
            elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                out.setdefault(target.value.id, []).append((value, how))

        for each in self._own(node):
            if isinstance(each, ast.Assign):
                for target in each.targets:
                    bind(target, each.value, "is")
            elif isinstance(each, (ast.AnnAssign, ast.AugAssign)) and each.value is not None:
                bind(each.target, each.value, "is")
            elif isinstance(each, ast.NamedExpr):
                bind(each.target, each.value, "is")
            elif isinstance(each, (ast.For, ast.comprehension)):
                bind(each.target, each.iter, "in")
            elif isinstance(each, ast.withitem) and each.optional_vars is not None:
                bind(each.optional_vars, each.context_expr, "of")
            elif isinstance(each, ast.Call) and isinstance(each.func, ast.Attribute) and isinstance(each.func.value, ast.Name) \
                    and each.func.attr in ("append", "extend", "insert", "add", "update"):
                for given in each.args[-1:]:
                    out.setdefault(each.func.value.id, []).append((given, "is" if each.func.attr == "extend" else "item"))
        self.bound[id(node)] = out
        return out

    def _function(self, func: ast.expr, scope: Scope) -> tuple[Scope, ast.AST] | str | None:
        """What a call calls: the function and the scope it stands in, `helper` for one that makes a value fit, None for
        what the source does not tell."""
        if isinstance(func, ast.Name):
            held: Scope | None = scope
            while held is not None:
                if held.node is not None:
                    if id(held.node) not in self.inner:
                        self.inner[id(held.node)] = {each.name: each for each in self._own(held.node) if isinstance(each, Function)}
                    if func.id in self.inner[id(held.node)]:
                        return held, self.inner[id(held.node)][func.id]
                held = held.around
            return self._top(scope.module, func.id)
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            if func.value.id in ("self", "cls") and scope.owner is not None:
                found = self.owners.get((scope.module.name, scope.owner), {}).get(func.attr)
                return (Scope(scope.module, owner=scope.owner), found) if found is not None else None
            if (scope.module.name, func.value.id) in self.owners:
                found = self.owners[scope.module.name, func.value.id].get(func.attr)
                return (Scope(scope.module, owner=func.value.id), found) if found is not None else None
            if func.value.id in scope.module.imports:
                source, name = scope.module.imports[func.value.id]
                module = self.modules.get(f"{source}.{name}" if name else source)
                if module is not None:
                    return self._top(module, func.attr)
        return None

    def _top(self, module: Module, name: str, depth: int = 0) -> tuple[Scope, ast.AST] | str | None:
        if module.name == ERRORS and name in module.functions:
            said = module.functions[name].returns
            return "helper" if name in HELPERS else "message" if isinstance(said, ast.Name) and said.id == "str" \
                else (Scope(module), module.functions[name])
        if name in module.functions:
            return Scope(module), module.functions[name]
        if name in module.imports and depth < 5:
            source, there = module.imports[name]
            if source in self.modules and there is not None:
                return self._top(self.modules[source], there, depth + 1)
        return None

    def _constant(self, module: Module, name: str, depth: int = 0) -> tuple[Module, ast.expr] | None:
        if name in module.constants:
            return module, module.constants[name]
        if name in module.imports and depth < 5:
            source, there = module.imports[name]
            if source in self.modules and there is not None:
                return self._constant(self.modules[source], there, depth + 1)
        return None

    # -- values -----------------------------------------------------------------------------------------------------------

    def leaks(self, node: ast.expr | None, scope: Scope) -> tuple[Leak, ...]:
        """What `node` writes that nothing makes fit for a `next:`."""
        if node is None or isinstance(node, ast.Constant) or self._formed(node, scope):
            return ()
        if isinstance(node, ast.JoinedStr):
            return written(self._all((each.value for each in node.values if isinstance(each, ast.FormattedValue)), scope))
        if isinstance(node, ast.BinOp):
            return written(self._all((node.left, node.right), scope))
        if isinstance(node, ast.IfExp):
            return self._all((node.body, node.orelse), scope)
        if isinstance(node, ast.BoolOp):
            return self._all(node.values, scope)
        if isinstance(node, (ast.Compare, ast.UnaryOp)):
            return ()
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return self._all(node.elts, scope)
        if isinstance(node, ast.Dict):
            return self._all(node.values, scope)
        if isinstance(node, (ast.Starred, ast.NamedExpr, ast.Await)):
            return self.leaks(node.value, scope)
        if isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp)):
            return self.leaks(node.elt, scope)
        if isinstance(node, ast.DictComp):
            return self.leaks(node.value, scope)
        if isinstance(node, ast.Subscript):
            if isinstance(node.slice, ast.Constant) and node.slice.value in FIELDS:
                return ()
            if isinstance(node.value, (ast.Name, ast.Call, ast.Tuple, ast.Dict, ast.IfExp, ast.BoolOp)):
                return self._item(node, node.value, scope)
            return (self._leak(node, scope),)
        if isinstance(node, ast.Attribute):
            return self._attribute(node, scope)
        if isinstance(node, ast.Name):
            return self._name(node, scope)
        if isinstance(node, ast.Call):
            return self._call(node, scope)
        if isinstance(node, ast.Lambda):
            return ()
        return (self._leak(node, scope),)

    def _formed(self, node: ast.expr, scope: Scope) -> bool:
        """Whether `node` is exempt as it stands: a name or a call is followed first, so that what it is made of is read."""
        if isinstance(node, ast.Name) and self.closed:
            place = scope.module.path, getattr(scope.node, "name", ""), node.id
            if place in self.closed:
                self.used.add(place)
                return True
        return isinstance(node, (ast.Attribute, ast.Subscript)) and self._exempt(self._leak(node, scope))

    def _source(self, node: ast.AST) -> str:
        if id(node) not in self.written:
            self.written[id(node)] = ast.unparse(node)
        return self.written[id(node)]

    def _exempt(self, leak: Leak) -> bool:
        key = leak.path, leak.function, leak.value
        if key in self.exempt:
            self.used.add(key)
            return True
        return False

    def _leak(self, node: ast.AST, scope: Scope) -> Leak:
        return Leak(scope.module.path, node.lineno, self._source(node), getattr(scope.node, "name", ""))

    def _item(self, node: ast.expr, held: ast.expr, scope: Scope) -> tuple[Leak, ...]:
        """An item of what `held` holds: the leaks of the whole, the item itself where the whole is one."""
        if not isinstance(held, ast.Name) and self._listed(held, scope):
            return ()
        return self.leaks(held, scope) if self._told(held, scope) else (self._leak(node, scope),)

    def _looped(self, node: ast.Name, held: Scope) -> tuple[ast.expr, str] | None:
        """What the nearest loop or comprehension around `node` gives it, where one binds its name and nothing in the loop
        gives it another value."""
        below, around = node, self.parents.get(id(node))
        while around is not None and around is not held.node:
            loops = around.generators if isinstance(around, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)) else \
                [around] if isinstance(around, ast.For) and below in around.body else []
            for loop in reversed(loops):
                parts = loop.target.elts if isinstance(loop.target, (ast.Tuple, ast.List)) else []
                for at, target in [(None, loop.target), *enumerate(parts)]:
                    if isinstance(target, ast.Name) and target.id == node.id:
                        again = isinstance(loop, ast.For) and any(
                            isinstance(each, ast.Name) and isinstance(each.ctx, ast.Store) and each.id == node.id
                            for line in loop.body for each in ast.walk(line))
                        return None if again else (loop.iter, "in" if at is None else f"{at} of in")
            below, around = around, self.parents.get(id(around))
        return None

    def _closed(self, node: ast.Name, held: Scope) -> bool:
        """Whether `node` stands where its value was just found in a constant of the source, a closed list of words."""
        below, around = node, self.parents.get(id(node))
        while around is not None and around is not held.node:
            if isinstance(around, ast.If) and below in around.body or isinstance(around, ast.IfExp) and below is around.body:
                asked = around.test.values if isinstance(around.test, ast.BoolOp) and isinstance(around.test.op, ast.And) \
                    else [around.test]
                for test in asked:
                    if isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == node.id \
                            and len(test.ops) == 1 and isinstance(test.ops[0], ast.In) and isinstance(test.comparators[0], ast.Name) \
                            and self._constant(held.module, test.comparators[0].id) is not None \
                            and test.comparators[0].id not in self._bindings(held.node):
                        return True
            below, around = around, self.parents.get(id(around))
        return False

    @staticmethod
    def _rebound(name: str, function: ast.AST) -> bool:
        """Whether the first statements of a function give its parameter `name` another value, whatever happens."""
        return any(isinstance(each, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in each.targets)
                   for each in function.body)

    def _part(self, node: ast.Name, scope: Scope, value: ast.expr, how: str, there: Scope) -> tuple[Leak, ...]:
        """What the name `node` holds of `value`: an item of a list that the source writes out, or the part of a tuple."""
        at, _, whole = how.partition(" of ")
        if not whole:
            return self._through(node, scope, value, there) if self._told(value, there) else (self._leak(node, scope),)
        if whole == "is" and isinstance(value, ast.IfExp):
            return (*self._part(node, scope, value.body, how, there), *self._part(node, scope, value.orelse, how, there))
        if whole == "is" and isinstance(value, ast.Tuple) and len(value.elts) > int(at):
            return self._through(node, scope, value.elts[int(at)], there)
        found = self._function(value.func, there) if isinstance(value, ast.Call) else None
        if found is None and isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) \
                and value.func.attr not in KNOWN and len(self.methods.get(value.func.attr, ())) == 1:
            found = self.methods[value.func.attr][0]
        if whole == "is" and isinstance(found, tuple):
            around, function = found
            inner = Scope(around.module, function, around if around.node is not None else None, around.owner)
            parts = [each.value.elts[int(at)] for each in self._own(function) if isinstance(each, ast.Return)
                     and isinstance(each.value, ast.Tuple) and len(each.value.elts) > int(at)]
            if parts:
                return tuple(leak for part in parts for leak in self.leaks(part, inner))
        if whole == "in" and isinstance(value, ast.Name):
            held = self._bindings(there.node).get(value.id, []) if there.node is not None else []
            if len(held) == 1 and held[0][1] == "is":
                value = held[0][0]
        elements = value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value.elt] \
            if isinstance(value, (ast.ListComp, ast.GeneratorExp)) else []
        if whole == "in" and elements and all(isinstance(each, ast.Tuple) and len(each.elts) > int(at) for each in elements):
            return tuple(leak for each in elements for leak in self._through(node, scope, each.elts[int(at)], there))
        return (self._leak(node, scope),)

    def _listed(self, node: ast.expr, scope: Scope) -> bool:
        """Whether every item of `node` is of a form that needs no helper."""
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in PASSING and node.args:
            return all(self._listed(each, scope) for each in node.args)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("items", "keys", "values"):
            return self._listed(node.func.value, scope)
        return self._exempt(self._leak(node, scope))

    def _told(self, node: ast.expr, scope: Scope) -> bool:
        """Whether the source writes the items of `node` out: a list, a comprehension, or a name of one."""
        if isinstance(node, (ast.Tuple, ast.List, ast.Set, ast.Dict, ast.ListComp, ast.SetComp, ast.DictComp,
                             ast.GeneratorExp)):
            return True
        if isinstance(node, ast.IfExp):
            return self._told(node.body, scope) and self._told(node.orelse, scope)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in PASSING and node.args:
            return all(self._told(each, scope) for each in node.args)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("items", "values"):
            return self._told(node.func.value, scope)
        if isinstance(node, ast.Name):
            held: Scope | None = scope
            while held is not None and held.node is not None:
                if node.id in (bound := self._bindings(held.node)):
                    key = (id(held.node), node.id, "told")
                    if key in self.reading:
                        return True
                    self.reading.add(key)
                    try:
                        return all(how == "item" or how == "is" and not isinstance(value, ast.Name) and self._told(value, held)
                                   for value, how in bound[node.id])
                    finally:
                        self.reading.discard(key)
                held = held.around
            found = self._constant(scope.module, node.id)
            return found is not None and not isinstance(found[1], ast.Name) and self._told(found[1], Scope(found[0]))
        return False

    def _all(self, nodes: Iterable[ast.expr], scope: Scope) -> tuple[Leak, ...]:
        return tuple(dict.fromkeys(leak for node in nodes for leak in self.leaks(node, scope)))

    def _attribute(self, node: ast.Attribute, scope: Scope) -> tuple[Leak, ...]:
        if node.attr in FIELDS or self.numbered.get(node.attr):
            return ()
        if isinstance(node.value, ast.Name) and node.value.id == "self" and scope.owner is not None:
            held = self.owners.get((scope.module.name, scope.owner), {}).get(node.attr)
            if held is not None and any(isinstance(each, ast.Name) and each.id in ("property", "cached_property")
                                        for each in held.decorator_list):
                call = ast.copy_location(ast.Call(node, [], []), node)
                return self._called(call, Scope(scope.module, owner=scope.owner), held, scope)
        if isinstance(node.value, ast.Name) and node.value.id in scope.module.imports:
            source, name = scope.module.imports[node.value.id]
            module = self.modules.get(f"{source}.{name}" if name else source)
            if module is not None and (found := self._constant(module, node.attr)) is not None:
                return self.leaks(found[1], Scope(found[0]))
        return (self._leak(node, scope),)

    def _name(self, node: ast.Name, scope: Scope) -> tuple[Leak, ...]:
        key = (id(scope.node), node.id, "name")
        held: Scope | None = scope
        while held is not None and held.node is not None:
            bound = self._bindings(held.node)
            given = node.id in {arg.arg for arg in self._parameters(held.node)}
            if node.id in bound or given:
                looped = self._looped(node, held)
                if looped is not None:  # one name can be that of two loops, one inside what the other goes through
                    key = (*key, id(looped[0]))
                if key in self.reading:
                    return ()
                self.reading.add(key)
                try:
                    if self._closed(node, held):
                        return ()
                    if looped is not None:
                        value, how = looped
                        return () if self._listed(value, held) else self._part(node, scope, value, how, held)
                    out = list(self._parameter(node, held, scope)) if given and not self._rebound(node.id, held.node) else []
                    for value, how in bound.get(node.id, ()):
                        out += self._through(node, scope, value, held) if how in ("is", "item") else () if self._listed(value, held) \
                            else self._part(node, scope, value, how, held)
                finally:
                    self.reading.discard(key)
                return tuple(dict.fromkeys(out))
            held = held.around
        found = self._constant(scope.module, node.id)
        if found is not None:
            key = (id(found[1]), "constant")
            if key in self.reading:
                return ()
            self.reading.add(key)
            try:
                return self.leaks(found[1], Scope(found[0]))
            finally:
                self.reading.discard(key)
        return () if hasattr(builtins, node.id) or self._top(scope.module, node.id) is not None else (self._leak(node, scope),)

    def _holds(self, name: str, scope: Scope | None) -> bool:
        """Whether `name` is a value of a function being read: bound in it, or given to it."""
        while scope is not None and scope.node is not None:
            if name in self._bindings(scope.node) or any(arg.arg == name for arg in self._parameters(scope.node)):
                return True
            scope = scope.around
        return False

    @staticmethod
    def _parameters(node: ast.AST) -> list[ast.arg]:
        named = node.args
        return [*named.posonlyargs, *named.args, *named.kwonlyargs, *filter(None, (named.vararg, named.kwarg))]

    def _parameter(self, node: ast.Name, held: Scope, scope: Scope) -> tuple[Leak, ...]:
        arg = next(arg for arg in self._parameters(held.node) if arg.arg == node.id)
        if arg.annotation is not None and ast.unparse(arg.annotation) in ("int", "int | None", "bool"):
            return ()
        if node.id in held.given:
            return (self._leak(node, scope),) if held.given[node.id] else ()
        calls = self._calls(held.node)
        if not calls:
            return (self._leak(node, scope),)
        out: list[Leak] = []
        for module, call in calls:
            value = self._argument(call, held.node, node.id)
            if value is not None:
                out += self._through(node, scope, value, self._scope(call, module))
        return tuple(out)

    def _through(self, node: ast.Name, scope: Scope, value: ast.expr, there: Scope) -> tuple[Leak, ...]:
        """The leaks of `value`, which the name `node` holds: a value that is itself one is written where the name is."""
        found = [leak for leak in self.leaks(value, there) if not self._exempt(leak)]
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "str" and value.args:
            value = value.args[0]
        raw = self._source(value)
        return tuple(self._leak(node, scope) if leak.value == raw else leak for leak in found)

    def _calls(self, function: ast.AST) -> list[tuple[Module, ast.Call]]:
        if self.asked is None:
            self.asked = {}
            names = {each.name for module in self.modules.values() for each in module.nodes if isinstance(each, Function)}
            for module in self.modules.values():
                for call in module.nodes:
                    if isinstance(call, ast.Call):
                        name = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", None)
                        name = module.imports.get(name, (None, name))[1] if isinstance(call.func, ast.Name) else name
                        if name in names:
                            found = self._function(call.func, self._scope(call, module))
                            called = [found[1]] if isinstance(found, tuple) else [
                                each for _, each in self.methods.get(name, ())
                                if found is None and isinstance(call.func, ast.Attribute) and name not in KNOWN]
                            for each in called:
                                self.asked.setdefault(id(each), []).append((module, call))
        return self.asked.get(id(function), [])

    @staticmethod
    def _argument(call: ast.Call, function: ast.AST, name: str) -> ast.expr | None:
        """What `call` gives the parameter `name`, its default where it gives none."""
        named = function.args
        for keyword in call.keywords:
            if keyword.arg == name:
                return keyword.value
        places = [arg.arg for arg in (*named.posonlyargs, *named.args)]
        defaults = dict(zip(places[len(places) - len(named.defaults):], named.defaults))
        defaults |= {arg.arg: value for arg, value in zip(named.kwonlyargs, named.kw_defaults) if value is not None}
        if places[:1] in (["self"], ["cls"]) and isinstance(call.func, ast.Attribute):
            places = places[1:]
        if name in places and places.index(name) < len(call.args):
            return call.args[places.index(name)]
        return defaults.get(name)

    def _call(self, node: ast.Call, scope: Scope) -> tuple[Leak, ...]:
        func = node.func
        given = [*node.args, *(keyword.value for keyword in node.keywords)]
        if isinstance(func, ast.Name) and func.id in NUMBERS:
            return ()
        if isinstance(func, ast.Name) and func.id in PASSING:
            return self._all(node.args, scope)
        if isinstance(func, ast.Name) and func.id == "map" and len(node.args) == 2:
            return self.leaks(ast.copy_location(ast.Call(node.args[0], node.args[1:], []), node), scope)
        found = self._function(func, scope)
        if found is None and isinstance(func, ast.Attribute) and func.attr in self.methods and func.attr not in KNOWN:
            return tuple(dict.fromkeys(leak for held in self.methods[func.attr]
                                       for leak in self._called(node, *held, scope)))
        if found == "message":
            return (self._leak(node, scope),)
        if found == "helper":
            name = func.id if isinstance(func, ast.Name) else func.attr
            if any(isinstance(value, ast.Lambda) or isinstance(value, ast.Name) and value.id not in FORMS
                   and not self._holds(value.id, scope)
                   and (hasattr(builtins, value.id) or self._function(value, scope) is not None) for value in given):
                return (self._leak(node, scope),)
            if name == "pattern_in_next" and len(node.args) > 1 and isinstance(node.args[1], (ast.List, ast.Tuple)) and not node.args[1].elts:
                return (self._leak(node, scope),)
            told = [node.args[0], *node.args[2:]] if name == "command" else [
                *node.args[OTHERWISE[name]:OTHERWISE[name] + 1], *(each.value for each in node.keywords if each.arg == "otherwise")] \
                if name in OTHERWISE else []
            blanks = [each for each in ast.walk(node) if isinstance(each, ast.Call) and isinstance(each.func, ast.Name)
                      and each.func.id == "Blank"] if name == "command" else []
            return written(self._all([*told, *(arg for blank in blanks for arg in blank.args)], scope))
        if isinstance(found, tuple):
            return self._called(node, *found, scope)
        if isinstance(func, ast.Attribute):
            if func.attr == "join" and len(node.args) == 1:
                return written(self._all((func.value, node.args[0]), scope))
            if func.attr in ("replace", "format"):
                return (*self.leaks(func.value, scope), *written(self._all(given, scope)))
            if func.attr in KEEPING or func.attr == "ljust":
                return self.leaks(func.value, scope)
            if func.attr == "get" and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value in FIELDS:
                return ()
            if func.attr in ("get", "pop", "setdefault") and isinstance(func.value, (ast.Name, ast.Dict)):
                return (*self._item(node, func.value, scope), *self._all(node.args[1:], scope))
            if func.attr in ("values", "items", "keys"):
                return self.leaks(func.value, scope)
        return (self._leak(node, scope),)

    def _called(self, node: ast.Call, around: Scope, function: ast.AST, scope: Scope) -> tuple[Leak, ...]:
        """What the call `node` of `function` writes: what it returns where that is text, else the call itself."""
        said = "str" if function.returns is None else ast.unparse(function.returns).strip("'")
        if said in ("int", "int | None", "bool"):
            return ()
        if not re.fullmatch(r"(list|tuple|Iterator|Iterable)?\[?str( \| None)?(, \.\.\.)?\]?", said):
            return (self._leak(node, scope),)
        return self._returned(node, around, function, scope)

    def _returned(self, call: ast.Call, around: Scope, function: ast.AST, scope: Scope) -> tuple[Leak, ...]:
        """What a function of the source returns for this call."""
        named = function.args
        places = [arg.arg for arg in (*named.posonlyargs, *named.args)]
        if places[:1] in (["self"], ["cls"]) and isinstance(call.func, ast.Attribute):
            places = places[1:]
        given: dict[str, tuple[Leak, ...]] = {}
        defaults = dict(zip([arg.arg for arg in (*named.posonlyargs, *named.args)][-len(named.defaults):] if named.defaults else [],
                            named.defaults))
        defaults |= {arg.arg: value for arg, value in zip(named.kwonlyargs, named.kw_defaults) if value is not None}
        for name, value in defaults.items():
            given[name] = self.leaks(value, Scope(around.module))
        for name, value in zip(places, call.args):
            given[name] = self.leaks(value, scope)
        if named.vararg is not None:
            given[named.vararg.arg] = self._all(call.args[len(places):], scope)
        for keyword in call.keywords:
            if keyword.arg is not None:
                given[keyword.arg] = self.leaks(keyword.value, scope)
        key = (id(function), frozenset(name for name, leaks in given.items() if leaks))
        if key not in self.known:
            if key in self.reading:
                return ()
            self.reading.add(key)
            try:
                self.known[key] = self.answers(Scope(around.module, function, around if around.node is not None else None,
                                                     around.owner, given))
            finally:
                self.reading.discard(key)
        return self.known[key]

    def answers(self, scope: Scope) -> tuple[Leak, ...]:
        """What each `return` and `yield` of a function writes."""
        return self._all((each.value for each in self._own(scope.node)
                          if isinstance(each, (ast.Return, ast.Yield, ast.YieldFrom)) and each.value is not None), scope)

    # -- the places --------------------------------------------------------------------------------------------------------

    def _scope(self, node: ast.AST, module: Module) -> Scope:
        """The scope a node stands in, its parameters given by nobody."""
        around = self.parents.get(id(node))
        while around is not None and not isinstance(around, Function):
            around = self.parents.get(id(around))
        if around is None:
            return Scope(module)
        if id(around) not in self.scopes:
            outer = self._scope(around, module)
            owner = self.parents.get(id(around))
            self.scopes[id(around)] = Scope(module, around, outer if outer.node is not None else None,
                                            owner.name if isinstance(owner, ast.ClassDef) else outer.owner)
        return self.scopes[id(around)]

    def _carried(self, call: ast.Call, module: Module) -> Iterator[int]:
        """The place of each `next:` among what `call` is given by position, as the function or the class it calls declares it."""
        name = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")
        if isinstance(call.func, ast.Name) and name in module.imports:
            name = module.imports[name][1] or name
        if name not in self.carriers:
            return
        found = self._function(call.func, self._scope(call, module))
        nodes = [found[1]] if isinstance(found, tuple) else [each for _, each in self.methods.get(name, ())] \
            if isinstance(call.func, ast.Attribute) else []
        if not nodes:
            yield from self.carriers[name]
        for node in nodes:
            yield from self._given(node)

    @staticmethod
    def _given(node: ast.AST) -> list[int]:
        named = [arg.arg for arg in (*node.args.posonlyargs, *node.args.args)]
        named = named[1:] if named[:1] in (["self"], ["cls"]) else named
        return [at for at, each in enumerate(named) if each in CARRIED]

    def _printed(self, node: ast.JoinedStr | ast.BinOp) -> Iterator[ast.JoinedStr]:
        """The values of a text after its `next: `, as a text of their own, since they are written there, whoever built them."""
        around = self.parents.get(id(node))
        if isinstance(around, ast.BinOp) and isinstance(around.op, ast.Add):
            return
        todo, parts, values, on = [node], [], [], False
        while todo:
            each = todo.pop()
            if isinstance(each, ast.BinOp) and isinstance(each.op, ast.Add):
                todo += [each.right, each.left]
            elif isinstance(each, ast.JoinedStr):
                parts += each.values
            else:
                parts.append(each)
        for part in parts:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                on = PRINTED.search(part.value) is not None or on and "\n" not in part.value
            elif on:
                values.append(part if isinstance(part, ast.FormattedValue) else ast.copy_location(ast.FormattedValue(part, -1), part))
        if not values:
            return
        text = ast.copy_location(ast.JoinedStr(values), node)
        self.parents[id(text)] = node
        self.made.append(text)
        yield text

    def places(self) -> Iterator[tuple[Module, ast.expr]]:
        """Each expression that becomes a `next:`: what is given to a class or a function that carries one, a field of an
        answer, what the painter of the client writes, and the value after `next: ` in a text."""
        for module in self.modules.values():
            for node in module.nodes:
                if isinstance(node, ast.Call):
                    name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                    for at in dict.fromkeys(self._carried(node, module)):
                        if at < len(node.args) and not any(isinstance(each, ast.Starred) for each in node.args[:at + 1]):
                            yield module, node.args[at]
                    if name == "next" and isinstance(node.func, ast.Attribute) and node.args:
                        yield module, node.args[0]
                    for keyword in node.keywords:
                        if keyword.arg in CARRIED:
                            yield module, keyword.value
                elif isinstance(node, (ast.JoinedStr, ast.BinOp)):
                    for text in self._printed(node):
                        yield module, text
                elif isinstance(node, ast.Dict):
                    for key, value in zip(node.keys, node.values):
                        if isinstance(key, ast.Constant) and key.value in FIELDS:
                            yield module, value
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Constant) \
                                and target.slice.value in FIELDS:
                            yield module, node.value

    def found(self) -> tuple[int, dict[Leak, str]]:
        """How many places were read, and each leak with the first place that it reaches."""
        out: dict[Leak, str] = {}
        count = 0
        for module, node in self.places():
            count += 1
            for leak in self.leaks(node, self._scope(node, module)):
                out.setdefault(leak, f"{module.path}:{node.lineno}")
        for module in self.modules.values():
            if module.name == ERRORS:
                continue
            for node in module.nodes:
                if isinstance(node, Function) and ast.unparse(node.returns or ast.Constant("str")).strip("'") in ("str", "str | None", "list[str]") \
                        and (node.name.endswith(("_next", "_route", "_nexts")) or node.name in SPOKEN):
                    count += 1
                    inner = self._scope(node, module)
                    owner = self.parents.get(id(node))
                    scope = Scope(module, node, inner if inner.node is not None else None,
                                  owner.name if isinstance(owner, ast.ClassDef) else inner.owner)
                    for leak in self.answers(scope):
                        out.setdefault(leak, f"{module.path}:{node.lineno}")
        return count, {leak: place for leak, place in out.items() if leak.written and not self._exempt(leak)}
