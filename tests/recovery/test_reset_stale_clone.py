"""A reset in a clone that has not fetched since the team renamed its files (ADR-13.2): the plan reads the Ledger from the
remote and the file names from the clone's last fetch of the same default branch, so it calls every live number
`unnumbered`, and its apply releases them for good."""

from __future__ import annotations

from support.installed import CONFIGURATION, decision, edit, installed, land, ok
from support.world import World, write_lf


def test_a_reset_reads_the_file_names_of_the_default_branch_as_the_remote_holds_it(world: World):
    # refs: ADR-13.2
    author, remote = installed(world)
    for title in ("One", "Two"):
        decision(world, author, title)
    land(world, author, "Two decisions")
    stale = world.clone(remote, "stale")
    edit(author / CONFIGURATION, 'prefix = "DEC"', 'prefix = "REC"')
    for number in (1, 2):
        world.git(author, "mv", f"docs/adr/DEC-{number}.md", f"docs/adr/REC-{number}.md")
    land(world, author, "DEC becomes REC")
    ok(world, author, "sync")
    for number in (1, 2):
        path = author / f"docs/adr/REC-{number}.md"
        write_lf(path, path.read_text("utf-8").replace("DEC-", "REC-"))
    land(world, author, "What sync wrote")
    ok(world, author, "check")
    fresh = world.clone(remote, "fresh")
    sound = ok(world, fresh, "ledger", "reset", "adr", "--plan", "--json").json()
    assert (sound["released"], sound["empty"]) == ([], True), "the control: a clone that has just fetched"
    planned = world.tessr(stale, "ledger", "reset", "adr", "--plan", "--json")
    if planned.code == 0:
        assert planned.json()["released"] == [], "the plan releases numbers that the default branch's files state"
