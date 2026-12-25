"""No number that a read told is given to another document (ADR-2.2, "A read whose mark moved meanwhile judges the head that
it read again"): each command that tells one is held at each step on the High-water file, while two mints, whose fetch began
before the remote was rewound, take their numbers."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest

from support.environment import CALLER, ended, left_running, real_git, script, stopped
from support.view import ok
from support.world import FETCH_LEDGERS, WAIT_SECONDS
from test_engine_marks import LOCKED_SECONDS, Marks, Steps, pytestmark  # noqa: F401

READS = {"status": ("status", "dec")}
"""`brief` reads the marks once, before it reads the tree, and `find` tells the tree's Entries alone."""
TWICE = [("mint", "dec", "Of one shell"), ("mint", "dec", "Of another shell")]


def granted(said) -> set[str]:
    return set(re.findall(r"\bDEC-\d+\b", said.out.decode("utf-8", "replace"))) if said.code == 0 else set()


@pytest.mark.parametrize("command", READS)
def test_no_number_that_a_read_told_is_given_by_two_mints_beside_it(world, command):
    # refs: AC-draft-6aa761-1
    """`DEC-3` and `DEC-4` land in the view, then the remote goes back to `DEC-2`. The read waits at each step in turn, and
    the two mints go on from a fetch that began before."""
    steps, walked, overtaken, told_once, wrong = Steps(world), [], 0, 0, []
    made = Marks(world, steps)
    earlier, _, newer = (made.lands(brought=False) for _ in range(3))
    while True:
        world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
        made.clone = made.gate.behind(world, world.clone(made.remote, f"clone-{len(walked)}"))
        ok(made.read("system", "fetch"), "the first fetch")
        call = f"first-{made.gate.fetches('first') + 1}"
        made.gate.serves(call, made.copy(f"earlier-{len(walked)}"))
        made.gate.hold(call)
        mints = [made.runs(*TWICE[0])]
        try:
            made.gate.reaches("begin first", int(call.rpartition("-")[2]))
            mints.append(made.runs(*TWICE[1]))
            world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", newer)
            world.git(made.clone, "fetch", "-q", "--no-tags", str(made.remote), *FETCH_LEDGERS)
            steps.arm(len(walked) + 1)
            held = left_running(world, made.clone, made.reader, *READS[command])
            at = steps.reached(held)
            world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
            made.gate.let_go(call)
            if at is None:
                break
            walked.append(at)
            waited = ended(mints[0], LOCKED_SECONDS)
        finally:
            made.gate.let_go(call)
            steps.let_go()
        read, done = ended(held, 2 * WAIT_SECONDS), [waited or ended(mints[0]), ended(mints[1])]
        where = f"step {len(walked)}, {at}"
        assert read is not None and None not in done, where
        told = read.code == 0 and b"DEC-4" in read.out and not any(argv[2].encode() in read.out for argv in TWICE)
        given = set().union(*map(granted, done))
        overtaken, told_once = overtaken + bool(waited), told_once + told
        if told and given & {"DEC-3", "DEC-4"}:
            wrong.append(f"{where}: told and given again, {given}: {read}\n{done}")
        stopped(world, made.clone)
    assert wrong == [], "\n".join(wrong)
    assert walked and overtaken, f"the premise: a mint that ends while the read waits: {walked}"
    assert told_once, f"the premise: the read tells `DEC-4`, whose mints are then refused: {walked}"


# -- an act held at its push -------------------------------------------------------------------------------------------------

