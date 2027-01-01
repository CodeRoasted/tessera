"""`tessr setup detect` writes its whole proposal in one run, beside whatever change is in flight (ADR-26.2.21): one diff, one
commit, and a second run that proposes nothing."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.check import shim
from support.world import local_repo_with, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.foundation.wire import REGISTRIES_FILE

REGISTRIES = f"""schema = {SCHEMA_VERSION}

[project]
name = "whole"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
ENTRIES = {f"docs/adr/PROP-{n}.md": f"# P{n}\n\n## 1. Topic {n}\n\nText.\n" for n in (1, 2)}
LATER = {f"docs/adr/PROP-00{n}-x{n}.md": f"# P{n}\n\n## 1. Topic {n}\n\nText.\n" for n in (4, 5, 6)}
"""Three drafts that a padded and titled template numbers: with `README.md`, they give detect three changes to propose."""


FORM_NEXT = ("next: in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr "
             "fix renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix")


def unlabelled(files: dict[str, str]) -> dict[str, str]:
    """`files` with no numbered heading, from which detect proposes no Document form."""
    return {path: text.replace("## 1. ", "## ") for path, text in files.items()}


def nexts(out: str) -> list[str]:
    return [line.strip() for line in out.splitlines() if line.strip().startswith("next: ")]


def committed(world, repo: Path, tmp_path: Path, line: str):
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def started(world, tmp_path: Path, remote: bool, entries: dict[str, str] = ENTRIES, later: dict[str, str] = LATER) -> Path:
    files = {**entries, "docs/adr/README.md": "# Read me\n"}
    if remote:
        repo = world.clone(world.seeded_remote(REGISTRIES, files), "whole")
        assert world.tessr(repo, "setup", "converge").code == 0
    else:
        repo = local_repo_with(world, files, registries=REGISTRIES, name="whole")
    assert world.tessr(repo, "setup", "hooks", env=shim(tmp_path)).code == 0
    for path, text in later.items():
        write_lf(repo / path, text)
    return repo


def proposed(repo: Path) -> tuple[str | None, str | None, list[str] | None, str]:
    """What detect writes of `adr`: the file name, the first label's syntax and the exclusion; and the path beside them."""
    table = tomllib.loads((repo / REGISTRIES_FILE).read_text("utf-8"))["registries"]["adr"]
    labels = table.get("document", {}).get("labels", [{}])
    return table["storage"].get("file_name"), labels[0].get("syntax"), table["storage"].get("exclude"), table["storage"]["path"]


WHOLE = ("{PREFIX}-{n:03}-{title}.md", "{label}. ", ["README.md"])


REMOTE = pytest.mark.parametrize("remote", (False, True), ids=("local", "remote"))


@REMOTE
@pytest.mark.parametrize("entries", (ENTRIES, {}), ids=("two-entries", "no-entry"))
def test_one_run_writes_the_whole_proposal_and_its_commit_passes_the_hook(world, tmp_path, remote, entries):
    # refs: AC-344, AC-280, ADR-26.2.21
    repo = started(world, tmp_path, remote, entries)
    before = (repo / REGISTRIES_FILE).read_bytes()
    plan = world.tessr(repo, "setup", "detect", "adr", "--plan")
    assert (plan.code, (repo / REGISTRIES_FILE).read_bytes()) == (0, before), plan.out + plan.err
    done = world.tessr(repo, "setup", "detect", "adr")
    assert done.code == 0 and "would also propose" not in done.out, done.out + done.err
    assert proposed(repo) == (*WHOLE, "docs/adr")
    assert done.out.count(f"--- a/{REGISTRIES_FILE}") == 1, done.out
    assert nexts(done.out) == [FORM_NEXT] and "git commit" not in done.out, done.out
    fixed = world.tessr(repo, "fix")
    assert fixed.code == 0, fixed.out + fixed.err
    ran = committed(world, repo, tmp_path, "git add -u && git commit -m 'The whole proposal'")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert REGISTRIES_FILE not in world.git(repo, "status", "--porcelain")
    again = world.tessr(repo, "setup", "detect", "adr")
    assert (again.code, again.out.splitlines()[0]) == (0, "no change to the configuration"), again.out + again.err


@REMOTE
def test_a_proposal_that_keeps_the_form_ends_on_the_line_that_commits_the_configuration(world, tmp_path, remote):
    # refs: AC-344, ADR-26.2.21
    repo = started(world, tmp_path, remote, unlabelled(ENTRIES), unlabelled(LATER))
    done = world.tessr(repo, "setup", "detect", "adr")
    assert (done.code, proposed(repo)) == (0, (WHOLE[0], None, WHOLE[2], "docs/adr")), done.out + done.err
    [line] = nexts(done.out)
    ran = committed(world, repo, tmp_path, line.removeprefix("next: "))
    assert ran.returncode == 0, f"{line}\n{ran.stdout}{ran.stderr}"
    assert REGISTRIES_FILE not in world.git(repo, "status", "--porcelain")
    again = world.tessr(repo, "setup", "detect", "adr")
    assert (again.code, again.out.splitlines()[0]) == (0, "no change to the configuration"), again.out + again.err


def test_the_proposal_is_written_beside_a_relocation_in_flight(world, tmp_path):
    # refs: AC-344, ADR-26.2.21
    repo = started(world, tmp_path, False)
    world.git(repo, "mv", "docs/adr", "docs/decisions")
    write_lf(repo / REGISTRIES_FILE, (repo / REGISTRIES_FILE).read_text("utf-8").replace('"docs/adr"', '"docs/decisions"'))
    done = world.tessr(repo, "setup", "detect", "adr")
    assert (done.code, proposed(repo)) == (0, (*WHOLE, "docs/decisions")), done.out + done.err


def test_a_declaration_is_written_beside_a_relocation_in_flight(world, tmp_path):
    # refs: AC-344, ADR-26.2.21
    repo = started(world, tmp_path, False)
    world.git(repo, "mv", "docs/adr", "docs/decisions")
    write_lf(repo / REGISTRIES_FILE, (repo / REGISTRIES_FILE).read_text("utf-8").replace('"docs/adr"', '"docs/decisions"'))
    for path in ("docs/specs/wire.md", "docs/specs/README.md"):
        (repo / path).parent.mkdir(exist_ok=True)
        write_lf(repo / path, "# A page\n")
    done = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPC")
    declared = tomllib.loads((repo / REGISTRIES_FILE).read_text("utf-8"))["registries"]
    assert (done.code, proposed(repo)[3]) == (0, "docs/decisions"), done.out + done.err
    assert (declared["specs"]["storage"]["path"], declared["specs"]["storage"]["exclude"]) == ("docs/specs", ["README.md"])
