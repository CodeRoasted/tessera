"""`tessr setup horizon <commit>` of a commit whose own check gives an `E-CITE-STALE` with segments: the gate refuses
that start, so the command refuses it before it writes (ADR-6.2)."""

from __future__ import annotations

from support.landed import FILES, ONE, config, land, landed_repo, ran

CITING = "notes.md"


def test_a_start_the_gate_refuses_is_refused_before_the_configuration_is_written(world):
    # refs: AC-352, ADR-6.2
    repo = landed_repo(world)
    land(world, repo, {CITING: "See DEC-1.2.\n"})
    stale = land(world, repo, {ONE: FILES[ONE].replace("## 2. Second", "## 3. Second")})
    at_start = world.tessr(repo, "check", "--tree", stale, "--json").json()["errors"]
    assert [error["code"] for error in at_start] == ["E-CITE-STALE"], at_start
    land(world, repo, {CITING: "See DEC-1.3.\n"})
    ran(world.tessr(repo, "check"))
    before = config(repo).read_bytes()
    moved = world.tessr(repo, "setup", "horizon", stale, "--json")
    assert moved.code == 1, f"exit {moved.code}: a start tessr check refuses was written\n{moved.out}"
    assert moved.error()["code"] == "E-CHECK-START", moved.out
    assert config(repo).read_bytes() == before, "the refused start was written"
