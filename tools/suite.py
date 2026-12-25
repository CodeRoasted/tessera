"""The landing suite (CONTRIBUTING.md): the tests a change can break, in parallel, then the slow concurrency criteria
serially when the change touches a path that can change their outcome; and the full suite, on disk, whenever the last
one is too old or was red, so no change lands on a selection while the default branch is red.

usage: python3 tools/suite.py --base REV [--workers N] [--scratch memory|disk] [--decide] [-- PYTEST_ARGS...]
       python3 tools/suite.py --full [--workers N] [--decide] [-- PYTEST_ARGS...]
       python3 tools/suite.py --preflight [--part K/N] [--seconds N] [--changed-seconds N] [--workers N]
               [--scratch memory|disk] [--decide] [-- PYTEST_ARGS...]

`--base` is the tree the change is measured against: for a landing, the main it lands on. The changed paths are
`git diff --name-only --no-renames REV HEAD`.

The parallel half (every test not marked `slow`, under `--workers` pytest-xdist workers, `WORKERS` by default, with
`--dist worksteal`) runs what the changed paths select (`selection`):

  * every test, when a path is under `src/`, `tests/support/` or `tests/fixtures/`, is a `conftest.py` or an
    `__init__.py` under `tests/`, or is one of `EVERYTHING_FILES` (pytest's configuration, the test tools' pins, this
    script): the package, the harness and the configuration reach every test;
  * a changed `test_` file: that file;
  * any other file under `tests/`: every test file of its directory;
  * a script, a path under `tools/` or `ci/`: the tests marked `runs_scripts`, which read nothing else of the
    repository outside `src/` and `tests/`, and those marked `reads_repository`;
  * any other path (a document, the agent files, the editor extension, the action, a workflow): the tests marked
    `reads_repository`, which are every other test that reads the repository outside `src/` and `tests/`, since
    tests/support/reads.py fails any test that reads it without the mark its reads ask for.

Its scratch (`--basetemp`) is a fresh directory on the memory filesystem `MEMORY` when there is one, removed after the
run; `--scratch disk` keeps pytest's default, on disk.

The slow half runs serially: every slow criterion when the change names a path that can change the criteria's
outcome (`slow_triggers`), else the slow criteria that carry a mark the selection holds, else none. The rule:

  * anything under `src/`: the criteria start the CLI and the engine, which load the whole package;
  * `tests/support/` and `tests/fixtures/`: their harness and its fixtures;
  * every `conftest.py` and `__init__.py` under `tests/`: pytest loads each conftest on a test's path, and an
    `__init__.py` changes how its directory's modules are imported;
  * every file that is not a `test_` file in a directory holding a slow-marked file at REV or at HEAD: pytest puts
    that directory first on `sys.path`, so a module there shadows what the criteria import, the standard library's
    included;
  * `pyproject.toml`, and at the repository's root `pytest.ini`, `tox.ini`, `setup.cfg` and `conftest.py`: pytest's
    configuration (a `pytest.ini` replaces pyproject's whole table) and its root conftest; and
    `.github/test-requirements.txt`, the tools' pins;
  * any file under `tests/` that holds a `slow` mark at REV or at HEAD, so a test newly marked, or unmarked, is run.

The full run is both halves over every test, its scratch on disk, the filesystem users have; its verdict is recorded
for HEAD in `RECORD`, in the git directory every worktree of the clone shares. A `--base` run is a full run instead
when one is due (`due`): no full run is recorded on REV or on the `PERIOD_COMMITS` - 1 commits before it, the nearest
recorded one was red, or REV's commit time is `PERIOD_SECONDS` or more past its commit's. So a red full run stops
every landing that would land on a selection, until a full run is green; `--full` runs one on the commit checked
out.

The tree under test is the one the suite is run from, in every process: tests/support/world.py puts its `src/` first
on the test process's path and on the `PYTHONPATH` each process it starts inherits, and tests/conftest.py refuses a
session, before its first test, in which this process or a child would import another tree's `tessr` (on a desk, a
venv's editable install of another worktree). A run of pytest without this script, the tests workflow's, holds the
same guarantee.

The preflight (`--preflight`) is the tests that go red most, run before the rest; it proves nothing green, and it is
never recorded. It runs the linter, then, in one run of pytest:

  * the test functions that the working tree adds or changes since it left origin's default branch, `DEFAULT_BRANCH`
    (`touched`);
  * those that `PREFLIGHT` lists, in its order, the ones red in the most runs first;
  * every other test marked `reads_repository` or `runs_scripts`, by its mark (tests/support/preflight.py), but for the
    files it leaves to their part, whose tests alone would outgrow it (`LATER`, there).

A test marked `slow` is left to its own part, changed or not.

It stops at `FAILURES` failures. `--part K/N` runs one of N parts of it. The list cannot go stale in
silence: a listed test that is in by no mark, and that no file defines or that skipped, is a failure. So is a run longer than `--seconds`, as the tests workflow runs it, when it had
no changed test to pay for: the preflight has outgrown its time. `--changed-seconds`
bounds what a large branch adds: past it, a changed test that is in for no other reason is left to its part, and the
run says how many were.

Exit 0 only when every run that ran passed. `--decide` prints the decisions and the paths behind them, and runs
nothing."""
from __future__ import annotations

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TRIGGER_PREFIXES = ("src/", "tests/support/", "tests/fixtures/")
TRIGGER_FILES = ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg", "conftest.py", ".github/test-requirements.txt")
PYTEST_FILES = ("conftest.py", "__init__.py")
"""File names pytest reads in any directory under tests/ on its way to a test."""
SLOW_MARK = "pytest.mark.slow"
EVERYTHING_FILES = (*TRIGGER_FILES, "tools/suite.py")
"""The files outside `TRIGGER_PREFIXES` whose change selects every test; this script among them, since it decides what
runs."""
READS_REPOSITORY = "reads_repository"
"""The mark of the tests that read the repository outside `src/` and `tests/` (tests/support/reads.py)."""
RUNS_SCRIPTS = "runs_scripts"
"""The mark of the tests that read there the scripts of `SCRIPT_PREFIXES` alone."""
SCRIPT_PREFIXES = ("tools/", "ci/")

