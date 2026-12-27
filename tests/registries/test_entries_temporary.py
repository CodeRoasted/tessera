"""Temporary registries: AC-127 and AC-128. A temporary registry's finished entry is removed from its
file, never retired: it reads removed, `sync` records it, its number is never granted again, a citation of it is
refused in every tree, and a citation of a live temporary entry from anything meant to last is rooted: the default
cite-from policy of a temporary registry, refused `E-CITE-FROM`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.check import located, shim
from support.world import SYMLINKS, local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "temporary"

[registries.tasks]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

TASK_2 = "## ITEM-2 — Second\n\nDo the second thing.\n\n"
TASKS = ("# Tasks\n\n## ITEM-1 — First\n\nDo the first thing.\n\n" + TASK_2
         + "## ITEM-3 — Third\n\nBuilds on ITEM-1 and follows DEC-1.\n")
ADR_1 = "# DEC-1 — One\n\nThe first decision.\n"


def temporary_repo(world, registries: str = REGISTRIES, name: str = "repo") -> Path:
    """`tasks` (ITEM-1 to ITEM-3) and `adr` (DEC-1) on the default branch, every entry adopted by convergence."""
    repo = local_repo_with(world, {"docs/tasks.md": TASKS, "docs/adr/DEC-1.md": ADR_1}, registries=registries, name=name)
    rows = world.ledger_file(repo, "refs/tessera/alloc/tasks", "entries")
    assert [line.split("\t")[:3] for line in rows.splitlines()] == [
        ["1", "active", "#ITEM-1"], ["2", "active", "#ITEM-2"], ["3", "active", "#ITEM-3"]], rows
    return repo


def remove_task_2(world, repo: Path) -> str:
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "add", "docs/tasks.md")
    return world.commit_all(repo, "ITEM-2 is done")


def codes(result) -> list[str]:
    return [code for code, _ in located(result)]


def error_of(result) -> dict:
    payload = result.json()
    assert "error" in payload, f"expected an error, got {payload}"
    error = payload["error"]
    return error[0] if isinstance(error, list) else error


def ledger_rows(world, repo: Path, key: str) -> list[list[str]]:
    text = world.ledger_file(repo, f"refs/tessera/alloc/{key}", "entries") or ""
    return [line.split("\t")[:3] for line in text.splitlines()]


# -- the key (schema 6) -------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ['"temporary"', '"durable"', None])
def test_lifetime_is_temporary_or_durable(world, value):
    registries = REGISTRIES.replace('lifetime = "temporary"\n', "" if value is None else f"lifetime = {value}\n")
    repo = local_repo_with(world, {}, registries=registries)
    result = world.tessr(repo, "check", "--tree", "HEAD")
    assert (result.code, result.err) == (0, ""), f"lifetime = {value}: {result.err}"


def test_lifetime_refuses_another_value(world):
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES.replace('lifetime = "temporary"', 'lifetime = "forever"'), remote="")
    world.commit_all(repo, "configuration")
    result = world.tessr(repo, "check", "--tree", "HEAD")
    assert located(result) == [("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.tasks.lifetime")], result.err


# -- AC-127: removal ----------------------------------------------------------------------------------------

def test_ac127_a_deleted_row_is_removed_not_unbound(world):
    repo = temporary_repo(world)
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "add", "docs/tasks.md")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, staged.err) == (0, ""), f"deleting a finished row is the whole act: {staged.err}"
    sha = world.commit_all(repo, "ITEM-2 is done")
    for tree in ("HEAD", sha, "worktree", "default"):
        checked = world.tessr(repo, "check", "--tree", tree)
        assert (checked.code, checked.err) == (0, ""), f"--tree {tree}: {checked.err}"
    refused = world.tessr(repo, "resolve", "ITEM-2", "--json")
    error = error_of(refused)
    assert (refused.code, error["code"], error["location"]) == (1, "E-RESOLVE-REMOVED", "ITEM-2"), refused.out
    assert f"by commit {sha[:12]}" in error["message"], f"the refusal names the removing commit {sha}: {error}"
    assert world.tessr(repo, "resolve", "ITEM-1", "--json").json()["state"] == "bound"


def test_ac127_sync_records_the_removal_and_the_number_is_never_granted_again(world):
    repo = temporary_repo(world)
    sha = remove_task_2(world, repo)
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out
    assert synced.json()["removed"] == [{"id": "ITEM-2", "commit": sha}], synced.out
    assert ledger_rows(world, repo, "tasks") == [
        ["1", "active", "#ITEM-1"], ["2", "removed", "#ITEM-2"], ["3", "active", "#ITEM-3"]]
    assert world.ledger_file(repo, "refs/tessera/alloc/tasks", "op") == "remove 2\n"
    again = world.tessr(repo, "sync", "--json")
    assert (again.code, again.json()["removed"]) == (0, []), "a recorded removal is recorded once"
    minted = world.tessr(repo, "mint", "tasks", "Fourth", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "ITEM-4"), minted.out
    world.commit_all(repo, "ITEM-4")
    write_lf(repo / "docs/tasks.md", (repo / "docs/tasks.md").read_text("utf-8")
                                        + "\n## ITEM-2 — Second, again\n\nBack.\n")
    refused = world.tessr(repo, "adopt", "docs/tasks.md", "--json")
    assert refused.code == 1 and error_of(refused)["code"] == "E-ADOPT-NUMBER-TAKEN", refused.out
    resolve = world.tessr(repo, "resolve", "ITEM-2", "--json")
    error = error_of(resolve)
    assert (error["code"], f"by commit {sha[:12]}" in error["message"]) == ("E-RESOLVE-REMOVED", True), \
        f"a recorded removal still names its commit, by its first 12 digits: {error}"
    assert error["next"] == f"read its last text: git show {sha[:12]}^:docs/tasks.md", error


def test_ac127_a_reset_keeps_a_removed_row(world):
    repo = temporary_repo(world)
    remove_task_2(world, repo)
    assert world.tessr(repo, "sync", "--json").code == 0
    plan = world.tessr(repo, "ledger", "reset", "tasks", "--plan", "--floor", "5", "--json")
    assert plan.code == 0, plan.out
    payload = plan.json()
    assert (payload["kept"], payload["removed"], payload["released"]) == (["ITEM-1", "ITEM-3"], ["ITEM-2"], []), payload
    assert "removed, unchanged: ITEM-2" in world.tessr(repo, "ledger", "reset", "tasks", "--plan", "--floor", "5").out
    applied = world.tessr(repo, "ledger", "reset", "tasks", "--floor", "5", "--confirm", "tasks", "--digest", payload["digest"],
                          "--json")
    assert applied.code == 0, applied.out
    assert ledger_rows(world, repo, "tasks") == [
        ["1", "active", "#ITEM-1"], ["2", "removed", "#ITEM-2"], ["3", "active", "#ITEM-3"]]
    minted = world.tessr(repo, "mint", "tasks", "Sixth", "--json")
    assert minted.json()["id"] == "ITEM-6", minted.out
    assert error_of(world.tessr(repo, "resolve", "ITEM-2", "--json"))["code"] == "E-RESOLVE-REMOVED"


def test_ac127_a_citation_of_a_removed_id_in_a_task_resolves(world, tmp_path):
    """A task may cite a closed task (ADR-16.2): ITEM-2's deletion passes `check --tree staged` and the commit
    hook while ITEM-3's row cites it, before and after `sync`, and `brief ITEM-3` lists it removed, with no code."""
    repo = temporary_repo(world)
    write_lf(repo / "docs/tasks.md", TASKS.replace("Builds on ITEM-1", "Builds on ITEM-2"))
    world.commit_all(repo, "ITEM-3 cites ITEM-2")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, "").replace("Builds on ITEM-1", "Builds on ITEM-2"))
    world.git(repo, "add", "docs/tasks.md")
    seen = {}
    for tree in ("staged", "worktree"):
        checked = world.tessr(repo, "check", "--tree", tree)
        seen[tree] = (checked.code, checked.err)
    assert world.tessr(repo, "setup", "hooks").code == 0
    hooked = run_bounded(["git", "commit", "-q", "-m", "ITEM-2 is done"], cwd=repo,
                         env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    seen["commit hook"] = (hooked.returncode, hooked.stdout + hooked.stderr)
    for synced in (False, True):
        if synced:
            assert world.tessr(repo, "sync", "--json").code == 0
        for tree in ("HEAD", "worktree"):
            checked = world.tessr(repo, "check", "--tree", tree)
            seen[f"{tree}, synced {synced}"] = (checked.code, checked.err)
    assert all(verdict == (0, "") for verdict in seen.values()), \
        f"ITEM-3's row cites the removed ITEM-2 from a place the default cite-from policy admits: {seen}"
    cites = world.tessr(repo, "brief", "ITEM-3", "--json").json()["cites"]
    assert [(cited["address"], cited["state"], cited["code"]) for cited in cites] == \
        [("ITEM-2", "removed", None), ("DEC-1", "bound", None)], f"brief lists ITEM-2 removed, code null: {cites}"


IGNORE_ROOTING = ('schema = 1\n\n[[ignore]]\ncode = "E-CITE-FROM"\npath = "CHANGELOG.md"\naddress = "ITEM-2"\n'
                  'reason = "The changelog names the task it ships."\n')
IGNORE_BREAK = ('\n[[ignore]]\ncode = "E-CITE-REMOVED"\npath = "CHANGELOG.md"\naddress = "ITEM-2"\n'
                'reason = "The changelog names a shipped task."\n')


def test_ac127_a_citation_from_outside_the_policy_is_refused_until_its_own_ignore_entry(world):
    """A citation of ITEM-2 in CHANGELOG.md, whose E-CITE-FROM an ignore entry accepted, is E-CITE-REMOVED in every
    tree once ITEM-2 is removed, naming the removing commit, and stays so until an entry of its own names
    E-CITE-REMOVED: the entry that accepted the rooting does not cover its break."""
    repo = temporary_repo(world)
    write_lf(repo / ".tessera/ignore.toml", IGNORE_ROOTING)
    world.commit_all(repo, "ignore the changelog's rooting")
    write_lf(repo / "CHANGELOG.md", "# Changelog\n\n- Shipped ITEM-2.\n")
    world.commit_all(repo, "changelog")
    accepted = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()
    assert ([item["code"] for item in accepted["ignored"]], accepted["errors"]) == (["E-CITE-FROM"], []), accepted
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "add", "docs/tasks.md")
    staged = [error for error in world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
              if error["code"] != "E-IGNORE-STALE"]
    assert [(error["code"], error["location"]) for error in staged] == [("E-CITE-REMOVED", "CHANGELOG.md:3:11")], \
        f"the staged removal breaks the changelog's citation: {staged}"
    sha = world.commit_all(repo, "ITEM-2 is done")
    refusals = {}
    for synced in (False, True):
        if synced:
            assert world.tessr(repo, "sync", "--json").code == 0
        for tree in ("HEAD", "worktree", "staged"):
            errors = world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]
            refusals[f"{tree}, synced {synced}"] = [(error["code"], error["location"], f"by commit {sha[:12]}" in error["message"])
                                                    for error in errors if error["code"] != "E-IGNORE-STALE"]
    assert all(found == [("E-CITE-REMOVED", "CHANGELOG.md:3:11", True)] for found in refusals.values()), \
        f"refused in every tree, naming the removing commit {sha}: {refusals}"
    write_lf(repo / ".tessera/ignore.toml", IGNORE_ROOTING + IGNORE_BREAK)
    world.commit_all(repo, "accept the changelog's break")
    kept = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()
    assert [(item["code"], item["location"]) for item in kept["ignored"]] == [("E-CITE-REMOVED", "CHANGELOG.md:3:11")], \
        f"an ignore entry of its own names E-CITE-REMOVED: {kept}"
    assert [error["code"] for error in kept["errors"]] == ["E-IGNORE-STALE"], \
        f"the rooting's entry no longer matches a finding: the removed citation is one verdict, E-CITE-REMOVED: {kept}"


