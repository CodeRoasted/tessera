"""The High-water marks beside the fetches of the serial queue (ADR-2.2, "A head a command read is a head the clone saw"): a
read moves them before it answers and waits for no fetch, and a fetch that brings an answer older than a mark asks again.

Every order of events here is made by a hold, never by a sleep: an `ssh` that waits before the remote is asked
(`support.environment.Gate`), a `git` that waits before it runs, and an engine that waits as it opens or renames the
High-water file or its lock (`Steps`). Where a hold can fall at many places, the test walks them all."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import time
from pathlib import Path

import pytest

from support.appending import APPEND
from support.environment import (CALLER, REGISTRIES, Gate, Said, ended, engine_pid, left_running, patient, real_git,
                                 run, script, stopped)
from support.view import ok
from support.world import FETCH_LEDGERS, WAIT_SECONDS, path_first, write_lf

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the gate is a POSIX shell script")
FETCH, MINT, SYNC, CHECK = ("system", "fetch"), ("mint", "dec", "Of this clone"), ("sync",), ("check",)
FETCHING = pytest.mark.parametrize("holder", [FETCH, MINT, SYNC, CHECK], ids=["fetch", "mint", "sync", "check"])
"""The commands that fetch the Ledgers, `check` where a document cites a number above them (`Marks.unknown`)."""
READ_SECONDS = 5.0
"""The criterion's own bound of a read beside a held fetch."""
LOCKED_SECONDS = 3.0
"""How long the walk waits for a command that a held one may rightly stop: the holder of the lock is what is held."""
RULINGS = """
[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rul"
"""
HELD_MARKS = APPEND + """
import os as _os, sys as _sys, threading as _threading, time as _time
if "tessr.engine.engine" in _sys.orig_argv:
    _one, _own = _threading.Lock(), _threading.local()

    def _at_the_marks(event, args):
        if event not in ("open", "os.rename") or getattr(_own, "busy", False):
            return
        name = args[0] if event == "open" else args[1]
        if not isinstance(name, (str, bytes, _os.PathLike)) or "high-water" not in _os.path.basename(_os.fsdecode(name)):
            return
        if event == "os.rename" and _os.path.basename(_os.fsdecode(name)) == "high-water.json":
            _own.busy = True
            try:
                with _one, open(args[0], encoding="utf-8") as _new:
                    _append({root!r} + "/versions", _new.read().replace("\\n", " ") + "\\n")
            finally:
                _own.busy = False
        with _one:
            try:
                with open({root!r} + "/left") as _file:
                    _left = int(_file.read()) - 1
            except FileNotFoundError:
                return
            if _left:
                with open({root!r} + "/left", "w") as _file:
                    _file.write(str(_left))
                return
            _os.unlink({root!r} + "/left")
        with open({root!r} + "/held.new", "w") as _file:
            _file.write(event + " " + _os.path.basename(_os.fsdecode(name)))
        _os.replace({root!r} + "/held.new", {root!r} + "/held")
        while _os.path.exists({root!r} + "/held"):
            _time.sleep(0.01)

    _sys.addaudithook(_at_the_marks)
"""
"""An engine whose thread waits as it opens or renames a file of the marks, the nth time from when `Steps` is armed. It
notes each text that takes the place of the High-water file."""


class Steps:
    """A hold at the nth step that one command takes: a file of the marks that its engine opens or renames, or a git that
    the caller `git` starts, one that `asked` is in where given. Armed for one step, it holds one, and every other command
    goes on."""

    def __init__(self, world, git: str = "", asked: str = ""):
        self.root = world.root / "steps"
        self.root.mkdir()
        here = self.root.as_posix()
        self.shim = "" if git else HELD_MARKS.format(root=here)
        self.path = script(self.root / "bin/git", f"""if [ "${CALLER}" = "{git}" ] && [ -f "{here}/left" ] && case "$*" in *"{asked}"*) :;; *) false;; esac; then
    left=$(($(cat "{here}/left") - 1))
    if [ $left -gt 0 ]; then echo $left > "{here}/left"
    else rm "{here}/left"; echo "git $*" > "{here}/held.new"; mv "{here}/held.new" "{here}/held"
        while [ -f "{here}/held" ]; do sleep 0.02; done
    fi
fi
exec "{real_git(world)}" "$@"
""").parent if git else None

    def arm(self, step: int = 1) -> None:
        write_lf(self.root / "left", str(step))

    def reached(self, proc) -> str | None:
        """What the command waits at; None where it ended before its nth step."""
        until = time.monotonic() + WAIT_SECONDS
        while not (self.root / "held").exists():
            assert time.monotonic() < until, "the command neither ended nor reached its step"
            if proc.poll() is not None and not (self.root / "held").exists():
                (self.root / "left").unlink(missing_ok=True)
                return None
            time.sleep(0.01)
        return (self.root / "held").read_text("utf-8")

    def moved_back(self) -> list[str]:
        """Each mark that a text of the file, once in place, held behind the text before it, or no longer held."""
        texts = [json.loads(line) for line in (self.root / "versions").read_text("utf-8").splitlines()]
        return [f"{key}: {mark['counter']}, then {after.get(key)}" for before, after in zip(texts, texts[1:])
                for key, mark in before.items() if after.get(key, {"counter": -1})["counter"] < mark["counter"]]

    def let_go(self) -> None:
        (self.root / "held").unlink(missing_ok=True)

    def end(self) -> None:
        (self.root / "left").unlink(missing_ok=True)
        self.let_go()


