"""AC-535: a command that writes several ledgers in one step pushes them in one push, each with its own lease and no
`--atomic`, and reads them back once. AC-536: a write of several ledgers that lands in part is judged Ledger by
Ledger, grants every number once and loses none, and its next attempt grants only what did not land.

Clone `a`'s engine is a `Service` of the test's process, driven as the engine drives one: an operation begun, the
command served, then the marks its reads moved. Its clock and its sleep are the test's. Every git command it runs is
traced (`GIT_TRACE2_EVENT`), and its fetches and pushes are counted from the trace, the processes the engine started
alone. A change *in the window*, after `a`'s last fetch and before its push, is made by the test right before the push
is sent (`Engine.before`), as AC-472's and AC-520's in-process engines make it; one made between the push and its
read-back, right after the push (`Engine.after`). Clone `b` is another clone's engine in the test's process."""

from __future__ import annotations

import os
import random
import stat
from pathlib import Path

import pytest

from support.several import KEEP, PREFIXES, SEVERAL, alloc, gave, git_commands
from support.serving import as_a_command
from support.world import local_repo_with, write_lf
from tessr.engine.service import MintRequest, Service
from tessr.foundation.errors import TesseraError

LEASE = "--force-with-lease="
BUDGET = 30.0


class Clock:
    """The engine's monotonic clock and its sleep: time moves when the test moves it, by the engine's `cycle` on each
    push, and by every sleep, which is recorded."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class Engine:
    """One clone's engine in the test's process: its service, its clock, the trace of every git it runs, and each
    push's Ledger keys (`pushed`). `before` runs before each push, given its index from 0 and the keys it carries;
    `after` after it, given the same and what git answered."""

    def __init__(self, clone: Path, monkeypatch, trace: Path, cycle: float = 0.4):
        self.clone, self.trace, self.cycle = clone, trace, cycle
        self.clock = Clock()
        self.before = None
        self.after = None
        self.pushed: list[tuple[str, ...]] = []
        self.asker = as_a_command(clone, {**os.environ, "GIT_TRACE2_EVENT": str(trace)})
        with self.asker.asking():
            self.service = Service(clone, clock=self.clock, sleep=self.clock.sleep, rng=random.Random(536))
        built = self.service.allocator

        def allocator(state):
            made = built(state)
            push = made.push

            def timed(writes):
                keys = tuple(writes)
                if self.before is not None:
                    self.before(len(self.pushed), keys)
                self.clock.now += self.cycle
                self.pushed.append(keys)
                answered = push(writes)
                if self.after is not None:
                    self.after(len(self.pushed) - 1, keys, answered)
                return answered

            made.push = timed
            return made

        self.service.allocator = allocator

    def run(self, job):
        """`job` served as the engine serves a write: an operation begun, its answer or its refusal, then the marks
        its reads moved; with the fetches and pushes it ran, in order, and the push arguments it gave git."""
        ran, pushed = len(git_commands(self.trace, children=False)), len(self.pushed)
        with self.asker.asking():
            self.service.begin_operation()
            try:
                outcome = job(self.service)
            except TesseraError as refusal:
                outcome = refusal
            self.service.advance(self.service.seen())
        commands = git_commands(self.trace, children=False)[ran:]
        network = [argv[0] for argv in commands if argv and argv[0] in ("fetch", "push")]
        return outcome, network, [argv for argv in commands if argv and argv[0] == "push"], self.pushed[pushed:]

    def sync(self):
        return self.run(lambda service: service.sync())

    def validate(self):
        """The validation: its plan read, then applied by its digest, as `tessr draft stop --digest` applies it."""
        with self.asker.asking():
            planned = self.service.draft_stop(plan_only=True)
        digest = planned["sync"]["digest"]
        return self.run(lambda service: service.draft_stop(digest=digest))


class Rival:
    """Clone `b`'s engine in the test's process, on the real clock: `mints(key)` grants `b` the next number of `key`."""

    def __init__(self, b: Path):
        self.asker = as_a_command(b)
        with self.asker.asking():
            self.service = Service(b)
        self.count = 0

    def mints(self, *keys: str) -> list[str]:
        self.count += 1
        with self.asker.asking():
            self.service.begin_operation()
            outcomes = self.service.mint([MintRequest(key, f"b {self.count} in {key}", provisional=False) for key in keys])
            self.service.advance(self.service.seen())
        for outcome in outcomes:
            assert isinstance(outcome, dict), f"b's mint was refused: {outcome}"
        return [outcome["id"] for outcome in outcomes]


def stopped(world, clone: Path) -> Path:
    world.tessr(clone, "system", "engine", "stop")
    return clone


def ok(result):
    assert result.code == 0, result.out + result.err
    return result


def several(world, monkeypatch, tmp_path) -> tuple[Path, Path, Path]:
    """A bare remote declaring `adr`, `notes` and `tasks` (`support.several`); clones `a` and `b`, converged, their
    engines stopped. Each Registry gave a number."""
    remote = world.seeded_remote(SEVERAL, KEEP)
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "setup", "converge"))
    gave(world, remote, "adr", "notes", "tasks")
    for clone in (a, b):
        ok(world.tessr(clone, "setup", "converge"))
        stopped(world, clone)
    return remote, a, b


class Branch:
    """AC-536's branch in `a`: `DEC-draft-<a6>-1` in `adr`, `TK-draft-<a6>-2` and an `adopt` line naming the
    candidate `docs/tasks/candidate.md` in `tasks`, and with `notes` a draft in `notes` too; `docs/plan.md` cites every
    draft. `drafting`, the validation's branch: the line `drafting` in the Moves file. Committed on `work`."""

    def __init__(self, world, a: Path, drafting: bool = False, notes: bool = False):
        self.world, self.a = world, a
        world.git(a, "checkout", "-q", "-b", "work")
        if drafting:
            ok(world.tessr(a, "draft", "start"))
        self.adr = self.draft("adr", "Decision")
        self.tasks = self.draft("tasks", "Task")
        self.notes = self.draft("notes", "Note") if notes else None
        write_lf(a / "docs/tasks/candidate.md", "# Candidate\n")
        ok(world.tessr(a, "adopt", "--provisional", "docs/tasks/candidate.md"))
        cited = [draft["id"] for draft in (self.adr, self.tasks, self.notes) if draft is not None]
        write_lf(a / "docs/plan.md", "# Plan\n\n" + "".join(f"See {entry}.\n" for entry in cited))
        world.git(a, "add", "-A")
        world.git(a, "commit", "-q", "--no-verify", "-m", "the drafts")
        stopped(world, a)

    def draft(self, key: str, title: str) -> dict:
        return ok(self.world.tessr(self.a, "mint", key, title, "--provisional", "--json")).json()

    def status(self) -> str:
        return self.world.git(self.a, "status", "--porcelain", "--untracked-files=all")

    def tree(self) -> dict[str, bytes]:
        return {str(path.relative_to(self.a)): path.read_bytes() for path in sorted(self.a.rglob("*"))
                if path.is_file() and ".git" not in path.relative_to(self.a).parts}


