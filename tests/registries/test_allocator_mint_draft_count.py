"""`mint` counts what the working tree holds against `max_entries` before it spends a number, the drafts included, as
`check` does after (ADR-21.2)."""

from __future__ import annotations

import pytest

from support.installed import configured, installed, land, ok
from support.world import write_lf
from tessr.engine.service import MintRequest, Service

KINDS = {"directory": 'kind = "directory"\npath = "docs/job"\n',
         "file": 'kind = "file"\npath = "docs/jobs.md"\n\n[registries.job.rows]\non = "heading"\nlevel = 2\n'}


def capped(world, kind: str):
    """A clone whose Registry `job`, of the storage `kind`, holds at most one entry, and its remote."""
    repo, remote = installed(world)
    configured(repo, '\n[registries.job]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\nlifetime = "temporary"\n\n'
                     f'[registries.job.storage]\n{KINDS[kind]}\n[registries.job.shape]\nmax_entries = 1\n')
    if kind == "file":
        write_lf(repo / "docs/jobs.md", "# Jobs\n")
    land(world, repo, "One job at a time")
    ok(world, repo, "init")
    return repo, remote


@pytest.mark.parametrize("flags", [(), ("--provisional",), ("--plan",)], ids=["mint", "draft", "plan"])
@pytest.mark.parametrize("kind", KINDS)
def test_a_draft_counts_against_max_entries_before_a_number_is_granted(world, kind, flags):
    # refs: AC-163, ADR-21.2
    repo, remote = capped(world, kind)
    ok(world, repo, "mint", "job", "Drafted", "--provisional")
    before = world.remote_refs(remote)
    refused = world.tessr(repo, "mint", "job", "Another", *flags, "--json")
    assert world.remote_refs(remote) == before, "a number is spent on an entry the commit refuses"
    assert refused.code == 1 and refused.error()["code"] == "E-MINT-COUNT", refused.out + refused.err


@pytest.mark.parametrize("provisional", [False, True], ids=["a mint", "a draft"])
@pytest.mark.parametrize("kind", KINDS)
def test_the_drafts_asked_for_together_count_together_against_max_entries(world, kind, provisional):
    # refs: AC-163, ADR-21.2
    # In process, so the engine takes the two requests as one group, as it does two commands run at once: the first
    # draft is on no disk yet when the second request is counted.
    repo, remote = capped(world, kind)
    ok(world, repo, "system", "engine", "stop")
    before = world.remote_refs(remote)
    drafted, second = Service(repo).mint([MintRequest("job", "Drafted", True), MintRequest("job", "Another", provisional)])
    assert isinstance(drafted, dict) and drafted["provisional"] is True, drafted
    assert not isinstance(second, dict), f"the second entry of a Registry that holds one at most: {second}"
    assert second.diagnostics[0].code == "E-MINT-COUNT", second
    assert world.remote_refs(remote) == before, "a number is spent on an entry the commit refuses"
