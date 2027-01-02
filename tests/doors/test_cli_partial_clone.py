"""In a partial clone, a command that gives a number, or writes, is refused before it does anything (RUL-62, ADR-29.2.5).
Which commands write is one list, the one by which a blank is refused, which `test_cli_blank.py` reads whole."""

from __future__ import annotations

from support.filtered import Traced, clone_of_git, refs_of, restart, team, work_of
from support.world import write_lf

REFUSED = {"gives a number": ("mint", "adr", "Of the clone"), "gives one to a file": ("adopt", "docs/adr/loose.md"),
           "validates a draft": ("draft", "stop", "--plan"), "plans on a Ledger": ("ledger", "reset", "adr", "--plan"),
           "writes in the working tree": ("fix",), "writes in `.git` alone": ("setup", "hooks")}


def test_a_command_that_gives_a_number_or_writes_is_refused_and_changes_nothing(world):
    # refs: AC-638, AC-636, RUL-62, ADR-29.2.5
    """The clone lacks an old picture alone, which no command reads."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:limit=1k")
    write_lf(repo / "docs/adr/loose.md", "# Loose\n\nOf no number.\n")

    def held() -> tuple:
        git = repo / ".git"
        return refs_of(world, remote, repo), work_of(world, repo), (git / "config").read_bytes(), sorted((git / "hooks").iterdir())

    before, traced, bad = held(), Traced(world), []
    for what, argv in REFUSED.items():
        if not restart(answer := world.tessr(repo, *argv, env=traced.env)):
            bad.append(f"{what}: exit {answer.code}: {(answer.out + answer.err)[:200]}")
        if (now := held()) != before:
            bad.append(f"{what}: it changed a ref of Tessera's, a file, a hook or a setting")
            before = now
    assert bad == [], "\n".join(bad)
    assert traced.fetches() == []
