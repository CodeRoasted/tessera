"""What the commit hook refuses of a document a commit renames or deletes."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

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


def test_the_hook_refuses_a_staged_record_renamed_off_its_template_with_the_move_back(world):
    repo = local_repo_with(world, {"docs/adr-001-use-queues.md": "# Use queues\n\nText.\n"}, NAMED, adopt=("docs",))
    world.git(repo, "mv", "docs/adr-001-use-queues.md", "docs/queues.md")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert judged.code == 1 and "errors" in judged.json(), judged.out + judged.err
    assert [(error["code"], error["location"], error["next"]) for error in judged.json()["errors"]] == [
        ("E-ENTRY-NAME", "docs/queues.md", "move it back: git mv docs/queues.md docs/adr-001-use-queues.md")], judged.out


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