def test_ac127_a_removal_not_yet_committed_names_the_tree(world):
    repo = temporary_repo(world)
    (repo / "src").mkdir()
    write_lf(repo / "src/app.py", "# implements ITEM-2\n")
    world.commit_all(repo, "a citation from source code, before any shape")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "add", "docs/tasks.md")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    errors = [error for error in refused.json()["errors"] if error["code"] != "E-CITE-FROM"]
    assert [error["code"] for error in errors] == ["E-CITE-REMOVED"], errors
    assert "in the staged tree, not yet committed" in errors[0]["message"], errors[0]


def test_ac127_brief_of_a_removed_entry_prints_its_last_text(world):
    """`brief ITEM-2` exits 0, its node line `removed`, its text the row's text in the removing commit's first parent
    (ADR-10.2); `resolve` still refuses it."""
    repo = temporary_repo(world)
    sha = remove_task_2(world, repo)
    parent = world.git(repo, "rev-parse", f"{sha}^")
    for synced in (False, True):
        if synced:
            assert world.tessr(repo, "sync", "--json").code == 0
        text = world.tessr(repo, "brief", "ITEM-2")
        assert text.code == 0, text.err
        lines = text.out.split("\n")
        assert lines[2] == "node: ITEM-2 · tasks (Tasks) · no file in this tree · removed", lines
        head = lines.index(f"== last text, commit {parent[:12]} (removed by {sha[:12]}) ==")
        assert lines[head + 1:head + 4] == ["## ITEM-2 — Second", "", "Do the second thing."], text.out
        node = world.tessr(repo, "brief", "ITEM-2", "--json").json()["node"]
        assert (node["state"], node["text"], node["text_from"], node["removed_by"]) == (
            "removed", TASK_2[:-1], parent, sha), f"the row's range, its trailing blank line outside it, synced {synced}: {node}"
    assert error_of(world.tessr(repo, "resolve", "ITEM-2", "--json"))["code"] == "E-RESOLVE-REMOVED"


