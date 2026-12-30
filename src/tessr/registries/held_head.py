"""The Ledger heads that git still holds in this clone though the Ledger does not record all that they gave (ADR-2.2, *A
Ledger head that git holds is on record too*): where they are found, which count, and what a grant takes from them. The
counter stays the Ledger's own: only the numbers they record are passed over."""

from __future__ import annotations

import os
import re
import secrets
import stat
import time
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from ..config.config import GlobalRegistry, Registry
from ..foundation import clonefiles, deal, gitio, opened
from ..foundation.errors import operand
from ..foundation.gitio import Git
from ..foundation.runtime import Runtime
from . import fetchlines, ledger

LOG_TRUSTED_SECONDS = 30 * 24 * 60 * 60
"""How long git's log of a view is read alone after a search: by default, git can drop an entry once it is 30 days old."""
_READ_AT_ONCE = 4096
_COMMITTED = b"\ncommitter " + ledger.IDENTITY + b"\n"
_TREE_AND_ITS_FILES = "--filter=tree:2"
_LACKED = re.compile(rb"\bnot our ref ([0-9a-f]{40,64})\b")
"""What a remote answers a fetch that asks for an object it does not have."""


@dataclass(frozen=True)
class Said:
    """What one Ledger commit says of itself, read once in an engine's life: its Registry, its counter and the clone that
    wrote it."""

    registry: str
    counter: int
    minter: str | None


@dataclass(frozen=True)
class Known:
    """What an engine knows of the Ledger commits of its clone: what each says of itself, which never changes and serves every
    environment; and, for one environment alone (ADR-3.2.2), `listed`, those its last search found, with the state of the
    object store it read (`_store`), and `unserved`, the heads that the remote told it that it lacks a file of."""

    said: gitio.Memo[str, Said | None] = field(default_factory=gitio.Memo)
    listed: gitio.Memo[str, tuple[tuple, tuple[str, ...]]] = field(default_factory=gitio.Memo)
    unserved: gitio.Memo[str, bool] = field(default_factory=gitio.Memo)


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
    """A run of consecutive numbers, `first` to `last`, that a grant steps over, all recorded by `head`; `beyond`, the runs of
    greater numbers that `head` records and the Ledger does not."""

    first: int
    last: int
    head: str
    beyond: tuple[tuple[int, int], ...] = ()


def beyond(commit: str, head: ledger.LedgerHead, recorded: Collection[int]) -> Head | None:
    """`head`, at `commit`, as it counts beside a Ledger that records the numbers `recorded`; None where it adds none."""
    rows = {row.number: row for row in head.rows if row.number not in recorded}
    return Head(commit, head.counter, frozenset(rows), rows, {
        draft: number for draft, final in head.giving
        if (number := int(final.rpartition("-")[2])) in rows and rows[number].state not in ledger.VACATED}) if rows else None


@dataclass(frozen=True)
class Named:
    """A number that a grant steps over because the names of the files at `paths`, no Entry of that number, hold it."""

    number: int
    paths: tuple[str, ...]

    @property
    def first(self) -> int:
        return self.number

    @property
    def last(self) -> int:
        return self.number


Stepped = Passed | Named


def spans(numbers: Iterable[int]) -> tuple[tuple[int, int], ...]:
    """`numbers` as runs of consecutive ones, each its first and its last."""
    out: list[tuple[int, int]] = []
    for number in sorted(numbers):
        if out and out[-1][1] == number - 1:
            out[-1] = (out[-1][0], number)
        else:
            out.append((number, number))
    return tuple(out)


