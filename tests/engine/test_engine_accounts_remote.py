"""A remote that git refuses root because another account owns it (ADR-3.2.2, "Nor for a remote"): to trust it is to run its
hooks as root at the next push, so root is told whose it is, and no output gives the command that trusts it."""

from __future__ import annotations

import os

import pytest

from support.accountremote import REFUSAL, TRUSTS, is_refused_the_remote, of_another
from support.accounts import ROOT, Accounts, lines

UNREPEATED = b"(a command that tessr does not repeat)"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


@pytest.mark.parametrize("address", ["path", "file://"])
@pytest.mark.parametrize("holds", ["bare", "a working tree"])
def test_root_is_told_whose_the_remote_is_and_not_how_to_trust_it(two, holds, address):
    # refs: AC-draft-6aa761-1
    clone, theirs, folder, log = of_another(two, holds, address)
    refs = two.tree(folder / "refs")
    said = two.tessr(ROOT, clone, "mint", "dec", "Next")
    is_refused_the_remote(two, said, theirs, folder)
    assert (lines(log), two.tree(folder / "refs")) == ([], refs), "a hook of the user's ran, or a number is granted"
    assert not (clone / "docs/dec/DEC-2.md").exists()
    two.kill_engines()
    two.trusts(theirs, folder)
    said = two.tessr(ROOT, clone, "mint", "dec", "Next")
    assert said.code == 0 and b"DEC-2" in said.out, f"granted once root trusts it: {said}"


def test_a_git_that_checks_the_remote_at_a_fetch_gives_the_same_refusal(two):
    # refs: AC-draft-6aa761-1
    """Ubuntu 22.04's 2.34.1, or the newest git that says at a fetch what that one says."""
    clone, theirs, folder, _ = of_another(two, "bare", "path")
    git = two.released_git("2.34.1", "2.34.1-ubuntu") or two.program("fetching/git", f"""case " $* " in *" fetch "*)
cat >&2 <<'SAID'
{REFUSAL.format(theirs)}
fatal: Could not read from remote repository.
SAID
exit 128;; esac
exec "{two.git_program}" "$@"
""")
    said = two.tessr(ROOT, clone, "system", "fetch", env=two.environment(ROOT, PATH=f"{git.parent}:{two.path}"))
    is_refused_the_remote(two, said, theirs, folder)


@pytest.mark.parametrize("where", ["a folder that is not here", "a folder of root's"])
def test_what_the_git_of_another_machine_says_of_its_owner_is_not_repeated(two, where):
    # refs: AC-draft-6aa761-1
    """That text can name any folder, so a user of the other machine could have root trust one of this one."""
    clone = two.clone(ROOT)
    named = "/srv/not-here/kb.git" if where == "a folder that is not here" else str(clone.with_name("clone.git"))
    ssh = two.program("far/ssh", f"cat >&2 <<'SAID'\n{REFUSAL.format(named)}\nSAID\nexit 128\n")
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", "ssh://far.invalid/kb.git", cwd=clone)
    for argv in (("mint", "dec", "Next"), ("system", "fetch")):
        two.kill_engines()
        said = two.tessr(ROOT, clone, *argv, env=two.environment(ROOT, GIT_SSH_COMMAND=str(ssh)))
        both = said.out + said.err
        assert said.code == 2 and TRUSTS not in both, f"{argv}: git's command is repeated: {said}"
        if argv[0] == "mint":
            assert b"E-ALLOC-REMOTE" in said.err and UNREPEATED in both, said
    assert not (clone / "docs/dec/DEC-2.md").exists()


@pytest.mark.parametrize("argv", [("system", "fetch"), ("mint", "dec", "Next")], ids=["fetch", "mint"])
def test_a_remote_that_the_clone_names_by_a_relative_path_is_refused_as_any_other(two, argv):
    # refs: AC-draft-6aa761-1
    """`git remote add origin ../../kb.git`. A `next:` that has root run `git ls-remote` there would have git print the
    command that trusts that repository."""
    clone, theirs, folder, log = of_another(two, "bare", "path")
    address = os.path.relpath(theirs, clone)
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", address, cwd=clone)
    git = two.program("checking/git", f"""case " $* " in *" --get-url "*) ;; *" fetch "*|*" ls-remote "*)
cat >&2 <<'SAID'
{REFUSAL.format(address)}
fatal: Could not read from remote repository.
SAID
exit 128;; esac
exec "{two.git_program}" "$@"
""")
    said = two.tessr(ROOT, clone, *argv, env=two.environment(ROOT, PATH=f"{git.parent}:{two.path}"))
    text = (said.out + said.err).decode("utf-8", "replace")
    assert "dubious ownership" in text or "E-ENGINE-UNREACHABLE" in text, f"the premise: git refuses its owner: {said}"
    assert lines(log) == [] and "git ls-remote" not in text, f"root is sent to the command whose answer trusts it: {said}"
    assert "E-ENGINE-UNREACHABLE" in text and f"as {two.user}, run it in a clone that {two.user} owns" in text, said


@pytest.mark.parametrize("checks", ["a git that checks a remote at a push", "a git that checks none"])
def test_no_hook_of_a_remote_that_another_account_owns_runs_as_root(two, checks):
    # refs: AC-draft-6aa761-1
    """In root's own clone, with nothing trusted. Git 2.43.0, which is Ubuntu 24.04's, checks the owner of a clone and never
    that of a remote; without a released one, the newest git stands for it, told at a push alone to trust every folder."""
    clone, _, _, log = of_another(two, "bare", "path")
    env = two.environment(ROOT)
    if checks == "a git that checks none":
        every = two.root / "every-folder"
        two.write(ROOT, every, "[safe]\n\tdirectory = *\n")
        git = two.released_git("2.43.0") or two.program("lax/git", f"""case " $* " in *" push "*) export GIT_CONFIG_GLOBAL="{every}";; esac
exec "{two.git_program}" "$@"
""")
        env = two.environment(ROOT, PATH=f"{git.parent}:{two.path}")
    said = two.tessr(ROOT, clone, "mint", "dec", "Next", env=env)
    assert lines(log) == [], f"a program of the user's ran as root: {said}"
    assert said.code == 2 and b"E-ENGINE-UNREACHABLE" in said.err, said
