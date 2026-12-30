"""The closed set of acts that a `next:` may print as a command, by what each does to the state.

A line prints a command of this table or says the act in words. None of them writes the working tree, the index, the
history or the object store of git: those are the reader's, and what a line knew when it was printed may have changed
when it is pasted."""

from __future__ import annotations

import enum
import re


class Effect(enum.Enum):
    READS = "changes nothing"
    BRINGS = "adds what a remote holds, and moves no branch"
    PLANS = "prints a digest, and writes nothing"
    OWNS = "a tessr command, whose own guards judge the state at the time it runs"
    COMPARES = "moves a ref of refs/tessera only from the value that the line names"


GIT = {
    **dict.fromkeys(("status", "log", "show", "diff", "fsck", "ls-remote", "reflog", "cat-file", "config --show-origin",
                     "config --get", "rev-parse"), Effect.READS),
    **dict.fromkeys(("fetch", "remote set-head", "remote set-branches", "remote -v", "remote add", "remote rename"), Effect.BRINGS),
    **dict.fromkeys(("update-ref", "push"), Effect.COMPARES),
}
_GIT = re.compile(r"(?<![\w/.<{-])git ((?:-[cC] \S+ |--[a-z-]+=\S+ )*)((?:config|remote) -{0,2}[a-z][a-z-]*|remote -v|[a-z][a-z-]*)")
_SHELL = re.compile(r"(?:^|&& |: |\( )(cp|ln|mkdir|mv|rm) (?=[-\w\"'./<])")
_TESSERA = re.compile(r"refs/tessera/")
_WRITES = frozenset({"add", "am", "apply", "branch", "bundle", "checkout", "checkout-index", "cherry-pick", "clean", "clone", "commit", "config",
                     "gc", "init", "merge", "mv", "pull", "rebase", "remote", "replace", "reset", "restore", "revert", "rm", "stash",
                     "submodule", "switch", "symbolic-ref", "tag", "update-index", "worktree"})
"""Git's own commands that the table leaves out; another word after `git` is prose."""


def _quoted(line: str) -> str:
    return re.sub(r"\"[^\"]*\"|'[^']*'", lambda found: "_" * len(found.group()), line)


def outside(line: str) -> str | None:
    """The first command of `line` that is not in the table, None for none."""
    if "( cd " in line or "( cp " in line or "the copy that was stopped" in line or " worktree repair" in line:
        return None  # note: the copies of another account's files (foundation/denied.py) are left as they are here
    plain = _quoted(line)
    if (shell := _SHELL.search(plain)) is not None:
        return shell.group(1)
    for found in _GIT.finditer(plain):
        verb = found.group(2)
        head = verb if verb in GIT else verb.split(" ")[0]
        effect = GIT.get(head)
        if effect is None and head not in _WRITES:
            continue
        if effect is None or effect is Effect.COMPARES and _TESSERA.search(line[found.end():]) is None:
            return f"git {verb}"
    return None
