"""AC-225: the warm graph answers as a fresh build would (ADR-25.2.10); AC-226's engine read, a terminal line's
`/v1/text-links`; and AC-231: the semantic tokens and the Markdown preview's spans share one classification,
`/v1/citations` with and without `definitions`.

Every test serves the real engine (`Engine`, its HTTP handler and a `Service`) in this process over a fixture clone and
sends `/v1/locate`, `/v1/citers`, `/v1/complete` and `/v1/citations` over HTTP, as `tessr system lsp` does. In process, so
that the test can count the graphs a request builds (the service's `_build_lenient_graph`, wrapped) and audit what a
request reads (a `sys.addaudithook` recorder: every git process spawned, every file opened), and count what AC-231
counts: the classifications computed (`navigation.classification`), the decisions of the routine that classifies an
address (`Classes._decide`), and the paths whose shown text is asked (`WorktreeTree.shown`). A **fresh answer** is the
one another in-process engine, over a new `Service` holding no kept graph, gives to the same request on the same clone.
Answers are compared as the response's status and raw bytes.

Nothing here reads a clock or asserts a duration: the budget is held by a measurement, not a test.
The one source of non-determinism is the thread scheduling of the concurrent test, whose assertion holds for every
interleaving, and whose request orders are drawn from seeded generators."""

from __future__ import annotations

import http.client
import json
import os
import random
import re
import shutil
import sys
import sysconfig
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest

import tessr
from support.reads import windows_arguments
from support.refused import CITES, CITES_TEXT, RECORD, refused_repo
from support.scopes import CITING, names_fixture, scopes_fixture, spelled
from support.view import ok
from support.leaks import threads_started_since
from support.serving import answering, bringing, credential, local_clone, run_engine, stop_engine
from support.words import NOTES as WORD_NOTES, words_fixture
from support.world import SYMLINKS, World, clone_of, run_bounded, write_lf
from tessr import API_VERSION
from tessr.citations import navigation
from tessr.engine.engine import SHUTDOWN_PATH, Engine
from tessr.engine.service import WARM_GIT_FILES, Service, _buffers
from tessr.foundation import gitio
from tessr.foundation.gitio import SCRATCH_PREFIX
from tessr.foundation.wire import BUILD_HEADER, CLIENT_HEADER, DOOR_HEADER, MCP_DOOR, OPEN, build_digest, canonical_json
from tessr.registries import trees


# -- the audit: every git process spawned and every file opened while a recording is on -----------------------------

class _Recorder:
    """The process's one audit hook (an audit hook cannot be removed): it records only while `events` is a list."""

    def __init__(self) -> None:
        self.events: list[tuple[str, object]] | None = None

    def hook(self, event: str, args: tuple) -> None:
        events = self.events
        if events is None:
            return
        if event == "subprocess.Popen":
            argv = windows_arguments(args[1]) if isinstance(args[1], str) else args[1]  # Windows audits one string
            events.append(("spawn", _started_for(tuple(os.fsdecode(arg) for arg in argv), args[3])))
        elif event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            name = os.fsdecode(args[0])
            events.append(("scratch deletion" if not os.path.isabs(name) and _deleting_scratch() else "open", name))
        elif event in ("os.listdir", "os.scandir") and isinstance(args[0], (str, bytes, os.PathLike)):
            events.append(("list", os.fsdecode(args[0])))


def _locates(argv: tuple[str, ...]) -> bool:
    """Whether a git only says where the repository keeps its files and in what object format: a `rev-parse` that names
    no revision and no ref. No answer of a graph comes from it."""
    return argv[:1] == ("rev-parse",) and all(word.startswith("--") or before == "--git-path"
                                              for before, word in zip(argv, argv[1:]))


def _started_for(argv: tuple[str, ...], env) -> tuple[str, ...]:
    """The arguments of a git that reads objects in an object view (ADR-29.2.5), said as one that runs in the clone or
    the Scope store whose objects it reads; any other process's arguments as they are."""
    given = env if env is not None else os.environ
    objects = Path(os.fsdecode(given.get("GIT_OBJECT_DIRECTORY", "")))
    if "/tessera/view/" not in Path(os.fsdecode(given.get("GIT_DIR", ""))).as_posix() or objects.name != "objects":
        return argv
    owner = objects.parent.parent if objects.parent.name == ".git" else objects.parent
    return (argv[0], "-C", str(owner), *(argv[3:] if argv[1:2] == ("-C",) else argv[1:]))


def _deleting_scratch() -> bool:
    """Whether the caller is `tempfile.TemporaryDirectory` deleting its directory: `shutil.rmtree` opens each entry by
    its bare name relative to its parent's descriptor, which the audit event does not carry."""
    frame = sys._getframe(2)
    while frame is not None:
        if frame.f_code.co_filename == tempfile.__file__ and frame.f_code.co_name in ("_rmtree", "cleanup"):
            return True
        frame = frame.f_back
    return False


_RECORDER = _Recorder()
sys.addaudithook(_RECORDER.hook)


@contextmanager
def recording() -> Iterator[list[tuple[str, object]]]:
    events: list[tuple[str, object]] = []
    _RECORDER.events = events
    try:
        yield events
    finally:
        _RECORDER.events = None


def spawned_in(events: list[tuple[str, object]], *directories: Path) -> dict[Path, list[tuple[str, ...]]]:
    """The git processes spawned, by the directory each runs in (`<git> -C <directory>`, a clone or one of its Scope
    stores), each as its arguments after it and after `--no-replace-objects`, `<git>` the file PATH names
    (`gitio.git_program`); a process that is not that git in one of `directories` fails."""
    git = gitio.git_program(os.environ.get("PATH"))
    found: dict[Path, list[tuple[str, ...]]] = {directory: [] for directory in directories}
    allowed = {str(directory): directory for directory in directories}
    for kind, argv in events:
        if kind == "spawn":
            assert argv[:2] == (git, "-C") and argv[2] in allowed, \
                f"a process other than {git} in {[str(directory) for directory in directories]}: {argv}"
            found[allowed[argv[2]]].append(argv[4:] if argv[3] == "--no-replace-objects" else argv[3:])
    return found


def git_commands(events: list[tuple[str, object]], worktree: Path) -> list[tuple[str, ...]]:
    """The git processes spawned, each as its arguments after `<git> -C <worktree>`; one elsewhere fails."""
    return spawned_in(events, worktree)[worktree]


KEY_PROCESSES = sorted([("show-ref", "--head"), ("diff-files", "--name-only", "-z"),
                        ("ls-files", "-z", "-o", "--exclude-standard"), ("check-attr", "-a", "-z", "--stdin"),
                        ("config", "--list", "-z")])
"""The key's five git processes that start together (AC-225): in Local mode, what a request that hits the kept graph
spawns, and nothing else."""


def key_processes(clone: Path) -> list[tuple[str, ...]]:
    """What a request that hits the kept graph spawns (AC-225, AC-226): the five, and one `symbolic-ref` reading each
    remote the clone's configuration declares, the record of that remote's HEAD."""
    remotes = run_bounded(["git", "remote"], cwd=clone, capture_output=True, encoding="utf-8").stdout.split()
    return sorted([*KEY_PROCESSES, *(("symbolic-ref", "--quiet", f"refs/remotes/{name}/HEAD") for name in remotes)])


# -- one engine, served in this process -----------------------------------------------------------------------------

KEY = "6b" * 32


class Door:
    """The engine's HTTP door over a new `Service` of `clone`, its side-effect worker running, every graph its
    service builds for the LSP door's reads counted in `builds`."""

    def __init__(self, clone: Path):
        self.clone = clone
        self.engine = Engine(Service(clone), KEY, clone_of(clone), 600.0, OPEN)
        self.service = answering(self.engine)
        self.builds = 0
        self._count = threading.Lock()
        built = self.service._build_lenient_graph

        def counted(buffers: dict[str, bytes]):
            with self._count:
                self.builds += 1
            return built(buffers)

        self.build = counted
        self.service._build_lenient_graph = counted
        self.serving = run_engine(self.engine)
        self.open = True

    def asking(self):
        """Within it, what a test calls of `service` runs in the environment that `post` brings (ADR-3.2.2)."""
        return self.engine.asked_by("GET", "/v1/status", bringing(self.clone))

    def post(self, path: str, body: dict, mcp: bool = False) -> bytes:
        """One request; its answer as the status, a space and the response's bytes."""
        headers = {**credential(KEY, self.engine.clone, "POST", path), "X-Tessera-API": str(API_VERSION),
                   BUILD_HEADER: build_digest(), "Content-Type": "application/json"}
        if mcp:
            headers.update({DOOR_HEADER: MCP_DOOR, CLIENT_HEADER: CLIENT})
        conn = http.client.HTTPConnection("127.0.0.1", self.engine.port, timeout=120)
        conn.request("POST", path, body=json.dumps(bringing(self.clone, body)).encode("utf-8"), headers=headers)
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return b"%d " % response.status + data

    def answers(self, batch: list[tuple[str, dict]]) -> list[bytes]:
        return [self.post(path, body) for path, body in batch]

    def stop(self) -> None:
        """`/v1/shutdown`, as `tessr system engine stop` sends it; every thread the engine started has ended when this returns
        (`support.serving.stop_engine`), the shutdown answered or not."""
        if self.open:
            self.open = False
            try:
                assert self.post(SHUTDOWN_PATH, {}).startswith(b"200 ")
            finally:
                stop_engine(self.engine, self.serving)


@pytest.fixture
def doors(world: World) -> Iterator[Callable[[Path], Door]]:
    """Opens doors, and stops every one at teardown, even when another's stop fails. Their git runs in this process's environment, which `world` makes
    the world's (`World.sandbox_this_process`), as the git of an engine the world spawns."""
    opened: list[Door] = []

    def open_door(clone: Path) -> Door:
        door = Door(clone)
        opened.append(door)
        return door

    yield open_door
    with ExitStack() as stopping:
        for door in reversed(opened):
            stopping.callback(door.stop)


def test_a_door_whose_shutdown_is_refused_fails_its_stop_and_still_ends_every_thread_its_engine_started(
        world, monkeypatch):
    """A door whose `/v1/shutdown` is not answered 200 fails its own stop, and its engine's threads end all the same.
    On Windows (run 49166675360) AC-225 key 17's engine answered its shutdown 500, and the stop's assertion, made before
    the threads were ended, left `idle_watch`, `watch_connections` and `tessr-head-reader` alive: the session's leak
    check then failed the worker's last test, an unrelated one."""
    before = set(threading.enumerate())
    door = Door(local_clone(world))
    asked = door.post
    monkeypatch.setattr(door, "post", lambda path, body, mcp=False: (
        b"500 {}" if path == SHUTDOWN_PATH else asked(path, body, mcp)))
    with pytest.raises(AssertionError):
        door.stop()
    assert threads_started_since(before) == [], "a door whose shutdown was refused left its engine's threads alive"


def fresh(doors: Callable[[Path], Door], clone: Path, batch: list[tuple[str, dict]]) -> list[bytes]:
    """The fresh answers: an engine holding no kept graph, asked the same requests on the same clone."""
    door = doors(clone)
    found = door.answers(batch)
    door.stop()
    return found


# -- the fixture clone ----------------------------------------------------------------------------------------------

CLIENT = "claude-code"

REGISTRIES = """\
schema = 15

[project]
name = "warm"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[mcp]
clients = ["claude-code"]
"""

DEC_1 = "# DEC-1 — Alpha\n\nFirst.\n\n## Context {#ctx}\n\nText.\n"
README = "# Readme\n\nSee DEC-1.\n\nSee DEC-2.\n\nSee DEC-3.\n"
RULINGS = "# Rulings\n\n## RUL-9 — First ruling\n\nCites DEC-1.\n"
FILES = {"docs/dec/DEC-1.md": DEC_1, "docs/dec/DEC-2.md": "# DEC-2 — Bravo\n\nSecond.\n", "README.md": README,
         "docs/rulings.md": RULINGS, ".gitignore": "scratch/\n"}
DEC_3 = "docs/dec/DEC-3.md"
UNTRACKED_DEC_3 = "# DEC-3 — Charlie\n\nCites DEC-1.\n"
LEDGERS = "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*"


