"""AC-472, AC-473: a mint pushes first, with no fetch, on the Ledger head its clone wrote with that head's parent, and
loses one push and nothing else when the remote moved. AC-474: the winner's wait is taken only on evidence that another
clone is writing now. AC-520: a write that keeps losing is refused only once the retry budget has passed and eight of
its attempts have lost.

Each clone's engine is a `Service` of the test's process, driven as the engine drives one: an operation begun, the
mint served, then the marks its reads moved. Its clock, its sleep and its random source are the test's: the clock
moves only when the test moves it, when a push is sent (`CYCLE` by default, the time a write cycle takes) and when the
engine sleeps. Every git command it runs is traced (`GIT_TRACE2_EVENT`), and a mint's fetches and pushes are counted from the
trace, the processes the engine started alone, not git's own children."""

from __future__ import annotations

import json
import os
import random
import re
from pathlib import Path

import pytest

from support.recovery import cleared
from support.regressed import rejoined, restored
from support.serving import as_a_command
from support.world import EXAMPLE_REGISTRIES, local_repo_with, write_lf
from tessr.engine.service import MintRequest, Service
from tessr.foundation.errors import TesseraError

REF = "refs/tessera/alloc/dec"
CYCLE = 0.4
"""What the test's clock counts for one push: the duration of a write cycle."""
BUDGET = 30.0
"""The retry budget, `TESSR_MINT_RETRY_SECONDS` at its default."""


class Clock:
    """The engine's monotonic clock and its sleep: time moves when the test moves it, by `CYCLE` on each push, and by
    every sleep, which is recorded."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class Engine:
    """One clone's engine in the test's process: its service, its clock, and the trace of every git it runs. `before`
    runs before each push, `after` after it, given what the push answered."""

    def __init__(self, clone: Path, monkeypatch, trace: Path, before=None, after=None, cycle: float = CYCLE):
        self.clone = clone
        self.clock = Clock()
        self.cycle = cycle
        self.told: list[float] = []
        self.trace = trace
        self.before_push = before
        self.after_push = after
        self.asker = as_a_command(clone, {**os.environ, "GIT_TRACE2_EVENT": str(trace)})
        with self.asker.asking():
            self.service = Service(clone, clock=self.clock, sleep=self.clock.sleep, rng=random.Random(474))
        self.service.lost = lambda: self.told.append(self.clock.now)
        built = self.service.allocator

        def allocator(state):
            made = built(state)
            push = made.push

            def timed(writes):
                if self.before_push is not None:
                    self.before_push()
                self.clock.now += self.cycle
                pushed = push(writes)
                if self.after_push is not None:
                    self.after_push(pushed)
                return pushed

            made.push = timed
            return made

        self.service.allocator = allocator

    def commands(self) -> list[str]:
        """The git subcommands this engine ran, in order: each process it started, never git's own children."""
        found = []
        text = self.trace.read_text("utf-8") if self.trace.exists() else ""
        for line in text.splitlines():
            event = json.loads(line)
            if event.get("event") != "start" or "/" in event.get("sid", ""):
                continue
            argv = event["argv"][1:]
            while argv and argv[0].startswith("-"):
                if argv.pop(0) in ("-C", "-c"):
                    argv.pop(0)
            found.append(argv[0] if argv else "")
        return found

    def serve(self, *requests: MintRequest) -> tuple[list, list[str], list[float]]:
        """One operation of the engine's queue serving `requests` together, as a group of mints waiting in it is
        served: each request's outcome, the entry or the refusal, the fetches and pushes it ran in order, and
        the sleeps it took."""
        ran, slept = len(self.commands()), len(self.clock.sleeps)
        with self.asker.asking():
            self.service.begin_operation()
            outcomes = self.service.mint(list(requests))
            self.service.advance(self.service.seen())
        network = [command for command in self.commands()[ran:] if command in ("fetch", "push")]
        return outcomes, network, self.clock.sleeps[slept:]

    def attempt(self, title: str, registry: str = "dec") -> tuple[object, list[str]]:
        """`tessr mint <registry> "<title>"`, as the engine serves it: its outcome, the entry or the refusal, and the
        fetches and pushes it ran in order."""
        (outcome,), network, _ = self.serve(MintRequest(registry, title, provisional=False))
        return outcome, network

    def mint(self, title: str) -> tuple[dict, list[str], list[float]]:
        """`tessr mint dec "<title>"`, as the engine serves it, granted: the minted entry, the fetches and pushes it
        ran in order, and the sleeps it took."""
        (outcome,), network, slept = self.serve(MintRequest("dec", title, provisional=False))
        assert isinstance(outcome, dict), f"the mint of {title!r} was refused: {outcome}"
        return outcome, network, slept


