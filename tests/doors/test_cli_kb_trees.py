"""Which links stand in a git working tree (ADR-draft-32c1f8-13.2.9), where a `.git` above them is not what tells it: git, as
the command is run, gives the tree; the way goes up again by `..`; and a link of the tree leads to another outside it. Each
refusal shows the path as it was given."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.kbfolders import FILE, OURS, PRIVATE, TRUST, Files, ended, holding
from support.kbimport import trust
from support.kblinks import FOUND, NAMED, OUTSIDE, UNREACHABLE, Tree, left_out, refused
from support.world import SYMLINKS, Result, run_bounded, write_lf

pytestmark = SYMLINKS
THE_FOLDER = "the folder"


@pytest.fixture
def tree(world, monkeypatch, capsys):
    made = Tree(world, Files(world.root / "exported", monkeypatch, capsys))
    yield made
    ended(world)


def by_the_environment(tree: Tree) -> tuple[dict[str, str], Path]:
    """What tells git the tree: variables, and the folder that the command runs in."""
    return {"GIT_DIR": str(tree.world.root / "store"), "GIT_WORK_TREE": str(tree.path)}, tree.path


def by_its_configuration(tree: Tree) -> tuple[dict[str, str], Path]:
    tree.world.git(tree.path, "--git-dir", str(tree.world.root / "store"), "config", "core.worktree", str(tree.path))
    return {"GIT_DIR": str(tree.world.root / "store")}, tree.path


def by_the_configuration_of_the_folder_it_runs_in(tree: Tree) -> tuple[dict[str, str], Path]:
    """That folder holds the `.git`, whose configuration names the tree, elsewhere."""
    by_its_configuration(tree)
    place = tree.world.root / "holder"
    place.mkdir()
    os.rename(tree.world.root / "store", place / ".git")
    assert tree.world.git(place, "rev-parse", "--show-toplevel") == tree.path.as_posix(), "the premise"
    return {}, place


TOLD = [by_the_environment, by_its_configuration, by_the_configuration_of_the_folder_it_runs_in]


def carried(tree: Tree, what: str, folder: str, to: Path) -> None:
    """The tree carries the knowledge folder `folder`, in which `what` is a link to what `to` holds, or which is one to it."""
    if what == THE_FOLDER:
        return tree.link(folder, to)
    place = tree.path / folder
    if what == TRUST:
        tree.files.put(place, PRIVATE)
        (place / TRUST).unlink()
    else:
        place.mkdir(parents=True)
        write_lf(place / TRUST, trust(trusted=(FILE,)))
    tree.link(f"{folder}/{what}", to / what)


def store_apart(tree: Tree) -> None:
    """The tree committed, and its git directory put elsewhere: no `.git` stands in it or above."""
    tree.commit()
    os.rename(tree.path / ".git", tree.world.root / "store")
    tree.before = holding(tree.world.root, PRIVATE)


def refused_for(result: Result, what: str) -> None:
    left_out(result, FILE) if what == FILE else refused(result, TRUST if what == TRUST else "kb")


@pytest.mark.parametrize("told", TOLD)
@pytest.mark.parametrize("what", [FILE, TRUST, THE_FOLDER])
def test_a_tree_that_git_gives_with_no_git_above_is_one(tree, what, told):
    # refs: AC-draft-32c1f8-15, AC-634
    private = tree.private(OUTSIDE)
    for folder in (FOUND, NAMED):
        carried(tree, what, folder, private)
    store_apart(tree)
    env, cwd = told(tree)
    if cwd == tree.path:
        refused_for(tree.run("brief", "ADR-1", **env), what)
    refused_for(tree.run("brief", "ADR-1", named=tree.path / NAMED, cwd=cwd, **env), what)
    tree.silent()


@pytest.mark.parametrize("told", TOLD)
@pytest.mark.parametrize("what", [FILE, TRUST, THE_FOLDER])
def test_a_command_given_a_path_of_a_tree_that_git_gives_refuses_it(tree, what, told):
    # refs: AC-draft-32c1f8-15
    carried(tree, what, NAMED, tree.private(OUTSIDE))
    store_apart(tree)
    env, cwd = told(tree)
    named, shown = tree.path / NAMED, "kb" if what == THE_FOLDER else what
    refused(tree.run("kb", "merge", str(named), "--out", "m.kb.zip", cwd=cwd, **env), shown)
    if what == TRUST:
        refused(tree.run("kb", "verify", str(tree.files.of(OURS)), "--trust", str(named / TRUST), cwd=cwd, **env), TRUST)
    else:
        for command in ("text", "verify"):
            refused(tree.run("kb", command, str(named / FILE), cwd=cwd, **env), shown)
    assert not (cwd / "m.kb.zip").exists()
    tree.silent()


@pytest.mark.parametrize("told", TOLD)
@pytest.mark.parametrize("what", [FILE, TRUST, THE_FOLDER])
def test_the_mcp_door_given_a_folder_of_a_tree_that_git_gives_refuses_it(tree, what, told):
    # refs: AC-draft-32c1f8-15
    carried(tree, what, NAMED, tree.private(OUTSIDE))
    store_apart(tree)
    env, cwd = told(tree)
    said = tree.door("--kb", str(tree.path / NAMED), cwd=cwd, **env)
    assert [failed and UNREACHABLE in text for failed, text in said] == [True, True], said
    tree.silent()


@pytest.mark.parametrize("told", TOLD)
@pytest.mark.parametrize("what", [FILE, THE_FOLDER])
def test_an_import_of_a_file_of_a_tree_that_git_gives_is_refused(tree, what, told):
    # refs: AC-draft-32c1f8-15
    carried(tree, what, NAMED, tree.private(OUTSIDE))
    sound = tree.files.put(tree.world.root / "sound", OURS)
    store_apart(tree)
    env, cwd = told(tree)
    given = str(tree.path / NAMED / FILE)
    refused(tree.run("kb", "import", "--kb", str(sound), given, cwd=cwd, **env), "kb" if what == THE_FOLDER else FILE)
    [(failed, text)] = tree.door("--kb", str(sound), tools=(("import", {"path": given}),), cwd=cwd, **env)
    assert failed and UNREACHABLE in text, text
    tree.silent()


def test_an_engine_that_read_a_link_while_git_gave_no_tree_does_not_answer_once_it_gives_one(tree):
    # refs: AC-draft-32c1f8-15
    """One folder, and one engine of it that runs already: it followed the link, which stood in no tree then."""
    carried(tree, FILE, NAMED, tree.private(OUTSIDE))
    store_apart(tree)
    first = tree.world.tessr(tree.path, "brief", "ADR-1", env={"TESSR_KB_DIR": str(tree.path / NAMED)})
    assert first.code == 0 and PRIVATE in first.out, f"the premise: the link is followed: {first}"
    tree.before = tree.held()
    env, _ = by_the_environment(tree)
    left_out(tree.run("brief", "ADR-1", named=NAMED, **env), FILE)
    said = tree.door("--kb", NAMED, **env)
    assert [failed and UNREACHABLE in text for failed, text in said] == [True, True], said
    tree.silent()


@pytest.mark.skipif(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="no folder is closed to root, nor on Windows")
@pytest.mark.parametrize("above", ["..", "../../.."], ids=["a-folder-of-the-tree", "the-tree-itself"])
def test_a_link_met_from_a_folder_whose_folders_above_are_closed_is_still_refused(tree, above):
    # refs: AC-draft-32c1f8-15
    """The shell entered the folder, and one above was closed since: the tree's own top hides then whether it is one."""
    closed = tree.path / "docs/closed"
    (closed / "w").mkdir(parents=True)
    os.symlink(tree.private(OUTSIDE) / FILE, closed / "w" / FILE)
    tree.commit()
    try:
        done = run_bounded(["sh", "-c", f'cd docs/closed/w && chmod 0 {above} && exec "$@"', "sh", sys.executable, "-m", "tessr",
                            "kb", "text", FILE], cwd=tree.path, env=tree.world.env, capture_output=True, encoding="utf-8")
    finally:
        tree.path.chmod(0o755)
        closed.chmod(0o755)
    tree.said.append(done.stdout + done.stderr)
    assert done.returncode != 0 and "error[E-" in done.stderr, done
    tree.silent()


