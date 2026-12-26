"""The judge of the grammar of a `next:` line (AC-467, ADR-26.2.24.7), proven on planted lines before
tests/doors/test_cli_next_paste.py reads the package's own with it: each clause is a command line whole, or words that
end on one after their last `: `, or words that name no command; a `then` clause ends on a command line; a command line
that names `tessr adopt` names `--plan`, save the last `next:` of `tessr adopt <operands> --plan`'s output, `tessr
adopt <operands>` as typed; a clause that offers an alternative, `, or ` outside double quotes or opening with `or `,
carries no command line; and a line that offers routes, one of them ending on a command, gives each route its clause,
which opens with its condition, `if ` or `to `."""

from __future__ import annotations

import pytest

from support.paste import grammar_defects, judge

ALTERNATIVE = "an alternative before its command"


@pytest.mark.parametrize("line, typed, rule", [
    ("tessr setup converge && tessr adopt docs/tasks.md", None, "an adoption with no plan"),
    ("read its last text with git show 8c329f8a8354^:docs/tasks.md", None, "a command in its prose"),
    ('git add .tessera/moves && git commit -m "Record"'
     ' -- .tessera/moves; then land that commit on main (merge or pull request)', None,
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
    # refs: AC-467
    """The judge is proven on planted lines first, one per rule broken, rows 2, 13 and 20 of ADR-26.2.24.7's first
    table among them as built, and rows 1, 5 and 10 of its table of choices (2026-12-01) as built."""
    found = grammar_defects(line, typed)
    assert found and found[0].startswith(rule), (line, found)


@pytest.mark.parametrize("line, typed", [
    ('declare it first: tessr mint decisions "Cache: reads; and writes"', None),
    ("tessr sync; nothing else is needed", None),
    ("tessr adopt docs/decisions", "tessr adopt docs/decisions --plan"),
    ('git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
     ' -- .tessera/registries.toml && git push origin main && tessr '
     "adopt docs/adr --plan; then, once adopted: tessr init", None),
    ("DEC-3 was never allocated, though the ledgers were just fetched: claim it: git merge --ff-only origin/main && "
     "tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan", None),
    ('git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves; land that commit on '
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