def two_clones(world) -> tuple[Path, Path, Path]:
    remote = world.seeded_remote()
    a = world.clone(remote, "a")
    b = world.clone(remote, "b")
    for clone in (a, b):
        assert world.tessr(clone, "setup", "converge").code == 0
        world.tessr(clone, "system", "engine", "stop")
    return remote, a, b


def b_mints(world, b: Path, title: str) -> None:
    assert world.tessr(b, "mint", "dec", title).code == 0
    world.tessr(b, "system", "engine", "stop")


class Rival:
    """Clone `b`'s engine in the test's process, on the real clock, as the engine serves a mint: `mints` grants `b` the
    next number of `dec`, `limit` times at most, so that a push of `a` it runs before loses."""

    def __init__(self, b: Path, limit: int | None = None):
        self.asker = as_a_command(b)
        with self.asker.asking():
            self.service = Service(b)
        self.limit = limit
        self.minted = 0

    def mints(self) -> None:
        if self.limit is not None and self.minted >= self.limit:
            return
        self.minted += 1
        with self.asker.asking():
            self.service.begin_operation()
            (outcome,) = self.service.mint([MintRequest("dec", f"b {self.minted}", provisional=False)])
            self.service.advance(self.service.seen())
        assert isinstance(outcome, dict), f"b's mint {self.minted} was refused: {outcome}"


def no_fetch_twice(network: list[str]) -> bool:
    return all(not (first == second == "fetch") for first, second in zip(network, network[1:]))


def test_ac474_a_grant_another_clone_made_before_this_engines_first_read_starts_no_wait(world, monkeypatch, tmp_path):
    _, a, b = two_clones(world)
    b_mints(world, b, "b once")
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    for n in (1, 2, 3):
        entry, network, slept = engine.mint(f"a {n}")
        assert entry["number"] == n + 1, entry
        assert slept == [], f"a's mint {n} waited {slept} with nobody else writing"
        assert no_fetch_twice(network), f"a's mint {n} fetched twice with no push between: {network}"


def test_ac474_a_head_another_clone_granted_since_a_recent_read_is_the_evidence(world, monkeypatch, tmp_path):
    _, a, b = two_clones(world)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.mint("a first")
    b_mints(world, b, "b between")
    engine.clock.now += 5.0
    entry, network, slept = engine.mint("a finds b's head")
    assert (entry["number"], slept) == (3, []), "a builds on b's head at once"
    entry, network, slept = engine.mint("a finds its own head")
    assert entry["number"] == 4, entry
    assert len(slept) == 1 and 0 <= slept[0] <= CYCLE, f"a waits at most one cycle: {slept}"
    assert network[:2] == ["fetch", "fetch"] and network.count("push") == 1, \
        f"a waits between two fetches, then pushes: {network}"
    engine.clock.now += BUDGET
    entry, network, slept = engine.mint("a, the budget later")
    assert (entry["number"], slept) == (5, []), f"the evidence lasts the retry budget: {slept}"


def test_ac474_the_same_head_after_a_read_the_budget_old_is_no_evidence(world, monkeypatch, tmp_path):
    _, a, b = two_clones(world)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.mint("a first")
    b_mints(world, b, "b between")
    engine.clock.now += BUDGET
    engine.mint("a finds b's head a budget after its last read")
    entry, network, slept = engine.mint("a finds its own head")
    assert (entry["number"], slept) == (4, []), f"no evidence, no wait: {slept}"
    assert no_fetch_twice(network), network


def test_ac474_a_lost_push_holds_the_evidence_and_the_loser_never_waits(world, monkeypatch, tmp_path):
    _, a, b = two_clones(world)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.mint("a first")
    engine.clock.now += BUDGET
    raced: list[bool] = []

    def b_takes_the_number() -> None:
        if not raced:
            raced.append(True)
            b_mints(world, b, "b wins the race")

    engine.before_push = b_takes_the_number
    entry, network, slept = engine.mint("a loses a push")
    engine.before_push = None
    assert raced and entry["number"] == 3, entry
    assert slept == [], f"the clone that lost retries at once: it waited {slept}"
    assert network.count("push") == 2, f"one lost push, one won: {network}"
    entry, network, slept = engine.mint("a finds its own head")
    assert entry["number"] == 4 and len(slept) == 1, f"the lost push is the evidence: {slept}"


