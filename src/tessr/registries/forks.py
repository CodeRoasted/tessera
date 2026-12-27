"""The way from a fork's remote to the one that holds the ledgers (ADR-2.2, *A missing Ledger is refused*)."""

from __future__ import annotations

from ..config.config import ASK_SECONDS, DesiredState
from ..foundation.errors import operand
from ..foundation.gitio import Git

ABSENT_URL = "<the URL of the repository you forked>"
"""The placeholder of `E-ALLOC-ABSENT`'s `next:` for the remote that holds the ledgers (ADR-2.2), which no record of the
clone names."""


def holder_next(git: Git, state: DesiredState, *refs: str) -> str | None:
    """The `next:` that makes the remote of this clone holding a Ledger of `refs` the allocator's, None when none holds
    one: one bounded `ls-remote` per other remote in name order (`Git.remotes`, which skips a name that fails the check),
    a remote that does not answer passed over."""
    for other in git.remotes():
        if other == state.remote:
            continue
        answered = git.run_within(ASK_SECONDS, "ls-remote", other, *refs)
        if answered is not None and answered.returncode == 0 and any(
                line.partition("\t")[2] in refs for line in answered.lines):
            return f"git remote rename {operand(state.remote)} fork && git remote rename {operand(other)} {operand(state.remote)} && tessr system fetch"
    return None


def forked_next(remote: str) -> str:
    remote = operand(remote)
    return (f"git remote rename {remote} fork && git remote add {remote} {ABSENT_URL} && git fetch {remote} && "
            f"git remote set-head {remote} --auto && tessr system fetch")
