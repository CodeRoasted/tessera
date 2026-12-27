"""A knowledge folder in a git working tree is read through no link (ADR-draft-32c1f8-13.2.9): each link met is judged by the
folder that it stands in, wherever it leads and whoever named the folder. Outside a git working tree a link is followed. A
file that a person gives by its path is in test_cli_kb_given.py."""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path

import pytest

from support.kbfolders import FILE, OURS, PRIVATE, TRUST, Files, ended, holding, refusal
from support.kbimport import trust
from support.kblinks import (FOUND, KINDS, NAMED, OUTSIDE, SIGNATURE, TO_A_FILE, UNREACHABLE, Tree, left_out,
                             refused, text_way_out)
from support.world import SYMLINKS, removed, write_lf

pytestmark = SYMLINKS


@pytest.fixture
def tree(world, monkeypatch, capsys):
    made = Tree(world, Files(world.root / "exported", monkeypatch, capsys))
    yield made
    ended(world)


def a_link_in(tree: Tree, folder: str, name: str, kind: str) -> Path:
    """`folder` made a knowledge folder in which `name` is a link; where that leads."""
    place, private = tree.path / folder, tree.private(kind)
    place.mkdir(parents=True)
    to = private / (name if name != SIGNATURE else FILE)
    if name == SIGNATURE:
        shutil.copyfile(tree.files.of(OURS), place / FILE)
    if name != TRUST:
        write_lf(place / TRUST, trust(trusted=(FILE,)))
    else:
        tree.files.put(place, PRIVATE)
        (place / TRUST).unlink()
    tree.link(f"{folder}/{name}", to)
    return to


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("name", [FILE, SIGNATURE])
def test_a_file_that_is_a_link_or_whose_signature_is_one_is_left_out_and_named(tree, name, kind):
    # refs: AC-draft-32c1f8-15
    a_link_in(tree, FOUND, name, kind)
    tree.commit()
    left_out(tree.run("brief", "ADR-1"), FILE)
    status = tree.run("status", "--json")
    assert (status.code, status.json()["parts"], status.json()["refused"]) == \
        (0, [], [{"file": FILE, "code": UNREACHABLE}]), status
    printed = tree.run("status").out
    assert FILE in printed and UNREACHABLE in printed, printed
    left_out(tree.run("brief", "ADR-1", named=FOUND), FILE)
    left_out(tree.run("brief", "ADR-1", named=tree.path / FOUND), FILE)
    tree.silent()


def test_the_link_counts_once_git_tracks_it_no_longer(tree):
    # refs: AC-draft-32c1f8-15
    """`git reset` to the base of a branch leaves the branch's link in the working tree."""
    tree.commit()
    base = tree.world.git(tree.path, "rev-parse", "HEAD")
    a_link_in(tree, FOUND, FILE, OUTSIDE)
    tree.commit()
    tree.world.git(tree.path, "reset", "-q", base)
    assert tree.world.git(tree.path, "ls-files", FOUND) == "", "the premise: git tracks no link"
    left_out(tree.run("brief", "ADR-1"), FILE)
    tree.silent()


def test_the_other_files_of_the_folder_are_served_beside_one_that_is_a_link(tree):
    # refs: AC-draft-32c1f8-15
    a_link_in(tree, FOUND, FILE, OUTSIDE)
    tree.files.put(tree.path / FOUND, OURS, "y.kb.zip", trusted=(FILE,))
    tree.commit()
    briefed = tree.run("brief", "ADR-1", "--json")
    assert briefed.code == 0 and OURS in briefed.out, briefed
    assert briefed.json()["knowledge_base"]["refused"] == [{"file": FILE, "code": UNREACHABLE}], briefed.out
    tree.silent()


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("name", [FILE, SIGNATURE])
def test_a_merge_refuses_a_link_in_the_place_of_a_file_or_of_its_signature_and_writes_nothing(tree, name, kind):
    # refs: AC-draft-32c1f8-15
    to = a_link_in(tree, NAMED, name, kind)
    tree.commit()
    said = refused(tree.run("kb", "merge", NAMED, "--out", "m.kb.zip"), name, str(to))
    assert said["next"].startswith("if you made this link, copy the file itself to ") and \
        said["next"].endswith(f"{name}{TO_A_FILE}"), said
    assert not (tree.path / "m.kb.zip").exists()
    tree.silent()


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("folder", [FOUND, NAMED])
def test_a_trust_file_that_is_a_link_refuses_the_folder(tree, folder, kind):
    # refs: AC-draft-32c1f8-15
    to = a_link_in(tree, folder, TRUST, kind)
    tree.commit()
    ran = [tree.run(*argv, named=name) for argv in (("brief", "ADR-1"), ("status",))
           for name in (folder, *([None] if folder == FOUND else []))]
    ran.append(tree.run("kb", "merge", folder, "--out", "m.kb.zip"))
    for said in [refused(each, TRUST, str(to)) for each in ran]:
        assert text_way_out(said["next"]), said
    assert not (tree.path / "m.kb.zip").exists()
    tree.silent()


