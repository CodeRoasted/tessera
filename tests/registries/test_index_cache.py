"""AC-197: the engine's record cache. With the budget at 0 and at its default, the answers of `status`, `resolve`,
`check`, `brief` and the language server's hover on a fixed corpus the test builds from bytes it holds are
byte-identical, each asked twice so the second reads what the first cached, and at the default budget the cache
stores and later serves a record of each of AC-197's fifteen kinds; across a session of 1 000 requests on a fixture
whose records exceed a small budget, the cache holds no more than its budget after any request, and serves hits.

Determinism: the corpus is the test's own bytes in a local-mode repository, so neither its size nor its answers move
with this repository's documents; no answer depends on a clock."""

from __future__ import annotations

import contextvars
import json
import re
import shutil
from pathlib import Path
from typing import Any

from support.lsp import Session
from support.world import SRC, local_repo_with, path_first, write_lf, write_sitecustomize
from tessr.config.config import FILE, make_registry
from tessr.documents.rows import RowForm
from tessr.doors.client import Client
from tessr.foundation.settings import RECORD_CACHE_BYTES, RECORD_CACHE_ENV
from tessr.registries.index import DerivedIndex

SESSION_REQUESTS = 1000
SMALL_BUDGET = 16 * 1024

CACHE_SHIM = '''import json
import os

from tessr.foundation.lock import exclusive
from tessr.foundation.runtime import BINARY

from tessr.engine import service
from tessr.registries import index

_log = os.environ["TESSR_TEST_CACHE_LOG"]
_put = index.RecordCache.put
_get = index.RecordCache.get
_begin = service.Service.begin_operation


def _append(path, text):
    """One whole line appended, under the file's lock: O_APPEND alone interleaves writers on Windows."""
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY)
    try:
        with exclusive(fd):
            os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def _write(event, cache, kind=None):
    _append(_log, json.dumps([event, cache.budget, cache.held, cache.hits, cache.misses, kind]) + "\\n")


def _put_logged(self, slot, value, size):
    _put(self, slot, value, size)
    _write("put", self, slot[0] if value is not None and size <= self.budget else None)


_served = set()


def _get_logged(self, slot):
    value = _get(self, slot)
    if value is not None and slot[0] not in _served:
        _served.add(slot[0])
        _write("hit", self, slot[0])
    return value


def _begin_logged(self):
    _write("request", self.index.cache)
    _begin(self)


index.RecordCache.put = _put_logged
index.RecordCache.get = _get_logged
service.Service.begin_operation = _begin_logged
'''


CORPUS_REGISTRIES = """\
schema = 14

[project]
name = "corpus"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2

[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""

def decision(number: int, context: str = "Context") -> str:
    """A decision record whose first section, titled `context`, keeps the anchor `context` whatever its title."""
    return (f"# DEC-{number} — Decision {number}\n\n## {context} {{#context}}\n\nWhy decision {number} was needed.\n\n"
            f"## Decision\n\nWhat decision {number} settles.\n")


CORPUS_JOBS = "# Jobs\n\n" + "\n".join(f"## JOB-{number} — Job {number}\n\nJob {number}.\n\n### Steps\n\n"
                                         f"The steps of job {number}.\n" for number in range(1, 4))

CORPUS_LEXICON = ("# Lexicon\n\n| Term | Meaning |\n|---|---|\n"
                  "| **Ledger** | The allocation history of a registry; DEC-1 decides it. |\n")

GUIDE = ("# Guide\n\nThe decisions are DEC-1, DEC-2 and DEC-3; the jobs are JOB-1, JOB-2 and JOB-3.\n\n"
         "Their sections: DEC-1.context, DEC-2.decision, DEC-3.decision, JOB-1.steps, JOB-2.steps and JOB-3.steps.\n\n"
         "The [decision itself](dec/DEC-2.md#decision) is linked by its heading.\n")

GUIDE_EDITED = GUIDE + "\nEdited after its citations were introduced.\n"

CITED = ("DEC-1", "DEC-2", "DEC-3", "JOB-1", "JOB-2", "JOB-3",
         "DEC-1.context", "DEC-2.decision", "DEC-3.decision", "JOB-1.steps", "JOB-2.steps", "JOB-3.steps")
"""Every citation of the guide as it ends, in its order: three of each registry without a section and three with one;
DEC-1.background was DEC-1.context until DEC-1's section was retitled and the guide edited to follow it."""

