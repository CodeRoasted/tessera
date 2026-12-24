"""One number that the history before the ledger gave to a document twice: what convergence takes for one document, and
which commit it names when the `reused` table names a wrong one."""

from __future__ import annotations

CONFIG = """\
schema = 15

[project]
name = "reused"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"
"""


def history(world, *steps: tuple[str, bytes | None]):
    """A repository without a remote, one commit per step: the file written, or deleted when its bytes are None; and
    the commits, in order."""
    repo = world.repo("repo")
    (repo / "docs/notes").mkdir(parents=True)
    commits = []
    for name, data in steps:
        if data is None:
            world.git(repo, "rm", "-q", name)
            (repo / "docs/notes").mkdir(parents=True, exist_ok=True)
        else:
            (repo / name).write_bytes(data)
        commits.append(world.commit_all(repo, f"step {len(commits) + 1}"))
    return repo, commits


def test_a_note_of_an_old_encoding_restored_with_other_line_endings_is_one_document(world):
    # refs: AC-355
    path, data = "docs/notes/NOTE-7-a.md", b"# Caf\xe9\n\nIts text, in Latin-1.\n"
    repo, _ = history(world, (path, data), (path, None), (path, data.replace(b"\n", b"\r\n")))
    world.write_config(repo, CONFIG, remote="")
    world.commit_all(repo, "declare notes")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    assert world.ledger_file(repo, "refs/tessera/alloc/notes", "entries").split("\t")[:3] == ["7", "active", "NOTE-7-a.md"]


def test_ac513_a_table_naming_a_commit_after_the_second_document_is_answered_with_the_one_that_deleted_the_first(world):
    # refs: AC-513
    first, second = "docs/notes/NOTE-5-a.md", "docs/notes/NOTE-5-b.md"
    repo, commits = history(world, (first, b"# A\n\nThe first.\n"), (first, None), (second, b"# B\n\nAnother.\n"),
                            ("docs/notes/NOTE-6-c.md", b"# C\n\nA third.\n"))
    world.write_config(repo, CONFIG + f'\n[registries.notes.reused]\n5 = "{commits[3]}"\n', remote="")
    world.commit_all(repo, "declare notes")
    refused = world.tessr(repo, "setup", "converge", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-HISTORY-REUSED"), refused.out
    assert refused.error()["next"] == (
        f'set registries.notes.reused.5 = "{commits[1]}", the commit that deleted its earlier document'), refused.out
