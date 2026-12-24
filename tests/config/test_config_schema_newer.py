"""AC-draft-3b2d9d-2: a build older than the configuration's schema names its own upgrade, and never asks for nor
accepts a lower number (ADR-1.2, ADR-8.2). This tool reads M; K is the next number. One section per clause, in the
criterion's order, each in Remote mode and in Local mode, on a branch other than the Default branch.

A test named `control` holds a clause the build before this criterion already keeps."""

from __future__ import annotations

import pytest

from support.upgrade import (CONFIG, MODES, NEWER, RELEASED, SCHEMA_AT, SET_TOOL, TOOL, UNRELEASED, UPGRADE_TO,
                             at_schema, configuration, located, printed, repository)

BOTH = pytest.mark.parametrize("mode", MODES)
UPGRADE = f"{UPGRADE_TO}, and leave schema = {NEWER} as it is"


def refusals(result) -> list[dict]:
    """The errors of a `--json` answer, a check's or another command's."""
    payload = result.json()
    assert result.code == 1, f"exit {result.code}: {result.out}{result.err}"
    found = payload["errors"] if "errors" in payload else payload["error"]
    return found if isinstance(found, list) else [found]


def is_r(result, location: str, step: str) -> None:
    """The answer is the refusal R at `location`, and nothing else."""
    found = [(e["code"], e["location"], e["expected"], e["found"], e["next"]) for e in refusals(result)]
    assert found == [("E-CONFIG-SCHEMA", location, str(TOOL), str(NEWER), UPGRADE)], f"{step}: {found}"


def newer_default(world, mode: str, baseline: bool = False):
    """The Default branch raised to K by another build, `forked` made at M before it, and the branch `work` on its tip,
    checked out. With `baseline`, the raised configuration declares the identity baseline the Default branch had."""
    repo = repository(world, mode, TOOL, baseline=baseline)
    repo.git("branch", "forked")
    repo.commit({CONFIG: at_schema(repo.read(CONFIG), NEWER)}, f"the bump to schema {NEWER}")
    repo.git("switch", "-q", "-c", "work")
    return repo


# -- A newer file -----------------------------------------------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("default", [TOOL, NEWER], ids=["default-at-M", "default-at-K"])
def test_a_newer_file_asks_for_a_newer_tessr_at_the_tree_alone(world, mode, default):
    # refs: AC-draft-3b2d9d-2
    if default == NEWER:
        repo = newer_default(world, mode)
    else:
        repo = repository(world, mode, TOOL)
        repo.git("switch", "-q", "-c", "work")
        repo.stage({CONFIG: at_schema(repo.read(CONFIG), NEWER)})
    for argv in (("check",), ("check", "--tree", "staged"), ("setup", "validate", "--worktree")):
        is_r(repo.tessr(*argv, "--json"), SCHEMA_AT, " ".join(argv))


# -- A newer Default branch refuses every command that reads it --------------------------------------------------------

READERS = {
    "check": ("check",), "status": ("status",), "brief": ("brief", "SPEC-1.1"), "resolve": ("resolve", "SPEC-1.1"),
    "find": ("find", "Errors"), "mint": ("mint", "spec", "Another"), "adopt": ("adopt", "docs/spec"),
    "sync": ("sync",), "draft-stop-plan": ("draft", "stop", "--plan"), "converge": ("setup", "converge"), "fetch": ("system", "fetch"),
}


def unchanged(repo) -> tuple:
    return repo.ledgers(), repo.git("status", "--porcelain"), repo.git("rev-parse", "HEAD")


