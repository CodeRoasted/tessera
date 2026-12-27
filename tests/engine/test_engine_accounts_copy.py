"""The last answer to a file that the system denies the user: a copy of the whole clone (ADR-3.2.2, "Another account").
Each step is run as `next` prints it, then the user works on in the copy: from a linked worktree, in a repository with no
remote, whose old clone is then marked, and in a submodule. What only the clone held must be there, and no number may be
granted twice."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest

from support.accounts import SET_ASIDE, Accounts, refused, refused_at_once
from support.accountwork import (DENIED, Work, answered, copied, denied, local_work, told_to_copy, work)

GITS = ["the newest git", "git 2.34.1"]
DEFAULT = ("check", "--tree", "default")


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def uses(two, git: str) -> None:
    """Every git of the test, of `tessr` and of the user's shell is this one."""
    if git == "the newest git":
        return
    program = two.released_git(git.split()[-1])
    if program is None:
        pytest.skip(f"no {git} here: TESSERA_TESTS_RELEASED_GITS names no folder that holds it")
    two.git_program, two.path = str(program), f"{program.parent}:{two.path}"


def commit(two, tree: Path) -> None:
    """A commit through the hook; its id is the tip of the tree's own branch."""
    before = two.ok(two.user, two.git_program, "rev-parse", "HEAD", cwd=tree)
    two.ok(two.user, two.git_program, "commit", "-q", "--allow-empty", "-m", "after the copy", cwd=tree)
    assert two.ok(two.user, two.git_program, "rev-parse", "HEAD~1", cwd=tree) == before


def state(two, tree: Path) -> dict[str, str]:
    """What a working tree holds of its own: its branch or commit, what is staged, and what is not."""
    return {" ".join(asked): two.ok(two.user, two.git_program, *asked, cwd=tree) for asked in
            (("rev-parse", "HEAD"), ("status", "--short", "--branch"), ("diff", "--cached"))}


def every_ref(made: Work) -> str:
    return made.git("for-each-ref", "--format=%(refname) %(objectname)")


# -- from a linked worktree ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("git", GITS)
@pytest.mark.parametrize("asked_in", ["the worktree inside the clone", "the worktree outside it"])
def test_each_linked_worktree_goes_on_in_the_copy(two, asked_in, git):
    # refs: AC-draft-6aa761-1
    """The clone has a third linked worktree, whose folder was deleted. An object of the default branch is denied."""
    uses(two, git)
    made = work(two)
    made.trees()
    inside, outside = made.linked
    path = denied(made, "an object")
    tree = inside if asked_in == "the worktree inside the clone" else outside
    told = told_to_copy(made, two.tessr(two.user, tree, *DEFAULT), path, tree)
    two.kill_engines()
    held = [state(two, one) for one in (made.clone, inside, outside)]
    refs = every_ref(made)
    copied(made, told, code=1)
    there = [told.whole, told.whole / inside.relative_to(made.clone), outside]
    assert told.there == there[1 if tree == inside else 2]
    assert [made.common(one) for one in there] == [told.whole / ".git"] * 3, "each worktree is one of the copy"
    assert [state(two, one) for one in there] == held, "what each worktree holds of its own"
    for one in there[1:]:
        said = answered(two, one, *DEFAULT)
        assert said.code == 1 and b"DEC-999" in said.err, f"the user's own answer in {one}: {said}"
        commit(two, one)
    for one, number in zip(there[1:], (b"RUL-2", b"RUL-3")):
        said = two.tessr(two.user, one, "mint", "rul", "In the copy")
        assert said.code == 0 and number in said.out, f"the number after the last one granted: {said}"
    assert every_ref(made) == refs, "a ref of the old clone moved"
    assert (made.common(inside), state(two, inside)) == (made.git_dir, held[1]), "the old clone's own worktree"


# -- what only the clone holds -------------------------------------------------------------------------------------------

