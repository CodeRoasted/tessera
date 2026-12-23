"""What a commit holds never changes, so the identity judge asks git for a commit's author name and its listing under a
path once while the engine keeps them; and a request asks for the clone's remotes once, however many configurations it
validates. Counted by the git processes started, on a repository of two commits."""

from __future__ import annotations

from pathlib import Path

from support.world import write_lf
from tessr.citations import identity
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries.index import DerivedIndex


def started(monkeypatch) -> list[tuple[str, ...]]:
    """Every git process started from now on, by its arguments."""
    spawned: list[tuple[str, ...]] = []
    real = Git.popen
    monkeypatch.setattr(Git, "popen", lambda self, args, *rest: spawned.append(tuple(args)) or real(self, args, *rest))
    return spawned


def subcommands(spawned: list[tuple[str, ...]]) -> list[str]:
    return [next(arg for arg in args if not arg.startswith("-")) for args in spawned]


def two_commits(world) -> tuple[Path, str, str]:
    repo = world.repo("memo")
    (repo / "docs/a").mkdir(parents=True)
    write_lf(repo / "docs/a/A-1.md", "# A-1 — One\n")
    first = world.commit_all(repo, "one")
    write_lf(repo / "docs/a/A-2.md", "# A-2 — Two\n")
    second = world.commit_all(repo, "two")
    return repo, first, second


def test_an_author_and_a_listing_are_asked_once_per_commit_across_judges(world, monkeypatch, tmp_path):
    repo, first, second = two_commits(world)
    git = Git(repo)
    spawned = started(monkeypatch)
    for _ in range(2):
        history = identity.History(git, DerivedIndex(tmp_path / "index", through=(git,)), identity.Shallow.read(git))
        spawned.clear()
        authors = [history.author(first), history.author(second), history.author(first)]
        listings = [history.listing(first, "docs/a"), history.listing(second, "docs/a"), history.listing(first, "docs/a")]
        if _ == 0:
            assert sorted(subcommands(spawned)) == ["ls-tree", "ls-tree", "show", "show"], spawned
        else:
            assert spawned == [], f"a second judge asked git again: {spawned}"
    assert authors[0] == authors[2] and authors[0] == world.git(repo, "show", "-s", "--format=%an", first)
    assert sorted(listings[0]) == ["docs/a/A-1.md"] and sorted(listings[1]) == ["docs/a/A-1.md", "docs/a/A-2.md"]
    listings[0]["docs/a/A-9.md"] = "changed by a caller"
    assert sorted(history.listing(first, "docs/a")) == ["docs/a/A-1.md"], "a caller cannot change what is kept"


def test_the_remotes_are_asked_once_per_request(world, monkeypatch):
    repo, _, _ = two_commits(world)
    world.git(repo, "remote", "add", "origin", str(repo))
    git = Git(repo)
    spawned = started(monkeypatch)
    assert gitio.serve(lambda: [git.remotes(), git.remotes(), git.remotes()]) == [["origin"]] * 3
    assert subcommands(spawned) == ["remote"], spawned
    spawned.clear()
    assert gitio.serve(lambda: git.remotes()) == ["origin"]
    assert subcommands(spawned) == ["remote"], "each request asks again: a remote added between requests is seen"
    spawned.clear()
    git.remotes(), git.remotes()
    assert subcommands(spawned) == ["remote", "remote"], "outside a request, every call asks"