# -- AC-472: a mint pushes first where its clone wrote the Ledger's last two commits --------------------------------

def owned(world, monkeypatch, tmp_path, **engine) -> tuple[Path, Path, Path, Engine, str]:
    """AC-472's clone `a`: its engine granted DEC-1 and DEC-2 with no other clone writing, then idled one cycle; and
    clone `b`. Answers the remote, `a`, `b`, `a`'s engine and the head `a` holds."""
    remote, a, b = two_clones(world)
    held = Engine(a, monkeypatch, tmp_path / "a.trace", **engine)
    for title in ("a one", "a two"):
        held.mint(title)
    held.clock.now += CYCLE
    return remote, a, b, held, world.remote_refs(remote)[REF]


def entry_file(clone: Path, number: int, title: str) -> bytes:
    return f"# DEC-{number} — {title}\n".encode("utf-8")


def test_ac472_a_mint_pushes_on_the_head_its_clone_wrote_then_reads_back(world, monkeypatch, tmp_path):
    remote, a, _, engine, held = owned(world, monkeypatch, tmp_path)
    entry, network, slept = engine.mint("pushed first")
    assert network == ["push", "fetch"], f"one push, then the read-back, and no fetch before: {network}"
    assert slept == [], slept
    assert entry == {"id": "DEC-3", "number": 3, "address": "DEC-3", "path": "docs/dec/DEC-3.md",
                     "provisional": False}, entry
    assert (a / "docs/dec/DEC-3.md").read_bytes() == entry_file(a, 3, "pushed first")
    landed = world.remote_refs(remote)[REF]
    assert world.git(remote, "rev-parse", f"{landed}^") == held, "the grant is not a child of the head a held"
    twin, network, _ = engine.mint("fetched first")
    assert network == ["fetch", "push", "fetch"], f"a mint sooner than a cycle after the last fetches: {network}"
    assert set(twin) == set(entry) and (a / "docs/dec/DEC-4.md").read_bytes() == entry_file(a, 4, "fetched first")


def test_ac472_a_group_waiting_together_is_granted_by_the_one_push(world, monkeypatch, tmp_path):
    remote, a, _, engine, held = owned(world, monkeypatch, tmp_path)
    titles = ["first of three", "second of three", "third of three"]
    outcomes, network, _ = engine.serve(*(MintRequest("dec", title, provisional=False) for title in titles))
    assert [outcome["id"] for outcome in outcomes] == ["DEC-3", "DEC-4", "DEC-5"], outcomes
    assert network == ["push", "fetch"], network
    assert world.git(remote, "rev-list", "--count", f"{held}..{REF}") == "1", "one Ledger commit grants the group"


def test_ac472_an_engine_that_has_written_nothing_since_it_started_has_no_cycle_to_wait_out(world, monkeypatch,
                                                                                         tmp_path):
    _, a, _ = two_clones(world)
    for title in ("one", "two"):
        assert world.tessr(a, "mint", "dec", title).code == 0
    world.tessr(a, "system", "engine", "stop")
    entry, network, _ = Engine(a, monkeypatch, tmp_path / "a.trace").mint("first of a new engine")
    assert (entry["number"], network) == (3, ["push", "fetch"]), (entry, network)


def test_ac472_after_another_clones_grant_and_a_fetch_two_mints_fetch_first_and_the_third_does_not(
        world, monkeypatch, tmp_path):
    _, a, b, engine, _ = owned(world, monkeypatch, tmp_path)
    b_mints(world, b, "b grants")
    with engine.asker.asking():
        engine.service.begin_operation()
        engine.service.fetch(plan_only=False)
    networks = []
    for n in (1, 2, 3):
        engine.clock.now += BUDGET
        networks.append(engine.mint(f"a {n}")[1])
    assert networks == [["fetch", "push", "fetch"], ["fetch", "push", "fetch"], ["push", "fetch"]], networks


def storage_removed(world, remote, a, b, engine):
    """The storage directory of the Registry design-notes absent: convergence would create it."""
    (a / "docs/design-notes").rmdir()


