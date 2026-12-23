"""The prompt hook when its second runs out, asked of the native program and of `python -m tessr` alike (ADR-3.2.1.1,
ADR-22.2.4, AC-605): an engine that says nothing, a prompt that comes late or never ends, a Python slow to start. The
hook never blocks a prompt, so it gives up one second after its process's creation, exits 0, and prints one line that
says why, which must be the true reason: a user told that the engine is slow looks at the engine.

Each delay is made exact: a relay in the engine's place that stays silent, a writer that ends the prompt at a given
time, a Python made to lose time before its first line (`support.native`). A time is judged on the fastest of a few
runs, since a loaded machine only adds to it."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from support.native import (HOOK, LINUX_X86_64, UNHURRIED, Bench, Install, Ran, Relay, assert_alike, by_python, install,
                            native_wheel)
from support.world import WAIT_SECONDS

pytestmark = [LINUX_X86_64, pytest.mark.reads_repository]

BOTH: dict[str, Callable[..., Ran]] = {"tessr": Bench.native, "python -m tessr": Bench.python}
LEAD = "tessr system hint: no hint for this prompt: "
END = " Ask the MCP door's hint tool for it, which has no deadline."


def line(why: str, notice: str) -> bytes:
    """What the hook prints when no hint comes: one line of compact JSON, its keys sorted."""
    return json.dumps({"hookSpecificOutput": {"additionalContext": LEAD + why + END, "hookEventName": "UserPromptSubmit"},
                       "systemMessage": f"tessr: no hint, {notice}"}, separators=(",", ":")).encode() + b"\n"


STARTING = line("tessr's engine for this clone is starting.", "engine starting")
ENGINE_LATE = line("tessr's engine did not answer within 1 000 ms.", "engine too slow")
SLOW_START = line("tessr took more than 1 000 ms to start on this machine.", "slow start")
PROMPT_LATE = line("the whole prompt did not reach tessr in time.", "prompt came late")

EVENT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-1 say?"}).encode()
NO_ITEM = json.dumps({"prompt": "good morning"}).encode()
NOT_A_PROMPT = {"no JSON": b"what does DEC-1 say?", "a list": b'["DEC-1"]', "no prompt": b'{"a": 1}',
                "a prompt that is a number": b'{"prompt": 1}', "nothing": b""}


@pytest.fixture(scope="module")
def installed(tmp_path_factory) -> Install:
    root = tmp_path_factory.mktemp("native")
    return install(native_wheel(root / "wheel"), root / "venv")


@pytest.fixture
def bench(world, installed) -> Bench:
    made = Bench(world, installed)
    made.warm()
    return made


def fed(bench: Bench, command: str, pieces: Sequence[tuple[float, bytes]], ends: float | None,
        **options: Any) -> Ran:
    """The hook run by `command`, given each piece at its time in seconds from the process's creation, and the end of its
    input at `ends`; None keeps its input open for as long as it runs."""
    read, write = os.pipe()
    over = threading.Event()
    writers = []

    def begin(process: Any) -> None:
        began = time.monotonic()
        os.close(read)

        def until(moment: float) -> None:
            over.wait(max(0.0, began + moment - time.monotonic()))

        def give() -> None:
            try:
                for moment, piece in pieces:
                    until(moment)
                    rest = memoryview(piece)
                    while rest and not over.is_set():
                        rest = rest[os.write(write, rest):]
                if ends is not None:
                    until(ends)
                else:
                    over.wait(WAIT_SECONDS)
            except BrokenPipeError:
                pass  # the hook has ended with its prompt unread
            finally:
                os.close(write)

        writers.append(threading.Thread(target=give, daemon=True))
        writers[0].start()
        if (watch := options.get("watch")) is not None:
            watch(process)

    more = {name: value for name, value in options.items() if name != "watch"}
    try:
        return BOTH[command](bench, *HOOK, stdin=read, started=begin, **more)
    finally:
        over.set()
        for writer in writers:
            writer.join(WAIT_SECONDS)


def fastest(run: Callable[[], Ran], within: float, tries: int = 8) -> Ran:
    """The first of `tries` runs that ends `within` these seconds, else the fastest."""
    best = run()
    for _ in range(tries - 1):
        if best.seconds < within:
            break
        again = run()
        best = again if again.seconds < best.seconds else best
    return best


GIVES_UP = 1.3
"""The seconds within which one run in a few of a hook that gives up at 1 s has ended, its last Python's exit included.
A hook that gave the Python it starts at 600 ms a second of its own would take 1.6."""


# -- an engine that says nothing ------------------------------------------------------------------------------------------

SILENCES: dict[str, dict[str, Any]] = {"before its go-ahead": {"hold": True},
                                       "after it": {"ahead": lambda ahead: [ahead, 60.0], "every": True}}


@pytest.mark.parametrize("silence", SILENCES)
def test_a_hook_whose_engine_says_nothing_gives_up_at_its_second_and_blames_the_engine(bench, silence):
    # refs: AC-605
    def run() -> Ran:
        with Relay(bench, **SILENCES[silence]) as relay:
            ran = bench.native(*HOOK, stdin=EVENT, started=relay.watch)
        assert relay.asked, "the program did not ask its engine itself"
        assert ran.said == (0, ENGINE_LATE, b""), ran
        return ran

    took = fastest(run, GIVES_UP).seconds
    assert took >= 0.9, f"the hook gave up after {took:.2f} s, before its second"
    assert took < GIVES_UP, f"the hook took {took:.2f} s"


@pytest.mark.parametrize("silence", SILENCES)
@pytest.mark.parametrize("lost", ["0.7", "1.5"])
def test_a_python_that_starts_too_late_still_blames_the_engine_the_hook_waited_for(bench, silence, lost):
    # refs: AC-605
    """The Python handed the prompt at 600 ms reaches its first line past the second, as on a loaded machine: the
    second was spent waiting for the engine, and the line of a slow start would hide it."""
    with Relay(bench, **SILENCES[silence]) as relay:
        ran = bench.native(*HOOK, stdin=EVENT, started=relay.watch, env={"TESSR_TEST_LATE_START": lost})
    assert relay.asked, "the program did not ask its engine itself"
    assert ran.said == (0, ENGINE_LATE, b""), ran


@pytest.mark.parametrize("command, env", [("python -m tessr", {}), ("tessr", {"TESSR_NATIVE": "0"})],
                         ids=["python -m tessr", "handed over at once"])
def test_a_slow_start_is_blamed_only_where_nothing_else_was_waited_for(bench, command, env):
    # refs: AC-605
    ran = BOTH[command](bench, *HOOK, stdin=EVENT, env={"TESSR_TEST_LATE_START": "1.1", **env})
    assert ran.said == (0, SLOW_START, b""), ran


# -- a prompt that never ends ----------------------------------------------------------------------------------------------

UNENDED: dict[str, list[tuple[float, bytes]]] = {
    "nothing of it": [], "half of it": [(0.0, EVENT[:40])], "all of it, its input left open": [(0.0, EVENT)],
    "a little at a time": [(at / 10, b" ") for at in range(30)], "a mebibyte of it": [(0.0, b'{"a": "' + b"x" * 2**20)]}


@pytest.mark.parametrize("command", BOTH)
@pytest.mark.parametrize("given", UNENDED)
def test_a_prompt_that_never_ends_is_named_at_the_hooks_second(bench, command, given):
    # refs: AC-605
    def run() -> Ran:
        ran = fed(bench, command, UNENDED[given], None)
        assert ran.said == (0, PROMPT_LATE, b""), ran
        assert command != "tessr" or not ran.pythons, f"a Python was started that cannot end in time: {ran}"
        return ran

    took = fastest(run, GIVES_UP).seconds
    assert took >= 0.9, f"the hook gave up after {took:.2f} s, before its second"
    assert took < GIVES_UP, f"the hook took {took:.2f} s"


@pytest.mark.parametrize("command", BOTH)
def test_a_prompt_that_never_ends_still_requests_the_engines_start(bench, command):
    # refs: AC-605
    bench.stopped()
    ran = fed(bench, command, [(0.0, EVENT[:40])], None)
    assert ran.said == (0, PROMPT_LATE, b""), ran
    assert _serves(bench), "no engine was started for the next prompt"


def _serves(bench: Bench) -> bool:
    """Whether an engine serves the clone within the time a loaded machine takes to start one."""
    deadline = time.monotonic() + WAIT_SECONDS
    while bench.endpoint() is None or not bench.serving():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.02)
    return True


def met(run: Callable[[], Ran], command: str, said: Sequence[tuple[int, bytes, bytes]]) -> Ran:
    """A run that says one of `said`, else the last. The program has one try. `python -m tessr` has a few: on a loaded
    machine its Python may start after the prompt has ended, and then says, rightly, what a prompt in time is told."""
    for _ in range(1 if command == "tessr" else 8):
        ran = run()
        if ran.said in said:
            break
    return ran


# -- a prompt that ends late -----------------------------------------------------------------------------------------------

LATE_ENDS = (0.7, 0.9)
NO_HINT = {"tessr": b"", "python -m tessr": PROMPT_LATE}
"""What the hook prints for a prompt that ended late and got no hint. After 600 ms no Python can be started in time to
judge the event, so the program is silent; Python's hook, which judges it, says that it came late."""