def apply(engine: Engine, drafting: bool):
    return engine.validate() if drafting else engine.sync()


def ends(outcome, tail: str) -> None:
    assert isinstance(outcome, TesseraError), f"granted, where a refusal was due: {outcome}"
    message = outcome.diagnostics[0].message
    assert message.endswith(tail), f"the refusal's message does not end {tail!r}: {message}"


def mappings(outcome) -> dict[str, str]:
    """The grants a sync or a validation answered: final id by Provisional id, or by candidate path."""
    synced = outcome.get("sync", outcome)
    return {item["provisional"] or item["adopt"]: item["id"] for item in synced["mappings"]}


def ledger_ops(world, remote: Path, key: str) -> list[str]:
    """Each commit's op of `key`'s Ledger on the remote, the newest first."""
    return [world.ledger_file(remote, commit, "op") or "" for commit in world.git(remote, "rev-list", alloc(key)).split()]


def rows(world, remote: Path, key: str) -> list[str]:
    return [line.split("\t")[0] for line in (world.ledger_file(remote, alloc(key), "entries") or "").splitlines()]


def window(rival: Rival, *keys: str, pushes: int = 1):
    """A `before` that has `b` mint in each of `keys` before each of `a`'s first `pushes` pushes."""

    def before(index: int, carried: tuple[str, ...]) -> None:
        if index < pushes:
            rival.mints(*keys)

    return before


