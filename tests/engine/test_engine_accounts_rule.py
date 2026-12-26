"""No program of another account runs with root's rights through a remote on this machine that root's `safe.directory` does not
name, whatever that repository holds and whatever the clone or root's command says of protocols (ADR-3.2.2, "Root is refused at a
remote on this machine"). And what git contacts beside a remote that root named is named too, or not contacted."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.accountremote import COMMANDS, Gits, by_https, is_refused_the_remote, of_another, told
from support.accounts import ROOT, UNREACHABLE, Accounts, lines

ASKED = {"mint": ("mint", "dec", "Next"), "fetch": ("system", "fetch")}


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def setting(two, folder: Path, *argv: str) -> None:
    two.ok(ROOT, two.git_program, "config", *argv, cwd=folder)


# -- what a repository of root's own leads to ----------------------------------------------------------------------------

def by_the_worktree_s_settings(two, remote: Path, hers: Path) -> None:
    setting(two, remote, "core.repositoryFormatVersion", "1")
    setting(two, remote, "extensions.worktreeConfig", "true")
    two.as_root("sh", "-c", 'printf "[core]\\n\\thooksPath = %s\\n" "$1" > "$2"; chown "$3" "$2"', "sh", str(hers),
                str(remote / "config.worktree"), str(two.user))


def by_the_folder_of_hooks(two, remote: Path, hers: Path) -> None:
    setting(two, remote, "core.hooksPath", str(hers))


def by_an_included_file(two, remote: Path, hers: Path) -> None:
    two.write(two.user, hers / "settings", f"[core]\n\thooksPath = {hers}\n")
    setting(two, remote, "include.path", str(hers / "settings"))


def by_a_hook_that_all_may_write(two, remote: Path, hers: Path) -> None:
    two.as_root("cp", str(hers / "pre-receive"), str(remote / "hooks/pre-receive"))
    two.as_root("chmod", "777", str(remote / "hooks/pre-receive"))


LEADS = {"config.worktree": by_the_worktree_s_settings, "core.hooksPath": by_the_folder_of_hooks, "include.path": by_an_included_file,
         "a hook of mode 0777": by_a_hook_that_all_may_write}


@pytest.mark.parametrize("which", LEADS)
def test_no_hook_of_hers_that_a_remote_of_root_s_leads_to_runs(two, which):
    # refs: AC-draft-6aa761-1
    clone, log = two.clone(ROOT), two.open_log("hooks")
    remote, hers = clone.with_name("clone.git"), two.root / f"clones-{two.user}/hooks"
    two.trusts_no_longer(remote)
    two.write(two.user, hers / "pre-receive", f'#!/bin/sh\nid -u >> "{log}"\n')
    two.as_root("chmod", "755", str(hers / "pre-receive"))
    LEADS[which](two, remote, hers)
    for argv in ASKED.values():
        is_refused_the_remote(two, two.tessr(ROOT, clone, *argv), remote)
    assert lines(log) == []
    two.ok(ROOT, two.git_program, "push", "-q", "origin", "HEAD:refs/heads/other", cwd=clone)
    assert lines(log) == [str(ROOT)], "the premise: a push of root's own git runs it"


@pytest.mark.parametrize("holds", ["HEAD", ".git/HEAD"])
def test_the_repository_behind_a_folder_that_git_passes_over_is_refused(two, holds):
    # refs: AC-draft-6aa761-1
    """Git wants more than a `HEAD`, and opens `<path>.git`, which is hers. Root named `<path>` alone."""
    clone = two.clone(ROOT)
    path, theirs = clone.with_name("shared"), clone.with_name("shared.git")
    two.as_root("mv", str(clone.with_name("clone.git")), str(theirs))
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(theirs))
    two.write(ROOT, path / holds, "ref: refs/heads/main\n")
    setting(two, clone, "remote.origin.url", str(path))
    two.trusts(path)
    assert two.run(ROOT, two.git_program, "ls-remote", "origin", cwd=clone).code == 0, "the premise: git opens hers"
    for argv in ASKED.values():
        is_refused_the_remote(two, two.tessr(ROOT, clone, *argv), theirs)


# -- what would lift the rule ----------------------------------------------------------------------------------------------

def clone_allows(two, clone, theirs):
    setting(two, clone, "protocol.file.allow", "always")
    setting(two, clone, "protocol.allow", "always")


def root_allows(two, clone, theirs):
    setting(two, clone, "--global", "protocol.file.allow", "always")


def clone_names(two, clone, theirs):
    setting(two, clone, "safe.directory", "*")


def clone_includes(two, clone, theirs):
    two.write(ROOT, clone / ".git/included", f'[safe]\n\tdirectory = *\n[protocol "file"]\n\tallow = always\n'
              f'[url "{theirs}"]\n\tinsteadOf = https://far.invalid/kb\n')
    setting(two, clone, "include.path", "included")
    setting(two, clone, "remote.origin.url", "https://far.invalid/kb")


def worktree_names(two, clone, theirs):
    setting(two, clone, "extensions.worktreeConfig", "true")
    setting(two, clone, "--worktree", "safe.directory", "*")


COUNTED = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.file.allow", "GIT_CONFIG_VALUE_0": "always"}
LIFTS = {"the clone allows files": (clone_allows, {}), "root's settings allow files": (root_allows, {}),
         "the clone names every folder": (clone_names, {}), "a file that the clone includes": (clone_includes, {}),
         "the worktree names every folder": (worktree_names, {}),
         "GIT_ALLOW_PROTOCOL": (None, {"GIT_ALLOW_PROTOCOL": "https:file"}), "GIT_CONFIG_COUNT": (None, COUNTED),
         "GIT_CONFIG_PARAMETERS": (None, {"GIT_CONFIG_PARAMETERS": "'protocol.file.allow'='always'"})}


@pytest.mark.parametrize("read", ["its address is read", "its address is not read"])
@pytest.mark.parametrize("which", LIFTS)
def test_nothing_but_root_s_safe_directory_lifts_the_rule(two, which, read):
    # refs: AC-draft-6aa761-1
    """Where git gives no address, `tessr` reads none: git alone holds the rule, and says it. With a git that checks no
    remote's owner."""
    clone, theirs, folder, log = of_another(two, "bare", "path")
    set_up, held = LIFTS[which]
    if set_up is not None:
        set_up(two, clone, theirs)
    program = Gits(two).programs["2.43.0"]
    if read == "its address is not read":
        program = two.program("mute/git", f"""case " $* " in *" --get-url "*|*" get-url "*) echo "fatal: no address today" >&2; exit 128;; esac
exec "{program}" "$@"
""")
    env = two.environment(ROOT, PATH=f"{program.parent}:{two.path}", **held)
    for verb, argv in ASKED.items():
        said = two.tessr(ROOT, clone, *argv, env=env)
        assert lines(log) == [], f"{verb}: {said}"
        if read == "its address is read":
            is_refused_the_remote(two, said, theirs, folder)
        else:
            assert said.code == 2 and UNREACHABLE in told(said), f"{verb}: {said}"


