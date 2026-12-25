"""The proof `tessr fix` asks before it rewrites a Citation of another project's section (ADR-33.2.6.1): that one section
ever stood at the cited Address in the history of the Scope's fetched tip. `unproved` is the rule, a function of data
alone; `_History` reads that history from the Scope's remote, into a repository deleted before the answer; `Proofs` is
what one run asks and is answered."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import time
import tomllib
import traceback
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping, Sequence, Set
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import IO, Any, NamedTuple, TypeVar

from ..config.config import REGISTRIES_FILE, ROOT, Registry
from ..documents import address as grammar
from ..documents.rows import LOCATOR_MARK, read_rows
from ..foundation import gitio
from ..foundation.errors import Diagnostic, Rewrite, escaped, operand
from ..foundation.gitio import ITSELF, Git, Repository, scope_repository
from ..foundation.runtime import remove_tree
from ..registries import drafts, ledger
from . import identity, scopes

READ_SECONDS = 60
"""How long the read of every history of one run takes at most, a wait for another run's included (ADR-33.2.6.2)."""
FOLDER = ("tessera", "histories")
"""Where a history is read, under the clone's git directory."""
REMOTE = Repository("tessera-scope")
"""The name the Scope's remote has in the repository made for the read (ADR-29.2.4)."""
CONTENT_BYTES = 8 << 20
"""The largest file of a history that is read."""
ANSWER_BYTES = 1 << 30
"""The longest answer of git that is read, on the disk until then."""
PLACES = 1000
"""The most paths where a document may have stood, and the most files of one content that a commit may add or delete."""
CELLS = 1 << 25
"""The most ids that the walk keeps: the paths read by the states that differ."""
_CONTENTLESS = "--filter=blob:none"
_FETCH = ("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--quiet", "--no-tags", "--no-write-fetch-head",
          "--no-auto-maintenance", "--no-write-commit-graph", "--recurse-submodules=no")
_HEADER = re.compile(rb"[0-9a-f]{40,64}(?: [0-9a-f]{40,64})* ?")
MISSING = "an object of it is missing"
PAST_LIMITS = "it is past the limits of fix"
INTERRUPTED = "a change, or a stop of the engine, interrupted its read: run tessr fix again"

T = TypeVar("T")


# -- the rule ------------------------------------------------------------------------------------------------------

class Section(NamedTuple):
    """A section as rules R1 to R3 compare one (ADR-6.2), its `title` and its `body`; and as a line of the Moves file
    names one, `named` and `recorded`."""

    title: str
    body: str
    named: str
    recorded: str
    empty: bool


class Version(NamedTuple):
    """One text of a document: the sections it holds at the cited Address, and the title and body of each it holds."""

    here: tuple[Section, ...]
    held: Set[tuple[str, str]] = frozenset()


class Line(NamedTuple):
    """A line of the Moves file that starts at the cited Address: `leaves`, a `section` line that takes the section
    `title` elsewhere or drops it; else one that says it is titled `after` there."""

    title: str
    body: str | None
    leaves: bool
    after: str


