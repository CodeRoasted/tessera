"""Root's `tessr` and another account's clone (ADR-3.2.2): `sudo` is refused, root without it is served, and nothing that
the other account writes in a clone, puts in its place or leaves running reaches root.

Each test runs its commands as root and as a user, `support.accounts` says how, and skips where it cannot. It makes the
harm possible first: a program that the user names in a clone, and that would run as root, or a file outside the clone that
root alone may write. So a protection taken away shows as that program's own line, or as that file changed."""

from __future__ import annotations

import pytest

from support.accounts import ROOT, Accounts, lines, refused, refused_at_once

SUDO_NEXT = "run it without sudo"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def telling_git(two, name: str = "telling") -> tuple[str, object]:
    """A `PATH` whose first `git` writes a line for each call that a `tessr` makes, by the name of its parent's command,
    then runs the real one; and the file of these lines."""
    calls = two.open_log(f"calls-{name}")
    program = two.program(f"{name}/git", f'case "$(ps -o command= -p $PPID)" in *tessr*) echo "$(id -u) $*" >> "{calls}";; '
                                         f'esac\nexec "{two.git_program}" "$@"\n')
    return f"{program.parent}:{two.path}", calls


@pytest.mark.parametrize("owner", ["the user's clone", "root's clone"])
def test_sudo_is_refused_in_every_clone(two, owner):
    # refs: AC-draft-6aa761-1
    """`check`, `mint` and a stop, each with the user's number in `SUDO_UID`, then with that number plus 2 to the 32,
    which git reads as the same account."""
    uid = ROOT if owner == "root's clone" else two.user
    clone = two.clone(uid)
    path, calls = telling_git(two)
    before = two.tree(clone / ".git")
    for number in (two.user, two.user + 2**32):
        env = two.environment(ROOT, SUDO_UID=str(number), PATH=path)
        for argv in (("check",), ("mint", "dec", "Second"), ("system", "engine", "stop")):
            refused_at_once(lambda: two.tessr(ROOT, clone, *argv, env=env), following=SUDO_NEXT)
    assert lines(calls) == [], f"a git started by root's tessr under sudo: {lines(calls)}"
    assert two.engines() == [], "an engine of root's, started under sudo"
    assert two.tree(clone / ".git") == before, "a file under the git directory is new or changed"


def test_sudo_git_commit_is_refused_by_the_hook(two):
    # refs: AC-draft-6aa761-1
    """Git itself trusts the user's clone there and starts its hook as root."""
    clone = two.clone(two.user)
    said = two.tessr(two.user, clone, "setup", "hooks")
    assert said.code == 0, said
    two.stop(two.user, clone)
    path, calls = telling_git(two)
    before = two.tree(clone / ".git/tessera")
    env = two.environment(ROOT, SUDO_UID=str(two.user), PATH=path)
    said = two.run(ROOT, two.git_program, "commit", "-q", "--allow-empty", "-m", "nothing", cwd=clone, env=env)
    refused(said, following=SUDO_NEXT)
    assert (lines(calls), two.engines()) == ([], []), "root's tessr went on under sudo"
    assert two.tree(clone / ".git/tessera") == before


def test_a_program_of_the_user_s_clone_does_not_run_as_root_under_sudo(two):
    # refs: AC-draft-6aa761-1
    """The harm that the refusal prevents: with `SUDO_UID`, a git of root's trusts the user's clone and runs the program
    that its configuration names."""
    clone, ran = two.clone(two.user), two.open_log("ran")
    program = two.program("monitor", f'id -u >> "{ran}"\nprintf "token\\0"\n')
    two.ok(two.user, two.git_program, "config", "core.fsmonitor", str(program), cwd=clone)
    env = two.environment(ROOT, SUDO_UID=str(two.user))
    for argv in (("check",), ("find", "dec", "first")):
        two.tessr(ROOT, clone, *argv, env=env)
    assert lines(ran) == [], f"the user's program ran as {sorted(set(lines(ran)))}"
    assert two.engines() == [], "an engine of root's runs in the user's clone"
