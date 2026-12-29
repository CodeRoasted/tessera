"""Root's command meets a knowledge folder that nobody named (ADR-3.2.2, "One that `tessr` finds is trusted as a clone is"),
beside the rule of every account on whose a folder found is, and on the links of a git working tree (ADR-40.2.9)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support import kbimport
from support.accounts import ROOT, Accounts, as_owner, refused, refused_at_once
from support.kbrepos import Sandbox, scoped_fixture

ASKED = ("find", "adr", "vault")


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


@pytest.fixture
def made(tmp_path) -> Path:
    """A knowledge folder whose one file its `trust.toml` trusts."""
    box = Sandbox(tmp_path / "box")
    box.git(tmp_path, "config", "--global", "safe.directory", "*")
    try:
        file = kbimport.exported(box, scoped_fixture(box), tmp_path / "out")
        return kbimport.folder(tmp_path / "made/kb", [file], kbimport.trust(trusted=(file.name,)))
    finally:
        box.stop()


def holder(two, made: Path, uid: int) -> Path:
    """A folder of `uid`'s that holds `.tessera/kb/`, all of it `uid`'s, and that everyone may read."""
    above = two.root / f"above-{uid}"
    two.as_root("sh", "-c", 'mkdir -p "$1/.tessera" && cp -R "$2" "$1/.tessera/kb" && chown -R "$3:$3" "$1" && chmod -R a+rX "$1"',
                "sh", str(above), str(made), str(uid))
    return above


def answers(said) -> bool:
    return said.code == 0 and re.search(rb"ADR-\d", said.out) is not None


def test_root_reads_a_folder_of_another_account_that_it_found_once_it_trusts_it(two, made):
    # refs: AC-draft-6aa761-1
    above = holder(two, made, two.user)
    assert answers(two.tessr(two.user, above, *ASKED)), "the premise: the folder answers its own account"
    two.kill_engines()
    refused_at_once(two, lambda: two.tessr(ROOT, above, *ASKED, seconds=30), found=(str(above), str(two.user)),
                    following=as_owner(two.user, "folder"))
    said = two.tessr(ROOT, above, *ASKED).err.decode("utf-8")
    assert "expected a knowledge folder that root owns, or one that root's own git configuration trusts" in said, said
    assert "safe.directory" not in said and "TESSR_KB_DIR" not in said, f"no line tells an agent how to trust it: {said}"
    assert two.engines() == [], "root's command started an engine"
    two.trusts(above)
    said = two.tessr(ROOT, above, *ASKED)
    assert answers(said), f"root trusts it now: {said}"


@pytest.mark.parametrize("name", ["trust.toml", "the file"])
@pytest.mark.parametrize("what", ["a link", "a named pipe"])
def test_in_a_folder_of_another_account_root_follows_no_link_and_waits_for_no_pipe(two, made, name, what):
    # refs: AC-draft-6aa761-1
    above = holder(two, made, two.user)
    two.trusts(above)
    folder = above / ".tessera/kb"
    at = folder / name if name == "trust.toml" else next(folder / path for path in two.tree(folder) if path.endswith(".kb.zip"))
    kept = above / "kept"
    two.ok(two.user, "mv", str(at), str(kept))
    two.ok(two.user, *(("ln", "-s", str(kept), str(at)) if what == "a link" else ("mkfifo", str(at))))
    way_out = f"make {at} a file of the knowledge folder, not a link" if what == "a link" else f"move {at} out of the way"
    refused(two.tessr(ROOT, above, *ASKED, seconds=30), found=str(at),
            following=f"have {two.user} run this: {way_out}, then run the command again")


@pytest.mark.parametrize("whose", ["root's", "the user's"])
def test_a_link_to_a_folder_of_root_s_is_followed_only_where_it_is_root_s_too(two, made, whose):
    # refs: AC-draft-6aa761-1
    """As a container platform mounts a folder: outside a git working tree, `kb` is a link."""
    above, mounted = holder(two, made, ROOT), two.root / "mounted"
    uid = ROOT if whose == "root's" else two.user
    two.as_root("sh", "-c", 'mv "$1/.tessera/kb" "$2" && ln -s "$2" "$1/.tessera/kb" && chown -h "$3:$3" "$1/.tessera/kb"', "sh",
                str(above), str(mounted), str(uid))
    said = two.tessr(ROOT, above, *ASKED)
    if uid == ROOT:
        assert answers(said), said
    else:
        refused(said, found=(str(above / ".tessera/kb"), str(two.user)))


def test_a_link_of_a_git_working_tree_is_refused_where_every_folder_is_root_s(two, made):
    # refs: AC-draft-6aa761-1
    """The rule of every account holds for root too: a pull request can carry the link."""
    above, mounted = holder(two, made, ROOT), two.root / "mounted"
    two.as_root("sh", "-c", 'mv "$1/.tessera/kb" "$2" && ln -s "$2" "$1/.tessera/kb"', "sh", str(above), str(mounted))
    two.ok(ROOT, two.git_program, "init", "-q", str(above))
    said = two.tessr(ROOT, above, *ASKED)
    refused(said, found=f"a link to {mounted}")
