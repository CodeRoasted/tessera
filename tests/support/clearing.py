"""AC-354's fixture, and a clear run as a person runs it (ADR-13.2): `tessr setup clear` answered `y` at a terminal, then its
`next:` line run by a shell."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from support.question import at_a_console
from support.recovery import next_line, shell
from support.view import ok
from support.world import Result, write_lf

CONFIGURATION = ".tessera/registries.toml"
HOOKS = ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite")
QUESTION = "Clear Tessera from this clone? [y/N]"
CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"

[global]
key = "lexicon"
prefix = "TERM"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
USER_LINE = "My own line, outside Tessera's block."


@dataclass(frozen=True)
class Installed:
    """`remote`, None in Local mode, where the Ledgers are kept in `a`; the clone `a`, and its horizon `s1` after `s0`."""

    remote: Path | None
    a: Path
    s0: str
    s1: str

    @property
    def store(self) -> Path:
        return self.remote or self.a


def land(world, installed: Installed, message: str) -> str:
    world.git(installed.a, "add", "-A")
    world.git(installed.a, "commit", "-q", "--no-verify", "-m", message)
    if installed.remote:
        world.git(installed.a, "push", "-q", "origin", "main")
    return world.git(installed.a, "rev-parse", "HEAD")


def installed(world, local: bool = False) -> Installed:
    """`adr`, ADR-1 to ADR-5, of which ADR-3 is retired with its file kept and ADR-4 recorded removed; `plan`, which gave
    PLN-1 to PLN-3, none of them landed; the name `Gate`; the agents' files and the hooks; a line of the user's."""
    a = world.repo("a")
    world.clones.append(a)
    write_lf(a / "CLAUDE.md", "# Acme\n")
    s0 = world.commit_all(a, "S0")
    remote = None
    if not local:
        remote = world.bare()
        world.git(a, "remote", "add", "origin", str(remote))
    (a / "docs/adr").mkdir(parents=True)
    for number in range(1, 6):
        write_lf(a / f"docs/adr/ADR-{number}.md", f"# ADR-{number} — Decision {number}\n")
    write_lf(a / "docs/lexicon.md", "# Names\n\n| Name | Aliases |\n|---|---|\n")
    s1 = world.commit_all(a, "S1: the documents")
    fixture = Installed(remote, a, s0, s1)
    (a / f"docs/adr/ADR-{4}.md").unlink()
    world.write_config(a, CONFIG + f'\n[horizon]\nstart = "{s1}"\n', "" if local else "origin")
    land(world, fixture, "configuration, and ADR-4 deleted")
    if remote:
        world.git(a, "remote", "set-head", "origin", "main")
        world.git(a, "branch", "-q", "--set-upstream-to", "origin/main")
    for argv in (("setup", "converge"), ("retire", "--now", "ADR-3", "--force", "--reason", "done"),
                 ("mint", "lexicon", "Gate"), ("setup", "agents", "--edit", "CLAUDE.md"), ("setup", "hooks"),
                 ("mint", "plan", "One", "--also", "Two", "--also", "Three")):
        ok(world.tessr(a, *argv), " ".join(argv))
    world.git(a, "clean", "-qfd", "docs/plan")
    with open(a / "CLAUDE.md", "a", encoding="utf-8", newline="\n") as handle:
        handle.write(USER_LINE + "\n")
    land(world, fixture, "the agents' files, a name, and a line of the user's")
    return fixture


def clear(world, repo: Path, typed: str = "y\n") -> Result:
    """`tessr setup clear` in `repo`, `typed` at its question."""
    return at_a_console(world, repo, "setup", "clear", typed=typed)


def cleared(world, repo: Path) -> Result:
    """The clear answered `y`, and landed by the line that it prints; what it printed."""
    told = ok(clear(world, repo), "the clear")
    shell(world, repo, next_line(told.out))
    return told
