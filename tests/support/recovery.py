"""The git state of a clone and its remote, the diff of two such states, and the verbs a reset or purge leaves
in place: the reset and purge tests share them. And a clear run as a person runs it (`cleared`), its `next:` lines run
by a shell: the clear's tests share it with the mint's, whose Ledger another clone clears (AC-473)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from support.world import run_bounded, write_lf


def _ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return json.loads(result.out) if result.out.startswith("{") else result


def git_state(world, repo: Path, remote: Path | None) -> dict:
    """Everything a plan must leave byte-unchanged: the working tree, the index, every local and
    remote ref, and every file under $GIT_DIR/tessera/ (the engine's log aside: it is the engine's, not state)."""
    git_dir = Path(world.git(repo, "rev-parse", "--absolute-git-dir"))
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    runtime = {path.relative_to(git_dir).as_posix(): path.read_bytes() for path in sorted((git_dir / "tessera").rglob("*"))
               if path.is_file() and path.name != "engine.log"}
    index = (git_dir / "index").read_bytes() if (git_dir / "index").exists() else None
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
    return {"files": files, "index": index, "refs": refs, "runtime": runtime,
            "remote": world.remote_refs(remote, "refs/") if remote is not None else None}


def diff_state(before: dict, after: dict) -> list[str]:
    out = []
    for part in before:
        if before[part] != after[part]:
            if isinstance(before[part], dict):
                keys = sorted(set(before[part]) | set(after[part]))
                changed = [key for key in keys if before[part].get(key) != after[part].get(key)]
                out.append(f"{part}: {changed}")
            else:
                out.append(f"{part}: {before[part]!r} -> {after[part]!r}")
    return out


VERBS = [
    ("status",), ("setup", "validate"), ("setup", "validate", "--worktree"), ("check",), ("check", "--tree", "HEAD"),
    ("check", "--tree", "staged"), ("brief", "DEC-1"), ("resolve", "DEC-1"), ("setup", "converge", "--plan"),
    ("setup", "converge"), ("mint", "dec", "explicit"), ("sync",), ("adopt", "docs/dec", "--plan"), ("adopt", "docs/dec"),
    ("fix", "--plan"), ("fix",), ("fix", "confirm", "DEC-1", "--plan"), ("fix", "confirm", "DEC-1"),
    ("retire", "DEC-2"), ("relink", "DEC-1", "docs/dec/0001-a.md"), ("setup", "detect", "--plan"), ("setup", "detect"),
    ("registry", "migrate", "dec", "--plan"), ("registry", "migrate", "dec"), ("system", "index", "rebuild"),
    ("setup", "hooks"), ("system", "mcp", "status"), ("system", "mcp", "close"), ("system", "mcp", "open"),
    ("setup", "agents"),
]


def shell(world, repo: Path, command: str):
    """`command`, a `next:` line, run as printed by a shell, `tessr` being this build."""
    shim = repo.parent / "tessr-bin"
    if not (shim / "tessr").exists():
        shim.mkdir(exist_ok=True)
        write_lf(shim / "tessr", f'#!/bin/sh\nexec "{sys.executable}" -m tessr "$@"\n')
        os.chmod(shim / "tessr", 0o755)
    env = {**world.env, "PATH": f"{shim}{os.pathsep}{world.env.get('PATH', os.environ['PATH'])}"}
    ran = run_bounded(["sh", "-c", command], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{command}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    return ran


def next_line(text: str) -> str:
    return next(line[len("next: "):] for line in text.splitlines() if line.startswith("next: "))


def planned(world, repo: Path, remote: Path | None) -> dict:
    """`tessr setup clear --plan --json`, asserting that it wrote nothing, the engine started first by a
    status, or, in a working tree that holds no configuration after the first run, by a plan."""
    warm = ("status",) if (repo / ".tessera/registries.toml").is_file() else ("setup", "clear", "--plan", "--json")
    _ok(world.tessr(repo, *warm), "the engine started before the plan")
    before = git_state(world, repo, remote)
    result = world.tessr(repo, "setup", "clear", "--plan", "--json")
    after = git_state(world, repo, remote)
    assert not diff_state(before, after), f"setup clear --plan wrote: {diff_state(before, after)}"
    return _ok(result, "setup clear --plan")


def first_run(world, repo: Path, remote: Path | None) -> dict:
    """The clear's first run (ADR-13.2, AC-462): its plan, its apply, then the landing its `next:` prints, run as
    printed, which ends with the second run's plan; that plan, read again as JSON."""
    plan = planned(world, repo, remote)
    assert plan["phase"] == "tree", plan
    applied = _ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]),
                 "the first run")
    shell(world, repo, next_line(applied.out))
    return planned(world, repo, remote)


def cleared(world, repo: Path, remote: Path | None) -> tuple[dict, dict]:
    """Both runs of the clear (ADR-13.2): the second run's plan, and its answer."""
    plan = first_run(world, repo, remote)
    assert plan["phase"] == "ledgers", plan
    return plan, _ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"],
                                "--json"), "the second run")


def raw_commit(world, repo: Path, files: dict[str, str], message: str) -> str:
    """A root commit of `files`, written with git's plumbing alone: a ledger or floor in any format, older ones
    included, independent of the code under test."""
    lines = []
    for name in sorted(files):
        blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env, check=True,
                           input=files[name].encode("utf-8"), capture_output=True).stdout.decode().strip()
        lines.append(f"100644 blob {blob}\t{name}\n")
    tree = run_bounded(["git", "mktree"], cwd=repo, env=world.env, check=True, input="".join(lines).encode(),
                       capture_output=True).stdout.decode().strip()
    env = {**world.env, "GIT_AUTHOR_NAME": "Tessera", "GIT_AUTHOR_EMAIL": "tessera@invalid",
           "GIT_COMMITTER_NAME": "Tessera", "GIT_COMMITTER_EMAIL": "tessera@invalid",
           "GIT_AUTHOR_DATE": "@0 +0000", "GIT_COMMITTER_DATE": "@0 +0000"}
    return run_bounded(["git", "commit-tree", tree, "-m", message], cwd=repo, env=env, check=True,
                       capture_output=True).stdout.decode().strip()
