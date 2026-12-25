"""The proof `tessr fix` asks before it rewrites a Citation of another project's section (ADR-33.2.6.1): that one section
ever stood at the cited Address in the history of the Scope's fetched tip. `unproved` is the rule, a function of data
alone; `_History` reads that history from the Scope's remote, into a repository deleted before the answer; `Proofs` is
what one run asks and is answered."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import traceback
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import IO, Any, NamedTuple, TypeVar

from ..config.config import REGISTRIES_FILE, ROOT, Registry
from ..documents import address as grammar
from ..documents.forms import node_table
from ..documents.rows import LOCATOR_MARK, read_rows
from ..foundation import gitio
from ..foundation.errors import Diagnostic, Rewrite, escaped, operand
from ..foundation.gitio import ITSELF, Completed, Git, Repository, scope_repository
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
PARSE_SECONDS = 1.0
"""How long after the bound the parse of a document may still end by itself, before it is interrupted (`_interrupt`)."""
SAID_BYTES = 1 << 16
_CONTENTLESS = "--filter=blob:none"
_FETCH = ("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--quiet", "--no-tags", "--no-write-fetch-head",
          "--no-auto-maintenance", "--no-write-commit-graph", "--recurse-submodules=no")
_HEADER = re.compile(rb"[0-9a-f]{40,64}(?: [0-9a-f]{40,64})* ?")
MISSING = "an object of it is missing"
CUT_SHORT = "git's answer is cut short"
MOVED_MEANWHILE = "it, or the citation, changed while it was read"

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
    """One text of a document: the sections it holds at the cited Address, and the title and body of each other one."""

    here: tuple[Section, ...]
    elsewhere: frozenset[tuple[str, str]] = frozenset()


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
        if (new.title, new.body) in before.elsewhere or (old.named, old.recorded) in taken:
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
            if one(versions[before], versions[after]):
                leads[first(before)] = first(after)
    if not single or len({first(version) for version in versions}) > 1:
        titles = ", ".join(f'"{escaped(title)}"' for title in sorted({section.named for section in stood}))
        return f"more than one section stood at {address} ({titles})"
    had = {section.named for section in stood}
    while more := {after for title, after, _ in confirmed if title in had} - had:
        had |= more
    leaving = [line for line in lines if line.leaves]
    if not any(line.title in had for line in leaving):
        return f"no line of it names the section that stood at {address}"
    for line in leaving:
        if line.body is None and len({section.body for section in stood if section.named == line.title}) > 1:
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


class _Question(NamedTuple):
    """An `offer`, and what the Scope's tip says of the Entry it cites."""

    offer: Offer
    registry: Registry
    number: int
    places: frozenset[Place]
    lines: tuple[Line, ...]

    @property
    def entry_id(self) -> str:
        return self.registry.entry_id(self.number)


class _Source(NamedTuple):
    """A Scope whose history is asked for: its URL, and its store at the fetched tip."""

    url: str
    view: scopes.Foreign
    granted: identity.Granted
    questions: list[_Question]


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
            sources.append(_Source(urls[scope], view, granted, [_question(view, offer) for offer in asked]))
        return Proofs(git.git_dir().joinpath(*FOLDER), sources)

    def read(self) -> None:
        """The answer to each question, one history after another, beside the engine's queue."""
        until = time.monotonic() + READ_SECONDS
        held = scopes.slot(self.folder)
        free = held.lock.acquire(timeout=READ_SECONDS)
        try:
            for source in self.sources:
                self.answers.update(_answers(self.folder, source, until, held) if free else
                                    dict.fromkeys((question.offer for question in source.questions),
                                                  _too_long(source.view.scope)))
        finally:
            if free:
                held.lock.release()

    def refused(self, finding: Diagnostic, offer: Offer, judged: scopes.Judged) -> Diagnostic | None:
        """What `finding`, which holds the rewrite `offer`, says once its history was read; None where it is proved."""
        why = self.answers.get(offer, _unread(offer.scope, MOVED_MEANWHILE))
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


