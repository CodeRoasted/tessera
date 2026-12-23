"""AC-585: a schema bump carries the files no judged path holds, and the advance crosses it once it lands (RUL-213.2,
ADR-6.2 amended); a read point whose configuration this build cannot read covers nothing (RUL-213.8).

The fixture is the criterion's: a bare remote whose Default branch's configuration is of schema N, the schema before the
one this tool reads (N + 1, `SCHEMA_VERSION`), declares `[identity] baseline` at its tip T, and a directory registry
`spec` holding `docs/spec/SPEC-1.md` with `## 1. Errors`, cited as `SPEC-1.1` by `README.md`; the commit hook
installed. Each commit of the default branch at N is made by git alone, after the clone converged at N + 1."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.check import shim
from support.upgrade import UNRELEASED
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

OLD, NEW = SCHEMA_VERSION - 1, SCHEMA_VERSION
CONFIG = ".tessera/registries.toml"
REGISTRIES = """\
schema = {schema}

[project]
name = "carries"

[allocator]
remote = "origin"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
required = true
"""
SPEC = "docs/spec/SPEC-1.md"
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1. Errors\n\nThe errors it raises.\n"
EDITED = SPEC_DOC.replace("The errors it raises.", "The errors it raises, and when.")
"""`## 1. Errors` with its title kept and its body edited: a change to a judged path that rewrites no cited section."""
REWRITTEN = SPEC_DOC.replace("## 1. Errors\n\nThe errors it raises.", "## 1. Faults\n\nAnother text.")
"""`## 1. Errors` retitled and its body rewritten."""
README = "README.md"
CITING = "# Readme\n\nSee SPEC-1.1 for the errors.\n"
README_AT = "README.md:3:5"
BESIDE = {"src/x.py": "x = 1\n", ".github/workflows/ci.yml": "name: ci\non: push\njobs: {}\n"}
"""The files outside every judged path the bump carries: its build and its workflow."""
BASELINE_AT = ".tessera/registries.toml#identity.baseline"


def git(world, repo: Path, *argv: str) -> str:
    return world.git(repo, *argv).strip()


def commit(world, repo: Path, files: dict[str, str], message: str) -> str:
    """`files` written and committed by git alone, no hook run, even when they change nothing; the commit."""
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", message)
    return git(world, repo, "rev-parse", "HEAD")


def config(schema: int, baseline: str | None, extra: str = "") -> str:
    return REGISTRIES.format(schema=schema) + extra + (f'\n[identity]\nbaseline = "{baseline}"\n' if baseline else "")


def check(world, repo: Path, tree: str, env: dict[str, str] | None = None) -> dict:
    result = world.tessr(repo, "check", "--tree", tree, "--json", env=env)
    payload = result.json()
    assert result.code == payload["exit"], result.out + result.err
    return payload


def located(payload: dict) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in payload["errors"])


def remote_repository(world, name: str, schema: int = OLD) -> tuple[Path, str]:
    """The criterion's repository: its spec adopted at N + 1, then its default branch moved to `schema`, then its tip T
    declared the identity baseline in a configuration-only commit, pushed. The clone and T."""
    remote = world.bare(f"{name}.git")
    repo = world.root / name
    world.git(world.root, "clone", "-q", remote.as_uri(), str(repo))
    world.clones.append(repo)
    world.git(repo, "switch", "-q", "-c", "main")
    commit(world, repo, {CONFIG: config(NEW, None), SPEC: SPEC_DOC, README: CITING},
           "the spec, and README.md citing SPEC-1.1")
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    adopted = world.tessr(repo, "adopt", "docs/spec")
    assert adopted.code == 0, f"adopt: {adopted.out}{adopted.err}"
    commit(world, repo, {CONFIG: config(schema, None)}, f"the default branch at schema {schema}")
    tip = git(world, repo, "rev-parse", "HEAD")
    t = commit(world, repo, {CONFIG: config(schema, tip)}, "T: the identity baseline at the default branch's tip")
    world.git(repo, "push", "-q", "origin", "main")
    return repo, t


def hooked(world, repo: Path, tmp_path: Path) -> dict[str, str]:
    assert world.tessr(repo, "setup", "hooks").code == 0
    return {**world.env, **shim(tmp_path)}


def hooked_commit(repo: Path, env: dict[str, str], message: str) -> subprocess.CompletedProcess:
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=env, capture_output=True, encoding="utf-8")


def staged_bump(world, repo: Path, t: str, beside: dict[str, str], old: int = OLD) -> None:
    """On T, the configuration's `schema` line alone changed from `old` to N + 1, and `beside` written, all staged."""
    world.git(repo, "switch", "-q", "-c", "bump", t)
    text = world.git(repo, "show", f"{t}:{CONFIG}")
    assert text.count(f"schema = {old}\n") == 1, text
    for rel, text in {CONFIG: text.replace(f"schema = {old}\n", f"schema = {NEW}\n", 1), **beside}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")


