"""Section moves (ADR-6.2, UGD-8.3): AC-278, the stale rewrites of AC-276, and AC-39's shape of
`E-CITE-DROPPED`. `tessr fix renumber <from>=<to>` writes where a broken section went as a `section` line of the tree's
moves file, `.tessera/moves`, and writes no Ledger; a tree follows the lines its own moves file holds, and `tessr
sync` rewrites what they moved.

Every fixture is AC-56's (`support.identity`): SPEC-1's cited `4.1` (`Registry form`) changes title and body in one
commit, on a branch `move` that also adds `5.3` (`Registries`), the section the move names; its history is the
fixture, built here from scripted commits. `SPEC` and `DEC` are prefixes this repository does not declare."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from support.fixing import offered
from support.check import shim, stamp_block
from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, commit, fixture
from support.world import FORMS_REGISTRIES, TEMPLATE_LEFT_BEHIND, local_repo_with, run_bounded, write_lf

SPEC = "docs/spec/SPEC-1.md"
MOVES = ".tessera/moves"
MOVED = RETITLED.replace("### 5.2 Spare\n\nSpare body.\n",
                         "### 5.2 Spare\n\nSpare body.\n\n### 5.3 Registries\n\nEvery registry is declared.\n")
OTHER = "docs/other.md"
OTHER_TEXT = "Other cites SPEC-1.4.1 here.\n"
OTHER_AT = "docs/other.md:1:13"
CITED_AT = "docs/plan.md:3:5"
SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: ([^:\n]+:\d+:\d+|[^:\n]+): (.+); expected (.+), found (.+)\.$")
BODY = "7363469a9bef50f7d414fc3eee3b64adc1393fbb"
"""The body hash of `4.1` (`Registry form`) before the restructure: the blob id of its canonical body (ADR-6.2), the
`<body>` field `renumber` writes."""
MOVE_LINE = {"SPEC-1.5.3": f"section\tSPEC-1.4.1\tRegistry form\tSPEC-1.5.3\tRegistries\t{BODY}\n",
             "SPEC-1": f"section\tSPEC-1.4.1\tRegistry form\tSPEC-1\t\t{BODY}\n",
             "-": f"section\tSPEC-1.4.1\tRegistry form\t-\t\t{BODY}\n"}
TREES = ("worktree", "staged", "HEAD")


def errors(result) -> list[tuple[str, str]]:
    return [(match.group(1), match.group(2)) for match in map(SHAPE.match, result.err.splitlines()) if match]


def findings(result) -> list[str]:
    """Each error line of a human-readable check, then the line after it: the finding as a reader sees it."""
    lines = result.err.splitlines()
    return [text for at, line in enumerate(lines) if line.startswith("tessr: error[")
            for text in (line, lines[at + 1] if at + 1 < len(lines) else "")]


def check(world, repo: Path, tree: str = "worktree"):
    return world.tessr(repo, "check", "--tree", tree)


def coded(world, repo: Path, tree: str = "worktree") -> tuple[int, list[tuple[str, str]]]:
    """`check --json`'s exit code and each error's code and location, in its order."""
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return result.code, [(error["code"], error["location"]) for error in result.json()["errors"]]


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def copy_of(world, repo: Path, name: str) -> Path:
    """A byte copy of `repo` (Local mode: its ledgers are its own refs), less what its engine left."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    runtime = repo / ".git/tessera"

    def left_behind(directory: str, names: list[str]) -> set[str]:
        return set(names) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()

    copy = world.root / name
    shutil.copytree(repo, copy, symlinks=True, ignore=left_behind)
    return copy


def forked(world, name: str = "repo") -> Path:
    """The fixture, a branch `other` forked from it whose commit introduces a Citation of `SPEC-1.4.1`, and a branch
    `move`, also forked from it, whose commit restructures SPEC-1 (`4.1` retitled and rewritten, `5.3` added). `move`
    is checked out; its citations of `SPEC-1.4.1` are refused `E-CITE-IDENTITY`."""
    repo = fixture(world, name)
    world.git(repo, "checkout", "-q", "-b", "other")
    commit(world, repo, {OTHER: OTHER_TEXT}, "other cites 4.1")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "checkout", "-q", "-b", "move")
    commit(world, repo, {SPEC: MOVED}, "restructure SPEC-1")
    refused = check(world, repo)
    assert (refused.code, errors(refused)) == (1, [("E-CITE-IDENTITY", CITED_AT)]), refused.err
    return repo


def settle(world, repo: Path, message: str) -> None:
    """Whatever the working tree holds, committed: the moves file and the rewritten citations."""
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--allow-empty", "-m", message)


def land(world, repo: Path, landing: str) -> None:
    """`move` landed on `main`, which moved meanwhile, by a merge, a squash merge, or a rebase then a fast-forward."""
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC + "\nMain moves.\n"}, "main moves")
    if landing == "merge":
        world.git(repo, "merge", "-q", "--no-ff", "-m", "merge move", "move")
    elif landing == "squash":
        world.git(repo, "merge", "-q", "--squash", "move")
        world.git(repo, "commit", "-q", "-m", "squashed move")
    else:
        world.git(repo, "checkout", "-q", "move")
        world.git(repo, "rebase", "-q", "main")
        world.git(repo, "checkout", "-q", "main")
        world.git(repo, "merge", "-q", "--ff-only", "move")


def moves_of(repo: Path) -> str | None:
    path = repo / MOVES
    return path.read_bytes().decode("utf-8") if path.exists() else None


def verdicts(world, repo: Path) -> list[tuple[int, list[str]]]:
    """Each tree's exit code and findings; not its stamp, which names the commit and tree it read."""
    return [(result.code, findings(result)) for result in (check(world, repo, tree) for tree in TREES)]


# -- AC-278: plan and record ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("to", ["SPEC-1.5.3", "SPEC-1", "-"])
def test_ac278_plan_then_record_a_section_move_in_the_moves_file(world, to):
    """Local mode, where the ledgers are the repository's own refs: the plan writes nothing, and the apply creates the
    moves file holding the one line, rewrites the refused Citation and moves no ref."""
    repo = forked(world)
    before = snapshot(world, repo)
    assert moves_of(repo) is None
    plan = world.tessr(repo, "fix", "renumber", "--plan", f"SPEC-1.4.1={to}")
    assert plan.code == 0, plan.err
    if to != "-":
        assert f"+See {to} for naming." in plan.out, plan.out
    assert snapshot(world, repo) == before, "renumber --plan wrote a Ledger head, the working tree or the index"

    applied = world.tessr(repo, "fix", "renumber", f"SPEC-1.4.1={to}", "--json")
    assert applied.code == 0, applied.out
    assert moves_of(repo) == MOVE_LINE[to], "the apply wrote another line than the move, or none"
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)") == before["refs"], \
        "renumber --apply moved a ref: a section move is no grant, and writes no Ledger"
    plan_text = (repo / "docs/plan.md").read_text("utf-8")
    assert plan_text == (PLAN if to == "-" else PLAN.replace("SPEC-1.4.1", to)), plan_text
    settle(world, repo, "the restructure lands with its moves file")
    landed = check(world, repo, "HEAD")
    if to == "-":
        assert (landed.code, errors(landed)) == (1, [("E-CITE-DROPPED", CITED_AT)]), landed.err
    else:
        assert landed.code == 0, landed.err