def registry_declared(world, remote, a, b, engine):
    """A Registry `notes` declared on the Default branch, with no Ledger yet: convergence would create it."""
    world.write_config(b, EXAMPLE_REGISTRIES + NOTES)
    world.commit_all(b, "declare notes")
    world.git(b, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin")


def act_landed(world, remote, a, b, engine):
    """A retirement drafted in `b` landed on the Default branch, its line awaiting its record in the Ledger."""
    write_lf(b / ".tessera/moves", "retire\tDEC-1\t0\n")
    world.commit_all(b, "draft the retirement of DEC-1")
    world.git(b, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin")


def file_to_adopt(world, remote, a, b, engine):
    """A numbered file landed in the storage of design-notes, whose Ledger has granted no number: convergence would
    adopt it."""
    write_lf(b / "docs/design-notes/DN-1.md", "# DN-1 — Written before the first grant\n")
    world.commit_all(b, "a design note numbered by hand")
    world.git(b, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin")


def view_behind(world, remote, a, b, engine):
    """The view of `dec` set back one commit, behind its mark."""
    view = "refs/tessera/fetched/origin/dec"
    world.git(a, "update-ref", view, world.git(a, "rev-parse", f"{view}~1"))


def view_elsewhere(world, remote, a, b, engine):
    """The view of `design-notes` at a commit of another history."""
    view = "refs/tessera/fetched/origin/design-notes"
    tree = world.git(a, "rev-parse", f"{view}^{{tree}}")
    world.git(a, "update-ref", view, world.git(a, "commit-tree", tree, "-m", "another history"))


def refused_on_the_held_head(world, remote, a, b, engine):
    """A file at the path of the number the held head would grant, which another clone's grant moves past."""
    write_lf(a / "docs/dec/DEC-3.md", "# DEC-3 — written by hand\n")
    b_mints(world, b, "b takes DEC-3")


NOTES = '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n' \
        '\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n'


@pytest.mark.parametrize("change", [storage_removed, registry_declared, act_landed, file_to_adopt, view_behind,
                                    view_elsewhere, refused_on_the_held_head], ids=lambda change: change.__name__)
def test_ac472_each_condition_alone_sends_the_mint_to_its_fetch(world, monkeypatch, tmp_path, change):
    remote, a, b, engine, _ = owned(world, monkeypatch, tmp_path)
    change(world, remote, a, b, engine)
    outcome, network = engine.attempt("after the change")
    assert network[:1] == ["fetch"], f"{change.__doc__}: {network}"
    assert isinstance(outcome, dict), f"{change.__doc__}: refused {outcome}"
    if change is refused_on_the_held_head:
        assert outcome["id"] == "DEC-4", "the refusal on the held head is never given: the fetch lifts it"


def test_ac472_a_draft_a_plan_and_local_mode_run_what_they_ran(world, monkeypatch, tmp_path):
    remote, a, _, engine, _ = owned(world, monkeypatch, tmp_path)
    before = world.remote_refs(remote)
    (draft,), network, _ = engine.serve(MintRequest("dec", "a draft", provisional=True))
    assert network == [] and draft["provisional"], f"a draft mint runs nothing against the remote (AC-534): {network}"
    ran = len(engine.commands())
    with engine.asker.asking():
        engine.service.begin_operation()
        planned = engine.service.mint_plan(MintRequest("dec", "a plan", provisional=False, plan=True))
    assert planned["id"] == "DEC-3" and "push" not in engine.commands()[ran:], planned
    assert world.remote_refs(remote) == before
    local = local_repo_with(world, {}, registries=EXAMPLE_REGISTRIES, name="local")
    alone = Engine(local, monkeypatch, tmp_path / "local.trace")
    for title in ("one", "two", "three"):
        assert alone.mint(title)[1] == [], "in Local mode a mint runs no fetch and no push"


def test_ac472_every_other_command_that_writes_a_ledger_fetches_first(world, monkeypatch, tmp_path):
    _, a, _, engine, _ = owned(world, monkeypatch, tmp_path)
    trace = tmp_path / "retire.trace"
    for argv in (("retire", "--now", "DEC-1", "--force"), ("sync",)):
        world.tessr(a, "system", "engine", "stop")
        trace.unlink(missing_ok=True)
        result = world.tessr(a, *argv, env={"GIT_TRACE2_EVENT": str(trace)})
        assert result.code == 0, result.out + result.err
        world.tessr(a, "system", "engine", "stop")
        engine.trace = trace
        network = [command for command in engine.commands() if command in ("fetch", "push")]
        assert network[:1] == ["fetch"], f"tessr {' '.join(argv)}: {network}"


# -- AC-473: a first push that loses costs one push and nothing else --------------------------------------------------

def test_ac473_another_clones_grant_costs_one_push(world, monkeypatch, tmp_path):
    remote, a, b, engine, _ = owned(world, monkeypatch, tmp_path)
    b_mints(world, b, "b moves the remote")
    moved = world.remote_refs(remote)[REF]
    entry, network, slept = engine.mint("after b")
    assert network == ["push", "fetch", "push", "fetch"], network
    assert (entry["number"], slept) == (4, []), (entry, slept)
    assert entry == {"id": "DEC-4", "number": 4, "address": "DEC-4", "path": "docs/dec/DEC-4.md",
                     "provisional": False}, entry
    assert (a / "docs/dec/DEC-4.md").read_bytes() == entry_file(a, 4, "after b")
    assert world.git(remote, "rev-parse", f"{world.remote_refs(remote)[REF]}^") == moved


def test_a_first_push_that_landed_and_was_built_upon_before_its_read_back_is_won(world, monkeypatch, tmp_path):
    """AC-494 where `a` pushes first (AC-472): `b` mints on top of `a`'s landed push before `a` reads the
    ref back, and `a`'s mint is won by that one push, with no retry."""
    remote, a, b, engine, held = owned(world, monkeypatch, tmp_path)
    landed: list[str] = []

    def b_builds_on_it(pushed) -> None:
        if not landed:
            assert pushed.returncode == 0, pushed.stderr
            landed.append(world.remote_refs(remote)[REF])
            b_mints(world, b, "b on top")

    engine.after_push = b_builds_on_it
    entry, network, slept = engine.mint("pushed first")
    log = world.git(remote, "log", "--format=%H %s", REF)
    assert network == ["push", "fetch"], f"one push, then the read-back, and no retry: {network}\n{log}"
    assert (entry["number"], slept) == (3, []), (entry, slept, log)
    assert (a / "docs/dec/DEC-3.md").read_bytes() == entry_file(a, 3, "pushed first")
    assert world.git(remote, "rev-parse", f"{landed[0]}^") == held, "the push did not land on the head a held"
    assert world.git(remote, "rev-parse", f"{world.remote_refs(remote)[REF]}^") == landed[0], log
    rows = world.ledger_file(remote, REF, "entries").splitlines()
    assert [row.split("\t")[0] for row in rows] == ["1", "2", "3", "4"], f"a row no mint returned:\n{rows}\n{log}"


def forced_back(world, remote, held):
    world.git(remote, "update-ref", REF, world.git(remote, "rev-parse", f"{held}^"), held)
    return restored(held, REF)


def deleted(world, remote, held):
    world.git(remote, "update-ref", "-d", REF, held)
    return ("if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was deleted, the owner of these "
            "numbers puts it back at a terminal: tessr setup converge")


def another_history(world, remote, held):
    tree = world.git(remote, "rev-parse", f"{held}^{{tree}}")
    world.git(remote, "update-ref", REF, world.git(remote, "commit-tree", tree, "-m", "another history"), held)
    return rejoined("dec")


@pytest.mark.parametrize("change", [forced_back, deleted, another_history], ids=lambda change: change.__name__)
def test_ac473_a_ledger_moved_back_or_away_keeps_its_value_and_is_refused(world, monkeypatch, tmp_path, change):
    remote, a, _, engine, held = owned(world, monkeypatch, tmp_path)
    then = change(world, remote, held)
    left = world.remote_refs(remote)
    outcome, network = engine.attempt("refused")
    assert network == ["push", "fetch"], network
    assert world.remote_refs(remote) == left, "the push changed the remote: a plain push would have put the head back"
    error = outcome.diagnostics[0]
    assert (error.code, error.location, error.next) == ("E-ALLOC-REGRESSION", REF, then), error
    assert held in error.expected, error
    assert not (a / "docs/dec/DEC-3.md").exists(), "a refused mint wrote its file"


def as_a_fetch_first_ends(world, a: Path, engine: Engine, outcome) -> None:
    """The mint after a lost first push ended as a mint that fetches first ends in the same state: the next one, its
    view of `dec` set behind its mark where it holds one, so that it fetches first."""
    if "refs/tessera/fetched/origin/dec" in world.git(a, "for-each-ref", "refs/tessera/fetched/"):
        view_behind(world, None, a, None, engine)
    again, fetched = engine.attempt("again")
    assert fetched[:1] == ["fetch"], fetched
    shown = [(diag.code, diag.location, diag.next) for diag in getattr(outcome, "diagnostics", [])]
    assert shown == [(diag.code, diag.location, diag.next) for diag in getattr(again, "diagnostics", [])], \
        f"after the first push: {outcome}\nfetching first: {again}"


def test_ac473_a_remote_that_holds_no_ledger_takes_no_ref(world, monkeypatch, tmp_path):
    remote, a, _, engine, held = owned(world, monkeypatch, tmp_path)
    bare = world.root / "branches-only.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(bare))
    assert world.remote_refs(bare) == {}, "a bare clone holds no ref under refs/tessera/"
    world.git(a, "remote", "set-url", "origin", str(bare))
    outcome, network = engine.attempt("on another remote")
    assert network[:2] == ["push", "fetch"] and world.remote_refs(bare) == {}, network
    as_a_fetch_first_ends(world, a, engine, outcome)


def test_ac473_an_unreachable_remote_is_refused_with_the_number_its_push_may_have_taken(world, monkeypatch, tmp_path):
    """Nobody can tell whether the push landed, so the refusal names the number and the mint writes nothing (ADR-2.2,
    "After a read-back that fails")."""
    _, a, _, engine, _ = owned(world, monkeypatch, tmp_path)
    world.git(a, "remote", "set-url", "origin", str(world.root / "gone.git"))
    outcome, network = engine.attempt("unreachable")
    assert network == ["push", "fetch"], network
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code) == ("E-ALLOC-REMOTE", 2), outcome
    assert re.search(r"; DEC-3 may be taken, by commit [0-9a-f]{12}$", error.message), error.message
    assert error.next == ('if this clone should reach the remote, once it answers: tessr mint dec "unreachable"; if you work '
                          "offline: run the command again with --provisional"), error.next
    assert not (a / "docs/dec/DEC-3.md").exists()


@pytest.mark.parametrize(("budget", "attempts"), [(0.0, 8), (9.5 * CYCLE, 10)], ids=["the count", "the budget"])
def test_ac473_the_retries_after_a_lost_first_push_share_one_budget_counted_from_it(world, monkeypatch, tmp_path,
                                                                                    budget, attempts):
    """AC-520's lost first push: the push is the first lost attempt, and the budget and the count both start at it.
    With no budget the eighth lost attempt refuses, the first push among the eight; with a budget of 9.5 cycles the
    tenth does, the first to end 9.5 cycles after that push began."""
    _, a, b, engine, _ = owned(world, monkeypatch, tmp_path)
    engine.asker.variables["TESSR_MINT_RETRY_SECONDS"] = str(budget)
    rival = Rival(b)
    engine.before_push = rival.mints
    outcome, network = engine.attempt("always beaten")
    engine.before_push = None
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code, error.found) == ("E-ALLOC-CONTENTION", 2, f"{attempts} lost attempts"), (
        f"at a budget of {budget:g} s: {outcome}, after {rival.minted} mints of b")
    assert network == ["push", "fetch"] * attempts, f"one push no fetch precedes, then the retries: {network}"
    assert len(engine.told) == attempts - 1, (
        f"each lost attempt the mint went on from, the first push's among them, is told: {engine.told}")


def test_ac473_another_ledgers_regression_found_by_the_read_back_refuses_the_mint_once_its_file_is_written(
        world, monkeypatch, tmp_path):
    remote, a, b = two_clones(world)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    for title in ("one note", "two notes"):
        outcome, _ = engine.attempt(title, "design-notes")
        assert isinstance(outcome, dict), outcome
    for title in ("a one", "a two"):
        engine.mint(title)
    engine.clock.now += CYCLE
    notes = "refs/tessera/alloc/design-notes"
    noted = world.remote_refs(remote)[notes]
    world.git(remote, "update-ref", notes, world.git(remote, "rev-parse", f"{noted}^"), noted)
    outcome, network = engine.attempt("lands, then refused")
    assert network == ["push", "fetch"], network
    error = outcome.diagnostics[0]
    assert (error.code, error.location) == ("E-ALLOC-REGRESSION", notes), outcome
    assert "design-notes (not among your arguments)" in error.message, error.message
    assert world.ledger_file(remote, REF, "counter") == "3\n", "the push landed: DEC-3 is granted"
    written = a / "docs/dec/DEC-3.md"
    assert written.is_file() and "lands, then refused" in written.read_text("utf-8"), "the number is taken, so its document is written"
    assert "DEC-3" in error.message, f"the refusal names what was written: {error.message}"
    status = world.tessr(a, "status", "dec", "--json")
    assert [entry["state"] for entry in status.json()["entries"] if entry["address"] == "DEC-3"] == ["bound"], \
        status.out
    again, network = engine.attempt("fetches first")
    assert network == ["fetch"], f"the view of design-notes stands off its mark: {network}"
    assert again.diagnostics[0].code == "E-ALLOC-REGRESSION", again


@pytest.mark.parametrize("first", [True, False], ids=["pushing first", "fetching first"])
def test_ac473_every_ledger_cleared_by_another_clone_takes_no_ref(world, monkeypatch, tmp_path, first):
    # refs: AC-473, AC-627
    """`b` clears every Ledger; `a`'s first push creates no ref, and its mint then ends as a mint that fetches first
    ends in that state, run here too: `a`'s configuration still declares the Registry, and nobody gave the word for
    its next Ledger."""
    remote, a, b, engine, _ = owned(world, monkeypatch, tmp_path)
    if not first:
        engine.clock.now -= CYCLE
    cleared(world, b, remote)
    left = world.remote_refs(remote)
    assert REF not in left, left
    outcome, network = engine.attempt("after the clear")
    assert network[:2] == (["push", "fetch"] if first else ["fetch"]), network
    assert not isinstance(outcome, dict) and outcome.diagnostics[0].code == "E-ALLOC-ABSENT", outcome
    assert outcome.diagnostics[0].location == REF, outcome
    assert world.remote_refs(remote) == left, "a refused mint started a Ledger"


# -- AC-520: a lost race is refused only once the retry budget has passed and eight attempts have lost ----------------

CONTENDED = "a against b"
"""The title `a` mints while `b` mints before its pushes."""
EXPECTED = "a won push within the retry budget of {budget:g} s or within 8 attempts"
NEXT = "retry the command, or raise TESSR_MINT_RETRY_SECONDS for this user"


def contended(world, monkeypatch, tmp_path, cycle: float, rivals: int | None = None,
              budget: float = BUDGET) -> tuple[Path, Path, Engine, Rival]:
    """Clones `a` and `b` of one bare remote: `a`'s engine, each of its attempts taking `cycle` on its clock, at the
    retry budget `budget`; `b` minting before each of `a`'s pushes, `rivals` of them at most. Answers the remote, `a`,
    `a`'s engine and `b`'s."""
    remote, a, b = two_clones(world)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace", cycle=cycle)
    engine.asker.variables["TESSR_MINT_RETRY_SECONDS"] = str(budget)
    rival = Rival(b, rivals)
    engine.before_push = rival.mints
    return remote, a, engine, rival


def titles_granted(world, remote: Path) -> list[str]:
    """Every title the remote's `dec` Ledger ever granted, from the operation each of its commits records."""
    granted = []
    for commit in world.git(remote, "rev-list", REF).split():
        for line in (world.ledger_file(remote, commit, "op") or "").splitlines():
            if line.startswith("mint "):
                granted.append(line.split(" ", 2)[2])
    return granted


def refused(outcome, attempts: int, seconds: float, budget: float = BUDGET) -> None:
    """`outcome` is AC-520's refusal after `attempts` lost attempts over `seconds` at the retry budget `budget`, every
    field of it."""
    assert not isinstance(outcome, dict), f"granted, where {attempts} lost attempts refuse: {outcome}"
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code, error.location) == ("E-ALLOC-CONTENTION", 2, REF), outcome
    assert (error.message, error.expected, error.found, error.next) == (
        f"every attempt lost the race for the ledger for {seconds:.1f} s", EXPECTED.format(budget=budget),
        f"{attempts} lost attempts",
        NEXT), outcome


