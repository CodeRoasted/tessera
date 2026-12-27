"""Proof of support.reads, the audit that keeps the `reads_repository` mark true: a planted test that reads a document
of this repository, runs git in it, or uses a wider fixture that read it, fails unmarked and passes marked; a test that
reads only `src/`, `tests/`, its own scratch or an earlier build passes unmarked; one that runs a script asks for the
mark of the scripts, and that mark excuses no document. Each runs a pytest of its own over a file of planted
tests, with the audit loaded as the suite loads it (`-p support.reads`), serially and on one pytest-xdist worker.

The planted tests read this repository's own files, which is what the audit judges; what they read is never asserted
on, and a read that finds no file is still a read (the audit sees the `open` before it fails), so no change to a
document changes these outcomes. Determinism: no clock, no randomness; the inner run's outcome is its report's
lines."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from support import reads
from support.landing import landing_suite
from support.world import COMMAND_SECONDS, REPO, windows_environment, write_lf

PLANTED = '''\
import contextlib
import importlib.util
import os
import shutil
import subprocess
import sys

import pytest

from support.reads import REPO, of_past_sources


def read_a_document():
    with contextlib.suppress(OSError):
        (REPO / "docs" / "tasks.md").read_bytes()


def test_reads_a_document_unmarked():
    read_a_document()


@pytest.mark.reads_repository
def test_reads_a_document_marked():
    read_a_document()


def test_runs_a_script_unmarked(tmp_path):
    subprocess.run([sys.executable, "-c", "pass", str(REPO / "tools" / "cut.py")], cwd=tmp_path)


@pytest.mark.runs_scripts
def test_runs_a_script_marked_for_scripts(tmp_path):
    subprocess.run([sys.executable, "-c", "pass", str(REPO / "ci" / "clone.sh")], cwd=tmp_path)


@pytest.mark.reads_repository
def test_runs_a_script_marked_for_documents(tmp_path):
    subprocess.run([sys.executable, "-c", "pass", str(REPO / "tools" / "cut.py")], cwd=tmp_path)


@pytest.mark.runs_scripts
def test_runs_a_script_on_a_document_marked_for_scripts(tmp_path):
    subprocess.run([sys.executable, "-c", "pass", str(REPO / "tools" / "cut.py"), str(REPO / "docs" / "tasks.md")],
                   cwd=tmp_path)


def test_takes_past_sources_out_of_the_history_unmarked():
    with of_past_sources():
        subprocess.run(["git", "show", "HEAD:src/tessr/__init__.py"], cwd=REPO, capture_output=True)


def test_reads_a_document_after_past_sources_unmarked():
    with of_past_sources():
        pass
    read_a_document()


def test_runs_git_in_the_repository_unmarked():
    subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True)


def test_runs_git_on_the_repository_from_elsewhere_unmarked(tmp_path):
    subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], cwd=tmp_path, capture_output=True)


def test_reads_only_src_tests_and_its_scratch_unmarked(tmp_path):
    (REPO / "src" / "tessr" / "__init__.py").read_bytes()
    (REPO / "tests" / "conftest.py").read_bytes()
    (tmp_path / "own").write_text("x")
    subprocess.run(["git", "init", "-q", str(tmp_path / "clone")], cwd=tmp_path, capture_output=True)


def test_names_a_document_in_a_child_s_arguments_unmarked(tmp_path):
    subprocess.run([sys.executable, "-c", "pass", str(REPO / "docs" / "tasks.md")], cwd=tmp_path)


def from_the_folder(folder, name, by_open):
    """`name` opened from the descriptor of `folder`, by `os.open` or by `open` and its opener."""
    top = os.open(folder, os.O_RDONLY)
    try:
        with contextlib.suppress(OSError):
            if by_open:
                open(name, "rb", opener=lambda name, flags: os.open(name, flags, dir_fd=top)).close()
            else:
                os.close(os.open(name, os.O_RDONLY, dir_fd=top))
    finally:
        os.close(top)


FROM_A_FOLDER = pytest.mark.skipif(os.name == "nt", reason="Windows names no file from an open folder")


@FROM_A_FOLDER
@pytest.mark.parametrize("by_open", [False, True])
def test_opens_the_documents_from_a_folder_unmarked(tmp_path, monkeypatch, by_open):
    monkeypatch.chdir(tmp_path)
    from_the_folder(REPO / "src", "../docs", by_open)


@FROM_A_FOLDER
@pytest.mark.parametrize("by_open", [False, True])
def test_opens_a_document_from_a_folder_with_its_working_directory_there_unmarked(monkeypatch, by_open):
    monkeypatch.chdir(REPO / "src")
    from_the_folder(REPO / "tests", "../docs/tasks.md", by_open)


@FROM_A_FOLDER
@pytest.mark.parametrize("by_open", [False, True])
def test_opens_its_own_docs_from_a_folder_unmarked(tmp_path, monkeypatch, by_open):
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("own")
    monkeypatch.chdir(REPO)
    for name in ("docs", "README.md"):
        from_the_folder(tmp_path, name, by_open)


@FROM_A_FOLDER
def test_opens_a_document_then_its_own_of_that_name_from_a_folder_unmarked(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text("own")
    monkeypatch.chdir(REPO)
    open("README.md", "rb").close()
    from_the_folder(tmp_path, "README.md", True)


def test_imports_lists_and_removes_from_within_the_repository_reading_nothing_unmarked(tmp_path, monkeypatch):
    for name in ("docs", ".git"):
        (tmp_path / "tree" / name).mkdir(parents=True)
    monkeypatch.chdir(REPO)
    monkeypatch.syspath_prepend(str(REPO))
    importlib.invalidate_caches()
    assert importlib.util.find_spec("no_module_of_this_name") is None, "the import system lists the repository"
    subprocess.run([sys.executable, "-c", "pass"])
    subprocess.run(["git", "--version"], capture_output=True)
    shutil.rmtree(tmp_path / "tree")


@pytest.fixture(scope="module")
def documents():
    return sorted(path.name for path in (REPO / "docs").iterdir())


def test_uses_a_module_fixture_that_read_first_unmarked(documents):
    pass


def test_uses_a_module_fixture_that_read_second_unmarked(documents):
    pass
'''

UNMARKED_READERS = {
    "test_reads_a_document_unmarked": f"opened {REPO / 'docs' / 'tasks.md'}",
    "test_runs_a_script_on_a_document_marked_for_scripts": f"which names {REPO / 'docs' / 'tasks.md'}",
    "test_reads_a_document_after_past_sources_unmarked": f"opened {REPO / 'docs' / 'tasks.md'}",
    "test_runs_git_in_the_repository_unmarked": f"ran `git rev-parse HEAD` in {REPO}",
    "test_runs_git_on_the_repository_from_elsewhere_unmarked": f"ran `git -C {REPO} rev-parse HEAD`",
    "test_names_a_document_in_a_child_s_arguments_unmarked": f"which names {REPO / 'docs' / 'tasks.md'}",
    "test_uses_a_module_fixture_that_read_first_unmarked": f"through its fixture `documents`, listed {REPO / 'docs'}",
    "test_uses_a_module_fixture_that_read_second_unmarked": f"through its fixture `documents`, listed {REPO / 'docs'}",
}
if os.name != "nt":
    UNMARKED_READERS |= {
        **{f"test_opens_the_documents_from_a_folder_unmarked[{by_open}]": f"It opened {REPO / 'docs'}"
           for by_open in (False, True)},
        **{f"test_opens_a_document_from_a_folder_with_its_working_directory_there_unmarked[{by_open}]":
           f"opened {REPO / 'docs' / 'tasks.md'}" for by_open in (False, True)},
        "test_opens_a_document_then_its_own_of_that_name_from_a_folder_unmarked": f"opened {REPO / 'README.md'}"}
UNMARKED_RUNNER = "test_runs_a_script_unmarked"
PASSING = {"test_reads_a_document_marked", "test_runs_a_script_marked_for_scripts",
           "test_runs_a_script_marked_for_documents", "test_takes_past_sources_out_of_the_history_unmarked",
           "test_reads_only_src_tests_and_its_scratch_unmarked",
           "test_imports_lists_and_removes_from_within_the_repository_reading_nothing_unmarked"}
if os.name != "nt":
    PASSING |= {f"test_opens_its_own_docs_from_a_folder_unmarked[{by_open}]" for by_open in (False, True)}
SKIPPED = "" if os.name != "nt" else "7 skipped, "


@pytest.mark.parametrize("workers", [[], ["-n", "1"]], ids=["serial", "xdist"])
def test_an_unmarked_test_that_reads_the_repository_fails_and_a_marked_one_passes(tmp_path: Path, workers):
    write_lf(tmp_path / "pytest.ini", "[pytest]\n")
    write_lf(tmp_path / "test_planted.py", PLANTED)
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(REPO / "tests"), str(REPO / "src")]),
           "LANG": "C.UTF-8", "PYTHONUTF8": "1",
           **windows_environment()}
    run = subprocess.run([sys.executable, "-m", "pytest", "-p", "support.reads", "-p", "no:cacheprovider", *workers, "test_planted.py"],
                         cwd=tmp_path, env=env, capture_output=True, encoding="utf-8", timeout=COMMAND_SECONDS)
    output = run.stdout + run.stderr
    assert run.returncode == 1, output
    wanted = {**{name: ("reads_repository", read) for name, read in UNMARKED_READERS.items()},
              UNMARKED_RUNNER: ("runs_scripts", f"which names {REPO / 'tools' / 'cut.py'}")}
    for name, (mark, read) in wanted.items():
        failure = next((line for line in output.splitlines()
                        if line.startswith(f"test_planted.py::{name} reads this repository")), None)
        assert failure is not None, f"{name} did not fail: {output}"
        assert f"is not marked `@pytest.mark.{mark}`" in failure and read in failure, failure
    for name in PASSING:
        assert f"test_planted.py::{name} reads" not in output, output
    assert f"{len(PASSING) + len(wanted)} passed, {SKIPPED}{len(wanted)} errors" in output, output


@pytest.mark.parametrize("named", [True, False], ids=["a-system-that-does", "one-that-does-not"])
def test_the_audit_says_that_the_system_names_a_file_from_an_open_folder_only_where_it_does(named):
    """The product asks `os.supports_dir_fd` which way to write a file: told wrongly, it takes one that the system lacks."""
    ask = (f"import os; (os.supports_dir_fd.{'add' if named else 'discard'})(os.open); from support import reads; "
           "reads.pytest_configure(type('Config', (), {'addinivalue_line': print})); print(os.open in os.supports_dir_fd)")
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(REPO / "tests"), str(REPO / "src")]),
           **windows_environment()}
    run = subprocess.run([sys.executable, "-c", ask], env=env, capture_output=True, encoding="utf-8", timeout=COMMAND_SECONDS)
    assert (run.returncode, run.stdout.splitlines()[-1:]) == (0, [str(named)]), run


def test_the_audit_exempts_exactly_what_selects_every_test():
    """A path the audit does not charge must select every test at a landing, or a change to it would run none of the
    tests that read it."""
    suite = landing_suite()
    assert reads.EXEMPT == {prefix.split("/")[0] for prefix in suite.TRIGGER_PREFIXES}
    assert all(prefix.startswith(("src/", "tests/")) for prefix in suite.TRIGGER_PREFIXES)
    assert reads.EXEMPT_FILES == set(suite.EVERYTHING_FILES)
    assert {f"{top}/" for top in reads.SCRIPTS} == set(suite.SCRIPT_PREFIXES)
    assert (reads.MARK, reads.SCRIPTS_MARK) == (suite.READS_REPOSITORY, suite.RUNS_SCRIPTS)


def test_the_suite_runs_the_audit(pytestconfig):
    """The suite's conftest loads the audit the runs above load with `-p`."""
    assert pytestconfig.pluginmanager.get_plugin("support.reads") is reads


