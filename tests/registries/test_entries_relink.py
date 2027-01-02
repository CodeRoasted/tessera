"""Relink travels with its branch (ADR-5.2): AC-28's clauses, AC-2's move notice and AC-13's E-MINT-EXISTS.
`tessr relink <id> <path>` appends a `relink` line to the tree's moves file and writes no Ledger; the tree that holds
the line binds the Entry at its new path; `sync` records a landed line once, and on a branch writes the line a merge or
a squash would not follow.

The fixture is a bare remote whose `main` binds `DEC-1` at `docs/adr/old.md`, cited from `docs/plan.md`, beside a
File registry `risks` of table rows keyed by text. `DEC` and `RISK` are prefixes this repository does not declare
(the criterion's `ADR` is one it does)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from support.check import shim
from support.scratch import VIEW
from support.world import TEMPLATE_LEFT_BEHIND, local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "relink"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.risks]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risks.storage]
kind = "file"
path = "docs/risks.md"

[registries.risks.rows]
on = "table"
column = "Risk"
key = "text"
"""
OLD, NEW, OTHER = "docs/adr/old.md", "docs/adr/new.md", "docs/adr/other.md"
OLD_TEXT = "# Old\n\nThe first decision, its body long enough to be a document.\n"
EDIT = "\nEdited on the branch.\n"
RISKS = "# Risks\n\n| Risk | Meaning |\n|---|---|\n| Flood | Water |\n| Fire | Heat |\n"
FILES = {OLD: OLD_TEXT, "docs/plan.md": "see DEC-1\n", "docs/risks.md": RISKS}
MOVES = ".tessera/moves"
LINE = f"relink\tDEC-1\t{NEW}\n"
ADR = "refs/tessera/alloc/adr"


def landed(world, name: str = "a") -> tuple[Path, Path]:
    """The fixture's remote and a clone of it, converged: `DEC-1` bound at `docs/adr/old.md`, the rows `RISK-1` (Flood)
    and `RISK-2` (Fire)."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    a = world.clone(remote, name)
    assert world.tessr(a, "setup", "converge").code == 0
    adopted = world.tessr(a, "adopt", OLD, "docs/risks.md", "--json")
    assert adopted.code == 0, adopted.out
    world.git(a, "fetch", "-q", "origin", *VIEW)
    assert resolved(world, a, "DEC-1", "default") == ("bound", OLD), "the premise: DEC-1 bound at old.md"
    return remote, a


def resolved(world, repo: Path, address: str, tree: str = "worktree") -> tuple[str, str | None]:
    result = world.tessr(repo, "resolve", address, "--tree", tree, "--json")
    payload = result.json()
    return (payload["state"], payload.get("path")) if result.code == 0 else (payload["error"]["code"], None)


def findings(world, repo: Path, tree: str = "worktree") -> list[tuple[str, str]]:
    checked = world.tessr(repo, "check", "--tree", tree, "--json")
    return sorted((error["code"], error["location"]) for error in checked.json().get("errors", []))


def all_refs(world, remote: Path, clone: Path) -> tuple[dict[str, str], str]:
    return world.remote_refs(remote), world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)",
                                                "refs/tessera/")


def moves_of(repo: Path) -> str | None:
    path = repo / MOVES
    return path.read_text("utf-8") if path.exists() else None


def moved_and_edited(world, repo: Path, branch: str = "refactor", target: str = NEW, steps: int = 1) -> None:
    """On a new branch `branch`: `docs/adr/old.md` moved to `target` and edited, in one commit or in two."""
    world.git(repo, "checkout", "-q", "-b", branch)
    world.git(repo, "mv", OLD, target)
    if steps == 2:
        world.git(repo, "commit", "-q", "-m", "move")
    with (repo / target).open("a", encoding="utf-8", newline="\n") as file:
        file.write(EDIT)
    world.commit_all(repo, "edit" if steps == 2 else "move and edit")


def copy_of(world, repo: Path, name: str) -> Path:
    """A byte copy of `repo`, its origin the same remote, less what its engine left."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    runtime = repo / ".git/tessera"

    def left_behind(directory: str, names: list[str]) -> set[str]:
        return set(names) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()

    copy = world.root / name
    shutil.copytree(repo, copy, symlinks=True, ignore=left_behind)
    return copy


