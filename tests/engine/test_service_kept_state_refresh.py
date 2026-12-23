"""What a refresh of the kept state may not do (ADR-15.2.3): miss a write made while it runs, serve a question that
came after it began, publish what an error cut short, or leave undone what a command's read does.

A refresh is met at each process it starts, one after the other (`at_process`), so that a write or an error falls at
every such point, and no test waits on a clock to place it. The number of the process is the only schedule: a refresh
that starts fewer is met at fewer points, and one that starts none at all fails the test."""

from __future__ import annotations

import errno
import itertools
import json
import os
import re
import signal
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from support.kept import (BOUND_ENV, BRIEF, DEC_1, DEC_2, DEC_3, FIND, LEDGERS, REGISTRIES, THREE, UNTRACKED_DEC_3,
                          WATCH_ENV, Clone, Engines, Kept, Question, at_process, engines, kept_answers, kept_clone,
                          reading)
from support.view import ok
from support.world import joined
from tessr.citations import hints
from tessr.foundation.wire import HINT_DOOR

__all__ = ["engines"]

VIEW = "refs/tessera/fetched/origin/dec"
LEAST = 5
"""The fewest points at which a refresh must be met for a test to say anything."""


def title(number: int) -> str:
    return f"# DEC-1 — Beacon {number:05d}\n\nThe beacon turns.\n"


class Subject:
    """An input with two contents of one size, `first` and `second`, each written in place at one modification time."""

    def __init__(self, clone: Clone, name: str):
        self.clone, self.name = clone, name
        clone.write(DEC_3, UNTRACKED_DEC_3)
        clone.fetch_ledgers()
        clone.git("update-ref", "refs/remotes/origin/side", "HEAD")
        self.rel, self.first, self.second = {
            "a tracked document": (DEC_1, title(1), title(2)),
            "a converted document": (DEC_2, title(1).replace("DEC-1", "DEC-2"), title(2).replace("DEC-1", "DEC-2")),
            "an untracked document": (DEC_3, UNTRACKED_DEC_3, UNTRACKED_DEC_3.replace("charlie", "charles")),
            "an ignore rule": (".git/info/exclude", "/docs/dec/DEC-3.md\n", "/docs/dec/DEC-4.md\n"),
            "a remote's HEAD": (".git/refs/remotes/origin/HEAD", "ref: refs/remotes/origin/main\n",
                                "ref: refs/remotes/origin/side\n")}[name]
        assert len(self.first) == len(self.second)
        if name == "a converted document":
            clone.write(".git/info/attributes", f"{DEC_2} filter=spell\n")
            clone.git("config", "filter.spell.clean", "sed s/turns/spins/")
        self.path = clone.path / self.rel
        self.put(self.first)

    def put(self, text: str) -> None:
        with open(self.path, "r+b") as handle:
            handle.write(text.encode("utf-8"))
            handle.truncate()
        os.utime(self.path, (1_800_000_000, 1_800_000_000))


DOCUMENTS = ("a tracked document", "an untracked document", "a converted document")
EVERY = pytest.mark.parametrize("stride", [pytest.param(3, id="some points"),
                                           pytest.param(1, id="every point", marks=pytest.mark.slow)])
"""How far apart the points are at which a refresh is met: one of three in every run, each of them among the slow
tests, since each costs a refresh, the questions after it and a fresh engine."""
SUBJECTS = (*DOCUMENTS, "an ignore rule", "a remote's HEAD")


def started(world, engines: Engines, name: str) -> tuple:
    clone = kept_clone(world)
    subject = Subject(clone, name)
    engine = engines.start(clone.path)
    first = kept_answers(engine, THREE)
    subject.put(subject.second)
    second = engines.fresh(clone.path, THREE)
    assert first != second, f"{name}: its two contents give one answer"
    return subject, engine, first, second


