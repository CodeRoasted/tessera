"""Every undo that `tessr` prints, run whole by a reader who has work of his own in the tree: a new file staged, one half
staged, an edit begun in another file, a file git does not know. It puts back what the command wrote, and each byte of
that work is there afterwards."""

from __future__ import annotations

import re

import pytest

from support.drafted import drafted_fixture
from support.printed import (ACTS, AGENT_FILES, CONFIG, EDITED, MOVES, PARTLY, STAGED, TOKEN, Scene, commands)
from support.restore import land
from support.view import ok
from support.world import write_lf

FOLDERS = pytest.mark.parametrize("where", ["", "docs"], ids=["top", "subfolder"])
MISTAKE = "if this clear was a mistake: "
OWN = "Never deploy on a Friday."


def installed(world, tmp_path, where: str = "", strangers: bool = True) -> Scene:
    """A clone whose agent files have landed, two of them with words of its own above Tessera's block, and its reader's
    work beside them."""
    _, repo = drafted_fixture(world)
    for name in ("AGENTS.md", "CLAUDE.md"):
        write_lf(repo / name, f"# Ours\n\n{OWN}\n")
    ok(world.tessr(repo, "setup", "agents", "--edit", "AGENTS.md", "--edit", "CLAUDE.md"), "setup agents")
    land(world, repo, "Set up Tessera for agents")
    return Scene(world, tmp_path, repo, where, strangers)


def tree(at: Scene) -> dict[str, bytes]:
    """Every file of the working tree but `.git`'s, and every hook."""
    return {path.relative_to(at.repo).as_posix(): path.read_bytes() for path in sorted(at.repo.rglob("*")) if path.is_file()
            and (".git" not in path.relative_to(at.repo).parts or path.parent == at.repo / ".git/hooks")}


def index(at: Scene) -> tuple[str, str]:
    git = at.world.git
    return git(at.repo, "ls-files", "-s"), git(at.repo, "status", "--porcelain", "--untracked-files=all")


def cleared(at: Scene) -> str:
    """The undo of the first run of `setup clear`, as printed."""
    done = at.tessr(*ACTS["clear"].argv(at))
    assert done.code == 0, at.story()
    [undo] = [line for line in done.out.splitlines() if line.startswith(MISTAKE)]
    return undo


# -- the clear ----------------------------------------------------------------------------------------------------------

@FOLDERS
def test_the_undo_of_a_clear_puts_the_whole_tree_back_beside_unfinished_work(world, tmp_path, where):
    # refs: AC-462, AC-39, ADR-26.2.24.2
    at = installed(world, tmp_path, where)
    before, held = tree(at), index(at)
    undo = cleared(at)
    gone = {path for path, data in before.items() if tree(at).get(path) != data}
    assert {CONFIG, "CLAUDE.md", "llms.txt", ".git/hooks/pre-commit"} <= gone, "the premise: the clear removed them"
    assert not gone & set(at.kept), "the clear itself touched unfinished work"
    [command] = commands(undo)
    assert command.startswith(f"cd {at.repo} && git restore " if where else "git restore "), undo
    assert at.run(command).returncode == 0, at.story()
    assert tree(at) == before, at.story()
    assert index(at) == held, at.story()


def test_the_undo_of_a_clear_names_each_tracked_file_the_run_changed(world, tmp_path):
    # refs: AC-462, ADR-26.2.24.2
    at = installed(world, tmp_path, strangers=False)
    undo = cleared(at)
    changed = world.git(at.repo, "diff", "--cached", "--name-only", "--no-renames").splitlines()
    assert set(changed) >= {CONFIG, ".gitattributes", *AGENT_FILES}, "the premise: more than ten files"
    named = re.fullmatch(re.escape(MISTAKE) + r"git restore --staged --worktree -- (.+) && tessr setup hooks", undo)
    assert named and sorted(named[1].split(" ")) == sorted(changed), undo


