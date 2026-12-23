"""A commit that repairs a configuration the Default branch holds refused (ADR-8.2): each key that loosens judging is
read from the last valid configuration, never from the repair, and the commit hook judges the repair's whole tree, the
findings older than it included (ADR-26.2.24.6)."""

from __future__ import annotations

import pytest

from support.check import shim
from support.landed import DEC, HEAD, config, findings, land, landed_repo, ran, write
from support.world import run_bounded, write_lf

NOTES = "notes.md"
UNKNOWN = {NOTES: "See DEC-1.9.\n"}
"""A section DEC-1 never had: a finding no fetch can answer."""
DEAD_LINK = {"docs/dec/DEC-2.md": "# Two\n\n[gone](nowhere.md)\n"}
CAPS = '\n[registries.dec.shape]\nenforce = "all"\nmax_lines = 4\n'
LOOSENED = [
    pytest.param("", lambda text: text + f'\n[citations]\nhistory = ["{NOTES}"]\n', UNKNOWN,
                 [("E-CITE-SECTION", f"{NOTES}:1:5")], id="history"),
    pytest.param("", lambda text: text + f'\n[citations]\ndebt = ["{NOTES}"]\n', UNKNOWN,
                 [("E-CITE-SECTION", f"{NOTES}:1:5")], id="debt"),
    pytest.param("", lambda text: text.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n"),
                 DEAD_LINK, [("E-LINK-TARGET", "docs/dec/DEC-2.md:3:1")], id="check_links"),
    pytest.param(CAPS, lambda text: text.replace('enforce = "all"', 'enforce = "new"'), {},
                 [("E-SHAPE-LINES", "docs/dec/DEC-1.md:1:3")], id="shape")]


def refused_main(world, repo, valid: str) -> None:
    """The Default branch's configuration refused by validation, landed past the hook."""
    land(world, repo, {".tessera/registries.toml": valid.replace('title = "Decisions"', "title = 7")})


@pytest.mark.parametrize("caps, loosen, files, expected", LOOSENED)
def test_a_repair_never_grants_itself_a_key_that_loosens_judging(world, caps, loosen, files, expected):
    # refs: ADR-8.2, AC-381
    repo = landed_repo(world, HEAD + DEC + caps)
    valid = config(repo).read_text("utf-8")
    loosened = loosen(valid)
    assert loosened != valid
    refused_main(world, repo, valid)
    write(repo, {".tessera/registries.toml": loosened, **files})
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == expected, judged.out
    land(world, repo)
    ran(world.tessr(repo, "check"))


def test_the_hook_refuses_a_repair_for_an_older_finding_of_its_tree(world, tmp_path):
    # refs: ADR-8.2, ADR-26.2.24.6
    repo = landed_repo(world)
    valid = config(repo).read_text("utf-8")
    land(world, repo, UNKNOWN)
    refused_main(world, repo, valid)
    env = {**world.env, **shim(tmp_path)}
    ran(world.tessr(repo, "setup", "hooks", env=shim(tmp_path)))
    write_lf(config(repo), valid)
    committed = run_bounded(["git", "commit", "-q", "-am", "repair"], cwd=repo, env=env, capture_output=True,
                            encoding="utf-8")
    told = committed.stdout + committed.stderr
    assert committed.returncode == 1 and f"error[E-CITE-SECTION]: {NOTES}:1:5" in told, told
