"""What reaches the remote between a red button's reading of the default branch and the deletion of a ledger
(ADR-13.2): a configuration that lands before the push, or in Local mode before the ref transaction. A ledger the
default branch declares is never gone once the command has answered."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from support.installed import CONFIGURATION, before_push, configured, decision, edit, installed, land, ok
from support.world import command_shim, path_first, write_lf

ALLOC = "refs/tessera/alloc/adr"
JOBS = """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
"""
CLEAR = ("setup", "clear")
PURGE = ("ledger", "purge", "adr")
MOVED = {CLEAR: "E-CLEAR-MOVED", PURGE: "E-PURGE-MOVED"}
BUTTONS = [pytest.param(CLEAR, id="clear"), pytest.param(PURGE, id="purge")]


def planned(world, repo: Path, button: tuple[str, ...]) -> dict:
    return ok(world, repo, *button, "--plan", "--json").json()


def confirmed(world, repo: Path, button: tuple[str, ...], plan: dict, **options):
    return world.tessr(repo, *button, "--confirm", plan.get("project") or plan["registry"], "--digest", plan["digest"],
                       "--json", **options)


def undeclared(world, button: tuple[str, ...]) -> tuple[Path, Path, Path]:
    """A clone whose landed commit left `adr` undeclared, by a clear's first run or by its table's removal; its remote;
    and a colleague's clone that holds the revert of that commit, not pushed."""
    repo, remote = installed(world)
    configured(repo, JOBS)
    decision(world, repo, "One")
    land(world, repo)
    ok(world, repo, "init")
    if button == CLEAR:
        assert confirmed(world, repo, CLEAR, planned(world, repo, CLEAR)).code == 0
    else:
        text = (repo / CONFIGURATION).read_text("utf-8")
        edit(repo / CONFIGURATION, text[text.index("[registries.adr]"):text.index("[registries.job]")], "")
    land(world, repo, "adr is no longer declared")
    colleague = world.clone(remote, "colleague")
    world.git(colleague, "revert", "--no-edit", "HEAD")
    return repo, remote, colleague


def kept(world, remote: Path, head: str, answer) -> None:
    """`main` declares `adr`, its ledger stands at `head`, and the command did not say it deleted it."""
    assert "[registries.adr]" in world.git(remote, "show", f"HEAD:{CONFIGURATION}")
    assert world.remote_refs(remote).get(ALLOC) == head, f"exit {answer.code}: the default branch declares adr, and its " \
                                                         f"ledger is gone: {world.remote_refs(remote)}"
    assert answer.code != 0, answer.out


@pytest.mark.parametrize("button", BUTTONS)
def test_a_configuration_landed_after_the_last_read_and_before_the_push_keeps_its_ledger(world, button):
    # refs: AC-462, ADR-13.2
    repo, remote, colleague = undeclared(world, button)
    plan, head = planned(world, repo, button), world.remote_refs(remote)[ALLOC]
    ok(world, repo, "system", "engine", "stop")
    answer = confirmed(world, repo, button, plan, env=before_push(
        world, "racing", f'git("-C", {str(colleague)!r}, "push", "-q", "origin", "main")'))
    kept(world, remote, head, answer)
    assert answer.error()["code"] in ("E-CLEAR-MOVED", "E-PURGE-MOVED"), answer.out


@pytest.mark.parametrize("button", BUTTONS)
def test_a_configuration_landed_between_the_plan_and_the_apply_keeps_its_ledger(world, button):
    # refs: AC-draft-ec0212-1, ADR-13.2
    repo, remote, colleague = undeclared(world, button)
    plan, head = planned(world, repo, button), world.remote_refs(remote)[ALLOC]
    world.git(colleague, "push", "-q", "origin", "main")
    before = world.remote_refs(remote, "refs/"), world.remote_refs(repo, "refs/")
    refused = confirmed(world, repo, button, plan)
    kept(world, remote, head, refused)
    assert (world.remote_refs(remote, "refs/"), world.remote_refs(repo, "refs/")) == before, "a ref moved"
    code = "E-CLEAR-MOVED" if button == CLEAR else "E-PURGE-DECLARED"  # the purge says what the landing did
    assert refused.code == 1 and refused.error()["code"] == code, refused.out


