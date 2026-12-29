"""Git's own files in a clone of the user's that root trusts (ADR-3.2.2, "Another account"): root's hooks read `SQUASH_MSG`,
the reflogs and the files beside them, so a link that the user put there leads to a file of root's, and a named pipe holds
the command for ever."""

from __future__ import annotations

import secrets
from pathlib import Path

import pytest

from support.accounts import ROOT, Accounts, refused
from support.accountsecret import DOCUMENT, Secret

KINDS = ("a link", "a named pipe")
CHECK, COMMIT, REWRITE = ("check",), ("system", "pre-commit"), ("system", "post-rewrite", "rebase")
ENTRY = "# DEC-1 — First\n\n{}- Alpha.\n- Beta.\n"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


class Work(Secret):
    """The user's clone, in which `docs/notes.md` cites the first item of a list, and a staged change of that list moves
    it: `check` and the commit hook have a finding to give."""

    def __init__(self, two: Accounts):
        super().__init__(two, DOCUMENT)
        two.write(two.user, self.clone / "docs/dec/DEC-1.md", ENTRY.format(""))
        two.write(two.user, self.clone / DOCUMENT, "# Notes\n\nAlpha is DEC-1.1.\n")
        self.git("commit", "-q", "--no-verify", "-am", "cites the first item")
        two.write(two.user, self.clone / "docs/dec/DEC-1.md", ENTRY.format("- New.\n"))
        self.git("add", "-A")

    def git(self, *argv: str) -> str:
        return self.two.ok(self.user, self.two.git_program, *argv, cwd=self.clone)

    def stands(self, place: str, kind: str) -> None:
        """`kind` at `place`, whether the user had a file there or not."""
        at = self.clone / place
        self.two.ok(self.user, "sh", "-c", 'mkdir -p "$(dirname "$1")" && rm -f "$1" && ' + (
            'ln -s "$2" "$1"' if kind == "a link" else 'mkfifo "$1"'), "sh", str(at), str(self.file))

    def asked(self, argv: tuple[str, ...]):
        stdin = b"%s %s\n" % (b"1" * 40, b"2" * 40) if argv == REWRITE else b""
        said = self.two.tessr(ROOT, self.clone, *argv, stdin=stdin, seconds=30)
        assert not self.shown(said), f"a line of root's file is shown, {self.shown(said)}: {said}"
        return said


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(("place", "argv"), [("SQUASH_MSG", COMMIT), ("MERGE_MSG", COMMIT), ("MERGE_HEAD", COMMIT),
                                             ("rebase-merge/orig-head", REWRITE)], ids=lambda value: value if isinstance(value, str) else "")
def test_a_file_of_git_s_that_is_no_file_is_refused_to_root(two, place, argv, kind):
    # refs: AC-draft-6aa761-1
    work = Work(two)
    if argv == COMMIT:
        said = work.asked(argv)
        assert said.code == 1 and b"E-CITE-STALE" in said.out, f"the premise: the hook judges a moved citation: {said}"
    work.stands(f".git/{place}", kind)
    said = work.asked(argv)
    refused(said, found=str(work.clone / ".git" / place))
    assert said.code == 2 and work.held() == [], said



def test_the_user_writes_again_a_merge_head_that_names_no_commit(two):
    # refs: AC-draft-6aa761-1
    work = Work(two)
    two.write(two.user, work.clone / ".git/MERGE_HEAD", "broken\n")
    following = refused(work.asked(COMMIT), code="E-GIT", found="broken")
    assert following.startswith(f"have {two.user} run this: write in ") and "MERGE_HEAD" in following, following

@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("place", ["logs/HEAD", "logs/refs/heads/main"])
def test_a_reflog_that_is_no_file_is_said_and_the_commit_goes_on(two, place, kind):
    # refs: AC-draft-6aa761-1
    work = Work(two)
    for name in ("one", "two"):
        work.git("commit", "-q", "--no-verify", "--allow-empty", "-m", name)
    work.git("reset", "-q", "--hard", "HEAD~1")
    without = work.asked(COMMIT)
    assert without.code == 0 and b"is not checked" not in without.out + without.err, f"the premise: a commit that passes: {without}"
    work.stands(f".git/{place}", kind)
    said = work.asked(COMMIT)
    told = f"tessr: notice[rewrite]: what a git reset may have moved is not checked: {work.clone / '.git' / place}: "
    assert said.code == 0 and told in (said.out + said.err).decode(), said
    assert work.held() == []


def test_a_linked_worktree_whose_commondir_is_a_link_is_refused_to_root(two):
    # refs: AC-draft-6aa761-1
    """The link leads to a file that holds what git expects, so git goes on and nothing but `tessr` refuses it."""
    work = Work(two)
    tree = work.clone.with_name("linked")
    work.git("worktree", "add", "-q", "--detach", str(tree))
    two.trusts(tree)
    place, held = work.clone / ".git/worktrees/linked/commondir", work.clones / "held"
    two.ok(two.user, "sh", "-c", 'mv "$1" "$2" && ln -s "$2" "$1"', "sh", str(place), str(held))
    refused(two.tessr(ROOT, tree, *CHECK), found=str(place))


