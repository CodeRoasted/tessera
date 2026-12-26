"""Root's partial clone, one promisor of which is a repository of the user's on this machine (ADR-3.2.2, "In a partial clone, git
contacts a remote by itself"). Hers lacks the object too, and its configuration names the program that git 2.34.1 and 2.43.0 run to
fetch it, with root's rights."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.accountgits import partial
from support.accountremote import GITS, Gits, each_that_leaves, is_refused_the_remote, moved, told
from support.accounts import ROOT, Accounts, lines, refused


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


WHICH = ("its origin", "another remote", "a remote with a filter alone", "a path", "a name with a blank")
"""Where the clone's promisor is named: git takes `promisor`, `partialCloneFilter` or `extensions.partialClone` for it."""


class Lacking:
    """The clone, `hers`, and two logs: who ran the program that her configuration names, and who opened her repository, which
    the clone's own configuration tells."""

    def __init__(self, two: Accounts, which: str, whole: bool = False):
        git, self.two = two.git_program, two
        self.clone, remote, self.blob = partial(two, ROOT, two.root / f"clones-{ROOT}")
        if whole:
            two.ok(ROOT, "sh", "-c", '"$1" rev-list --objects --all | cut -d" " -f1 | "$1" cat-file --batch-check', "sh", git, cwd=self.clone)
            assert two.tessr(ROOT, self.clone, "system", "fetch").code == 0, "the premise: the clone has its Ledgers"
            two.stop(ROOT, self.clone)
        self.hers, self.ran, self.opened = two.root / f"clones-{two.user}/hers.git", two.open_log("ran"), two.open_log("opened")
        two.as_root("cp", "-R", str(remote), str(remote.with_name("own.git")))
        moved(two, remote, self.hers, two.user)
        two.as_root("rm", str(self.hers / "objects" / self.blob[:2] / self.blob[2:]))
        program = two.program("hers/pack", f'id -u >> "{self.ran}"\nexit 1\n')
        for key, value in {"core.repositoryFormatVersion": "1", "extensions.partialClone": "origin", "remote.origin.promisor": "true",
                           "remote.origin.url": str(two.root), "remote.origin.uploadpack": str(program)}.items():
            two.ok(two.user, git, "config", key, value, cwd=self.hers)
        opens = two.program("opens/pack", f'id -u >> "{self.opened}"\nexec git-upload-pack "$@"\n')
        name = {"its origin": "origin", "a path": os.path.relpath(self.hers, self.clone), "a name with a blank": "of hers"}.get(which, "hers")
        settings = {f"remote.{name}.url": f"file://{self.hers}", f"remote.{name}.promisor": "true", f"remote.{name}.uploadpack": str(opens)}
        if name != "origin":
            settings |= {"remote.origin.url": f"file://{remote.with_name('own.git')}", "extensions.partialClone": name}
            for key in ("promisor", "partialCloneFilter"):  # git takes either for the mark of a promisor
                two.ok(ROOT, git, "config", "--unset", f"remote.origin.{key}", cwd=self.clone)
        if which == "a remote with a filter alone":
            del settings[f"remote.{name}.promisor"], settings["extensions.partialClone"]
            settings[f"remote.{name}.partialCloneFilter"] = "blob:none"
        if which == "a path":
            for key in ("url", "promisor"):
                del settings[f"remote.{name}.{key}"]
        for key, value in settings.items():
            two.ok(ROOT, git, "config", key, value, cwd=self.clone)

    def renamed(self, lacking: bool = False) -> None:
        """A document that the clone lacks, renamed in the index, whose new text the clone holds: git compares the two.
        Where `lacking`, the new text is the one that it lacks, and the old one is held."""
        two, git = self.two, self.two.git_program
        two.ok(ROOT, git, "update-ref", "refs/heads/main", "origin/main", cwd=self.clone)
        text = "# DEC-1 — First\n\nThe remote's, which cites DEC-999. Renamed.\n"
        new = two.ok(ROOT, git, "hash-object", "-w", "--stdin", cwd=self.clone, stdin=text.encode())
        if lacking:
            tree = two.ok(ROOT, git, "mktree", cwd=self.clone, stdin=f"100644 blob {new}\tolder.md\n".encode())
            commit = two.ok(ROOT, git, "commit-tree", "-p", "HEAD", "-m", "older", tree, cwd=self.clone)
            two.ok(ROOT, git, "update-ref", "refs/heads/main", commit, cwd=self.clone)
        else:
            two.ok(ROOT, git, "rm", "-q", "--cached", "docs/dec/DEC-1.md", cwd=self.clone)
        two.ok(ROOT, git, "update-index", "--add", "--cacheinfo", f"100644,{self.blob if lacking else new},docs/renamed.md", cwd=self.clone)

    def taken_back(self) -> str:
        """A commit taken back by `git reset --soft`, with a file that nobody holds and is no document, and one that cites a section, renamed
        in the index since: `check` asks git which document of that commit it was, and git compares the texts of both. The
        clone holds every other text, so no fetch of `tessr`'s own comes first."""
        two, git = self.two, self.two.git_program
        for name, text in {"docs/notes.md": "# Notes\n\nAlpha is DEC-1.1.\n\nThe end.\n", "docs/moved.md": "# Notes\n\nAlpha is DEC-1.1.\n\nThe very end.\n"}.items():
            two.write(ROOT, self.clone / name, text)
        two.ok(ROOT, git, "add", "docs/notes.md", cwd=self.clone)
        lost = two.ok(ROOT, git, "hash-object", "--stdin", cwd=self.clone, stdin=b"# Notes\n\nAlpha is DEC-1.1.\n\nThe lost end.\n")
        two.ok(ROOT, git, "update-index", "--add", "--cacheinfo", f"100644,{lost},lacked.txt", cwd=self.clone)
        tree = two.ok(ROOT, git, "write-tree", "--missing-ok", cwd=self.clone)
        commit = two.ok(ROOT, git, "commit-tree", "-p", "HEAD", "-m", "taken back", tree, cwd=self.clone)
        two.ok(ROOT, git, "update-ref", "-m", "commit: taken back", "HEAD", commit, cwd=self.clone)
        two.ok(ROOT, git, "reset", "-q", "--soft", "HEAD~1", cwd=self.clone)
        two.ok(ROOT, git, "rm", "-q", "--cached", "-f", "lacked.txt", "docs/notes.md", cwd=self.clone)
        two.ok(ROOT, "rm", str(self.clone / "docs/notes.md"))
        two.ok(ROOT, git, "add", "docs/moved.md", cwd=self.clone)
        return commit


