"""AC-290's tense of a plan and of its write (ADR-26.2.24.9): `would rewrite` under `--plan`, `rewrote` after the
write, `would append` and `appended`, and the two outputs equal once read in one tense."""

from __future__ import annotations

import difflib

WRITE_ONLY = ("wrote ", "staged ", "deleted ")
"""The lines a write adds that its plan never prints: the files it wrote, staged or deleted."""
PLAN_ONLY = "configuration: "
"""The line a plan ends with that its write never prints: the configuration the plan read, which AC-290 does not
compare."""


def assert_plan_then_write(plan: str, written: str) -> None:
    """`plan`, a command's output under `--plan`, holds a `would rewrite` line and no line starting `rewrites ` or
    `rewrote `; `written`, its output after the write, holds a `rewrote` line and no `would`; and the two are equal
    once `would rewrite` is read for `rewrote`, `would append` for `appended` (and `fix renumber`'s `would record` for
    `recorded`, by the same rule), the write's `wrote`, `staged` and
    `deleted` lines are left out, and the plan's `configuration:` line."""
    planned, wrote = plan.splitlines(), written.splitlines()
    assert any(" would rewrite " in f" {line}" for line in planned), f"the plan holds no would rewrite line:\n{plan}"
    present = [line for line in planned if line.startswith(("rewrites ", "rewrote "))]
    assert present == [], f"the plan states a write it did not make:\n{present}\n{plan}"
    assert any(line.startswith("rewrote ") for line in wrote), f"the write holds no rewrote line:\n{written}"
    conditional = [line for line in wrote if "would" in line]
    assert conditional == [], f"the write says would:\n{conditional}\n{written}"
    read = [line.replace("would rewrite ", "rewrote ", 1).replace("would append ", "appended ", 1)
            .replace("would record ", "recorded ", 1) for line in planned if not line.startswith(PLAN_ONLY)]
    kept = [line for line in wrote if not line.startswith(WRITE_ONLY)]
    if read != kept:
        delta = "\n".join(difflib.unified_diff(read, kept, "plan, read in the past tense", "write, its own lines kept",
                                                lineterm=""))
        raise AssertionError(f"the plan, read in the past tense, is not the write:\n{delta}\n--- the plan as printed:\n"
                             f"{plan}\n--- the write as printed:\n{written}")
