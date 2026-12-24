"""The Ledger heads that git still holds in this clone though the Ledger does not record all that they gave (ADR-2.2, *A
Ledger head that git holds is on record too*): where they are found, which count, and what a grant takes from them. The
counter stays the Ledger's own: only the numbers they record are passed over."""

from __future__ import annotations

import secrets
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from ..config.config import GlobalRegistry, Registry
from ..foundation import gitio
from ..foundation.errors import operand
from ..foundation.gitio import Git
from ..foundation.runtime import Runtime
from . import fetchlines, ledger
from .granting import following

_READ_AT_ONCE = 4096
_COMMITTED = b"\ncommitter " + ledger.IDENTITY + b"\n"


@dataclass(frozen=True)
class Said:
    """What one Ledger commit says of itself, read once in an engine's life: its Registry, its counter and the clone that
    wrote it."""

    registry: str
    counter: int
    minter: str | None


@dataclass(frozen=True)
class Head:
    """One head that counts, at `counter`: `numbers`, those it records and the Ledger does not; `rows`, their rows, and
    `drafts`, the number its `map` gives each draft, both empty once git threw the commit away."""

    commit: str
    counter: int
    numbers: frozenset[int]
    rows: Mapping[int, ledger.Row] = field(default_factory=dict)
    drafts: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Passed:
    """A run of consecutive numbers, `first` to `last`, that a grant steps over, all recorded by `head`."""

    first: int
    last: int
    head: str


@dataclass(frozen=True)
class Held:
    """The heads that count for one Ledger, the newest first: the greatest counter, then the smallest commit id."""

    heads: tuple[Head, ...] = ()

    @cached_property
    def by_number(self) -> dict[int, Head]:
        """The newest head that records each number."""
        found: dict[int, Head] = {}
        for head in self.heads:
            for number in head.numbers:
                found.setdefault(number, head)
        return found

    def row(self, number: int) -> tuple[Head, ledger.Row] | None:
        head = self.by_number.get(number)
        return None if head is None or number not in head.rows else (head, head.rows[number])

    def drafted(self, provisional: str, declared: Callable[[str], str]) -> int | None:
        """The number that a head's `map` gives the draft `provisional`, each id read by `declared`."""
        return next((number for head in self.heads for draft, number in head.drafts.items()
                     if declared(draft) == provisional), None)

    def passed(self, start: int, given: Collection[int]) -> frozenset[int]:
        """The numbers that an act which counts from `start`, and which the counter gave `given`, steps over."""
        last = max(given, default=start)
        return frozenset(number for number in self.by_number if start < number < last and number not in given)

    def runs(self, passed: Iterable[int]) -> tuple[Passed, ...]:
        out: list[Passed] = []
        for number in sorted(passed):
            head = self.by_number[number].commit
            if out and out[-1].last == number - 1 and out[-1].head == head:
                out[-1] = Passed(out[-1].first, number, head)
            else:
                out.append(Passed(number, number, head))
        return tuple(out)


def before_each(runs: Iterable[Passed], given: Iterable[int]) -> dict[int, tuple[Passed, ...]]:
    """`runs`, each under the first number of `given` that follows it."""
    order = sorted(given)
    out: dict[int, tuple[Passed, ...]] = {}
    for run in runs:
        after = next(number for number in order if number > run.last)
        out[after] = (*out.get(after, ()), run)
    return out


@dataclass(frozen=True)
class Choice:
    """The question that `heads` put to the owner of the numbers of `registry`, each a commit and the numbers it records that
    nothing joined does: whether the Ledger lost them, or its owner took them back on purpose, which no commit tells."""

    registry: str
    prefix: str
    heads: tuple[tuple[str, frozenset[int]], ...]

    @property
    def found(self) -> str:
        return "; ".join(f"{self._listed(numbers)} in {commit}" for commit, numbers in self.heads)

    @property
    def mixed(self) -> str:
        """What ends the message where there are several, which one answer may not fit."""
        return ("; where some were lost and others taken back, type --include for each lost one, and --unknown released"
                if len(self.heads) > 1 else "")

    def next(self, floor: str | None = None, include: Iterable[str] = ()) -> str:
        """The two resets, each with the options already typed."""
        typed = [f"--include {operand(name)}" for name in include]
        ends = [*([f"--floor {floor}"] if floor is not None else []), "--plan"]
        lost = " ".join([*typed, *(f"--include {commit}" for commit, _ in self.heads), *ends])
        back = " ".join([*typed, "--unknown released", *ends])
        reset = f"tessr ledger reset {operand(self.registry)}"
        return f"if the ledger lost them: {reset} {lost}; if they were taken back on purpose: {reset} {back}"

    def _listed(self, numbers: frozenset[int]) -> str:
        """The ids, three consecutive ones or more as a run."""
        runs: list[list[int]] = []
        for number in sorted(numbers):
            if runs and runs[-1][-1] == number - 1:
                runs[-1].append(number)
            else:
                runs.append([number])
        return ", ".join(f"{self.prefix}-{run[0]} to {self.prefix}-{run[-1]}" if len(run) > 2 else
                         ", ".join(f"{self.prefix}-{number}" for number in run) for run in runs)


