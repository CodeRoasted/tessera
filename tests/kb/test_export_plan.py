"""AC-331: `export --plan` lists every Citation that leaves a view, grouped by the Registry of its target, the groups in
descending order of their count, and an export prints its record (ADR-30.2.5, ADR-30.2.8).

ADR-30.2.5's amendment of 2026-12-13 makes a `name` Citation whose Global entry the view withholds meet `dangling`,
grouped under the Global registry's key. `ADR-1` names `Ledger` and `Vault` and this view shows no `lexicon`, so
both stand in a `lexicon` group: AC-331's clause "the words `Ledger` and `Vault` in no group" predates the amendment
and is not amended with it."""

from __future__ import annotations

import json

import pytest

from support.kb import graph, sha256
from support.strangers import unprinted

POLICY = 'schema = 1\n\n[views.public]\ninclude = ["ADR-1"]\n'


def test_ac331_the_plan_groups_the_leaving_citations_by_their_target_s_registry(exporter):
    run = exporter.run(POLICY, "public", "--plan")
    assert run.code == 0 and not run.file.exists(), run.err
    assert "shown:\n  adr  1 entry, 2 sections\n" in run.out, run.out
    groups = run.out[run.out.index("leaving the view"):]
    assert groups.index("adr (registry): 4 citations from 1 shown entry\n  ADR-2  4\n") < groups.index(
        "lexicon (registry): 2 citations from 1 shown entry\n  WORD-1  1\n") < groups.index(
        "tasks (registry): 1 citation from 1 shown entry\n  JOB-2  1\n"), run.out
    assert "    ADR-1.1  docs/adr/ADR-001-the-public-decision.md:5  name Vault\n" in groups, run.out
    assert "    ADR-1.2  docs/adr/ADR-001-the-public-decision.md:12  address ADR-2\n" in groups, run.out
    answer = exporter.run(POLICY, "public", "--plan", "--json").json()
    assert [(group["group"], group["count"], group["entries"]) for group in answer["groups"]] == [
        ("adr", 4, 1), ("lexicon", 2, 1), ("tasks", 1, 1)], answer
    assert [target["target"] for target in answer["groups"][0]["targets"]] == ["ADR-2"], answer
    assert answer["shown"] == [{"registry": "adr", "entries": 1, "sections": 2}], answer


@pytest.mark.parametrize("name, shown", [("a\x1b[2Jb", "a\\x1b[2Jb"), ("a\u202eb", "a\\u202eb"), ("a\nb", "a\\nb"), ("plain view", "plain view")],
                         ids=["escape", "direction", "line-feed", "plain"])
def test_ac331_the_name_of_a_view_is_told_on_the_plans_first_line_as_a_line_can_show_it(exporter, name, shown):
    # refs: AC-331, ADR-26.2.24.14
    run = exporter.run(POLICY.replace("[views.public]", f"[views.{json.dumps(name)}]"), name, "--plan")
    assert run.code == 0, run.err
    assert shown in run.out.split("\n")[0] and not unprinted((run.out + run.err).encode("utf-8")), run.out


def test_ac331_the_same_view_without_plan_is_refused_listing_the_same_groups(exporter):
    plan = exporter.run(POLICY, "public", "--plan")
    run = exporter.run(POLICY, "public")
    assert run.code == 1 and "error[E-KB-DANGLING]" in run.err and not run.file.exists(), run.err
    assert run.err[run.err.index("adr (registry)"):] == plan.out[plan.out.index("adr (registry)"):], run.err
    refused = exporter.run(POLICY, "public", "--json")
    assert refused.code == 1 and [group["group"] for group in refused.json()["groups"]] == ["adr", "lexicon", "tasks"]


def test_ac331_an_export_prints_its_record(exporter):
    # refs: AC-331, AC-645
    policy = POLICY + 'dangling = "remove"\n'
    run = exporter.run(policy, "public", "--json")
    assert run.code == 0, run.err
    record = run.json()
    data = run.file.read_bytes()
    assert set(record) == {"file", "sha256", "identity", "commit", "committed", "configuration", "ledger_digest",
                           "tessera_version", "view", "policy_sha256", "counts", "notice", "unrefused"}, record
    stamp = run.manifest()["stamp"]
    assert record["committed"] == stamp["committed"], (record, stamp)
    assert record["sha256"] == sha256(data)
    assert record["policy_sha256"] == sha256((exporter.directory / "views.toml").read_bytes())
    assert record["commit"] == graph("view")["coordinate"]["commit"]
    assert record["identity"] == sha256(run.members()["manifest.json"])
    text = exporter.run(policy, "public")
    assert text.out.startswith("wrote out.kb.zip, and its manifest out.kb.manifest.json\n") and f"sha256    {record['sha256']}" in text.out, text.out