def landed(world, repo: Path, message: str) -> str:
    """The branch `bump` landed on `main` by a merge commit whose first parent is `main`'s tip, no check run, pushed."""
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", message, "bump")
    world.git(repo, "push", "-q", "origin", "main")
    return git(world, repo, "rev-parse", "HEAD")


# -- Its build and its workflow ride with it --------------------------------------------------------------------------

def test_ac585_a_bump_carrying_its_build_and_its_workflow_passes_the_hook_and_each_check(world, tmp_path):
    repo, t = remote_repository(world, "carried")
    env = hooked(world, repo, tmp_path)
    staged_bump(world, repo, t, BESIDE)
    staged = check(world, repo, "staged")
    assert (staged["exit"], staged["errors"]) == (0, []), staged
    assert staged["configuration"]["baseline"]["read_at"] == "staged", staged["configuration"]
    hook = hooked_commit(repo, env, "the schema bump, its build and its workflow")
    assert hook.returncode == 0, f"the hook refused the bump: {hook.stdout}{hook.stderr}"
    bump = git(world, repo, "rev-parse", "HEAD")
    judged = check(world, repo, bump)
    assert (judged["exit"], judged["errors"]) == (0, []), judged
    assert judged["configuration"]["baseline"]["read_at"] == bump, judged["configuration"]


# -- Once landed, the advance crosses it ------------------------------------------------------------------------------

def test_ac585_once_landed_the_advance_crosses_the_bump_and_a_later_rewrite_is_e_cite_identity(world):
    repo, t = remote_repository(world, "crossed")
    staged_bump(world, repo, t, BESIDE)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump, its build and its workflow")
    merge = landed(world, repo, "L: the bump landed")
    assert git(world, repo, "rev-parse", f"{merge}^1") == t
    default = check(world, repo, "default")
    assert default["configuration"]["baseline"]["effective"] == merge, default["configuration"]
    later = commit(world, repo, {SPEC: REWRITTEN}, "## 1. Errors retitled and rewritten")
    world.git(repo, "push", "-q", "origin", "main")
    rewritten = check(world, repo, "default")
    assert located(rewritten) == [("E-CITE-IDENTITY", README_AT)], rewritten
    assert f"commit {later[:12]}" in rewritten["errors"][0]["message"], rewritten["errors"][0]


# -- A judged path beside it is still refused -------------------------------------------------------------------------

def test_ac585_a_bump_that_also_changes_a_judged_path_is_refused_e_check_bump_before_c2(world):
    # From a schema no release has carried: a bump from a released one may carry a document (AC-draft-3b2d9d-1).
    for name, beside in {"spec": {SPEC: EDITED}, "moves": {".tessera/moves": ""}}.items():
        repo, t = remote_repository(world, f"judged-{name}", schema=UNRELEASED)
        staged_bump(world, repo, t, {**BESIDE, **beside}, UNRELEASED)
        refused = check(world, repo, "staged")
        assert (refused["exit"], located(refused), refused["arms_run"]) == (
            1, [("E-CHECK-BUMP", BASELINE_AT)], ["C1"]), f"{name}: {refused}"


# -- Outside a bump, the same step is crossed -------------------------------------------------------------------------

def test_ac585_outside_a_bump_a_policy_change_committed_with_a_source_file_is_crossed(world):
    repo, t = remote_repository(world, "policy", schema=NEW)
    declared = git(world, repo, "rev-parse", f"{t}^")
    step = commit(world, repo, {CONFIG: config(NEW, declared, '\n[citations]\nhistory = ["CHANGELOG.md"]\n'),
                                "src/x.py": "x = 1\n"}, "citations.history and a source file")
    world.git(repo, "push", "-q", "origin", "main")
    default = check(world, repo, "default")
    assert default["configuration"]["baseline"]["effective"] == step, default["configuration"]


# -- A read point of another schema covers nothing --------------------------------------------------------------------

def test_ac585_a_read_point_of_another_schema_covers_nothing_the_citation_is_e_cite_history(world):
    # From a schema no release has carried: this build reads the history of a released one (AC-draft-3b2d9d-1).
    repo, t = remote_repository(world, "uncovered", schema=UNRELEASED)
    staged_bump(world, repo, t, {**BESIDE, SPEC: EDITED}, UNRELEASED)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump, with the spec edited")
    landed(world, repo, "the refused bump landed by a merge no check judged")
    default = check(world, repo, "default")
    assert ("E-CITE-HISTORY", README_AT) in located(default), default
    commit(world, repo, {SPEC: REWRITTEN}, "## 1. Errors retitled and rewritten")
    world.git(repo, "push", "-q", "origin", "main")
    later = check(world, repo, "default")
    assert ("E-CITE-HISTORY", README_AT) in located(later), later
    assert ("E-CITE-IDENTITY", README_AT) not in located(later), later
