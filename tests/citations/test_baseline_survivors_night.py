"""The identity baseline of a tree that a commit has not yet made: it covers a staged or a proposed change only while
that change touches no judged path (ADR-6.2), and a first one is vouched for by an Entry alone."""

from __future__ import annotations

import json

import pytest

from support.world import SPEC_FORM, local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "read-point"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
""" + SPEC_FORM
CONFIG = ".tessera/registries.toml"
SPEC = "docs/spec/SPEC-1.md"
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1 Intro\n\nThe intro.\n\n## 2 Errors\n\nThe errors it raises.\n"


def covered(world):
    """A repository whose `NOTES.md` cites `SPEC-1.2`, its identity baseline declared at the commit holding both, and
    the commit that declares it, which the advance crosses."""
    repo = local_repo_with(world, {SPEC: SPEC_DOC, "NOTES.md": "# Notes\n\nSee SPEC-1.2 for the errors.\n"}, REGISTRIES,
                           adopt=("docs/spec",))
    held = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + f'\n[identity]\nbaseline = "{held}"\n')
    return repo, world.commit_all(repo, "declare the identity baseline")


def test_a_proposed_document_that_changes_what_a_section_says_is_judged_against_the_baseline_not_against_itself(world):
    repo, landed = covered(world)
    rewritten = SPEC_DOC.replace("## 2 Errors\n\nThe errors it raises.", "## 2 Limits\n\nThe sizes it accepts.")
    answer = world.tessr(repo, "check", "--propose", SPEC, "--json", stdin=rewritten.encode("utf-8")).json()
    assert ([(error["code"], error["location"]) for error in answer["errors"]],
            answer["configuration"]["baseline"]["read_at"]) == ([("E-CITE-IDENTITY", "NOTES.md:3:5")], landed), answer


def test_a_staged_gitattributes_file_keeps_the_baseline_read_at_its_commit(world):
    """Such a file can change the bytes git holds for every document, so no line is the baseline's own through it."""
    repo, landed = covered(world)
    write_lf(repo / "docs/.gitattributes", "*.md text\n")
    world.git(repo, "add", "docs/.gitattributes")
    answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert (answer["errors"], answer["configuration"]["baseline"]["read_at"]) == ([], landed), answer


@pytest.mark.parametrize("vouched", ["NONE-1", "SPEC-1.2", "the ruling"])
def test_a_first_baseline_vouched_by_no_entry_is_refused_as_such(world, vouched):
    # refs: AC-125
    repo = local_repo_with(world, {SPEC: SPEC_DOC}, REGISTRIES, adopt=("docs/spec",))
    held = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8")
             + f'\n[identity]\nbaseline = "{held}"\nvouched = "{vouched}"\n')
    world.git(repo, "add", CONFIG)
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert judged.code == 1 and "errors" in judged.json(), judged.out + judged.err
    [error] = judged.json()["errors"]
    assert error["code"] == "E-CHECK-BASELINE" and vouched in json.dumps(error), error