MOVED = ("docs/dec/DEC-3.md", "docs/dec/DEC-3-moved.md")
"""The entry file moved, exactly, after it was cited; `tessr sync` records the move, so its path history is walked."""


UNRECORDED = ("docs/dec/DEC-1.md", "docs/dec/DEC-1-moved.md")
"""An entry file moved by the last commit and never recorded: its row is followed from its locator by exact moves."""

def corpus(world) -> Path:
    """AC-197's corpus, from the bytes above, in a local-mode repository of seven commits: the registries' entries and
    rows (adopted); the guide that cites them and links DEC-2's decision; DEC-1's cited section retitled in place (its
    anchor kept, so the citation stands and its lineage is followed); the guide edited after its citations; DEC-3's
    file moved, the move recorded by `tessr sync`; DEC-4 and JOB-4 minted; DEC-1's file moved, the move left
    unrecorded. Every CLI answer on it exits 0: the risk the design names, a retitle that makes the citation stale, is met by
    the anchor, which keeps the address while the title changes."""
    files = {f"docs/dec/DEC-{number}.md": decision(number) for number in range(1, 4)}
    files.update({"docs/jobs.md": CORPUS_JOBS, "docs/lexicon.md": CORPUS_LEXICON})
    repo = local_repo_with(world, files, registries=CORPUS_REGISTRIES, name="corpus", adopt=("docs/dec", "docs/jobs.md"))
    write_lf(repo / "docs/guide.md", GUIDE)
    world.commit_all(repo, "the guide cites every entry")
    write_lf(repo / "docs/dec/DEC-1.md", decision(1, context="Background"))
    world.commit_all(repo, "DEC-1's cited section retitled in place")
    write_lf(repo / "docs/guide.md", GUIDE_EDITED)
    world.commit_all(repo, "the guide edited after its citations")
    world.git(repo, "mv", *MOVED)
    world.commit_all(repo, "DEC-3's file moved")
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out
    for registry, title in (("dec", "Decision 4"), ("jobs", "Job 4")):
        minted = world.tessr(repo, "mint", registry, title, "--json")
        assert minted.code == 0, minted.out
    world.commit_all(repo, "DEC-4 and JOB-4 minted")
    world.git(repo, "mv", *UNRECORDED)
    world.commit_all(repo, "DEC-1's file moved, the move left unrecorded")
    return repo


KINDS = ("walks", "nodes", "rows", "row-history", "citations", "declarations", "anchors", "attributions",
         "attribution-last", "path-logs", "path-log-last", "timelines", "node-facts", "lineage", "first-parents")
"""The record kinds AC-197 requires the run at the default budget to store and later serve."""

UNREACHED: dict[str, str] = {}
"""AC-197's declared exceptions: each kind of `KINDS` the corpus's run cannot reach, with the reason. Empty: the run
stores and serves all fifteen."""

TOKEN = r"(?<![\w.-]){}(?![\w-]|\.\w)"
"""A citation token on a line: not inside a longer token, and not followed by a section segment."""


def hovered_at() -> list[tuple[int, int, str]]:
    """Each citation of `CITED`, at its first place in the guide's final text, as (0-based line, 0-based column,
    token)."""
    lines = GUIDE_EDITED.split("\n")
    places = []
    for token in CITED:
        place = next((number, found.start()) for number, line in enumerate(lines)
                     for found in [re.search(TOKEN.format(re.escape(token)), line)] if found)
        places.append((*place, token))
    return places


