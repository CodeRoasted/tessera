"""AC-467 (ADR-26.2.24.7): every `next:` line the User guide and the manual print follows the grammar the guide teaches.
Over the guide's chapters and the manual's examples and cases, as committed, every line of a fenced block that
starts, after its indentation, with `next: ` is judged by AC-39's clause reader (tests/doors/test_cli_next_paste.py),
the text after `next: ` read as the line a reader runs: each clause is a command line whole, or words that end on one
after their last `: `, or words that name no command; a `then` clause ends on a command line; a command line that
names `tessr adopt` names `--plan`, save the last `next:` of `tessr adopt <operands> --plan`'s output, `tessr adopt
<operands>` as typed; a clause that offers an alternative, `, or ` outside double quotes or opening with `or `,
carries no command line; and a line that offers routes, its first clause opening with a condition, `if ` or `to `,
and one of them ending on a command, gives each route its clause, which opens with its condition
(`route_defects`)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.paste import grammar_defects, judge

REPO = Path(__file__).resolve().parents[2]
PAGES = (REPO / "docs" / "user-guide", REPO / "src" / "tessr" / "manual" / "examples",
         REPO / "src" / "tessr" / "manual" / "cases")
"""The guide's chapters, and the manual's examples and cases."""
FENCE = re.compile(r"^\s*(```|~~~)")
NEXT = re.compile(r"^\s*next: (.*)$")
TYPED = re.compile(r"^\s*\$ (.*?)(?:\s+#.*)?$")
"""A command line a block types, its `# exits <n>` comment aside."""
ALTERNATIVE = "an alternative before its command"


def printed_lines(text: str) -> list[tuple[int, str, str | None]]:
    """Every `next:` line of `text`'s fenced blocks: its line number, the text after `next: `, and the command the
    block typed last before it, None for none."""
    out, inside, typed = [], False, None
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            inside, typed = not inside, None
            continue
        if not inside:
            continue
        command = TYPED.match(line)
        if command:
            typed = command.group(1)
        found = NEXT.match(line)
        if found:
            out.append((number, found.group(1), typed))
    return out


def page_defects() -> list[str]:
    found = []
    for folder in PAGES:
        for path in sorted(folder.glob("*.md")):
            for number, line, typed in printed_lines(path.read_text("utf-8")):
                found += [f"{path.relative_to(REPO)}:{number}: {defect}" for defect in grammar_defects(line, typed)]
    return found


@pytest.mark.parametrize("line, typed, rule", [
    ("tessr setup converge && tessr adopt docs/tasks.md", None, "an adoption with no plan"),
    ("read its last text with git show 8c329f8a8354^:docs/tasks.md", None, "a command in its prose"),
    ('git add .tessera/moves && git commit -m "Record"; then land that commit on main (merge or pull request)', None,
     "a then clause that ends on words"),
    ("move the file away, or rename it: git mv a.md b.md", None, ALTERNATIVE),
    ("tessr sync, then tessr check", None, "prose after its command"),
    ("see the change, which git diff shows, then declare again: tessr setup declare docs", None,
     "a second command in its prose"),
    ("git add .tessera/registries.toml && git commit -m Declare && git push origin main && tessr adopt docs/adr && "
     "tessr init", None, "an adoption with no plan"),
    ("DEC-3 was never allocated, though the ledgers were just fetched: correct it, or claim it with git merge "
     "--ff-only origin/main && tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan", None, "a command in its prose"),
    ("pass --provisional, or check that this clone reaches the remote: git ls-remote origin", None, ALTERNATIVE),
    ("restore docs/decisions/DEC-1-use-postgres.md, retire DEC-1, or bind it: tessr relink DEC-1 "
     "docs/decisions/DEC-1-postgres.md", None, ALTERNATIVE),
    ("to adopt it as DEC-9, the number its name states: mv docs/decisions/0009-retry-jobs.md "
     "docs/decisions/DEC-9-retry-jobs.md && tessr adopt docs/decisions/DEC-9-retry-jobs.md --plan; or exclude it "
     "(registries.decisions.storage.exclude)", None, "a route opening with no condition"),
])
def test_the_judge_refuses_each_rule_broken(line, typed, rule):
    """The judge is proven on planted lines first, one per rule broken, rows 2, 13 and 20 of ADR-26.2.24.7's first
    table among them as built, and rows 1, 5 and 10 of its table of choices (2026-12-01) as built."""
    found = grammar_defects(line, typed)
    assert found and found[0].startswith(rule), (line, found)


@pytest.mark.parametrize("line, typed", [
    ('declare it first: tessr mint decisions "Cache: reads; and writes"', None),
    ("tessr sync; nothing else is needed", None),
    ("tessr adopt docs/decisions", "tessr adopt docs/decisions --plan"),
    ('git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr '
     "adopt docs/adr --plan; then, once adopted: tessr init", None),
    ("DEC-3 was never allocated, though the ledgers were just fetched: claim it: git merge --ff-only origin/main && "
     "tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan", None),
    ('git add .tessera/moves && git commit -m "Record what tessr sync wrote"; land that commit on '
     "main (merge or pull request)", None),
])
def test_the_judge_passes_a_quoted_title_words_after_a_command_line_and_a_plan_s_last_line(line, typed):
    """A quoted title holding `: ` and `; `, a clause of words after a command line, and a plan's own last line pass,
    and so do rows 2, 13 and 20 as ruled."""
    assert grammar_defects(line, typed) == []


@pytest.mark.parametrize("row", [1, 5, 10])
def test_the_judge_passes_rows_1_5_and_10_of_the_choices_as_ruled(row):
    """ADR-26.2.24.7's choices (2026-12-01): rows 1, 5 and 10 as ruled, rendered as the guide's runs give them, pass."""
    line = judge().ROUTED[row - 1]
    assert grammar_defects(line, None) == [], (line, grammar_defects(line, None))


@pytest.mark.reads_repository
def test_the_pages_print_next_lines_to_judge():
    """The reading is an instrument: it finds the guide's and the manual's `next:` lines, so a pass is no vacuous one."""
    counted = sum(len(printed_lines(path.read_text("utf-8"))) for folder in PAGES for path in folder.glob("*.md"))
    assert counted >= 50, counted


@pytest.mark.reads_repository
def test_ac467_every_next_line_of_the_guide_and_the_manual_follows_the_grammar():
    found = page_defects()
    assert found == [], "\n".join(found)
