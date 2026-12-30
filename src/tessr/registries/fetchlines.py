"""The lines of Tessera's in git's own fetch configuration (ADR-2.2): the four values of `remote.<R>.fetch` that make
`git fetch` and `git pull` bring the ledgers, the reset witnesses, the floors and the clear's witness into the view
every command reads, `<R>` the remote `allocator.remote` names.

A line of Tessera's is a `fetch` value, of any remote, whose destination starts with one of `wire.VIEW_PREFIXES`: no
other tool reads those names. `tessr setup hooks` leaves the clone holding the four of `<R>` under `<R>` and no other line of
Tessera's (`plan`, `apply`); `tessr system fetch` and `tessr sync` do the same in a clone that holds at least one;
`tessr setup clear` removes every one. A line that stands under another remote, or names another remote's view, keeps
every command from moving a mark by what it read (`foreign`)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..foundation import opened
from ..foundation.gitio import PROMISING, Git, forget, remembered
from ..foundation.wire import VIEW_PREFIXES, names_view_of, refspec_destination
from . import ledger

_KEY_START, _KEY_END = "remote.", ".fetch"
_PARTIAL = re.compile(PROMISING, re.DOTALL)


@dataclass(frozen=True)
class Line:
    """One value of `remote.<remote>.fetch`."""

    remote: str
    value: str

    def to_json(self) -> dict[str, str]:
        return {"remote": self.remote, "value": self.value}


@dataclass(frozen=True)
class Repair:
    """What leaves the clone holding the four lines of `remote` and no other line of Tessera's: `wrote`, the values
    added under `remote`, in `ledger.fetch_refspecs`' order; `removed`, the lines of Tessera's taken out; `kept`, true
    when `remote.<remote>.fetch` holds no value, which a first one would replace (git fetches a remote's branches by
    its default refspec only while the key holds none), so nothing is written under it."""

    remote: str
    wrote: tuple[str, ...] = ()
    removed: tuple[Line, ...] = ()
    kept: bool = False
    held: bool = field(default=False, compare=False)
    """Whether the clone held a line of Tessera's before (`tessr system fetch` and `tessr sync` repair only then)."""

    @property
    def changes(self) -> bool:
        return bool(self.wrote or self.removed)

    def to_json(self) -> dict[str, Any]:
        return {"remote": self.remote, "wrote": list(self.wrote), "removed": [line.to_json() for line in self.removed],
                "kept": self.kept}


def is_tesseras(value: str) -> bool:
    """Whether `value` is a line of Tessera's: a destination under one of `wire.VIEW_PREFIXES`."""
    return refspec_destination(value).startswith(VIEW_PREFIXES)


@dataclass(frozen=True)
class _Read:
    """What one read of the clone's configuration says: its fetch lines, and whether the clone is a partial one."""

    lines: tuple[Line, ...]
    partial: bool


def _read_key(git: Git) -> tuple:
    return git.reader_key, "fetch-lines"


def _read(git: Git) -> _Read:
    """The clone's configuration, read once a request and again once the request changed a line (`apply`, `remove`)."""
    return remembered(_read_key(git), lambda: _listed(git))


def lines(git: Git) -> tuple[Line, ...]:
    """Every value of every `remote.<name>.fetch` of the clone's configuration, in git's order."""
    return _read(git).lines


def partial(git: Git) -> bool:
    """Whether the clone may lack files that a remote promised to give it (`git clone --filter`)."""
    return _read(git).partial


def _listed(git: Git) -> _Read:
    listed = git.run("config", "--null", "--get-regexp", rf"^remote\..*\.fetch$|{PROMISING}")
    out, promised = [], False
    for record in listed.stdout.split(b"\0"):
        key, newline, value = record.decode("utf-8", "surrogateescape").partition("\n")
        if newline and key.startswith(_KEY_START) and key.endswith(_KEY_END):
            out.append(Line(key[len(_KEY_START):-len(_KEY_END)], value))
        promised = promised or _PARTIAL.search(key) is not None
    return _Read(tuple(out), promised)


def tesseras(git: Git) -> list[Line]:
    return [line for line in lines(git) if is_tesseras(line.value)]


def foreign(git: Git, remote: str) -> bool:
    """Whether a line of Tessera's stands under another remote than `remote`, or names another remote's view: the
    view may then hold what that remote served, and no command moves a mark by what it read (ADR-2.2, rule 2)."""
    return any(line.remote != remote or not names_view_of(line.value, remote) for line in tesseras(git))


def is_remote(git: Git, remote: str) -> bool:
    return remote in git.run("remote").lines


def plan(git: Git, remote: str) -> Repair:
    """What leaves the clone holding the four lines of `remote` (`ledger.fetch_refspecs`) under `remote` and no other
    line of Tessera's: every other line of Tessera's removed, an edited one of `remote`'s included, then each of the
    four it lacks added after the values it holds. With `remote.<remote>.fetch` holding no value, nothing is added
    (`kept`). `remote` is a remote of the clone."""
    held = lines(git)
    own = [line.value for line in held if line.remote == remote]
    wanted: tuple[str, ...] = ()  # prototype: git's own fetch brings no Ledger; setup takes the old lines out
    removed = tuple(line for line in held if is_tesseras(line.value)
                    and (line.remote != remote or line.value not in wanted))
    standing = {value for value in own if value in wanted}
    kept = not own
    wrote = () if kept else tuple(value for value in wanted if value not in standing)
    return Repair(remote, wrote, removed, kept, held=any(is_tesseras(line.value) for line in held))


def apply(git: Git, repair: Repair) -> None:
    """Write `repair` to the clone's own configuration: each removed value unset by its bytes, then each written one
    added after the values its remote holds (`git config --local --add`)."""
    allow(git, repair)
    for line in dict.fromkeys(repair.removed):
        git.check("config", "--local", "--fixed-value", "--unset-all", f"{_KEY_START}{line.remote}{_KEY_END}",
                  line.value)
    for value in repair.wrote:
        git.check("config", "--local", "--add", f"{_KEY_START}{repair.remote}{_KEY_END}", value)
    forget(_read_key(git))


def allow(git: Git, repair: Repair) -> None:
    """Root's command refused before it writes a file, where `repair` changes the configuration through a link."""
    if repair.removed or repair.wrote:
        _own_file(git)


def _own_file(git: Git) -> None:
    """Root's command refused where git, which writes the settings by their path, would write through a link."""
    if opened.is_root():
        opened.refuse_misplaced([git.shared_dir() / "config"])


def remove(git: Git, found: list[Line]) -> None:
    """Unset each of `found`, lines of Tessera's, by its bytes (`tessr setup clear`)."""
    if found:
        _own_file(git)
    for line in dict.fromkeys(found):
        git.check("config", "--local", "--fixed-value", "--unset-all", f"{_KEY_START}{line.remote}{_KEY_END}",
                  line.value)
    forget(_read_key(git))
