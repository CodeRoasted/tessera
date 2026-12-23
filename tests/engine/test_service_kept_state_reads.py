"""The state of the three reads is really kept, by them alone, and within its bound: counted in processes, files and
bytes, never in time (AC-602, AC-604 and ADR-15.2).

`Reads.building` holds the reads that only the building of an answer makes: objects of git, and the Derived index. A
question answered from memory makes none, and proves the state with the rest."""

from __future__ import annotations

import gc
import json
import os
import re
import shutil
import sys
import tracemalloc
from collections import Counter
from pathlib import Path

import pytest

from support.kept import (BOUND_ENV, DEC_1, DEC_2, DOORS, FIND, QUESTIONS, THREE, WATCH_ENV, Clone, Kept,
                          engines, kept_answers, kept_clone, reading)
from support.view import ok
from support.world import package_copy, write_lf
from tessr.foundation import wire
from tessr.foundation.gitio import SCRATCH_PREFIX

__all__ = ["engines"]

NEW_QUESTIONS = {
    **DOORS,
    "find another word": ("/v1/find", {"words": ["turns"], "tree": "worktree"}, None),
    "brief of another entry": ("/v1/brief", {"term": "DEC-2", "tree": "worktree"}, None),
    "brief of a name": ("/v1/brief", {"term": "Lantern", "tree": "worktree"}, None),
    "hint of another text": ("/v1/hint", {"text": "the second beacon, bravo", "tree": "worktree"}, None)}
BY_REREAD = {"proof": "reread", "why": f"{WATCH_ENV}=0"}


def test_one_state_answers_every_question_through_every_door(world, engines):
    # refs: AC-601, AC-602
    """One `find` by a command builds the state; every other question, asked for the first time, by a command, the
    hook or MCP, then reads nothing that building reads, waits for no refresh, and is the fresh answer."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    first = engine.ask(FIND)
    assert 1 <= first.cost.refreshes <= 2 and first.cost.refresh > 0, first.cost
    answers = {}
    for name, question in NEW_QUESTIONS.items():
        with reading() as reads:
            answer = engine.ask(question)
        assert reads.building == [], f"{name}: built again"
        assert (answer.cost.refreshes, answer.cost.refresh) == (0, 0), f"{name}: waited for a refresh"
        answers[name] = answer.shown
    assert engine.proof() == BY_REREAD
    assert answers == engines.fresh(clone.path, NEW_QUESTIONS)


def test_a_change_is_refreshed_once_for_the_questions_after_it(world, engines):
    # refs: AC-601
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    clone.edit(DEC_1, "alpha", "omega")
    with reading() as reads:
        first = engine.ask(FIND)
    assert reads.building != [] and first.cost.refreshes == 1 and first.cost.refresh > 0, first.cost
    assert b"Beacon omega" in first.raw
    kept_answers(engine, THREE)


def test_an_mcp_client_no_longer_allowed_is_refused(world, engines):
    # refs: AC-601
    """The door's own gate reads the default branch's configuration: it holds over a kept state."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    questions = {name: question for name, question in DOORS.items() if name.endswith("MCP")}
    kept_answers(engine, questions)
    clone.edit(".tessera/registries.toml", 'clients = ["claude-code"]', 'clients = ["another"]')
    clone.git("commit", "-q", "--no-verify", "-am", "another client")
    clone.git("update-ref", "refs/remotes/origin/main", "HEAD")
    now = engine.answers(questions)
    assert all(b"E-MCP-CLIENT" in raw for _, raw in now.values()), now
    assert now == engines.fresh(clone.path, questions)


def _rewritten(path: Path) -> bytes:
    data = path.read_bytes()
    return data.replace(b"prompt", b"PROMPT")


def _by_a_rename(package: Path) -> None:
    fresh = package.parents[2] / "fresh.py"
    fresh.write_bytes(_rewritten(package / MODULE))
    os.replace(fresh, package / MODULE)


def _through_a_hard_link(package: Path) -> None:
    with open(package.parents[2] / "hard.py", "r+b") as handle:
        handle.write(_rewritten(package / MODULE))


def _version_alone(package: Path) -> None:
    project = package.parents[1] / "pyproject.toml"
    project.write_bytes(re.sub(rb'(?m)^version = "[^"]+"', b'version = "9.9.9"', project.read_bytes()))


def _another_build_in_its_place(package: Path) -> None:
    root = package.parents[1]
    root.rename(root.with_name("away"))
    shutil.copytree(root.with_name("away"), root)
    (package / MODULE).write_bytes(_rewritten(package / MODULE))


MODULE = "citations/hints.py"
PACKAGE_CHANGES = {"a module in place": lambda package: (package / MODULE).write_bytes(_rewritten(package / MODULE)),
                   "a module through a hard link": _through_a_hard_link, "a module by a rename": _by_a_rename,
                   "the version alone": _version_alone, "another build in its place": _another_build_in_its_place}