def test_ac127_brief_of_a_removed_entrys_section_reads_as_a_retired_entrys(world):
    """`brief ITEM-2.notes`, a section of the removed ITEM-2, exits 0 and prints that section's last text, as the
    brief of a retired entry's section does; ITEM-3's row citing it resolves; `resolve` still refuses it (ADR-10.2)."""
    sectioned = TASK_2.replace("Do the second thing.\n\n", "Do the second thing.\n\n### Notes\n\nMind the cache.\n\n")
    repo = temporary_repo(world)
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, sectioned).replace("Builds on ITEM-1", "Builds on ITEM-2.notes"))
    world.commit_all(repo, "ITEM-2 has notes, which ITEM-3 cites")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, "").replace("Builds on ITEM-1", "Builds on ITEM-2.notes"))
    sha = world.commit_all(repo, "ITEM-2 is done")
    parent = world.git(repo, "rev-parse", f"{sha}^")
    checked = world.tessr(repo, "check", "--tree", "HEAD")
    assert (checked.code, checked.err) == (0, ""), f"a task citing a closed task's section resolves: {checked.err}"
    text = world.tessr(repo, "brief", "ITEM-2.notes")
    assert text.code == 0, text.err
    lines = text.out.split("\n")
    head = lines.index(f"== last text, commit {parent[:12]} (removed by {sha[:12]}) ==")
    assert lines[2] == "node: ITEM-2.notes · tasks (Tasks) · no file in this tree · removed" and \
        lines[head + 1:head + 4] == ["### Notes", "", "Mind the cache."], text.out
    refused = error_of(world.tessr(repo, "resolve", "ITEM-2.notes", "--json"))
    assert (refused["code"], f"by commit {sha[:12]}" in refused["message"]) == ("E-RESOLVE-REMOVED", True), refused


