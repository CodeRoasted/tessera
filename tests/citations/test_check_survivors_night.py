"""Findings and counts that a commit hook or a status reads from a tree at the edge of what the rules name."""

from __future__ import annotations

from support.names import GLOBAL_REGISTRIES, NAMES, NAMES_HEADER, NAMES_REGISTRIES
from support.world import local_repo_with, write_lf
from tessr.citations.check import debt_adoptions
from tessr.foundation.gitio import Git

NAMED = """\
schema = 15

[project]
name = "named"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs"
file_name = "adr-{n:03}-{title}.md"
candidates = "named"
"""
MOVES = ".tessera/moves"
TEMPORARY = """\
schema = 15

[project]
name = "temporary"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1
lifetime = "temporary"

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def test_the_hook_refuses_a_staged_record_renamed_off_its_template_with_the_move_back(world):
    repo = local_repo_with(world, {"docs/adr-001-use-queues.md": "# Use queues\n\nText.\n"}, NAMED, adopt=("docs",))
    world.git(repo, "mv", "docs/adr-001-use-queues.md", "docs/queues.md")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert judged.code == 1 and "errors" in judged.json(), judged.out + judged.err
    assert [(error["code"], error["location"], error["next"]) for error in judged.json()["errors"]] == [
        ("E-ENTRY-NAME", "docs/queues.md", "move it back: git mv docs/queues.md docs/adr-001-use-queues.md")], judged.out


def test_two_debt_files_of_the_same_text_moved_together_each_keep_the_day_they_became_debt(world):
    # refs: AC-391
    repo = world.repo("repo")
    (repo / ".tessera").mkdir()

    def listed(*paths: str) -> str:
        entries = ", ".join(f'"{path}"' for path in paths)
        write_lf(repo / ".tessera/registries.toml", f"schema = 15\n\n[citations]\ndebt = [{entries}]\n")
        return world.commit_all(repo, f"debt: {entries}")

    for name in ("a.md", "b.md"):
        write_lf(repo / name, "The same text.\n")
    first = listed("a.md", "b.md")
    world.git(repo, "mv", "a.md", "c.md")
    world.git(repo, "mv", "b.md", "d.md")
    moved = listed("c.md", "d.md")
    assert debt_adoptions(Git(repo), moved) == {"c.md": (first, "a.md"), "d.md": (first, "b.md")}


def test_a_draft_line_already_granted_never_covers_another_file_put_at_its_path(world):
    """A merge brings back the line of a drafted adoption that a validation granted. The adopted file has moved since,
    and a new file stands at its old path: no line drafts that one, so the hook refuses it as unregistered."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, adopt=("docs/dec",))
    world.git(repo, "checkout", "-q", "-b", "work")
    assert world.tessr(repo, "draft", "start").code == 0
    write_lf(repo / "docs/dec/plan.md", "# Plan\n\nThe first plan, whole.\n")
    assert world.tessr(repo, "adopt", "docs/dec/plan.md").code == 0
    world.commit_all(repo, "a drafted adoption")
    [line] = [line for line in (repo / MOVES).read_text("utf-8").splitlines() if line.startswith("draft\t")]
    stopped = world.tessr(repo, "draft", "stop", "--json")
    assert stopped.code == 0, stopped.out + stopped.err
    world.commit_all(repo, "granted")
    world.git(repo, "mv", "docs/dec/plan.md", "docs/dec/first-plan.md")
    write_lf(repo / "docs/dec/first-plan.md", "# First plan\n\nWritten again from nothing.\n")
    relinked = world.tessr(repo, "relink", "--now", "DEC-2", "docs/dec/first-plan.md")
    assert relinked.code == 0, relinked.out + relinked.err
    write_lf(repo / MOVES, line + "\n")
    world.commit_all(repo, "the plan renamed, its line merged back")
    write_lf(repo / "docs/dec/plan.md", "# Another plan\n\nNothing of the first.\n")
    world.git(repo, "add", "docs/dec/plan.md")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [(error["code"], error["location"]) for error in judged.json()["errors"]] == [
        ("E-ENTRY-UNREGISTERED", "docs/dec/plan.md")], judged.out


def test_an_address_is_read_beside_a_names_declaration_the_convergence_would_refuse(world):
    """The default branch declares a Global registry with a name the grammar refuses, so its Ledger is not created yet:
    the Entries of the other Registries are still read."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, NAMES_REGISTRIES,
                           adopt=("docs/dec",))
    config = repo / ".tessera/registries.toml"
    text = (config.read_text("utf-8") + GLOBAL_REGISTRIES).replace('names = ["Decisions"]', 'names = ["Decisions (old)"]')
    write_lf(config, text)
    write_lf(repo / NAMES, NAMES_HEADER)
    world.commit_all(repo, "declare the names")
    read = world.tessr(repo, "brief", "DEC-1")
    assert read.code == 0 and "node: DEC-1" in read.out, read.out + read.err


def test_a_drafted_retirement_is_read_where_the_default_branch_cannot_be_located(world):
    """A clone whose `origin/HEAD` is not recorded reads its working tree by its own configuration: an Entry of a
    temporary Registry that a draft retires is read retired there."""
    remote = world.seeded_remote(TEMPORARY, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n\nBody.\n"})
    clone = world.clone(remote, "clone")
    adopted = world.tessr(clone, "adopt", "docs/notes")
    assert adopted.code == 0, adopted.out + adopted.err
    world.git(clone, "checkout", "-q", "-b", "work")
    for argv in (("draft", "start"), ("retire", "NOTE-1", "--force")):
        done = world.tessr(clone, *argv)
        assert done.code == 0, done.out + done.err
    world.commit_all(clone, "a drafted retirement")
    world.git(clone, "remote", "set-head", "origin", "-d")
    read = world.tessr(clone, "resolve", "NOTE-1", "--json")
    assert (read.code, read.json().get("state")) == (0, "retired"), read.out + read.err


def test_the_hook_says_what_it_cannot_judge_of_a_document_it_deletes_where_the_history_is_cut(world):
    """A clone holding `info/grafts`: whether the deleted document of `DEC-2` was ever held is history the clone lacks,
    and the commit deletes it. The hook stops there, though no line cites `DEC-2`."""
    repo = local_repo_with(world, {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — One\n\nBody.\n" for n in (1, 2)},
                           adopt=("docs/dec",))
    (repo / ".git/info").mkdir(exist_ok=True)
    write_lf(repo / ".git/info/grafts", world.git(repo, "rev-parse", "HEAD") + "\n")
    world.git(repo, "rm", "-q", "docs/dec/DEC-2.md")
    hook = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    assert (hook.code, [(error["code"], error["location"]) for error in hook.json()["errors"]]) == (
        2, [("E-RESOLVE-SHALLOW", "docs/dec/DEC-2.md")]), hook.out
