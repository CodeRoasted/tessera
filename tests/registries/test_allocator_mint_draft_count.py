"""`mint` counts what the working tree holds against `max_entries` before it spends a number, the drafts included, as
`check` does after (ADR-21.2)."""

from __future__ import annotations

import pytest

from support.installed import configured, installed, land, ok
from support.world import write_lf

KINDS = {"directory": 'kind = "directory"\npath = "docs/job"\n',
         "file": 'kind = "file"\npath = "docs/jobs.md"\n\n[registries.job.rows]\non = "heading"\nlevel = 2\n'}


@pytest.mark.parametrize("flags", [(), ("--provisional",), ("--plan",)], ids=["mint", "draft", "plan"])
@pytest.mark.parametrize("kind", KINDS)
def test_a_draft_counts_against_max_entries_before_a_number_is_granted(world, kind, flags):
    # refs: AC-163, ADR-21.2
    repo, remote = installed(world)
    configured(repo, '\n[registries.job]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\nlifetime = "temporary"\n\n'
                     f'[registries.job.storage]\n{KINDS[kind]}\n[registries.job.shape]\nmax_entries = 1\n')
    if kind == "file":
        write_lf(repo / "docs/jobs.md", "# Jobs\n")
    land(world, repo, "One job at a time")
    ok(world, repo, "init")
    ok(world, repo, "mint", "job", "Drafted", "--provisional")
    before = world.remote_refs(remote)
    refused = world.tessr(repo, "mint", "job", "Another", *flags, "--json")
    assert world.remote_refs(remote) == before, "a number is spent on an entry the commit refuses"
    assert refused.code == 1 and refused.error()["code"] == "E-MINT-COUNT", refused.out + refused.err
