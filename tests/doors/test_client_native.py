"""The native command and its engine when something is wrong between them (ADR-3.2.1.1, AC-605): a reply cut
short, a peer that does not prove its key, an `engine.json` that is not one, an engine that is gone, dies, is silent or
is of another build, a copied clone, and a system that refuses the program what it asks.

One rule holds them all: the program prints only an answer its engine gave whole, and otherwise hands over before it
has written a byte. So whatever goes wrong with the program's own request, the user reads what Python's command prints
over the same clone with nothing wrong; an engine that falls silent once it has the question is the one fault that
the user is told of, after one answer bound. In each test the fault meets the program's own connection alone (`Relay`), or
its own system calls alone (`support/failing.py`); a program that asked nothing itself proves nothing, and fails."""

from __future__ import annotations

import errno
import json
import shutil
import signal
import socket
import subprocess
import sys
import threading
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from support import failing
from support.lazy import stale_pair
from support.native import (BOUND_SECONDS, HOOK, LINUX_X86_64, OTHER_BUILD, SHORT_WAITS, UNHURRIED, Bench, Install, Ran, Relay,
                            Told, assert_alike, by_itself, install, native_wheel, of_another_build, other_source,
                            shown)
from support.world import WAIT_SECONDS, joined, write_endpoint, write_lf

pytestmark = [LINUX_X86_64, pytest.mark.reads_repository]

QUESTION = ("find", "dec", "secretword", "ledger", "--any")
"""A question that says `secretword`, which no peer that has not proved its key may read."""
EVENT = json.dumps({"prompt": "secretword: what does DEC-1 say of the Ledger?"}).encode("utf-8")
SECRET = b"secretword"


@pytest.fixture(scope="module")
def installed(tmp_path_factory) -> Install:
    root = tmp_path_factory.mktemp("native")
    return install(native_wheel(root / "wheel"), root / "venv")


@pytest.fixture(scope="module")
def other(tmp_path_factory) -> Install:
    """Another build of `tessr`, whose briefs say so."""
    root = tmp_path_factory.mktemp("other")
    return install(native_wheel(root / "wheel", other_source(root / "source")), root / "venv")


@pytest.fixture
def bench(world, installed) -> Bench:
    made = Bench(world, installed)
    made.warm()
    return made


# -- a reply that is not whole, or not the engine's -----------------------------------------------------------------

def _split(answer: bytes) -> tuple[bytes, bytes]:
    head, _, body = answer.partition(b"\r\n\r\n")
    assert body, f"the engine's answer has no body: {answer[:300]!r}"
    return head + b"\r\n\r\n", body


def _header(name: bytes, value: bytes | None, twice: bool = False) -> Callable[[bytes], list[Told]]:
    """The answer with its header `name` given `value`, removed when None, or, `twice`, stated a second time so."""
    def change(answer: bytes) -> list[Told]:
        head, body = _split(answer)
        lines = head[:-4].split(b"\r\n")
        at = [i for i, line in enumerate(lines) if line.lower().startswith(name.lower() + b":")]
        assert len(at) == 1, (name, head)
        stated = [] if value is None else [name + b": " + value]
        lines[at[0]:at[0] + 1] = [lines[at[0]], *stated] if twice else stated
        return [b"\r\n".join(lines) + b"\r\n\r\n" + body]
    return change


def _proof(change: Callable[[bytes], bytes]) -> Callable[[bytes], list[Told]]:
    def changed(answer: bytes) -> list[Told]:
        line = next(line for line in answer.split(b"\r\n") if line.lower().startswith(b"x-tessera-proof:"))
        name, _, proof = line.partition(b": ")
        return [answer.replace(line, name + b": " + change(proof), 1)]
    return changed


def _last_digit(proof: bytes) -> bytes:
    return proof[:-1] + (b"0" if proof[-1:] != b"0" else b"1")


def _more(answer: bytes) -> bytes:
    return str(len(_split(answer)[1]) + 1).encode()


