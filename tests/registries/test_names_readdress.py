"""AC-258: `tessr fix name` rewrites exactly the refused name spans, and nothing else (ADR-23.2.4, UG-12.1).

Every clause runs the CLI on the branch `rename` of AC-256 (`support.names`): "Ledger" (`GLOBAL-2`) retired by
"Allocation ledger", its row edited to declare the successor and staged, so a staged tree refuses each prose citation
of "Ledger" `E-CITE-NAME-RETIRED`. `docs/a.md` writes `Ledger` twice in prose, once in a code span, once in a block
quote, and `GLOBAL-2` once in a code span; `notes.txt` (tracked) and `docs/record.md` (a record) write it too. The diff the plan must
print is written out here by hand, a second producer; what the apply must leave untouched is read from every file's
bytes, the index and every ref, never from the command's own report."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.names import (NAMES, NAMES_REGISTRIES, NUMBER, PADDED_NAMES_REGISTRIES, RECORD, edit_row, findings, gid,
                           names_fixture, record_configuration, refusal)
from support.world import write_lf
from support.tense import assert_plan_then_write

LEDGER = NUMBER["Ledger"]
A = "docs/a.md"
BEFORE = f"# A\n\nthe Ledger's head\n\nLedger\n\n`Ledger` in code\n\n> Ledger quoted\n\n`{gid(LEDGER)}`\n"
AFTER = BEFORE.replace("the Ledger's", "the Allocation ledger's").replace("\n\nLedger\n", "\n\nAllocation ledger\n")
DIFF = "".join(line + "\n" for line in [
    "--- a/docs/a.md", "+++ b/docs/a.md", "@@ -1,8 +1,8 @@",
    " # A", " ", "-the Ledger's head", "+the Allocation ledger's head", " ", "-Ledger", "+Allocation ledger", " ",
    " `Ledger` in code", " "])
"""The one diff the criterion allows: the two prose spans, 3 lines of context (a blank context line is one space),
nothing else."""


def rename_with_spans(world, registries: str = NAMES_REGISTRIES) -> Path:
    """AC-258's fixture: `main` writing the files, then the branch `rename`, "Ledger" retired by "Allocation ledger"
    and its row, edited to declare the successor, staged; `registries` the names fixture's."""
    repo = names_fixture(world, registries=registries)
    record_configuration(world, repo, registries)
    write_lf(repo / A, BEFORE)
    write_lf(repo / "notes.txt", "Ledger\n")
    write_lf(repo / RECORD, "# Record\n\nLedger\n")
    world.commit_all(repo, "a, notes and the record")
    world.git(repo, "checkout", "-q", "-b", "rename")
    act = world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Allocation ledger")
    assert act.code == 0, act.out + act.err
    edit_row(repo, "Ledger", "Allocation ledger")
    world.git(repo, "add", NAMES)
    return repo