def answers(world, repo: Path, budget: str, log: Path) -> list[tuple[str, str]]:
    """Every answer, in order, of a fresh engine whose cache budget is `budget` and whose cache writes `log`, the index
    deleted first so both budgets start cold; each CLI verb and each hover is asked twice. The first check reads the
    tree before DEC-4 and JOB-4 were minted, so the default tree's later reads continue its logs."""
    shim = world.root / "cache-shim"
    shim.mkdir(exist_ok=True)
    write_sitecustomize(shim, CACHE_SHIM)
    world.env.update({RECORD_CACHE_ENV: budget, "PYTHONPATH": path_first(shim, str(SRC)),
                      "TESSR_TEST_CACHE_LOG": str(log)})
    world.tessr(repo, "system", "engine", "stop")
    world.tessr(repo, "system", "index", "rebuild")
    world.tessr(repo, "system", "engine", "stop")
    before_the_mint = world.git(repo, "rev-parse", "HEAD~2")
    argvs = [("check", "--tree", before_the_mint), ("status",), ("check", "--tree", "default"), ("brief", "Ledger")]
    argvs += [verb for token in CITED for verb in (("resolve", token, "--tree", "default"),
                                                   ("brief", token.split(".")[0]))]
    out = []
    for argv in argvs:
        for attempt in (1, 2):
            result = world.tessr(repo, *argv, "--json")
            out.append((f"{' '.join(argv)} #{attempt}", f"exit {result.code}\n{result.out}"))
    session = Session(world, repo)
    for line, column, token in hovered_at():
        for attempt in (1, 2):
            hover = session.request("textDocument/hover", session.at("docs/guide.md", line, column + 1))
            out.append((f"hover {token} at docs/guide.md:{line + 1}:{column + 1} #{attempt}",
                        json.dumps(hover, sort_keys=True)))
    session.close()
    world.tessr(repo, "system", "engine", "stop")
    return out


def test_ac197_answers_identical_without_and_with_the_cache(world, tmp_path):
    repo = corpus(world)
    uncached = answers(world, repo, "0", tmp_path / "uncached.log")
    cached = answers(world, repo, str(RECORD_CACHE_BYTES), tmp_path / "cached.log")
    assert [name for name, _ in uncached] == [name for name, _ in cached]
    differing = [(name, before, after) for (name, before), (_, after) in zip(uncached, cached) if before != after]
    assert differing == [], "\n".join(f"{name}:\n  budget 0:       {before[:400]}\n  budget default: {after[:400]}"
                                      for name, before, after in differing)
    hovered = [name for name, answer in cached if name.startswith("hover") and answer != "null"]
    assert hovered, f"no hover answered a node, so the hovers compared nothing: {[n for n, _ in cached]}"
    failed = [(name, answer[:200]) for name, answer in cached if answer.startswith("exit ") and
              not answer.startswith("exit 0")]
    assert failed == [], f"every CLI answer exits 0 on the corpus: {failed}"
    lines = [json.loads(line) for line in (tmp_path / "cached.log").read_text("utf-8").splitlines()]
    stored = {line[5] for line in lines if line[0] == "put" and line[5] is not None}
    served = {line[5] for line in lines if line[0] == "hit"}
    assert set(UNREACHED) <= set(KINDS), f"an exception names no kind of AC-197: {sorted(set(UNREACHED) - set(KINDS))}"
    unreached = [kind for kind in KINDS if kind not in stored or kind not in served]
    assert unreached == sorted(UNREACHED, key=KINDS.index), (
        f"kinds not both stored and served at the default budget: {unreached}; declared: {sorted(UNREACHED)} "
        f"(stored {sorted(stored)}, served {sorted(served)})")


