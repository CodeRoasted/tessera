"""AC-439: under `enforce = "new"`, when the run declaring it starts at the Registry's adoption commit A_K, the
baseline is A_K itself, so every Entry the first adoption adopts is old, a fresh root snapshot's included; the
declaring tree stands for A_K before it lands; nothing is stored (ADR-21.2, RUL-178.2)."""

from __future__ import annotations

import shutil
from pathlib import Path

from support.world import write_lf

REGISTRIES = """\
schema = 14

[project]
name = "adoption"
default_branch = "main"

[allocator]
remote = ""
{citations}
[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{{id}} — {{title}}"
{shape}"""
SHAPE = """
[registries.tasks.shape]
enforce = "new"

[[registries.tasks.shape.fields]]
name = "Size"
"""
TASKS = "docs/tasks.md"
OLD = 11
DEBT = '\n[citations]\ndebt = ["docs/tasks.md"]\n'
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def configuration(shape: bool = True, debt: bool = False) -> str:
    return REGISTRIES.format(citations=DEBT if debt else "", shape=SHAPE if shape else "")


def tasks(count: int = OLD, cited: str = "") -> str:
    """`JOB-1` to `JOB-<count>`, none holding `Size`; the first citing `cited` when given."""
    rows = [f"## JOB-{n} — Task {n}\n\nBody {n}{f', after {cited}' if n == 1 and cited else ''}.\n"
            for n in range(1, count + 1)]
    return "# Tasks\n\n" + "\n".join(rows)


def root(world, name: str, text: str = configuration(), cited: str = "") -> Path:
    """A Local-mode repository with no commit, its configuration and `docs/tasks.md` staged for its root commit."""
    repo = world.repo(name)
    world.write_config(repo, text, remote=None)
    (repo / "docs").mkdir()
    write_lf(repo / TASKS, tasks(cited=cited))
    world.git(repo, "add", "-A")
    return repo


def landed(world, repo: Path, message: str) -> str:
    sha = world.commit_all(repo, message)
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    return sha


def located(result) -> list[tuple[str, str]]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {result.out}{result.err}"
    return [(error["code"], error["location"]) for error in payload["errors"]]


def shape_notice(world, repo: Path) -> dict:
    status = world.tessr(repo, "status", "--json")
    assert status.code == 0, status.out + status.err
    notice, = [notice for notice in status.json()["notices"] if notice["kind"] == "shape"]
    return notice


def with_task_12(world, repo: Path) -> None:
    """`JOB-12` minted, then written with no `Size`, staged."""
    minted = world.tessr(repo, "mint", "tasks", "Task 12", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "JOB-12"), minted.out + minted.err
    text = (repo / TASKS).read_text("utf-8")
    write_lf(repo / TASKS, text[:text.index("## JOB-12")] + "## JOB-12 — Task 12\n\nBody 12.\n")
    world.git(repo, "add", "-A")


def test_ac439_a_root_snapshot_grandfathers_what_it_adopts_before_and_after_it_lands(world):
    repo = root(world, "snapshot")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (0, []), f"the declaring tree stands for A_K: {staged.out}"
    assert staged.json()["baselines"] == {"tasks": "tree"}, staged.out
    sha = landed(world, repo, "the root: tasks adopted under enforce = new")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (0, []), f"the root is A_K, and B: {checked.out}"
    assert checked.json()["baselines"] == {"tasks": sha}, checked.out
    notice = shape_notice(world, repo)
    assert (notice["baseline"], notice["refused"]["entries"]) == (sha, OLD), notice
    text = world.tessr(repo, "status")
    assert f"notice[shape]: tasks: {OLD} grandfathered entries would be refused" in text.out.splitlines(), text.out
    with_task_12(world, repo)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, [code for code, _ in located(staged)], [error["message"] for error in staged.json()["errors"]]) \
        == (1, ["E-SHAPE-FIELD"], ["JOB-12 lacks the required field Size"]), staged.out