def test_ac127_a_branch_holding_a_removed_row_cannot_bring_it_back(world):
    """A branch forked before the removal that still holds ITEM-2's row, merged into main before any `sync`: the merge's
    tree refuses that row `E-ENTRY-UNREGISTERED`, naming the removing commit, its `next:` `tessr mint` and never `tessr
    adopt`, and ITEM-2 stays removed, the verdict after `sync` (ADR-16.2)."""
    repo = temporary_repo(world)
    world.git(repo, "checkout", "-q", "-b", "old")
    write_lf(repo / "docs/tasks.md", TASKS.replace("Do the second thing.", "Do the second thing, carefully."))
    world.commit_all(repo, "old: edit ITEM-2")
    world.git(repo, "checkout", "-q", "main")
    sha = remove_task_2(world, repo)
    merged = world.git(repo, "merge", "-q", "-m", "merge old", "old", check=False)
    write_lf(repo / "docs/tasks.md", TASKS.replace("Do the second thing.", "Do the second thing, carefully."))
    world.git(repo, "add", "docs/tasks.md")
    line = TASKS.split("\n").index(TASK_2.split("\n")[0]) + 1
    verdicts = {}
    for synced in (False, True):
        if synced:
            assert world.tessr(repo, "sync", "--json").code == 0
        errors = world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
        verdicts[synced] = [(error["code"], error["location"], error["found"], error["next"]) for error in errors]
        resolved = error_of(world.tessr(repo, "resolve", "ITEM-2", "--json"))
        assert (resolved["code"], f"by commit {sha[:12]}" in resolved["message"]) == ("E-RESOLVE-REMOVED", True), (merged, resolved)
    expected = [("E-ENTRY-UNREGISTERED", f"docs/tasks.md:{line}:4", f"the row of ITEM-2, removed by commit {sha[:12]}",
                 "if its work is done: delete this row; if it goes on, reopen it under a new number, move its text "
                 'there and delete this row: tessr mint tasks "<title>"')]
    assert verdicts == {False: expected, True: expected}, \
        f"the merge's tree refuses the revived row before sync as after it (merge said {merged!r}): {verdicts}"
    assert "adopt" not in expected[0][3]


def test_ac127_a_row_minted_on_a_branch_reads_pending(world):
    repo = temporary_repo(world)
    world.git(repo, "checkout", "-q", "-b", "feature")
    minted = world.tessr(repo, "mint", "tasks", "On a branch", "--json").json()
    world.commit_all(repo, "a task minted on a branch")
    world.git(repo, "checkout", "-q", "main")
    resolve = world.tessr(repo, "resolve", minted["id"], "--json")
    assert error_of(resolve)["code"] == "E-RESOLVE-PENDING", resolve.out


def test_ac127_the_same_deletion_in_a_durable_registry_reads_unbound(world):
    repo = temporary_repo(world, REGISTRIES.replace('lifetime = "temporary"', 'lifetime = "durable"'))
    sha = remove_task_2(world, repo)
    checked = world.tessr(repo, "check", "--tree", sha)
    assert codes(checked) == ["E-ENTRY-UNBOUND"], checked.err
    assert error_of(world.tessr(repo, "resolve", "ITEM-2", "--json"))["code"] == "E-ENTRY-UNBOUND"
    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["removed"]) == (0, []), synced.out


