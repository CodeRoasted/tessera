"""The CI entry point's `install` phase, which prints the build this package's `wire` module computes, refuses a Python
the package cannot run on, by comparing the version it finds."""

from __future__ import annotations

import os
import subprocess

import pytest

from support.world import REPO, command_shim, git_shell, path_first

PRETENDS = """\
import sys
sys.version_info = {version}
if sys.argv[1] != "-c":
    sys.exit("the phase went on to: " + " ".join(sys.argv[1:]))
exec(sys.argv[2])
"""


@pytest.mark.reads_repository
@pytest.mark.parametrize("version, refused", [((3, 9, 0), True), ((3, 11, 9), True), ((3, 12, 0), False)],
                         ids=["3.9.0", "3.11.9", "3.12.0"])
def test_the_action_installs_nothing_with_a_python_before_3_12_and_goes_on_with_3_12(world, version, refused):
    # refs: AC-117
    name = "python" if os.name == "nt" else "python3"
    shim = world.root / "shim"
    command_shim(shim, name, PRETENDS.format(version=version))
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"]), "RUNNER_TEMP": str(world.root),
           "RUNNER_OS": "Windows" if os.name == "nt" else "Linux", "GITHUB_PATH": str(world.root / "github_path"),
           "TESSERA_ACTION_PATH": str(REPO), "TESSERA_REMOTE": "origin", "TESSERA_TREE": "HEAD",
           "TESSERA_ON_FINDINGS": "fail"}
    ran = subprocess.run([git_shell("bash"), str(REPO / "ci/action.sh"), "install"], cwd=world.root, env=env,
                         capture_output=True, encoding="utf-8", timeout=120)
    found = "tessr: needs Python 3.12 or later; found Python {}.{}.{}.\n".format(*version)
    assert ran.returncode == 1 and (ran.stdout == found) == refused, ran.stdout + ran.stderr
    assert ("the phase went on to: -m venv" in ran.stderr) != refused, ran.stdout + ran.stderr