class Clone:
    """The reader clone the engine serves, the writer that allocates for it, and the world they live in. The reader
    holds `DEC-1` (bound, a section `ctx`), `DEC-2` (retired: its citation in README reads its reason), `RUL-9` (a row
    of a file registry) and a README citing `DEC-3`, which the writer has minted but the reader has not fetched, so
    that citation is refused until `fetch` moves the reader's ledger ref."""

    def __init__(self, world: World, registries: str = REGISTRIES, files: dict[str, str] = FILES):
        self.world = world
        remote = world.seeded_remote(registries, files)
        self.remote = remote
        writer = world.clone(remote, "writer")
        assert world.tessr(writer, "adopt", "docs/dec", "docs/rulings.md").code == 0
        assert world.tessr(writer, "retire", "--now", "DEC-2", "--force", "--reason", "superseded").code == 0
        self.path = world.clone(remote, "reader")
        assert world.tessr(self.path, "setup", "converge").code == 0
        minted = world.tessr(writer, "mint", "dec", "Charlie")
        assert minted.code == 0 and minted.out.split() == ["DEC-3", DEC_3], minted.out
        self.dec_3 = (writer / DEC_3).read_bytes()
        assert world.tessr(self.path, "system", "engine", "stop").code == 0

    def git(self, *args: str) -> str:
        return self.world.git(self.path, *args)

    def fetch(self) -> None:
        """The reader's ledger refs moved to the remote's: `DEC-3` allocated."""
        self.git("fetch", "-q", "origin", LEDGERS)

    def write(self, rel: str, text: str | bytes) -> None:
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)

    def git_path(self, name: str) -> Path:
        return self.path / self.git("rev-parse", "--git-path", name)

    def listing(self) -> str:
        """What the key lists of the working tree: the tracked paths whose stat data differs from the index, then the
        untracked, not ignored files."""
        return self.git("diff-files", "--name-only", "-z") + self.git("ls-files", "-z", "-o", "--exclude-standard")


BASE_OVERLAY = {"docs/rulings.md": RULINGS}
"""One buffer open and equal to the disk."""


def reads(overlay: dict[str, str]) -> list[tuple[str, dict]]:
    """The four reads, at positions whose answers the key's inputs change; then the semantic tokens of each buffer."""
    batch = [
        ("/v1/locate", {"path": "README.md", "line": 3, "character": 5}),        # 0: DEC-1, its title
        ("/v1/locate", {"path": "README.md", "line": 7, "character": 5}),        # 1: DEC-3, refused until fetched
        ("/v1/locate", {"path": "docs/rulings.md", "line": 5, "character": 7}),  # 2: the buffer's citation
        ("/v1/locate", {"path": "README.md", "line": 5, "character": 5}),        # 3: DEC-2, retired, its reason
        ("/v1/citers", {"address": "DEC-1", "include_declaration": True}),       # 4
        ("/v1/citers", {"address": "DEC-3", "include_declaration": True}),       # 5
        ("/v1/citers", {"path": "README.md", "line": 5, "character": 5}),        # 6
        ("/v1/complete", {"path": "README.md", "line": 7, "character": 8}),      # 7
        ("/v1/citations", {"path": "README.md"}),                                # 8
        *[("/v1/citations", {"path": path}) for path in sorted(overlay)],
    ]
    return [(path, {**body, "overlay": overlay}) for path, body in batch]


TITLE, DEC_3_LOCATED, BUFFER_CITATION, DEC_1_CITERS, DEC_3_CITERS = 0, 1, 2, 4, 5


Step = tuple[Callable[[], dict[str, str] | None], dict[int, Callable[[bytes, bytes], None]]]
"""A change of one input (returning the buffers it leaves open, or None for unchanged), and, by the index of a read in
`reads`, a check of how that read's answer differs from the one before the change."""


def walk(doors: Callable[[Path], Door], clone: Path, steps: list[Step], overlay: dict[str, str] = BASE_OVERLAY,
         reads_of: Callable[[dict[str, str]], list[tuple[str, dict]]] = reads) -> None:
    """Warm the slot and show a repeat hits it; then for each step: change its one input, and show the first request
    after the change builds, the rest of the reads hit the graph it kept, every answer is the fresh answer, and each
    read the step names differs from its answer before the change as the step says. `reads_of` gives the batch for
    the buffers open."""
    door = doors(clone)
    batch = reads_of(overlay)
    before = door.answers(batch)
    assert door.builds == 1, f"warming built {door.builds} graphs"
    assert door.answers(batch) == before and door.builds == 1, "a repeat with nothing changed did not hit"
    for change, differs in steps:
        changed = change()
        if changed is not None:
            overlay = changed
            batch = reads_of(overlay)
        door.builds = 0
        first = door.post(*batch[0])
        assert door.builds == 1, "the first request after the change did not build"
        after = [first, *door.answers(batch[1:])]
        assert door.builds == 1, f"the reads after the first built {door.builds - 1} more graphs"
        assert after == fresh(doors, clone, batch), "an answer after the change is not the fresh answer"
        for index, differ in differs.items():
            assert after[index] != before[index], f"read {index} answers as before the change: {after[index]!r}"
            differ(before[index], after[index])
        before = after


def holds(needle: bytes, absent: bool = False) -> Callable[[bytes, bytes], None]:
    """A check that the answer after the change holds `needle` and the one before does not (or the reverse)."""
    def check(old: bytes, new: bytes) -> None:
        then, now = (new, old) if absent else (old, new)
        assert needle not in then and needle in now, (needle, old, new)
    return check


# -- a hit ----------------------------------------------------------------------------------------------------------

def cited(address: str) -> dict:
    """The position of the first citation of `address` in `docs/cites.md` (1-based line, its first character)."""
    for number, line in enumerate(CITES_TEXT.split("\n"), start=1):
        if address in line:
            return {"path": CITES, "line": number, "character": line.index(address)}
    raise AssertionError(f"{address} is not cited in {CITES}")


HISTORY_CITED = ["DEC-3", "REL-1", "ITEM-2"]
"""In the refused fixture: a retired entry whose retirement records a reason, a released number, and a removed entry
of a temporary registry, what a request computes lazily from history (`Graph.retirement_reasons`, `release_epochs`,
`removing_commit`)."""


