"""Does what a printed line says about `exclude`, by its words alone, as a reader who knows TOML and not Tessera would
(ADR-26.2.24.7)."""

from __future__ import annotations

import re

SENTENCE = re.compile(r"(add|take) (.*) (?:under \[([^\]]+)\] in|at the top of) \.tessera/registries\.toml", re.S)


def excluded(text: str, sentence: str, each: tuple[str, ...] = ()) -> str:
    """`text`, a configuration, once `sentence` is done; `each`, the patterns of a line that leaves them to the reader."""
    said = SENTENCE.fullmatch(sentence.replace("the path of each", ", ".join(f'"{pattern}"' for pattern in each)))
    assert said, f"no exclusion is said here: {sentence!r}"
    act, what, table = said.groups()
    lines = text.split("\n")
    start = 0 if table is None else lines.index(f"[{table}]") + 1

    def written(key: str) -> int:
        return next(at for at in range(start, len(lines)) if lines[at].startswith(key + " = "))

    if act == "take":
        item, key = re.fullmatch(r"(\S+) out of (\S+)", what, re.S).groups()
        at = written(key)
        assert item in lines[at]
        lines[at] = lines[at].replace(f"{item}, ", "").replace(f", {item}", "").replace(item, "")
    elif braces := re.fullmatch(r"(.*) inside the braces of (\S+)", what, re.S):
        at = written(braces[2])
        lines[at] = f", {braces[1]} }}".join(lines[at].rsplit(" }", 1))
    elif listed := re.fullmatch(r"(.*) to (?:the (\S+) of )?(\S+)", what, re.S):
        at, key = written(listed[3]), listed[2] or listed[3]
        assert f"{key} = [" in lines[at]
        lines[at] = lines[at].replace(f"{key} = [", f"{key} = [{listed[1]}, ", 1)
    else:
        lines.insert(start, what)
    return "\n".join(lines)


def exclusion(next_line: str) -> str:
    """The exclusion that a `next:` offers, with no word of when it is written."""
    route = next(clause.partition(": ")[2] for clause in next_line.split("; ")
                 if clause.startswith(("if it is not: ", "if none is: ", "if it is no record of ")))
    return route.removesuffix(", in the same commit")
