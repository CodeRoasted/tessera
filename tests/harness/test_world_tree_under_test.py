"""Proof that the suite tests the tree it is run from (`TREE_UNDER_TEST` in tests/support/world.py, checked by
`pytest_sessionstart` in tests/conftest.py): the test process and every process it starts import `tessr` from this
tree's `src/`, and a session where either would import another tree's refuses before its first test.

Each case runs a pytest of its own, with the suite's conftest (`-p conftest`), over one probe that reads which `tessr`
the test process and a child it starts import, from a launcher whose `sitecustomize` puts a foreign copy of the package
on the interpreter's path in one of three ways:

  * `site-packages`: just before the interpreter's site directories, as an install there does (a desk venv's editable
    install of another worktree, measured 2026-11-05): `PYTHONPATH` outranks it, so a session that hands its children
    the tree's `src/` runs them on the tree, and the probe passes;
  * `first-in-every-process`: first on every process's path, outranking `PYTHONPATH`: the test process still imports the
    tree (the conftest puts `src/` first before it imports the package), a child would not, and the session refuses;
  * `imported-before-the-suite`: first, and imported before the conftest loads: the test process itself holds the
    foreign build, and the session refuses.

Determinism: the probe reads only the file a module was imported from; no clock, no network, no randomness. The inner
run's temporary directories live under this test's own (`--basetemp`)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.world import REPO, SRC, WINDOWS_ENVIRONMENT, package_copy, write_lf, write_sitecustomize

PROBE = '''\
import subprocess
import sys
from pathlib import Path

import tessr

from support.world import SRC

TREE = (SRC / "tessr" / "__init__.py").resolve()


def test_the_test_process_and_its_child_import_the_tree(tmp_path):
    assert Path(tessr.__file__).resolve() == TREE, tessr.__file__
    child = subprocess.run([sys.executable, "-c", "import tessr; print(tessr.__file__)"], cwd=tmp_path,
                           capture_output=True, encoding="utf-8")
    assert child.returncode == 0, child.stderr
    assert Path(child.stdout.strip()).resolve() == TREE, child.stdout
'''

SITECUSTOMIZE = '''\
import site
import sys

FOREIGN = {foreign!r}
SITE = {{*site.getsitepackages(), site.getusersitepackages()}}
if {where!r} == "site-packages":
    sys.path.insert(next((index for index, entry in enumerate(sys.path) if entry in SITE), len(sys.path)), FOREIGN)
else:
    sys.path.insert(0, FOREIGN)
if {where!r} == "imported-before-the-suite":
    import tessr
'''

REFUSED = {"first-in-every-process": "a process this session starts", "imported-before-the-suite": "this process"}


def inner_run(tmp_path: Path, where: str) -> subprocess.CompletedProcess:
    """The suite's conftest over the probe, launched with `where`'s foreign `tessr` and no `src/` on `PYTHONPATH`."""
    foreign = package_copy(tmp_path / "foreign")
    shim = tmp_path / "shim"
    shim.mkdir()
    write_sitecustomize(shim, SITECUSTOMIZE.format(foreign=str(foreign), where=where))
    run = tmp_path / "run"
    run.mkdir()
    write_lf(run / "pytest.ini", "[pytest]\n")
    write_lf(run / "test_probe.py", PROBE)
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(shim), str(REPO / "tests")]),
           "LANG": "C.UTF-8", "PYTHONUTF8": "1", "HOME": str(tmp_path), "GIT_TERMINAL_PROMPT": "0",
           **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", "-p", "no:cacheprovider",
                           f"--basetemp={tmp_path / 'basetemp'}", "test_probe.py"],
                          cwd=run, env=env, capture_output=True, encoding="utf-8", timeout=300)


def test_an_install_on_the_interpreter_s_site_path_does_not_reach_a_test_or_its_child(tmp_path: Path):
    proc = inner_run(tmp_path, "site-packages")
    assert proc.returncode == 0 and "1 passed" in proc.stdout, f"exit {proc.returncode}\n{proc.stdout}{proc.stderr}"


@pytest.mark.parametrize("where", sorted(REFUSED))
def test_a_session_that_would_import_another_tree_refuses_before_its_first_test(tmp_path: Path, where: str):
    proc = inner_run(tmp_path, where)
    out = proc.stdout + proc.stderr
    foreign = str((tmp_path / "foreign/src/tessr/__init__.py").resolve())
    assert proc.returncode == pytest.ExitCode.USAGE_ERROR, f"exit {proc.returncode}\n{out}"
    assert "passed" not in proc.stdout and "failed" not in proc.stdout, out
    assert foreign in out and str(SRC) in out and REFUSED[where] in out, out