def test_ac127_a_deleted_entry_file_of_a_temporary_directory_registry_is_removed(world):
    registries = REGISTRIES.replace('title = "Decisions"\ncounter_start = 1\n',
                                    'title = "Decisions"\ncounter_start = 1\nlifetime = "temporary"\n')
    assert registries != REGISTRIES, REGISTRIES
    repo = local_repo_with(world, {"docs/tasks.md": TASKS, "docs/adr/DEC-1.md": ADR_1,
                                   "docs/adr/DEC-2.md": "# DEC-2 — Two\n\nBody.\n"},
                           registries=registries)
    world.git(repo, "rm", "-q", "docs/adr/DEC-2.md")
    sha = world.commit_all(repo, "DEC-2 is done")
    checked = world.tessr(repo, "check", "--tree", sha)
    assert (checked.code, checked.err) == (0, ""), checked.err
    error = error_of(world.tessr(repo, "resolve", "DEC-2", "--json"))
    assert (error["code"], f"by commit {sha[:12]}" in error["message"]) == ("E-RESOLVE-REMOVED", True), error
    synced = world.tessr(repo, "sync", "--json")
    assert synced.json()["removed"] == [{"id": "DEC-2", "commit": sha}], synced.out
    assert ["2", "removed", "DEC-2.md"] in ledger_rows(world, repo, "adr")


def test_ac127_a_removed_file_names_its_removing_commit_after_a_later_commit_of_its_directory(world):
    # refs: AC-127
    registries = REGISTRIES.replace('title = "Decisions"\n', 'title = "Decisions"\nlifetime = "temporary"\n')
    repo = local_repo_with(world, {"docs/tasks.md": TASKS, "docs/adr/DEC-1.md": ADR_1}, registries=registries)
    parent = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "rm", "-q", "docs/adr/DEC-1.md")
    removing = world.commit_all(repo, "DEC-1 is done")
    (repo / "docs/adr").mkdir(exist_ok=True)
    write_lf(repo / "docs/adr/notes.txt", "Kept beside the decisions.\n")
    world.commit_all(repo, "a later commit of the directory")
    printed = world.tessr(repo, "brief", "DEC-1")
    assert f"== last text, commit {parent[:12]} (removed by {removing[:12]}) ==\n{ADR_1}" in printed.out, \
        printed.out + printed.err


def test_ac127_a_draft_of_a_temporary_directory_registry_cites_a_removed_task(world):
    """A draft of a temporary directory registry is that registry's entry (ADR-34.2.11.1): its citation of the removed
    ITEM-2 resolves in the working tree, as the language server judges it, and in the staged tree, as a task's does,
    and its brief lists ITEM-2 removed, with no code."""
    registries = REGISTRIES.replace('title = "Decisions"\ncounter_start = 1\n',
                                    'title = "Decisions"\ncounter_start = 1\nlifetime = "temporary"\n')
    assert registries != REGISTRIES, REGISTRIES
    repo = temporary_repo(world, registries)
    remove_task_2(world, repo)
    world.git(repo, "checkout", "-q", "-b", "work")
    assert world.tessr(repo, "draft", "start").code == 0
    world.commit_all(repo, "Draft every act")
    minted = world.tessr(repo, "mint", "adr", "Follow-up", "--json")
    assert minted.code == 0, minted.out
    draft = minted.json()["id"]
    write_lf(repo / f"docs/adr/{draft}.md", f"# {draft} — Follow-up\n\nFollows ITEM-2.\n")
    world.git(repo, "add", "-A")
    found = {tree: [(error["code"], error["location"]) for error in
                    world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]]
             for tree in ("worktree", "staged")}
    assert found == {"worktree": [], "staged": []}, \
        f"{draft}, a draft of the temporary registry adr, may cite the removed ITEM-2: {found}"
    cites = world.tessr(repo, "brief", draft, "--json").json()["cites"]
    assert [(cited["state"], cited["code"]) for cited in cites if cited["address"] == "ITEM-2"] == [("removed", None)], \
        f"brief reads the draft's citation from its registry: {cites}"


def removals_at(repo: Path, tip: str, index_dir: Path) -> dict[int, str]:
    """`entries.final_removals` of every ledger row of `tasks` at `tip`, read through the derived index at
    `index_dir`."""
    from tessr.citations.check import load_desired
    from tessr.foundation.gitio import Git
    from tessr.registries import ledger
    from tessr.registries.entries import final_removals
    from tessr.registries.index import DerivedIndex

    git = Git(repo)
    registry = load_desired(git).registries["tasks"]
    head = ledger.require_head(git, "tasks", git.resolve("refs/tessera/alloc/tasks"))
    return final_removals(git, registry, head.rows, tip, DerivedIndex(index_dir, through=(git,)))