PASSED_FIELDS = ("passed_over", "passed_notices")
"""The fields of an answer that `notices` gives."""


def notices(remote: str, stepped: Iterable[tuple[Registry | GlobalRegistry, Iterable[Passed]]]) -> dict[str, Any]:
    """The fields of an answer whose act steps over the runs of each Registry of `stepped`: `passed_over`, and what a run
    prints of each; none where nothing is stepped over."""
    listed, said = [], []
    for registry, runs in stepped:
        for run in runs:
            first, last = registry.entry_id(run.first), registry.entry_id(run.last)
            several = run.first != run.last
            them, was = ("them", "they were") if several else ("it", "it was")
            listed.append({"first": first, "last": last, "head": run.head})
            said.append({
                "message": f"{registry.key}: {f'{first} to {last} are' if several else f'{first} is'} passed over: "
                           f"{run.head[:12]}, a ledger head this clone holds, records {them}, and {remote}'s ledger does not",
                "next": f"if the ledger lost {them}, its owner joins {them}: tessr ledger reset {operand(registry.key)} "
                        f"--include {run.head} --plan; if {was} taken back on purpose, nothing is left to do"})
    return {"passed_over": listed, "passed_notices": said} if listed else {}


def said_by(git: Git, commits: Collection[str], known: gitio.Memo[str, Said | None]) -> dict[str, Said | None]:
    """What each of `commits` says (`Said`), None for one that is no Ledger commit, each read once for `known`."""
    unread = [commit for commit in commits if commit not in known]
    out = {commit: known[commit] for commit in commits if commit in known}
    names = ("registry", "counter", "minter")
    for at in range(0, len(unread), _READ_AT_ONCE):
        part = unread[at:at + _READ_AT_ONCE]
        read = git.read_paths([f"{commit}:{name}" for commit in part for name in names])
        for commit in part:
            registry, counter, minter = (read[f"{commit}:{name}"] for name in names)
            out[commit] = known.keep(commit, None if registry is None or counter is None or not counter.strip().isdigit() else Said(
                registry.decode("utf-8", "replace").strip(), int(counter),
                minter.decode("ascii", "replace").split(" ", 1)[0] if minter is not None else None))
    return out


def _ledger_commits(git: Git) -> list[str]:
    """Every Ledger commit among the clone's objects, reachable or not."""
    listed = git.check("cat-file", "--batch-all-objects", "--unordered", "--batch-check=%(objecttype) %(objectname)")
    commits = [line[len("commit "):] for line in listed.lines if line.startswith("commit ")]
    return [commit for at in range(0, len(commits), _READ_AT_ONCE)
            for commit, found in zip(commits[at:at + _READ_AT_ONCE], git.objects(commits[at:at + _READ_AT_ONCE]))
            if found is not None and _COMMITTED in found[2].split(b"\n\n", 1)[0] + b"\n"]


@dataclass(frozen=True)
class _Logged:
    """git's log of a view: the commits it names, and the text of each entry."""

    commits: frozenset[str] = frozenset()
    entries: frozenset[str] = frozenset()


def _log_key(git: Git, ref: str) -> tuple:
    return git.reader_key, "ledger-log", ref


def _logged(git: Git, ref: str) -> _Logged:
    """The log of `ref`, read once a request; empty where git holds none."""
    def read() -> _Logged:
        listed = git.run("log", "-g", "--no-show-signature", "--format=%H%x09%gs", ref, "--")
        lines = [line.partition("\t") for line in listed.lines] if listed.returncode == 0 else []
        return _Logged(frozenset(line[0] for line in lines), frozenset(line[2] for line in lines))

    return gitio.remembered(_log_key(git, ref), read)