class AtPush:
    """A hold at the next push of the caller `first`, before git runs. It stands in for `Steps`, which counts each git."""

    shim = ""

    def __init__(self, world):
        self.here = world.root / "at-push"
        self.here.mkdir()
        here = self.here.as_posix()
        self.path: Path = script(self.here / "bin/git", f"""case "${CALLER}: $* " in
"first: "*" push "*) if mv "{here}/armed" "{here}/held" 2>/dev/null; then while [ -f "{here}/held" ]; do sleep 0.02; done; fi;;
esac
exec "{real_git(world)}" "$@"
""").parent

    def arm(self) -> None:
        (self.here / "armed").touch()

    def reached(self) -> None:
        until = time.monotonic() + WAIT_SECONDS
        while not (self.here / "held").exists():
            assert time.monotonic() < until, "the premise: the command pushes"
            time.sleep(0.01)

    def let_go(self) -> None:
        (self.here / "armed").unlink(missing_ok=True)
        (self.here / "held").unlink(missing_ok=True)


def view(world, made: Marks, head: str) -> None:
    """The remote's `dec` at `head`, which git itself brings into the clone."""
    world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", head)
    world.git(made.clone, "fetch", "-q", "--no-tags", str(made.remote), *FETCH_LEDGERS)


@pytest.mark.xfail(strict=True, reason="`Runtime.set_high_water` writes the mark of a reset over one that a read moved since its plan")
def test_a_reset_gives_no_number_that_a_read_told_while_it_pushed(world):
    # refs: AC-draft-6aa761-1
    """The reset raises the counter to 3. While it pushes, a read tells `DEC-4`, and the remote goes back to what the reset
    planned on, so its push lands. A mint then gives `DEC-4` to another document, or is refused."""
    hold = AtPush(world)
    made = Marks(world, hold)
    earlier, _, newer = (made.lands(brought=False) for _ in range(3))
    view(world, made, earlier)
    planned = made.read("ledger", "reset", "dec", "--floor", "3", "--plan", "--json")
    digest = json.loads(planned.out)["digest"]
    hold.arm()
    held = made.runs("ledger", "reset", "dec", "--floor", "3", "--confirm", "dec", "--digest", digest)
    try:
        hold.reached()
        view(world, made, newer)
        read = made.read("status", "dec")
        assert read.code == 0 and b"DEC-4" in read.out and made.marks()["dec"] == newer, f"the premise: it is told: {read}"
        world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
    finally:
        hold.let_go()
    done = ended(held)
    again = made.read("mint", "dec", "Of another document")
    assert "DEC-4" not in granted(again), f"a number that a read told is given again, after {done}: {again}"


@pytest.mark.xfail(strict=True, reason="a Ledger found regressed after the push refuses the whole act, and nothing says what landed")
@pytest.mark.parametrize("argv", [("mint", "rul", "Acted"), ("adopt", "docs/rul/old.md")], ids=["mint", "adopt"])
def test_an_act_that_landed_is_named_by_the_refusal_of_another_ledger(world, argv):
    # refs: AC-draft-6aa761-1
    """`dec` goes to another history while a number of `rul` is pushed. That number is on the remote, for good."""
    hold = AtPush(world)
    made = Marks(world, hold)
    earlier = made.heads()["dec"]
    first = made.lands(brought=False)
    world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
    third = world.clone(made.remote, "third")
    ok(world.tessr(third, "mint", "dec", "Of a third clone"), "mint in a third clone")
    other = made.heads()["dec"]
    (made.clone / "docs/rul").mkdir(parents=True, exist_ok=True)
    (made.clone / "docs/rul/old.md").write_text("# Old\n\nText.\n", "utf-8")
    world.git(third, "push", "-q", "-f", str(made.remote), f"{other}:refs/heads/other")
    world.git(made.other, "push", "-q", str(made.remote), f"{first}:refs/tessera/alloc/dec", "-f")
    world.git(made.clone, "fetch", "-q", "--no-tags", str(made.remote), *FETCH_LEDGERS)
    before = made.heads()["rul"]
    hold.arm()
    held = made.runs(*argv)
    try:
        hold.reached()
        view(world, made, other)
    finally:
        hold.let_go()
    done = ended(held)
    assert made.heads()["rul"] != before, f"the premise: the number landed: {done}"
    assert done is not None and b"RUL-2" in done.out + done.err, f"the number that landed is named: {done}"