def files(repo: Path) -> dict[str, bytes]:
    """Every file of the working tree outside `.git`, with its bytes."""
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def clone(world, repo: Path) -> tuple[str, str]:
    """Every ref, the ledgers' included, and the index."""
    return (world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"), world.git(repo, "ls-files", "-s"))


def test_ac258_the_plan_prints_exactly_the_two_prose_rewrites_and_writes_nothing(world):
    repo = rename_with_spans(world)
    before, state = files(repo), clone(world, repo)
    plan = world.tessr(repo, "fix", "name", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    assert plan.json()["diff"] == DIFF, plan.json()["diff"]
    assert [(item["path"], item["line"], item["column"], item["from"], item["to"]) for item in plan.json()["rewrites"]] \
        == [(A, 3, 5, "Ledger", "Allocation ledger"), (A, 5, 1, "Ledger", "Allocation ledger")], plan.out
    assert (files(repo), clone(world, repo)) == (before, state), "the plan wrote"
    printed = world.tessr(repo, "fix", "name", "--plan")
    assert printed.code == 0 and printed.out.startswith(DIFF), printed.out


def test_ac258_the_apply_writes_exactly_that_diff_stages_nothing_and_commits_nothing(world):
    repo = rename_with_spans(world)
    held = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (held.code, findings(held)) == (1, [("E-CITE-NAME-RETIRED", f"{A}:3:5"),
                                               ("E-CITE-NAME-RETIRED", f"{A}:5:1")]), \
        f"before the apply, a staged tree refuses exactly the two prose spans: {held.out}"
    before, state = files(repo), clone(world, repo)
    applied = world.tessr(repo, "fix", "name", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (applied.json()["diff"], applied.json()["written"]) == (DIFF, [A]), applied.out
    assert files(repo) == {**before, A: AFTER.encode("utf-8")}, \
        "every other byte of every file is unchanged: the code span, the block quote, the address, notes.txt, the record"
    assert clone(world, repo) == state, "the apply staged, committed or wrote a ledger"
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (0, []), staged.out


PADDED = BEFORE + "\nsee DEC-001\n"
"""`docs/a.md` with a padded address added at its end, line 13, so `fix --plan` has a rewrite to plan."""
PADDED_DIFF = "".join(line + "\n" for line in [
    "--- a/docs/a.md", "+++ b/docs/a.md", "@@ -10,4 +10,4 @@", " ", f" `{gid(LEDGER)}`", " ", "-see DEC-001", "+see DEC-1"])
"""The one hunk `fix --plan` may print: the padded address, 3 lines of context, and no span of "Ledger"."""
FIX_PLAN_LINE = "fix: 1 planned, 0 not planned"


def test_ac258_check_fix_plan_plans_no_name_rewrite_and_readdress_stays_the_one_planner(world):
    """Before `readdress` runs, `tessr fix --plan` plans the padded address alone: the retired name's two prose spans
    are neither in its diff nor among its findings, while the staged tree still refuses both, naming readdress. `dec`
    pads its file names to 3 digits, so `DEC-001` is the padding `tessr fix` rewrites (ADR-7.2)."""
    repo = rename_with_spans(world, PADDED_NAMES_REGISTRIES)
    write_lf(repo / A, PADDED)
    before, state = files(repo), clone(world, repo)
    printed = world.tessr(repo, "fix", "--plan")
    assert printed.code == 1, printed.out + printed.err
    assert printed.out.startswith(PADDED_DIFF) and FIX_PLAN_LINE in printed.out.splitlines(), printed.out
    changed = [line for line in printed.out.splitlines() if line[:1] in "-+" and line[:3] not in ("---", "+++")]
    assert not [line for line in changed if "Ledger" in line], printed.out
    planned = world.tessr(repo, "fix", "--plan", "--json")
    judged = world.tessr(repo, "check", "--json")
    offers = [(item["code"], item["location"]) for item in planned.json()["fix_plan"]["rewrites"]]
    assert (planned.code, findings(judged), offers) == (1, [("E-CITE-PADDED", f"{A}:13:5")],
                                                        [("E-CITE-PADDED", f"{A}:13:5")]), planned.out
    assert (files(repo), clone(world, repo)) == (before, state), "fix --plan wrote"
    world.git(repo, "add", A)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    refused = [item for item in staged.json()["errors"] if item["code"] == "E-CITE-NAME-RETIRED"]
    assert [(item["location"], item["next"]) for item in refused] == [
        (f"{A}:3:5", "tessr fix name --plan"), (f"{A}:5:1", "tessr fix name --plan")], staged.out


def test_ac258_a_name_with_no_refused_citation_left_is_refused_and_writes_nothing(world):
    repo = rename_with_spans(world)
    assert world.tessr(repo, "fix", "name").code == 0
    before, state = files(repo), clone(world, repo)
    again = world.tessr(repo, "fix", "name", "Ledger", "Allocation ledger", "--json")
    assert refusal(again)[:2] == (1, "E-READDRESS-SOURCE"), again.out
    assert (files(repo), clone(world, repo)) == (before, state)


@pytest.mark.parametrize("mode", [("--plan",), ()], ids=["plan", "write"])
def test_ac258_a_new_name_no_ledger_row_binds_is_refused_and_writes_nothing(world, mode):
    repo = rename_with_spans(world)
    before, state = files(repo), clone(world, repo)
    refused = world.tessr(repo, "fix", "name", "Ledger", "Gate", *mode, "--json")
    assert refusal(refused)[:2] == (1, "E-READDRESS-TARGET"), refused.out
    assert (files(repo), clone(world, repo)) == (before, state)


@pytest.mark.parametrize("ending", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_a_span_that_held_a_line_ending_is_written_on_one_line(world, ending):
    repo = names_fixture(world)
    text = ending.join(["# A", "", "the Acceptance", "criteria wrap", ""])
    (repo / A).write_bytes(text.encode("utf-8"))
    world.commit_all(repo, "a")
    world.git(repo, "checkout", "-q", "-b", "rename")
    act = world.tessr(repo, "retire", "--now", "--name", "Acceptance criteria", "--by", "Acceptance list")
    assert act.code == 0, act.out + act.err
    edit_row(repo, "Acceptance criteria", "Acceptance list")
    applied = world.tessr(repo, "fix", "name")
    assert applied.code == 0, applied.out + applied.err
    assert (repo / A).read_bytes() == ending.join(["# A", "", "the Acceptance list wrap", ""]).encode("utf-8")


# -- AC-290: a plan says would, a write says what it did ---------------------------------------------------------

def test_ac290_fix_name_plans_would_rewrite_and_writes_rewrote(world):
    """ADR-26.2.24.9: `fix name --plan` prints `would rewrite "<from>" -> "<to>" at …` for each prose rewrite; the write
    prints them as `rewrote`, then the file it wrote."""
    repo = rename_with_spans(world)
    plan = world.tessr(repo, "fix", "name", "--plan")
    assert plan.code == 0, plan.out + plan.err
    written = world.tessr(repo, "fix", "name")
    assert written.code == 0, written.out + written.err
    assert_plan_then_write(plan.out, written.out)