def test_ac127_the_landed_removal_walk_resumes_from_its_stored_tip_with_the_full_walks_answer(world, tmp_path):
    """The walk that makes a removal on the default branch final is kept with the tip it reached and resumed
    from it: after commits that delete ITEM-1, restore it and delete ITEM-3, the resumed answer equals a full walk's,
    byte for byte; a stored tip the new tip does not reach by first parents (a reset) walks the whole history again."""
    repo = temporary_repo(world)
    first = remove_task_2(world, repo)
    resumed = tmp_path / "resumed"
    assert removals_at(repo, first, resumed) == {2: first}
    without_1 = TASKS.replace(TASK_2, "").replace("## ITEM-1 — First\n\nDo the first thing.\n\n", "")
    write_lf(repo / "docs/tasks.md", without_1)
    gone_1 = world.commit_all(repo, "ITEM-1 is done")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.commit_all(repo, "ITEM-1 restored")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, "").replace(TASKS[TASKS.index("## ITEM-3"):], ""))
    gone_3 = world.commit_all(repo, "ITEM-3 is done")
    tip = world.git(repo, "rev-parse", "HEAD")
    incremental = removals_at(repo, tip, resumed)
    full = removals_at(repo, tip, tmp_path / "full")
    assert incremental == full == {1: gone_1, 2: first, 3: gone_3}, \
        f"resumed from {first[:12]}: {incremental}; walked whole: {full}"
    world.git(repo, "reset", "-q", "--hard", first)
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, "").replace(TASKS[TASKS.index("## ITEM-3"):], ""))
    other = world.commit_all(repo, "ITEM-3 is done, on a history the stored tip is not on")
    assert removals_at(repo, other, resumed) == removals_at(repo, other, tmp_path / "other") == {2: first, 3: other}


def merge_an_edit(world, repo: Path, branch: str, old: str, new: str) -> None:
    """A branch off main that rewrites `old` to `new` in the tasks file, merged into main with a merge commit: a
    first-parent merge that touches the registry file."""
    world.git(repo, "checkout", "-q", "-b", branch)
    write_lf(repo / "docs/tasks.md", (repo / "docs/tasks.md").read_text("utf-8").replace(old, new))
    world.commit_all(repo, f"{branch}: edit the tasks file")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)


def test_ac127_the_removing_commit_is_named_across_first_parent_merges(world):
    """The removing commit is a full hash on the first-parent chain, read from a history in which a merge touches the
    registry file while the row lives and another after it is removed: a merge's patch is never read as a commit. The
    citing line stands outside every task, where the default cite-from policy does not admit a removed task."""
    repo = temporary_repo(world)
    merge_an_edit(world, repo, "before", "Do the first thing.", "Do the first thing, and then stop.")
    write_lf(repo / "docs/tasks.md", (repo / "docs/tasks.md").read_text("utf-8").replace(TASK_2, ""))
    sha = world.commit_all(repo, "ITEM-2 is done")
    merge_an_edit(world, repo, "after", "Builds on ITEM-1", "Builds, and only then, on ITEM-1")
    chain = world.git(repo, "rev-list", "--first-parent", "HEAD").split()
    assert sha in chain and len(sha) == 40, (sha, chain)
    refused = world.tessr(repo, "resolve", "ITEM-2", "--json")
    assert refused.code == 1, refused.out
    named = {"resolve": [(error_of(refused)["code"], error_of(refused)["found"])]}
    write_lf(repo / "notes.md", "# Notes\n\nSee ITEM-2.\n")
    world.git(repo, "add", "notes.md")
    for tree in ("staged", "worktree"):
        errors = world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]
        named[f"check --tree {tree}"] = [(item["code"], item["found"]) for item in errors]
    found = f"ITEM-2 removed by {sha[:12]}"
    assert named == {"resolve": [("E-RESOLVE-REMOVED", found)], "check --tree staged": [("E-CITE-REMOVED", found)],
                     "check --tree worktree": [("E-CITE-REMOVED", found)]}, \
        f"every refusal names the removing commit {sha}: {named}"


def replace_tasks_file(world, repo: Path, kind: str) -> str:
    """Commit the tasks file replaced by a `kind` entry, a symbolic link or a gitlink, then the tasks file back as a
    regular file without ITEM-2; return the commit that replaced it."""
    (repo / "docs/tasks.md").unlink()
    world.git(repo, "rm", "-q", "--cached", "docs/tasks.md")
    if kind == "symlink":
        (repo / "docs/tasks.md").symlink_to("adr/DEC-1.md")
        world.git(repo, "add", "docs/tasks.md")
    else:
        head = world.git(repo, "rev-parse", "HEAD")
        world.git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head},docs/tasks.md")
    world.git(repo, "commit", "-q", "-m", f"the tasks file becomes a {kind}")
    replaced = world.git(repo, "rev-parse", "HEAD")
    if kind == "symlink":
        (repo / "docs/tasks.md").unlink()
    world.git(repo, "rm", "-q", "--cached", "docs/tasks.md")
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "add", "docs/tasks.md")
    world.git(repo, "commit", "-q", "-m", "the tasks file is a regular file again, without ITEM-2")
    return replaced


