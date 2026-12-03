"""AC-173: the links notice of `tessr status` (UGD-7.1). A registry declaring `check_links = false` is named
in one notice, with the count of the links C5 would refuse in its files at the default branch's commit; the notice
changes no exit code and appears in no other command's output."""

from __future__ import annotations

from pathlib import Path

from support.world import local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "unjudged"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"
max_age = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
DEAD = "# DEC-1 — One\n\n[a](missing.md) [b](DEC-2.md#nothing) [c](DEC-2.md)\n"
FIXED = "# DEC-1 — One\n\n[a](DEC-2.md) [b](DEC-2.md#dec-2--two) [c](DEC-2.md)\n"
FILES = {"docs/adr/DEC-1.md": DEAD, "docs/adr/DEC-2.md": "# DEC-2 — Two\n",
         "docs/notes/NOTE-1.md": "# NOTE-1 — One\n\n[x](../adr/DEC-2.md)\n",
         "docs/chores.md": "# Chores\n\n## CHORE-1 — Sweep\n\nSweep.\n"}
FIX_NEXT = "  next: list them: tessr status --json; fix each, then remove check_links = false from [registries.adr]"
LANDS_NEXT = "  next: remove check_links = false from [registries.adr]: every link it holds lands"
FUTURE = "2030-01-01T12:00:00+0000"


def commit_later(world, repo: Path, message: str) -> str:
    """Commit every change and a note of `message`, with a committer date years after any grant day, so `chores`'
    entry is past `max_age`."""
    write_lf(repo / "later.txt", message + "\n")
    world.git(repo, "add", "-A")
    env = {**world.env, "GIT_AUTHOR_DATE": FUTURE, "GIT_COMMITTER_DATE": FUTURE}
    proc = run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, f"git commit in {repo}: {proc.stderr}"
    return world.git(repo, "rev-parse", "HEAD")


def notices(world, repo: Path) -> tuple[list[str], list[dict]]:
    """The notice lines of `tessr status` and its `--json` links notices; both exit 0."""
    human = world.tessr(repo, "status")
    payload = world.tessr(repo, "status", "--json")
    assert (human.code, payload.code, human.err) == (0, 0, ""), (human.err, payload.out)
    lines = [line for line in human.out.splitlines() if line.startswith(("notice[", "  next:"))]
    return lines, [notice for notice in payload.json()["notices"] if notice["kind"] == "links"]


def test_ac173_the_links_notice_counts_what_c5_would_refuse_at_the_default_branch(world):
    repo = local_repo_with(world, FILES, REGISTRIES, name="links-notice")
    commit = commit_later(world, repo, "a later default branch")
    lines, links = notices(world, repo)
    assert [line for line in lines if line.startswith("notice[")][0].startswith("notice[age]: CHORE-1 "), \
        f"an age notice of the same run precedes the links notice: {lines}"
    assert lines[2:] == ["notice[links]: adr: 2 unjudged links would be refused", FIX_NEXT], lines
    found = [(item["code"], item["location"], item["found"]) for item in links[0]["findings"]]
    assert ({key: links[0][key] for key in ("kind", "registry", "path", "commit", "refused")}, found) == (
        {"kind": "links", "registry": "adr", "path": "docs/adr", "commit": commit, "refused": 2},
        [("E-LINK-TARGET", "docs/adr/DEC-1.md:3:1", "docs/adr/missing.md"),
         ("E-LINK-ANCHOR", "docs/adr/DEC-1.md:3:17", "#nothing")]), links
    for argv in (("check",), ("check", "--tree", "default"), ("setup", "validate",)):
        result = world.tessr(repo, *argv)
        assert result.code == 0 and "notice" not in result.out + result.err, (argv, result.out, result.err)

    write_lf(repo / "docs/adr/DEC-1.md", FIXED)
    assert notices(world, repo)[0][2:] == lines[2:], "a link fixed only in the working tree changes nothing"
    fixed = commit_later(world, repo, "fix the links")
    lines, links = notices(world, repo)
    assert lines[2:] == ["notice[links]: adr: no unjudged link would be refused", LANDS_NEXT], lines
    assert (links[0]["refused"], links[0]["findings"], links[0]["commit"]) == (0, [], fixed), links


def test_ac173_no_notice_without_the_key(world):
    registries = REGISTRIES.replace("check_links = false\n", "")
    repo = local_repo_with(world, {**FILES, "docs/adr/DEC-1.md": FIXED}, registries, name="no-links-notice")
    assert notices(world, repo)[1] == []


def test_ac171_the_links_notice_leaves_out_a_link_links_untracked_leaves_unjudged(world):
    """A third link of `DEC-1`, to the untracked `site/x.html`, counts as a link C5 would refuse until `links.untracked`
    lists `site/**`; then the notice counts the other two alone, as `check` would judge them."""
    built = {**FILES, "docs/adr/DEC-1.md": DEAD.rstrip("\n") + " [s](../../site/x.html)\n"}
    unlisted = local_repo_with(world, built, REGISTRIES, name="unlisted")
    counted = notices(world, unlisted)[1][0]
    assert (counted["refused"], counted["findings"][-1]["found"]) == (3, "site/x.html"), counted
    listed = local_repo_with(world, built, REGISTRIES + '\n[links]\nuntracked = ["site/**"]\n', name="listed")
    left = notices(world, listed)[1][0]
    assert (left["refused"], [item["found"] for item in left["findings"]]) == (
        2, ["docs/adr/missing.md", "#nothing"]), left
