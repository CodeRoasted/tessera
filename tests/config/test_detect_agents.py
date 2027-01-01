"""AC-348: what `tessr setup detect` writes lands with the agents' files that it makes stale."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.world import local_repo_with, run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
REGISTRIES = """\
schema = 15

[project]
name = "mixed"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


# -- a proposal mixed on its own is written part by part (ADR-26.2.21) -----------------------------------------------

PARTS_FILES = {"docs/adr/PROP-1.md": "# One\n\n## 1. Topic one\n\nText.\n",
               "docs/adr/PROP-2.md": "# Two\n\n## 1. Topic two\n\nText.\n", "docs/adr/README.md": "# Read me\n"}
"""Two entries, which the Ledger's creation adopts, and a TRACKED README.md, unregistered: the file the `exclude`
part leaves out, which any later part would judge as a candidate."""
DRAFTS = {f"docs/adr/PROP-00{n}-x{n}.md": f"# P{n}\n\n## 1. Topic {n}\n\nText.\n" for n in (4, 5, 6)}
"""Three untracked drafts the padded titled template numbers: the relocation detect proposes."""


def parts_repo(world, tmp_path: Path, remote: bool, labelled: bool = True) -> Path:
    """`adr` holding PROP-1 and PROP-2 on the default branch, the commit hook installed, the drafts untracked, each heading
    numbered where `labelled`; in
    Local mode, or a clone of a remote whose HEAD names `main`."""
    files, drafts = (texts if labelled else {rel: text.replace("## 1. ", "## ") for rel, text in texts.items()}
                     for texts in (PARTS_FILES, DRAFTS))
    if remote:
        bare = world.seeded_remote(REGISTRIES, files)
        repo = world.clone(bare, "parts")
        assert world.tessr(repo, "setup", "converge").code == 0
    else:
        repo = local_repo_with(world, files, registries=REGISTRIES, name="parts")
    assert world.tessr(repo, "setup", "hooks", env=shim(tmp_path)).code == 0
    for rel, text in drafts.items():
        write_lf(repo / rel, text)
    return repo


def run_printed(world, repo: Path, tmp_path: Path, printed: str) -> str:
    """The `next:` line of `printed`, run as printed with `sh` through the commit hook; its standard output."""
    line = printed.splitlines()[-1]
    assert line.startswith("next: "), f"no next: line ends\n{printed}"
    ran = run_bounded(["sh", "-c", line[len("next: "):]], cwd=repo, env={**world.env, **shim(tmp_path)},
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{line}\nexit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran.stdout


@pytest.mark.parametrize("stale", (True, False), ids=("stale", "equal"))
def test_ac348_detect_chains_setup_agents_while_its_part_leaves_a_file_stale(world, tmp_path, stale):
    """AC-348: a proposal that keeps the Document form, written while an agent file names another configuration, lands with
    that file rewritten: the `next:` starts with `tessr setup agents && ` and adds the file after the configuration in its
    `git add`, the rest unchanged; a proposal written while every file is equal adds nothing."""
    repo = parts_repo(world, tmp_path, remote=True, labelled=False)
    env = {**world.env, **shim(tmp_path)}
    write_lf(repo / "CLAUDE.md", "# Parts\n")
    assert world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md").code == 0
    world.git(repo, "checkout", "-q", "--", CONFIG)
    claude = repo / "CLAUDE.md"
    if stale:
        write_lf(claude, claude.read_text("utf-8").replace("`docs/adr`", "`docs/proposals`", 1))
    agent_files = [line[3:] for line in world.git(repo, "status", "--porcelain", "--untracked-files=all").splitlines()
                   if not line[3:].startswith("docs/adr/")]
    world.git(repo, "add", *agent_files)
    committed = run_bounded(["git", "commit", "-q", "-m", "Agents, one hand edit"], cwd=repo, env=env,
                            capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    world.git(repo, "push", "-q", "origin", "main")
    line = 'git add {0} && git commit -m "Change Tessera registries" -- {0} && git push origin main'
    first = world.tessr(repo, "setup", "detect", "adr")
    assert first.code == 0, shown(first)
    assert first.out.splitlines()[-1] == (
        f"next: tessr setup agents && {line.format(f'{CONFIG} CLAUDE.md')}" if stale else f"next: {line.format(CONFIG)}"), \
        shown(first)
    run_printed(world, repo, tmp_path, first.out)
    assert "`docs/adr`" in world.git(repo, "show", "HEAD:CLAUDE.md"), "the commit holds the rewritten file"
