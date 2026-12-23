"""A draft waits for a schema bump, and says so (AC-draft-3b2d9d-1, AC-draft-3b2d9d-2, ADR-8.2): `tessr draft stop`, the
one writer of a branch that `policy.draft = "all"` makes draft, is refused as every command that reads the Default
branch, and never answers that nothing is drafted. The repository is the one 0.1.0.dev6 left, two Entries it drafted on
the branch `work` (`drafts-<mode>.fi` of `tests/fixtures/schema_upgrade`)."""

from __future__ import annotations

import json

import pytest

from support.upgrade import (CONFIG, MODES, NEWER, RECORDED, RELEASED, SCHEMA_AT, TOOL, UPGRADE_TO, WAITS, Repository,
                             at_schema, recorded)

BOTH = pytest.mark.parametrize("mode", MODES)
STOP = pytest.mark.parametrize("command", [("draft", "stop", "--plan"), ("draft", "stop")], ids=["plan", "stop"])
SAID = json.loads((RECORDED / "drafts.json").read_text("utf-8"))
"""The Provisional ids the release gave, and what its `tessr draft stop --plan` printed on `work`, by mode."""
MOVES = ".tessera/moves"


def drafts(world, mode: str) -> Repository:
    """The release's repository, its branch `work` checked out."""
    repo = recorded(world, "drafts", mode)
    repo.git("switch", "-q", "work")
    assert not (repo.path / MOVES).exists(), "the policy alone makes the branch draft"
    assert all((repo.path / f"docs/spec/{draft}.md").is_file() for draft in SAID[mode]["ids"])
    return repo


def state(repo: Repository) -> tuple:
    return repo.ledgers(), repo.git("for-each-ref"), repo.git("status", "--porcelain"), repo.git("rev-parse", "HEAD")


def refused(repo: Repository, command: tuple[str, ...], found: int, action: str) -> None:
    """`command` gives the one refusal at the Default branch, whose schema is `found`, in the text and in `--json`, and
    changes nothing."""
    before = state(repo)
    text, answer = repo.tessr(*command), repo.tessr(*command, "--json")
    printed = text.out + text.err
    assert "holds no line" not in printed, printed
    assert (text.code, answer.code) == (1, 1), printed + answer.out
    error = answer.json()["error"]
    errors = error if isinstance(error, list) else [error]
    assert [(e["code"], e["location"], e["found"], e["next"]) for e in errors] == [
        ("E-CONFIG-SCHEMA", f"{repo.default}:{SCHEMA_AT}", str(found), action)], answer.out
    assert [line for line in printed.splitlines() if line.startswith("  next: ")] == [f"  next: {action}"], printed
    assert state(repo) == before


def grants(plan: str) -> list[str]:
    return [line for line in plan.splitlines() if line.startswith("would grant ")]


@BOTH
@STOP
@pytest.mark.parametrize("bump", ["worktree", "branch", "none"])
def test_the_validation_of_a_draft_is_refused_with_the_bumps_landing(world, mode, command, bump):
    # refs: AC-draft-3b2d9d-1, RUL-208.4
    repo = drafts(world, mode)
    if bump != "none":
        repo.write({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    if bump == "branch":
        repo.commit({}, "the bump on the branch that drafts")
    refused(repo, command, RELEASED[-1], WAITS.format(default=RELEASED[-1], tool=TOOL))


@BOTH
def test_control_the_draft_is_planned_as_the_release_plans_it_once_the_bump_is_landed_and_merged(world, mode):
    # refs: AC-draft-3b2d9d-1
    repo = drafts(world, mode)
    repo.git("switch", "-q", "main")
    repo.stage_bump()
    repo.commit({}, "the bump")
    repo.git("switch", "-q", "work")
    repo.git("merge", "-q", "--no-edit", "--no-verify", "main")
    planned = repo.tessr("draft", "stop", "--plan")
    assert planned.code == 0, planned.out + planned.err
    assert len(grants(SAID[mode]["plan"])) == 2 and grants(planned.out) == grants(SAID[mode]["plan"]), planned.out


@BOTH
@STOP
def test_the_validation_of_a_draft_is_refused_over_a_newer_default_branch(world, mode, command):
    # refs: AC-draft-3b2d9d-2
    """The Default branch at K, the working tree at M; `policy.draft` stands on both."""
    repo = drafts(world, mode)
    repo.git("switch", "-q", "main")
    repo.commit({CONFIG: at_schema(repo.read(CONFIG), NEWER)}, f"the bump to schema {NEWER}")
    repo.git("switch", "-q", "work")
    repo.commit({CONFIG: at_schema(repo.read(CONFIG), TOOL)}, f"the branch at schema {TOOL}")
    refused(repo, command, NEWER, f"{UPGRADE_TO}, and leave schema = {NEWER} as it is")