def with_a_submodule(made: Work) -> Path:
    """A submodule whose one commit of the user's was never pushed."""
    two, source = made.two, made.clone.parent / "part"
    two.ok(two.user, two.git_program, "init", "-q", str(source), cwd=source.parent)
    two.write(two.user, source / "part.md", "A part.\n")
    for argv in (("add", "-A"), ("commit", "-q", "-m", "part")):
        two.ok(two.user, two.git_program, *argv, cwd=source)
    made.git("submodule", "--quiet", "add", f"file://{source}", "part")
    made.git("commit", "-q", "--no-verify", "-m", "a submodule")
    two.write(two.user, made.clone / "part/part.md", "The user's.\n")
    two.ok(two.user, two.git_program, "commit", "-q", "-a", "-m", "never pushed", cwd=made.clone / "part")
    return made.clone / "part"


def test_the_copy_holds_a_detached_head_a_submodule_s_commit_and_tessera_s_own_state(two):
    # refs: AC-draft-6aa761-1
    """A commit that a detached `HEAD` alone names, one of a submodule, the closed MCP door and the High-water marks. The
    clone is then left alone, so what the copy cannot give is lost."""
    made = work(two)
    part = with_a_submodule(made)
    made.git("checkout", "-q", "--detach")
    made.git("commit", "-q", "--allow-empty", "--no-verify", "-m", "named by HEAD alone")
    assert two.tessr(two.user, made.clone, "system", "mcp", "close").code == 0
    path = denied(made, "a pack")
    marks = two.ok(two.user, "cat", str(made.git_dir / "tessera/high-water.json"))
    held = state(two, part)
    told = told_to_copy(made, two.tessr(two.user, made.clone, *DEFAULT), path)
    two.kill_engines()
    head = made.git("rev-parse", "HEAD")
    copied(made, told, code=1)
    assert two.ok(two.user, two.git_program, "rev-parse", "HEAD", cwd=told.whole) == head
    assert two.run(two.user, two.git_program, "symbolic-ref", "-q", "HEAD", cwd=told.whole).code == 1, "HEAD is detached"
    assert state(two, told.whole / "part") == held
    assert made.common(told.whole / "part") == told.whole / ".git/modules/part"
    runtime = told.whole / ".git/tessera"
    assert two.ok(two.user, "cat", str(runtime / "high-water.json")) == marks
    assert json.loads(two.ok(two.user, "cat", str(runtime / "doors.json")))["mcp"] == "closed"


def test_a_submodule_s_user_is_sent_to_a_copy_of_the_outermost_repository(two):
    # refs: AC-draft-6aa761-1
    """The submodule is itself a clone that `tessr` serves; its git directory lies in that of the repository around it."""
    inner = two.clone(two.user, "inner")
    outer = inner.parent / "it's outer"
    git = two.git_program
    two.ok(two.user, git, "init", "-q", str(outer), cwd=inner.parent)
    two.ok(two.user, git, "submodule", "--quiet", "add", f"file://{inner.parent / 'inner.git'}", "part", cwd=outer)
    two.ok(two.user, git, "commit", "-q", "-m", "a submodule", cwd=outer)
    part = outer / "part"
    assert two.tessr(two.user, part, "check").code == 0
    two.kill_engines()
    refs = outer / ".git/modules/part/refs/tessera"
    two.as_root("sh", "-c", 'chown 0:0 "$1" && chmod go-rwx "$1"', "sh", str(refs))
    made = Work(two, outer, outer, outer, "")
    told = told_to_copy(made, two.tessr(two.user, part, "check"), refs, part)
    copied(made, told, code=1)
    assert told.there == told.whole / "part"
    assert answered(two, told.there, "check").code == 0
    said = two.tessr(two.user, told.there, "mint", "dec", "In the copy")
    assert said.code == 0 and b"DEC-2" in said.out, said


# -- in a repository with no remote --------------------------------------------------------------------------------------

