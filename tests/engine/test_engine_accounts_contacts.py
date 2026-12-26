"""The other ways by which a git of root's contacts a repository by itself, or runs a program that another account chose (ADR-3.2.2,
"Nor for a remote"): a group of remotes, a submodule, the upkeep after a fetch, a bundle. Each is tried under three gits, and each
has a control: root's own git, with no `tessr`, does it."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.accountremote import GITS, Gits, addressed, by_https, each_that_leaves, is_refused_the_remote, moved, told
from support.accounts import ROOT, Accounts, lines

CONTACTING = {"mint": ("mint", "dec", "Next"), "fetch": ("system", "fetch"), "check": ("check",)}


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def configured(two: Accounts, clone: Path, **settings: str) -> None:
    """Each setting of the clone's, its name written with `__` for a dot."""
    for key, value in settings.items():
        two.ok(ROOT, two.git_program, "config", key.replace("__", "."), value, cwd=clone)


def of_hers(two: Accounts, clone: Path) -> tuple[Path, Path]:
    """A copy of the clone's remote that is the user's; and the log of who opened it by the remote `hers`."""
    hers, copy = two.root / f"clones-{two.user}/hers.git", clone.with_name("copy.git")
    two.as_root("cp", "-R", str(clone.with_name("clone.git")), str(copy))
    moved(two, copy, hers, two.user)
    opened = two.open_log("opened")
    opens = two.program("opens/pack", f'id -u >> "{opened}"\nexec git-upload-pack "$@"\n')
    configured(two, clone, remote__hers__url=f"file://{hers}", remote__hers__uploadpack=str(opens),
               remote__hers__fetch="+refs/heads/*:refs/remotes/hers/*")
    return hers, opened


GROUPS = {"origin": {"remotes.origin": "hers"}, "a group in a group": {"remotes.origin": "team", "remotes.team": "hers"},
          "beside root's own": {"remotes.origin": "own hers"}, "written in capitals": {"remotes.ORIGIN": "hers"}}


@pytest.mark.parametrize("group", GROUPS)
def test_a_group_of_remotes_that_holds_hers_is_refused(two, group):
    # refs: AC-draft-6aa761-1
    """`git fetch origin` contacts each member, though git gives the address of `origin` alone when it is asked."""
    clone, gits = two.clone(ROOT), Gits(two)
    hers, opened = of_hers(two, clone)
    configured(two, clone, remote__own__url=f"file://{clone.with_name('clone.git')}", **GROUPS[group])
    for name in GITS:
        for verb in ("fetch", "check"):
            two.kill_engines()
            said = two.tessr(ROOT, clone, *CONTACTING[verb], env=gits.environment(name))
            assert lines(opened) == [], f"with {name}, {verb} opened hers: {said}"
            is_refused_the_remote(two, said, hers, at="hers")
    two.as_root("rm", "-rf", str(clone / ".git/refs/remotes/hers"))
    if group == "beside root's own":  # with one member, git keeps to the address of `origin`
        two.run(ROOT, two.git_program, "-c", "safe.directory=*", "fetch", "origin", cwd=clone)
        assert lines(opened), "the control: root's own git opens hers"


# -- a submodule --------------------------------------------------------------------------------------------------------------------

def submodule(two: Accounts, clone: Path, owner: int) -> tuple[Path, Path, Path]:
    """A submodule at `part`, landed, whose folder is `owner`'s, and whose configuration names a program; the log of who ran that
    program; and the repository it came from."""
    source, git, ran = two.clone(ROOT, "source"), two.git_program, two.open_log("ran")
    program = two.program("theirs/monitor", f'id -u >> "{ran}"\nprintf "token\\0"\n')
    two.ok(ROOT, git, "submodule", "--quiet", "add", f"file://{source}.git", "part", cwd=clone)
    for argv in (("commit", "-q", "--no-verify", "-m", "a submodule"), ("push", "-q", "origin", "main")):
        two.ok(ROOT, git, *argv, cwd=clone)
    part = clone / "part"
    kept = Path(two.ok(ROOT, git, "rev-parse", "--absolute-git-dir", cwd=part))
    two.as_root("sh", "-c", 'rm "$1/.git" && mv "$2" "$1/.git"', "sh", str(part), str(kept))
    two.ok(ROOT, git, "config", "--file", str(part / ".git/config"), "--unset", "core.worktree")
    two.ok(ROOT, git, "config", "core.fsmonitor", str(program), cwd=part)
    two.as_root("chown", "-R", f"{owner}:{owner}", str(part))
    return part, ran, source.with_name("source.git")


