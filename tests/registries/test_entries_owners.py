"""A candidate an existing Entry may own (ADR-5.2): the `next:` of each adoption refusal by the owner's state
(AC-25), the holder `relink` names (AC-28), a retired Entry's moved file (AC-29), and the commit hook withholding every
such candidate under `adopt_on_commit` (AC-30). `adopt` alone as a `next:`, where no unbound Entry can own the file, is
proved once, in `tests/citations/test_check.py`
(`test_an_unregistered_candidate_offers_relink_to_the_unbound_entries_of_its_registry`).

Placement: these are the `adopt`, `relink`, `check` and hook verdicts on one clone's registries, the system tests of
`tests/registries` beside AC-23 to AC-29's own. The hook runs as git runs it, through `git commit` and the installed
`pre-commit` script, since what AC-30 pins is the hook's first line and the commit's outcome. Determinism: every file,
every move and every number is fixed; no output read depends on a date or an order the test does not set (git's commit
dates reach no line asserted)."""

from __future__ import annotations

import json
import sys

import subprocess
from pathlib import Path

import pytest

from support.asked import no_record, question
from support.check import shim
from support.view import ok
from support.world import git_shell, local_repo_with, run_bounded, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError
from tessr.registries.allocator import Allocator

REGISTRIES = """\
schema = 15

[project]
name = "owners"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n}-{title}.md"
exclude = ["README.md"]
"""
POLICY = "\n[policy]\nadopt_on_commit = true\n"
SPEC_REF = "refs/tessera/alloc/spec"
CHORES_REF = "refs/tessera/alloc/chores"
CHORES = "# Chores\n\n## Water the plants\n\nWeekly.\n\n## Feed the cat\n\nDaily.\n"
LANDED = {"docs/spec/SPEC-2-two.md": "# Two\n\nThe second specification.\n",
          "docs/spec/four.md": "# Four\n\nThe fourth specification.\n",
          "docs/spec/later.md": "# Later\n\nA later specification.\n",
          "docs/chores.md": CHORES}