def left_for(made: Work, said, copy: Path) -> str:
    """The command is refused for the mark, which names `copy`. The two steps by which the user abandons the copy."""
    following = refused(said, found=str(copy), code="E-ALLOC-ABSENT")
    mark, clone = shlex.quote(str(made.git_dir / "tessera/left")), shlex.quote(str(made.clone))
    wanted = (f"if {shlex.quote(str(copy))} took the place of this clone: run it there; if that copy was abandoned: delete {mark}, "
              f"then take the worktrees back, then run the command again: git -C {clone} worktree repair")
    assert shlex.split(following) == shlex.split(wanted), following
    return f"rm {mark} && git -C {clone} worktree repair"


@pytest.mark.parametrize("git", GITS)
@pytest.mark.parametrize("what", ["an object", "a Registry's folder"])
def test_with_no_remote_the_copy_takes_the_numbers_until_it_is_abandoned(two, what, git):
    # refs: AC-draft-6aa761-1
    """Two clones hold the same Ledgers, so one alone may grant the next number: the copy, then, once the user has done
    what `next` says to abandon it, the old clone, in each of its linked worktrees."""
    uses(two, git)
    made = local_work(two)
    made.trees()
    inside, outside = made.linked
    path = denied(made, what)
    before = made.ledgers(made.git_dir)
    told = told_to_copy(made, two.tessr(two.user, made.clone, *DENIED[what]), path)
    assert made.ledgers(made.git_dir) == before, "a Ledger moved for a command that failed"
    two.kill_engines()
    copied(made, told, code=int(what == "an object"))
    mark = made.git_dir / "tessera/left"
    assert two.ok(two.user, "cat", str(mark)) == str(told.whole)
    assert not (told.whole / ".git/tessera/left").exists(), "the copy is marked too"
    assert made.common(outside) == told.whole / ".git"
    for tree in (made.clone, inside):
        for argv in (("mint", "dec", "Refused"), ("mint", "rul", "Refused")):
            files = two.tree(tree / "docs")
            left_for(made, two.tessr(two.user, tree, *argv), told.whole)
            assert (made.ledgers(made.git_dir), two.tree(tree / "docs")) == (before, files), "a number or a file in the old clone"
        # a check reads the document that `main` has since changed, which is the object denied
        assert two.tessr(two.user, tree, "status" if what == "an object" else "check").code == 0, "a read is served in the old clone"
    if what == "an object":
        following = refused(two.tessr(two.user, made.clone, *DEFAULT), code="E-GIT")
        assert "cp -RP" not in following, f"a marked clone is offered no second copy: {following}"
    said = two.tessr(two.user, told.whole, "mint", "dec", "In the copy")
    assert said.code == 0 and b"DEC-3" in said.out, f"the number after the last one granted: {said}"
    abandon = left_for(made, two.tessr(two.user, inside, "mint", "dec", "Refused"), told.whole)
    two.kill_engines()
    two.ok(two.user, "sh", "-c", abandon, cwd=made.clone)
    assert made.common(outside) == made.git_dir, "the worktree outside the clone is taken back"
    for tree, number in ((inside, b"DEC-3"), (outside, b"DEC-4")):
        said = two.tessr(two.user, tree, "mint", "dec", "Once it is abandoned")
        assert said.code == 0 and number in said.out, f"granted by the old clone in {tree}: {said}"
    assert made.ledgers(made.git_dir) != before


def test_an_empty_mark_refuses_each_command_that_would_write_a_ledger(two):
    # refs: AC-draft-6aa761-1
    """A full disk leaves such a mark. A Provisional id, which no Ledger grants, is still given."""
    made = local_work(two)
    made.trees()
    entry = next((made.clone / "docs/dec").glob("DEC-1*")).relative_to(made.clone)
    two.write(two.user, made.clone / "docs/dec/adopted.md", "# Adopted\n\nText.\n")
    two.ok(two.user, "sh", "-c", ': > "$1"', "sh", str(made.git_dir / "tessera/left"))
    before = made.ledgers(made.git_dir), two.tree(made.clone / "docs")
    for tree in (made.clone, *made.linked):
        for argv in (("mint", "dec", "Refused"), ("retire", "DEC-1"), ("adopt", "docs/dec/adopted.md")):
            if argv[0] == "adopt" and tree != made.clone:
                continue
            following = refused(two.tessr(two.user, tree, *argv), code="E-ALLOC-ABSENT")
            assert following.startswith("if a copy took the place of this clone: run it there; ") and following.endswith(
                " worktree repair"), f"`next` says how to go on here: {following}"
    assert (made.ledgers(made.git_dir), two.tree(made.clone / "docs")) == before
    assert (made.clone / entry).exists()
    assert two.tessr(two.user, made.clone, "check", "docs/notes.md").code in (0, 1)
    said = two.tessr(two.user, made.clone, "mint", "dec", "Provisional", "--provisional")
    assert said.code == 0 and made.ledgers(made.git_dir) == before[0], said


