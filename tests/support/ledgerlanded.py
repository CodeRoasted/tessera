"""The remote the tests of a Ledger and its landed numbers share (ADR-2.2): `intact`, DOC-1 to DOC-4 minted and landed by
clone `a`, and what lands more there; `local`, a repository in Local mode whose ledgers end (`ended`) or reach a remote
(`given_a_remote`). Every remote is a local bare repository."""

from __future__ import annotations

from pathlib import Path

from support.question import answered
from support.view import ok
from support.world import write_lf as _write_lf

ALLOC = "refs/tessera/alloc/"
ADR, NOTES, TASKS = f"{ALLOC}adr", f"{ALLOC}notes", f"{ALLOC}tasks"
CONFIG = ".tessera/registries.toml"
FLOOR, CLEARED = "refs/tessera/floor/DOC", "refs/tessera/cleared"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"

[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def land(world, repo: Path, message: str, files: dict[str, str] | None = None) -> str:
    for name, text in (files or {}).items():
        write_lf(repo / name, text)
    commit = world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
    return commit


def configured(repo: Path, old: str, new: str) -> dict[str, str]:
    """The configuration of `repo` with `new` for `old`, or at its end when `old` is empty."""
    text = (repo / CONFIG).read_text("utf-8")
    assert not old or text.count(old) == 1, (old, text)
    return {CONFIG: text.replace(old, new) if old else text + new}


def mint(world, repo: Path, *titles: str, registry: str = "adr") -> list[str]:
    return [ok(world.tessr(repo, "mint", registry, title, "--json"), title).json()["id"] for title in titles]


def intact(world, registries: str = REGISTRIES, files: dict[str, str] | None = None) -> tuple[Path, Path]:
    """The remote and clone `a`, DOC-1 to DOC-4 minted and landed there, and the ledgers of every Registry."""
    remote = world.seeded_remote(registries, files)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    assert mint(world, a, "One", "Two", "Three", "Four") == ["DOC-1", "DOC-2", "DOC-3", "DOC-4"]
    land(world, a, "four documents")
    return remote, a


def local(world, name: str, *titles: str) -> Path:
    """A repository in Local mode whose first title is committed on `main` and whose others never land."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, "")
    world.commit_all(repo, "configuration")
    ok(answered(world, repo, "setup", "converge"), "the first ledgers")
    first = mint(world, repo, titles[0])
    world.commit_all(repo, "the first document")
    assert first + mint(world, repo, *titles[1:]) == [f"DOC-{n + 1}" for n in range(len(titles))]
    for path in (repo / "docs/adr").glob("*.md"):
        if not path.name.startswith("001-"):
            path.unlink()
    return repo


def given_a_remote(world, repo: Path, remote: Path) -> None:
    """The configuration of `repo` declares every Registry again and names `remote`; landed there."""
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "a remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "--auto")


def ended(world, repo: Path, end: str) -> None:
    """The Ledger of `adr` ended in Local mode by `end`, which records its counter; a purge's document is removed too,
    since a file that states a number at or below a floor is refused (`E-ADOPT-FLOOR`)."""
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(repo, "status", "--porcelain"):
                world.commit_all(repo, "Clear Tessera")
        return
    table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
    write_lf(repo / CONFIG, configured(repo, table, "")[CONFIG])
    (repo / "docs/adr/001-one.md").unlink()
    world.commit_all(repo, "adr is removed")
    plan = ok(world.tessr(repo, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(repo, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")


def undone(world, end: str, first: tuple[str, ...] = ("One", "Two"), lost: tuple[str, ...] = ("Three",)):
    """The remote and clone `idle`, which was given `first`, DOC-1 and DOC-2, and has run nothing since. `other` was given
    `lost`, DOC-3, which never landed; the remote's Ledger went back to counter 2; `other` ended it by `end`, whose record
    holds 3, and pushed the head at counter 2 back."""
    counter = len(first) + len(lost)
    remote = world.seeded_remote(REGISTRIES)
    idle = world.clone(remote, "idle")
    ok(world.tessr(idle, "setup", "converge"), "converge")
    assert mint(world, idle, *first) == [f"DOC-{n + 1}" for n in range(len(first))]
    kept = world.git(remote, "rev-parse", ADR)
    other = world.clone(remote, "other")
    assert mint(world, other, *lost) == [f"DOC-{n + 1}" for n in range(len(first), counter)]
    for path in (other / "docs/adr").glob("*.md"):
        path.unlink()
    world.git(remote, "update-ref", ADR, kept)
    declared = (other / CONFIG).read_text("utf-8")
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(other, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(other, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(other, "status", "--porcelain"):
                land(world, other, "Clear Tessera")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/cleared:counters").startswith(f"DOC\t{counter}\t"), "the premise"
    else:
        table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
        land(world, other, "adr is removed", configured(other, table, ""))
        plan = ok(world.tessr(other, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(other, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
        assert world.git(remote, "cat-file", "-p", "refs/tessera/floor/DOC:counter") == str(counter), "the premise"
        land(world, other, "adr again", {CONFIG: declared})
    world.git(other, "push", "-q", "origin", f"{kept}:{ADR}")
    if end == "a clear":
        land(world, other, "Tessera again", {CONFIG: declared})
    assert world.git(remote, "rev-parse", ADR) == kept, "the premise: the Ledger is back at the head `idle` wrote"
    return remote, idle
