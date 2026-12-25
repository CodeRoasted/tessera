"""Every undo that `tessr` prints, run whole by a reader who has work of his own in the tree: a new file staged, one half
staged, an edit begun in another file, a file git does not know. It puts back what the command wrote, and each byte of
that work is there afterwards."""

from __future__ import annotations

import os

import pytest

from support.drafted import drafted_fixture
from support.printed import (ACTS, CONFIG, EDITED, MISTAKE, MOVES, PARTLY, STAGED, TOKEN, Scene, clear_undo, commands,
                             index, tree)
from support.restore import land
from support.view import ok
from support.world import write_lf

FOLDERS = pytest.mark.parametrize("where", ["", "docs"], ids=["top", "subfolder"])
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
    opening = f"cd {at.repo} && " if where else ""
    assert command.startswith(opening + "git "), undo
    named = clear_undo(world, at.repo, command.removeprefix(opening), hooks=True)
    assert set(named) == {path for path in gone if not path.startswith(".git/")}, undo
    assert at.run(command).returncode == 0, at.story()
    assert tree(at) == before, at.story()
    assert index(at) == held, at.story()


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
    assert "CLAUDE.md" not in command, "HEAD holds no such file to put back"
    assert at.run(command).returncode == 0, at.story()
    assert f"{OWN} {TOKEN}\n" in (repo / "CLAUDE.md").read_text("utf-8"), at.story()
    at.nothing_leaked()


def _above(at: Scene) -> None:
    """An edit of the words above Tessera's block, which the undo's patch does not hold."""
    path = at.repo / "CLAUDE.md"
    write_lf(path, path.read_text("utf-8").replace("# Ours\n", f"# Ours {TOKEN}\n"))


def _same_line(at: Scene) -> None:
    write_lf(at.repo / "CLAUDE.md", (at.repo / "CLAUDE.md").read_text("utf-8").replace(OWN, f"{OWN} {TOKEN}"))
    at.world.git(at.repo, "add", "CLAUDE.md")


def _hidden(at: Scene) -> None:
    at.world.git(at.repo, "update-index", "--assume-unchanged", "CLAUDE.md")
    _above(at)


def _written_again(at: Scene) -> None:
    write_lf(at.repo / "llms.txt", TOKEN)


@pytest.mark.parametrize("later", [_above, _same_line, _hidden, _written_again],
                         ids=["unstaged", "staged-same-line", "hidden", "written-again"])
def test_the_undo_of_a_clear_refuses_whole_over_a_later_edit_and_passes_once_it_is_out(world, tmp_path, later):
    # refs: AC-462, ADR-26.2.24.2
    at = installed(world, tmp_path, strangers=False)
    before, held = tree(at), index(at)
    [command] = commands(cleared(at))
    clear, after = tree(at), index(at)
    later(at)
    edited = tree(at), index(at)
    ran = at.run(command)
    assert ran.returncode == 1, at.story()
    assert tree(at) == edited[0] and index(at)[0] == edited[1][0], "a refused undo has written\n" + at.story()
    if later is _hidden:
        world.git(at.repo, "update-index", "--no-assume-unchanged", "CLAUDE.md")
    for path in ("CLAUDE.md", "llms.txt"):
        if path in clear:
            (at.repo / path).write_bytes(clear[path])
        else:
            (at.repo / path).unlink(missing_ok=True)
    world.git(at.repo, "add", "CLAUDE.md")
    assert (tree(at), index(at)) == (clear, after), "the premise: the edit is out"
    assert at.run(command).returncode == 0, at.story()
    assert (tree(at), index(at)) == (before, held), at.story()