@pytest.mark.parametrize("ends", LATE_ENDS)
@pytest.mark.parametrize("command", BOTH)
def test_a_prompt_that_ends_late_gives_its_hint_or_what_a_late_prompt_gives(bench, command, ends):
    # refs: AC-605
    """Never the line of a slow start, of a late engine or of one that starts."""
    hint = bench.python(*HOOK, stdin=EVENT, env=UNHURRIED)
    nothing = bench.python(*HOOK, stdin=NO_ITEM, env=UNHURRIED)
    assert b"DEC-1" in hint.out and nothing.said == (0, b"", b""), (hint, nothing)
    for event, whole in ((EVENT, hint), (NO_ITEM, nothing)):
        said = (whole.said, (0, NO_HINT[command], b""))
        ran = met(lambda event=event: fed(bench, command, [(0.0, event[:10]), (ends, event[10:])], ends), command, said)
        assert ran.said in said, ran


def test_the_program_asks_the_engine_for_a_prompt_that_ended_late(bench):
    # refs: AC-605
    """The hint comes in the time left, in one run of a few: a program that gave late prompts up would never print it."""
    hint = bench.python(*HOOK, stdin=EVENT, env=UNHURRIED)
    for _ in range(10):
        ran = fed(bench, "tessr", [(0.65, EVENT)], 0.65)
        assert not ran.pythons and ran.said in (hint.said, (0, b"", b"")), ran
        if ran.said == hint.said:
            return
    raise AssertionError(f"no prompt that ended at 650 ms got its hint: {ran}")