def remote_moved(world) -> tuple[Path, Path]:
    """The fixture in remote mode: a bare remote whose `main` holds the configuration, SPEC-1, DEC-3 and the plan, and
    a clone of it, converged, on `move` as `forked` leaves it, its `.tessera/moves` holding one comment line."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {SPEC: SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC})
    repo = world.clone(remote, "repo")
    assert world.tessr(repo, "setup", "converge").code == 0
    commit(world, repo, {"docs/plan.md": PLAN}, "plan cites four sections")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "checkout", "-q", "-b", "move")
    commit(world, repo, {SPEC: MOVED, MOVES: "# Moves of this branch\n"}, "restructure SPEC-1")
    refused = check(world, repo)
    assert (refused.code, errors(refused)) == (1, [("E-CITE-IDENTITY", CITED_AT)]), refused.err
    return remote, repo


def test_ac278_record_appends_the_line_writes_no_ledger_and_the_same_apply_works_offline(world):
    remote, repo = remote_moved(world)
    offline = copy_of(world, repo, "offline")
    world.git(offline, "remote", "set-url", "origin", str(world.root / "unreachable.git"))
    on_remote, in_clone = world.remote_refs(remote), world.git(repo, "for-each-ref", "refs/tessera")
    assert on_remote, "the remote holds the converged ledgers"

    applied = world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3")
    assert applied.code == 0, applied.err
    assert moves_of(repo) == "# Moves of this branch\n" + MOVE_LINE["SPEC-1.5.3"], "the line is appended, once"
    assert world.remote_refs(remote) == on_remote, "renumber --apply wrote a Ledger on the remote"
    assert world.git(repo, "for-each-ref", "refs/tessera") == in_clone, "renumber --apply moved a Ledger head"

    away = world.tessr(offline, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3")
    assert away.code == 0, f"with the remote unreachable: {away.err}"
    assert snapshot(world, offline)["files"] == snapshot(world, repo)["files"], \
        "the apply wrote other bytes with the remote unreachable"
    settle(world, repo, "the restructure lands with its moves file")
    assert check(world, repo, "HEAD").code == 0


# -- AC-278: followed in every tree that holds the line -------------------------------------------------------------

@pytest.mark.parametrize("landing, to, verdict", [
    ("merge", "SPEC-1.5.3", "E-CITE-STALE"),
    ("squash", "SPEC-1.5.3", "E-CITE-STALE"),
    ("rebase", "SPEC-1.5.3", "E-CITE-STALE"),
    ("merge", "SPEC-1", "E-CITE-STALE"),
    ("merge", "-", "E-CITE-DROPPED"),
])
def test_ac278_a_move_is_followed_by_a_branch_once_it_merges_the_line(world, landing, to, verdict):
    repo = forked(world)
    applied = world.tessr(repo, "fix", "renumber", f"SPEC-1.4.1={to}")
    assert applied.code == 0, applied.err
    settle(world, repo, "the citations follow the restructure")
    land(world, repo, landing)

    world.git(repo, "checkout", "-q", "other")
    for tree in ("worktree", "HEAD"):
        before_merge = check(world, repo, tree)
        assert before_merge.code == 0, f"--tree {tree}, before the merge: {before_merge.err}"

    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "main")
    assert moves_of(repo) == MOVE_LINE[to], "the merge brought the moves file"
    for tree in ("worktree", "HEAD"):
        merged = check(world, repo, tree)
        located = [found for found in errors(merged) if found[1].startswith("docs/other.md")]
        assert (merged.code, located) == (1, [(verdict, OTHER_AT)]), f"--tree {tree}: {merged.err}"
        line = next(line for line in merged.err.splitlines() if f": {OTHER_AT}: " in line)
        if verdict == "E-CITE-STALE":
            assert f"expected {to}, found SPEC-1.4.1." in line, line
        else:
            assert '"Registry form"' in line, line

    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out
    if verdict == "E-CITE-STALE":
        assert (repo / OTHER).read_text("utf-8") == OTHER_TEXT.replace("SPEC-1.4.1", to)
        assert check(world, repo).code == 0
    else:
        assert (repo / OTHER).read_text("utf-8") == OTHER_TEXT, "sync rewrote a dropped section's citation"


def test_ac278_and_ac39_a_dropped_section_is_refused_in_the_one_shape_and_offered_no_rewrite(world):
    repo = forked(world)
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=-").code == 0
    settle(world, repo, "4.1 dropped on purpose")
    result = check(world, repo, "HEAD")
    lines = result.err.splitlines()
    first = next(index for index, line in enumerate(lines) if line.startswith("tessr: error["))
    match = SHAPE.match(lines[first])
    assert result.code == 1 and match is not None, result.err
    assert (match.group(1), match.group(2)) == ("E-CITE-DROPPED", CITED_AT), result.err
    assert '"Registry form"' in lines[first], lines[first]
    assert lines[first + 1] == "  next: cite the address that now holds what you meant, or remove the citation", \
        result.err
    plan = world.tessr(repo, "fix", "--plan", "--json").json()
    dropped = [error for error in offered(world, repo) if error["code"] == "E-CITE-DROPPED"]
    assert [(error["location"], error["rewrites"]) for error in dropped] == [(CITED_AT, [])], dropped
    assert "SPEC-1.4.1" not in plan["fix_plan"]["diff"], plan["fix_plan"]


def test_ac278_a_move_is_keyed_by_titles_whichever_commit_makes_the_step(world):
    """Branch `again`, forked from `main`, makes `move`'s change in a commit of its own, its moves file holding the
    line: its Citation of `SPEC-1.4.1` is `E-CITE-STALE`. Where `4.1` was renamed in place before it broke, or `5.3`
    bears another title, the same line covers nothing: `E-CITE-IDENTITY`."""
    repo = forked(world)
    for branch, steps in (
            ("again", [({SPEC: MOVED, MOVES: MOVE_LINE["SPEC-1.5.3"]}, "the same restructure, made on its own")]),
            ("renamed-first", [({SPEC: SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming rules")},
                                "4.1 renamed in place"),
                               ({SPEC: MOVED, MOVES: MOVE_LINE["SPEC-1.5.3"]}, "then broken, 5.3 added")]),
            ("retitled-target", [({SPEC: MOVED.replace("### 5.3 Registries", "### 5.3 Declarations"),
                                   MOVES: MOVE_LINE["SPEC-1.5.3"]}, "5.3 titled otherwise")])):
        world.git(repo, "checkout", "-q", "-b", branch, "main")
        for files, message in steps:
            commit(world, repo, files, message)
    world.git(repo, "checkout", "-q", "again")
    for tree in ("worktree", "HEAD"):
        moved = check(world, repo, tree)
        assert (moved.code, errors(moved)) == (1, [("E-CITE-STALE", CITED_AT)]), f"--tree {tree}: {moved.err}"
        assert "expected SPEC-1.5.3, found SPEC-1.4.1." in moved.err, moved.err
    world.git(repo, "checkout", "-q", "renamed-first")
    other_title = check(world, repo, "HEAD")
    assert errors(other_title) == [("E-CITE-IDENTITY", CITED_AT)], \
        f"a line keyed by Registry form covers no break of the node titled Naming rules: {other_title.err}"
    world.git(repo, "checkout", "-q", "retitled-target")
    unmatched = check(world, repo, "HEAD")
    assert errors(unmatched) == [("E-CITE-IDENTITY", CITED_AT)], \
        f"a line whose target's title differs covers nothing: {unmatched.err}"


def test_ac278_an_abandoned_move_covers_nothing_on_another_branch(world):
    """Regression, audit run R2: `move` writes and commits its line, then is deleted unmerged. Branch `again`, which
    makes the same change in another commit and holds no moves file, gets at every `--tree` exactly the verdicts of a
    byte copy of the repository taken before `move` wrote anything: `E-CITE-IDENTITY`, naming `again`'s own commit.
    A move recorded anywhere but in the Judged tree (a Ledger, a clone record) would turn it `E-CITE-STALE`."""
    repo = forked(world)
    world.git(repo, "checkout", "-q", "-b", "again", "main")
    again = commit(world, repo, {SPEC: MOVED}, "the same restructure, made on its own")
    without = copy_of(world, repo, "without")
    world.git(without, "branch", "-q", "-D", "move")

    world.git(repo, "checkout", "-q", "move")
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3").code == 0
    settle(world, repo, "the citations follow the restructure")
    world.git(repo, "checkout", "-q", "again")
    world.git(repo, "branch", "-q", "-D", "move")
    assert moves_of(repo) is None

    assert verdicts(world, repo) == verdicts(world, without), "an abandoned move changed a verdict"
    for tree in TREES:
        found = check(world, repo, tree)
        assert errors(found) == [("E-CITE-IDENTITY", CITED_AT)], f"--tree {tree}: {found.err}"
    named = check(world, repo, "HEAD")
    assert f"commit {again[:12]} (Test)" in named.err, f"the step is again's own commit: {named.err}"


def test_ac278_a_corrected_line_is_followed_as_written_and_a_deleted_one_covers_nothing(world):
    """Audit run R3: on `move`, the refused Citation kept, the line the apply wrote is edited to `SPEC-1.5.2`, titled
    `Spare` as the line says, then deleted: no other verdict changes."""
    repo = forked(world)
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3").code == 0
    world.git(repo, "checkout", "-q", "--", "docs/plan.md")
    assert moves_of(repo) == MOVE_LINE["SPEC-1.5.3"]
    write_lf(repo / MOVES, "section\tSPEC-1.4.1\tRegistry form\tSPEC-1.5.2\tSpare\n")
    settle(world, repo, "the move, corrected by hand")
    for tree in ("worktree", "HEAD"):
        corrected = check(world, repo, tree)
        assert (corrected.code, errors(corrected)) == (1, [("E-CITE-STALE", CITED_AT)]), f"--tree {tree}: {corrected.err}"
        assert "expected SPEC-1.5.2, found SPEC-1.4.1." in corrected.err, corrected.err
    write_lf(repo / MOVES, "")
    settle(world, repo, "the move, deleted")
    for tree in ("worktree", "HEAD"):
        deleted = check(world, repo, tree)
        assert (deleted.code, errors(deleted)) == (1, [("E-CITE-IDENTITY", CITED_AT)]), f"--tree {tree}: {deleted.err}"


def test_ac278_two_lines_for_one_section_conflict_and_neither_is_followed(world):
    repo = forked(world)
    to_section, to_entry = MOVE_LINE["SPEC-1.5.3"], MOVE_LINE["SPEC-1"]
    write_lf(repo / MOVES, to_section + to_entry)
    code, found = coded(world, repo)
    assert code == 1, found
    assert [at for kind, at in found if kind == "E-MOVES-CONFLICT"] == [f"{MOVES}:1:1", f"{MOVES}:2:1"], \
        f"two findings, one per line, in line order: {found}"
    assert [item for item in found if item[0] != "E-MOVES-CONFLICT"] == [("E-CITE-IDENTITY", CITED_AT)], \
        f"a Citation of SPEC-1.4.1 keeps the verdict it has with neither line: {found}"

    write_lf(repo / MOVES, to_section + to_section)
    code, found = coded(world, repo)
    assert (code, found) == (1, [("E-CITE-STALE", CITED_AT)]), f"two identical lines count as one: {found}"

    write_lf(repo / MOVES, to_section)
    before = snapshot(world, repo)
    refused = world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MOVES-CONFLICT"), refused.out
    assert snapshot(world, repo) == before, "a refused renumber wrote"


def test_ac278_a_malformed_line_is_refused_at_that_line_and_blank_and_comment_lines_are_no_lines(world):
    """Lines 1 to 3 are a comment, a blank line and a valid move; 4 is of no known kind; 5 is a `section` line of four
    fields; 6 and 7 a `draft` and an `adopt` line naming no draft or candidate of the tree."""
    repo = forked(world)
    write_lf(repo / MOVES, "# moves of SPEC-1\n\n" + MOVE_LINE["SPEC-1.5.3"]
             + "rename\tSPEC-1.4.1\tSPEC-1.5.3\n"
             + "section\tSPEC-1.4.1\tRegistry form\tSPEC-1.5.3\n"
             + "draft\tDEC-draft-0000ff-1\n"
             + "adopt\tdocs/dec/nowhere.md\n")
    code, found = coded(world, repo)
    assert code == 1, found
    assert [at for kind, at in found if kind == "E-MOVES-LINE"] == [f"{MOVES}:{n}:1" for n in (4, 5, 6, 7)], found
    write_lf(repo / MOVES, "# moves of SPEC-1\n\n" + MOVE_LINE["SPEC-1.5.3"] + "\n# end\n")
    code, found = coded(world, repo)
    assert (code, found) == (1, [("E-CITE-STALE", CITED_AT)]), f"blank and # lines are no lines: {found}"


def test_ac278_a_line_no_tree_step_matches_changes_no_verdict(world):
    """In five trees holding the line and no step at which `4.1` (`Registry form`) breaks with `5.3` titled
    `Registries` after it, every verdict equals that of a byte copy whose branches hold no moves file: `main`, with
    no break; `other`; `spare`, which adds `5.3` (`Registries`) and leaves `4.1` whole; `own`, which breaks `4.1`
    with no `5.3`; and `renamed`, which renames `4.1` in place and adds `5.3`, so a line followed at a step that is
    no break would move the citation. The line lands in its own last commit, so every other commit is the copy's."""
    repo = forked(world)
    spare = SPEC_DOC.replace("### 5.2 Spare\n\nSpare body.\n",
                             "### 5.2 Spare\n\nSpare body.\n\n### 5.3 Registries\n\nEvery registry is declared.\n")
    renamed = spare.replace("### 4.1 Registry form", "### 4.1 Naming rules")
    for branch, text, message in (("spare", spare, "5.3 added, 4.1 whole"), ("own", RETITLED, "4.1 broken, no 5.3"),
                                  ("renamed", renamed, "4.1 renamed in place, 5.3 added")):
        world.git(repo, "checkout", "-q", "-b", branch, "main")
        commit(world, repo, {SPEC: text}, message)
    world.git(repo, "checkout", "-q", "main")
    without = copy_of(world, repo, "without")
    branches = ("main", "other", "spare", "own", "renamed")
    for branch in branches:
        world.git(repo, "checkout", "-q", branch)
        commit(world, repo, {MOVES: MOVE_LINE["SPEC-1.5.3"]}, "the move's line")

    found = {}
    for branch in branches:
        for clone in (repo, without):
            world.git(clone, "checkout", "-q", branch)
        found[branch] = verdicts(world, repo)
        assert found[branch] == verdicts(world, without), branch
    assert found["main"][0][0] == found["spare"][0][0] == found["renamed"][0][0] == 0, found
    assert found["own"][2][0] == 1 and any("E-CITE-IDENTITY" in line for line in found["own"][2][1]), found["own"]


