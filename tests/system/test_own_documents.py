"""`ci/own_documents.py`, the `tessera` job's step that holds what `tessr check` does not judge of this repository's own
files. On a small repository with this one's registries, it passes, and each planted fault alone turns it red, its
refusal naming the file, the line, the rule and what to do: a private registry's id in a file or in its path, with
nothing written after it shown; a private registry declared; a row out of order; a row or an Entry file kept beside the
line that retires it; a criterion with no home, with two, or named with no row; and one citing another registry. On the
merge a pull request is judged on, a private id that one commit of the branch adds is refused by that commit's id,
though a later commit removes it, and an id of main's own past, which the branch merged, is not."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from support.world import REPO, run_bounded, write_lf

SCRIPT = REPO / "ci" / "own_documents.py"
CONFIG = """\
schema = 15

[project]
name = "small"

[registries.acceptance]
prefix = "AC"

[registries.acceptance.storage]
kind = "file"
path = "docs/acceptance-criteria.md"

[registries.acceptance.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.adr]
prefix = "ADR"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.user-guide]
prefix = "UG"

[registries.user-guide.storage]
kind = "directory"
path = "docs/user-guide"
file_name = "{n:03}-{title}.md"

[registries.user-guide-depth]
prefix = "UGD"

[registries.user-guide-depth.storage]
kind = "directory"
path = "docs/user-guide-depth"
file_name = "{n:03}-{title}.md"
"""
CRITERIA = "docs/acceptance-criteria.md"
ADR = "docs/adr/ADR-001-queues.md"
GUIDE = "docs/user-guide/002-start.md"
MOVES = ".tessera/moves"
DRAFT = "AC-" + "draft-0a1b2c-1"
PART = "AC-1" + ".s1"
"""Two ids this repository does not hold, built at run time, so no line of this file cites one."""
FILES = {
    ".tessera/registries.toml": CONFIG,
    MOVES: "# acts\nretire\tAC-9\t0\t\tNo longer wanted\nretire\tAC-2\t0\nrestore\tAC-2\t1\n",
    CRITERIA: "# Criteria\n\n## AC-1 — One\n\nIt holds, as AC-2 does.\n\n### S1 — A part {#s1}\n\nPart.\n\n"
              "## AC-2 — Two\n\nA line `ADR-1`, and `a span over\ntwo lines, ADR-1`.\n\n"
              "```\nADR-1\n## AC-1 — Shown\n```\n\n"
              f"## {DRAFT} — Drafted\n\nText.\n",
    ADR: f"# ADR-1 — Queues\n\n- AC-1 — One\n- {PART} — A part\n",
    GUIDE: f"# UG-2 — Start\n\nAC-1 is cited here.\n\n- AC-2 — Two\n- {DRAFT} — Drafted\n",
}


def committed(world, repo: Path, files: dict[str, str | None]) -> str:
    """The commit that writes `files` over what `repo` holds, a file given as None removed."""
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        if text is None:
            (repo / path).unlink()
        else:
            write_lf(repo / path, text)
    return world.commit_all(repo, "Documents")


def judge(world, repo: Path, event: str = "push"):
    return run_bounded([sys.executable, "-I", str(SCRIPT)], cwd=repo, capture_output=True, encoding="utf-8",
                       env={**world.env, "GITHUB_EVENT_NAME": event})


def run(world, files: dict[str, str]):
    repo = world.repo("own-documents")
    committed(world, repo, files)
    return judge(world, repo)


def branched(world) -> Path:
    """A repository whose `main` holds FILES, `topic` checked out on it."""
    repo = world.repo("own-documents")
    world.git(repo, "checkout", "-q", "-B", "main")
    committed(world, repo, FILES)
    world.git(repo, "checkout", "-q", "-b", "topic")
    return repo


def merged(world, repo: Path) -> None:
    """`main` checked out as the merge a pull request of `topic` is judged on."""
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "Merge topic", "topic")


def refusals(world, files: dict[str, str]) -> list[str]:
    """What the step refuses, each `<path>:<line>: <rule>: <text>`; its exit and its count agree with them."""
    result = run(world, files)
    lines = result.stdout.splitlines()
    found = [re.sub(r"^::error [^:]*::", "", line) for line in lines if line.startswith("::error ")]
    assert (result.returncode, lines[-1]) == (1, f"own documents: refused: {len(found)} found"), \
        (result.stdout, result.stderr)
    return found


def planted(path: str, old: str, new: str) -> dict[str, str]:
    assert FILES[path].count(old) == 1, (path, old)
    return {**FILES, path: FILES[path].replace(old, new)}


def held(rest: str = "31", prefix: str = "TASK") -> str:
    """A private registry's id built at run time, so no line of this file holds one."""
    return f"{prefix}-{rest}"


@pytest.mark.runs_scripts
def test_a_repository_that_keeps_every_rule_passes(world):
    # refs: ADR-17.2, RUL-209.1
    result = run(world, FILES)
    assert (result.returncode, result.stdout) == (
        0, f"own documents: {len(FILES)} files and 1 commits read; passes\n"), \
        (result.stdout, result.stderr)