BROKEN: dict[str, Callable[[bytes], list[Told]]] = {
    "no byte of it": lambda answer: [b""],
    "cut in its status line": lambda answer: [answer[:9]],
    "cut in its headers": lambda answer: [answer[:len(_split(answer)[0]) // 2]],
    "cut before its body": lambda answer: [_split(answer)[0]],
    "cut in the middle of its body": lambda answer: [_split(answer)[0] + _split(answer)[1][:len(_split(answer)[1]) // 2]],
    "cut before its last byte": lambda answer: [answer[:-1]],
    "reset before its last byte": lambda answer: [answer[:-1], None],
    "longer than its bytes": lambda answer: _header(b"Content-Length", _more(answer))(answer),
    "of a length no memory holds": _header(b"Content-Length", b"100000000000000000"),
    "of its length and 2 to the 64th": lambda answer: _header(b"Content-Length", b"%d" % (
        len(_split(answer)[1]) + 2**64))(answer),
    "of a length below zero": _header(b"Content-Length", b"-1"),
    "of a length that is no number": _header(b"Content-Length", b"many"),
    "with no length": _header(b"Content-Length", None),
    "with two lengths": _header(b"Content-Length", b"1", twice=True),
    "with no proof": _header(b"X-Tessera-Proof", None),
    "with another proof": _proof(_last_digit),
    "with half a proof": _proof(lambda proof: proof[:32]),
    "with an empty proof": _proof(lambda proof: b""),
    "that says it failed": lambda answer: [answer.replace(b" 200 ", b" 500 ", 1)],
    "that is another protocol": lambda answer: [b"SSH-2.0-OpenSSH_9.6\r\n\r\n"],
    "with a header that never ends": lambda answer: [answer[:17] + b"X-Long: " + b"a" * 300_000 + b"\r\n" + answer[17:-1]],
}
"""What becomes of the engine's final answer to the program, after which the connection ends."""


@pytest.mark.parametrize("fault", BROKEN)
def test_a_reply_that_is_not_whole_is_never_printed(bench, fault):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    assert expected.code == 0 and expected.out, expected
    with Relay(bench, answer=BROKEN[fault], bound=BOUND_SECONDS) as relay:
        ran = bench.native(*QUESTION, started=relay.watch)
    assert_alike(ran, expected, f"a reply {fault}")
    assert relay.asked, f"a reply {fault}: the program did not ask its engine itself, so nothing was broken"
    assert ran.pythons, f"a reply {fault}: printed by the program, with no Python run"
    left = {name: to for name, to in ran.pythons[0]["fds"].items() if int(name) > 2}
    assert not left, f"a reply {fault}: Python was handed the program's own descriptors {left}"


@pytest.mark.parametrize("fault", ["no byte of it", "cut before its last byte", "with another proof",
                                   "of a length no memory holds"])
def test_a_prompt_whose_reply_is_not_whole_is_read_again_by_python(bench, fault):
    # refs: AC-605
    """The program has read the hook's standard input by then: Python reads the same event."""
    expected = bench.python(*HOOK, stdin=EVENT, env=UNHURRIED)
    assert expected.code == 0 and b"DEC-1" in expected.out, expected
    with Relay(bench, answer=BROKEN[fault], bound=BOUND_SECONDS) as relay:
        ran = bench.native(*HOOK, stdin=EVENT, env=UNHURRIED, started=relay.watch)
    assert_alike(ran, expected, f"a hint {fault}")
    assert relay.asked, f"a hint {fault}: the program did not ask its engine itself, so nothing was broken"


SILENCES: dict[str, dict[str, Any]] = {
    "after its go-ahead": {"ahead": lambda ahead: [ahead, 60.0]},
    "after an interim answer": {"answer": lambda answer: [_after_interims(answer)[0], 60.0]},
    "within its answer's head": {"answer": lambda answer: [answer[:40], 60.0]},
    "before its answer's last byte": {"answer": lambda answer: [answer[:-1], 60.0]},
}
"""Where an engine that has given its go-ahead falls silent."""


@pytest.mark.slow
@pytest.mark.parametrize("silence", SILENCES)
def test_an_engine_that_falls_silent_once_asked_is_waited_for_one_answer_bound(bench, silence):
    # refs: AC-605
    """The user reads the loss after the one bound that `engine.json` names: the Python that says it asks nothing
    again, or it would wait the bound a second time."""
    bound = 6
    said = []
    for run in (bench.python, bench.native):
        with Relay(bench, bound=bound, every=True, **SILENCES[silence]) as relay:
            said.append(run(*QUESTION, started=relay.watch))
    python, native = said
    assert python.code == 2 and b"error[E-ENGINE-LOST]" in python.err, python
    assert (native.code, native.out) == (2, b"") and b"error[E-ENGINE-LOST]" in native.err, native
    assert native.err.splitlines()[-1] == python.err.splitlines()[-1], (native.err, python.err)
    assert len(relay.asked) == 1, f"the program asked its engine {len(relay.asked)} times"
    assert bound <= native.seconds < 2 * bound, f"the loss was told after {native.seconds:.1f} s for a bound of {bound}"


def _slowly(answer: bytes) -> list[Told]:
    """An interim answer every 2 s, longer in all than the answer bound of a test."""
    interim = _after_interims(answer)[0]
    return [interim, 2.0, interim, 2.0, interim, 2.0, answer]


def test_an_engine_that_says_it_still_works_is_waited_for_past_the_answer_bound(bench):
    # refs: AC-605
    """Each interim answer starts the wait again."""
    expected = bench.python(*QUESTION)
    with Relay(bench, answer=_slowly, bound=4) as relay:
        ran = bench.native(*QUESTION, started=relay.watch)
    assert_alike(ran, expected, "an engine that works for longer than its bound")
    by_itself(ran, "an engine that works for longer than its bound")


def _in_pieces(answer: bytes) -> list[Told]:
    return [answer[at:at + 1] for at in range(400)] + [answer[400:-3], answer[-3:-1], answer[-1:]]


def _after_interims(answer: bytes) -> list[Told]:
    """Two `102 Processing`, each with the engine's proof, then the answer: what a slow read is given."""
    proof = next(line for line in answer.split(b"\r\n") if line.lower().startswith(b"x-tessera-proof:"))
    return [b"HTTP/1.1 102 Processing\r\n" + proof + b"\r\n\r\n"] * 2 + [answer]


@pytest.mark.parametrize("name, told", [("a byte at a time", _in_pieces), ("after interim answers", _after_interims)])
def test_a_whole_reply_is_printed_however_it_arrives(bench, name, told):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    with Relay(bench, answer=told) as relay:
        ran = bench.native(*QUESTION, started=relay.watch)
    assert_alike(ran, expected, f"a reply {name}")
    assert relay.asked, f"a reply {name}: the program did not ask its engine itself"
    by_itself(ran, f"a reply {name}")


UNPROVED: dict[str, Callable[[bytes], list[Told]]] = {
    "without a proof": lambda ahead: [b"HTTP/1.1 100 Continue\r\n\r\n", 1.0],
    "with another proof": lambda ahead: [*_proof(_last_digit)(ahead), 1.0],
    "that never comes": lambda ahead: [BOUND_SECONDS + 5.0],
    "that is a final answer": lambda ahead: [
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{}"],
}


@pytest.mark.parametrize("fault", UNPROVED)
@pytest.mark.parametrize("argv, stdin", [(QUESTION, None), (HOOK, EVENT)], ids=["find", "hook"])
def test_a_peer_that_does_not_prove_the_key_is_sent_no_question_and_believed_in_nothing(bench, fault, argv, stdin):
    # refs: AC-605
    """The go-ahead proves the key before the question is sent: until then the peer is given the request's head, which
    holds a proof, never the key, no word of the question and not the folder it is asked from."""
    folder = bench.clone / "docs/secretfolder"
    folder.mkdir()
    options: dict[str, Any] = {"cwd": folder, **({"stdin": stdin, "env": UNHURRIED} if stdin is not None else {})}
    expected = bench.python(*argv, **options)
    with Relay(bench, ahead=UNPROVED[fault], bound=BOUND_SECONDS) as relay:
        key = relay.held["key"]
        ran = bench.native(*argv, started=relay.watch, **options)
    assert_alike(ran, expected, f"a go-ahead {fault}")
    assert relay.asked, f"a go-ahead {fault}: the program did not ask its engine itself"
    for asked in relay.asked:
        sent = asked.head + bytes(asked.after)
        assert b"secretfolder" not in sent, f"a go-ahead {fault}: the peer was told the folder asked from: {sent!r}"
        assert not asked.after and SECRET not in sent, f"a go-ahead {fault}: the peer was sent {bytes(asked.after)!r}"
        assert key.encode() not in sent and bytes.fromhex(key) not in sent, f"the peer was sent the key: {sent!r}"


def test_a_program_that_took_a_dead_engines_port_reads_nothing_and_is_not_believed(bench):
    # refs: AC-605
    """An engine killed leaves its `engine.json`; another program then listens on its port and answers everything:
    it is given no key and no word of the question, by the program or by the Python it hands over to."""
    expected = bench.python(*QUESTION)
    bench.killed()
    read = bytearray()
    ended = threading.Event()
    errors: list[BaseException] = []

    def squat(listening: socket.socket) -> None:
        while not ended.is_set():
            try:
                client, _ = listening.accept()
            except OSError:
                return
            with client:
                client.settimeout(1.0)
                try:
                    client.sendall(b"HTTP/1.1 100 Continue\r\nX-Tessera-Proof: " + b"0" * 64 + b"\r\n\r\n")
                    client.sendall(b"HTTP/1.1 200 OK\r\nX-Tessera-Proof: " + b"0" * 64 + b"\r\nContent-Length: 2\r\n\r\n{}")
                    while part := client.recv(65536):
                        read.extend(part)
                except OSError:
                    pass
                except BaseException as exc:
                    errors.append(exc)

    with socket.create_server(("127.0.0.1", 0)) as listening:
        held = bench.write_endpoint(port=listening.getsockname()[1])
        thread = threading.Thread(target=squat, args=(listening,), daemon=True)
        thread.start()
        ran = bench.native(*QUESTION)
        ended.set()
        listening.shutdown(socket.SHUT_RDWR)
        joined(thread, "the squatter")
    assert not errors, errors
    assert_alike(ran, expected, "a port that another program took")
    assert SECRET not in read and held["key"].encode() not in read, f"the program on the port read {bytes(read)!r}"
    by_itself(bench.both(*QUESTION), "the engine started again")


# -- an engine.json, or a clone-id, that is not one ------------------------------------------------------------------

def _raw(change: Callable[[dict[str, Any]], str | bytes]) -> Callable[[dict[str, Any]], bytes]:
    def written(held: dict[str, Any]) -> bytes:
        text = change(held)
        return text.encode("utf-8") if isinstance(text, str) else text
    return written


def _with(**changed: Any) -> Callable[[dict[str, Any]], bytes]:
    return _raw(lambda held: json.dumps({**held, **changed}))


def _without(name: str) -> Callable[[dict[str, Any]], bytes]:
    return _raw(lambda held: json.dumps({key: value for key, value in held.items() if key != name}))


SOUND_FILES = {
    "indented": _raw(lambda held: json.dumps(held, indent=3)),
    "in another order": _raw(lambda held: json.dumps(dict(reversed(held.items())))),
    "its names escaped": _raw(lambda held: json.dumps(held).replace('"key"', '"\\u006bey"')),
    "a key inside another object": _raw(lambda held: json.dumps({"was": {"key": "0" * 64, "port": 1}, **held})),
    "a string that shows a key": _raw(lambda held: json.dumps({"note": '"key": "' + "0" * 64 + '"', **held})),
    "stated twice, the last one true": _raw(lambda held: '{"key": "' + "0" * 64 + '", ' + json.dumps(held)[1:]),
    "one field more": _with(more=[1, {"a": None}], text="Größe"),
    "20 KB long": _raw(lambda held: json.dumps({"padding": "p" * 20_000, **held})),
}
"""An `engine.json` that Python reads as the engine wrote it: the answer is the engine's."""
BAD_FILES = {
    "a key that is not hexadecimal": _with(key="g" * 64),
    "a key in capitals": _raw(lambda held: json.dumps({**held, "key": held["key"].upper().replace("0", "A")})),
    "a key one digit short": _raw(lambda held: json.dumps({**held, "key": held["key"][:63]})),
    "a key one digit long": _raw(lambda held: json.dumps({**held, "key": held["key"] + "0"})),
    "an empty key": _with(key=""), "a key that is a number": _with(key=7), "no key": _without("key"),
    "another key": _with(key="0" * 64), "a key of 70 000 digits": _with(key="0" * 70_000),
    "stated twice, the last one false": _raw(lambda held: json.dumps(held)[:-1] + ', "key": "' + "0" * 64 + '"}'),
    "no build": _without("build"), "no answer bound": _without("answer_seconds"),
    "an answer bound of zero": _with(answer_seconds=0), "an answer bound that is true": _with(answer_seconds=True),
    "empty": _raw(lambda held: b""), "cut short": _raw(lambda held: json.dumps(held)[:-20]),
    "a list": _raw(lambda held: json.dumps([held])), "not UTF-8": _raw(lambda held: b"\xff" + json.dumps(held).encode()),
    "NUL bytes": _raw(lambda held: b"\x00" * 400),
}
"""An `engine.json` that names no engine Python can prove: it waits for a true one until its start deadline, then
refuses."""
ANOTHERS_KEY = ("another key", "stated twice, the last one false")


@pytest.mark.parametrize("name", SOUND_FILES)
def test_an_engine_file_written_otherwise_names_the_same_engine(bench, name):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    held = bench.endpoint()
    write_endpoint(bench.runtime / "engine.json", SOUND_FILES[name](held).decode("utf-8"))
    ran = bench.both(*QUESTION, where=f"an engine.json {name}")
    write_endpoint(bench.runtime / "engine.json", json.dumps(held))
    assert_alike(ran, expected, f"an engine.json {name}")
    bench.served(*QUESTION, where=f"the engine's own file, after one {name}")


@pytest.mark.parametrize("name", BAD_FILES)
def test_an_engine_file_that_proves_nothing_is_refused_as_python_refuses_it(bench, name):
    # refs: AC-605
    """The program computes no proof from what is no key, and asks no engine: the port the file names is not even
    connected to, and Python says what is wrong. Two of the files hold a sound key that is another's: their port is
    the engine's own, which refuses it."""
    bench.native(*QUESTION)
    held = bench.endpoint()
    with socket.create_server(("127.0.0.1", 0)) as listening:
        port = held["port"] if name in ANOTHERS_KEY else listening.getsockname()[1]
        (bench.runtime / "engine.json").write_bytes(BAD_FILES[name]({**held, "port": port}))
        ran = [run(*QUESTION, env=SHORT_WAITS) for run in (bench.native, bench.python)]
        listening.setblocking(False)
        with pytest.raises(BlockingIOError):
            listening.accept()
    write_endpoint(bench.runtime / "engine.json", json.dumps(held))
    assert [one.code for one in ran] == [2, 2], (name, ran)
    assert ran[0].out == ran[1].out == b"", (name, ran)
    # How many answers did not prove the key is a count of tries within a time: not compared.
    told = [one.err.split(b"; ")[0].splitlines()[0] for one in ran]
    assert told[0] == told[1] and b"E-ENGINE-UNREACHABLE" in told[0], (name, told)
    bench.served(*QUESTION, where=f"the engine's own file, after {name}")


PORTS = {"another program's port": 1, "port 0": 0, "a port past the last": 70_000, "a port below zero": -1,
         "a port that is a string": "80", "a port that is a fraction": 80.5, "no port": None, "a port of 30 digits": 10**29}


@pytest.mark.parametrize("name", PORTS)
def test_an_engine_file_whose_port_is_wrong_ends_the_command_as_python(bench, name):
    # refs: AC-605
    held = bench.endpoint()
    write_endpoint(bench.runtime / "engine.json", json.dumps({**held, "port": PORTS[name]}))
    ran = [run(*QUESTION, env=SHORT_WAITS) for run in (bench.native, bench.python)]
    write_endpoint(bench.runtime / "engine.json", json.dumps(held))
    last = [one.err.splitlines()[-1:] for one in ran]
    assert (ran[0].code, ran[0].out, last[0]) == (ran[1].code, ran[1].out, last[1]), (name, ran)
    assert ran[0].code != 0, (name, ran)
    bench.served(*QUESTION, where=f"the engine's own file, after {name}")


CLONE_IDS = {"no clone id": None, "an empty one": b"", "one line": b"0" * 32 + b"\n", "not hexadecimal": b"z" * 32 + b"\n1 1\n",
             "another place's": b"0" * 32 + b"\n1 1\n", "one that never ends": b"0" * 100_000}


@pytest.mark.parametrize("name", CLONE_IDS)
def test_a_clone_id_that_is_not_the_clones_is_drawn_again_by_python(bench, name):
    # refs: AC-605
    """The engine proves the id it recorded; the clone's file no longer holds it, so Python draws one, replaces the
    engine when none proves it, and answers."""
    expected = bench.python(*QUESTION)
    path = bench.runtime / "clone-id"
    said = []
    for run in (bench.python, bench.native):
        path.unlink(missing_ok=True)
        if CLONE_IDS[name] is not None:
            path.write_bytes(CLONE_IDS[name])
        said.append(run(*QUESTION, env=SHORT_WAITS))
        if bench.serving():
            bench.killed()
        bench.warm()
    assert (said[1].code, said[1].out) == (said[0].code, said[0].out), (name, said)
    assert said[1].code != 0 or said[1].out == expected.out, (name, said)
    bench.served(*QUESTION, where=f"the clone's own id, after {name}")


@pytest.mark.parametrize("name", ["engine.json", "engine.lock", "clone-id"])
def test_a_directory_in_place_of_a_file_ends_the_command_as_python(bench, name):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    bench.stopped()
    path = bench.runtime / name
    path.unlink(missing_ok=True)
    said = []
    for run in (bench.native, bench.python):
        path.mkdir()
        said.append(run(*QUESTION, env=SHORT_WAITS))
        path.rmdir()
        if bench.serving():
            bench.stopped()
        path.unlink(missing_ok=True)
    native, python = said
    assert (native.code, native.out) == (python.code, python.out), said
    assert [line for line in native.err.splitlines() if line.startswith(b"tessr")] == [
        line for line in python.err.splitlines() if line.startswith(b"tessr")], said
    assert_alike(bench.python(*QUESTION), expected, f"the file {name} again")
    bench.served(*QUESTION, where=f"the file {name} again")


# -- no engine, a dead one, a silent one ----------------------------------------------------------------------------

def test_a_command_with_no_engine_starts_one_and_the_next_is_served_by_the_program(bench):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    bench.stopped()
    assert_alike(bench.native(*QUESTION), expected, "no engine running")
    assert bench.serving(), "the command left no engine"
    by_itself(bench.both(*QUESTION), "the engine it started")


def test_an_engine_that_was_killed_is_replaced(bench):
    # refs: AC-605
    expected = bench.python(*QUESTION)
    bench.killed()
    assert_alike(bench.native(*QUESTION), expected, "an engine killed before the question")
    by_itself(bench.both(*QUESTION), "the engine started in its place")


@pytest.mark.parametrize("argv, stdin", [(QUESTION, None), (HOOK, EVENT)], ids=["find", "hook"])
def test_an_engine_that_dies_during_its_answer_is_replaced(bench, argv, stdin):
    # refs: AC-605
    options: dict[str, Any] = {"stdin": stdin, "env": UNHURRIED} if stdin is not None else {}
    expected = bench.python(*argv, **options)

    def dies(answer: bytes) -> list[Told]:
        bench.killed()
        return [answer[:-10], None]

    with Relay(bench, answer=dies) as relay:
        ran = bench.native(*argv, started=relay.watch, **options)
    assert relay.asked, "the program did not ask its engine itself, so the engine did not die under it"
    assert_alike(ran, expected, "an engine that died during its answer")
    if stdin is None:
        by_itself(bench.both(*argv), "the engine started in its place")
    else:
        bench.hooked(stdin, "the engine started in its place")


def _connected(bench: Bench, **options: Any) -> tuple[Ran, Ran, Relay]:
    """`QUESTION` asked by Python, then by the program, of an engine that gives no go-ahead."""
    with Relay(bench, hold=True, **options) as relay:
        python = bench.python(*QUESTION)
    with Relay(bench, hold=True, **options) as relay:
        native = bench.native(*QUESTION, started=relay.watch)
    return python, native, relay


@pytest.mark.slow
def test_an_engine_that_gives_no_go_ahead_ends_the_command_as_python_2_s_later_at_most(bench):
    # refs: AC-605
    """Python waits its answer bound, 8 s here. The program looks for 2 s and hands over: a program that waited the
    bound itself would end the command after 16 s."""
    python, native, relay = _connected(bench, bound=8)
    assert python.code == 2 and b"error[E-ENGINE-LOST]" in python.err, python
    assert_alike(native, python, "an engine that gives no go-ahead")
    assert relay.asked, "the program did not ask its engine itself"
    late = native.seconds - python.seconds
    assert late < 2 + 2, f"{late:.1f} s later than Python, a loaded machine's 2 s for its start included"


@pytest.mark.parametrize("silent", [{"hold": True}, {"ahead": lambda ahead: [ahead, 30.0], "every": True}],
                         ids=["before the go-ahead", "after it"])
@pytest.mark.parametrize("argv, stdin, code", [(QUESTION, None, -signal.SIGINT), (("brief", "DEC-1"), None, -signal.SIGINT),
                                               (HOOK, EVENT, 0)], ids=["find", "brief", "hook"])
def test_an_interrupt_ends_the_command_by_the_signal_and_prints_nothing(bench, tmp_path, argv, stdin, code, silent):
    # refs: AC-605
    """Ctrl-C while the engine works: `find` ends by the signal, as a shell reads it, and nothing is printed; the hook,
    which never blocks a prompt, exits 0 and prints nothing."""
    (tmp_path / "event.json").write_bytes(stdin or b"")
    before = ("sh", "-c", f'exec env --default-signal=INT "$@" < "{tmp_path}/event.json"', "sh")
    for run in (bench.python, bench.native):
        with Relay(bench, **silent) as relay:
            def interrupt(process: subprocess.Popen) -> None:
                relay.watch(process)
                assert relay.silent.wait(WAIT_SECONDS), "no request reached the engine"
                process.send_signal(signal.SIGINT)

            ran = run(*argv, started=interrupt, before=before, env=UNHURRIED)
        assert ran.said == (code, b"", b""), ran
    assert relay.asked, "the program did not ask its engine itself, so it was not interrupted there"
    bench.served(*QUESTION, where="a question after the interrupt")


# -- another build, another clone -------------------------------------------------------------------------------------

def test_two_versions_installed_each_answer_with_their_own_build(world, bench, other):
    # refs: AC-605
    """Whichever engine serves the clone, each `tessr` prints its own build's text, and leaves an engine of its own."""
    theirs = Bench(world, other, bench.clone)
    ours = bench.python("brief", "DEC-1")
    their_own = theirs.python("brief", "DEC-1")
    assert OTHER_BUILD.encode() in their_own.out and OTHER_BUILD.encode() not in ours.out, (ours, their_own)
    for _ in range(2):
        assert_alike(bench.native("brief", "DEC-1"), ours, "an engine of the other build serving")
        by_itself(bench.native("brief", "DEC-1"), "an engine of its own build serving")
        assert_alike(theirs.native("brief", "DEC-1"), their_own, "an engine of the first build serving")
        by_itself(theirs.native("brief", "DEC-1"), "an engine of the other build's own serving")


def own_copy(tmp_path: Path) -> Install:
    """An install of its own, whose files the test may change."""
    return install(native_wheel(tmp_path / "wheel"), tmp_path / "venv")


def test_a_program_of_another_build_in_this_install_never_asks_that_builds_engine(world, bench, other, tmp_path):
    # refs: AC-605
    """The program of one build beside the package of another, as a half-done upgrade leaves it: the package is what is
    installed, so its text is the answer even while the program's own build serves the clone."""
    mixed = own_copy(tmp_path)
    if other.program.read_bytes()[:2] != b"#!":  # a script names the interpreter of its own install
        shutil.copy(other.program, mixed.program)
    theirs, here = Bench(world, other, bench.clone), Bench(world, mixed, bench.clone)
    bench.stopped()  # it is of the mixed package's build too, and would serve it, from an install that is whole
    expected = here.python("brief", "DEC-1")
    assert_alike(here.native("brief", "DEC-1"), expected, "its own build's engine serving")
    status = json.loads(here.native("system", "engine", "status", "--json").out)["in_python"]
    theirs.named()
    assert_alike(here.native("brief", "DEC-1"), expected, "the program's build serving, not the package's")
    assert status.get("command") == "built for another tessr", f"the status names the command: {status.get('command')}"


def test_a_package_changed_on_disk_answers_with_its_new_text(world, bench, tmp_path):
    # refs: AC-605
    """A module of the installed package edited in place while an engine of the old one serves."""
    own = Bench(world, own_copy(tmp_path), bench.clone)
    before = own.both("brief", "DEC-1")
    cli = own.installed.package / "doors/cli.py"
    text = cli.read_text("utf-8")
    write_lf(cli, of_another_build(text))
    ran = own.native("brief", "DEC-1")
    assert OTHER_BUILD.encode() in ran.out, f"the old text after the package changed: {ran}"
    assert_alike(ran, own.python("brief", "DEC-1"), "a package changed on disk")
    write_lf(cli, text)
    assert_alike(own.native("brief", "DEC-1"), before, "the package as it was")
    own.served("brief", "DEC-1", where="the package as it was, its engine serving")


@pytest.mark.parametrize("argv, stdin", [(QUESTION, None), (HOOK, EVENT)], ids=["find", "hook"])
def test_a_served_read_opens_no_file_of_the_package(bench, tmp_path, argv, stdin):
    # refs: AC-605
    """What the program names in its calls: the engine proves its package, so the program needs no file of it."""
    record = tmp_path / "calls.json"
    options: dict[str, Any] = {"stdin": stdin, "env": UNHURRIED} if stdin is not None else {}
    for _ in range(10):  # the hook hands over an answer that takes a loaded machine 600 ms
        ran = bench.run([sys.executable, "-I", failing.__file__, str(record), "-1", "0", bench.installed.program], argv,
                        **options)
        if not ran.pythons:
            break
    by_itself(ran, "a read whose calls are recorded")
    paths = json.loads(record.read_bytes())["paths"]
    assert any(path.endswith("engine.json") for path in paths), f"the record misses the engine's file: {paths}"
    package = bench.installed.package
    named = [path for path in paths if "site-packages" in path or path.startswith(str(package))]
    assert not named, f"the program named {named}"


def test_a_copied_clone_is_answered_by_an_engine_of_its_own(world, bench):
    # refs: AC-605
    """`cp -r` of a clone carries its `engine.json`: the original's engine would answer with the original's text."""
    original = bench.both("brief", "DEC-1")
    copy = world.root / "copy"
    shutil.copytree(bench.clone, copy, symlinks=True)
    world.clones.append(copy)
    write_lf(copy / "docs/dec/DEC-1.md", "# DEC-1 — The copy's own title\n\nThe copy's own text.\n")
    in_copy = Bench(world, bench.installed, copy)
    ran = in_copy.native("brief", "DEC-1")
    assert b"The copy's own title" in ran.out, f"the copy was answered with the original's text: {ran}"
    assert_alike(ran, in_copy.python("brief", "DEC-1"), "a copied clone")
    assert_alike(bench.native("brief", "DEC-1"), original, "the original after its copy")
    by_itself(in_copy.native("brief", "DEC-1"), "the copy's own engine serving")
    in_copy.stopped()


def test_a_clone_moved_while_its_engine_runs_is_answered_where_it_stands(world, bench):
    # refs: AC-605
    expected = bench.both("find", "dec", "ledger")
    moved = world.root / "moved"
    bench.clone.rename(moved)
    bench.clone = moved
    world.clones.append(moved)
    write_lf(moved / "docs/dec/DEC-3.md", "# DEC-3 — Ledger format, once moved\n\nOne ledger line per row.\n")
    ran = bench.native("find", "dec", "ledger")
    assert b"once moved" in ran.out and ran.code == expected.code, ran
    assert_alike(ran, bench.python("find", "dec", "ledger"), "a clone moved")
    by_itself(bench.native("find", "dec", "ledger"), "the engine of the clone where it stands")


def test_a_write_that_ended_before_the_question_is_in_the_answer(bench):
    # refs: AC-605
    for turn in range(5):
        write_lf(bench.clone / "docs/dec/DEC-3.md", f"# DEC-3 — Title of turn{turn}\n\nThe ledger, turn{turn}.\n")
        ran = bench.native("find", "dec", f"turn{turn}")
        assert f"turn{turn}".encode() in ran.out and ran.code == 0, ran
        by_itself(ran, f"the question after write {turn}")


def test_a_brief_that_fetches_answers_as_python_and_fetches_once(world, installed):
    # refs: AC-605
    """An Address past the counter the clone knows is looked for on the remote: one clone asks by Python, its twin by
    the program."""
    remote, _, clones = stale_pair(world, "by-python", "by-program")
    said = []
    for clone, command in zip(clones, (Bench.python, Bench.native)):
        bench = Bench(world, installed, clone)
        bench.stopped()  # the engine that converged the clone is of the tree under test, another install
        with remote.count() as fetched:
            said.append(command(bench, "brief", "DEC-3"))
        assert fetched == [1], (clone.name, fetched, said[-1])
    assert said[0].code == 0 and b"DEC-3" in said[0].out, said[0]
    assert_alike(said[1], said[0], "a brief that fetches")
    by_itself(bench.both("brief", "DEC-3"), "the same brief once fetched")


# -- a system that refuses ---------------------------------------------------------------------------------------------

REFUSALS = {0: errno.EIO, 1: errno.EIO, 2: errno.EMFILE, 9: errno.ENOMEM, 10: errno.ENOMEM, 12: errno.ENOMEM,
            22: errno.EMFILE, 23: errno.ENOMEM, 25: errno.ENOMEM, 41: errno.EMFILE, 42: errno.ECONNREFUSED,
            44: errno.ECONNRESET, 45: errno.ECONNRESET, 79: errno.ENOENT, 257: errno.EMFILE, 318: errno.ENOSYS,
            319: errno.EMFILE}
"""The error each call is refused with, by its number on x86-64: the one a full process or a broken peer brings. Any
other call is refused `ENOMEM`."""
NEVER_REFUSED = {3, 11, 15, 59, 60, 201, 228, 231, 322}
"""`close`, `munmap`, a handler's return, the exits and the clocks, whose refusal the system never gives a sound program; and `exec`,
whose refusal leaves no Python to hand over to."""
WRITES = {1, 20}


def chosen(calls: list[int]) -> list[int]:
    """The calls to refuse: of each kind, the first two, the middle one and the last."""
    places = defaultdict(list)
    for at, number in enumerate(calls):
        if number not in NEVER_REFUSED:
            places[number].append(at)
    return sorted({at for found in places.values()
                   for at in (*found[:2], found[len(found) // 2], found[-1])})


@pytest.mark.parametrize("argv, stdin", [(QUESTION, None), (HOOK, EVENT)], ids=["find", "hook"])
def test_a_call_the_system_refuses_changes_no_byte_of_the_answer(bench, tmp_path, argv, stdin):
    # refs: AC-605
    """Out of memory, of descriptors, of anything the program asks of the system, at each kind of call it makes: it
    hands over, and never crashes, hangs or prints half an answer."""
    options: dict[str, Any] = {"stdin": stdin, "env": UNHURRIED} if stdin is not None else {}
    expected = bench.python(*argv, **options)
    bench.write_endpoint(answer_seconds=BOUND_SECONDS)
    record = tmp_path / "calls.json"

    def run(index: int, error: int) -> tuple[Ran, list[int]]:
        ran = bench.run([sys.executable, "-I", failing.__file__, str(record), str(index), str(error),
                         bench.installed.program], argv, **options)
        return ran, json.loads(record.read_bytes())["calls"]

    for _ in range(10):  # the hook hands over an answer that takes a loaded machine 600 ms
        whole, calls = run(-1, 0)
        if not whole.pythons:
            break
    assert_alike(whole, expected, "with nothing refused")
    assert not whole.pythons, (
        f"the program made {len(calls)} calls and handed over with nothing refused")
    told = []
    for index in chosen(calls):
        number = calls[index]
        if number in WRITES and index > max(at for at, one in enumerate(calls) if one in (0, 45)):
            continue  # the answer itself being written: what a full disk brings is another test's
        ran, made = run(index, REFUSALS.get(number, errno.ENOMEM))
        if ran.said != expected.said:
            told.append(f"call {index} of {len(calls)}, number {number}: exit {ran.code}, {len(ran.out)} bytes, "
                        f"{ran.err[-200:]!r}")
    assert not told, f"{len(told)} refused calls changed the answer of tessr {shown(argv)}:\n" + "\n".join(told)


@pytest.mark.parametrize("limit", ["ulimit -n 12", "ulimit -s 256", "ulimit -c 0; ulimit -v 400000"])
def test_a_limit_that_leaves_python_room_leaves_the_program_room(bench, limit):
    # refs: AC-605
    """The limits a container or a cautious user sets."""
    said = [bench.run(["sh"], ["-c", f'{limit}; exec "$@"', "sh", *command, *QUESTION]) for command in (
        [str(bench.installed.program)], [str(bench.installed.python), "-m", "tessr"])]
    assert said[1].code == 0, f"Python itself has no room under {limit}: {said[1]}"
    assert_alike(said[0], said[1], limit)
    by_itself(said[0], limit)