@EVERY
@pytest.mark.parametrize("name", SUBJECTS)
def test_a_write_during_a_refresh_is_in_the_next_answer(world, engines, name, stride):
    # refs: AC-601
    """The input takes its first content, and its second at one point of the refresh that this starts: the question
    after it has the second, whichever point it was."""
    subject, engine, first, second = started(world, engines, name)
    for number in itertools.count(1, stride):
        subject.put(subject.first)
        with at_process(number, lambda: subject.put(subject.second), subject.path) as met:
            during = engine.ask(FIND).shown
        if not met:
            break
        assert during in (first["find"], second["find"]), f"process {number}: an answer of neither content"
        assert engine.answers(THREE) == second, f"process {number}: the write is missing from the next answer"
        assert number < 200, "the refresh never ends"
    assert number > LEAST, f"the refresh was met at {number - 1} points"
    assert engine.answers(THREE) == first


@EVERY
@pytest.mark.parametrize("apart", [1, pytest.param(4, marks=pytest.mark.slow)])
@pytest.mark.parametrize("name", SUBJECTS)
def test_a_write_undone_during_a_refresh_is_in_no_later_answer(world, engines, name, apart, stride):
    # refs: AC-601
    """The input takes its second content at one point of a refresh and its first again some points later, on either
    side of each reading of it: what the disk holds before and after is equal, and what was read between is not."""
    subject, engine, first, _ = started(world, engines, name)
    other = "docs/dec/other.md"
    for number in itertools.count(1, stride):
        subject.put(subject.first)
        subject.clone.write(other, f"# Other {number}\n")
        with at_process(number, lambda: subject.put(subject.second), subject.path) as met, \
                at_process(number + apart, lambda: subject.put(subject.first), subject.path) as undone:
            engine.ask(FIND)
        if not met:
            break
        if not undone:
            subject.put(subject.first)
        fresh = engines.fresh(subject.clone.path, THREE)
        assert engine.answers(THREE) == fresh, f"process {number}: an answer from a content that is gone"
        assert number < 200, "the refresh never ends"
    assert number > LEAST, f"the refresh was met at {number - 1} points"


@pytest.mark.parametrize("name", ["an untracked document", *(
    pytest.param(name, marks=pytest.mark.slow) for name in DOCUMENTS if name != "an untracked document")])
def test_the_text_shown_is_the_text_judged(world, engines, name):
    # refs: AC-601
    """A document that git lists as changed or untracked is written at each point of an answer, each opening of it
    included: the answer is wholly the one of its first content or of its second, never the coordinate of one beside
    the text of the other."""
    clone = kept_clone(world)
    subject = Subject(clone, name)
    engine = engines.start(clone.path)
    shows: dict[str, Question] = {"find": FIND, "brief": (BRIEF[0], {**BRIEF[1], "term": subject.path.stem}, None)}
    answers = []
    for text in (subject.first, subject.second):
        subject.put(text)
        answers.append(engines.fresh(clone.path, shows))
    assert all(answers[0][which] != answers[1][which] for which in shows)
    third = subject.first[::-1]
    for which, question in shows.items():
        for number in itertools.count(1):
            subject.put(third)
            engine.ask(question)
            subject.put(subject.first)
            with at_process(number, lambda: subject.put(subject.second), subject.path) as met:
                shown = engine.ask(question).shown
            if not met:
                break
            assert shown in (answers[0][which], answers[1][which]), f"{which}, point {number}: an answer of neither content"
        assert number > LEAST, f"{which} was met at {number - 1} points"


