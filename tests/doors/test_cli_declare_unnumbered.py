"""`tessr setup declare` over a folder whose documents state no number and that no commit holds: its `next:` followed
to the end, as a reader who does what each printed line says.

Each route starts in a clone with the commit hook installed and one README committed, its default branch holding a
configuration that declares `adr` or none. The reader runs each command line whole, by `sh`; where a line says to land a
commit on the default branch, the branch is merged there, in a merge commit or squashed: on the remote, by another
clone, or in the repository itself in Local mode. He then follows the last `next:` each command prints, a refusal's
included, until none is left, or until `tessr init`, its work done, names the set-up of agents."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.declaring import CONFIG, DRAFTS, Reader, adopted, project
from support.world import write_lf

ADD = 'git add docs/specs/auth-handshake.md docs/specs/wire-format.md && git commit -m "Add the documents" -- docs/specs/auth-handshake.md docs/specs/wire-format.md'
COMMIT = 'git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml'
ADOPTION = "tessr setup converge && tessr adopt docs/specs --plan"


def drafts(repo: Path, more: dict[str, str] | None = None) -> None:
    (repo / "docs/specs").mkdir(parents=True)
    for path, text in {**DRAFTS, **(more or {})}.items():
        write_lf(repo / path, text)


def ended(world, tmp_path: Path, reader: Reader, numbers: list[str]) -> None:
    repo, told = reader.repo, "\n".join(reader.told)
    assert adopted(world, repo, reader.remote) == numbers, told
    judged = world.tessr(repo, "check", "--tree", "default", env=shim(tmp_path))
    assert judged.code == 0, f"{judged.out}{judged.err}\n{told}"
    assert "??" not in world.git(repo, "status", "--porcelain", "--untracked-files=all"), told
    if reader.remote:
        fresh = world.clone(Path(world.git(repo, "remote", "get-url", "origin")), "fresh")
        held = world.git(fresh, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
        assert {CONFIG, *DRAFTS} <= set(held), f"the default branch lacks a document: {held}\n{told}"
        judged = world.tessr(fresh, "check", env=shim(tmp_path))
        assert judged.code == 0, f"{judged.out}{judged.err}\n{told}"


def declare(world, repo: Path, tmp_path: Path) -> str:
    declared = world.tessr(repo, "setup", "declare", "docs/specs", "--prefix", "SPEC", env=shim(tmp_path))
    assert declared.code == 0, declared.out + declared.err
    return declared.out.splitlines()[-1].removeprefix("next: ")


MODES = pytest.mark.parametrize("remote", [True, False], ids=["remote", "local"])
HELD = pytest.mark.parametrize("configured", [True, False], ids=["one-more", "the-first"])
LANDED = pytest.mark.parametrize("squash", [False, True], ids=["merged", "squashed"])


@MODES
@HELD
def test_on_the_default_branch_the_next_lands_the_documents_then_declares_and_adopts(world, tmp_path, remote, configured):
    # refs: AC-318, ADR-26.2.19, ADR-26.2.12
    repo = project(world, tmp_path, remote, configured)
    drafts(repo)
    line = declare(world, repo, tmp_path)
    push = " && git push origin main" if remote else ""
    tail = ADOPTION if configured else "tessr init"
    assert line == f"{ADD}{push} && {COMMIT}{push} && {tail}", line
    reader = Reader(world, tmp_path, repo, remote, False)
    reader.follow(line)
    ended(world, tmp_path, reader, ["1", "2"])


@LANDED
@MODES
@HELD
def test_on_another_branch_the_documents_land_first_then_the_declaration(world, tmp_path, remote, configured, squash):
    # refs: AC-318, ADR-26.2.19, ADR-26.2.12
    repo = project(world, tmp_path, remote, configured)
    world.git(repo, "switch", "-q", "-c", "topic")
    drafts(repo)
    line = declare(world, repo, tmp_path)
    how, fetch = ("merge or pull request", "git fetch origin && ") if remote else ("merge or cherry-pick", "")
    assert line == (f"{ADD}; then land that commit on main ({how}), and run it again: {fetch}tessr setup declare "
                    "docs/specs"), line
    reader = Reader(world, tmp_path, repo, remote, squash)
    reader.follow(line)
    assert reader.landings == 2, "\n".join(reader.told)
    ended(world, tmp_path, reader, ["1", "2"])


@LANDED
@MODES
def test_documents_committed_on_the_branch_and_not_landed_start_the_route_at_their_landing(world, tmp_path, remote, squash):
    # refs: AC-318, ADR-26.2.19
    repo = project(world, tmp_path, remote, True)
    world.git(repo, "switch", "-q", "-c", "topic")
    drafts(repo)
    world.commit_all(repo, "my drafts")
    line = declare(world, repo, tmp_path)
    assert "git add" not in line, line
    reader = Reader(world, tmp_path, repo, remote, squash)
    reader.follow(line)
    ended(world, tmp_path, reader, ["1", "2"])


def test_from_a_detached_head_the_route_is_the_other_branchs(world, tmp_path):
    # refs: AC-318, ADR-26.2.19
    repo = project(world, tmp_path, True, True)
    world.git(repo, "switch", "-q", "--detach")
    drafts(repo)
    line = declare(world, repo, tmp_path)
    assert line.startswith(f"{ADD}; then land that commit on main "), line
    reader = Reader(world, tmp_path, repo, True, False)
    reader.follow(line)
    ended(world, tmp_path, reader, ["1", "2"])


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_a_folder_that_mixes_numbered_and_unnumbered_documents_lands_whole(world, tmp_path, branch):
    # refs: AC-318, ADR-26.2.19
    repo = project(world, tmp_path, True, True)
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    drafts(repo, {"docs/specs/SPEC-4.md": "# Retry budget\n"})
    line = declare(world, repo, tmp_path)
    assert line.startswith(ADD.replace("docs/specs/auth", "docs/specs/SPEC-4.md docs/specs/auth")), line
    reader = Reader(world, tmp_path, repo, True, False)
    reader.follow(line)
    ended(world, tmp_path, reader, ["4", "5", "6"])


@MODES
def test_documents_the_default_branch_holds_already_change_no_line_there(world, tmp_path, remote):
    # refs: AC-318, ADR-26.2.19
    repo = project(world, tmp_path, remote, True)
    drafts(repo)
    world.commit_all(repo, "my drafts")
    if remote:
        world.git(repo, "push", "-q", "origin", "main")
    line = declare(world, repo, tmp_path)
    assert line == f"{COMMIT}{' && git push origin main' if remote else ''} && {ADOPTION}", line
    reader = Reader(world, tmp_path, repo, remote, False)
    reader.follow(line)
    ended(world, tmp_path, reader, ["1", "2"])


def test_untracked_documents_that_all_state_a_number_go_in_the_declarations_commit(world, tmp_path):
    # refs: AC-299, ADR-26.2.21
    repo = project(world, tmp_path, True, True)
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/SPEC-1.md", "# Wire format\n")
    line = declare(world, repo, tmp_path)
    assert line.startswith('git add .tessera/registries.toml docs/specs/SPEC-1.md && git commit -m "Declare Tessera registries"'
                           ' -- .tessera/registries.toml docs/specs/SPEC-1.md && '), line
    reader = Reader(world, tmp_path, repo, True, False)
    reader.follow(line)
    assert adopted(world, repo, True) == ["1"], "\n".join(reader.told)
