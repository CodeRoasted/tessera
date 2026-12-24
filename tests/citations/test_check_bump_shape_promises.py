"""A schema bump judged by its own configuration never carries a shape that asks less than the one that has landed."""

from __future__ import annotations

from support.bump import appended, at_schema
from support.identity import fixture
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = ".tessera/registries.toml"


def test_a_bump_that_opens_a_shape_to_more_citers_is_refused_and_nothing_else_is_judged(world):
    # refs: AC-119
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
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = refused.json()
    assert (refused.code, [(error["code"], error["location"]) for error in payload["errors"]], payload["arms_run"]) == (
        1, [("E-CHECK-BUMP", REGISTRIES)], ["C1"]), refused.out
    assert payload["errors"][0]["message"].endswith("and also the shape of registry dec"), payload["errors"][0]
