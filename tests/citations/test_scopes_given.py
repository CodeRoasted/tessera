"""A repository that cites a given number of another one through a Scope (AC-draft-a47165-11): it reads the Ledger alone,
so a document that landed and is not recorded is no Entry to it. Nothing here reads a clock or the network."""

from __future__ import annotations

import pytest

from support.given import CONFIG, PLAIN, PREFIX, findings, given, passes, ran, told
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

AT = "text/4033-x.md"
CITING = "docs/notes/NOTE-1.md"


def citing(world, pub):
    """A repository of its own remote, whose one document cites 4033 of the Scope `pub`, converged."""
    remote = world.bare("citing.git")
    clone = world.repo("citing")
    (clone / CONFIG).parent.mkdir()
    write_lf(clone / CONFIG, f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "citing"\n\n[registries.notes]\n'
             'prefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\n'
             f'path = "docs/notes"\n\n[scopes.pub]\nurl = "{pub.as_posix()}"\n\n[allocator]\nremote = "origin"\n')
    (clone / CITING).parent.mkdir(parents=True)
    write_lf(clone / CITING, f"# NOTE-1 — Reads another repository\n\nIt follows pub::{PREFIX}-4033 closely.\n")
    world.commit_all(clone, "configuration")
    world.git(clone, "remote", "add", "origin", str(remote))
    world.git(clone, "push", "-q", "-u", "origin", "main")
    world.record_default(clone, remote)
    ran(world.tessr(clone, "init"), "tessr init in the citing repository")
    return clone


@pytest.mark.parametrize("contested", [False, True], ids=["landed-once", "landed-twice"])
def test_ac_draft_a47165_11_a_citation_waits_for_the_recording(world, contested):
    fixture = given(world)
    fixture.land({AT: "# X\n\nThe document that is cited from elsewhere.\n"})
    if contested:
        fixture.land({"text/4033-other.md": PLAIN})
    clone = citing(world, fixture.remote)
    ran(world.tessr(clone, "system", "fetch"), "system fetch")
    answer = world.tessr(clone, "check")
    [finding] = findings(answer)
    assert answer.code == 1 and (finding.code, finding.path) == ("E-CITE-UNKNOWN", CITING), told(answer)
    assert "pub" in finding.message and "recorded" in finding.message, finding
    if contested:
        return
    tree, tip = world.git(clone, "rev-parse", "HEAD^{tree}"), fixture.tip()
    fixture.record()
    ran(world.tessr(clone, "system", "fetch"), "system fetch, once recorded")
    passes(world.tessr(clone, "check"), notices=0)
    assert (world.git(clone, "rev-parse", "HEAD^{tree}"), fixture.tip()) == (tree, tip)
