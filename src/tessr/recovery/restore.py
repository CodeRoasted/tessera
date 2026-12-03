"""`tessr ledger restore` (ADR-34.2.3): an ending returned to the same holder.

A retirement or a release ends something; a restore returns it, by one Ledger commit, to the holder the Ledger always
recorded: a retired Entry of a Registry of numbered documents is active again with its number, locator, blob and grant
day, its successor removed; a retired global entry returns with each name its retirement retired; a retired or released
name returns to the Entry it was always bound to, with that Entry when it is retired. Nothing here names another
holder: the command takes no operand that names a file, a number or an Entry to bind to.

This module reads one Ledger head and decides what a restore of it would write (`Restoring`), refusing
`E-RESTORE-STATE` where nothing can be returned. What the working tree and the default branch's tree decide
(`E-RESTORE-UNBOUND`, `E-RESTORE-TREE`, the spans a name cites again, and whether a name is restored at once) is the
service's, which reads those trees; the plan's digest is `digest_of`, as a reset's (UG-18.1 R2)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from ..config.config import GlobalRegistry, Registry
from ..foundation.errors import TesseraError, fail, quoted
from ..foundation.gitio import Git
from ..registries import ledger
from ..registries.drafted import names_retired_with
from ..registries.ledger import ACTIVE, RELEASED, REMOVED, RETIRED, Act, LedgerHead, NameBinding, Row

DIGEST_NEXT = "--digest <its digest>"


@dataclass(frozen=True)
class Restoring:
    """What one restore returns, read from the Ledger head `head`: the Entry `number`, whether its row returns
    (`entry`, the row's state before as `entry_from`), each name it returns with the state each held (`names`, in the
    names record's order), the successors it removes (the Entry's, an address, when its row returns; the name's
    asked for, a name; each None when none is recorded), and the act it undoes (`undoes`, None when no commit of the
    chain records it)."""

    registry: Registry | GlobalRegistry
    head: LedgerHead
    number: int
    entry: bool
    entry_from: str
    names: tuple[tuple[str, str], ...]
    successor: str | None
    name_successor: str | None
    undoes: Act | None
    asked: str | None
    """The name `--name` asked for, None for a restore by the Entry's id."""

    @property
    def entry_id(self) -> str:
        return self.registry.entry_id(self.number)

    @property
    def signed(self) -> bool:
        """Whether the commit changes the names record, so its author is its signer (ADR-23.2.4)."""
        return bool(self.names)

    def rows(self) -> list[Row]:
        """The Ledger's table once the restore is made: the Entry's row active, its locator, blob and grant day kept."""
        if not self.entry:
            return list(self.head.rows)
        return ledger.with_rows(self.head, [replace(self.head.row(self.number), state=ACTIVE)])

    def superseded(self) -> ledger.Superseded:
        """The Ledger's successors once the restore is made: none for a returned Entry, since an active Entry has
        none."""
        return ledger.without_successor(self.head.superseded, self.number) if self.entry else self.head.superseded

    def bindings(self, default_declares: frozenset[str]) -> tuple[NameBinding, ...] | None:
        """The names record once the restore is made, None when it changes none: each returned name active, its
        successor removed, and the state it was restored from kept while the default branch's tree does not declare
        it (`default_declares`), so that a tree that declares it neither reads it as before (ADR-34.2.3)."""
        if not self.names:
            return None
        return ledger.with_names(self.head.names, [
            NameBinding(name, self.number, ACTIVE, "", "" if name in default_declares else was)
            for name, was in self.names])

    def op(self) -> str:
        """The `op` lines: `restore <n>` for a returned Entry, then one `restore-name <n> <name>` per name, in the
        names record's order (ADR-34.2.3)."""
        return (ledger.restore_op(self.number) if self.entry else "") + ledger.restore_name_op(
            self.number, [name for name, _ in self.names])

    def headline(self) -> str:
        """The commit message's first line: `Restore <id>`, or `Restore "<name>" of <id>` for a name asked for."""
        return f'Restore "{self.asked}" of {self.entry_id}' if self.asked is not None else f"Restore {self.entry_id}"


_RETIRE = re.compile(r"retire ([1-9][0-9]*)(?: .*)?")


def _retired_by(number: int):
    return lambda line: (found := _RETIRE.fullmatch(line)) is not None and int(found[1]) == number


def _ended_name(number: int, name: str):
    return lambda line: line in (f"retire-name {number} {name}", f"release-name {number} {name}")


