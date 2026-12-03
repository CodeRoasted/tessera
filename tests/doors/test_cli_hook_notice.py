"""AC-303: in a clone with no pre-commit hook, the commands that write what a commit carries name `tessr setup hooks`
whatever standard error is, and the reads and the plans on a terminal only (ADR-26.2.16, ADR-26.2.24.5).

The line is the CLI door's, decided in its process from its standard error and `git rev-parse --git-path
hooks/pre-commit`, so it is proved through real processes whose streams are pseudo-terminals (`support.terminal`).
Each run in the clone with no hook is compared with the same run in a clone of the same remote that holds a hook: the
notice is the whole difference, on standard error, after the command's own output."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.terminal import POSIX_ONLY, Streams, run
from support.world import World, local_repo_with, run_bounded, write_lf

pytestmark = POSIX_ONLY

ADR_REGISTRY = """\
schema = 14

[project]
name = "hooked"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
NOTICE = (b"tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked\n"
          b"  next: tessr setup hooks\n")
ESCAPE = re.compile(rb"\x1b\[[0-9;]*m")
TEAM_HOOK = "#!/bin/sh\nexit 0\n"
READS = (("status",), ("check",), ("sync", "--plan"), ("brief", "ADR-1"), ("resolve", "ADR-1"))
MINTED = re.compile(rb"^ADR-\d+\tdocs/adr/ADR-\d+\.md\n\Z")


def plain(data: bytes) -> bytes:
    return ESCAPE.sub(b"", data)


def initialised(world: World) -> Path:
    """A remote whose `main` holds the configuration and `ADR-1`, its ledger on the remote: the remote."""
    remote = world.bare("hooked.git")
    seed = world.repo("seed")
    world.write_config(seed, ADR_REGISTRY, remote="origin")
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    for argv in (("setup", "converge"), ("mint", "adr", "Use PostgreSQL")):
        done = world.tessr(seed, *argv)
        assert done.code == 0, f"{argv}: {done.out}{done.err}"
    world.commit_all(seed, "ADR-1")
    world.git(seed, "push", "-q", "origin", "main")
    return remote


def clones(world: World) -> tuple[Path, Path]:
    """Two fresh clones of `initialised`'s remote: one with no hook, one whose hook the team wrote."""
    remote = initialised(world)
    bare, hooked = world.clone(remote, "bare"), world.clone(remote, "hooked")
    hook = Path(world.git(hooked, "rev-parse", "--git-path", "hooks/pre-commit"))
    (hooked / hook).parent.mkdir(parents=True, exist_ok=True)
    write_lf(hooked / hook, TEAM_HOOK)
    assert not (bare / world.git(bare, "rev-parse", "--git-path", "hooks/pre-commit")).exists(), "the clone has a hook"
    return bare, hooked


def told(without: Streams, beside: Streams) -> None:
    """`without`, a run in the clone with no hook, is `beside`'s run in the hooked clone with the notice after its
    standard error, and the same exit."""
    assert without.code == beside.code, f"no hook:\n{without.shown()}\nhooked:\n{beside.shown()}"
    assert plain(without.err) == plain(beside.err) + NOTICE, f"no hook:\n{without.shown()}\nhooked:\n{beside.shown()}"


@pytest.mark.parametrize("argv", READS, ids=[" ".join(argv) for argv in READS])
def test_ac303_a_read_in_a_clone_with_no_hook_names_setup_hooks_after_its_output(world, argv):
    bare, hooked = clones(world)
    beside = run(world, hooked, *argv)
    without = run(world, bare, *argv)
    told(without, beside)
    assert without.out == beside.out, f"standard output differs:\nno hook:\n{without.shown()}\nhooked:\n{beside.shown()}"


def test_ac303_a_mint_in_a_clone_with_no_hook_names_setup_hooks_after_its_output(world):
    bare, hooked = clones(world)
    beside = run(world, hooked, "mint", "adr", "x")
    without = run(world, bare, "mint", "adr", "y")
    told(without, beside)
    for printed in (without, beside):
        assert MINTED.match(printed.out) is not None, printed.shown()


@pytest.mark.parametrize("argv, streams", [
    (("status",), {"stderr": "pipe"}),
    (("check",), {"stderr": "pipe"}),
    (("status", "--json"), {}),
    (("check", "--json"), {}),
    (("mint", "adr", "x", "--json"), {}),
    (("check", "--tree", "staged"), {}),
    (("brief", "ADR-1"), {"stderr": "pipe"}),
    (("resolve", "ADR-1"), {"stderr": "pipe"}),
    (("sync", "--plan"), {"stderr": "pipe"}),
    (("mint", "adr", "x", "--plan"), {"stderr": "pipe"}),
    (("fix", "--plan"), {"stderr": "pipe"}),
    (("setup", "agents", "--plan"), {"stderr": "pipe"}),
    (("mint", "nope", "x"), {}),
    (("brief", "NOPE-1"), {}),
    (("resolve", "NOPE-1"), {}),
], ids=["stderr-a-pipe", "check-stderr-a-pipe", "status-json", "check-json", "mint-json", "check-staged",
        "brief-stderr-a-pipe", "resolve-stderr-a-pipe", "sync-plan", "mint-plan", "fix-plan", "agents-plan",
        "refused-mint", "refused-brief", "refused-resolve"])
