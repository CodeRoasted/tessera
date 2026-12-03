"""Proof of the suite's git sandbox (`sandboxed_process` and `world` in tests/conftest.py): no git the test process runs
reads its launcher's git configuration. Each case runs a pytest of its own, with the suite's conftest (`-p conftest`),
over a file of probes, launched from an environment that carries one hostile vector: a global configuration (under
`HOME`, under `XDG_CONFIG_HOME`, named by `GIT_CONFIG_GLOBAL`, or given by `GIT_CONFIG_COUNT`) whose excludes file
hides every `.md` file, as a developer's `core.excludesFile` or a CI job's `GIT_CONFIG_COUNT` header would; the `HOME`
and `XDG_CONFIG_HOME` vectors also hold git's default excludes file there. A probe runs git in the test process
(`subprocess` with the inherited environment) in a module-scoped fixture, in a test without `world` and in a test with
one: each expects a new `notes.md` listed as untracked, and the one with a world reads a value the test wrote to the
world's own global configuration. Every vector runs serially; all four at once also run on one
pytest-xdist worker, whose process the sandbox must reach too.

Determinism: the probes read only git's answers about files they write; no clock, no network, no randomness. The inner
run's temporary directories live under this test's own (`--basetemp`), so it never prunes the outer run's."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.world import REPO, WINDOWS_ENVIRONMENT, write_lf

PROBES = '''\
import os
import subprocess

import pytest


def untracked(repo):
    """What `git ls-files --others --exclude-standard` lists in a new repository at `repo` holding `notes.md`."""
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (repo / "notes.md").write_bytes(b"# Notes\\n")
    return subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=repo, check=True,
                          capture_output=True, encoding="utf-8").stdout


@pytest.fixture(scope="module")
def listed_by_a_module_fixture(tmp_path_factory):
    return untracked(tmp_path_factory.mktemp("module"))


def test_a_module_fixture_git_sees_the_sandbox(listed_by_a_module_fixture):
    assert listed_by_a_module_fixture == "notes.md\\n"


def test_a_test_without_a_world_runs_git_in_the_sandbox(tmp_path):
    assert untracked(tmp_path / "repo") == "notes.md\\n"


def test_a_test_with_a_world_runs_git_in_the_world_s_configuration(world):
    assert untracked(world.root / "repo") == "notes.md\\n"
    world.git(world.root, "config", "--global", "probe.reader", "the world")
    read = subprocess.run(["git", "config", "--get", "probe.reader"], capture_output=True, encoding="utf-8").stdout
    assert read == "the world\\n"


def test_the_launcher_s_environment_is_kept_apart(launcher_environment):
    assert launcher_environment.get("GIT_TERMINAL_PROMPT") == "0"
    assert "GIT_TERMINAL_PROMPT" not in os.environ
'''

PROBE_COUNT = 4

HOSTILE_CONFIG = "[core]\n\texcludesFile = {ignore}\n"


def hostile(root: Path, vector: str) -> dict[str, str]:
    """The variables of a launcher whose git configuration, by `vector`, hides `*.md`."""
    ignore = root / "hostile-ignore"
    write_lf(ignore, "*.md\n")
    config = HOSTILE_CONFIG.format(ignore=ignore.as_posix())
    if vector == "home":
        write_lf(root / "home/.gitconfig", config)
        (root / "home/.config/git").mkdir(parents=True)
        write_lf(root / "home/.config/git/ignore", "*.md\n")
        return {}
    if vector == "xdg":
        (root / "xdg/git").mkdir(parents=True)
        write_lf(root / "xdg/git/ignore", "*.md\n")
        write_lf(root / "xdg/git/config", config)
        return {"XDG_CONFIG_HOME": str(root / "xdg")}
    if vector == "global":
        write_lf(root / "global.gitconfig", config)
        return {"GIT_CONFIG_GLOBAL": str(root / "global.gitconfig")}
    assert vector == "count", vector
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile", "GIT_CONFIG_VALUE_0": str(ignore)}


VECTORS = ("home", "xdg", "global", "count")


@pytest.mark.parametrize(("vectors", "workers"), [*(((vector,), []) for vector in VECTORS), (VECTORS, ["-n", "1"])],
                         ids=[*VECTORS, "all-on-an-xdist-worker"])
def test_no_test_process_git_reads_the_launcher_s_configuration(tmp_path: Path, vectors, workers):
    run = tmp_path / "run"
    run.mkdir()
    write_lf(run / "pytest.ini", "[pytest]\n")
    write_lf(run / "test_probes.py", PROBES)
    launcher = tmp_path / "launcher"
    (launcher / "home").mkdir(parents=True)
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO / "tests"), "LANG": "C.UTF-8", "PYTHONUTF8": "1",
           "HOME": str(launcher / "home"), "GIT_TERMINAL_PROMPT": "0",
           **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
    for vector in vectors:
        env.update(hostile(launcher, vector))
    proc = subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", "-p", "no:cacheprovider", *workers,
                           f"--basetemp={tmp_path / 'basetemp'}", "test_probes.py"],
                          cwd=run, env=env, capture_output=True, encoding="utf-8", timeout=300)
    assert proc.returncode == 0 and f"{PROBE_COUNT} passed" in proc.stdout, f"exit {proc.returncode}\n{proc.stdout}" \
                                                                             f"{proc.stderr}"