@dataclass(frozen=True)
class Held:
    """The heads that count for one Ledger, the newest first: the greatest counter, then the smallest commit id."""

    heads: tuple[Head, ...] = ()

    def beside(self, others: Iterable[Head]) -> Held:
        """These heads and `others`, each commit once."""
        heads = {head.commit: head for head in (*others, *self.heads)}
        return Held(tuple(sorted(heads.values(), key=lambda head: (-head.counter, head.commit))))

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

    @deal.ensure(lambda self, start, given, result: result.isdisjoint(given) and all(
        number > start and number in self.by_number for number in result),
        message="a number passed over is above the counter, is recorded by a head that git holds, and is given to nobody")
    def passed(self, start: int, given: Collection[int]) -> frozenset[int]:
        """The numbers that an act which counts from `start`, and which the counter gave `given`, steps over."""
        last = max(given, default=start)
        return frozenset(number for number in self.by_number if start < number < last and number not in given)

    def runs(self, passed: Iterable[int]) -> tuple[Passed, ...]:
        """`passed`, a run for each stretch that one head records, in order."""
        by_head: dict[str, list[int]] = {}
        for number in passed:
            by_head.setdefault(self.by_number[number].commit, []).append(number)
        recorded = {head.commit: head.numbers for head in self.heads}
        return tuple(sorted((Passed(first, last, commit, spans(number for number in recorded[commit] if number > last))
                             for commit, stepped in by_head.items() for first, last in spans(stepped)),
                            key=lambda run: run.first))


def before_each(runs: Iterable[Stepped], given: Iterable[int]) -> dict[int, tuple[Stepped, ...]]:
    """`runs`, each under the first number of `given` that follows it."""
    order = sorted(given)
    out: dict[int, tuple[Stepped, ...]] = {}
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
        return ", ".join(f"{self.prefix}-{first} to {self.prefix}-{last}" if last - first > 1 else
                         ", ".join(f"{self.prefix}-{number}" for number in range(first, last + 1))
                         for first, last in spans(numbers))


def passed_over(remote: str, stepped: Iterable[tuple[Registry | GlobalRegistry, Iterable[Stepped]]]) -> dict[str, Any]:
    """The field `passed_over` of an answer whose act steps over the runs of each Registry of `stepped`; none where nothing
    is stepped over."""
    def told(registry: Registry | GlobalRegistry, first: int, last: int) -> dict[str, Any]:
        return {"first": registry.entry_id(first), "last": registry.entry_id(last)}

    listed = [{"registry": registry.key, **told(registry, run.first, run.last), "paths": list(run.paths)} if isinstance(run, Named) else
              {"registry": registry.key, "remote": remote or None, **told(registry, run.first, run.last), "head": run.head,
               **({"beyond": [told(registry, *span) for span in run.beyond]} if run.beyond else {})}
              for registry, runs in stepped for run in runs]
    return {"passed_over": listed} if listed else {}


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
            out[commit] = known.keep(commit, None if registry is None or (reached := ledger.counted(counter)) is None else Said(
                registry.decode("utf-8", "replace").strip(), reached,
                minter.decode("ascii", "replace").split(" ", 1)[0] if minter is not None else None))
    return out


def _ledger_commits(git: Git) -> list[str]:
    """Every Ledger commit among the clone's objects, reachable or not."""
    listed = git.check("cat-file", "--batch-all-objects", "--unordered", "--batch-check=%(objecttype) %(objectname)")
    commits = [line[len("commit "):] for line in listed.lines if line.startswith("commit ")]
    return [commit for at in range(0, len(commits), _READ_AT_ONCE)
            for commit, found in zip(commits[at:at + _READ_AT_ONCE], git.objects(commits[at:at + _READ_AT_ONCE]))
            if found is not None and _COMMITTED in found[2].split(b"\n\n", 1)[0] + b"\n"]


def _store(git: Git) -> tuple:
    """What changes when the clone, or a store it borrows objects from, gains an object: the packs, and each folder of loose
    objects with its time and its count."""
    folders, out = [str(git.objects_dir())], []
    for folder in folders:
        out.append((folder, tuple(sorted(name for name in _names(os.path.join(folder, "pack")) if name.endswith(".idx")))))
        for name in sorted(name for name in _names(folder) if len(name) == 2):
            loose = os.path.join(folder, name)
            found = clonefiles.seen(loose) if _opened(loose) else _stands(loose)
            if found is not None:
                out.append((loose, found.st_mtime_ns, len(_names(loose))))
        borrowed = [os.path.normpath(os.path.join(folder, line)) for line in _borrowed(folder)]
        folders.extend(path for path in dict.fromkeys(borrowed) if path not in folders)
    return tuple(out)


def _opened(path: str) -> bool:
    """Whether root names `path` from the clone's folder that it opened, with no link followed. A store that the clone borrows
    from may lie elsewhere, where root's git too goes."""
    return opened.is_root() and not opened.beyond(path)


