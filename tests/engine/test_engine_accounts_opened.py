"""The repository that git opens is the one that root's `tessr` judges (ADR-3.2.2, "Nor for a remote"): where the two differ, a
program of another account runs with root's rights. Each case has a twin that the hostile value alone tells apart."""

from __future__ import annotations

import pytest

from support.accountremote import is_refused_the_remote
from support.accounts import ROOT, UNREACHABLE, Accounts, lines

HOOK = "#!/bin/sh\nid -u >> {}\n"


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def hers(two) -> str:
    return f"{two.user}:{two.user}"


def grants_nothing(two, clone, log, held: str) -> None:
    """Root's mint is refused at `held`, before a program of the user's runs."""
    said = two.tessr(ROOT, clone, "mint", "dec", "Next")
    assert lines(log) == [], f"her program ran, as the account {lines(log)}: {said}"
    assert said.code != 0 and UNREACHABLE.encode() in said.err and held.encode() in said.err, said


@pytest.mark.parametrize("skips", [
    "a folder with nothing in it",
    pytest.param("a folder with a file HEAD", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "the judge stops at a folder that holds a HEAD, and git, which wants objects and refs too, opens <path>.git"))),
    pytest.param("a folder whose .git is not whole", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "the judge stops at a .git that holds a HEAD, and git, which wants objects and refs too, opens <path>.git")))])
def test_the_repository_that_git_opens_after_a_folder_that_it_passes_over_is_the_one_judged(two, skips):
    # refs: AC-draft-6aa761-1
    """At a fetch, for which 2.56.1 asks no owner: there no refusal of git's own hides the judge's."""
    clone = two.clone(ROOT)
    path = clone.with_name("shared")
    theirs = path.with_name("shared.git")
    two.as_root("mv", str(clone.with_name("clone.git")), str(theirs))
    two.as_root("chown", "-R", hers(two), str(theirs))
    inside = path / ".git" if ".git" in skips else path
    two.as_root("mkdir", "-p", str(inside))
    if "nothing" not in skips:
        two.as_root("sh", "-c", 'echo "ref: refs/heads/main" > "$1/HEAD"', "sh", str(inside))
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", str(path), cwd=clone)
    assert two.run(ROOT, two.git_program, "ls-remote", "origin", cwd=clone).code == 0, "the premise: git opens hers"
    said = two.tessr(ROOT, clone, "system", "fetch")
    is_refused_the_remote(two, said, theirs, theirs)


@pytest.mark.parametrize("names", [
    "config",
    pytest.param("config.worktree", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "the judge reads the owner of `config` alone, and git reads `config.worktree` beside it")))])
def test_no_settings_of_the_user_s_choose_a_hook_of_a_remote_of_root_s(two, names):
    # refs: AC-draft-6aa761-1
    clone, log = two.clone(ROOT), two.open_log("hooks")
    remote, hooks = clone.with_name("clone.git"), two.root / f"clones-{two.user}/hooks"
    two.write(two.user, hooks / "pre-receive", HOOK.format(log))
    two.as_root("chmod", "755", str(hooks / "pre-receive"))
    for key, value in (("core.repositoryFormatVersion", "1"), ("extensions.worktreeConfig", "true")):
        two.ok(ROOT, two.git_program, "config", key, value, cwd=remote)
    two.as_root("sh", "-c", 'printf "[core]\\n\\thooksPath = %s\\n" "$1" >> "$2"; chown "$3" "$2"', "sh", str(hooks),
                str(remote / names), hers(two))
    grants_nothing(two, clone, log, str(remote / names))


@pytest.mark.parametrize("by", [
    "a link hooks",
    pytest.param("core.hooksPath", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "the judge reads the owners in the folder `hooks`, and not in the one that `core.hooksPath` has git run")))])
def test_no_hook_of_the_user_s_runs_for_a_remote_of_root_s_that_has_its_hooks_elsewhere(two, by):
    # refs: AC-draft-6aa761-1
    clone, log = two.clone(ROOT), two.open_log("hooks")
    remote, hooks = clone.with_name("clone.git"), two.root / f"clones-{two.user}/hooks"
    two.write(two.user, hooks / "pre-receive", HOOK.format(log))
    two.as_root("chmod", "755", str(hooks / "pre-receive"))
    if by == "core.hooksPath":
        two.ok(ROOT, two.git_program, "config", by, str(hooks), cwd=remote)
    else:
        two.as_root("sh", "-c", 'mv "$1/hooks" "$1/hooks.was"; ln -s "$2" "$1/hooks"', "sh", str(remote), str(hooks))
    grants_nothing(two, clone, log, str(hooks.parent))