@pytest.mark.parametrize("ends", LATE_ENDS)
@pytest.mark.parametrize("command", BOTH)
def test_a_late_prompt_never_blames_a_silent_engine(bench, command, ends):
    # refs: AC-605
    said = (0, NO_HINT[command], b"")
    with Relay(bench, hold=True) as relay:
        ran = met(lambda: fed(bench, command, [(ends, EVENT)], ends, watch=relay.watch), command, [said])
    assert ran.said == said, ran


def _replaced(installed: Install) -> None:
    """The engine refuses the program whose script was written since."""
    os.utime(installed.program.parent / ".tessr-python")


@pytest.mark.parametrize("fault", ["silent before its go-ahead", "silent after it", "a reply that is cut", "a refusal"])
def test_a_late_prompt_starts_no_python_whatever_the_engine_does(bench, installed, fault):
    # refs: AC-605
    """A Python started past 600 ms would end past the hook's second. Its start is made slow here, so that one the
    program started would be seen in what is printed too."""
    ways: dict[str, dict[str, Any]] = {"silent before its go-ahead": SILENCES["before its go-ahead"],
                                       "silent after it": SILENCES["after it"],
                                       "a reply that is cut": {"answer": lambda answer: [answer[:-3]]}, "a refusal": {}}
    if fault == "a refusal":
        _replaced(installed)
    with Relay(bench, **ways[fault]) as relay:
        ran = fed(bench, "tessr", [(0.7, EVENT)], 0.7, watch=relay.watch, env={"TESSR_TEST_LATE_START": "0.5"})
    assert relay.asked, "the program did not ask its engine itself"
    assert ran.said == (0, b"", b"") and not ran.pythons, ran


@pytest.mark.parametrize("command", BOTH)
def test_a_late_prompt_is_blamed_before_an_engine_that_starts(bench, command):
    # refs: AC-605
    """No engine runs: its start is requested, for the next prompt."""
    hint = bench.python(*HOOK, stdin=EVENT, env=UNHURRIED)
    bench.stopped()
    ran = fed(bench, command, [(0.8, EVENT)], 0.8)
    assert ran.said in (hint.said, (0, PROMPT_LATE, b"")), ran
    assert _serves(bench), "no engine was started for the next prompt"


@pytest.mark.parametrize("command", BOTH)
def test_the_hook_of_a_late_prompt_ends_at_its_second(bench, command):
    # refs: AC-605
    """The program is held to the bound of Python's hook, with an engine that says nothing."""
    def run() -> Ran:
        said = (0, NO_HINT[command], b"")
        with Relay(bench, hold=True) as relay:
            ran = met(lambda: fed(bench, command, [(0.8, EVENT)], 0.8, watch=relay.watch), command, [said])
        assert ran.said == said, ran
        return ran

    took = fastest(run, GIVES_UP).seconds
    assert took < GIVES_UP, f"the hook took {took:.2f} s"


