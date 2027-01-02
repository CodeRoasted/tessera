"""A repository whose clones are made with a filter, so that they lack objects (ADR-29.2.5): a remote that moves on, what
`tessr` refuses in such a clone, and the line that completes it, run as printed."""

from __future__ import annotations

import json
import os
import shlex
import shutil
from pathlib import Path

from support.installed import configured, decision, drop_row, edit, installed, land, run_line, with_names
from support.scene import scene
from support.world import Result, World, command_shim, deletable, path_first, write_lf

SHALLOW = "E-CHECK-SHALLOW"
IN_CI = "; in CI, check out with neither filter nor sparse-checkout"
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


def completing(remote: str = "origin", *lines: str) -> str:
    """The command that completes a clone made with a filter on `remote`, each of `lines` named in both fetches."""
    fetch = f"git fetch --refetch --no-filter --tags {remote}" + "".join(f' "{line}"' for line in lines)
    return f"{fetch} && {fetch} && git config --unset-all remote.{remote}.partialclonefilter"


def team(world: World) -> tuple[Path, Path]:
    """The remote and its author's clone. The default branch cites a section that was retitled, a section and a number that
    never were, and a name whose row is gone; a picture of more than 1 KiB was drawn again, and no command reads it."""
    return scene(world, "filtered", _built)


def _built(world: World) -> tuple[Path, Path]:
    author, remote = installed(world, "author")
    for name in ("allowFilter", "allowAnySHA1InWant"):
        world.git(remote, "config", f"uploadpack.{name}", "true")
    configured(author, NUMBERED_SECTIONS)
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


def moved_on(world: World, author: Path, name: str = "since") -> None:
    """The remote after one more day: a commit on its default branch, a new branch, and a tag that no branch holds."""
    write_lf(author / f"docs/{name}.md", f"# What came {name}\n\nSee DEC-1.\n")
    land(world, author, f"What came {name}")
    for kind in ("branch", "tag"):
        world.git(author, "checkout", "-q", "--detach", "main")
        write_lf(author / f"{name}-{kind}.txt", f"{name}, of a {kind} alone {'x' * 2000}\n")
        world.git(author, "add", "-A")
        world.git(author, "commit", "-q", "--no-verify", "-m", f"of a {kind}")
        world.git(author, "push", "-q", "--no-verify", "origin", f"HEAD:refs/{'heads' if kind == 'branch' else 'tags'}/{name}-{kind}")
    world.git(author, "checkout", "-q", "main")


def clone_of_git(world: World, remote: Path, name: str, *options: str, lines: bool = True) -> Path:
    """A clone that git alone made, with the lines that bring the Ledgers where `lines`, and the Ledgers fetched."""
    repo = world.root / name
    world.git(world.root, "clone", "-q", *options, remote.as_uri(), str(repo))
    world.clones.append(repo)
    if lines:
        for line in VIEW_LINES:
            world.git(repo, "config", "--add", "remote.origin.fetch", line)
        world.git(repo, "fetch", "-q", "origin")
    else:
        world.git(repo, "fetch", "-q", "origin", *VIEW_LINES)
    return repo


def worked_in(world: World, repo: Path) -> None:
    """Work that was never pushed: a commit, a stash, a staged file, an edited one and an untracked one."""
    write_lf(repo / "mine.txt", "mine\n")
    world.git(repo, "add", "mine.txt")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "mine")
    write_lf(repo / "mine.txt", "stashed\n")
    world.git(repo, "stash", "-q")
    write_lf(repo / "staged.txt", "staged\n")
    world.git(repo, "add", "staged.txt")
    write_lf(repo / "mine.txt", "edited\n")
    write_lf(repo / "new.txt", "untracked\n")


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


def unread(result: Result) -> str | None:
    """The `next:` of an answer in JSON that is the one refusal of an object that git cannot read; None for any other."""
    found = errors(result) if result.code == 2 else []
    return found[0]["next"] if [error["code"] for error in found] == ["E-GIT"] else None


def completed(world: World, repo: Path, line: str) -> None:
    """`line`, a `next:`, run as it is printed up to what it says of CI."""
    command, _, _ = line.partition("; in CI, ")
    done = run_line(world, repo, command)
    assert done.returncode == 0, f"{command}\n{done.stdout}{done.stderr}"


def remote_of(line: str) -> str:
    """The remote that a completing line names."""
    words = shlex.split(line.partition(" && ")[0])
    return words[words.index("--tags") + 1]


def old_git(world: World) -> dict[str, str]:
    """An environment whose git is as 2.34.1 is for a fetch: that version, and no `--refetch`."""
    real = shutil.which("git")
    shim = command_shim(world.root / "old-git", "git", f"""import os, subprocess, sys
argv = sys.argv[1:]
if "--refetch" in argv:
    sys.exit("error: unknown option `refetch'")
done = subprocess.run([{real!r}, *argv], stdout=subprocess.PIPE if {{"--version", "version", "-h"}} & set(argv) else None)
if done.stdout is not None:
    told = b"git version 2.34.1\\n" if b"git version" in done.stdout else b"".join(
        line for line in done.stdout.splitlines(True) if b"refetch" not in line)
    sys.stdout.buffer.write(told)
sys.exit(done.returncode)
""")
    return {"PATH": path_first(shim.parent, os.environ["PATH"])}


def checked(world: World, repo: Path, tree: str = "default", env: dict[str, str] | None = None) -> Result:
    return world.tessr(repo, "check", "--tree", tree, "--json", env=env)
