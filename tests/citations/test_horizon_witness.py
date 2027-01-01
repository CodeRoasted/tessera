"""A configuration behind the horizon that another record holds: the history of a cleared repository, or a Ledger."""

from __future__ import annotations

from support.cleared import reinstalled_at_an_older_start
from support.world import local_repo_with, write_lf

CONFIG = ".tessera/registries.toml"
AT = f"{CONFIG}#horizon.start"


def test_a_configuration_installed_after_a_clear_at_an_older_start_is_refused_naming_both_starts(world):
    # refs: AC-354
    """An earlier build's clear removed every Ledger, so the history of the default branch alone holds the newer start."""
    repo, older, newer = reinstalled_at_an_older_start(world)
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert judged.code == 1, judged.out + judged.err
    [error] = [one for one in judged.json()["errors"] if one["code"] == "E-CHECK-START"]  # beside that of a main with none
    assert (error["code"], error["location"], error["found"], error["next"]) == (
        "E-CHECK-START", AT, f"{older[:12]}, which does not descend from the horizon {newer[:12]}", "tessr fix"), error


def test_a_horizon_removed_from_the_default_branch_is_refused_naming_the_one_the_ledger_records(world):
    # refs: AC-352
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, adopt=("docs/dec",))
    before = (repo / CONFIG).read_text("utf-8")
    start = world.git(repo, "rev-parse", "HEAD")
    for argv, message in ((("setup", "horizon", start), "the horizon moved"), (("setup", "converge"), None)):
        done = world.tessr(repo, *argv)
        assert done.code == 0, done.out + done.err
        if message is not None:
            world.commit_all(repo, message)
    write_lf(repo / CONFIG, before)
    world.commit_all(repo, "the horizon removed")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert judged.code == 1, judged.out + judged.err
    [error] = judged.json()["errors"]
    assert (error["code"], error["location"], error["found"], error["next"]) == (
        "E-CHECK-START", AT, f"the root, which does not descend from the horizon {start[:12]}", "tessr fix"), error