def test_ac278_the_moves_file_is_no_configuration(world):
    """On `move`, after the apply: the working tree's `.tessera/` differs from the default branch's by the moves file
    alone, and `check` judges with the default branch's configuration, naming no difference."""
    repo = forked(world)
    main = world.git(repo, "rev-parse", "main")
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3").code == 0
    assert moves_of(repo) == MOVE_LINE["SPEC-1.5.3"]
    text, data = world.tessr(repo, "check", "--verbose"), world.tessr(repo, "check", "--json")
    assert stamp_block(text.out).configuration == f"configuration: default branch at {main[:12]}", text.out
    assert data.json()["configuration"] == {"source": "default", "commit": main, "branch": "main", "worktree_differs": [],
                                            "baseline": None}, data.out


# -- AC-276, its stale rewrites -------------------------------------------------------------------------------------

def test_ac276_sync_rewrites_a_stale_citation_and_one_a_move_moved_as_fix_does(world):
    repo = forked(world)
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3").code == 0
    settle(world, repo, "the citations follow the restructure")
    land(world, repo, "merge")
    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "main")
    commit(world, repo, {"docs/dec/DEC-3.md": (repo / "docs/dec/DEC-3.md").read_text("utf-8").replace(
        "## Decision", "## Outcome")}, "rename Decision in place")
    refused = check(world, repo)
    assert errors(refused) == [("E-CITE-STALE", OTHER_AT), ("E-CITE-STALE", "docs/plan.md:5:6")], refused.err
    renumbered = copy_of(world, repo, "renumbered")
    planned = world.tessr(copy_of(world, repo, "planned"), "sync", "--plan")
    assert (planned.code, [line for line in planned.out.splitlines() if line.startswith("would ")]) == (0, [
        "would rewrite stale SPEC-1.4.1 -> SPEC-1.5.3 at docs/other.md:1:13",
        "would rewrite stale DEC-3.decision -> DEC-3.outcome at docs/plan.md:5:6"]), planned.out + planned.err
    text = world.tessr(copy_of(world, repo, "text"), "sync")
    assert (text.code, text.out.splitlines()) == (0, [
        "rewrote stale SPEC-1.4.1 -> SPEC-1.5.3 at docs/other.md:1:13",
        "rewrote stale DEC-3.decision -> DEC-3.outcome at docs/plan.md:5:6",
        'next: git add docs/other.md docs/plan.md && git commit -m "Record what tessr sync wrote"'
        ' -- docs/other.md docs/plan.md; land that commit on '
        "main (merge or cherry-pick)"]), text.out + text.err

    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out
    by_fix = world.tessr(renumbered, "fix", "--json")
    assert by_fix.code == 0, by_fix.out
    assert snapshot(world, repo)["files"] == snapshot(world, renumbered)["files"], \
        "sync's rewrites differ from tessr fix's"
    assert (repo / OTHER).read_text("utf-8") == "Other cites SPEC-1.5.3 here.\n"
    expected = [{"path": OTHER, "line": 1, "column": 13, "from": "SPEC-1.4.1", "to": "SPEC-1.5.3"},
                {"path": "docs/plan.md", "line": 5, "column": 6, "from": "DEC-3.decision", "to": "DEC-3.outcome"}]
    assert synced.json()["stale"] == expected, synced.out
    assert check(world, repo).code == 0