@pytest.mark.parametrize("name", NOT_A_PROMPT)
@pytest.mark.parametrize("command", BOTH)
def test_an_event_that_names_no_prompt_prints_nothing_late_or_not_and_starts_no_engine(bench, command, name):
    # refs: AC-605
    """The late line takes the place of an absent answer's line, and there is none for what is no prompt."""
    for ends in (0.0, 0.8):
        assert fed(bench, command, [(ends, NOT_A_PROMPT[name])], ends).said == (0, b"", b""), (name, ends)
    bench.stopped()
    log = bench.runtime / "engine.log"
    log.unlink()
    assert fed(bench, command, [(0.8, NOT_A_PROMPT[name])], 0.8).said == (0, b"", b""), name
    assert not log.exists() and not bench.serving(), f"{name}: an engine was started for no prompt"


def _bare_folder(bench: Bench) -> Path:
    folder = bench.world.root / "no-clone"
    folder.mkdir()
    return folder


def _other_repository(bench: Bench) -> Path:
    folder = _bare_folder(bench)
    bench.world.git(folder, "init", "-q")
    bench.world.clones.append(folder)
    return folder


@pytest.mark.parametrize("place", [_bare_folder, _other_repository], ids=["no clone", "a repository without tessr"])
@pytest.mark.parametrize("command", BOTH)
def test_a_folder_where_the_hook_reads_nothing_gets_no_line_however_the_prompt_ends(bench, command, place):
    # refs: AC-605
    folder = place(bench)
    for ends in (0.0, 0.8, None):
        ran = fed(bench, command, [(ends or 0.0, EVENT)], ends, cwd=folder)
        assert ran.said == (0, b"", b""), (ends, ran)


# -- the whole prompt reaches Python ----------------------------------------------------------------------------------------

def sized(size: int) -> bytes:
    """An event of `size` bytes whose prompt names one address in its first bytes and one in its last."""
    if size < 100:
        return b"7" * size
    head, tail = b'{"prompt": "DEC-1 ', b' DEC-2"}'
    return head + b"x" * (size - len(head) - len(tail)) + tail


HANDED: dict[str, dict[str, Any]] = {
    "before it reads": {"env": {"TESSR_NATIVE": "0"}},
    "after a reply that is cut": {"relay": {"answer": lambda answer: [answer[:-3]]}},
    "after its 600 ms": {"relay": {"ahead": lambda ahead: [30.0]}}}


@pytest.mark.parametrize("way", HANDED)
@pytest.mark.parametrize("size", [1, 64, 65_535, 65_536, 65_537, 2**20])
@pytest.mark.parametrize("pieces", [1, 64])
def test_python_is_given_the_whole_event_whenever_the_hook_hands_over(bench, tmp_path, way, size, pieces):
    # refs: AC-605
    """The bytes that Python reads are the event's, from the first to the last, whatever the program had read of them
    and however they came: 64 pieces come over 200 ms."""
    event, kept = sized(size), tmp_path / "given"
    step = max(1, -(-size // pieces))
    parts = [event[at:at + step] for at in range(0, size, step)]
    given = [(0.2 * at / len(parts), part) for at, part in enumerate(parts)]
    env = {**UNHURRIED, **HANDED[way].get("env", {}), "TESSR_TEST_STDIN": str(kept)}
    expected = bench.python(*HOOK, stdin=event, env=UNHURRIED)
    assert size < 100 or b"DEC-1" in expected.out, expected
    if "relay" not in HANDED[way]:
        ran = fed(bench, "tessr", given, given[-1][0], env=env)
    else:
        with Relay(bench, **HANDED[way]["relay"]) as relay:
            ran = fed(bench, "tessr", given, given[-1][0], env=env, watch=relay.watch)
        assert relay.asked or size < 100, "the program did not ask its engine itself"
    assert_alike(ran, expected, f"{size} bytes in {len(parts)} pieces, handed over {way}")
    if size >= 100 or way == "before it reads":
        by_python(ran, f"{size} bytes handed over {way}")
    if ran.pythons:
        read = kept.read_bytes()
        assert read == event, f"Python read {len(read)} bytes of an event of {size}"


def test_a_very_large_event_that_ended_in_time_is_never_called_late(bench, tmp_path):
    # refs: AC-605
    """Over 64 MiB, all there before the hook starts: whoever answers says what Python says, and a Python that answers
    was given every byte. The answer is that of a prompt in time, a hint or an engine's refusal."""
    event, given, kept = sized(2**26 + 1), tmp_path / "event", tmp_path / "given"
    given.write_bytes(event)

    def run(command: str, **env: str) -> Ran:
        with given.open("rb") as stream:
            return BOTH[command](bench, *HOOK, stdin=stream.fileno(), env={**UNHURRIED, **env})

    expected = run("python -m tessr")
    assert expected.out not in (b"", PROMPT_LATE), expected
    ran = run("tessr", TESSR_TEST_STDIN=str(kept))
    assert_alike(ran, expected, f"an event of {len(event)} bytes")
    if ran.pythons:
        assert kept.read_bytes() == event, f"Python read {kept.stat().st_size} bytes of an event of {len(event)}"
