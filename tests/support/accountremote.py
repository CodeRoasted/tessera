"""Root's clone whose remote is a repository of the user's on the same machine (ADR-3.2.2, "Nor for a remote")."""

from __future__ import annotations

import os
from pathlib import Path

from support.accounts import ROOT, Accounts, lines, refused

HOOKS = ("pre-receive", "update", "post-receive", "reference-transaction")
TRUSTS = b"git config --global --add"
REFUSED = "a remote of this clone is a repository that another account owns"
REFUSAL = """fatal: detected dubious ownership in repository at '{0}'
To add an exception for this directory, call:

	git config --global --add safe.directory {0}"""
GITS = ("the newest", "2.43.0", "2.34.1")
CONTACTS = ("fetch", "push", "ls-remote")
AS_CALLED = """verb= skip=
for word; do
  if [ -n "$skip" ]; then skip=; continue; fi
  case "$word" in -C|-c) skip=1;; -*) ;; *) verb=$word; break;; esac
done
case " $* " in *" --get-url "*) verb=;; esac
"""
"""Shell lines that give git's command its name, whatever options stand before it. `ls-remote --get-url` contacts nothing."""


def hooked(two: Accounts, folder: Path) -> Path:
    """The log of the hooks of the bare repository, or the git directory, `folder`: who ran each."""
    log = two.open_log("hooks")
    for hook in HOOKS:
        two.write(ROOT, folder / "hooks" / hook, f'#!/bin/sh\necho "$(id -u) {hook}" >> "{log}"\n')
        two.as_root("chmod", "0755", str(folder / "hooks" / hook))
    return log


def moved(two: Accounts, remote: Path, theirs: Path, owner: int, tree: bool = False) -> tuple[Path, Path]:
    """`remote`, a bare repository, moved to `theirs` as `owner`'s, with a working tree where `tree`; its git directory, and
    the log of its hooks."""
    folder = theirs / ".git" if tree else theirs
    two.as_root("sh", "-c", 'mkdir -p "$(dirname "$2")" && mv "$1" "$2"', "sh", str(remote), str(folder))
    if tree:
        two.as_root("git", "--git-dir", str(folder), "config", "core.bare", "false")
    log = hooked(two, folder)
    two.as_root("chown", "-R", f"{owner}:{owner}", str(theirs))
    return folder, log


def of_another(two: Accounts, holds: str, address: str) -> tuple[Path, Path, Path, Path]:
    """Root's clone, its remote given to the user; the remote, its git directory, and the log of its hooks."""
    clone, theirs = two.clone(ROOT), two.root / f"clones-{two.user}" / "theirs"
    folder, log = moved(two, clone.with_name("clone.git"), theirs, two.user, holds != "bare")
    addressed(two, clone, f"file://{theirs}" if address == "file://" else str(theirs))
    return clone, theirs, folder, log


def addressed(two: Accounts, clone: Path, address: str, *options: str) -> None:
    two.ok(ROOT, two.git_program, "remote", "set-url", *options, "origin", address, cwd=clone)


class Gits:
    """The three gits of the criterion, by name, each behind one that writes in a log each `fetch`, `push` and `ls-remote`:
    the newest, which checks a remote's owner at a push; 2.43.0, which never does; and Ubuntu's 2.34.1, which does at a fetch
    too. Without the released ones, the newest git stands for each, told to trust every folder at the calls where it does not check."""

    def __init__(self, two: Accounts):
        self.two, self.log = two, two.open_log("contacts")
        every = two.root / "every-folder"
        two.write(ROOT, every, "[safe]\n\tdirectory = *\n")
        checks_none = two.released_git("2.43.0") or two.program("lax/git", AS_CALLED + f"""case "$verb" in push|fetch|ls-remote) export GIT_CONFIG_GLOBAL="{every}";; esac
exec "{two.git_program}" "$@"
""")
        checks_each = two.released_git("2.34.1", "2.34.1-ubuntu") or two.git_program
        self.programs = {name: two.program(f"contact-{at}/git", AS_CALLED + f"""case "$verb" in {'|'.join(CONTACTS)}) echo "$verb" "$@" | tr '\\n' ' ' >> "{self.log}"; echo >> "{self.log}";; esac
exec "{program}" "$@"
""") for at, (name, program) in enumerate({"the newest": two.git_program, "2.43.0": checks_none, "2.34.1": checks_each}.items())}

    def environment(self, name: str, **changed: str) -> dict[str, str]:
        return self.two.environment(ROOT, PATH=f"{self.programs[name].parent}:{self.two.path}", **changed)

    def contacts(self) -> list[str]:
        return [line for line in lines(self.log) if line.strip()]

    def forgets(self) -> None:
        self.two.as_root("sh", "-c", ': > "$1"', "sh", str(self.log))