WORKERS = "8"
"""One per core of the desk the landings run on (8). Measured on 2026-11-19 over the parallel half of 4 438 tests:
8 workers with `worksteal` took 478 s to 543 s in three runs with the scratch in `/dev/shm`, against 933 s for 4
workers with xdist's default `load` on disk (CONTRIBUTING.md, "How long the suite takes")."""
NO_TESTS = 5
"""pytest's exit when it collects no test: a changed test file whose every test is slow, or whose every test ran with the
marked ones; or no slow criterion that carries the mark. Never forgiven for the
parallel half's marked tests, whose absence is a defect."""
MEMORY = Path("/dev/shm")
RECORD = "tessera-full-suite.json"
KEPT = 200
"""How many full runs the record keeps, the most recent: far more than a period holds, builders' runs included."""
PERIOD_COMMITS = 20
"""A landing carries one commit or more, so this many commits are this many landings at most."""
PERIOD_SECONDS = 4 * 3600
"""Read on commit times, never on the clock: a default branch that has not moved has nothing new to judge."""

PREFLIGHT = ROOT / "tools" / "preflight.tsv"
"""The preflight's tests beside those in by a mark, a function a line, `<red runs>\t<seconds>\tcaught\t<file>::<name>`,
written by tools/preflight_select.py. A line that says `marked` adds no test: it gives the place and the seconds of a
marked one that went red or is dear."""
DEFAULT_BRANCH = "refs/remotes/origin/main"
LEFT = "left to its part"
"""How the reason of a skip begins that `--changed-seconds` causes (tests/support/preflight.py)."""
FAILURES = 10
"""Of 142 red runs, 111 had this many red test functions or fewer: those show whole, and a broken build stops."""


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, encoding="utf-8", cwd=ROOT).stdout