class Marks:
    """A clone whose remote is behind the gate, its engine started and its marks at the remote's heads, and another clone
    that mints: `lands`. No document cites a number that a fetch could bring, so no read of this clone needs one."""

    def __init__(self, world, steps: Steps | None = None):
        self.world, self.gate = world, Gate(world)
        self.remote = world.seeded_remote(REGISTRIES + RULINGS)
        self.other = world.clone(self.remote, "other")
        for registry in ("dec", "rul"):
            ok(world.tessr(self.other, "mint", registry, "First"), f"mint {registry}")
        write_lf(self.other / "docs/notes.md", "# Notes\n\nSee DEC-1.\n")
        world.commit_all(self.other, "the first entries")
        world.git(self.other, "push", "-q", "origin", "main")
        self.clone = self.gate.behind(world, world.clone(self.remote, "clone"))
        here = patient(world, shim=steps.shim if steps else "")
        if steps is not None and steps.path is not None:
            here["PATH"] = path_first(steps.path, here["PATH"])
        self.first, self.reader = self.gate.caller(here, "first"), self.gate.caller(here, "reader")
        said = self.read("system", "fetch")
        assert said.code == 0 and self.marks() == self.heads(), f"the premise: the marks at the heads: {said}"

    def read(self, *argv: str) -> Said:
        return run(self.world, self.clone, self.reader, *argv)

    def runs(self, *argv: str):
        """The command whose fetch, or whose step, the test holds."""
        return left_running(self.world, self.clone, self.first, *argv)

    def unknown(self) -> None:
        """The clone cites a number that no Ledger holds, so its `check` fetches them, and refuses that Citation alone."""
        write_lf(self.clone / "docs/notes.md", "# Notes\n\nSee DEC-999.\n")

    def heads(self) -> dict[str, str]:
        """The head of each Ledger on the remote, by key."""
        listed = self.world.git(self.remote, "for-each-ref", "--format=%(refname:lstrip=3) %(objectname)", "refs/tessera/alloc")
        return dict(line.split() for line in listed.splitlines())

    def marks(self) -> dict[str, str]:
        """The marks on the disk, by key: the file is whole each time that it is read."""
        held = json.loads((self.clone / ".git/tessera/high-water.json").read_text("utf-8"))
        return {key: mark["ledger"] for key, mark in held.items()}

    def lands(self, registry: str = "dec", brought: bool = True) -> str:
        """Another clone mints, and git itself brings its Ledger into this one, unless it is not `brought`. The new head."""
        ok(self.world.tessr(self.other, "mint", registry, f"Landed {time.monotonic_ns()}"), "mint in the other clone")
        if brought:
            self.world.git(self.clone, "fetch", "-q", "--no-tags", str(self.remote), *FETCH_LEDGERS)
        return self.heads()[registry]

    def copy(self, name: str = "earlier") -> Path:
        """The remote as it stands, which answers for it later."""
        return Path(shutil.copytree(self.remote, self.world.root / f"{name}.git"))

    def descends(self, head: str, mark: str) -> bool:
        return self.world.git(self.remote, "merge-base", mark, head) == mark


def moved_by_a_read(made: Marks, *argv: str) -> str:
    """Another clone lands a number, and a read of it answers and moves the mark, what the test holds still held: the time
    it has is half of what a `check` gives its own fetch here. The new head."""
    head = made.lands()
    said = ended(left_running(made.world, made.clone, made.reader, *(argv or ("status",))), WAIT_SECONDS / 2)
    assert said is not None, "the read waits behind what is held"
    assert said.code == 0 and made.marks()["dec"] == head, f"the read's own mark: {made.marks()}, not {head}\n{said}"
    return head