@dataclass(frozen=True)
class _Apart:
    """The commits that `base` does not descend from (`_apart`), each with its parents."""

    base: str
    parents: Mapping[str, tuple[str, ...]]

    def newest(self) -> list[str]:
        """Those that no other descends from."""
        led = {parent for parents in self.parents.values() for parent in parents}
        return [commit for commit in self.parents if commit not in led]

    def shares_a_grant(self, git: Git, commit: str) -> bool:
        """Whether `commit` descends from `base`, or from a commit that gave a number and that `base` descends from: the
        commit that starts a Ledger gives none."""
        level, read = [commit], {commit}
        while level:
            parents = dict.fromkeys(parent for one in level for parent in self.parents[one])
            for parent in parents:
                if parent not in self.parents and (parent == self.base or _gave(git, parent)):
                    return True
            level = [parent for parent in parents if parent in self.parents and parent not in read]
            read.update(level)
        return False


def _gave(git: Git, commit: str) -> bool:
    if ledger.first_parent(git, commit) is None:
        return False
    head = ledger.read_head(git, commit)
    return head is not None and bool(head.rows)


def _apart(git: Git, base: str, commits: Collection[str]) -> list[_Apart]:
    """`commits`, and what leads to them, less what leads to `base`: in one git process, or each commit alone where the
    history of one is broken, which then counts for nothing."""
    order = tuple(sorted(commits))

    def read(asked: tuple[str, ...]) -> _Apart | None:
        listed = git.run("rev-list", "--parents", "--stdin", input_bytes="".join(
            f"{line}\n" for line in (*asked, f"^{base}")).encode("ascii"))
        return None if listed.returncode != 0 else _Apart(base, {
            words[0]: tuple(words[1:]) for words in (line.split() for line in listed.lines) if words})

    def asked() -> list[_Apart]:
        whole = read(order)
        return [whole] if whole is not None else [one for commit in order if (one := read((commit,))) is not None]

    return gitio.remembered((git.reader_key, "ledger-apart", base, order), asked) if order else []


@dataclass(frozen=True)
class Asked:
    """What the heads of one Ledger are judged against: the `head` a grant is made on, None where the Ledger is gone; the
    view's ref and the commit it stands at in this clone, None for none; the clone's `mark`; and `ended`, whether a purge or a
    clear recorded the end of a head, by its commit and its counter."""

    registry: str
    head: ledger.LedgerHead | None
    ref: str
    view: str | None
    mark: str | None
    ended: Callable[[str, int], bool]
    also: frozenset[str] = frozenset()
    """The commits this clone held in its view when the run began, which its own fetch may have pruned."""


