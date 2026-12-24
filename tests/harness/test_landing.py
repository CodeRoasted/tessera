"""Proof of tools/suite.py's decisions: which tests a landing's changed paths select for the parallel half, and when a
landing runs the full suite instead, from the record of the last full run. The selection is a pure function of the
changed paths and the tree's test files; the periodic decision is proved end to end on a repository of its own, the
script copied into it and run with `--decide`, which prints the decision and runs no test.

Determinism: commit times are set (`GIT_COMMITTER_DATE`), never read from the clock; no randomness."""

from __future__ import annotations

import json
import os
import shutil
import sys
import types
from pathlib import Path

import pytest

from support.landing import landing_suite
from support.world import REPO, run_bounded, write_lf

TESTS = ["tests/citations/test_check.py", "tests/citations/test_links.py", "tests/doors/test_lsp.py",
         "tests/system/test_dogfood.py"]


@pytest.fixture(scope="module")
def suite() -> types.ModuleType:
    return landing_suite()


@pytest.mark.parametrize("path", ["src/tessr/engine/engine.py", "tests/support/world.py", "tests/fixtures/x.md",
                                  "tests/conftest.py", "tests/doors/conftest.py", "tests/support/__init__.py",
                                  "pyproject.toml", ".github/test-requirements.txt", "tools/suite.py", "conftest.py"])
def test_a_path_the_package_harness_or_configuration_holds_selects_every_test(suite, path):
    chosen = suite.selection([path, "docs/tasks.md", "tests/doors/test_lsp.py"], TESTS)
    assert chosen.everything and chosen.marks == () and chosen.files == [], chosen


def test_a_changed_test_file_selects_itself_and_a_deleted_one_nothing(suite):
    chosen = suite.selection(["tests/doors/test_lsp.py", "tests/doors/test_gone.py"], TESTS)
    assert (chosen.everything, chosen.marks, chosen.files) == (False, (), ["tests/doors/test_lsp.py"])
    assert chosen.why["tests/doors/test_gone.py"] == "nothing: it is deleted"


def test_another_file_under_tests_selects_its_directory(suite):
    chosen = suite.selection(["tests/citations/data.json"], TESTS)
    assert (chosen.everything, chosen.marks) == (False, ())
    assert chosen.files == ["tests/citations/test_check.py", "tests/citations/test_links.py"]


@pytest.mark.parametrize("path", ["docs/tasks.md", "README.md", "AGENTS.md", "editors/vscode/package.json",
                                  "action.yml", ".github/workflows/tests.yml", ".tessera/registries.toml"])
def test_any_other_path_selects_the_tests_that_read_the_repository(suite, path):
    chosen = suite.selection([path, "tests/doors/test_lsp.py"], TESTS)
    assert (chosen.everything, chosen.marks, chosen.files) == (False, ("reads_repository",), ["tests/doors/test_lsp.py"])


@pytest.mark.parametrize("path", ["tools/measure/perf_rows.py", "ci/clone.sh"])
def test_a_script_selects_the_tests_that_run_scripts_with_those_that_read_the_repository(suite, path):
    for paths in ([path], [path, "docs/tasks.md"], ["docs/tasks.md", path]):
        chosen = suite.selection(paths, TESTS)
        assert (chosen.everything, chosen.marks, chosen.files) == (False, ("reads_repository", "runs_scripts"), [])


def test_no_change_selects_nothing(suite):
    chosen = suite.selection([], TESTS)
    assert (chosen.everything, chosen.marks, chosen.files) == (False, (), [])


@pytest.mark.parametrize(("verdict", "seconds", "reason"), [
    ("green", 0, None),
    ("green", 4 * 3600 - 1, None),
    ("red", 0, "was red: landings stop until a full run is green"),
    ("green", 4 * 3600, "4 h 0 min of commits separate the base from the last full run"),
])
def test_a_full_run_is_due_when_the_nearest_is_red_or_4_hours_older(suite, verdict, seconds, reason):
    found = suite.overdue("0" * 40, verdict, seconds)
    assert found is None if reason is None else reason in found, found


