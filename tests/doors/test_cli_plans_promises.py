"""AC-37 on the commands that plan: every `--plan` and every read verb that answers leaves the working tree, the index
and every ref as they were."""

from __future__ import annotations

from pathlib import Path

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "plans"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "TERM"
title = "Lexicon"

[global.rows]
on = "table"
column = "Name"
"""
FILES = {
    "docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## Old {#rule}\n\nThe old rule.\n",
    "docs/notes/NOTE-2.md": "# NOTE-2 — Second\n\n## Kept {#kept}\n\nKept.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Name | Meaning |\n|---|---|\n| Ledger | The list of the numbers. |\n",
    "docs/plan.md": "# Plan\n\nSee NOTE-1.rule for the rule.\n",
    "guides/first.md": "# First guide\n\nA guide.\n",
}
READS = [("status",), ("status", "notes"), ("resolve", "NOTE-2"), ("resolve", "NOTE-2", "--tree", "staged"),
         ("brief", "NOTE-2"), ("brief", "Ledger"), ("find", "notes", "Kept"), ("explain", "bound"), ("setup", "validate"),
         ("setup", "validate", "--worktree"), ("system", "graph")]
PLANS = [("find", "notes", "Kept", "--plan"), ("setup", "converge", "--plan"), ("setup", "agents", "--plan"),
         ("setup", "detect", "--plan"), ("setup", "declare", "guides", "--key", "guides", "--prefix", "GD", "--plan"),
         ("setup", "horizon", "HEAD", "--plan"), ("setup", "clear", "--plan"), ("mint", "notes", "Third", "--plan"),
         ("mint", "lexicon", "Counter", "--plan"), ("adopt", "docs/notes/draft.md", "--plan"),
         ("retire", "NOTE-2", "--force", "--plan"), ("retire", "TERM-1", "--force", "--plan"),
         ("sync", "--plan"), ("fix", "renumber", "NOTE-1.rule=NOTE-1", "--plan"),
         ("fix", "confirm", "NOTE-1.rule", "--plan"), ("registry", "move", "notes", "--path", "docs/records", "--plan"), ("ledger", "reset", "notes", "--plan")]


def state(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def faults_of(world, repo: Path, commands: list[tuple[str, ...]]) -> tuple[list[str], list[tuple[str, str]]]:
    """Of `commands`, run in turn: those that changed the repository, and those that did not answer, each with why."""
    before, wrote, unanswered = state(world, repo), [], []
    for argv in commands:
        answered = world.tessr(repo, *argv)
        if answered.code != 0:
            unanswered.append((" ".join(argv), answered.err))
        after = state(world, repo)
        if after != before:
            wrote.append(f"{' '.join(argv)}: {[key for key in before if after[key] != before[key]]}")
        before = after
    return wrote, unanswered


def test_every_plan_and_every_read_answers_and_writes_nothing(world):
    # refs: AC-37
    """One repository in which each command has something to do: a cited section that changed, a draft of no entry, a
    file edited and not staged. Each command must answer, for a refused plan would prove nothing."""
    repo = local_repo_with(world, FILES, REGISTRIES, adopt=("docs/notes",))
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — First\n\n## New {#rule}\n\nA rule written again.\n")
    world.commit_all(repo, "a cited section changes title and body")
    assert faults_of(world, repo, [("registry", "migrate", "notes", "--plan")]) == ([], []), "a migration's plan"
    write_lf(repo / "docs/notes/draft.md", "# A draft\n\nOf no entry.\n")
    write_lf(repo / "docs/plan.md", FILES["docs/plan.md"] + "\nNot staged.\n")
    wrote, unanswered = faults_of(world, repo, [*READS, *PLANS])
    assert wrote == [], "commands that only read or plan wrote"
    assert unanswered == [], "commands that did not answer, so prove nothing"
