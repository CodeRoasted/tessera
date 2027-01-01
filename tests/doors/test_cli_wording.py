"""AC-385 (ADR-26.2.24.5, RUL-167.2): the wording of a refusal says one thing, and names the template, the tree, the list
and the column it means.

- `E-ENTRY-UNREGISTERED` above the view says, before a fetch, that the number may have been granted since, and after
  one that it was never allocated, never both;
- `setup detect` names both templates for a file another template numbers (tests/registries/test_entries.py,
  AC-174's fixture);
- `fix --plan`'s configuration line names the working tree as a sentence names it;
- the `offset` refusal of `/v1/brief` names every list `list` takes (tests/engine/test_bounds.py);
- `--alias` on a Global registry with no aliases column is `E-CLI-USAGE`, and `E-MINT-NO-TABLE` names the column."""

from __future__ import annotations

from pathlib import Path

from support.check import offline
from support.paste import paste_defects
from support.view import ok
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "wording"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
BEFORE = "DEC-9 stands above this clone's ledger view at counter 2, so it may have been granted since the last fetch"
AFTER = ("still above after the fetch, it was never allocated: claim it with tessr adopt docs/adr/DEC-9.md --plan, or "
         "rename it")


def above(world) -> Path:
    """A clone of a remote whose `adr` Ledger grants DEC-1 and DEC-2, its view at counter 2, its working tree holding
    `docs/adr/DEC-9.md` committed, a number no clone was granted: a commit is judged with the lazy fetch (ADR-26.2.8),
    which the staged tree never runs."""
    remote = world.seeded_remote(REGISTRIES)
    minter = world.clone(remote, "minter")
    for title in ("One", "Two"):
        ok(world.tessr(minter, "mint", "adr", title), f"mint {title}")
    world.commit_all(minter, "two decisions")
    world.git(minter, "push", "-q", "origin", "main")
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    write_lf(clone / "docs/adr/DEC-9.md", "# DEC-9 — Nine\n\nBody.\n")
    world.commit_all(clone, "DEC-9, never granted")
    return clone


def unregistered(world, clone: Path) -> dict:
    judged = world.tessr(clone, "check", "--tree", "HEAD", "--json").json()
    (found,) = [error for error in judged["errors"] + judged.get("unfinished", [])
                if error["code"] == "E-ENTRY-UNREGISTERED"]
    return found


def test_ac385_above_the_view_a_finding_says_one_thing_before_and_after_the_fetch(world):
    clone = above(world)
    with offline(world, clone):
        before = unregistered(world, clone)
    assert before["message"].endswith(f"; {BEFORE}"), before
    assert before["next"] == "tessr system fetch && tessr check --tree HEAD --fetched", before
    assert "never granted" not in " ".join(before[key] for key in ("message", "expected", "found", "next")), before
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    after = unregistered(world, clone)
    assert after["message"].endswith(f"; {AFTER}"), after
    assert "may have been granted" not in " ".join(after[key] for key in ("message", "expected", "found", "next")), \
        after
    assert paste_defects(after["next"]) == [], after["next"]


HISTORY = "\n[citations]\nhistory = [\"docs/history/**\"]\n"


def test_ac385_fix_plan_names_the_working_tree(world):
    """A working tree that drops `citations.history`'s pattern is judged by its own configuration (ADR-8.2): `fix --plan`'s
    configuration line names it, and the key it changes."""
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": "# DEC-1 — One\n\nBody.\n",
                                   "docs/history/v1.md": "# History\n\nOnce DEC-1.\n"}, REGISTRIES + HISTORY,
                           adopt=("docs/adr",))
    world.write_config(repo, REGISTRIES + HISTORY.replace('["docs/history/**"]', "[]"), remote="")
    planned = world.tessr(repo, "fix", "--plan")
    configuration = next(line for line in planned.out.splitlines() if line.startswith("configuration: "))
    assert configuration == "configuration: worktree (changes citations.history)", planned.out
    assert "worktree tree" not in planned.out + planned.err, planned.out


GLOBAL = """
[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""


def test_ac385_an_alias_with_no_aliases_column_is_a_usage_refusal(world):
    repo = local_repo_with(world, {"docs/lexicon.md": "# Names\n\n| Name | Meaning |\n|---|---|\n"},
                           REGISTRIES + GLOBAL)
    refused = world.tessr(repo, "mint", "lexicon", "Name", "--alias", "Other")
    lines = refused.err.splitlines()
    assert lines[0].startswith("tessr: error[E-CLI-USAGE]: --alias: [global.rows] declares no aliases column, so a "
                               "name has no place for an alias; "), refused.err
    assert lines[-1] == "  next: mint the name without --alias, or declare aliases under [global.rows]", refused.err


def test_ac385_no_table_names_the_aliases_column_it_lacks(world):
    declared = GLOBAL.replace('column = "Name"\n', 'column = "Name"\naliases = "Aliases"\n')
    repo = local_repo_with(world, {"docs/lexicon.md": "# Names\n\n| Name | Meaning |\n|---|---|\n"},
                           REGISTRIES + declared)
    refused = world.tessr(repo, "mint", "lexicon", "Name", "--alias", "Other", "--json").error()
    assert (refused["code"], refused["expected"]) == ("E-MINT-NO-TABLE", "a table whose header holds the column Aliases"), \
        refused
    assert "the column an aliases column" not in refused["expected"]
