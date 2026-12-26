"""The one reader of TOML (ADR-draft-32c1f8-13.2.4): `tomllib` behind the limits of a file that a stranger writes, which
it would else meet as an exception that is no refusal, or in a time that is not linear."""

from __future__ import annotations

import re
import tomllib
from tomllib import TOMLDecodeError
from typing import Any

from .numbers import MAX_DIGITS

DEPTH_MAX = 32
"""The arrays and inline tables inside one another, and the dotted parts of one key, that a file holds at most
(ADR-draft-32c1f8-13.2.1)."""
_PAST_DIGITS = 10 ** MAX_DIGITS

_TOKEN = re.compile(r'''
    [ \t\r]++ | \#[^\n]*+
  | (?P<text> """(?:[^"\\]++|\\.|"(?!""))*+"{3,5} | \'\'\'(?:[^']++|'(?!''))*+'{3,5}
            | "(?!"")(?:[^"\\\n]++|\\.)*+" | '(?!'')[^'\n]*+' )
  | (?P<word> [^\s\#"'\[\]{}=,.]++ )
  | (?P<sign> [\[\]{}=,.\n] )
  | (?P<end> . )
''', re.VERBOSE | re.DOTALL)
"""What a file is made of. `end` is a string that nothing closes, or a character of no statement: `tomllib` refuses the
file there or before, so nothing after it is read."""
_DECIMAL = re.compile(r"[+-]?+([0-9](?:_?[0-9])*+)(?!\.[0-9]|[eE][+-]?[0-9])")
"""The digits `tomllib` converts to an integer at a value: those of a float are followed by its fraction or exponent."""


def loads(text: str) -> dict[str, Any]:
    """The document `text` writes; `TOMLDecodeError`, its place at the end of the message as `tomllib` writes one, where it
    is no TOML or passes a limit."""
    _limited(text)
    return tomllib.loads(text)


def _limited(text: str) -> None:
    """Refuse `text` where it passes a limit. It is read once, left to right, no further than `tomllib` would."""
    opened: list[str] = []
    parts, valued = 1, False
    for token in _TOKEN.finditer(text):
        kind, at = token.lastgroup, token.start()
        if kind == "word":
            if valued and parts == 1 and _long(text, at, token[0]):
                raise _refused(text, at, f"An integer of more than {MAX_DIGITS} digits")
        elif kind == "sign":
            sign = token[0]
            if sign == ".":
                parts += 1
                if parts > DEPTH_MAX:
                    raise _refused(text, at, f"A key of more than {DEPTH_MAX} dotted parts")
                continue
            parts = 1
            if sign in "[{":
                opened.append(sign)
                valued = valued and sign == "["
                if len(opened) > DEPTH_MAX:
                    raise _refused(text, at, f"More than {DEPTH_MAX} arrays and inline tables inside one another")
            elif sign in "]}":
                opened = opened[:-1]
            elif sign == "=":
                valued = True
            elif sign == ",":
                valued = opened[-1:] == ["["]
            elif not opened:
                valued = False
        elif kind == "end":
            return


def _long(text: str, at: int, word: str) -> bool:
    """Whether the value `word`, at `at`, is an integer of more than `MAX_DIGITS` digits, in base ten whatever its own."""
    if word[:2] in ("0x", "0o", "0b"):
        try:
            return len(word) > MAX_DIGITS // 2 and int(word, 0) >= _PAST_DIGITS
        except ValueError:
            return False
    return len(word) > MAX_DIGITS and (found := _DECIMAL.match(text, at)) is not None \
        and len(found[1].replace("_", "")) > MAX_DIGITS


def _refused(text: str, at: int, why: str) -> TOMLDecodeError:
    return TOMLDecodeError(f"{why} (at line {text.count(chr(10), 0, at) + 1}, column {at - text.rfind(chr(10), 0, at)})")
