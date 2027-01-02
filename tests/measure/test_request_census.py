"""AC-595, its second clause: on a configuration that declares no cap, `tools/measure/request_census.py` counts no
more git processes, for each subcommand, request and pass, and writes the same answers, the build's stamp aside, as on
the build before the byte caps, recorded from main at 183b865 (`support.nocaps.RECORDED`)."""

from __future__ import annotations

import json
import sys
from collections import Counter

import pytest

from support.nocaps import NOTICED, answers, nocaps_repo, recorded
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"


def census(world, repo, told):
    """The argv of each git process, per request and pass, and the answers."""
    out = world.root / "census"
    ran = run_bounded([sys.executable, str(SCRIPT), str(repo), "--src", str(SRC), "--out", str(out),
                       "--address", "NOTE-1"], cwd=world.root, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    counted = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    return ({key: row["argv"] for key, row in sorted(counted.items())},
            answers(out.with_suffix(".answers.json"), world.root, told))


@pytest.mark.runs_scripts
def test_with_no_cap_declared_the_census_starts_no_more_git_processes_than_the_build_before(world):
    # refs: AC-595
    """No title is changed: ADR-5.2 gives a changed one processes of its own, counted in `test_request_census_places.py`.
    One more is started: `check` and `brief`, which start a git that reads the trees of `HEAD`, prove them first by one
    `git ls-tree -r`, a rule younger than that build (ADR-29.2.5). `resolve` and `status` start none. Another is the `git config`
    by which `check` alone asks whether the clone is a partial one (ADR-29.2.5)."""
    repo = nocaps_repo(world, retitled=False)
    started, _ = census(world, repo, [])
    before = json.loads(recorded("census.json"))
    assert sorted(started) == sorted(before) and all(started.values())
    proof = ["ls-tree", "-r", world.git(repo, "rev-parse", "HEAD")]
    assert {request: argvs.count(proof) for request, argvs in started.items()} == {
        request: int(request.startswith(("check-", "brief-"))) for request in started}
    counted = {request: Counter(argv[0] for argv in argvs if argv != proof) for request, argvs in started.items()}
    partial = {request: commands.pop("config", 0) for request, commands in counted.items()}
    assert partial == {request: int(request.startswith("check-")) for request in started}
    more = {f"{request}: {command}": (number, before[request].get(command, 0))
            for request, commands in counted.items() for command, number in commands.items()
            if number > before[request].get(command, 0)}
    assert more == {}, f"processes started, against the build before's: {more}"


@pytest.mark.runs_scripts
def test_ac595_with_no_cap_declared_the_census_answers_hold_the_bytes_of_the_build_before(world):
    _, written = census(world, nocaps_repo(world), NOTICED)
    assert written == recorded("census.answers.json"), written
