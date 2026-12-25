"""The reader of markdown fails on one file of the Citation scope, inside the engine: `check` says it at that file
beside its other findings, every other read goes on without the file and names it, a command that rewrites files or
grants a number after it read the scope is refused and writes nothing, and the next run reads the file again."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from support.catfile import engine_pid
from support.drafted import cache, drafted_fixture, rows
from support.oddfiles import (CONFIG, FILES, IGNORE, REGISTRIES, TWO, UNREADABLE, citers, failing_reader, held,
                              in_each_tree, judged, odd_repo, put)
from support.restore import land
from support.union import git_run
from support.view import ok
from support.world import World, index_root, local_repo_with, write_lf

INTERNAL, UNKNOWN = "E-ENGINE-INTERNAL", "E-CITE-UNKNOWN"
BAD, GOOD, OTHER = "bad.md", "good.md", "other.md"
BAD_TEXT = f"See DEC-1. {UNREADABLE}\n"
AT_BAD = (INTERNAL, f"{BAD}:1:1")
BOTH = [(UNKNOWN, f"{OTHER}:1:5"), AT_BAD]
"""The findings of `with_a_bad_file`'s repository, sorted."""
MADE_AGAIN = "the Derived index was deleted"
"""What the engine's log says when a failure made it delete the index and read again."""
NOTICE = f"tessr: notice[unread]: {BAD}"


def with_a_bad_file(world, error: str = "RuntimeError", citations: str = "") -> tuple[Path, Path]:
    """The repository, its three citing files committed, and the file whose removal ends the failure."""
    fails = failing_reader(world, error)
    repo = odd_repo(world, citations)
    put(world, repo, {BAD: BAD_TEXT, GOOD: "See DEC-1.\n", OTHER: "See DEC-999.\n"})
    world.git(repo, "commit", "-q", "-m", "three files that cite")
    return repo, fails


@pytest.mark.parametrize("error", ["RuntimeError", "RecursionError", "ValueError", "AttributeError"])
def test_check_says_the_failure_at_its_file_beside_every_other_finding(world, error):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, _ = with_a_bad_file(world, error)
    assert judged(world, repo) == (2, BOTH)


def test_each_tree_says_it_and_no_finding_of_it_is_old(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-8.2
    repo, _ = with_a_bad_file(world)
    put(world, repo, {"later.md": "See DEC-2.\n"})
    changed = {argv: judged(world, repo, *argv, "--changed") for argv in ((), ("--tree", "staged"))}
    assert changed == dict.fromkeys(changed, (2, [AT_BAD]))
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), (2, BOTH))


def test_two_files_that_fail_are_two_findings_and_both_are_named(world):
    # refs: ADR-draft-32c1f8-13.2.5
    repo, _ = with_a_bad_file(world)
    put(world, repo, {"docs/worse.md": BAD_TEXT})
    assert judged(world, repo) == (2, [*BOTH, (INTERNAL, "docs/worse.md:1:1")])
    answer = ok(world.tessr(repo, "brief", "DEC-1", "--json"), "brief").json()
    assert sorted(answer["unread"]) == [BAD, "docs/worse.md"]