@pytest.mark.parametrize("name", GITS)
def test_no_command_of_root_s_runs_a_program_of_a_submodule_of_hers(two, name):
    # refs: AC-draft-6aa761-1
    clone, gits = two.clone(ROOT), Gits(two)
    _, ran, _ = submodule(two, clone, two.user)
    wrong = each_that_leaves(two, clone, gits.environment(name), ran)
    assert not wrong, "\n".join(wrong)
    two.run(ROOT, str(gits.programs[name]), "status", cwd=clone)
    assert set(lines(ran)) == {str(ROOT)}, f"the control: git status alone runs it: {lines(ran)}"


@pytest.mark.parametrize("name", GITS)
def test_a_submodule_of_hers_differs_at_another_commit_and_not_with_a_changed_file(two, name):
    # refs: AC-draft-6aa761-1
    """The untracked document of the clone is the one path that differs before."""
    clone, gits = two.clone(ROOT), Gits(two)
    part, ran, _ = submodule(two, clone, two.user)
    two.write(two.user, part / ".tessera/registries.toml", "# Changed, not committed.\n")
    before = two.tessr(ROOT, clone, "check", env=gits.environment(name))
    assert before.code == 1 and b"DEC-999" in before.err and b" 1 path differs" in before.out, before
    two.ok(two.user, two.git_program, "-c", "core.fsmonitor=", "commit", "-q", "--no-verify", "--allow-empty", "-m", "moved", cwd=part)
    two.as_root("sh", "-c", ': > "$1"', "sh", str(ran))
    after = two.tessr(ROOT, clone, "check", env=gits.environment(name))
    assert b" 2 paths differ" in after.out and lines(ran) == [], f"{after} {lines(ran)}"


@pytest.mark.parametrize("name", GITS)
def test_no_fetch_or_push_of_root_s_goes_down_into_a_submodule(two, name):
    # refs: AC-draft-6aa761-1
    """Each setting asks git for it, and the remote of the submodule, which root owns, is the user's repository."""
    clone, gits = two.clone(ROOT), Gits(two)
    part, _, source = submodule(two, clone, ROOT)
    hers, opened = two.root / f"clones-{two.user}/source.git", two.open_log("opened")
    moved(two, source, hers, two.user)
    opens = two.program("opens/pack", f'id -u >> "{opened}"\nexec git-upload-pack "$@"\n')
    configured(two, part, remote__origin__url=f"file://{hers}", remote__origin__uploadpack=str(opens), core__fsmonitor="false")
    configured(two, clone, submodule__recurse="true", fetch__recurseSubmodules="true", push__recurseSubmodules="on-demand")
    for verb, code in (("fetch", 0), ("mint", 0), ("check", 1)):
        said = two.tessr(ROOT, clone, *CONTACTING[verb], env=gits.environment(name))
        assert said.code == code and lines(opened) == [], f"{verb}: {lines(opened)} {said}"
    two.run(ROOT, str(gits.programs[name]), "fetch", "origin", cwd=clone)
    assert lines(opened), "the control: root's own git opens it"


