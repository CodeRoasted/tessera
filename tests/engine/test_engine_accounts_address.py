"""Whichever address leads root's `tessr` to a repository of another account on this machine, and whichever git root has, no
git of root's contacts it (ADR-3.2.2, "Nor for a remote"): a push would run the hooks there with root's rights.

Each form is tried under three gits, one of which never checks a remote's owner. The last step of each has root trust every
folder: the mint is then granted there, so git does open that repository by that address."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.accountremote import Gits, addressed, hooked, is_refused_the_remote, moved, of_another, told
from support.accounts import ROOT, Accounts, lines, refused

CONTACTING = {"mint": ("mint", "dec", "Next"), "fetch": ("system", "fetch"), "check": ("check",)}
"""The last one, since the clone cites a number that no Ledger grants."""
NOT_ROOT = "run it as an account that is not root"
"""Where anyone may write in the folder, no one account is the one to run it as."""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


class Scene:
    """Root's clone, and the user's folder, in which the clone's remote is to stand."""

    def __init__(self, two: Accounts):
        self.two, self.clone = two, two.clone(ROOT)
        self.remote, self.hers, self.roots = self.clone.with_name("clone.git"), two.root / f"clones-{two.user}", self.clone.parent

    def moves(self, theirs: Path, tree: bool = False) -> tuple[Path, ...]:
        """The remote, given to the user at `theirs`: the places by which a refusal may name it."""
        folder, self.log = moved(self.two, self.remote, theirs, self.two.user, tree)
        return theirs, folder

    def at(self, address: str, *options: str) -> None:
        addressed(self.two, self.clone, address, *options)


