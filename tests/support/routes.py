"""A printed `next:` line run as its reader runs it (ADR-26.2.24.7): each clause's command line in turn, the whole
clause when it starts with a command word, else the text after its last `: ` outside quotes when that starts with
one; a clause of words runs nothing. An adoption is named by its plan, which grants nothing: a command line that ends
on `tessr adopt <operands> --plan` is followed by the apply the plan's own last `next:` prints, as a reader who read
the plan runs it, so a clause after it (`then, once adopted: tessr init`) finds the documents adopted."""

from __future__ import annotations

import subprocess
from typing import Callable

from support.paste import judge

ADOPTION_PLAN = "tessr adopt "


def command_lines(line: str) -> list[str]:
    """The command line of each clause of `line`, in order; a clause of words names none."""
    module = judge()
    out = []
    for clause in module.clauses(line):
        plain = module.unquoted(clause)
        if module.starts_a_command(clause):
            out.append(clause)
        elif ": " in plain and module.starts_a_command(clause[plain.rindex(": ") + 2:]):
            out.append(clause[plain.rindex(": ") + 2:])
    return out


def _apply(printed: str) -> str | None:
    """The apply an adoption's plan names as its last `next:`, None when it names none."""
    lines = [text.strip()[len("next: "):] for text in printed.splitlines() if text.strip().startswith("next: ")]
    return lines[-1] if lines and lines[-1].startswith(ADOPTION_PLAN) and "--plan" not in lines[-1].split() else None


def run_route(line: str, run: Callable[[str], subprocess.CompletedProcess]) -> subprocess.CompletedProcess:
    """Each command line of `line` run in turn by `run`, which runs one command line with `sh` where the test runs
    it; after one that ends on an adoption's plan, the apply that plan prints. The first that exits other than 0
    ends the route. The answer joins every run's standard output and standard error, its exit the last run's."""
    ran: list[subprocess.CompletedProcess] = []
    for command in command_lines(line):
        ran.append(run(command))
        if ran[-1].returncode != 0:
            break
        last = command.split(" && ")[-1]
        apply = _apply(ran[-1].stdout) if last.startswith(ADOPTION_PLAN) and last.endswith(" --plan") else None
        if apply is not None:
            ran.append(run(apply))
            if ran[-1].returncode != 0:
                break
    assert ran, f"no command line in the next: line {line!r}"
    return subprocess.CompletedProcess(ran[-1].args, ran[-1].returncode, "".join(item.stdout for item in ran),
                                       "".join(item.stderr for item in ran))