def test_ac520_eight_attempts_of_12_8_s_outlast_the_budget_and_the_eighth_wins(world, monkeypatch, tmp_path):
    _, a, engine, rival = contended(world, monkeypatch, tmp_path, cycle=12.8, rivals=7)
    began = engine.clock.now
    (outcome,), network, slept = engine.serve(MintRequest("dec", CONTENDED, provisional=False))
    took = engine.clock.now - began
    assert outcome == {"id": "DEC-8", "number": 8, "address": "DEC-8", "path": "docs/dec/DEC-8.md",
                       "provisional": False}, f"after {took:.1f} s and {rival.minted} mints of b: {outcome}"
    assert (a / "docs/dec/DEC-8.md").read_bytes() == entry_file(a, 8, CONTENDED)
    assert took == pytest.approx(102.4), f"the eighth attempt won {took:.1f} s after the mint began, not 102.4 s"
    assert network == ["fetch"] + ["push", "fetch"] * 8, f"seven lost attempts, then the won eighth: {network}"
    assert slept == [], f"a's engine slept between two attempts: {slept}"
    assert len(engine.told) == 7, f"each of the seven lost attempts is told, the won one is not: {engine.told}"


def test_ac520_eight_lost_attempts_of_12_8_s_refuse_and_no_ninth_push(world, monkeypatch, tmp_path):
    remote, a, engine, rival = contended(world, monkeypatch, tmp_path, cycle=12.8)
    (outcome,), network, slept = engine.serve(MintRequest("dec", CONTENDED, provisional=False))
    refused(outcome, 8, 102.4)
    assert network.count("push") == 8 and rival.minted == 8, f"no ninth push: {network}, {rival.minted} mints of b"
    assert not any(CONTENDED in path.read_text("utf-8") for path in (a / "docs/dec").iterdir()), \
        f"an Entry file holds a's title: {sorted(path.name for path in (a / 'docs/dec').iterdir())}"
    assert CONTENDED not in titles_granted(world, remote), titles_granted(world, remote)
    assert slept == [], f"a's engine slept between two attempts: {slept}"
    assert len(engine.told) == 7, f"the refused eighth attempt is not told: {engine.told}"