NOTES_REGISTRIES = """\
schema = 14

[project]
name = "notes"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""

NOTES = 40


def note(number: int) -> str:
    cited_note = number % NOTES + 1
    return (f"# NOTE-{number}\n\n## Body\n\nThe body of note {number}.\n\n## Refs\n\n"
            f"See NOTE-{cited_note}.body for the next one, and JOB-{number}.steps for its job.\n")


def jobs() -> str:
    return "# Jobs\n\n" + "\n".join(f"## JOB-{number} — Job {number}\n\nJob {number}.\n\n### Steps\n\n"
                                    f"The steps of job {number}.\n" for number in range(1, NOTES + 1))


def test_ac197_the_cache_holds_its_budget_over_a_session(world, tmp_path):
    files = {f"docs/notes/NOTE-{number}.md": note(number) for number in range(1, NOTES + 1)}
    files["docs/jobs.md"] = jobs()
    repo = local_repo_with(world, files, registries=NOTES_REGISTRIES, name="cache-session")
    shim = tmp_path / "cache-shim"
    shim.mkdir()
    write_sitecustomize(shim, CACHE_SHIM)
    log = tmp_path / "cache.log"
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_CACHE_LOG": str(log), RECORD_CACHE_ENV: str(SMALL_BUDGET)}
    world.tessr(repo, "system", "engine", "stop")
    started = world.tessr(repo, "status", "--json", env=env)
    assert started.code == 0, started.out
    client = Client(repo)
    bodies = [("POST", "/v1/check", {"tree": "default", "changed": False}), ("GET", "/v1/status", None)]
    bodies += [("POST", "/v1/resolve", {"address": f"NOTE-{number}.body", "tree": "default"})
               for number in range(1, NOTES + 1, 7)]
    bodies += [("POST", "/v1/brief", {"term": f"JOB-{number}", "tree": "default"}) for number in range(1, NOTES + 1, 9)]
    statuses = []
    for request in range(SESSION_REQUESTS - 1):
        method, path, body = bodies[request % len(bodies)]
        answered = client.request(method, path, body, start=False)
        assert answered is not None, f"request {request + 1}: the engine stopped"
        statuses.append(answered[0])
    world.tessr(repo, "system", "engine", "stop")
    records = sum(file.stat().st_size for file in (repo / ".git/tessera/index").rglob("*.json"))
    lines = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    requests = [line for line in lines if line[0] == "request"]
    over = [(position, line) for position, line in enumerate(lines) if line[2] > line[1]]
    budgets = sorted({line[1] for line in lines})
    hits = max(line[3] for line in lines)
    assert sorted(set(statuses)) == [200], f"every request answers 200: {sorted(set(statuses))}"
    assert budgets == [SMALL_BUDGET], f"the engine's budget is the declared {SMALL_BUDGET} bytes, logged {budgets}"
    assert len(requests) >= SESSION_REQUESTS, f"{len(requests)} requests logged, expected {SESSION_REQUESTS}"
    assert records > 2 * SMALL_BUDGET, f"the fixture's records ({records} bytes) must exceed twice the budget"
    assert over == [], (f"the cache held more than its budget of {SMALL_BUDGET} bytes after {len(over)} of "
                        f"{len(lines)} writes and requests; first: {over[:3]}")
    assert hits > 0, f"the cache served no hit in {SESSION_REQUESTS} requests: {lines[-1]}"


def test_ac197_a_cached_record_is_immutable_and_a_row_table_its_objects(tmp_path):
    index = DerivedIndex(tmp_path / "runtime", cache_bytes=RECORD_CACHE_BYTES)
    key = {"engine": "x", "bytes": "ab" * 32, "entry": "NOTE-1"}
    written = {"root": ["NOTE-1", "root", 1], "nodes": [["NOTE-1.body", "section", 3]]}
    index.put("nodes", key, written)
    written["nodes"].append(["NOTE-1.refs", "section", 7])
    first = index.get("nodes", key)
    assert first == {"root": ["NOTE-1", "root", 1], "nodes": [["NOTE-1.body", "section", 3]]}, \
        f"a caller's change to the value it wrote reached the cache: {first}"
    assert index.get("nodes", key) is first, "a cached record is decoded once, then served as the same object"
    refused = []
    for name, change in (("set a key", lambda: first.__setitem__("nodes", [])),
                         ("append to an array", lambda: first["nodes"].append([])),
                         ("sort an array", lambda: first["nodes"].sort()),
                         ("update an object", lambda: first.update(root=None))):
        try:
            change()
        except TypeError:
            refused.append(name)
    assert len(refused) == 4, f"a cached record must refuse every change; refused only {refused}"
    registry = make_registry("jobs", "JOB", "Jobs", 1, "docs/jobs.md", None, kind=FILE, rows=RowForm("heading", level=2))
    data = jobs().encode("utf-8")
    table = index.rows(data, registry)
    assert index.rows(data, registry) is table and len(table.rows) == NOTES, \
        f"a row table is cached as its objects: {len(table.rows)} rows, expected {NOTES}"
    for deletion in (1, 2, 3):
        shutil.rmtree(index.root)
        index.begin_request()
        assert index.cache.held == 0, (f"deletion {deletion}: a deleted index empties the cache at the next request: "
                                       f"{index.cache.held} bytes held")
        index.put("nodes", key, {"root": [], "nodes": []})
        index.begin_request()
        assert index.cache.held > 0, (f"deletion {deletion}: the request that rebuilt the directory left its records "
                                      "cached for the next request, which found the directory unchanged")
    index.put("nodes", key, {"root": [], "nodes": []})
    index.clear()
    assert index.cache.held == 0, f"index --rebuild's clear empties the cache: {index.cache.held} bytes held"


class Scan:
    """Requests of in-process engine services sharing one record cache whose budget is `budget`, each a `check --tree
    default` begun as the engine begins a request, each index rebuilt first so its first check stores every record it
    reads; per request, its answer, the slots it asked for and was served or missed, the misses not admitted, the
    largest the cache held while it ran, and the records held after it, by slot and encoded size."""

    def __init__(self, world, budget: int):
        from tessr.registries.index import RecordCache

        self.world, self.budget, self.cache = world, budget, RecordCache(budget)
        self.answers: list[dict] = []
        self.served: list[set[tuple]] = []
        self.missed: list[set[tuple]] = []
        self.refused: list[set[tuple]] = []
        self.peak: list[int] = []
        self.held: list[dict[tuple, int]] = []
        self._services: dict[Path, Any] = {}

    def service(self, repo: Path) -> Any:
        from tessr.engine.service import Service

        if repo not in self._services:
            self.world.tessr(repo, "system", "engine", "stop")
            assert self.world.tessr(repo, "system", "index", "rebuild").code == 0
            self.world.tessr(repo, "system", "engine", "stop")
            service = Service(repo, cache_bytes=self.budget)
            service.index.cache = self.cache
            self._services[repo] = service
        return self._services[repo]

    def check(self, repo: Path) -> None:
        from tessr.foundation import gitio
        from tessr.registries.index import RecordCache

        service, cache = self.service(repo), self.cache
        served, missed, refused = set(), set(), set()
        peak = [cache.held]
        real_get, real_put = RecordCache.get, RecordCache.put

        def get(self, slot):
            found = real_get(self, slot)
            if self is cache:
                (served if found is not None else missed).add(slot)
            return found

        def put(self, slot, value, size):
            real_put(self, slot, value, size)
            if self is cache:
                peak.append(self.held)
                if value is not None and self._entries.get(slot, (None,))[0] is not value:
                    refused.add(slot)

        RecordCache.get, RecordCache.put = get, put
        try:
            self.answers.append(gitio.serve(lambda: (service.begin_operation(),
                                                     service.check("default", False, None))[1]))
        finally:
            RecordCache.get, RecordCache.put = real_get, real_put
        self.served.append(served)
        self.missed.append(missed)
        self.refused.append(refused)
        self.peak.append(max(peak))
        self.held.append({slot: size for slot, (_, size, _) in cache._entries.items()})


def other_corpus(world) -> Path:
    """A corpus no record of AC-197's corpus is shared with: other registries, other documents, at other paths, since
    a record of the history of a path (`path-log-last`) is keyed by the path."""
    files = {f"docs/notes/NOTE-{number}.md": note(number) for number in range(1, NOTES + 1)}
    files["docs/tasks.md"] = jobs().replace(".\n", ", in the other corpus.\n")
    registries = NOTES_REGISTRIES.replace('path = "docs/jobs.md"', 'path = "docs/tasks.md"')
    return local_repo_with(world, files, registries=registries, name="other-corpus")


def test_ac197_a_scan_does_not_empty_the_cache(world):
    """W is what one cold `check --tree default` of the corpus stores under an unlimited budget. At half of W: the first
    check keeps more than the budget less the largest record, never holding more than the budget; the second is served
    every record it asks for among those the first kept, at least one, and keeps none of its misses; a third, a check of
    a corpus sharing no record, evicts only records the second did not ask for until its own misses fill the budget,
    then is refused; a fourth like the third is served every record the third kept that it asks for. At W, the second
    misses none. Every answer is the answer at a budget of 0."""
    repo, other = corpus(world), other_corpus(world)
    unlimited = Scan(world, 1 << 40)
    unlimited.check(repo)
    whole, largest = sum(unlimited.held[0].values()), max(unlimited.held[0].values())
    assert whole > 4 * largest, f"the corpus's records ({whole} bytes) must hold more than a few records of {largest}"
    uncached = Scan(world, 0)
    for _ in range(2):
        uncached.check(repo)
    for _ in range(2):
        uncached.check(other)
    assert unlimited.answers[0] == uncached.answers[0]

    half = Scan(world, whole // 2)
    for target in (repo, repo, other, other):
        half.check(target)
    budget = whole // 2
    assert max(half.peak) <= budget, f"the cache held {max(half.peak)} bytes over a budget of {budget}"
    first = half.held[0]
    assert sum(first.values()) > budget - largest, (
        f"the first check kept {sum(first.values())} bytes of a budget of {budget}, the largest record {largest}")
    asked = half.served[1] | half.missed[1]
    lost = sorted(set(first) & half.missed[1])
    assert half.served[1] & set(first) and lost == [], (
        f"the second check missed {len(lost)} of the {len(set(first) & asked)} records it asked for that the first kept")
    assert half.held[1] == first, "the second check kept a miss, or lost a record the first kept"
    shared = (half.served[2] | half.missed[2]) & set(first)
    assert shared == set(), f"the third check's corpus shares {len(shared)} records with the first's"
    evicted = set(half.held[1]) - set(half.held[2])
    assert evicted and not evicted & asked, \
        f"the third check evicted {len(evicted & asked)} records the second asked for"
    assert set(half.held[1]) & asked <= set(half.held[2]), "a record the second asked for left the cache"
    assert half.refused[2], "the third check's misses filled the budget and none was refused"
    third = set(half.held[2]) - set(half.held[1])
    lost = sorted(third & half.missed[3])
    assert half.served[3] & third and lost == [], (
        f"the fourth check missed {len(lost)} of the records the third kept")
    assert half.answers == uncached.answers, "answers at half of W differ from those at a budget of 0"

    full = Scan(world, whole)
    for _ in range(2):
        full.check(repo)
    assert full.missed[1] == set(), f"at a budget of W the second check missed {len(full.missed[1])} records"
    assert full.answers == uncached.answers[:2], "answers at W differ from those at a budget of 0"
    world.tessr(repo, "system", "engine", "stop")
    world.tessr(other, "system", "engine", "stop")


def requests(cache, count: int) -> list[contextvars.Context]:
    """`count` requests begun on `cache` in order, each in a context of its own, as the engine begins concurrent ones."""
    contexts = []
    for _ in range(count):
        context = contextvars.copy_context()
        context.run(cache.begin)
        contexts.append(context)
    return contexts


def slot(name: str) -> tuple[str, bytes]:
    return ("walks", name.encode("ascii"))


def test_ac197_a_record_the_request_before_read_is_kept_whoever_read_it_since():
    """A record the second of three requests read stays protected from the third's misses after the first, older and
    still running, reads it too: a record is charged to the latest request that read or stored it."""
    from tessr.registries.index import RecordCache

    cache = RecordCache(30)
    first, second, third = requests(cache, 3)
    second.run(cache.put, slot("x"), "x", 10)
    first.run(cache.get, slot("x"))
    third.run(cache.put, slot("y"), "y", 10)
    third.run(cache.put, slot("z"), "z", 10)
    third.run(cache.put, slot("w"), "w", 10)
    held = {name for name in "xyzw" if cache.get(slot(name)) is not None}
    assert held == {"x", "y", "z"}, f"the third request's miss evicted what the request before it read: {held}"


def test_ac197_a_request_storing_again_a_record_it_holds_counts_its_size_once():
    """A request whose records fill the budget stores one of them again, the same size: it is admitted, its old size
    no longer counted, and nothing else leaves."""
    from tessr.registries.index import RecordCache

    cache = RecordCache(30)
    (only,) = requests(cache, 1)
    for name in "abc":
        only.run(cache.put, slot(name), name, 10)
    only.run(cache.put, slot("a"), "a again", 10)
    assert [cache.get(slot(name)) for name in "abc"] == ["a again", "b", "c"]
    assert cache.held == 30