def test_the_text_put_in_the_trust_file_itself_is_the_way_out(tree):
    # refs: AC-draft-32c1f8-15
    """What the refusal's `next:` says is done: the text, then the command that it gives, if it gives one."""
    place = tree.files.put(tree.path / FOUND, OURS)
    text = (place / TRUST).read_text("utf-8")
    write_lf(tree.world.root / "text", text)
    (place / TRUST).unlink()
    tree.link(f"{FOUND}/{TRUST}", tree.world.root / "text")
    tree.commit()
    said = refused(tree.run("brief", "ADR-1"), TRUST)
    (place / TRUST).unlink()
    write_lf(place / TRUST, text)
    _, stops, stop = said["next"].partition(": tessr ")
    if stops:
        stopped = tree.run(*shlex.split(stop))
        assert stopped.code == 0, stopped
    briefed = tree.run("brief", "ADR-1")
    assert briefed.code == 0 and OURS in briefed.out, briefed


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("folder, link", [(FOUND, FOUND), (FOUND, ".tessera"), (NAMED, NAMED), ("docs/deep/kb", "docs/deep")])
def test_a_link_in_the_place_of_the_folder_or_of_one_above_it_refuses_it(tree, folder, link, kind):
    # refs: AC-draft-32c1f8-15
    """The engine is given the folder at the end of the link, in which nothing is one: the door alone can tell."""
    private = tree.private(kind)
    if link != folder:
        private = tree.files.put(private.parent / f"{private.name}-above" / "kb", PRIVATE).parent
        write_lf(tree.path / ".git/info/exclude", "/kept/\n/kept-above/\n")
    tree.link(link, private)
    tree.commit()
    found = [refused(tree.run("brief", "ADR-1", named=name), link) for name in (folder, tree.path / folder)]
    if folder == FOUND:
        found.append(refused(tree.run("brief", "ADR-1"), link))
    found.append(refused(tree.run("kb", "merge", folder, "--out", "m.kb.zip"), link))
    for said in found:
        assert said["next"].startswith("make ") and \
            said["next"].endswith(f"{link} a folder of the clone, not a link, then run the command again"), said
    assert not (tree.path / "m.kb.zip").exists()
    tree.silent()


def test_an_engine_that_serves_the_folder_already_does_not_answer_for_a_link_to_it(tree):
    # refs: AC-draft-32c1f8-15
    """The folder at the end is served to whoever names it, and its engine runs: the link is judged at each call."""
    private = tree.private(OUTSIDE)
    tree.link(NAMED, private)
    tree.commit()
    served = tree.world.tessr(tree.world.root, "brief", "ADR-1", env={"TESSR_KB_DIR": str(private)})
    assert served.code == 0 and PRIVATE in served.out, f"the premise: its engine serves it: {served}"
    tree.before = holding(tree.world.root, PRIVATE)
    refused(tree.run("brief", "ADR-1", named=NAMED), NAMED)
    tree.silent()


@pytest.fixture
def shared(tree):
    """`shared`, a tracked link of the tree to a second clone, whose own knowledge folder holds no link."""
    second = tree.world.repo("second")
    tree.files.put(second / FOUND, PRIVATE)
    tree.world.git(second, "add", "-A")
    tree.world.git(second, "commit", "-q", "-m", "a knowledge folder")
    tree.link("shared", second)
    tree.commit()
    return tree


def test_a_link_to_another_clone_is_judged_by_the_tree_that_it_stands_in(shared):
    # refs: AC-draft-32c1f8-15
    folder = f"shared/{FOUND}"
    for name in (folder, shared.path / folder):
        refused(shared.run("kb", "merge", str(name), "--out", "m.kb.zip"), "shared")
        refused(shared.run("brief", "ADR-1", named=name), "shared")
    outside = shared.world.root / "elsewhere"
    outside.mkdir()
    refused(shared.run("brief", "ADR-1", named=shared.path / folder, cwd=outside), "shared")
    assert not (shared.path / "m.kb.zip").exists()
    shared.silent()


def test_a_tessera_folder_that_is_a_link_to_that_of_another_clone_is_refused(shared):
    # refs: AC-draft-32c1f8-15
    shared.link(".tessera", shared.world.root / "second/.tessera")
    shared.commit()
    refused(shared.run("brief", "ADR-1"), ".tessera")
    shared.silent()


@pytest.mark.parametrize("launch", [(), ("--kb", NAMED)], ids=["found", "named"])
@pytest.mark.parametrize("what", [FILE, TRUST, "the folder"])
def test_the_mcp_door_gives_the_same_refusals(tree, what, launch):
    # refs: AC-draft-32c1f8-15
    folder = NAMED if launch else FOUND
    if what == "the folder":
        tree.link(folder, tree.private(OUTSIDE))
    else:
        a_link_in(tree, folder, what, OUTSIDE)
    tree.commit()
    (brief_failed, brief), (_, find) = tree.door(*launch)
    assert (brief_failed, refusal(brief)["code"]) == (True, "E-KB-EMPTY" if what == FILE else UNREACHABLE), brief
    assert (FILE if what == FILE else what if what == TRUST else folder) in refusal(brief)["found"], brief
    assert UNREACHABLE in brief and UNREACHABLE in find, (brief, find)
    tree.silent()