# -- after a fetch, and before one ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", GITS)
def test_no_upkeep_of_git_s_follows_a_fetch_of_root_s(two, name):
    # refs: AC-draft-6aa761-1
    """The upkeep runs `pre-auto-gc`, and packs what it finds."""
    clone, gits, ran = two.clone(ROOT), Gits(two), two.open_log("ran")
    two.write(ROOT, clone / ".git/hooks/pre-auto-gc", f'#!/bin/sh\nid -u >> "{ran}"\nexit 1\n')
    two.as_root("chmod", "0755", str(clone / ".git/hooks/pre-auto-gc"))
    two.ok(ROOT, "sh", "-c", 'for at in $(seq 600); do echo "$at" > "$at.txt"; done; "$1" hash-object -w *.txt; rm *.txt', "sh",
           two.git_program, cwd=clone)
    configured(two, clone, gc__auto="1", gc__autoDetach="false", maintenance__auto="true", maintenance__strategy="gc")
    for verb in ("fetch", "mint"):
        said = two.tessr(ROOT, clone, *CONTACTING[verb], env=gits.environment(name))
        assert said.code == 0 and lines(ran) == [], f"{verb}: {lines(ran)} {said}"
    two.run(ROOT, str(gits.programs[name]), "fetch", "origin", cwd=clone)
    assert lines(ran), "the control: root's own fetch is followed by it"


@pytest.mark.parametrize("bundle", ["a bundle of hers", "a link to a file of root's", "a repository of hers"])
@pytest.mark.parametrize("name", GITS)
def test_a_bundle_uri_that_leads_to_her_folder_runs_and_shows_nothing(two, name, bundle):
    # refs: AC-draft-6aa761-1
    """`fetch.bundleURI`, which root's configuration alone can hold, has git read a file before it fetches."""
    clone, gits = two.clone(ROOT), Gits(two)
    hers, opened = of_hers(two, clone)
    place, secret, ran = hers.with_name("bundle"), two.root / "secret", two.open_log("ran")
    program = two.program("hers/pack", f'id -u >> "{ran}"\nexit 1\n')
    two.ok(two.user, two.git_program, "config", "uploadpack.packObjectsHook", str(program), cwd=hers)
    two.write(ROOT, secret, "a line of root's alone\n")
    two.as_root("chmod", "0600", str(secret))
    if bundle == "a bundle of hers":
        two.ok(two.user, two.git_program, "bundle", "create", str(place), "--all", cwd=hers)
    elif bundle == "a repository of hers":
        place = hers
    else:
        two.ok(two.user, "ln", "-s", str(secret), str(place))
    configured(two, clone, fetch__bundleURI=str(place))
    for verb in ("fetch", "mint"):
        said = two.tessr(ROOT, clone, *CONTACTING[verb], env=gits.environment(name))
        assert said.code == 0, f"{verb}: {said}"
        assert (lines(ran), lines(opened)) == ([], []) and "root's alone" not in told(said), f"{verb}: {lines(ran)} {lines(opened)} {said}"
        log = two.ok(ROOT, "sh", "-c", 'cat "$1"/*.log', "sh", str(clone / ".git/tessera"))
        assert "root's alone" not in log, log


@pytest.mark.parametrize("asked", ["allow", "warn", "die"])
@pytest.mark.parametrize("name", GITS)
def test_a_password_in_an_address_is_shown_nowhere(two, name, asked):
    # refs: AC-draft-6aa761-1
    """`transfer.credentialsInUrl` has git warn of it, or refuse the address: it contacts nothing by itself."""
    clone, gits = two.clone(ROOT), Gits(two)
    remote = str(clone.with_name("clone.git"))
    hers, opened = of_hers(two, clone)
    addressed(two, clone, f"https://root:pass-of-root@far.invalid{remote}")
    configured(two, clone, transfer__credentialsInUrl=asked)
    env = gits.environment(name)
    env["PATH"] = f"{by_https(two, remote, gits.programs[name])}:{two.path}"
    for verb in ("fetch", "mint"):
        said = two.tessr(ROOT, clone, *CONTACTING[verb], env=env)
        assert b"pass-of-root" not in said.out + said.err and lines(opened) == [], f"{verb}: {said}"
        assert said.code == 0 or asked == "die", f"{verb}: {said}"
        log = two.ok(ROOT, "sh", "-c", 'cat "$1"/*.log', "sh", str(clone / ".git/tessera"))
        assert "pass-of-root" not in log, log
