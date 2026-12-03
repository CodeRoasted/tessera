"""AC-166: the age notice of `tessr status` (UG-13.4, RUL-113), and AC-2's amended clause: the notice is the one
advisory output, it carries no code, changes no exit code and appears in no other command's output.

The fixture's ledger records each grant day as a committer day of the fixture's own history (`dated`), and the default branch's commit C is dated 2026-10-28 (UTC)."""

from __future__ import annotations

import time
from pathlib import Path

from support.world import TESSR_SHIM, command_shim, path_first, run_bounded, write_lf
from tessr.engine.service import Service

REGISTRIES = """\
schema = 14

[project]
name = "aged"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"
{max_age}

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"
[registries.chores.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "GRT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

ROW_1 = "## CHORE-1 — Sweep the floor\n\nSweep it.\n\n"
ROW_2 = "## CHORE-2 — Dust the shelves\n\nDust them.\n\n"
ROW_3 = "## CHORE-3 — Wash the car\n\nWash it.\n\n"
NEXT = "  next: close it (remove its entry), or move what it holds to a durable registry"
LEDGER_IDENTITY = {"GIT_AUTHOR_NAME": "Tessera", "GIT_AUTHOR_EMAIL": "tessera@invalid", "GIT_AUTHOR_DATE": "@0 +0000",
                   "GIT_COMMITTER_NAME": "Tessera", "GIT_COMMITTER_EMAIL": "tessera@invalid",
                   "GIT_COMMITTER_DATE": "@0 +0000"}


def commit_at(world, repo: Path, when: str, message: str) -> str:
    world.git(repo, "add", "-A")
    env = {**world.env, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    proc = run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, f"git commit in {repo}: {proc.stderr}"
    return world.git(repo, "rev-parse", "HEAD")


def chores(repo: Path, *rows: str) -> None:
    write_lf(repo / "docs/chores.md", "# Chores\n\n" + "".join(rows))


def dated(world, repo: Path, ref: str, granted: str) -> None:
    """Advance `ref` to its head's tree with `granted` as the `granted` file, under the ledger's identity and date: the
    rows dated as the fixture states, whatever day the clone's clock gave them."""
    head = world.git(repo, "rev-parse", ref)
    env = {**world.env, **LEDGER_IDENTITY}

    def plumbing(argv: list[str], stdin: str) -> str:
        proc = run_bounded(["git", *argv], cwd=repo, env=env, input=stdin.encode("utf-8"), capture_output=True)
        assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
        return proc.stdout.decode("utf-8").strip()

    blob = plumbing(["hash-object", "-w", "--stdin"], granted)
    kept = [line for line in world.git(repo, "ls-tree", ref).splitlines() if not line.endswith("\tgranted")]
    tree = plumbing(["mktree"], "\n".join([*kept, f"100644 blob {blob}\tgranted"]) + "\n")
    commit = plumbing(["commit-tree", tree, "-p", head, "-m", "the fixture's grant dates"], "")
    world.git(repo, "update-ref", ref, commit, head)