def unproved(address: str, versions: Mapping[Hashable, Version], steps: Iterable[tuple[Hashable, Hashable]],
             lines: Sequence[Line]) -> str | None:
    """Why a history does not prove that one section ever stood at `address`, None where it does (ADR-33.2.6.1):
    `versions`, each text that holds the Address, and `steps`, each pair of them that a parent and its commit hold."""
    taken = {(line.title, line.body) for line in lines if line.leaves and line.body is not None}
    confirmed = {(line.title, line.after, line.body) for line in lines if not line.leaves}

    def one(before: Version, after: Version) -> bool:
        (old,), (new,) = before.here, after.here
        if (old.title, old.body) == (new.title, new.body):
            return True
        if (new.title, new.body) in before.held or (old.named, old.recorded) in taken:
            return False
        return (old.title == new.title or old.body == new.body and not old.empty
                or (old.named, new.named, old.recorded) in confirmed)

    leads = {version: version for version in versions}

    def first(version: Hashable) -> Hashable:
        while leads[version] != version:
            leads[version] = version = leads[leads[version]]
        return version

    stood = [section for version in versions.values() for section in version.here]
    single = all(len(version.here) == 1 for version in versions.values())
    if single:
        for before, after in steps:
            if first(before) != first(after) and one(versions[before], versions[after]):
                leads[first(before)] = first(after)
    if not single or len({first(version) for version in versions}) > 1:
        titles = ", ".join(f'"{escaped(title)}"' for title in sorted({section.named for section in stood}))
        return f"more than one section stood at {address} ({titles})"
    bodies: dict[str, set[str]] = defaultdict(set)
    for section in stood:
        bodies[section.named].add(section.body)
    renamed = defaultdict(list)
    for title, after, _ in confirmed:
        renamed[title].append(after)
    had = dict.fromkeys(bodies)
    pending = list(had)
    while pending:
        more = [after for after in renamed[pending.pop()] if after not in had]
        had.update(dict.fromkeys(more))
        pending += more
    leaving = [line for line in lines if line.leaves]
    if not any(line.title in had for line in leaving):
        return f"no line of it names the section that stood at {address}"
    for line in leaving:
        if line.body is None and len(bodies.get(line.title, ())) > 1:
            return f'its line does not say which "{escaped(line.title)}" left {address}'
    return None


# -- what one run asks ---------------------------------------------------------------------------------------------

class Offer(NamedTuple):
    """A rewrite that the lines of a Scope offer, at the state of the Scope that offers it: what a proof is for."""

    scope: str
    tip: str
    ledgers: str
    address: str
    target: str


def offers(judged: scopes.Judged | None) -> dict[Rewrite, Offer]:
    """Each rewrite of a foreign section that a judgement offers."""
    found = {}
    for scope, verdicts in (judged.verdicts if judged is not None else {}).items():
        view = judged.views[scope]
        for item in verdicts:
            if item.finding is not None and item.finding.code == "E-CITE-STALE":
                (rewrite,) = item.finding.rewrites
                found[rewrite] = Offer(scope, view.tip, view.digest, item.citation.address,
                                       rewrite.new.removeprefix(f"{scope}::"))
    return found


Place = tuple[str, str | None]
"""Where an Entry's document stands: a file, and in it the key of a row."""


@dataclass
class _Entry:
    """An Entry whose sections a run asks about: the `places` that the Scope's tip gives it, and by cited Address, the
    offer, and the lines of the Moves file that start there."""

    entry_id: str
    registry: Registry
    number: int
    places: set[Place]
    offers: dict[str, Offer] = field(default_factory=dict)
    lines: dict[str, list[Line]] = field(default_factory=lambda: defaultdict(list))


class _Source(NamedTuple):
    """A Scope whose history is asked for: its URL, and its store at the fetched tip."""

    url: str
    view: scopes.Foreign
    granted: identity.Granted
    entries: dict[str, _Entry]

    def all(self, why: str) -> dict[Offer, str | None]:
        return {offer: why for entry in self.entries.values() for offer in entry.offers.values()}