@pytest.mark.parametrize("change, asked", [*((change, "find") for change in PACKAGE_CHANGES),
                                           ("a module in place", "check")])
def test_a_read_after_the_package_changed_is_refused(world, engines, monkeypatch, change, asked):
    # refs: AC-601
    """The installed package is an input too (AC-522): a kept answer is not given by a build that is no longer there,
    and no other read is."""
    package = package_copy(world.root / "on-disk") / "tessr"
    os.link(package / MODULE, world.root / "hard.py")
    monkeypatch.setattr(wire, "PACKAGE", package)
    monkeypatch.setattr("tessr.PACKAGE_DIRECTORY", package)
    engine = engines.start(kept_clone(world).path)
    kept_answers(engine, THREE)
    PACKAGE_CHANGES[change](package)
    status, raw, _ = engine.request(*(APART["check"] if asked == "check" else ("POST", *FIND[:2])))
    assert (status, json.loads(raw)["error"]["code"]) == (409, "E-ENGINE-VERSION"), raw


# -- the reads that are no question --------------------------------------------------------------------------------

APART = {"check": ("POST", "/v1/check", {"tree": "worktree"}), "status": ("GET", "/v1/status", {}),
         "resolve": ("POST", "/v1/resolve", {"address": "DEC-1", "tree": "worktree"}),
         "a plan of mint": ("POST", "/v1/mint", {"registry": "dec", "title": "Planned", "plan": True}),
         "a plan of fix": ("POST", "/v1/fix", {"plan": True})}


def _reads_of(engine: Kept, name: str) -> tuple[bytes, Counter[str]]:
    method, path, body = APART[name]
    with reading() as reads:
        status, raw, _ = engine.request(method, path, body)
    assert status == 200, raw
    told = [" ".join(argv) for argv in reads.spawned] + reads.opened
    return raw, Counter(re.sub(rf"({re.escape(SCRATCH_PREFIX)})\w+", r"\1", line) for line in told)


