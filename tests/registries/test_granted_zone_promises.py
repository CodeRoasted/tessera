"""The day a mint records is the UTC day, on a machine whose own day is another one."""

from __future__ import annotations

from datetime import datetime, timezone

from support.world import EXAMPLE_REGISTRIES, local_repo_with


def test_a_mint_records_the_utc_day_where_the_machines_own_day_is_another(world):
    # refs: AC-165
    before = datetime.now(timezone.utc)
    world.env["TZ"] = "WEST+12" if before.hour < 12 else "EAST-12"
    repo = local_repo_with(world, {}, EXAMPLE_REGISTRIES, name="zone")
    minted = world.tessr(repo, "mint", "dec", "Dated", "--json")
    assert minted.code == 0, minted.out
    days = {moment.date().isoformat() for moment in (before, datetime.now(timezone.utc))}
    number = minted.json()["id"].rsplit("-", 1)[1]
    granted = dict(line.split("\t") for line in
                   world.ledger_file(repo, "refs/tessera/alloc/dec", "granted").splitlines())
    assert granted[number] in days, f"recorded {granted[number]}, the UTC day is {sorted(days)}"
