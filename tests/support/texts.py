"""The strings that the package's source holds, each as its reader would see it."""

from __future__ import annotations

import ast

from support.paste import judge

SOURCE = judge().SOURCE


def sources() -> dict[str, str]:
    return {path.relative_to(SOURCE).as_posix(): path.read_text("utf-8") for path in sorted(SOURCE.rglob("*.py"))}


def texts(source: str) -> list[tuple[int, str, str]]:
    """Every string of a module that is no docstring and that no `startswith` reads, with its line and the function that holds it: an f-string whole,
    `{}` for each value; a `+` of strings joined, `{}` for what is no string; the words of a list that starts with the
    word `git`, joined by spaces."""
    tree = ast.parse(source)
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