def of_another_account(tree: Tree) -> dict[str, str]:
    """Git takes the tree for another account's, by the variable that its own tests set."""
    return {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}


def broken(tree: Tree) -> dict[str, str]:
    """A `.git` that git opens nothing by."""
    removed(tree.path / ".git")
    (tree.path / ".git").mkdir()
    return {}


def a_file(tree: Tree) -> dict[str, str]:
    """A `.git` that is a file, as in a linked working tree."""
    os.rename(tree.path / ".git", tree.world.root / "store")
    write_lf(tree.path / ".git", f"gitdir: {tree.world.root / 'store'}\n")
    return {}


@pytest.mark.parametrize("state", [of_another_account, broken, a_file])
@pytest.mark.parametrize("what", [FILE, TRUST, "the folder"])
def test_a_named_folder_is_refused_alike_whether_git_opens_its_tree_or_not(tree, what, state):
    # refs: AC-draft-32c1f8-15
    if what == "the folder":
        tree.link(NAMED, tree.private(OUTSIDE))
    else:
        a_link_in(tree, NAMED, what, OUTSIDE)
    tree.commit()
    env = state(tree)
    tree.before = holding(tree.world.root, PRIVATE)
    opened = tree.world.git(tree.path, "-c", "safe.directory=", "status", "--porcelain", check=False)
    if state is of_another_account:
        tree.world.env.update(env)
        assert tree.world.git(tree.path, "rev-parse", "--show-toplevel", check=False) == "", f"the premise: {opened}"
    briefed = tree.run("brief", "ADR-1", named=NAMED)
    left_out(briefed, FILE) if what == FILE else refused(briefed, TRUST if what == TRUST else NAMED)
    refused(tree.run("kb", "merge", NAMED, "--out", "m.kb.zip"), NAMED if what == "the folder" else what)
    (failed, brief), _ = tree.door("--kb", NAMED)
    assert failed and UNREACHABLE in brief, brief
    assert not (tree.path / "m.kb.zip").exists()
    tree.silent()


def test_outside_a_git_working_tree_a_folder_made_of_links_is_served_and_merged(world, monkeypatch, capsys):
    # refs: AC-draft-32c1f8-15
    """As a container platform mounts a volume: each file a link to `..data/<file>`, itself a link to a folder. The folder
    is reached by a link too."""
    files, mount = Files(world.root / "exported", monkeypatch, capsys), world.root / "mount"
    files.put(mount / "..2026", OURS)
    os.symlink("..2026", mount / "..data")
    for name in (FILE, TRUST):
        os.symlink(f"..data/{name}", mount / name)
    (world.root / "work/.tessera").mkdir(parents=True)
    os.symlink(mount, world.root / "work/.tessera/kb")
    try:
        for named in ({}, {"TESSR_KB_DIR": str(mount)}):
            briefed = world.tessr(world.root / "work", "brief", "ADR-1", env=named)
            assert briefed.code == 0 and OURS in briefed.out, briefed
        merged = world.tessr(world.root / "work", "kb", "merge", str(mount), "--out", "m.kb.zip")
        assert merged.code == 0 and holding(world.root / "work", OURS) == {"m.kb.zip"}, merged
    finally:
        ended(world)


@pytest.mark.parametrize("ignored", [False, True], ids=["tracked", "ignored"])
def test_in_a_git_working_tree_a_folder_with_no_link_is_served_as_before(tree, ignored):
    # refs: AC-draft-32c1f8-15
    """A link that stands outside the tree, on the way to it, is followed: a person or the deployment made it."""
    if ignored:
        write_lf(tree.path / ".git/info/exclude", "*.kb.zip\ntrust.toml\n")
    for folder in (FOUND, NAMED):
        tree.files.put(tree.path / folder, OURS)
    tree.commit()
    assert bool(tree.world.git(tree.path, "ls-files")) is not ignored, "the premise"
    os.symlink(tree.path, tree.world.root / "alias")
    ran = [tree.run("brief", "ADR-1"), tree.run("brief", "ADR-1", named=NAMED),
           tree.run("brief", "ADR-1", named=tree.world.root / "alias" / NAMED, cwd=tree.world.root)]
    assert [(each.code, OURS in each.out) for each in ran] == [(0, True)] * 3, tree.said
    merged = tree.run("kb", "merge", NAMED, "--out", "m.kb.zip")
    assert merged.code == 0 and "m.kb.zip" in holding(tree.path, OURS), merged
    (failed, brief), _ = tree.door("--kb", NAMED)
    assert not failed and OURS in brief, brief