def _unstaged(at: Scene, path: str) -> None:
    write_lf(at.repo / path, (at.repo / path).read_text("utf-8") + f"\n# begun {TOKEN}\n")


def _staged(at: Scene, path: str) -> None:
    _unstaged(at, path)
    at.world.git(at.repo, "add", "--", path)


def _half_staged(at: Scene, path: str) -> None:
    _staged(at, path)
    _unstaged(at, path)


@pytest.mark.parametrize("edit", [_unstaged, _staged, _half_staged], ids=["unstaged", "staged", "half-staged"])
@pytest.mark.parametrize("path", [CONFIG, "CLAUDE.md", "llms.txt", ".gitattributes"])
def test_a_clear_over_an_edit_of_a_file_it_would_change_is_refused_and_writes_nothing(world, tmp_path, path, edit):
    # refs: AC-462, ADR-13.2, ADR-26.2.24.2
    at = installed(world, tmp_path)
    edit(at, path)
    before, held = tree(at), index(at)
    refused = at.tessr(*ACTS["clear"].argv(at))
    assert refused.code == 1 and "tessr: error[E-REWRITE-DIRTY]: " in refused.err and path in refused.err, at.story()
    assert (tree(at), index(at)) == (before, held), at.story()
    shown = at.tessr("setup", "clear", "--plan")
    assert shown.code == 1 and CONFIG in shown.out and "tessr: error[E-REWRITE-DIRTY]: " in shown.err, at.story()
    assert (tree(at), index(at)) == (before, held), at.story()


