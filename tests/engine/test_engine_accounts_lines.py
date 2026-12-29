"""No line that `tessr` gives root to be typed has him contact a remote that root's `tessr` is refused: the refusal's words stand in
its place (ADR-3.2.2, "Root is refused at a remote on this machine"). Any other account is given the line."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.accountremote import FOLLOWING, in_place, is_refused_the_remote, told
from support.accounts import ROOT, Accounts

BY_HTTPS = "https://far.invalid/kb"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def git(two, uid: int, clone: Path, *argv: str) -> str:
    return two.ok(uid, two.git_program, *argv, cwd=clone).strip()


def lacking(two, uid: int) -> tuple[Path, str]:
    """A clone of `uid`'s that lacks the text of its configuration, and that text's id."""
    clone = two.clone(uid)
    name = ".tessera/registries.toml"
    two.write(uid, clone / name, "# Landed again\n" + (clone / name).read_text("utf-8"))
    git(two, uid, clone, "commit", "-q", "-m", "again", name)
    git(two, uid, clone, "push", "-q", "origin", "main")
    oid = git(two, uid, clone, "rev-parse", f"HEAD:{name}")
    two.as_root("rm", str(clone / ".git/objects" / oid[:2] / oid[2:]))
    return clone, oid


def following(said) -> str:
    """What the first `next:` of an answer in JSON says."""
    return json.loads(said.out)["error"]["next"]


REMOTES = {"unnamed": None, "named": None, "by https": BY_HTTPS, "by a helper": "ext::sh -c true"}
"""The address of `origin`, None where it is the clone's own remote, a folder of this machine."""


def words_at(clone: Path, remote: str) -> str | None:
    """What root is given in place of a line that contacts `origin`, None where he is served there."""
    return {"unnamed": in_place("origin", clone.with_name("clone.git")), "by a helper": in_place("origin", "ext")}.get(remote)


@pytest.mark.parametrize("argv", [("status",), ("check",)], ids=" ".join)
@pytest.mark.parametrize("remote", REMOTES)
def test_root_is_given_the_fetch_of_an_object_from_a_remote_that_he_is_served_at_alone(two, remote, argv):
    # refs: AC-draft-6aa761-1
    clone, oid = lacking(two, ROOT)
    address, words = REMOTES[remote], words_at(clone, remote)
    if remote != "named":
        two.trusts_no_longer(clone.with_name("clone.git"))
    if address is not None:
        git(two, ROOT, clone, "config", "remote.origin.url", address)
    said, shown = two.tessr(ROOT, clone, *argv, "--json"), told(two.tessr(ROOT, clone, *argv))
    if words is None:
        assert " fetch " in following(said) and f"origin {oid}" in following(said), said
        assert f"origin {oid}" in shown, shown
    else:
        assert following(said) == words, said
        assert words in shown and " fetch " not in shown, shown


@pytest.mark.parametrize("remote", REMOTES)
def test_root_is_given_a_command_of_git_in_a_partial_clone_whose_promisor_he_is_served_at_alone(two, remote):
    # refs: AC-draft-6aa761-1
    """Any git that needs an object fetches it from the promisor by itself."""
    clone = two.clone(ROOT)
    words = words_at(clone, remote)
    git(two, ROOT, clone, "checkout", "-q", "-b", "behind", "HEAD~1")
    assert following(two.tessr(ROOT, clone, "resolve", "DEC-1", "--json")) == "git merge origin/main"
    promised_by(two, clone, remote)
    line = following(two.tessr(ROOT, clone, "resolve", "DEC-1", "--json"))
    assert line == (words or "git merge origin/main"), line


def promised_by(two, clone: Path, remote: str) -> None:
    """`clone`, root's, made a partial one of its `origin`, whose address is that of `remote`."""
    git(two, ROOT, clone, "config", "remote.origin.promisor", "true")
    if remote != "named":
        two.trusts_no_longer(clone.with_name("clone.git"))
    if (address := REMOTES[remote]) is not None:
        git(two, ROOT, clone, "config", "remote.origin.url", address)