@dataclass
class Proofs:
    """What one `tessr fix` asks of its Scopes' histories, and once `read`, what they answered."""

    folder: Path
    sources: list[_Source]
    answers: dict[Offer, str | None] = field(default_factory=dict)

    @staticmethod
    def asked(git: Git, urls: Mapping[str, str], judged: scopes.Judged, wanted: Iterable[Offer]) -> Proofs:
        """Everything the judgement knows of the offers `wanted`: the read asks its object reader nothing."""
        sources = []
        by_scope: dict[str, list[Offer]] = defaultdict(list)
        for offer in dict.fromkeys(wanted):
            by_scope[offer.scope].append(offer)
        for scope, asked in by_scope.items():
            view = judged.views[scope]
            finals = drafts.granted_all(view.state, {key: view.head(key) for key in view.state.registries})
            granted = identity.Granted(lambda finals=finals: finals, view.state.as_declared)
            sources.append(_Source(urls[scope], view, granted, _entries(view, asked)))
        return Proofs(git.git_dir().joinpath(*FOLDER), sources)

    def read(self, stopping: Callable[[], bool]) -> None:
        """The answer to each question, one history after another, beside the engine's queue, until the engine stops."""
        bound = _Bound(stopping)
        held = scopes.slot(self.folder)
        free = held.lock.acquire(timeout=READ_SECONDS)
        try:
            for source in self.sources:
                self.answers.update(_answers(self.folder, source, bound, held) if free else
                                    source.all(_unread(source.view.scope, scopes.TOO_LONG)))
        finally:
            if free:
                held.lock.release()

    def refused(self, finding: Diagnostic, offer: Offer, judged: scopes.Judged) -> Diagnostic | None:
        """What `finding`, which holds the rewrite `offer`, says once its history was read; None where it is proved."""
        why = self.answers.get(offer, _unread(offer.scope, INTERRUPTED))
        if why is None:
            return None
        said, _, where = finding.message.rpartition(", in scope ")
        view = judged.views[offer.scope]
        registry, entry = view.entry(offer.target)
        title = view.nodes(registry, entry.entry_id, entry.path, entry.key)[offer.target]
        candidate = f"{offer.scope}::{offer.target}"
        return replace(finding, message=f"{said}, and {why}, in scope {where}",
                       expected="the address of the section you cited", next=f"tessr brief {operand(candidate)}",
                       suggestions=({"address": candidate, "title": escaped(title), "why": "moved"},))


def _entries(view: scopes.Foreign, asked: list[Offer]) -> dict[str, _Entry]:
    """The Entries that the offers `asked` cite, by id, with what the Scope's tip says of each."""
    entries: dict[str, _Entry] = {}
    registries: dict[str, Registry] = {}
    for offer in asked:
        parsed = grammar.parse(offer.address)
        declared = view.registry_of(parsed.prefix)
        if declared.key not in registries:
            head = view.head(declared.key)
            registries[declared.key] = declared.reading(ledger.former_of(declared.prefix, head.prefixes)
                                                        if head is not None else ())
        if parsed.entry_id not in entries:
            registry, stands = registries[declared.key], view.judgement(declared).entries[parsed.number]
            entries[parsed.entry_id] = _Entry(parsed.entry_id, registry, parsed.number, set() if stands.path is None else {
                (registry.path if registry.is_file else stands.path, stands.key)})
        entries[parsed.entry_id].offers[offer.address] = offer
    for registry in registries.values():
        def current(address: str | None, registry: Registry = registry) -> str | None:
            written = grammar.parse(address) if address is not None else None
            return (registry.prefix + address[len(written.prefix):]
                    if written is not None and written.prefix in registry.former else address)

        def cited(address: str, registry: Registry = registry) -> _Entry | None:
            entry = entries.get(address.partition(".")[0])
            return entry if entry is not None and entry.registry is registry else None

        for _, entry_id, path in view.moves().relink_lines:
            if (entry := cited(current(entry_id))) is not None:
                file, _, key = path.partition(LOCATOR_MARK) if registry.is_file else (path, "", "")
                entry.places.add((file, key or None))
        for step in view.trail().steps:
            source = current(step.source)
            if (entry := cited(source)) is not None and source in entry.offers:
                entry.lines[source].append(Line(step.source_title, step.body, current(step.target) != source,
                                                step.target_title))
    return entries


# -- the read ------------------------------------------------------------------------------------------------------

class _Unread(Exception):
    """The history cannot be read whole: why."""


class _CutShort(Exception):
    """An answer of git that is not whole, which git did not say."""


class _Bound:
    """What ends a read: `READ_SECONDS` passed since it began, or the engine stops."""

    def __init__(self, stopping: Callable[[], bool]):
        self.until = time.monotonic() + READ_SECONDS
        self.stopping = stopping

    def __call__(self) -> str | None:
        return scopes.TOO_LONG if time.monotonic() >= self.until else INTERRUPTED if self.stopping() else None

    def look(self) -> None:
        if (why := self()) is not None:
            raise _Unread(why)


def _unread(scope: str, why: str) -> str:
    if why == scopes.TOO_LONG:
        return f"{scope}'s history takes longer to read than fix waits ({READ_SECONDS} s)"
    return f"{scope}'s history cannot be read whole ({why})"


