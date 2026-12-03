"""The Founder's use cases for drafts, as far as v0.1-a reaches (ADR-1.2, ADR-2.2, ADR-6.2), each one user's journey
end to end through the CLI, a bare remote and git: the acceptance criteria prove each step alone (AC-12, AC-274 to
AC-278); these prove the steps compose.

- UC1: a user shapes a set of documents as drafts before any number is granted, commits them on a branch, syncs
  once, and the Ledgers hold exactly what landed, numbered in the order chosen, from the first number on. No draft
  mint writes a ref of the remote. Under v0.1-a the hook needs each Ledger, so the commit waits for `tessr setup converge`,
  which creates the Ledgers empty (UG-3, "Drafting a new repository").
- UC2, its v0.1-a part: a user renumbers sections through the moves file, offline, with no Ledger write; a branch
  that cites the old sections is told, and `sync` rewrites it there.

Prefixes `DEC`, `CHORE`, `NOTE` and `SPEC` are ones this repository does not declare."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.drafts import ADR, DRAFTS_REGISTRIES, FILES, MOVES, NOTES_REF, TASKS_REF
from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC
from support.world import FETCH_LEDGERS, FORMS_REGISTRIES, run_bounded, write_lf


def entries(world, repo: Path, ref: str) -> list[list[str]]:
    """The Ledger's rows: number, state and locator."""
    return [line.split("\t")[:3] for line in (world.ledger_file(repo, ref, "entries") or "").splitlines()]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(text)