@pytest.mark.parametrize("line", ["the fetch of an object", "a merge that can need one", "the history of a shallow clone", "after a fetch by https that failed"])
def test_the_words_in_a_line_s_place_name_the_remote_that_is_refused_and_its_path(two, line):
    # refs: AC-draft-6aa761-1
    """The `found` beside them can tell of another remote, as of an `origin` that does not answer. The path is the one that the
    refusal of that remote itself gives in `found`."""
    if line == "the fetch of an object":
        clone, asked = lacking(two, ROOT)[0], ("status",)
    else:
        clone, asked = two.clone(ROOT), {"a": ("resolve", "DEC-1"), "the": ("check",), "after": ("system", "fetch")}[line.split()[0]]
    remote, name = clone.with_name("clone.git"), "origin"
    if not line.startswith("a merge"):
        two.trusts_no_longer(remote)
    if line.startswith("a merge"):
        git(two, ROOT, clone, "checkout", "-q", "-b", "behind", "HEAD~1")
        promised_by(two, clone, "unnamed")
    elif line.startswith("the history"):
        two.write(ROOT, clone / ".git/shallow", git(two, ROOT, clone, "rev-parse", "HEAD") + "\n")
    elif line.startswith("after"):
        name = "prom"
        for key, value in {"core.repositoryFormatVersion": "1", "extensions.partialClone": name, f"remote.{name}.url": str(remote),
                           f"remote.{name}.promisor": "true", "remote.origin.url": BY_HTTPS}.items():
            git(two, ROOT, clone, "config", key, value)
    said = two.tessr(ROOT, clone, *asked)
    assert in_place(name, remote) in told(said), said
    if name == "origin":
        git(two, ROOT, clone, "hash-object", "-w", ".tessera/registries.toml")  # the object that the first case lacks
        is_refused_the_remote(two, two.tessr(ROOT, clone, "system", "fetch"), remote)
    else:
        assert "far.invalid" in told(said) and "error[E-ALLOC-REMOTE]" in told(said), f"the premise: `found` tells of origin: {said}"


def test_another_account_is_given_the_fetch_from_a_remote_on_this_machine(two):
    # refs: AC-draft-6aa761-1
    clone, oid = lacking(two, two.user)
    line = following(two.tessr(two.user, clone, "status", "--json"))
    assert " fetch " in line and f"origin {oid}" in line, line


def test_the_line_that_the_clone_s_owner_is_to_run_stays(two):
    # refs: AC-draft-6aa761-1
    """Root names the user's clone, and not its remote."""
    clone, oid = lacking(two, two.user)
    two.trusts(clone)
    line = following(two.tessr(ROOT, clone, "status", "--json"))
    assert line.startswith("have ") and " run this: " in line and f"origin {oid}" in line, line


@pytest.mark.parametrize("uid", ["root", "root, the remote named", "user"])
def test_a_shallow_clone_s_history_is_fetched_by_root_from_a_remote_that_he_is_served_at_alone(two, uid):
    # refs: AC-draft-6aa761-1
    """The line names no remote: git takes the branch's."""
    account = two.user if uid == "user" else ROOT
    clone = two.clone(account)
    two.write(account, clone / ".git/shallow", git(two, account, clone, "rev-parse", "HEAD") + "\n")
    if uid == "root":
        two.trusts_no_longer(clone.with_name("clone.git"))
    shown = told(two.tessr(account, clone, "check"))
    assert ("git fetch --unshallow" in shown, FOLLOWING in shown) == ((False, True) if uid == "root" else (True, False)), shown


def test_no_whole_history_is_fetched_where_git_does_not_list_the_promisors(two):
    # refs: AC-draft-6aa761-1
    """The clone can be a partial one, which has no whole history to take."""
    clone = two.clone(two.user)
    git(two, two.user, clone, "repack", "-a", "-d", "-q")
    pack = next(Path(one) for one in two.as_root("sh", "-c", 'ls "$1"/*.pack', "sh", str(clone / ".git/objects/pack")).split())
    two.as_root("sh", "-c", 'chmod u+w "$1" && printf "%0200d" 0 | dd of="$1" bs=1 seek=12 conv=notrunc 2>/dev/null', "sh", str(pack))
    mute = two.program("mute/git", f"""case "$*" in *config*promisor*) echo "fatal: no list today" >&2; exit 128;; esac
exec "{two.git_program}" "$@"
""")
    whole = following(two.tessr(two.user, clone, "status", "--json"))
    assert "+refs/*:refs/all/*" in whole, f"the premise: {whole}"
    two.kill_engines()
    env = two.environment(two.user, PATH=f"{mute.parent}:{two.path}")
    line = following(two.tessr(two.user, clone, "status", "--json", env=env))
    assert line.startswith("follow ") and "fetch" not in line, line
