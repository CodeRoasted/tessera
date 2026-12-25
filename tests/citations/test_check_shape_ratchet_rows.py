"""AC-592 on a table row: under `enforce = "new"`, `max_bytes` judges an old row against the larger of the cap and its
size at the baseline (ADR-21.2). A table row is an Entry of one line, its size the bytes of that line without its line
ending (AC-591), and `max_bytes` is the one cap its Registry takes. The history is AC-592's: P, whose rows ROW-1 of 100
bytes and ROW-2 of 60 stand on each side of the cap, then B, the shape with `max_bytes = 80` on new entries."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import names, names_no_baseline
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "ratchet-rows"

[registries.tasks]
prefix = "ROW"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"
"""
SHAPE = """
[registries.tasks.shape]
enforce = "new"
max_bytes = 80
"""
TASKS = "docs/tasks.md"
HEAD = "# Tasks\n\n| ID | Title |\n|---|---|\n"
FIRST_ROW_LINE = 5


def row(number: int, size: int) -> str:
    """The table row of `ROW-<number>`, its line of exactly `size` bytes without its line ending."""
    start = f"| ROW-{number} | "
    text = start + "t" * (size - len(start) - 2) + " |"
    assert len(text.encode("utf-8")) == size
    return text


def table(*sizes: int) -> str:
    """The file holding ROW-1, ROW-2, ... of `sizes` bytes each."""
    return HEAD + "".join(row(number, size) + "\n" for number, size in enumerate(sizes, 1))


def ratchet(world) -> Path:
    """P, then B on it."""
    repo = local_repo_with(world, {TASKS: table(100, 60)}, registries=REGISTRIES, name="ratchet-rows")
    world.write_config(repo, REGISTRIES + SHAPE, remote="")
    world.commit_all(repo, "B: the tasks shape and its cap, on new entries")
    return repo


def staged(world, repo: Path, text: str) -> tuple[int, list[dict], str]:
    write_lf(repo / TASKS, text)
    world.git(repo, "add", "-A")
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return result.code, payload["errors"], result.out


def refused_at(errors: list[dict], number: int) -> bool:
    """Whether the one finding is the byte cap's, at the line of `ROW-<number>`."""
    return [error["code"] for error in errors] == ["E-SHAPE-BYTES"] and \
        errors[0]["location"].startswith(f"{TASKS}:{FIRST_ROW_LINE + number - 1}:")


def test_ac592_an_old_table_row_over_the_cap_grown_by_one_byte_is_refused_naming_80_100_and_101(world):
    repo = ratchet(world)
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, landed.json()["errors"]) == (0, []), landed.out
    code, errors, out = staged(world, repo, table(101, 60))
    assert code == 1 and refused_at(errors, 1), out
    assert names(errors[0], "max_bytes", 80, 100, 101), out


@pytest.mark.parametrize("size", [100, 99, 81], ids=["rewritten", "shrunk", "shrunk-to-81"])
def test_ac592_an_old_table_row_within_its_size_at_the_baseline_passes_over_the_cap(world, size):
    """The row's bytes change in each case, so each is judged: at its size at the baseline, and shrunk by 1 and 19."""
    repo = ratchet(world)
    text = table(size, 60).replace("t |", "u |", 1)
    assert text != table(100, 60)
    code, errors, out = staged(world, repo, text)
    assert (code, errors) == (0, []), out


def test_ac592_an_old_table_row_below_the_cap_at_the_baseline_takes_the_plain_cap(world):
    repo = ratchet(world)
    code, errors, out = staged(world, repo, table(100, 81))
    assert code == 1 and refused_at(errors, 2), out
    assert names(errors[0], "max_bytes", 80, 81) and names_no_baseline(errors[0], 60, 100), out


def test_ac592_a_new_table_row_takes_the_plain_cap_naming_no_size_at_the_baseline(world):
    repo = ratchet(world)
    title = row(3, 81).split(" | ")[1].removesuffix(" |")
    minted = world.tessr(repo, "mint", "tasks", title, "--json")
    assert minted.code == 0, minted.out
    code, errors, out = staged(world, repo, table(100, 60, 81))
    assert code == 1 and refused_at(errors, 3), out
    assert names(errors[0], "max_bytes", 80, 81) and names_no_baseline(errors[0], 60, 100), out
