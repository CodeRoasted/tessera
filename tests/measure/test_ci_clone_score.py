"""G7: the scorer of the CI clone timings. It reads the "G7 " lines a step printed in a run log, never the
runner's echo of a step's script, converts microseconds to milliseconds, takes the median of an even count as the
mean of the two middle values, leaves a step that was not measured out of its statistics rather than counting it
as 0, and refuses runs out of order. The scorer is a
measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util

import pytest

from support.world import REPO

SCORER = REPO / "tools" / "measure" / "ci_clone_score.py"


def load_scorer():
    spec = importlib.util.spec_from_file_location("ci_clone_score", SCORER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ci_clone_score = load_scorer()


def run_line(subject, run, checkout, boundary="none", check="none"):
    return (
        f"measure\tmeasure {subject}\t2026-10-26T20:00:00.0000000Z G7 subject={subject} run={run} "
        f"checkout_us={checkout} boundary_us={boundary} default_ref=present fetch_us=1000 fetch_exit=0 ledgers=0 "
        f"check_us={check} check_exit={'none' if check == 'none' else 0} stop_us=none head=abc\n"
    )


@pytest.mark.reads_repository
def test_median_of_an_even_count_and_maximum_in_milliseconds():
    lines = [run_line("tessr", run, checkout) for run, checkout in enumerate((4000, 1000, 3000, 2000), start=1)]
    _, _, runs = ci_clone_score.read(lines)
    checkout = ci_clone_score.score(runs)["tessr"]["checkout_ms"]
    assert checkout["values"] == [4.0, 1.0, 3.0, 2.0], checkout
    assert checkout["median"] == 2.5, checkout
    assert checkout["max"] == 4.0, checkout


@pytest.mark.reads_repository
def test_an_unmeasured_step_is_left_out_never_counted_as_zero():
    lines = [run_line("public", 1, 5000), run_line("public", 2, 7000, boundary="3000")]
    _, _, runs = ci_clone_score.read(lines)
    summary = ci_clone_score.score(runs)["public"]
    assert summary["boundary_ms"] == {"values": [3.0], "median": 3.0, "max": 3.0}, summary["boundary_ms"]
    assert summary["check_ms"] == {"values": []}, summary["check_ms"]
    assert summary["check_exit"] == ["none"], summary["check_exit"]


@pytest.mark.reads_repository
def test_env_and_size_lines_are_read_apart_from_runs():
    lines = [
        "measure\tinstall tessr\t2026-10-26T22:00:26.9800000Z G7 env image_os=ubuntu24 image_version=20261020.1 git=2.51.0 python=3.12.3 cores=4\n",
        "measure\tsubjects\t2026-10-26T22:02:44.0400000Z G7 size subject=public commits=24466 refs=12 files=40000 pack_kib=60000\n",
        run_line("public", 1, 5000),
        "measure\tmeasure public\t2026-10-26T22:00:45.8000000Z an ordinary line\n",
    ]
    env, sizes, runs = ci_clone_score.read(lines)
    assert env["image_version"] == "20261020.1", env
    assert sizes == {"public": {"commits": "24466", "refs": "12", "files": "40000", "pack_kib": "60000"}}, sizes
    assert list(runs) == ["public"] and len(runs["public"]) == 1, runs


@pytest.mark.reads_repository
def test_the_runners_echo_of_a_steps_script_is_not_a_printed_line():
    echoed = (
        "measure\tinstall tessr\t2026-10-26T22:00:26.9721936Z \x1b[36;1mecho \"G7 env image_os=$ImageOS "
        "git=$(git --version | cut -d' ' -f3)\"\x1b[0m\n"
    )
    env, sizes, runs = ci_clone_score.read([echoed, run_line("tessr", 1, 1000)])
    assert env == {} and sizes == {}, (env, sizes)
    assert len(runs["tessr"]) == 1, runs


@pytest.mark.reads_repository
def test_runs_out_of_order_are_refused():
    lines = [run_line("tessr", 2, 1000), run_line("tessr", 1, 1000)]
    _, _, runs = ci_clone_score.read(lines)
    with pytest.raises(SystemExit) as refused:
        ci_clone_score.score(runs)
    assert "runs [2, 1], expected 1..2" in str(refused.value), refused.value
