"""A clear in a clone whose commit hook is the project's own and calls Tessera's (ADR-13.2, ADR-26.2.24.2): the clear
keeps that hook, and the landing its `next:` names must still land."""

from __future__ import annotations

import os

import pytest

from support.check import shim
from support.recovery import next_line
from support.routes import run_route
from support.view import ok
from support.world import local_repo_with, run_bounded, write_lf

OWN = "#!/bin/sh\ntessr system pre-commit || exit $?\n"
"""A project's own hook, which runs Tessera's and could run more: `tessr setup hooks` finds it current and keeps it."""


@pytest.mark.skipif(os.name == "nt", reason="the hook is made executable by its mode")
def test_the_landing_a_clear_names_runs_with_the_hook_the_clear_kept(world, tmp_path):
    # refs: AC-462, ADR-13.2, ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, adopt=("docs/dec",))
    hook = repo / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    write_lf(hook, OWN)
    hook.chmod(0o755)
    hooked = ok(world.tessr(repo, "setup", "hooks"), "the hooks")
    assert "unchanged .git/hooks/pre-commit" in hooked.out, hooked.out
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the plan").json()
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]),
                 "the clear")
    assert hook.read_text("utf-8") == OWN, "the clear keeps a hook it did not write"
    line = next_line(applied.out)
    if ".git/hooks/pre-commit" in line:
        write_lf(hook, "#!/bin/sh\n")  # the reader told to take the call out of the kept hook does it first
    ran = run_route(line, lambda command: run_bounded(["sh", "-c", command], cwd=repo, env={**world.env, **shim(tmp_path)},
                                                      capture_output=True, encoding="utf-8"))
    assert ran.returncode == 0, f"next: {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    assert world.git(repo, "log", "-1", "--format=%s") == "Clear Tessera"
