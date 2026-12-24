"""The clear's two runs (AC-461, AC-462): what the first leaves in the clone, and the counter that a clear in Local
mode records, since no other clone holds a number that it forgets."""

from __future__ import annotations

from support.recovery import cleared, diff_state, git_state, planned
from support.view import ok
from support.world import write_lf

CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


def test_the_first_run_of_a_clear_leaves_every_ref_and_every_record_of_the_clone(world):
    # refs: AC-462
    remote = world.seeded_remote(CONFIG, {"docs/doc/DOC-1.md": "# DOC-1 — One\n"})
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    plan = planned(world, clone, remote)
    before = git_state(world, clone, remote)
    ok(world.tessr(clone, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "the first run")
    after = git_state(world, clone, remote)
    kept = ("refs", "runtime", "remote")
    assert diff_state({part: before[part] for part in kept}, {part: after[part] for part in kept}) == []


def test_a_clear_in_local_mode_records_the_counter_and_a_reinstall_grants_above_it(world):
    # refs: AC-461, AC-462
    repo = world.repo("local")
    (repo / "docs/doc").mkdir(parents=True)
    write_lf(repo / "docs/doc/DOC-1.md", "# DOC-1 — One\n")
    world.write_config(repo, CONFIG, "")
    config = (repo / ".tessera/registries.toml").read_text("utf-8")
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    minted = ok(world.tessr(repo, "mint", "adr", "Two", "--json"), "mint").json()
    assert minted["id"] == "DOC-2", minted
    (repo / minted["path"]).unlink()
    plan, _ = cleared(world, repo, None)
    assert world.ledger_file(repo, "refs/tessera/cleared", "counters") == f"DOC\t2\t{plan['read']}\n"
    (repo / ".tessera").mkdir(exist_ok=True)
    write_lf(repo / ".tessera/registries.toml", config)
    world.commit_all(repo, "reinstall")
    ok(world.tessr(repo, "setup", "converge"), "the reinstall converges")
    assert ok(world.tessr(repo, "mint", "adr", "Three", "--json"), "mint").json()["id"] == "DOC-3"
