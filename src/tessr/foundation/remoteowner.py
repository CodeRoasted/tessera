"""The remotes on this machine that root's `tessr` is refused (ADR-3.2.2): git would run the programs of that repository with
root's rights, whoever owns it. Git holds the rule itself, by the protocols that each git of root's may use (`gitio.PROTOCOLS`). This
module reads the address, to name it in the refusal and to know whether root's own `safe.directory` does. Nothing in the
repository is read."""
from __future__ import annotations

import os
import re
import shlex
from collections.abc import Iterator
from typing import Any, NamedTuple
from urllib.parse import unquote_to_bytes

from . import cloneowner
from .errors import Diagnostic, TesseraError, fail, in_next, visible
from .gitio import FILE, PROMISING, Git, Repository, promised, settings
from .opened import UNREACHABLE, owner_s

_HELPER = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*::")
_BLANKS = re.compile("[ \t\n]+")
"""What git takes between two members of a group."""
_SCHEME = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.-]*://")


def local_path(address: str, home: str | None = None) -> str | None:
    """The path that git reads in `address`, one of this machine, as git spells it: a path, or `file://` with or without a
    host; None for a repository that git reaches by a network, or by a remote helper, which root's git starts none of."""
    if _HELPER.match(address) is not None:
        return None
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
    asked = git.run("config", "--null", "--get-regexp", rf"{PROMISING}|^remotes\.")
    if asked.returncode not in (0, 1):  # 1: there is none
        raise untold("git's configuration", asked.stderr.decode("utf-8", "replace").strip() or f"exit status {asked.returncode}")
    groups: dict[str, list[str]] = {}
    for key, value in settings(asked.name):
        if key.startswith("remotes."):
            groups.setdefault(key[len("remotes."):].lower(), []).extend(filter(None, _BLANKS.split(value)))
    return Contacts(tuple(promised(asked.name)), groups)


def _paths(git: Git, args: tuple[str, ...], push: bool, repository: str, folder: str, home: str | None) -> list[str] | None:
    """The path of each address on this machine that a git given `repository` contacts: the first `url` for a `fetch` or an
    `ls-remote`, each push address for a `push`; `args`, the settings that it is started with. None where git gives no address:
    that git may open no repository here."""
    told, start = _addresses(git, args, push, repository, folder, home), os.path.realpath(folder)
    return None if told is None else [whole(path, start) for address in told if (path := local_path(address, home)) is not None]


def _addresses(git: Git, args: tuple[str, ...], push: bool, repository: str, folder: str, home: str | None) -> list[str] | None:
    asking = ("remote", "get-url", "--push", "--all", "--") if push else ("ls-remote", "--get-url")
    asked = git.run(*args, *asking, Repository(repository))
    if asked.returncode != 0:
        return None
    told = asked.name
    alone = local_path(told, home)
    one = not push or alone is not None and os.path.lexists(os.path.join(os.path.realpath(folder), alone))  # a line feed can be part of it
    return [told] if one else told.split("\n")


def refuse(git: Git, args: tuple[str, ...], push: bool, repository: str, folder: str, home: str | None, at: str) -> bool:
    """Whether the git that `git` is about to start in `folder` for `repository`, located `at`, may open one on this machine:
    root's own `safe.directory` names it, and each other that this git can contact by itself. Refused where it names none."""
    paths = _paths(git, args, push, repository, folder, home)
    if paths is None:
        return False
    for path in paths:
        if (unnamed := _unnamed(path)) is not None:
            raise refused(at, unnamed)
    try:
        return named_beside(git, repository, folder, home) or bool(paths)
    except TesseraError:
        if paths:
            raise
        return False  # git keeps from that one, and may need nothing of it


def named_beside(git: Git, repository: str | None, folder: str, home: str | None) -> bool:
    """Whether a git can contact by itself, beside `repository`, a repository on this machine that root names; refused where it
    can contact one that root does not, and where git does not tell which."""
    here = False
    for name in _contacts(git).beside(repository):
        if not name:
            continue  # git contacts none
        paths = None if name.startswith("-") else _paths(git, (), False, name, folder, home)
        if paths is None:
            raise no_address(name)
        for path in paths:
            here = True
            if (unnamed := _unnamed(path)) is not None:
                raise refused(name, unnamed)
    return here


