"""The union fixture (ADR-26.2.18): a remote whose `main` declares two File registries of table rows (`risk`, keyed by
id with a title column, and `lex`, keyed by its text), one of heading rows (`tasks`) and a Global registry of key
`lexicon`, each file seeded; clones of it, and a `tessr` shim first on `PATH` for the hooks git runs. AC-316, AC-317
and AC-320 share it."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.check import shim
from support.world import World, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "union"

[global]
key = "lexicon"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"

[registries.lex]
prefix = "LEX"
title = "Glossary"
counter_start = 1

[registries.lex.storage]
kind = "file"
path = "docs/glossary.md"

[registries.lex.rows]
on = "table"
column = "Term"
key = "text"

[registries.risk]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risk.storage]
kind = "file"
path = "docs/risks.md"

[registries.risk.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Risk"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
SEEDS = {
    "docs/glossary.md": "# Glossary\n\n| Term |\n|---|\n",
    "docs/names.md": "# Names\n\n| Name |\n|---|\n",
    "docs/risks.md": "# Risks\n\n| Id | Risk | Owner |\n|---|---|---|\n| RISK-1 | Supplier outage |  |\n",
    "docs/tasks.md": "# Tasks\n\n## JOB-1 — Seed the tasks\n\nOpen.\n",
}
BLOCK = ("# tessera:begin (registry files whose rows git merges by union)\n"
         "/docs/glossary.md merge=union\n"
         "/docs/names.md merge=union\n"
         "/docs/risks.md merge=union\n"
         "# tessera:end\n")
"""The block `tessr setup converge` writes for `REGISTRIES` (AC-316): one line per table-row file, sorted by path."""
COMMIT_NEXT = 'git add .gitattributes && git commit -m "Merge registry rows by union" && git push origin main'


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def union_remote(world: World, registries: str = REGISTRIES, seeds: dict[str, str] | None = None,
                 attributes: str | None = None) -> tuple[Path, Path]:
    """A bare remote whose `main` holds `registries` and `seeds` (and `.gitattributes` holding `attributes` when given),
    its ledgers created by a converge in the seed clone, which the default branch records: the remote and that seed
    clone, whose converge wrote no `.gitattributes` unless `attributes` was given (it is then reset to the commit's)."""
    remote = world.bare("union.git")
    seed = world.repo("seed")
    world.write_config(seed, registries, remote="origin")
    for rel, text in (SEEDS if seeds is None else seeds).items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    if attributes is not None:
        write_lf(seed / ".gitattributes", attributes)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    converged = world.tessr(seed, "setup", "converge")
    assert converged.code == 0, shown(converged)
    if attributes is not None:
        world.git(seed, "checkout", "--", ".gitattributes")
    elif (seed / ".gitattributes").exists():
        (seed / ".gitattributes").unlink()
    return remote, seed


def landed_remote(world: World, tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """`union_remote`'s remote with its ledgers created and the block `setup converge` writes committed and pushed on
    `main`: the remote and the environment whose `PATH` runs this checkout's `tessr` for git's hooks."""
    remote, seed = union_remote(world)
    converged = world.tessr(seed, "setup", "converge")
    assert converged.code == 0, shown(converged)
    assert (seed / ".gitattributes").read_text("utf-8") == BLOCK, (seed / ".gitattributes").read_text("utf-8")
    world.git(seed, "add", ".gitattributes")
    world.git(seed, "commit", "-q", "-m", "Merge registry rows by union")
    world.git(seed, "push", "-q", "origin", "main")
    return remote, {**world.env, **shim(tmp_path)}


def git_run(repo: Path, env: dict[str, str], *argv: str) -> subprocess.CompletedProcess:
    """`git <argv>` in `repo` with `env`, its streams kept, never raising: a merge or a pull whose hook refuses exits
    1, and the test reads both."""
    return run_bounded(["git", *argv], cwd=repo, env=env, capture_output=True, encoding="utf-8")


def merge_head(world: World, repo: Path) -> bool:
    """Whether a merge is in progress in `repo`: `MERGE_HEAD` exists at its git path."""
    return (repo / world.git(repo, "rev-parse", "--git-path", "MERGE_HEAD")).is_file()


def fetched_clone(world: World, remote: Path, name: str) -> Path:
    """A clone of `remote` whose ledgers are fetched, as a teammate's after `tessr sync`: its commit hook judges
    against them, where a clone that never fetched them cannot judge (`E-CHECK-LEDGER`)."""
    repo = world.clone(remote, name)
    fetched = world.tessr(repo, "system", "fetch")
    assert fetched.code == 0, shown(fetched)
    return repo