def _question(view: scopes.Foreign, offer: Offer) -> _Question:
    parsed = grammar.parse(offer.address)
    declared = view.registry_of(parsed.prefix)
    head = view.head(declared.key)
    registry = declared.reading(ledger.former_of(declared.prefix, head.prefixes) if head is not None else ())
    entry = view.judgement(declared).entries[parsed.number]

    def current(address: str | None) -> str | None:
        written = grammar.parse(address) if address is not None else None
        return (registry.prefix + address[len(written.prefix):] if written is not None and written.prefix in registry.former
                else address)

    places = {(registry.path if registry.is_file else entry.path, entry.key)} if entry.path is not None else set()
    for _, entry_id, path in view.moves().relink_lines:
        if current(entry_id) == parsed.entry_id:
            file, _, key = path.partition(LOCATOR_MARK) if registry.is_file else (path, "", "")
            places.add((file, key or None))
    lines = tuple(Line(step.source_title, step.body, current(step.target) != offer.address, step.target_title)
                  for step in view.trail().steps if current(step.source) == offer.address)
    return _Question(offer, registry, parsed.number, frozenset(places), lines)


# -- the read ------------------------------------------------------------------------------------------------------

class _Unread(Exception):
    """The history cannot be read whole: why."""


class _TooLong(Exception):
    """The read's bound has passed."""


def _interrupt(thread: int) -> None:
    """Raise `_TooLong` in `thread` at its next step in Python."""
    import ctypes  # for a document that outlasts the bound alone

    ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread), ctypes.py_object(_TooLong))


def _unread(scope: str, why: str) -> str:
    return f"{scope}'s history cannot be read whole ({why})"


def _too_long(scope: str) -> str:
    return f"{scope}'s history takes longer to read than fix waits ({READ_SECONDS} s)"


def _answers(folder: Path, source: _Source, until: float, held: scopes.Slot) -> dict[Offer, str | None]:
    """Why each rewrite asked of `source` is not proved, None for one that is. Whatever ends the read proves nothing."""
    scope = source.view.scope
    try:
        if folder.exists():
            remove_tree(folder)
        folder.mkdir(parents=True)
        path = Path(tempfile.mkdtemp(dir=folder))
        try:
            return _History(path, source, until, held).answers()
        finally:
            remove_tree(path)
    except _TooLong:
        why = _too_long(scope)
    except _Unread as unread:
        why = _unread(scope, escaped(str(unread)))
    except Exception:
        trace = gitio.stripped(traceback.format_exc(limit=8).strip().replace("\n", " | "))
        print(f"tessr engine {os.getpid()}: the read of the history of {scope} ended in a failure: {trace}",
              file=sys.stderr, flush=True)
        why = _unread(scope, "its read failed, as the engine log says")
    return {question.offer: why for question in source.questions}


State = tuple[str | None, ...]
"""What a commit holds at each path read, the configuration's first: the id of its contents, None for no file."""