class Unserved(TesseraError):
    """The refusal of a remote whose `next` speaks of what `found` names; `named` says the same where it stands alone."""

    def __init__(self, refusal: Diagnostic, by: str):
        super().__init__(refusal)
        self.named = f"root is refused the remote {in_next(refusal.location, 'named in its configuration')}, {by}: {refusal.next}"


def untold(at: str, found: str, following: str = "correct git's configuration, then run the command again") -> TesseraError:
    """The refusal of a git that could contact, beside its remote, another that git fails to tell."""
    return fail(UNREACHABLE, at, "git does not say which repository it would contact", "the address of each remote", visible(found),
                following)


def no_address(remote: str) -> TesseraError:
    """The refusal of the remote `remote`, of which git gives no address."""
    return untold(remote, "no address of this remote",
                  f"correct {in_next(f'remote.{remote}.url', 'the address of this remote')} in git's configuration, which holds "
                  "its address, then run the command again")


def refused_protocol(at: str, said: str) -> TesseraError:
    return Unserved(Diagnostic(
        UNREACHABLE, at, "root's command contacts a remote by https, http, ssh or git's own protocol alone",
        "a remote reached by https or ssh", visible(said),
        "if another account can do this: run the command as that account; else give this remote an address of https or ssh"),
        f"by {in_next(said, 'the protocol of its address')}")


def refused(at: str, path: str) -> TesseraError:
    """The refusal of the remote `at`, at `path`. It holds no command: an agent runs what `next` says, and cannot know whom root
    trusts."""
    return Unserved(Diagnostic(
        UNREACHABLE, at, "the remote is a folder of this machine, and git would run its programs with root's rights",
        "a remote reached by https or ssh, or a folder that root's own git configuration names", visible(path),
        "if another account can do this: run the command as that account; if root trusts each account that can write in "
        f"that folder: name it in root's {cloneowner.SETTING}"),
        f"at {in_next(path, 'the folder that its address names')}")


# -- what root is given to be typed ----------------------------------------------------------------------------------------

COMMAND_FIELDS = frozenset({"next", "undo", "command", "unshallow", "behind_next", "form_next", "ends", "renumber", "rename"})
"""The fields of an answer that hold what its reader is to type, as one line or a list of them."""
UNSHALLOW = "git fetch --unshallow"
"""What a door gives for a node whose text is in the history that a shallow clone lacks."""
_WORD = re.compile(r"""(?:[^\s'"]*=)?(?:'[^']*'|"(?:\\.|[^"\\])*")+\S*|\S+""")
_VALUED = frozenset({"-c", "-C"})
_CONTACTING = frozenset({"fetch", "pull", "push", "ls-remote"})
_READING_NONE = frozenset({"config", "init", "remote", "version"})
"""The subcommands that need no object of the clone, those that repair its configuration among them."""
_ENDS = frozenset({"&&", "||", "|", "<", ">"})


def _gits(line: str) -> Iterator[list[str]]:
    """The words of each git command of `line`, its subcommand first."""
    words = _WORD.findall(line)
    for at, word in enumerate(words):
        if word.lstrip("($") == "git" and (found := _command(words[at + 1:])):
            yield found


def contacts(line: str) -> Iterator[tuple[bool, str | None]]:
    """Each contact with a remote that a git of `line` is asked for: whether it pushes, and the remote it is given, None for
    git's own choice. One to be filled in, such as `<remote>`, is none yet."""
    for verb, *rest in _gits(line):
        if verb == "remote" and rest[:1] == ["set-head"] and {"--auto", "-a"} & set(rest):
            verb, rest = "ls-remote", rest[1:]
        given = next((one for one in rest if not one.startswith("-")), None)
        if verb in _CONTACTING and not (given or "").startswith("<"):
            yield verb == "push", given


def reads_objects(line: str) -> bool:
    """Whether a git of `line` can need an object, which it fetches from a promisor by itself where the clone lacks it."""
    return any(verb not in _READING_NONE for verb, *_ in _gits(line))


