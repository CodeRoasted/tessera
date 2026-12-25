"""A configuration that declares every cap but `section_max_bytes` is judged as it was before the key counted a
heading's own text (AC-597, ADR-21.2): `tessr check --json` prints the same bytes, the build's stamp aside,
in each tree and under each value of `enforce`. A control: green before the rule and after it."""

from __future__ import annotations

import json

import pytest

from support.nocaps import canonical, item_retitled, without_titles
from support.owntextabsent import ENFORCE, RECORDED, REQUESTS, othercaps_repo


TOLD = [item_retitled(1, "One", "o" * 40), item_retitled(2, "t" * 60, "t" * 61)]
"""The titles that `othercaps_repo` changes."""


@pytest.mark.parametrize("enforce", ENFORCE)
def test_ac597_with_every_other_cap_and_no_section_max_bytes_check_prints_the_bytes_of_the_build_before(world, enforce):
    repo = othercaps_repo(world, enforce)
    for name, argv in REQUESTS.items():
        result = world.tessr(repo, *argv)
        told = TOLD if name in ("staged", "worktree") else []
        printed = canonical(f"exit {result.code}\n{without_titles(result.out, told)}", world.root)
        assert printed == (RECORDED / f"{enforce}-{name}.txt").read_text("utf-8"), f"tessr {' '.join(argv)}"


@pytest.mark.parametrize("enforce", ENFORCE)
def test_ac597_the_recorded_bytes_hold_a_finding_of_every_other_cap(enforce):
    """The record is a judgement of each cap, never an empty or refused one."""
    findings = [finding for name in REQUESTS
                for line in [(RECORDED / f"{enforce}-{name}.txt").read_text("utf-8").split("\n", 1)[1]]
                for part in ("errors", "unfinished") for finding in json.loads(line).get(part, [])]
    assert {finding["code"] for finding in findings} == \
        {"E-SHAPE-LINES", "E-SHAPE-BYTES", "E-SHAPE-SECTIONS", "E-SHAPE-COUNT"}, findings
    messages = " ".join(finding["message"] for finding in findings)
    assert all(what in messages for what in ("section Context of NOTE", "section Context of JOB", "row of ITEM")), messages
