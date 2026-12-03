"""AC-301: `tessr --version` prints the version and the build, and needs no repository (ADR-26.2.16).

The version and the build are checked against a second producer, `tessr system engine status`'s version line, read
from an engine of the same installation; "spawns no git process" against a `git` first on `PATH` that records each
run before handing it to the real one."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from support.world import command_shim, path_first

ONE_REGISTRY = """\
schema = 14

[project]
name = "version"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
VERSION_LINE = re.compile(r"^tessr (\S+), build ([0-9a-f]{12})\n\Z")
ENGINE_VERSION = re.compile(r"^  version   (\S+), API \d+, build ([0-9a-f]{12})$", re.M)
RECORDING_GIT = """import os, subprocess, sys
with open({marker!r}, "a", encoding="utf-8") as marker:
    marker.write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(subprocess.run([{git!r}, *sys.argv[1:]]).returncode)
"""


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def test_ac301_version_prints_the_version_and_the_build_engine_status_prints(world):
    repo = world.repo("acme")
    world.write_config(repo, ONE_REGISTRY, remote="")
    world.commit_all(repo, "configuration")
    assert world.tessr(repo, "status").code == 0
    engine = world.tessr(repo, "system", "engine", "status")
    stated = ENGINE_VERSION.search(engine.out)
    assert engine.code == 0 and stated is not None, shown(engine)
    result = world.tessr(repo, "--version")
    printed = VERSION_LINE.match(result.out)
    assert (result.code, result.err) == (0, "") and printed is not None, shown(result)
    assert printed.groups() == stated.groups(), f"--version: {printed.groups()}, engine status: {stated.groups()}"


def test_ac301_version_answers_outside_a_working_tree_and_starts_no_engine_and_no_git(world):
    outside = world.root / "outside"
    outside.mkdir()
    assert world.git(outside, "rev-parse", "--is-inside-work-tree", check=False) == "", "the fixture is in a repo"
    repo = world.repo("acme")
    world.write_config(repo, ONE_REGISTRY, remote="")
    world.commit_all(repo, "configuration")
    real_git = shutil.which("git", path=world.env["PATH"])
    assert real_git is not None, "no git on PATH"
    marker = world.root / "git-runs.txt"
    shims = world.root / "shims"
    command_shim(shims, "git", RECORDING_GIT.format(marker=str(marker), git=real_git))
    env = {"PATH": path_first(shims, world.env["PATH"])}
    answers = [world.tessr(where, "--version", env=env) for where in (outside, repo)]
    for result in answers:
        assert result.code == 0 and VERSION_LINE.match(result.out) is not None, shown(result)
    assert answers[0].out == answers[1].out, f"outside: {answers[0].out!r}, in a repository: {answers[1].out!r}"
    runs = marker.read_text("utf-8") if marker.exists() else ""
    assert runs == "", f"--version spawned git:\n{runs}"
    left = sorted(path.relative_to(repo).as_posix() for path in Path(repo / ".git").rglob("engine.json"))
    assert left == [], f"--version started an engine: {left}"


@pytest.mark.parametrize("extra", [("--json",), ("status",)])
def test_ac301_version_takes_nothing_else(world, extra):
    repo = world.repo("acme")
    result = world.tessr(repo, "--version", *extra)
    assert result.code == 1, shown(result)
    text = result.error() if "--json" in extra else None
    if text is not None:
        assert (text["code"], text["message"]) == ("E-CLI-USAGE", "--version takes nothing else"), text
    else:
        assert result.out == "" and result.err.startswith("tessr: error[E-CLI-USAGE]: ") \
            and "--version takes nothing else" in result.err, shown(result)


@pytest.mark.parametrize("word", ["-V", "version"])
def test_ac301_v_and_version_stay_unknown_words(world, word):
    repo = world.repo("acme")
    result = world.tessr(repo, word)
    assert result.code == 1 and "error[E-CLI-USAGE]" in result.err and result.out == "", shown(result)
