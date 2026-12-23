"""Grant days and ages are counted on committer dates (ADR-1.2), the day a commit was written into this history: a
rebased commit keeps an author date that is older."""

from __future__ import annotations

from support.landed import HEAD
from support.world import run_bounded, write_lf

CHORES = """
[registries.chore]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"
max_age = 30

[registries.chore.storage]
kind = "file"
path = "chores.md"

[registries.chore.rows]
on = "heading"
level = 2
"""
AUTHORED = "2025-01-01T09:00:00+0000"


def commit_on(world, repo, day: str) -> None:
    world.git(repo, "add", "-A")
    env = {**world.env, "GIT_AUTHOR_DATE": AUTHORED, "GIT_COMMITTER_DATE": f"{day}T09:00:00+0000"}
    done = run_bounded(["git", "commit", "-q", "-m", day], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr


def test_a_grant_day_and_an_age_are_read_from_the_committer_date(world):
    # refs: ADR-1.2, AC-166
    repo = world.repo("aged")
    world.write_config(repo, HEAD + CHORES, remote="")
    write_lf(repo / "chores.md", "# Chores\n\n## CHORE-1 — Sweep\n\nSweep.\n")
    commit_on(world, repo, "2026-09-01")
    assert world.tessr(repo, "setup", "converge").code == 0
    write_lf(repo / "other.txt", "later\n")
    commit_on(world, repo, "2026-10-28")
    notices = world.tessr(repo, "status", "--json").json()["notices"]
    read = [(notice["granted"], notice["commit_date"], notice["age_days"]) for notice in notices]
    assert read == [("2026-09-01", "2026-10-28", 57)], notices
