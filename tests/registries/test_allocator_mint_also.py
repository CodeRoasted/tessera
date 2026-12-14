"""AC-13's batch mint (RUL-193.4): `tessr mint <registry> "<title>" --also "<title>"…` grants several numbers of one Registry,
in the order typed, whole or not at all, in one Ledger commit read back once; drafted under `policy.draft = "all"`;
interleaved with the single mints queued around it in one group commit, and racing another clone's mints;
refused on the global registry, whose `--alias` would not say which name it goes with."""

from __future__ import annotations

import re
import threading
from concurrent.futures import Future
from contextlib import ExitStack
from dataclasses import replace

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES, NOTES
from support.names import NAMES, names_fixture
from support.serving import run_engine, stop_engine
from support.world import EXAMPLE_REGISTRIES, clone_of, write_lf
from tessr.doors.client import Client
from tessr.engine.engine import Engine, Progress
from tessr.engine.service import MintRequest, Service
from tessr.foundation.errors import fail
from tessr.registries.allocator import Allocator

REF = "refs/tessera/alloc/dec"
DRAFT_ALL = EXAMPLE_REGISTRIES + '\n[policy]\ndraft = "all"\n'
TITLED = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{n:03}-{title}.md"\n')
"""`dec` naming its files by number and title, so two titles at one number take two paths."""
CAPPED = EXAMPLE_REGISTRIES.replace('title = "Architecture decision records"\n',
                                    'title = "Architecture decision records"\nlifetime = "temporary"\n', 1) + (
    "\n[registries.dec.shape]\nmax_entries = 2\n")
"""`dec` temporary, holding at most two entries: a durable registry declares no cap."""


def converged_clone(world, remote, name):
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out
    return clone


def ledger_commits(world, remote):
    """Mint commits on the remote's `dec` Ledger: one per won push, its initial commit not counted."""
    return int(world.git(remote, "rev-list", "--count", REF)) - 1


def tree_state(world, repo):
    """What a refused mint must leave as it was: every path git status names, untracked files included."""
    return world.git(repo, "status", "--porcelain", "--untracked-files=all")


