"""ADR-29.2.2's stores, in this process (AC-312): nothing that outlives a request is written once that request's git
object reader failed. Each store's write, made after the failure is recorded, is not made, and the same write in a
request whose reader did not fail is made; and a census of the engine's classes and modules finds no store outside
those guarded or named here with the reason it is no such store.

A failure is recorded in the request's scope as the reader records it (`gitio.Scope.record`), then the write is made
through the store's own code path. Where that path reads git objects, every read answers as if the call site had
caught the failure and computed its answer another way (`fallback`): the case the guard exists for, since without a
caught failure no write follows one."""

from __future__ import annotations

import ast
import dataclasses
import gc
import os
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from support.catfile import FIRST, decisions, edit_staged
from support.world import SRC
from tessr.citations import check as checking
from tessr.citations import hints, identity, rollout
from tessr.config import config
from tessr.documents import markdown, rows
from tessr.engine.service import Service
from tessr.foundation import gitio, leftout
from tessr.foundation.gitio import Git
from tessr.registries import entries, ledger, trees
from tessr.registries import index as index_module

FAILED, CLEAN = "failed", "clean"


def in_request(job: Callable[[], Any], mode: str) -> None:
    """`job` served as one request; in `FAILED`, a reader failure recorded in its scope first, so the request answers
    that failure whatever `job` does."""

    def run() -> Any:
        if mode == FAILED:
            gitio._SCOPE.get(None).record(gitio.ReaderFailed("fatal: injected by the test"))
        return job()

    if mode == FAILED:
        with pytest.raises(gitio.ReaderFailed):
            gitio.serve(run)
    else:
        gitio.serve(run)


def fallback(monkeypatch) -> None:
    """Every object read answers, as a call site that caught the request's failure and read the objects another way
    would: each read served by a reader of its own, outside the request."""
    real = Git.objects

    def answered(self: Git, questions: list[str]) -> list:
        token = gitio._SCOPE.set(None)
        try:
            return gitio.serve(lambda: real(self, questions))
        finally:
            gitio._SCOPE.reset(token)

    monkeypatch.setattr(Git, "objects", answered)


def state_of(obj: Any) -> dict[str, Any]:
    """What an object holds, as far as a lazy write changes it: each attribute's identity, and a container's keys."""
    out: dict[str, Any] = {}
    for name, value in vars(obj).items():
        if isinstance(value, dict):
            out[name] = (id(value), frozenset(map(repr, value)))
        elif isinstance(value, (set, frozenset, list)):
            out[name] = (id(value), len(value))
        else:
            out[name] = id(value)
    return out


class World:
    """One mode's fresh engine state on the decisions fixture: a `Service`, the module memos emptied, and a graph and a
    reach built by a clean request."""

    def __init__(self, clone: Path):
        for memo in MODULE_MEMOS.values():
            memo().clear()
        self.clone = clone
        self.service = Service(clone)
        self.git = self.service.git
        self.built: tuple[Any, Any] | None = None

    def graph(self) -> tuple[Any, Any]:
        """A fresh warm graph and its reach, built by a request whose reader did not fail."""
        if self.built is None:
            out: list = []
            in_request(lambda: out.append(self.service._build_lenient_graph({})), CLEAN)
            self.built = out[0]
        return self.built

    def state(self) -> Any:
        return self.graph()[0].state

    def entry(self) -> tuple[Any, Any]:
        graph = self.graph()[0]
        registry = graph.state.registries["adr"]
        return registry, graph.judgements["adr"].entries[1]


Probe = Callable[[World], tuple[Callable[[], Any], Callable[[], bool]]]
"""A store's write and whether it was made, built on a mode's fresh `World`."""