def step(network: list[str], drafting: bool, pushes: int = 1) -> bool:
    """Whether `network` is a sync's, or a validation's by its digest: its fetch (a validation reads the remote for
    its plan first), then `pushes` pushes, each followed by one fetch, its read-back, and nothing else."""
    return network == ["fetch"] * (2 if drafting else 1) + ["push", "fetch"] * pushes


def leases(argv: list[str]) -> dict[str, str]:
    return dict(arg[len(LEASE):].split(":", 1) for arg in argv if arg.startswith(LEASE))



@pytest.mark.parametrize("drafting", [False, True], ids=["sync", "validation"])
def test_ac535_a_sync_of_two_registries_runs_one_push_then_one_read_back(world, monkeypatch, tmp_path, drafting):
    remote, a, _ = several(world, monkeypatch, tmp_path)
    heads = world.remote_refs(remote)
    Branch(world, a, drafting=drafting)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, pushes, carried = apply(engine, drafting)
    assert not isinstance(outcome, TesseraError), outcome
    assert step(network, drafting), f"one push, then its read-back: {network}"
    assert carried == [("adr", "tasks")], carried
    argv = pushes[0]
    assert "--atomic" not in argv and not any(arg in ("--force", "-f") or arg.startswith("--force=") for arg in argv), argv
    assert leases(argv) == {alloc("adr"): heads[alloc("adr")], alloc("tasks"): heads[alloc("tasks")]}, argv
    for refspec in (arg for arg in argv[argv.index("push") + 1:] if ":" in arg and not arg.startswith("-")):
        commit, ref = refspec.split(":", 1)
        assert world.git(a, "rev-parse", f"{commit}^") == heads[ref], f"{refspec} is not a child of {heads[ref]}"
    assert list(mappings(outcome).values()) == ["DEC-1", "TK-1", "TK-2"], outcome


def flat(world, monkeypatch, tmp_path, keys: tuple[str, ...]) -> tuple[list[str], list[str]]:
    remote, a, _ = several(world, monkeypatch, tmp_path)
    world.git(a, "checkout", "-q", "-b", "work")
    ok(world.tessr(a, "draft", "start"))
    for key in keys:
        ok(world.tessr(a, "mint", key, f"In {key}", "--provisional"))
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--no-verify", "-m", "drafts")
    stopped(world, a)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, _, carried = engine.validate()
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [keys], carried
    return network, list(mappings(outcome).values())


@pytest.mark.parametrize("keys", [("adr",), ("adr", "tasks"), ("adr", "notes", "tasks")], ids=len)
def test_ac535_a_validation_runs_the_same_git_commands_for_one_two_and_three_registries(world, monkeypatch, tmp_path,
                                                                                        keys):
    network, granted = flat(world, monkeypatch, tmp_path, keys)
    assert network == ["fetch", "fetch", "push", "fetch"], f"the plan's read, the fetch, one push, its read-back: {network}"
    assert granted == [f"{PREFIXES[key]}-1" for key in keys], f"grants in key order: {granted}"