def test_ac439_a_registry_declared_over_existing_tasks_grandfathers_them_the_second_commit_the_adoption(world):
    repo = world.repo("later")
    (repo / "docs").mkdir()
    write_lf(repo / TASKS, tasks())
    world.commit_all(repo, "the tasks, no configuration")
    world.write_config(repo, configuration(), remote=None)
    sha = landed(world, repo, "tasks declared under enforce = new")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked), checked.json()["baselines"]) == (0, [], {"tasks": sha}), checked.out
    assert shape_notice(world, repo)["refused"]["entries"] == OLD


def test_ac439_enforce_new_set_after_the_adoption_grandfathers_what_the_commit_before_it_bound(world):
    repo = root(world, "tightened", configuration(shape=False))
    before = landed(world, repo, "tasks declared, no shape")
    world.write_config(repo, configuration(), remote=None)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged), staged.json()["baselines"]) == (0, [], {"tasks": before}), staged.out
    world.commit_all(repo, "the shape, on new entries")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked), checked.json()["baselines"]) == (0, [], {"tasks": before}), checked.out


def test_ac439_a_debt_file_s_shapes_are_grandfathered_never_debt(world):
    repo = root(world, "debt", configuration(debt=True), cited="JOB-99")
    landed(world, repo, "the root, its tasks file in citations.debt")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (0, []), checked.out
    assert [(item["code"], item["location"]) for item in checked.json()["debt"]] == \
        [("E-CITE-UNKNOWN", f"{TASKS}:5:15")], f"the citation is debt, no shape is: {checked.out}"
    world.write_config(repo, configuration(debt=False), remote=None)
    world.commit_all(repo, "docs/tasks.md out of citations.debt")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (1, [("E-CITE-UNKNOWN", f"{TASKS}:5:15")]), \
        f"no shape verdict changes: {checked.out}"


def test_ac439_deleting_the_derived_index_changes_no_verdict(world):
    repo = root(world, "derived")
    sha = landed(world, repo, "the root")
    with_task_12(world, repo)
    verdicts = []
    for _ in range(2):
        staged = world.tessr(repo, "check", "--tree", "staged", "--json")
        verdicts.append((staged.code, located(staged), staged.json()["baselines"]))
        shutil.rmtree(repo / ".git/tessera/index")
    assert verdicts[0] == verdicts[1] == (1, [("E-SHAPE-FIELD", verdicts[0][1][0][1])], {"tasks": sha}), verdicts


def test_ac439_a_citation_the_adoption_holds_is_grandfathered_from_cited_from(world):
    """`shape.cited_from` under `"new"`: a citation of `tasks` that the root adopting it holds, outside the places
    `cited_from` admits, is grandfathered staged and once landed, B the judged tree, then A_K; one added after is
    judged (ADR-21.2)."""
    text = configuration().replace('enforce = "new"\n', 'enforce = "new"\ncited_from = ["tasks"]\n')
    repo = root(world, "cited", text)
    write_lf(repo / "README.md", "# Readme\n\nSee JOB-1.\n")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (0, []), staged.out
    landed(world, repo, "the root")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked)) == (0, []), checked.out
    write_lf(repo / "README.md", "# Readme\n\nSee JOB-1.\n\nAnd JOB-2.\n")
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-CITE-FROM", "README.md:5:5")]), staged.out


def test_ac439_a_commit_declaring_the_registry_on_a_default_branch_stands_for_its_adoption(world):
    """A default branch whose configuration declares no `tasks`: the staged commit that declares it under `"new"`, and
    adds `JOB-12`, is the adoption, so the tree stands for A_K and every entry it holds is old, `JOB-12` included;
    the default branch grandfathers the same once it lands (ADR-21.2)."""
    repo = world.repo("declared")
    (repo / "docs").mkdir()
    write_lf(repo / TASKS, tasks())
    tasks_declared = configuration() + NOTES
    world.write_config(repo, tasks_declared[:tasks_declared.index("[registries.tasks]")] + NOTES, remote=None)
    landed(world, repo, "notes declared, tasks not")
    world.write_config(repo, tasks_declared, remote=None)
    write_lf(repo / TASKS, tasks(OLD + 1))
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged), staged.json()["baselines"]) == (0, [], {"tasks": "tree"}), staged.out
    sha = landed(world, repo, "tasks declared under enforce = new, with JOB-12")
    checked = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (checked.code, located(checked), checked.json()["baselines"]) == (0, [], {"tasks": sha}), checked.out