def changes(obj_of: Callable[[], Any], write: Callable[[Any], Any]) -> Probe:
    """A lazy write on an object `obj_of` builds: made when the object holds something it did not before."""

    def probe(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
        obj = obj_of(world)
        before = state_of(obj)
        return (lambda: write(obj)), (lambda: state_of(obj) != before)

    return probe


def grows(memo: Callable[[], Any], write: Callable[[World], Any]) -> Probe:
    """A write to a module memo: made when the memo holds an item."""

    def probe(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
        return (lambda: write(world)), (lambda: len(memo()) > 0)

    return probe


def record_written(kind: str, key: dict, write: Callable[[World], Any]) -> Probe:
    """A Derived-index record: made when a file of its kind was added, or when a later request finds it, on the disk or
    in the record cache. The index alone knows what else its key holds (ADR-29.2.5)."""

    def probe(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
        index = world.service.index
        before = set((index.root / kind).glob("*.json"))

        def written() -> bool:
            found: list = []
            in_request(lambda: found.append(index.get(kind, key)), CLEAN)
            return found != [None] or set((index.root / kind).glob("*.json")) != before

        return (lambda: write(world)), written

    return probe


def _cached_read(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    """The record cache, filled by a read of a record the disk holds: made when a later request still finds the record
    once its file is gone."""
    index = world.service.index
    key = {"probe": "record-cache", "n": id(world)}
    in_request(lambda: index.put("probe", key, {"v": 1}), CLEAN)
    index.cache.clear()

    def written() -> bool:
        files = list((index.root / "probe").glob("*.json"))
        assert files, "the record was never on the disk: the read had nothing to keep"
        for path in files:
            path.unlink()
        found: list = []
        in_request(lambda: found.append(index.get("probe", key)), CLEAN)
        return found != [None]

    return (lambda: index.get("probe", key)), written


def _token_sets(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    """The hint's token sets in memory, every document's set already known, so the write reads nothing."""
    graph = world.graph()[0]
    corpus: list = []
    in_request(lambda: corpus.append(hints.Corpus(graph)), CLEAN)
    sets = hints.TokenSets(world.service.index)
    policy = corpus[0].policy
    known = [hints.Sets(hints.token_set(data.decode("utf-8", "replace"), policy),
                        hints.token_set(hints.prose(data), policy)) for _, data in corpus[0].documents]
    return (lambda: sets.complete(corpus[0], known, record=False, between=lambda: None)), (lambda: sets._memory != {})


def _hint_tables(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    table = hints.Titles("default", [], [])
    return (lambda: world.service._keep_titles("probe", table)), (lambda: "probe" in world.service._hint_tables)


def _warm_graph(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    service = world.service
    return (lambda: service._lenient_graph(None)), (lambda: service._warm is not None)


def _warm_files(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    service = world.service
    return (lambda: service._warm_key({})), (lambda: service._warm_files is not None)


def _shared_left(_world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    """What a kept graph's requests share of the files not read: written by the request that a reader fails in, through
    its own `Left`, so the static census reads no write of it."""
    kept = leftout.Left()

    def write() -> None:
        with leftout.request(leaves=True):
            leftout.share(kept)
            with leftout.reading("docs/adr/x.md", b"x"):
                raise RuntimeError("a defect nobody has met")

    return write, (lambda: kept.every() != {})


def _desired(world: World) -> tuple[Callable[[], Any], Callable[[], bool]]:
    service = world.service
    return (lambda: service.desired()), (lambda: len(service._cache) > 0)


def _ledger_head(world: World) -> str:
    graph = world.graph()[0]
    return graph.heads["adr"].commit


def _graph(world: World) -> Any:
    return world.graph()[0]


def _reach(world: World) -> Any:
    out: list = []
    in_request(lambda: out.append(checking.Reach(world.git, world.service.index, "worktree", world.service._cache,
                                                 world.service._ledgers_read)), CLEAN)
    return out[0]


def _worktree(world: World) -> trees.WorktreeTree:
    return trees.WorktreeTree(world.git, "worktree", None)


def _commit_tree(world: World) -> trees.CommitTree:
    return trees.CommitTree(world.git, "HEAD", world.state().coordinate)


def _index_tree(world: World) -> trees.IndexTree:
    return trees.IndexTree(world.git, "staged", None)


ROWS = SimpleNamespace(rows=SimpleNamespace(key_text=lambda: "probe"), prefix="ROW", peers=(), slugs="default",
                       former=())
"""A file registry as `DerivedIndex.save_row_history` keys it: the decisions fixture declares none."""

MODULE_MEMOS: dict[str, Callable[[], Any]] = {
    "tessr.citations.rollout._baselines": lambda: rollout._baselines,
    "tessr.registries.trees._commit_listings": lambda: trees._commit_listings,
    "tessr.registries.ledger._RECORDED": lambda: ledger._RECORDED,
    **({"tessr.registries.ledger._OWNED": lambda: ledger._OWNED} if hasattr(ledger, "_OWNED") else {}),  # gone once the head says it (AC-129)
    "tessr.config.config._declared_at": lambda: config._declared_at,
    "tessr.config.config._KEPT": lambda: config._KEPT,
    "tessr.citations.check._TRACKED_NAMES": lambda: checking._TRACKED_NAMES,
    "tessr.documents.markdown._SEGMENTS": lambda: markdown._SEGMENTS,
    "tessr.documents.rows._HEADING_READS": lambda: rows._HEADING_READS,
}
"""The engine's module-level memos, each emptied before a mode runs."""

PROBES: dict[str, Probe] = {
    # The Derived index: a record on disk, and the record cache.
    "DerivedIndex.put": record_written("probe", {"probe": "put"},
                                       lambda world: world.service.index.put("probe", {"probe": "put"}, {"v": 1})),
    "DerivedIndex.save_walk": record_written(
        "walks", {"path": "docs/adr", "locators": ["probe"], "slot": "probe"},
        lambda world: world.service.index.save_walk("docs/adr", ["probe"], "probe", "0" * 40, {})),
    "DerivedIndex.save_row_history": record_written(
        "row-history", {**index_module.DerivedIndex._rows_key(ROWS), "commit": "0" * 40, "path": "probe", "cut": "c"},
        lambda world: world.service.index.save_row_history("0" * 40, "probe", ROWS, "c", ["k"])),
    "RecordCache.put": _cached_read,
    # The hint's token sets and title tables.
    "TokenSets._memory": _token_sets,
    "Service._hint_tables": _hint_tables,
    # The warm graph's slot, and its key's files.
    "Service._warm": _warm_graph,
    "Service._warm_files": _warm_files,
    "Warm.left": _shared_left,
    # The Service's desired-state memo.
    "Service._cache": _desired,
    # The lazy fields of a kept graph: the graph's own.
    "Graph.spans": changes(_graph, lambda graph: graph.spans(*graph_entry(graph))),
    "Graph.names": changes(_graph, lambda graph: graph.names),
    "Graph.table": changes(_graph, lambda graph: graph.table),
    "Graph.citers": changes(_graph, lambda graph: graph.citers),
    "Graph.history_refusal": changes(_graph, lambda graph: graph.history_refusal),
    "Graph.drafts": changes(_graph, lambda graph: graph.drafts),
    "Graph.retirement_reasons": changes(_graph, lambda graph: graph.retirement_reasons(graph_entry(graph)[0])),
    "Graph.release_epochs": changes(_graph, lambda graph: graph.release_epochs(graph_entry(graph)[0])),
    "Graph.removing_commit": changes(_graph, lambda graph: graph.removing_commit(*graph_entry(graph))),
    "Graph.deleted": changes(_graph, lambda graph: graph.deleted(graph_entry(graph)[0],
                                                                 dataclasses.replace(graph_entry(graph)[1],
                                                                                     state=entries.RETIRED))),
    "Graph.ignore_list": changes(_graph, lambda graph: graph.ignore_list),
    "Graph.routed_verdicts": changes(_graph, lambda graph: graph.routed_verdicts(())),
    "Graph.classification": changes(_graph, lambda graph: graph.classification(FIRST, "utf-32", list)),
    # The lazy fields of a kept graph: its reach's.
    "Reach.shallow": changes(_reach, lambda reach: reach.shallow),
    "Reach.configured": changes(_reach, lambda reach: reach.configured),
    "Reach.ledgers": changes(_reach, lambda reach: reach.ledgers),
    "Reach.projection": changes(_reach, lambda reach: reach.projection),
    "Reach.stop": changes(_reach, lambda reach: reach.stop),
    "Reach._view": lambda world: changes(_reach, lambda reach: reach._view(world.state()))(world),
    # The lazy fields of a kept graph: its tree's, and the trees a judgement opens beside it.
    "WorktreeTree.files": changes(_worktree, lambda tree: tree.files("docs/adr")),
    "WorktreeTree.folded": changes(_worktree, lambda tree: tree.folded("docs/adr")),
    "WorktreeTree.index_entries": changes(_worktree, lambda tree: tree.index_entries()),
    "WorktreeTree.modified": changes(_worktree, lambda tree: tree.modified()),
    "WorktreeTree.read_many": changes(_worktree, lambda tree: tree.read_many([FIRST])),
    "WorktreeTree.blobs": changes(_worktree, lambda tree: tree.blobs([FIRST])),
    "WorktreeTree.shown": changes(_worktree, lambda tree: tree.shown(FIRST)),
    "WorktreeTree.followed": changes(_worktree, lambda tree: tree.followed(FIRST)),
    "CommitTree.read_many": changes(_commit_tree, lambda tree: tree.read_many([FIRST])),
    "IndexTree.index_entries": changes(_index_tree, lambda tree: tree.index_entries()),
    "IndexTree.read_many": changes(_index_tree, lambda tree: tree.read_many([FIRST])),
    # The Git views the Service keeps.
    "Git.git_dir": changes(lambda world: Git(world.clone), lambda git: git.git_dir()),
    "Git.object_format": changes(lambda world: Git(world.clone), lambda git: git.object_format()),
    "Git.objects_dir": changes(lambda world: Git(world.clone), lambda git: git.objects_dir()),
    # The engine's module memos.
    "rollout._baselines": grows(MODULE_MEMOS["tessr.citations.rollout._baselines"],
                                lambda world: rollout.baseline(world.git, world.state().coordinate, "adr")),
    "trees._commit_listings": grows(MODULE_MEMOS["tessr.registries.trees._commit_listings"],
                                    lambda world: _commit_tree(world).files("docs/adr")),
    "ledger._RECORDED": grows(MODULE_MEMOS["tessr.registries.ledger._RECORDED"],
                              lambda world: ledger.recorded_prefixes(world.git, {"adr": _ledger_head(world)})),
    **({"ledger._OWNED": grows(MODULE_MEMOS["tessr.registries.ledger._OWNED"],
                               lambda world: ledger.owned_prefixes(world.git, _ledger_head(world)))} if hasattr(ledger, "_OWNED") else {}),
    "config._declared_at": grows(MODULE_MEMOS["tessr.config.config._declared_at"],
                                 lambda world: config.registries_at(world.git, world.state().coordinate)),
    "config._KEPT": grows(MODULE_MEMOS["tessr.config.config._KEPT"],
                          lambda world: config.asked_head(world.git, "origin")),
    "check._TRACKED_NAMES": grows(MODULE_MEMOS["tessr.citations.check._TRACKED_NAMES"],
                                  lambda world: checking.tracked_names(world.git)),
    "markdown._SEGMENTS": grows(MODULE_MEMOS["tessr.documents.markdown._SEGMENTS"],
                                lambda world: markdown.top_headings(b"## A\n\ntext\n")),
    "rows._HEADING_READS": grows(MODULE_MEMOS["tessr.documents.rows._HEADING_READS"],
                                 lambda world: rows._heading_read("AC-1 — probe", None,
                                                                  re.compile(r"(?P<id>AC-\d+)"), None, "default")),
}
"""One probe per store that outlives a request (AC-312's second item), by the store and the write it makes."""


def graph_entry(graph: Any) -> tuple[Any, Any]:
    return graph.state.registries["adr"], graph.judgements["adr"].entries[1]


@pytest.fixture
def clone(world, monkeypatch) -> Path:
    """A clone, and no module memo filled by a test before this one, nor left to the next."""
    for memo in MODULE_MEMOS.values():
        memo().clear()
    world.sandbox_this_process(monkeypatch)
    path = world.from_template("clone", "ac306-decisions", decisions)
    edit_staged(world, path)
    identity.POOL.size(2)
    yield path
    identity.POOL.end()
    for memo in MODULE_MEMOS.values():
        memo().clear()


@pytest.mark.parametrize("store", list(PROBES))
def test_ac312_a_write_after_the_reader_failed_is_not_made_and_is_made_otherwise(clone, monkeypatch, store):
    found = {}
    for mode in (FAILED, CLEAN):
        world = World(clone)
        write, written = PROBES[store](world)
        with monkeypatch.context() as patched:
            fallback(patched)
            in_request(write, mode)
        found[mode] = written()
    assert found == {FAILED: False, CLEAN: True}, (
        f"{store}: the write {'was made' if found[FAILED] else 'was not made'} after the request's reader failed "
        f"(expected: not made), and {'was made' if found[CLEAN] else 'was not made'} in a request whose reader did not "
        "fail (expected: made)")


# -- the census (AC-312's third item) ---------------------------------------------------------------------------------

PACKAGE = SRC / "tessr"

GUARDED_MODULE_MEMOS = set(MODULE_MEMOS)
"""The module memos whose every write asks `gitio.failed` first, each proven by its probe above."""

NOT_STORES = {
    "tessr.citations.scanpool.POOL": "the scan pool: its size and its worker processes, no answer; a worker returns a "
                                     "file's scan to the request that asked for it, which writes it through the index's "
                                     "guards (ADR-3.2)",
    "tessr.registries.index.IN_FLIGHT": "the keys of the records being derived and the event each one's end sets: "
                                        "which derivation makes a record, never a record; the record is read from the "
                                        "index once its derivation ends",
    "tessr.citations.identity.POOL": "the attribution pool: its workers and the batches waiting, no answer; each task "
                                     "runs in the context of the request that submitted it, so its writes meet the same "
                                     "guards",
    "tessr.citations.scopes._SLOTS": "each foreign scope store's lock and the instant its fetch last received bytes "
                                     "(ADR-33.2.3): process state that orders fetches and paces interim answers, "
                                     "nothing a request computed from git",
    "tessr.foundation.environment.PAUSES": "until when one environment tries a remote again no more (ADR-3.2.2): a fact "
                                           "of the remote, not of a git object read",
    "tessr.foundation.opened.CLONE": "the folders that root's process opened (ADR-3.2.2), never an answer",
    "tessr.foundation.gitio._GIT_PROGRAMS": "the file each PATH value names as git, found in the file system's "
                                            "directories; nothing a request computed from git",
    "tessr.foundation.gitio._REAL_BINARIES": "the binary behind each git launcher, found in the file system and asked "
                                             "of each git's `--exec-path`; nothing a request computed from a "
                                             "repository",
    "tessr.foundation.gitio._REPORT": "the engine's log, named once at the engine's start; no git",
    "tessr.foundation.gitio._LATE_READERS": "the engine's log of readers ended late, named once at the engine's "
                                            "start; no git",
    "tessr.foundation.runtime.LEFT_TOLD": "the engine's log of scratch paths left in place, named once at the engine's "
                                          "start; no git",
    "tessr.foundation.gitio._TOLD": "the binary of each launcher that the engine's log already told; it decides the "
                                    "log's line alone; no git",
    "tessr.foundation.gitio._SKIPPED": "the remotes the engine's log already names as skipped (ADR-29.2.4): read from "
                                       "`git remote`, it decides only whether a log line is written again, never an "
                                       "answer",
    "tessr.doors.client._WSA_IOCTL": "Windows' `WSAIoctl`, loaded at a client's first connection; no git",
    "tessr.foundation.deal._source.processors": "the readers of a condition's source, each added as the module loads",
    "tessr.foundation.deal._state.state": "whether contracts are judged, which `deal/__init__.py` sets as it loads, and "
                                          "what one thread judges, for the time of a call",
    "tessr.foundation.gitio._JOBS": "on Windows, the Job object of each git started in a session of its own and not "
                                    "yet ended: which processes `_end_tree` ends, never an answer",
}
"""Module-level objects written after import that hold nothing a request computed from git, with the reason."""

GLOBAL_WRITES = {
    "tessr.foundation.deal._runtime._has_patcher": "whether the audit hook of `deal.has` is set, which no contract here "
                                                   "uses (ADR-41.2.3)",
}
"""The modules whose functions rebind a module's name (`global`), with the reason it is no store."""

PURE_MEMOS = {
    "tessr.product_version": "the version the package's metadata states, read once; no git",
    "tessr.foundation.slug.word_class": "a function of the pinned Unicode table alone",
    "tessr.citations.naming.matcher": "a function of its name set alone",
    "tessr.citations.naming._foreign_patterns": "a function of a foreign scope's names alone",
    "tessr.foundation.slug._separates": "a function of its character and policy alone",
    "tessr.foundation.wire.own_build": "the package's version and bytes, read once; no git",
    "tessr.config.wildmatch._compiled": "a function of its pattern alone",
    "tessr.config.positions.string_positions": "a function of its bytes alone",
    "tessr.config.positions._read": "a function of its bytes alone; `key_line` alone asks for it, and writes nothing in it",
    "tessr.engine.bounds.ranges": "the published schema's bounds; no git",
    "tessr.foundation.words.shipped_words": "the package's shipped words file, read once; no git",
    "tessr.foundation.deal._runtime._validators._get_signature": "a function's own signature; no git",
    "tessr.foundation.gitio._windows_api": "Windows' kernel32 and ntdll, their functions declared once; no git",
}
"""Memoised functions (`functools.cache`, `lru_cache`): each answer a function of its arguments and of files the
package ships, so an answer kept from a failed request is the answer any request computes for the same arguments."""

LIFETIME = {
    # The engine's own: a request's writes reach them whatever it serves.
    "tessr.engine.service.Service", "tessr.engine.service.Warm", "tessr.engine.connections.Capacity",
    "tessr.foundation.gitio.Git", "tessr.foundation.runtime.Runtime",
    "tessr.foundation.environment.Environment", "tessr.foundation.environment._Process",
    "tessr.foundation.environment.Pauses",
    "tessr.registries.index.DerivedIndex", "tessr.registries.index.RecordCache",
    "tessr.citations.hints.TokenSets", "tessr.citations.hints.Sets", "tessr.citations.hints.Titles",
    # The warm graph and what it holds.
    "tessr.citations.brief.Graph", "tessr.citations.brief.Span", "tessr.citations.check.Reach",
    "tessr.citations.check.LedgerView", "tessr.citations.check.Projection",
    "tessr.citations.citations.Citation", "tessr.citations.citations.CitationTable",
    "tessr.citations.citations.Sources", "tessr.citations.citations.NameCitation",
    "tessr.config.config.Compared", "tessr.config.config.DesiredState", "tessr.config.config.Registry", "tessr.config.config.GlobalRegistry",
    "tessr.config.template.BoundTemplate", "tessr.config.template.Field", "tessr.config.template.Template",
    "tessr.registries.entries.EntryState", "tessr.registries.entries.Judgement",
    "tessr.registries.index.FrozenDict", "tessr.registries.index.FrozenList",
    "tessr.registries.ledger.LedgerHead", "tessr.registries.ledger.Records", "tessr.registries.ledger.Row", "tessr.registries.names.NamesJudgement",
    "tessr.registries.drafted.Overlay", "tessr.foundation.leftout.Left",
    "tessr.registries.trees.Tree", "tessr.registries.trees.StoredTree", "tessr.registries.trees.CommitTree",
    "tessr.registries.trees.IndexTree", "tessr.registries.trees.WorktreeTree", "tessr.registries.trees.IndexListing",
}
"""The engine's classes whose instances outlive a request: those the `Service` holds for its life, and those its warm
graph holds, which every request served from that graph reads and computes lazily into."""

EXEMPT_WRITES = {
    ("tessr.foundation.environment.Environment", "hold"): "the variables of the requests at work, no answer",
    ("tessr.foundation.environment.Environment", "let_go"): "drops the variables",
    ("tessr.foundation.environment.Pauses", "begin"): "until when a remote is not tried again: a fact of the remote, not "
                                                      "of a git object read",
    ("tessr.foundation.runtime.Runtime", "fetch_begins"): "drops what the clone's last fetch answered, and counts the drop",
    ("tessr.engine.service.Service", "begin_operation"): "starts a request: the operation's record on its thread, and "
                                                         "the warm graph dropped with a deleted index",
    ("tessr.engine.service.Service", "desired"): "the operation's record on its thread, rewritten by each request",
    ("tessr.engine.service.Service", "_configured"): "the operation's record on its thread, rewritten by each request",
    ("tessr.engine.service.Service", "hint"): "the count of prompts being answered, which the background build waits on",
    ("tessr.engine.service.Service", "_build_hint"): "the background build's flag; its writes are a request's of "
                                                       "its own (`gitio.serve`), kept through `_keep_titles`",
    ("tessr.engine.service.Service", "_kept_titles"): "a reorder: the title table kept under its key put back as the "
                                                      "most recent, the same object",
    ("tessr.engine.service.Service", "pause_lazy_fetch"): "when the remote failed to answer a lazy fetch: a fact of "
                                                          "the remote, not of a git object read",
    ("tessr.engine.service.Service", "_fetch_all"): "a fetch that succeeded lifts the lazy fetch's pause",
    ("tessr.engine.service.Service", "session_asked"): "the session's fetch marked queued: a fact of the serial queue, "
                                                         "not of a git object read",
    ("tessr.engine.service.Service", "session_fetch"): "the session's fetch ended, and whether the remote served it: "
                                                         "facts of the queue and the remote",
    ("tessr.engine.service.Service", "rebuild_index"): "drops the warm graph and the index",
    ("tessr.engine.service.Service", "drop_index"): "drops all that the engine remembers: the sets put in place are empty",
    ("tessr.engine.service.Service", "_cold_nodes"): "the address tables the scan pool derived, written through "
                                                      "`DerivedIndex.put`, which asks `gitio.failed` (its probe above)",
    ("tessr.registries.index.RecordCache", "get"): "the hit and miss counts; a held record's recency and request are "
                                                   "`_own`'s, guarded",
    ("tessr.registries.index.RecordCache", "clear"): "drops every record",
    ("tessr.registries.index.RecordCache", "_drop"): "drops one record and its charge to its request",
    ("tessr.registries.index.RecordCache", "begin"): "starts a request: the request begun last on this cache",
    ("tessr.registries.index.DerivedIndex", "begin_request"): "drops the cache of a deleted index",
    ("tessr.registries.index.DerivedIndex", "get"): "a read: its cache write is `RecordCache.put`'s, guarded",
    ("tessr.registries.index.DerivedIndex", "_kind_directory"): "the identity of a directory a guarded `put` created",
    ("tessr.registries.index.DerivedIndex", "clear"): "drops every record",
    ("tessr.registries.index.DerivedIndex", "prune"): "the thread of the engine's start that `clear` waits for, no "
                                                      "record",
}
"""Methods of a `LIFETIME` class that write its state without asking `gitio.failed`, with why each write is no store a
failed request could leave behind: a drop, a count, or the request's own record."""

MUTATORS = {"append", "extend", "insert", "update", "setdefault", "add", "put", "appendleft", "__setitem__"}
"""The calls that write into a container; a removal (`pop`, `clear`, `popitem`, `discard`) or a reorder (`move_to_end`)
writes nothing a later request could read as an answer."""
MEMO_WRITES = {"keep", "update", "setdefault", "__setitem__"}


def modules() -> dict[str, ast.Module]:
    """Every module of the package, by its dotted name."""
    out = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = path.relative_to(SRC).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        out[name] = ast.parse(path.read_text("utf-8"), str(path))
    return out


def _module_writes(function: ast.AST, names: set[str]) -> list[tuple[str, int]]:
    """The module-level names of `names` that `function` writes into (an item or an attribute set, or a mutator
    called), and where: a name the function binds itself is its own."""
    own = {arg.arg for arg in ast.walk(function) if isinstance(arg, ast.arg)}
    own |= {node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    out = []
    for node in ast.walk(function):
        roots = []
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Delete)):
            for target in node.targets if isinstance(node, (ast.Assign, ast.Delete)) else [node.target]:
                if isinstance(target, (ast.Subscript, ast.Attribute)) and not isinstance(node, ast.Delete):
                    roots.append(target)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in MUTATORS:
            roots.append(node.func.value)
        for root in roots:
            while isinstance(root, (ast.Subscript, ast.Attribute)):
                root = root.value
            if isinstance(root, ast.Name) and root.id in names and root.id not in own:
                out.append((root.id, node.lineno))
    return out


def _self_base(node: ast.AST) -> str | None:
    """The attribute of `self` a target or a call's receiver writes into: `self.x`, `self.x[k]`, `self.x.y`."""
    while isinstance(node, (ast.Subscript, ast.Attribute)):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
            return node.attr
        node = node.value
    return None


def _asks_failed(function: ast.AST) -> bool:
    return any(isinstance(node, ast.Call) and (getattr(node.func, "id", None) == "failed"
                                               or getattr(node.func, "attr", None) == "failed")
               for node in ast.walk(function))


def _memo_attributes(cls: ast.ClassDef) -> set[str]:
    out = set()
    for node in ast.walk(cls):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call) \
                and getattr(node.value.func, "id", None) == "Memo":
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Attribute):
                    out.add(target.attr)
    return out


def _unguarded_writes(function: ast.FunctionDef, memos: set[str]) -> list[str]:
    """The writes `function` makes to its object's state, other than through a `Memo` it holds."""
    found = []
    for node in ast.walk(function):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                base = _self_base(target)
                if base is not None and not (base in memos and isinstance(target, ast.Subscript)):
                    found.append(f"line {node.lineno}: {ast.unparse(target)} =")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base = _self_base(node.func.value)
            if base is None:
                continue
            if node.func.attr in MUTATORS and not (base in memos and isinstance(node.func.value, ast.Attribute)
                                                   and node.func.attr in MEMO_WRITES):
                found.append(f"line {node.lineno}: {ast.unparse(node.func)}(...)")
    return found


def _writes_itself(cls: ast.ClassDef) -> bool:
    return any(_unguarded_writes(function, set()) for function in cls.body
               if isinstance(function, ast.FunctionDef) and function.name != "__init__")


def classes(tree: dict[str, ast.Module]) -> dict[str, ast.ClassDef]:
    return {f"{module}.{node.name}": node for module, parsed in tree.items() for node in parsed.body
            if isinstance(node, ast.ClassDef)}


def test_ac312_the_census_finds_no_store_outside_the_guards_static():
    """Statically, over every module of the package: a module-level name a function writes into is a guarded memo or
    named with the reason it is none; a memoised function is a pure one; and each `LIFETIME` class keeps no
    `cached_property`, and every method that writes its state asks `gitio.failed`, writes through a `Memo`, or is
    named with the reason its write is no store."""
    parsed = modules()
    found = []
    for module, tree in parsed.items():
        names = {target.id for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
                 for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                 if isinstance(target, ast.Name)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Global) and module not in GLOBAL_WRITES:
                found.append(f"{module}: a global statement at line {node.lineno}: {', '.join(node.names)}")
        for function in (node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))):
            for written, line in _module_writes(function, names):
                qualified = f"{module}.{written}"
                if qualified in GUARDED_MODULE_MEMOS and not _asks_failed(function):
                    found.append(f"{qualified}: written at line {line} by {function.name}, which does not ask "
                                 "gitio.failed")
                elif qualified not in GUARDED_MODULE_MEMOS and qualified not in NOT_STORES:
                    found.append(f"{qualified}: written at line {line}, and neither a guarded memo nor named as no "
                                 "store")
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                    and isinstance(node.value.func, ast.Name):
                cls = classes({module: tree}).get(f"{module}.{node.value.func.id}")
                if cls is None or not _writes_itself(cls):
                    continue
                for target in node.targets:
                    qualified = f"{module}.{ast.unparse(target)}"
                    if qualified not in NOT_STORES and qualified not in GUARDED_MODULE_MEMOS:
                        found.append(f"{qualified}: a module-level {node.value.func.id}, whose methods write its "
                                     "state, neither a guarded memo nor named as no store")
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                decorators = {ast.unparse(decorator).split("(")[0].rsplit(".", 1)[-1]
                              for decorator in node.decorator_list}
                if decorators & {"cache", "lru_cache"} and f"{module}.{node.name}" not in PURE_MEMOS:
                    found.append(f"{module}.{node.name}: a memoised function not named as pure (line {node.lineno})")
    every = classes(parsed)
    for name in sorted(LIFETIME):
        cls = every.get(name)
        if cls is None:
            found.append(f"{name}: named as an engine class that outlives a request, and no such class")
            continue
        memos = _memo_attributes(cls)
        for base in cls.bases:
            parent = next((node for qualified, node in every.items() if qualified.endswith(f".{ast.unparse(base)}")),
                          None)
            if parent is not None:
                memos |= _memo_attributes(parent)
        for function in cls.body:
            if not isinstance(function, ast.FunctionDef):
                continue
            if any(ast.unparse(decorator).rsplit(".", 1)[-1] == "cached_property"
                   for decorator in function.decorator_list):
                found.append(f"{name}.{function.name}: a cached_property, kept whatever its request's reader did "
                             "(gitio.kept_property is the guarded one)")
            if function.name == "__init__" or (name, function.name) in EXEMPT_WRITES or _asks_failed(function):
                continue
            found += [f"{name}.{function.name}: {write}, without asking gitio.failed"
                      for write in _unguarded_writes(function, memos)]
    assert found == [], "stores outside ADR-29.2.2's guards:\n" + "\n".join(found)


def reachable(root: Any) -> list[Any]:
    """Every object `root` holds, transitively, but classes, modules and functions."""
    seen: set[int] = set()
    out = []
    stack = [root]
    while stack:
        obj = stack.pop()
        if id(obj) in seen or isinstance(obj, (type, type(os), type(reachable), type(len))):
            continue
        seen.add(id(obj))
        out.append(obj)
        stack.extend(ref for ref in gc.get_referents(obj) if not isinstance(ref, (str, bytes, int, float, bool)))
    return out


def battery(service: Service, first: bool) -> None:
    """Requests that fill the engine's stores, the warm graph built by the first and read by the second."""
    requests = [lambda: service.check("worktree", False, None), lambda: service.brief("ADR-1", "worktree"),
                lambda: service.resolve("ADR-1", "worktree"), lambda: service.status(),
                lambda: service.hint("What is ADR-1?", "worktree"),
                lambda: service.citations({"path": FIRST, "units": "utf-32"})] if first else [
        lambda: service.locate({"path": FIRST, "line": 1, "character": 3, "units": "utf-32"}),
        lambda: service.text_links({"text": "See ADR-1 and ADR-2.", "tree": "worktree", "units": "utf-32"}),
        lambda: service.citers({"address": "ADR-1"}, False), lambda: service.citations({"path": FIRST,
                                                                                           "units": "utf-16"})]
    for request in requests:
        def job(request=request) -> Any:
            service.begin_operation()
            return request()
        gitio.serve(job)


def held(obj: Any) -> Any:
    """What a container holds, by identity: a write into it, an item replaced included, changes it."""
    if isinstance(obj, dict):
        return frozenset((id(key), id(value)) for key, value in obj.items())
    if isinstance(obj, list):
        return tuple(map(id, obj))
    return frozenset(map(id, obj))


def test_ac312_the_census_finds_no_store_outside_the_guards_reached(clone):
    """At run time, on the decisions fixture: every class of the package an engine holds once it served a battery of
    requests is a `LIFETIME` class; and a second battery, served from the warm graph the first built, writes into no
    container that engine holds but a `Memo`, an object's own attributes (whose writers the static census reads) and
    the record cache's held records."""
    service = Service(clone)
    battery(service, True)
    assert service._warm is not None, "the first battery kept no warm graph"
    objects = reachable(service)
    kinds = sorted({f"{type(obj).__module__}.{type(obj).__qualname__}" for obj in objects
                    if type(obj).__module__.startswith("tessr.")})
    unlisted = [kind for kind in kinds if kind not in LIFETIME and kind != "tessr.foundation.gitio.Memo"]
    assert unlisted == [], f"classes an engine holds across requests that the census does not name: {unlisted}"
    attributes = {id(vars(obj)) for obj in objects if hasattr(obj, "__dict__") and not isinstance(obj, type)}
    exempt = {id(service.index.cache._entries)}
    before = {id(obj): (obj, held(obj)) for obj in objects
              if type(obj) in (dict, list, set) and id(obj) not in attributes and id(obj) not in exempt}
    battery(service, False)
    changed = [f"{type(obj).__name__} of {len(obj)} items held at {path_to(service, obj)}"
               for obj, was in before.values() if held(obj) != was]
    assert changed == [], "containers the engine holds, written by a request outside the guards:\n" + "\n".join(changed)


def path_to(root: Any, target: Any) -> str:
    """How `root` reaches `target`, by type, for a finding."""
    parents: dict[int, tuple[Any, Any]] = {}
    stack = [root]
    seen = {id(root)}
    while stack:
        obj = stack.pop()
        if obj is target:
            break
        for ref in gc.get_referents(obj):
            if id(ref) not in seen and not isinstance(ref, (str, bytes, int, float, bool, type)):
                seen.add(id(ref))
                parents[id(ref)] = (obj, ref)
                stack.append(ref)
    chain = []
    node = target
    while id(node) in parents:
        node = parents[id(node)][0]
        chain.append(type(node).__qualname__)
    return " < ".join(chain) or "the root"