def marked_files(rev: str) -> set[str]:
    """The files under tests/ holding a slow mark at `rev`; `git grep` exits 1 when none does."""
    run = subprocess.run(["git", "grep", "-l", "-F", SLOW_MARK, rev, "--", "tests"], capture_output=True,
                         encoding="utf-8", cwd=ROOT)
    if run.returncode not in (0, 1):
        raise SystemExit(f"suite.py: git grep failed: {run.stderr.strip()}")
    return {line.split(":", 1)[1] for line in run.stdout.splitlines()}


def slow_triggers(changed: list[str], marked: set[str]) -> list[str]:
    """The changed paths that make the slow half run, `marked` the files holding a slow mark at REV or at HEAD."""
    beside = {path.rpartition("/")[0] for path in marked}

    def matches(path: str) -> bool:
        directory, _, name = path.rpartition("/")
        return (path.startswith(TRIGGER_PREFIXES) or path in TRIGGER_FILES or path in marked
                or (path.startswith("tests/") and name in PYTEST_FILES)
                or (directory in beside and not name.startswith("test_")))

    return [path for path in changed if matches(path)]


@dataclass
class Selection:
    """What the parallel half runs: every test (`everything`), or the tests that carry one of `marks` and the test
    files `files`; `why` names the rule each changed path met."""
    everything: bool = False
    marks: tuple[str, ...] = ()
    files: list[str] = field(default_factory=list)
    why: dict[str, str] = field(default_factory=dict)


def selection(changed: list[str], test_files: list[str]) -> Selection:
    """The parallel half's selection for the `changed` paths, `test_files` the `test_` files of HEAD's tree."""
    chosen = Selection()
    files: set[str] = set()
    for path in changed:
        directory, _, name = path.rpartition("/")
        if (path.startswith(TRIGGER_PREFIXES) or path in EVERYTHING_FILES
                or (path.startswith("tests/") and name in PYTEST_FILES)):
            chosen.everything = True
            chosen.why[path] = "every test"
        elif path.startswith("tests/") and name.startswith("test_") and name.endswith(".py"):
            files.update([path] if path in test_files else [])
            chosen.why[path] = "itself" if path in test_files else "nothing: it is deleted"
        elif path.startswith("tests/"):
            beside = [test for test in test_files if test.startswith(f"{directory}/")]
            files.update(beside)
            chosen.why[path] = f"the {len(beside)} test files under {directory}/"
        else:
            marks = (READS_REPOSITORY, RUNS_SCRIPTS) if path.startswith(SCRIPT_PREFIXES) else (READS_REPOSITORY,)
            chosen.marks = max(chosen.marks, marks, key=len)
            chosen.why[path] = f"the tests marked {' or '.join(marks)}"
    if chosen.everything:
        files, chosen.marks = set(), ()
    chosen.files = sorted(files)
    return chosen


def due(runs: dict[str, str], base: str) -> str | None:
    """Why the full run is due before a change lands on `base`, `runs` the recorded verdicts by commit; None when the
    nearest recorded run in `base`'s history, within `PERIOD_COMMITS` commits of it, still stands. A run on a commit
    that never reached the default branch (a builder's, a landing that stopped) is in no base's history, so it counts
    for nothing."""
    history = git("rev-list", f"--max-count={PERIOD_COMMITS}", base).split()
    since = next((index for index, commit in enumerate(history) if commit in runs), None)
    if since is None:
        return f"no full run is recorded on {base[:12]} or on the {PERIOD_COMMITS - 1} commits before it"
    commit = history[since]
    seconds = int(git("show", "-s", "--format=%ct", base)) - int(git("show", "-s", "--format=%ct", commit))
    return overdue(commit, runs[commit], seconds)