@FOLDERS
def test_the_words_of_an_agent_file_never_committed_outlive_the_clear_and_its_undo(world, tmp_path, where):
    # refs: AC-462, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    write_lf(repo / "CLAUDE.md", f"# Ours\n\n{OWN} {TOKEN}\n")
    ok(world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md"), "setup agents")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "admit the clients", "--", CONFIG)
    at = Scene(world, tmp_path, repo, where)
    undo = cleared(at)
    assert f"{OWN} {TOKEN}\n" in (repo / "CLAUDE.md").read_text("utf-8"), at.story()
    [command] = commands(undo)
    assert "CLAUDE.md" not in command, "git restore refuses a path that git does not know"
    assert at.run(command).returncode == 0, at.story()
    assert f"{OWN} {TOKEN}\n" in (repo / "CLAUDE.md").read_text("utf-8"), at.story()
    at.nothing_leaked()


# -- the move between modes ---------------------------------------------------------------------------------------------

def local(text: str) -> str:
    """The configuration `text` of a project shared by a remote, moved to Local mode as its `next:` says."""
    assert 'remote = "origin"\n' in text
    return text.replace("[project]\n", '[project]\ndefault_branch = "main"\n').replace('remote = "origin"', 'remote = ""')


@pytest.mark.parametrize("to", ["local", "remote"])
@FOLDERS
def test_the_undo_of_a_change_of_mode_puts_the_configuration_back_and_no_other_file(world, tmp_path, where, to):
    # refs: AC-39, ADR-8.2, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    shared = (repo / CONFIG).read_text("utf-8")
    at = Scene(world, tmp_path, repo, where)
    if to == "remote":
        write_lf(repo / CONFIG, local(shared))
        world.git(repo, "commit", "-q", "--no-verify", "-m", "Local mode", "--", CONFIG)
        world.git(repo, "push", "-q", "origin", "main")
    write_lf(at.repo / MOVES, f"a drafted act {TOKEN}\n")
    before, held = tree(at), index(at)
    write_lf(at.repo / CONFIG, local(shared) if to == "local" else shared)
    refused = at.tessr("status")
    assert refused.code == 1 and "tessr: error[E-CONFIG-SOURCE]: " in refused.err, at.story()
    line = refused.err.splitlines()[-1].removeprefix("  next: ")
    undo = commands(line)[-1]
    assert "; to undo the change: " + undo in line, line
    ref = "refs/heads/main" if to == "local" else "refs/remotes/origin/main"
    assert undo.removeprefix(f"cd {at.repo} && ") == f"git checkout {ref} -- {CONFIG}", line
    assert at.run(undo).returncode == 0, at.story()
    assert (tree(at), index(at)) == (before, held), at.story()


# -- the merge that CI will refuse --------------------------------------------------------------------------------------

@pytest.fixture
def merged(world, tmp_path):
    """`main` after a merge that no hook refused and CI will: what the `post-merge` hook printed, run from `where`."""
    def merging(where: str) -> tuple[Scene, str, str]:
        at = installed(world, tmp_path, where, strangers=False)
        git, repo = world.git, at.repo
        write_lf(repo / EDITED, f"# Half\n\nA landed page.\n\nUnfinished {TOKEN}\n")
        git(repo, "stash", "-q")
        git(repo, "switch", "-q", "-c", "side")
        write_lf(repo / "docs/side.md", "# Side\n")
        write_lf(repo / "docs/later.md", "# Later\n\nWe wait for DEC-1.7.\n")
        git(repo, "add", "docs")
        git(repo, "commit", "-q", "--no-verify", "-m", "side")
        git(repo, "switch", "-q", "main")
        git(repo, "stash", "pop", "-q")
        stood = git(repo, "rev-parse", "HEAD")
        ran = at.run("git merge --no-ff --no-edit side")
        said = (ran.stdout + ran.stderr).splitlines()
        assert git(repo, "rev-list", "--parents", "-n", "1", "HEAD").count(" ") == 2, at.story()
        [line] = [text.removeprefix("next: ") for text in said if text.startswith("next: undo the merge: ")]
        return at, line, stood
    return merging


def staged_since(at: Scene) -> dict[str, bytes]:
    """A new file staged, one half staged and one that git does not know, beside the edit begun before the merge."""
    write_lf(at.repo / STAGED, f"mine\n{TOKEN}\n")
    write_lf(at.repo / PARTLY, f"one\ntwo {TOKEN}\n")
    at.world.git(at.repo, "add", STAGED, PARTLY)
    write_lf(at.repo / PARTLY, f"one\ntwo {TOKEN}\nthree {TOKEN}\n")
    write_lf(at.repo / ".env", TOKEN)
    return {path: (at.repo / path).read_bytes() for path in (STAGED, PARTLY, ".env", EDITED)}


@FOLDERS
def test_the_undo_of_a_merge_keeps_what_was_staged_and_begun_since(world, merged, where):
    # refs: AC-243, AC-39, ADR-26.2.18, ADR-26.2.24.2
    at, line, stood = merged(where)
    mine = staged_since(at)
    undo = commands(line)[0]
    assert undo.removeprefix(f"cd {at.repo} && ") == "git reset --keep ORIG_HEAD", line
    assert at.run(undo).returncode == 0, at.story()
    assert world.git(at.repo, "rev-parse", "HEAD") == stood and not (at.repo / "docs/side.md").exists(), at.story()
    assert {path: (at.repo / path).read_bytes() for path in mine} == mine, at.story()


@pytest.mark.parametrize("staged", [False, True], ids=["unstaged", "staged"])
def test_the_undo_of_a_merge_leaves_an_edit_of_a_file_the_merge_brought(world, merged, staged):
    # refs: AC-243, ADR-26.2.18, ADR-26.2.24.2
    at, line, _ = merged("")
    mine = staged_since(at)
    write_lf(at.repo / "docs/side.md", f"# Side\n\nMore {TOKEN}\n")
    if staged:
        world.git(at.repo, "add", "docs/side.md")
    before, held = tree(at), index(at)
    ran = at.run(commands(line)[0])
    assert ran.returncode != 0, "git drops the merge under an edit of its file\n" + at.story()
    assert (tree(at), index(at)) == (before, held) and mine, at.story()
