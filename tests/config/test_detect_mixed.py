"""AC-344 (ADR-26.2.21): `tessr setup detect` refuses `E-DETECT-MIXED` a write that would make the working tree's
configuration a change the gate refuses as mixed, writing nothing; its plan still prints; `setup declare` never meets it.

Placement: `setup detect` and `setup declare` on a local-mode repository, beside the other detect tests. The prefix is
spelled apart from this repository's own. Determinism: every file and every byte is fixed."""

from __future__ import annotations

import tomllib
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
FILES = {"docs/adr/PROP-1.md": "# One\n", "docs/adr/PROP-2.md": "# Two\n", "docs/adr/README.md": "# Read me\n"}
NEXT = ("see the relocation of adr in flight: git diff -- .tessera/registries.toml; then land it, and detect again: "
        "tessr setup detect adr")


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def relocating(world) -> Path:
    """`adr` holding 2 entries on the default branch, relocated to docs/decisions in the working tree, not committed."""
    repo = local_repo_with(world, FILES, registries=REGISTRIES, adopt=("docs/adr",))
    world.git(repo, "mv", "docs/adr", "docs/decisions")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('path = "docs/adr"', 'path = "docs/decisions"'))
    return repo


def exclude(repo: Path) -> list[str] | None:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["adr"]["storage"].get("exclude")


def test_ac344_detect_refuses_to_mix_its_proposal_into_a_relocation_in_flight_and_writes_nothing(world):
    repo = relocating(world)
    before = (repo / CONFIG).read_bytes()
    result = world.tessr(repo, "setup", "detect", "adr")
    assert result.code == 1 and result.err.startswith(f"tessr: error[E-DETECT-MIXED]: {CONFIG}: "), shown(result)
    assert result.err.splitlines()[-1] == f"  next: {NEXT}", shown(result)
    assert (repo / CONFIG).read_bytes() == before, "a refused detect wrote"
    answer = world.tessr(repo, "setup", "detect", "adr", "--json")
    assert (answer.code, answer.error()["code"], answer.error()["location"]) == (1, "E-DETECT-MIXED", CONFIG), \
        shown(answer)


def test_ac344_the_plan_prints_the_proposal_and_exits_0(world):
    repo = relocating(world)
    plan = world.tessr(repo, "setup", "detect", "adr", "--plan")
    assert plan.code == 0 and '+exclude = ["README.md"]' in plan.out, shown(plan)


def test_ac344_with_the_relocation_landed_detect_writes_the_exclude(world):
    repo = relocating(world)
    world.commit_all(repo, "relocate adr")
    result = world.tessr(repo, "setup", "detect", "adr")
    assert result.code == 0, shown(result)
    assert exclude(repo) == ["README.md"], (repo / CONFIG).read_text("utf-8")


def test_ac344_declare_writes_detects_proposal_and_is_never_refused_e_detect_mixed(world):
    repo = local_repo_with(world, {**FILES, "docs/specs/wire.md": "# Wire\n", "docs/specs/README.md": "# Specs\n"},
                           registries=REGISTRIES, adopt=("docs/adr",))
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPC")
    assert declared.code == 0, shown(declared)
    assert tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["specs"]["storage"]["exclude"] == \
        ["README.md"]
    world.git(repo, "checkout", "--", CONFIG)
    world.git(repo, "mv", "docs/adr", "docs/decisions")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('path = "docs/adr"', 'path = "docs/decisions"'))
    in_flight = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPC")
    assert in_flight.code == 1 and "E-DETECT-MIXED" not in in_flight.err, shown(in_flight)


def test_ac344_a_proposal_that_keeps_the_change_in_flight_alone_is_written(world):
    """The refusal is for a write that makes the change mixed: detect's proposal for a Registry the working tree
    declares by hand, not landed, stays part of that declaration and is written."""
    repo = local_repo_with(world, {**FILES, "docs/specs/wire.md": "# Wire\n", "docs/specs/README.md": "# Specs\n"},
                           registries=REGISTRIES, adopt=("docs/adr",))
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + '\n[registries.specs]\nprefix = "SPC"\n'
             'title = "Specifications"\ncounter_start = 1\n\n[registries.specs.storage]\nkind = "directory"\n'
             'path = "docs/specs"\n')
    result = world.tessr(repo, "setup", "detect", "specs")
    assert result.code == 0, shown(result)
    assert tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["specs"]["storage"]["exclude"] == \
        ["README.md"]


# -- a proposal mixed on its own is written part by part (ADR-26.2.21) -----------------------------------------------

