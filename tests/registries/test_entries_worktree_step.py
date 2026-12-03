"""AC-383 (ADR-8.2): the working tree is judged from `HEAD` to its bytes in one step, as `git commit -a` records it. A
move the index holds, then an edit it does not, is no two steps: the Entry is `E-ENTRY-UNBOUND` in the working tree
as in the commit `git commit -a` makes, and the `next:` names the order that passes, the move committed alone first.

The fixture binds `ADR-1` at its file under `docs/adr` in Local mode, its hooks installed by `tessr setup hooks`, and each
commit runs through that hook with a `tessr` on `PATH` that runs this checkout (`shim`)."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "moving"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
ENTRY = "ADR-1"
OLD, NEW = f"docs/adr/{ENTRY}.md", f"docs/adr/{ENTRY}-one.md"
TEXT = "# One\n\nThe first decision, its body long enough to be a document.\nA second line.\n"
REWRITTEN = "# One\n\nAnother body entirely, written again from the start.\n"
ORDER_NEXT = ('to keep the move git proves, commit it alone, then the edit: git commit -m "Move ADR-1"; to bind it to '
              "the new path instead: tessr relink ADR-1 docs/adr/ADR-1-one.md")


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def moved(world, tmp_path: Path, edit: bool = True) -> Path:
    """`ADR-1` bound at `OLD`, hooks installed; `git mv OLD NEW` staged, then, with `edit`, `NEW` rewritten on the
    disk and not staged."""
    repo = local_repo_with(world, {OLD: TEXT}, REGISTRIES, "moving", adopt=("docs/adr",))
    hooks = world.tessr(repo, "setup", "hooks", env=shim(tmp_path))
    assert hooks.code == 0, shown(hooks)
    world.git(repo, "add", "-A")
    committed(world, repo, tmp_path, "commit", "-q", "-m", "ADR-1")
    world.git(repo, "mv", OLD, NEW)
    if edit:
        write_lf(repo / NEW, REWRITTEN)
    return repo


def committed(world, repo: Path, tmp_path: Path, *argv: str):
    """`git <argv>` through the commit hook; the completed process."""
    return run_bounded(["git", *argv], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def unbound(result) -> list[str]:
    """The `next:` of each `E-ENTRY-UNBOUND` of ADR-1 in a text output."""
    lines = result.err.splitlines() if hasattr(result, "err") else result.stderr.splitlines()
    return [lines[at + 1].removeprefix("  next: ") for at, line in enumerate(lines)
            if line.startswith(f"tessr: error[E-ENTRY-UNBOUND]: {OLD}: ADR-1 is unbound")]


def test_ac383_the_working_tree_reports_the_move_and_the_edit_as_commit_a_does(world, tmp_path):
    repo = moved(world, tmp_path)
    checked = world.tessr(repo, "check")
    assert checked.code == 1 and "✓ 0 findings" not in checked.out, shown(checked)
    assert unbound(checked) == [ORDER_NEXT], shown(checked)
    hooked = committed(world, repo, tmp_path, "commit", "-a", "-m", "Move and edit ADR-1")
    assert hooked.returncode != 0 and "E-ENTRY-UNBOUND" in hooked.stderr, hooked.stdout + hooked.stderr


def test_ac383_the_order_the_next_names_passes_and_binds_the_entry_at_its_new_path(world, tmp_path):
    repo = moved(world, tmp_path)
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0, shown(staged)
    first = committed(world, repo, tmp_path, "commit", "-m", "Move ADR-1")
    assert first.returncode == 0, first.stdout + first.stderr
    second = committed(world, repo, tmp_path, "commit", "-am", "Edit ADR-1")
    assert second.returncode == 0, second.stdout + second.stderr
    resolved = world.tessr(repo, "resolve", "ADR-1", "--json")
    assert resolved.code == 0 and resolved.json()["path"] == NEW, shown(resolved)


def test_ac383_the_staged_move_alone_passes(world, tmp_path):
    repo = moved(world, tmp_path, edit=False)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
