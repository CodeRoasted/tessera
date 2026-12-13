"""The check that code cites no section of the User guide: every comment or docstring under `src/`, `tests/`, `tools/`
and `ci/` that cites `UG-<n>` or `UG-<n>.<s>`. The User guide is written for a reader and rewritten for one, so a
pointer into it from code goes stale silently: the address keeps resolving while the text it named moves, often to
the depth guide, and `tessr check` cannot see that. Code cites the decision (ADR), the criterion (AC) or the depth
guide (UGD) instead.

    python3 tools/guide_pointers.py [--json]

A citation inside backticks cites nothing and is not counted, a span of them read across the line breaks of its
unit. It prints one line per citation, `path:line: UG-<n>`, then their count, and exits 1 when there is any. With
`--json` it prints them as a list instead. It writes nothing."""

from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOTS = ("src", "tests", "tools", "ci")
CITATION = re.compile(r"(?<![\w`-])UG-[1-9][0-9]*(?:\.[0-9a-z][0-9a-z-]*)*(?![\w-])")
CODE = re.compile(r"`[^`]+`")


def units(path: Path) -> list[tuple[int, str]]:
    """Each comment run (consecutive full-line `#` comments joined, or one trailing comment) and each docstring of
    the file (a string standing as a statement: a module's, a class's, a function's or an assignment's), by its
    first line, its text with the comment marks removed."""
    text = path.read_text("utf-8")
    found: list[tuple[int, str]] = []
    if path.suffix == ".py":
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                found.append((node.lineno, node.value.value))
        lines = text.splitlines()
        comments = [(token.start[0], lines[token.start[0] - 1].lstrip().startswith("#"), token.string)
                    for token in tokenize.generate_tokens(io.StringIO(text).readline)
                    if token.type == tokenize.COMMENT]
    else:
        comments = [(number, True, line.strip()) for number, line in enumerate(text.splitlines(), 1)
                    if line.lstrip().startswith("#")]
    run: list[tuple[int, str]] = []
    for number, full, comment in comments + [(0, False, "")]:
        body = comment.lstrip("#").strip()
        if full and run and run[-1][0] == number - 1:
            run.append((number, body))
            continue
        if run:
            found.append((run[0][0], "\n".join(part for _, part in run)))
        run = [(number, body)] if full else []
        if comment and not full:
            found.append((number, body))
    return found


def citations(text: str) -> list[re.Match[str]]:
    """The UG citations of a unit's text that lie outside every code span."""
    spans = [span.span() for span in CODE.finditer(text)]
    return [match for match in CITATION.finditer(text)
            if not any(start < match.start() < end for start, end in spans)]


def main(argv: list[str]) -> int:
    found = []
    files = sorted(path for root in ROOTS for path in (REPO / root).rglob("*")
                   if path.suffix in (".py", ".sh") and path.is_file())
    for path in files:
        for line, text in units(path):
            for match in citations(text):
                found.append({"path": path.relative_to(REPO).as_posix(), "unit": line,
                              "line": line + text.count("\n", 0, match.start()), "address": match[0]})
    if "--json" in argv:
        print(json.dumps(found, indent=1))
    else:
        for row in found:
            print(f'{row["path"]}:{row["line"]}: {row["address"]}')
        print(f"{len(found)} User guide citation(s) in code")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