@pytest.mark.runs_scripts
@pytest.mark.parametrize("identity, shown", [
    (held("31"), held("3")), (f"private::{held('9', 'PRUL')}", held("9", "PRUL")),
    (held("draft-0a1b2c-4", "AUD"), held("draft-0a1b2c-4", "AUD"))], ids=["plain", "scoped", "provisional"])
def test_a_private_id_in_a_file_is_refused_and_nothing_after_it_is_shown(world, identity, shown):
    # refs: AC-422
    found = refusals(world, {**FILES, "src/a.py": f"x = 1\n# see `{identity}`, The Unannounced Title\n"})
    assert len(found) == 2 and found[0].startswith(
        f"src/a.py:2: private id: {shown}… is a private registry's id; write the public entry it stands for"), found
    assert "Unannounced" not in "".join(found)


@pytest.mark.runs_scripts
def test_a_private_id_in_a_path_is_refused_and_the_path_is_cut_there(world):
    # refs: AC-422
    path = f"docs/{held('012')}-the-unannounced-title.md"
    result = run(world, {**FILES, path: f"# {held('12')}\n"})
    assert result.returncode == 1 and result.stdout.count(f"docs/{held('0')}…:1: private id: ") == 2, result.stdout
    assert "unannounced" not in result.stdout, result.stdout


@pytest.mark.runs_scripts
@pytest.mark.parametrize("path, place", [("notes.md", "notes.md:1"), (f"docs/{held('7')}-unannounced.md", None)],
                         ids=["in-a-file", "in-a-path"])
def test_an_id_one_commit_adds_and_a_later_one_removes_is_refused_by_the_first(world, path, place):
    # refs: AC-422
    repo = branched(world)
    first = committed(world, repo, {path: f"See {held()}, The Unannounced Title\n" if place else "Text.\n"})
    committed(world, repo, {path: None})
    merged(world, repo)
    result = judge(world, repo, "pull_request")
    shown = f"{place}: private id in a commit: commit {first[:12]} adds {held('3')}…, a private registry's id; " \
        if place else f"docs/{held('7')}…:1: private id in a commit: commit {first[:12]} adds a file whose path holds"
    assert result.returncode == 1 and f"::{shown}" in result.stdout, (result.stdout, result.stderr)
    assert "another commit does not remove the id: drop it with a rebase" in result.stdout
    assert "stays readable on GitHub by its id until it is deleted there" in result.stdout
    assert result.stdout.endswith("own documents: refused: 1 found\n"), result.stdout
    assert "nannounced" not in result.stdout, result.stdout


@pytest.mark.runs_scripts
def test_a_branch_that_merges_main_is_not_judged_on_mains_past(world):
    # refs: AC-422
    repo = branched(world)
    committed(world, repo, {"topic.md": "Topic.\n"})
    world.git(repo, "checkout", "-q", "main")
    committed(world, repo, {"notes.md": f"See {held()}.\n"})
    committed(world, repo, {"notes.md": "See nothing.\n"})
    world.git(repo, "checkout", "-q", "topic")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "Merge main", "main")
    merged(world, repo)
    result = judge(world, repo, "pull_request")
    assert (result.returncode, result.stdout) == (
        0, f"own documents: {len(FILES) + 2} files and 3 commits read; passes\n"), (result.stdout, result.stderr)


@pytest.mark.runs_scripts
def test_an_id_a_merge_itself_writes_is_refused_by_that_merge(world):
    # refs: AC-422
    repo = branched(world)
    committed(world, repo, {"notes.md": "Topic.\n"})
    world.git(repo, "checkout", "-q", "main")
    committed(world, repo, {"main.md": "Main.\n"})
    world.git(repo, "checkout", "-q", "topic")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "main")
    merge = committed(world, repo, {"notes.md": f"Topic.\n{held()}\n"})
    committed(world, repo, {"notes.md": "Topic.\n"})
    merged(world, repo)
    result = judge(world, repo, "pull_request")
    refusal = f"::notes.md:2: private id in a commit: commit {merge[:12]} adds"
    assert result.returncode == 1 and refusal in result.stdout, \
        (result.stdout, result.stderr)
    assert result.stdout.endswith("own documents: refused: 1 found\n"), result.stdout


@pytest.mark.runs_scripts
def test_a_pull_request_whose_commits_are_not_all_there_is_never_passed(world):
    # refs: AC-422
    repo = branched(world)
    committed(world, repo, {"notes.md": "Topic.\n"})
    result = judge(world, repo, "pull_request")
    assert result.returncode == 2 and "is not the merge a pull request is judged on" in result.stdout, result.stdout
    merged(world, repo)
    shallow = repo.parent / "shallow"
    world.git(repo, "clone", "-q", "--depth", "2", repo.as_uri(), str(shallow))
    result = judge(world, shallow, "pull_request")
    assert result.returncode == 2 and "check out with fetch-depth: 0" in result.stdout, (result.stdout, result.stderr)