def test_ac303_no_notice_in_a_pipe_under_json_for_the_staged_tree_or_for_a_refusal(world, argv, streams):
    bare, _ = clones(world)
    printed = run(world, bare, *argv, **streams)
    assert b"notice[hook]" not in printed.out + printed.err, printed.shown()


def test_ac303_after_its_next_installs_the_hooks_no_command_names_it(world):
    bare, _ = clones(world)
    assert b"notice[hook]" in run(world, bare, "status").err, "the fixture's clone prints no notice"
    named = plain(run(world, bare, "status").err).decode("utf-8").splitlines()[-1].removeprefix("  next: ")
    hooks = run_bounded(["sh", "-c", named], cwd=bare, env=world.env, capture_output=True, encoding="utf-8")
    assert hooks.returncode == 0 and (bare / ".git/hooks/pre-commit").is_file(), hooks.stdout + hooks.stderr
    for argv in READS:
        printed = run(world, bare, *argv)
        assert b"notice[hook]" not in printed.out + printed.err, printed.shown()


def test_ac303_a_hook_managers_hook_silences_it(world):
    bare, _ = clones(world)
    world.git(bare, "config", "core.hooksPath", ".husky")
    (bare / ".husky").mkdir()
    assert b"notice[hook]" in run(world, bare, "status").err, "an empty hooks path silenced the notice"
    write_lf(bare / ".husky/pre-commit", '#!/bin/sh\n. "$(dirname "$0")/_/husky.sh"\n')
    printed = run(world, bare, "status")
    assert printed.code == 0 and b"notice[hook]" not in printed.err, printed.shown()


def test_ac320_a_pre_commit_hook_without_the_merge_hook_prints_no_notice(world):
    """AC-320: `notice[hook]` keeps its test, the `pre-commit` hook alone (ADR-26.2.18)."""
    _, hooked = clones(world)
    assert not (hooked / world.git(hooked, "rev-parse", "--git-path", "hooks/pre-merge-commit")).exists()
    for argv in READS:
        printed = run(world, hooked, *argv)
        assert b"notice[hook]" not in printed.out + printed.err, printed.shown()


# -- ADR-26.2.24.5: a command that writes what a commit carries names it with standard error a pipe ------------------

SPECS_CONFIG = """\
schema = 14

[project]
name = "unhooked"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
SPECS_LABELLED = """
[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


FIRST = "ADR-1"
PADDED = "ADR-0" + "01"
"""`FIRST` padded, which `tessr fix` rewrites; split so that this file cites nothing padded."""


def written_with_a_pipe(world: World, repo: Path, *argv: str) -> Streams:
    printed = run(world, repo, *argv, stderr="pipe")
    assert printed.code == 0, printed.shown()
    assert plain(printed.err).endswith(NOTICE), printed.shown()
    return printed


def test_ac303_each_command_that_writes_names_setup_hooks_with_standard_error_a_pipe(world):
    bare, _ = clones(world)
    written_with_a_pipe(world, bare, "mint", "adr", "x")
    written_with_a_pipe(world, bare, "mint", "adr", "y", "--provisional")
    written_with_a_pipe(world, bare, "sync")
    write_lf(bare / "docs/adr/notes.md", "# Notes\n")
    written_with_a_pipe(world, bare, "adopt", "docs/adr/notes.md")
    write_lf(bare / "docs/adr/other.md", "# Other\n")
    world.git(bare, "rm", "-q", f"docs/adr/{FIRST}.md")
    written_with_a_pipe(world, bare, "relink", "ADR-1", "docs/adr/other.md")
    write_lf(bare / "NOTES.md", f"See {PADDED}.\n")
    written_with_a_pipe(world, bare, "fix")
    written_with_a_pipe(world, bare, "setup", "agents")
    world.git(bare, "add", "-A")
    world.git(bare, "commit", "-q", "-m", "everything above")
    written_with_a_pipe(world, bare, "registry", "move", "adr", "--path", "docs/decisions")


def test_ac303_registry_migrate_names_setup_hooks_with_standard_error_a_pipe(world):
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": "# SPEC-1 — Wire\n\n## 1. Frames\n\nx\n\n## 2. Errors\n\ny\n"}, SPECS_CONFIG,
                           "unhooked")
    world.write_config(repo, SPECS_CONFIG + SPECS_LABELLED, remote="")
    written_with_a_pipe(world, repo, "registry", "migrate", "specs")
