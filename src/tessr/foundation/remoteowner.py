"""Whose the repository on this machine is that a git of root's is about to contact (ADR-3.2.2, "Nor for a remote"): a push runs
its hooks, and the releases of git differ in whether they check its owner. So `tessr` reads the owner first, of what git would
open, however the address spells it. Nobody but root can change what was judged before git opens it."""
from __future__ import annotations

import os
import re
import stat
from collections.abc import Iterator
from typing import NamedTuple
from urllib.parse import unquote_to_bytes

from . import cloneowner
from .errors import TesseraError, fail, one_line, visible
from .gitio import PROMISING, Completed, Git, Repository, promised, settings
from .opened import ROOT, UNREACHABLE, account

_HELPER = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*::")
_SCHEME = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*://")
_TRIED = ("/.git", "", ".git/.git", ".git")
"""What git adds to the path of a repository, in its order, until one is there."""
_LINKS = 40
_BORROWED = 5
"""How many repositories, each the alternate of the one before, git reads one after another."""
_READ = 1 << 16
_FROM_SERVER = "promisor.acceptfromserverurl"
"""The addresses that a server may have git add as promisor remotes (git 2.56): `<pattern>`, or `<name>=<pattern>`."""
_BY_NETWORK = ("https://", "http://", "ssh://", "git://")


class Held(NamedTuple):
    """What another account holds: the file or the folder `path`, or, where `owner` is None, one that others than root write in."""

    path: str
    owner: int | None


class Way(NamedTuple):
    """Where a path leads, no link left in it, and the first thing on it that others than root can change."""

    path: str
    there: os.stat_result | None
    held: Held | None


def local_path(address: str, home: str | None = None) -> str | None:
    """The path that git reads in `address`, one of this machine, as git spells it: a path, `file://` with or without a host,
    either behind the name of a remote helper; None for a repository that git reaches by a network."""
    while (helper := _HELPER.match(address)) is not None:
        address = address[helper.end():]
    scheme = _SCHEME.match(address)
    if scheme is not None:
        if scheme.group() != "file://":
            return None
        _, slash, path = os.fsdecode(unquote_to_bytes(os.fsencode(address[scheme.end():]))).partition("/")
        return slash + path if slash else None
    colon, slash = address.find(":"), address.find("/")
    if not address or colon >= 0 and not 0 <= slash < colon:
        return None
    if address.startswith("~"):
        name, _, rest = address.partition("/")
        known = home if name == "~" else _home_of(name[1:])
        return None if known is None else f"{known}/{rest}"
    return address


def _home_of(name: str) -> str | None:
    import pwd  # root's alone, and Windows has none

    try:
        return pwd.getpwnam(name).pw_dir
    except KeyError:
        return None


class Trust(NamedTuple):
    """The accounts, and the groups, that count as root's: the account that owns `/` rules the machine, and is another than
    root's in a container."""

    owners: frozenset[int]
    groups: frozenset[int] = frozenset({ROOT})

    def with_owner(self, found: os.stat_result) -> Trust:
        return Trust(self.owners | {found.st_uid}, self.groups | {found.st_gid})


def _of_root() -> Trust:
    return Trust(frozenset({ROOT, os.lstat("/").st_uid}))


def way(path: str, trust: Trust) -> Way:
    """`path`, absolute, followed as the system follows it, a folder and a link at a time, for accounts that `trust` names."""
    held: Held | None = None
    at, left, links = "/", path.split("/")[::-1], 0
    there: os.stat_result | None = os.lstat("/")
    while left:
        part = left.pop()
        if part in ("", "."):
            continue
        if part == "..":
            at = os.path.dirname(at)
            there = os.lstat(at)
            continue
        within, at = there, f"{at.rstrip('/')}/{part}"
        try:
            there = os.lstat(at)
        except OSError:
            there = None
        if held is None and within is not None and _written_by_others(within, there is not None, trust):
            held = Held(os.path.dirname(at), None)
        if there is None:
            return Way(os.path.normpath("/".join([at, *left[::-1]])), None, held)
        if held is None and there.st_uid not in trust.owners:
            held = Held(at, there.st_uid)
        if stat.S_ISLNK(there.st_mode):
            links += 1
            told = os.readlink(at)
            if links > _LINKS:
                return Way(at, None, held)
            left += told.split("/")[::-1]
            at = "/" if told.startswith("/") else os.path.dirname(at)
            there = os.lstat(at)
    return Way(at, there, held)