class Holder:
    """The heads of every Ledger of one remote that this clone holds. `writes`: whether the run gives a number, and so
    writes the entry in git's log and what it found; a plan writes neither, and searches each time."""

    def __init__(self, git: Git, runtime: Runtime, remote: str, said: gitio.Memo[str, Said | None]):
        self.git, self.runtime, self.remote, self.said = git, runtime, remote, said
        self.writes = False
        self._searched: dict[str, frozenset[str]] = {}
        self._entered: dict[str, str | None] = {}

    def held(self, asked: Asked, above: int | None = None) -> Held:
        """The heads that count beside `asked.head`, those alone that recorded a number above `above` when it is given."""
        base = asked.head.commit if asked.head is not None and asked.head.commit else asked.mark
        if base is None or not self.git.has_commit(base) or fetchlines.foreign(self.git, self.remote):
            return Held()
        saved = self.runtime.held_read().get(asked.ref, {})
        logged = _logged(self.git, asked.ref)
        trusted = saved.get("log") in logged.entries
        found, searched = {*logged.commits, *asked.also}, False
        if not trusted:
            if asked.registry not in self._searched or self.writes and asked.registry not in self._entered:
                if self.writes:
                    self._entered[asked.registry] = self._enter(asked)
                self._searched[asked.registry] = self._search(asked.registry)
                searched = self.writes
            found |= self._searched[asked.registry]
        kept = {head["head"]: head for head in saved.get("heads", ())}
        gone = [head for commit, head in kept.items() if not self.git.has_commit(commit)] if kept else []
        found |= kept.keys() - {head["head"] for head in gone}
        heads = self._counted(asked, base, found, None if searched else above)
        heads += self._thrown_away(asked, gone)
        held = Held(tuple(sorted(heads, key=lambda head: (-head.counter, head.commit))))
        if self.writes and (searched or any(head.commit not in kept for head in held.heads)):
            self._save(asked, saved, held, searched)
        return held

    def _counted(self, asked: Asked, base: str, commits: set[str], above: int | None) -> list[Head]:
        said = said_by(self.git, commits, self.said)
        mine = [commit for commit in commits if (one := said[commit]) is not None and one.registry == asked.registry
                and commit != base and (above is None or one.counter > above)]
        recorded = asked.head.by_number() if asked.head is not None else {}
        out = []
        for apart in _apart(self.git, base, mine):
            for commit in apart.newest():
                if not (apart.shares_a_grant(self.git, commit) or self._of_the_mark(asked.mark, base, commit)) \
                        or asked.ended(commit, said[commit].counter):
                    continue
                head = ledger.read_head(self.git, commit)
                if head is None:
                    continue
                rows = {row.number: row for row in head.rows if row.number not in recorded}
                if rows:
                    out.append(Head(commit, head.counter, frozenset(rows), rows, {
                        draft: number for draft, final in head.giving
                        if (number := int(final.rpartition("-")[2])) in rows and rows[number].state not in ledger.VACATED}))
        return out

    def _of_the_mark(self, mark: str | None, base: str, commit: str) -> bool:
        """Whether `commit` shares a grant with the clone's `mark`, where that is not `base`."""
        if mark is None or mark == base or not self.git.has_commit(mark):
            return False
        return any(apart.shares_a_grant(self.git, commit) if commit in apart.parents else _gave(self.git, commit)
                   for apart in _apart(self.git, mark, (commit,)))

    @staticmethod
    def _thrown_away(asked: Asked, gone: list[dict[str, Any]]) -> list[Head]:
        """The heads that a run found and git holds no more: their numbers are still on record."""
        recorded = asked.head.by_number() if asked.head is not None else {}
        return [Head(head["head"], head["counter"], numbers) for head in gone
                if (numbers := frozenset(head["numbers"]) - recorded.keys()) and not asked.ended(head["head"], head["counter"])]

    def _enter(self, asked: Asked) -> str | None:
        """Write Tessera's entry in git's log of the view, which moves to its head's parent and back: its name; None where the
        view is absent, its head is a first commit, or another process moved the view first."""
        parent = ledger.first_parent(self.git, asked.view) if asked.view is not None else None
        if parent is None:
            return None
        name = f"tessera: the heads this clone holds were read, {secrets.token_hex(8)}"
        for commit, expected in ((parent, asked.view), (asked.view, parent)):
            if self.git.run("update-ref", "--create-reflog", "-m", name, asked.ref, commit, expected).returncode != 0:
                return None
        gitio.forget(_log_key(self.git, asked.ref))
        return name

    def _search(self, registry: str) -> frozenset[str]:
        """The commits of the Ledger `registry` that another clone wrote, among the clone's objects."""
        said = said_by(self.git, _ledger_commits(self.git), self.said)
        found = [commit for commit, one in said.items() if one is not None and one.registry == registry]
        own = self.runtime.clone_id() if found else None
        return frozenset(commit for commit in found if said[commit].minter != own)

    def _save(self, asked: Asked, saved: dict[str, Any], held: Held, searched: bool) -> None:
        """Record what the run found. A file that cannot be written leaves the next run to search again."""
        name = self._entered.get(asked.registry) if searched else saved.get("log")
        found = {head.commit: {"head": head.commit, "counter": head.counter, "numbers": sorted(head.numbers)}
                 for head in held.heads}
        kept = {} if searched else {head["head"]: head for head in saved.get("heads", ())}
        self.runtime.held_write(asked.ref, {"log": name, "heads": [*{**found, **kept}.values()]})


def numbers(counter: int, registry: Registry | GlobalRegistry, held: Held, stated: Collection[int] = ()
            ) -> Iterator[int]:
    """The numbers a grant gives above `counter`, over those `registry` declares reused, those documents state and those
    `held` records."""
    return following(counter, {*registry.reused_numbers, *stated, *held.by_number})