@pytest.mark.parametrize("act", ["sync", "fix"])
def test_ac276_the_next_of_a_rewrite_stages_the_unstaged_rename_it_follows_so_pasted_whole_it_commits_a_clean_tree(
        world, act):
    """DEC-3's `Decision` renamed in place to `Outcome` in the working tree, not staged: the rewrite of
    `DEC-3.decision` to `DEC-3.outcome` follows that change, so the `next:` of the act that writes it stages DEC-3's
    file with the rewritten one, and `sync`'s says in words what the commit holds. Run, then committed, it leaves the
    working tree clean and a commit whose own tree `check` judges with no finding: a `next:` that staged the rewritten
    file alone would commit `DEC-3.outcome` beside a DEC-3 that still says `Decision`, which the commit hook refuses
    `E-CITE-SECTION`."""
    repo = fixture(world)
    write_lf(repo / "docs/dec/DEC-3.md", DEC_DOC.replace("## Decision", "## Outcome"))
    answer = world.tessr(repo, act, "--json")
    assert answer.code == 0, answer.out + answer.err
    line = answer.json()["next"]
    staged = "git add docs/dec/DEC-3.md docs/plan.md"
    assert line == (f"{staged}; commit that with your change to docs/dec/DEC-3.md" if act == "sync" else staged), \
        f"{act}'s next, given DEC-3's rename unstaged: {line!r}"
    pasted = f'{staged} && git commit -q -m "Rename the decision"'
    ran = run_bounded(["sh", "-c", pasted], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{pasted}\n{ran.stdout}{ran.stderr}"
    assert world.git(repo, "show", "HEAD:docs/plan.md").count("DEC-3.outcome") == 1, "the rewrite is committed"
    assert world.git(repo, "status", "--porcelain") == "", f"the {act}'s next left changes out of its commit"
    assert coded(world, repo, "HEAD") == (0, []), "the commit's own tree refuses a Citation"




@pytest.mark.parametrize("act", ["sync", "fix"])
def test_ac276_the_next_of_a_rewrite_names_no_rename_already_staged(world, tmp_path, act):
    """DEC-3's `Decision` renamed in place to `Outcome` and staged: the index holds the change the rewrite follows, so
    the `next:` stages the rewritten file alone, never DEC-3's again. The rewritten Citation reads only beside the staged
    rename: `sync`'s line says so, and the hook takes the two together (AC-275)."""
    repo = fixture(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    write_lf(repo / "docs/dec/DEC-3.md", DEC_DOC.replace("## Decision", "## Outcome"))
    world.git(repo, "add", "docs/dec/DEC-3.md")
    answer = world.tessr(repo, act, "--json")
    assert answer.code == 0, answer.out + answer.err
    line = answer.json()["next"]
    staged = "git add docs/plan.md"
    assert line == (f"{staged}; commit that with your change to docs/dec/DEC-3.md" if act == "sync" else staged), \
        f"{act}'s next, given DEC-3's rename staged: {line!r}"
    ran = run_bounded(["sh", "-c", f'{staged} && git commit -m "Rename the decision"'], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{line}\n{ran.stdout}{ran.stderr}"
    assert world.git(repo, "show", "--format=", "--name-only", "HEAD").splitlines() == ["docs/dec/DEC-3.md", "docs/plan.md"]


@pytest.mark.parametrize("act", ["sync", "fix"])
def test_ac276_the_next_of_a_rewrite_stages_the_moves_file_line_it_follows(world, act):
    """The `section` line that pairs SPEC-1's `4.1` with `5.3`, written in `.tessera/moves` and not staged: the
    rewrite of `SPEC-1.4.1` to `SPEC-1.5.3` follows that line, so the `next:` of the act that writes it stages the
    moves file with the rewritten one; without it, the commit's own tree holds `SPEC-1.5.3` where no line pairs it,
    and SPEC-1's restructure, committed before, is not staged again."""
    repo = forked(world)
    write_lf(repo / MOVES, MOVE_LINE["SPEC-1.5.3"])
    answer = world.tessr(repo, act, "--json")
    assert answer.code == 0, answer.out + answer.err
    staged = "git add .tessera/moves docs/plan.md"
    assert answer.json()["next"] == (staged + ' && git commit -m "Record what tessr sync wrote" -- .tessera/moves docs/plan.md; land that commit on '
                                     "main (merge or cherry-pick)" if act == "sync" else staged), answer.out
    ran = run_bounded(["sh", "-c", staged + ' && git commit -q -m "Record the rewrite"'], cwd=repo, env=world.env,
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.git(repo, "status", "--porcelain") == "", "the next left changes out of its commit"
    assert coded(world, repo, "HEAD") == (0, []), "the commit's own tree refuses a Citation"


# -- AC-276, a section moved into a draft ---------------------------------------------------------------------------

MORE = "docs/more.md"
DECISION_BODY = "f0ac1b8c25447caa7fa0d4dd61a5f79ffa700ad8"
"""The body hash of DEC-3's `Decision` before it moves: the blob id of its canonical body (ADR-6.2), the `<body>` field
`renumber` writes."""
INTO_DRAFT = {
    "SPEC-1.4.1": (SPEC, SPEC_DOC, "### 4.1 Registry form\n\nThe registry form names documents.\nIt has two lines.\n\n",
                   "spec", "1", "Registry form", BODY),
    "DEC-3.decision": ("docs/dec/DEC-3.md", DEC_DOC, "## Decision\n\nWe decide this.\nIt matters.\n\n", "dec",
                       "decision", "Decision", DECISION_BODY),
}


@pytest.mark.parametrize("source", sorted(INTO_DRAFT))
def test_ac276_a_section_moved_into_a_draft_is_followed_through_the_ledgers_map(world, tmp_path, source):
    """`source`, cited three times on `main` (the plan's Citation, two more) and once on a branch `other` forked before the move, moves on `split` into
    a draft as its section `segment`, retitled nothing (ADR-6.2). `renumber` takes the draft's Address as
    `<to>`; before the grant the line leads to the draft's node in a tree that states the draft and covers nothing in
    one that does not; `sync` grants the draft, rewrites its Citations and leaves the line byte-unchanged; `other`,
    merging the sync, reads the line through the Ledger's `map`. Each merge is judged by `check` after it, not by the
    merge hook, which `--no-verify` skips."""
    path, document, section, registry, segment, title, body_hash = INTO_DRAFT[source]
    repo = fixture(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    hooked = {**world.env, **shim(tmp_path)}

    def hook_commit(message: str) -> list[str]:
        """Everything the working tree holds, committed through the pre-commit hook: what the hook printed."""
        world.git(repo, "add", "-A")
        committed = run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=hooked, capture_output=True,
                                encoding="utf-8")
        assert committed.returncode == 0, committed.stdout + committed.stderr
        return (committed.stdout + committed.stderr).splitlines()

    commit(world, repo, {MORE: f"# More\n\nAgain {source} twice.\nAnd {source} thrice.\n"},
           f"two more citations of {source}")
    world.git(repo, "checkout", "-q", "-b", "other")
    commit(world, repo, {OTHER: f"Other cites {source} here.\n"}, f"other cites {source}")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "checkout", "-q", "-b", "split")
    minted = world.tessr(repo, "mint", registry, "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft, draft_path = minted.json()["id"], minted.json()["path"]
    target = f"{draft}.{segment}"
    heading = "## 1 Registry form" if registry == "spec" else "## Decision"
    body = section.split("\n\n", 1)[1]
    write_lf(repo / draft_path, (repo / draft_path).read_text("utf-8") + f"\n{heading}\n\n{body}")
    assert section in document
    write_lf(repo / path, document.replace(section, ""))
    world.git(repo, "add", "-A")
    cites = [CITED_AT if registry == "spec" else "docs/plan.md:5:6", f"{MORE}:3:7", f"{MORE}:4:5"]
    refused = check(world, repo)
    assert (refused.code, errors(refused)) == (1, [("E-CITE-IDENTITY", at) for at in sorted(cites)]), refused.err

    applied = world.tessr(repo, "fix", "renumber", f"{source}={target}", "--json")
    assert applied.code == 0, applied.out
    assert sorted(f"{rewrite['path']}:{rewrite['line']}:{rewrite['column']}" for rewrite in applied.json()["rewrites"]) \
        == sorted(cites) and {rewrite["to"] for rewrite in applied.json()["rewrites"]} == {target}, applied.out
    line = f"section\t{source}\t{title}\t{target}\t{title}\t{body_hash}\n"
    assert moves_of(repo) == line, "the line records the draft's Address, its Provisional id as written"
    assert [(repo / name).read_text("utf-8").count(target) for name in ("docs/plan.md", MORE)] == [1, 2]
    worktree = check(world, repo)
    assert worktree.code == 0, worktree.err
    assert hook_commit(f"{source} moves into a draft") == [
        "tessr: notice[draft]: branch split holds 1 draft; a draft lands only through tessr sync",
        "  next: tessr sync --plan"]

    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "checkout", "-q", "-b", "unstating")
    write_lf(repo / MOVES, line)
    write_lf(repo / path, document.replace(section, ""))
    unstating = check(world, repo)
    assert [found for found in errors(unstating) if found[1] == OTHER_AT] == [("E-CITE-IDENTITY", OTHER_AT)], \
        f"before the grant, a tree that states no draft {draft} reads a line that covers nothing: {unstating.err}"
    (repo / MOVES).unlink()
    world.git(repo, "checkout", "-q", "-f", "other")
    world.git(repo, "checkout", "-q", "-b", "stating")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge split", "split")
    stating = check(world, repo)
    assert (stating.code, errors(stating)) == (1, [("E-CITE-STALE", OTHER_AT)]), stating.err
    assert f"expected {target}, found {source}." in stating.err, stating.err

    world.git(repo, "checkout", "-q", "split")
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out
    final = synced.json()["mappings"][0]["id"]
    assert world.ledger_file(repo, f"refs/tessera/alloc/{registry}", "map") == f"draft\t{draft}\t{final}\n"
    assert moves_of(repo) == line, "sync rewrote the line the Ledger's map reads"
    assert [(repo / name).read_text("utf-8").count(f"{final}.{segment}") for name in ("docs/plan.md", MORE)] == [1, 2], \
        "sync left a Citation of the draft"
    assert check(world, repo).code == 0
    assert hook_commit("the draft, granted") == []
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge split", "split")

    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge main", "main")
    assert moves_of(repo) == line
    for tree in ("worktree", "HEAD"):
        merged = check(world, repo, tree)
        assert (merged.code, errors(merged)) == (1, [("E-CITE-STALE", OTHER_AT)]), f"--tree {tree}: {merged.err}"
        assert f"expected {final}.{segment}, found {source}." in merged.err, merged.err
    assert world.tessr(repo, "sync").code == 0
    assert (repo / OTHER).read_text("utf-8") == f"Other cites {final}.{segment} here.\n"
    assert check(world, repo).code == 0


def test_ac276_check_reads_a_granted_drafts_line_through_the_map_so_it_is_the_line_naming_its_final_id(world):
    """Once `sync` granted the draft `SPEC-2`, a line moving `SPEC-1.4.1` into `<draft>.1` and one moving it into
    `SPEC-2.1`, six fields with one body, are one line, read through the Ledger's `map`: no `E-MOVES-CONFLICT`. The control, a second line into
    `SPEC-2.2`, is a conflict at both lines."""
    repo = fixture(world)
    minted = world.tessr(repo, "mint", "spec", "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft = minted.json()["id"]
    commit(world, repo, {}, "the draft")
    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "SPEC-2"), synced.out
    body = "4f4e639905fd8c6b2a0f5dd4cd0d78f0aaf407dc"
    into = f"section\tSPEC-1.4.1\tRegistry form\t{draft}.1\tRegistry form\t{body}\n"
    for second, conflicts in (("SPEC-2.1", []), ("SPEC-2.2", [f"{MOVES}:1:1", f"{MOVES}:2:1"])):
        write_lf(repo / MOVES, into + f"section\tSPEC-1.4.1\tRegistry form\t{second}\tRegistry form\t{body}\n")
        found = [at for code, at in errors(check(world, repo)) if code == "E-MOVES-CONFLICT"]
        assert found == conflicts, (second, found)


CHORES = """
[registries.tasks]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
CHORES_FILE = "# Chores\n\n## CHORE-1 — Sweep\n\nSweep the floor.\n"
DECISION = "## Decision\n\nWe decide this.\nIt matters.\n\n"


def test_ac276_a_section_moved_into_a_draft_row_of_a_file_registry_is_followed_through_the_ledgers_map(world):
    """`DEC-3.decision`, cited from `docs/plan.md` on `main` and from `docs/other.md` on `other`, forked before the move,
    moves on `split` into a draft row of the File registry `tasks` as its section `decision`: `renumber` takes the
    row's Address, `<row>.decision`, as `<to>`; `sync` grants the row `CHORE-2`, rewrites the Citation and leaves the
    line byte-unchanged; `other`, merging `split`, reads the line through the Ledger's `map` (ADR-6.2)."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC,
                                   "docs/tasks.md": CHORES_FILE}, FORMS_REGISTRIES + CHORES, name="rows")
    commit(world, repo, {"docs/plan.md": PLAN}, "plan cites four sections")
    world.git(repo, "checkout", "-q", "-b", "other")
    commit(world, repo, {OTHER: "Other cites DEC-3.decision here.\n"}, "other cites DEC-3.decision")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "checkout", "-q", "-b", "split")
    minted = world.tessr(repo, "mint", "tasks", "Later", "--provisional", "--json")
    assert minted.code == 0, minted.out
    row = minted.json()["id"]
    target = f"{row}.decision"
    tasks = (repo / "docs/tasks.md").read_text("utf-8")
    assert tasks.rstrip("\n").endswith(f"## {row} — Later"), f"the premise: the draft row is the file's last: {tasks!r}"
    write_lf(repo / "docs/tasks.md", tasks.rstrip("\n") + "\n\n### " + DECISION.split("## ", 1)[1])
    assert DECISION in DEC_DOC
    write_lf(repo / "docs/dec/DEC-3.md", DEC_DOC.replace(DECISION, ""))
    world.git(repo, "add", "-A")
    cited = "docs/plan.md:5:6"
    assert errors(check(world, repo)) == [("E-CITE-IDENTITY", cited)]

    applied = world.tessr(repo, "fix", "renumber", f"DEC-3.decision={target}", "--json")
    assert applied.code == 0, applied.out
    assert [(f"{item['path']}:{item['line']}:{item['column']}", item["to"]) for item in applied.json()["rewrites"]] \
        == [(cited, target)], applied.out
    line = f"section\tDEC-3.decision\tDecision\t{target}\tDecision\t{DECISION_BODY}\n"
    assert moves_of(repo) == line
    assert check(world, repo).code == 0
    commit(world, repo, {}, "DEC-3.decision moves into a draft row")

    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "CHORE-2"), synced.out
    assert world.ledger_file(repo, "refs/tessera/alloc/tasks", "map") == f"draft\t{row}\tCHORE-2\n"
    assert moves_of(repo) == line, "sync rewrote the line the Ledger's map reads"
    assert "CHORE-2.decision" in (repo / "docs/plan.md").read_text("utf-8")
    assert check(world, repo).code == 0
    commit(world, repo, {}, "the row, granted")

    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge split", "split")
    merged = check(world, repo, "HEAD")
    assert (merged.code, errors(merged)) == (1, [("E-CITE-STALE", "docs/other.md:1:13")]), merged.err
    assert "expected CHORE-2.decision, found DEC-3.decision." in merged.err, merged.err


