"""A campaign of the search over several landings (ADR-5.2), on a throwaway branch: its histories are in its log."""

import json
import time

import pytest

from support.landings import Landings


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(101, 113))
def test_campaign(world, seed):
    started = time.time()
    search = Landings(world, 45, seed, edits=seed % 4 == 0)
    broke = ""
    try:
        for number in range(3):
            search.round(number)
        search.repaired()
    except Exception as error:  # the histories so far are still worth reading
        broke = repr(error)[:2000]
    told = json.dumps({"seed": seed, "landed": search.landed, "checks": search.checks, "secs": time.time() - started,
                       "broke": broke, "histories": [[each.key, each.told, each.faults, sorted(each.marks)]
                                                     for each in search.histories.values()]})
    print("\n".join(f"@@{seed}@{at}@{told[at:at + 3000]}" for at in range(0, len(told), 3000)))
    raise AssertionError("the histories are above")
