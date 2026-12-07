"""AC-10 false-win guard, driven in-process so the test controls the moment each push happens."""

from __future__ import annotations

import threading

from support.world import joined
from tessr.engine.service import Service
from tessr.foundation.gitio import Completed
from tessr.registries.allocator import Allocator

REF = "refs/tessera/alloc/dec"


def converged_clone(world, remote, name):
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    world.tessr(clone, "system", "engine", "stop")
    return clone


class BarrierAllocator(Allocator):
    """Holds the first push until the other minter has built its commit on the same parent."""

    def __init__(self, *args, barrier: threading.Barrier, **kwargs):
        super().__init__(*args, **kwargs)
        self.barrier = barrier
        self.pushes = 0

    def push(self, commit, registry, expected):
        self.pushes += 1
        if self.pushes == 1:
            self.barrier.wait(timeout=30)
        return super().push(commit, registry, expected)


def test_ac10_simultaneous_pushes_one_winner(world):
    remote = world.seeded_remote()
    clones = [converged_clone(world, remote, name) for name in ("p", "q")]
    barrier = threading.Barrier(2)
    results: dict[str, object] = {}

    def mint(clone, label):
        service = Service(clone)
        state = service.desired()
        allocator = BarrierAllocator(service.git, service.runtime, state, barrier=barrier, sleep=lambda _: None)
        results[label], = allocator.mint(state.registries["dec"], [f"from {label}"])

    threads = [threading.Thread(target=mint, args=(clone, label)) for clone, label in zip(clones, ("p", "q"))]
    for thread in threads:
        thread.start()
    for thread in threads:
        joined(thread, "a clone's mint")
    outcomes = sorted((m.attempts, m.number) for m in results.values())
    assert outcomes == [(1, 1), (2, 2)], f"expected one first-attempt win (1) and one retry (2), got {results}"
    assert world.ledger_file(remote, REF, "counter") == "2\n"
    assert world.git(remote, "rev-list", "--count", REF) == "3"


class FalseWinAllocator(Allocator):
    """The first push 'exits 0' while another minter's commit is what the remote holds."""

    def __init__(self, *args, rival, **kwargs):
        super().__init__(*args, **kwargs)
        self.rival = rival
        self.injected = False

    def push(self, commit, registry, expected):
        if not self.injected:
            self.injected = True
            rival_service = Service(self.rival)
            state = rival_service.desired()
            Allocator(rival_service.git, rival_service.runtime, state).mint(state.registries["dec"], ["rival"])
            return Completed(0, b"", b"")
        return super().push(commit, registry, expected)


def test_ac10_exit_zero_with_foreign_head_is_a_loss(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "victim")
    rival = converged_clone(world, remote, "rival")
    service = Service(clone)
    state = service.desired()
    allocator = FalseWinAllocator(service.git, service.runtime, state, rival=rival, sleep=lambda _: None)
    minted, = allocator.mint(state.registries["dec"], ["victim"])
    assert allocator.injected
    assert (minted.attempts, minted.number) == (2, 2), f"a false win must be retried: {minted}"
    assert world.ledger_file(remote, REF, "op") == "mint 2 victim\n"


class SupersededAllocator(Allocator):
    """The first push lands, then another clone mints on top of it before this allocator reads the ref back."""

    def __init__(self, *args, rival, **kwargs):
        super().__init__(*args, **kwargs)
        self.rival = rival
        self.landed: list[str] = []

    def push(self, commit, registry, expected):
        result = super().push(commit, registry, expected)
        if not self.landed:
            assert result.returncode == 0, result.stderr
            self.landed.append(commit)
            rival_service = Service(self.rival)
            state = rival_service.desired()
            Allocator(rival_service.git, rival_service.runtime, state).mint(state.registries["dec"], ["rival"])
        return result