def test_ac276_renumber_reads_a_granted_drafts_line_through_the_map_before_it_writes(world):
    """`SPEC-1.4.1`, rewritten in place and so refused, moved by `renumber` into `<draft>.1`: its six-field line names
    the draft and carries the body; `sync` grants the draft `SPEC-2`. A branch `other`, forked before the rewrite,
    then merges, its Citation of `SPEC-1.4.1` covered by the line. Read through the Ledger's `map`, the line already
    says `SPEC-2.1`: the pair `SPEC-1.4.1=SPEC-2.1` finds the break covered and nothing to write
    (`E-RENUMBER-SOURCE`), never a conflict with the line that says the same; the pair to `SPEC-2` is a conflict."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "other")
    commit(world, repo, {OTHER: OTHER_TEXT}, "other cites SPEC-1.4.1")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {SPEC: RETITLED}, "4.1 rewritten")
    minted = world.tessr(repo, "mint", "spec", "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft, path = minted.json()["id"], minted.json()["path"]
    write_lf(repo / path, (repo / path).read_text("utf-8") + "\n## 1 Registry form\n\nMoved here.\n")
    applied = world.tessr(repo, "fix", "renumber", f"SPEC-1.4.1={draft}.1", "--json")
    assert applied.code == 0, applied.out
    written = moves_of(repo)
    assert written.split("\t")[:5] == ["section", "SPEC-1.4.1", "Registry form", f"{draft}.1", "Registry form"] \
        and len(written.rstrip("\n").split("\t")) == 6, f"the premise: a six-field line into the draft: {written!r}"
    commit(world, repo, {}, "SPEC-1.4.1 moved into the draft")
    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "SPEC-2"), synced.out
    assert moves_of(repo) == written, "sync left the line byte-unchanged"
    commit(world, repo, {}, "the draft, granted")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge other", "other")
    assert errors(check(world, repo)) == [("E-CITE-STALE", OTHER_AT)], "the premise: the line covers other's Citation"
    before = (repo / MOVES).read_bytes()
    for pair, refused in (("SPEC-1.4.1=SPEC-2.1", "E-RENUMBER-SOURCE"), ("SPEC-1.4.1=SPEC-2", "E-MOVES-CONFLICT")):
        result = world.tessr(repo, "fix", "renumber", pair, "--json")
        assert (result.code, result.json()["error"]["code"]) == (1, refused), f"{pair}: {result.out}"
        assert (repo / MOVES).read_bytes() == before, f"{pair} wrote the moves file"


def test_a_line_is_a_renumbers_rewrite_only_when_a_recorded_move_rewrote_one_of_its_citations_and_nothing_else():
    """`identity._kept`, `identity._gaps`: the Citations a renumber left as written are those equal on both
    lines, once one Citation at least went from a move's source to its target; a line that equals its old line, or
    that changed any other Citation, is no rewrite."""
    from tessr.citations.citations import Citation
    from tessr.citations.identity import _gaps, _kept

    def cited(text: str) -> list[Citation]:
        return [Citation("a.md", 1, match.start(), match.end(), match.group()) for match in
                re.finditer(r"SPEC-1\.[a-z0-9.]+", text)]

    pairs = {("SPEC-1.errors", "SPEC-1.2")}
    before = "See SPEC-1.errors, as SPEC-1.frames says."
    after = "See SPEC-1.2, as SPEC-1.frames says."
    assert _gaps(before, cited(before)) == _gaps(after, cited(after)) == ("See ", ", as ", " says.")
    assert _kept(cited(before), cited(after), pairs) == (1,), "SPEC-1.frames is left as written"
    assert _kept(cited(before), cited(before), pairs) is None, "a line equal to its old line is no rewrite"
    other = "See SPEC-1.errors, as SPEC-1.1 says."
    assert _kept(cited(before), cited(other), pairs) is None, "a rewrite no recorded move names is no renumber's"


D4 = "- D4. Ledger is per registry."
D4_AT = "docs/plan.md:4:10"
"""`PLAN`'s Citation of `SPEC-1.4.2.D4`, a list item whose whole text is its title and whose body is empty, so no
body carries it across a title change (R3 needs a body)."""


def cites_a_draft(world, repo: Path) -> str:
    """A draft of `spec` minted and committed on a branch `split`, and the Provisional id it holds."""
    world.git(repo, "checkout", "-q", "-b", "split")
    minted = world.tessr(repo, "mint", "spec", "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    commit(world, repo, {}, "the draft")
    return minted.json()["id"]


def test_ac57_and_ac276_a_confirmed_title_that_cites_a_draft_stays_confirmed_once_sync_grants_the_draft(world):
    """`SPEC-1.4.2.D4` is retitled in place to cite a draft and the break confirmed (`fix confirm`), the `confirm`
    line's `<to-title>` holding the Provisional id as the tree writes it. `sync` grants the draft and rewrites that
    Citation in the title, and leaves the line byte-unchanged: the line is read through the Ledger's `map` as an
    Address of it is (ADR-6.2), and the grant's rewrite is no title change, so the break stays covered and nothing is
    refused, in the working tree and once committed."""
    repo = fixture(world)
    draft = cites_a_draft(world, repo)
    assert D4 in SPEC_DOC
    commit(world, repo, {SPEC: SPEC_DOC.replace(D4, f"- D4. Ledger is per registry, as {draft} says.")},
           "D4 cites the draft")
    assert errors(check(world, repo)) == [("E-CITE-IDENTITY", D4_AT)], "the premise: D4 is retitled, so refused"
    confirmed = world.tessr(repo, "fix", "confirm", "SPEC-1.4.2.D4")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    line = moves_of(repo)
    assert line.split("\t")[:4] == ["confirm", "SPEC-1.4.2.D4", "Ledger is per registry.",
                                    f"Ledger is per registry, as {draft} says."], f"the premise: {line!r}"
    commit(world, repo, {}, "D4's new title, confirmed")
    assert check(world, repo).code == 0, "the premise: the confirmation covers the break"

    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "SPEC-2"), synced.out
    assert "- D4. Ledger is per registry, as SPEC-2 says." in (repo / SPEC).read_text("utf-8"), \
        "the premise: sync rewrote the Citation in D4's title"
    assert moves_of(repo) == line, "sync left the line byte-unchanged"
    worktree = check(world, repo)
    assert (worktree.code, errors(worktree)) == (0, []), worktree.err
    commit(world, repo, {}, "the draft, granted")
    committed = check(world, repo, "HEAD")
    assert (committed.code, errors(committed)) == (0, []), committed.err


def test_ac276_a_cited_title_that_cites_a_draft_keeps_its_identity_once_sync_grants_the_draft(world):
    """`SPEC-1.4.2.D4`'s title cites a draft before any Citation of it is written, so no break precedes the grant.
    `sync` grants the draft and rewrites the Citation in the title: that rewrite is no title change (ADR-6.2), so
    `PLAN`'s Citation, written after, still means D4. The control: the same title edited by hand is refused."""
    repo = local_repo_with(world, {SPEC: SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC}, FORMS_REGISTRIES)
    draft = cites_a_draft(world, repo)
    retitled = f"- D4. Ledger is per registry, as {draft} says."
    commit(world, repo, {SPEC: SPEC_DOC.replace(D4, retitled)}, "D4 cites the draft")
    commit(world, repo, {"docs/plan.md": PLAN}, "plan cites four sections")
    assert check(world, repo).code == 0, "the premise: no break before the grant"

    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "SPEC-2"), synced.out
    granted = (repo / SPEC).read_text("utf-8")
    assert "- D4. Ledger is per registry, as SPEC-2 says." in granted, "the premise: sync rewrote D4's title"
    worktree = check(world, repo)
    assert (worktree.code, errors(worktree)) == (0, []), worktree.err
    commit(world, repo, {}, "the draft, granted")
    assert check(world, repo, "HEAD").code == 0

    write_lf(repo / SPEC, granted.replace("as SPEC-2 says.", "as SPEC-2 said."))
    assert errors(check(world, repo)) == [("E-CITE-IDENTITY", D4_AT)], "a title edited by hand is still refused"


