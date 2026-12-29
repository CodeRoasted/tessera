"""A Ledger that is gone from where its counters live, and that a person may put back (ADR-2.2, *A Ledger is put back on
the same word*, AC-627).

No refusal prints the push: from a clone that was behind it would give the numbers after its head again. The refusal
names the command that asks, and the question names the last number this clone saw."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..config.config import DesiredState
from ..foundation.errors import in_next, operand, visible
from ..foundation.gitio import Git, stripped
from . import ledger, moves
from .forks import holder_next

ASKS = "tessr setup converge"
ASKS_DRAFTING = "tessr draft stop --plan"
ANSWERS = "Only the owner of these numbers answers: an agent stops and asks its user. [y/N]"


@dataclass(frozen=True)
class Absent:
    """The Ledger `registry` that is gone, and `head`, the newest commit of it this clone holds, at `counter`."""

    registry: str
    head: str
    counter: int

    @property
    def word(self) -> str:
        """What a `y` speaks for: this Ledger at this head, and no other."""
        return f"{self.registry}@{self.head}"


def asking_command(git: Git, state: DesiredState) -> str:
    """The command that asks at a terminal: in a tree that drafts, which refuses `tessr setup converge`, the validation's
    plan."""
    drafts = moves.VALIDATING.get() or moves.worktree_drafting(git, moves.drafting_policy(git, state)).on
    return ASKS_DRAFTING if drafts else ASKS


def held_elsewhere(git: Git, state: DesiredState, registry: str) -> str | None:
    """In Local mode, the first remote, in name order, whose view in this clone still holds the Ledger; None in Remote
    mode, and when none does."""
    if not state.local_mode:
        return None
    ends = f"/{registry}"
    held = sorted(name[len(ledger.FETCHED_PREFIX):-len(ends)] for name, oid in git.refs(ledger.FETCHED_PREFIX).items()
                  if name.endswith(ends) and not ledger.copies(git, {registry: oid}))
    return held[0] if held else None


def gone_next(git: Git, state: DesiredState, registry: str, act: str | None = None) -> str:
    """The `next:` of a Ledger that is gone with nothing recording its end: `act` where git pruned the head this clone
    saw, else the command that asks. A remote that holds none may be a fork, so the route out of one comes first. A clone
    of a remote set to Local mode fetches the remote's own head, which its mark may be behind."""
    remote = held_elsewhere(git, state, registry)
    if remote is not None:
        ref = ledger.ledger_ref(registry)
        return f"git fetch {operand(remote)} {ref}:{ref}"
    if state.local_mode:
        return act if act is not None else \
            f"the owner of these numbers puts it back at a terminal: {asking_command(git, state)}"
    route = holder_next(git, state, ledger.ledger_ref(registry)) or "tessr explain E-ALLOC-ABSENT"
    if act is not None:
        return f"if {in_next(state.remote, 'the remote')} is a fork or a copy: {route}; if its ledger was deleted: {act}"
    return (f"if {in_next(state.remote, 'the remote')} is a fork or a copy: {route}; if its ledger was deleted, the owner of these "
            f"numbers puts it back at a terminal: {asking_command(git, state)}")


def question(git: Git, state: DesiredState, absent: Sequence[Absent]) -> str:
    """What a terminal is asked before `absent` are put back, in one line."""
    several = len(absent) > 1
    keys = ", ".join(item.registry for item in absent)
    seen = [_last(git, state, item) for item in absent]
    last = seen[0] if not several else f"{', '.join(seen[:-1])}, and {seen[-1]}"
    reset = (f"answer no and start above it, which takes its number from each entry whose document states none: tessr "
             f"ledger reset {'<registry>' if several else keys} --floor <a number above it> --plan")
    held = f"the {'ledgers' if several else 'ledger'} of {keys}, which this clone saw up to {last}"
    again = f"Put {'them' if several else 'it'} back as this clone saw {'them' if several else 'it'}?"
    if state.local_mode:
        return visible(f"this clone no longer holds {held}. {again} If a later number was given, {reset}. {ANSWERS}")
    url = stripped(git.check("remote", "get-url", "--", state.remote).text.strip())
    return visible(f"{state.remote} ({url}) no longer holds {held}. {again} Answer no in a fork or a copy, or where another "
            f"clone saw a later number, as {ASKS} --plan prints it there: put it back from that clone. If the clone that "
            f"saw the last number is gone, {reset}. {ANSWERS}")


def _last(git: Git, state: DesiredState, absent: Absent) -> str:
    """The last number of `absent`, and the day it was given where a row holds it."""
    head = ledger.read_head(git, absent.head)
    prefixes = {key: registry.prefix for key, registry in state.registries.items()}
    if state.names is not None:
        prefixes[state.names.key] = state.names.prefix
    prefix = prefixes.get(absent.registry) or (head.prefixes[-1] if head is not None and head.prefixes else absent.registry)
    day = dict(head.granted).get(absent.counter) if head is not None else None
    return f"{prefix}-{absent.counter}" + (f", given on {day}" if day is not None else "")
