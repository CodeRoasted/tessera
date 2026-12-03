"""Proof of support.terminal's `Asked`: the command it asks starts as a command typed at an interactive shell does,
SIGINT at its default disposition, whatever the disposition of the process that runs the suite. A suite started as
a background job of a non-interactive shell (`landone.sh … &`) runs with SIGINT ignored, every process it starts
inherits that, and Python installs no `KeyboardInterrupt` handler over an inherited ignored SIGINT: the interrupt an
`Asked` test sends was then ignored, and the command waited for an answer until the harness killed it 300 s later.
Determinism: the launcher's disposition is set by the test, not inherited from whoever started the suite."""

from __future__ import annotations

import signal

from support.terminal import POSIX_ONLY, Asked
from support.world import write_lf

PROJECT = "Project name [acme]"


@POSIX_ONLY
def test_an_asked_command_is_interrupted_when_the_suite_ignores_sigint(world):
    repo = world.repo("acme")
    write_lf(repo / "README.md", "# Acme\n")
    world.commit_all(repo, "readme")
    launcher = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        terminal = Asked(world, repo, "init")
    finally:
        signal.signal(signal.SIGINT, launcher)
    terminal.interrupt(PROJECT)
    done = terminal.finish()
    assert (done.code, done.err) == (130, b""), done.shown()
