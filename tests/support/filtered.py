"""A repository whose clones are made with a filter, so that they lack objects (ADR-29.2.5): what `tessr`
refuses in such a clone, and its one way out, a new clone."""

from __future__ import annotations

import json
import re
from pathlib import Path

from support.installed import configured, decision, drop_row, edit, installed, land, with_names
from support.mcp import CLIENT
from support.scene import scene
from support.world import Result, World, deletable, write_lf

SHALLOW = "E-CHECK-SHALLOW"
RESTART = re.compile(r"start again in a new clone, with no filter: (?:https://\S+/)?docs/user-guide-depth/020-errors-by-code\.md"
                     r"#5-gits-store-is-damaged-start-again-in-a-new-clone(?: in Tessera's source repository)?")
"""The one `next:` of a partial clone, whatever its mark, its remote and the git."""
VIEW_LINES = tuple(f"+refs/tessera/{served}:refs/tessera/{held}" for served, held in (
    ("alloc/*", "fetched/origin/*"), ("reset/*", "fetched-reset/origin/*"), ("floor/*", "fetched-floor/origin/*"),
    ("cleared*", "fetched-cleared/origin*")))
"""The four lines by which git's own fetch brings the Ledgers (ADR-2.2)."""
NUMBERED_SECTIONS = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""


def team(world: World) -> tuple[Path, Path]:
    """The remote and its author's clone. The default branch cites a section that was retitled, a section and a number that
    never were, and a name whose row is gone; a picture of more than 1 KiB was drawn again, and no command reads it."""
    return scene(world, "filtered", _built)


def _built(world: World) -> tuple[Path, Path]:
    author, remote = installed(world, "author")
    for name in ("allowFilter", "allowAnySHA1InWant"):
        world.git(remote, "config", f"uploadpack.{name}", "true")
    configured(author, f'{NUMBERED_SECTIONS}\n[mcp]\nclients = ["{CLIENT}"]\n')
    with_names(world, author, "Ledger")
    assert decision(world, author, "Cache", "## 1. Alpha\n\nThe first rule.\n\n## 2. Beta\n\nThe second.") == "DEC-1"
    write_lf(author / "docs/plan.md", "# Plan\n\nSee DEC-1.1.\n")
    write_lf(author / "art.svg", f"<svg>{'a' * 4000}</svg>\n")
    land(world, author, "A decision, and a plan that cites it")
    edit(author / "docs/adr/DEC-1.md", "## 1. Alpha\n\nThe first rule.", "## 1. Gamma\n\nAnother rule altogether, with new words.")
    drop_row(author, "Ledger")
    write_lf(author / "art.svg", f"<svg>{'b' * 4000}</svg>\n")
    write_lf(author / "docs/bad.md", "# Bad\n\nSee DEC-77 and DEC-1.99.\n")
    land(world, author, "A section retitled, a name gone, two bad citations")
    return remote, author


def clone_of_git(world: World, remote: Path, name: str, *options: str, ledgers: bool = True) -> Path:
    """A clone that git alone made. With `ledgers`, it has the lines that bring them, and git fetched them."""
    repo = world.root / name
    world.git(world.root, "clone", "-q", *options, remote.as_uri(), str(repo))
    world.clones.append(repo)
    if ledgers:
        for line in VIEW_LINES:
            world.git(repo, "config", "--add", "remote.origin.fetch", line)
        world.git(repo, "fetch", "-q", "origin")
    return repo


def lacking(world: World, repo: Path) -> set[str]:
    """Every object that the clone names and lacks: of its refs, its logs, its `HEAD` and its index. Asked with no fetch."""
    listed = world.git(repo, "rev-list", "--objects", "--all", "--reflog", "--indexed-objects", "HEAD", "--missing=print")
    return {line[1:] for line in listed.splitlines() if line.startswith("?")}


def work_of(world: World, repo: Path) -> dict[str, object]:
    """What a person holds there: `HEAD`, the branches, the stashes, the index, and each file's bytes."""
    def git(*argv: str) -> str:
        return world.git(repo, *argv)

    git_dir = repo / ".git"
    return {"HEAD": git("rev-parse", "--symbolic-full-name", "HEAD") + git("rev-parse", "HEAD"),
            "branches": git("for-each-ref", "refs/heads", "refs/stash"), "index": git("ls-files", "--stage"),
            "files": {path.relative_to(repo).as_posix(): path.read_bytes() for path in repo.rglob("*")
                      if path.is_file() and not path.is_relative_to(git_dir)}}


def refs_of(world: World, *repos: Path) -> list[str]:
    return [world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera") for repo in repos]


class Traced:
    """Every git process that `tessr` starts from now on, its engine and git's own children included."""

    def __init__(self, world: World):
        self.path = world.root / "filtered-trace.txt"
        deletable(self.path).unlink(missing_ok=True)
        self.env = {"GIT_TRACE": str(self.path)}

    def fetches(self) -> list[str]:
        said = self.path.read_text("utf-8", "replace").splitlines() if self.path.exists() else []
        assert any("built-in: git" in line for line in said), "no git was traced: the trace proves nothing"
        return [line for line in said if "built-in: git fetch" in line]


def errors(result: Result) -> list[dict]:
    """The errors of an answer in JSON: a check's findings, or a refusal's."""
    held = json.loads(result.out)
    refused = held.get("error") or held.get("errors") or []
    return refused if isinstance(refused, list) else [refused]


def refused(result: Result) -> str | None:
    """The `next:` of an answer in JSON that is the one refusal of a clone that is not whole; None for any other."""
    found = errors(result) if result.out.startswith("{") else []
    return found[0]["next"] if result.code == 2 and [error["code"] for error in found] == [SHALLOW] else None


def restart(result: Result) -> bool:
    """Whether an answer in words is the one refusal of a partial clone."""
    told = result.out + result.err
    line = re.search(r"^  next: (.*)$", told, re.M)
    return (result.code == 2 and re.findall(r"\b(?:error|refused)\[(E-[A-Z-]+)\]", told) == ["E-CHECK-SHALLOW"]
            and line is not None and RESTART.fullmatch(line[1]) is not None)


def unread(result: Result) -> str | None:
    """The `next:` of an answer in JSON that is the one refusal of an object that git cannot read; None for any other."""
    found = errors(result) if result.code == 2 else []
    return found[0]["next"] if [error["code"] for error in found] == ["E-GIT"] else None


def checked(world: World, repo: Path, tree: str = "default", env: dict[str, str] | None = None) -> Result:
    return world.tessr(repo, "check", "--tree", tree, "--json", env=env)