def test_ac494_a_push_that_landed_and_was_built_upon_before_its_read_back_is_won(world):
    """AC-494 at the allocator: the head read back is the rival's grant, a child of the commit this
    allocator pushed, so the push landed and its number is returned after one attempt; no number is granted that no
    mint returned."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "victim")
    rival = converged_clone(world, remote, "rival")
    service = Service(clone)
    state = service.desired()
    allocator = SupersededAllocator(service.git, service.runtime, state, rival=rival, sleep=lambda _: None)
    minted, = allocator.mint(state.registries["dec"], ["victim"])
    head = world.remote_refs(remote)[REF]
    log = world.git(remote, "log", "--format=%H %s", REF)
    assert world.git(remote, "rev-parse", f"{head}^") == allocator.landed[0], \
        f"the rival did not build on the push:\n{log}"
    assert (minted.number, minted.attempts, minted.commit) == (1, 1, allocator.landed[0]), \
        f"a push that landed must be won at once: {minted}\n{log}"
    rows = world.ledger_file(remote, REF, "entries").splitlines()
    assert [row.split("\t")[0] for row in rows] == ["1", "2"], f"a row no mint returned:\n{rows}\n{log}"
    assert world.ledger_file(remote, REF, "counter") == "2\n", log


class SilentNoopAllocator(Allocator):
    """The first push exits 0 and does nothing at all."""

    calls = 0

    def push(self, commit, registry, expected):
        self.calls += 1
        return Completed(0, b"", b"") if self.calls == 1 else super().push(commit, registry, expected)


def test_ac10_exit_zero_with_unchanged_head_is_a_loss(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    service = Service(clone)
    state = service.desired()
    allocator = SilentNoopAllocator(service.git, service.runtime, state, sleep=lambda _: None)
    minted, = allocator.mint(state.registries["dec"], ["once"])
    assert (minted.attempts, minted.number) == (2, 1), minted
    assert world.git(remote, "rev-list", "--count", REF) == "2"


class RefusingAllocator(Allocator):
    """Every push fails with a server message; the ref never moves."""

    message = b""

    def push(self, commit, registry, expected):
        return Completed(1, b"", self.message)


def test_refusal_named_by_server_text(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    service = Service(clone)
    state = service.desired()
    cases = {
        b"remote: error: GH013: Repository rule violations found for refs/tessera/alloc/dec.\n": "E-ALLOC-REMOTE-RULESET",
        b"remote: This repository was archived so it is read-only.\nfatal: unable to access: The requested URL returned error: 403\n": "E-ALLOC-REMOTE-ARCHIVED",
        b"fatal: something else\n": "E-ALLOC-REMOTE",
    }
    for message, code in cases.items():
        allocator = RefusingAllocator(service.git, service.runtime, state, sleep=lambda _: None)
        allocator.message = message
        try:
            allocator.mint(state.registries["dec"], ["refused"])
        except Exception as exc:
            diag = exc.diagnostics[0]
            assert diag.code == code, f"{message!r}: expected {code}, got {diag.code}"
            assert message.decode().splitlines()[0].strip() in diag.found
        else:
            raise AssertionError(f"{message!r}: the refusal was not raised")
    assert world.git(remote, "rev-list", "--count", REF) == "1"


class FakeClock:
    """Time that moves only when the allocator waits or a push takes `cycle` seconds."""

    def __init__(self, cycle: float):
        self.now = 1000.0
        self.cycle = cycle
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def rival_mint(rival):
    rival_service = Service(rival)
    rival_state = rival_service.desired()
    Allocator(rival_service.git, rival_service.runtime, rival_state).mint(rival_state.registries["dec"], ["rival"])


def test_contention_gives_up_when_the_retry_budget_is_spent(world):
    """At 1.5 s an attempt and a budget of 10 s, the seventh lost attempt spends the budget and the eighth refuses
    (AC-520): the refusal waits for both."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    rival = converged_clone(world, remote, "rival")
    service = Service(clone)
    state = service.desired()
    clock = FakeClock(cycle=1.5)

    class AlwaysBeaten(Allocator):
        def push(self, commit, registry, expected):
            clock.now += clock.cycle
            rival_mint(rival)
            return Completed(1, b"!\trefs/tessera/alloc/dec\t[rejected] (fetch first)\n", b"")

    allocator = AlwaysBeaten(service.git, service.runtime, state, retry_seconds=10.0, sleep=clock.sleep, clock=clock)
    try:
        allocator.mint(state.registries["dec"], ["x"])
    except Exception as exc:
        diag = exc.diagnostics[0]
        assert diag.code == "E-ALLOC-CONTENTION", diag
        assert diag.found == "8 lost attempts", diag
        assert diag.expected == "a won push within the retry budget of 10 s or within 8 attempts", diag
        assert diag.message == "every attempt lost the race for the ledger for 12.0 s", diag
        assert "TESSR_MINT_RETRY_SECONDS" in diag.next, diag
    else:
        raise AssertionError("expected E-ALLOC-CONTENTION")
    assert clock.sleeps == [], f"a loser retries at once, it waited {clock.sleeps}"
    assert world.ledger_file(remote, REF, "counter") == "8\n", "one rival mint per lost attempt"