def test_the_undo_of_a_clear_keeps_a_staged_edit_of_another_line(world, tmp_path):
    # refs: AC-462, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    write_lf(repo / "CLAUDE.md", "# Ours\n\n" + "".join(f"Rule {number}.\n" for number in range(9)))
    ok(world.tessr(repo, "setup", "agents", "--edit", "CLAUDE.md"), "setup agents")
    land(world, repo, "Set up Tessera for agents")
    at = Scene(world, tmp_path, repo, strangers=False)
    whole = (repo / "CLAUDE.md").read_text("utf-8")
    [command] = commands(cleared(at))
    _above(at)
    world.git(repo, "add", "CLAUDE.md")
    assert at.run(command).returncode == 0, at.story()
    assert (repo / "CLAUDE.md").read_text("utf-8") == whole.replace("# Ours\n", f"# Ours {TOKEN}\n"), at.story()
    assert world.git(repo, "diff", "--name-only") == "" and (repo / CONFIG).is_file(), at.story()


@pytest.mark.parametrize("since", ["touched", "committed"])
def test_the_undo_of_a_clear_runs_after_a_new_date_and_after_the_commit(world, tmp_path, since):
    # refs: AC-462, ADR-26.2.24.2
    at = installed(world, tmp_path, strangers=False)
    before = tree(at)
    [command] = commands(cleared(at))
    removed = world.git(at.repo, "diff", "--cached", "--name-only", "--no-renames").splitlines()
    if since == "touched":
        os.utime(at.repo / "CLAUDE.md", (1, 1))
    else:
        world.git(at.repo, "commit", "-q", "-m", "Clear Tessera")
    assert at.run(command).returncode == 0, at.story()
    assert tree(at) == before, at.story()
    staged = world.git(at.repo, "diff", "--cached", "--name-only", "--no-renames").splitlines()
    assert staged == (removed if since == "committed" else []), at.story()


SETTINGS = {
    "crlf": {"core.autocrlf": "true"},
    "display": {"color.ui": "always", "diff.noprefix": "true", "diff.external": "false", "diff.renames": "copies"},
    "strict": {"apply.whitespace": "error-all", "diff.mnemonicPrefix": "true", "diff.context": "0"},
    "drivers": {"diff.mine.command": "false", "diff.mine.textconv": "false"},
}
"""What a reader's git may be set to. The `drivers` go with `ATTRIBUTES`."""
ATTRIBUTES = "*.md diff=mine\n*.toml -diff\n"


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS)
def test_the_undo_of_a_clear_gives_the_same_bytes_under_the_settings_of_its_reader(world, tmp_path, settings):
    # refs: AC-462, ADR-26.2.24.2
    at = installed(world, tmp_path, strangers=False)
    write_lf(at.repo / CONFIG, (at.repo / CONFIG).read_text("utf-8") + "# a line that ends on spaces   \n")
    world.git(at.repo, "commit", "-q", "-m", "Our own words", "--", CONFIG)
    for key, value in settings.items():
        world.git(at.repo, "config", key, value)
    if "diff.mine.command" in settings:
        write_lf(at.repo / ".git/info/attributes", ATTRIBUTES)
    if "core.autocrlf" in settings:
        for path in world.git(at.repo, "ls-files").splitlines():
            (at.repo / path).unlink()
        world.git(at.repo, "checkout", "--", ".")
    before = tree(at)
    [command] = commands(cleared(at))
    assert at.run(command).returncode == 0, at.story()
    assert tree(at) == before, at.story()
    assert world.git(at.repo, "status", "--porcelain") == "", at.story()