def aged_repo(world, max_age: str = "max_age = 30\n", name: str = "repo") -> tuple[Path, str]:
    """CHORE-3 lands on 2026-09-01, CHORE-1 on 2026-09-27 and CHORE-2 on 2026-09-28, each its earliest first-parent
    commit, and the Ledger records those days (`dated`); CHORE-3 is removed and C, dated 2026-10-28 at 23:30 UTC+1 (22:30 UTC), is the default branch."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES.format(max_age=max_age), remote="")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/GRT-1.md", "# GRT-1 — A note\n")
    chores(repo, ROW_3)
    commit_at(world, repo, "2026-09-01T09:00:00+0000", "CHORE-3")
    assert world.tessr(repo, "setup", "converge").code == 0
    chores(repo, ROW_1, ROW_3)
    commit_at(world, repo, "2026-09-27T09:00:00+0000", "CHORE-1")
    chores(repo, ROW_1, ROW_2, ROW_3)
    commit_at(world, repo, "2026-09-28T09:00:00+0000", "CHORE-2")
    adopted = world.tessr(repo, "adopt", "docs/chores.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    chores(repo, ROW_1, ROW_2)
    commit = commit_at(world, repo, "2026-10-28T23:30:00+0100", "CHORE-3 done")
    dated(world, repo, "refs/tessera/alloc/chores", "1\t2026-09-27\n2\t2026-09-28\n3\t2026-09-01\n")
    return repo, commit


EXPECTED_LINE = ('notice[age]: CHORE-1 "Sweep the floor": granted 2026-09-27, 31 days before the default branch '
                 "(2026-10-28); limit 30 days")
"""The age notice's head (UG-13.4): C's hex is the configuration line's, never the head's (AC-265)."""


def test_ac166_status_prints_one_age_notice(world):
    repo, commit = aged_repo(world)
    status = world.tessr(repo, "status")
    assert status.code == 0, status.out + status.err
    lines = status.out.splitlines()
    notices = [line for line in lines if "notice" in line]
    assert notices == [EXPECTED_LINE], f"notices {notices}\nfull output:\n{status.out}"
    assert lines[1] == f"configuration: default branch at {commit[:12]}", status.out
    at = lines.index(EXPECTED_LINE)
    assert lines[at + 1] == NEXT, lines[at:]
    last_registry = max(index for index, line in enumerate(lines) if line.startswith(("  chores ", "  notes ")))
    assert at > last_registry, f"the notice follows the registry lines:\n{status.out}"
    assert status.err == "", status.err
    payload = world.tessr(repo, "status", "--json")
    assert payload.code == 0
    assert payload.json()["notices"] == [{
        "kind": "age", "address": "CHORE-1", "title": "Sweep the floor", "granted": "2026-09-27", "commit": commit,
        "commit_date": "2026-10-28", "age_days": 31, "max_age": 30}], payload.json()["notices"]


def test_ac166_the_notice_is_a_function_of_the_commit_and_the_ledger_never_of_the_clock(world, monkeypatch):
    repo, commit = aged_repo(world)
    expected = world.tessr(repo, "status", "--json").json()
    world.tessr(repo, "system", "engine", "stop")
    for zone in ("Pacific/Kiritimati", "Etc/GMT+12"):
        zoned = world.tessr(repo, "status", "--json", env={"TZ": zone})
        assert zoned.json() == expected, f"TZ={zone}: {zoned.out}"
        world.tessr(repo, "system", "engine", "stop")
    ahead = time.time() + 366 * 86400
    monkeypatch.setattr(time, "time", lambda: ahead)
    monkeypatch.setattr(time, "time_ns", lambda: int(ahead) * 1_000_000_000)
    service = Service(repo)
    service.begin_operation()
    assert service.status()["notices"] == expected["notices"], "the clock a year ahead changes the notices"


def test_ac166_no_other_command_prints_it_and_no_exit_code_changes(world):
    repo, _ = aged_repo(world)
    for argv in (("check",), ("check", "--tree", "default"), ("check", "--tree", "HEAD"), ("setup", "validate"),
                 ("setup", "validate", "--worktree"), ("setup", "converge"), ("sync",), ("status", "chores")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        assert "notice[age]" not in result.out + result.err, f"tessr {' '.join(argv)} printed it:\n{result.out}"
    assert world.tessr(repo, "setup", "hooks").code == 0
    write_lf(repo / "docs/notes/GRT-1.md", "# GRT-1 — A note\n\nEdited.\n")
    world.git(repo, "add", "docs/notes/GRT-1.md")
    command_shim(world.root / "shim", "tessr", TESSR_SHIM)
    proc = run_bounded(["git", "commit", "-q", "-m", "an edit under the hook"], cwd=repo,
                       env={**world.env, "PATH": path_first(world.root / "shim", world.env["PATH"])},
                       capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "notice" not in proc.stdout + proc.stderr, proc.stdout + proc.stderr


def test_ac166_thirty_days_and_a_removed_entry_give_none_nor_a_registry_without_max_age(world):
    repo, _ = aged_repo(world, max_age="max_age = 31\n")
    assert world.tessr(repo, "status", "--json").json()["notices"] == [], "31 days is not more than 31"
    plain, _ = aged_repo(world, max_age="", name="plain")
    result = world.tessr(plain, "status", "--json")
    assert (result.code, result.json()["notices"]) == (0, []), result.out
    assert "notice" not in world.tessr(plain, "status").out


def test_ac166_max_age_on_a_durable_registry_is_refused(world):
    repo, _ = aged_repo(world)
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    write_lf(repo / ".tessera/registries.toml", text.replace('prefix = "GRT"\n', 'prefix = "GRT"\nmax_age = 30\n'))
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert refused.code == 1, refused.out
    errors = refused.error()
    assert [(error["code"], error["location"]) for error in (errors if isinstance(errors, list) else [errors])] == [
        ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.notes.max_age")], errors