def test_ac535_an_adoption_across_registries_runs_one_push(world, monkeypatch, tmp_path):
    remote, a, _ = several(world, monkeypatch, tmp_path)
    for key in ("adr", "tasks"):
        write_lf(a / f"docs/{key}/found.md", "# Found\n")
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--no-verify", "-m", "two candidates")
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, _, carried = engine.run(
        lambda service: service.adopt(["docs/adr/found.md", "docs/tasks/found.md"], False))
    assert not isinstance(outcome, TesseraError), outcome
    assert network == ["fetch", "fetch", "push", "fetch"], f"convergence's fetch, the write's, one push, its read-back: {network}"
    assert carried == [("adr", "tasks")], carried


def test_ac535_two_queued_mints_across_registries_run_one_push(world, monkeypatch, tmp_path):
    """Where `a` meets AC-472's conditions in neither Registry, the two queued mints fetch, run one push carrying
    both, and read back; where it meets them in `adr` alone, the same; where in both, one push and no fetch before."""
    remote, a, _ = several(world, monkeypatch, tmp_path)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")

    def both(service):
        return service.mint([MintRequest("adr", "In adr", False), MintRequest("tasks", "In tasks", False)])

    for expected, ids in ((["fetch", "push", "fetch"], ["DEC-1", "TK-1"]), (["fetch", "push", "fetch"], ["DEC-2", "TK-2"])):
        engine.clock.now += 1.0
        outcome, network, _, carried = engine.run(both)
        assert [item["id"] for item in outcome] == ids and carried == [("adr", "tasks")], (outcome, carried)
        assert network == expected, network
    engine.clock.now += 1.0
    outcome, network, _, carried = engine.run(both)
    assert [item["id"] for item in outcome] == ["DEC-3", "TK-3"], outcome
    assert (network, carried) == (["push", "fetch"], [("adr", "tasks")]), f"pushed first in both: {network}"
    engine.clock.now += 1.0
    outcome, network, _, carried = engine.run(lambda service: service.mint([MintRequest("adr", "Alone", False)]))
    engine.clock.now += 1.0
    outcome, network, _, carried = engine.run(
        lambda service: service.mint([MintRequest("adr", "Again", False), MintRequest("notes", "First note", False)]))
    assert [item["id"] for item in outcome] == ["DEC-5", "NOTE-1"], outcome
    assert (network, carried) == (["fetch", "push", "fetch"], [("adr", "notes")]), \
        f"the conditions met in adr alone: fetch first: {network}"


def test_ac535_local_mode_runs_one_update_ref_per_ledger_and_no_push(world, monkeypatch, tmp_path):
    repo = local_repo_with(world, KEEP, registries=SEVERAL, name="local")
    ok(world.tessr(repo, "setup", "converge"))
    gave(world, repo, "adr", "tasks")
    for key in ("adr", "tasks"):
        ok(world.tessr(repo, "mint", key, f"In {key}", "--provisional"))
    before = {key: world.git(repo, "rev-parse", alloc(key)) for key in ("adr", "tasks")}
    stopped(world, repo)
    engine = Engine(repo, monkeypatch, tmp_path / "local.trace")
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert network == [] and carried == [], (network, carried)
    updates = [argv for argv in git_commands(tmp_path / "local.trace", children=False) if argv[:1] == ["update-ref"]]
    assert [(argv[1], argv[3]) for argv in updates] == [(alloc(key), before[key]) for key in ("adr", "tasks")], updates


def test_ac535_convergence_runs_one_push_per_ledger(world, monkeypatch, tmp_path):
    remote = world.seeded_remote(SEVERAL, KEEP)
    a = stopped(world, world.clone(remote, "a"))
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, _, carried = engine.run(lambda service: service.converge(plan_only=False,
                                                                               new_ledgers=["adr", "notes", "tasks"]))
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("adr",), ("notes",), ("tasks",)], carried