def test_ac225_a_hit_builds_nothing_spawns_the_five_key_processes_and_answers_the_same_bytes(world, doors):
    """Each of the four reads, on a buffer of `docs/cites.md` equal to its disk, `/v1/locate` and `/v1/citers` at each
    citation of `HISTORY_CITED`: the first round computes every lazy member, and each repeat reads it from the kept
    graph, spawning the key's five git processes and nothing else."""
    repo = refused_repo(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    overlay = {CITES: CITES_TEXT}
    batch = [(path, {**cited(address), "overlay": overlay}) for address in HISTORY_CITED
             for path in ("/v1/locate", "/v1/citers")]
    batch += [("/v1/complete", {**cited("DEC-99"), "overlay": overlay}),
              ("/v1/citations", {"path": CITES, "overlay": overlay})]
    door = doors(repo)
    first = door.answers(batch)
    assert door.builds == 1
    for (path, body), answered in zip(batch, first):
        with recording() as events:
            again = door.post(path, body)
        assert again == answered, f"{path} {body}: a hit answered other bytes"
        spawned = sorted(git_commands(events, repo))
        assert spawned == key_processes(repo), f"{path} {body}: a hit spawned {spawned}"
    assert door.builds == 1, f"a hit built {door.builds - 1} graphs"
    assert first == fresh(doors, repo, batch)


# -- one test per input of the key ----------------------------------------------------------------------------------

def test_ac225_key_1_a_fetched_ledger_ref_moved_opens_a_refused_citation(world, doors):
    clone = Clone(world)
    clone.write(DEC_3, clone.dec_3)
    clone.git("add", DEC_3)
    clone.git("commit", "-q", "-m", "DEC-3's document")
    walk(doors, clone.path, [(lambda: clone.fetch(), {DEC_3_LOCATED: holds(b'"docs/dec/DEC-3.md"')})])


def test_ac225_key_2_head_detached_and_moved_to_another_commit_of_the_same_tree(world, doors):
    clone = Clone(world)
    clone.git("checkout", "-q", "--detach")

    def move() -> None:
        tree = clone.git("rev-parse", "HEAD^{tree}")
        other = clone.git("commit-tree", tree, "-p", "HEAD", "-m", "the same tree")
        clone.git("update-ref", "--no-deref", "HEAD", other)
        assert clone.git("rev-parse", "HEAD^{tree}") == tree

    walk(doors, clone.path, [(move, {})])


def test_ac225_key_3_the_index_file_bytes_alone(world, doors):
    clone = Clone(world)
    index = clone.git_path("index")

    def refresh() -> None:
        listed, data = clone.listing(), index.read_bytes()
        found = os.stat(clone.path / "README.md")
        os.utime(clone.path / "README.md", ns=(found.st_atime_ns, found.st_mtime_ns + 10**9))
        clone.git("update-index", "-q", "--refresh")
        assert index.read_bytes() != data, "the refresh left the index file's bytes as they were"
        assert clone.listing() == listed, "the refresh changed the listing: more than the index changed"

    walk(doors, clone.path, [(refresh, {})])


def test_ac225_key_4_a_tracked_file_rewritten_same_length_mtime_restored_changes_the_title(world, doors):
    """The file is already modified when the slot is warmed, so the rewrite leaves the listing as it was and only the
    file's bytes enter the key differently."""
    clone = Clone(world)
    path = clone.path / "docs/dec/DEC-1.md"
    clone.write("docs/dec/DEC-1.md", DEC_1 + "\nEdited.\n")
    listed = clone.listing()
    assert listed == "docs/dec/DEC-1.md\0"

    def rewrite() -> None:
        found = os.stat(path)
        data = path.read_bytes()
        changed = data.replace(b"Alpha", b"Omega")
        assert len(changed) == len(data)
        path.write_bytes(changed)
        os.utime(path, ns=(found.st_atime_ns, found.st_mtime_ns))
        assert os.stat(path).st_mtime_ns == found.st_mtime_ns
        assert clone.listing() == listed

    walk(doors, clone.path, [(rewrite, {TITLE: holds(b"Omega")})])


def test_ac225_key_5_an_untracked_file_added_then_removed(world, doors):
    """The untracked file is `DEC-3`'s document (the id granted, the file never added), cited from the tracked README:
    added, `/v1/locate` at that citation finds it; renamed with the same bytes (only the listing's path changes), it
    no longer finds it, since `DEC-3-charlie.md` is no name of DEC-3's document; renamed back, it finds it again;
    removed, no longer. Its own citation of DEC-1 is among DEC-1's citers while it stands, and only then: the working
    tree's citation table holds its untracked candidates (ADR-26.2.17, `citations.citation_table`)."""
    clone = Clone(world)
    clone.fetch()

    def add() -> None:
        clone.write(DEC_3, UNTRACKED_DEC_3)
        assert clone.listing() == DEC_3 + "\0"

    renamed = "docs/dec/DEC-3-charlie.md"

    def rename() -> None:
        (clone.path / DEC_3).rename(clone.path / renamed)
        assert clone.listing() == renamed + "\0"

    def rename_back() -> None:
        (clone.path / renamed).rename(clone.path / DEC_3)
        assert clone.listing() == DEC_3 + "\0"

    def remove() -> None:
        (clone.path / DEC_3).unlink()

    document = b'"path":"docs/dec/DEC-3.md"'
    walk(doors, clone.path, [(add, {DEC_3_LOCATED: holds(document)}),
                        (rename, {DEC_3_LOCATED: holds(document, absent=True)}),
                        (rename_back, {DEC_3_LOCATED: holds(document)}),
                        (remove, {DEC_3_LOCATED: holds(document, absent=True)})])
    door = doors(clone.path)
    without = door.post(*reads(BASE_OVERLAY)[DEC_1_CITERS])
    add()
    door.builds = 0
    with_file = door.post(*reads(BASE_OVERLAY)[DEC_1_CITERS])
    assert door.builds == 1
    assert b'"path":"docs/dec/DEC-3.md"' not in without, without
    assert b'"path":"docs/dec/DEC-3.md"' in with_file, with_file


def test_ac225_key_6_an_untracked_path_ignored_by_core_excludesfile(world, doors):
    clone = Clone(world)
    clone.fetch()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    excludes = clone.path.parent / "excludes"
    write_lf(excludes, "")
    clone.git("config", "core.excludesFile", str(excludes))

    def ignore() -> None:
        write_lf(excludes, DEC_3 + "\n")
        assert clone.listing() == ""

    walk(doors, clone.path, [(ignore, {DEC_3_LOCATED: holds(b'"docs/dec/DEC-3.md"', absent=True)})])


def test_the_in_process_engine_s_git_reads_the_world_s_global_configuration(world, doors):
    """The untracked `DEC-3` is found until the world's global `core.excludesFile` ignores it: the engine's git reads
    the world's global configuration, not the developer's."""
    clone = Clone(world)
    clone.fetch()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    excludes = world.root / "global-excludes"
    write_lf(excludes, "")
    clone.git("config", "--global", "core.excludesFile", str(excludes))
    door = doors(clone.path)
    document = b'"path":"docs/dec/DEC-3.md"'
    assert document in door.post(*reads(BASE_OVERLAY)[DEC_3_LOCATED])
    write_lf(excludes, DEC_3 + "\n")
    assert clone.listing() == ""
    assert document not in door.post(*reads(BASE_OVERLAY)[DEC_3_LOCATED])


def test_ac225_key_7_an_attribute_on_a_modified_path(world, doors):
    clone = Clone(world)
    clone.write("docs/dec/DEC-2.md", "# DEC-2 — Bravo\n\nSecond, edited.\n")
    assert clone.listing() == "docs/dec/DEC-2.md\0"

    def attribute() -> None:
        write_lf(clone.git_path("info/attributes"), "docs/dec/DEC-2.md -text\n")
        assert "text: unset" in clone.git("check-attr", "text", "docs/dec/DEC-2.md")

    walk(doors, clone.path, [(attribute, {})])


def test_ac225_key_8_a_value_in_an_included_configuration_file(world, doors):
    clone = Clone(world)
    included = clone.git_path("included.cfg")
    write_lf(included, "")
    clone.git("config", "include.path", "included.cfg")

    def configure() -> None:
        write_lf(included, "[warm]\n\tmarker = 1\n")
        assert clone.git("config", "warm.marker") == "1"

    walk(doors, clone.path, [(configure, {})])


@pytest.mark.parametrize("name", ["shallow", "info/grafts", "objects/info/alternates"])
def test_ac225_key_9_a_history_file(world, doors, name):
    clone = Clone(world)
    assert name in WARM_GIT_FILES

    def write() -> None:
        content = (os.fsdecode(clone.remote / "objects") if name == "objects/info/alternates"
                   else clone.git("rev-parse", "HEAD"))
        write_lf(clone.git_path(name), content + "\n")

    walk(doors, clone.path, [(write, {})])


MOVES = ".tessera/moves"


@pytest.mark.parametrize("line, candidate", [
    pytest.param("section\tDEC-1.ctx\tContext\tDEC-1\t\n", None, id="section"),
    pytest.param("adopt\tdocs/dec/later.md\n", "docs/dec/later.md", id="adopt"),
])
def test_ac225_key_10_a_line_appended_to_the_moves_file(world, doors, line, candidate):
    """The moves file is committed, then modified before the slot is warmed, so the step changes its bytes alone: the
    listing of modified and untracked paths, the candidate included, is the same before and after it. `.tessera/`
    lies outside the Citation scope, so only the moves file's own entry in the key makes the step build."""
    clone = Clone(world)
    clone.write(MOVES, "# Moves\n")
    clone.git("add", MOVES)
    clone.git("commit", "-q", "-m", "a moves file")
    clone.write(MOVES, "# Moves\n\n")
    if candidate is not None:
        clone.write(candidate, "# Later\n")
    listed = clone.listing()
    assert MOVES in listed.split("\0"), listed

    def append() -> None:
        clone.write(MOVES, "# Moves\n\n" + line)
        assert clone.listing() == listed

    walk(doors, clone.path, [(append, {})])


def test_ac225_key_10b_a_high_water_mark_ahead_of_the_view(world, doors):
    """The High-water file (ADR-2.2, rule 1): the view of `dec` stands one grant behind, at the head before `DEC-3`,
    and the step writes a mark at the head that granted it, which this clone holds: no ref moves, and the build then
    reads the Ledger at the mark, so only the High-water file's own entry in the key makes the step build."""
    clone = Clone(world)
    clone.fetch()
    view = "refs/tessera/fetched/origin/dec"
    granted = clone.git("rev-parse", view)
    clone.git("update-ref", view, clone.git("rev-parse", f"{view}^"))
    marks = clone.git_path("tessera") / "high-water.json"
    if marks.exists():
        marks.unlink()

    def mark() -> None:
        write_lf(marks, json.dumps({"dec": {"ledger": granted, "counter": 3}}))

    walk(doors, clone.path, [(mark, {})])


def test_ac225_key_11_a_buffer_edit_changes_the_definition(world, doors):
    clone = Clone(world)
    edited = {"docs/rulings.md": RULINGS.replace("Cites DEC-1.", "Cites DEC-2.")}
    walk(doors, clone.path, [(lambda: edited, {BUFFER_CITATION: holds(b'"docs/dec/DEC-2.md"')})])


def test_ac225_key_12_a_buffered_ignored_path_deleted_from_the_disk(world, doors):
    clone = Clone(world)
    clone.write("scratch/notes.md", "See DEC-1.\n")
    overlay = {**BASE_OVERLAY, "scratch/notes.md": "See DEC-1 and DEC-2.\n"}
    assert clone.listing() == ""

    def delete() -> None:
        (clone.path / "scratch/notes.md").unlink()

    walk(doors, clone.path, [(delete, {})], overlay)


def test_ac225_key_13_the_remotes_head_record_alone(world, doors):
    """In remote mode, `git remote set-head origin feature` with `origin/feature` at `origin/main`'s commit, so every
    ref resolves to the object it resolved to before: the next reads answer as an engine holding no graph does, the
    default branch read at `origin/feature` (ADR-1.2); `set-head origin main` brings the first answers back.
    The record's absence needs no test of its own here: `show-ref --head` lists `refs/remotes/origin/HEAD` while it
    exists, so deleting it changes the refs' input too."""
    clone = Clone(world)
    clone.git("push", "-q", "origin", "refs/remotes/origin/main:refs/heads/feature")
    clone.git("fetch", "-q", "origin")
    assert clone.git("rev-parse", "origin/feature") == clone.git("rev-parse", "origin/main")
    door = doors(clone.path)
    batch = reads(BASE_OVERLAY)
    before = door.answers(batch)
    assert door.answers(batch) == before and door.builds == 1, "a repeat with nothing changed did not hit"
    refs = clone.git("show-ref", "--head")
    clone.git("remote", "set-head", "origin", "feature")
    assert clone.git("show-ref", "--head") == refs, "a ref resolves to another object: the record is not alone"
    after = door.answers(batch)
    assert after == fresh(doors, clone.path, batch), "an answer after the change is not the fresh answer"
    clone.git("remote", "set-head", "origin", "main")
    assert door.answers(batch) == before, "the record set back does not answer as before"


# -- input 14: a Scope's store (ADR-25.2.10) ---------------------------------------------------------------------------

STORE_PROCESSES = sorted([("for-each-ref",), ("config", "--list", "-z")])
"""What a request that hits the kept graph spawns in each Scope store holding a `HEAD` (AC-225): its refs and its
configuration."""


def store_of(world: World, clone: Path, scope: str = "pub") -> Path:
    """The store of `scope` in `clone`, as the engine names it: under the clone's absolute git directory."""
    return Path(world.git(clone, "rev-parse", "--absolute-git-dir")) / "tessera" / "scopes" / f"{scope}.git"


def system_fetch(world: World, clone: Path) -> None:
    """`tessr system fetch` in `clone`, its engine stopped after it, so only the in-process doors serve the clone."""
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    assert world.tessr(clone, "system", "engine", "stop").code == 0


def test_ac225_a_hit_on_a_fetched_scope_spawns_the_key_s_processes_and_the_store_s_two(world, doors):
    """In `priv` of the scopes fixture with `pub`'s store fetched, each read repeated with nothing changed builds
    nothing, answers the same bytes and spawns the key's processes in `priv` and the store's two in that store."""
    fixture = scopes_fixture(world)
    system_fetch(world, fixture.priv)
    store = store_of(world, fixture.priv)
    text = (fixture.priv / CITING).read_text("utf-8")
    line = text.split("\n")[2]
    overlay = {CITING: text}
    batch = [("/v1/citations", {"path": CITING, "overlay": overlay}),
             *[("/v1/locate", {"path": CITING, "line": 3, "character": line.index(spelled(token)) + 1,
                               "overlay": overlay}) for token in ("pub::@-1,", "pub::@-9")],
             ("/v1/citers", {"address": spelled("@-1"), "include_declaration": True, "overlay": overlay})]
    door = doors(fixture.priv)
    first = door.answers(batch)
    assert door.builds == 1
    for (path, body), answered in zip(batch, first):
        with recording() as events:
            again = door.post(path, body)
        assert again == answered, f"{path} {body}: a hit answered other bytes"
        spawned = {directory: sorted(argv) for directory, argv in spawned_in(events, fixture.priv, store).items()}
        assert spawned == {fixture.priv: key_processes(fixture.priv), store: STORE_PROCESSES}, \
            f"{path} {body}: a hit spawned {spawned}"
    assert door.builds == 1, f"a hit built {door.builds - 1} graphs"
    assert first == fresh(doors, fixture.priv, batch)


NAMES = "docs/names.md"
FRESH = "pub::Fresh start"


def names_overlay(clone: Path, address: str) -> dict[str, str]:
    """The buffer of input 14: `docs/names.md` citing `pub::Fresh start` and the foreign `address`, staged in `clone`
    with the same bytes, since a buffer is read only where the disk holds a regular file."""
    text = f"# Names\n\nSee {FRESH} and pub::{address}.\n"
    write_lf(clone / NAMES, text)
    run_bounded(["git", "add", NAMES], cwd=clone, check=True)
    return {NAMES: text}


def names_reads(overlay: dict[str, str]) -> list[tuple[str, dict]]:
    """Input 14's reads: the buffer's semantic tokens, then `/v1/locate` at its foreign Address."""
    line = overlay[NAMES].split("\n")[2]
    return [("/v1/citations", {"path": NAMES, "overlay": overlay}),
            ("/v1/locate", {"path": NAMES, "line": 3, "character": line.rindex("pub::") + 1, "overlay": overlay})]


TOKENS = 0


def tokens_at(answer: bytes, column: int) -> list[dict]:
    """The ranges of a `/v1/citations` answer starting on the buffer's third line (`line` is 1-based) at `column`."""
    status, _, body = answer.partition(b" ")
    assert status == b"200", answer
    return [token for token in json.loads(body)["ranges"] if token["line"] == 3 and token["start"] == column]


def fresh_start_token(length_before: int, length_after: int) -> Callable[[bytes, bytes], None]:
    """A check that the token at `pub::Fresh start` is `length_before` characters before the change and `length_after`
    after it."""
    column = len("See ")

    def check(old: bytes, new: bytes) -> None:
        lengths = [[token["end"] - token["start"] for token in tokens_at(answer, column)] for answer in (old, new)]
        assert lengths == [[length_before], [length_after]], (lengths, old, new)
    return check


def declared_fresh_start(world: World, pub: Path) -> None:
    ok(world.tessr(pub, "mint", "lexicon", "Fresh start"), "mint Fresh start")
    world.commit_all(pub, "pub declares Fresh start")
    world.git(pub, "push", "-q", "origin", "main")


def refs_unmoved(world: World, clone: Path, change: Callable[[], None]) -> Callable[[], None]:
    """`change`, asserting that no ref of `clone` moved with it: what changed is outside `clone`'s own refs."""
    def changed() -> None:
        before = world.git(clone, "for-each-ref")
        change()
        assert world.git(clone, "for-each-ref") == before, "a ref of the clone moved"
    return changed


def test_ac225_key_14_a_scope_s_store_created(world, doors):
    """`pub` never fetched, then `tessr system fetch` in `priv` after `pub` declared `Fresh start`: the token covered
    `pub::Fresh`, the name's head, and covers the whole name."""
    fixture = names_fixture(world)
    declared_fresh_start(world, fixture.pub)
    assert world.tessr(fixture.priv, "system", "engine", "stop").code == 0
    overlay = names_overlay(fixture.priv, spelled("@-1"))
    walk(doors, fixture.priv, [(refs_unmoved(world, fixture.priv, lambda: system_fetch(world, fixture.priv)),
                                {TOKENS: fresh_start_token(len("pub::Fresh"), len(FRESH))})],
         overlay, names_reads)


def test_ac225_key_14_the_probe_a_fetch_that_moves_only_a_scope_s_store(world, doors):
    """#106's probe: `priv` fetched, an engine warmed on a buffer citing `pub::Fresh start`, then `pub` declares the
    name and `priv` runs `tessr system fetch`, which moves only `pub`'s store. The warm engine paints the token as the
    fresh engine does, 16 characters, where it kept the head's 10, `pub::Fresh`."""
    fixture = names_fixture(world)
    system_fetch(world, fixture.priv)
    batch = names_reads(names_overlay(fixture.priv, spelled("@-1")))
    door = doors(fixture.priv)
    before = door.post(*batch[TOKENS])
    declared_fresh_start(world, fixture.pub)
    refs_unmoved(world, fixture.priv, lambda: system_fetch(world, fixture.priv))()
    warm, cold = door.post(*batch[TOKENS]), fresh(doors, fixture.priv, batch[:1])[0]
    column = len("See ")
    lengths = [[token["end"] - token["start"] for token in tokens_at(answer, column)] for answer in (before, warm, cold)]
    assert lengths == [[len("pub::Fresh")], [len(FRESH)], [len(FRESH)]], \
        f"before the fetch, the warm engine after it, a fresh engine: {lengths}"
    assert warm == cold


def test_ac225_key_14_a_scope_s_tip_ref_alone_moved(world, doors):
    """The store's tip moved with `git update-ref` in the store, from `pub`'s commit before it declared `Fresh start`
    to the commit that declares it, the store's Ledgers unmoved. `pub` declares it by a row alone, before any Ledger
    act: a name its Ledger binds is a name of the scope whatever the tip holds (`scopes.name_statuses`), so only a
    declaration the Ledger does not record moves the token with the tip."""
    fixture = names_fixture(world)
    system_fetch(world, fixture.priv)
    store = store_of(world, fixture.priv)
    before = world.git(store, "rev-parse", "refs/tessera/tip")
    lexicon = fixture.pub / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8") + "| Fresh start |  | Not bound yet. |\n")
    world.git(fixture.pub, "add", "docs/lexicon.md")
    world.git(fixture.pub, "commit", "-q", "--no-verify", "-m", "a row before its Ledger act")
    world.git(fixture.pub, "push", "-q", "origin", "main")
    system_fetch(world, fixture.priv)
    after = world.git(store, "rev-parse", "refs/tessera/tip")
    assert before != after
    world.git(store, "update-ref", "refs/tessera/tip", before)
    ledgers = world.git(store, "for-each-ref", "refs/tessera/alloc/")

    def move() -> None:
        world.git(store, "update-ref", "refs/tessera/tip", after)
        assert world.git(store, "for-each-ref", "refs/tessera/alloc/") == ledgers

    overlay = names_overlay(fixture.priv, spelled("@-1"))
    walk(doors, fixture.priv, [(refs_unmoved(world, fixture.priv, move),
                                {TOKENS: fresh_start_token(len("pub::Fresh"), len(FRESH))})],
         overlay, names_reads)


def test_ac225_key_14_a_store_directory_without_head_is_listed_and_runs_no_git(world, doors):
    """A directory `<scope>.git` holding no `HEAD`, as a fetch leaves one before its `git init`: it enters the key by
    its name and its `HEAD`'s absence, so the first request after it builds, and no git process runs in it, so the
    key is computed and the repeat hits."""
    clone = Clone(world)
    door = doors(clone.path)
    batch = reads(BASE_OVERLAY)
    before = door.answers(batch)
    assert door.builds == 1
    store = store_of(world, clone.path, "early")
    store.mkdir(parents=True)
    door.builds = 0
    assert door.answers(batch) == before and door.builds == 1, f"the listing built {door.builds} graphs"
    with recording() as events:
        assert door.answers(batch) == before and door.builds == 1, "a repeat did not hit"
    assert spawned_in(events, clone.path, store)[store] == []


def test_ac225_key_14_a_store_renamed_is_a_store_of_another_scope(world, doors):
    """`pub`'s store renamed, its bytes unchanged, to the store of a scope no configuration declares: the store's name
    enters the key, so the next request builds, and `pub::Fresh start` is read as never fetched, its head alone."""
    fixture = names_fixture(world)
    declared_fresh_start(world, fixture.pub)
    system_fetch(world, fixture.priv)
    store = store_of(world, fixture.priv)
    walk(doors, fixture.priv, [(refs_unmoved(world, fixture.priv, lambda: store.rename(store.with_name("zz.git"))),
                                {TOKENS: fresh_start_token(len(FRESH), len("pub::Fresh"))})],
         names_overlay(fixture.priv, spelled("@-1")), names_reads)


def test_ac225_key_14_a_store_git_cannot_read_keeps_nothing(world, doors):
    """A store whose `HEAD` git cannot read: its `for-each-ref` fails, so the key is None and every request builds,
    each answering as a fresh engine."""
    clone = Clone(world)
    store = store_of(world, clone.path, "broken")
    store.mkdir(parents=True)
    write_lf(store / "HEAD", "not a ref\n")
    door = doors(clone.path)
    batch = reads(BASE_OVERLAY)
    first = door.answers(batch)
    assert door.builds == len(batch), f"{door.builds} builds for {len(batch)} requests"
    assert first == fresh(doors, clone.path, batch)


def test_ac225_a_foreign_definition_reads_the_local_clone_s_file_per_request(world, doors):
    """With `pub`'s clone setting set, `/v1/locate` at `pub::@-1` opens its heading in `pub`'s clone. Two lines then
    written above it in that clone, which no key reads: the warm engine builds nothing and its definition follows the
    heading, two lines down, as a fresh engine's does."""
    fixture = scopes_fixture(world)
    system_fetch(world, fixture.priv)
    world.git(fixture.priv, "config", "tessera.scope.pub.clone", str(fixture.pub))
    text = (fixture.priv / CITING).read_text("utf-8")
    line = text.split("\n")[2]
    batch = [("/v1/locate", {"path": CITING, "line": 3, "character": line.index(spelled("pub::@-1,")) + 1,
                             "overlay": {CITING: text}})]
    door = doors(fixture.priv)

    def definition() -> dict:
        status, _, body = door.post(*batch[0]).partition(b" ")
        assert status == b"200", body
        return json.loads(body)["definition"]

    before = definition()
    document = fixture.pub / spelled("docs/adr/@-1.md")
    write_lf(document, "Preface.\n\n" + document.read_text("utf-8"))
    after = definition()
    assert door.builds == 1, f"the clone's file built {door.builds - 1} more graphs"
    assert (after["path"], after["line"]) == (before["path"], before["line"] + 2), (before, after)
    assert door.post(*batch[0]) == fresh(doors, fixture.priv, batch)[0]


def address_refused(before: bool, after: bool) -> Callable[[bytes, bytes], None]:
    """A check that the token at the buffer's foreign Address carries `refused` before the change as `before` says, and
    after it as `after` says."""
    def check(old: bytes, new: bytes) -> None:
        marks = []
        for answer in (old, new):
            status, _, body = answer.partition(b" ")
            assert status == b"200", answer
            ranges = json.loads(body)["ranges"]
            (token,) = [token for token in ranges if token["line"] == 3 and token["start"] == ranges[-1]["start"]]
            marks.append(bool(token.get("refused")))
        assert marks == [before, after], (marks, old, new)
    return check


def test_ac225_key_14_one_ledger_ref_of_a_scope_s_store_alone_moved(world, doors):
    """`pub` grants `@-3`, its document landed with the grant; `priv` fetches it. The store's `adr` Ledger ref alone
    moved with `git update-ref` in the store, from the commit before the grant to the commit that grants it, the tip
    holding `@-3`'s document throughout: the token at `pub::@-3` carries `refused`, then carries none."""
    fixture = names_fixture(world)
    system_fetch(world, fixture.priv)
    store = store_of(world, fixture.priv)
    ledger = "refs/tessera/alloc/adr"
    before = world.git(store, "rev-parse", ledger)
    minted = ok(world.tessr(fixture.pub, "mint", "adr", "Third", "--json"), "mint Third").json()
    assert minted["id"] == spelled("@-3"), minted
    world.commit_all(fixture.pub, "pub: a third decision")
    world.git(fixture.pub, "push", "-q", "origin", "main")
    system_fetch(world, fixture.priv)
    after = world.git(store, "rev-parse", ledger)
    tip = world.git(store, "rev-parse", "refs/tessera/tip")
    assert before != after and world.git(store, "cat-file", "-t", f"{tip}:{minted['path']}") == "blob"
    world.git(store, "update-ref", ledger, before)

    def move() -> None:
        world.git(store, "update-ref", ledger, after)
        assert world.git(store, "rev-parse", "refs/tessera/tip") == tip

    walk(doors, fixture.priv, [(refs_unmoved(world, fixture.priv, move), {TOKENS: address_refused(True, False)})],
         names_overlay(fixture.priv, spelled("@-3")), names_reads)


def _shallow(world: World, store: Path) -> None:
    path = store / "shallow"
    path.write_bytes(path.read_bytes() + (world.git(store, "rev-parse", "refs/tessera/alloc/adr") + "\n").encode())


def _grafts(world: World, store: Path) -> None:
    (store / "info").mkdir(exist_ok=True)
    write_lf(store / "info/grafts", world.git(store, "rev-parse", "refs/tessera/alloc/adr") + "\n")


def _alternates(world: World, store: Path) -> None:
    (store / "objects/info").mkdir(exist_ok=True)
    write_lf(store / "objects/info/alternates", str(store / "objects") + "\n")


def _configured(world: World, store: Path) -> None:
    world.git(store, "config", "tessera.test.value", "set")


def _head(world: World, store: Path) -> None:
    world.git(store, "symbolic-ref", "HEAD", "refs/heads/elsewhere")


@pytest.mark.parametrize("change", [_shallow, _grafts, _alternates, _configured, _head],
                         ids=["shallow", "info/grafts", "objects/info/alternates", "a configuration value", "HEAD"])
def test_ac225_key_14_a_scope_s_history_files_and_configuration(world, doors, change):
    """Each of the store's `shallow`, `info/grafts` and `objects/info/alternates` written, a value set in its
    configuration, or its `HEAD`'s bytes rewritten, nothing else changed: the next request builds and answers as a
    fresh engine."""
    fixture = names_fixture(world)
    system_fetch(world, fixture.priv)
    store = store_of(world, fixture.priv)
    walk(doors, fixture.priv, [(refs_unmoved(world, fixture.priv, lambda: change(world, store)), {})],
         names_overlay(fixture.priv, spelled("@-1")), names_reads)


# -- a torn build, one slot, concurrent requests ---------------------------------------------------------------------

IDENT_DEC_1 = ("# DEC-1 — Alpha\n\nFirst $Id$, and enough words after it for the card's lead to show the expansion.\n"
               "\n## Context {#ctx}\n\nText.\n")
"""`DEC-1` under an `ident` attribute: committed with `$Id$`, which a checkout expands to `$Id: <blob id> $`."""


def test_ac225_key_15_bytes_a_clean_conversion_maps_to_the_index_blob(world, doors):
    """A rewrite of a tracked file that git's stat check sees and its clean conversion maps back to the index's blob:
    under `ident`, the `$Id: …$` expansion in `DEC-1`'s lead paragraph rewritten with the same length and no index
    write, its modification time 10 s after the checkout's (git compares whole seconds here: a rewrite within the
    checkout's second is a write its stat check cannot see). git's content judgement (`ls-files -m`) finds the file unmodified; the build reads the disk's bytes for
    the hover card's lead (`Tree.shown`), so the key, which lists what `diff-files` lists, is a miss and the card
    shows the new bytes."""
    clone = Clone(world, files={**FILES, "docs/dec/DEC-1.md": IDENT_DEC_1,
                                ".gitattributes": "docs/dec/DEC-1.md ident\n"})
    path = clone.path / "docs/dec/DEC-1.md"
    expanded = path.read_bytes()
    found = re.search(rb"\$Id: ([0-9a-f]{40}) \$", expanded)
    assert found is not None, f"the checkout did not expand $Id$: {expanded!r}"
    rewritten = b"0123456789" * 4
    assert rewritten != found.group(1)

    def rewrite() -> None:
        checked_out = os.stat(path)
        path.write_bytes(expanded.replace(found.group(1), rewritten))
        os.utime(path, ns=(checked_out.st_atime_ns, checked_out.st_mtime_ns + 10 * 10**9))
        assert clone.git("ls-files", "-z", "-m") == "", "git's content judgement lists the rewrite: no clean conversion"
        assert clone.listing() == "docs/dec/DEC-1.md\0", f"the key's listing is {clone.listing()!r}"

    walk(doors, clone.path, [(rewrite, {TITLE: holds(rewritten)})])


def test_ac225_key_16_the_tracked_listing_alone(world, doors):
    """Only which tracked path the listing names changes, every path's bytes the key reads as before: with
    `core.trustctime` false, `DEC-1` is warmed modified (`Omega` for `Alpha`, the same length), then its bytes and
    modification time are restored, which takes it off `diff-files`' listing with no index write, while `DEC-2` is
    rewritten with the bytes `DEC-1` held. The key reads one listed file of those bytes before and after; only the
    listing tells the two apart (*differs*: `DEC-1`'s hover title, `Alpha` again)."""
    clone = Clone(world)
    clone.git("config", "core.trustctime", "false")
    dec_1, dec_2 = clone.path / "docs/dec/DEC-1.md", clone.path / "docs/dec/DEC-2.md"
    original, checked_out = dec_1.read_bytes(), os.stat(dec_1)
    omega = original.replace(b"Alpha", b"Omega")
    assert len(omega) == len(original) and omega != original
    dec_1.write_bytes(omega)
    os.utime(dec_1, ns=(checked_out.st_atime_ns, checked_out.st_mtime_ns + 10 * 10**9))
    assert clone.listing() == "docs/dec/DEC-1.md\0", f"the warmed listing is {clone.listing()!r}"

    def move() -> None:
        dec_1.write_bytes(original)
        os.utime(dec_1, ns=(checked_out.st_atime_ns, checked_out.st_mtime_ns))
        dec_2.write_bytes(omega)
        assert clone.listing() == "docs/dec/DEC-2.md\0", f"the listing after the move is {clone.listing()!r}"

    walk(doors, clone.path, [(move, {TITLE: holds(b"Alpha")})])


CONFIGURATION = ".tessera/registries.toml"
UNREADABLE = b'"unreadable_configuration":true'


@SYMLINKS
def test_ac225_key_17_the_configuration_file_as_c1_opens_it_a_symbolic_link_followed(world, doors):
    """`.tessera/registries.toml` is a symbolic link, left in the working tree, to a file git never lists: one in
    `scratch/`, which `.gitignore` ignores, holding the committed configuration's bytes. C1 opens the configuration through the
    link, so its target's bytes are what the build reads, while git's listings name the link alone, every step
    alike, and the key reads the link's target path from the listing. Each step changes only the target: its bytes
    made unreadable TOML (*differs*: `/v1/locate` at the refused `DEC-3` reports the configuration unreadable), its
    bytes restored (*differs*: readable again), the target replaced by a directory (*differs*: unreadable, as C1
    reads no file there) and by the file again (*differs*: readable), then the target removed, the link left dangling
    (*differs*: unreadable), and last written again empty: as unreadable as the dangling link, so the answer need not
    differ, but an empty file is not an absent one, and the request builds."""
    clone = Clone(world)
    target = clone.path / "scratch" / "registries.toml"
    target.parent.mkdir(parents=True, exist_ok=True)
    link = clone.path / CONFIGURATION
    committed = link.read_bytes()
    target.write_bytes(committed)
    link.unlink()
    link.symlink_to(os.path.relpath(target, link.parent))
    listed = clone.listing()
    assert listed == CONFIGURATION + "\0", f"the warmed listing is {listed!r}"

    def unreadable() -> None:
        target.write_bytes(committed + b"\n[[[\n")
        assert clone.listing() == listed, f"the listing after the edit is {clone.listing()!r}"

    def readable() -> None:
        target.write_bytes(committed)
        assert clone.listing() == listed, f"the listing after the restore is {clone.listing()!r}"

    def directory() -> None:
        target.unlink()
        target.mkdir()
        assert clone.listing() == listed, f"the listing with a directory there is {clone.listing()!r}"

    def file_again() -> None:
        target.rmdir()
        readable()

    def removed() -> None:
        target.unlink()
        assert link.is_symlink() and not link.exists(), "the link does not dangle"
        assert clone.listing() == listed, f"the listing after the removal is {clone.listing()!r}"

    def emptied() -> None:
        target.write_bytes(b"")
        assert clone.listing() == listed, f"the listing with an empty target is {clone.listing()!r}"

    walk(doors, clone.path, [(unreadable, {DEC_3_LOCATED: holds(UNREADABLE)}),
                             (readable, {DEC_3_LOCATED: holds(UNREADABLE, absent=True)}),
                             (directory, {DEC_3_LOCATED: holds(UNREADABLE)}),
                             (file_again, {DEC_3_LOCATED: holds(UNREADABLE, absent=True)}),
                             (removed, {DEC_3_LOCATED: holds(UNREADABLE)}),
                             (emptied, {})])


@SYMLINKS
def test_ac225_key_17_a_configuration_linked_out_of_the_clone_is_refused_whatever_its_target_holds(world, doors):
    # refs: AC-draft-32c1f8-12
    """`.tessera/registries.toml` leads to an ignored file of the clone that holds the committed configuration, then to
    a file outside with the same bytes, then back. The graph kept for the first is not served for the second: each read
    is refused, the same whether the file outside holds that configuration, another text or nothing, and the reads
    answer again once the link leads inside."""
    clone = Clone(world)
    link = clone.path / CONFIGURATION
    inside, outside = clone.path / "scratch" / "registries.toml", clone.path.parent / "registries.toml"
    committed = link.read_bytes()
    inside.parent.mkdir(parents=True, exist_ok=True)

    def leads_to(target: Path) -> None:
        link.unlink()
        link.symlink_to(os.path.relpath(target, link.parent))

    for target in (inside, outside):
        target.write_bytes(committed)
    leads_to(inside)
    door, batch = doors(clone.path), reads(BASE_OVERLAY)
    served = door.answers(batch)
    assert all(answer.startswith(b"200 ") for answer in served), served
    leads_to(outside)
    refused = door.answers(batch)
    assert all(b"E-ENGINE-UNREACHABLE" in answer and not answer.startswith(b"200 ") for answer in refused), refused
    [error] = json.loads(refused[DEC_3_LOCATED].partition(b" ")[2])["error"]
    found = error["found"]
    assert CONFIGURATION in found and os.path.relpath(outside, link.parent) in found, found
    outside.write_bytes(committed + b"\n[[[\n")
    assert door.answers(batch) == refused
    outside.unlink()
    assert door.answers(batch) == refused
    leads_to(inside)
    assert door.answers(batch) == served


def test_ac225_a_torn_build_answers_its_request_and_keeps_nothing(world, doors):
    """A cited title changed from inside the build, before the build reads it: the request is answered, nothing is
    kept. The title is then put back, so that the next request's key equals the one computed before the torn build:
    were the torn graph kept under that key, the next request would answer `Omega` from it. `DEC-1` is touched first,
    its bytes unchanged, so that `diff-files` lists it before the build as after the title is put back with the
    touched modification time: a write within the checkout's second would otherwise read as unchanged to git, which
    compares whole seconds here, and leave the listing empty."""
    clone = Clone(world)
    path = clone.path / "docs/dec/DEC-1.md"
    original = path.read_bytes()
    found = os.stat(path)
    os.utime(path, ns=(found.st_atime_ns, found.st_mtime_ns + 10**9))
    listed = clone.listing()
    assert listed == "docs/dec/DEC-1.md\0", f"touched, DEC-1 is not listed: {listed!r}"
    door = doors(clone.path)
    batch = reads(BASE_OVERLAY)
    counted = door.build

    def torn(buffers: dict[str, bytes]):
        path.write_bytes(original.replace(b"Alpha", b"Omega"))
        return counted(buffers)

    door.service._build_lenient_graph = torn
    answered = door.post(*batch[TITLE])
    door.service._build_lenient_graph = counted
    assert answered.startswith(b"200 ") and b"Omega" in answered, answered
    assert door.service._warm is None, "a torn build was kept"
    path.write_bytes(original)
    os.utime(path, ns=(found.st_atime_ns, found.st_mtime_ns + 10**9))
    assert clone.listing() == listed, "putting the title back left the listing changed"
    again = door.post(*batch[TITLE])
    assert door.builds == 2, "the request after a torn build did not build"
    assert again == fresh(doors, clone.path, batch[TITLE:TITLE + 1])[0] and b"Alpha" in again, again


def test_ac225_one_slot_buffers_a_then_b_then_a_builds_three_times(world, doors):
    clone = Clone(world)
    door = doors(clone.path)
    a = reads(BASE_OVERLAY)[TITLE]
    b = reads({"docs/rulings.md": RULINGS.replace("Cites DEC-1.", "Cites DEC-2.")})[TITLE]
    for request in (a, b, a):
        door.post(*request)
    assert door.builds == 3, f"buffers A, B, A built {door.builds} graphs"


ROUNDS, THREADS = 3, 8


def concurrently_on_a_kept_graph(doors: Callable[[Path], Door], clone: Path, batch: list[tuple[str, dict]],
                                 overlay: dict[str, str]) -> None:
    """Each round keeps a graph built by `_lenient_graph` alone over `overlay`, so none of its lazily computed members
    (the citation table among them) was computed, then 8 threads send every request of `batch`, each in its own seeded
    order, at once: every answer is the one the request gets sent one at a time, and nothing builds another graph."""
    serial = fresh(doors, clone, batch)
    for round_ in range(ROUNDS):
        door = doors(clone)
        with door.asking():
            door.service.begin_operation()
            graph, _ = door.service._lenient_graph(overlay)
        assert door.service._warm is not None and door.service._warm.graph is graph
        assert "table" not in vars(graph), "the citation table was computed before the round"
        assert graph._classifications == {}, "a classification was computed before the round"
        start = threading.Barrier(THREADS)
        found: dict[tuple[int, int], bytes] = {}
        failures: list[BaseException] = []

        def send(seed: int) -> None:
            order = list(range(len(batch)))
            random.Random(seed).shuffle(order)
            try:
                start.wait(timeout=60)
                for index in order:
                    found[(seed, index)] = door.post(*batch[index])
            except BaseException as exc:  # reported by the test thread
                failures.append(exc)

        threads = [threading.Thread(target=send, args=(round_ * THREADS + seed,)) for seed in range(THREADS)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=300)
        assert not failures, failures
        assert len(found) == THREADS * len(batch)
        differing = sorted((seed, index) for (seed, index), got in found.items() if got != serial[index])
        assert not differing, f"round {round_}: answers differing from one at a time: {differing}"
        assert door.builds == 1, f"round {round_}: requests on the kept graph built {door.builds - 1} graphs"
        door.stop()


def test_ac225_concurrent_requests_on_a_kept_graph_answer_as_one_at_a_time(world, doors):
    concurrently_on_a_kept_graph(doors, Clone(world).path, reads(BASE_OVERLAY), BASE_OVERLAY)


# -- what never reads the slot, and what drops it -------------------------------------------------------------------

README_B = "# Readme\n\nSee DEC-1.ctx.\n\nSee DEC-2.\n\nSee DEC-3.\n\nAlso DEC-1 and DEC-9.\n"


def scope_reads() -> list[tuple[str, dict, bool]]:
    """`/v1/locate`, then the reads that never use the slot: diagnostics, rename, `tessr.brief`, the MCP door's
    citers."""
    at = {"path": "README.md", "line": 3, "overlay": BASE_OVERLAY}
    return [("/v1/locate", {**at, "character": 5}, False),
            ("/v1/check", {"tree": "worktree", "overlay": BASE_OVERLAY, "units": "utf-16"}, False),
            ("/v1/rename", {**at, "character": 11}, False),
            ("/v1/brief", {**at, "character": 5}, False),
            ("/v1/citers", {"address": "DEC-1"}, True)]


def test_ac225_scope_a_wrong_graph_kept_answers_locate_only(world, doors):
    """The slot is given the graph of README as it stood (A) under the key of README as it stands (B): `/v1/locate`
    answers from it, as A; diagnostics, rename, `tessr.brief` and the MCP door's citers answer B, the fresh answer.
    Every read answers A and B differently, so each comparison tells which graph it read."""
    clone = Clone(world)
    door = doors(clone.path)
    asked = scope_reads()
    as_a = [door.post(path, body, mcp) for path, body, mcp in asked]
    assert door.service._warm is not None
    write_lf(clone.path / "README.md", README_B)
    with door.asking():
        key = door.service._warm_key(_buffers(BASE_OVERLAY))
    assert key is not None and key != door.service._warm.key
    door.service._warm = door.service._warm._replace(key=key)
    builds = door.builds
    scoped = [door.post(path, body, mcp) for path, body, mcp in asked]
    probe = doors(clone.path)
    as_b = [probe.post(path, body, mcp) for path, body, mcp in asked]
    probe.stop()
    for (path, _, _), a, b in zip(asked, as_a, as_b):
        assert a != b, f"{path} answers A and B alike: the test cannot tell which graph it read"
    assert door.builds == builds, "a read built a lenient graph"
    assert scoped[0] == as_a[0], "/v1/locate did not answer from the kept graph"
    for (path, _, mcp), got, b in zip(asked[1:], scoped[1:], as_b[1:]):
        assert got == b, f"{path}{' (MCP)' if mcp else ''} did not give the fresh answer: {got!r}"


def test_ac225_dropped_by_index_rebuild(world, doors):
    clone = Clone(world)
    door = doors(clone.path)
    request = reads(BASE_OVERLAY)[TITLE]
    door.post(*request)
    door.post(*request)
    assert door.builds == 1
    assert door.post("/v1/index", {}).startswith(b"200 ")
    assert door.service._warm is None
    door.post(*request)
    assert door.builds == 2, "the request after tessr system index rebuild did not build"


def test_ac225_dropped_by_deleting_the_index_directory(world, doors):
    clone = Clone(world)
    door = doors(clone.path)
    request = reads(BASE_OVERLAY)[TITLE]
    door.post(*request)
    door.post(*request)
    assert door.builds == 1
    shutil.rmtree(clone.path / ".git/tessera/index")
    door.post(*request)
    assert door.builds == 2, "the request after the index directory was deleted did not build"


def test_ac225_dropped_by_stopping_the_engine(world, doors):
    clone = Clone(world)
    door = doors(clone.path)
    request = reads(BASE_OVERLAY)[TITLE]
    first = door.post(*request)
    door.post(*request)
    assert door.builds == 1
    door.stop()
    restarted = doors(clone.path)
    assert restarted.post(*request) == first
    assert restarted.builds == 1, "the first request of a restarted engine did not build"


# -- the git index is never written -----------------------------------------------------------------------------------

def session_requests(overlay: dict[str, str]) -> list[tuple[str, dict, bool]]:
    """Every request a session sends: the four reads and the semantic tokens (`reads`), a terminal line's links, then
    the requests that never use the slot (`scope_reads`: diagnostics, rename, `tessr.brief`, the MCP door's citers,
    which reads the working tree's stamp)."""
    asked = [(path, body, False) for path, body in reads(overlay)]
    asked.append((*text_links(TERMINAL_LINES[1], overlay), False))
    asked += [(path, {**body, "overlay": overlay}, mcp) for path, body, mcp in scope_reads()[1:]]
    asked.append(("/v1/check", {"tree": "worktree", "changed": True, "index_file": None, "overlay": overlay,
                                "units": "utf-16"}, False))
    return asked


def test_ac225_the_git_index_is_never_written_with_a_tracked_file_s_stat_data_stale(world, doors):
    """`README.md` is touched, its bytes unchanged, so the index's stat data for it is stale and any refresh would
    rewrite the index file. Every request of a session, cold (a new engine, nothing kept), warm (a repeat that hits)
    and cold again (after a buffer edit, which builds), leaves the index file's bytes as they were. Last, `git status`
    run with optional locks allowed rewrites the file, so its bytes are shown able to change."""
    clone = Clone(world)
    index = clone.git_path("index")
    readme = clone.path / "README.md"
    found = os.stat(readme)
    os.utime(readme, ns=(found.st_atime_ns, found.st_mtime_ns + 10**9))
    before = index.read_bytes()
    door = doors(clone.path)
    edited = {**BASE_OVERLAY, "docs/rulings.md": RULINGS + "\nAlso DEC-2.\n"}
    for phase, overlay in (("cold", BASE_OVERLAY), ("warm", BASE_OVERLAY), ("after a buffer edit", edited)):
        for path, body, mcp in session_requests(overlay):
            answered = door.post(path, body, mcp)
            assert answered.startswith(b"200 "), (phase, path, answered)
            assert index.read_bytes() == before, f"{phase}: {path}{' (MCP)' if mcp else ''} wrote the git index"
    assert door.builds == 2, f"the session built {door.builds} graphs: cold, then after the buffer edit"
    refreshed = run_bounded(["git", "status", "--porcelain"], cwd=clone.path,
                            env={**world.env, "GIT_OPTIONAL_LOCKS": "1"}, capture_output=True)
    assert refreshed.returncode == 0, refreshed.stderr
    assert index.read_bytes() != before, "git status left the index as it was: its stat data was not stale"


# -- the fence --------------------------------------------------------------------------------------------------------

VERSION_SOURCE = tessr.PACKAGE_DIRECTORY.parents[1] / "pyproject.toml"
"""The file a package imported from its source tree states the product's version in (ADR-3.2, `tessr.stated_version`),
read once per process at the first answer that names the version and kept. It is the package's, not the clone's: an
installed package reads its `dist-info` `METADATA` instead, under an interpreter library root the fence admits. Admitted
by name, so the verdict never depends on whether an earlier test of the worker already read it."""

SCRATCH_DIRECTORIES = (Path(tempfile.gettempdir()), SCRATCH_PREFIX)
"""The one place outside the clone and the package the build may open: a directory `tessr-objects-*` directly under
the system temporary directory, where `Git.committed_bytes` keeps the scratch object store `hash-object -w` writes into
for each modified or buffered path whose blob git converted and the repository does not hold, deleted before it
returns. Not the whole temporary directory: this suite's own
`tmp_path` lies under it, so declaring it would admit a read of a sibling clone or the remote."""

FENCED_GIT = {
    ("-c", "core.safecrlf=false", "cat-file", "--batch"),
    ("-c", "core.safecrlf=false", "hash-object", "-w", "--stdin", "--path=docs/rulings.md"),
    ("-c", "core.safecrlf=false", "hash-object", "-w", "--stdin-paths"),
    ("-c", "core.safecrlf=false", "hash-object", "--stdin", "--path=docs/rulings.md"),
    ("-c", "core.safecrlf=false", "hash-object", "--stdin-paths"),
    ("cat-file", "--batch"),
    ("check-attr", "-a", "-z", "--stdin"),
    ("check-ref-format", "refs/heads/main"),
    ("config", "--list", "-z"),
    ("diff-files", "--name-only", "-z"),
    ("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/fetched/origin/",
     "refs/tessera/fetched-reset/origin/", "refs/tessera/fetched-floor/origin/", "refs/tessera/fetched-cleared/origin"),
    ("log", "--first-parent", "--format=%H", "<oid>"),
    ("ls-files", "-s", "-z"),
    ("ls-files", "-z", "-o", "--exclude-standard"),
    ("ls-files", "-z", "-s", "--cached", "--others", "--exclude-standard", "--", ":(literal)docs/dec",
     ":(literal)docs/rulings.md"),
    ("remote",),
    ("rev-parse", "--git-path", "index", "--git-path", "shallow", "--git-path", "info/grafts", "--git-path",
     "objects/info/alternates"),
    ("rev-parse", "--git-path", "objects"),
    ("rev-parse", "--is-shallow-repository"),
    ("rev-parse", "--show-object-format"),
    ("rev-list", "<oid>"),
    ("rev-parse", "--verify", "--quiet", "HEAD"),
    ("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main"),
    ("show-ref", "--head"),
    ("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"),
}
"""The git processes a cold build and the four reads spawn on the fence's clone when AC-225 lands, each as its
arguments after `git -C <worktree>`, an object id written `<oid>`. A process not in this set is a read the key's table
(ADR-25.2.10) has not been checked against."""


def _shape(argv: tuple[str, ...]) -> tuple[str, ...]:
    return tuple("<oid>" if len(arg) in (40, 64) and all(c in "0123456789abcdef" for c in arg) else arg
                 for arg in argv)


def _declared_file(clone: Path, name: str, *stores_and_clone_files: Path) -> bool:
    """A file the fence admits: the working tree, the derived index, the key's own git files, the High-water file and
    the listing of the Scope stores' directory (ADR-25.2.10's table), the package and the file it states its version
    in, the interpreter's library, the null device, or a scratch object directory; and of each store given, the files
    the key reads in it; and each other file given, a local clone's file a foreign definition reads per request."""
    path = Path(os.path.abspath(name))
    git_dir = clone / ".git"
    located = {git_dir / "index", git_dir / "shallow", git_dir / "info/grafts", git_dir / "objects/info/alternates",
               git_dir / "tessera/high-water.json", git_dir / "tessera/scopes"}
    for given in stores_and_clone_files:
        if given.name.endswith(".git"):
            located |= {given / "HEAD", *(given / item for item in WARM_GIT_FILES[1:])}
        else:
            located.add(given)
    library = {Path(sysconfig.get_path(scheme)) for scheme in ("stdlib", "platstdlib", "purelib", "platlib")}
    temporary, prefix = SCRATCH_DIRECTORIES
    scratch = path.is_relative_to(temporary) and len(path.relative_to(temporary).parts) >= 1 \
        and path.relative_to(temporary).parts[0].startswith(prefix)
    return (name == os.devnull or path == Path(os.devnull)  # Windows' `nul` is no path abspath keeps whole
            or (path.is_relative_to(clone) and not path.is_relative_to(git_dir))
            or path.is_relative_to(git_dir / "tessera/index")
            or path.is_relative_to(git_dir / "tessera/view")  # the engine's own, which it writes (ADR-29.2.5)
            or path in located
            or path.is_relative_to(Path(tessr.__file__).parent)
            or path == VERSION_SOURCE
            or any(path.is_relative_to(root) for root in library)
            or scratch)


def test_ac225_the_fence_a_cold_build_reads_only_the_declared_set(world, doors):
    """A cold build and the four reads on a clone exercising every read path the fixture has: a fetched ledger, a
    retired entry, a file registry, a modified tracked file, an untracked document and a buffer."""
    clone = Clone(world)
    clone.fetch()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    clone.write("docs/dec/DEC-2.md", "# DEC-2 — Bravo\n\nSecond, edited.\n")
    tempfile.gettempdir()  # the temporary directory's first lookup probes it with a file: done before the audit
    door = doors(clone.path)
    with recording() as events:
        door.answers(reads(BASE_OVERLAY))
    assert door.builds == 1
    spawned = {_shape(argv) for argv in git_commands(events, clone.path) if not _locates(argv)}
    assert spawned <= FENCED_GIT, f"git processes outside the declared set: {sorted(spawned - FENCED_GIT)}"
    hashed = [argv for argv in git_commands(events, clone.path) if "hash-object" in argv]
    assert any("--stdin-paths" in argv for argv in hashed), "the modified and the untracked path were not hashed"
    assert any(argv[-1] == "--path=docs/rulings.md" for argv in hashed), "the buffer was not hashed"
    opened = sorted({name for kind, name in events if kind in ("open", "list")
                     if not _declared_file(clone.path, str(name))})
    assert not opened, f"files outside the declared set: {opened}"



SCOPE_FENCED_GIT: dict[str, set[tuple[str, ...]]] = {
    "clone": {
        ("-c", "core.safecrlf=false", "hash-object", "--stdin", "--path=docs/names.md"),
        ("cat-file", "--batch"),
        ("check-attr", "-a", "-z", "--stdin"),
        ("config", "--get", "tessera.scope.pub.clone"),
        ("config", "--list", "-z"),
        ("diff-files", "--name-only", "-z"),
        ("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/fetched/origin/",
         "refs/tessera/fetched-reset/origin/", "refs/tessera/fetched-floor/origin/",
         "refs/tessera/fetched-cleared/origin"),
        ("ls-files", "-s", "-z"),
        ("ls-files", "-z", "-o", "--exclude-standard"),
        ("ls-files", "-z", "-s", "--cached", "--others", "--exclude-standard", "--", ":(literal)docs/adr",
         ":(literal)docs/design-notes"),
        ("remote",),
        ("rev-parse", "--git-path", "index", "--git-path", "shallow", "--git-path", "info/grafts", "--git-path",
         "objects/info/alternates"),
        ("rev-parse", "--is-shallow-repository"),
        ("rev-parse", "--show-object-format"),
        ("rev-parse", "--verify", "--quiet", "HEAD"),
        ("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main"),
        ("show-ref", "--head"),
        ("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"),
    },
    "store": {
        *(("log", "--full-history", "--diff-merges=first-parent", "--root", "--raw",
           "--no-renames", "--no-abbrev", "-z", "--format=%x01%H", "<oid>", "--", path)
          for path in (".tessera/registries.toml", "docs/lexicon.md")),
        ("cat-file", "--batch"),
        ("config", "--list", "-z"),
        ("for-each-ref",),
        ("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/alloc/", "refs/tessera/reset/",
         "refs/tessera/floor/", "refs/tessera/tip", "refs/tessera/identity"),
        *(("ls-tree", "-r", "-z", "--full-tree", "<oid>", "--", path) for path in ("docs/adr", "docs/design-notes")),
    },
}
"""The git processes a cold build citing a fetched Scope's Address and name, and the reads at them, spawn on the
names fixture of scopes (AC-225's fence), by directory: `priv`, the clone, and `pub`'s store. Each as its arguments
after `git -C <directory>`, an object id written `<oid>`."""


def test_ac225_the_fence_a_cold_build_citing_a_fetched_scope_reads_only_the_declared_set(world, doors):
    """The fence on the names fixture of scopes: in `priv` with `pub`'s store fetched and `pub`'s clone setting set, a
    cold build citing `pub::@-1` (`@` spelled as the prefix) and `pub::Ledger` and the reads at them: every git process
    runs in `priv` or in `pub`'s store, each one's subcommand in the set declared for its directory, and every file
    opened is in the declared set, the store's own read by the key."""
    fixture = names_fixture(world)
    system_fetch(world, fixture.priv)
    world.git(fixture.priv, "config", "tessera.scope.pub.clone", str(fixture.pub))
    store = store_of(world, fixture.priv)
    text = spelled("# Names\n\nSee pub::@-1 and pub::Ledger.\n")
    write_lf(fixture.priv / NAMES, text)
    world.git(fixture.priv, "add", NAMES)
    overlay = {NAMES: text}
    batch = [("/v1/citations", {"path": NAMES, "overlay": overlay}),
             ("/v1/locate", {"path": NAMES, "line": 3, "character": len("See pub::"), "overlay": overlay})]
    tempfile.gettempdir()
    door = doors(fixture.priv)
    with recording() as events:
        answers = door.answers(batch)
    assert door.builds == 1
    assert b'"definition":{"character":0' in answers[1], answers[1]
    spawned = spawned_in(events, fixture.priv, store)
    for name, directory in (("clone", fixture.priv), ("store", store)):
        shapes = {_shape(argv) for argv in spawned[directory] if not _locates(argv)}
        assert shapes <= SCOPE_FENCED_GIT[name], \
            f"git processes in {name} outside the declared set: {sorted(shapes - SCOPE_FENCED_GIT[name])}"
    opened = sorted({path for kind, path in events if kind in ("open", "list")
                     if not _declared_file(fixture.priv, str(path), store, fixture.pub / spelled("docs/adr/@-1.md"))})
    assert not opened, f"files outside the declared set: {opened}"


# -- AC-444: a word completion and its resolve read the kept graph -------------------------------------------------

WORD_LINE = "The l"
WORD_OVERLAY = {WORD_NOTES: "# Notes\n\nPlain notes.\nThe l\n"}
WORD_READS = [("/v1/complete", {"path": WORD_NOTES, "line": 4, "character": len(WORD_LINE), "overlay": WORD_OVERLAY}),
              ("/v1/complete", {"path": WORD_NOTES, "card": "Ledger", "overlay": WORD_OVERLAY})]
"""A completion at the end of `The l` in `docs/notes.md`, and the resolve of its item `Ledger`."""


def test_ac444_a_hit_builds_nothing_and_spawns_the_keys_processes(world, doors):
    """AC-444: on the words fixture, the completion and the resolve, repeated with nothing changed, build no graph,
    spawn exactly the git processes of the graph's key, and answer the same bytes."""
    repo = words_fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    door = doors(repo)
    first = door.answers(WORD_READS)
    assert door.builds == 1 and b'"Ledger"' in first[0] and b'"card"' in first[1], first
    for (path, body), answered in zip(WORD_READS, first):
        with recording() as events:
            again = door.post(path, body)
        assert again == answered, f"{path} {body}: a hit answered other bytes"
        spawned = sorted(git_commands(events, repo))
        assert spawned == key_processes(repo), f"{path} {body}: a hit spawned {spawned}"
    assert door.builds == 1, f"a hit built {door.builds - 1} graphs"


def test_ac444_the_fence_a_completion_and_a_resolve_add_no_read_to_a_cold_build(world, doors):
    """AC-444, under AC-225's audit of reads: a cold build answering the completion and the resolve spawns no git
    subcommand that the same cold build answering `/v1/citations` of the same buffer does not, and opens no file
    outside the declared set: the two reads add nothing to the graph's build. (`FENCED_GIT` holds the shapes of
    AC-225's own fixture, which declares no Global registry; this fixture's build also reads the declaring file's
    history, so its set is measured, not listed.)"""
    repo = words_fixture(world)
    tempfile.gettempdir()
    spawned = {}
    for name, batch in (("build", [("/v1/citations", {"path": WORD_NOTES, "overlay": WORD_OVERLAY})]),
                        ("words", WORD_READS)):
        assert world.tessr(repo, "system", "engine", "stop").code == 0
        door = doors(repo)
        with recording() as events:
            door.answers(batch)
        assert door.builds == 1, name
        spawned[name] = {_shape(argv) for argv in git_commands(events, repo)}
        opened = sorted({path for kind, path in events if kind in ("open", "list")
                         if not _declared_file(repo, str(path))})
        assert not opened, f"{name}: files outside the declared set: {opened}"
    assert spawned["words"] <= spawned["build"], \
        f"git processes the completion and the resolve added: {sorted(spawned['words'] - spawned['build'])}"


# -- a session ------------------------------------------------------------------------------------------------------

SESSION_STEPS = 200


def test_ac225_ac231_a_session_of_200_steps_answers_as_fresh_builds(world, doors):
    """200 steps drawn from a seeded generator, each one change of an input of the key (toggled) or a buffer edit;
    after each, one read of each kind, then (AC-231, never stale) `/v1/citations` with `definitions` on the same
    document, byte-identical to the fresh answers."""
    clone = Clone(world)
    clone.fetch()
    dec_1 = clone.path / "docs/dec/DEC-1.md"
    included = clone.git_path("included.cfg")
    write_lf(included, "")
    clone.git("config", "include.path", "included.cfg")
    attributes, moves = clone.git_path("info/attributes"), clone.path / ".tessera/moves"
    clone.write("docs/dec/DEC-draft-abc123-1.md", "# DEC-draft-abc123-1 — Delta\n\nCites DEC-1.\n")
    state = {"title": False, "untracked": False, "attribute": False, "config": False, "draft": False,
             "readme": False}
    buffer = {"docs/rulings.md": RULINGS}

    def toggle(name: str) -> None:
        state[name] = on = not state[name]
        if name == "title":
            dec_1.write_bytes(DEC_1.replace("Alpha", "Omega" if on else "Alpha").encode("utf-8"))
        elif name == "untracked":
            if on:
                clone.write(DEC_3, UNTRACKED_DEC_3)
            else:
                (clone.path / DEC_3).unlink()
        elif name == "attribute":
            write_lf(attributes, "docs/dec/DEC-1.md -text\n" if on else "")
        elif name == "config":
            write_lf(included, "[warm]\n\tmarker = 1\n" if on else "")
        elif name == "draft":
            write_lf(moves, "draft\tDEC-draft-abc123-1\n" if on else "")
        else:
            clone.write("README.md", README + ("Also DEC-1.\n" if on else ""))

    draw = random.Random(225)
    door = doors(clone.path)
    for step in range(SESSION_STEPS):
        choice = draw.choice([*sorted(state), "buffer"])
        if choice == "buffer":
            cited = draw.choice(["DEC-1", "DEC-2", "DEC-3", "RUL-9", "DEC-1.ctx"])
            buffer = {"docs/rulings.md": RULINGS.replace("Cites DEC-1.", f"Cites {cited}.")}
        else:
            toggle(choice)
        batch = reads(buffer)
        four = [batch[TITLE], batch[DEC_3_CITERS], batch[7], batch[-1]]
        assert [path for path, _ in four] == ["/v1/locate", "/v1/citers", "/v1/complete", "/v1/citations"]
        spans = ("/v1/citations", {**batch[-1][1], "definitions": True})
        assert door.answers([*four, spans]) == fresh(doors, clone.path, [*four, spans]), \
            f"step {step} ({choice}) differs from fresh"


# -- AC-226: a terminal line's links, read from the warm graph ------------------------------------------------------

TERMINAL_LINES = ["9f8e7d6 Close DEC-1.ctx", "8e7d6c5 DEC-2 is retired, see RUL-9", "7d6c5b4 Mint DEC-3 after DEC-1",
                  "6c5b4a3 nothing cited here"]
"""Terminal lines of `git log --oneline`: a section, a retired entry and a row, a citation refused until fetched, and
none."""


def text_links(line: str, overlay: dict[str, str]) -> tuple[str, dict]:
    """`/v1/text-links` as `tessr system lsp` sends it for `tessr/terminalLinks`."""
    return "/v1/text-links", {"text": line, "tree": "worktree", "units": "utf-16", "overlay": overlay}


def test_ac226_text_links_beside_locate_on_8_threads_answer_as_one_at_a_time(world, doors):
    """AC-225's concurrent requests, `/v1/text-links` among the four `/v1/locate` reads, on a kept graph none of whose
    lazily computed members was computed."""
    batch = reads(BASE_OVERLAY)[:4] + [text_links(line, BASE_OVERLAY) for line in TERMINAL_LINES]
    assert [path for path, _ in batch] == ["/v1/locate"] * 4 + ["/v1/text-links"] * len(TERMINAL_LINES)
    concurrently_on_a_kept_graph(doors, Clone(world).path, batch, BASE_OVERLAY)


def test_ac226_text_links_carry_the_default_branch_commit_and_spawn_only_the_key_processes(world, doors):
    """UGD-21, the coordinate: the answer carries the default-branch commit, as `/v1/locate`'s does, never the working
    tree's stamp, so a request on a kept graph whose members an earlier one computed spawns the key's five git
    processes and one `symbolic-ref` for its one remote, no `git status` and no `hash-object`. `HEAD` is a local commit
    ahead of the default branch, so the two commits differ."""
    clone = Clone(world)
    clone.write("notes.md", "A local note.\n")
    clone.git("add", "notes.md")
    clone.git("commit", "-q", "-m", "a local commit")
    default_branch = clone.git("rev-parse", "refs/remotes/origin/main")
    assert clone.git("rev-parse", "HEAD") != default_branch
    door = doors(clone.path)
    request = text_links(TERMINAL_LINES[1], BASE_OVERLAY)
    first = door.post(*request)
    status, data = first.split(b" ", 1)
    assert status == b"200", first
    answer = json.loads(data)
    assert [link["card"]["address"] for link in answer["links"]] == ["DEC-2", "RUL-9"], answer
    located = json.loads(door.post(*reads(BASE_OVERLAY)[TITLE]).split(b" ", 1)[1])
    assert answer["coordinate"] == located["coordinate"] == default_branch, (answer["coordinate"], default_branch)
    with recording() as events:
        again = door.post(*request)
    assert again == first, "a hit answered other bytes"
    spawned = sorted(git_commands(events, clone.path))
    assert spawned == key_processes(clone.path) and len(spawned) == len(KEY_PROCESSES) + 1, f"a hit spawned {spawned}"
    assert door.builds == 1, f"the text links built {door.builds} graphs"


# -- AC-231: one classification ---------------------------------------------------------------------------------------

UNITS = ("utf-16", "utf-32")
FACE = "\U0001F600"
FACED = CITES_TEXT.replace("Opens DEC-1", f"Opens {FACE} DEC-1")
"""`docs/cites.md`'s buffer: an astral character before a citation that opens, so the two units differ there."""


def answered(raw: bytes) -> dict:
    status, data = raw.split(b" ", 1)
    assert status == b"200", raw
    return json.loads(data)


def citations(path: str, units: str, overlay: dict[str, str], definitions: bool) -> tuple[str, dict]:
    """`/v1/citations` as `tessr system lsp` sends it: the semantic tokens', or with `definitions` the preview's."""
    body = {"path": path, "units": units, "overlay": overlay}
    return "/v1/citations", {**body, "definitions": True} if definitions else body


def same_ranges(door: Door, path: str, units: str, overlay: dict[str, str], with_: dict, without: dict) -> list[dict]:
    """AC-231's same ranges: `with_` (asked with `definitions`) holds `without`'s ranges, in order, each byte-identical
    less its `definition`, which a range carries exactly where `/v1/locate` at its start answers one, equal to it, its
    `character` 0. The ranges carrying one."""
    assert {key: value for key, value in with_.items() if key != "ranges"} == \
        {key: value for key, value in without.items() if key != "ranges"}, (with_, without)
    less = [{key: value for key, value in span.items() if key != "definition"} for span in with_["ranges"]]
    assert [canonical_json(span) for span in less] == [canonical_json(span) for span in without["ranges"]], \
        (path, units)
    opening = []
    for span in with_["ranges"]:
        located = answered(door.post("/v1/locate", {"path": path, "line": span["line"], "character": span["start"],
                                                    "units": units, "overlay": overlay}))
        definition = located.get("definition")
        assert ("definition" in span) == (definition is not None), (path, units, span, located)
        if definition is not None:
            assert canonical_json(span["definition"]) == canonical_json(definition), (span, located)
            assert span["definition"]["character"] == 0, span
            opening.append(span)
    return opening


@pytest.fixture
def counted(monkeypatch) -> dict[str, int]:
    """The classifications computed (`classification`) and the routine's decisions (`decisions`, `Classes._decide`,
    one per distinct address of a classified file) since the test began."""
    counts = {"classification": 0, "decisions": 0}
    lock = threading.Lock()
    classify, decide = navigation.classification, navigation.Classes._decide

    def classification(*args, **kwargs):
        with lock:
            counts["classification"] += 1
        return classify(*args, **kwargs)

    def decided(classes, citation):
        with lock:
            counts["decisions"] += 1
        return decide(classes, citation)

    monkeypatch.setattr(navigation, "classification", classification)
    monkeypatch.setattr(navigation.Classes, "_decide", decided)
    return counts


@pytest.fixture
def shown(monkeypatch) -> list[str]:
    """Each path whose shown text is asked of a working tree (`WorktreeTree.shown`), in order."""
    asked: list[str] = []
    original = trees.WorktreeTree.shown

    def recorded(tree, path):
        asked.append(path)
        return original(tree, path)

    monkeypatch.setattr(trees.WorktreeTree, "shown", recorded)
    return asked


def refused_engine(world) -> Path:
    """AC-223's fixture, its command-line engine stopped so the in-process one serves it alone."""
    repo = refused_repo(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    return repo


def kept(door: Door, overlay: dict[str, str]):
    """A graph built by `_lenient_graph` alone over `overlay` and kept, so none of its classifications was computed."""
    with door.asking():
        door.service.begin_operation()
        graph, _ = door.service._lenient_graph(overlay)
    assert door.service._warm is not None and door.service._warm.graph is graph
    assert graph._classifications == {}, "a classification was computed by the build"
    return graph


def markdown(repo: Path) -> list[str]:
    return sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*.md") if ".git" not in path.parts)


def test_ac231_the_same_ranges_with_each_opening_citation_s_definition_as_locate_answers_it(world, doors):
    """On each document of the fixture, in both units, `docs/cites.md` open with an astral character before a
    citation that opens."""
    repo = refused_engine(world)
    overlay = {CITES: FACED}
    door = doors(repo)
    opening = {}
    for path in markdown(repo):
        for units in UNITS:
            without = answered(door.post(*citations(path, units, overlay, False)))
            with_ = answered(door.post(*citations(path, units, overlay, True)))
            opening[(path, units)] = same_ranges(door, path, units, overlay, with_, without)
    assert opening[(CITES, "utf-16")] and opening[(RECORD, "utf-16")] == [], opening
    faced = {units: [span["start"] for span in opening[(CITES, units)] if span["line"] == 3][0] for units in UNITS}
    assert faced["utf-16"] == faced["utf-32"] + 1, f"the astral character moves no start between the units: {faced}"


@pytest.mark.parametrize("first", [True, False], ids=["definitions-first", "tokens-first"])
def test_ac231_one_classification_per_kept_graph(world, doors, counted, first):
    """The two requests in one unit on a kept graph never classified: the first classifies the document, the second
    decides nothing, spawns the key's five git processes and answers the same ranges; a third in the other unit
    classifies again, as many decisions as the first."""
    repo = refused_engine(world)
    overlay = {CITES: FACED}
    door = doors(repo)
    kept(door, overlay)
    answers = {}
    counted.update(classification=0, decisions=0)
    answers[first] = door.post(*citations(CITES, "utf-16", overlay, first))
    decided = counted["decisions"]
    assert counted["classification"] == 1 and decided > 0, counted
    with recording() as events:
        answers[not first] = door.post(*citations(CITES, "utf-16", overlay, not first))
    assert counted == {"classification": 1, "decisions": decided}, f"the second request classified: {counted}"
    spawned = sorted(git_commands(events, repo))
    assert spawned == KEY_PROCESSES, f"the second request spawned {spawned}"
    same_ranges(door, CITES, "utf-16", overlay, answered(answers[True]), answered(answers[False]))
    door.post(*citations(CITES, "utf-32", overlay, not first))
    assert counted == {"classification": 2, "decisions": 2 * decided}, f"the other unit: {counted}"
    assert door.builds == 1, f"the requests built {door.builds - 1} more graphs"
    assert [answers[True], answers[False]] == fresh(doors, repo, [citations(CITES, "utf-16", overlay, True),
                                                                  citations(CITES, "utf-16", overlay, False)])


RETIRED_CITED = "docs/retired.md"
"""A document citing only a retired entry its ledger gives a successor."""


def test_ac231_a_definition_at_its_site_s_line_and_the_files_read_are_the_cited_documents_only(world, doors, shown):
    """On a kept graph never classified, a request reads the shown text of no file but the document's and those of the
    entries its citations name (for a retired one, its successor's too); each `definition` opens one of them; a second
    request on that graph, with or without `definitions`, reads none."""
    repo = refused_engine(world)
    for title in ("Old", "New"):
        assert world.tessr(repo, "mint", "dec", title).code == 0
    world.commit_all(repo, "DEC-6 and DEC-7")
    assert world.tessr(repo, "retire", "--now", "DEC-6", "--by", "DEC-7").code == 0
    write_lf(repo / RETIRED_CITED, "# Retired\n\nOnce DEC-6.\n")
    world.commit_all(repo, "a citation of a retired entry")
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    files = {address: world.tessr(repo, "resolve", address, "--json").json()["path"]
             for address in ("DEC-6", "DEC-7")}
    named = {
        CITES: {CITES, "docs/dec/DEC-1.md", "docs/dec/DEC-2.md", "docs/dec/DEC-3.md", "docs/dec/DEC-4.md",
                "docs/items.md", "docs/lexicon.md", "docs/spec/SPEC-1.md"},
        RETIRED_CITED: {RETIRED_CITED, *files.values()},
    }
    overlay = {CITES: FACED}
    for path, allowed in named.items():
        for units in UNITS:
            door = doors(repo)
            kept(door, overlay)
            shown.clear()
            found = answered(door.post(*citations(path, units, overlay, True)))
            read = set(shown)
            assert read <= allowed, f"{path} {units}: read the shown text of {sorted(read - allowed)}"
            assert path in read, read
            sites = {span["definition"]["path"] for span in found["ranges"] if "definition" in span}
            assert sites and sites <= read, (sites, read)
            shown.clear()
            for definitions in (True, False):
                door.post(*citations(path, units, overlay, definitions))
            assert shown == [], f"{path} {units}: a second request read the shown text of {shown}"
            door.stop()


DOCUMENT_A = "docs/rulings.md"
SECTION_CITED = RULINGS.replace("Cites DEC-1.", "Cites DEC-1.ctx.")
"""Document A's buffer: a citation of DEC-1's section `ctx`, which opens into the node B's buffer may remove."""


def test_ac231_never_stale_a_buffer_edit_of_b_removing_the_node_a_cites_drops_its_definition(world, doors, counted):
    clone = Clone(world)
    before = {DOCUMENT_A: SECTION_CITED, "docs/dec/DEC-1.md": DEC_1}
    after = {DOCUMENT_A: SECTION_CITED, "docs/dec/DEC-1.md": DEC_1.replace("## Context {#ctx}\n\nText.\n", "")}
    door = doors(clone.path)
    computed = door.post(*citations(DOCUMENT_A, "utf-16", before, True))
    assert counted["classification"] == 1 and door.service._warm.graph._classifications, counted
    edited = door.post(*citations(DOCUMENT_A, "utf-16", after, True))
    assert edited == fresh(doors, clone.path, [citations(DOCUMENT_A, "utf-16", after, True)])[0], edited

    def cited(raw: bytes) -> dict:
        line = SECTION_CITED.split("\n").index("Cites DEC-1.ctx.") + 1
        return next(span for span in answered(raw)["ranges"] if span["line"] == line)

    assert cited(computed)["definition"]["path"] == "docs/dec/DEC-1.md", cited(computed)
    assert "definition" not in cited(edited), f"differs: the removed node still opens {cited(edited)}"


def test_ac231_a_torn_build_keeps_no_classification(world, doors, counted):
    """AC-225's torn build: its request classifies on the torn graph, which is not kept; the next request builds and
    classifies again."""
    clone = Clone(world)
    path = clone.path / "docs/dec/DEC-1.md"
    original = path.read_bytes()
    door = doors(clone.path)
    request = citations("README.md", "utf-16", BASE_OVERLAY, True)
    built = door.build

    def torn(buffers: dict[str, bytes]):
        path.write_bytes(original.replace(b"Alpha", b"Omega"))
        return built(buffers)

    door.service._build_lenient_graph = torn
    assert door.post(*request).startswith(b"200 ")
    door.service._build_lenient_graph = built
    assert door.service._warm is None, "a torn build was kept"
    assert counted["classification"] == 1, counted
    path.write_bytes(original)
    again = door.post(*request)
    assert door.builds == 2 and counted["classification"] == 2, (door.builds, counted)
    assert again == fresh(doors, clone.path, [request])[0]


def test_ac231_one_slot_buffers_a_then_b_then_a_classifies_three_times(world, doors, counted):
    clone = Clone(world)
    door = doors(clone.path)
    a, b = BASE_OVERLAY, {"docs/rulings.md": RULINGS.replace("Cites DEC-1.", "Cites DEC-2.")}
    for overlay in (a, b, a):
        door.post(*citations("docs/rulings.md", "utf-16", overlay, True))
    assert door.builds == 3 and counted["classification"] == 3, (door.builds, counted)


def test_ac231_concurrent_requests_on_a_kept_graph_answer_as_one_at_a_time(world, doors):
    """8 threads, `/v1/citations` with and without `definitions` in both units on each document that cites, with
    `/v1/locate` at a citation that opens, one that is refused and one of a retired entry whose file is gone."""
    repo = refused_engine(world)
    overlay = {CITES: FACED}
    batch = [citations(path, units, overlay, definitions) for path in (CITES, RECORD, "docs/lexicon.md")
             for units in UNITS for definitions in (True, False)]
    lines = FACED.split("\n")
    batch += [("/v1/locate", {"path": CITES, "line": number, "character": lines[number - 1].index(address),
                              "units": "utf-32", "overlay": overlay})
              for number, address in ((3, "DEC-1"), (4, "DEC-99"), (7, "DEC-2"))]
    concurrently_on_a_kept_graph(doors, repo, batch, overlay)


ROW = b"| Engine |"
"""A row key of `docs/lexicon.md`, on a line whose declaration span starts at column 2."""


def test_ac231_one_graph_reads_one_version_of_a_file_while_the_disk_changes_mid_classification(world, doors,
                                                                                               monkeypatch):
    """`docs/lexicon.md`, not open, classified on a kept graph: once its definition spans are read, the disk's file
    is rewritten with an astral character before that row's key, which moves the key's UTF-16 start. The answer is
    the fresh answer of the file as it stood: every reader of the graph read the version read first, whatever the disk
    did meanwhile."""
    repo = refused_engine(world)
    lexicon = repo / "docs/lexicon.md"
    original = lexicon.read_bytes()
    rewritten = original.replace(ROW, "|\U0001F600ngine |".encode("utf-8"))
    assert rewritten != original
    overlay = {CITES: CITES_TEXT}
    request = citations("docs/lexicon.md", "utf-16", overlay, True)
    as_it_stood = fresh(doors, repo, [request])[0]
    assert as_it_stood != b"", as_it_stood
    spans = navigation.definition_spans
    changed = []

    def then_the_disk_changes(graph, path):
        found = spans(graph, path)
        if path == "docs/lexicon.md" and not changed:
            lexicon.write_bytes(rewritten)
            changed.append(path)
        return found

    door = doors(repo)
    kept(door, overlay)
    monkeypatch.setattr(navigation, "definition_spans", then_the_disk_changes)
    answer = door.post(*request)
    assert changed == ["docs/lexicon.md"], "the disk never changed under the classification"
    monkeypatch.setattr(navigation, "definition_spans", spans)
    lexicon.write_bytes(original)
    assert answer == as_it_stood, "the classification read two versions of the file"
    lexicon.write_bytes(rewritten)
    assert fresh(doors, repo, [request])[0] != as_it_stood, "the rewrite changes no answer: the case proves nothing"
    lexicon.write_bytes(original)