def test_ac276_a_lineage_read_before_the_grant_is_read_again_once_the_map_grants(world):
    """D4's title cites a draft, then is rewritten by hand to the final id the grant will give, `SPEC-2`, before any
    grant: `check --tree HEAD` refuses the Citation, the map granting nothing, and caches that lineage. `sync` then
    grants the draft `SPEC-2` and leaves SPEC-1's blob as it was, so the lineage's key is unchanged: the cached
    lineage read the Provisional id as granted by no map, which no longer holds, so it is read again and followed."""
    repo = local_repo_with(world, {SPEC: SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC}, FORMS_REGISTRIES)
    draft = cites_a_draft(world, repo)
    commit(world, repo, {SPEC: SPEC_DOC.replace(D4, f"- D4. Ledger is per registry, as {draft} says.")},
           "D4 cites the draft")
    commit(world, repo, {"docs/plan.md": PLAN}, "plan cites four sections")
    commit(world, repo, {SPEC: SPEC_DOC.replace(D4, "- D4. Ledger is per registry, as SPEC-2 says.")},
           "D4 names the final id by hand")
    spec = world.git(repo, "rev-parse", f"HEAD:{SPEC}")
    assert ("E-CITE-IDENTITY", D4_AT) in errors(check(world, repo, "HEAD")), \
        "the premise: before the grant, the hand's rewrite is a retitle"
    synced = world.tessr(repo, "sync", "--json")
    assert (synced.code, synced.json()["mappings"][0]["id"]) == (0, "SPEC-2"), synced.out
    assert world.git(repo, "rev-parse", f"HEAD:{SPEC}") == spec and world.git(repo, "status", "--porcelain", SPEC) == "", \
        "the premise: the grant left SPEC-1 as it was, so the lineage's key is the same"
    granted = check(world, repo, "HEAD")
    assert ("E-CITE-IDENTITY", D4_AT) not in errors(granted), \
        f"the lineage cached before the grant was used once the map granted: {granted.err}"


