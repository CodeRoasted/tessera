"""A document numbered by a timestamp is adopted, the numbers it skips told as one run."""

from __future__ import annotations

import json
import os
import signal

import pytest

from support.landedrepo import REGISTRIES, directory, landed, unhooked, write

FAR = 202612231507
SHORT_ANSWER = {"TESSR_MINT_RETRY_SECONDS": "0"}
"""The engine then names an answer bound of 30 s in place of 90 s: a run that hangs is read as one sooner."""


@pytest.fixture
def ended():
    """The clones whose engine the test ends itself: one still counting answers no stop."""
    clones = []
    yield clones
    for repo in clones:
        endpoint = repo / ".git/tessera/engine.json"
        if endpoint.exists():
            os.kill(json.loads(endpoint.read_text("utf-8"))["pid"], getattr(signal, "SIGKILL", signal.SIGTERM))
            endpoint.unlink()


@pytest.mark.parametrize("command", [("adopt", f"docs/log/LOG-{FAR}.md"), ("setup", "converge")],
                         ids=["adopt", "setup converge"])
def test_a_far_number_is_adopted_and_its_skipped_run_told(world, ended, command):
    # refs: ADR-5.2, AC-23
    """By `adopt`, into a Ledger that holds the first Entry; by `setup converge`, at the Ledger's creation."""
    repo = landed(world)
    ended.append(repo)
    write(repo, {".tessera/registries.toml": REGISTRIES + directory("log", "LOG", "docs/log"),
                 "docs/log/LOG-1.md": "# One\n"})
    if command[0] == "adopt":
        unhooked(world, repo, "Declare the log", push=True)
        assert world.tessr(repo, "setup", "converge").code == 0
    write(repo, {f"docs/log/LOG-{FAR}.md": "# Far\n"})
    unhooked(world, repo, "A document named by its timestamp", push=True)
    world.tessr(repo, "system", "engine", "stop")
    done = world.tessr(repo, *command, env=SHORT_ANSWER)
    assert done.code == 0, done.out + done.err
    assert f"skipped LOG-2 to LOG-{FAR - 1}" in done.out
