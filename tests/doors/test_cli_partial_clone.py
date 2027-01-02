"""In a partial clone, each command that gives a number, or writes in the working tree or in a Ledger, is refused before it
does anything (RUL-62, ADR-29.2.5), by what the command does: the command table says here which ones they are, so that one
added tomorrow is placed or this file fails."""

from __future__ import annotations

import re

import pytest

from support.filtered import IN_CI, clone_of_git, completed, completing, refs_of, team, work_of
from support.installed import ok
from support.world import write_lf
from tessr.doors import cli

REFUSED = {
    "init": ("--defaults",),
    "setup declare": ("docs/more", "--key", "more", "--prefix", "MORE", "--title", "More"),
    "setup detect": (),
    "setup converge": (),
    "setup agents": (),
    "setup horizon": ("origin/main",),
    "setup clear": ("--confirm", "author", "--digest", "0" * 16),
    "mint": ("adr", "Of the clone"),
    "fix": (),
    "fix renumber": ("DEC-1.1=DEC-1.2",),
    "fix confirm": ("DEC-1.1",),
    "fix name": ("Ledger", "Register"),
    "sync": (),
    "retire": ("DEC-1",),
    "adopt": ("docs/adr/loose.md",),
    "relink": ("DEC-1", "docs/adr/DEC-1.md"),
    "draft start": (),
    "draft stop": ("--digest", "0" * 16),
    "registry move": ("adr", "--path", "docs/decisions"),
    "registry migrate": ("adr",),
    "ledger reset": ("adr", "--confirm", "adr", "--digest", "0" * 16),
    "ledger purge": ("adr", "--confirm", "adr", "--digest", "0" * 16),
    "ledger restore": ("DEC-1",),
}
"""Each command that gives a number, or writes in the working tree or in a Ledger, with arguments that it takes. One that
the table has no more is not tried."""
SERVED = {"system fetch": (), "system engine status": (), "system index rebuild": (), "system engine stop": ()}
"""Those that the contract leaves working there: git's own fetch of the Ledgers, and the engine with what it keeps."""
ELSEWHERE = {
    "setup hooks": "it writes the hooks and the settings of .git alone, and the contract does not name it",
    "system identity": "it writes one ref, which is no Ledger, and the contract does not name it",
    "kb export": "a read: it is refused where `check` is, in tests/kb/test_export_canned_graphs.py",
    "kb merge": "it reads and writes knowledge base files, in no clone", "kb import": "it writes a knowledge folder",
    "system mcp": "a door that only reads", "system lsp": "a door of an editor, whose writes are the commands above",
    "system hint": "a read", "system graph": "a read", "system pre-commit": "`check`, in tests/citations/test_check_partial_clone.py",
    "system pre-merge-commit": "`check`", "system post-merge": "a read", "system post-rewrite": "a read",
    "system completion": "it prints a script", "system complete": "a read",
}
"""The other commands that the table does not call reads, each with why it is not tried here."""


def writing() -> set[str]:
    """Every command of the table that runs by itself and that the table does not call a read."""
    found = set()

    def walk(command, above: str) -> None:
        name = f"{above} {command.name}".strip()
        if not command.reads and (not command.subcommands or command.acts):
            found.add(name)
        for sub in command.subcommands:
            walk(sub, name)

    for _, listed in cli.COMMANDS:
        for command in listed:
            walk(command, "")
    return found


def test_each_command_that_may_write_is_placed():
    # refs: ADR-29.2.5
    placed = [*REFUSED, *SERVED, *ELSEWHERE]
    assert writing() - set(placed) == set(), "say whether it is refused in a partial clone: it gives a number, or writes?"
    assert len(placed) == len(set(placed)), "placed twice"


def unlike(result, line: str) -> str | None:
    """What an answer in words is where it is not the one refusal with `line`."""
    told = result.out + result.err
    codes = re.findall(r"\b(?:error|refused)\[(E-[A-Z-]+)\]", told)
    if result.code == 2 and codes == ["E-CHECK-SHALLOW"] and f"next: {line}" in told:
        return None
    return f"exit {result.code} {codes}: {told[:300]}"


@pytest.mark.parametrize("drafting", [False, True], ids=["numbers at once", "while it drafts"])
def test_each_command_that_gives_a_number_or_writes_is_refused_and_changes_nothing(world, drafting):
    # refs: AC-638, AC-636, RUL-62, ADR-29.2.5
    """With `--plan` too, where the command takes it. The clone lacks an old picture alone, which no command reads. Once the
    line has run, the same clone gives the next number."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:limit=1k")
    write_lf(repo / "docs/adr/loose.md", "# Loose\n\nOf no number.\n")
    (repo / "docs/more").mkdir()
    write_lf(repo / "docs/more/one.md", "# One more\n")
    if drafting:
        write_lf(repo / ".tessera/moves", "drafting\n")
    before = (refs_of(world, remote, repo), work_of(world, repo))
    line, bad = completing() + IN_CI, []
    for command in [name for name in REFUSED if name in writing()]:
        argv = REFUSED[command]
        words = command.split()
        takes_a_plan = "--plan" in ok(world, repo, *words, "--help").out
        bare = argv[:argv.index("--confirm")] if "--confirm" in argv else () if "--digest" in argv else argv
        for asked in ([*words, *argv], *([[*words, *bare, "--plan"]] if takes_a_plan else [])):
            if (wrong := unlike(world.tessr(repo, *asked), line)) is not None:
                bad.append(f"tessr {' '.join(asked)}: {wrong}")
            if (now := (refs_of(world, remote, repo), work_of(world, repo))) != before:
                bad.append(f"tessr {' '.join(asked)}: it changed a ref of Tessera's or a file")
                before = now
    assert bad == [], "\n".join(bad)
    completed(world, repo, line)
    minted = ok(world, repo, "mint", "adr", "Of the clone", "--json").json()["id"]
    assert re.fullmatch(r"DEC-draft-[0-9a-f]{6}-1" if drafting else "DEC-2", minted), minted


def test_the_fetch_of_the_ledgers_and_the_engine_s_commands_are_served_there(world):
    # refs: ADR-29.2.5
    """As the shipped Action runs the first one, before it asks `check`: the Ledgers never came, and git's filter would leave
    their files out."""
    remote, _ = team(world)
    repo = world.root / "partial"
    world.git(world.root, "clone", "-q", "--filter=tree:0", remote.as_uri(), str(repo))
    world.clones.append(repo)
    for command, argv in SERVED.items():
        ok(world, repo, *command.split(), *argv)