def relative(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb")
    scene.at(f"../../{scene.hers.name}/kb")
    return places


def at_home(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.two.root / f"home-{ROOT}" / "kb")
    scene.at("~/kb")
    return places


def with_a_line_feed(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "k\nb")
    scene.at(str(places[0]))
    return places


def ends_with_a_line_feed(scene: Scene) -> tuple[Path, ...]:
    """What reads git's answer by its lines takes it for another path, where nothing stands."""
    places = scene.moves(scene.hers / "kb\n")
    scene.at(str(places[0]))
    return places


def with_an_escape(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "k b")
    scene.at(f"file://{scene.hers}/k%20b")
    return places


def with_a_percent_sign(scene: Scene) -> tuple[Path, ...]:
    """In a path, git reads `%20` as it is written."""
    places = scene.moves(scene.hers / "k%20b")
    scene.at(str(places[0]))
    return places


def with_a_host(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb")
    scene.at(f"file://localhost{places[0]}")
    return places


def by_a_link(scene: Scene) -> tuple[Path, ...]:
    places, link = scene.moves(scene.hers / "kb"), scene.roots / "link"
    scene.two.ok(ROOT, "ln", "-s", str(places[0]), str(link))
    scene.at(str(link))
    return *places, link


def by_a_folder_that_is_a_link(scene: Scene) -> tuple[Path, ...]:
    places, link = scene.moves(scene.hers / "kb"), scene.roots / "link"
    scene.two.ok(ROOT, "ln", "-s", str(scene.hers), str(link))
    scene.at(str(link / "kb"))
    return *places, link / "kb"


def without_its_ending(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb.git")
    scene.at(str(scene.hers / "kb"))
    return places


def by_a_git_file(scene: Scene) -> tuple[Path, ...]:
    places, file = scene.moves(scene.hers / "kb"), scene.roots / "tree"
    scene.two.write(ROOT, file / ".git", f"gitdir: {places[0]}\n")
    scene.at(str(file))
    return *places, file, file / ".git"


def rewritten(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb")
    scene.two.ok(ROOT, scene.two.git_program, "config", "--global", f"url.{scene.hers}/.insteadOf", "team:")
    scene.at("team:kb")
    return places


def bare(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb")
    scene.at(str(places[0]))
    return places


def with_a_tree(scene: Scene) -> tuple[Path, ...]:
    places = scene.moves(scene.hers / "kb", tree=True)
    scene.at(str(places[0]))
    return places


FORMS = {"its path": bare, "its working tree": with_a_tree, "a relative path": relative, "a home folder": at_home,
         "a line feed inside": with_a_line_feed, "a line feed at the end": ends_with_a_line_feed, "file:// and %20": with_an_escape,
         "a percent sign in a path": with_a_percent_sign, "file:// and a host": with_a_host, "a link of root's": by_a_link,
         "a folder of root's that is a link": by_a_folder_that_is_a_link, "kb for kb.git": without_its_ending,
         "a file .git": by_a_git_file, "insteadOf": rewritten}


def trusts_every_folder(two: Accounts) -> None:
    two.ok(ROOT, two.git_program, "config", "--global", "safe.directory", "*")


@pytest.mark.parametrize("form", FORMS)
def test_no_git_of_root_s_contacts_the_repository_of_another_account(two, form):
    # refs: AC-draft-6aa761-1
    scene, gits = Scene(two), Gits(two)
    places = FORMS[form](scene)
    before = two.tree(places[1] / "refs")
    for name in gits.programs:
        two.kill_engines()
        for verb, argv in CONTACTING.items():
            said = two.tessr(ROOT, scene.clone, *argv, env=gits.environment(name))
            assert lines(scene.log) == [], f"with {name}, {verb} ran a program of the user's as root: {lines(scene.log)} {said}"
            assert gits.contacts() == [], f"with {name}, {verb} contacted it: {gits.contacts()}"
            is_refused_the_remote(two, said, *places)
    assert two.tree(places[1] / "refs") == before and not (scene.clone / "docs/dec/DEC-2.md").exists(), "a number is granted"
    trusts_every_folder(two)
    two.kill_engines()
    said = two.tessr(ROOT, scene.clone, *CONTACTING["mint"], env=gits.environment("the newest"))
    assert said.code == 0 and b"DEC-2" in said.out, f"the premise: git opens it by this address: {said}"
    assert f"{ROOT} pre-receive" in lines(scene.log), "the premise: its hooks would have run as root"


def second_of_two(scene: Scene, theirs: Path) -> None:
    scene.at(f"file://{scene.roots}/own.git", "--push")
    scene.at(str(theirs), "--add", "--push")


def alone(scene: Scene, theirs: Path) -> None:
    scene.at(str(theirs), "--push")


def rewritten_for_a_push(scene: Scene, theirs: Path) -> None:
    scene.two.ok(ROOT, scene.two.git_program, "config", "--global", f"url.{theirs}.pushInsteadOf", f"file://{scene.roots}/own.git")


@pytest.mark.parametrize("ways", [alone, second_of_two, rewritten_for_a_push], ids=["a pushurl", "the second of two", "pushInsteadOf"])
def test_no_push_of_root_s_goes_to_another_account_though_its_fetches_do_not(two, ways):
    # refs: AC-draft-6aa761-1
    """Root's own repository is what the clone fetches from; git pushes to each push URL in turn."""
    scene, gits = Scene(two), Gits(two)
    two.ok(ROOT, "cp", "-R", "-p", str(scene.remote), str(scene.roots / "own.git"))
    theirs, folder = scene.moves(scene.hers / "kb")
    scene.at(f"file://{scene.roots}/own.git")
    ways(scene, theirs)
    own = two.tree(scene.roots / "own.git/refs")
    for name in gits.programs:
        two.kill_engines()
        said = two.tessr(ROOT, scene.clone, *CONTACTING["mint"], env=gits.environment(name))
        assert lines(scene.log) == [], f"with {name}, a program of the user's ran as root: {said}"
        assert not [call for call in gits.contacts() if call.startswith("push")], f"with {name}: {gits.contacts()}"
        is_refused_the_remote(two, said, theirs, folder)
    assert two.tree(scene.roots / "own.git/refs") == own and not (scene.clone / "docs/dec/DEC-2.md").exists(), "a number is granted"
    trusts_every_folder(two)
    two.kill_engines()
    two.tessr(ROOT, scene.clone, *CONTACTING["mint"], env=gits.environment("the newest"))
    assert f"{ROOT} pre-receive" in lines(scene.log), "the premise: git pushes there"


def test_no_git_of_root_s_fetches_a_scope_from_another_account(two):
    # refs: AC-draft-6aa761-1
    clone, gits = two.scoped(ROOT), Gits(two)
    pub = clone.with_name("pub.git")
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(pub))
    for name in gits.programs:
        for verb in ("fetch", "check"):
            two.kill_engines()
            gits.forgets()
            said = two.tessr(ROOT, clone, *CONTACTING[verb], env=gits.environment(name))
            assert not [call for call in gits.contacts() if str(pub) in call], f"with {name}, {verb}: {gits.contacts()}"
            is_refused_the_remote(two, said, pub)


# -- the folders on the way -------------------------------------------------------------------------------------------------------

def in_her_folder(scene: Scene) -> tuple[Path, str]:
    folder = scene.hers / "shelf"
    scene.two.ok(scene.two.user, "mkdir", str(folder))
    scene.two.as_root("mv", str(scene.remote), str(folder / "kb"))
    return folder / "kb", str(scene.two.user)


def by_her_link(scene: Scene) -> tuple[Path, str]:
    folder = scene.hers / "shelf"
    scene.two.ok(scene.two.user, "mkdir", str(folder))
    scene.two.ok(scene.two.user, "ln", "-s", str(scene.remote), str(folder / "kb"))
    return folder / "kb", str(scene.two.user)


def by_a_link_to_her_link(scene: Scene) -> tuple[Path, str]:
    link, who = by_her_link(scene)
    scene.two.ok(ROOT, "ln", "-s", str(link), str(scene.roots / "link"))
    return scene.roots / "link", who


def open_to_all(scene: Scene, mode: str = "0777", group: int = ROOT) -> tuple[Path, str]:
    folder = scene.roots / "shelf"
    scene.two.as_root("sh", "-c", 'mkdir "$1" && mv "$2" "$1/kb" && chgrp "$4" "$1" && chmod "$3" "$1"', "sh", str(folder),
                      str(scene.remote), mode, str(group))
    return folder / "kb", "where another account can write"


def open_to_a_group(scene: Scene) -> tuple[Path, str]:
    return open_to_all(scene, "0775", scene.two.user)


SHELVES = {"a folder of the user's": in_her_folder, "a link in one": by_her_link, "a link of root's to that link": by_a_link_to_her_link,
           "a folder of mode 0777": open_to_all, "a folder that a group may write": open_to_a_group}


@pytest.mark.parametrize("shelf", SHELVES)
def test_root_s_own_repository_is_not_contacted_where_another_account_can_put_its_own(two, shelf):
    # refs: AC-draft-6aa761-1
    """She would show root's repository while `tessr` looks, and hers when git opens the path."""
    scene, gits = Scene(two), Gits(two)
    address, why = SHELVES[shelf](scene)
    scene.at(str(address))
    folder = scene.roots / "shelf" if "mode" in shelf or "group" in shelf else scene.hers
    for name in gits.programs:
        for verb, argv in CONTACTING.items():
            two.kill_engines()
            said = two.tessr(ROOT, scene.clone, *argv, env=gits.environment(name))
            assert gits.contacts() == [], f"with {name}, {verb}: {gits.contacts()}"
            refused(said, found=(str(folder), why),
                    following=NOT_ROOT if folder == scene.roots / "shelf" else f"as {two.user}, run it in a clone that {two.user} owns")
    two.kill_engines()
    trusts_every_folder(two)
    two.ok(ROOT, two.git_program, "ls-remote", str(address), "refs/heads/main")


@pytest.mark.parametrize("held", ["nothing", "kb.git alone"])
def test_a_name_that_nothing_holds_in_a_folder_of_mode_1777_is_refused(two, held):
    # refs: AC-draft-6aa761-1
    """Any account may put a repository at `<folder>/kb`, which git tries before `<folder>/kb.git`."""
    scene, gits = Scene(two), Gits(two)
    address, _ = open_to_all(scene, "1777")
    two.as_root("mv", str(address), f"{address}.git" if held == "kb.git alone" else str(scene.roots / "away"))
    scene.at(str(address))
    for name in gits.programs:
        for verb, argv in CONTACTING.items():
            two.kill_engines()
            said = two.tessr(ROOT, scene.clone, *argv, env=gits.environment(name))
            assert gits.contacts() == [], f"with {name}, {verb}: {gits.contacts()}"
            refused(said, found=(str(address.parent), "another account can write"), following=NOT_ROOT)


LEADS = {"its config": "config", "its pre-receive": "hooks/pre-receive", "its alternates": "objects/info/alternates",
         "its alternates, five deep": "objects/info/alternates",
         "the alternates of root's clone": None}


@pytest.mark.parametrize("which", LEADS)
def test_a_repository_of_root_s_that_leads_to_files_of_another_account_is_refused(two, which):
    # refs: AC-draft-6aa761-1
    """She changes the file that git reads there, or runs, once `tessr` has looked."""
    scene, gits = Scene(two), Gits(two)
    hers, log = scene.hers / "led-to", two.open_log("hooks")
    two.ok(two.user, "sh", "-c", 'mkdir -p "$1/objects/info" "$1/objects/pack"', "sh", str(hers))
    if "alternates" in which:
        folder = scene.clone / ".git" if LEADS[which] is None else scene.remote
        for at in range(1, 5) if "deep" in which else ():
            following = scene.roots / f"borrowed-{at}"
            two.as_root("mkdir", "-p", str(following / "objects/info"), str(following / "objects/pack"))
            two.write(ROOT, folder / "objects/info/alternates", f"{following / 'objects'}\n")
            folder = following
        two.write(ROOT, folder / "objects/info/alternates", f"{hers / 'objects'}\n")
    else:
        file = scene.remote / LEADS[which]
        if which == "its config":
            two.as_root("cp", str(file), str(hers / "file"))
        else:
            two.write(ROOT, hers / "file", f'#!/bin/sh\nid -u >> "{log}"\n')
        two.as_root("sh", "-c", 'chown "$3" "$1" && chmod 0755 "$1" && ln -sfn "$1" "$2"', "sh", str(hers / "file"), str(file),
                    f"{two.user}:{two.user}")
    for name in gits.programs:
        for verb, argv in CONTACTING.items():
            two.kill_engines()
            said = two.tessr(ROOT, scene.clone, *argv, env=gits.environment(name))
            assert (lines(log), gits.contacts()) == ([], []), f"with {name}, {verb}: {lines(log)} {gits.contacts()} {said}"
            refused(said, found=(str(scene.hers), str(two.user)), following=f"as {two.user}, run it in a clone that {two.user} owns")


def test_a_remote_whose_address_git_does_not_give_is_not_contacted(two):
    # refs: AC-draft-6aa761-1
    scene, gits = Scene(two), Gits(two)
    mute = two.program("mute/git", f"""case " $* " in *" --get-url "*|*" get-url "*) echo "fatal: no address today" >&2; exit 128;; esac
exec "{gits.programs['the newest']}" "$@"
""")
    said = two.tessr(ROOT, scene.clone, *CONTACTING["mint"], env=two.environment(ROOT, PATH=f"{mute.parent}:{two.path}"))
    assert gits.contacts() == [], gits.contacts()
    assert "origin: git does not say which repository it would contact" in told(said), said
    refused(said, found="no address today",
            following="repair the remote's address in git's configuration, then run the command again")


def test_she_who_changes_her_link_while_root_s_command_runs_is_given_no_push(two):
    # refs: AC-draft-6aa761-1
    """The link leads to root's repository until git is started to contact it, then to hers."""
    scene, gits = Scene(two), Gits(two)
    hers, link = scene.hers / "hers.git", scene.hers / "kb"
    two.as_root("cp", "-R", str(scene.remote), str(hers))
    log = hooked(two, hers)
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(hers))
    two.ok(two.user, "ln", "-s", str(scene.remote), str(link))
    scene.at(str(link))
    changes = two.program("changes/git", f"""case " $* " in *" --get-url "*) ;; *" push "*|*" fetch "*|*" ls-remote "*) ln -sfn "{hers}" "{link}";; esac
exec "{gits.programs['2.43.0']}" "$@"
""")
    said = two.tessr(ROOT, scene.clone, *CONTACTING["mint"], env=two.environment(ROOT, PATH=f"{changes.parent}:{two.path}"))
    assert (lines(log), gits.contacts()) == ([], []) and said.code == 2, f"{lines(log)} {gits.contacts()} {said}"
    assert two.ok(two.user, "readlink", str(link)) == str(scene.remote)


# -- what is served ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("shelf", ["mode 1777", "root's own group"])
def test_root_is_served_where_no_other_account_can_put_a_repository(two, shelf):
    # refs: AC-draft-6aa761-1
    scene = Scene(two)
    address, _ = open_to_all(scene, "1777") if shelf == "mode 1777" else open_to_all(scene, "0775")
    scene.at(str(address))
    said = two.tessr(ROOT, scene.clone, *CONTACTING["mint"])
    assert said.code == 0 and b"DEC-2" in said.out, said


def test_the_name_of_one_repository_in_root_s_configuration_serves_that_one_alone(two):
    # refs: AC-draft-6aa761-1
    clone, theirs, folder, log = of_another(two, "bare", "path")
    two.trusts(theirs.with_name("another"), clone)
    is_refused_the_remote(two, two.tessr(ROOT, clone, *CONTACTING["mint"]), theirs, folder)
    assert lines(log) == []
    two.kill_engines()
    two.trusts(theirs)
    said = two.tessr(ROOT, clone, *CONTACTING["mint"])
    assert said.code == 0 and b"DEC-2" in said.out, said


@pytest.mark.parametrize("values", [("{0}", ""), ("{1}/*",), ("{0}/below",), ("{2}",)],
                         ids=["the path, then an empty value", "a folder whose name begins hers", "a folder below it", "the folder that holds it"])
def test_what_does_not_name_a_remote_in_root_s_configuration_serves_none(two, values):
    # refs: AC-draft-6aa761-1
    """With a git that never checks a remote's owner, `tessr` alone reads the setting."""
    clone, theirs, folder, log = of_another(two, "bare", "path")
    gits = Gits(two)
    two.trusts(*(value.format(theirs, str(theirs.parent)[:-1], theirs.parent) for value in values))
    said = two.tessr(ROOT, clone, *CONTACTING["mint"], env=gits.environment("2.43.0"))
    assert (lines(log), gits.contacts()) == ([], []), f"{lines(log)} {gits.contacts()} {said}"
    is_refused_the_remote(two, said, theirs, folder)


@pytest.mark.parametrize("address", ["ssh://far.invalid{0}", "far.invalid:{0}"])
def test_a_repository_that_ssh_serves_is_not_looked_up(two, address):
    # refs: AC-draft-6aa761-1
    """The program in the place of ssh serves the user's repository, as the account there would."""
    clone, theirs, _, log = of_another(two, "bare", "path")
    ssh = two.program("near/ssh", """while [ $# -gt 1 ]; do shift; done
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*'
eval "exec $1"
""")
    addressed(two, clone, address.format(theirs))
    env = two.environment(ROOT, GIT_SSH_COMMAND=str(ssh), GIT_SSH_VARIANT="simple", PATH=f"{Path(two.git_program).parent}:{two.path}")
    said = two.tessr(ROOT, clone, *CONTACTING["mint"], env=env)
    assert said.code == 0 and b"DEC-2" in said.out, said
    assert lines(log), "the premise: ssh served it"


def test_an_address_by_https_is_given_to_git(two):
    # refs: AC-draft-6aa761-1
    """No server answers. The path of the address is that of the user's repository on this machine."""
    clone, theirs, _, _ = of_another(two, "bare", "path")
    gits = Gits(two)
    addressed(two, clone, f"https://127.0.0.1:1{theirs}")
    for name in gits.programs:
        two.kill_engines()
        gits.forgets()
        said = two.tessr(ROOT, clone, *CONTACTING["mint"], env=gits.environment(name))
        assert said.code == 2 and "E-ENGINE-UNREACHABLE" not in told(said), said
        assert gits.contacts(), f"with {name}, no git was asked: {said}"


def test_an_account_that_is_not_root_is_refused_no_remote(two):
    # refs: AC-draft-6aa761-1
    """The remote is root's, in a folder that everyone may write, by a relative path: git alone judges it."""
    clone = two.clone(two.user)
    shelf, remote = two.root / "shelf", clone.with_name("clone.git")
    two.as_root("sh", "-c", 'mkdir "$1" && chmod 0777 "$1" && mv "$2" "$1/kb" && chown -R 0:0 "$1/kb" && chmod -R a+rwX "$1/kb"', "sh",
                str(shelf), str(remote))
    two.ok(two.user, two.git_program, "remote", "set-url", "origin", os.path.relpath(shelf / "kb", clone), cwd=clone)
    two.ok(two.user, two.git_program, "config", "--global", "safe.directory", "*")
    for argv in (CONTACTING["fetch"], CONTACTING["mint"]):
        said = two.tessr(two.user, clone, *argv)
        assert said.code == 0, said
    assert (clone / "docs/dec/DEC-2.md").exists()