def test_a_loss_retries_at_once_from_the_heads_read_back(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    rival = converged_clone(world, remote, "rival")
    service = Service(clone)
    state = service.desired()
    clock = FakeClock(cycle=0.25)

    class BeatenTwice(Allocator):
        losses = 0
        fetches = 0

        def fetch(self):
            self.fetches += 1
            return super().fetch()

        def push(self, commit, registry, expected):
            clock.now += clock.cycle
            if self.losses < 2:
                self.losses += 1
                rival_mint(rival)
            return super().push(commit, registry, expected)

    allocator = BeatenTwice(service.git, service.runtime, state, sleep=clock.sleep, clock=clock)
    minted, = allocator.mint(state.registries["dec"], ["x"])
    assert (minted.attempts, minted.number) == (3, 3), minted
    assert clock.sleeps == [], clock.sleeps
    assert allocator.fetches == 4, f"one fetch to start, then one read-back per cycle: {allocator.fetches}"


def test_the_clone_holding_the_head_yields_while_another_clone_mints(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    rival = converged_clone(world, remote, "rival")
    service = Service(clone)
    state = service.desired()
    clock = FakeClock(cycle=0.4)
    pace: dict = {}

    class Timed(Allocator):
        def push(self, commit, registry, expected):
            clock.now += clock.cycle
            return super().push(commit, registry, expected)

    def mint(title):
        allocator = Timed(service.git, service.runtime, state, pace=pace, sleep=clock.sleep, clock=clock)
        return allocator.mint(state.registries["dec"], [title])[0].number

    assert (mint("alone 1"), mint("alone 2")) == (1, 2)
    assert clock.sleeps == [], f"a clone minting alone never waits: {clock.sleeps}"
    rival_mint(rival)
    assert mint("after the rival") == 4
    assert clock.sleeps == [], "the head was the rival's: no wait before building on it"
    assert mint("back to back") == 5
    assert len(clock.sleeps) == 1 and 0 <= clock.sleeps[0] <= clock.cycle, clock.sleeps
    clock.now += 31.0
    assert mint("long after the rival") == 6
    assert len(clock.sleeps) == 1, f"no wait once the rival is quiet for the retry budget: {clock.sleeps}"


def test_one_cycle_grants_a_group_in_order(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    service = Service(clone)
    state = service.desired()
    titles = ["first", "second", "third"]
    granted = Allocator(service.git, service.runtime, state).mint(state.registries["dec"], titles)
    assert [(m.number, m.entry_id) for m in granted] == [(1, "DEC-1"), (2, "DEC-2"), (3, "DEC-3")], granted
    assert len({m.commit for m in granted}) == 1
    assert world.ledger_file(remote, REF, "op") == "mint 1 first\nmint 2 second\nmint 3 third\n"
    assert world.ledger_file(remote, REF, "counter") == "3\n"
    assert world.git(remote, "rev-list", "--count", REF) == "2", "the group must cost one ledger commit"
    message = world.git(remote, "log", "-1", "--format=%B", REF)
    assert message == "Mint DEC-1 to DEC-3", message
