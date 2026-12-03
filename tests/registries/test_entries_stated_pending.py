"""AC-30 (ADR-26.2.24.7): a candidate that states a pending Entry's id, by the number in its name or by its first line
`# <id> — <title>`, is that Entry's: `next: tessr relink <id> <path>` alone, no word of an adoption, and the commit
hook's adoption withholds it `(the file states <id>, pending)`. Every other candidate keeps `tessr adopt <path>`
alone, whatever the Registry holds pending."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from support.check import shim
from support.paste import printed_nexts
from support.world import git_shell, local_repo_with, run_bounded, write_lf

DECISIONS = """\
schema = 14

[project]
name = "pending"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n}-{title}.md"
"""
POLICY = "\n[policy]\nadopt_on_commit = true\n"
SHARD = "docs/decisions/shard.md"
CACHE = "docs/decisions/cache.md"
FOR_GOOD = "; adopting it gives it a number for good"
REF = "refs/tessera/alloc/decisions"


def minted_shard(world, name: str = "repo", registries: str = DECISIONS) -> Path:
    """`DEC-1` landed; on a branch, `tessr mint decisions "Shard"` grants `DEC-2`, whose file is renamed before any
    commit to `docs/decisions/shard.md`, its first line still `# DEC-2 — Shard`, and staged."""
    repo = local_repo_with(world, {"docs/decisions/DEC-1-first.md": "# DEC-1 — First\n\nBody.\n"}, registries, name,
                           adopt=("docs/decisions",))
    world.git(repo, "checkout", "-q", "-b", "shard")
    minted = world.tessr(repo, "mint", "decisions", "Shard", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DEC-2", minted.out + minted.err
    (repo / minted.json()["path"]).rename(repo / SHARD)
    world.git(repo, "add", "-A")
    return repo


def unregistered(world, repo: Path) -> dict[str, dict]:
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    return {error["location"]: error for error in judged.json().get("errors", [])
            if error["code"] == "E-ENTRY-UNREGISTERED"}


def counter(world, repo: Path) -> str:
    return world.ledger_file(repo, REF, "counter").strip()


def test_ac30_a_file_whose_first_line_states_a_pending_id_is_told_to_relink_it(world, tmp_path):
    """The relink alone, no word of an adoption; run as printed, then the commit of the file with the Moves file,
    the hook passes, DEC-2 is relinked and the counter is still 2."""
    repo = minted_shard(world)
    found = unregistered(world, repo)
    assert [(location, error["next"]) for location, error in found.items()] == [
        (SHARD, f"tessr relink DEC-2 {SHARD}")], found
    assert "adopt" not in found[SHARD]["message"], found[SHARD]
    assert world.tessr(repo, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    ran = run_bounded([git_shell("sh"), "-c", found[SHARD]["next"]], cwd=repo, env=env, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    world.git(repo, "add", SHARD, ".tessera/moves")
    committed = run_bounded(["git", "commit", "-q", "-m", "the shard"], cwd=repo, env=env, capture_output=True,
                            encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    assert counter(world, repo) == "2"
    resolved = world.tessr(repo, "resolve", "DEC-2", "--json")
    assert (resolved.code, resolved.json()["path"]) == (0, SHARD), resolved.out


def test_ac30_a_name_stating_the_pending_number_is_told_to_relink_never_adopt(world):
    """Renamed to `DEC-2-sharding.md`, its first line removed: the relink, never an adoption `E-ADOPT-NUMBER-TAKEN`
    would refuse."""
    repo = minted_shard(world)
    world.git(repo, "mv", SHARD, "docs/decisions/DEC-2-sharding.md")
    write_lf(repo / "docs/decisions/DEC-2-sharding.md", "Sharding, with no id line.\n")
    world.git(repo, "add", "-A")
    found = unregistered(world, repo)
    assert {location: error["next"] for location, error in found.items()} == {
        "docs/decisions/DEC-2-sharding.md": "tessr relink DEC-2 docs/decisions/DEC-2-sharding.md"}, found


def test_ac30_a_file_stating_no_id_keeps_the_adoption_alone_beside_pending_entries(world):
    """`cache.md`, whose name and first line state no id, keeps `tessr adopt` alone with the words that say it is for
    good, with DEC-2 pending, and with six entries pending alike; no `next:` offers a relink of an Entry it does not
    state."""
    repo = minted_shard(world)
    write_lf(repo / CACHE, "# Cache\n\nReads are cached.\n")
    world.git(repo, "add", CACHE)
    for pending in (1, 6):
        if pending == 6:
            for title in ("Three", "Four", "Five", "Six", "Seven"):
                minted = world.tessr(repo, "mint", "decisions", title, "--json")
                assert minted.code == 0, minted.out + minted.err
                (repo / minted.json()["path"]).unlink()
        found = unregistered(world, repo)
        assert (found[CACHE]["next"], found[CACHE]["message"].endswith(FOR_GOOD)) == (f"tessr adopt {CACHE} --plan", True), \
            (pending, found[CACHE])
        relinks = [error["next"] for location, error in found.items() if location != SHARD and "relink" in error["next"]]
        assert relinks == [], (pending, relinks)


def test_ac30_a_first_line_that_states_no_id_keeps_the_adoption_the_residue_accepted(world):
    repo = minted_shard(world)
    write_lf(repo / SHARD, "# Shard\n\nThe text, its id line rewritten.\n")
    world.git(repo, "add", SHARD)
    found = unregistered(world, repo)
    assert found[SHARD]["next"] == f"tessr adopt {SHARD} --plan" and found[SHARD]["message"].endswith(FOR_GOOD), found


def test_ac30_the_adoption_a_next_names_is_its_plan_and_the_plan_ends_on_its_apply(world, tmp_path):
    """ADR-26.2.24.7: the finding's `next:`, pasted whole, runs the plan and grants nothing; the plan ends on its apply,
    `tessr adopt` and the operands as typed, from the directory it was run in; that line, pasted whole, adopts the file,
    and `tessr check --tree staged` then passes. A plan that adopts nothing prints no apply line."""
    repo = local_repo_with(world, {"docs/decisions/DEC-1-first.md": "# DEC-1 — First\n\nBody.\n"}, DECISIONS, "planned",
                           adopt=("docs/decisions",))
    write_lf(repo / CACHE, "# Cache\n\nReads are cached.\n")
    world.git(repo, "add", CACHE)
    line = unregistered(world, repo)[CACHE]["next"]
    assert line == f"tessr adopt {CACHE} --plan", line
    env = {**world.env, **shim(tmp_path)}
    granted = counter(world, repo)
    planned = run_bounded(["sh", "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert planned.returncode == 0 and counter(world, repo) == granted, planned.stdout + planned.stderr
    apply = planned.stdout.splitlines()[-1]
    assert apply == f"next: tessr adopt {CACHE}", planned.stdout
    typed = run_bounded(["sh", "-c", "tessr adopt decisions/cache.md --plan --json"], cwd=repo / "docs", env=env,
                        capture_output=True, encoding="utf-8")
    assert json.loads(typed.stdout)["apply"] == "tessr adopt decisions/cache.md", "the operands as typed, where typed"
    adopted = run_bounded(["sh", "-c", apply.removeprefix("next: ")], cwd=repo, env=env, capture_output=True,
                          encoding="utf-8")
    assert adopted.returncode == 0 and adopted.stdout.startswith("adopted DEC-2\t"), adopted.stdout + adopted.stderr
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0, staged.out + staged.err
    refused = world.tessr(repo, "adopt", CACHE, "--plan")
    assert refused.code == 1 and "tessr adopt" not in refused.out, f"a plan that refuses names no apply: {refused.out}"
    empty = world.tessr(repo, "adopt", "docs/decisions", "--plan")
    assert (empty.code, empty.out.splitlines()[0], "next:" in empty.out) == (0, "nothing to adopt", False), \
        f"a plan that adopts nothing names no apply: {empty.out}"


def test_ac30_the_hooks_adoption_withholds_the_file_that_states_a_pending_id(world, tmp_path):
    """Under `policy.adopt_on_commit = true`, the commit of `shard.md` and `cache.md`: the hook adopts `cache.md`,
    then withholds `shard.md` `(the file states DEC-2, pending)`; no row is written for it, `--json` lists it
    `{"registry", "path", "pending": ["DEC-2"]}`, and the check then refuses it with the relink."""
    repo = minted_shard(world, "policy", DECISIONS + POLICY)
    write_lf(repo / CACHE, "# Cache\n\nReads are cached.\n")
    world.git(repo, "add", CACHE)
    assert world.tessr(repo, "setup", "hooks").code == 0
    proc = run_bounded(["git", "commit", "-q", "-m", "shard and cache"], cwd=repo, env={**world.env, **shim(tmp_path)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    lines = proc.stdout.splitlines()
    adopted = [line for line in lines if line.startswith("adopted ")]
    assert len(adopted) == 1 and adopted[0].endswith(f"\t{CACHE}"), lines
    assert f"withheld\t{SHARD}\t(the file states DEC-2, pending)" in lines, lines
    assert lines.index(adopted[0]) < lines.index(f"withheld\t{SHARD}\t(the file states DEC-2, pending)"), lines
    assert printed_nexts("\n".join(lines))[:1] == [f"tessr relink DEC-2 {SHARD}"], lines
    rows = world.ledger_file(repo, REF, "entries") or ""
    assert "shard.md" not in [line.split("\t")[2] for line in rows.splitlines()], rows
    from support.mcp import engine_post

    status, direct = engine_post(world, repo, "POST", "/v1/adopt", {"staged_if_policy": True, "plan": False},
                                 door=False)
    assert status == 200 and json.loads(direct).get("withheld") == [
        {"registry": "decisions", "path": SHARD, "pending": ["DEC-2"]}], direct