class _History:
    """The history of `source`'s tip, read in the empty directory `path`."""

    def __init__(self, path: Path, source: _Source, until: float, held: scopes.Slot):
        self.path, self.source, self.until, self.held = path, source, until, held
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

    def answers(self) -> dict[Offer, str | None]:
        self._fetched_tip()
        locators = self._locators()
        self._walk({path for question in self.source.questions for path, _ in question.places})
        previous = self._previous_tip()
        rewritten = (f"{self.source.view.scope}'s history was rewritten after {previous[:scopes.TIP_HEX]}"
                     if previous is not None and previous not in self.states else None)
        declared = self._declared()
        places = {question.offer: question.places | self._recorded(question, locators, declared)
                  for question in self.source.questions}
        links = self._linked({path for found in places.values() for path, _ in found})
        answers = self._judged({offer: _followed(found, links) for offer, found in places.items()}, declared)
        return {offer: why or rewritten for offer, why in answers.items()}

    # -- git, within the bound ---------------------------------------------------------------------------------

    def _tick(self) -> None:
        if time.monotonic() >= self.until:
            raise _TooLong

    def _run(self, git: Git, *args: str, asked: Iterable[str] = (), read: Callable[[IO[bytes]], T] | None = None,
             watch: Callable[[], str | None] | None = None, answered: bytes | None = None) -> tuple[T | None, bytes]:
        """Run git, `asked` its input: what `read` makes of its output as it comes, and its words. It is ended with
        every process it started once `watch` gives a reason, the read's bound by default, and `read` is then
        interrupted: one hostile document can take minutes to parse. A failure raises, but one whose last words are
        `answered`."""
        self._tick()
        watch = watch or (lambda: scopes.TOO_LONG if time.monotonic() >= self.until else None)
        with tempfile.TemporaryFile() as given, tempfile.TemporaryFile() as err:
            given.write("".join(f"{line}\n" for line in asked).encode("utf-8", "surrogateescape"))
            given.seek(0)
            proc = git.popen(args, given, subprocess.DEVNULL if read is None else subprocess.PIPE, err, True)
            ended: list[str] = []
            done, turn, reading = threading.Event(), threading.Lock(), [threading.get_ident()]

            def leave() -> None:
                with turn:
                    reading.clear()

            def end() -> None:
                while not done.wait(gitio.WATCH_SECONDS):
                    reason = watch()
                    if reason is not None:
                        ended.append(reason)
                        gitio._end_tree(proc)
                        if not done.wait(PARSE_SECONDS):
                            with turn:
                                for thread in reading:
                                    _interrupt(thread)
                        return

            found, cut = None, None
            watcher = threading.Thread(target=end, daemon=True)
            try:
                watcher.start()
                try:
                    found = read(proc.stdout) if read is not None else None
                except _Unread as unread:
                    cut = unread
                leave()
                if proc.stdout is not None:
                    proc.stdout.close()
                proc.wait()
            except BaseException:
                leave()
                done.set()
                if watcher.ident is not None:
                    watcher.join()
                if not ended:
                    gitio._end_tree(proc)
                raise
            done.set()
            watcher.join()
            if ended:
                raise _TooLong if ended[0] == scopes.TOO_LONG else _Unread(ended[0])
            gitio._session_left(proc)
            err.seek(0)
            said = err.read(SAID_BYTES)
            if answered is not None and said.rstrip().endswith(answered):
                return found, said
            failed = gitio._unanswered(args, Completed(proc.returncode, b"", said)) or len(said) == SAID_BYTES
            if failed and (said.strip() or cut is None):
                in_view = gitio.declared(args).where == gitio.IN_VIEW
                named = in_view and gitio._named_objects(said.decode("utf-8", "replace"))
                raise _Unread(MISSING if named else scopes.first_error(said))
            if cut is not None:
                raise cut
            return found, said

    def _fetch(self, *args: str, asked: Iterable[str] = ()) -> None:
        for trace in (self.packet, self.pack):
            trace.unlink(missing_ok=True)
        self._run(self.remote, *_FETCH, *args, asked=asked,
                  watch=scopes.Watch(self.packet, self.pack, self.until, self.held, None))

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
                self._tick()
                match out.readline(256).split():
                    case [name, b"missing"] if name == oid.encode():
                        missing.append(oid)
                    case [name, b"blob", size] if name == oid.encode() and size.isdigit():
                        if int(size) > CONTENT_BYTES:
                            raise _Unread(f"it holds a file of more than {CONTENT_BYTES >> 20} MB")
                        data = out.read(int(size))
                        if len(data) != int(size) or out.read(1) != b"\n":
                            raise _Unread(CUT_SHORT)
                        use(oid, data)
                    case _:
                        raise _Unread(CUT_SHORT)
            return missing

        return self._run(git or self.git, "cat-file", "--batch", asked=oids, read=read)[0] if oids else []

    def _fields(self, out: IO[bytes]) -> Iterator[bytes]:
        """The fields of an answer, each ended by a NUL."""
        rest = b""
        while chunk := out.read(1 << 20):
            self._tick()
            *whole, rest = (rest + chunk).split(b"\0")
            yield from whole
        if rest:
            raise _Unread(CUT_SHORT)

    def _changes(self, out: IO[bytes]) -> Iterator[tuple[list[str], list[tuple[str, str | None, str | None]]]]:
        """Each commit that `--raw -z` lists, as its header names it, with the files it changes: a path, and the id of its
        contents before and after, None where no file stands there."""
        header: list[str] | None = None
        changed: list[tuple[str, str | None, str | None]] = []
        fields = self._fields(out)
        for item in fields:
            words = item.lstrip(b"\n")
            if words.startswith(b":"):
                old, new, before, after, _ = words[1:].decode("ascii").split(" ")
                path = next(fields, None)
                if path is None or header is None:
                    raise _Unread(CUT_SHORT)
                changed.append((path.decode("utf-8", "surrogateescape"), before if old.startswith("100") else None,
                                after if new.startswith("100") else None))
                continue
            if _HEADER.fullmatch(words) is None:
                raise _Unread(CUT_SHORT)
            if header is not None:
                yield header, changed
            header, changed = words.decode("ascii").split(), []
        if header is not None:
            yield header, changed

    # -- the walk ----------------------------------------------------------------------------------------------

    def _walk(self, paths: set[str]) -> None:
        """What each commit holds at `paths`, beside those read before: its first parent's state, and what it changes."""
        self.paths += sorted(paths - set(self.paths))
        at = {path: index for index, path in enumerate(self.paths)}
        if any("\n" in path for path in at):
            raise _Unread("a path of it holds a line feed")
        nothing: State = (None,) * len(at)
        self.states, self.steps = {}, {}
        seen = {nothing: nothing}

        def read(out: IO[bytes]) -> None:
            for (commit, *parents), changed in self._changes(out):
                state = self.states[parents[0]] if parents else nothing
                if changed:
                    held = list(state)
                    for path, _, after in changed:
                        if path in at:
                            held[at[path]] = after
                    state = seen.setdefault(tuple(held), tuple(held))
                self.states[commit] = state
                for parent in parents:
                    if self.states[parent] is not state:
                        self.steps.setdefault((self.states[parent], state), []).append((commit, parent))

        self._run(self.git, "log", "--stdin", "--full-history", "--sparse", "--topo-order", "--reverse",
                  "--diff-merges=first-parent", "--root", "--raw", "--no-abbrev", "--no-renames", "-z",
                  "--format=tformat:%H %P", asked=[self.tip, "--", *(f":(literal){path}" for path in self.paths)],
                  read=read)
        if self.tip not in self.states:
            raise _Unread(CUT_SHORT)

    def _linked(self, paths: set[str]) -> dict[str, set[str]]:
        """The paths that an exact move links to each of `paths`, or to one that such a move leads to: in one commit, one
        goes and the other comes with the same contents."""
        links: dict[str, set[str]] = defaultdict(set)
        done: set[str] = set()
        while fresh := paths - done:
            if not paths <= set(self.paths):
                self._walk(paths)
            at = [index for index, path in enumerate(self.paths) if path in fresh]
            moving = [f"{commit} {parent}" for (before, after), commits in self.steps.items()
                      if any((before[index] is None) != (after[index] is None) for index in at)
                      for commit, parent in commits]
            done |= fresh

            def read(out: IO[bytes], fresh: set[str] = fresh) -> None:
                for _, changed in self._changes(out):
                    gone, come = defaultdict(set), defaultdict(set)
                    for path, before, after in changed:
                        if after is None and before is not None:
                            gone[before].add(path)
                        elif before is None and after is not None:
                            come[after].add(path)
                    for held in gone.keys() & come.keys():
                        for ends, others in ((gone[held], come[held]), (come[held], gone[held])):
                            for path in ends & fresh:
                                links[path] |= others

            if moving:
                self._run(self.git, "diff-tree", "--stdin", "-r", "--raw", "--no-abbrev", "--no-renames", "-z",
                          "--diff-filter=AD", asked=moving, read=read)
            paths = paths.union(*links.values())
        return links

    # -- what the Scope's store says -----------------------------------------------------------------------------

    def _previous_tip(self) -> str | None:
        """The tip that the store keeps as the one before the last fetch that moved it (ADR-33.2.3)."""
        found, _ = self._run(self.source.view.git, "for-each-ref", "--format=%(objectname)",
                             scopes.PREVIOUS + scopes.TIP_REF.removeprefix("refs/"),
                             read=lambda out: out.read(SAID_BYTES).decode("ascii").strip())
        return found or None

    def _locators(self) -> dict[tuple[str, int], set[str]]:
        """Every locator that the Scope's Ledger recorded for each Entry asked of, by Registry and number, in each history
        that a reset joined."""
        asked = {(question.registry.key, question.number) for question in self.source.questions}
        found: dict[tuple[str, int], set[str]] = {entry: set() for entry in asked}
        for key in sorted({key for key, _ in asked}):
            head = self.source.view.refs.get(key)
            if head is None:
                continue
            lists: set[str] = set()

            def listed(out: IO[bytes], lists: set[str] = lists) -> None:
                lists.update(after for _, changed in self._changes(out) for _, _, after in changed if after is not None)

            def recorded(_: str, data: bytes, key: str = key) -> None:
                for row in ledger.parse_entries(data) or ():
                    if row.locator and (key, row.number) in found:
                        found[key, row.number].add(row.locator)

            self._run(self.source.view.git, "log", "--full-history", "--diff-merges=separate", "--root", "--raw",
                      "--no-abbrev", "--no-renames", "-z", "--format=tformat:%H", head, "--", "entries", read=listed)
            if self._held(sorted(lists), recorded, self.source.view.git):
                raise _Unread(MISSING)
        return found

    # -- the proof -----------------------------------------------------------------------------------------------

    def _declared(self) -> dict[str | None, list[tuple[str, tuple[Any, ...]]]]:
        """By the id of a configuration, each prefix that a Registry declares there, with what decides the section that an
        Address of it names, as the file writes it: the storage's kind and path last."""
        found: dict[str | None, list[tuple[str, tuple[Any, ...]]]] = {None: []}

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

    def _recorded(self, question: _Question, locators: dict[tuple[str, int], set[str]],
                  declared: dict[str | None, list[tuple[str, tuple[Any, ...]]]]) -> set[Place]:
        """Each place that a locator of the Ledger names for the Entry under a folder that the history declared."""
        folders = {question.registry.path, *(form[-1] for forms in declared.values() for prefix, form in forms
                                             if prefix in _prefixes(question) and isinstance(form[-1], str))}
        return {(folder, locator[len(LOCATOR_MARK):]) if locator.startswith(LOCATOR_MARK)
                else (locator if folder == ROOT else f"{folder}/{locator}", None)
                for folder in folders for locator in locators[question.registry.key, question.number]}

    def _judged(self, places: dict[Offer, set[Place]], declared: dict[str | None, list[tuple[str, tuple[Any, ...]]]]
                ) -> dict[Offer, str | None]:
        """The rule's answer to each question, over the versions that stood under the tip's storage and form; then, where
        another version did not, that."""
        at = {path: index for index, path in enumerate(self.paths)}
        otherwise: dict[Offer, str] = {}
        stands: dict[Offer, dict[State, dict[Place, str]]] = {}
        wanted: dict[str, dict[tuple[str, int, str | None], list[_Question]]] = defaultdict(lambda: defaultdict(list))
        every = {state for step in self.steps for state in step} | {self.states[self.tip]}
        for question in self.source.questions:
            self._tick()
            prefixes, offer = _prefixes(question), question.offer
            now = next(form for prefix, form in declared[self.states[self.tip][0]] if prefix == question.registry.prefix)
            stands[offer] = {}
            for state in every:
                forms = [form for prefix, form in declared[state[0]] if prefix in prefixes]
                held = {place: oid for place in places[offer] if (oid := state[at[place[0]]]) is not None} if forms else {}
                if held and any(form != now for form in forms):
                    otherwise[offer] = f"{question.entry_id} stood under another storage or form"
                    held = {}
                stands[offer][state] = {place: oid for place, oid in held.items()
                                        if (place[1] is not None) == question.registry.is_file}
            for held in stands[offer].values():
                for (_, key), oid in held.items():
                    asked = wanted[oid][question.registry.key, question.number, key]
                    if question not in asked:
                        asked.append(question)
        texts: dict[tuple[Offer, str, str | None], list[tuple[str, Version]]] = {}

        def read(oid: str, data: bytes) -> None:
            for (_, _, key), questions in wanted[oid].items():
                for text in _documents(data, questions[0].registry, key):
                    self._tick()
                    for question, version in zip(questions, self._versions(text, questions)):
                        if version.here:
                            texts.setdefault((question.offer, oid, key), []).append(
                                (self.git.object_oid("blob", text), version))

        self._contents(wanted, read)
        return {question.offer: self._one(question, stands[question.offer], texts, otherwise.get(question.offer))
                for question in self.source.questions}

    def _versions(self, text: bytes, questions: list[_Question]) -> list[Version]:
        """What `text`, the document of one Entry, holds at the Address of each of `questions`."""
        registry, entry_id = questions[0].registry, questions[0].entry_id
        granted = self.source.granted
        nodes = [(node.address.lower(), Section(granted(node.identity), node.rooted_body, granted(node.title), node.body,
                                                 node.empty))
                 for node in identity.node_facts(self.git, text, entry_id, registry) or ()]
        found = []
        twice: list[tuple[str, Section]] | None = None
        for question in questions:
            address = question.offer.address.lower()
            here = tuple(section for other, section in nodes if other == address)
            if not here:  # an Address that a refused form gives twice is no node there
                if twice is None:
                    twice = [(node.address.lower(), Section("", "", granted(node.title), "", True)) for node in
                             node_table(text, entry_id, registry.form, registry.slugs, row=registry.is_file).nodes]
                here = tuple(section for other, section in twice if other == address)
            found.append(Version(here, frozenset((section.title, section.body) for other, section in nodes
                                                 if other != address)))
        return found

    def _one(self, question: _Question, stands: dict[State, dict[Place, str]],
             texts: dict[tuple[Offer, str, str | None], list[tuple[str, Version]]], otherwise: str | None) -> str | None:
        """The rule's answer, every version of a commit compared with every version of each parent; else `otherwise`."""
        versions: dict[Hashable, Version] = {}
        held: dict[State, set[str]] = {}
        for state, places in stands.items():
            held[state] = set()
            for (_, key), oid in places.items():
                read = texts.get((question.offer, oid, key), [])
                if len(read) > 1:  # two rows of one key are one document that gives the Address twice
                    read = [(oid, Version(tuple(section for _, version in read for section in version.here)))]
                held[state].update(name for name, _ in read)
                versions.update(read)
        if otherwise is not None and not versions:
            return otherwise
        pairs: set[tuple[Hashable, Hashable]] = set()
        for before, after in self.steps:
            self._tick()
            pairs.update((old, new) for old in held[before] for new in held[after])
        return unproved(question.offer.address, versions, pairs, question.lines) or otherwise


def _prefixes(question: _Question) -> tuple[str, ...]:
    return question.registry.prefix, *question.registry.former


def _followed(places: Iterable[Place], links: Mapping[str, set[str]]) -> set[Place]:
    """`places`, and each that exact moves lead to from one of them."""
    found: set[Place] = set()
    pending = list(places)
    while pending:
        place = pending.pop()
        if place not in found:
            found.add(place)
            pending += [(path, place[1]) for path in links.get(place[0], ())]
    return found


def _documents(data: bytes, registry: Registry, key: str | None) -> list[bytes]:
    """The documents that a file holds under `key`: itself, or for a File registry each row of that key."""
    if key is None:
        return [data]
    table = read_rows(data, registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
    return [data[row.start:row.end] for row in (*table.rows, *table.duplicates) if row.key == key]