def test_a_name_that_root_takes_back_counts_no_more_for_the_engine_that_runs(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    remote = clone.with_name("clone.git")
    said = two.tessr(ROOT, clone, *ASKED["mint"])
    assert said.code == 0 and b"DEC-2" in said.out, said
    engine = two.serving(clone)
    two.trusts_no_longer(remote)
    for argv in ASKED.values():
        is_refused_the_remote(two, two.tessr(ROOT, clone, *argv), remote)
    assert two.serving(clone) == engine, "the premise: the same engine answers"


@pytest.mark.parametrize("command", [
    "git %s {}",
    "env A=a:b git %s {}"])
def test_a_command_in_the_place_of_an_address_reaches_no_repository_on_this_machine(two, command):
    # refs: AC-draft-6aa761-1
    """`ext::<command>`, where the clone allows it."""
    clone, theirs, _, _ = of_another(two, "bare", "path")
    setting(two, clone, "protocol.ext.allow", "always")
    setting(two, clone, "remote.origin.url", "ext::" + command.format(theirs))
    assert two.run(ROOT, two.git_program, "ls-remote", "origin", cwd=clone).code == 0, "the premise: git opens it"
    said = two.tessr(ROOT, clone, *ASKED["fetch"])
    assert said.code == 2 and UNREACHABLE in told(said), said


# -- beside a remote that root named -----------------------------------------------------------------------------------------

BESIDE = r"""set -e
git=$1 own=$2 clone=$3 hers=$4 owner=$5
cd "$clone"; seq 1 900 > docs/long.txt; "$git" add docs/long.txt; "$git" commit -q -m long; "$git" push -q origin main
cp -R "$own" "$hers"; chown -R "$owner:$owner" "$hers"
"$git" clone -q "$own" "$clone.other"; cd "$clone.other"; seq 1 901 > docs/long.txt; "$git" commit -q -a -m longer; "$git" push -q origin main
cd "$clone"; blob=$("$git" rev-parse HEAD:docs/long.txt); file=.git/objects/$(echo $blob | cut -c1-2)/$(echo $blob | cut -c3-)
mv "$file" "$clone.lost"
"""
"""The clone lacks the text on which the remote's next pack counts, so a fetch from the remote has git ask the promisor."""


@pytest.mark.parametrize("name, listed", [
    ("hers", True),
    ("of\u00a0hers", True),
    ("hers", False)],
    ids=["a name", "a name with a no-break space", "the list fails"])
def test_a_promisor_beside_a_remote_that_root_named_is_not_contacted(two, name, listed):
    # refs: AC-draft-6aa761-1
    clone, asked = two.clone(ROOT), two.open_log("asked")
    own, hers = clone.with_name("clone.git"), two.root / f"clones-{two.user}/kb"
    two.as_root("sh", "-c", BESIDE, "sh", two.git_program, str(own), str(clone), str(hers), str(two.user))
    opens = two.program("opens/pack", f'id -u >> "{asked}"\nexec git-upload-pack "$@"\n')
    for key, value in {"core.repositoryFormatVersion": "1", "extensions.partialClone": name, f"remote.{name}.promisor": "true",
                       f"remote.{name}.url": str(hers), f"remote.{name}.uploadpack": str(opens)}.items():
        setting(two, clone, key, value)
    env = two.environment(ROOT)
    if not listed:
        mute = two.program("mute/git", f"""case "$*" in *config*promisor*) echo "fatal: no list today" >&2; exit 128;; esac
exec "{two.git_program}" "$@"
""")
        env = two.environment(ROOT, PATH=f"{mute.parent}:{two.path}")
    said = two.tessr(ROOT, clone, *ASKED["fetch"], env=env)
    assert lines(asked) == [], f"her repository was opened by the account {lines(asked)}: {said}"
    assert said.code == 2 and UNREACHABLE in told(said), said
    two.run(ROOT, two.git_program, "fetch", "-q", "origin", cwd=clone)
    assert set(lines(asked)) == {str(ROOT)}, "the premise: a fetch of root's own git opens it"


# -- the protocols that each git may use -------------------------------------------------------------------------------------

NETWORK = {"https", "http", "ssh", "git"}
ALONE = {"--version", "--exec-path"}
"""What git answers with no repository."""


def noted(two, uid: int) -> tuple[Path, Path]:
    """A git that writes, for each start, `none` or the list that it is given, then its words; and that log."""
    log = two.open_log("lists")
    return two.program(f"noted-{uid}/git", f"""printf '%s\\t%s\\n' "${{GIT_ALLOW_PROTOCOL-none}}" "$(echo "$*" | tr '\\n' ' ')" >> "{log}"
exec "{two.git_program}" "$@"
"""), log


def starts(two, uid: int, clone: Path, **held: str) -> list[tuple[str, str]]:
    """The list and the words of each git that the commands start, each command with an engine of its own."""
    git, log = noted(two, uid)
    for argv in COMMANDS:
        two.kill_engines()
        two.tessr(uid, clone, *argv, env=two.environment(uid, PATH=f"{git.parent}:{two.path}", **held),
                  stdin=b"%s %s\n" % (b"1" * 40, b"2" * 40) if "post-rewrite" in argv else b"")
    found = [(line.partition("\t")[0], line.partition("\t")[2]) for line in lines(log)]
    assert len(found) > 100 and any(" fetch " in words for _, words in found), f"the premise: each git is noted: {found[:5]}"
    return found


WIDE = "'protocol.allow'='always' 'protocol.ext.allow'='always' 'protocol.file.allow'='always'"


@pytest.mark.parametrize("held", [{}, {"GIT_ALLOW_PROTOCOL": "ext:file:https:ftp"}, {"GIT_CONFIG_PARAMETERS": WIDE}],
                         ids=["nothing held", "GIT_ALLOW_PROTOCOL", "GIT_CONFIG_PARAMETERS"])
def test_no_git_of_root_s_starts_with_a_protocol_beside_those_of_a_network(two, held):
    # refs: AC-draft-6aa761-1
    """The clone, its worktree and a file that it includes allow every one. The remote is by https, so no list holds `file`."""
    clone = two.clone(ROOT)
    remote = clone.with_name("clone.git")
    two.write(ROOT, clone / ".git/included", '[protocol]\n\tallow = always\n[protocol "file"]\n\tallow = always\n')
    for argv in (("include.path", "included"), ("protocol.ext.allow", "always"), ("extensions.worktreeConfig", "true"),
                 ("--worktree", "protocol.file.allow", "always"), ("remote.origin.url", "https://far.invalid/kb")):
        setting(two, clone, *argv)
    two.trusts_no_longer(remote)
    wide = [(listed, words) for listed, words in starts(two, ROOT, clone, **held)
            if words.strip() not in ALONE and not set(listed.split(":")) <= NETWORK | {""}]
    assert wide == [], f"{len(wide)}: {sorted(set(wide))[:5]}"


@pytest.mark.parametrize("held", ["none", "https:file"])
def test_a_git_of_another_account_s_has_the_list_that_its_command_holds_and_no_other(two, held):
    # refs: AC-draft-6aa761-1
    """The gits that an engine starts for no command of its account's have none."""
    clone = two.clone(two.user)
    found = starts(two, two.user, clone, **({} if held == "none" else {"GIT_ALLOW_PROTOCOL": held}))
    lists = {listed for listed, _ in found}
    assert held in lists and lists <= {held, "none"}, f"a list that nobody gave: {sorted(lists)}"


@pytest.mark.parametrize("refuses", ["nothing", "protocol.https.allow", "protocol.allow", "GIT_ALLOW_PROTOCOL"])
def test_a_protocol_that_root_himself_refuses_stays_refused(two, refuses):
    # refs: AC-draft-6aa761-1
    clone = two.clone(ROOT)
    setting(two, clone, "remote.origin.url", "https://far.invalid/kb")
    held = {"GIT_ALLOW_PROTOCOL": "ssh"} if refuses.isupper() else {}
    if refuses.startswith("protocol"):
        setting(two, clone, "--global", refuses, "never")
    path = f"{by_https(two, str(clone.with_name('clone.git')))}:{two.path}"
    said = two.tessr(ROOT, clone, *ASKED["fetch"], env=two.environment(ROOT, PATH=path, **held))
    if refuses == "nothing":
        assert said.code == 0, said
    else:
        assert said.code == 2 and "transport 'https' not allowed" in told(said), said


def test_root_is_refused_where_git_does_not_list_the_protocols_that_its_settings_refuse(two):
    # refs: AC-draft-6aa761-1
    """A ban of root's own could be among them."""
    clone = two.clone(ROOT)
    mute = two.program("mute/git", f"""case "$*" in *config*protocol*allow*) echo "fatal: no list today" >&2; exit 128;; esac
exec "{two.git_program}" "$@"
""")
    said = two.tessr(ROOT, clone, *ASKED["fetch"], env=two.environment(ROOT, PATH=f"{mute.parent}:{two.path}"))
    assert said.code == 2 and UNREACHABLE in told(said) and "no list today" in told(said), said


@pytest.mark.parametrize("beside", ["the address of a promisor is not told", "a member of a group, before a no-break space",
                                    "a promisor whose name begins with a dash"])
def test_what_git_would_contact_beside_a_named_remote_is_refused_where_it_is_not_known(two, beside):
    # refs: AC-draft-6aa761-1
    """Root named the clone's remote. The other is hers."""
    clone, hers = two.clone(ROOT), two.root / f"clones-{two.user}/kb"
    two.as_root("cp", "-R", str(clone.with_name("clone.git")), str(hers))
    two.as_root("chown", "-R", f"{two.user}:{two.user}", str(hers))
    name = "hers"
    if "group" in beside:
        name = "hers\u00a0kb"
        setting(two, clone, "remotes.origin", f"origin {name}")
    elif "dash" in beside:
        name = "-hers"
    setting(two, clone, f"remote.{name}.url", str(hers))
    if "promisor" in beside:
        setting(two, clone, f"remote.{name}.promisor", "true")
    env = two.environment(ROOT)
    if "not told" in beside:
        mute = two.program("mute/git", f"""case " $* " in *" --get-url "*" {name} "*) echo "fatal: no address today" >&2; exit 128;; esac
exec "{two.git_program}" "$@"
""")
        env = two.environment(ROOT, PATH=f"{mute.parent}:{two.path}")
    opened = two.open_log("opened")
    setting(two, clone, f"remote.{name}.uploadpack", str(two.program("opens/pack", f'id -u >> "{opened}"\nexec git-upload-pack "$@"\n')))
    said = two.tessr(ROOT, clone, *ASKED["fetch"], env=env)
    assert lines(opened) == [], f"her repository was opened: {said}"
    assert said.code == 2 and f"error[{UNREACHABLE}]: {name}: " in (said.out + said.err).decode(), said


@pytest.mark.parametrize("git", ["the newest", "2.43.0", "2.34.1"])
def test_a_fetch_that_fails_in_a_clone_that_borrows_says_nothing_of_the_shell(two, git):
    # refs: AC-draft-6aa761-1
    """The word that has git start nothing where the clone borrows its objects is one of the shell's. No git starts there. The remote lacks
    what it is to send, so the fetch fails once git has looked there."""
    first = two.clone(ROOT)
    remote, clone, asked = first.with_name("clone.git"), first.with_name("borrows"), two.open_log("asked")
    two.ok(ROOT, two.git_program, "clone", "-q", "--shared", str(remote), str(clone))
    setting(two, clone, "core.alternateRefsCommand", str(two.program("asks/refs", f'id -u >> "{asked}"\n')))
    two.write(ROOT, first / "docs/more.md", "# More\n")
    for argv in (("add", "docs/more.md"), ("commit", "-q", "-m", "more"), ("push", "-q", "origin", "main")):
        two.ok(ROOT, two.git_program, *argv, cwd=first)
    blob = two.ok(ROOT, two.git_program, "rev-parse", "HEAD:docs/more.md", cwd=first)
    two.as_root("rm", str(remote / "objects" / blob[:2] / blob[2:]))
    said = two.tessr(ROOT, clone, *ASKED["fetch"], env=Gits(two).environment(git))
    assert said.code != 0 and "cannot run" not in told(said), said
    assert lines(asked) == [], "the setting of the clone's own was read"