def test_uc1_drafts_shaped_on_a_branch_before_any_grant_sync_once_into_ledgers_clean_from_the_start(world, tmp_path):
    """A fresh repository: the default branch declares `adr`, `tasks` and `notes`, the remote holds no Ledger. The
    author drafts three decisions, a chore and a note on `design`, cross-cites them, abandons one decision and orders
    the rest in the moves file. The commit is refused `E-CHECK-LEDGER` until `tessr setup converge` creates the Ledgers
    empty; then it passes through the hook with the draft notice, and one `sync --plan`, then `sync`, which grants what the plan
    listed (ADR-26.2.7: sync prints each grant it makes)."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    author = world.clone(remote, "author")
    assert world.tessr(author, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    before = world.remote_refs(remote, "refs/")
    assert not world.remote_refs(remote), "no Ledger exists before convergence"
    world.git(author, "checkout", "-q", "-b", "design")

    def draft(registry: str, title: str) -> dict:
        minted = world.tessr(author, "mint", registry, title, "--provisional", "--json")
        assert minted.code == 0, minted.out
        assert world.remote_refs(remote, "refs/") == before, f"the draft mint of {title!r} wrote a ref of the remote"
        return minted.json()

    storage, cache, scrap = draft("adr", "Storage"), draft("adr", "Cache"), draft("adr", "Scrap")
    chore = draft("tasks", "Write the loader")
    draft("notes", "Quokka")
    append(author / storage["path"], f"\n## 1 Scope\n\nServes {cache['id']}.\n\n## 2 Layout\n\nRows.\n")
    append(author / cache["path"], f"\nBuilt on {storage['id']}.2.\n")
    append(author / "docs/tasks.md", f"\nPer {cache['id']}.\n")
    (author / scrap["path"]).unlink()
    write_lf(author / "docs/plan.md", f"# Plan\n\n{storage['id']}, then {cache['id']}.\n")
    write_lf(author / MOVES, f"draft\t{cache['id']}\n" + (author / MOVES).read_text("utf-8"))

    world.git(author, "add", "-A")

    def commit(message: str):
        return run_bounded(["git", "commit", "-q", "-m", message], cwd=author, env=env, capture_output=True,
                           encoding="utf-8")

    unconverged = commit("the design, drafted")
    assert unconverged.returncode != 0 and "error[E-CHECK-LEDGER]" in unconverged.stdout + unconverged.stderr, \
        unconverged.stdout + unconverged.stderr
    staged_check = world.tessr(author, "check", "--tree", "staged")
    assert staged_check.code == 2, f"before convergence the hook's check exits 2: {staged_check.err}"
    assert world.tessr(author, "setup", "converge").code == 0
    converged = world.remote_refs(remote)
    assert all(world.ledger_file(remote, ref, "entries") in (None, "") for ref in converged), "convergence granted"
    before = world.remote_refs(remote, "refs/")
    committed = commit("the design, drafted")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    assert (committed.stdout + committed.stderr).splitlines() == [
        "tessr: notice[draft]: branch design holds 4 drafts; a draft lands only through tessr sync",
        "  next: tessr sync --plan"], committed.stdout + committed.stderr
    world.git(author, "push", "-q", "origin", "design")
    pushed = world.remote_refs(remote, "refs/")
    assert {name: sha for name, sha in pushed.items() if name != "refs/heads/design"} == before, \
        "only the branch the author pushed is new on the remote"

    plan = world.tessr(author, "sync", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert plan.json()["grants"] == [
        {"draft": cache["id"], "id": "DEC-1", "path": "docs/adr/DEC-1.md"},
        {"draft": storage["id"], "id": "DEC-2", "path": "docs/adr/DEC-2.md"},
        {"adopt": "docs/notes.md#quokka", "id": "NOTE-1", "path": "docs/notes.md"},
        {"draft": chore["id"], "id": "CHORE-1", "path": "docs/tasks.md"}], plan.out
    assert plan.json()["heads"] == {"adr": converged[ADR], "notes": converged[NOTES_REF],
                                    "tasks": converged[TASKS_REF]}, "the empty Ledgers convergence created"
    synced = world.tessr(author, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [(item["id"], item["path"]) for item in synced.json()["mappings"]] == [
        (grant["id"], grant["path"]) for grant in plan.json()["grants"]], "sync grants what its plan listed"

    assert world.ledger_file(remote, ADR, "counter") == "2\n", "the abandoned draft spent no number"
    assert world.ledger_file(remote, ADR, "map") == "".join(sorted(
        [f"draft\t{cache['id']}\tDEC-1\n", f"draft\t{storage['id']}\tDEC-2\n"]))
    assert [row[:2] for row in entries(world, remote, ADR)] == [["1", "active"], ["2", "active"]]
    assert world.ledger_file(remote, TASKS_REF, "map") == f"draft\t{chore['id']}\tCHORE-1\n"
    assert world.ledger_file(remote, TASKS_REF, "counter") == "1\n"
    assert entries(world, remote, NOTES_REF) == [["1", "active", "#quokka"]]
    assert world.ledger_file(remote, NOTES_REF, "counter") == "1\n"

    assert (author / "docs/adr/DEC-1.md").read_text("utf-8").startswith("# DEC-1 — Cache\n")
    assert (author / "docs/adr/DEC-1.md").read_text("utf-8").endswith("\nBuilt on DEC-2.2.\n")
    assert "Serves DEC-1." in (author / "docs/adr/DEC-2.md").read_text("utf-8")
    assert (author / "docs/plan.md").read_text("utf-8") == "# Plan\n\nDEC-2, then DEC-1.\n"
    tasks = (author / "docs/tasks.md").read_text("utf-8")
    assert "## CHORE-1 — Write the loader\n" in tasks and tasks.endswith("\nPer DEC-1.\n"), tasks
    assert not (author / MOVES).exists(), "a moves file left with no byte is deleted"
    worktree = world.tessr(author, "check", "--tree", "worktree")
    assert worktree.code == 0, worktree.err

    world.git(author, "add", "-A")
    landed = run_bounded(["git", "commit", "-q", "-m", "the design, numbered"], cwd=author, env=env,
                         capture_output=True, encoding="utf-8")
    assert (landed.returncode, landed.stdout + landed.stderr) == (0, ""), landed.stdout + landed.stderr
    world.git(author, "checkout", "-q", "main")
    world.git(author, "merge", "-q", "--no-ff", "-m", "merge design", "design")
    on_main = world.tessr(author, "check", "--tree", "HEAD")
    assert on_main.code == 0, on_main.err


UC2_PLAN = PLAN + "Also SPEC-1.5.1 for later.\n"
RESTRUCTURED = RETITLED.replace("### 5.1 Another\n\nAnother body.\n\n", "").replace(
    "### 5.2 Spare\n\nSpare body.\n", "### 5.2 Spare\n\nSpare body.\n\n### 5.3 Registries\n\nEvery registry is declared.\n")
OTHER = "Other cites SPEC-1.4.1 here.\nAnd SPEC-1.5.1 there.\nBoth SPEC-1.4.1 and SPEC-1.5.1.\n"
"""Line 3 shares a dropped Citation with one sync rewrites: the stated limit of AC-278 "Dropped" (UGD-8.3)."""


def test_uc2_sections_renumbered_through_the_moves_file_reach_every_branch_with_no_ledger_write(world):
    """The author restructures SPEC-1 on `restructure`, `4.1` (`Registry form`) moved to a new `5.3` (`Registries`)
    and `5.1` (`Another`) dropped, and renumbers with the remote unreachable; a reader's branch `other`, which cites
    both, merges the landed restructure, is told, and syncs. No Ledger ref of the remote moves at any step."""
    assert "### 5.1 Another" not in RESTRUCTURED and "### 5.3 Registries" in RESTRUCTURED
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC})
    author = world.clone(remote, "author")
    assert world.tessr(author, "setup", "converge").code == 0
    write_lf(author / "docs/plan.md", UC2_PLAN)
    world.commit_all(author, "plan cites the spec's sections")
    world.git(author, "push", "-q", "origin", "main")
    ledgers = world.remote_refs(remote)
    assert ledgers, "the converged Ledgers"

    reader = world.clone(remote, "reader")
    world.git(reader, "fetch", "-q", "origin", *FETCH_LEDGERS)
    world.git(reader, "checkout", "-q", "-b", "other")
    write_lf(reader / "docs/other.md", OTHER)
    world.commit_all(reader, "other cites 4.1 and 5.1")

    world.git(author, "checkout", "-q", "-b", "restructure")
    write_lf(author / "docs/spec/SPEC-1.md", RESTRUCTURED)
    world.commit_all(author, "restructure SPEC-1")
    refused = world.tessr(author, "check", "--json")
    assert sorted(located(refused)) == [("E-CITE-IDENTITY", "docs/plan.md:3:5"),
                                        ("E-CITE-IDENTITY", "docs/plan.md:6:6")], refused.out
    away = remote.with_name("away.git")
    remote.rename(away)
    try:
        applied = world.tessr(author, "fix", "renumber", "SPEC-1.4.1=SPEC-1.5.3", "SPEC-1.5.1=-")
    finally:
        away.rename(remote)
    assert applied.code == 0, f"renumber needs no remote: {applied.err}"
    assert sorted((author / MOVES).read_text("utf-8").splitlines()) == [
        "section\tSPEC-1.4.1\tRegistry form\tSPEC-1.5.3\tRegistries\t7363469a9bef50f7d414fc3eee3b64adc1393fbb",
        "section\tSPEC-1.5.1\tAnother\t-\t\t1d343e9558aec175e3399641cc3edb30c5ac1219"], \
        "each line ends with the body hash of its section before the restructure (ADR-6.2)"
    assert (author / "docs/plan.md").read_text("utf-8") == UC2_PLAN.replace("SPEC-1.4.1", "SPEC-1.5.3")
    dropped = world.tessr(author, "check", "--json")
    assert located(dropped) == [("E-CITE-DROPPED", "docs/plan.md:6:6")], "a dropped section waits for its author"
    write_lf(author / "docs/plan.md", UC2_PLAN.replace("SPEC-1.4.1", "SPEC-1.5.3").replace(
        "Also SPEC-1.5.1 for later.\n", ""))
    world.commit_all(author, "the citations follow the restructure, and its moves file")
    assert world.tessr(author, "check", "--tree", "HEAD").code == 0
    world.git(author, "checkout", "-q", "main")
    world.git(author, "merge", "-q", "--no-ff", "-m", "merge restructure", "restructure")
    world.git(author, "push", "-q", "origin", "main")

    assert world.tessr(reader, "check", "--tree", "HEAD").code == 0, "before the merge, other's citations resolve"
    world.git(reader, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
    merged = world.tessr(reader, "check", "--json")
    assert sorted(located(merged)) == [("E-CITE-DROPPED", "docs/other.md:2:5"), ("E-CITE-DROPPED", "docs/other.md:3:21"),
                                       ("E-CITE-STALE", "docs/other.md:1:13"), ("E-CITE-STALE", "docs/other.md:3:6")], \
        merged.out
    synced = world.tessr(reader, "sync", "--json")
    assert synced.code == 0, synced.out
    assert (reader / "docs/other.md").read_text("utf-8") == OTHER.replace("SPEC-1.4.1", "SPEC-1.5.3")
    after = world.tessr(reader, "check", "--json")
    assert after.code == 1 and located(after) == [("E-CITE-DROPPED", "docs/other.md:2:5"),
                                                  ("E-CITE-DROPPED", "docs/other.md:3:21")], \
        f"sync rewrote line 3 along the recorded move, so its dropped Citation keeps its verdict: {after.out}"
    assert world.remote_refs(remote) == ledgers, "a section move wrote a Ledger"
