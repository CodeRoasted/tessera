"""A schema bump under `check --changed` and the commit hook (ADR-8.2, AC-74): in a bump from a released schema, an old
finding is left out unless the new schema brings or changes its rule, which every `E-SHAPE-*` is from 14 to 15; from a
schema no release has carried, nothing is old. Each default branch here is written by git alone, since this build judges
no tree of its schema; the bump staged on it changes the `schema` line alone.

Each test of schema 14 runs with an identity baseline declared at the default branch's tip and without one: the first
needs no reader of schema 14's history to pass C1, so it fails for the hook's own sake before that reader is built."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, ONE, OTHER, README, REC_1, assert_left_out, assert_refused_alike,
                            committed, landed, staged)
from tessr.config.config import SCHEMA_VERSION

RELEASED, NEW = 14, 15
"""The first schema a release has carried, and the one whose rules the clauses name."""
UNRELEASED = 13
OLD_UNKNOWN = ("E-CITE-UNKNOWN", README)
FIELD = '\n[registries.adr.shape]\n\n[[registries.adr.shape.fields]]\nname = "Owner"\n'
CAPPED = '\n[registries.adr.shape]\nenforce = "new"\nmax_lines = 4\n'
BASELINES = pytest.mark.parametrize("baseline", [True, False], ids=["baseline-declared", "no-baseline"])

pytestmark = pytest.mark.skipif(SCHEMA_VERSION != NEW, reason="the clauses state the bump from schema 14 to 15")


def renumbered(repo: Path, schema: int) -> str:
    """The configuration of the working tree with its `schema` line, alone, at `schema`."""
    first, _, rest = (repo / CONFIGURATION).read_text("utf-8").partition("\n")
    assert first.startswith("schema = "), first
    return f"schema = {schema}\n{rest}"


def default_at(world, schema: int, shape: str = "", baseline: bool = False, grown: bool = False) -> Path:
    """`main` at `schema`, its `README.md` holding an unknown Citation, then `shape` declared; with `grown`, `REC-1` made
    longer after it; with `baseline`, the identity baseline declared at the tip, alone."""
    repo = landed(world, {README: "See REC-9.\n"})
    committed(world, repo, {CONFIGURATION: renumbered(repo, schema)}, f"the default branch at schema {schema}")
    if shape:
        committed(world, repo, {CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + shape}, "the shape")
    if grown:
        committed(world, repo, {REC_1: ONE + "\nA line more.\n"}, "REC-1 grows")
    if baseline:
        tip = world.git(repo, "rev-parse", "HEAD")
        text = (repo / CONFIGURATION).read_text("utf-8")
        committed(world, repo, {CONFIGURATION: f'{text}\n[identity]\nbaseline = "{tip}"\n'}, "the identity baseline")
    return repo


def bumped(world, repo: Path) -> None:
    staged(world, repo, {CONFIGURATION: renumbered(repo, NEW)})
    changed = world.git(repo, "diff", "--cached", "--numstat").split()
    assert changed == ["1", "1", CONFIGURATION], f"the bump is one line: {changed}"


@BASELINES
def test_ac74_a_bump_from_a_released_schema_leaves_an_old_finding_out(world, baseline):
    repo = default_at(world, RELEASED, baseline=baseline)
    bumped(world, repo)
    assert_left_out(world, repo, [OLD_UNKNOWN])


@BASELINES
def test_ac74_a_bump_is_refused_with_an_old_entry_that_grew_past_its_cap(world, baseline):
    """Schema 14 passes an Entry older than the shape whatever it grows to, and schema 15 does not."""
    repo = default_at(world, RELEASED, CAPPED, baseline, grown=True)
    bumped(world, repo)
    assert_left_out(world, repo, [OLD_UNKNOWN], [("E-SHAPE-LINES", REC_1)])


@BASELINES
def test_ac74_a_bump_is_refused_with_a_shape_finding_the_old_schema_gives_too(world, baseline):
    repo = default_at(world, RELEASED, FIELD, baseline)
    bumped(world, repo)
    assert_left_out(world, repo, [OLD_UNKNOWN], [("E-SHAPE-FIELD", REC_1)])


@BASELINES
def test_ac74_once_the_bump_landed_a_commit_to_another_file_passes(world, baseline):
    repo = default_at(world, RELEASED, FIELD, baseline)
    bumped(world, repo)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the bump, landed past the hook")
    staged(world, repo, {OTHER: "Any other file.\n"})
    assert_left_out(world, repo, [OLD_UNKNOWN, ("E-SHAPE-FIELD", REC_1)])


def test_ac74_a_bump_from_a_schema_no_release_carried_is_refused_with_every_finding(world):
    repo = default_at(world, UNRELEASED, FIELD, baseline=True)
    bumped(world, repo)
    assert_refused_alike(world, repo, [OLD_UNKNOWN, ("E-SHAPE-FIELD", REC_1)])
