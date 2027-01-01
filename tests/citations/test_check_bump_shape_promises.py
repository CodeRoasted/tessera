"""A schema bump judged by its own configuration tells a shape that asks less than the one that has landed."""

from __future__ import annotations

from support.asked import loosened
from support.bump import appended, at_schema
from support.identity import fixture
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = ".tessera/registries.toml"


def test_a_bump_that_opens_a_shape_to_more_citers_is_judged_whole_and_tells_it(world):
    # refs: AC-119, AC-draft-2b4b1f-1
    repo = fixture(world, "opened")
    base = (repo / REGISTRIES).read_text("utf-8")
    shape = '\n[registries.dec.shape]\ncited_from = ["dec"]\n'
    appended(repo, shape)
    at_schema(repo, SCHEMA_VERSION - 1)
    tip = world.commit_all(repo, "the default branch a schema behind, a shape declared")
    identity = f'\n[identity]\nbaseline = "{tip}"\n'
    appended(repo, identity)
    world.commit_all(repo, "the identity baseline")
    write_lf(repo / REGISTRIES, base + shape.replace('["dec"]', '["dec", "spec", "unregistered"]') + identity)
    world.git(repo, "add", ".tessera")
    passed = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = passed.json()
    assert (passed.code, payload["errors"], payload["arms_run"], loosened(payload)) == (
        0, [], ["C1", "C2", "C3", "C4", "C5", "C6"], [("registries.dec.shape", "changed")]), passed.out