def files_of(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def ledger_commits(world, remote: Path) -> int:
    return int(world.git(remote, "rev-list", "--count", ADR))


# -- in the tree -----------------------------------------------------------------------------------------------------

def test_ac28_relink_appends_its_line_writes_no_ledger_and_needs_no_remote(world):
    """On `refactor`, moved and edited in one commit: the relink appends its one line and writes no Ledger, the same
    with the remote unreachable; committed, `refactor` binds `DEC-1` at its new path; `main`, unmerged, keeps every
    finding it had, in this clone and in another, and no `E-CITE-PENDING`."""
    remote, a = landed(world)
    before = findings(world, a, "default")
    moved_and_edited(world, a)
    offline = copy_of(world, a, "offline")
    world.git(offline, "remote", "set-url", "origin", str(world.root / "unreachable.git"))
    refs = all_refs(world, remote, a)
    relinked = world.tessr(a, "relink", "DEC-1", NEW, "--json")
    assert relinked.code == 0, relinked.out
    assert moves_of(a) == LINE, "the relink appends exactly its line"
    assert all_refs(world, remote, a) == refs, "a relink wrote a Ledger"
    away = world.tessr(offline, "relink", "DEC-1", NEW)
    assert away.code == 0, f"with the remote unreachable: {away.err}"
    assert files_of(offline) == files_of(a), "the offline relink wrote other bytes"
    world.commit_all(a, "the relink line")
    world.git(a, "push", "-q", "origin", "refactor")
    assert world.tessr(a, "check", "--tree", "HEAD").code == 0
    assert resolved(world, a, "DEC-1", "HEAD") == ("relinked", NEW)
    world.git(a, "checkout", "-q", "main")
    b = world.clone(remote, "b")
    world.git(b, "fetch", "-q", "origin", *VIEW)
    for clone in (a, b):
        found = findings(world, clone, "default")
        assert found == before, (clone.name, found)
        assert "E-CITE-PENDING" not in [code for code, _ in found]


def land(world, repo: Path, branch: str, how: str) -> None:
    world.git(repo, "checkout", "-q", "main")
    if how == "squash":
        world.git(repo, "merge", "-q", "--squash", branch)
        world.git(repo, "commit", "-q", "-m", f"squashed {branch}")
    elif how == "ff":
        world.git(repo, "merge", "-q", "--ff-only", branch)
    else:
        world.git(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
    world.git(repo, "push", "-q", "origin", "main")


@pytest.mark.parametrize("how", ["merge", "squash"])
def test_ac28_a_landed_relink_binds_before_any_write_and_sync_records_it_once(world, how):
    remote, a = landed(world)
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.commit_all(a, "the relink line")
    refs = world.remote_refs(remote)
    land(world, a, "refactor", how)
    assert resolved(world, a, "DEC-1", "default") == ("relinked", NEW), "the landed line binds DEC-1"
    assert world.tessr(a, "check", "--tree", "default").code == 0
    assert world.remote_refs(remote) == refs, "binding the landed line wrote a Ledger"
    b = world.clone(remote, "b")
    commits = ledger_commits(world, remote)
    synced = world.tessr(b, "sync", "--json")
    assert synced.code == 0, synced.out
    assert len(synced.json()["moves"]) == 1, synced.out
    assert ledger_commits(world, remote) == commits + 1, "one Ledger commit records the move"
    assert world.ledger_file(remote, ADR, "op") == "relink 1\n"
    assert world.ledger_file(remote, ADR, "entries").split("\n")[0].split("\t")[:3] == ["1", "active", "new.md"]
    again = world.tessr(b, "sync", "--json")
    assert (again.code, again.json()["moves"], ledger_commits(world, remote)) == (0, [], commits + 1), again.out
    assert LINE not in (moves_of(b) or ""), "the sync that records the line deletes it from the working tree"


def test_ac28_an_abandoned_relink_branch_moves_no_ledger_and_changes_no_verdict_of_main(world):
    remote, a = landed(world)
    before, refs = findings(world, a, "default"), world.remote_refs(remote)
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.commit_all(a, "the relink line")
    world.git(a, "push", "-q", "origin", "refactor")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "branch", "-q", "-D", "refactor")
    world.git(a, "push", "-q", "origin", "--delete", "refactor")
    assert world.remote_refs(remote) == refs, "an abandoned relink moved a Ledger ref"
    assert findings(world, a, "default") == before
    b = world.clone(remote, "b")
    world.git(b, "fetch", "-q", "origin", *VIEW)
    assert findings(world, b, "default") == before


# -- squash-proof ----------------------------------------------------------------------------------------------------

def test_ac28_sync_on_a_branch_writes_the_line_a_squash_needs(world):
    """A branch that moves the file in one commit and edits it in the next: `sync --plan` lists the relink, `sync`
    appends the line, and the branch squashed onto `main` binds `DEC-1` at its new path."""
    remote, a = landed(world)
    moved_and_edited(world, a, steps=2)
    plan = world.tessr(a, "sync", "--plan", "--json")
    assert plan.code == 0 and plan.json()["relinks"] == [{"id": "DEC-1", "path": NEW}], plan.out
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0 and synced.json()["relinks"] == [{"id": "DEC-1", "path": NEW}], synced.out
    assert moves_of(a) == LINE
    assert synced.json()["next"] == ('git add .tessera/.gitattributes .tessera/moves && git commit -m "Record what '
                                     'tessr sync wrote"'
                                     ' -- .tessera/.gitattributes .tessera/moves; land that commit on main (merge or pull request)'), \
        "the line it appended, committed on the branch, then landed"
    world.commit_all(a, "the line sync wrote")
    land(world, a, "refactor", "squash")
    assert resolved(world, a, "DEC-1", "default") == ("relinked", NEW)
    assert world.tessr(a, "check", "--tree", "default").code == 0


@pytest.mark.parametrize("change", ["none", "line-endings"])
def test_ac28_a_move_the_move_rule_follows_gets_no_line(world, change):
    """An exact move, or a move whose only other change flips line endings (the same Entry under the move rule's
    masked form): `sync --plan` lists no relink and `sync` writes no line."""
    _, a = landed(world)
    world.git(a, "checkout", "-q", "-b", "refactor")
    world.git(a, "mv", OLD, NEW)
    world.git(a, "commit", "-q", "-m", "move")
    if change == "line-endings":
        (a / NEW).write_bytes(OLD_TEXT.replace("\n", "\r\n").encode("utf-8"))
        world.commit_all(a, "line endings")
    plan = world.tessr(a, "sync", "--plan", "--json")
    assert plan.code == 0 and plan.json()["relinks"] == [], plan.out
    assert world.tessr(a, "sync").code == 0
    assert moves_of(a) is None, "sync wrote a line for a move the move rule follows"


def test_ac28_squashed_without_the_line_main_relinks_it(world):
    remote, a = landed(world)
    moved_and_edited(world, a, steps=2)
    land(world, a, "refactor", "squash")
    found = findings(world, a, "default")
    assert ("E-ENTRY-UNBOUND", OLD) in found and ("E-ENTRY-UNREGISTERED", NEW) not in found, f"the default branch tells a new file, and refuses none: {found}"
    relinked = world.tessr(a, "relink", "DEC-1", NEW)
    assert relinked.code == 0, relinked.err
    assert moves_of(a) == LINE
    world.commit_all(a, "the relink line, on main")
    assert world.tessr(a, "check", "--tree", "HEAD").code == 0
    assert resolved(world, a, "DEC-1", "HEAD") == ("relinked", NEW)


# -- the moves file's relink lines -----------------------------------------------------------------------------------

def test_ac28_two_relink_lines_for_one_entry_conflict_and_neither_is_followed(world):
    _, a = landed(world)
    moved_and_edited(world, a)
    write_lf(a / OTHER, OLD_TEXT + EDIT)
    world.commit_all(a, "another copy")
    neither = findings(world, a)
    write_lf(a / MOVES, LINE + f"relink\tDEC-1\t{OTHER}\n")
    found = findings(world, a)
    assert [location for code, location in found if code == "E-MOVES-CONFLICT"] == [f"{MOVES}:1:1", f"{MOVES}:2:1"], \
        found
    assert [item for item in found if item[0] != "E-MOVES-CONFLICT"] == neither, "DEC-1 is judged as with neither"
    write_lf(a / MOVES, LINE + LINE)
    assert findings(world, a) == [], "two identical lines count as one"
    write_lf(a / MOVES, LINE)
    before = files_of(a)
    refused = world.tessr(a, "relink", "DEC-1", OTHER, "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MOVES-CONFLICT"), refused.out
    assert files_of(a) == before, "a refused relink wrote"


@pytest.mark.parametrize("why", ["moved back", "retired", "absent"])
def test_ac28_a_stale_relink_line_is_refused_and_ignored(world, why):
    """A `relink` line whose Entry is retired, or whose path the tree does not hold, the file moved back to its first name
    or never there: `E-MOVES-LINE` at its line, and `DEC-1` judged as without it."""
    _, a = landed(world)
    if why == "retired":
        assert world.tessr(a, "retire", "--now", "DEC-1", "--force", "--reason", "gone").code == 0
        world.git(a, "fetch", "-q", "origin", *VIEW)
    target = "docs/adr/nowhere.md" if why == "absent" else NEW
    if why == "retired":
        write_lf(a / NEW, OLD_TEXT + EDIT)
    without = findings(world, a)
    write_lf(a / MOVES, f"relink\tDEC-1\t{target}\n")
    found = findings(world, a)
    assert [item for item in found if item[0] == "E-MOVES-LINE"] == [("E-MOVES-LINE", f"{MOVES}:1:1")], found
    assert [item for item in found if item[0] != "E-MOVES-LINE"] == without, "DEC-1 is judged as without the line"


def test_ac28_retire_is_refused_while_the_working_tree_relinks_the_entry(world):
    remote, a = landed(world)
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    refs = all_refs(world, remote, a)
    bound = world.tessr(a, "retire", "--now", "DEC-1", "--reason", "gone", "--json")
    assert (bound.code, bound.error()["code"]) == (1, "E-RETIRE-BOUND"), \
        "the relink line guards the write and is judged after every refusal that decides it (ADR-26.2.24.2)"
    refused = world.tessr(a, "retire", "--now", "DEC-1", "--reason", "gone", "--force", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-RETIRE-STATE"), refused.out
    assert all_refs(world, remote, a) == refs, "a refused retire moved a Ledger ref"
    (a / MOVES).unlink()
    assert world.tessr(a, "retire", "--now", "DEC-1", "--force", "--reason", "gone").code == 0


# -- under the hook --------------------------------------------------------------------------------------------------

def commit_with(world, repo: Path, env: dict[str, str], *argv: str) -> subprocess.CompletedProcess:
    return run_bounded(["git", "commit", "-q", "-m", "attempt", *argv], cwd=repo, env=env, capture_output=True,
                       encoding="utf-8")


def refused_with(output: str, codes: tuple[str, ...], relink: str) -> None:
    lines = output.splitlines()
    for code in codes:
        at = next(index for index, line in enumerate(lines) if line.startswith(f"tessr: error[{code}]"))
        assert relink in lines[at + 1], (code, lines[at + 1])


def test_ac28_under_the_hook_a_moved_file_and_a_rekeyed_row_pass_once_relinked(world, tmp_path):
    remote, a = landed(world)
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(a, "setup", "hooks").code == 0
    before = findings(world, a, "default")
    world.git(a, "checkout", "-q", "-b", "refactor")
    world.git(a, "mv", OLD, NEW)
    with (a / NEW).open("a", encoding="utf-8", newline="\n") as file:
        file.write(EDIT)
    world.git(a, "add", "-A")
    refused = commit_with(world, a, env)
    assert refused.returncode != 0, refused.stdout + refused.stderr
    refused_with(refused.stdout + refused.stderr, ("E-ENTRY-UNREGISTERED", "E-ENTRY-UNBOUND"),
                 f"tessr relink DEC-1 {NEW}")
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.git(a, "add", MOVES)
    passed = commit_with(world, a, env)
    assert passed.returncode == 0, passed.stdout + passed.stderr

    write_lf(a / "docs/risks.md", RISKS.replace("| Flood | Water |", "| Deluge | Water |"))
    world.git(a, "add", "docs/risks.md")
    rekeyed = commit_with(world, a, env)
    assert rekeyed.returncode != 0, rekeyed.stdout + rekeyed.stderr
    refused_with(rekeyed.stdout + rekeyed.stderr, ("E-ENTRY-UNREGISTERED", "E-ENTRY-UNBOUND"),
                 "tessr relink RISK-1 docs/risks.md#deluge")
    assert world.tessr(a, "relink", "RISK-1", "docs/risks.md#deluge").code == 0
    world.git(a, "add", MOVES)
    rows = commit_with(world, a, env)
    assert rows.returncode == 0, rows.stdout + rows.stderr
    world.git(a, "checkout", "-q", "main")
    assert findings(world, a, "default") == before, "main's verdicts changed"


# -- merged with a merge commit: the move notice ---------------------------------------------------------------------

def test_ac30_an_unregistered_file_staged_beside_a_storage_change_is_refused_after_a_committed_relink(world):
    # refs: AC-30
    _, a = landed(world)
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.commit_all(a, "relink")
    table = a / ".tessera/registries.toml"
    write_lf(table, table.read_text("utf-8").replace('path = "docs/adr"\n', 'path = "docs/adr"\nexclude = ["old/**"]\n'))
    write_lf(a / OTHER, "# Other\n\nA new document.\n")
    world.git(a, "add", "-A")
    assert findings(world, a, "staged") == [("E-ENTRY-UNREGISTERED", OTHER)]


def test_ac28_a_two_step_move_is_noticed_on_its_branch_and_bound_once_sync_writes_its_line(world, tmp_path):
    """Moved in one commit and edited in the next, no line: `check --tree staged` exits 0 with the move notice,
    `"branch"` and `"unfollowed"` in its JSON, and the commit hook prints it; the merge commit `git merge --no-ff`
    makes refuses `DEC-1` unbound. After `sync` on the branch the notice is gone and the same merge binds it. A
    fast-forward needs no line."""
    remote, a = landed(world)
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(a, "setup", "hooks").code == 0
    world.git(a, "checkout", "-q", "-b", "refactor")
    world.git(a, "mv", OLD, NEW)
    assert commit_with(world, a, env).returncode == 0
    with (a / NEW).open("a", encoding="utf-8", newline="\n") as file:
        file.write(EDIT)
    world.git(a, "add", "-A")
    staged = world.tessr(a, "check", "--tree", "staged", "--json")
    assert staged.code == 0, staged.out
    assert (staged.json()["branch"], staged.json()["unfollowed"]) == ("refactor", [{"id": "DEC-1", "path": NEW}])
    assert "tessr: notice[move]" in world.tessr(a, "check", "--tree", "staged").out
    hooked = commit_with(world, a, env)
    assert hooked.returncode == 0 and "notice[move]" in hooked.stdout + hooked.stderr, hooked.stdout + hooked.stderr
    fast = copy_of(world, a, "fast")

    world.git(a, "checkout", "-q", "main")
    stopped = run_bounded(["git", "merge", "-q", "--no-ff", "-m", "merge refactor", "refactor"], cwd=a, env=env,
                          capture_output=True, encoding="utf-8")
    assert stopped.returncode == 1 and f"error[E-ENTRY-UNBOUND]: {OLD}" in stopped.stdout + stopped.stderr, \
        f"the merge hook let a merge that does not follow the move complete: {stopped}"
    world.git(a, "commit", "-q", "--no-edit", "--no-verify")
    assert ("E-ENTRY-UNBOUND", OLD) in findings(world, a, "HEAD"), "a merge commit does not follow the move"
    world.git(a, "reset", "-q", "--hard", "HEAD~1")
    world.git(a, "checkout", "-q", "refactor")
    assert world.tessr(a, "sync").code == 0
    world.git(a, "add", MOVES)
    noticed = world.tessr(a, "check", "--tree", "staged", "--json")
    assert "unfollowed" not in noticed.json(), noticed.out
    world.commit_all(a, "the line sync wrote")
    world.git(a, "checkout", "-q", "main")
    merged = run_bounded(["git", "merge", "-q", "--no-ff", "-m", "merge refactor", "refactor"], cwd=a, env=env,
                         capture_output=True, encoding="utf-8")
    assert merged.returncode == 0, merged
    assert world.tessr(a, "check", "--tree", "HEAD").code == 0
    assert resolved(world, a, "DEC-1", "HEAD") == ("relinked", NEW)

    world.git(fast, "checkout", "-q", "main")
    world.git(fast, "merge", "-q", "--ff-only", "refactor")
    assert world.tessr(fast, "check", "--tree", "HEAD").code == 0, "a fast-forward keeps each commit's move"


# -- moved to a name main still holds ---------------------------------------------------------------------------------

OTHER_TEXT = "# Other\n\nA document of its own, beside the first decision, with no line of that one.\n"
HELD_NOTICE = ["tessr: notice[move]: branch refactor moves DEC-1 to a name main still holds: a merge or a squash will "
               "not follow it until tessr sync writes its relink line", "  next: tessr sync"]
EDIT_NOTICE = ["tessr: notice[move]: branch refactor moves and edits DEC-1: a merge or a squash will not follow it "
               "until tessr sync writes its relink line", "  next: tessr sync"]
HELD_LINE = f"relink\tDEC-1\t{OTHER}\n"


def beside_other(world) -> Path:
    """A clone of the fixture whose `main` also holds `docs/adr/other.md`, which is no Entry."""
    _, a = landed(world)
    write_lf(a / OTHER, OTHER_TEXT)
    world.commit_all(a, "other.md")
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin", *VIEW)
    return a


def moved_onto_other(world, a: Path, drafting: bool = False) -> None:
    """On `refactor`: `other.md` deleted in one commit, `old.md` moved there, unedited, in the next."""
    world.git(a, "checkout", "-q", "-b", "refactor")
    if drafting:
        started = world.tessr(a, "draft", "start")
        assert started.code == 0, started.err
        world.commit_all(a, "Draft every act")
    world.git(a, "rm", "-q", OTHER)
    world.git(a, "commit", "-q", "-m", "other.md deleted")
    world.git(a, "mv", OLD, OTHER)
    world.git(a, "commit", "-q", "-m", "old.md moved to other.md")


def move_notices(world, a: Path) -> tuple[list[str], list[dict]]:
    """The move notices of `check --tree staged`, which exits 0: their lines, each with the line below it, and the
    items of `"unfollowed"`."""
    text, told = (world.tessr(a, "check", "--tree", "staged", *flags) for flags in ((), ("--json",)))
    assert (text.code, told.code) == (0, 0), text.out + text.err
    lines = text.out.splitlines()
    found = [line for index, line in enumerate(lines) if line.startswith("tessr: notice[move]")
             for line in lines[index:index + 2]]
    return found, told.json().get("unfollowed", [])


def lands_by(world, a: Path, how: str) -> None:
    """`refactor` landed on this clone's `main`; by a rebase, after a commit of `main`'s own."""
    if how == "rebase":
        world.git(a, "checkout", "-q", "main")
        write_lf(a / "docs/beside.md", "# Beside\n")
        world.commit_all(a, "a commit of main's own")
        world.git(a, "checkout", "-q", "refactor")
        world.git(a, "rebase", "-q", "main")
    land(world, a, "refactor", "ff" if how == "rebase" else how)


def test_a_move_to_a_name_main_still_holds_is_noticed_in_its_own_words(world):
    # refs: AC-28
    a = beside_other(world)
    moved_onto_other(world, a)
    assert move_notices(world, a) == (HELD_NOTICE, [{"id": "DEC-1", "path": OTHER, "held": True}])


def test_sync_writes_the_line_of_a_move_to_a_name_main_still_holds_and_the_notice_goes(world):
    # refs: AC-28
    a = beside_other(world)
    moved_onto_other(world, a)
    plan = world.tessr(a, "sync", "--plan")
    assert f"would relink DEC-1 {OTHER}" in plan.out.splitlines(), plan.out + plan.err
    synced = world.tessr(a, "sync")
    assert f"relinked DEC-1 {OTHER} (line in .tessera/moves)" in synced.out.splitlines(), synced.out + synced.err
    assert moves_of(a) == HELD_LINE
    world.git(a, "add", MOVES)
    assert move_notices(world, a) == ([], [])


@pytest.mark.parametrize("how", ["merge", "squash"])
@pytest.mark.parametrize("line", ["sync", "validation"])
def test_a_move_to_a_name_main_still_holds_lands_bound_once_its_line_is_written(world, line, how):
    # refs: AC-28
    """`tessr sync` as the notice's `next:` names it, or the validation of a branch that drafts, and its files
    committed: nothing else is done before the landing."""
    a = beside_other(world)
    moved_onto_other(world, a, drafting=line == "validation")
    written = world.tessr(a, *(("sync",) if line == "sync" else ("draft", "stop")))
    assert written.code == 0, written.out + written.err
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--allow-empty", "-m", "what the command wrote")
    assert move_notices(world, a) == ([], [])
    lands_by(world, a, how)
    assert findings(world, a, "default") == [], f"{line}, then a {how}: DEC-1 is bound at other.md"
    assert resolved(world, a, "DEC-1", "default") == ("relinked", OTHER)


@pytest.mark.parametrize("how, bound", [("merge", False), ("squash", False), ("ff", True), ("rebase", True)])
def test_with_no_line_a_move_to_a_name_main_still_holds_lands_bound_only_commit_by_commit(world, how, bound):
    # refs: AC-28
    a = beside_other(world)
    moved_onto_other(world, a)
    lands_by(world, a, how)
    unbound = [code for code, _ in findings(world, a, "default") if code == "E-ENTRY-UNBOUND"]
    assert unbound == ([] if bound else ["E-ENTRY-UNBOUND"])
    if bound:
        assert resolved(world, a, "DEC-1", "default")[1] == OTHER


def test_a_plain_rename_to_a_free_name_gets_no_notice_and_no_line(world):
    # refs: AC-28
    """The branch deletes `other.md`, which `main` holds: it is not the name the Entry takes."""
    a = beside_other(world)
    world.git(a, "checkout", "-q", "-b", "refactor")
    world.git(a, "rm", "-q", OTHER)
    world.git(a, "mv", OLD, NEW)
    world.git(a, "commit", "-q", "-m", "old.md moved to new.md, other.md deleted")
    assert move_notices(world, a) == ([], [])
    synced = world.tessr(a, "sync")
    assert (synced.code, moves_of(a)) == (0, None), synced.out + synced.err


@pytest.mark.parametrize("target", [NEW, OTHER], ids=["free-name", "held-name"])
def test_a_move_with_an_edit_keeps_its_own_words(world, target):
    # refs: AC-28
    """To a free name, the notice of a move with an edit; to a name `main` still holds, the notice of that name, whose
    item holds `"held": true`, and the default branch named beside it."""
    a = beside_other(world)
    if target == OTHER:
        moved_onto_other(world, a)
    else:
        world.git(a, "checkout", "-q", "-b", "refactor")
        world.git(a, "rm", "-q", OTHER)
        world.git(a, "mv", OLD, NEW)
        world.git(a, "commit", "-q", "-m", "old.md moved to new.md, other.md deleted")
    with (a / target).open("a", encoding="utf-8", newline="\n") as file:
        file.write(EDIT)
    world.commit_all(a, "edit")
    if target == NEW:
        assert move_notices(world, a) == (EDIT_NOTICE, [{"id": "DEC-1", "path": NEW}])
    else:
        assert move_notices(world, a) == (HELD_NOTICE, [{"id": "DEC-1", "path": OTHER, "held": True}])
    told = world.tessr(a, "check", "--tree", "staged", "--json").json()
    assert (told["branch"], told.get("default_branch")) == ("refactor", "main" if target == OTHER else None)


# -- left pending by an earlier build --------------------------------------------------------------------------------

def test_ac28_an_entry_recorded_at_a_file_main_never_held_is_pending_until_relinked_on_main(world):
    """The Ledger records `DEC-1` at `docs/adr/new.md`, a file `main` never held: a relink recorded from a branch whose
    landing was then undone on `main`, as an earlier build's relink from an abandoned branch left it. Each Citation of
    `DEC-1` is `E-CITE-PENDING`; `tessr relink DEC-1 docs/adr/old.md` on `main` appends its line, with which `check`
    binds `DEC-1` at `docs/adr/old.md`, and `sync` records it once the line has landed."""
    remote, a = landed(world)
    landed_at = world.git(a, "rev-parse", "main")
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.commit_all(a, "the relink line")
    land(world, a, "refactor", "merge")
    assert world.tessr(a, "sync").code == 0
    assert world.ledger_file(remote, ADR, "entries").split("\n")[0].split("\t")[:3] == ["1", "active", "new.md"]
    world.git(a, "reset", "-q", "--hard", landed_at)
    world.git(a, "push", "-q", "-f", "origin", "main")
    c = world.clone(remote, "c")
    world.git(c, "fetch", "-q", "origin", *VIEW)
    found = findings(world, c, "default")
    assert ("E-CITE-PENDING", "docs/plan.md:1:5") in found, found
    relinked = world.tessr(c, "relink", "DEC-1", OLD)
    assert relinked.code == 0, relinked.err
    assert moves_of(c) == f"relink\tDEC-1\t{OLD}\n"
    assert resolved(world, c, "DEC-1") == ("relinked", OLD)
    assert "E-CITE-PENDING" not in [code for code, _ in findings(world, c)]
    world.commit_all(c, "relinked on main")
    world.git(c, "push", "-q", "origin", "main")
    assert world.tessr(c, "sync").code == 0
    assert world.ledger_file(remote, ADR, "op") == "relink 1\n"
    assert world.ledger_file(remote, ADR, "entries").split("\n")[0].split("\t")[:3] == ["1", "active", "old.md"]


def pending_on_main(world) -> tuple[Path, Path]:
    """The fixture whose Ledger records `DEC-1` at `docs/adr/new.md`, a file `main` never held, as an earlier build's
    relink from a branch that never landed left it, `main` declaring `policy.adopt_on_commit = true`; a fresh clone
    `c` of it, its ledgers fetched."""
    remote, a = landed(world)
    world.write_config(a, REGISTRIES + "\n[policy]\nadopt_on_commit = true\n")
    world.commit_all(a, "the adopt-on-commit policy")
    world.git(a, "push", "-q", "origin", "main")
    landed_at = world.git(a, "rev-parse", "main")
    moved_and_edited(world, a)
    assert world.tessr(a, "relink", "DEC-1", NEW).code == 0
    world.commit_all(a, "the relink line")
    land(world, a, "refactor", "merge")
    assert world.tessr(a, "sync").code == 0
    world.git(a, "reset", "-q", "--hard", landed_at)
    world.git(a, "push", "-q", "-f", "origin", "main")
    c = world.clone(remote, "c")
    world.git(c, "fetch", "-q", "origin", *VIEW)
    assert world.ledger_file(remote, ADR, "entries").split("\n")[0].split("\t")[:3] == ["1", "active", "new.md"]
    return remote, c


def test_ac28_the_hook_withholds_a_pending_entrys_earlier_file_and_names_relink_never_adopt(world, tmp_path):
    """A commit staging `docs/adr/old.md`, the earlier file of the pending `DEC-1`, under the adopt-on-commit policy:
    the hook withholds it, writing no row, which would give the document a second number, and the check refuses it
    `E-ENTRY-UNREGISTERED` with `next: tessr relink DEC-1 docs/adr/old.md`; `resolve DEC-1` is `E-RESOLVE-PENDING`
    with its relink `next:`. A candidate that is no pending Entry's earlier file is adopted as before."""
    remote, c = pending_on_main(world)
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(c, "setup", "hooks").code == 0
    entries = world.ledger_file(remote, ADR, "entries")
    write_lf(c / OLD, OLD_TEXT + "\nTouched on main.\n")
    world.git(c, "add", OLD)
    refused = commit_with(world, c, env)
    assert refused.returncode != 0, refused.stdout + refused.stderr
    assert world.ledger_file(remote, ADR, "entries") == entries, "the hook adopted the pending Entry's earlier file"
    lines = (refused.stdout + refused.stderr).splitlines()
    at = next(index for index, line in enumerate(lines) if line.startswith(f"tessr: error[E-ENTRY-UNREGISTERED]: {OLD}"))
    assert lines[at + 1] == f"  next: tessr relink DEC-1 {OLD}", lines[at + 1]
    assert "tessr adopt" not in lines[at + 1]
    pending = world.tessr(c, "resolve", "DEC-1", "--json").error()
    assert (pending["code"], pending["next"]) == (
        "E-RESOLVE-PENDING", "fetch origin/main, on which it may have landed since this clone last fetched it: tessr "
        "system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the "
        "document under another name: tessr relink DEC-1 <its file in this tree>"), pending
    world.git(c, "reset", "-q", OLD)
    world.git(c, "checkout", "-q", "--", OLD)
    write_lf(c / "docs/adr/later.md", "# Later\n\nA new document.\n")
    world.git(c, "add", "docs/adr/later.md")
    adopted = commit_with(world, c, env)
    assert adopted.returncode == 0, adopted.stdout + adopted.stderr
    assert "\tlater.md\t" in world.ledger_file(remote, ADR, "entries"), "a candidate no pending Entry names is adopted"


TASKS_REGISTRIES = """\
schema = 15

[project]
name = "tasks"

[registries.tasks]
prefix = "CHORE"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""


def test_ac28_a_row_minted_on_a_dropped_branch_names_its_row_and_retires(world):
    """On a File registry, a row minted on a branch that is then dropped is pending, and `resolve` names it as a row,
    `its row docs/tasks.md#CHORE-2 is not in this tree`, never `its file`, its `next:` naming `<its row in this tree>`
    and never `tessr retire`, nor, in local mode, a fetch; after `tessr retire CHORE-2` it resolves as retired."""
    repo = local_repo_with(world, {"docs/tasks.md": "# Tasks\n\n## CHORE-1 — One\n\nFirst.\n"},
                           registries=TASKS_REGISTRIES)
    world.git(repo, "checkout", "-q", "-b", "dropped")
    minted = world.tessr(repo, "mint", "tasks", "Two", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "CHORE-2"), minted.out
    world.commit_all(repo, "CHORE-2 on a branch")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "branch", "-q", "-D", "dropped")
    pending = world.tessr(repo, "resolve", "CHORE-2", "--json").error()
    assert (pending["code"], pending["message"], pending["found"], pending["next"]) == (
        "E-RESOLVE-PENDING", "the entry is pending in this tree (CHORE-2 is allocated but its row docs/tasks.md#CHORE-2 "
        "is not in this tree)", "no row", "merge the branch that holds its document first; if this tree holds the "
        "document under another name: tessr relink CHORE-2 <its row in this tree>"), pending
    assert world.tessr(repo, "retire", "--now", "CHORE-2", "--reason", "the branch was dropped").code == 0
    retired = world.tessr(repo, "resolve", "CHORE-2", "--json")
    assert (retired.code, retired.json()["state"]) == (0, "retired"), retired.out


def test_ac28_a_clone_behind_the_default_branch_is_told_to_merge_it_never_to_retire(world):
    """An Entry minted and landed on `main` by another clone, in a clone one commit behind: before the clone fetches
    `main`, its Citation is `E-CITE-PENDING` saying the Entry has not landed on `origin/main` as last fetched, its
    `next:` naming the fetch `tessr system fetch`; once `tessr system fetch` fetched `main`, which binds it, the Citation
    and `resolve` say `origin/main holds it, so this tree is behind the default branch`, their whole `next:` `git merge
    origin/main`, and no output names `tessr retire`; that merge, run as written, binds the Entry."""
    remote, a = landed(world)
    b = world.clone(remote, "b")
    minted = world.tessr(a, "mint", "adr", "Two", "--json")
    assert minted.code == 0, minted.out
    world.commit_all(a, "DEC-2")
    world.git(a, "push", "-q", "origin", "main")
    world.git(b, "fetch", "-q", "origin", *VIEW)
    write_lf(b / "docs/plan.md", "see DEC-1 and DEC-2\n")

    def pending_of(result) -> list[dict]:
        return [error for error in result.json()["errors"] if error["code"] == "E-CITE-PENDING"]

    before = world.tessr(b, "check", "--json")
    assert [(error["location"], error["message"], error["next"]) for error in pending_of(before)] == [
        ("docs/plan.md:1:15", "DEC-2 is recorded at docs/adr/DEC-2.md, a file this tree never held: it was minted or "
         "relinked on a branch that has not landed on origin/main as last fetched",
         "fetch origin/main, on which it may have landed since this clone last fetched it: tessr system fetch; if it "
         "has not landed there, merge the branch that holds its document; if this tree holds the document under "
         "another name: tessr relink DEC-2 <its file in this tree>")], before.out
    assert world.tessr(b, "system", "fetch").code == 0
    after = world.tessr(b, "check", "--json")
    assert [(error["message"], error["next"]) for error in pending_of(after)] == [
        ("DEC-2 is recorded at docs/adr/DEC-2.md, a file this tree never held: origin/main holds it, so this tree is "
         "behind the default branch", "git merge origin/main")], after.out
    resolved_pending = world.tessr(b, "resolve", "DEC-2", "--json").error()
    assert (resolved_pending["code"], resolved_pending["message"], resolved_pending["next"]) == (
        "E-RESOLVE-PENDING", "the entry is pending in this tree (DEC-2 is allocated but its file docs/adr/DEC-2.md is "
        "not in this tree; origin/main holds it, so this tree is behind the default branch)", "git merge origin/main"), \
        resolved_pending
    texts = [world.tessr(b, "check").out, world.tessr(b, "resolve", "DEC-2").out, world.tessr(b, "brief", "DEC-2").out]
    assert not any("tessr retire" in text for text in texts), texts
    world.git(b, *resolved_pending["next"].split()[1:])
    assert resolved(world, b, "DEC-2") == ("bound", "docs/adr/DEC-2.md")


def test_ac28_a_branch_behind_the_default_branch_names_the_merge_for_a_row_in_local_mode(world):
    """A File registry in local mode: a row minted on `main` after `topic` branched off it is pending on `topic`, and
    `resolve` says `main holds it, so this tree is behind the default branch`, its `next:` `git merge main`."""
    repo = local_repo_with(world, {"docs/tasks.md": "# Tasks\n\n## CHORE-1 — One\n\nFirst.\n"},
                           registries=TASKS_REGISTRIES)
    world.git(repo, "branch", "-q", "topic")
    minted = world.tessr(repo, "mint", "tasks", "Two", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "CHORE-2"), minted.out
    world.commit_all(repo, "CHORE-2 on main")
    world.git(repo, "checkout", "-q", "topic")
    pending = world.tessr(repo, "resolve", "CHORE-2", "--json").error()
    assert (pending["code"], pending["message"], pending["next"]) == (
        "E-RESOLVE-PENDING", "the entry is pending in this tree (CHORE-2 is allocated but its row docs/tasks.md#CHORE-2 "
        "is not in this tree; main holds it, so this tree is behind the default branch)", "git merge main"), pending


def test_ac28_relink_refuses_a_bound_entry_with_its_state_next(world):
    _, a = landed(world)
    write_lf(a / NEW, OLD_TEXT + EDIT)
    refused = world.tessr(a, "relink", "DEC-1", NEW, "--json")
    assert (refused.code, refused.error()["code"], refused.error()["next"]) == (
        1, "E-RELINK-STATE", "relink an entry whose file is gone, or that is pending; to see its state: tessr resolve DEC-1"), \
        refused.out


@pytest.mark.parametrize("named", ["DEC-99", "FOO-1"], ids=["never-granted", "no-declared-registry"])
def test_ac28_a_relink_line_naming_no_entry_is_refused_at_its_line(world, named):
    _, a = landed(world)
    write_lf(a / NEW, OLD_TEXT + EDIT)
    without = findings(world, a)
    write_lf(a / MOVES, f"relink\t{named}\t{NEW}\n")
    found = findings(world, a)
    assert [item for item in found if item[0] == "E-MOVES-LINE"] == [("E-MOVES-LINE", f"{MOVES}:1:1")], found
    assert [item for item in found if item[0] != "E-MOVES-LINE"] == without, found


def test_ac28_a_relink_typed_in_a_former_prefix_is_refused_with_the_whole_command(world):
    """`relink DEC-1 <path>` and `resolve DEC-1 --tree HEAD`, `adr` now REC: each `next:` is the whole command, the
    rewrite in place of the id and every other argument as typed."""
    _, a = landed(world)
    world.write_config(a, REGISTRIES.replace('prefix = "DEC"', 'prefix = "REC"'))
    world.commit_all(a, "adr takes REC")
    world.git(a, "push", "-q", "origin", "main")
    assert world.tessr(a, "setup", "converge").code == 0
    world.git(a, "mv", OLD, NEW)
    with (a / NEW).open("a", encoding="utf-8", newline="\n") as file:
        file.write(EDIT)
    world.commit_all(a, "move and edit")
    before = files_of(a)
    refused = world.tessr(a, "relink", "DEC-1", NEW, "--json")
    assert refused.code == 1, refused.out
    assert refused.error()["next"].endswith(f"tessr relink REC-1 {NEW}"), refused.error()
    assert files_of(a) == before, "a refused relink wrote"
    resolve = world.tessr(a, "resolve", "DEC-1", "--tree", "HEAD", "--json")
    assert resolve.code == 1 and resolve.error()["next"].endswith("tessr resolve REC-1 --tree HEAD"), resolve.out


# -- the texts as AC-28 writes them (2026-11-11) ---------------------------------------------------------------------

def test_ac28_relink_sync_and_notice_texts_as_the_criterion_writes_them(world):
    """Every text compared, every difference reported at once: the relink's two lines; the branch sync's plan and
    applied lines; the move notice and its next; the landed sync's recorded line, printed once."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    remote, a = landed(world)
    moved_and_edited(world, a)
    relinked = world.tessr(a, "relink", "DEC-1", NEW)
    same("relink's output", relinked.out.splitlines(),
         [f"DEC-1\t{NEW}\t(was {OLD})", "relink line in .tessera/moves (not committed): stage it with the file"])
    same("relink's JSON line", world.tessr(copy_of(world, a, "json"), "relink", "DEC-1", NEW, "--json").json().get(
        "line"), LINE.rstrip("\n"))
    world.commit_all(a, "the relink line")
    land(world, a, "refactor", "merge")
    b = world.clone(remote, "b")
    recorded = world.tessr(b, "sync")
    same("the landed sync's line", [line for line in recorded.out.splitlines() if line.startswith("recorded move")],
         [f"recorded move DEC-1 {OLD} -> {NEW}"])
    again = world.tessr(b, "sync")
    same("the second sync's lines", [line for line in again.out.splitlines() if line.startswith("recorded move")], [])

    world.git(a, "pull", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin", *VIEW)
    world.git(a, "checkout", "-q", "-b", "cache")
    world.git(a, "mv", NEW, OTHER)
    world.git(a, "commit", "-q", "-m", "move")
    with (a / OTHER).open("a", encoding="utf-8", newline="\n") as file:
        file.write("\nAgain.\n")
    world.git(a, "add", "-A")
    notice = world.tessr(a, "check", "--tree", "staged")
    lines = notice.out.splitlines()
    at = next((index for index, line in enumerate(lines) if line.startswith("tessr: notice[move]")), None)
    same("the move notice", lines[at:at + 2] if at is not None else [],
         ["tessr: notice[move]: branch cache moves and edits DEC-1: a merge or a squash will not follow it until "
          "tessr sync writes its relink line", "  next: tessr sync"])
    world.commit_all(a, "edit")
    plan = world.tessr(a, "sync", "--plan")
    same("the plan's relink line", [line for line in plan.out.splitlines() if line.startswith("would relink")],
         [f"would relink DEC-1 {OTHER}"])
    synced = world.tessr(a, "sync")
    same("the sync's relink line", [line for line in synced.out.splitlines() if line.startswith("relinked")],
         [f"relinked DEC-1 {OTHER} (line in .tessera/moves)"])
    assert not differ, "\n".join(differ)


def test_ac28_a_former_prefix_refusal_keeps_its_lead_and_a_global_entrys_relink_line_is_inert(world):
    """The architect's two rulings: the former prefix's `next:` keeps its lead `<P> is a former prefix of registry <key>:`;
    a `relink` line naming an entry of the global registry binds nothing and refuses nothing."""
    remote = world.seeded_remote(REGISTRIES + GLOBAL, {**FILES, "docs/names.md": NAMES})
    a = world.clone(remote, "a")
    assert world.tessr(a, "setup", "converge").code == 0
    assert world.tessr(a, "adopt", OLD, "docs/risks.md").code == 0
    minted = world.tessr(a, "mint", "global", "Tessera", "--json")
    assert minted.code == 0, minted.out
    world.commit_all(a, "a global name")
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin", *VIEW)
    without = findings(world, a)
    write_lf(a / MOVES, f"relink\t{minted.json()['id']}\tdocs/names.md#tessera\n")
    assert findings(world, a) == without, "a global entry's relink line refused something or bound something"
    (a / MOVES).unlink()
    world.write_config(a, (REGISTRIES + GLOBAL).replace('prefix = "DEC"', 'prefix = "REC"'))
    world.commit_all(a, "adr takes REC")
    world.git(a, "push", "-q", "origin", "main")
    assert world.tessr(a, "setup", "converge").code == 0
    refused = world.tessr(a, "relink", "DEC-1", NEW, "--json")
    assert refused.error()["next"] == f"DEC is a former prefix of registry adr: tessr relink REC-1 {NEW}", refused.out


GLOBAL = """
[global]
prefix = "LEX"
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
"""
NAMES = "| Name |\n|---|\n"


# -- the moves build: sync deletes the line it records, its plan lists every write, a conflict names its way out ------

TASKS_REGISTRY = """
[registries.tasks]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
TWO, TWO_NEW = "docs/adr/two.md", "docs/adr/two-new.md"
TASK_2 = "## ITEM-2 — Second\n\nDo that.\n\n"
TASKS = "# Tasks\n\n## ITEM-1 — First\n\nDo this.\n\n" + TASK_2
RECORDED_LINES = f"relink\tDEC-2\t{TWO_NEW}\n" + LINE
"""The two `relink` lines of `recorded_world`'s `refactor`, in file order: `DEC-2`'s first, against the id order."""


def recorded_world(world) -> tuple[Path, Path, Path]:
    """The remote, after two landings on `main`: `ITEM-2` of the temporary Registry `tasks` removed, then a merge of
    `refactor`, which moves and edits `old.md` (`DEC-1`) and `two.md` (`DEC-2`) and relinks them, `DEC-2` first; `b`,
    cloned before either landing, reset to each in turn with `at`."""
    remote = world.seeded_remote(REGISTRIES + TASKS_REGISTRY,
                                 {**FILES, TWO: "# Two\n\nThe second decision, long enough to be a document.\n",
                                  "docs/tasks.md": TASKS})
    a = world.clone(remote, "a")
    assert world.tessr(a, "setup", "converge").code == 0
    adopted = world.tessr(a, "adopt", OLD, TWO, "docs/risks.md", "docs/tasks.md", "--json")
    assert adopted.code == 0, adopted.out
    b = world.clone(remote, "b")
    write_lf(a / "docs/tasks.md", TASKS.replace(TASK_2, ""))
    world.commit_all(a, "ITEM-2 is done")
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "checkout", "-q", "-b", "refactor")
    for old, new in ((OLD, NEW), (TWO, TWO_NEW)):
        world.git(a, "mv", old, new)
        with (a / new).open("a", encoding="utf-8", newline="\n") as file:
            file.write(EDIT)
    world.commit_all(a, "move and edit both")
    for entry_id, path in (("DEC-2", TWO_NEW), ("DEC-1", NEW)):
        assert world.tessr(a, "relink", entry_id, path).code == 0
    assert moves_of(a) == RECORDED_LINES
    world.commit_all(a, "the relink lines")
    land(world, a, "refactor", "merge")
    return remote, a, b


def at(world, repo: Path, rev: str) -> None:
    """`repo`'s default branch, `origin/main` in this remote mode, and its working tree at `rev` of the remote: the
    remote's `main` set to `rev` too, since `tessr sync --plan` fetches the default branch first (ADR-26.2.7)."""
    world.git(repo, "fetch", "-q", "origin")
    rev = world.git(repo, "rev-parse", rev)
    world.git(Path(world.git(repo, "remote", "get-url", "origin")), "update-ref", "refs/heads/main", rev)
    world.git(repo, "update-ref", "refs/remotes/origin/main", rev)
    world.git(repo, "reset", "-q", "--hard", rev)


def plan_of(world, repo: Path) -> dict:
    planned = world.tessr(repo, "sync", "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    return planned.json()


STAMP = {"coordinate", "engine_version", "fetch", "configuration", "digest"}
"""The keys every JSON answer is stamped with, outside the plan, the fetch sync runs first with the configuration
it then reads (ADR-26.2.7), which move with the default branch, and the plan's digest, which moves with all of them
(AC-454)."""


def differing(one: dict, other: dict) -> set[str]:
    return {key for key in one.keys() | other.keys() if one.get(key) != other.get(key)} - STAMP


def test_ac28_sync_plan_lists_moves_removals_and_lines_to_delete(world):
    """Four states of one clone, each differing from the one before in one list of the plan alone; the sync then
    records what its plan listed (ADR-26.2.7: no digest is asked for)."""
    remote, _, b = recorded_world(world)
    removal, merged = (world.git(remote, "rev-parse", rev) for rev in ("main^1", "main"))
    at(world, b, world.git(b, "rev-parse", "HEAD"))
    nothing = plan_of(world, b)
    at(world, b, removal)
    removed = plan_of(world, b)
    assert removed["removed"] == [{"id": "ITEM-2", "commit": removal}], removed
    assert differing(nothing, removed) == {"removed"}, "the plan lists the removals"
    at(world, b, merged)
    (b / MOVES).unlink()
    moved = plan_of(world, b)
    assert [(move["id"], move["from"], move["to"]) for move in moved["moves"]] == [
        ("DEC-1", OLD, NEW), ("DEC-2", TWO, TWO_NEW)], moved
    assert differing(removed, moved) == {"moves"}, "the plan lists the moves"
    world.git(b, "checkout", "-q", "--", MOVES)
    full = plan_of(world, b)
    assert full["deleted_lines"] == [{"id": "DEC-2", "path": TWO_NEW}, {"id": "DEC-1", "path": NEW}], \
        "the lines it would delete, in file order"
    assert differing(moved, full) == {"deleted_lines"}, "the plan lists the lines it would delete"
    synced = world.tessr(b, "sync", "--json")
    assert synced.code == 0, synced.out + synced.err
    assert {key: synced.json()[key] for key in ("moves", "removed", "deleted_lines")} == {
        key: full[key] for key in ("moves", "removed", "deleted_lines")}, "the applied sync reports what it planned"


def test_ac28_the_sync_that_records_landed_lines_deletes_them_and_a_clone_already_recorded_deletes_its_own(world):
    remote, _, b = recorded_world(world)
    at(world, b, "origin/main")
    commits = ledger_commits(world, remote)
    synced = world.tessr(b, "sync", "--json")
    assert synced.code == 0, synced.out + synced.err
    assert synced.json()["deleted_lines"] == [{"id": "DEC-2", "path": TWO_NEW}, {"id": "DEC-1", "path": NEW}], \
        "deleted in file order"
    assert ledger_commits(world, remote) == commits + 1
    assert moves_of(b) is None, "every line recorded, the file goes with them"
    assert world.git(b, "status", "--porcelain", "--", MOVES) == f"D {MOVES}", "the deletion is the user's to commit"
    c = world.clone(remote, "c")
    data = world.tessr(c, "sync", "--json").json()
    assert (data["moves"], data["removed"], data["deleted_lines"]) == (
        [], [], [{"id": "DEC-2", "path": TWO_NEW}, {"id": "DEC-1", "path": NEW}]), \
        "a clone whose Ledger already records the moves deletes the lines it still holds, and reports them"


def two_lines_for_one_entry(world) -> Path:
    _, a = landed(world)
    moved_and_edited(world, a)
    shutil.copy(a / NEW, a / OTHER)
    write_lf(a / MOVES, LINE + f"relink\tDEC-1\t{OTHER}\n")
    world.git(a, "add", "-A")
    return a


def test_ac28_while_two_lines_relink_one_entry_every_finding_gives_the_conflicts_next_never_relink(world):
    a = two_lines_for_one_entry(world)
    checked = world.tessr(a, "check", "--tree", "staged", "--json")
    found = sorted((error["code"], error["location"]) for error in checked.json()["errors"])
    assert found == [("E-ENTRY-UNBOUND", OLD), ("E-ENTRY-UNREGISTERED", NEW), ("E-ENTRY-UNREGISTERED", OTHER),
                     ("E-MOVES-CONFLICT", f"{MOVES}:1:1"), ("E-MOVES-CONFLICT", f"{MOVES}:2:1")], found
    nexts = {error["next"] for error in checked.json()["errors"]}
    conflict = next(error["next"] for error in checked.json()["errors"] if error["code"] == "E-MOVES-CONFLICT")
    assert nexts == {conflict} and "tessr relink" not in conflict, nexts


def test_ac28_sync_record_and_deletion_texts_as_the_criterion_writes_them(world):
    """Every text compared, every difference reported at once: the plan's Ledger records in the order moves, removals,
    then the lines it would delete; the applied sync's `deleted relink line` lines last, in file order, then its `next:`."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    remote, _, b = recorded_world(world)
    removal = world.git(remote, "rev-parse", "main^1")
    at(world, b, "origin/main")
    plan = world.tessr(b, "sync", "--plan").out.splitlines()
    same("the plan's records", [line for line in plan if line.startswith(("would record", "would delete"))],
         [f"would record move DEC-1 {OLD} -> {NEW}", f"would record move DEC-2 {TWO} -> {TWO_NEW}",
          "would record removal ITEM-2", "would delete relink line DEC-2", "would delete relink line DEC-1"])
    same("the plan says it has work", "nothing to sync" in plan, False)
    synced = world.tessr(b, "sync").out.splitlines()
    same("the applied sync's next, last", synced[-1:],
         ['next: git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push '
          'origin main'])
    same("the applied sync's records, before it", synced[-6:-1],
         [f"recorded move DEC-1 {OLD} -> {NEW}", f"recorded move DEC-2 {TWO} -> {TWO_NEW}",
          f"recorded removal ITEM-2 (removed by {removal[:12]})", f"deleted relink line DEC-2 {TWO_NEW} (recorded)",
          f"deleted relink line DEC-1 {NEW} (recorded)"])
    assert not differ, "\n".join(differ)


def test_ac28_relink_conflict_texts_as_the_criterion_writes_them(world):
    """The relink refusal's `expected`, and the `next:` of every finding while two lines relink one Entry."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    a = two_lines_for_one_entry(world)
    keep = "keep the one line that says where DEC-1 is: edit or delete the line in .tessera/moves"
    checked = world.tessr(a, "check", "--tree", "staged", "--json").json()["errors"]
    same("every next while the conflict stands", sorted({error["next"] for error in checked}), [keep])
    write_lf(a / MOVES, LINE)
    refused = world.tessr(a, "relink", "DEC-1", OTHER, "--json").json()["error"]
    same("relink's conflict expected", refused["expected"], f"one path per entry, as this relink says {OTHER}")
    assert not differ, "\n".join(differ)
