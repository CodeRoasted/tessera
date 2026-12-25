"""The strings that the package's source holds, each as its reader would see it."""

from __future__ import annotations

import ast

from support.paste import judge

SOURCE = judge().SOURCE


def sources() -> dict[str, str]:
    return {path.relative_to(SOURCE).as_posix(): path.read_text("utf-8") for path in sorted(SOURCE.rglob("*.py"))}


def constants(modules: dict[str, str]) -> dict[str, str]:
    """Each string constant that one module or more binds at its top to one same text."""
    held: dict[str, set[str]] = {}
    for source in modules.values():
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                for name in node.targets:
                    if isinstance(name, ast.Name) and name.id.isupper():
                        held.setdefault(name.id, set()).add(node.value.value)
    return {name: next(iter(found)) for name, found in held.items() if len(found) == 1}


class _Spell(ast.NodeTransformer):
    """Each constant that an f-string formats bare written in its place, so that a text names what it prints."""

    def __init__(self, known: dict[str, str]):
        self.known = known

    def visit_JoinedStr(self, node: ast.JoinedStr) -> ast.AST:
        node.values = [ast.copy_location(ast.Constant(self.known[part.value.id]), part)
                       if isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name)
                       and part.value.id in self.known and part.conversion == -1 else part for part in node.values]
        return self.generic_visit(node)


def texts(source: str, known: dict[str, str] | None = None) -> list[tuple[int, str, str]]:
    """Every string of a module that is no docstring and that no `startswith` reads, with its line and the function that holds it: an f-string whole,
    `{}` for each value; a `+` of strings joined, `{}` for what is no string; the words of a list that starts with the
    word `git`, joined by spaces. A constant in `known` (`constants`) is spelled where an f-string formats it."""
    tree = _Spell(known or {}).visit(ast.parse(source))
    inside: dict[int, str] = {}
    held = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    held.update(id(part) for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "startswith" for argument in node.args for part in ast.walk(argument))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inside.update({id(child): node.name for child in ast.walk(node)})

    def read(node: ast.AST) -> str | None:
        if isinstance(node, ast.JoinedStr):
            held.update(id(part) for part in ast.walk(node) if part is not node)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = read(node.left), read(node.right)
            if left is None and right is None:
                return None
            held.update((id(node.left), id(node.right)))
            return ("{}" if left is None else left) + ("{}" if right is None else right)
        if isinstance(node, (ast.List, ast.Tuple)) and node.elts and judge().literal(node.elts[0]) == "git":
            return " ".join(judge().literal(item) or "{}" for item in node.elts)
        return judge().literal(node)

    found = []
    for node in ast.walk(tree):  # a node comes before its parts, which `read` then holds
        if id(node) not in held and (text := read(node)) is not None:
            found.append((node.lineno, inside.get(id(node), ""), text))
    return found
