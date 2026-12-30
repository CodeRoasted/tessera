"""What a `next:` may print: words, and commands of one closed set (a study, ADR-26.2.24 as it could be).

A line is made of `Say` and `Run`, never of a text that holds a command. A `Run` names a `Move`, and each `Move` has its
effect. No `Move` writes the working tree, the index, the history or the object store of git: those are the reader's,
and what a line knew when it was printed may have changed when it is pasted. So the state that a pasted line leaves is
the one that a `tessr` command left, whose own guards judge the state of the time it runs."""

from __future__ import annotations

import enum
from dataclasses import dataclass


class Effect(enum.Enum):
    READS = "changes nothing"
    BRINGS = "adds what a remote holds, and moves no branch"
    PLANS = "prints what an act would do, and writes nothing"
    OWNS = "a tessr command, whose own guards judge the state at the time it runs"


class Move(enum.Enum):
    """Each command that a line may print: its words, and its effect."""

    GIT_DIFF = ("git diff", Effect.READS)
    GIT_LOG = ("git log", Effect.READS)
    GIT_SHOW = ("git show", Effect.READS)
    GIT_STATUS = ("git status", Effect.READS)
    GIT_FSCK = ("git fsck", Effect.READS)
    GIT_LS_REMOTE = ("git ls-remote", Effect.READS)
    GIT_CONFIG = ("git config --show-origin --get-all", Effect.READS)
    GIT_FETCH = ("git fetch", Effect.BRINGS)
    GIT_SET_HEAD = ("git remote set-head", Effect.BRINGS)
    CHECK = ("tessr check", Effect.READS)
    BRIEF = ("tessr brief", Effect.READS)
    FIND = ("tessr find", Effect.READS)
    STATUS = ("tessr status", Effect.READS)
    EXPLAIN = ("tessr explain", Effect.READS)
    FETCH = ("tessr system fetch", Effect.BRINGS)
    ADOPT = ("tessr adopt --plan", Effect.PLANS)
    RESET = ("tessr ledger reset --plan", Effect.PLANS)
    PURGE = ("tessr ledger purge --plan", Effect.PLANS)
    RESTORE = ("tessr ledger restore --plan", Effect.PLANS)
    CLEAR = ("tessr setup clear --plan", Effect.PLANS)
    DRAFT_STOP = ("tessr draft stop --plan", Effect.PLANS)
    INIT = ("tessr init", Effect.OWNS)
    SYNC = ("tessr sync", Effect.OWNS)
    FIX = ("tessr fix", Effect.OWNS)
    RELINK = ("tessr relink", Effect.OWNS)
    RETIRE = ("tessr retire", Effect.OWNS)
    MINT = ("tessr mint", Effect.OWNS)
    CONVERGE = ("tessr setup converge", Effect.OWNS)
    DECLARE = ("tessr setup declare", Effect.OWNS)
    DRAFT_START = ("tessr draft start", Effect.OWNS)


@dataclass(frozen=True)
class Say:
    """What the reader does or knows, in words: `text` is ours, `named` the files, branches and titles it names, each of
    which is quoted, so that none of them reads as a command."""

    text: str
    named: tuple[str, ...] = ()

    def __str__(self) -> str:
        return " ".join([self.text, *(f'"{shown(name)}"' for name in self.named)])


@dataclass(frozen=True)
class Run:
    """One command: `move`, then its operands, each quoted as one word."""

    move: Move
    operands: tuple[str, ...] = ()

    def __str__(self) -> str:
        from .errors import quoted

        dashed = ["--"] if any(word.startswith("-") for word in self.operands) else []
        return " ".join([self.move.value[0], *dashed, *(quoted(word) for word in self.operands)])


@dataclass(frozen=True)
class Line:
    """What a `next:` says: words, then one command at most, which ends it."""

    said: tuple[Say, ...] = ()
    run: Run | None = None

    def __str__(self) -> str:
        said = ", then ".join(map(str, self.said))
        if self.run is None:
            return said
        return f"{said}, then: {self.run}" if said else str(self.run)


def shown(name: str) -> str:
    return name.replace("\\", "\\\\").replace('"', '\\"')
