"""A clone whose last fetch stands before what its team landed, and the reset it runs: `old` holds `DEC-1` and `DEC-2`,
landed, and has fetched nothing since (ADR-13.2). The tests of a reset's reading of the default branch share it."""

from __future__ import annotations

from pathlib import Path

from support.installed import CONFIGURATION, edit, findings, installed, land, ok
from support.scene import scene
from support.world import World, write_lf

ALLOC = "refs/tessera/alloc/adr"
RESET = ("ledger", "reset", "adr")


def stale(world: World) -> tuple[Path, Path, Path]:
    """The remote, the clone `author`, which lands, and the clone `old`, whose last fetch stands before what it lands."""
    return scene(world, "stale", _built)


def _built(world: World) -> tuple[Path, Path, Path]:
    author, remote = installed(world)
    for title in ("One", "Two"):
        minted = ok(world, author, "mint", "adr", title, "--json").json()
        write_lf(author / minted["path"], f"# {title}\n\nThe text of {title}, which names no id.\n")
    land(world, author, "Two decisions")
    return remote, author, cloned(world, remote, "old")


def cloned(world: World, remote: Path, name: str, *options: str, fetched: bool = True) -> Path:
    """A clone made over git's transport, so it holds what a real one does and no object that no ref names; its ledgers
    fetched, unless `fetched` is false."""
    repo = world.root / name
    world.git(world.root, "clone", "-q", *options, remote.as_uri(), str(repo))
    world.clones.append(repo)
    if fetched:
        ok(world, repo, "system", "fetch")
    return repo


def confirmed(world: World, repo: Path, digest: str, *options: str, **environment):
    return world.tessr(repo, *RESET, *options, "--confirm", "adr", "--digest", digest, "--json", **environment)


def plan(world: World, repo: Path, *options: str) -> dict:
    return ok(world, repo, *RESET, "--plan", *options, "--json").json()


def printed(world: World, repo: Path, *options: str) -> list[str]:
    """The lines of the plan, each without its indentation."""
    return [line.strip() for line in ok(world, repo, *RESET, "--plan", *options).out.splitlines()]


def digest(world: World, repo: Path, *options: str) -> str:
    return plan(world, repo, *options)["digest"]


def applied(world: World, repo: Path, *options: str):
    """The reset planned and applied; its answer."""
    done = confirmed(world, repo, digest(world, repo, *options), *options)
    assert done.code == 0, done.out + done.err
    return done


def prefix_changed(world: World, author: Path) -> None:
    """The prefix REC in the working tree, and the two files moved to its names."""
    edit(author / CONFIGURATION, 'prefix = "DEC"', 'prefix = "REC"')
    for number in (1, 2):
        world.git(author, "mv", f"docs/adr/DEC-{number}.md", f"docs/adr/REC-{number}.md")


def template(author: Path, name: str = "R{n:03}.md") -> None:
    """The working tree's `file_name` made `name`."""
    text = (author / CONFIGURATION).read_text("utf-8")
    kept = [line for line in text.splitlines(keepends=True) if not line.startswith("file_name = ")]
    write_lf(author / CONFIGURATION, "".join(kept))
    edit(author / CONFIGURATION, 'path = "docs/adr"\n', f'path = "docs/adr"\nfile_name = "{name}"\n')


def renamed_by_the_template(world: World, author: Path) -> None:
    """A new `file_name` under the same prefix, and the two files moved to it."""
    template(author)
    for number in (1, 2):
        world.git(author, "mv", f"docs/adr/DEC-{number}.md", f"docs/adr/R00{number}.md")


def relinked(world: World, author: Path) -> None:
    """DEC-1's file moved and rewritten in one commit, with the line that says so."""
    (author / "docs/adr/kept").mkdir()
    world.git(author, "mv", "docs/adr/DEC-1.md", "docs/adr/kept/DEC-1.md")
    write_lf(author / "docs/adr/kept/DEC-1.md", "# One, again\n\nNothing of the first text is left here.\n")
    ok(world, author, "relink", "DEC-1", "docs/adr/kept/DEC-1.md")


PLACES = {prefix_changed: ["REC-1.md", "REC-2.md"], renamed_by_the_template: ["R001.md", "R002.md"],
          relinked: ["kept/DEC-1.md", "DEC-2.md"]}
"""Each move, and the places its two rows then hold."""


def keeps(lines: list[str], *ids: str) -> None:
    """The printed plan keeps `ids`, in order, and releases nothing."""
    assert f"kept {len(ids)}: {', '.join(ids)}" in lines and "released 0" in lines, "\n".join(lines)


def recorded(world: World, remote: Path) -> list[list[str]]:
    """The state and the place of each row of the remote's Ledger."""
    return [line.split("\t")[1:3] for line in (world.ledger_file(remote, ALLOC, "entries") or "").splitlines()]


def sound(world: World, repo: Path) -> None:
    """`check` of the default branch, once all is fetched, finds nothing."""
    world.git(repo, "fetch", "-q", "origin")
    ok(world, repo, "system", "fetch")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert findings(judged) == [], judged.out


def synced(world: World, repo: Path) -> None:
    """`repo`'s branch brought to the remote's, then `tessr sync`."""
    world.git(repo, "pull", "-q", "--ff-only", "origin", "main")
    ok(world, repo, "sync")


def and_back(world: World, repo: Path, entry: str) -> None:
    """`entry` retired, then restored: two Ledger commits that leave each row as it was."""
    ok(world, repo, "retire", entry, "--now", "--force")
    planned = ok(world, repo, "ledger", "restore", entry, "--plan", "--json").json()
    ok(world, repo, "ledger", "restore", entry, "--now", "--confirm", "adr", "--digest", planned["digest"])
