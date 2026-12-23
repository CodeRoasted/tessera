"""A draft validated by two people, while the branch and the Default branch move: what `models/draft-validation` found
the tool to do against its own record, replayed with the real `tessr` on a bare remote.

Where a step of the validation must be met half-way, clone A's engine is a `Service` of the test's process, as in
`test_allocator_several`, and the test acts between two of its steps; every other command is the command line."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.drafted import cache, findings, second
from support.restore import refs_of
from support.view import ok
from support.world import write_lf
from tessr.engine import service as engine
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError


def drafting(world) -> tuple[Path, Path, dict, dict]:
    """The remote and clone A, on `cache`, its line `drafting` and two cited drafts committed and pushed."""
    remote, a = cache(world)
    one, two = (ok(world.tessr(a, "mint", "decisions", title, "--json"), title).json() for title in ("One", "Two"))
    write_lf(a / "docs/plan.md", f"# Plan\n\nSee {one['id']} and {two['id']}.\n")
    world.commit_all(a, "Two drafts")
    world.git(a, "push", "-q", "origin", "cache")
    return remote, a, one, two


def in_process(world, clone: Path) -> Service:
    ok(world.tessr(clone, "system", "engine", "stop"), "engine stop")
    service = Service(clone)
    service.begin_operation()
    return service


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a validation judges its digest, then fetches the remote "
                   "again and applies what that fetch brought, which no plan showed")
@pytest.mark.parametrize("moved", ["main", "the Ledger"])
def test_a_validation_by_digest_writes_nothing_when_the_remote_moves_after_its_digest_was_judged(world, moved):
    remote, a, _, _ = drafting(world)
    b = second(world, remote)
    if moved == "main":
        ok(world.tessr(b, "retire", "DEC-5", "--force"), "retire DEC-5, drafted")
        world.git(b, "add", "-A")
        world.git(b, "commit", "-q", "-m", "Retire DEC-5")
    plan = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()["sync"]
    service = in_process(world, a)
    fetch, after = service._fetch_all, []

    def late(*args, **options):
        if not after:
            if moved == "main":
                world.git(b, "push", "-q", "origin", "HEAD:main")
            else:
                ok(world.tessr(b, "mint", "decisions", "Another"), "another clone's mint")
            after.append(refs_of(world, remote))
        return fetch(*args, **options)

    service._fetch_all = late
    try:
        answer = service.draft_stop(digest=plan["digest"])["sync"]
    except TesseraError as refused:
        assert refused.diagnostics[0].code == "E-SYNC-MOVED", refused
        assert refs_of(world, remote) == after[0], "a refused validation writes nothing"
        return
    done = {item["provisional"]: item["id"] for item in answer["mappings"]}
    assert (done, answer["acts"]) == ({item["draft"]: item["id"] for item in plan["grants"]}, plan["acts"]), \
        "the validation did what its plan did not say"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a validation that stopped after it renamed one draft is "
                   "refused E-DRAFT-FINDINGS in its own tree, on the Citations it had not rewritten yet")
def test_a_validation_refused_between_two_files_resumes_with_the_same_command(world, monkeypatch):
    remote, a, one, two = drafting(world)
    taken = a / "docs/decisions/DEC-7.md"
    service, write_new = in_process(world, a), engine._write_new

    def appears(path: Path, data: bytes) -> bool:
        if path == taken:
            write_lf(taken, "in the way\n")
        return write_new(path, data)

    with monkeypatch.context() as patch, pytest.raises(TesseraError) as refused:
        patch.setattr(engine, "_write_new", appears)
        service.draft_stop()
    assert refused.value.diagnostics[0].code == "E-SYNC-CONFLICT", refused.value
    taken.unlink()
    again = world.tessr(a, "draft", "stop")
    assert again.code == 0, f"the cause is gone, and the same command is refused:\n{again.err}"
    assert (a / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee DEC-6 and DEC-7.\n"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the commit hook reads the line drafting of HEAD alone, so "
                   "a validated branch that merges a late draft stops drafting with that draft ungranted")
def test_a_validated_branch_that_merges_a_late_draft_is_refused_until_it_drafts_again(world):
    remote, a, _, _ = drafting(world)
    b = second(world, remote)
    world.git(b, "checkout", "-q", "cache")
    ok(world.tessr(b, "mint", "decisions", "Late"), "a late draft")
    world.commit_all(b, "A late draft")
    world.git(b, "push", "-q", "origin", "cache")
    ok(world.tessr(a, "draft", "stop"), "the validation")
    world.commit_all(a, "Validate the draft")
    world.git(a, "fetch", "-q", "origin")
    world.git(a, "merge", "-q", "--no-commit", "--no-ff", "origin/cache")
    assert findings(world, a, "--tree", "staged") == [("E-MOVES-DRAFTING", ".tessera/moves")], \
        "the merge ends the mode with a draft no validation granted"