QUOTED = ("packed-refs", "shallow", "info/grafts", "objects/info/alternates")
"""The files whose lines git's own words quote where it cannot read them, all of them for the last two."""
READS = {"status": ("status",), "check": CHECK, "brief": ("brief", "DEC-1"), "commit": COMMIT}


def borrowing(work: Work, folder: Path, leads: str) -> None:
    """`folder`, a folder of objects of the user's, whose `info/alternates` holds the line `leads`."""
    work.two.ok(work.user, "mkdir", "-p", str(folder / "info"))
    work.two.write(work.user, folder / "info/alternates", f"{leads}\n")


def is_refused_each(work: Work, place: Path) -> None:
    for name, argv in READS.items():
        said = work.asked(argv)
        refused(said, found=str(place))
        assert said.code == 2 and work.held() == [], f"{name}: {said}"


def is_answered(work: Work) -> None:
    for name, argv in READS.items():
        said = work.asked(argv)
        assert b"E-ENGINE-UNREACHABLE" not in said.err and b"E-GIT" not in said.err, f"the premise: {name} is answered: {said}"


@pytest.mark.parametrize("place", QUOTED)
def test_no_line_of_root_s_file_is_shown_through_what_git_quotes(two, place):
    # refs: AC-draft-6aa761-1
    work = Work(two)
    is_answered(work)
    work.stands(f".git/{place}", "a link")
    is_refused_each(work, work.clone / ".git" / place)


@pytest.mark.parametrize(("deep", "written"), [(1, "its path"), (1, "a relative path"), (2, "its path"), (4, "its path")])
def test_no_line_is_shown_through_a_folder_that_the_alternates_name(two, deep, written):
    # refs: AC-draft-6aa761-1
    """The clone borrows from a folder, which borrows from the next, and the last one's `info/alternates` is the link. Git goes
    from one to the next five times at most."""
    work = Work(two)
    folders = [work.clones / f"borrowed-{at}" / "objects" for at in range(1, deep + 1)]
    for one, following in zip([work.clone / ".git/objects", *folders], [*folders, None]):
        if following is not None:
            borrowing(work, one, f"../../../{following.relative_to(work.clones)}" if written != "its path" else str(following))
    two.ok(two.user, "mkdir", "-p", str(folders[-1] / "info"))
    is_answered(work)
    link = folders[-1] / "info/alternates"
    two.ok(two.user, "ln", "-s", str(work.file), str(link))
    is_refused_each(work, link)


@pytest.mark.parametrize("place", QUOTED)
def test_no_line_is_shown_through_what_git_quotes_in_a_scope_s_store(two, place):
    # refs: AC-draft-6aa761-1
    """The document `docs/notes.md` cites an Entry of the Scope, so `check` reads its store."""
    lines, clone = [secrets.token_hex(16) for _ in range(3)], two.scoped(two.user)
    file = two.root / "of-root/secret"
    two.write(ROOT, file, "".join(f"{line}\n" for line in lines))
    two.as_root("chmod", "0600", str(file))
    stores = [store for store in two.stores(clone) if "/scopes/" in f"/{store}"]
    assert stores, f"the premise: a Scope's store: {two.stores(clone)}"
    two.trusts(clone, clone.parent / "clone.git", clone.parent / "pub.git", *(clone / ".git/tessera" / store for store in stores))
    served = two.tessr(ROOT, clone, *CHECK)
    assert b"E-ENGINE-UNREACHABLE" not in served.err and b"E-GIT" not in served.err, f"the premise: {served}"
    two.kill_engines()
    link = clone / ".git/tessera" / stores[0] / place
    two.ok(two.user, "sh", "-c", 'mkdir -p "$(dirname "$1")" && rm -f "$1" && ln -s "$2" "$1"', "sh", str(link), str(file))
    said = two.tessr(ROOT, clone, *CHECK, seconds=30)
    assert not [line for line in lines if line.encode() in said.out + said.err], f"a line of root's file is shown: {said}"
    refused(said, found=str(link))


def test_a_clone_of_root_s_that_shares_its_objects_is_served(two):
    # refs: AC-draft-6aa761-1
    """`git clone --shared` writes an `objects/info/alternates` of its own."""
    clone = two.clone(ROOT)
    shared = clone.with_name("shared")
    two.ok(ROOT, two.git_program, "clone", "-q", "--shared", str(clone), str(shared))
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", f"file://{clone.with_name('clone.git')}", cwd=shared)
    assert (shared / ".git/objects/info/alternates").is_file(), "the premise: it borrows"
    for argv in (("system", "fetch"), ("status",), ("check",), ("brief", "DEC-1"), ("mint", "dec", "Next")):
        said = two.tessr(ROOT, shared, *argv)
        assert said.code == 0, f"{argv}: {said}"