def _state_refusal(where: str, message: str, found: str, next_action: str) -> TesseraError:
    return fail("E-RESTORE-STATE", where, message, "a retired entry, or a retired or released name", found,
                next_action)


def of_entry(git: Git, registry: Registry | GlobalRegistry, head: LedgerHead | None, number: int,
             names_key: str | None, drafted: bool = False) -> Restoring:
    """The restore of entry `number` by its id, read from `head` (ADR-34.2.3), or `E-RESTORE-STATE`: a number the
    Ledger never granted, an active Entry, a Released or a removed number (a reset gave a Released number's document
    up for adoption under another number, so restoring it could leave one document under two numbers); and for a
    global entry (`names_key`, the Global registry's key), one whose retirement retired no name, as the one an epoch
    retires, whose `next:` restores one of its names. A global entry returns with each name the commit that retired
    it retired, that is retired still: a name an act of its own retired or released stays as it is; those names are
    read from the head's acts where they record the retirement (`drafted.names_retired_with`). `drafted`: the head
    holds a tree's drafted acts applied, the retirement among them, so no commit records the act it undoes."""
    entry_id = registry.entry_id(number)
    row = head.row(number) if head is not None else None
    if row is None:
        raise _state_refusal(entry_id, f"{entry_id} was never granted", "the number never granted",
                             f"nothing to restore; to list the numbers granted: tessr status {registry.key}")
    if row.state == ACTIVE:
        raise _state_refusal(entry_id, f"{entry_id} is active: nothing to restore", f"{entry_id} active",
                             f"nothing to restore; to read it: tessr resolve {entry_id}")
    if row.state in (RELEASED, REMOVED):
        raise _state_refusal(entry_id, f"{entry_id} is a {row.state} number, never returned", f"{entry_id} {row.state}",
                             "a released or removed number is never returned, since its document may stand under "
                             f"another number; to read it: tessr resolve {entry_id}")
    undoes = None if drafted else ledger.last_act(git, head.commit, _retired_by(number))
    names: tuple[tuple[str, str], ...] = ()
    if names_key is not None:
        from_acts = names_retired_with(head, number)
        retired = set(from_acts) if from_acts is not None else {
            line.split(" ", 2)[2] for line in (undoes.op if undoes is not None else ())
            if line.startswith(f"retire-name {number} ")}
        names = tuple((bound.name, RETIRED) for bound in head.names
                      if bound.number == number and bound.name in retired and bound.state == RETIRED)
        if not names:
            ended = [bound.name for bound in head.names if bound.number == number]
            raise _state_refusal(entry_id, f"{entry_id} was retired with no name of its own: its names were ended "
                                 "by acts of their own", f"{entry_id} retired, its retirement retiring no name",
                                 f"restore one of its names, and {entry_id} returns with it: tessr ledger restore "
                                 f"--name {quoted(ended[0] if ended else '<name>')} --plan")
    return Restoring(registry, head, number, True, RETIRED, names, head.successor(number), None, undoes, None)


def of_name(git: Git, registry: GlobalRegistry, head: LedgerHead | None, name: str, drafted: bool = False) -> Restoring:
    """The restore of the retired or released name `name`, read from `head` (ADR-34.2.3), or `E-RESTORE-STATE`: a name
    the Ledger never bound, or an active one. It returns to the Entry it was always bound to, with that Entry when the
    Entry is retired, so that an active name is never left on a retired Entry; its own successor is removed.
    `drafted`: the name's last act is a tree's drafted act, which no commit records."""
    bound = head.binding(name) if head is not None else None
    where = f"{registry.key}#{name}"
    if bound is None:
        raise _state_refusal(where, f'no ledger act bound the name "{name}"', f'"{name}" never bound',
                             f"nothing to restore; to list the names and their states: tessr status {registry.key}")
    if bound.state == ACTIVE:
        raise _state_refusal(where, f'"{name}" is active: nothing to restore', f'"{name}" active',
                             f"nothing to restore; to read it: tessr brief {quoted(name)}")
    row = head.row(bound.number)
    entry = row is not None and row.state == RETIRED
    undoes = None if drafted else ledger.last_act(git, head.commit, _ended_name(bound.number, name))
    return Restoring(registry, head, bound.number, entry, row.state if row is not None else ACTIVE,
                     ((name, bound.state),), head.successor(bound.number) if entry else None, bound.successor or None,
                     undoes, name)
