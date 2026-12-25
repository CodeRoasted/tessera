"""No fetch that Tessera starts, and no line that fetches one object, lets git maintain the clone (AC-draft-5017b5-1): a
clone of more than 50 packs, which git would gather after a fetch."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from support.damage import alone, fetches, spoilt_end
from support.hiding import BAD, hiding_fixture, partial_clone, whole_clone
from support.identity import SPEC_DOC
from support.lacking import CHECKS, ask, commands, egit, forgotten, repaired
from support.view import ok
from support.world import FORMS_REGISTRIES, run_bounded, write_lf, deletable

PACKS = 56
LONG_AGO = 40 * 24 * 3600
"""Older than the two weeks for which `git gc` keeps an object that nothing names."""


def upkeep(trace: Path) -> list[str]:
    """The `git gc` and `git maintenance` that the traced commands started, git's own children included."""
    return [line for line in trace.read_text("utf-8", "replace").splitlines()
            if "built-in: git gc" in line or "built-in: git maintenance" in line]


def test_neither_a_request_nor_the_fetch_nor_a_printed_line_starts_git_s_upkeep(world):
    # refs: AC-draft-5017b5-1
    """In a partial clone, one of its packs damaged. A `git fetch` of the user's own there does start it."""
    files = {f"docs/more/{at}.md": f"# {at}\n" for at in range(PACKS)}
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/a.md": BAD, **files})
    repo = partial_clone(world, remote, "partial", "blob:none")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    packs = alone(world, repo)
    wanted = ask(world, repo, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    forgotten(world, repo)
    world.git(repo, "config", "--unset", "gc.auto")
    lacking, spoilt = world.git(repo, "rev-parse", "HEAD:docs/a.md", "HEAD:docs/spec/SPEC-1.md").split()
    for path in packs[lacking].parent.glob(f"{packs[lacking].stem}.*"):
        deletable(path).unlink()
    trace = world.root / "trace.txt"
    world.env["GIT_TRACE"] = str(trace)

    def quiet(what: str, least: int) -> None:
        """At least `least` fetches since the last time, and no upkeep."""
        assert fetches(trace) >= least, f"{what} fetched nothing: nothing could start git's upkeep"
        assert upkeep(trace) == [], what
        deletable(trace).unlink()

    assert ask(world, repo, CHECKS) == wanted
    quiet("a request that fetches a lacking object", 1)
    spoilt_end(packs[spoilt])
    forgotten(world, repo)
    deletable(trace).unlink(missing_ok=True)
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    quiet("tessr system fetch", 1)
    repaired(world, repo, line)
    assert ask(world, repo, CHECKS) == wanted
    quiet("the line, and the request after it", 1)

    away = remote.rename(world.root / "away")
    for index in sorted(packs[lacking].parent.glob("*.idx")):
        held = run_bounded(["git", "show-index"], cwd=repo, env=world.env, input=index.read_bytes(), capture_output=True)
        if lacking in held.stdout.decode():
            for part in index.parent.glob(f"{index.stem}.*"):
                deletable(part).unlink()
    forgotten(world, repo)
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    away.rename(remote)
    deletable(trace).unlink(missing_ok=True)
    (command,) = commands(line)
    assert " fetch " in command, line
    repaired(world, repo, line)
    quiet("the line that fetches an object", 1)
    assert ask(world, repo, CHECKS) == wanted

    assert len(list(packs[lacking].parent.glob("*.pack"))) > 50
    write_lf(world.root / "seed/docs/new.md", "# New\n")
    world.commit_all(world.root / "seed", "new")
    world.git(world.root / "seed", "push", "-q", "origin", "main")
    deletable(trace).unlink(missing_ok=True)
    world.git(repo, "fetch", "-q", "origin")
    assert upkeep(trace), "a plain fetch starts no upkeep here: the clone proves nothing"


@pytest.mark.parametrize("what", ["the commit of a branch", "a blob, beside a branch whose commit no repository holds"])
def test_the_line_run_beside_a_ref_that_names_a_lost_commit_keeps_every_pack(world, what):
    # refs: AC-draft-5017b5-1
    """The line fetches through a repository that has no ref. Git 2.34.1 would take away each old pack of the clone's
    store, which nothing names there."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    world.git(repo, "config", "gc.auto", "0")
    lost = world.git(repo, "rev-parse", "HEAD" if what == "the commit of a branch" else "HEAD:docs/bad.md")
    world.git(repo, "checkout", "-q", "-b", "own")
    for at in range(PACKS):
        world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", f"never pushed {at}")
    own = world.git(repo, "rev-list", "main..own").split()
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "config", "--unset", "gc.auto")
    store = repo / ".git/objects"
    packs = alone(world, repo, promised=False)
    if what != "the commit of a branch":
        write_lf(repo / ".git/refs/heads/gone", "0123456789" * 4 + "\n")
    wanted = ask(world, repo, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    forgotten(world, repo)
    for path in packs[lost].parent.glob(f"{packs[lost].stem}.*"):
        deletable(path).unlink()
    before = {path: path.read_bytes() for path in store.rglob("*") if path.is_file()}
    then = time.time() - LONG_AGO
    for path in before:
        os.utime(path, (then, then))
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    assert "no-refs" in line and lost in line, line
    for command in commands(line):
        done = run_bounded(["sh", "-c", command], cwd=repo, env=world.env, capture_output=True)
        assert done.returncode == 0, f"{command}: {done.stderr!r}"
    gone = sorted(path.name for path, data in before.items() if not path.exists() or path.read_bytes() != data)
    assert gone == [], f"{len(gone)} of {len(before)} files of the store are gone"
    for oid in own:
        world.git(repo, "cat-file", "-e", oid)
    assert ask(world, repo, CHECKS) == wanted