@pytest.mark.parametrize("held_at", [2, 8, 14])
def test_a_question_sent_after_a_write_does_not_take_the_refresh_that_began_before_it(world, engines, held_at):
    # refs: AC-601
    """A refresh is held at a process; a document is written; then a second question is sent, and the refresh is let
    go once that question has started a process of its own, or after 2 s where it starts none before it waits."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    clone.write(DEC_1, title(1))
    held, release, busy = threading.Event(), threading.Event(), threading.Event()

    def hold() -> None:
        held.set()
        assert release.wait(60)

    with ThreadPoolExecutor(2) as pool, at_process(held_at, hold) as met:
        early = pool.submit(engine.ask, FIND)
        try:
            assert held.wait(60), f"the refresh starts fewer than {held_at} processes"
            clone.write(DEC_1, title(2))
            with at_process(1, busy.set):
                late = pool.submit(engine.ask, FIND)
                busy.wait(2)
        finally:
            release.set()
        first, second = early.result(60), late.result(60)
    assert met
    assert any(name in first.raw for name in (b"Beacon 00001", b"Beacon 00002")), first
    assert b"Beacon 00002" in second.raw, "the late question was served what was read before its write"
    assert max(first.cost.refreshes, second.cost.refreshes) <= 2
    assert kept_answers(engine, THREE) == engines.fresh(clone.path, THREE)


def test_every_answer_beside_a_writer_holds_what_was_there_while_it_was_asked(world, engines):
    # refs: AC-601
    """One writer puts rising numbers into a title without a pause; six threads ask `find` and `brief`. A title shown
    was the document's between the question's sending and its answer, by the recorded instants, and no question waits
    for more than two refreshes."""
    clone = kept_clone(world)
    clone.write(DEC_1, title(0))
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    writes: list[tuple[float, float]] = [(0.0, 0.0)]
    over = threading.Event()

    def write() -> None:
        while not over.is_set():
            began = time.monotonic()
            spare = clone.path / ".git/spare"
            spare.write_bytes(title(len(writes)).encode("utf-8"))
            spare.replace(clone.path / DEC_1)
            writes.append((began, time.monotonic()))

    def ask(asker: int) -> list[tuple[float, float, int, int]]:
        told = []
        for _ in range(8):
            sent = time.monotonic()
            answer = engine.ask(FIND if asker % 2 else BRIEF)
            came = time.monotonic()
            assert answer.status == 200, answer
            shown = {int(number) for number in re.findall(rb"Beacon (\d{5})", answer.raw)}
            assert len(shown) == 1, f"one answer shows several contents of one document: {shown}"
            told.append((sent, came, shown.pop(), answer.cost.refreshes))
        return told

    writer = threading.Thread(target=write)
    writer.start()
    try:
        with ThreadPoolExecutor(6) as pool:
            answers = [item for told in pool.map(ask, range(6)) for item in told]
    finally:
        over.set()
        joined(writer, "the writer")
    assert len({shown for _, _, shown, _ in answers}) > 3, "the writer wrote too little beside the questions"
    for sent, came, shown, refreshes in answers:
        assert refreshes <= 2, f"a question waited for {refreshes} refreshes"
        assert writes[shown][0] <= came, f"{shown} was shown before it was written"
        after = writes[shown + 1][1] if shown + 1 < len(writes) else came
        assert after >= sent, f"{shown} was shown, and the write after it had returned before the question was sent"
    assert kept_answers(engine, THREE) == engines.fresh(clone.path, THREE)


ENTRIES = 10
WORD = "/v1/find", {"words": ["beacon"], "tree": "worktree"}, None


def ten_entries(world) -> Clone:
    files = {f"docs/dec/DEC-{entry}.md": f"# DEC-{entry} — Beacon 00000\n\nText.\n" for entry in range(1, ENTRIES + 1)}
    remote = world.seeded_remote(REGISTRIES, {**files, "docs/rulings.md": "# Rulings\n",
                                              "docs/lexicon.md": "# Names\n\n| Term | Meaning |\n|---|---|\n"})
    clone = Clone(world, world.clone(remote, "reader"))
    ok(world.tessr(clone.path, "adopt", "docs/dec"), "adopt")
    world.stop_all()
    return clone


@pytest.mark.parametrize("seconds", [5, pytest.param(600, marks=pytest.mark.slow)])
def test_every_title_was_there_between_the_question_and_its_answer(world, engines, seconds):
    # refs: AC-601
    """A writer puts the numbers 1, 2, 3… into the titles of ten entries, the next number into the next title, 20 times
    a second; eight threads ask for the word that the ten share. Each title shown was its document's at some instant
    between the question's sending and its answer, by the recorded instants; no question waits for more than two
    refreshes, and every one ends."""
    clone = ten_entries(world)
    engine = engines.start(clone.path)
    kept_answers(engine, {"find": WORD})
    writes: dict[int, list[tuple[int, float, float]]] = {entry: [(0, 0.0, 0.0)] for entry in range(1, ENTRIES + 1)}
    over = threading.Event()

    def write() -> None:
        for number in itertools.count(1):
            if over.wait(0.05):
                return
            entry = (number - 1) % ENTRIES + 1
            began = time.monotonic()
            clone.write(f"docs/dec/DEC-{entry}.md", f"# DEC-{entry} — Beacon {number:05d}\n\nText.\n")
            writes[entry].append((number, began, time.monotonic()))

    def ask(_: int) -> list[tuple[float, float, dict[int, int], int]]:
        told = []
        while not over.is_set():
            sent = time.monotonic()
            answer = engine.ask(WORD)
            came = time.monotonic()
            assert answer.status == 200, answer
            shown = {int(entry): int(number) for entry, number in
                     re.findall("# DEC-(\\d+) — Beacon (\\d{5})", answer.raw.decode("utf-8"))}
            told.append((sent, came, shown, answer.cost.refreshes))
        return told

    writer = threading.Thread(target=write)
    writer.start()
    try:
        with ThreadPoolExecutor(8) as pool:
            asked = [pool.submit(ask, asker) for asker in range(8)]
            over.wait(seconds)
            over.set()
            answers = [item for told in asked for item in told.result(120)]
    finally:
        over.set()
        joined(writer, "the writer")
    assert sum(len(shown) for _, _, shown, _ in answers) >= ENTRIES * 8, "the answers show too few titles"
    for sent, came, shown, refreshes in answers:
        assert refreshes <= 2, f"a question waited for {refreshes} refreshes"
        for entry, number in shown.items():
            at = next(place for place, (written, *_) in enumerate(writes[entry]) if written == number)
            assert writes[entry][at][1] <= came, f"DEC-{entry}: {number} was shown before it was written"
            if at + 1 < len(writes[entry]):
                assert writes[entry][at + 1][2] >= sent, (f"DEC-{entry}: {number} was shown, and the write after it had "
                                                          "returned before the question was sent")
    assert kept_answers(engine, {"find": WORD}) == engines.fresh(clone.path, {"find": WORD})


# -- errors ---------------------------------------------------------------------------------------------------------

@EVERY
def test_an_error_at_any_process_of_a_refresh_leaves_the_fresh_answer(world, engines, stride):
    # refs: AC-601
    """One process that the system refuses to start, at each point of a refresh: the question reads the disk itself and
    has the fresh answer, nothing of the refresh stays, and the next questions keep a state again."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)

    def refused() -> None:
        raise OSError(errno.EIO, "refused by the test")

    for number in itertools.count(1, stride):
        clone.write(DEC_1, title(number))
        with at_process(number, refused) as met:
            answer = engine.ask(FIND)
        assert answer.status == 200 and f"Beacon {number:05d}".encode() in answer.raw, f"process {number}: {answer}"
        if not met:
            break
        assert kept_answers(engine, THREE)["find"] == answer.shown, f"process {number}"
        assert number < 200, "the refresh never ends"
    assert number > LEAST, f"the refresh was met at {number - 1} points"
    assert engine.answers(THREE) == engines.fresh(clone.path, THREE)


