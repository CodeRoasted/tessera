"""The states of AC-26 as the commit gate judges them: `tessr check --tree staged` refuses the entries whose document is
gone and the documents no entry holds, and nothing else of the matrix."""

from __future__ import annotations

from support.world import local_repo_with, write_lf


def findings(checked) -> list[tuple[str, str]]:
    """Each finding of a `check --json`, its code and the entry or the document it names."""
    return sorted((error["code"], error["location"]) for error in checked.json()["errors"])


def test_the_commit_gate_refuses_only_the_unbound_entries_and_the_unregistered_document(world):
    """An edit in place, an exact move, an edit after a committed move and an entry minted on another branch, all in
    the index: exit 0. Then a document moved and edited at once, and another deleted: exit 1 for those three alone."""
    # refs: AC-26
    files = {f"docs/dec/{letter}.md": f"# {letter}\n\n" + f"line of {letter}\n" * 20 for letter in "abcde"}
    repo = local_repo_with(world, files, adopt=("docs/dec",))
    world.git(repo, "checkout", "-q", "-b", "feature")
    assert world.tessr(repo, "mint", "dec", "Elsewhere").code == 0
    world.commit_all(repo, "a document on the feature branch")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "mv", "docs/dec/d.md", "docs/dec/d2.md")
    world.commit_all(repo, "a committed move")

    write_lf(repo / "docs/dec/a.md", "# a\n\nedited in place\n")
    write_lf(repo / "docs/dec/d2.md", "# d\n\nedited after the move\n")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.git(repo, "add", "docs/dec")
    passed = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (passed.code, findings(passed)) == (0, []), passed.out

    world.git(repo, "mv", "docs/dec/c.md", "docs/dec/c2.md")
    write_lf(repo / "docs/dec/c2.md", "# c\n\nmoved and edited\n")
    world.git(repo, "add", "docs/dec")
    world.git(repo, "rm", "-q", "docs/dec/e.md")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (refused.code, findings(refused)) == (1, [
        ("E-ENTRY-UNBOUND", "docs/dec/c.md"), ("E-ENTRY-UNBOUND", "docs/dec/e.md"),
        ("E-ENTRY-UNREGISTERED", "docs/dec/c2.md")]), refused.out