@pytest.mark.skipif(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="no folder is closed to root, nor on Windows")
@pytest.mark.parametrize("out, written", [("m.kb.zip", True), ("hop/m.kb.zip", False)], ids=["beside", "through-a-link"])
def test_nothing_is_written_through_a_link_from_a_folder_whose_folders_above_are_closed(tree, out, written):
    # refs: AC-draft-32c1f8-15, AC-draft-32c1f8-6
    closed, away = tree.path / "docs/closed", tree.world.root / "away"
    here = closed / "w"
    tree.files.put(here / "kb", OURS)
    away.mkdir()
    os.symlink(away, here / "hop")
    tree.commit()
    try:
        done = run_bounded(["sh", "-c", 'cd docs/closed/w && chmod 0 .. && exec "$@"', "sh", sys.executable, "-m", "tessr",
                            "kb", "merge", "kb", "--out", out], cwd=tree.path, env=tree.world.env, capture_output=True, encoding="utf-8")
    finally:
        closed.chmod(0o755)
    assert (done.returncode == 0, (here / "m.kb.zip").exists()) == (written, written), done
    assert list(away.iterdir()) == [] and "Traceback" not in done.stderr, done


def test_a_link_outside_the_tree_that_git_gives_is_followed(tree):
    # refs: AC-draft-32c1f8-15
    place = tree.world.root / "work"
    kept = tree.files.put(tree.world.root / "far", OURS)
    place.mkdir()
    os.symlink(kept, place / "kb")
    store_apart(tree)
    env, _ = by_the_environment(tree)
    briefed = tree.run("brief", "ADR-1", named=place / "kb", **env)
    printed = tree.run("kb", "text", str(place / "kb" / FILE), **env)
    assert [(each.code, OURS in each.out) for each in (briefed, printed)] == [(0, True)] * 2, tree.said


