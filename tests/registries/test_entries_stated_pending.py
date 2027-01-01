"""AC-30 (ADR-26.2.24.7): a candidate that states a pending Entry's id, by the number in its name or by its first line
`# <id> — <title>`, is that Entry's: `next: tessr relink <id> <path>` alone, no word of an adoption, and the commit
hook's adoption withholds it `(the file states <id>, pending)`. Every other candidate keeps the question of a file with no
number, whatever the Registry holds pending."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from support.asked import question
from support.check import shim
from support.paste import printed_nexts
from support.view import ok
from support.world import git_shell, local_repo_with, run_bounded, write_lf

DECISIONS = """\
schema = 15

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


def asks(path: str) -> str:
    return question("decisions", path, path.rsplit("/", 1)[1])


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


def choice(path: str, title: str | None = "Shard") -> str:
    named = f', "{title}"' if title else ""
    return (f"if it is DEC-2{named}: tessr relink DEC-2 {path}; if it is a new document: take DEC-2 out of its name and its "
            "first line, adopt it with this, then change each citation of DEC-2 that means it: "
            "tessr adopt <its path> --plan")


@pytest.mark.parametrize("text", ["Sharding, with no id line.\n", "# DEC-2 — Partition\n\nBody.\n"],
                         ids=["no-first-line", "another-title"])
def test_a_name_stating_the_pending_number_under_no_title_or_another_is_a_choice(world, text):
    # refs: AC-30
    repo, path = minted_shard(world), "docs/decisions/DEC-2-sharding.md"
    world.git(repo, "mv", SHARD, path)
    write_lf(repo / path, text)
    world.git(repo, "add", "-A")
    found = unregistered(world, repo)
    assert {location: error["next"] for location, error in found.items()} == {path: choice(path)}, found


def second_clone(world, adopted: str = "") -> Path:
    """A clone that fetched DEC-2, which another clone minted as `Shard`, or adopted from a file that states no number
    and holds the text `adopted`, and never landed."""
    remote = world.seeded_remote(DECISIONS, {"docs/decisions/DEC-1-first.md": "# DEC-1 — First\n\nBody.\n"})
    first = world.clone(remote, "first")
    ok(world.tessr(first, "setup", "converge"), "converge")
    if adopted:
        write_lf(first / SHARD, adopted)
        given = ok(world.tessr(first, "adopt", SHARD), "adopt").out
        assert f"adopted DEC-2\t{SHARD}" in given, given
    else:
        assert ok(world.tessr(first, "mint", "decisions", "Shard", "--json"), "mint").json()["id"] == "DEC-2"
    second = world.clone(remote, "second")
    ok(world.tessr(second, "system", "fetch"), "fetch")
    world.git(second, "switch", "-qc", "work")
    return second


@pytest.mark.parametrize("title", ["Cache", "Shard"])
def test_a_pending_number_written_by_hand_in_another_clone_is_a_choice_and_its_second_action_gives_a_new_one(world, title):
    # refs: AC-30
    second, path = second_clone(world), "docs/decisions/DEC-2-cache.md"
    write_lf(second / path, f"# DEC-2 — {title}\n\nWritten by hand.\n")
    world.git(second, "add", "-A")
    found = unregistered(world, second)
    assert {location: error["next"] for location, error in found.items()} == {path: choice(path)}, found
    (second / path).unlink()
    write_lf(second / CACHE, f"# {title}\n\nWritten by hand.\n")
    world.git(second, "add", "-A")
    assert f"adopted DEC-3\t{CACHE}" in ok(world.tessr(second, "adopt", CACHE), "the second action").out
    assert unregistered(world, second) == {}


@pytest.mark.parametrize("text, title", [("# Shard\n\nBody.\n", "Shard"), ("Body, under no title.\n", None)],
                         ids=["with a title", "with none"])
def test_the_choice_names_the_title_that_a_pending_adoption_recorded(world, text, title):
    # refs: AC-30
    second, path = second_clone(world, adopted=text), "docs/decisions/DEC-2-cache.md"
    write_lf(second / path, "# DEC-2 — Cache\n\nWritten by hand.\n")
    world.git(second, "add", "-A")
    found = unregistered(world, second)
    assert {location: error["next"] for location, error in found.items()} == {path: choice(path, title)}, found


def test_ac30_a_file_stating_no_id_keeps_the_question_beside_pending_entries(world):
    """`cache.md`, whose name and first line state no id, keeps the question, its message saying that an
    adoption is for good, with DEC-2 pending, and with six entries pending alike; no `next:` offers a relink of an Entry it does not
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
        assert (found[CACHE]["next"], found[CACHE]["message"].endswith(FOR_GOOD)) == (asks(CACHE), True), \
            (pending, found[CACHE])
        relinks = [error["next"] for location, error in found.items() if location != SHARD and "relink" in error["next"]]
        assert relinks == [], (pending, relinks)


def test_ac30_a_first_line_that_states_no_id_keeps_the_question_the_residue_accepted(world):
    repo = minted_shard(world)
    write_lf(repo / SHARD, "# Shard\n\nThe text, its id line rewritten.\n")
    world.git(repo, "add", SHARD)
    found = unregistered(world, repo)
    assert found[SHARD]["next"] == asks(SHARD) and found[SHARD]["message"].endswith(FOR_GOOD), found


def test_ac30_the_adoption_a_next_names_is_its_plan_and_the_plan_ends_on_its_apply(world, tmp_path):
    """ADR-26.2.24.7: the first route of the finding's `next:`, pasted whole, runs the plan and grants nothing; the plan ends on its apply,
    `tessr adopt` and the operands from the top, whatever folder it was run in (ADR-26.2.24.2); that line, pasted whole, adopts the file,
    and `tessr check --tree staged` then passes. A plan that adopts nothing prints no apply line."""
    repo = local_repo_with(world, {"docs/decisions/DEC-1-first.md": "# DEC-1 — First\n\nBody.\n"}, DECISIONS, "planned",
                           adopt=("docs/decisions",))
    write_lf(repo / CACHE, "# Cache\n\nReads are cached.\n")
    world.git(repo, "add", CACHE)
    line = unregistered(world, repo)[CACHE]["next"]
    assert line == asks(CACHE), line
    line = line.split("; ")[0].removeprefix("if it is a record of decisions: ")
    assert line == f"tessr adopt {CACHE} --plan"
    env = {**world.env, **shim(tmp_path)}
    granted = counter(world, repo)
    planned = run_bounded(["sh", "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert planned.returncode == 0 and counter(world, repo) == granted, planned.stdout + planned.stderr
    apply = planned.stdout.splitlines()[-1]
    assert apply == f"next: tessr adopt {CACHE}", planned.stdout
    typed = run_bounded(["sh", "-c", "tessr adopt decisions/cache.md --plan --json"], cwd=repo / "docs", env=env,
                        capture_output=True, encoding="utf-8")
    assert json.loads(typed.stdout)["apply"] == f"tessr adopt {CACHE}", "the operands from the top"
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