def test_ac535_the_acts_then_the_grants_each_one_push_carrying_both_ledgers(world, monkeypatch, tmp_path):
    """The Default branch holds the drafted retirement of an Entry of `adr` and one of `tasks`, landed and not
    recorded yet; a branch holds one draft in each. Its sync runs two pushes, the acts' then the grants', each
    carrying both ledgers and followed by its read-back."""
    remote, a, _ = several(world, monkeypatch, tmp_path)
    for key in ("adr", "tasks"):
        ok(world.tessr(a, "mint", key, f"To end in {key}"))
    ok(world.tessr(a, "retire", "DEC-1", "--reason", "withdrawn", "--force"))
    ok(world.tessr(a, "retire", "TK-1", "--reason", "withdrawn", "--force"))
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--no-verify", "-m", "two endings")
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "checkout", "-q", "-b", "work")
    for key in ("adr", "tasks"):
        ok(world.tessr(a, "mint", key, f"Drafted in {key}", "--provisional"))
    stopped(world, a)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert [item["registry"] for item in outcome["acts"]] == ["adr", "tasks"], outcome["acts"]
    assert carried == [("adr", "tasks"), ("adr", "tasks")], carried
    assert network == ["fetch", "push", "fetch", "push", "fetch"], network


BOTH = [False, True]


@pytest.mark.parametrize("drafting", BOTH, ids=["sync", "validation"])
def test_ac536_one_ledger_lost(world, monkeypatch, tmp_path, drafting):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a, drafting=drafting)
    adr_before = world.remote_refs(remote)[alloc("adr")]
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    rival = Rival(b)
    engine.before = window(rival, "tasks")
    outcome, network, pushes, carried = apply(engine, drafting)
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("adr", "tasks"), ("tasks",)], carried
    assert step(network, drafting, pushes=2), network
    assert mappings(outcome) == {branch.adr["id"]: "DEC-1", "docs/tasks/candidate.md": "TK-2",
                                 branch.tasks["id"]: "TK-3"}, outcome
    tb = world.git(remote, "rev-list", alloc("tasks")).split()
    assert world.ledger_file(remote, tb[1], "op") == "mint 1 b 1 in tasks\n", ledger_ops(world, remote, "tasks")
    assert leases(pushes[1]) == {alloc("tasks"): tb[1]}, f"the second push is a child of b's head: {pushes[1]}"
    assert world.git(remote, "rev-parse", f"{alloc('adr')}^") == adr_before, "adr holds one commit of a's more"
    assert (a / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee DEC-1.\nSee TK-3.\n"


@pytest.mark.parametrize("drafting", BOTH, ids=["sync", "validation"])
def test_ac536_both_lost(world, monkeypatch, tmp_path, drafting):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a, drafting=drafting)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.before = window(Rival(b), "adr", "tasks")
    outcome, network, _, carried = apply(engine, drafting)
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("adr", "tasks"), ("adr", "tasks")], carried
    assert mappings(outcome) == {branch.adr["id"]: "DEC-2", "docs/tasks/candidate.md": "TK-2",
                                 branch.tasks["id"]: "TK-3"}, outcome
    assert rows(world, remote, "adr") == ["1", "2"] and rows(world, remote, "tasks") == ["1", "2", "3"]


def test_ac536_landed_then_built_on(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    rival = Rival(b)
    engine.after = lambda index, keys, answered: rival.mints("adr") if index == 0 else None
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("adr", "tasks")], carried
    assert mappings(outcome)[branch.adr["id"]] == "DEC-1", outcome
    assert rows(world, remote, "adr") == ["1", "2"], "b built on a's commit, a's grant kept"


def refusing_hook(remote: Path, key: str) -> Path:
    """The remote's `update` hook, refusing `refs/tessera/alloc/<key>` alone with a stated reason."""
    hook = remote / "hooks/update"
    write_lf(hook, f'#!/bin/sh\nif [ "$1" = "{alloc(key)}" ]; then echo "the hook refuses {key}" >&2; exit 1; fi\n'
             "exit 0\n")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
    return hook


