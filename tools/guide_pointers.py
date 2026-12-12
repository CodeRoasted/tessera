"""The check of the User guide pointers in code: every comment or docstring under `src/`, `tests/`, `tools/` and `ci/`
that cites a section of the User guide, `UG-<n>` or `UG-<n>.<s>`, judged against the text that section holds today.
A pointer is a lead for a reader who briefs it, so one that sends them to a section that does not say what the comment
describes is worse than none. `tessr check` cannot see it: the address resolves; the text moved.

    python3 tools/guide_pointers.py [--json]

A citation is judged in its sentence, the comment's text between two sentence ends, and read in one of three ways:
- `stale`: a sub-heading quoted after the address in italics, `UG-21.1, *Workers within the budget*`, that the cited
  section does not hold; or a sentence whose code spans (text in backticks) are none of them in the cited section;
- `holds`: at least one of the sentence's code spans is in the cited section, and no quoted sub-heading is missing;
- `unjudged`: the sentence holds no code span, so nothing mechanical says what it describes.
Code spans that are themselves addresses are not read, and a citation inside backticks cites nothing and is skipped.
A section's text is the bytes `tessr resolve --json` names for the address in the working tree, read from this
tree's own build; a sub-heading is matched with its case folded and its whitespace collapsed.

It prints one line per stale citation, `path:line: UG-<n>[.<s>]: reason`, then the three counts, and exits 1 when
any citation is stale. With `--json` it prints every judged citation instead. It writes nothing."""

from __future__ import annotations

import ast
import io
import json
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOTS = ("src", "tests", "tools", "ci")
CITATION = re.compile(r"(?<![\w`-])UG-([1-9][0-9]*)((?:\.[0-9a-z][0-9a-z-]*)*)(?![\w-])")
ADDRESS = re.compile(r"^[A-Z][A-Z0-9]*-[0-9]+(?:\.[0-9a-z.-]+)?$")
HEADING = re.compile(r"\s*,\s*\*([^*]+)\*")
CODE = re.compile(r"`([^`\n]+)`")
SENTENCE_END = re.compile(r"(?<=[.;:!?])\s+(?=[A-Z(`\"*-])|\n\s*\n")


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


def sentences(text: str) -> list[tuple[int, str]]:
    """The text's sentences, each with the offset of the line it starts on within the text."""
    out, start = [], 0
    for end in SENTENCE_END.finditer(text):
        out.append((text.count("\n", 0, start), text[start:end.start()]))
        start = end.end()
    out.append((text.count("\n", 0, start), text[start:]))
    return out


def outside_code(sentence: str, at: int) -> bool:
    """Whether the offset `at` of the sentence lies outside every code span."""
    return all(not (span.start() < at < span.end()) for span in CODE.finditer(sentence))


def section(address: str, cache: dict[str, str | None]) -> str | None:
    """The text the address names in the working tree, or None when it does not resolve."""
    if address not in cache:
        env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
        done = subprocess.run([sys.executable, "-m", "tessr", "resolve", "--json", address], cwd=REPO, env=env,
                              capture_output=True, text=True)
        try:
            answer = json.loads(done.stdout)
        except json.JSONDecodeError:
            answer = {}
        if answer.get("path") and answer.get("bytes"):
            lo, hi = answer["bytes"]
            cache[address] = (REPO / answer["path"]).read_bytes()[lo:hi].decode("utf-8")
        else:
            cache[address] = None
    return cache[address]


def folded(text: str) -> str:
    return " ".join(text.casefold().split())


def judge(sentence: str, match: re.Match[str], text: str | None) -> tuple[str, str]:
    """The verdict on one citation in its sentence, and why."""
    if text is None:
        return "stale", "the address does not resolve"
    heading = HEADING.match(sentence, match.end())
    if heading and folded(heading[1]) not in folded(text):
        return "stale", f"the section holds no sub-heading *{heading[1]}*"
    spans = [span for span in CODE.findall(sentence) if not ADDRESS.match(span)]
    if not spans:
        return "unjudged", "no code span in the sentence"
    if any(span in text for span in spans):
        return "holds", "a code span of the sentence is in the section"
    return "stale", "none of " + ", ".join(f"`{span}`" for span in spans) + " is in the section"


def main(argv: list[str]) -> int:
    cache: dict[str, str | None] = {}
    judged = []
    files = sorted(path for root in ROOTS for path in (REPO / root).rglob("*")
                   if path.suffix in (".py", ".sh") and path.is_file())
    for path in files:
        for line, text in units(path):
            for offset, sentence in sentences(text):
                for match in CITATION.finditer(sentence):
                    if not outside_code(sentence, match.start()):
                        continue
                    address = match[0]
                    verdict, why = judge(sentence, match, section(address, cache))
                    judged.append({"path": path.relative_to(REPO).as_posix(), "line": line + offset,
                                   "unit": line, "address": address, "verdict": verdict, "why": why,
                                   "sentence": sentence})
    if "--json" in argv:
        print(json.dumps(judged, indent=1, ensure_ascii=False))
    else:
        for row in judged:
            if row["verdict"] == "stale":
                print(f'{row["path"]}:{row["line"]}: {row["address"]}: {row["why"]}')
        counts = {verdict: sum(row["verdict"] == verdict for row in judged) for verdict in ("stale", "holds", "unjudged")}
        print(f'{counts["stale"]} stale, {counts["holds"]} hold, {counts["unjudged"]} unjudged')
    return 1 if any(row["verdict"] == "stale" for row in judged) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