def _answers(folder: Path, source: _Source, bound: _Bound, held: scopes.Slot) -> dict[Offer, str | None]:
    """Why each rewrite asked of `source` is not proved, None for one that is. Whatever ends the read proves nothing."""
    scope = source.view.scope
    try:
        bound.look()
        if folder.exists():
            remove_tree(folder)
        folder.mkdir(parents=True)
        path = Path(tempfile.mkdtemp(dir=folder))
        try:
            return _History(path, source, bound, held).answers()
        finally:
            remove_tree(path)
    except _Unread as unread:
        why = escaped(str(unread))
    except Exception:
        trace = gitio.stripped(traceback.format_exc(limit=8).strip().replace("\n", " | "))
        print(f"tessr engine {os.getpid()}: the read of the history of {scope} ended in a failure: {trace}",
              file=sys.stderr, flush=True)
        why = "its read failed, as the engine log says"
    return source.all(_unread(scope, why))


State = tuple[str | None, ...]
"""What a commit holds at each path read, the configuration's first: the id of its contents, None for no file."""
Forms = dict[str | None, list[tuple[str, tuple[Any, ...]]]]
"""By the id of a configuration, each prefix that a Registry declares there, with what decides the section that an Address
of it names, as the file writes it: the storage's kind and path last."""
Held = frozenset[tuple[str, str | None]]
"""Where the texts of an Entry's document stand in a commit: each the id of a file's contents, and in it a Row key."""


class _Text(NamedTuple):
    """One text of an Entry's document: its id, its sections at each Address asked about, and every section's title and
    body."""

    name: str
    here: dict[str, list[Section]]
    held: Set[tuple[str, str]]