# -- a read beside a fetch that a dead remote holds ----------------------------------------------------------------------

@pytest.mark.parametrize("command", ["status", "find", "brief", "check"])
@pytest.mark.parametrize("holder", [FETCH, MINT], ids=["fetch", "mint"])
def test_a_read_answers_and_moves_its_mark_while_a_fetch_is_held(world, holder, command):
    # refs: AC-draft-6aa761-1
    """The gate lets go once the read has ended, or failed to. Its time is taken three times at most, a newer Ledger
    there each time: a loaded machine makes one slow, and a read that waits for the fetch is slow each time."""
    made = Marks(world)
    argv = {"brief": ("brief", "DEC-1"), "find": ("find", "dec", "first")}.get(command, (command,))
    made.gate.hold("first")
    held, took = made.runs(*holder), []
    try:
        made.gate.reaches("begin first")
        for _ in range(3):
            head = made.lands()
            began = time.monotonic()
            said = ended(left_running(world, made.clone, made.reader, *argv), WAIT_SECONDS)
            took.append(time.monotonic() - began)
            assert said is not None, f"{command} waits behind the fetch that `tessr {' '.join(holder)}` holds"
            assert said.code == 0 and made.marks()["dec"] == head, f"the mark before the answer: {made.marks()}, not {head}\n{said}"
            if took[-1] < READ_SECONDS:
                break
        assert took[-1] < READ_SECONDS, f"answered, and not within {READ_SECONDS:g} s: {took}"
        assert held.poll() is None and "end first" not in made.gate.calls(), "the premise: the fetch is held"
    finally:
        made.gate.let_go("first")
    done = ended(held)
    assert done is not None and done.code == 0, f"the command whose fetch was held: {done}"
    if holder == FETCH:
        stopped(world, made.clone)
        assert said == made.read(*argv), f"the read's own answer, with no fetch held, is another: {said}"


def test_a_read_answers_while_a_push_is_held(world):
    # refs: AC-draft-6aa761-1
    """A mint holds the serial queue beyond its fetch."""
    made = Marks(world)
    made.gate.hold_pushes()
    held = made.runs(*MINT)
    try:
        until = time.monotonic() + WAIT_SECONDS
        while not made.gate.pushes():
            assert time.monotonic() < until and held.poll() is None, "the premise: a push that is held"
            time.sleep(0.01)
        moved_by_a_read(made)
        assert held.poll() is None, "the premise: the push is held"
    finally:
        made.gate.let_pushes_go()
    done = ended(held)
    assert done is not None and done.code == 0 and b"DEC-3" in done.out, f"the number after the one that landed: {done}"


def test_a_read_answers_beside_two_fetches_and_each_then_ends(world):
    # refs: AC-draft-6aa761-1
    made = Marks(world)
    second = made.gate.caller(made.reader, "second")
    for name in ("first", "second"):
        made.gate.hold(name)
    held = [made.runs(*FETCH)]
    try:
        made.gate.reaches("begin first")
        held.append(left_running(world, made.clone, second, *FETCH))
        moved_by_a_read(made)
        made.gate.let_go("first")
        made.gate.reaches("begin second")
        head = moved_by_a_read(made)
        assert held[1].poll() is None, "the premise: the second fetch is held"
    finally:
        for name in ("first", "second"):
            made.gate.let_go(name)
    done = [ended(each) for each in held]
    assert [said and said.code for said in done] == [0, 0], done
    assert made.marks()["dec"] == head


@pytest.mark.lazy_fetch_deadline
def test_a_check_that_needs_a_fetch_waits_five_seconds_at_most_behind_another(world):
    # refs: AC-draft-6aa761-1
    """The fetch before it is let go only once the check has ended: it answers without a fetch of its own."""
    made = Marks(world)
    made.unknown()
    made.gate.hold("first")
    held = made.runs(*FETCH)
    try:
        made.gate.reaches("begin first")
        said = ended(left_running(world, made.clone, made.reader, "check"), WAIT_SECONDS)
        assert said is not None, "the check waits for as long as the other's fetch"
        assert said.code == 1 and b"DEC-999" in said.err, said
    finally:
        made.gate.let_go("first")
    done = ended(held)
    assert done is not None and done.code == 0, done


# -- a fetch whose answer is older than a mark -----------------------------------------------------------------------------