@pytest.mark.parametrize("place", ["llms.txt", CONFIG])
def test_a_folder_stops_the_undo_of_a_clear_midway_and_it_ends_once_moved_aside(world, tmp_path, place):
    # refs: AC-462, UC-6, ADR-26.2.24.2
    """The stated limit: git writes some files, leaves the index, and refuses the same line again."""
    at = installed(world, tmp_path, strangers=False)
    before = tree(at)
    [command] = commands(cleared(at))
    _above(at)
    world.git(at.repo, "add", "CLAUDE.md")
    theirs = at.repo / place / "mine.txt"
    theirs.parent.mkdir(parents=True)
    write_lf(theirs, TOKEN)
    stopped = at.run(command)
    assert stopped.returncode == 128 and theirs.read_text("utf-8") == TOKEN, at.story()
    assert at.run(command).returncode == 1 and theirs.read_text("utf-8") == TOKEN, at.story()
    (at.repo / place).rename(at.repo / "aside")
    assert at.run(command.replace(" --index ", " --cached ")).returncode == 0, at.story()
    missing = world.git(at.repo, "ls-files", "--deleted").splitlines()
    if missing:
        assert at.run("git restore -- " + " ".join(missing)).returncode == 0, at.story()
    without = world.git(at.repo, "diff", "--name-only").splitlines()
    assert set(without) <= {"AGENTS.md", "CLAUDE.md"}, at.story()
    if without:  # git stopped before it wrote the blocks again: the index holds them, and the staged edit
        world.git(at.repo, "restore", "--", *without)
    now = {path: data for path, data in tree(at).items() if not path.startswith("aside/")}
    assert now.keys() == before.keys(), at.story()
    assert TOKEN.encode() in now["CLAUDE.md"], "the staged edit is lost\n" + at.story()
    assert {path for path in now if now[path] != before[path]} == {"CLAUDE.md"}, at.story()
    assert (at.repo / "aside/mine.txt").read_text("utf-8") == TOKEN


@pytest.mark.parametrize("mark", ["--assume-unchanged", "--skip-worktree"])
@pytest.mark.parametrize("name, edited", [("clear", True), ("clear", False), ("move", True)],
                         ids=["clear-edited", "clear", "move-edited"])
def test_a_file_that_git_is_told_to_skip_refuses_what_would_write_it(world, tmp_path, name, edited, mark):
    # refs: AC-462, AC-276, ADR-26.2.24.2
    at = installed(world, tmp_path, strangers=False)
    path = "CLAUDE.md" if name == "clear" else f"docs/decisions/DEC-{1}.md"
    world.git(at.repo, "update-index", mark, path)
    if edited:
        write_lf(at.repo / path, (at.repo / path).read_text("utf-8") + TOKEN)
    assert world.git(at.repo, "status", "--porcelain") == "", "the premise: git reports no change"
    before, argv = (tree(at), index(at)), ACTS[name].argv(at)
    refused = at.tessr(*argv)
    assert refused.code == 1 and "tessr: error[E-REWRITE-DIRTY]: " in refused.err, at.story()
    line = refused.err.splitlines()[-1].removeprefix("  next: ")
    clears, _, again = line.partition("; then run it again: ")
    assert clears.startswith("git update-index ") and clears.endswith(f" -- {path}"), line
    assert again == f"tessr {' '.join(argv)}", line
    assert (tree(at), index(at)) == before, at.story()
    assert at.run(clears).returncode == 0, at.story()
    assert world.git(at.repo, "ls-files", "-v", "--", path) == f"H {path}", "git still skips the file\n" + at.story()
    again = at.tessr(*argv)
    assert (again.code == 1 and "tessr: error[E-REWRITE-DIRTY]: " in again.err) if edited else again.code == 0, at.story()


# -- the move between modes ---------------------------------------------------------------------------------------------

def local(text: str) -> str:
    """The configuration `text` of a project shared by a remote, moved to Local mode as its `next:` says."""
    assert 'remote = "origin"\n' in text
    return text.replace("[project]\n", '[project]\ndefault_branch = "main"\n').replace('remote = "origin"', 'remote = ""')


@pytest.mark.parametrize("to", ["local", "remote"])
@FOLDERS
def test_the_undo_of_a_change_of_mode_is_words_that_name_the_two_keys_and_their_version(world, tmp_path, where, to):
    # refs: AC-39, AC-354, ADR-8.2, ADR-26.2.24.2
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
    ref = "refs/heads/main" if to == "local" else "refs/remotes/origin/main"
    assert line.endswith(f"; to undo the change, put allocator.remote and project.default_branch back as {ref} has them"), line
    assert "git checkout" not in line, line
    write_lf(at.repo / CONFIG, world.git(at.repo, "show", f"{ref}:{CONFIG}") + "\n")
    assert at.tessr("status").code == 0, at.story()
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