def taken(world, repo: Path, kind: str) -> str:
    """Commit a `kind` in the place of the tasks file, where it stays: a link whose text is that of the file itself, rows and
    all, a folder, or a submodule; its commit. Git's index alone is told of the first and the last, on any system."""
    (repo / "docs/tasks.md").unlink()
    world.git(repo, "rm", "-q", "--cached", "docs/tasks.md")
    if kind == "folder":
        (repo / "docs/tasks.md").mkdir()
        write_lf(repo / "docs/tasks.md/tasks.md", TASKS)
        world.git(repo, "add", "docs/tasks.md/tasks.md")
    else:
        write_lf(world.root / "text", TASKS)
        held = ("120000", world.git(repo, "hash-object", "-w", "--no-filters", str(world.root / "text"))) if kind == "link" else \
            ("160000", world.git(repo, "rev-parse", "HEAD"))
        world.git(repo, "update-index", "--add", "--cacheinfo", f"{held[0]},{held[1]},docs/tasks.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", f"a {kind} takes the place of the tasks file")
    return world.git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize("landed", [True, False], ids=["landed", "on-a-branch"])
@pytest.mark.parametrize("kind", ["link", "folder", "submodule"])
def test_ac127_what_stands_in_the_place_of_a_registry_s_file_holds_no_row_of_it(world, kind, landed):
    # refs: AC-127
    """Each row is removed by the commit that took the file's place, but for one that an earlier commit had removed: no text of
    what stands there gives a row back."""
    repo = temporary_repo(world)
    write_lf(repo / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.git(repo, "commit", "-q", "--no-verify", "-am", "ITEM-2 is done")
    before = world.git(repo, "rev-parse", "HEAD")
    if not landed:
        world.git(repo, "switch", "-q", "-c", "work")
    replaced = taken(world, repo, kind)
    for number, commit in ((1, replaced), (2, before), (3, replaced)):
        for tree in ((), ("--tree", "HEAD")):
            refused = world.tessr(repo, "resolve", f"ITEM-{number}", *tree, "--json")
            error = error_of(refused)
            assert (refused.code, error["code"], error["found"]) == (1, "E-RESOLVE-REMOVED", f"ITEM-{number} removed by {commit[:12]}"), \
                (number, tree, error)


@pytest.mark.parametrize("kind", [pytest.param("symlink", marks=SYMLINKS), "gitlink"])
def test_ac127_a_registry_file_that_stops_being_a_file_removes_its_rows(world, kind):
    """A registry file that becomes a symbolic link or a gitlink holds no row from that commit on: the removal is the
    commit that changed its type, and the commit that brings the file back without the row removes nothing."""
    repo = temporary_repo(world)
    replaced = replace_tasks_file(world, repo, kind)
    changed = world.git(repo, "diff-tree", "--no-commit-id", "-r", "--no-renames", "--name-status", replaced)
    assert changed == "T\tdocs/tasks.md", f"the {kind} is a type change of the registry file: {changed}"
    refused = world.tessr(repo, "resolve", "ITEM-2", "--json")
    error = error_of(refused)
    assert (refused.code, error["code"], error["found"]) == (1, "E-RESOLVE-REMOVED", f"ITEM-2 removed by {replaced[:12]}"), \
        f"the {kind} removed ITEM-2 at {replaced}: {error}"


# -- AC-128: rooting ----------------------------------------------------------------------------------------

ROOTED = {"docs/adr/DEC-1.md": ADR_1 + "\nIt waits for ITEM-1.\n",
          "notes.md": "# Notes\n\nSee ITEM-1.\n",
          "src/app.py": "# implements ITEM-1\n"}
ROOTED_AT = [("E-CITE-FROM", "docs/adr/DEC-1.md:5:14"), ("E-CITE-FROM", "notes.md:3:5"),
             ("E-CITE-FROM", "src/app.py:1:14")]


def plant_rooted(repo: Path) -> None:
    for rel, text in ROOTED.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def test_ac128_a_citation_of_a_temporary_entry_from_what_lasts_is_rooted(world):
    repo = temporary_repo(world)
    clean = world.tessr(repo, "check", "--tree", "HEAD")
    assert (clean.code, clean.err) == (0, ""), \
        f"ITEM-1 cited in ITEM-3's row and DEC-1 cited in a task row are not rooted: {clean.err}"
    plant_rooted(repo)
    world.git(repo, "add", *ROOTED)
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, located(staged)) == (1, ROOTED_AT), staged.err
    worktree = world.tessr(repo, "check", "--tree", "worktree")
    assert (worktree.code, worktree.err) == (1, staged.err.replace("tessr: error[E-CITE-FROM]: ",
                                                                   "tessr: notice[unfinished]: E-CITE-FROM: ")), \
        f"an unfinished finding is allowed in the working tree, each a notice (AC-350): {worktree.err}"
    world.git(repo, "checkout", "-q", "-b", "rooting")
    sha = world.commit_all(repo, "root ITEM-1")
    committed = world.tessr(repo, "check", "--tree", sha)
    assert (committed.code, located(committed)) == (1, ROOTED_AT), committed.err
    payload = world.tessr(repo, "check", "--tree", sha, "--json").json()
    said = [(error["message"], error["expected"], error["found"]) for error in payload["errors"]]
    assert said == [(f"{citer} cites ITEM-1, an entry of the temporary registry tasks, which only a temporary entry "
                     f"may cite: {citer} would lose its meaning when ITEM-1 is closed",
                     "ITEM-1 cited from a temporary entry", f"it cited from {citer}")
                    for citer in ("DEC-1", "notes.md", "src/app.py")], \
        f"each rooted citation's subject is its citer, an entry's id or a path (UG-14.4, AC-128): {said}"
    assert not any("class" in " ".join(texts) for texts in said), f"no message names a class: {said}"
    assert "E-CITE-ROOTED" not in committed.err + json.dumps(payload), "no output carries E-CITE-ROOTED"