@pytest.mark.parametrize("drafting", BOTH, ids=["sync", "validation"])
def test_ac536_one_ref_refused_by_the_remote(world, monkeypatch, tmp_path, drafting):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a, drafting=drafting)
    moves_before = (a / ".tessera/moves").read_text("utf-8")
    hook = refusing_hook(remote, "tasks")
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, network, _, carried = apply(engine, drafting)
    assert carried == [("adr", "tasks"), ("tasks",)], f"tasks, refused, is pushed alone once more (AC-520): {carried}"
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code, error.location) == ("E-ALLOC-REMOTE", 2, alloc("tasks")), outcome
    assert "the hook refuses tasks" in error.found, error.found
    ends(outcome, "; already landed: adr (DEC-1); not landed: tasks")
    assert (a / "docs/adr/DEC-1.md").exists() and not (a / branch.adr["path"]).exists(), "adr's draft is renamed"
    assert (a / branch.tasks["path"]).exists() and (a / "docs/tasks/candidate.md").exists()
    assert (a / ".tessera/moves").read_text("utf-8") == moves_before, "tasks' lines are kept"
    hook.unlink()
    adr_head = world.remote_refs(remote)[alloc("adr")]
    outcome, network, _, carried = apply(engine, drafting)
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("tasks",)], f"the next attempt carries tasks alone: {carried}"
    assert world.remote_refs(remote)[alloc("adr")] == adr_head, "adr gets no commit"
    assert rows(world, remote, "adr") == ["1"] and rows(world, remote, "tasks") == ["1", "2"]


@pytest.mark.parametrize("rivals", [None, 7], ids=["every-push", "seven-pushes"])
def test_ac536_lost_every_time(world, monkeypatch, tmp_path, rivals):
    """`b` mints in `tasks` before each push of `a` (or before the first seven), `a`'s attempts taking 12.8 s on its
    clock: `a`'s first push lands `adr`; the second to the eighth carry `tasks` alone; `a` is refused after its eighth
    `E-ALLOC-CONTENTION`, naming `adr` landed (or, with seven, its eighth push lands `tasks`)."""
    remote, a, b = several(world, monkeypatch, tmp_path)
    Branch(world, a)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace", cycle=12.8)
    rival = Rival(b)
    engine.before = lambda index, keys: rival.mints("tasks") if rivals is None or index < rivals else None
    outcome, network, _, carried = engine.sync()
    assert carried == [("adr", "tasks"), *[("tasks",)] * 7], carried
    if rivals is None:
        error = outcome.diagnostics[0]
        assert (error.code, outcome.exit_code, error.location, error.found) == (
            "E-ALLOC-CONTENTION", 2, alloc("tasks"), "8 lost attempts"), outcome
        ends(outcome, "; already landed: adr (DEC-1); not landed: tasks")
        assert (a / "docs/adr/DEC-1.md").exists(), "adr landed and is written"
    else:
        assert not isinstance(outcome, TesseraError), outcome
        assert mappings(outcome)["docs/tasks/candidate.md"] == "TK-8", outcome
    assert engine.clock.sleeps == [], engine.clock.sleeps


def test_ac536_refused_while_built_again(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a)
    (a / "docs/tasks/TK-3.md").mkdir()
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.before = window(Rival(b), "tasks")
    outcome, network, _, carried = engine.sync()
    assert carried == [("adr", "tasks")], f"one push: {carried}"
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code, error.location) == ("E-SYNC-CONFLICT", 1, "docs/tasks/TK-3.md"), outcome
    ends(outcome, "; already landed: adr (DEC-1); not landed: tasks")
    assert (a / "docs/adr/DEC-1.md").exists() and rows(world, remote, "tasks") == ["1"]
    (a / "docs/tasks/TK-3.md").rmdir()
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("tasks",)], carried
    assert mappings(outcome)[branch.tasks["id"]] == "TK-3", outcome


def test_ac536_refused_while_built_again_names_every_ledger_not_landed(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    Branch(world, a, notes=True)
    (a / "docs/tasks/TK-3.md").mkdir()
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.before = window(Rival(b), "notes", "tasks")
    outcome, network, _, carried = engine.sync()
    assert carried == [("adr", "notes", "tasks")], f"no second push: {carried}"
    ends(outcome, "; already landed: adr (DEC-1); not landed: notes, tasks")
    (a / "docs/tasks/TK-3.md").rmdir()
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("notes", "tasks")], carried