def _written_by_others(folder: os.stat_result, held: bool, trust: Trust) -> bool:
    """Whether an account that is not root's can put another thing at a name of `folder`: in one where each can remove its own
    alone (`/tmp`), at a name that nothing holds (`held`)."""
    mode = folder.st_mode
    others = bool(mode & stat.S_IWOTH) or bool(mode & stat.S_IWGRP) and folder.st_gid not in trust.groups
    return others and not (held and mode & stat.S_ISVTX)


def _told(path: str) -> str | None:
    """What the file at `path` holds; None where no regular file is there."""
    try:
        with open(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC), "rb") as file:
            return os.fsdecode(file.read(_READ)) if stat.S_ISREG(os.fstat(file.fileno()).st_mode) else None
    except OSError:
        return None


def _git_dir(path: str, trust: Trust) -> tuple[str, Way]:
    """The git directory that git opens for a repository at `path`, and the way to it, with what others than root can change on it
    or put where git looks first; that of `path` where git finds none."""
    held: Held | None = None
    for added in _TRIED:
        found = way(path.rstrip("/") + added, trust)
        held = held or found.held
        if found.there is None:
            continue
        if stat.S_ISREG(found.there.st_mode) and found.there.st_uid in trust.owners and held is None:
            told = (_told(found.path) or "").partition("gitdir: ")[2].rstrip("\r\n")
            led = way(os.path.join(os.path.dirname(found.path), told), trust)
            return led.path, led
        if stat.S_ISREG(found.there.st_mode) or os.path.lexists(f"{found.path}/HEAD"):
            return found.path, found._replace(held=held)
    found = way(path, trust)
    return found.path, found._replace(held=held)


def _parts(folder: str) -> Iterator[str]:
    """What chooses the programs that git runs in the git directory `folder`: the directory that it shares, its settings and
    its hooks."""
    shared = _told(f"{folder}/commondir")
    common = folder if shared is None else os.path.join(folder, shared.rstrip("\r\n"))
    yield from (common, f"{common}/config", f"{common}/hooks", f"{common}/objects")
    try:
        yield from (f"{common}/hooks/{name}" for name in sorted(os.listdir(f"{common}/hooks")) if not name.endswith(".sample"))
    except OSError:
        return


def _owned(path: str, trust: Trust) -> Held | None:
    """What another account holds on the way to `path`, or `path` itself."""
    found = way(path, trust)
    if found.held is not None or found.there is None or found.there.st_uid in trust.owners:
        return found.held
    return Held(found.path, found.there.st_uid)


def _of_others(folder: str, there: Way, trust: Trust) -> Held | None:
    """What another account holds of the git directory `folder`, or on the way to it."""
    if there.there is not None and there.there.st_uid not in trust.owners:
        return Held(folder, there.there.st_uid)
    if there.held is not None or there.there is None:
        return there.held
    return next((held for part in _parts(folder) if (held := _owned(part, trust)) is not None), None)


def _alternates(objects: str) -> list[str]:
    """The folders of objects that `objects` borrows from."""
    found = []
    for line in (_told(f"{objects}/info/alternates") or "").split("\n"):
        if line and not line.startswith("#"):
            found.append(os.path.join(os.path.realpath(objects), line.strip('"')))
    return found


def _trusted(folder: str, there: Way, trust: Trust) -> Trust:
    """`trust` with the owner of the repository `folder`, where root's own `safe.directory` names it."""
    names = dict.fromkeys((folder, folder.removesuffix("/.git")))
    return trust.with_owner(there.there) if there.there is not None and any(map(cloneowner.named, names)) else trust


def judge(path: str) -> None:
    """Refuse the repository at `path`, absolute, where another account owns it, or can put another in its place, and each
    repository that it borrows objects from."""
    trust = _of_root()
    folder, there = _git_dir(path, trust)
    held = _of_others(folder, there, trust)
    if held is not None:
        trust = _trusted(folder, there, trust)
        held = _of_others(*_git_dir(path, trust), trust)
    if held is not None:
        raise refused(folder, held)
    if there.there is not None:
        judge_borrowed(f"{next(_parts(folder))}/objects", trust)


def judge_borrowed(objects: str, trust: Trust | None = None, depth: int = _BORROWED) -> None:
    """Refuse where `objects`, a folder of root's, borrows from a repository that another account holds: git starts one there."""
    trust = trust or _of_root()
    for borrowed in _alternates(objects) if depth else ():
        found = way(borrowed, trust)
        if found.there is None and found.held is None:
            continue
        folder = os.path.dirname(found.path)
        there = way(folder, trust)
        held = _owned(borrowed, trust) or _of_others(folder, there, trust)
        if held is not None:
            own = _trusted(folder, there, trust)
            held = _owned(borrowed, own) or _of_others(folder, way(folder, own), own)
        if held is not None:
            raise refused(folder, held)
        judge_borrowed(found.path, trust, depth - 1)