def test_ac128_a_rooted_citation_named_in_the_ignore_list_is_ignored(world):
    repo = temporary_repo(world)
    write_lf(repo / ".tessera/ignore.toml", 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-FROM"\npath = "notes.md"\naddress = "ITEM-1"\n'
        'reason = "The notes track the open task on purpose."\n')
    world.commit_all(repo, "ignore the rooted citation of the notes")
    world.git(repo, "checkout", "-q", "-b", "rooting")
    plant_rooted(repo)
    sha = world.commit_all(repo, "root ITEM-1")
    committed = world.tessr(repo, "check", "--tree", sha)
    assert (committed.code, located(committed)) == (1, [ROOTED_AT[0], ROOTED_AT[2]]), committed.err
    payload = world.tessr(repo, "check", "--tree", sha, "--json").json()
    assert [(item["code"], item["location"], item["reason"]) for item in payload["ignored"]] == \
        [("E-CITE-FROM", "notes.md:3:5", "The notes track the open task on purpose.")], payload["ignored"]


def test_ac128_brief_marks_rooted_citers_outside_policy_and_lists_them_apart(world):
    repo = temporary_repo(world)
    plant_rooted(repo)
    world.git(repo, "add", *ROOTED)
    payload = world.tessr(repo, "brief", "ITEM-1", "--tree", "worktree", "--json").json()
    citers = [(item["path"], item["line"], item["outside_policy"]) for group in payload["cited_by"]
              for item in group["citers"]]
    assert citers == [("docs/adr/DEC-1.md", 5, True), ("docs/tasks.md", 13, False), ("notes.md", 3, True),
                      ("src/app.py", 1, True)], citers
    text = world.tessr(repo, "brief", "ITEM-1", "--tree", "worktree").out.splitlines()
    cited = text.index("== cited by (1) ==")
    rooted = text.index("== cited from outside its cite-from policy (3) ==")
    assert text[cited + 1:cited + 3] == ["ITEM-1", '  ITEM-3 "Third" · docs/tasks.md:13'], text
    assert text[rooted + 1:rooted + 5] == ["ITEM-1", '  DEC-1 "One" · docs/adr/DEC-1.md:5',
                                           "  notes.md:3 · not in a numbered document", "  src/app.py:1 · not in a numbered document"], text
    durable = world.tessr(repo, "brief", "DEC-1", "--tree", "worktree").out.splitlines()
    assert not any(line.startswith("== cited from outside") for line in durable), \
        "a durable entry declaring no cite-from policy has no citer outside it"


def test_ac199_the_short_brief_counts_the_citers_outside_the_policy_and_lists_them_apart(world):
    """AC-199, ADR-10.2: on an Entry of a Temporary registry cited from outside its Cite-from policy, the short brief
    counts that block too, its `list:` line, run as printed, pages it in the long brief's form, and the short JSON
    counts it under `outside_policy`."""
    repo = temporary_repo(world)
    plant_rooted(repo)
    world.git(repo, "add", *ROOTED)
    short = world.tessr(repo, "brief", "--short", "ITEM-1").out.splitlines()
    rooted = short.index("== cited from outside its cite-from policy (3) ==")
    assert short[rooted + 1:rooted + 4] == ["  adr: 1", "  not in a numbered document: 2", ""], short
    assert short[-3:] == ["list: tessr brief ITEM-1 --list cited-by", "list: tessr brief ITEM-1 --list outside-policy",
                          "list: tessr brief ITEM-1"], short
    page = world.tessr(repo, *short[-2][len("list: tessr "):].split(" "))
    assert page.code == 0, page.err
    assert page.out.splitlines()[2:] == ["== cited from outside its cite-from policy (3) ==", "ITEM-1",
                                         '  DEC-1 "One" · docs/adr/DEC-1.md:5', "  notes.md:3 · not in a numbered document",
                                         "  src/app.py:1 · not in a numbered document"], page.out
    counted = world.tessr(repo, "brief", "--short", "ITEM-1", "--json").json()
    assert counted["outside_policy"] == {"total": 3, "counts": [{"registry": "adr", "count": 1},
                                                                {"registry": None, "count": 2}]}, counted
    assert counted["cited_by"] == {"total": 1, "counts": [{"registry": "tasks", "count": 1}]}, counted