@FETCHING
def test_a_fetch_that_began_before_a_landing_asks_again_and_refuses_no_healthy_remote(world, holder):
    # refs: AC-draft-6aa761-1
    """The held fetch brings the heads of before the landing, which a read has moved the mark to meanwhile."""
    made = Marks(world)
    if holder == CHECK:
        made.unknown()
    made.gate.serves("first-1", made.copy())
    made.gate.hold("first-1")
    held = made.runs(*holder)
    try:
        made.gate.reaches("begin first")
        head = moved_by_a_read(made)
    finally:
        made.gate.let_go("first-1")
    done = ended(held)
    assert done is not None and b"E-ALLOC-REGRESSION" not in done.err, f"a healthy remote is refused: {done}"
    assert done.code == (1 if holder == CHECK else 0), done
    if holder == MINT:
        assert b"DEC-3" in done.out, f"the number after the newer Ledger's last: {done}"
        assert made.descends(made.heads()["dec"], head)
    assert made.marks() == made.heads()


def test_a_mark_that_moves_during_each_fetch_refuses_no_healthy_remote(world):
    # refs: AC-draft-6aa761-1
    """The second fetch began before a landing too: it is judged as the first one is."""
    made = Marks(world)
    for call in (1, 2):
        made.gate.hold(f"first-{call}")
    held = made.runs(*FETCH)
    try:
        for call in (1, 2):
            made.gate.reaches("begin first", call)
            made.gate.serves(f"first-{call}", made.copy(f"earlier-{call}"))
            moved_by_a_read(made)
            made.gate.let_go(f"first-{call}")
    finally:
        for call in (1, 2):
            made.gate.let_go(f"first-{call}")
    done = ended(held)
    assert done is not None and done.code == 0, f"a healthy remote is refused: {done}"
    assert made.marks() == made.heads()


@FETCHING
def test_a_remote_rewound_while_the_mark_moved_is_refused(world, holder):
    # refs: AC-draft-6aa761-1
    """The premise of the second fetch does not excuse it: the remote lost the head that this clone saw."""
    made = Marks(world)
    before = made.heads()
    if holder == CHECK:
        made.unknown()
    made.gate.hold("first-1")
    held = made.runs(*holder)
    try:
        made.gate.reaches("begin first")
        head = moved_by_a_read(made)
        world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", before["dec"])
    finally:
        made.gate.let_go("first-1")
    done = ended(held)
    assert done is not None and done.code != 0 and b"E-ALLOC-REGRESSION" in done.err, f"a rewound remote is taken: {done}"
    assert made.heads() == before, "a number is granted on a Ledger that lost one"
    assert made.marks() == {**before, "dec": head}, "the mark moved back"
    assert len(list((made.clone / "docs/dec").iterdir())) == 1, "a file is made for a number that no Ledger holds"


# -- every step of a fetch and of a read ------------------------------------------------------------------------------------

def test_a_read_moves_its_mark_at_each_git_of_a_fetch(world):
    # refs: AC-draft-6aa761-1
    """The lock is held while no git runs, so a read ends wherever a git of the fetch waits. A Ledger lands at each of the
    first gits, so the mark moves before the remote is asked, once it has answered and while its answer is judged."""
    steps = Steps(world, git="first")
    made, walked = Marks(world, steps), []
    steps.arm()
    held = made.runs(*FETCH)
    try:
        while (at := steps.reached(held)) is not None:
            walked.append(at)
            if made.gate.fetches("first") < 2:
                head = moved_by_a_read(made)
                steps.arm()
            steps.let_go()
    finally:
        steps.end()
    done = ended(held)
    assert done is not None and done.code == 0, f"a healthy remote is refused, after {walked}: {done}"
    assert any("fetch" in at for at in walked) and len(walked) > 3, f"the premise: the gits of a fetch: {walked}"
    assert made.marks()["dec"] == head == made.heads()["dec"]


