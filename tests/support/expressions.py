"""The expressions of a GitHub Actions workflow, evaluated as a runner evaluates them, for the workflows the owner's
approval starts (`support.actions`): literals, contexts, `!`, `==`, `!=`, `&&`, `||`, parentheses and the functions
those workflows call. A context's absent key is null, as on a runner. Anything else fails the test, naming it, so no
workflow can hold a condition this evaluator would read otherwise than a runner does."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

TOKEN = re.compile(r"\s*(?:(?P<text>'(?:[^']|'')*')|(?P<number>\d+)|(?P<name>[A-Za-z_][\w-]*)"
                   r"|(?P<sign>&&|\|\||==|!=|[!().,\[\]*]))")
WHOLE = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
LITERALS = {"true": True, "false": False, "null": None}


def truth(value: Any) -> bool:
    return value not in (None, False, 0, "")


def shown(value: Any) -> str:
    """`value` as an expression inside a string writes it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return json.dumps(value) if isinstance(value, (dict, list)) else str(value)


def formatted(pattern: str, *values: Any) -> str:
    return re.sub(r"\{(\d+)\}", lambda found: shown(values[int(found.group(1))]), pattern)


def same(left: Any, right: Any) -> bool:
    """`==` as a runner compares: two strings whatever their case, any other pair of one type by value."""
    if isinstance(left, str) and isinstance(right, str):
        return left.lower() == right.lower()
    if type(left) is type(right) or left is None or right is None:
        return left == right
    return shown(left) == shown(right)


class Expression:
    """One expression read over `contexts`, its names, and `functions`, what it may call beside the common ones."""

    COMMON: dict[str, Callable] = {
        "format": formatted, "toJSON": lambda value: json.dumps(value, indent=2), "fromJSON": json.loads,
        "contains": lambda whole, part: (part in whole if isinstance(whole, list) else
                                         shown(part).lower() in shown(whole).lower()),
        "startsWith": lambda whole, part: shown(whole).lower().startswith(shown(part).lower()),
    }

    def __init__(self, text: str, contexts: dict[str, Any], functions: dict[str, Callable]):
        self.text, self.contexts, self.functions = text, contexts, {**self.COMMON, **functions}
        self.tokens: list[tuple[str, str]] = []
        at = 0
        while text[at:].strip():
            found = TOKEN.match(text, at)
            assert found, f"this runner reads no expression {text!r} at {text[at:]!r}"
            self.tokens.append((str(found.lastgroup), found.group(str(found.lastgroup))))
            at = found.end()
        self.at = 0

    def value(self) -> Any:
        found = self.either()
        assert self.at == len(self.tokens), f"this runner reads no expression {self.text!r}"
        return found

    def _next(self, sign: str) -> bool:
        if self.at < len(self.tokens) and self.tokens[self.at] == ("sign", sign):
            self.at += 1
            return True
        return False

    def either(self) -> Any:
        found = self.both()
        while self._next("||"):
            other = self.both()
            found = found if truth(found) else other
        return found

    def both(self) -> Any:
        found = self.compared()
        while self._next("&&"):
            other = self.compared()
            found = other if truth(found) else found
        return found

    def compared(self) -> Any:
        found = self.single()
        while True:
            if self._next("=="):
                found = same(found, self.single())
            elif self._next("!="):
                found = not same(found, self.single())
            else:
                return found

    def single(self) -> Any:
        if self._next("!"):
            return not truth(self.single())
        if self._next("("):
            found = self.either()
            assert self._next(")"), f"this runner reads no expression {self.text!r}"
            return found
        assert self.at < len(self.tokens), f"this runner reads no expression {self.text!r}"
        kind, text = self.tokens[self.at]
        self.at += 1
        if kind == "text":
            return text[1:-1].replace("''", "'")
        if kind == "number":
            return int(text)
        assert kind == "name", f"this runner reads no expression {self.text!r}"
        if text in LITERALS:
            return LITERALS[text]
        if self._next("("):
            assert text in self.functions, f"this runner knows no function {text}() of {self.text!r}"
            values: list[Any] = []
            while not self._next(")"):
                values.append(self.either())
                self._next(",")
            return self.functions[text](*values)
        assert text in self.contexts, f"this runner knows no context {text} of {self.text!r}"
        found = self.contexts[text]
        while True:
            if self._next("."):
                if self._next("*"):
                    found = _Each(found or [])
                    continue
                _, key = self.tokens[self.at]
                self.at += 1
                found = _Each([each.get(key) for each in found]) if isinstance(found, _Each) else _member(found, key)
            elif self._next("["):
                key = self.either()
                assert self._next("]"), f"this runner reads no expression {self.text!r}"
                found = _member(found, key)
            else:
                return list(found) if isinstance(found, _Each) else found


class _Each(list):
    """What `.*` gives: each item, whose keys the next names read."""


def _member(found: Any, key: Any) -> Any:
    if isinstance(found, dict):
        return found.get(key)
    if isinstance(found, list) and isinstance(key, int):
        return found[key] if key < len(found) else None
    return None


def condition(text: Any, contexts: dict[str, Any], functions: dict[str, Callable]) -> bool:
    """A job's or a step's `if`, with or without its `${{ }}`; one that calls no status function holds only when
    nothing before it failed, as a runner reads it."""
    written = "success()" if text is None else str(text).strip()
    whole = WHOLE.fullmatch(written)
    inner = whole.group(1) if whole else written
    if not re.search(r"\b(success|failure|always|cancelled)\(\)", inner):
        inner = f"success() && ({inner})"
    return truth(Expression(inner, contexts, functions).value())


def filled(value: Any, contexts: dict[str, Any], functions: dict[str, Callable] | None = None) -> str:
    """`value`, a workflow's string, each `${{ }}` in it replaced by what it evaluates to."""
    return WHOLE.sub(lambda found: shown(Expression(found.group(1), contexts, functions or {}).value()), shown(value))