@BOTH
@pytest.mark.parametrize("command", READERS)
def test_a_command_that_reads_a_newer_default_branch_is_refused_and_writes_nothing(world, mode, command):
    # refs: AC-draft-3b2d9d-2
    repo = newer_default(world, mode)
    repo.write({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    before = unchanged(repo)
    is_r(repo.tessr(*READERS[command], "--json"), f"{repo.default}:{SCHEMA_AT}", command)
    assert unchanged(repo) == before


@BOTH
def test_a_command_that_judges_the_newer_default_branchs_own_file_is_refused_at_that_file(world, mode):
    # refs: AC-draft-3b2d9d-2
    repo = newer_default(world, mode)
    repo.write({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    before = unchanged(repo)
    for argv in (("check", "--tree", "default"), ("setup", "validate")):
        is_r(repo.tessr(*argv, "--json"), SCHEMA_AT, " ".join(argv))
    assert unchanged(repo) == before


# -- A fetch that brings the newer schema says so ---------------------------------------------------------------------

def test_a_fetch_that_brings_the_newer_schema_moves_the_default_branch_then_refuses(world):
    # refs: AC-draft-3b2d9d-2
    repo = repository(world, "remote", TOOL)
    repo.git("switch", "-q", "-c", "work")
    colleague = world.clone(repo.bare, "colleague")
    (colleague / CONFIG).write_bytes(at_schema(repo.read(CONFIG), NEWER).encode())
    raised = world.commit_all(colleague, f"the bump to schema {NEWER}")
    world.git(colleague, "push", "-q", "origin", "main")
    assert repo.git("rev-parse", "origin/main") != raised
    fetched = repo.tessr("system", "fetch", "--json")
    assert repo.git("rev-parse", "origin/main") == raised
    is_r(fetched, f"origin/main:{SCHEMA_AT}", "system fetch")


@pytest.mark.parametrize("command", ["fetch", "sync"])
def test_a_fetch_over_a_default_branch_already_newer_still_brings_what_landed_since(world, command):
    # refs: ADR-8.2, AC-draft-3b2d9d-2
    """The refusal comes after the fetch, never in its place: the clone that waits for its upgrade is not left behind."""
    repo = newer_default(world, "remote")
    colleague = world.clone(repo.bare, "colleague")
    (colleague / "src/z.py").write_bytes(b"z = 1\n")
    landed = world.commit_all(colleague, "a commit landed after the bump")
    world.git(colleague, "push", "-q", "origin", "main")
    refused = repo.tessr(*READERS[command], "--json")
    assert repo.git("rev-parse", "origin/main") == landed, f"{command} refused before it fetched"
    is_r(refused, f"origin/main:{SCHEMA_AT}", command)


# -- The number is never lowered --------------------------------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("baseline", [False, True], ids=["no-baseline", "baseline"])
@pytest.mark.parametrize("how", ["lowered", "forked"])
def test_a_tree_below_the_default_branchs_schema_is_refused_in_every_tree_and_by_the_hook(world, mode, baseline, how):
    # refs: AC-draft-3b2d9d-2
    repo = newer_default(world, mode, baseline)
    if how == "forked":
        repo.git("switch", "-q", "forked")
        repo.stage({"src/y.py": "y = 1\n"})
    else:
        repo.stage({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    at = f"{repo.default}:{SCHEMA_AT}"
    is_r(repo.tessr("check", "--tree", "staged", "--json"), at, "staged")
    is_r(repo.tessr("check", "--json"), at, "worktree")
    hooked = repo.hooked("a tree at the lower number")
    assert hooked.returncode != 0, "the hook passed the commit"
    assert printed(hooked) == [("E-CONFIG-SCHEMA", at, UPGRADE)], hooked.stderr
    repo.commit({}, "a tree at the lower number, no hook run")
    is_r(repo.tessr("check", "--tree", "HEAD", "--json"), at, "HEAD")


# -- An older file is still raised ------------------------------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("default", ["older", "own"])
def test_control_an_older_file_is_still_raised_to_the_tools_schema(world, mode, default):
    # refs: AC-draft-3b2d9d-2
    """Green before this criterion: the `next:` of a file older than the tool, its Default branch there too or at M."""
    older = RELEASED[-1]
    repo = repository(world, mode, older if default == "older" else TOOL)
    repo.git("switch", "-q", "-c", "work")
    repo.write({CONFIG: configuration(mode, older)})
    payload = repo.check()
    assert ("E-CONFIG-SCHEMA", SCHEMA_AT) in located(payload), payload
    assert {error["next"] for error in payload["errors"]} == {SET_TOOL}, payload


# -- An older file under a newer Default branch gets one instruction ---------------------------------------------------

OLDER = pytest.mark.parametrize("older", [RELEASED[-1], UNRELEASED], ids=["released", "unreleased"])


@BOTH
@OLDER
def test_an_older_file_under_a_newer_default_branch_is_told_to_upgrade_alone(world, mode, older):
    # refs: AC-draft-3b2d9d-2
    repo = newer_default(world, mode)
    repo.stage({CONFIG: configuration(mode, older)})
    at = f"{repo.default}:{SCHEMA_AT}"
    is_r(repo.tessr("check", "--json"), at, "worktree")
    is_r(repo.tessr("check", "--tree", "staged", "--json"), at, "staged")
    hooked = repo.hooked("a file older than the tool")
    assert hooked.returncode != 0, "the hook passed the commit"
    assert printed(hooked) == [("E-CONFIG-SCHEMA", at, UPGRADE)], hooked.stderr
    assert "set schema" not in hooked.stdout + hooked.stderr
    alone = refusals(repo.tessr("setup", "validate", "--worktree", "--json"))
    assert [(e["code"], e["location"], e["next"]) for e in alone] == [("E-CONFIG-SCHEMA", SCHEMA_AT, SET_TOOL)], alone


@pytest.mark.parametrize("schema", [RELEASED[-1], NEWER], ids=["older-tree", "newer-tree"])
def test_a_command_that_reads_a_newer_default_branch_is_refused_whatever_schema_the_tree_states(world, schema):
    # refs: ADR-8.2, AC-draft-3b2d9d-2
    """`check` reads the tree's own file first, and has its clauses above. Where the tree is at K too, the contract does
    not say which of the two files a command names: either is accepted, and one finding alone."""
    repo = newer_default(world, "local")
    repo.write({CONFIG: configuration("local", schema)})
    before = unchanged(repo)
    for command, argv in READERS.items():
        if command != "check":
            result = repo.tessr(*argv, "--json")
            own = schema == NEWER and refusals(result)[0]["location"] == SCHEMA_AT
            is_r(result, SCHEMA_AT if own else f"{repo.default}:{SCHEMA_AT}", command)
    assert unchanged(repo) == before