@pytest.mark.parametrize("button", BUTTONS)
def test_an_unrelated_landing_between_the_plan_and_the_apply_deletes_nothing(world, button):
    # refs: AC-draft-ec0212-1, ADR-13.2
    # What the person confirmed read another commit: the plan is made again, and that one lands.
    repo, remote, colleague = undeclared(world, button)
    plan = planned(world, repo, button)
    world.git(colleague, "reset", "-q", "--hard", "origin/main")
    write_lf(colleague / "README.md", "# The project, described\n")
    world.git(colleague, "commit", "-q", "--no-verify", "-am", "Describe the project")
    world.git(colleague, "push", "-q", "origin", "main")
    before = world.remote_refs(remote, "refs/"), world.remote_refs(repo, "refs/")
    refused = confirmed(world, repo, button, plan)
    after = world.remote_refs(remote, "refs/"), world.remote_refs(repo, "refs/")
    assert after == before, f"exit {refused.code}: a ref moved\n{refused.out}"
    assert refused.code == 1 and refused.error()["code"] == MOVED[button], refused.out
    assert refused.error()["next"].endswith(f"tessr {' '.join(button)} --plan"), refused.out
    again = confirmed(world, repo, button, planned(world, repo, button))
    assert again.code == 0 and ALLOC not in world.remote_refs(remote), again.out


@pytest.mark.parametrize("button", BUTTONS)
def test_a_configuration_committed_before_a_local_mode_transaction_keeps_its_ledger(world, button):
    # refs: AC-draft-ec0212-1, AC-462, AC-130, ADR-13.2
    # Local mode deletes in one `git update-ref --stdin` transaction, which can verify the default branch exactly.
    repo = world.repo("local")
    world.git(repo, "checkout", "-q", "-B", "main")
    write_lf(repo / "README.md", "# The project\n")
    (repo / ".tessera").mkdir()
    adr = JOBS.replace("registries.job", "registries.adr").replace('"JOB"', '"DEC"').replace("docs/job", "docs/adr")
    write_lf(repo / CONFIGURATION, 'schema = 15\n\n[project]\nname = "local"\ndefault_branch = "main"\n'
             + adr + JOBS + '\n[allocator]\nremote = ""\n')
    world.commit_all(repo, "Declare")
    ok(world, repo, "setup", "converge")
    ok(world, repo, "mint", "adr", "One")
    world.commit_all(repo, "One")
    if button == CLEAR:
        assert confirmed(world, repo, CLEAR, planned(world, repo, CLEAR)).code == 0
    else:
        edit(repo / CONFIGURATION, adr, "")
    world.commit_all(repo, "adr is no longer declared")
    plan, before = planned(world, repo, button), world.remote_refs(repo)
    assert ALLOC in before, before
    ok(world, repo, "system", "engine", "stop")
    real = str(Path(subprocess.run(["git", "--exec-path"], capture_output=True, encoding="utf-8",
                                   check=True).stdout.strip()) / "git")
    done = world.root / "reverted"
    shim = command_shim(world.root / "racing", "git", f"""import os, subprocess, sys
argv = sys.argv[1:]
data = sys.stdin.buffer.read() if "update-ref" in argv and "--stdin" in argv else None
if data is not None and b"delete {ALLOC}" in data and not os.path.exists({str(done)!r}):
    open({str(done)!r}, "w").close()
    subprocess.run([{real!r}, "-C", {str(repo)!r}, "revert", "--no-edit", "HEAD"], check=True, capture_output=True)
sys.exit(subprocess.run([{real!r}, *argv], input=data).returncode if data is not None
         else subprocess.run([{real!r}, *argv]).returncode)
""")
    answer = confirmed(world, repo, button, plan, env={"PATH": path_first(shim.parent, world.env["PATH"])})
    assert done.exists(), answer.out
    assert "[registries.adr]" in world.git(repo, "show", f"main:{CONFIGURATION}")
    assert world.remote_refs(repo) == before, f"main declares adr again: exit {answer.code}\n{answer.out}"
    assert answer.code == 1 and answer.error()["code"] == MOVED[button], answer.out


def test_the_purges_plan_reads_the_default_branch_on_the_remote(world):
    # refs: AC-130, ADR-13.2
    # The plan itself refuses a registry declared again, before any push could: the clone has not fetched.
    repo, remote, colleague = undeclared(world, PURGE)
    world.git(colleague, "push", "-q", "origin", "main")
    refused = world.tessr(repo, *PURGE, "--plan", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-PURGE-DECLARED", refused.out


def test_a_clear_records_the_numbers_of_a_ledger_deleted_by_hand(world):
    # refs: AC-461, ADR-13.2
    # The ledger ref is gone from the remote, and this clone's high-water mark is the last record of its numbers.
    repo, remote, _ = undeclared(world, CLEAR)
    world.git(remote, "update-ref", "-d", ALLOC)
    assert confirmed(world, repo, CLEAR, planned(world, repo, CLEAR)).code == 0
    lines = world.git(remote, "show", "refs/tessera/cleared:counters").splitlines()
    assert ["DEC", "1"] in [line.split("\t")[:2] for line in lines], lines
