"""A repository a person set up as the first page of the guide says (`tessr init --defaults`, landed, `tessr init`
again), its remote a local bare repository, and the few gestures a test of a whole path makes in it: write a decision,
declare names, land, clone. The tests of the paths that lose or falsify what a user holds share it. Every command is
the command line's, run as a user runs it."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

from support.world import World, command_shim, path_first, run_bounded, write_lf

CONFIGURATION = ".tessera/registries.toml"
LEXICON = "docs/lexicon.md"
GLOBAL = f"""
[global]
key = "lexicon"
prefix = "WORD"
title = "Lexicon"
files = ["{LEXICON}"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
HEADER = "# Lexicon\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"


def ok(world: World, repo: Path, *argv: str, **options):
    """`tessr <argv>` in `repo`, which must exit 0."""
    result = world.tessr(repo, *argv, **options)
    assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
    return result


def land(world: World, repo: Path, message: str = "a change", remote: str = "origin") -> str:
    """Everything in `repo` committed, whatever the commit hook thinks of it, and pushed to `main`."""
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", message)
    world.git(repo, "push", "-q", remote, "main")
    return world.git(repo, "rev-parse", "HEAD")


def installed(world: World, name: str = "team") -> tuple[Path, Path]:
    """The clone `name` and its bare remote, Tessera installed with its one default registry, `adr`, its prefix `DEC`:
    this repository declares the default's own prefix, and reads its tests' text whole."""
    remote, repo = world.bare(f"{name}.git"), world.repo(name)
    write_lf(repo / "README.md", "# The project\n")
    world.git(repo, "remote", "add", "origin", str(remote))
    land(world, repo)
    world.record_default(repo, remote)
    ok(world, repo, "init", "--defaults")
    edit(repo / CONFIGURATION, 'prefix = "ADR"', 'prefix = "DEC"')
    land(world, repo, "Declare Tessera registries")
    ok(world, repo, "init")
    return repo, remote


def edit(path: Path, old: str, new: str) -> None:
    """The one `old` of the file at `path` replaced by `new`."""
    text = path.read_bytes().decode("utf-8")
    assert text.count(old) == 1, f"{old!r} stands {text.count(old)} times in {path}: {text}"
    write_lf(path, text.replace(old, new))


def configured(repo: Path, extra: str) -> None:
    """The working tree's configuration with `extra` at its end."""
    path = repo / CONFIGURATION
    write_lf(path, path.read_text("utf-8") + extra)


def with_names(world: World, repo: Path, *names: str) -> None:
    """The global registry `lexicon` declared, landed, its ledger created, and each of `names` minted and landed."""
    configured(repo, GLOBAL)
    write_lf(repo / LEXICON, HEADER)
    land(world, repo, "Declare the lexicon")
    ok(world, repo, "init")
    for name in names:
        ok(world, repo, "mint", "lexicon", name)
    land(world, repo, "The names")


def rename_row(repo: Path, old: str, new: str) -> None:
    edit(repo / LEXICON, f"| {old} |", f"| {new} |")


def drop_row(repo: Path, name: str) -> None:
    kept = [line for line in (repo / LEXICON).read_text("utf-8").splitlines(keepends=True)
            if not line.startswith(f"| {name} |")]
    write_lf(repo / LEXICON, "".join(kept))


def decision(world: World, repo: Path, title: str, body: str = "") -> str:
    """A decision minted in `adr`, its file holding `body` below its heading; its id."""
    minted = ok(world, repo, "mint", "adr", title, "--json").json()
    write_lf(repo / minted["path"], f"# {minted['id']} — {title}\n" + (f"\n{body}\n" if body else ""))
    return minted["id"]


def findings(result) -> list[tuple[str, str]]:
    """Each finding of a `check --json`: its code and the path it stands in."""
    return [(error["code"], error["location"].split(":")[0].split("#")[0]) for error in result.json()["errors"]]


def before_push(world: World, name: str, source: str) -> dict[str, str]:
    """An environment whose `git` runs the Python `source`, once, just before the first `git push` that deletes a ref
    under `refs/tessera/alloc/`, with `git(*args)` bound to the real one: what another clone does between a red button's
    last read and its push, made exact. The engine must start in it."""
    real = run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout.strip()
    program = str(Path(real) / "git")
    done = world.root / f"{name}-done"
    shim = command_shim(world.root / name, "git", f"""import os, subprocess, sys
def git(*args):
    return subprocess.run([{program!r}, *args], capture_output=True, check=True).stdout.decode().strip()
argv = sys.argv[1:]
if "push" in argv and any(word.startswith(":refs/tessera/alloc/") for word in argv) and not os.path.exists({str(done)!r}):
    open({str(done)!r}, "w").close()
{chr(10).join('    ' + line for line in source.splitlines())}
sys.exit(subprocess.run([{program!r}, *argv]).returncode)
""")
    return {"PATH": path_first(shim.parent, world.env["PATH"])}


def run_line(world: World, repo: Path, line: str) -> subprocess.CompletedProcess:
    """A command line `tessr` printed, given to a shell as printed, `tessr` being this build."""
    if os.name == "nt":
        argv = [sys.executable, "-m", *shlex.split(line)]
        return subprocess.run(argv, cwd=repo, env=world.env, capture_output=True, encoding="utf-8", timeout=300)
    return subprocess.run(["sh", "-c", line], cwd=repo, env=world.env, capture_output=True, encoding="utf-8",
                          timeout=300)