LACKING = r"""set -e
git=$1 mirror=$2 theirs=$3 program=$4 owner=$5
blob=$("$git" -C "$mirror" rev-parse main:docs/new.md)
cp -a "$mirror" "$theirs"
for at in "$mirror $theirs" "$theirs $theirs.none"; do
  set -- $at; mkdir "$1.packs"
  for pack in "$1"/objects/pack/*.pack; do [ -e "$pack" ] || continue; mv "$pack" "${pack%.pack}.idx" "$1.packs"; done
  for pack in "$1.packs"/*.pack; do [ -e "$pack" ] || continue; "$git" -C "$1" unpack-objects -q < "$pack"; done
  mv "$1/objects/$(echo $blob | cut -c1-2)/$(echo $blob | cut -c3-)" "$1.packs/"
  "$git" -C "$1" config core.repositoryFormatVersion 1
  "$git" -C "$1" config extensions.partialClone far
  "$git" -C "$1" config remote.far.promisor true
  "$git" -C "$1" config remote.far.url "$2"
done
"$git" -C "$theirs" config remote.far.uploadpack "$program"
chown -R "$owner" "$theirs"
"""
"""`mirror` and `theirs`, two partial repositories that both lack one text: git asks `theirs` for it on behalf of `mirror`,
and there runs `program` to ask for it in turn."""


@pytest.mark.parametrize("remote_is", [
    "the user's",
    pytest.param("root's partial mirror of the user's", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "the judge reads what the remote borrows from, and not the promisor from which git fetches what the remote lacks")))])
def test_a_fetch_from_a_partial_remote_of_root_s_runs_no_program_of_the_user_s(two, remote_is):
    # refs: AC-draft-6aa761-1
    """With 2.43.0 as released, or the newest git told to fetch what a remote lacks, as each did before 2.45.1."""
    first = two.clone(ROOT)
    mirror, clone, log = first.with_name("clone.git"), first.with_name("second"), two.open_log("programs")
    theirs = two.root / f"clones-{two.user}/theirs.git"
    two.write(two.user, theirs.with_name("asked"), HOOK.format(log) + "exit 1\n")
    two.as_root("chmod", "755", str(theirs.with_name("asked")))
    two.ok(ROOT, two.git_program, "clone", "-q", str(mirror), str(clone))
    two.write(ROOT, first / "docs/new.md", "# New\n")
    for argv in (("add", "docs/new.md"), ("commit", "-q", "-m", "new"), ("push", "-q", "origin", "main")):
        two.ok(ROOT, two.git_program, *argv, cwd=first)
    two.as_root("sh", "-c", LACKING, "sh", two.git_program, str(mirror), str(theirs), str(theirs.with_name("asked")), hers(two))
    if remote_is == "the user's":
        two.ok(ROOT, two.git_program, "remote", "set-url", "origin", str(theirs), cwd=clone)
    git = two.released_git("2.43.0") or two.program("asking/git", f'GIT_NO_LAZY_FETCH=0 exec "{two.git_program}" "$@"\n')
    said = two.tessr(ROOT, clone, "system", "fetch", env=two.environment(ROOT, PATH=f"{git.parent}:{two.path}"))
    assert lines(log) == [], f"her program ran, as the account {lines(log)}: {said}"
    is_refused_the_remote(two, said, theirs, theirs)


@pytest.mark.parametrize("folder", [
    "root's",
    pytest.param("one where each account can write, as /tmp", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="the judge takes the folder of a bundle for a git directory, and looks for its config"))])
def test_a_bundle_of_root_s_is_read_where_nobody_can_take_its_name(two, folder):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    place = two.root / "bundles"
    two.as_root("mkdir", "-m", "755" if folder == "root's" else "1777", str(place))
    remote = clone.with_name("clone.git")
    two.ok(ROOT, two.git_program, "bundle", "create", "-q", str(place / "all.bundle"), "--all", cwd=remote)
    two.ok(ROOT, two.git_program, "remote", "set-url", "origin", str(place / "all.bundle"), cwd=clone)
    assert two.run(ROOT, two.git_program, "fetch", "-q", "origin", cwd=clone).code == 0, "the premise: git reads it"
    said = two.tessr(ROOT, clone, "system", "fetch")
    assert UNREACHABLE.encode() not in said.err, said