def overdue(commit: str, verdict: str, seconds: int) -> str | None:
    """Why a full run is due, the nearest recorded one at `commit` with `verdict`, `seconds` of commit time before the
    base; None when it still stands."""
    if verdict != "green":
        return f"the last full run, at {commit[:12]}, was red: landings stop until a full run is green"
    if seconds >= PERIOD_SECONDS:
        return (f"{seconds // 3600} h {seconds % 3600 // 60} min of commits separate the base from the last full run, "
                f"at {commit[:12]} (the period is {PERIOD_SECONDS // 3600} h)")
    return None


def record_path() -> Path:
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()) / RECORD


def read_runs() -> dict[str, str]:
    """The recorded verdicts of full runs, by commit; none when nothing is recorded."""
    try:
        return json.loads(record_path().read_text("utf-8"))
    except FileNotFoundError:
        return {}


def write_run(commit: str, verdict: str) -> None:
    """`verdict` recorded for `commit`, the last `KEPT` runs kept, written whole by a rename: two runs that write at
    once keep one of the two, and the other's landing then runs the full suite once more."""
    runs = read_runs()
    runs.pop(commit, None)
    runs[commit] = verdict
    runs = dict(list(runs.items())[-KEPT:])
    path = record_path()
    written = path.with_name(f"{RECORD}.{os.getpid()}")
    written.write_text(json.dumps(runs, indent=0) + "\n", "utf-8")
    os.replace(written, path)


def pytest(args: list[str], *more: str) -> int:
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args, *more], cwd=ROOT).returncode


def parallel(args: list[str], workers: str, scratch: str, *more: str) -> int:
    """The parallel half over `more`, its scratch on the memory filesystem when `scratch` asks for it and one exists."""
    distributed = ["-n", workers, "--dist", "worksteal"]
    if scratch != "memory" or not MEMORY.is_dir() or not os.access(MEMORY, os.W_OK):
        return pytest(args, *distributed, *more)
    base = tempfile.mkdtemp(prefix="tessera-suite-", dir=MEMORY)
    try:
        return pytest(args, *distributed, f"--basetemp={base}/run", *more)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def full(args: list[str], workers: str, head: str) -> int:
    """Both halves over every test, on disk; the verdict recorded for `head`."""
    status = parallel(args, workers, "disk", "-m", "not slow")
    status = pytest(args, "-m", "slow") or status
    verdict = "green" if status == 0 else "red"
    write_run(head, verdict)
    print(f"suite.py: full run at {head[:12]}: {verdict}, recorded in {record_path()}", flush=True)
    return status


def function_of(nodeid: str) -> str:
    return nodeid.partition("[")[0]


def defined(path: str, source: str) -> dict[str, str]:
    """The test functions that `source`, the text of `path`, defines, as `<path>::<name>`, each with its own text, its
    decorators included."""
    lines = source.splitlines()
    found = {}
    for node in ast.parse(source, path).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            first = min([node.lineno, *(each.lineno for each in node.decorator_list)])
            found[f"{path}::{node.name}"] = "\n".join(lines[first - 1:node.end_lineno])
    return found


def touched(base: str) -> list[str]:
    """The test functions of the working tree whose text is not the one they have at `base`, or that `base` lacks."""
    names = [*git("diff", "--name-only", "--no-renames", "--diff-filter=d", "-z", base, "--", "tests").split("\0"),
             *git("ls-files", "--others", "--exclude-standard", "-z", "--", "tests").split("\0")]
    held = set(git("ls-tree", "-r", "--name-only", "-z", base, "--", "tests").split("\0"))
    found = []
    for path in sorted(set(names)):
        name = path.rpartition("/")[2]
        if name.startswith("test_") and name.endswith(".py"):
            before = defined(path, git("show", f"{base}:{path}")) if path in held else {}
            now = defined(path, (ROOT / path).read_text("utf-8"))
            found += [test for test, text in now.items() if before.get(test) != text]
    return found


