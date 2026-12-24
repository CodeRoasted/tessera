"""AC-37 on the commands that plan: every `--plan` the command line takes, and the read verbs, leave the working tree,
the index and every ref as they were."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import local_repo_with, write_lf
from tessr.doors import cli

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
EXTRA = """
[registries.{key}]
prefix = "{prefix}"
title = "{key}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""
WITHDRAWN = EXTRA.format(key="memos", prefix="MEMO")
UNCONVERGED = EXTRA.format(key="tasks", prefix="TASK")
ANCHORED = """
[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
FILES = {
    "docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## Old {#rule}\n\nThe old rule.\n",
    "docs/notes/NOTE-2.md": "# NOTE-2 — Second\n\n## Kept {#kept}\n\nKept.\n\n## Plain\n\nNo label.\n",
    "docs/notes/NOTE-3.md": "# NOTE-3 — Third\n\nA file that moves.\n",
    "docs/notes/NOTE-4.md": "# NOTE-4 — Fourth\n\nA retired one.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Name | Meaning |\n|---|---|\n| Ledger | The list of the numbers. |\n"
                       "| Roll | The list of the readers. |\n",
    "docs/plan.md": "# Plan\n\nSee NOTE-1.rule for the rule.\n",
    "docs/rest.md": "# Rest\n\nSee NOTE-2.kept for the rest.\n",
    "docs/names.md": "# Names\n\nThe Roll is read first.\n",
    "guides/first.md": "# First guide\n\nA guide.\n",
    "views.toml": 'schema = 1\n\n[views.all]\ninclude = ["*"]\n',
}
READS = [("status",), ("status", "notes"), ("resolve", "NOTE-2"), ("resolve", "NOTE-2", "--tree", "staged"),
         ("brief", "NOTE-2"), ("brief", "Ledger"), ("find", "notes", "Kept"), ("explain", "bound"), ("setup", "validate"),
         ("setup", "validate", "--worktree"), ("system", "graph")]
MIGRATE = {"registry migrate notes": "+## Plain {#plain}"}
PLANS = {
    "find notes Kept": "4 content",
    "setup converge": "would create ledger tasks",
    "setup agents": "would write AGENTS.md",
    "setup detect": "+++ b/.tessera/registries.toml",
    "setup declare guides --key guides --prefix GD": "+[registries.guides]",
    "setup horizon HEAD~1": "would write the working-tree configuration",
    "setup clear": "delete refs/tessera/alloc/notes",
    "mint notes Another": "would mint NOTE-5",
    "mint lexicon Counter": "would bind into lexicon",
    "adopt docs/notes/draft.md": "would adopt NOTE-5",
    "retire NOTE-2 --force": "would retire NOTE-2",
    f"retire TERM-{1} --force": f"would retire TERM-{1}",
    "sync": "would record move NOTE-3",
    "fix": "+See NOTE-2.held",
    "fix renumber NOTE-1.rule=NOTE-1": "+See NOTE-1 for",
    "fix confirm NOTE-1.rule": "would append to .tessera/moves",
    "fix name": "+The Register",
    "registry move notes --path docs/records": '+path = "docs/records"',
    "ledger reset notes": "reset notes",
    "ledger purge memos": "delete refs/tessera/alloc/memos",
    "ledger restore NOTE-4": "restore NOTE-4: retired -> active",
    "kb export all": "shown:",
}
"""Each plan, without its `--plan`, and words of its answer that show it had something to do."""
DRAFTING = {"draft stop": "would grant", "sync": "would grant"}
LEFT = {("fix", "--plan"): 1}
"""The exit of a plan that leaves a finding: `tessr fix` leaves the changed section to a choice."""
NEW_REPOSITORY = {"init": "would "}
HELD_ELSEWHERE = {"system fetch"}
"""Its plan has something to say only with a remote: `test_ac288_system_fetch_only_fetches`."""


def state(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def answer_and_write_nothing(world, repo: Path, commands: list[tuple[tuple[str, ...], str]]) -> None:
    """Each of `commands`, run in turn, answers with the words given beside it and leaves the repository as it was: a
    refused plan, or one with nothing to do, would prove nothing."""
    before, wrote, idle = state(world, repo), [], []
    for argv, words in commands:
        answered = world.tessr(repo, *argv)
        if answered.code != LEFT.get(argv, 0) or words not in answered.out:
            idle.append((" ".join(argv), f"exit {answered.code}\n{answered.out}{answered.err}"))
        after = state(world, repo)
        if after != before:
            wrote.append((" ".join(argv), str([key for key in before if after[key] != before[key]])))
        before = after
    assert wrote == [], f"commands that only read or plan wrote: {wrote}"
    assert idle == [], f"commands that had nothing to say, so prove nothing: {idle}"


def planned(plans: dict[str, str]) -> list[tuple[tuple[str, ...], str]]:
    return [((*command.split(), "--plan"), words) for command, words in plans.items()]


def test_the_plans_and_the_reads_of_a_repository_answer_and_write_nothing(world):
    # refs: AC-37
    """One repository in which each plan has something to do: a Registry declared and not converged, one withdrawn, a
    cited section that changed, one whose label changed, a file that moved, a retired entry, a retired name still
    cited, a draft of no entry, a file edited and not staged."""
    repo = local_repo_with(world, FILES, REGISTRIES + WITHDRAWN, adopt=("docs/notes",))
    ok(world.tessr(repo, "retire", "--now", "NOTE-4", "--force", "--reason", "done"), "retire NOTE-4")
    ok(world.tessr(repo, "retire", "--now", "--name", "Roll", "--by", "Register"), "retire Roll")
    write_lf(repo / "docs/lexicon.md", FILES["docs/lexicon.md"].replace("| Roll |", "| Register |"))
    world.git(repo, "mv", "docs/notes/NOTE-3.md", "docs/notes/moved-3.md")
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — First\n\n## New {#rule}\n\nA rule written again.\n")
    write_lf(repo / "docs/notes/NOTE-2.md", FILES["docs/notes/NOTE-2.md"].replace("{#kept}", "{#held}"))
    declared = REGISTRIES + UNCONVERGED
    world.write_config(repo, declared + ANCHORED, remote="")
    anchored = (repo / ".tessera/registries.toml").read_text("utf-8")
    world.write_config(repo, declared, remote="")
    world.commit_all(repo, "a section, a label, a file, a name and two registries change")
    configuration = (repo / ".tessera/registries.toml").read_text("utf-8")
    write_lf(repo / ".tessera/registries.toml", anchored)
    answer_and_write_nothing(world, repo, planned(MIGRATE))
    write_lf(repo / ".tessera/registries.toml", configuration)
    write_lf(repo / "docs/notes/draft.md", "# A draft\n\nOf no entry.\n")
    write_lf(repo / "docs/plan.md", FILES["docs/plan.md"] + "\nNot staged.\n")
    answer_and_write_nothing(world, repo, [*((argv, "") for argv in READS), *planned(PLANS)])


def test_the_plans_of_a_drafting_branch_grant_nothing(world):
    # refs: AC-37
    repo = local_repo_with(world, FILES, REGISTRIES, adopt=("docs/notes",))
    world.git(repo, "switch", "-q", "-c", "work")
    ok(world.tessr(repo, "draft", "start"), "draft start")
    ok(world.tessr(repo, "mint", "notes", "Drafted"), "a drafted mint")
    answer_and_write_nothing(world, repo, planned(DRAFTING))


def test_the_plan_of_the_first_configuration_writes_nothing(world):
    # refs: AC-37
    repo = world.repo("fresh")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-first.md", "# First\n\nA decision.\n")
    world.commit_all(repo, "a document")
    answer_and_write_nothing(world, repo, planned(NEW_REPOSITORY))


def planning(parser, name: str = "") -> set[str]:
    """Each command under `parser` that takes `--plan`, by its whole name."""
    found = {name} if any("--plan" in action.option_strings for action in parser._actions) else set()
    return found.union(*(planning(child, f"{name} {word}".strip())
                         for word, child in (getattr(parser, "commands", None) or {}).items()))


def test_no_command_that_takes_a_plan_is_left_out_of_these_tests():
    takes = planning(cli._parser())
    run = [*MIGRATE, *PLANS, *DRAFTING, *NEW_REPOSITORY]
    named = {max((name for name in takes if f"{command} ".startswith(f"{name} ")), key=len) for command in run}
    assert len(takes) > 20 and sorted(takes - named - HELD_ELSEWHERE) == []
