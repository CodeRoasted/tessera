"""`tessr setup declare` over a folder whose documents state no number and that no commit holds: its `next:` followed
to the end, as a reader who does what each printed line says.

Each route starts in a clone with the commit hook installed and one README committed, its default branch holding a
configuration that declares `adr` or none. The reader runs each command line whole, by `sh`; where a line says to land a
commit on the default branch, the branch is merged there, in a merge commit or squashed: on the remote, by another
clone, or in the repository itself in Local mode. He then follows the last `next:` each command prints, a refusal's
included, until none is left, or until `tessr init`, its work done, names the set-up of agents."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.check import shim
from support.paste import judge
from support.routes import command_lines
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
DRAFTS = {"docs/specs/wire-format.md": "# Wire format\n", "docs/specs/auth-handshake.md": "# Auth handshake\n"}
ADD = 'git add docs/specs && git commit -m "Add the documents"'
COMMIT = 'git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
ADOPTION = "tessr setup converge && tessr adopt docs/specs --plan"
LANDING = re.compile(r"\bland (?:that|the) commit\b")
AGENTS = "tessr setup agents"
STEPS = 12
"""More command lines than any route of these tests holds: a route that loops ends here."""


def configuration(remote: bool) -> str:
    return ('schema = 15\n\n[project]\nname = "acme"\n' + ("" if remote else 'default_branch = "main"\n')
            + f'\n[allocator]\nremote = "{"origin" if remote else ""}"\n'
            '\n[registries.adr]\nprefix = "ADR"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.adr.storage]\n'
            'kind = "directory"\npath = "docs/adr"\n')


def project(world, tmp_path: Path, remote: bool, configured: bool) -> Path:
    """The repository on `main`, its working tree clean, the commit hook installed."""
    seed = world.repo("seed" if remote else "acme")
    write_lf(seed / "README.md", "# Acme\n")
    if configured:
        (seed / ".tessera").mkdir()
        write_lf(seed / CONFIG, configuration(remote))
    world.commit_all(seed, "start")
    repo = seed
    if remote:
        bare = world.bare("acme.git")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        repo = world.clone(bare, "acme")
    for step in ([("setup", "converge")] if configured else []) + [("setup", "hooks")]:
        done = world.tessr(repo, *step, env=shim(tmp_path))
        assert done.code == 0, done.out + done.err
    return repo


class Reader:
    """Who follows a `next:` in `repo`; `squash`, how what it says to land is landed."""

    def __init__(self, world, tmp_path: Path, repo: Path, remote: bool, squash: bool):
        self.world, self.repo, self.remote, self.squash = world, repo, remote, squash
        self.env = {**world.env, **shim(tmp_path)}
        self.told: list[str] = []
        self.landings = 0

    def sh(self, line: str):
        ran = run_bounded(["sh", "-c", line], cwd=self.repo, env=self.env, capture_output=True, encoding="utf-8")
        self.told.append(f"$ {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}")
        return ran

    def land(self) -> None:
        self.landings += 1
        git, at = self.world.git, self.repo
        merged = git(self.repo, "rev-parse", "HEAD")
        if self.remote:
            git(self.repo, "push", "-q", "-f", "origin", "HEAD:refs/heads/topic")
            at = self.world.clone(Path(git(self.repo, "remote", "get-url", "origin")), f"host-{self.landings}")
        else:
            left = git(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
            git(self.repo, "switch", "-q", "main")
        if self.squash:
            git(at, "merge", "-q", "--squash", merged)
            git(at, "commit", "-q", "-m", f"land {self.landings}, squashed")
        else:
            git(at, "merge", "-q", "--no-ff", "-m", f"land {self.landings}", merged)
        if self.remote:
            git(at, "push", "-q", "origin", "HEAD:main")
        else:
            git(self.repo, "switch", "-q", left)
        self.told.append(f"# landed {self.landings}")

    def follow(self, line: str) -> None:
        """`line`, then the last `next:` of what its last command prints, to the end."""
        steps = 0
        waiting = judge().clauses(line)
        while waiting:
            clause = waiting.pop(0)
            if LANDING.search(clause):
                self.land()
            for command in command_lines(clause):
                steps += 1
                assert steps <= STEPS, "the route does not end:\n" + "\n".join(self.told)
                ran = self.sh(command)
                printed = [text.strip()[len("next: "):] for text in (ran.stdout + "\n" + ran.stderr).splitlines()
                           if text.strip().startswith("next: ") and AGENTS not in text]
                if ran.returncode != 0:
                    assert "error[E-DECLARE-KNOWN]" in ran.stderr, "a command of the route fails:\n" + "\n".join(self.told)
                    waiting = []
                if printed and (command.endswith("--plan") or not waiting):
                    waiting = [*judge().clauses(printed[-1]), *waiting]


def adopted(world, repo: Path, remote: bool) -> list[str]:
    where = Path(world.git(repo, "remote", "get-url", "origin")) if remote else repo
    held = world.git(where, "cat-file", "-p", "refs/tessera/alloc/specs:entries")
    return [row.split("\t")[0] for row in held.splitlines()]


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
    assert "git add docs/specs" not in line and COMMIT not in line, line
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
    assert line.startswith(ADD), line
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
    assert line.startswith('git add .tessera/registries.toml docs/specs && git commit -m "Declare Tessera registries" && '), line
    reader = Reader(world, tmp_path, repo, True, False)
    reader.follow(line)
    assert adopted(world, repo, True) == ["1"], "\n".join(reader.told)
