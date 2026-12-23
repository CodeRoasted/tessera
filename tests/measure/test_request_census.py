"""AC-595, its second clause: on a configuration that declares no cap, `tools/measure/request_census.py` counts no more
git processes, by subcommand, for each request and pass, and writes the same answers, the build's stamp aside, as on
the build before the byte caps, recorded from main at 183b865 (`support.nocaps.RECORDED`)."""

from __future__ import annotations

import json
import sys

import pytest

from support.nocaps import answers, nocaps_repo, recorded
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"


def census(world, repo):
    out = world.root / "census"
    ran = run_bounded([sys.executable, str(SCRIPT), str(repo), "--src", str(SRC), "--out", str(out),
                       "--address", "NOTE-1"], cwd=world.root, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    counted = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    by_subcommand = {key: row["by_subcommand"] for key, row in sorted(counted.items())}
    return by_subcommand, answers(out.with_suffix(".answers.json"), world.root)


@pytest.mark.reads_repository
def test_ac595_with_no_cap_declared_the_census_starts_no_more_git_processes_than_the_build_before(world):
    by_subcommand, _ = census(world, nocaps_repo(world))
    before = json.loads(recorded("census.json"))
    assert set(by_subcommand) == set(before), "the census counts other requests and passes"
    more = {request: {name: (count, before[request].get(name, 0)) for name, count in counted.items()
                      if count > before[request].get(name, 0)} for request, counted in by_subcommand.items()}
    assert {request: found for request, found in more.items() if found} == {}, "more than before, as (now, before)"


@pytest.mark.reads_repository
def test_ac595_with_no_cap_declared_the_census_answers_hold_the_bytes_of_the_build_before(world):
    _, written = census(world, nocaps_repo(world))
    assert written == recorded("census.answers.json"), written