def test_ac520_attempts_of_0_4_s_are_refused_by_the_budget_not_at_the_eighth(world, monkeypatch, tmp_path):
    _, a, engine, rival = contended(world, monkeypatch, tmp_path, cycle=0.4)
    began = now = engine.clock.now
    attempts = 0
    while not (attempts >= 8 and now - began >= BUDGET):
        attempts, now = attempts + 1, now + 0.4
    (outcome,), network, slept = engine.serve(MintRequest("dec", CONTENDED, provisional=False))
    assert attempts > 8, attempts
    refused(outcome, attempts, now - began)
    assert network.count("push") == attempts, f"the first lost attempt ending 30 s on refuses: {network}"
    assert slept == [], f"a's engine slept between two attempts: {slept}"


@pytest.mark.parametrize("cycle", [0.4, 12.8])
def test_ac520_a_budget_of_0_refuses_at_the_eighth_lost_attempt(world, monkeypatch, tmp_path, cycle):
    _, a, engine, rival = contended(world, monkeypatch, tmp_path, cycle=cycle, budget=0.0)
    (outcome,), network, slept = engine.serve(MintRequest("dec", CONTENDED, provisional=False))
    refused(outcome, 8, 8 * cycle, budget=0.0)
    assert network.count("push") == 8, f"refused at the eighth lost attempt and at no other: {network}"
    assert slept == [], f"a's engine slept between two attempts: {slept}"


def test_ac520_a_retirement_whose_pushes_all_lose_is_refused_by_the_same_rule(world, monkeypatch, tmp_path):
    remote, a, engine, rival = contended(world, monkeypatch, tmp_path, cycle=12.8)
    engine.before_push = None
    engine.mint("to retire")
    engine.clock.now += BUDGET
    engine.before_push = rival.mints
    ran = len(engine.commands())
    with engine.asker.asking():
        engine.service.begin_operation()
        try:
            retired = engine.service.retire("DEC-1", "withdrawn", force=True, now=True)
        except TesseraError as refusal:
            retired = refusal
    refused(retired, 8, 102.4)
    pushes = engine.commands()[ran:].count("push")
    assert pushes == 8 and rival.minted == 8, f"no ninth push: {pushes} pushes, {rival.minted} mints of b"
    rows = world.ledger_file(remote, REF, "entries").splitlines()
    assert [row.split("\t")[:2] for row in rows if row.startswith("1\t")] == [["1", "active"]], rows
    assert engine.clock.sleeps == [], f"a's engine slept between two attempts: {engine.clock.sleeps}"