def listed() -> tuple[list[str], dict[str, float], set[str]]:
    """The tests of `PREFLIGHT` in its order, the seconds of each, and those in by no mark; refused when no file defines
    one of these any more. A marked test that is gone only loses its line's place."""
    rows = [line.split("\t") for line in PREFLIGHT.read_text("utf-8").splitlines()]
    caught = {test for _, _, why, test in rows if why != "marked"}
    here: set[str] = set()
    for path in {test.partition("::")[0] for test in caught}:
        if (ROOT / path).is_file():
            here |= set(defined(path, (ROOT / path).read_text("utf-8")))
    if gone := sorted(caught - here):
        raise SystemExit("suite.py: tools/preflight.tsv lists tests that no file defines: " + ", ".join(gone)
                         + "\n  next: write each one's new name on its line, or delete the line of a test that is gone")
    return [row[3] for row in rows], {row[3]: float(row[1]) for row in rows}, caught


def left(report: Path) -> int:
    """The tests of a JUnit report that `--changed-seconds` left to their parts."""
    return sum(LEFT in (skip.get("message") or "") for skip in ElementTree.parse(report).getroot().iter("skipped"))


def skipped(report: Path) -> set[str]:
    """The test functions of a JUnit report that skipped, every case of them."""
    ran, skips = set(), set()
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        name = function_of(case.get("name")).partition("@")[0]  # `@<group>`: pytest-xdist's, under `loadgroup`
        (ran if case.find("skipped") is None else skips).add(f"{case.get('classname').replace('.', '/')}.py::{name}")
    return skips - ran


def preflight(args: list[str], workers: str, scratch: str, seconds: float | None, part: str, decide: bool,
              changed_seconds: float | None = None) -> int:
    began = time.time()
    order, took, caught = listed()
    base = git("merge-base", "HEAD", DEFAULT_BRANCH).strip()
    changed = touched(base)
    order = [*changed, *(test for test in order if test not in set(changed))]
    print(f"suite.py: preflight, part {part}: {len(changed)} test functions changed since {base[:12]}, then those of "
          f"tools/preflight.tsv and every test marked {READS_REPOSITORY} or {RUNS_SCRIPTS}", flush=True)
    if decide:
        print("\n".join(order))
        return 0
    status = subprocess.run([sys.executable, "-m", "ruff", "check", "--no-cache", "src", "tests", "tools", "ci"],
                            cwd=ROOT).returncode
    # The files that can hold one of these tests: a mark is written in the file of its test.
    files = {test.partition("::")[0] for test in [*changed, *caught]}
    files |= {path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("test_*.py")
              if any(mark in path.read_text("utf-8") for mark in (READS_REPOSITORY, RUNS_SCRIPTS))}
    idle: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="tessera-preflight-") as folder:
        plan = Path(folder) / "plan.json"
        plan.write_text(json.dumps({"named": sorted(caught), "changed": changed, "order": order, "seconds": took}), "utf-8")
        common = ["--preflight", str(plan), "--preflight-part", part, "--maxfail", str(FAILURES), "-rfE",
                  "--durations=15"]
        if changed_seconds is not None:
            common += ["--preflight-changed", str(changed_seconds)]
        report = Path(folder) / "junit.xml"
        # The workers take the tests in the order given, where `worksteal` cuts it in slices.
        beside = parallel(args, workers, scratch, *common, "--dist", "loadgroup", "--no-loadscope-reorder",
                          "-m", "not slow", f"--junitxml={report}", *sorted(files))
        status = status or beside
        idle = skipped(report) & caught if report.exists() else set()
        later = left(report) if report.exists() else 0
    if later:
        print(f"suite.py: this branch changes more tests than the preflight has time for: after {changed_seconds:.0f} s, "
              f"{later} of them were left to the parts of a run of every test (one of `marks: slow` holds none)", flush=True)
    if idle:
        print("suite.py: tools/preflight.tsv lists tests that skip here, and prove nothing: " + ", ".join(sorted(idle))
              + "\n  next: delete their lines", flush=True)
    spent = time.time() - began
    grown = seconds is not None and spent > seconds and not changed
    if grown:
        print(f"suite.py: the preflight has outgrown its {seconds:.0f} s\n  next: make tools/preflight.tsv again with "
              "tools/preflight_select.py, or shorten the dearest tests above", flush=True)
    status = status or int(bool(idle) or grown)
    print(f"suite.py: preflight, part {part}: {'green' if status == 0 else 'red'} in {spent:.0f} s", flush=True)
    return status


