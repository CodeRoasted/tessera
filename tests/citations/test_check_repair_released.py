"""A repair judged through the history a released schema wrote (ADR-6.2, ADR-8.2): the last valid configuration of the
Default branch, which gives a repair the keys that loosen judging, may be one of a released schema, as when the commit
that lands the bump also holds a defect. Each repository is one 0.1.0.dev6 set up (`support.upgrade.recorded`), its
later commits git's alone.

A test named `control` holds what the build before that reader already does."""

from __future__ import annotations

import pytest

from support.scopesrecorded import ledgers_fetched
from support.upgrade import (CONFIG, MODES, README, SPEC, TOOL, UNRELEASED, Repository, at_schema, clean, located,
                             recorded)

BOTH = pytest.mark.parametrize("mode", MODES)
FIXED, FIXED_AT = "fix/a.md", "fix/a.md:1:4"
EXCLUDE = '\n[citations]\nexclude = ["fix/**"]\n'
DEFECT = ("counter_start = 1\n", "counter_start = 1\nbogus = 2\n")
"""What a merge resolved wrongly leaves in the configuration: a key no schema holds, in a table every arm reads."""
ACCEPTED = """\
schema = 1

[[ignore]]
code = "E-CITE-SECTION"
path = "fix/a.md"
address = "SPEC-1.9"
count = 1
reason = "a quotation of a section that never was"
"""
IGNORE = ".tessera/ignore.toml"


def cites(address: str) -> str:
    return f"As {address} says.\n"


LOOSENED = {
    "exclude-an-unknown-section": (EXCLUDE, {FIXED: cites("SPEC-1.9")}),
    "exclude-an-id-above-the-counter": (EXCLUDE, {FIXED: cites("SPEC-99")}),
    "debt": (f'\n[citations]\ndebt = ["{FIXED}"]\n', {FIXED: cites("SPEC-1.9")}),
    "ignore-list": ("", {FIXED: cites("SPEC-1.9"), IGNORE: ACCEPTED}),
}
"""What a configuration of the released schema gives a file that would be refused without it, by the key that gives it:
the end of the configuration, and the files."""
KINDS = pytest.mark.parametrize("extra, files", LOOSENED.values(), ids=LOOSENED)


def released(world, mode: str) -> Repository:
    """The release's repository, its Ledgers fetched in Remote mode: this clone's view is not what is tested."""
    repo = recorded(world, "user", mode)
    if mode == "remote":
        ledgers_fetched(world, repo.path)
    return repo


def loosened(world, mode: str, extra: str, files: dict[str, str]) -> Repository:
    """The release's repository, its next commit, of the released schema, declaring `extra` and holding `files`."""
    repo = released(world, mode)
    repo.commit({CONFIG: repo.read(CONFIG) + extra, **files}, "a file the configuration is lenient for")
    return repo


def broken(repo: Repository, good: str) -> None:
    """`good` landed on the Default branch with a defect in it."""
    before, after = DEFECT
    assert good.count(before) == 1, good
    repo.commit({CONFIG: good.replace(before, after)}, "a defect lands")


def repair_passes(repo: Repository, good: str) -> None:
    """`good` written over the defect alone, staged: judged, committed through the hook, landed."""
    repo.stage({CONFIG: good})
    clean(repo.check("--tree", "staged"), "the repair staged")
    repo.passes_hook("the repair")
    repo.push()
    clean(repo.check("--tree", "default"), "the repair landed")


@BOTH
@KINDS
def test_a_defect_landed_with_the_bump_is_repaired_under_the_leniency_the_released_schema_declared(
        world, mode, extra, files):
    # refs: AC-draft-3b2d9d-1, AC-381
    """The newest valid configuration is the one before the bump. Unread, the repair is refused on a file its own
    configuration excludes, or, for an id above the counter, told to repair and land what it repairs."""
    repo = loosened(world, mode, extra, files)
    good = at_schema(repo.read(CONFIG), TOOL)
    broken(repo, good)
    repair_passes(repo, good)


@BOTH
@KINDS
def test_control_the_same_defect_is_repaired_once_a_clean_bump_has_landed(world, mode, extra, files):
    # refs: AC-draft-3b2d9d-1, AC-381
    repo = loosened(world, mode, extra, files)
    good = at_schema(repo.read(CONFIG), TOOL)
    repo.commit({CONFIG: good}, "the bump")
    broken(repo, good)
    repair_passes(repo, good)


@BOTH
def test_control_a_repair_takes_no_leniency_the_newest_valid_configuration_does_not_give(world, mode):
    # refs: AC-draft-3b2d9d-1, AC-381
    """The exclusion stood in the first configuration of the released schema, and the newest one dropped it: the repair
    that brings it back is judged without it."""
    repo = loosened(world, mode, EXCLUDE, {README: "# Readme\n"})
    dropped = repo.read(CONFIG).removesuffix(EXCLUDE)
    repo.commit({CONFIG: dropped, FIXED: cites("SPEC-1.9")}, "the exclusion dropped")
    good = at_schema(dropped, TOOL)
    broken(repo, good)
    repo.stage({CONFIG: good + EXCLUDE})
    found = repo.check("--tree", "staged")
    assert located(found) == [("E-CITE-SECTION", FIXED_AT)], found


@BOTH
def test_control_a_configuration_of_a_schema_no_release_carried_gives_a_repair_nothing(world, mode):
    # refs: AC-draft-3b2d9d-1, AC-381
    """No reader of it: only the history of Tessera's source holds one (ADR-6.2). Every configuration of the history
    is of that schema, so the file is judged as the defaults judge it."""
    repo = released(world, mode)
    old = at_schema(repo.read(CONFIG), UNRELEASED) + EXCLUDE
    repo.git("checkout", "-q", "--orphan", "rewritten")
    repo.stage({CONFIG: old, FIXED: cites("SPEC-1.9")})
    repo.git("commit", "-q", "--no-verify", "-m", "one commit, of an unreleased schema")
    repo.git("branch", "-M", "main")
    if mode == "remote":
        repo.git("push", "-q", "--force", "-u", "origin", "main")
    good = at_schema(old, TOOL)
    broken(repo, good)
    repo.stage({CONFIG: good})
    found = repo.check("--tree", "staged")
    assert ("E-CITE-SECTION", FIXED_AT) in located(found) or ("E-CITE-HISTORY", FIXED_AT) in located(found), found
    assert SPEC in repo.git("ls-files"), "the Entry stands"
