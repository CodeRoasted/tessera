"""Proof of the preflight (`tools/suite.py --preflight`, support.preflight, tools/preflight_select.py and its list, and
the job `preflight` of the tests workflow): it holds the test functions a branch adds or changes, the listed ones and
every marked one, in that order; its parts are disjoint and together are the whole; a listed test that is renamed or
deleted refuses the run; the list prefers what catches most for each second; and no part of the workflow starts, and its
verdict is not green, unless the preflight is. Determinism: a repository of its own, run with `--decide`, and pure
functions."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from support.landing import landing_suite
from support.order import WHOLE_FILES
from support.preflight import LATER, SHARED, function, planned
from support.world import REPO, run_bounded, write_lf

OLD = "import pytest\n\n\n@pytest.mark.parametrize('n', [1])\ndef test_a(n):\n    pass\n\n\ndef test_b():\n    pass\n"
LIST = ("9\t1.0\tcaught\ttests/x/test_two.py::test_b\n3\t2.0\tmarked\ttests/x/test_gone.py::test_c\n"
        "0\t0.5\tcaught\ttests/x/test_one.py::test_b\n")


def git(repo: Path, *args: str) -> None:
    run_bounded(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(world, tmp_path: Path) -> Path:
    """A repository whose origin's main holds two test files and a list: `test_b` of each, and a marked test that is
    gone."""
    root = tmp_path / "repo"
    for folder in ("tools", "tests/x"):
        (root / folder).mkdir(parents=True)
    shutil.copyfile(REPO / "tools" / "suite.py", root / "tools" / "suite.py")
    write_lf(root / "tools/preflight.tsv", LIST)
    for name in ("test_one.py", "test_two.py"):
        write_lf(root / "tests/x" / name, OLD)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "main")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root


def decided(repo: Path) -> tuple[int, str, str]:
    run = run_bounded([sys.executable, str(repo / "tools/suite.py"), "--preflight", "--decide"], cwd=repo,
                      capture_output=True, encoding="utf-8")
    return run.returncode, run.stdout, run.stderr


def test_a_branch_that_changes_no_test_takes_the_listed_ones_in_their_order(repo):
    """A marked test that is gone refuses nothing: its line gave a place alone."""
    code, out, err = decided(repo)
    assert code == 0, err
    assert out.splitlines()[-3:] == [line.split("\t")[3] for line in LIST.splitlines()], out


def test_the_functions_a_branch_adds_or_changes_come_first_and_once(repo):
    """A changed decorator, a changed body and a new file, committed or not; never an unchanged function of a changed
    file."""
    write_lf(repo / "tests/x/test_one.py", OLD.replace("[1]", "[1, 2]"))
    git(repo, "commit", "-q", "-a", "-m", "a decorator")
    write_lf(repo / "tests/x/test_two.py", OLD.replace("test_b():\n    pass", "test_b():\n    assert 1"))
    write_lf(repo / "tests/x/test_new.py", "def test_c():\n    pass\n")
    code, out, err = decided(repo)
    assert code == 0 and "3 test functions changed" in out, (out, err)
    assert out.splitlines()[-5:] == ["tests/x/test_new.py::test_c", "tests/x/test_one.py::test_a",
                                     "tests/x/test_two.py::test_b", "tests/x/test_gone.py::test_c",
                                     "tests/x/test_one.py::test_b"], out


@pytest.mark.parametrize("renamed", [True, False], ids=["renamed", "file-deleted"])
def test_a_listed_test_that_is_gone_refuses_the_run_and_is_named(repo, renamed):
    if renamed:
        write_lf(repo / "tests/x/test_one.py", OLD.replace("test_b", "test_z"))
    else:
        (repo / "tests/x/test_one.py").unlink()
    code, out, err = decided(repo)
    assert code == 1 and out == "", (code, out)
    assert "lists tests that no file defines: tests/x/test_one.py::test_b\n  next: " in err, err


ITEMS = [SimpleNamespace(nodeid=name) for name in (
    "tests/a/test_a.py::test_new[1]", "tests/a/test_a.py::test_new[2]", "tests/a/test_a.py::test_out",
    "tests/a/test_a.py::test_dear", "tests/a/test_a.py::test_red", "tests/a/test_a.py::test_alone",
    *(f"{path}::test_{n}" for path in (*WHOLE_FILES, *SHARED) for n in range(3)))]
TAKEN = {function(item.nodeid) for item in ITEMS} - {"tests/a/test_a.py::test_out"}
ORDER = ["tests/a/test_a.py::test_red", "tests/a/test_a.py::test_dear", "tests/a/test_a.py::test_gone"]
SECONDS = {"tests/a/test_a.py::test_dear": 60.0}


def test_every_taken_test_is_kept_in_the_order_and_an_unknown_one_after():
    kept = [item.nodeid for item in planned(ITEMS, TAKEN, ORDER, SECONDS, (1, 1))]
    assert kept[:3] == [*ORDER[:2], "tests/a/test_a.py::test_new[1]"], kept[:3]
    assert sorted(kept) == sorted(item.nodeid for item in ITEMS if function(item.nodeid) in TAKEN)


def test_a_case_of_each_changed_function_runs_before_a_second_case_of_any():
    changed = {"tests/a/test_a.py::test_new", "tests/a/test_a.py::test_alone"}
    kept = [item.nodeid for item in planned(ITEMS, TAKEN, ORDER, SECONDS, (1, 1), changed)]
    assert kept[:5] == ["tests/a/test_a.py::test_new[1]", "tests/a/test_a.py::test_alone", "tests/a/test_a.py::test_new[2]",
                        *ORDER[:2]], kept[:5]


SLEEPY = ("import time\n\nimport pytest\n\n\n@pytest.mark.parametrize('n', range(9))\ndef test_many(n):\n"
          "    time.sleep(1)\n\n\n@pytest.mark.reads_repository\ndef test_marked():\n    pass\n\n\ndef test_listed():\n    pass\n")


@pytest.mark.parametrize("changed_seconds, left", [(2, True), (60, False)])
def test_past_their_time_only_the_changed_tests_are_left_and_the_run_says_how_many(tmp_path, changed_seconds, left):
    """A listed test and a marked one run whatever was spent, and what was left makes nothing red."""
    write_lf(tmp_path / "conftest.py", f"import sys\nsys.path[:0] = [{str(REPO / 'tests')!r}]\n"
             "pytest_plugins = ['support.preflight']\n\n\ndef pytest_configure(config):\n"
             "    config.addinivalue_line('markers', 'reads_repository: x')\n")
    write_lf(tmp_path / "test_it.py", SLEEPY)
    names = [f"test_it.py::test_{name}" for name in ("many", "marked", "listed")]
    write_lf(tmp_path / "plan.json", json.dumps({"named": names[2:], "changed": names, "order": names, "seconds": {}}))
    report = tmp_path / "junit.xml"
    done = run_bounded([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--preflight", "plan.json",
                        "--preflight-changed", str(changed_seconds), f"--junitxml={report}", "test_it.py"], cwd=tmp_path,
                       capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
    count = landing_suite().left(report)
    assert (0 < count < 9) if left else count == 0, (count, done.stdout)
    assert f"{11 - count} passed" in done.stdout, done.stdout


@pytest.mark.parametrize("count", [2, 3])
def test_the_parts_are_disjoint_and_together_the_whole_and_a_shared_build_lies_in_one(count):
    parts = [[item.nodeid for item in planned(ITEMS, TAKEN, ORDER, SECONDS, (part, count))]
             for part in range(1, count + 1)]
    whole = [item.nodeid for item in planned(ITEMS, TAKEN, ORDER, SECONDS, (1, 1))]
    assert all(parts) and sorted(test for part in parts for test in part) == sorted(whole)
    for together in (set(path.split()) for path in (*WHOLE_FILES, *SHARED)):
        assert sum(any(test.startswith(tuple(together)) for test in part) for part in parts) == 1, together


def test_the_files_that_would_take_its_whole_time_are_left_to_their_part():
    dear = [SimpleNamespace(nodeid=f"{path}::test_a") for path in LATER]
    taken = TAKEN | {item.nodeid for item in dear}
    assert planned([*dear, *ITEMS], taken, ORDER, SECONDS, (1, 1)) == planned(ITEMS, TAKEN, ORDER, SECONDS, (1, 1))
    assert all((REPO / path).is_file() for path in LATER), "a file of LATER was renamed or deleted"


def test_a_function_skips_when_every_case_of_it_does(tmp_path):
    report = tmp_path / "junit.xml"
    write_lf(report, '<testsuites><testsuite>'
                     '<testcase classname="tests.a.test_a" name="test_b[1]@g"><skipped message="no zsh"/></testcase>'
                     '<testcase classname="tests.a.test_a" name="test_c[1]"><skipped message="no zsh"/></testcase>'
                     '<testcase classname="tests.a.test_a" name="test_c[2]"/></testsuite></testsuites>')
    assert landing_suite().skipped(report) == {"tests/a/test_a.py::test_b"}


@pytest.mark.runs_scripts
def test_every_listed_test_is_defined_and_listed_once():
    order, _, caught = landing_suite().listed()
    assert caught and len(order) == len(set(order)), "a test is listed twice"


@pytest.mark.runs_scripts
def test_the_selection_takes_what_catches_most_for_each_second_and_runs_the_reddest_first(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "tools"))
    from preflight_select import RED_RUN, chosen, ordered

    seconds = {"dear": 10.0, "cheap": 1.0, "idle": 0.1, "second": 1.0}
    caught = [{"dear"}] * 20 + [{"cheap"}] * 5
    assert chosen(seconds, caught, [], 20) == ["cheap", "dear"]
    assert chosen(seconds, caught, [], 5) == ["cheap"]
    assert chosen(seconds, caught, [], 20, ["cheap"]) == ["dear"]
    reds = [{"cheap", "second"}]
    assert chosen(seconds, caught, reds, 2) == ["cheap", "second"]
    assert chosen(seconds, [{"second"}] * (RED_RUN // 2 + 6), reds, 1) == ["second"]
    red = {"dear": 0, "cheap": 1, "idle": 0, "second": 2}
    assert ordered(seconds, seconds, red) == ["second", "cheap", "dear", "idle"]


@pytest.mark.reads_repository
def test_no_part_starts_and_no_verdict_is_green_without_a_green_preflight():
    """A job whose `if:` calls no status function runs only when every job it needs succeeded; `linux`, which runs
    whatever they did, asks for the preflight's own success. The preflight's jobs are all the parts of one preflight."""
    import yaml
    jobs = yaml.safe_load((REPO / ".github/workflows/tests.yml").read_text("utf-8"))["jobs"]
    for name in ("part", "unicode-15"):
        assert "preflight" in jobs[name]["needs"], name
        assert not any(word in jobs[name]["if"] for word in ("always(", "failure(", "cancelled(")), jobs[name]["if"]
    parts = jobs["preflight"]["strategy"]["matrix"]["part"]
    assert parts == [f"{n}/{len(parts)}" for n in range(1, len(parts) + 1)], parts
    assert not jobs["preflight"].get("continue-on-error") and jobs["preflight"]["strategy"]["fail-fast"] is False
    assert "preflight" in jobs["linux"]["needs"]
    verdict = jobs["linux"]["steps"][0]
    assert verdict["env"]["PREFLIGHT"] == "${{ needs.preflight.result }}"
    assert verdict["run"].splitlines()[-1].startswith('test "$PREFLIGHT" = success && '), verdict["run"]
