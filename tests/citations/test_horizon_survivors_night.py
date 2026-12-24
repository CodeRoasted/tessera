"""The horizon a clear recorded outlives every other record of it: read from git alone, without an engine."""

from __future__ import annotations

from types import SimpleNamespace

from support.world import write_lf
from tessr.citations.horizon import current
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries.ledger import cleared_ref


def test_the_start_a_clear_recorded_is_the_current_one_when_the_configuration_names_an_older(world):
    # refs: AC-354
    """No Ledger is left after the clear, so its witness alone knows the newer start: without it a configuration that
    names the older one moves the horizon back, and the numbers between the two are granted again."""
    repo = world.repo("repo")
    write_lf(repo / "a.md", "One.\n")
    older = world.commit_all(repo, "the older start")
    write_lf(repo / "a.md", "Two.\n")
    newer = world.commit_all(repo, "the newer start")
    write_lf(repo / "start", newer + "\n")
    witness = world.commit_all(repo, "the witness")
    state = SimpleNamespace(horizon=older, remote="", declares_ledger=lambda key: True)
    assert gitio.serve(lambda: current(Git(repo), state, {}, {cleared_ref(""): witness})) == newer
