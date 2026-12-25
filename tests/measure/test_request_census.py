"""AC-595, its second clause: on a configuration that declares no cap, `tools/measure/request_census.py` counts no
more git processes, for each subcommand, request and pass, and writes the same answers, the build's stamp aside, as on
the build before the byte caps, recorded from main at 183b865 (`support.nocaps.RECORDED`)."""

from __future__ import annotations

import json
import sys

import pytest

from support.nocaps import NOTICED, answers, nocaps_repo, recorded
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"


def census(world, repo, told):
    out = world.root / "census"
    ran = run_bounded([sys.executable, str(SCRIPT), str(repo), "--src", str(SRC), "--out", str(out),
                       "--address", "NOTE-1"], cwd=world.root, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    counted = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    by_subcommand = {key: row["by_subcommand"] for key, row in sorted(counted.items())}
    return by_subcommand, answers(out.with_suffix(".answers.json"), world.root, told)


@pytest.mark.runs_scripts
def test_with_no_cap_declared_the_census_starts_no_more_git_processes_than_the_build_before(world):
    # refs: AC-595
    """No title is changed: ADR-5.2 gives a changed one processes of its own, counted in `test_request_census_places.py`."""
    counted, _ = census(world, nocaps_repo(world, retitled=False), [])
    before = json.loads(recorded("census.json"))
    assert sorted(counted) == sorted(before) and all(counted.values())
    more = {f"{request}: {command}": (number, before[request].get(command, 0))
            for request, commands in counted.items() for command, number in commands.items()
            if number > before[request].get(command, 0)}
    assert more == {}, f"processes started, against the build before's: {more}"


@pytest.mark.runs_scripts
def test_ac595_with_no_cap_declared_the_census_answers_hold_the_bytes_of_the_build_before(world):
    _, written = census(world, nocaps_repo(world), NOTICED)
    assert written == recorded("census.answers.json"), written