def _stands(path: str) -> os.stat_result | None:
    try:
        return os.stat(path)
    except FileNotFoundError:
        return None


def _names(folder: str) -> list[str]:
    if _opened(folder):
        return clonefiles.names(folder)
    try:
        return os.listdir(folder)
    except (OSError, ValueError):
        return []


def _borrowed(folder: str) -> list[str]:
    """The stores that `folder` borrows from, as git reads their list. None of its text is told, and a pipe in its place is not
    waited on."""
    path = os.path.join(folder, "info", "alternates")
    if _opened(path):
        return _lines_of(clonefiles.held(path) or b"")
    try:
        at = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
        with open(at, "rb") as lines:
            read = lines.read() if stat.S_ISREG(os.fstat(at).st_mode) else b""
    except OSError:
        return []
    return _lines_of(read)


def _lines_of(read: bytes) -> list[str]:
    return [os.fsdecode(line) for line in read.split(b"\n") if line and not line.startswith(b"#")]


def _lacking(git: Git, commits: Collection[str]) -> dict[str, frozenset[str]]:
    """The files each of `commits` has and this clone lacks, its tree alone where that is what lacks: asked of the clone, and of
    no remote. The clone holds each of these commits."""
    order = sorted(commits)
    listed = git.check("rev-list", "--no-walk", "--objects", "--no-object-names", "--missing=print", "--stdin",
                       input_bytes="".join(f"{commit}\n" for commit in order).encode("ascii")).lines if order else []
    absent = {line[1:] for line in listed if line.startswith("?")}
    if not absent:
        return dict.fromkeys(order, frozenset())
    trees = {commit: found[2].split(b"\n", 1)[0].removeprefix(b"tree ").decode("ascii")
             for commit, found in zip(order, git.objects(order)) if found is not None}
    held = [tree for tree in dict.fromkeys(trees.values()) if tree not in absent]
    files = {tree: _files_of(found[2], len(tree) // 2) for tree, found in zip(held, git.objects(held)) if found is not None}
    return {commit: frozenset(files.get(tree, {tree}) & absent) for commit, tree in trees.items()}


def _files_of(tree: bytes, width: int) -> set[str]:
    """The ids that the bytes of a tree name, each of `width` bytes after the name's end."""
    out, at = set(), 0
    while at < len(tree):
        start = tree.index(b"\0", at) + 1
        at = start + width
        out.add(tree[start:at].hex())
    return out


@dataclass(frozen=True)
class _Fetch:
    """How one fetch by id ended: `whole`, it brought every file, and `lacked`, the files that the remote says it does not
    have, none where the fetch broke."""

    whole: bool
    lacked: frozenset[str]


def _fetch(git: Git, remote: str, files: Collection[str]) -> _Fetch:
    """One fetch of `files` by id: the remote refuses it whole for one it no longer has."""
    done = git.fetch_apart(gitio.Repository(remote), sorted(files), _TREE_AND_ITS_FILES)
    named = {one.decode("ascii") for one in _LACKED.findall(done.stderr)} if done.returncode != 0 else set()
    return _Fetch(done.returncode == 0, frozenset(named.intersection(files)))


@dataclass(frozen=True)
class _Logged:
    """git's log of a view: the commits it names, less those that git was asked for and holds no more, and the text of each
    entry."""

    commits: frozenset[str] = frozenset()
    entries: frozenset[str] = frozenset()


def _log_key(git: Git, ref: str) -> tuple:
    return git.reader_key, "ledger-log", ref


def _logged(git: Git, ref: str, known: Collection[str]) -> _Logged:
    """The log of `ref`, read once a request; empty where git holds none. The store is asked for none of `known`, the commits
    read before, so that a log which grows costs no more: one thrown away since is left out where it is judged (`_apart`)."""
    def read() -> _Logged:
        entries = git.reflog(ref)
        named = {commit for commit, _ in entries if commit is not None}
        asked = {f"{commit}^{{commit}}": commit for commit in sorted(named) if commit not in known}
        lacked = {asked[name] for name in asked.keys() - git.stored(list(asked))}
        return _Logged(frozenset(named - lacked), frozenset(words for _, words in entries))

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
        return git.is_shallow() and (_is_cut(git, commit) or _is_cut(git, self.base)) and _shares_a_row(git, commit, self.base)


def _gave(git: Git, commit: str) -> bool:
    """Whether `commit` gave a number, or a Ledger's earlier one did; read from the commit alone where a partial clone lacks its
    files, as one that does not start a Ledger."""
    if ledger.first_parent(git, commit) is None:
        return False
    if fetchlines.partial(git) and _lacking(git, (commit,)).get(commit) != frozenset():
        return True
    head = ledger.read_head(git, commit)
    return head is not None and bool(head.rows)


def _is_cut(git: Git, commit: str) -> bool:
    """Whether a shallow fetch cut the history of `commit`: git walks no parent of a commit whose object names one."""
    ends = [words[0] for words in (line.split() for line in git.run("rev-list", "--parents", commit).lines) if len(words) == 1]
    return any(ledger.first_parent(git, end) is not None for end in ends)


def _shares_a_row(git: Git, commit: str, base: str) -> bool:
    """Whether both heads record one number at one place for one file."""
    heads = ledger.read_heads(git, [commit, base])
    ours, theirs = ({(row.number, row.locator, row.blob) for row in head.rows if row.locator} if head is not None else set()
                    for head in heads.values())
    return not ours.isdisjoint(theirs)


def _apart(git: Git, base: str, commits: Collection[str]) -> list[_Apart]:
    """`commits`, and what leads to them, less what leads to `base`: in one git process, or each commit alone where the
    history of one is broken, which then counts for nothing, as one that git threw away does."""
    order = tuple(sorted(commits))

    def read(asked: tuple[str, ...]) -> _Apart | None:
        listed = git.left_history("--ignore-missing", "--parents", "--stdin", input_bytes="".join(
            f"{line}\n" for line in (*asked, f"^{base}")).encode("ascii"))
        return None if listed is None else _Apart(base, {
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


@dataclass(frozen=True)
class _Search:
    """What a run that gives a number did before it read any head: the name of its entry in git's log of each view, None where it
    wrote none, and then the Ledger commits it found."""

    entries: Mapping[str, str | None]
    commits: tuple[str, ...]


class Holder:
    """The heads of every Ledger of one remote that this clone holds. `writes`: whether the run gives a number, and so
    writes the entry in git's log and what it found; a plan writes neither. `every`, what each Ledger that the clone holds is
    judged by, which one search serves."""

    def __init__(self, git: Git, runtime: Runtime, remote: str, known: Known, every: Callable[[], Iterable[Asked]]):
        self.git, self.runtime, self.remote, self.known, self.every = git, runtime, remote, known, every
        self.writes = False

    def held(self, asked: Asked, above: int | None = None) -> Held:
        """The heads that count beside `asked.head`, those alone that recorded a number above `above` when it is given."""
        if self._base(asked) is None:
            return Held()
        if self._log_is_trusted(asked.ref):
            return self._judged(asked, above)
        return self._judged(asked, None, self._searched(asked) if self.writes else _Search({}, self._ledger_commits()))

    def _base(self, asked: Asked) -> str | None:
        """The commit the heads of `asked` are judged against; None where nothing is looked for."""
        base = asked.head.commit if asked.head is not None and asked.head.commit else asked.mark
        return None if base is None or not self.git.has_commit(base) or fetchlines.foreign(self.git, self.remote) else base

    def _log_is_trusted(self, ref: str) -> bool:
        """Whether git's log of the view `ref` tells every head that came since the last search: it holds Tessera's entry, and
        git has dropped none of them yet."""
        saved = self.runtime.held_read().get(ref, {})
        return (0 <= time.time() - saved.get("at", 0) < LOG_TRUSTED_SECONDS
                and saved.get("log") in _logged(self.git, ref, self.known.said).entries)

    def _searched(self, asked: Asked) -> _Search:
        """The one search of a command that gives a number: the entry of every Ledger first, then the search, then the record of
        each Ledger but `asked`, which its caller judges."""
        def made() -> _Search:
            every = {one.registry: one for one in (*self.every(), asked)}
            entries = {key: self._enter(one) for key, one in every.items()}
            search = _Search(entries, self._ledger_commits())
            for key, one in every.items():
                if key != asked.registry and self._base(one) is not None:
                    self._judged(one, None, search)
            return search

        return gitio.remembered((self.git.reader_key, "ledger-search", self.remote), made)

    def _ledger_commits(self) -> tuple[str, ...]:
        """The Ledger commits among the clone's objects whose files it holds, listed again once it gained an object."""
        store = _store(self.git)
        listed = self.known.listed.get("clone")
        if listed is None or listed[0] != store:
            commits = _ledger_commits(self.git)
            if fetchlines.partial(self.git):
                commits = [commit for commit, files in _lacking(self.git, commits).items() if not files]
            listed = self.known.listed.keep("clone", (store, tuple(commits)))
        return listed[1]

    def _judged(self, asked: Asked, above: int | None, search: _Search | None = None) -> Held:
        """The heads of `asked` that count, among those that git's log, the record of earlier runs and `search` name; what a run
        that gives a number found is recorded."""
        base = self._base(asked)
        assert base is not None
        saved = self.runtime.held_read().get(asked.ref, {})
        named = {*_logged(self.git, asked.ref, self.known.said).commits, *(one for one in asked.also if self.git.has_commit(one))}
        kept = {head["head"]: head for head in saved.get("heads", ())}
        gone = [head for commit, head in kept.items() if not self.git.has_commit(commit)] if kept else []
        found = named | (kept.keys() - {head["head"] for head in gone})
        if search is not None:
            found |= self._of_others(asked.registry, search.commits)
        unread = frozenset(saved.get("unread", ()))
        readable, unserved = self._readable(base, found, unread)
        searches = self.writes and search is not None
        heads = [*self._counted(asked, base, readable, None if searches else above), *self._thrown_away(asked, gone)]
        held = Held().beside(heads)
        if self.writes and (searches or unserved - unread or any(head.commit not in kept for head in held.heads)):
            record = {head.commit: {"head": head.commit, "counter": head.counter, "numbers": sorted(head.numbers)}
                      for head in held.heads}
            self.runtime.held_write(asked.ref, {
                **({"log": search.entries.get(asked.registry), "at": int(time.time())} if searches and search is not None else
                   {"log": saved.get("log"), "at": saved.get("at", 0)}),
                "heads": [*(record if searches else {**record, **kept}).values()],
                "unread": sorted(unserved | unread & named)})
        return held

    def _readable(self, base: str, commits: set[str], unread: Collection[str]) -> tuple[set[str], frozenset[str]]:
        """Those of `commits` whose files can be read, and those whose files the remote no longer gives. In a partial clone, only
        a commit that `base` does not descend from is read, and the files that the newest of them lack are asked of the remote: an
        older one gave nothing that they do not record. None of `unread` is asked for, which the remote told an earlier run it
        lacks; a head whose fetch broke is in neither set, and the next run asks for it."""
        if not commits or not fetchlines.partial(self.git):
            return commits, frozenset()
        histories = _apart(self.git, base, commits)
        lacking = _lacking(self.git, {commit for one in histories for commit in one.parents if commit in commits})
        asked = {commit: lacking[commit] for one in histories for commit in one.newest()
                 if lacking.get(commit) and commit not in unread and commit not in self.known.unserved}
        if asked:
            files = frozenset().union(*asked.values())
            fetched = _fetch(self.git, self.remote, files)
            for commit, its in asked.items():
                alone = fetched if fetched.whole or its == files or its & fetched.lacked else _fetch(self.git, self.remote, its)
                if alone.lacked:
                    self.known.unserved.keep(commit, True)
            lacking.update(_lacking(self.git, asked))
        return ({commit for commit, files in lacking.items() if not files},
                frozenset(commit for commit, files in lacking.items() if files and commit in self.known.unserved))

    def _counted(self, asked: Asked, base: str, commits: set[str], above: int | None) -> list[Head]:
        said = said_by(self.git, commits, self.known.said)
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
                found = beyond(commit, head, recorded) if head is not None else None
                if found is not None:
                    out.append(found)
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

    def _of_others(self, registry: str, commits: Collection[str]) -> frozenset[str]:
        """Those of `commits` that are of the Ledger `registry` and that another clone wrote."""
        said = said_by(self.git, commits, self.known.said)
        found = [commit for commit, one in said.items() if one is not None and one.registry == registry]
        own = self.runtime.clone_id() if found else None
        return frozenset(commit for commit in found if said[commit].minter != own)
