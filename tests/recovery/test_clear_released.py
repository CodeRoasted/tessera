"""`tessr setup clear` across an upgrade of the tool (ADR-13.2, ADR-6.2): the first run made by a release and landed, the
second by this build, which reads the removed configuration in the history at the released schema. The repositories are
those `cleared-<mode>.fi` of `tests/fixtures/schema_upgrade` records, and the plan is held to the one that release
printed over the same stream, `cleared.json`, with the successor that a reinstall cannot rebuild, which that release did
not name (ADR-13.2)."""

from __future__ import annotations

import json

import pytest

from support.recovery import planned
from support.scopesrecorded import ledgers_fetched
from support.upgrade import CONFIG, MODES, RECORDED, RELEASED, Repository, recorded

SAID = json.loads((RECORDED / "cleared.json").read_text("utf-8"))
"""What the release's second run plans, by mode."""
FORGOTTEN = "; its successor SPEC-1 is forgotten"
"""What this build adds to the row of SPEC-2, which the recording retired by SPEC-1."""
CLEARED, IDENTITY, LEDGER = "refs/tessera/cleared", "refs/tessera/identity", "refs/tessera/alloc/spec"
BOTH = pytest.mark.parametrize("mode", MODES)


def half_cleared(world, mode: str) -> Repository:
    """The release's repository after its first run landed, the Ledgers fetched in Remote mode."""
    repo = recorded(world, "cleared", mode)
    if mode == "remote":
        ledgers_fetched(world, repo.path)
    return repo


def shared(repo: Repository) -> dict[str, str]:
    """The refs under `refs/tessera/` where the project shares them: on the remote, or in Local mode the clone's."""
    return repo.world.remote_refs(repo.bare if repo.bare is not None else repo.path)


@BOTH
def test_control_the_stream_is_a_clear_whose_first_run_landed_at_a_released_schema(world, mode):
    # refs: AC-462
    repo = half_cleared(world, mode)
    assert not (repo.path / CONFIG).exists()
    assert f"schema = {RELEASED[-1]}\n" in repo.git("show", f"HEAD^:{CONFIG}")
    assert LEDGER in shared(repo) and CLEARED not in shared(repo), shared(repo)
    said = SAID[mode]
    assert [item["ref"] for item in said["remote_refs"]] == [LEDGER] and said["witness"]["start"], said
    assert said["not_rebuilt"], "the release names the retired row, read through the Registry's declaration"


@BOTH
def test_the_second_run_plans_what_the_release_plans_after_an_upgrade_between_the_runs(world, mode):
    # refs: AC-462, AC-draft-3b2d9d-1, ADR-13.2
    """The Ledger deleted, the witness, its start and its counters, and what a reinstall cannot rebuild, each read
    through the configuration the first run removed. Unread, the plan says `no configuration` and names none."""
    repo = half_cleared(world, mode)
    plan = planned(world, repo.path, repo.bare)
    [row] = SAID[mode]["not_rebuilt"]
    expected = {**SAID[mode], "not_rebuilt": [{**row, "after": row["after"] + FORGOTTEN}]}
    assert {key: plan[key] for key in expected} == expected


@BOTH
def test_the_second_run_after_an_upgrade_deletes_the_shared_ledger_and_leaves_the_witness(world, mode):
    # refs: AC-462, AC-draft-3b2d9d-1
    repo = half_cleared(world, mode)
    plan = planned(world, repo.path, repo.bare)
    done = repo.tessr("setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    assert done.code == 0, done.out + done.err
    left = {ref: head for ref, head in shared(repo).items() if ref != IDENTITY}
    assert left == {CLEARED: SAID[mode]["witness"]["commit"]}, left
    assert planned(world, repo.path, repo.bare)["nothing"]