@pytest.mark.parametrize("tree", ["staged", "default", "staged, a commit taken back"])
@pytest.mark.parametrize("which", WHICH)
def test_no_git_of_root_s_opens_the_promisor_of_another_account(two, which, tree):
    # refs: AC-draft-6aa761-1
    scene, gits = Lacking(two, which, whole="taken back" in tree), Gits(two)
    asked = ["check", "--tree", tree.partition(",")[0]]
    if tree == "staged":
        scene.renamed()
    elif tree != "default":
        asked += ["--was", scene.taken_back()]
    for name in gits.programs:
        two.kill_engines()
        said = two.tessr(ROOT, scene.clone, *asked, env=gits.environment(name))
        assert (lines(scene.ran), lines(scene.opened)) == ([], []), f"with {name}: hers ran as root, or was opened: {said}"
        is_refused_the_remote(two, said, scene.hers)


def test_a_promisor_of_no_name_is_refused_at_that_name(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    two.ok(ROOT, two.git_program, "config", "extensions.partialClone", "-x", cwd=clone)
    two.ok(ROOT, two.git_program, "config", "core.repositoryFormatVersion", "1", cwd=clone)
    said = two.tessr(ROOT, clone, "check")
    assert "error[E-ENGINE-UNREACHABLE]: -x: git does not say which repository it would contact" in told(said), said


def test_a_configuration_that_git_does_not_list_is_refused(two):
    # refs: AC-draft-6aa761-1
    """A program in the place of git fails at the listing of the promisors alone."""
    clone = two.clone(ROOT)
    mute = two.program("mute/git", f"""case "$*" in *config*promisor*) echo "fatal: no list today" >&2; exit 128;; esac
exec "{two.git_program}" "$@"
""")
    said = two.tessr(ROOT, clone, "mint", "dec", "Next", env=two.environment(ROOT, PATH=f"{mute.parent}:{two.path}"))
    assert "error[E-ENGINE-UNREACHABLE]: git config: git does not say which repository it would contact" in told(said), said
    refused(said, found="no list today",
            following="repair the remote's address in git's configuration, then run the command again")


@pytest.mark.parametrize("name", GITS)
@pytest.mark.parametrize("lacked", ["the old text of a rename", "the new text of a rename", "a file of a commit taken back"])
def test_no_command_of_root_s_opens_it(two, lacked, name):
    # refs: AC-draft-6aa761-1
    """Each command starts its engine, whose first gits have nobody to tell."""
    scene, gits = Lacking(two, "another remote", whole="taken back" in lacked), Gits(two)
    if "taken back" in lacked:
        scene.taken_back()
    else:
        scene.renamed(lacked == "the new text of a rename")
    wrong = each_that_leaves(two, scene.clone, gits.environment(name), scene.ran, scene.opened)
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("which", WHICH)
@pytest.mark.parametrize("version", ["2.34.1", "2.43.0"])
def test_the_scene_above_has_a_program_of_hers_run_by_git_alone(two, version, which):
    # refs: AC-draft-6aa761-1
    """The control: with no `tessr`, the released git runs it."""
    program = two.released_git(version)
    if program is None:
        pytest.skip(f"git {version} is not among the released gits")
    scene = Lacking(two, which)
    said = two.run(ROOT, str(program), "cat-file", "-p", scene.blob, cwd=scene.clone,
            env=two.environment(ROOT, PATH=f"{Path(program).parent}:{two.path}"))
    assert lines(scene.opened) and str(ROOT) in lines(scene.ran), f"{lines(scene.opened)} {lines(scene.ran)} {said}"


@pytest.mark.parametrize("which", WHICH[:2])
def test_a_promisor_that_root_s_configuration_names_is_opened(two, which):
    # refs: AC-draft-6aa761-1
    """The lacking object is there, so root's `check` reads the document that cites a number never allocated."""
    scene = Lacking(two, which)
    own = scene.clone.with_name("own.git")
    two.as_root("cp", str(own / "objects" / scene.blob[:2] / scene.blob[2:]), str(scene.hers / "objects" / scene.blob[:2]))
    two.trusts(scene.hers)
    said = two.tessr(ROOT, scene.clone, "check", "--tree", "default")
    assert said.code == 1 and b"DEC-999" in said.err, said
    assert set(lines(scene.opened)) == {str(ROOT)}, "the premise: git opens her repository"