def commit(repo: Path, name: str, at: int) -> str:
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / name, name)
    dated = {"GIT_AUTHOR_DATE": f"@{at} +0000", "GIT_COMMITTER_DATE": f"@{at} +0000"}
    for argv in (["git", "add", "-A"], ["git", "commit", "-q", "-m", name]):
        run_bounded(argv, cwd=repo, check=True, capture_output=True, env={**os.environ, **dated})
    return run_bounded(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True,
                       encoding="utf-8").stdout.strip()


def decide(repo: Path, *args: str) -> str:
    run = run_bounded([sys.executable, str(repo / "tools" / "suite.py"), *args, "--decide"], cwd=repo,
                      capture_output=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    return run.stdout


def test_a_landing_runs_the_full_suite_until_a_green_full_run_stands_near_its_base(world, tmp_path: Path):
    """End to end: the record, in the git directory, decides between a selection and the full run."""
    repo = tmp_path / "repo"
    repo.mkdir()
    run_bounded(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    (repo / "tools").mkdir()
    shutil.copyfile(REPO / "tools" / "suite.py", repo / "tools" / "suite.py")
    start = 1_800_000_000
    first = commit(repo, "docs/a.md", start)
    record = repo / ".git" / "tessera-full-suite.json"

    assert "full run, on disk, instead of a selection: no full run is recorded on" in decide(repo, "--base", first)
    assert f"full run at {first[:12]}, on disk" in decide(repo, "--full")

    write_lf(record, json.dumps({first: "green"}))
    base = commit(repo, "docs/b.md", start + 60)
    commit(repo, "docs/c.md", start + 120)
    told = decide(repo, "--base", base)
    assert "docs/c.md selects the tests marked reads_repository" in told, told
    assert "parallel half runs the tests marked reads_repository since" in told, told
    assert "slow criteria marked reads_repository run: 0 changed path(s)" in told, told
    commit(repo, "tools/c.py", start + 180)
    told = decide(repo, "--base", base)
    assert "parallel half runs the tests marked reads_repository or runs_scripts since" in told, told
    assert "slow criteria marked reads_repository or runs_scripts run: 0 changed path(s)" in told, told
    run_bounded(["git", "reset", "-q", "--hard", "HEAD~1"], cwd=repo, check=True)

    write_lf(record, json.dumps({first: "green", base: "red"}))
    assert f"at {base[:12]}, was red: landings stop until a full run is green" in decide(repo, "--base", base)

    write_lf(record, json.dumps({"1" * 40: "green"}))
    assert "no full run is recorded on" in decide(repo, "--base", base)

    write_lf(record, json.dumps({first: "green"}))
    late = commit(repo, "docs/d.md", start + 4 * 3600)
    assert "4 h 0 min of commits separate the base" in decide(repo, "--base", late)

    for minute in range(1, 17):
        last = commit(repo, f"docs/e{minute}.md", start + 120 + minute)
    assert "parallel half runs nothing since" in decide(repo, "--base", last), "19 commits past the run"
    last = commit(repo, "docs/f.md", start + 200)
    assert f"no full run is recorded on {last[:12]} or on the 19 commits before it" in decide(repo, "--base", last)


def test_a_full_run_records_its_verdict_and_one_that_runs_no_test_is_red(world, tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    run_bounded(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    (repo / "tools").mkdir()
    shutil.copyfile(REPO / "tools" / "suite.py", repo / "tools" / "suite.py")
    head = commit(repo, "docs/a.md", 1_800_000_000)
    run = run_bounded([sys.executable, str(repo / "tools" / "suite.py"), "--full", "--workers", "1"], cwd=repo,
                      capture_output=True, encoding="utf-8")
    assert run.returncode != 0 and f"full run at {head[:12]}: red" in run.stdout, run.stdout + run.stderr
    assert json.loads((repo / ".git" / "tessera-full-suite.json").read_text("utf-8")) == {head: "red"}