@pytest.mark.parametrize("held_one, other", [(FETCH, ("status",)), (("status",), FETCH)], ids=["the fetch", "the read"])
def test_no_mark_is_lost_or_moved_back_at_any_step_on_the_file(world, held_one, other):
    # refs: AC-draft-6aa761-1
    """One of the two waits at each place in turn where it opens or renames a file of the marks, while the other moves a
    mark. The held one may hold the lock there: the other then ends once it is let go. The held one has a new head of each
    Ledger, and the other a newer one of `dec`: what is written from a judgement of before moves that mark back, and a file
    written whole from what was read before loses one."""
    steps = Steps(world)
    made, walked = Marks(world, steps), []
    while True:
        for registry in ("rul", "dec"):
            made.lands(registry, brought=held_one != FETCH)
        steps.arm(len(walked) + 1)
        held = made.runs(*held_one)
        try:
            at = steps.reached(held)
            if at is None:
                break
            walked.append(at)
            made.lands("dec")
            beside = left_running(world, made.clone, made.reader, *other)
            waited = ended(beside, LOCKED_SECONDS)
            seen = made.marks()
        finally:
            steps.let_go()
        done, said = ended(held), waited or ended(beside)
        assert done is not None and done.code == 0, f"held at step {len(walked)}, {at}: {done}"
        assert said is not None and said.code == 0, f"beside step {len(walked)}, {at}: {said}"
        heads, now = made.heads(), made.marks()
        assert now == heads, f"step {len(walked)}, {at}: the marks {now} are not the heads {heads}; at the hold, {seen}"
        assert steps.moved_back() == [], f"step {len(walked)}, {at}: a mark moved back for a moment"
    assert len(walked) >= 2, f"the premise: a command that reads and writes the marks: {walked}"


@pytest.mark.parametrize("granted", [False, True], ids=["a fetch beside it", "a mint beside it, on a rewound remote"])
def test_what_a_read_told_is_never_given_again(world, granted):
    # refs: AC-draft-6aa761-1
    """A fetch, or a mint's, is held, and brings a head once it is let go. Git itself brings two newer numbers meanwhile, and
    a read of them waits at each place in turn where it opens or renames a file of the marks. The other command then moves
    the mark to its own head. Where it is a mint, the remote is rewound to that head, so it gives the first of the two
    again: a read that still tells them would tell a number of another document. Else the remote is rewound once the read
    has answered, and gives nothing after a read that told the two. Each step has a clone of its own."""
    steps, walked, crossed, wrong = Steps(world), [], [], []
    made = Marks(world, steps)
    while True:
        made.clone = made.gate.behind(world, world.clone(made.remote, f"clone-{len(walked)}"))
        ok(made.read("system", "fetch"), "the first fetch")
        earlier, call = made.lands(brought=False), f"first-{made.gate.fetches('first') + 1}"
        made.gate.serves(call, made.copy(f"earlier-{len(walked)}"))
        made.gate.hold(call)
        other = made.runs(*(MINT if granted else FETCH))
        try:
            made.gate.reaches("begin first", int(call.rpartition("-")[2]))
            made.lands()
            newer = made.lands()
            steps.arm(len(walked) + 1)
            held = left_running(world, made.clone, made.reader, "status", "--json")
            at = steps.reached(held)
            if granted:
                world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
            made.gate.let_go(call)
            if at is None:
                break
            walked.append(at)
            waited = ended(other, LOCKED_SECONDS)
        finally:
            made.gate.let_go(call)
            steps.let_go()
        said, done = ended(held), waited or ended(other)
        where = f"step {len(walked)}, {at}"
        assert said is not None and done is not None, where
        told = None if said.code else next(each["ledger"] for each in json.loads(said.out)["registries"] if each["registry"] == "dec")
        if told is None:
            assert granted and (b"E-ALLOC-REGRESSION" in said.err or b"tessr system fetch" in said.out), f"{where}: {said}"
        elif not made.descends(made.marks()["dec"], told):
            wrong.append(f"{where}: the read told {told}, and the mark is {made.marks()['dec']}: {done}")
        elif not granted:
            world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", earlier)
            again = made.read("mint", "dec", "On the rewound remote")
            if told == newer and not (again.code and b"E-ALLOC-REGRESSION" in again.err and made.heads()["dec"] == earlier):
                wrong.append(f"{where}: a number that the read told is given again: {again}")
        crossed += [where] if waited and done.code == 0 and told in (None, newer) else []
        world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", newer)
    assert wrong == [], "\n".join(wrong)
    assert crossed, f"the premise: a read of the two that the other command overtakes: {walked}"