def test_ac13_also_grants_the_titles_in_the_order_typed_in_one_ledger_commit(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    before = ledger_commits(world, remote)
    result = world.tessr(clone, "mint", "dec", "Gamma", "--also", "Alpha", "--also", "Beta", "--json")
    assert result.code == 0, result.out
    entry = result.json()
    got = [(item["id"], item["path"]) for item in (entry, *entry["also"])]
    assert got == [("DEC-1", "docs/dec/DEC-1.md"), ("DEC-2", "docs/dec/DEC-2.md"), ("DEC-3", "docs/dec/DEC-3.md")], (
        f"the titles must take the numbers in the order typed, Gamma, Alpha, Beta: {entry}")
    for number, title in ((1, "Gamma"), (2, "Alpha"), (3, "Beta")):
        written = (clone / f"docs/dec/DEC-{number}.md").read_text("utf-8")
        assert written == f"# DEC-{number} — {title}\n", f"DEC-{number}.md holds {written!r}"
    assert ledger_commits(world, remote) == before + 1, (
        f"a batch is one Ledger commit: {ledger_commits(world, remote) - before} written")
    assert world.ledger_file(remote, REF, "op") == "mint 1 Gamma\nmint 2 Alpha\nmint 3 Beta\n"
    assert world.ledger_file(remote, REF, "counter") == "3\n"


def test_ac13_also_prints_one_line_per_entry_in_order(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    result = world.tessr(clone, "mint", "dec", "One", "--also", "Two")
    assert (result.code, result.out) == (0, "DEC-1\tdocs/dec/DEC-1.md\nDEC-2\tdocs/dec/DEC-2.md\n"), result.err


def test_ac13_also_pushes_once_and_reads_back_once(world):
    """In process, so the test counts the pushes and the read-backs of the batch's one cycle (RUL-193.6)."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    pushes: list[str] = []
    reads: list[str] = []

    class Counting(Allocator):
        def push(self, writes):
            pushes.append(tuple(writes))
            return super().push(writes)

        def read_back(self):
            reads.append("read-back")
            return super().read_back()

    world.tessr(clone, "system", "engine", "stop")
    service = Service(clone)
    service.allocator = lambda state: Counting(service.git, service.runtime, state)
    [outcome] = service.mint([MintRequest("dec", "First", False, also=("Second", "Third", "Fourth"))])
    assert [item["id"] for item in (outcome, *outcome["also"])] == ["DEC-1", "DEC-2", "DEC-3", "DEC-4"], outcome
    assert pushes == [("dec",)], f"a batch of four titles must cost one push: {pushes}"
    assert reads == ["read-back"], f"the one push must be read back once: {reads}"


@pytest.mark.parametrize("refused", ["", " padded", "two\nlines"])
def test_ac13_also_refuses_every_title_when_one_title_is_refused_before_any_grant(world, refused):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    ledger = world.remote_refs(remote)
    tree = tree_state(world, clone)
    result = world.tessr(clone, "mint", "dec", "Kept", "--also", refused, "--also", "Also kept", "--json")
    assert (result.code, result.error()["code"]) == (1, "E-MINT-TITLE"), result.out
    assert world.remote_refs(remote) == ledger, "a refused batch moved a Ledger"
    assert tree_state(world, clone) == tree, f"a refused batch wrote: {tree_state(world, clone)}"


def test_ac13_also_refuses_every_title_when_one_path_is_taken_at_its_number(world):
    """The second title's number finds a file at its path (`E-MINT-EXISTS`, AC-13): the batch is judged at the
    grant, after the fetch, and its first title, which nothing refuses, takes no number either."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    (clone / "docs/dec").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/dec/DEC-2.md", "# a file of someone's\n")
    ledger = world.remote_refs(remote)
    tree = tree_state(world, clone)
    result = world.tessr(clone, "mint", "dec", "Free", "--also", "Taken", "--json")
    assert (result.code, result.error()["code"]) == (1, "E-MINT-EXISTS"), result.out
    assert result.error()["location"] == "docs/dec/DEC-2.md", result.out
    assert world.remote_refs(remote) == ledger, "a refused batch moved a Ledger"
    assert tree_state(world, clone) == tree, f"a refused batch wrote: {tree_state(world, clone)}"
    single = world.tessr(clone, "mint", "dec", "Free", "--json")
    assert (single.code, single.json()["id"]) == (0, "DEC-1"), f"DEC-1 must still be free: {single.out}"


def test_ac13_also_counts_its_own_titles_against_max_entries(world):
    """`dec` holds at most two entries (`CAPPED`): a batch of three is refused whole (`E-MINT-COUNT`), as is its plan, and a
    batch of two is granted."""
    remote = world.seeded_remote(CAPPED)
    clone = converged_clone(world, remote, "clone")
    ledger = world.remote_refs(remote)
    for plan in ((), ("--plan",)):
        result = world.tessr(clone, "mint", "dec", "One", "--also", "Two", "--also", "Three", *plan, "--json")
        assert (result.code, result.error()["code"]) == (1, "E-MINT-COUNT"), result.out
    assert world.remote_refs(remote) == ledger, "a refused batch moved a Ledger"
    granted = world.tessr(clone, "mint", "dec", "One", "--also", "Two", "--json")
    assert granted.code == 0 and [granted.json()["id"], granted.json()["also"][0]["id"]] == ["DEC-1", "DEC-2"], \
        granted.out


def test_ac13_also_writes_a_file_registrys_rows_in_order_and_a_repeated_key_refuses_the_batch(world):
    """`notes` keys its table rows by their text: a batch repeating a key is refused whole, before any grant, and the
    keys it held are free again for the next mint; a batch of two keys writes two rows in the order typed."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    refused = world.tessr(clone, "mint", "notes", "Quokka", "--also", "Quokka", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MINT-EXISTS"), refused.out
    assert (clone / "docs/notes.md").read_text("utf-8") == NOTES, "a refused batch wrote a row"
    granted = world.tessr(clone, "mint", "notes", "Quokka", "--also", "Numbat", "--json")
    assert granted.code == 0, granted.out
    assert [granted.json()["id"], granted.json()["also"][0]["id"]] == ["NOTE-1", "NOTE-2"], granted.out
    assert (clone / "docs/notes.md").read_text("utf-8").endswith("| Quokka |  |\n| Numbat |  |\n"), \
        (clone / "docs/notes.md").read_text("utf-8")


def test_ac13_also_plans_every_title_at_the_numbers_it_would_take_and_writes_nothing(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    ledger = world.remote_refs(remote)
    tree = tree_state(world, clone)
    result = world.tessr(clone, "mint", "dec", "One", "--also", "Two", "--plan")
    assert result.code == 0, result.out
    assert result.out.splitlines()[:4] == ["would mint DEC-1\tdocs/dec/DEC-1.md", "# DEC-1 — One",
                                              "would mint DEC-2\tdocs/dec/DEC-2.md", "# DEC-2 — Two"], result.out
    assert world.remote_refs(remote) == ledger and tree_state(world, clone) == tree, "a plan wrote"
    refused = world.tessr(clone, "mint", "dec", "One", "--also", "", "--plan", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MINT-TITLE"), refused.out
    (clone / "docs/dec").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/dec/DEC-2.md", "# a file of someone's\n")
    taken = world.tessr(clone, "mint", "dec", "One", "--also", "Two", "--plan", "--json")
    assert (taken.code, taken.error()["code"], taken.error()["location"]) == (1, "E-MINT-EXISTS", "docs/dec/DEC-2.md"), \
        taken.out


def test_ac13_also_drafts_every_title_under_policy_draft_all_in_order(world):
    remote = world.seeded_remote(DRAFT_ALL)
    clone = world.clone(remote, "clone")
    world.git(clone, "switch", "-q", "-c", "work")
    refs = world.remote_refs(remote, "refs/")
    result = world.tessr(clone, "mint", "dec", "First", "--also", "Second", "--json")
    assert result.code == 0, result.out
    entry = result.json()
    ids = [item["id"] for item in (entry, *entry["also"])]
    assert all(item["provisional"] for item in (entry, *entry["also"])), entry
    sequence = [int(re.fullmatch(r"DEC-draft-[0-9a-f]{6}-(\d+)", found).group(1)) for found in ids]
    assert sequence == [sequence[0], sequence[0] + 1], f"the drafts must follow the order typed: {ids}"
    for found, title in zip(ids, ("First", "Second")):
        assert f"— {title}" in (clone / f"docs/dec/{found}.md").read_text("utf-8"), found
    assert world.remote_refs(remote, "refs/") == refs, "a drafted batch wrote a ref of the remote"
    tree = tree_state(world, clone)
    refused = world.tessr(clone, "mint", "dec", "Third", "--also", "", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MINT-TITLE"), refused.out
    assert tree_state(world, clone) == tree, f"a refused drafted batch wrote: {tree_state(world, clone)}"


def test_ac13_also_refused_on_the_global_registry(world):
    repo = names_fixture(world)
    tree = tree_state(world, repo)
    names = (repo / NAMES).read_bytes()
    for plan in ((), ("--plan",)):
        result = world.tessr(repo, "mint", "global", "Cache", "--also", "Shard", "--alias", "C", *plan, "--json")
        assert (result.code, result.error()["code"], result.error()["location"]) == (1, "E-CLI-USAGE", "--also"), \
            result.out
        assert result.error()["next"] == ('declare each name by a mint of its own: tessr mint global "Cache" --alias C'
                                          + "".join(f" {option}" for option in plan)), result.error()["next"]
    assert tree_state(world, repo) == tree and (repo / NAMES).read_bytes() == names, "a refused --also wrote"


def test_ac13_also_kept_in_the_whole_command_a_misnamed_registry_suggests(world):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    result = world.tessr(clone, "mint", "DEC", "One", "--also", "Two words", "--json")
    assert (result.code, result.error()["code"]) == (1, "E-MINT-REGISTRY"), result.out
    assert result.error()["next"].endswith('tessr mint dec "One" --also "Two words"'), result.error()["next"]


# -- a batch among the mints queued around it, and racing another clone ---------------------------------------


@pytest.fixture
def held_engine(world):
    """An engine whose worker waits behind a gate, so the test fills the queue before it runs; each stopped at teardown,
    even when another's stop fails."""
    running = []

    def make(clone):
        world.tessr(clone, "system", "engine", "stop")
        service = Service(clone)
        pushes: list[str] = []

        class Counting(Allocator):
            def push(self, writes):
                pushes.append(tuple(writes))
                return super().push(writes)

        service.allocator = lambda state: Counting(service.git, service.runtime, state)
        engine = Engine(service, "6b" * 32, clone_of(clone), idle_seconds=60.0)
        gate = threading.Event()
        engine.queue.put((lambda: gate.wait(timeout=30), Future(), Progress("gate")))
        running.append((engine, gate, run_engine(engine)))
        return engine, gate, pushes

    yield make
    for _, gate, _ in running:
        gate.set()
    with ExitStack() as stopping:
        for engine, _, serving in reversed(running):
            stopping.callback(stop_engine, engine, serving)


def enqueue(engine, item):
    future: Future = Future()
    engine.queue.put((item, future, Progress("enqueued")))
    return future


def outcome_of(future):
    try:
        answer = future.result(timeout=60)
    except Exception as exc:
        return exc.diagnostics[0].code
    return [answer["id"], *(item["id"] for item in answer.get("also", ()))]


def test_ac13_a_batch_queued_among_single_mints_keeps_its_numbers_together_in_one_push(world, held_engine):
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    engine, gate, pushes = held_engine(clone)
    futures = [
        enqueue(engine, MintRequest("dec", "s1", False)),
        enqueue(engine, MintRequest("dec", "b1", False, also=("b2", "b3"))),
        enqueue(engine, MintRequest("dec", "s2", False)),
        enqueue(engine, MintRequest("dec", "r1", False, also=("r2", " r3"))),
        enqueue(engine, MintRequest("dec", "s3", False)),
    ]
    gate.set()
    outcomes = [outcome_of(future) for future in futures]
    assert outcomes == [["DEC-1"], ["DEC-2", "DEC-3", "DEC-4"], ["DEC-5"], "E-MINT-TITLE", ["DEC-6"]], outcomes
    assert pushes == [("dec",)], f"the group, its batches included, must cost one push: {pushes}"
    assert world.ledger_file(remote, REF, "op") == "".join(
        f"mint {number} {title}\n" for number, title in enumerate(("s1", "b1", "b2", "b3", "s2", "s3"), start=1))


def test_ac13_a_batch_refused_at_the_grant_frees_the_numbers_the_mints_after_it_take(world, held_engine):
    """A file at the path the batch's second title expects refuses the batch at the grant; the single mint queued
    behind it then expects the batch's first number, and is judged again on it: the file at DEC-2 is not its."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    (clone / "docs/dec").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/dec/DEC-2.md", "# a file of someone's\n")
    engine, gate, pushes = held_engine(clone)
    futures = [enqueue(engine, MintRequest("dec", "b1", False, also=("b2",))),
               enqueue(engine, MintRequest("dec", "after", False))]
    gate.set()
    outcomes = [outcome_of(future) for future in futures]
    assert outcomes == ["E-MINT-EXISTS", ["DEC-1"]], outcomes
    assert world.ledger_file(remote, REF, "op") == "mint 1 after\n"


def test_ac13_a_batch_refused_at_the_grant_is_refused_by_its_first_refusal(world):
    """`dec` names its files by number and title: files at both paths a batch of two expects, `001-one.md` and
    `001-two.md` (a refused title takes no number, so the second expects the first's), refuse the batch by the first."""
    remote = world.seeded_remote(TITLED)
    clone = converged_clone(world, remote, "clone")
    (clone / "docs/dec").mkdir(parents=True, exist_ok=True)
    for name in ("001-one.md", "001-two.md"):
        write_lf(clone / "docs/dec" / name, "# a file of someone's\n")
    result = world.tessr(clone, "mint", "dec", "One", "--also", "Two", "--json")
    assert (result.code, result.error()["code"], result.error()["location"]) == (
        1, "E-MINT-EXISTS", "docs/dec/001-one.md"), result.out


def test_ac13_the_units_after_a_refused_batch_are_judged_again_on_the_numbers_they_then_expect(world, held_engine):
    """A file at DEC-2 refuses the batch at the grant. Judged before that refusal, both mints queued behind it expect
    DEC-2; judged again, the first expects DEC-1 and is granted it, and the second expects DEC-2 and is refused before
    any grant, never granted DEC-2 to find the file there."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    (clone / "docs/dec").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/dec/DEC-2.md", "# a file of someone's\n")
    engine, gate, pushes = held_engine(clone)
    futures = [enqueue(engine, MintRequest("dec", "b1", False, also=("b2",))),
               enqueue(engine, MintRequest("dec", "x", False)),
               enqueue(engine, MintRequest("dec", "y", False))]
    gate.set()
    outcomes = [outcome_of(future) for future in futures]
    assert outcomes == ["E-MINT-EXISTS", ["DEC-1"], "E-MINT-EXISTS"], outcomes
    assert world.ledger_file(remote, REF, "op") == "mint 1 x\n", "y must be refused before any grant"


def test_ac13_a_title_the_allocator_refuses_refuses_its_whole_batch(world):
    """The allocator refuses a title against the number the grant would give it (`Wanting.refuse`, judged on the head
    the commit is built on): the batch holding it is refused whole, and the mint after it is granted alone, in the
    same commit, judged again on the same head."""
    remote = world.seeded_remote()
    clone = converged_clone(world, remote, "clone")
    judged: list[tuple[int, str]] = []

    class Refusing(Allocator):
        def mint(self, wanted, *args, **kwargs):
            want = wanted["dec"]

            def refuse(number, title):
                judged.append((number, title))
                if title == "b2":
                    return fail("E-MINT-TITLE", "title", "planted", "a title", "planted", "none")
                return want.refuse(number, title) if want.refuse is not None else None

            return super().mint({"dec": replace(want, refuse=refuse)}, *args, **kwargs)

    world.tessr(clone, "system", "engine", "stop")
    service = Service(clone)
    service.allocator = lambda state: Refusing(service.git, service.runtime, state)
    outcomes = service.mint([MintRequest("dec", "b1", False, also=("b2",)), MintRequest("dec", "after", False)])
    assert judged == [(1, "b1"), (2, "b2"), (1, "after")], judged
    assert outcomes[0].diagnostics[0].code == "E-MINT-TITLE" and outcomes[1]["id"] == "DEC-1", outcomes
    assert world.git(remote, "rev-list", "--count", "refs/tessera/alloc/dec") == "2", "the grant must cost one commit"


def test_ac13_a_refused_batch_leaves_its_row_keys_to_the_mints_queued_after_it(world, held_engine):
    """In one group, a batch into `notes` repeats its key and is refused; the single mint of that key queued behind
    it is granted, the batch's keys taken back from what the group plans."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    engine, gate, pushes = held_engine(clone)
    futures = [enqueue(engine, MintRequest("notes", "Quokka", False, also=("Numbat", "Numbat"))),
               enqueue(engine, MintRequest("notes", "Quokka", False))]
    gate.set()
    outcomes = [outcome_of(future) for future in futures]
    assert outcomes == ["E-MINT-EXISTS", ["NOTE-1"]], outcomes


def test_ac13_batches_racing_another_clones_mints_take_consecutive_numbers_never_granted_twice(world):
    """Two clones of one remote: one mints batches of three while the other mints single titles, at once, through
    their engines. Every number is granted once, and each batch's numbers are consecutive and in its order."""
    batches, singles = 8, 16
    remote = world.seeded_remote()
    first = converged_clone(world, remote, "batches")
    second = converged_clone(world, remote, "singles")
    got: dict[str, list] = {"batches": [], "singles": [], "errors": []}

    def mint_batches():
        client = Client(first)
        for index in range(batches):
            status, payload = client.request("POST", "/v1/mint", {
                "registry": "dec", "title": f"b{index} 1", "also": [f"b{index} 2", f"b{index} 3"],
                "provisional": False, "plan": False})
            if status != 200:
                got["errors"].append(payload)
                return
            got["batches"].append([payload["number"], *(item["number"] for item in payload["also"])])

    def mint_singles():
        client = Client(second)
        for index in range(singles):
            status, payload = client.request("POST", "/v1/mint", {"registry": "dec", "title": f"s{index}",
                                                                  "provisional": False, "plan": False})
            if status != 200:
                got["errors"].append(payload)
                return
            got["singles"].append(payload["number"])

    threads = [threading.Thread(target=mint_batches), threading.Thread(target=mint_singles)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=300)
    assert not any(thread.is_alive() for thread in threads), "a minting client did not end within 300 s"
    assert got["errors"] == [], got["errors"]
    numbers = [number for batch in got["batches"] for number in batch] + got["singles"]
    assert sorted(numbers) == list(range(1, batches * 3 + singles + 1)), f"numbers granted twice or skipped: {got}"
    for batch in got["batches"]:
        assert batch == [batch[0], batch[0] + 1, batch[0] + 2], f"a batch's numbers must be consecutive: {got}"
