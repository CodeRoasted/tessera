"""A remote that git refuses root because another account owns it (ADR-3.2.2, "Nor for a remote"): to trust it is to run its
hooks as root at the next push, so root is told whose it is, and no output gives the command that trusts it."""

from __future__ import annotations

import pytest

from support.accounts import ROOT, Accounts, lines, refused

TRUSTS = b"git config --global --add"
UNREPEATED = b"(a command that tessr does not repeat)"
REFUSAL = """fatal: detected dubious ownership in repository at '{0}'
To add an exception for this directory, call:

	git config --global --add safe.directory {0}"""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def of_another(two: Accounts, holds: str, address: str):
    """Root's clone, its remote given to the user with a hook that says that it ran; the remote, and that log."""
    clone = two.clone(ROOT)
    remote, log = clone.with_name("clone.git"), two.open_log("hooks")
    theirs = two.root / f"clones-{two.user}" / "theirs"
    folder = theirs if holds == "bare" else theirs / ".git"
    two.as_root("sh", "-c", 'mkdir -p "$(dirname "$2")" && mv "$1" "$2"', "sh", str(remote), str(folder))
    if holds != "bare":
        two.as_root("git", "--git-dir", str(folder), "config", "core.bare", "false")
    for hook in ("pre-receive", "update", "post-receive", "reference-transaction"):
        two.write(ROOT, folder / "hooks" / hook, f'#!/bin/sh\necho "$(id -u) {hook}" >> "{log}"\n')
        two.as_root("chmod", "0755", str(folder / "hooks" / hook))
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(theirs))
    url = f"file://{theirs}" if address == "file://" else str(theirs)
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", url, cwd=clone)
    return clone, theirs, folder, log


def is_refused_the_remote(two: Accounts, said, theirs, folder) -> None:
    who = f"{two.user}"
    text = " ".join((said.out + said.err).decode("utf-8", "replace").split())
    assert TRUSTS not in said.out + said.err and "safe.directory" not in text, f"root is given the command that trusts it: {said}"
    place = next((str(one) for one in (folder, theirs) if f"error[E-ENGINE-UNREACHABLE]: {one}: " in text), None)
    assert place is not None, f"located at the repository: {said}"
    assert "git refused a remote of this clone, whose repository another account owns" in text, said
    refused(said, found=(place, who), following=f"as {who}, run it in a clone that {who} owns")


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
