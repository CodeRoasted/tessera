"""ADR-26.2.24.13's four lines: AC-265, a line of the Default branch's Moves file waiting for `tessr sync` is said by
`status`, `check` and the commit hook; AC-256, `tessr retire --name` names the row to edit and edits none; AC-445, a
drafted `tessr ledger restore` ends with the commit of its line; AC-352, `tessr setup horizon` says when a move frees no
number, and its plan says what the run would write."""

from __future__ import annotations

import subprocess
import sys

from support.names import NAMES, NUMBER, gid, names_fixture
from support.restore import decisions_fixture
from support.view import ok
from support.world import run_bounded, write_lf

MOVES = "notice[moves]: .tessera/moves holds {count} tessr sync has not recorded"


def row_line(repo, name: str) -> int:
    """The line of the declaring row whose name or alias is `name`."""
    lines = (repo / NAMES).read_text("utf-8").splitlines()
    return next(at for at, line in enumerate(lines, 1) if line.startswith("|") and f" {name} " in line)


def test_ac256_retire_name_ends_with_the_one_edit_of_the_row_and_edits_none(world):
    repo = names_fixture(world)
    before = (repo / NAMES).read_bytes()
    at = row_line(repo, "Acceptance criteria")
    alias = ok(world.tessr(repo, "retire", "--name", "AC", "--now"), "retire the alias")
    assert alias.out.splitlines()[-1] == f'next: remove "AC" from the aliases of its row at {NAMES}:{at}', alias.out
    renamed = ok(world.tessr(repo, "retire", "--name", "Ledger", "--by", "Allocation ledger"), "rename, drafted")
    assert renamed.out.splitlines()[-1] == (f'next: write "Allocation ledger" in place of "Ledger" as the name of its '
                                            f"row at {NAMES}:{row_line(repo, 'Ledger')}"), renamed.out
    assert (repo / NAMES).read_bytes() == before, "no run changes a byte of the declaring file"


def test_ac256_a_row_name_retired_with_no_successor_names_another_active_name(world):
    repo = names_fixture(world)
    retired = ok(world.tessr(repo, "retire", "--name", "Acceptance criteria"), "retire the row's name")
    entry = gid(NUMBER["Acceptance criteria"])
    assert retired.out.splitlines()[-1] == (f'next: write another active name of {entry} in place of "Acceptance '
                                            f"criteria\" as the name of its row at "
                                            f"{NAMES}:{row_line(repo, 'Acceptance criteria')}"), retired.out


def test_ac445_a_drafted_restore_ends_with_the_commit_of_its_line_and_the_moves_notice_follows(world):
    remote, clone = decisions_fixture(world)
    drafted = ok(world.tessr(clone, "ledger", "restore", "DEC-3"), "restore, drafted")
    lines = drafted.out.splitlines()
    assert lines[-2].startswith("drafted in .tessera/moves (not committed): restore\tDEC-3"), drafted.out
    assert lines[-1] == ('next: git add .tessera/moves && git commit -m "Restore DEC-3" && git push origin main'), \
        drafted.out
    world.git(clone, "add", ".tessera/moves")
    world.git(clone, "commit", "-q", "-m", "Restore DEC-3")
    world.git(clone, "push", "-q", "origin", "main")
    status = ok(world.tessr(clone, "status"), "status")
    assert status.out.splitlines()[-2:] == [MOVES.format(count="1 line"), "  next: tessr sync --plan"], status.out
    checked = world.tessr(clone, "check")
    assert f"tessr: {MOVES.format(count='1 line')}" in checked.out.splitlines() and checked.code == 0, checked.out
    assert world.tessr(clone, "check", "--json").json()["moves"] == {"count": 1}
    write_lf(clone / "notes.md", "# Notes\n")
    world.git(clone, "add", "notes.md")
    hooked = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=clone, env=world.env,
                         capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    assert hooked.returncode == 0 and hooked.stdout.splitlines()[-2:] == [
        f"tessr: {MOVES.format(count='1 line')}", "  next: tessr sync --plan"], hooked.stdout + hooked.stderr
    world.git(clone, "reset", "-q", "notes.md")
    ok(world.tessr(clone, "sync"), "sync")
    assert "notice[moves]" not in world.tessr(clone, "status").out
    assert "moves" not in world.tessr(clone, "check", "--json").json()
    world.git(clone, "checkout", "-q", "-b", "side")
    ok(world.tessr(clone, "retire", "DEC-5", "--force"), "retire, drafted on a branch")
    world.git(clone, "add", ".tessera/moves")
    world.git(clone, "commit", "-q", "-m", "Retire DEC-1")
    assert "notice[moves]" not in world.tessr(clone, "status").out, "a line before its branch lands is no such line"


def test_ac352_a_move_that_frees_no_number_says_so_and_its_plan_says_what_it_would_write(world):
    _, clone = decisions_fixture(world)
    head = world.git(clone, "rev-parse", "HEAD")
    planned = ok(world.tessr(clone, "setup", "horizon", head, "--plan"), "horizon --plan")
    assert planned.out.splitlines()[:2] == [f"the horizon {head[:12]} would free no number",
                                            "would write the working-tree configuration"], planned.out
    moved = ok(world.tessr(clone, "setup", "horizon", head), "horizon")
    assert moved.out.splitlines()[:2] == [f"the horizon {head[:12]} frees no number",
                                          "wrote the working-tree configuration (not committed)"], moved.out