class _History:
    """The history of `source`'s tip, read in the empty directory `path`."""

    def __init__(self, path: Path, source: _Source, bound: _Bound, held: scopes.Slot):
        self.path, self.source, self.bound, self.held = path, source, bound, held
        self.tip = source.view.tip
        self.git = scopes.store_git(path, self.tip)
        self.packet, self.pack = path / scopes.TRACE_PACKET, path / scopes.TRACE_PACK
        self.remote = Git(path, extra_env={**ITSELF, "GIT_NO_LAZY_FETCH": "1", gitio.NONINTERACTIVE_ENV: "never",
                                           "GIT_TRACE_PACKET": str(self.packet), "GIT_TRACE_PACKFILE": str(self.pack)})
        self.filtered = False
        self.paths: list[str] = [REGISTRIES_FILE]
        self.states: dict[str, State] = {}
        self.steps: dict[tuple[State, State], list[tuple[str, str]]] = {}
        """Each change of state, with the commits that make it, each before the parent it changes."""
        self.pairs: dict[tuple[str, str], tuple[str, str]] = {}
        """Each title and body read, kept once."""

    def answers(self) -> dict[Offer, str | None]:
        entries = self.source.entries
        self._fetched_tip()
        locators = self._locators()
        self._walk({path for entry in entries.values() for path, _ in entry.places})
        previous = self._previous_tip()
        rewritten = (f"{self.source.view.scope}'s history was rewritten after {previous[:scopes.TIP_HEX]}"
                     if previous is not None and previous not in self.states else None)
        declared = self._declared()
        places = {entry_id: entry.places | _recorded(entry, locators, declared) for entry_id, entry in entries.items()}
        links = self._linked({path for found in places.values() for path, _ in found})
        places = {entry_id: {(other, key) for path, key in found for other in links.get(path, {path})}
                  for entry_id, found in places.items()}
        if any(len(found) > PLACES for found in places.values()):
            raise _Unread(PAST_LIMITS)
        stands, otherwise = self._stands(places, declared)
        texts = self._texts(stands)
        return {offer: self._judged(entry, address, stands[entry_id], texts[entry_id], otherwise.get(entry_id)) or rewritten
                for entry_id, entry in entries.items() for address, offer in entry.offers.items()}

    # -- git, within the bound ---------------------------------------------------------------------------------

    def _run(self, git: Git, *args: str, asked: Iterable[str] = (), read: Callable[[IO[bytes]], T] | None = None,
             watch: scopes.Watch | None = None, answered: bytes | None = None) -> tuple[T | None, bytes]:
        """Run git, `asked` its input: what `read` makes of its answer once it ended, and its words. The read's bound, an
        answer too long or `watch` ends it. A failure raises, but one whose last words are `answered`."""
        self.bound.look()
        with tempfile.TemporaryFile(dir=self.path) as given, tempfile.TemporaryFile(dir=self.path) as out:
            given.writelines(f"{line}\n".encode("utf-8", "surrogateescape") for line in asked)
            given.seek(0)

            def ends() -> str | None:
                return (PAST_LIMITS if os.fstat(out.fileno()).st_size > ANSWER_BYTES
                        else self.bound() or (watch() if watch is not None else None))

            done, ended = git.run_watched(ends, *args, given=given, to=out)
            if done is None:
                raise _Unread(ended)
            if answered is None or not done.stderr.rstrip().endswith(answered):
                named = gitio.unanswered(args, done)
                if named is not None:
                    raise _Unread(MISSING if named else scopes.first_error(done.stderr))
            out.seek(0)
            return read(out) if read is not None else None, done.stderr

    def _fetch(self, *args: str, asked: Iterable[str] = ()) -> None:
        for trace in (self.packet, self.pack):
            trace.unlink(missing_ok=True)
        self._run(self.remote, *_FETCH, *args, asked=asked,
                  watch=scopes.Watch(self.packet, self.pack, self.bound.until, self.held, None))

    def _fetched_tip(self) -> None:
        """The repository made, and every commit and folder list of the tip in it, with no contents where git can be kept
        from fetching what it then lacks (ADR-33.2.6.2)."""
        self._run(self.remote, "init", "--bare", "--quiet", "--template=",
                  f"--object-format={self.git.object_format()}")
        # Asked of a remote that is none, whose name git may keep: no version tells, as distributions port the variable back.
        _, said = self._run(self.remote, "-c", "remote.none.promisor=true", "rev-parse", "--verify",
                            f"{self.tip}^{{commit}}", answered=b"Needed a single revision")
        self.filtered = b"lazy fetching disabled" in said
        self._run(self.remote, "config", f"remote.{REMOTE}.url", scope_repository(self.source.url))
        self._fetch("--update-shallow", *([_CONTENTLESS] if self.filtered else []), REMOTE,
                    f"+{self.tip}:{scopes.TIP_REF}")
        if (self.path / "shallow").exists():
            raise _Unread("its remote is a shallow clone")

    def _contents(self, oids: Iterable[str], use: Callable[[str, bytes], None]) -> None:
        """Each file of `oids` given to `use`, those that the first fetch left asked for once."""
        left = self._held(sorted(oids), use)
        if left and self.filtered:
            self._fetch(_CONTENTLESS, "--stdin", REMOTE, asked=left)
            left = self._held(left, use)
        if left:
            raise _Unread(MISSING)

    def _held(self, oids: list[str], use: Callable[[str, bytes], None], git: Git | None = None) -> list[str]:
        """Each file of `oids` that the repository holds given to `use`; the others."""
        def read(out: IO[bytes]) -> list[str]:
            missing = []
            for oid in oids:
                self.bound.look()
                match out.readline(256).split():
                    case [name, b"missing"] if name == oid.encode():
                        missing.append(oid)
                    case [name, b"blob", size] if name == oid.encode() and size.isdigit():
                        if int(size) > CONTENT_BYTES:
                            raise _Unread(PAST_LIMITS)
                        data = out.read(int(size))
                        if len(data) != int(size) or out.read(1) != b"\n":
                            raise _CutShort
                        use(oid, data)
                    case _:
                        raise _CutShort
            return missing

        return self._run(git or self.git, "cat-file", "--batch", asked=oids, read=read)[0] if oids else []

    def _fields(self, out: IO[bytes]) -> Iterator[bytes]:
        """The fields of an answer, each ended by a NUL."""
        rest = b""
        while chunk := out.read(1 << 20):
            self.bound.look()
            *whole, rest = (rest + chunk).split(b"\0")
            yield from whole
            if len(rest) > CONTENT_BYTES:
                raise _Unread(PAST_LIMITS)
        if rest:
            raise _CutShort

    def _changes(self, out: IO[bytes], wanted: Callable[[str, str | None], bool]
                 ) -> Iterator[tuple[list[str], list[tuple[str, str | None, str | None]]]]:
        """Each commit that `--raw -z` lists, as its header names it, with the files it changes that are `wanted`, by path
        and id: a path, and the id of its contents before and after, None where no file stands there."""
        header: list[str] | None = None
        changed: list[tuple[str, str | None, str | None]] = []
        counted: Counter[tuple[str | None, bool]] = Counter()
        fields = self._fields(out)
        for item in fields:
            words = item.lstrip(b"\n")
            if words.startswith(b":"):
                old, new, before, after, _ = words[1:].decode("ascii").split(" ")
                path = next(fields, None)
                if path is None or header is None:
                    raise _CutShort
                name = path.decode("utf-8", "surrogateescape")
                before, after = (oid if mode.startswith("100") else None for mode, oid in ((old, before), (new, after)))
                if wanted(name, after or before):
                    changed.append((name, before, after))
                    counted[after or before, after is None] += 1
                    if counted[after or before, after is None] > PLACES:
                        raise _Unread(PAST_LIMITS)
                continue
            if _HEADER.fullmatch(words) is None:
                raise _CutShort
            if header is not None:
                yield header, changed
            header, changed = words.decode("ascii").split(), []
            counted.clear()
        if header is not None:
            yield header, changed

    # -- the walk ----------------------------------------------------------------------------------------------

    def _walk(self, paths: set[str]) -> None:
        """What each commit holds at `paths`, beside those read before: its first parent's state, and what it changes."""
        self.paths += sorted(paths - set(self.paths))
        at = {path: index for index, path in enumerate(self.paths)}
        if any("\n" in path for path in at):
            raise _Unread(PAST_LIMITS)
        nothing: State = (None,) * len(at)
        self.states, self.steps = {}, {}
        seen = {nothing: nothing}

        def read(out: IO[bytes]) -> None:
            for (commit, *parents), changed in self._changes(out, lambda path, _: path in at):
                state = self.states[parents[0]] if parents else nothing
                if changed:
                    held = list(state)
                    for path, _, after in changed:
                        held[at[path]] = after
                    state = seen.setdefault(tuple(held), tuple(held))
                    if len(seen) * len(at) > CELLS:
                        raise _Unread(PAST_LIMITS)
                self.states[commit] = state
                for parent in set(parents):
                    if self.states[parent] is not state:
                        self.steps.setdefault((self.states[parent], state), []).append((commit, parent))

        self._run(self.git, "log", "--stdin", "--full-history", "--sparse", "--topo-order", "--reverse",
                  "--diff-merges=first-parent", "--root", "--raw", "--no-abbrev", "--no-renames", "-z",
                  "--format=tformat:%H %P", asked=[self.tip, "--", *(f":(literal){path}" for path in self.paths)],
                  read=read)
        if self.tip not in self.states:
            raise _CutShort

    def _linked(self, paths: set[str]) -> dict[str, set[str]]:
        """By path, the paths that exact moves lead to from it, itself with them, for each of `paths` that has one: in one
        commit, one file goes and another comes with the same contents."""
        groups: dict[str, set[str]] = {}
        done: set[str] = set()
        while fresh := paths - done:
            if not paths <= set(self.paths):
                self._walk(paths)
            at = [index for index, path in enumerate(self.paths) if path in fresh]
            moving = [f"{commit} {parent}" for (before, after), commits in self.steps.items()
                      if any((before[index] is None) != (after[index] is None) for index in at)
                      for commit, parent in commits]
            held = {state[index] for step in self.steps for state in step for index in at} - {None}

            def read(out: IO[bytes], fresh: set[str] = fresh, held: set[str | None] = held) -> None:
                for _, changed in self._changes(out, lambda _, oid: oid in held):
                    gone, come = defaultdict(set), defaultdict(set)
                    for path, before, after in changed:
                        (gone if after is None else come)[before or after].add(path)
                    for oid in gone.keys() & come.keys():
                        moved = gone[oid] | come[oid]
                        if moved & fresh:
                            moved = moved.union(*(groups[path] for path in moved & groups.keys()))
                            if len(moved) > PLACES:
                                raise _Unread(PAST_LIMITS)
                            groups.update(dict.fromkeys(moved, moved))

            if moving:
                self._run(self.git, "diff-tree", "--stdin", "-r", "--raw", "--no-abbrev", "--no-renames", "-z",
                          "--diff-filter=AD", asked=moving, read=read)
            done |= fresh
            paths = paths | groups.keys()
        return groups

    # -- what the Scope's store says -----------------------------------------------------------------------------

    def _previous_tip(self) -> str | None:
        """The tip that the store keeps as the one before the last fetch that moved it (ADR-33.2.3)."""
        found, said = self._run(self.source.view.git, "for-each-ref", "--format=%(objectname)",
                                scopes.PREVIOUS + scopes.TIP_REF.removeprefix("refs/"),
                                read=lambda out: out.read().decode("ascii").strip())
        if said.strip():  # it passes over a ref that it cannot read, and says so
            raise _Unread(scopes.first_error(said))
        return found or None

    def _locators(self) -> dict[tuple[str, int], set[str]]:
        """Every locator that the Scope's Ledgers recorded, by Registry and number, in each history that a reset joined."""
        git, refs = self.source.view.git, self.source.view.refs
        found: dict[tuple[str, int], set[str]] = defaultdict(set)
        for key in {entry.registry.key for entry in self.source.entries.values()} & refs.keys():
            def recorded(_: str, data: bytes, key: str = key) -> None:
                for row in ledger.parse_entries(data) or ():
                    if row.locator:
                        found[key, row.number].add(row.locator)

            lists, _ = self._run(git, "log", "--full-history", "--diff-merges=separate", "--root", "--raw", "--no-abbrev",
                                 "--no-renames", "-z", "--format=tformat:%H", refs[key], "--", "entries",
                                 read=lambda out: {after for _, changed in self._changes(out, lambda _, oid: True)
                                                   for _, _, after in changed if after is not None})
            if self._held(sorted(lists), recorded, git):
                raise _Unread(MISSING)
        return found

    # -- the proof -----------------------------------------------------------------------------------------------

    def _declared(self) -> Forms:
        """What each configuration of the history declares."""
        found: Forms = {None: []}

        def read(oid: str, data: bytes) -> None:
            found[oid] = []
            try:
                plain = tomllib.loads(data.decode("utf-8"))
            except ValueError:
                return
            registries, project = plain.get("registries"), plain.get("project")
            for table in registries.values() if isinstance(registries, dict) else ():
                if isinstance(table, dict) and isinstance(table.get("prefix"), str):
                    storage = table.get("storage") if isinstance(table.get("storage"), dict) else {}
                    found[oid].append((table["prefix"], (project.get("slugs") if isinstance(project, dict) else None,
                                                         table.get("document"), table.get("rows"), storage.get("kind"),
                                                         storage.get("path"))))

        self._contents({state[0] for state in self.states.values()} - {None}, read)
        return found

    def _stands(self, places: dict[str, set[Place]], declared: Forms) -> tuple[
            dict[str, set[tuple[Held, Held]]], dict[str, str]]:
        """By Entry, what its document's texts are on each side of each step, under the tip's storage and form; and why it is
        not proved, where it stood otherwise."""
        at = {path: index for index, path in enumerate(self.paths)}
        tip = self.states[self.tip]
        stands: dict[str, set[tuple[Held, Held]]] = {}
        otherwise: dict[str, str] = {}
        for entry_id, entry in self.source.entries.items():
            forms = {oid: [form for prefix, form in found if prefix in (entry.registry.prefix, *entry.registry.former)]
                     for oid, found in declared.items()}
            now = next(form for prefix, form in declared[tip[0]] if prefix == entry.registry.prefix)

            def held(state: State) -> Held:
                self.bound.look()
                found = [(oid, key) for path, key in places[entry_id] if (oid := state[at[path]]) is not None
                         ] if forms[state[0]] else []
                if found and any(form != now for form in forms[state[0]]):
                    otherwise[entry_id] = f"{entry_id} stood under another storage or form"
                    return frozenset()
                return frozenset((oid, key) for oid, key in found if (key is not None) == entry.registry.is_file)

            holds = {state: held(state) for state in {tip, *(state for step in self.steps for state in step)}}
            stands[entry_id] = {(holds[tip], holds[tip]), *((holds[before], holds[after]) for before, after in self.steps)}
        return stands, otherwise

    def _texts(self, stands: dict[str, set[tuple[Held, Held]]]) -> dict[str, dict[tuple[str, str | None], list[_Text]]]:
        """By Entry, the texts of its document at each place, each file read once for every Entry that it holds."""
        entries = self.source.entries
        wanted: dict[str, dict[str, set[tuple[str, str | None]]]] = defaultdict(lambda: defaultdict(set))
        for entry_id, steps in stands.items():
            for oid, key in {place for step in steps for held in step for place in held}:
                wanted[oid][entries[entry_id].registry.key].add((entry_id, key))
        texts: dict[str, dict[tuple[str, str | None], list[_Text]]] = {entry_id: {} for entry_id in entries}

        def read(oid: str, data: bytes) -> None:
            for asked in wanted[oid].values():
                held: dict[str | None, list[bytes]] = defaultdict(list)
                registry = entries[next(iter(asked))[0]].registry
                if registry.is_file:
                    table = read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                                      registry.former)
                    for row in (*table.rows, *table.duplicates):
                        held[row.key].append(data[row.start:row.end])
                else:
                    held[None].append(data)
                for entry_id, key in asked:
                    texts[entry_id][oid, key] = [self._text(entries[entry_id], text) for text in held[key]]

        self._contents(wanted, read)
        return texts

    def _text(self, entry: _Entry, data: bytes) -> _Text:
        self.bound.look()
        granted, asked = self.source.granted, {address.lower() for address in entry.offers}
        here: dict[str, list[Section]] = defaultdict(list)
        held = set()
        for node in identity.node_facts(self.git, data, entry.entry_id, entry.registry, every=True) or ():
            section = Section(granted(node.identity), node.rooted_body, granted(node.title), node.body, node.empty)
            held.add(self.pairs.setdefault(section[:2], section[:2]))
            if node.address.lower() in asked:
                here[node.address.lower()].append(section)
        return _Text(self.git.object_oid("blob", data), here, held)

    def _judged(self, entry: _Entry, address: str, steps: set[tuple[Held, Held]],
                texts: dict[tuple[str, str | None], list[_Text]], otherwise: str | None) -> str | None:
        """The rule's answer, every text of a commit compared with every text of each parent; else `otherwise`."""
        versions: dict[Hashable, Version] = {}
        names: dict[tuple[str, str | None], str] = {}
        for place, found in texts.items():
            holding = [(text, sections) for text in found if (sections := text.here.get(address.lower()))]
            if holding:  # two rows of one key are one document that gives the Address twice
                names[place] = holding[0][0].name if len(holding) == 1 else place[0]
                versions[names[place]] = Version(tuple(section for _, sections in holding for section in sections),
                                                 holding[0][0].held)

        def pairs() -> Iterator[tuple[Hashable, Hashable]]:
            for before, after in steps:
                for old in before & names.keys():
                    self.bound.look()
                    for new in after & names.keys():
                        yield names[old], names[new]

        if otherwise is not None and not versions:
            return otherwise
        return unproved(address, versions, pairs(), entry.lines.get(address, ())) or otherwise


def _recorded(entry: _Entry, locators: dict[tuple[str, int], set[str]], declared: Forms) -> set[Place]:
    """Each place that a locator of the Ledger names for the Entry under a folder that the history declared."""
    registry = entry.registry
    folders = {registry.path, *(form[-1] for forms in declared.values() for prefix, form in forms
                                if prefix in (registry.prefix, *registry.former) and isinstance(form[-1], str))}
    return {(folder, locator[len(LOCATOR_MARK):]) if locator.startswith(LOCATOR_MARK)
            else (locator if folder == ROOT else f"{folder}/{locator}", None)
            for folder in folders for locator in locators[registry.key, entry.number]}