def test_a_title_is_read_through_the_ledgers_map_by_each_rule_that_follows_past_r1():
    """`identity.follow` past R1 (ADR-6.2): the slot's edit, an exact copy elsewhere, a `confirm` line and a `section`
    line each compare titles as `Granted` reads them, the lines' titles too, each Provisional id a map grants read as
    its final id, one written in a former prefix read in the declared one; an id no map grants, or one written inside
    a longer token, is read as written. `holds` says whether a lineage cached with the ids it read is still valid."""
    from tessr.citations.identity import Granted, NodeFacts, follow
    from tessr.registries.moves import Confirmation, SectionMove

    draft, final = "SPEC-draft-0a1b2c-6", "SPEC-9"
    former = "OLD-draft-0a1b2c-6"
    calls: list[int] = []

    def finals() -> dict[str, str]:
        calls.append(1)
        return {draft: final}

    def declared(text: str) -> str:
        return "SPEC-" + text[len("OLD-"):] if text.startswith("OLD-") else text

    def node(address: str, slot: str, title: str, body: str) -> NodeFacts:
        return NodeFacts(address, slot, title, body, False, None, "line", None, body, "line", None)

    def lineage(before: NodeFacts, after: list[NodeFacts], sections=(), confirmations=()):
        steps = [("step", {fact.address: fact for fact in after}, after, False)]
        return follow(before, steps, tuple(sections), "SPEC-1", tuple(confirmations), Granted(finals, declared))

    read = Granted(finals, declared)
    assert read("no id here") == "no id here" and calls == [], "a title with no Provisional id reads no map"
    assert read.holds({}) and calls == [], "nor does a lineage that read none"
    assert read(f"as {draft}.4 says ({former})") == f"as {final}.4 says ({final})", "every id, its segments kept"
    assert calls == [1], "the map is read once"
    for written in (f"x{draft}", f"_{draft}", f"-{draft}", f"scope::{draft}", "SPEC-draft-0a1b2c-60",
                    "SPEC-draft-ffffff-6"):
        assert read(written) == written, f"{written!r} is no grant of {draft}"
    assert read.seen == {draft: final, former: final, "SPEC-draft-0a1b2c-60": None, "SPEC-draft-ffffff-6": None}, \
        read.seen
    assert read.holds({draft: final, former: final, "SPEC-draft-ffffff-6": None}), read.seen
    assert not read.holds({draft: None}), "an id granted since the lineage was cached invalidates it"
    assert not read.holds({former: None}), "in a former prefix too"
    assert not read.holds({"SPEC-draft-ffffff-6": "SPEC-10"}), "so does a grant no map holds now"
    assert calls == [1], "the map is read once"

    cited = f"A rule ({draft})."
    before = node("SPEC-1.4", "4", cited, "b0")
    edited = lineage(before, [node("SPEC-1.4", "4", f"A rule ({final}).", "b1")])
    assert (edited.followed, edited.address) == (True, "SPEC-1.4"), f"the slot's edit: {edited}"
    moved = lineage(before, [node("SPEC-1.9", "9", f"A rule ({final}).", "b0"), node("SPEC-1.4", "4", "Other.", "b2")])
    assert (moved.followed, moved.address) == (True, "SPEC-1.9"), f"an exact copy elsewhere: {moved}"
    ungranted = lineage(node("SPEC-1.4", "4", "A rule (SPEC-draft-ffffff-6).", "b0"),
                        [node("SPEC-1.4", "4", f"A rule ({final}).", "b1")])
    assert not ungranted.followed, f"an id no map grants is read as written: {ungranted}"

    retitled = [node("SPEC-1.4", "4", f"Another rule ({final}).", "b1")]
    assert not lineage(before, retitled).followed, "the premise: a retitle and a body edit in one step break"
    confirmed = lineage(before, retitled, confirmations=[Confirmation("SPEC-1.4", cited, f"Another rule ({draft}).", "b0")])
    assert (confirmed.followed, confirmed.address) == (True, "SPEC-1.4"), f"a confirm line: {confirmed}"
    unconfirmed = lineage(before, retitled, confirmations=[Confirmation("SPEC-1.4", cited, "Another rule.", "b0")])
    assert not unconfirmed.followed, f"a confirm line of another title covers nothing: {unconfirmed}"

    target = node("SPEC-1.7", "7", f"Moved rule ({final}).", "b3")
    for source_title, target_title in ((f"A rule ({final}).", f"Moved rule ({final})."),
                                       (cited, f"Moved rule ({draft}).")):
        paired = lineage(before, [target], sections=[SectionMove("SPEC-1.4", source_title, "SPEC-1.7", target_title,
                                                                  "b0")])
        assert (paired.followed, paired.address) == (True, "SPEC-1.7"), \
            f"a section line titled {source_title!r} -> {target_title!r}, read through the map: {paired}"
    stale = node("SPEC-1.7", "7", f"Moved rule ({draft}).", "b3")
    paired = lineage(before, [stale], sections=[SectionMove("SPEC-1.4", cited, "SPEC-1.7", f"Moved rule ({final}).",
                                                            "b0")])
    assert (paired.followed, paired.address) == (True, "SPEC-1.7"), f"a target still titled with the draft: {paired}"
    elsewhere = SectionMove("SPEC-1.4", f"A rule ({final}).", "SPEC-1.7", "Moved rule.", "b0")
    assert not lineage(before, [target], sections=[elsewhere]).followed, "a target of another title is not found"
