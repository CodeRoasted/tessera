"""Git's own files in a clone of the user's that root trusts (ADR-3.2.2, "Another account"): root's hooks read `SQUASH_MSG`,
the reflogs and the files beside them, so a link that the user put there leads to a file of root's, and a named pipe holds
the command for ever."""

from __future__ import annotations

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


def test_no_line_of_root_s_file_but_the_one_git_quotes_is_shown_through_packed_refs(two):
    # refs: AC-draft-6aa761-1
    """Root's git follows that link itself and quotes the first line it cannot read, which ADR-3.2.2 states as a limit."""
    work = Work(two)
    work.stands(".git/packed-refs", "a link")
    for argv in (CHECK, COMMIT):
        said = two.tessr(ROOT, work.clone, *argv, seconds=30)
        assert said.code == 2 and set(work.shown(said)) <= {work.told[0]}, said
    assert work.held() == []