def refused(folder: str, held: Held) -> TesseraError:
    """The refusal of the repository `folder`. No line gives root the command that trusts it (ADR-3.2.2)."""
    if held.owner is None:
        found, following = f"{visible(held.path)}, where another account can write", "run it as an account that is not root"
    else:
        who = account(held.owner)
        found, following = f"{visible(held.path)}, which belongs to {who}", f"as {who}, run it in a clone that {who} owns"
    return fail(UNREACHABLE, folder, cloneowner.FOREIGN_REMOTE, cloneowner.OWN_REMOTE, found, following)


class Contacts(NamedTuple):
    """What the configuration has a git contact beside the repository it is given: the promisor remotes of a partial clone,
    and the members of each group of remotes (`remotes.<name>`), whose name a `git fetch` takes for them all."""

    promisors: tuple[str, ...]
    groups: dict[str, list[str]]

    def of(self, repository: str) -> list[str]:
        """`repository`, and each remote that a git given its name contacts for it."""
        found = [repository]
        for name in found:  # grows as it is read: a member can be a group
            found += [member for member in self.groups.get(name.lower(), ()) if member not in found]
        return found


def contacts(git: Git) -> Contacts:
    """What the configuration that `git` reads has a git contact by itself."""
    listed = git.run("config", "--null", "--get-regexp", rf"{PROMISING}|^remotes\.|^{re.escape(_FROM_SERVER)}$")
    if listed.returncode not in (0, 1):
        raise _untold("git config", listed)
    groups: dict[str, list[str]] = {}
    for key, value in settings(listed.name):
        if key == _FROM_SERVER and not (value.partition("=")[2] or value).lower().startswith(_BY_NETWORK):
            raise _no_address("promisor.acceptFromServerUrl", f"{value}, by which a server chooses a repository of this machine")
        if key.startswith("remotes."):
            groups.setdefault(key[len("remotes."):].lower(), []).extend(dict.fromkeys(value.split()))
    return Contacts(tuple(promised(listed.name)), groups)


def _untold(asked: str, said: Completed) -> TesseraError:
    words = one_line(said.stderr.decode("utf-8", "replace").strip()) or f"exit status {said.returncode}"
    return _no_address(asked, words)


def _no_address(asked: str, found: str) -> TesseraError:
    return fail(UNREACHABLE, asked, "git does not say which repository it would contact, so its owner is not known",
                "the address of the remote", found, "repair the remote's address in git's configuration, then run the command again")


def refuse(git: Git, args: tuple[str, ...], subcommand: str, repository: str, folder: str, home: str | None,
           known: Contacts) -> None:
    """Refuse before `git`, which starts in `folder`, runs `subcommand` on `repository`, by the addresses that it contacts: the
    first `url` for a `fetch` or an `ls-remote`, each push address for a `push`, and so for each remote that `known` adds;
    `args`, the settings it is started with. Git itself gives the addresses, its `insteadOf` rules applied, and starts
    nothing for it."""
    several = subcommand == "push"
    asking = ("remote", "get-url", "--push", "--all", "--") if several else ("ls-remote", "--get-url")
    for name in known.of(repository):
        if not name or name.startswith("-") or not name.isprintable():
            raise _no_address(name, "a name that git takes for no remote's")
        asked = git.run(*args, *asking, Repository(name))
        if asked.returncode != 0:
            raise _untold(name, asked)
        for address in _addresses(os.fsdecode(asked.stdout).removesuffix("\n"), several, folder, home):
            path = local_path(address, home)
            if path is not None:
                judge(os.path.join(folder, path))


def _addresses(told: str, several: bool, folder: str, home: str | None) -> list[str]:
    """The addresses that git wrote in `told`, one on a line, as they are. One that holds a line feed cannot be told from two: the
    whole is one where something is there, else each run of lines is judged."""
    lines = told.split("\n")
    whole = local_path(told, home)
    if not several or len(lines) == 1 or whole is not None and os.path.lexists(os.path.join(folder, whole)):
        return [told]
    return ["\n".join(lines[start:end]) for start in range(len(lines)) for end in range(len(lines), start, -1)]