def test_a_way_that_goes_up_again_is_still_in_the_tree(tree):
    # refs: AC-draft-32c1f8-15
    """The folders are the tree's own; the last way goes out of the tree and back."""
    private = tree.private(OUTSIDE)
    tree.link(FILE, private / FILE)
    tree.link("linked", private)
    (tree.path / "docs/deep").mkdir(parents=True)
    write_lf(tree.path / "docs/deep/note.md", "# Note\n")
    tree.commit()
    for up in ("docs/..", "docs/deep/../..", f"../{tree.path.name}"):
        refused(tree.run("kb", "text", f"{up}/{FILE}"), FILE)
        refused(tree.run("kb", "verify", str(tree.path / up / FILE)), FILE)
        refused(tree.run("kb", "merge", f"{up}/linked", "--out", "m.kb.zip"), "linked")
        refused(tree.run("brief", "ADR-1", named=f"{up}/linked"), "linked")
    tree.silent()


def test_a_name_given_in_a_folder_below_the_top_of_the_tree_is_still_in_the_tree(tree):
    # refs: AC-draft-32c1f8-15
    private, below = tree.private(OUTSIDE), tree.path / "docs/deep"
    tree.link(f"docs/deep/{FILE}", private / FILE)
    sound = tree.files.put(tree.world.root / "sound", OURS)
    tree.commit()
    for command in (("text",), ("verify",), ("import", "--kb", str(sound))):
        refused(tree.run("kb", *command, FILE, cwd=below), FILE)
    tree.silent()


def test_a_refusal_shows_the_path_as_it_was_given(tree):
    # refs: AC-draft-32c1f8-15
    """`..` after a link goes up from where the link leads: read by its letters alone, the path names another place. Windows
    itself reads it so: there the way through `hop` names no file, and is not asked for, and each other path is shown as the
    system reads it, `..` taken out."""
    tree.files.put(tree.path / "docs", OURS)
    (tree.path / "docs/deep/er").mkdir(parents=True)
    write_lf(tree.path / "docs/deep/er/note.md", "# Note\n")
    tree.link("hop", Path("docs/deep/er"))
    tree.link(FILE, tree.private(OUTSIDE) / FILE)
    tree.commit()
    wrong = []
    after_a_link = () if os.name == "nt" else (f"hop/../../{FILE}",)
    for given in (*after_a_link, f"docs/../{FILE}", f"docs/deep/../../{FILE}"):
        said = refused(tree.run("kb", "text", given), "hop" if given.startswith("hop") else FILE)
        if (FILE if os.name == "nt" else given) not in f"{said['location']} {said['found']}":
            wrong.append(f"{given}: {said}")
    assert not wrong, "\n".join(wrong)
    tree.silent()


@pytest.mark.parametrize("what", [FILE, TRUST, THE_FOLDER])
def test_a_link_of_the_tree_counts_wherever_the_links_after_it_stand(tree, what):
    # refs: AC-draft-32c1f8-15
    """The link of the tree leads to one outside it, and that one to the private file: the last link stands in no tree."""
    private, hop = tree.private(OUTSIDE), tree.world.root / "hop"
    hop.mkdir()
    for name in (FILE, TRUST):
        os.symlink(private / name, hop / name)
    os.symlink(private, tree.world.root / "folder")
    for folder in (FOUND, NAMED):
        carried(tree, what, folder, tree.world.root / "folder" if what == THE_FOLDER else hop)
    tree.commit()
    refused_for(tree.run("brief", "ADR-1"), what)
    refused_for(tree.run("brief", "ADR-1", named=NAMED), what)
    refused(tree.run("kb", "merge", NAMED, "--out", "m.kb.zip"), "kb" if what == THE_FOLDER else what)
    if what != TRUST:
        refused(tree.run("kb", "text", f"{NAMED}/{FILE}"), "kb" if what == THE_FOLDER else FILE)
    tree.silent()
