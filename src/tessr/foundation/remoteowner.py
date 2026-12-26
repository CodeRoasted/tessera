"""The remotes on this machine that root's `tessr` is refused (ADR-3.2.2): git would run the programs of that repository with
root's rights, whoever owns it. Git holds the rule itself, by the settings that each git of root's has (`gitio.FILES`). This
module reads the address, to name it in the refusal and to know whether root's own `safe.directory` does. Nothing in the
repository is read."""
from __future__ import annotations

import os
import re
from collections.abc import Iterator
from typing import NamedTuple
from urllib.parse import unquote_to_bytes

from . import cloneowner
from .errors import TesseraError, fail, visible
from .gitio import PROMISING, Git, Repository, promised, settings
from .opened import UNREACHABLE

_HELPER = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*::")
_SCHEME = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*://")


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
        return address if known is None else f"{known}/{rest}"
    return address


def _home_of(name: str) -> str | None:
    import pwd  # root's alone, and Windows has none

    try:
        return pwd.getpwnam(name).pw_dir
    except KeyError:
        return None


def whole(path: str, folder: str) -> str:
    """`path` from the root of the disk, as root names it: counted from `folder`, which holds no link, the `..` at its start gone
    up. A `..` after a name stays, since that name can be a link."""
    parts = [part for part in path.split("/") if part not in ("", ".")]
    if not path.startswith("/"):
        while parts and parts[0] == "..":
            folder, parts = os.path.dirname(folder), parts[1:]
        parts = [folder.strip("/"), *parts]
    return "/" + "/".join(filter(None, parts))


def _unnamed(path: str) -> str | None:
    """What root has still to name for git to open `path`: git tries it, then `<path>.git`, and root names each of the two at
    which something stands. None where it has."""
    values = [whole(value, "/") if value != "*" else value for value in cloneowner.trusting() if value == "*" or value.startswith("/")]
    tried = [one for one in (path, f"{path}.git") if os.path.lexists(one)] or [path]
    return None if "*" in values else next((one for one in tried if not {one, f"{one}/.git"} & set(values)), None)


class Contacts(NamedTuple):
    """What the configuration has a git contact beside the repository it is given: the promisor remotes of a partial clone,
    and the members of each group of remotes (`remotes.<name>`), whose name a `git fetch` takes for them all."""

    promisors: tuple[str, ...]
    groups: dict[str, list[str]]

    def beside(self, repository: str | None) -> list[str]:
        """Each remote that a git given `repository` can contact by itself, a name that is a group's after the others: what it
        holds is what a refusal names."""
        found = [*([] if repository is None else [repository]), *self.promisors]
        for name in found:  # grows as it is read: a member can be a group
            found += [member for member in self.groups.get(name.lower(), ()) if member not in found]
        return sorted((name for name in dict.fromkeys(found) if name != repository), key=lambda name: name.lower() in self.groups)


def _contacts(git: Git) -> Contacts:
    groups: dict[str, list[str]] = {}
    listed = git.run("config", "--null", "--get-regexp", rf"{PROMISING}|^remotes\.").name
    for key, value in settings(listed):
        if key.startswith("remotes."):
            groups.setdefault(key[len("remotes."):].lower(), []).extend(value.split())
    return Contacts(tuple(promised(listed)), groups)


def _paths(git: Git, args: tuple[str, ...], push: bool, repository: str, folder: str, home: str | None) -> Iterator[str]:
    """The path of each address on this machine that a git given `repository` contacts: the first `url` for a `fetch` or an
    `ls-remote`, each push address for a `push`; `args`, the settings that it is started with. None where git gives no address:
    that git may open no repository here."""
    asking = ("remote", "get-url", "--push", "--all", "--") if push else ("ls-remote", "--get-url")
    asked = git.run(*args, *asking, Repository(repository))
    if asked.returncode != 0:
        return
    told, start = asked.name, os.path.realpath(folder)
    alone = local_path(told, home)
    one = not push or alone is not None and os.path.lexists(os.path.join(start, alone))  # a line feed can be part of it
    for address in [told] if one else told.split("\n"):
        path = local_path(address, home)
        if path is not None:
            yield whole(path, start)


def refuse(git: Git, args: tuple[str, ...], push: bool, repository: str, folder: str, home: str | None, at: str) -> bool:
    """Whether the git that `git` is about to start in `folder` for `repository`, located `at`, may open one on this machine:
    root's own `safe.directory` names it, and each other that this git can contact by itself. Refused where it names none."""
    here = False
    for path in _paths(git, args, push, repository, folder, home):
        here = True
        if (unnamed := _unnamed(path)) is not None:
            raise refused(at, unnamed)
    try:
        return named_beside(git, repository, folder, home) or here
    except TesseraError:
        if here:
            raise
        return False  # git keeps from that one, and may need nothing of it


def named_beside(git: Git, repository: str | None, folder: str, home: str | None) -> bool:
    """Whether a git can contact by itself, beside `repository`, a repository on this machine that root names; refused where it
    can contact one that root does not."""
    here = False
    for name in _contacts(git).beside(repository):
        if not name or name.startswith("-") or not name.isprintable():
            continue  # git takes it for no remote's
        for path in _paths(git, (), False, name, folder, home):
            here = True
            if (unnamed := _unnamed(path)) is not None:
                raise refused(name, unnamed)
    return here


def refused(at: str, path: str) -> TesseraError:
    """The refusal of the remote `at`, at `path`. It holds no command: an agent runs what `next` says, and cannot know whom root
    trusts."""
    return fail(UNREACHABLE, at, "the remote is a folder of this machine, and git would run its programs with root's rights",
                "a remote reached by https or ssh, or a folder that root's own git configuration names", visible(path),
                "if another account can do this: run the command as that account; if root trusts each account that can write in "
                f"that folder: name it in root's {cloneowner.SETTING}")