def test_the_questions_that_wait_for_a_refresh_that_fails_get_the_fresh_answer(world, engines):
    # refs: AC-601
    """A refresh is held at a process while three more questions come, then the system refuses that process: each
    question ends with the fresh answer, after two refreshes at most."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    clone.write(DEC_1, title(1))
    fresh = engines.fresh(clone.path, THREE)["find"]
    held, release = threading.Event(), threading.Event()

    def refused() -> None:
        held.set()
        assert release.wait(60)
        raise OSError(errno.EIO, "refused by the test")

    with ThreadPoolExecutor(4) as pool, at_process(LEAST, refused) as met:
        asked = [pool.submit(engine.ask, FIND)]
        try:
            assert held.wait(60), f"the refresh starts fewer than {LEAST} processes"
            asked += [pool.submit(engine.ask, FIND) for _ in range(3)]
            time.sleep(0.2)  # so that they wait; one that came after the refresh proves again, which changes no assertion
        finally:
            release.set()
        answers = [answer.result(60) for answer in asked]
    assert met
    assert [answer.shown for answer in answers] == [fresh] * 4
    assert max(answer.cost.refreshes for answer in answers) <= 2
    assert kept_answers(engine, THREE)["find"] == fresh


def test_an_engine_killed_leaves_the_fresh_answer(world):
    # refs: AC-601
    """An engine that kept a state is killed, a document edited, and the next command starts another."""
    clone = kept_clone(world)
    env = {WATCH_ENV: "0"}
    ask = ("find", "--every-registry", "beacon", "--json")
    ok(world.tessr(clone.path, *ask, env=env), "find")
    assert ok(world.tessr(clone.path, *ask, env=env), "find").out
    told = ok(world.tessr(clone.path, "system", "engine", "status", "--json", env=env), "status").json()
    assert told["kept"]["proof"] == "reread", told["kept"]
    os.kill(told["pid"], getattr(signal, "SIGKILL", signal.SIGTERM))
    clone.write(DEC_1, title(1))
    after = ok(world.tessr(clone.path, *ask, env=env), "find").out
    world.stop_all()
    assert "Beacon 00001" in after
    assert after == ok(world.tessr(clone.path, *ask, env={**env, BOUND_ENV: "0"}), "find").out


def test_a_clone_that_git_cannot_read_gives_the_fresh_refusal_until_it_can(world, engines):
    # refs: AC-601
    """`HEAD` moved away, then put back. No engine starts in such a clone: the refusal is compared with the one of an
    engine that keeps nothing, started before."""
    clone = kept_clone(world)
    keeps, nothing = engines.start(clone.path), engines.start(clone.path, **{BOUND_ENV: "0"})
    before = kept_answers(keeps, THREE)
    head = clone.path / ".git/HEAD"
    head.rename(head.with_name("HEAD.away"))
    refused = keeps.answers(THREE)
    assert refused == nothing.answers(THREE)
    assert all(status != 200 for status, _ in refused.values()), refused
    head.with_name("HEAD.away").rename(head)
    assert kept_answers(keeps, THREE) == before


# -- what a command's read does beside its answer ------------------------------------------------------------------

def test_a_command_answered_from_the_state_moves_the_marks_it_read(world, engines):
    # refs: AC-601
    """The High-water mark (ADR-2.2, rule 2) moves to a head that a command read. A Ledger comes; the hook's hint, which
    moves no mark, is the question that refreshes the state; then a `find` of the command line is answered from it."""
    clone = kept_clone(world)
    clone.write(DEC_3, UNTRACKED_DEC_3)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    marks = clone.path / ".git/tessera/high-water.json"
    clone.git("fetch", "-q", "origin", LEDGERS)
    tip = clone.git("rev-parse", VIEW)
    hook = (*THREE["hint"][:2], HINT_DOOR)
    engine.ask(hook)
    assert json.loads(marks.read_text("utf-8"))["dec"]["ledger"] != tip, "the hook's hint moved the mark"
    engine.ask(FIND)
    engine.stop()
    assert json.loads(marks.read_text("utf-8"))["dec"]["ledger"] == tip


def rounds(engine: Kept) -> list[int]:
    """How many refreshes each of the three reads waits for, asked one after the other."""
    return [engine.ask(question).cost.refreshes for question in THREE.values()]


def test_the_engines_own_write_of_the_marks_starts_no_refresh(world, engines):
    # refs: AC-601
    """A question reads a Ledger's head that no mark names, and the engine writes the mark beside the answer: the state
    takes the new bytes. The same bytes changed by another program are an input like another, and are read."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    marks = clone.path / ".git/tessera/high-water.json"
    before = marks.read_bytes()
    clone.fetch_ledgers()
    assert engine.ask(FIND).cost.refreshes == 1
    engine.settle()
    assert marks.read_bytes() != before, "the question moved no mark"
    assert rounds(engine) == [0, 0, 0]
    marks.write_bytes(before)
    assert engine.ask(FIND).cost.refreshes == 1