PARTS_FILES = {"docs/adr/PROP-1.md": "# One\n\n## 1. Topic one\n\nText.\n",
               "docs/adr/PROP-2.md": "# Two\n\n## 1. Topic two\n\nText.\n", "docs/adr/README.md": "# Read me\n"}
"""Two entries, which the Ledger's creation adopts, and a TRACKED README.md, unregistered: the file the `exclude`
part leaves out, which any later part would judge as a candidate."""
DRAFTS = {f"docs/adr/PROP-00{n}-x{n}.md": f"# P{n}\n\n## 1. Topic {n}\n\nText.\n" for n in (4, 5, 6)}
"""Three untracked drafts the padded titled template numbers: the relocation detect proposes."""
TITLED = "{PREFIX}-{n:03}-{title}.md"
DOCUMENT = ('{"kind": "markdown", "labels": [{"on": "heading", "shape": "number", "syntax": "{label}. ", '
            '"required": true}]}')
PART_NEXT = 'git add .tessera/registries.toml && git commit -m "Land a part of tessr setup detect adr" -- .tessera/registries.toml'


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


def storage(repo: Path) -> dict:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["adr"]


def run_printed(world, repo: Path, tmp_path: Path, printed: str) -> str:
    """The `next:` line of `printed`, run as printed with `sh` through the commit hook; its standard output."""
    line = printed.splitlines()[-1]
    assert line.startswith("next: "), f"no next: line ends\n{printed}"
    ran = run_bounded(["sh", "-c", line[len("next: "):]], cwd=repo, env={**world.env, **shim(tmp_path)},
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{line}\nexit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"
    return ran.stdout


@pytest.mark.parametrize("remote", [False, True], ids=["local", "remote"])
def test_ac344_a_proposal_mixed_on_its_own_is_written_part_by_part_and_no_commit_is_refused(world, tmp_path, remote):
    repo = parts_repo(world, tmp_path, remote)
    land = PART_NEXT + (" && git push origin main" if remote else "") + " && tessr setup detect adr"
    first = world.tessr(repo, "setup", "detect", "adr")
    assert first.code == 0, shown(first)
    assert storage(repo)["storage"].get("exclude") == ["README.md"], shown(first)
    assert "file_name" not in storage(repo)["storage"] and "document" not in storage(repo), shown(first)
    assert [line for line in first.out.splitlines() if line.startswith("would also propose ")] == [
        f'would also propose registries.adr.storage.file_name: "{TITLED}", after this part lands',
        f"would also propose registries.adr.document: {DOCUMENT}, after this part lands"], shown(first)
    assert first.out.splitlines()[-1] == f"next: {land}", shown(first)
    second = run_printed(world, repo, tmp_path, first.out)
    assert storage(repo)["storage"].get("file_name") == TITLED and "document" not in storage(repo), second
    assert [line for line in second.splitlines() if line.startswith("would also propose ")] == [
        f"would also propose registries.adr.document: {DOCUMENT}, after this part lands"], second
    assert second.splitlines()[-1] == f"next: {land}", second
    third = run_printed(world, repo, tmp_path, second)
    assert storage(repo)["document"]["labels"][0]["syntax"] == "{label}. ", third
    assert "would also propose " not in third and not third.splitlines()[-1].startswith("next: "), third
    committed = run_bounded(["sh", "-c", PART_NEXT], cwd=repo, env={**world.env, **shim(tmp_path)},
                            capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, f"the last part's commit was refused:\n{committed.stdout}{committed.stderr}"
    fourth = world.tessr(repo, "setup", "detect", "adr")
    assert (fourth.code, fourth.out.splitlines()[0]) == (0, "no change to the configuration"), shown(fourth)


def test_ac344_a_registry_with_no_entry_gets_the_same_proposal_whole(world, tmp_path):
    repo = local_repo_with(world, {"docs/adr/README.md": "# Read me\n"}, registries=REGISTRIES, name="whole")
    for rel, text in {**DRAFTS, "docs/adr/PROP-007-x7.md": "# P7\n\n## 1. Topic 7\n\nText.\n"}.items():
        write_lf(repo / rel, text)
    result = world.tessr(repo, "setup", "detect", "adr")
    assert result.code == 0, shown(result)
    written = storage(repo)
    assert written["storage"].get("file_name") == TITLED and "README.md" in written["storage"]["exclude"], written
    assert "document" in written, written
    assert "would also propose " not in result.out and not result.out.splitlines()[-1].startswith("next: "), \
        shown(result)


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