COMMANDS = (("check",), ("check", "--tree", "staged"), ("check", "--tree", "default"), ("check", "--base", "HEAD~1"), ("status",),
            ("status", "dec"), ("brief", "DEC-1"), ("find", "dec", "first"), ("resolve", "DEC-1"), ("sync",), ("fix", "--plan"),
            ("mint", "dec", "Next"), ("system", "fetch"), ("system", "pre-commit"), ("system", "post-rewrite", "rebase"),
            ("setup", "converge"), ("draft", "start"), ("retire", "DEC-1", "--plan"))
"""Each starts its engine where none runs."""


def each_that_leaves(two: Accounts, clone: Path, env: dict[str, str], *logs: Path) -> list[str]:
    """Each of `COMMANDS` that root runs in `clone` and that leaves a line in one of `logs`, with what it left."""
    wrong = []
    for argv in COMMANDS:
        two.kill_engines()
        stdin = b"%s %s\n" % (b"1" * 40, b"2" * 40) if "post-rewrite" in argv else b""
        said = two.tessr(ROOT, clone, *argv, env=env, stdin=stdin)
        assert b"E-ENGINE-INTERNAL" not in said.err and b"Traceback" not in said.err, f"{argv}: {said}"
        if any(map(lines, logs)):
            wrong.append(f"{argv}: {[lines(log) for log in logs]}: {said}")
            for log in logs:
                two.as_root("sh", "-c", ': > "$1"', "sh", str(log))
    return wrong


def by_https(two: Accounts, remote: str, git: Path | str | None = None) -> Path:
    """The folder of a `git` whose helper for https serves `remote`, on this machine, and reaches no network."""
    helper = two.program("near/git-remote-https", f"""while read -r verb service; do
  case "$verb" in capabilities) printf 'connect\\n\\n';; connect) echo; exec git "${{service#git-}}" "{remote}";; esac
done
""")
    return two.program("https/git", f"""own=$("{git or two.git_program}" --exec-path)
if [ ! -d "{helper.parent}/core.$$" ]; then
  mkdir "{helper.parent}/core.$$" && ln -s "$own"/* "{helper.parent}/core.$$/" && ln -sf "{helper}" "{helper.parent}/core.$$/git-remote-https"
fi
"{git or two.git_program}" --exec-path="{helper.parent}/core.$$" "$@"
""").parent


def told(said) -> str:
    """What a command says, on one line."""
    return " ".join((said.out + said.err).decode("utf-8", "replace").split())


def is_refused_the_remote(two: Accounts, said, *places: Path) -> None:
    """The refusal names the repository, at one of `places`, and its owner, and never the command that trusts it."""
    text = told(said)
    assert TRUSTS not in said.out + said.err and "safe.directory" not in text, f"root is given the command that trusts it: {said}"
    place = next((one for one in map(shown, places) if f"error[E-ENGINE-UNREACHABLE]: {one}: " in text), None)
    assert place is not None, f"located at the repository, one of {places}: {said}"
    assert REFUSED in text, said
    refused(said, found=(place, str(two.user)), following=f"as {two.user}, run it in a clone that {two.user} owns")


def shown(place: Path) -> str:
    return os.fspath(place).replace("\n", "\\n")