def test_the_marks_that_another_program_wrote_are_read_through_the_engines_own_write(world, engines):
    # refs: AC-601
    """The engine's write waits. Another program raises a mark meanwhile, which changes an answer, and the engine's write
    keeps that mark beside its own: the state, made from the file before both, does not take the new bytes."""
    clone = kept_clone(world)
    clone.fetch_ledgers()
    granted = clone.git("rev-parse", VIEW)
    clone.git("update-ref", VIEW, f"{VIEW}^")
    clone.write(DEC_3, UNTRACKED_DEC_3)
    marks = clone.path / ".git/tessera/high-water.json"
    marks.unlink(missing_ok=True)
    engine = engines.start(clone.path)
    questions = {**THREE, "brief of DEC-3": (BRIEF[0], {**BRIEF[1], "term": "DEC-3"}, None)}
    before = engines.fresh(clone.path, questions)
    marks.write_text("{}", "utf-8")
    release = threading.Event()
    engine.queue(lambda: {"released": release.wait(60)})
    try:
        assert engine.answers(questions) == before
        assert marks.read_text("utf-8") == "{}", "the engine did not wait to write"
        raised = json.dumps({"dec": {"ledger": granted, "counter": 3}})
        marks.write_text(raised, "utf-8")
    finally:
        release.set()
    engine.settle()
    assert marks.read_text("utf-8") != raised, "the engine wrote no mark"
    now = engine.answers(questions)
    assert now["brief of DEC-3"] != before["brief of DEC-3"], "the raised mark changes no answer"
    assert now == engines.fresh(clone.path, questions)