@pytest.mark.parametrize("step", [1, 2], ids=["before its view moves", "before its mark moves"])
def test_a_reset_that_landed_moves_no_mark_back(world, step):
    # refs: AC-draft-6aa761-1
    """The reset has landed, and waits before one of the two gits that move its view. Another clone lands a number after it,
    which git itself brings here and a read tells. The remote is then rewound to the reset: that number is not given again."""
    steps = Steps(world, git="first", asked="update-ref refs/tessera/fetched")
    made = Marks(world, steps)
    argv = ("ledger", "reset", "dec", "--floor", "7")
    planned = made.read(*argv, "--plan", "--json")
    steps.arm(step)
    held = made.runs(*argv, "--confirm", "dec", "--digest", json.loads(planned.out)["digest"])
    try:
        at, reset = steps.reached(held), made.heads()["dec"]
        assert at is not None and made.marks()["dec"] != reset, f"the premise: a reset that landed, its mark not moved: {at}"
        head = moved_by_a_read(made)
    finally:
        steps.end()
    done = ended(held)
    assert done is not None and made.descends(head, reset), f"the premise: a number after the reset: {done}"
    assert made.descends(made.marks()["dec"], head), f"the mark moved back from what a read told, once the reset ended: {done}"
    world.git(made.remote, "update-ref", "refs/tessera/alloc/dec", reset)
    again = made.read("mint", "dec", "On the rewound remote")
    assert again.code and b"E-ALLOC-REGRESSION" in again.err and made.heads()["dec"] == reset, f"given again: {again}"


@pytest.mark.parametrize("read", [True, False], ids=["a read tells a newer number", "no read"])
def test_a_purge_that_landed_ends_no_mark_that_a_read_moved(world, read):
    # refs: AC-draft-6aa761-1
    """The purge has landed, and waits before it takes its Ledger out of the view. Git brings one that grants a number past
    the head that it deleted, and a `status` tells it: the purge ends no mark of that number."""
    steps = Steps(world, git="first", asked="update-ref --stdin")
    made = Marks(world, steps)
    newer = Path(shutil.copytree(made.remote, world.root / "newer.git"))
    ok(world.tessr(world.clone(newer, "third"), "mint", "dec", "Past the head"), "mint on the copy")
    head = world.git(newer, "rev-parse", "refs/tessera/alloc/dec")
    registries = made.other / ".tessera/registries.toml"
    declared = [part for part in re.split(r"(?m)^(?=\[)", registries.read_text("utf-8")) if not part.startswith("[registries.dec")]
    write_lf(registries, "".join(declared))
    world.commit_all(made.other, "dec is declared no more")
    world.git(made.other, "push", "-q", "origin", "main")
    world.git(made.clone, "pull", "-q", str(made.remote), "main")
    ok(made.read("system", "fetch"), "the withdrawal, fetched")
    planned = made.read("ledger", "purge", "dec", "--plan", "--json")
    steps.arm()
    held = made.runs("ledger", "purge", "dec", "--confirm", "dec", "--digest", json.loads(planned.out)["digest"])
    try:
        assert steps.reached(held) is not None and "dec" not in made.heads(), f"the premise: a purge that landed: {ended(held)}"
        assert "dec" in made.marks(), "the premise: its mark not ended yet"
        if read:
            world.git(made.clone, "fetch", "-q", "--no-tags", str(newer), *FETCH_LEDGERS)
            ok(made.read("status"), "a read of the newer Ledger")
            assert made.marks()["dec"] == head, "the premise: the read moves the mark"
    finally:
        steps.end()
    done = ended(held)
    assert done is not None and done.code == 0, done
    assert made.marks().get("dec") == (head if read else None), f"the mark once the purge ended: {made.marks()}"


# -- a process killed on the way -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("argv", [("status",), FETCH], ids=["read", "fetch"])
def test_an_engine_killed_at_any_step_on_the_marks_leaves_a_whole_file_and_no_lock(world, argv):
    # refs: AC-draft-6aa761-1
    """It is killed at each place in turn where it opens or renames a file of the marks, the lock in its hands at some. The
    file holds the marks of before or of after, and the next read moves them with no wait."""
    steps = Steps(world)
    made, walked = Marks(world, steps), []
    while True:
        before, head = made.marks(), made.lands()
        steps.arm(len(walked) + 1)
        held = made.runs(*argv)
        try:
            at = steps.reached(held)
            if at is None:
                break
            walked.append(at)
            os.kill(engine_pid(made.clone), signal.SIGKILL)
        finally:
            steps.let_go()
        assert made.marks() in (before, {**before, "dec": head}), f"killed at step {len(walked)}, {at}"
        said = ended(left_running(world, made.clone, made.reader, "status"))
        assert said is not None, f"the lock of an engine killed at step {len(walked)}, {at}, is still held"
        assert said.code == 0 and made.marks()["dec"] == head, f"after step {len(walked)}, {at}: {made.marks()}\n{said}"
        ended(held)
    assert len(walked) >= 2, f"the premise: a command that reads and writes the marks: {walked}"