@pytest.mark.runs_scripts
def test_a_private_registry_declared_is_refused(world):
    # refs: AC-422
    config = CONFIG + '\n[registries.work]\nprefix = "TASK"\ntitle = "Unannounced"\n\n[registries.work.storage]\n' \
        'kind = "directory"\npath = "work"\nfile_name = "{n}-{title}.md"\n'
    line = config.split("\n").index('prefix = "TASK"') + 1
    found = refusals(world, {**FILES, ".tessera/registries.toml": config})
    assert len(found) == 1 and found[0].startswith(
        f".tessera/registries.toml:{line}: private id: a private registry is declared here; remove its tables"), found
    assert "Unannounced" not in found[0]


@pytest.mark.runs_scripts
@pytest.mark.parametrize("files, expected", [
    pytest.param(planted(CRITERIA, f"## {DRAFT} — Drafted", f"## {DRAFT} — Drafted\n\nText.\n\n"
                         "## AC-1 — One again"),
                 f"{CRITERIA}:25: order: the row of AC-1 stands after the row of AC-2; put the rows in the order",
                 id="row-out-of-order"),
    pytest.param(planted(MOVES, "retire\tAC-9", "retire\tAC-1"),
                 f"{CRITERIA}:3: ended entry: AC-1 is kept beside {MOVES}:2, which retires it; remove its row or file",
                 id="row-kept"),
    pytest.param(planted(MOVES, "retire\tAC-9", "retire\tADR-1"),
                 f"{ADR}:1: ended entry: ADR-1 is kept beside {MOVES}:2, which retires it; remove its row or file",
                 id="file-kept"),
    pytest.param(planted(MOVES, "retire\tAC-9", "retire\tUG-2"),
                 f"{GUIDE}:1: ended entry: UG-2 is kept beside {MOVES}:2, which retires it; remove its row or file",
                 id="file-kept-with-no-prefix-in-its-name"),
    pytest.param(planted(GUIDE, "- AC-2 — Two\n", ""),
                 f"{CRITERIA}:11: home: AC-2 has no home; write the item `- AC-2 — <title>`", id="no-home"),
    pytest.param(planted(ADR, f"- {PART} — A part\n", ""),
                 f"{CRITERIA}:7: home: {PART} has no home; write the item `- {PART} — <title>`",
                 id="a-part-with-no-home"),
    pytest.param(planted(GUIDE, f"- {DRAFT} — Drafted\n", ""),
                 f"{CRITERIA}:21: home: {DRAFT} has no home; write the item", id="a-draft-with-no-home"),
    pytest.param(planted(GUIDE, "- AC-2 — Two\n", "- AC-2 — Two\n- AC-1 — One\n"),
                 f"{GUIDE}:6: home: AC-1 has its home at {ADR}:3 already; keep one of the two", id="two-homes"),
    pytest.param(planted(GUIDE, "- AC-2 — Two\n", "- AC-2 — Two\n- AC-9 — Nine\n"),
                 f"{GUIDE}:6: home: this item names AC-9, which has no row in {CRITERIA}; remove the item",
                 id="a-home-of-no-row"),
    pytest.param(planted(CRITERIA, "as AC-2 does", "as ADR-1.2 does"),
                 f"{CRITERIA}:5: criterion's citation: AC-1 cites ADR-1; a criterion stands alone: say here what",
                 id="citing-an-adr"),
])
def test_each_planted_fault_alone_is_refused(world, files, expected):
    # refs: ADR-17.2, RUL-209.1
    found = refusals(world, files)
    assert found[0].startswith(expected), found
    if "order:" not in expected:
        assert len(found) == 1, found


@pytest.mark.runs_scripts
@pytest.mark.parametrize("files, expected", [
    pytest.param({path: text for path, text in FILES.items() if path != CRITERIA}, CRITERIA, id="no-criteria-file"),
    pytest.param(planted(".tessera/registries.toml", "level = 2", "level = 3"), "no row of the registry acceptance",
                 id="no-row-read"),
])
def test_a_tree_the_rules_cannot_read_is_never_passed(world, files, expected):
    # refs: ADR-17.2
    result = run(world, files)
    assert result.returncode == 2 and expected in result.stdout, (result.returncode, result.stdout, result.stderr)


@pytest.mark.reads_repository
def test_the_tessera_job_runs_the_step_on_every_event_with_no_secret():
    # refs: ADR-17.2
    workflow = (REPO / ".github/workflows/tessera.yml").read_text("utf-8")
    step = re.search(r"^      - name: own documents\n((?:        .*\n)+)", workflow, re.MULTILINE)
    assert step and step[1].splitlines() == ["        if: ${{ !cancelled() }}", "        shell: bash",
                                             "        run: python3 ci/own_documents.py"], step and step[1]
