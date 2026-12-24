"""A retirement made before the ledger kept its acts is read from its commit's own lines."""

from __future__ import annotations

from support.names import LEDGER_REF, NUMBER, names_fixture
from support.restore import hand_commit


def test_ac446_restoring_an_entry_retired_before_the_acts_were_kept_returns_each_of_its_names_whole(world):
    # refs: AC-446
    """"Acceptance criteria", a name of two words, and its alias "AC", both retired by one commit."""
    repo = names_fixture(world)
    head = world.git(repo, "rev-parse", LEDGER_REF)
    number = NUMBER["Acceptance criteria"]
    entries = world.ledger_file(repo, LEDGER_REF, "entries").replace(f"{number}\tactive\t", f"{number}\tretired\t")
    record = world.ledger_file(repo, LEDGER_REF, "names").replace(f"\t{number}\tactive\t", f"\t{number}\tretired\t")
    op = f"retire {number}\nretire-name {number} AC\nretire-name {number} Acceptance criteria\n"
    commit = hand_commit(world, repo, head, {"entries": entries, "names": record, "op": op})
    world.git(repo, "update-ref", LEDGER_REF, commit)
    planned = world.tessr(repo, "ledger", "restore", f"GLOBAL-{number}", "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    assert sorted(item["name"] for item in planned.json()["names"]) == ["AC", "Acceptance criteria"], planned.out