GENERIC = ("docs/spec/new.md", "# New\n\nA new specification.\n")


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def landed(world, policy: bool = False, name: str = "acme") -> tuple[Path, Path]:
    """AC-25's `spec` and a File registry `chores`, landed on the remote's default branch: `SPEC-2` at
    `docs/spec/SPEC-2-two.md`, `SPEC-3` at `docs/spec/four.md`, `SPEC-4` at `docs/spec/later.md`, `CHORE-1` the row
    `Water the plants` and `CHORE-2` the row `Feed the cat`; `policy` adds `adopt_on_commit = true`. Returns the bare
    remote and the clone."""
    remote = world.seeded_remote(REGISTRIES + (POLICY if policy else ""))
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    write(clone, LANDED)
    world.commit_all(clone, "four documents")
    adopted = world.tessr(clone, "adopt", "docs/spec", "docs/chores.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    ids = sorted((row["id"], row["path"]) for report in adopted.json()["registries"] for row in report["adopted"])
    assert ids == [("CHORE-1", "docs/chores.md#water-the-plants"), ("CHORE-2", "docs/chores.md#feed-the-cat"),
                   ("SPEC-2", "docs/spec/SPEC-2-two.md"), ("SPEC-3", "docs/spec/four.md"),
                   ("SPEC-4", "docs/spec/later.md")], ids
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone


def refused_errors(result) -> list[dict]:
    error = result.error()
    return error if isinstance(error, list) else [error]


def one_error(result, code: str, location: str) -> dict:
    errors = refused_errors(result)
    assert (result.code, [(error["code"], error["location"]) for error in errors]) == (1, [(code, location)]), \
        result.out + result.err
    return errors[0]


def findings(world, clone: Path, tree: str = "staged") -> tuple[int, dict[tuple[str, str], dict]]:
    result = world.tessr(clone, "check", "--tree", tree, "--json")
    return result.code, {(error["code"], error["location"]): error for error in result.json()["errors"]}


def hooked_commit(world, clone: Path, tmp_path: Path, message: str) -> tuple[int, list[str]]:
    """`git commit` through the installed hook, as a person runs it: its exit and its output's lines, the hook's
    included (git sends a hook's output to its standard error)."""
    proc = run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    return proc.returncode, proc.stdout.splitlines()


def hooked(world, name: str = "acme") -> tuple[Path, Path]:
    remote, clone = landed(world, policy=True, name=name)
    assert world.tessr(clone, "setup", "hooks").code == 0
    return remote, clone


def move_and_edit(world, clone: Path, source: str, target: str) -> None:
    """`source` moved to `target` and edited in one step, in the working tree and the index alike: no tree git reads
    proves the move (a move staged before an edit of the working tree would be followed, AC-26)."""
    (clone / target).parent.mkdir(parents=True, exist_ok=True)
    (clone / source).rename(clone / target)
    write_lf(clone / target, (clone / target).read_text("utf-8") + "\nEdited in the same step.\n")
    world.git(clone, "add", "-A")


# -- AC-25: each refusal's `next:` is true of the file it names -----------------------------------------------------

def test_ac25_known_file_names_the_rename_route_by_owner_state(world):
    """`E-ADOPT-KNOWN` for a file whose Entry is not retired: the rename route, `git mv` for a file the index holds and
    `mv` for one it does not; an untracked file written by hand at the path another clone's mint records gets `mv`,
    never `nothing to do`."""
    remote, clone = landed(world)
    other = world.clone(remote, "other")
    minted = world.tessr(other, "mint", "spec", "Seven", "--json")
    assert (minted.code, minted.json()["id"], minted.json()["path"]) == (0, "SPEC-5", "docs/spec/SPEC-5-seven.md"), \
        minted.out
    assert world.tessr(clone, "setup", "converge").code == 0
    write(clone, {"docs/spec/SPEC-5-seven.md": "# Seven\n\nWritten by hand.\n"})
    untracked = world.tessr(clone, "adopt", "docs/spec/SPEC-5-seven.md", "--json")
    error = one_error(untracked, "E-ADOPT-KNOWN", "docs/spec/SPEC-5-seven.md")
    assert error["next"] == ("nothing to adopt: the file is SPEC-5 at its recorded path; if it is another document, "
                             "rename it and adopt it there: mv -n docs/spec/SPEC-5-seven.md <new name> && tessr adopt <new "
                             "name> --plan"), error

    tracked = world.tessr(clone, "adopt", "docs/spec/four.md", "--json")
    error = one_error(tracked, "E-ADOPT-KNOWN", "docs/spec/four.md")
    assert error["next"] == ("nothing to adopt: the file is SPEC-3 at its recorded path; if it is another document, "
                             "rename it and adopt it there: git mv docs/spec/four.md <new name> && tessr adopt <new name> --plan"), error


def test_ac25_a_staged_file_another_clone_adopted_meanwhile_is_moved_with_git_mv(world, monkeypatch):
    # refs: AC-25
    """The commit hook's adoption loses its push to another clone's adoption of the same path: the index holds the
    staged file, so the way out is `git mv`."""
    remote = world.seeded_remote(REGISTRIES + POLICY)
    clone, other = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    for repo in (clone, other):
        write(repo, dict([GENERIC]))
    world.git(clone, "add", GENERIC[0])
    push, raced = Allocator.push, []

    def beaten(self, writes):
        if not raced:
            raced.append(ok(world.tessr(other, "adopt", GENERIC[0]), "the other clone's adoption"))
        return push(self, writes)

    monkeypatch.setattr(Allocator, "push", beaten)
    with pytest.raises(TesseraError) as refused:
        Service(clone).adopt_staged(None)
    (error,) = refused.value.diagnostics
    assert raced and error.code == "E-ADOPT-KNOWN", error
    assert f": git mv {GENERIC[0]} <new name>" in error.next, error


def test_ac39_a_row_no_key_of_the_file_names_is_refused_missing(world):
    # refs: AC-39
    repo = local_repo_with(world, {"docs/chores.md": CHORES}, REGISTRIES)
    one_error(world.tessr(repo, "adopt", "docs/chores.md#absent", "--json"), "E-ADOPT-MISSING", "docs/chores.md#absent")


def test_ac25_known_followed_file_and_bound_row(world):
    """`E-ADOPT-KNOWN` for a file its Entry followed there (`, followed from <its recorded path>`) and for a row bound
    to an Entry (decided 2026-11-11)."""
    _, clone = landed(world)
    world.git(clone, "mv", "docs/spec/later.md", "docs/spec/latest.md")
    world.commit_all(clone, "an exact move, followed")
    followed = one_error(world.tessr(clone, "adopt", "docs/spec/latest.md", "--json"), "E-ADOPT-KNOWN",
                         "docs/spec/latest.md")
    assert followed["next"] == ("nothing to adopt: the file is SPEC-4, followed from docs/spec/later.md; if it is another "
                                "document, rename it and adopt it there: git mv docs/spec/latest.md <new name> && tessr adopt "
                                "<new name> --plan"), followed
    row = one_error(world.tessr(clone, "adopt", "docs/chores.md#feed-the-cat", "--json"), "E-ADOPT-KNOWN",
                    "docs/chores.md#feed-the-cat")
    assert row["next"] == ("nothing to adopt: the row is CHORE-2; if it is another entry, change its key and adopt the "
                           "row under its new key"), row


def test_ac25_a_row_stating_an_unbound_entrys_number_names_relink(world):
    """`CHORE-1`'s row, keyed by its text, rewritten to state its id under a new title: `CHORE-1` is unbound, and the
    row stating 1 is refused `E-ADOPT-NUMBER-TAKEN` naming the relink to its member."""
    _, clone = landed(world)
    write_lf(clone / "docs/chores.md", CHORES.replace("## Water the plants", "## CHORE-1 — Water the plants weekly"))
    refused = world.tessr(clone, "adopt", "docs/chores.md", "--json")
    errors = refused_errors(refused)
    assert (refused.code, [error["code"] for error in errors]) == (1, ["E-ADOPT-NUMBER-TAKEN"]), refused.out
    assert errors[0]["next"] == ("if this row is CHORE-1, rewritten: tessr relink CHORE-1 docs/chores.md#CHORE-1; if it is "
                                 "a new row: change its key, then adopt it"), errors[0]


def test_ac25_known_retired_file_names_the_new_number_route(world):
    """`E-ADOPT-KNOWN` for a retired Entry's file at its recorded path: git mv, adopt, land, retire --by; the last step
    left out once the Ledger names a successor; `mv` for a file the index does not hold; and a retired row's own
    route."""
    _, clone = landed(world)
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    full = ("the file is SPEC-3, retired: to give the document a new number, rename it and adopt it under its new name: "
            "git mv docs/spec/four.md <new name> && tessr adopt <new name> --plan; then land the move, and name its successor: tessr "
            "retire SPEC-3 --by <its new id>")
    error = one_error(world.tessr(clone, "adopt", "docs/spec/four.md", "--json"), "E-ADOPT-KNOWN", "docs/spec/four.md")
    assert error["next"] == full, error

    world.git(clone, "rm", "-q", "--cached", "docs/spec/four.md")
    error = one_error(world.tessr(clone, "adopt", "docs/spec/four.md", "--json"), "E-ADOPT-KNOWN", "docs/spec/four.md")
    assert error["next"] == full.replace("git mv docs/spec/four.md", "mv -n docs/spec/four.md"), error
    world.git(clone, "add", "docs/spec/four.md")

    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--by", "SPEC-4").code == 0
    succeeded = ("the file is SPEC-3, retired: to give the document a new number, rename it, adopt it under its new "
                 "name and land the move: git mv docs/spec/four.md <new name> && tessr adopt <new name> --plan")
    error = one_error(world.tessr(clone, "adopt", "docs/spec/four.md", "--json"), "E-ADOPT-KNOWN", "docs/spec/four.md")
    assert error["next"] == succeeded, error
    world.git(clone, "rm", "-q", "--cached", "docs/spec/four.md")
    error = one_error(world.tessr(clone, "adopt", "docs/spec/four.md", "--json"), "E-ADOPT-KNOWN", "docs/spec/four.md")
    assert error["next"] == succeeded.replace("git mv docs/spec/four.md", "mv -n docs/spec/four.md"), error

    assert world.tessr(clone, "retire", "--now", "CHORE-2", "--force").code == 0
    error = one_error(world.tessr(clone, "adopt", "docs/chores.md#feed-the-cat", "--json"), "E-ADOPT-KNOWN",
                      "docs/chores.md#feed-the-cat")
    assert error["next"] == ("the row is CHORE-2, retired: to give it a new number, change its key and adopt the row "
                             "under its new key"), error


def test_ac25_number_taken_names_relink_only_for_an_unbound_entry(world):
    """`E-ADOPT-NUMBER-TAKEN` names `relink` when the stated number's Entry is unbound in the judged tree; for one
    bound elsewhere, pending or retired the `next:` stays the rename route."""
    remote, clone = landed(world)
    move_and_edit(world, clone, "docs/spec/SPEC-2-two.md", "docs/spec/SPEC-2-second.md")
    error = one_error(world.tessr(clone, "adopt", "docs/spec/SPEC-2-second.md", "--json"), "E-ADOPT-NUMBER-TAKEN",
                      "docs/spec/SPEC-2-second.md")
    assert error["next"] == ("if this file is SPEC-2, rewritten: tessr relink SPEC-2 docs/spec/SPEC-2-second.md; if it is a "
                             "new record: git mv docs/spec/SPEC-2-second.md docs/spec/another.md && tessr adopt "
                             "docs/spec/another.md --plan"), error

    other = world.clone(remote, "other")
    assert world.tessr(other, "mint", "spec", "Elsewhere", "--json").json()["id"] == "SPEC-5"
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    rename = "rename the file to another number, or adopt it without a number in its name"
    for state, path in (("bound", "docs/spec/SPEC-4-copy.md"), ("retired", "docs/spec/SPEC-3-copy.md"),
                        ("pending", "docs/spec/SPEC-5-copy.md")):
        write(clone, {path: f"# A {state} number\n\nBody.\n"})
        error = one_error(world.tessr(clone, "adopt", path, "--json"), "E-ADOPT-NUMBER-TAKEN", path)
        assert error["next"] == rename, (state, error)


def test_ac219_the_last_number_granted_moved_and_edited_names_relink_and_no_fetch(world):
    # refs: AC-219, AC-30
    """`SPEC-1` is the view's counter: at it, not above it, so no fetch could bring what the file states."""
    clone = world.clone(world.seeded_remote(REGISTRIES), "acme")
    ok(world.tessr(clone, "mint", "spec", "One"), "mint SPEC-1")
    world.commit_all(clone, "SPEC-1")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    move_and_edit(world, clone, "docs/spec/SPEC-1-one.md", "docs/spec/SPEC-1-second.md")
    _, found = findings(world, clone)
    assert found[("E-ENTRY-UNREGISTERED", "docs/spec/SPEC-1-second.md")]["next"] == \
        "tessr relink SPEC-1 docs/spec/SPEC-1-second.md", found


def test_ac25_outside_names_the_four_names_a_pattern_or_not(world):
    """AC-25: `docs/spec/README.md`, which the declared pattern covers, is refused with the message that names the four
    and the rename, never the pattern (ADR-5.2)."""
    _, clone = landed(world)
    write(clone, {"docs/spec/README.md": "# Specifications\n\nAn index.\n"})
    error = one_error(world.tessr(clone, "adopt", "docs/spec/README.md", "--json"), "E-ADOPT-OUTSIDE",
                      "docs/spec/README.md")
    assert (error["message"], error["found"]) == (
        "the path is not a candidate document (README.md, index.md, template.md and _template.md are never entries)",
        "docs/spec/README.md"), error
    assert error["next"] == "rename it, then adopt it there: git mv docs/spec/README.md <new path> && tessr adopt <new path> --plan", \
        error


# -- AC-28: the holder a refused relink names --------------------------------------------------------------------

def test_ac28_relink_target_names_its_holder_and_state(world):
    _, clone = landed(world)
    move_and_edit(world, clone, "docs/spec/SPEC-2-two.md", "docs/spec/SPEC-2-second.md")
    write_lf(clone / "docs/chores.md", CHORES.replace("Water the plants", "Water the garden"))
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    cases = [("SPEC-2", "docs/spec/four.md", "a file of SPEC-3 (retired)"),
             ("SPEC-2", "docs/spec/later.md", "a file of SPEC-4 (bound)"),
             ("CHORE-1", "docs/chores.md#feed-the-cat", "a row of CHORE-2 (bound)")]
    for entry_id, target, found in cases:
        error = one_error(world.tessr(clone, "relink", entry_id, target, "--json"), "E-RELINK-TARGET", target)
        assert error["found"] == found, (entry_id, target, error)
        assert "bound to" not in error["found"], error


# -- AC-29: a retired Entry does not follow a move -------------------------------------------------------------

AC29_FOUND = "the file of SPEC-3, retired, moved from docs/spec/four.md"
AC29_NEXT = "git mv docs/spec/old/four.md docs/spec/four.md"
"""AC-29 (ADR-26.2.24.7): the move back alone, a command line that runs as printed; it names no adoption."""


def assert_ac29_finding(world, clone: Path, tree: str) -> None:
    code, found = findings(world, clone, tree)
    assert (code, list(found)) == (1, [("E-ENTRY-UNREGISTERED", "docs/spec/old/four.md")]), (tree, found)
    error = found[("E-ENTRY-UNREGISTERED", "docs/spec/old/four.md")]
    assert (error["found"], error["next"]) == (AC29_FOUND, AC29_NEXT), (tree, error)


def test_ac29_a_retired_entry_does_not_follow_a_move(world):
    _, clone = landed(world)
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    (clone / "docs/spec/old").mkdir()
    world.git(clone, "mv", "docs/spec/four.md", "docs/spec/old/four.md")
    assert_ac29_finding(world, clone, "staged")
    resolved = world.tessr(clone, "resolve", "SPEC-3", "--tree", "staged", "--json")
    assert (resolved.code, resolved.json()["state"]) == (0, "retired"), resolved.out

    world.git(clone, "commit", "-q", "-m", "move the retired file, a later step of the branch")
    assert_ac29_finding(world, clone, "HEAD")


def test_ac29_the_move_back_runs_as_printed_and_the_staged_tree_passes(world):
    """AC-29: the `next:` of the moved retired file, pasted whole into a shell, moves it back, and `check --tree
    staged` then exits 0."""
    _, clone = landed(world)
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    (clone / "docs/spec/old").mkdir()
    world.git(clone, "mv", "docs/spec/four.md", "docs/spec/old/four.md")
    _, found = findings(world, clone, "staged")
    printed = found[("E-ENTRY-UNREGISTERED", "docs/spec/old/four.md")]["next"]
    pasted = run_bounded([git_shell("sh"), "-c", printed], cwd=clone, env=world.env, capture_output=True,
                         encoding="utf-8")
    assert pasted.returncode == 0, f"{printed}: exit {pasted.returncode}\n{pasted.stderr}"
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0, f"after {printed}:\n{staged.out}{staged.err}"


def test_ac29_a_retired_file_moved_and_edited_is_any_candidate(world):
    _, clone = landed(world)
    world.git(clone, "checkout", "-q", "-b", "work")
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    (clone / "docs/spec/old").mkdir()
    move_and_edit(world, clone, "docs/spec/four.md", "docs/spec/old/four.md")
    world.git(clone, "add", "-A")
    code, found = findings(world, clone)
    moved = found[("E-ENTRY-UNREGISTERED", "docs/spec/old/four.md")]
    assert code == 1 and "SPEC-3" not in moved["found"], moved
    assert moved["next"] == question("spec", "docs/spec/old/four.md", "old/four.md", listed=True), moved


# -- AC-30: the hook adopts no candidate an existing Entry may own ---------------------------------------------

def test_ac30_a_moved_and_edited_file_is_withheld_then_relinked(world, tmp_path):
    remote, clone = hooked(world)
    head = world.remote_refs(remote)
    move_and_edit(world, clone, "docs/spec/four.md", "docs/spec/fourth.md")
    world.git(clone, "add", "-A")
    code, lines = hooked_commit(world, clone, tmp_path, "move and edit four")
    assert code != 0 and lines[:1] == ["withheld\tdocs/spec/fourth.md\t(spec holds unbound SPEC-3)"], lines
    assert any(line.startswith("tessr: error[E-ENTRY-UNBOUND]: ") for line in lines[1:]), \
        f"the hook's adoption exits 0, so its check runs and refuses: {lines}"
    assert "nothing to adopt" not in lines, f"a withheld file is not nothing to adopt: {lines}"
    assert world.remote_refs(remote) == head, "a withheld candidate moved a ledger head"
    assert world.tessr(clone, "resolve", "SPEC-4", "--json").json()["path"] == "docs/spec/later.md"

    code, found = findings(world, clone)
    assert code == 1 and sorted(code for code, _ in found) == ["E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"], found
    unbound = next(error for (code, _), error in found.items() if code == "E-ENTRY-UNBOUND")
    assert "SPEC-3" in unbound["message"], unbound
    assert found[("E-ENTRY-UNREGISTERED", "docs/spec/fourth.md")]["next"] == \
        "if it is that entry: tessr relink SPEC-3 docs/spec/fourth.md; if it is a new document: tessr adopt " \
        "docs/spec/fourth.md --plan" + no_record("spec", "fourth.md", listed=True), found

    assert world.tessr(clone, "relink", "SPEC-3", "docs/spec/fourth.md").code == 0
    world.git(clone, "add", ".tessera/moves")
    code, lines = hooked_commit(world, clone, tmp_path, "move and edit four")
    assert (code, lines) == (0, ["nothing to adopt"]), lines


def test_ac30_a_name_stating_an_unbound_number_is_withheld_never_refused(world, tmp_path):
    remote, clone = hooked(world)
    head = world.remote_refs(remote)
    move_and_edit(world, clone, "docs/spec/SPEC-2-two.md", "docs/spec/SPEC-2-second.md")
    world.git(clone, "add", "-A")
    code, lines = hooked_commit(world, clone, tmp_path, "move and edit two")
    assert code != 0 and lines[:1] == ["withheld\tdocs/spec/SPEC-2-second.md\t(spec holds unbound SPEC-2)"], lines
    assert not any("E-ADOPT-NUMBER-TAKEN" in line for line in lines), lines
    assert world.remote_refs(remote) == head
    _, found = findings(world, clone)
    assert found[("E-ENTRY-UNREGISTERED", "docs/spec/SPEC-2-second.md")]["next"] == \
        "tessr relink SPEC-2 docs/spec/SPEC-2-second.md", found


def test_ac30_two_unbound_entries_withhold_every_candidate_of_their_registry(world, tmp_path):
    """Both moves and a new file in one commit: every `spec` candidate withheld, each naming both unbound Entries, in
    path order; each `next:` by what its name states; a `chores` row in the same commit adopted as before."""
    remote, clone = hooked(world)
    head = world.remote_refs(remote)
    move_and_edit(world, clone, "docs/spec/SPEC-2-two.md", "docs/spec/SPEC-2-second.md")
    move_and_edit(world, clone, "docs/spec/four.md", "docs/spec/fourth.md")
    write(clone, {GENERIC[0]: GENERIC[1], "docs/chores.md": CHORES + "\n## Sweep the floor\n\nOn Sundays.\n"})
    world.git(clone, "add", "-A")
    code, lines = hooked_commit(world, clone, tmp_path, "two moves, a new file and a new row")
    reason = "(spec holds unbound SPEC-2, SPEC-3)"
    assert code != 0 and lines[:4] == ["adopted CHORE-3\tdocs/chores.md#sweep-the-floor"] + [
        f"withheld\t{path}\t{reason}" for path in ("docs/spec/SPEC-2-second.md", "docs/spec/fourth.md", GENERIC[0])], \
        f"adopted lines first, then withheld lines in path order: {lines}"
    after = world.remote_refs(remote)
    assert after[SPEC_REF] == head[SPEC_REF] and after[CHORES_REF] != head[CHORES_REF], (head, after)

    _, found = findings(world, clone)
    nexts = {location: error["next"] for (code, location), error in found.items() if code == "E-ENTRY-UNREGISTERED"}
    choice = ("if it is one of the unbound entries SPEC-2, SPEC-3: tessr relink <its id> {path}; if it is a new document: "
              "tessr adopt {path} --plan")
    assert nexts == {"docs/spec/SPEC-2-second.md": "tessr relink SPEC-2 docs/spec/SPEC-2-second.md",
                     "docs/spec/fourth.md": choice.format(path="docs/spec/fourth.md") + no_record("spec", "fourth.md", listed=True),
                     GENERIC[0]: choice.format(path=GENERIC[0]) + no_record("spec", "new.md", listed=True)}, nexts


def test_ac30_a_retired_entrys_moved_file_is_withheld_and_adopted_by_hand(world, tmp_path):
    remote, clone = hooked(world)
    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    head = world.remote_refs(remote)
    (clone / "docs/spec/old").mkdir()
    world.git(clone, "mv", "docs/spec/four.md", "docs/spec/old/four.md")
    code, lines = hooked_commit(world, clone, tmp_path, "move the retired file")
    assert code != 0 and lines[:1] == [f"withheld\tdocs/spec/old/four.md\t({AC29_FOUND})"], lines
    assert world.remote_refs(remote) == head, "a retired entry's moved file was given a number by the hook"
    assert_ac29_finding(world, clone, "staged")

    adopted = world.tessr(clone, "adopt", "docs/spec/old/four.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    assert [(row["id"], row["path"]) for report in adopted.json()["registries"] for row in report["adopted"]] == \
        [("SPEC-5", "docs/spec/old/four.md")], adopted.out


def beside_notes(world) -> tuple[Path, Path]:
    """`hooked`, its configuration declaring `notes` at `docs/notes` too, landed with its Ledger."""
    remote, clone = hooked(world)
    config = clone / ".tessera/registries.toml"
    text = config.read_text("utf-8")
    write_lf(config, text.replace("[registries.spec]", """[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.spec]""", 1))
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    (clone / "docs/notes").mkdir(exist_ok=True)
    return remote, clone


@pytest.mark.parametrize("retired", [False, True], ids=["bound", "retired"])
def test_a_file_moved_to_another_registrys_folder_is_withheld_and_moved_back(world, tmp_path, retired):
    # refs: AC-30
    remote, clone = beside_notes(world)
    if retired:
        assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    head = world.remote_refs(remote)
    world.git(clone, "mv", "docs/spec/four.md", "docs/notes/four.md")
    code, lines = hooked_commit(world, clone, tmp_path, "move four to the notes")
    reason = f"the file of SPEC-3,{' retired,' if retired else ''} moved from docs/spec/four.md"
    assert code != 0 and lines[:1] == [f"withheld\tdocs/notes/four.md\t({reason})"], lines
    assert world.remote_refs(remote) == head, "a moved file was given a number by the hook"
    if retired:
        return
    code, found = findings(world, clone)
    unregistered = found[("E-ENTRY-UNREGISTERED", "docs/notes/four.md")]
    back = "git mv docs/notes/four.md docs/spec/four.md"
    assert code == 1 and sorted(code for code, _ in found) == ["E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"], found
    assert "SPEC-3" in next(error for (code, _), error in found.items() if code == "E-ENTRY-UNBOUND")["message"], found
    assert unregistered["next"] == back, unregistered
    world.git(clone, *back.split()[1:])
    assert findings(world, clone) == (0, {})


def test_a_copy_in_another_registrys_folder_is_adopted(world, tmp_path):
    # refs: AC-30
    _, clone = beside_notes(world)
    write(clone, {"docs/notes/four.md": LANDED["docs/spec/four.md"]})
    world.git(clone, "add", "-A")
    code, lines = hooked_commit(world, clone, tmp_path, "a copy of four")
    assert code == 0 and "adopted NOTE-1\tdocs/notes/four.md" in lines, lines


def test_ac30_a_renamed_row_is_withheld_while_its_old_row_is_unbound(world, tmp_path):
    """`Water the plants`, `CHORE-1`, becomes `Water the plants weekly`: withheld as its row member, and the check names
    the relink."""
    remote, clone = hooked(world)
    head = world.remote_refs(remote)
    write_lf(clone / "docs/chores.md", CHORES.replace("Water the plants", "Water the plants weekly"))
    world.git(clone, "add", "-A")
    code, lines = hooked_commit(world, clone, tmp_path, "rename a chore")
    assert code != 0 and lines[:1] == [
        "withheld\tdocs/chores.md#water-the-plants-weekly\t(chores holds unbound CHORE-1)"], lines
    assert world.remote_refs(remote) == head
    _, found = findings(world, clone)
    rows = [error["next"] for (code, location), error in found.items()
            if code == "E-ENTRY-UNREGISTERED" and location.startswith("docs/chores.md")]
    assert rows == ["if it is that entry: tessr relink CHORE-1 docs/chores.md#water-the-plants-weekly; if it is a new "
                    "document: tessr adopt docs/chores.md#water-the-plants-weekly --plan; if it is no record of chores: write "
                    "it with no level 2 heading"], found


SHALLOW = "(git cannot prove which entry it is: this clone is shallow)"
GRAFTS = "(git cannot prove which entry it is: this repository holds info/grafts)"


def test_ac30_a_registry_whose_history_the_clone_lacks_is_withheld(world):
    """`SPEC-4` followed from `docs/spec/later.md` by an exact move: a depth-1 clone cannot prove the move, nor a clone
    holding `info/grafts`, so every candidate of `spec` that the commit adds or changes is withheld, the moved file included, its
    reason and its `unproven` item naming which (decided 2026-11-11)."""
    remote, full = landed(world, policy=True)
    world.git(full, "mv", "docs/spec/later.md", "docs/spec/latest.md")
    world.commit_all(full, "an exact move, followed")
    world.git(full, "push", "-q", "origin", "main")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.tessr(shallow, "setup", "converge").code == 0
    graft = full / ".git/info/grafts"
    graft.parent.mkdir(exist_ok=True)
    write_lf(graft, world.git(full, "rev-parse", "HEAD") + "\n")
    for clone, reason, unproven in ((shallow, SHALLOW, "shallow"), (full, GRAFTS, "grafts")):
        heads = world.remote_refs(remote)
        write(clone, {GENERIC[0]: GENERIC[1],
                      "docs/spec/latest.md": LANDED["docs/spec/later.md"] + "\nA line the commit adds.\n"})
        world.git(clone, "add", "-A")
        text = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=clone, env=world.env,
                           capture_output=True, encoding="utf-8")
        withheld = ["docs/spec/latest.md", GENERIC[0]]
        assert text.stdout.splitlines()[:2] == [f"withheld\t{path}\t{reason}" for path in withheld], \
            "the hook prints its adoption first, as tessr adopt prints it: " + text.stdout + text.stderr
        payload = hook_adoption(world, clone)
        assert payload["withheld"] == [{"registry": "spec", "path": path, "unproven": unproven}
                                       for path in withheld], payload
        assert world.remote_refs(remote) == heads, f"{unproven}: a withheld file got a row"


def hook_adoption(world, clone: Path) -> dict:
    """The commit hook's adoption, `POST /v1/adopt` with `staged_if_policy`, the request `tessr system pre-commit`
    sends first, answered 200."""
    from support.mcp import engine_post

    status, direct = engine_post(world, clone, "POST", "/v1/adopt", {"staged_if_policy": True, "plan": False},
                                 door=False)
    assert status == 200, direct
    return json.loads(direct)


def test_ac30_json_lists_each_withheld_file_in_path_order(world):
    """The commit hook's adoption (`tessr system pre-commit`'s first step) as the engine answers it: `withheld` beside `registries`, one object per file, its
    unbound Entries or its retired Entry and the path it moved from; absent when nothing is withheld."""
    _, clone = landed(world, policy=True)
    write(clone, {"docs/spec/alone.md": "# Alone\n\nNo entry can own it.\n"})
    world.git(clone, "add", "-A")
    nothing = hook_adoption(world, clone)
    assert "withheld" not in nothing, nothing
    world.git(clone, "reset", "-q", "--hard", "HEAD")

    move_and_edit(world, clone, "docs/spec/SPEC-2-two.md", "docs/spec/SPEC-2-second.md")
    write(clone, {GENERIC[0]: GENERIC[1]})
    world.git(clone, "add", "-A")
    unbound = hook_adoption(world, clone)
    assert unbound["withheld"] == [
        {"registry": "spec", "path": "docs/spec/SPEC-2-second.md", "unbound": ["SPEC-2"]},
        {"registry": "spec", "path": GENERIC[0], "unbound": ["SPEC-2"]}], unbound
    assert "registries" in unbound, unbound
    world.git(clone, "reset", "-q", "--hard", "HEAD")

    assert world.tessr(clone, "retire", "--now", "SPEC-3", "--force").code == 0
    (clone / "docs/spec/old").mkdir()
    world.git(clone, "mv", "docs/spec/four.md", "docs/spec/old/four.md")
    retired = hook_adoption(world, clone)
    assert retired["withheld"] == [
        {"registry": "spec", "path": "docs/spec/old/four.md", "retired": "SPEC-3", "from": "docs/spec/four.md"}], \
        retired
