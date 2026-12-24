"""A draft validated by two people, while the branch and the Default branch move: what `models/draft-validation` found
the tool to do that a promise of its record does not allow, replayed with the real `tessr` on a bare remote.

Where a step of the validation must be met half-way, clone A's engine is a `Service` of the test's process, as in
`test_allocator_several`, and the test acts between two of its steps; every other command is the command line.

A step that fails before the comparison that a test is for raises `RuntimeError`, never `AssertionError`, so that no
failure of the set-up reads as the failure expected."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.drafted import cache, findings, second
from support.restore import refs_of
from support.view import ok
from support.world import git_shell, run_bounded, write_lf
from tessr.engine import service as engine
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

SECOND, PLAN = "docs/decisions/DEC-7.md", "docs/plan.md"
"""The final path of the second draft, and the file that cites both."""
COMMAND = re.compile(r"^\s*next: (?:.*?: )?((?:tessr|git) [^;\n]*)", re.MULTILINE)
"""The command of a printed `next:` line, after its prose and before its reason."""
STEPS = 12
"""Twice the six commands that lead to a commit today, stopped at the file that cites both."""
UNGUARDED_MERGE = ("ADR-34.2.11.3 has the mode read from the merged tree and from HEAD alone, and so does the code, so a "
                   "validated branch that merges a late draft is neither drafting nor validated")


@contextmanager
def arranging(what: str) -> Iterator[None]:
    """An assertion that fails inside, one of the harness's own included, is a failure of `what`."""
    try:
        yield
    except AssertionError as error:
        raise RuntimeError(f"{what} failed: {error}") from error


def drafting(world) -> tuple[Path, Path]:
    """The remote and clone A, on `cache`, its line `drafting` and two cited drafts committed and pushed."""
    remote, a = cache(world)
    one, two = (ok(world.tessr(a, "mint", "decisions", title, "--json"), title).json() for title in ("One", "Two"))
    write_lf(a / PLAN, f"# Plan\n\nSee {one['id']} and {two['id']}.\n")
    world.commit_all(a, "Two drafts")
    world.git(a, "push", "-q", "origin", "cache")
    return remote, a


def in_process(world, clone: Path) -> Service:
    ok(world.tessr(clone, "system", "engine", "stop"), "engine stop")
    service = Service(clone)
    service.begin_operation()
    return service


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a validation judges its digest, then fetches the remote "
                   "again and applies what that fetch brought, which no plan showed")
@pytest.mark.parametrize("moved", ["main", "the Ledger"])
def test_a_validation_by_digest_writes_nothing_when_the_remote_moves_after_its_digest_was_judged(world, moved):
    """AC-536 states a limit: a push that loses a race for a Ledger takes the next numbers. No race is lost here. The
    other clone's act lands before the validation's last fetch, which brings it, so the validation knows that its plan
    no longer holds before it pushes anything. A repair without that fetch needs another moment for the act: `after`,
    left empty, says so."""
    with arranging("the set-up"):
        remote, a = drafting(world)
        b = second(world, remote)
        if moved == "main":
            ok(world.tessr(b, "retire", "DEC-5", "--force"), "retire DEC-5, drafted")
            world.git(b, "add", "-A")
            world.git(b, "commit", "-q", "-m", "Retire DEC-5")
        plan = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()["sync"]
        before = refs_of(world, remote)
        service = in_process(world, a)
    fetch, after = service._fetch_all, []

    def late(*args, **options):
        if not after:
            with arranging("the other clone's act"):
                if moved == "main":
                    world.git(b, "push", "-q", "origin", "HEAD:main")
                else:
                    ok(world.tessr(b, "mint", "decisions", "Another"), "another clone's mint")
                after.append(refs_of(world, remote))
                assert after[0] != before, "the act moved no ref of the remote"
        return fetch(*args, **options)

    service._fetch_all = late
    answer = None
    try:
        answer = service.draft_stop(digest=plan["digest"])["sync"]
    except TesseraError as refused:
        if refused.diagnostics[0].code != "E-SYNC-MOVED":
            raise
    with arranging("the other clone's act"):
        assert after, "the validation ended and the act never ran"
    if answer is None:
        assert refs_of(world, remote) == after[0], "a refused validation writes nothing"
        return
    done = {item["provisional"]: item["id"] for item in answer["mappings"]}
    assert (done, answer["acts"]) == ({item["draft"]: item["id"] for item in plan["grants"]}, plan["acts"]), \
        "the validation did what its plan did not say"


def stopped_between_two_files(world, monkeypatch, at: str) -> tuple[Path, str]:
    """Clone A after a validation that granted both drafts, renamed the first and could not write the file `at`: the
    second draft's, another file in its way, or the one that cites both, which it may not write. The cause is gone
    again. With it, the refusal it printed."""
    with arranging("the set-up"):
        _, a = drafting(world)
        service, write_new, write_atomic = in_process(world, a), engine._write_new, engine.write_atomic

        def appears(path: Path, data: bytes) -> bool:
            if path == a / SECOND == a / at:
                write_lf(path, "in the way\n")
            return write_new(path, data)

        def denied(path: Path, *args, **options) -> None:
            if path == a / PLAN == a / at:
                raise PermissionError(13, "Permission denied")
            write_atomic(path, *args, **options)

        with monkeypatch.context() as patch, pytest.raises(TesseraError) as refused:
            patch.setattr(engine, "_write_new", appears)
            patch.setattr(engine, "write_atomic", denied)
            service.draft_stop()
        assert refused.value.diagnostics[0].code == "E-SYNC-CONFLICT", refused.value
        if at == SECOND:
            (a / SECOND).unlink()
        assert (a / "docs/decisions/DEC-6.md").is_file(), "the first draft was not renamed"
        assert "-draft-" in (a / PLAN).read_text("utf-8"), "the Citations were rewritten"
    return a, str(refused.value)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a validation that stopped after it renamed one draft is "
                   "refused E-DRAFT-FINDINGS in its own tree, on the Citations it had not rewritten yet")