ARGUMENT_LISTS = [
    ["git", "rev-parse", "HEAD"],
    ["C:\\Program Files\\Git\\cmd\\git.exe", "-C", "C:\\a b\\repo", "status"],
    ["python", "-c", 'print("a b")', ""],
    ["sh", "-c", 'echo "x\\" y"', "a\\\\b", "tail\\", "two tails\\\\", "\t"],
]


@pytest.mark.parametrize("argv", ARGUMENT_LISTS, ids=["plain", "spaces", "quotes-and-empty", "backslashes"])
def test_a_windows_command_line_splits_back_into_the_arguments_it_was_written_from(argv):
    """Windows' `subprocess.Popen` audits `subprocess.list2cmdline(argv)`, one string: the audit's split is its
    inverse."""
    assert reads.windows_arguments(subprocess.list2cmdline(argv)) == argv


def _audited_command_line(argv: list[str], cwd: str | None) -> list[str]:
    """What the audit records of a process started with `argv` in `cwd` as Windows' `subprocess.Popen` audits it: its
    command line, one string."""
    with reads._Recording([]) as found:
        sys.audit("subprocess.Popen", None, subprocess.list2cmdline(argv), cwd, None)
    return found


def test_a_windows_command_line_is_judged_on_its_arguments(tmp_path, monkeypatch):
    """A process left in the repository is judged by its program, a document named among its arguments is named alone,
    and a process that reads nothing is no read, whether its arguments come as a list or as a command line."""
    monkeypatch.chdir(REPO)
    document = str(REPO / "docs" / "tasks.md")
    assert _audited_command_line([sys.executable, "-m", "tessr", "status"], None) == [
        f"ran `{sys.executable} -m tessr status` in {REPO}"]
    assert _audited_command_line(["sh", "-c", "exit 0"], None) == []
    assert _audited_command_line([sys.executable, "-c", "pass", document], str(tmp_path)) == [
        f"ran `{sys.executable} -c pass {document}`, which names {document}"]
