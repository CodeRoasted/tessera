"""AC-draft-3b2d9d-1, *The number already set is not asked for again*: a command that reads the Default branch's file
alone, `tessr init` or `tessr setup validate`, says to land the bump once the working tree holds the number (ADR-8.2),
and to set it while the working tree does not."""

from __future__ import annotations

import pytest

from support.upgrade import CONFIG, MODES, RELEASED, SET_TOOL, TOOL, WAITS, at_schema, repository

BOTH = pytest.mark.parametrize("mode", MODES)
FROM_RELEASED = pytest.mark.parametrize("schema", RELEASED)
COMMANDS = pytest.mark.parametrize("command", [("init",), ("setup", "validate")], ids=["init", "validate"])


def refused(repo, command: tuple[str, ...]) -> tuple[str, str]:
    """The one error `command` answers, by code and `next:`, the same in the text and in `--json`; every ref under
    `refs/tessera/` and every tracked file as it was."""
    before = repo.ledgers(), repo.git("status", "--porcelain")
    text, answer = repo.tessr(*command), repo.tessr(*command, "--json")
    assert (text.code, answer.code) == (1, 1), text.out + text.err + answer.out
    error = answer.json()["error"]
    found = error if isinstance(error, list) else [error]
    assert len(found) == 1, answer.out
    said = [line for line in (text.out + text.err).splitlines() if line.startswith("  next: ")]
    assert said == [f"  next: {found[0]['next']}"], text.out + text.err
    assert (repo.ledgers(), repo.git("status", "--porcelain")) == before
    return found[0]["code"], found[0]["next"]


@BOTH
@FROM_RELEASED
@COMMANDS
@pytest.mark.parametrize("bump", ["worktree", "branch"])
def test_a_bump_that_waits_is_to_be_landed_and_its_number_not_set_again(world, mode, schema, command, bump):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    repo.git("switch", "-q", "-c", "bump")
    if bump == "branch":
        repo.stage_bump()
        repo.passes_hook()
    else:
        repo.write({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    assert refused(repo, command) == ("E-CONFIG-SCHEMA", WAITS.format(default=schema, tool=TOOL))


@BOTH
@FROM_RELEASED
@COMMANDS
def test_control_a_working_tree_at_the_older_number_is_asked_to_set_it(world, mode, schema, command):
    # refs: AC-draft-3b2d9d-1
    assert refused(repository(world, mode, schema), command) == ("E-CONFIG-SCHEMA", SET_TOOL)


@BOTH
@FROM_RELEASED
@COMMANDS
def test_control_once_the_bump_has_landed_the_command_passes(world, mode, schema, command):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    repo.stage_bump()
    repo.passes_hook()
    repo.push()
    done = repo.tessr(*command)
    assert done.code == 0, done.out + done.err
