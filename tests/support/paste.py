"""AC-39's judge of a `next:` as printed (`paste_defects`): a criterion that quotes a `next:` its fixture prints judges
the rendered line by the rules tests/doors/test_cli_next_paste.py states, every value formatted into it read as the
words it holds, never as a placeholder."""

from __future__ import annotations

import functools
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

JUDGE = Path(__file__).resolve().parents[1] / "doors" / "test_cli_next_paste.py"
"""AC-39's test module, which holds the judge."""


@functools.cache
def judge() -> ModuleType:
    """AC-39's test module, loaded once under a name of its own, registered before it runs, as its dataclasses need."""
    spec = importlib.util.spec_from_file_location("ac39_paste", JUDGE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def paste_defects(text: str, where: str = "printed") -> list[str]:
    """What AC-39's judge finds keeping the commands of the printed `next:` `text` from pasting."""
    module = judge()
    return module.paste_defects(module.Template(where, text))


def printed_nexts(err: str) -> list[str]:
    """Every `next:` a command's standard error prints, as printed, in order."""
    return [line.split("next: ", 1)[1] for line in err.splitlines() if line.startswith("  next: ")]


def grammar_defects(line: str, typed: str | None) -> list[str]:
    """How a printed `next:` line departs from the grammar, each defect named by its rule and clause; none for the
    last line of an adoption's plan, `tessr adopt <operands>` as `tessr adopt <operands> --plan` typed them."""
    if typed is not None and typed.endswith(" --plan") and typed.startswith("tessr adopt ") \
            and line == typed.removesuffix(" --plan"):
        return []
    module = judge()
    routes = module.routes_of(line)
    if line.startswith(module.CONDITIONS) and len(routes) > 1 and any(map(module.ends_on_a_command, routes)):
        return module.route_defects(line)
    return module.line_defects(line)
