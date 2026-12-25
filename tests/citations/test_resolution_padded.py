"""AC-375 (ADR-26.2.24.2, RUL-167.2): `brief` and `resolve` read an argument padded with zeros as `check` reads it, and
an unknown command names the commands within two edits.

An argument that would be an Address of a declared prefix but for the zeros of its number is refused
`E-RESOLVE-ADDRESS`, `<arg> reads as <Address> but for the zeros of its number`, its "did you mean" naming
`tessr brief <Address>` with the Entry's title, or its state when retired; never `E-BRIEF-TERM`, whose `next:` sent the
newcomer to declare a Global registry for a padded id."""

from __future__ import annotations

import pytest

from support.world import local_repo_with
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "padded"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""


def fixture(world):
    """AC-375's fixture: `adr` granting DEC-1, titled `One`, and DEC-2, retired."""
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": "# DEC-1 — One\n\nBody.\n",
                                   "docs/adr/DEC-2.md": "# DEC-2 — Two\n\nBody.\n"}, REGISTRIES)
    retired = world.tessr(repo, "retire", "--now", "DEC-2", "--force")
    assert retired.code == 0, retired.out + retired.err
    return repo


@pytest.mark.parametrize("argv, reads", [(("brief", "DEC-003"), "DEC-3"), (("brief", "DEC-001"), "DEC-1"),
                                         (("resolve", "DEC-001"), "DEC-1"), (("brief", "DEC-002"), "DEC-2")])
def test_ac375_a_padded_argument_is_refused_as_check_reads_it(world, argv, reads):
    repo = fixture(world)
    refused = world.tessr(repo, *argv)
    lines = refused.err.splitlines()
    assert refused.code == 1 and lines[0].startswith(f"tessr: error[E-RESOLVE-ADDRESS]: {argv[1]}: "), refused.err
    assert f"{argv[1]} reads as {reads} but for the zeros of its number" in lines[0], refused.err
    assert "E-BRIEF-TERM" not in refused.err and "[global]" not in refused.err, refused.err


def test_ac375_did_you_mean_names_the_brief_of_the_entry_with_its_title_or_state(world):
    repo = fixture(world)
    meant = {argument: [line for line in world.tessr(repo, "brief", argument).err.splitlines()
                        if line.startswith(("  did you mean: ", " " * 16))]
             for argument in ("DEC-001", "DEC-002", "DEC-003")}
    assert meant == {"DEC-001": ["  did you mean: tessr brief DEC-1", " " * 16 + '"One"'],
                     "DEC-002": ["  did you mean: tessr brief DEC-2", " " * 16 + '"Two" (retired)'],
                     "DEC-003": []}, meant


@pytest.mark.parametrize(("argument", "resolve", "brief"), [
    ("DEC-" + "9" * 4_300, "E-RESOLVE-UNKNOWN", "E-RESOLVE-UNKNOWN"),
    ("DEC-" + "9" * 4_301, "E-RESOLVE-UNKNOWN", "E-RESOLVE-UNKNOWN"),
    ("DEC-0" + "9" * 4_301, "E-RESOLVE-ADDRESS", "E-RESOLVE-ADDRESS"),
    ("DEC-" + "0" * 5_000 + "1", "E-RESOLVE-ADDRESS", "E-RESOLVE-ADDRESS")],
    ids=["4300 digits", "4301 digits", "4301 digits padded", "5000 zeros then 1"])
def test_a_number_of_any_length_is_refused_and_never_an_engine_failure(world, argument, resolve, brief):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    """An id's number holds at most 4 300 digits, its leading zeros aside: a longer one is the number of no Entry, as
    one never granted is, and nothing is suggested in its place. The last argument is `DEC-1` but for its zeros, however many."""
    repo = fixture(world)
    for command, code in (("resolve", resolve), ("brief", brief)):
        refused = world.tessr(repo, command, argument)
        assert refused.code == 1 and refused.err.startswith(f"tessr: error[{code}]: {argument}: "), (
            command, refused.code, refused.err[:60], refused.err[-300:])
        if argument.endswith("01"):
            assert f"  did you mean: tessr {command} DEC-1" in refused.err.splitlines(), refused.err[-300:]
        elif "9" * 4_301 in argument:
            assert "did you mean" not in refused.err, refused.err[-300:]


@pytest.mark.parametrize("argv, meant", [
    (("mnit", "adr", "x"), "tessr mint"), (("setup", "delcare", "docs/x"), "tessr setup declare"),
    (("stauts",), "tessr status")])
def test_ac375_an_unknown_command_names_the_commands_within_two_edits(world, argv, meant):
    refused = world.tessr(world.root, *argv)
    lines = refused.err.splitlines()
    assert refused.code == 1 and lines[0].startswith("tessr: error[E-CLI-USAGE]: "), refused.err
    named = [line for line in lines if line.startswith("  did you mean: ")]
    assert f"  did you mean: {meant}" in named, refused.err
    assert lines.index(named[-1]) < len(lines) - 1 and lines[-1].startswith("  next: "), \
        f"the did you mean lines stand above the next: line:\n{refused.err}"


def test_ac375_three_at_most_nearest_first_then_by_name_and_none_far(world):
    assert "did you mean" not in world.tessr(world.root, "zzzzzz").err
    named = [line.removeprefix("  did you mean: ") for line in world.tessr(world.root, "mnit").err.splitlines()
             if line.startswith("  did you mean: ")]
    assert named == ["tessr init", "tessr mint"], f"both at one edit, so by name: {named}"
    far = [line for line in world.tessr(world.root, "s").err.splitlines() if line.startswith("  did you mean: ")]
    assert len(far) <= 3, far