@pytest.mark.parametrize("name", APART)
def test_a_read_that_is_no_question_reads_the_files_afresh_and_keeps_nothing(world, engines, name):
    # refs: AC-601
    """It starts the same processes and opens the same files whether or not a state is kept, and makes none itself:
    the first question after it still builds."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    _reads_of(engine, name)
    alone = _reads_of(engine, name)
    assert sum(alone[1].values()) > 0
    assert engine.proof() == {"proof": None, "why": None}, "no question was asked"
    assert engine.ask(FIND).cost.refreshes >= 1, f"the first question after {name} did not say that it built a state"
    kept_answers(engine, THREE)
    assert _reads_of(engine, name) == alone, f"{name} read less, or other files, beside a kept state"


def test_the_reads_that_are_no_question_never_answer_from_the_state(world, engines):
    # refs: AC-601
    """The state is made false by a change that no question has met: a document edited, one removed, and one more that
    cites a number no Ledger holds. Each other read answers as an engine that keeps none."""
    clone = kept_clone(world)
    keeps, nothing = engines.start(clone.path), engines.start(clone.path, **{BOUND_ENV: "0"})
    kept_answers(keeps, THREE)
    before = {name: nothing.request(*request)[:2] for name, request in APART.items()}
    clone.edit(DEC_1, "Beacon alpha", "Copper kettle")
    (clone.path / DEC_2).unlink()
    clone.write("docs/dec/new.md", "# New\n\nCites DEC-77.\n")
    told = {name: keeps.request(*request)[:2] for name, request in APART.items()}
    assert told == {name: nothing.request(*request)[:2] for name, request in APART.items()}
    assert told["check"] != before["check"], "the change is in no answer"


# -- the bound and the reasons -------------------------------------------------------------------------------------

@pytest.mark.parametrize("bound, why", [("0", f"{BOUND_ENV}=0"), ("1000", "the kept state is over 1000 bytes")])
def test_nothing_is_kept_past_the_bound(world, engines, bound, why):
    # refs: AC-602, AC-604
    clone = kept_clone(world)
    engine = engines.start(clone.path, **{BOUND_ENV: bound})
    first = engine.answers(QUESTIONS)
    with reading() as reads:
        again = engine.ask(FIND)
    assert reads.building != [], "an answer from memory, past the bound"
    assert engine.proof() == {"proof": "none", "why": why}
    assert again.shown == first["find"] and first == engines.fresh(clone.path, QUESTIONS)


@pytest.mark.skipif(sys.platform == "win32", reason="the git put first on PATH is a shell script")
def test_nothing_is_kept_where_git_cannot_list_its_configuration(world, engines, monkeypatch):
    # refs: AC-602
    """A `git` whose `config --list` fails: the inputs cannot be proved, so each question reads the disk."""
    clone = kept_clone(world)
    fresh = engines.fresh(clone.path, THREE)
    shim = world.root / "bin/git"
    shim.parent.mkdir()
    write_lf(shim, '#!/bin/sh\ncase " $* " in *" config "*"--list "*|*" config list "*) '
                   'echo "fatal: no listing today" >&2; exit 128;; esac\n'
                   f'exec "{shutil.which("git")}" "$@"\n')
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(shim.parent), prepend=":")
    engine = engines.start(clone.path)
    assert engine.answers(THREE) == fresh
    assert engine.proof() == {"proof": "none",
                              "why": "git could not list the clone's inputs: fatal: no listing today"}
    clone.edit(DEC_1, "alpha", "omega")
    assert b"Beacon omega" in engine.ask(FIND).raw


@pytest.mark.skipif(sys.platform == "win32", reason="the filter is a shell script")
@pytest.mark.parametrize("documents", [(DEC_1,), (DEC_1, DEC_2)], ids=["one document", "two documents"])
def test_a_filter_that_gives_other_text_at_each_run_is_named(world, engines, documents):
    # refs: AC-602
    """The clean filter adds the number of its runs. The second question's refresh, and the third's, come from document
    ids alone, their bytes unchanged: the status then says so. Each answer still shows the documents as they are. The
    filter mended, a state is kept again."""
    clone = kept_clone(world)
    runs = clone.write("../beside/runs", "")
    program = clone.write("../beside/count.sh", f"cat; echo >>'{runs}'; wc -l <'{runs}'\n")
    clone.git("config", "filter.count.clean", f"sh '{program}'")
    for document in documents:
        clone.write(document, f"{(clone.path / document).read_text('utf-8')}\nOne more line.\n")
    clone.write(".git/info/attributes", "".join(f"{document} filter=count\n" for document in documents))
    engine = engines.start(clone.path)
    assert engine.ask(FIND).status == 200
    assert engine.proof() == BY_REREAD
    for _ in range(2):
        answer = engine.ask(FIND)
        assert answer.status == 200 and answer.cost.refreshes >= 1, answer
        assert b"Beacon alpha" in answer.raw
    told = engine.proof()
    assert told["proof"] == "none", told
    assert told["why"] in [f"the filter of {document} gives other text at each run" for document in documents], told
    program.write_text("cat\n", "utf-8")
    kept_answers(engine, THREE)
    assert engine.proof() == BY_REREAD


def test_the_status_line_names_the_reread(world):
    # refs: AC-602
    """`tessr system engine status`, after two `brief` asked of the command line. The engine's log says it once, where
    the proof changed, and neither answer says a word of it."""
    clone = kept_clone(world)
    env = {WATCH_ENV: "0"}
    for _ in range(2):
        told = ok(world.tessr(clone.path, "brief", "DEC-1", env=env), "brief")
        assert "reread" not in told.out + told.err and "kept" not in told.out + told.err
    shown = ok(world.tessr(clone.path, "system", "engine", "status", env=env), "status").out
    assert "  kept      proved by a reread: TESSR_WATCH=0" in shown.splitlines(), shown
    log = (clone.path / ".git/tessera/engine.log").read_text("utf-8")
    assert log.count("proved by a reread: TESSR_WATCH=0") == 1, log


BLOCK = "one more line of the beacon\n" * 8_000
"""Some 220 KB of a document: more than anything else a state of the fixture holds."""


def _growth(engine: Kept, clone: Clone, refreshes: int) -> int:
    """The bytes this process holds more after `refreshes` changes of one document, each asked about."""
    def rewritten(number: int) -> None:
        clone.write("docs/dec/large.md", f"# Large {number}\n\n{number}{BLOCK}")
        assert engine.ask(FIND).status == 200

    for number in range(4):
        rewritten(number)
    gc.collect()
    held = tracemalloc.get_traced_memory()[0]
    for number in range(refreshes):
        rewritten(100 + number)
    gc.collect()
    return tracemalloc.get_traced_memory()[0] - held


def test_a_refresh_lets_go_of_the_state_before_it(world, engines):
    # refs: AC-604
    """After 10 changes of a large document the engine holds no more than one that keeps nothing, to within five of
    the documents: it does not hold the states it replaced."""
    clone = kept_clone(world)
    tracemalloc.start()
    try:
        keeps = engines.start(clone.path)
        kept = _growth(keeps, clone, 10)
        kept_answers(keeps, THREE)
        keeps.stop()
        nothing = _growth(engines.start(clone.path, **{BOUND_ENV: "0"}), clone, 10)
    finally:
        tracemalloc.stop()
    assert kept < max(nothing, 0) + 5 * len(BLOCK), f"{kept} bytes more, {nothing} in an engine that keeps nothing"