def test_a_validation_refused_between_two_files_resumes_with_the_same_command(world, monkeypatch):
    a, _ = stopped_between_two_files(world, monkeypatch, SECOND)
    again = world.tessr(a, "draft", "stop")
    assert again.code == 0, f"the cause is gone, and the same command is refused:\n{again.err}"
    assert (a / PLAN).read_text("utf-8") == "# Plan\n\nSee DEC-6 and DEC-7.\n"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the `next:` lines of a validation that stopped between two "
                   "files go round without a commit, or end in one that leaves out the drafts it had renamed")
@pytest.mark.parametrize("at", [SECOND, PLAN])
def test_the_next_lines_of_a_validation_refused_between_two_files_lead_to_a_commit_that_holds_it_whole(
        world, monkeypatch, at):
    """Whoever does what each `next:` says, of several the first one done least, and types the validation again where
    none is printed, reaches a commit that `tessr check` passes. The refusal's own `next:` names `tessr sync`, which is
    refused there too. Stopped at the second draft, `tessr fix` cites its number while no file holds it yet, and every
    validation is refused from then on. Stopped at the file that cites both, the last `next:` commits the Moves file, and
    not the drafts that the first run renamed."""
    a, printed = stopped_between_two_files(world, monkeypatch, at)
    before, ran = world.git(a, "rev-parse", "HEAD"), []
    while world.git(a, "rev-parse", "HEAD") == before:
        told = [command.strip() for command in COMMAND.findall(printed)]
        assert len(ran) < STEPS, f"no commit after {ran}"
        ran.append(min(told, key=ran.count) if told else "tessr draft stop")
        with arranging(ran[-1]):
            step = run_bounded([git_shell("sh"), "-c", ran[-1]], cwd=a, env=world.env, capture_output=True,
                               encoding="utf-8")
        printed = step.stderr[step.stderr.index("error["):] if "error[" in step.stderr else step.stdout
    checked = world.tessr(a, "check", "--tree", "HEAD")
    assert (checked.code, world.git(a, "status", "--porcelain")) == (0, ""), f"{ran}\n{checked.err}"


def about_to_merge_a_late_draft(world) -> Path:
    """Clone A, its validation of `cache` committed, the hooks installed, and `origin/cache` fetched with a draft that
    somebody else pushed meanwhile."""
    remote, a = drafting(world)
    b = second(world, remote)
    world.git(b, "checkout", "-q", "cache")
    ok(world.tessr(b, "mint", "decisions", "Late"), "a late draft")
    world.commit_all(b, "A late draft")
    world.git(b, "push", "-q", "origin", "cache")
    ok(world.tessr(a, "draft", "stop"), "the validation")
    world.commit_all(a, "Validate the draft")
    world.git(a, "fetch", "-q", "origin")
    ok(world.tessr(a, "setup", "hooks"), "the hooks")
    return a


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=UNGUARDED_MERGE)
def test_a_merge_of_a_late_draft_into_a_validated_branch_is_refused_at_its_commit_until_the_branch_drafts(world):
    with arranging("the set-up"):
        a = about_to_merge_a_late_draft(world)
        world.git(a, "merge", "-q", "--no-commit", "--no-ff", "origin/cache")
    assert findings(world, a, "--tree", "staged") == [("E-MOVES-DRAFTING", ".tessera/moves")], \
        "the merge ends the mode with a draft no validation granted"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=UNGUARDED_MERGE)
def test_an_ordinary_merge_of_a_late_draft_into_a_validated_branch_is_refused_or_leaves_it_drafting(world):
    """Git commits this merge itself, and writes no MERGE_HEAD for the hook that judges it. Today the merge is made, and
    the `post-merge` hook then prints `E-CITE-PROVISIONAL` at the late draft, its `next:` `tessr sync`. The branch no
    longer drafts: `tessr mint` spends a number, and that `tessr sync` grants the late draft with no review."""
    with arranging("the set-up"):
        a = about_to_merge_a_late_draft(world)
        validated = world.git(a, "rev-parse", "HEAD")
    merged = run_bounded(["git", "merge", "--no-edit", "origin/cache"], cwd=a, env=world.env, capture_output=True,
                         encoding="utf-8")
    said = merged.stdout + merged.stderr
    with arranging("the merge"):
        if merged.returncode:
            assert "tessr: error[" in said and world.git(a, "rev-parse", "HEAD") == validated, said
            return
        assert world.git(a, "rev-parse", "HEAD^1") == validated and world.git(a, "rev-parse", "HEAD^2"), said
        status = ok(world.tessr(a, "status"), "status").out
        minted = ok(world.tessr(a, "mint", "decisions", "After", "--json"), "a mint after the merge").json()["id"]
    assert "drafting: off" not in status and minted.startswith("DEC-draft-"), \
        f"the branch holds a draft no validation granted, and stopped drafting: {minted} is spent\n{said}"