def test_the_brief_goes_on_without_the_file_and_names_it(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, _ = with_a_bad_file(world)
    told = ok(world.tessr(repo, "brief", "DEC-1"), "brief")
    named = [line for line in told.err.splitlines() if line.startswith(NOTICE)]
    assert len(named) == 1 and len(named[0]) > len(NOTICE), f"the file and the reason: {told.err}"
    assert f"{GOOD}:1" in told.out, told.out
    assert ok(world.tessr(repo, "brief", "DEC-1", "--json"), "brief --json").json()["unread"] == [BAD]
    assert citers(world, repo, "DEC-1") == [f"{GOOD}:1"]


def test_an_answer_that_read_every_file_holds_no_such_key(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, fails = with_a_bad_file(world)
    fails.unlink()
    for argv in (("brief", "DEC-1"), ("resolve", "DEC-1"), ("find", "adr", "harbour")):
        assert "unread" not in ok(world.tessr(repo, *argv, "--json"), " ".join(argv)).json(), argv
        assert "notice[unread]" not in world.tessr(repo, *argv).err, argv


@pytest.mark.parametrize("argv", [("find", "adr", "harbour"), ("resolve", "DEC-1"), ("mint", "adr", "Three"),
                                  ("status", "adr"), ("system", "graph"), ("system", "hint", "What does DEC-1 say?")],
                         ids=" ".join)
def test_no_other_answer_waits_for_the_file(world, argv):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    """A command that says a file was left out names that one."""
    repo, _ = with_a_bad_file(world)
    told = ok(world.tessr(repo, *argv), " ".join(argv))
    assert [line for line in told.err.splitlines() if "notice[unread]" in line and not line.startswith(NOTICE)] == []


STRICT = REGISTRIES.replace('prefix = "DEC"\n', 'prefix = "DEC"\ncite_policy = "strict"\n').replace(
    'path = "docs/adr"\n', 'path = "docs/adr"\nfile_name = "{PREFIX}-{n:03}.md"\n')
LABELS = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


def padded(world) -> Path:
    files = {path.replace("DEC-", "DEC-00"): text for path, text in FILES.items()}
    repo = local_repo_with(world, files, STRICT)
    put(world, repo, {GOOD: "See DEC-001.\n"})
    return repo


def relabelled(world) -> Path:
    repo = odd_repo(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + LABELS)
    return repo


def settled(world) -> Path:
    """A clone on `main`, which a branch that drafted an ending has landed on."""
    _, clone = drafted_fixture(world)
    world.git(clone, "switch", "-q", "-c", "endings")
    ok(world.tessr(clone, "retire", "DEC-3", "--force"), "retire")
    world.commit_all(clone, "an ending")
    world.git(clone, "switch", "-q", "main")
    world.git(clone, "merge", "-q", "--no-edit", "endings")
    return clone


def drafting(world) -> Path:
    _, clone = cache(world)
    ok(world.tessr(clone, "mint", "decisions", "Six"), "mint")
    return clone


def renamed(world) -> Path:
    _, clone = drafted_fixture(world)
    ok(world.tessr(clone, "retire", "--name", "Door", "--by", "Gate", "--now"), "retire --name")
    rows(clone, "Gate |  ", "Fence | Wall")
    world.commit_all(clone, "a name given up")
    return clone


def listing_a_name(world) -> Path:
    """A clone whose glossary holds a row that no Ledger knows."""
    _, clone = drafted_fixture(world)
    rows(clone, "Gate | Door", "Fence | Wall", "Lantern | ")
    return clone


def named(world) -> Path:
    return drafted_fixture(world)[1]


REFUSED: dict[str, tuple[Callable[[World], Path], tuple[str, ...]]] = {
    "fix": (padded, ("fix",)),
    "fix name": (renamed, ("fix", "name", "Door", "Gate")),
    "sync": (settled, ("sync",)),
    "draft stop": (drafting, ("draft", "stop")),
    "registry move": (odd_repo, ("registry", "move", "adr", "--path", "docs/decisions")),
    "registry migrate": (relabelled, ("registry", "migrate", "adr")),
    "the first mint of a registry": (odd_repo, ("mint", "empty", "First")),
    "mint of a name": (odd_repo, ("mint", "words", "Widget")),
    "adopt of a name": (listing_a_name, ("adopt", "docs/lexicon.md")),
    "retire of a name": (named, ("retire", "--name", "Door")),
    "retire of a name, now": (named, ("retire", "--name", "Door", "--now")),
}
"""Each command that rewrites files or grants a number after it read the scope, in a repository where it has work."""


@pytest.mark.parametrize(("built", "argv"), REFUSED.values(), ids=REFUSED)
def test_a_command_that_writes_after_reading_the_scope_is_refused_and_writes_nothing(world, built, argv):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world)
    repo = built(world)
    remote = world.root / "remote.git"
    shared = [remote] if remote.is_dir() else []
    configured = (repo / CONFIG).read_text("utf-8")
    world.git(repo, "checkout", "-q", "HEAD", "--", CONFIG)
    write_lf(repo / BAD, f"A word: {UNREADABLE}.\n")
    if shared and world.git(repo, "branch", "--show-current") == "main":
        land(world, repo, "a file that fails")
    else:
        world.commit_all(repo, "a file that fails")
    write_lf(repo / CONFIG, configured)
    before = held(world, repo, *shared)
    refused = world.tessr(repo, *argv, "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (refused.code, error["code"], error["location"]) == (2, *AT_BAD), (refused.out + refused.err)[-600:]
    assert held(world, repo, *shared) == before, "the refused command wrote"
    fails.unlink()
    done = world.tessr(repo, *argv)
    assert done.code == 0 and held(world, repo, *shared) != before, (done.out + done.err)[-600:]


def test_the_hook_refuses_a_commit_that_does_not_touch_the_file(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, _ = with_a_bad_file(world)
    ok(world.tessr(repo, "setup", "hooks"), "setup hooks")
    put(world, repo, {"later.md": "See DEC-2.\n"})
    hooked = world.tessr(repo, "system", "pre-commit")
    assert hooked.code == 2 and f"error[{INTERNAL}]: {BAD}:1:1" in hooked.out + hooked.err, \
        (hooked.out + hooked.err)[-600:]
    before = world.git(repo, "rev-parse", "HEAD")
    refused = git_run(repo, world.env, "commit", "-m", "another file")
    assert refused.returncode != 0 and world.git(repo, "rev-parse", "HEAD") == before, refused


def test_the_brief_of_the_entry_that_fails_is_refused_and_no_other(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    failing_reader(world)
    repo = odd_repo(world)
    put(world, repo, {TWO: FILES[TWO] + f"\n{UNREADABLE}\n", GOOD: "See DEC-1.\n"})
    refused = world.tessr(repo, "brief", "DEC-2", "--json")
    assert refused.code == 2, (refused.out + refused.err)[-600:]
    assert (refused.error()["code"], refused.error()["location"]) == (INTERNAL, f"{TWO}:1:1"), refused.out[-600:]
    assert citers(world, repo, "DEC-1") == [f"{GOOD}:1"]


def test_the_next_run_of_the_same_engine_reads_the_file_again(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, fails = with_a_bad_file(world)
    assert judged(world, repo)[0] == 2
    world.tessr(repo, "brief", "DEC-1")
    engine = engine_pid(repo)
    fails.unlink()
    assert judged(world, repo) == (1, [(UNKNOWN, f"{OTHER}:1:5")])
    answer = ok(world.tessr(repo, "brief", "DEC-1", "--json"), "brief").json()
    assert "unread" not in answer and citers(world, repo, "DEC-1") == [f"{BAD}:1", f"{GOOD}:1"]
    assert engine_pid(repo) == engine, "another engine answered"


@pytest.mark.parametrize("argv", [("check", "--json"), ("brief", "DEC-1", "--json")], ids=["check", "brief"])
def test_a_damaged_record_of_the_index_is_no_failure_of_its_file(world, argv):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-29.2.5
    repo = odd_repo(world)
    put(world, repo, {GOOD: "See DEC-1.\n", OTHER: "See DEC-999.\n"})
    world.git(repo, "commit", "-q", "-m", "two files that cite")
    wanted = world.tessr(repo, *argv)
    ok(world.tessr(repo, "system", "engine", "stop"), "engine stop")
    blob = world.git(repo, "rev-parse", f"HEAD:{GOOD}")
    damaged = [path for path in (index_root(repo) / "citations").glob("*.json") if blob in path.read_text("utf-8")]
    assert damaged, "the index holds no record of the file"
    for path in damaged:
        record = json.loads(path.read_text("utf-8"))
        record["value"]["citations"] = ["no citation"]
        write_lf(path, json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    log = repo / ".git/tessera/engine.log"
    before = log.read_text("utf-8").count(MADE_AGAIN)
    assert world.tessr(repo, *argv) == wanted
    assert log.read_text("utf-8").count(MADE_AGAIN) == before + 1, "the damaged record stopped no read"


def test_no_item_of_a_list_is_stale_for_a_file_that_nobody_read(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-8.2
    """The failure stays an error in a debt file; once the file is read, both items are found stale."""
    repo, fails = with_a_bad_file(world, citations=f'debt = ["{BAD}"]')
    put(world, repo, {IGNORE: f'schema = 1\n\n[[ignore]]\ncode = "{UNKNOWN}"\npath = "{BAD}"\naddress = "DEC-999"\n'
                              'reason = "Kept."\n'})
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), (2, BOTH))
    fails.unlink()
    assert [code for code, _ in judged(world, repo)[1]] == [UNKNOWN, "E-DEBT-STALE", "E-IGNORE-STALE"]


def test_an_excluded_file_is_never_read(world):
    # refs: ADR-draft-32c1f8-13.2.5, ADR-7.2
    repo, _ = with_a_bad_file(world, citations=f'exclude = ["{BAD}"]')
    assert judged(world, repo) == (1, [(UNKNOWN, f"{OTHER}:1:5")])


def test_no_item_of_the_ignore_list_accepts_the_failure(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    repo, _ = with_a_bad_file(world)
    put(world, repo, {IGNORE: f'schema = 1\n\n[[ignore]]\ncode = "{INTERNAL}"\npath = "{BAD}"\nreason = "Kept."\n'})
    assert judged(world, repo) == (2, [*BOTH, ("E-IGNORE-CODE", f"{IGNORE}#ignore[0].code")])