def test_where_root_owns_tessera_the_way_out_of_it_comes_before_the_copy(two):
    # refs: AC-draft-6aa761-1
    """In a folder that the user may not write, the second step could not write the mark, and the two clones would grant
    the same number."""
    made = local_work(two)
    path, runtime = denied(made, "a Registry's folder"), made.git_dir / "tessera"
    two.as_root("chown", "0:0", str(runtime))
    before = made.ledgers(made.git_dir)
    ask = lambda: two.tessr(two.user, made.clone, "mint", "rul", "Denied", seconds=30)
    first = SET_ASIDE.fullmatch(refused_at_once(two, ask, found="root"))
    assert first is not None, "the line of .git/tessera/ comes first"
    two.ok(two.user, "sh", "-c", first[2], cwd=made.clone)
    told = told_to_copy(made, ask(), path)
    two.kill_engines()
    copied(made, told, code=0)
    left_for(made, ask(), told.whole)
    assert made.ledgers(made.git_dir) == before
    said = two.tessr(two.user, told.whole, "mint", "rul", "In the copy")
    assert said.code == 0 and b"RUL-2" in said.out, said


def test_a_copy_that_lacks_a_ledger_s_object_grants_no_number(two):
    # refs: AC-draft-6aa761-1
    """With no remote, nothing else holds the Ledger, and a new one would grant its numbers again."""
    made = local_work(two)
    ledger = next(line.split() for line in made.ledgers(made.git_dir).splitlines() if line.split()[0].endswith("/dec"))
    path = made.git_dir / "objects" / ledger[1][:2] / ledger[1][2:]
    two.as_root("sh", "-c", 'test -f "$1" && chown 0:0 "$1" && chmod 0600 "$1"', "sh", str(path))
    told = told_to_copy(made, two.tessr(two.user, made.clone, "mint", "dec", "Denied"), path)
    two.kill_engines()
    copied(made, told, code=1)
    refs = made.ledgers(told.whole / ".git")
    refused(two.tessr(two.user, told.whole, "mint", "dec", "In the copy"), code="E-GIT")
    assert made.ledgers(told.whole / ".git") == refs, "a Ledger of the copy moved"


@pytest.mark.parametrize("argv", [("check",), ("mint", "dec", "Lost")], ids=["check", "mint"])
def test_no_copy_is_offered_of_a_clone_whose_ledgers_are_nowhere_else(two, argv):
    # refs: AC-draft-6aa761-1
    """Its copy would hold no Ledger, and grant each number again."""
    made = local_work(two)
    path = made.git_dir / "refs/tessera"
    before = made.ledgers(made.git_dir)
    two.as_root("sh", "-c", 'chown 0:0 "$1" && chmod 0700 "$1"', "sh", str(path))
    refused(two.tessr(two.user, made.clone, *argv), found=(str(path), "root"), code="E-GIT", following=(
        f'commit nothing here, nor in a copy: "{path}" holds what only this clone has, and only root can read it. Once your '
        "account can read it, run the command again"))
    assert made.ledgers(made.git_dir) == before
    two.as_root("chown", f"{two.user}:{two.user}", str(path))
    said = two.tessr(two.user, made.clone, *argv)
    assert said.code == 0, f"answered once the user can read it: {said}"