def _command(words: list[str]) -> list[str]:
    """The words of the git command that `words` start with, its subcommand first."""
    found: list[str] = []
    valued = False
    for word in words:
        if word in _ENDS:
            break
        bare = word.rstrip(";),")
        if valued:
            valued = False
        elif found or not bare.startswith("-"):
            found.append(_read(bare))
        else:
            valued = bare in _VALUED
        if bare != word:
            break
    return found


def _read(word: str) -> str:
    try:
        return "".join(shlex.split(word))
    except ValueError:
        return word


class Lines:
    """What root is given to be typed in the clone of `git`, each remote judged once."""

    def __init__(self, git: Git):
        self.git = git
        self.judged: dict[tuple[bool, str | None], str | None] = {}

    def given(self, line: str) -> str:
        """`line`, or in its place the words of the refusal that root's `tessr` meets at a remote that `line` contacts. What the
        clone's owner is to run contacts none as root."""
        if "git" not in line or line.startswith(owner_s()):
            return line
        for push, remote in contacts(line):
            for one in (self._chosen() if remote is None else [remote]):
                words = self.instead(push, one)
                if words is not None:
                    return words
        return (self.instead(False, None) if reads_objects(line) else None) or line

    def instead(self, push: bool, remote: str | None) -> str | None:
        """The `next:` of the refusal of root's `tessr` at `remote`, and at each other that git contacts by itself beside it, which
        names the one refused (`Unserved`); None where it is served."""
        if (push, remote) not in self.judged:
            try:
                self._refuse(push, remote)
                self.judged[push, remote] = None
            except TesseraError as refusal:
                self.judged[push, remote] = refusal.named if isinstance(refusal, Unserved) else refusal.diagnostics[0].next
        return self.judged[push, remote]

    def _refuse(self, push: bool, remote: str | None) -> None:
        git, folder, home = self.git, str(self.git.worktree), self.git.environment.variables.get("HOME")
        if remote is not None:
            self._refuse_protocol(push, remote)
            refuse(git, (), push, remote, folder, home, remote)
        named_beside(git, remote, folder, home)
        for name in filter(None, _contacts(git).beside(remote)):
            self._refuse_protocol(False, name)

    def _refuse_protocol(self, push: bool, remote: str) -> None:
        home = self.git.environment.variables.get("HOME")
        addresses = _addresses(self.git, (), push, remote, str(self.git.worktree), home)
        if addresses is None:
            raise no_address(remote)
        for address in addresses:
            name = _protocol(address, home)
            if name not in FILE and name not in self.git.root_s_protocols():
                raise refused_protocol(remote, name)

    def _chosen(self) -> list[str]:
        """The remote that git takes where it is given none: that of the branch, else `origin`; every one where neither is."""
        branch = self.git.run("symbolic-ref", "--quiet", "--short", "HEAD").text.strip()
        asked = self.git.run("config", "--get", f"branch.{branch}.remote").text.strip() if branch else ""
        remotes = [str(name) for name in self.git.remotes()]
        return [asked] if asked else ["origin"] if "origin" in remotes else remotes

    def answered(self, answer: Any, field: str = "") -> Any:
        """`answer`, an engine's, each line that it holds to be typed as `given` gives it."""
        if isinstance(answer, str):
            return self.given(answer) if field in COMMAND_FIELDS else answer
        if isinstance(answer, list):
            return [self.answered(item, field) for item in answer]
        if not isinstance(answer, dict):
            return answer
        held = {key: self.answered(value, key) for key, value in answer.items()}
        if field == "node" and "text" in held and held["text"] is None and "text_absent" not in held:
            words = self.given(UNSHALLOW)
            return held if words == UNSHALLOW else {**held, "next": words}
        return held


def _protocol(address: str, home: str | None) -> str:
    """The protocol by which git reaches `address`, as `GIT_ALLOW_PROTOCOL` names it."""
    if (helper := _HELPER.match(address)) is not None:
        return helper.group()[:-2]
    scheme = _SCHEME.match(address)
    if scheme is not None:
        name = scheme.group()[:-3]
        return "ssh" if name in ("git+ssh", "ssh+git") else name
    return "ssh" if local_path(address, home) is None else "file"
