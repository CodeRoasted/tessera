"""`tessr setup horizon <commit>` of a commit the gate refuses as a start: refused before it writes (ADR-6.2), whichever
of the gate's checks refuses it. Each case shows first that the gate does."""

from __future__ import annotations

import pytest

from support.landed import FILES, ONE, TWO, config, land, landed_repo
from support.world import write_lf

CITING = "notes.md"


def stale_citation(world, repo) -> str:
    """A commit whose check gives an `E-CITE-STALE` with segments, repaired since."""
    land(world, repo, {CITING: "See DEC-1.2.\n"})
    start = land(world, repo, {ONE: FILES[ONE].replace("## 2. Second", "## 3. Second")})
    land(world, repo, {CITING: "See DEC-1.3.\n"})
    return start


def unrecorded_move(world, repo) -> str:
    """A commit that moves an Entry's file, which no `tessr sync` has recorded."""
    (repo / "docs/dec/moved").mkdir()
    world.git(repo, "mv", TWO, "docs/dec/moved/DEC-2.md")
    return land(world, repo)


def beyond_the_baseline(world, repo) -> str:
    """A commit after the identity baseline the configuration declares."""
    baseline = world.git(repo, "rev-parse", "HEAD")
    land(world, repo, {".tessera/registries.toml":
                       config(repo).read_text("utf-8") + f'\n[identity]\nbaseline = "{baseline}"\n'})
    return land(world, repo, {CITING: "Later.\n"})


@pytest.mark.parametrize("prepare", [stale_citation, unrecorded_move, beyond_the_baseline])
def test_a_start_the_gate_refuses_is_refused_before_the_configuration_is_written(world, prepare):
    # refs: AC-352, ADR-6.2
    repo = landed_repo(world)
    start = prepare(world, repo)
    before = config(repo).read_text("utf-8")
    write_lf(config(repo), before + f'\n[horizon]\nstart = "{start}"\n')
    gate = world.tessr(repo, "check", "--json").json()["errors"]
    assert "E-CHECK-START" in [error["code"] for error in gate], gate
    write_lf(config(repo), before)
    moved = world.tessr(repo, "setup", "horizon", start, "--json")
    assert moved.code == 1, f"exit {moved.code}: a start tessr check refuses was written\n{moved.out}"
    assert moved.error()["code"] == "E-CHECK-START", moved.out
    assert config(repo).read_text("utf-8") == before, "the refused start was written"