def main() -> int:
    parser = argparse.ArgumentParser(prog="suite.py")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--changed-seconds", type=float)
    parser.add_argument("--workers", default=WORKERS)
    parser.add_argument("--scratch", choices=("memory", "disk"), default="memory")
    parser.add_argument("--decide", action="store_true")
    parser.add_argument("pytest_args", nargs="*")
    args = parser.parse_args()
    if args.preflight:
        return preflight(args.pytest_args, args.workers, args.scratch, args.seconds, args.part, args.decide,
                         args.changed_seconds)
    head = git("rev-parse", "--verify", "HEAD^{commit}").strip()
    if args.full:
        print(f"suite.py: full run at {head[:12]}, on disk", flush=True)
        return 0 if args.decide else full(args.pytest_args, args.workers, head)

    base = git("rev-parse", "--verify", f"{args.base}^{{commit}}").strip()
    reason = due(read_runs(), base)
    if reason is not None:
        print(f"suite.py: full run, on disk, instead of a selection: {reason}", flush=True)
        return 0 if args.decide else full(args.pytest_args, args.workers, head)

    changed = git("diff", "--name-only", "--no-renames", base, "HEAD").splitlines()
    tests = [path for path in git("ls-files", "--", "tests").splitlines()
             if path.rpartition("/")[2].startswith("test_") and path.endswith(".py")]
    chosen = selection(changed, tests)
    found = slow_triggers(changed, marked_files(base) | marked_files("HEAD"))
    for path, rule in chosen.why.items():
        print(f"suite.py: {path} selects {rule}", flush=True)
    marked = " or ".join(chosen.marks)
    runs = ("every test" if chosen.everything else
            " and ".join(filter(None, [f"the tests marked {marked}" if marked else "",
                                       f"{len(chosen.files)} test files" if chosen.files else ""])) or "nothing")
    print(f"suite.py: parallel half runs {runs} since {args.base}", flush=True)
    shown = ", ".join(found[:10]) + (f" and {len(found) - 10} more" if len(found) > 10 else "")
    ran = "run" if found else f"marked {marked} run" if marked else "skipped"
    print(f"suite.py: slow criteria {ran}: "
          f"{len(found)} changed path(s) the rule matches since {args.base}{': ' + shown if found else ''}", flush=True)
    if args.decide:
        return 0

    status = 0
    if chosen.everything:
        status = parallel(args.pytest_args, args.workers, args.scratch, "-m", "not slow")
    if marked:
        status = parallel(args.pytest_args, args.workers, args.scratch, "-m", f"({marked}) and not slow")
    if chosen.files:
        alone = "not slow" + (f" and not ({marked})" if marked else "")
        files = parallel(args.pytest_args, args.workers, args.scratch, "-m", alone, *chosen.files)
        status = status or (0 if files == NO_TESTS else files)
    if found:
        status = pytest(args.pytest_args, "-m", "slow") or status
    elif marked:
        slow = pytest(args.pytest_args, "-m", f"slow and ({marked})")
        status = status or (0 if slow == NO_TESTS else slow)
    return status


if __name__ == "__main__":
    sys.exit(main())