def next_attempt(world, remote: Path, a: Path, engine: Engine, branch: Branch) -> None:
    """AC-536's next attempt after a refusal at the read-back: no push; each draft renamed to the number its Ledger's
    `map` records, the `adopt` line consumed, every Citation rewritten, exit 0; one row per grant."""
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [], f"the next attempt runs no push: {carried}"
    assert mappings(outcome) == {branch.adr["id"]: "DEC-1", branch.tasks["id"]: "TK-2"}, outcome
    written(world, remote, a)


def written(world, remote: Path, a: Path) -> None:
    """The files of `adr` and `tasks` as their grants have them, and one row per grant."""
    assert (a / "docs/adr/DEC-1.md").exists()
    assert (a / "docs/tasks/TK-2.md").exists() and (a / "docs/tasks/candidate.md").exists()
    assert world.ledger_file(remote, alloc("tasks"), "entries").splitlines()[0].split("\t")[:3] == \
        ["1", "active", "candidate.md"], "the candidate holds the number its Ledger's row binds"
    assert (a / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee DEC-1.\nSee TK-2.\n"
    assert not (a / ".tessera/moves").exists(), "the adopt line is consumed"
    assert rows(world, remote, "adr") == ["1"] and rows(world, remote, "tasks") == ["1", "2"]


def test_ac536_a_regression_at_the_read_back(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    Rival(b).mints("notes")
    branch = Branch(world, a)
    ok(world.tessr(a, "system", "fetch"))
    stopped(world, a)
    seen = world.remote_refs(remote)[alloc("notes")]
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.before = lambda index, keys: world.git(remote, "update-ref", alloc("notes"), f"{seen}~1") if index == 0 \
        else None
    outcome, network, _, carried = engine.sync()
    assert carried == [("adr", "tasks")], carried
    error = outcome.diagnostics[0]
    assert (error.code, outcome.exit_code, error.location) == ("E-ALLOC-REGRESSION", 1, alloc("notes")), outcome
    ends(outcome, "; already landed: adr (DEC-1); tasks (TK-1, TK-2)")
    written(world, remote, a)
    assert "draft\t" in world.ledger_file(remote, alloc("adr"), "map") and \
        world.ledger_file(remote, alloc("tasks"), "map").count("\t") >= 2
    world.git(remote, "update-ref", alloc("notes"), seen)
    tree = branch.tree()
    outcome, network, _, carried = engine.sync()
    assert not isinstance(outcome, TesseraError) and carried == [], f"the next attempt runs no push: {outcome}, {carried}"
    assert branch.tree() == tree, "what the regression wrote is whole: the next attempt changes no file"


def test_ac536_a_read_back_that_fails(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a)
    tree = branch.tree()
    away = remote.with_name("away.git")
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.after = lambda index, keys, answered: remote.rename(away) if index == 0 else None
    outcome, network, _, carried = engine.sync()
    away.rename(remote)
    assert carried == [("adr", "tasks")], carried
    assert (outcome.diagnostics[0].code, outcome.exit_code) == ("E-ALLOC-REMOTE", 2), outcome
    assert "landed" not in outcome.diagnostics[0].message, "a failed read-back names no Ledger it carried"
    assert branch.tree() == tree, "a failed read-back writes no file"
    engine.after = None
    next_attempt(world, remote, a, engine, branch)


class Stopped(BaseException):
    """The engine stopped between a push and its read-back."""


def test_ac536_an_engine_stopped_before_the_read_back(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    branch = Branch(world, a)
    tree = branch.tree()
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")

    def stop(index, keys, answered):
        raise Stopped()

    engine.after = stop
    with pytest.raises(Stopped):
        engine.sync()
    assert branch.tree() == tree, "the stopped engine wrote no file"
    engine = Engine(a, monkeypatch, tmp_path / "a2.trace")
    next_attempt(world, remote, a, engine, branch)


def test_ac536_an_adoption_across_registries_refused_in_tasks(world, monkeypatch, tmp_path):
    remote, a, _ = several(world, monkeypatch, tmp_path)
    for key in ("adr", "tasks"):
        write_lf(a / f"docs/{key}/found.md", "# Found\n")
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--no-verify", "-m", "two candidates")
    hook = refusing_hook(remote, "tasks")
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    outcome, _, _, carried = engine.run(
        lambda service: service.adopt(["docs/adr/found.md", "docs/tasks/found.md"], False))
    assert (outcome.diagnostics[0].code, outcome.exit_code) == ("E-ALLOC-REMOTE", 2), outcome
    ends(outcome, "; already landed: adr (DEC-1); not landed: tasks")
    hook.unlink()
    outcome, _, _, carried = engine.run(lambda service: service.adopt(["docs/tasks/found.md"], False))
    assert not isinstance(outcome, TesseraError), outcome
    assert carried == [("tasks",)], carried


def test_ac536_two_queued_mints_one_lost_in_the_window(world, monkeypatch, tmp_path):
    remote, a, b = several(world, monkeypatch, tmp_path)
    engine = Engine(a, monkeypatch, tmp_path / "a.trace")
    engine.before = window(Rival(b), "tasks")
    outcome, network, _, carried = engine.run(
        lambda service: service.mint([MintRequest("adr", "In adr", False), MintRequest("tasks", "In tasks", False)]))
    assert [item["id"] for item in outcome] == ["DEC-1", "TK-2"], outcome
    assert carried == [("adr", "tasks"), ("tasks",)], carried


def test_ac536_never_twice_under_load(world, tmp_path):
    """`a` syncs 50 times in a row, each after a draft mint in `adr` and in `tasks`, while `b` mints 100 times in each,
    alternating, each command its own process: every number returned is distinct, each Ledger holds one row for each
    and no other, and each `map` line names a number whose row is that draft's."""
    import threading

    remote = world.seeded_remote(SEVERAL, KEEP)
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    for clone in (a, b):
        ok(world.tessr(clone, "setup", "converge"))
    returned: dict[str, list[str]] = {"adr": [], "tasks": []}
    failures: list[str] = []

    def b_mints() -> None:
        for count in range(100):
            for key in ("adr", "tasks"):
                result = world.tessr(b, "mint", key, f"b {count}", "--json")
                if result.code != 0:
                    failures.append(result.out + result.err)
                    return
                returned[key].append(result.json()["id"])

    rival = threading.Thread(target=b_mints)
    rival.start()
    drafts: dict[str, str] = {}
    try:
        for count in range(50):
            for key in ("adr", "tasks"):
                drafts[ok(world.tessr(a, "mint", key, f"a {count}", "--provisional", "--json")).json()["id"]] = key
            synced = world.tessr(a, "sync", "--json")
            assert synced.code == 0, synced.out + synced.err
            for item in synced.json()["mappings"]:
                returned[drafts[item["provisional"]]].append(item["id"])
            world.git(a, "add", "-A")
            world.git(a, "commit", "-q", "--no-verify", "-m", f"sync {count}")
    finally:
        rival.join(timeout=1800)
    assert not failures, failures
    for key in ("adr", "tasks"):
        numbers = [entry.rsplit("-", 1)[1] for entry in returned[key]]
        assert len(numbers) == len(set(numbers)) == 150, f"{key}: {len(numbers)} returned, {len(set(numbers))} distinct"
        assert sorted(rows(world, remote, key), key=int) == sorted(numbers, key=int), f"{key}: a row no command returned"
        entries = {line.split("\t")[0]: line for line in world.ledger_file(remote, alloc(key), "entries").splitlines()}
        for line in world.ledger_file(remote, alloc(key), "map").splitlines():
            _, provisional, final = line.split("\t")
            assert provisional in drafts and final.rsplit("-", 1)[1] in entries, line