def test_an_index_rewritten_with_the_same_entries_starts_no_refresh(world, engines):
    # refs: AC-601
    """`git status`, run beside the engine after a file was touched, writes new times into the index: its bytes change,
    and nothing that the state read of it does."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    index = clone.path / ".git/index"
    before = index.read_bytes()
    os.utime(clone.path / "README.md", (1_700_000_000, 1_700_000_000))
    clone.git("update-index", "--refresh")
    assert index.read_bytes() != before, "git wrote the same index"
    assert rounds(engine) == [0, 0, 0]
    assert engine.answers(THREE) == engines.fresh(clone.path, THREE)


def test_an_engine_that_nobody_asks_reads_nothing(world, engines):
    # refs: AC-604
    """With no watch, nothing starts a refresh but a question: documents are written, and the engine reads no file and
    starts no process."""
    clone = kept_clone(world)
    engine = engines.start(clone.path)
    kept_answers(engine, THREE)
    engine.settle()
    with reading() as reads:
        for number in range(4):
            os.replace(clone.write("scratch/new.md", title(number)), clone.path / DEC_1)
            time.sleep(0.25)
    ours = {str(clone.path / "scratch/new.md")}
    assert (reads.spawned, [name for name in reads.opened if name not in ours]) == ([], [])
    assert b"Beacon 00003" in engine.ask(FIND).raw


def test_a_brief_that_may_fetch_still_fetches(world, engines):
    # refs: AC-601
    """`DEC-3` was granted elsewhere since the last fetch. The state knows no such number, and a command's `brief` asks
    the remote before it refuses."""
    clone = kept_clone(world)
    clone.write(DEC_3, UNTRACKED_DEC_3)
    engine = engines.start(clone.path)
    path, body, _ = BRIEF
    kept_answers(engine, {**THREE, "unknown": (path, {**body, "term": "DEC-3"}, None)})
    answer = engine.ask((path, {**body, "term": "DEC-3", "lazy_fetch": True}, None))
    assert answer.status == 200 and b"Beacon charlie" in answer.raw, answer


def test_the_first_hint_after_an_edit_is_whole(world, engines):
    # refs: AC-601
    """A refresh brings the title table up to date (ADR-22): the first hint after a document larger than a prompt may
    tokenise was edited names it by its new title, and is not partial."""
    clone = kept_clone(world)
    filler = "word " * (hints.PROMPT_TOKENISE_BYTES // 4)
    clone.write("docs/dec/DEC-2.md", f"# DEC-2 — Beacon bravo\n\n{filler}\n")
    engine = engines.start(clone.path)
    engine.ask(FIND)
    clone.edit("docs/dec/DEC-2.md", "Beacon bravo", "Copper kettle")
    raw = engine.ask(("/v1/hint", {"text": "where is the copper kettle?", "tree": "worktree"}, None)).raw
    answer = json.loads(raw)
    assert (answer["partial"], answer["partial_reason"]) == (False, None), answer
    assert [item["address"] for item in answer["items"]] == ["DEC-2"], answer
