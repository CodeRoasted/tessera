"""Which native command an engine serves (ADR-3.2.1.1, AC-605): the program whose own Python was last seen to run the
engine's own package, and no other. Everything else is Python's to answer, so a user with two installs, a replaced
script or a second package over the first reads what `python -m tessr` prints, and at most waits longer for it.

Python's bytes, of the install asked, are the expected ones. Which of the two answered is read from outside
(`support.native`); the text of an edited package says that it is that package's."""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest

from support.native import (HOOK, LINUX_X86_64, OTHER_BUILD, UNHURRIED, Bench, Cover, Install, Ran, Relay, assert_alike,
                            by_itself, by_python, install, native_wheel)
from support.world import WAIT_SECONDS, joined

pytestmark = [LINUX_X86_64, pytest.mark.reads_repository]

READS = (("brief", "DEC-1"), ("find", "dec", "ledger", "--json"))
STATUS = ("system", "engine", "status", "--json")


@pytest.fixture(scope="module")
def wheel(tmp_path_factory) -> Path:
    return native_wheel(tmp_path_factory.mktemp("wheel"))


@pytest.fixture(scope="module")
def installed(wheel, tmp_path_factory) -> Install:
    return install(wheel, tmp_path_factory.mktemp("native") / "venv")


@pytest.fixture(scope="module")
def second(wheel, tmp_path_factory) -> Install:
    """The same wheel installed once more: another program and another package, of one build."""
    return install(wheel, tmp_path_factory.mktemp("second") / "venv")


@pytest.fixture
def bench(world, installed) -> Bench:
    made = Bench(world, installed)
    made.warm()
    return made


def own(world, wheel: Path, bench: Bench, tmp_path: Path) -> Bench:
    """An install whose files a test may change, over the same clone, its engine serving."""
    made = Bench(world, install(wheel, tmp_path / "venv"), bench.clone)
    bench.stopped()
    made.warm()
    return made


def pid(bench: Bench) -> int:
    held = bench.endpoint()
    assert held is not None and bench.serving(), "no engine serves the clone"
    return held["pid"]


# -- one install at a time --------------------------------------------------------------------------------------------

def test_a_command_handed_over_opens_the_way_for_the_next_read(bench):
    # refs: AC-605
    """Whichever engine is there, one that `python -m tessr` started included: the first read may hand over, and what it
    handed over to has told the engine."""
    for start in (bench.python, bench.native):
        bench.stopped()
        assert start("brief", "DEC-1").code == 0
        bench.both("brief", "DEC-1", where="the first read of the program")
        for argv in READS:
            by_itself(bench.both(*argv), "a read after the first")


def test_a_second_install_of_the_build_is_answered_by_its_python_and_the_first_is_still_served(world, bench, second):
    # refs: AC-605
    """An engine serves one install. The second one's reads are right, its engine is not replaced under the first, and
    the status says why its command runs in Python."""
    beside = Bench(world, second, bench.clone)
    engine = pid(bench)
    for _ in range(2):
        for argv in READS:
            by_python(beside.both(*argv, where="the second install"), "the second install")
            by_itself(bench.both(*argv, where="the first install"), "the first install, the second one used beside it")
    event = json.dumps({"prompt": "what does DEC-1 say?"}).encode()
    by_python(beside.both(*HOOK, stdin=event, env=UNHURRIED), "the second install's hook")
    beside.named()
    by_python(beside.native("brief", "DEC-1"), "the second install, after another command of its own")
    assert pid(bench) == engine, "the second install replaced the first one's engine"
    told = json.loads(beside.native(*STATUS).out)
    assert told["in_python"].get("command") == "another install's engine serves this clone", told
    assert told["package"] == Path(os.path.realpath(bench.installed.package)).as_posix(), told
    assert "command" not in json.loads(bench.native(*STATUS).out)["in_python"]


def test_the_second_install_is_served_once_it_starts_the_engine(world, bench, second):
    # refs: AC-605
    """What the guide tells a user to run: a stop, then a command of the install to serve."""
    beside = Bench(world, second, bench.clone)
    beside.stopped()
    beside.named()
    for argv in READS:
        by_itself(beside.both(*argv), "the second install, by the engine it started")
        by_python(bench.both(*argv), "the first install, the second one's engine serving")
    beside.stopped()


def test_an_engine_that_python_dash_m_of_another_install_started_serves_no_program_of_this_one(world, bench, second):
    # refs: AC-605
    bench.stopped()
    assert Bench(world, second, bench.clone).python("brief", "DEC-1").code == 0
    engine = pid(bench)
    for argv in (*READS, *READS):
        by_python(bench.both(*argv), "the engine of another install, of the same build")
    assert pid(bench) == engine
    bench.stopped()


def _written_again(script: Path) -> None:
    script.write_bytes(script.read_bytes())


def _replaced(script: Path) -> None:
    copy = script.with_name("copy")
    shutil.copy2(script, copy)
    os.replace(copy, script)


@pytest.mark.parametrize("change", [_replaced, _written_again], ids=["replaced", "written again"])
def test_a_script_that_was_replaced_is_asked_before_the_program_is_served_again(world, wheel, bench, tmp_path, change):
    # refs: AC-605
    """An installer that writes `.tessr-python` again may have given it another Python: its next command says which."""
    mine = own(world, wheel, bench, tmp_path)
    by_itself(mine.both("brief", "DEC-1"), "before the script changed")
    script = mine.installed.program.parent / ".tessr-python"
    assert script.exists(), f"no script stands beside the program: {sorted(os.listdir(script.parent))}"
    change(script)
    by_python(mine.both("brief", "DEC-1"), "the first read after the script changed")
    by_itself(mine.both("brief", "DEC-1"), "the read after it")
    mine.stopped()


# -- another package over the installed one ------------------------------------------------------------------------------

@pytest.fixture
def covered(world, wheel, bench, tmp_path) -> Iterator[tuple[Bench, Cover]]:
    mine = own(world, wheel, bench, tmp_path)
    yield mine, Cover(mine.installed, tmp_path)
    mine.stopped()


def test_a_package_that_hides_the_installed_one_ends_the_service_at_the_first_python_command(covered):
    # refs: AC-605
    """The two are of one build, so the engine that served the program goes on running, and no longer serves it: the
    program's Python now runs the other package. Uncovered, the program is served again after one command."""
    mine, cover = covered
    engine = pid(mine)
    for _ in range(2):
        by_itself(mine.both("brief", "DEC-1"), "its own package first")
        cover.on()
        mine.named()
        for argv in (*READS, *READS):
            by_python(mine.both(*argv), "the installed package hidden")
        assert pid(mine) == engine, "a package of the same build replaced the engine"
        cover.off()
        mine.named()
        for argv in READS:
            by_itself(mine.both(*argv), "the installed package uncovered")


def test_a_package_of_another_build_that_hides_the_installed_one_answers_after_one_command(covered):
    # refs: AC-605
    mine, cover = covered
    before = mine.both("brief", "DEC-1")
    cover.edited()
    cover.on()
    first = mine.native("brief", "DEC-1")
    mine.named()
    python = mine.python("brief", "DEC-1")
    assert OTHER_BUILD.encode() in python.out, python
    assert first.said in (before.said, python.said), f"the answer of neither package: {first}"
    for _ in range(3):
        assert_alike(mine.native("brief", "DEC-1"), python, "the hiding package's text")
    cover.off()
    mine.named()
    assert_alike(mine.native("brief", "DEC-1"), before, "the installed package uncovered")
    by_itself(mine.native("brief", "DEC-1"), "the installed package uncovered")


def test_two_packages_that_take_turns_behind_one_program_each_answer_with_their_own_text(covered):
    # refs: AC-605
    """The second is edited after the first turn. A read before Python has run may still be the last package's named;
    one after it is the current one's."""
    mine, cover = covered
    last = mine.python("brief", "DEC-1")
    texts = set()
    for turn in range(3):
        for change in (cover.on, cover.off):
            change()
            if turn == 1 and change == cover.on:
                cover.edited()
            current = mine.python("brief", "DEC-1")
            early = mine.native("brief", "DEC-1")
            assert early.said in (last.said, current.said), f"turn {turn}, a text of neither package: {early}"
            mine.named()
            for _ in range(3):
                assert_alike(mine.native("brief", "DEC-1"), current, f"turn {turn}, once its Python has run")
            last = current
            texts.add(current.out)
    assert len(texts) == 2, "the two packages answered with one text: nothing told them apart"


def test_a_command_older_than_the_hiding_package_is_answered_and_the_next_command_ends_what_it_reopened(covered, tmp_path):
    # refs: AC-605
    """A Python that imported the installed package waits; the package is hidden, and a command of the hiding one is
    answered; then the first reaches the engine, and names the installed package. Whatever the program answers
    meanwhile is one of the two packages' whole answers, and the next Python command settles which."""
    mine, cover = covered
    installed_text = mine.both("brief", "DEC-1")
    gate = tmp_path / "gate"
    told: list[Ran] = []
    older = threading.Thread(target=lambda: told.append(mine.native("status", env={"TESSR_TEST_HOLD": str(gate)})))
    older.start()
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while not Path(f"{gate}.reached").exists():
            assert time.monotonic() < deadline, "the older command never imported its package"
            time.sleep(0.01)
        cover.on()
        mine.named()
        by_python(mine.both("brief", "DEC-1"), "the installed package hidden")
    finally:
        gate.touch()
        joined(older, "the older command")
    assert told[0].code == 0, told[0]
    cover.edited()
    meanwhile = mine.native("brief", "DEC-1")
    mine.named()
    python = mine.python("brief", "DEC-1")
    assert OTHER_BUILD.encode() in python.out, python
    assert meanwhile.said in (installed_text.said, python.said), f"the answer of neither package: {meanwhile}"
    for _ in range(2):
        assert_alike(mine.native("brief", "DEC-1"), python, "after the next command of the hiding package")


# -- what a client tells the engine --------------------------------------------------------------------------------------

def headers(head: bytes) -> dict[str, str]:
    lines = head.decode("ascii").split("\r\n")[1:]
    return {name.strip().lower(): value.strip() for name, _, value in (line.partition(":") for line in lines if line)}


def named_in(heads: list[bytes]) -> set[tuple[str | None, str | None]]:
    """The program and the package that each request of a Python named (UGD-21.2)."""
    assert heads, "no request reached the engine"
    return {(told.get("x-tessera-program"), told.get("x-tessera-package")) for told in map(headers, heads)}


def encoded(path: Path) -> str:
    return quote(os.fsencode(os.path.realpath(path)), safe="/")


def test_a_command_that_the_program_hands_over_names_the_program_and_its_package(bench):
    # refs: AC-605
    with Relay(bench) as relay:
        assert bench.native("status", started=relay.watch).code == 0
        assert named_in(relay.heads) == {(encoded(bench.installed.program), encoded(bench.installed.package))}
        relay.heads.clear()
        assert bench.python("status").code == 0
        assert named_in(relay.heads) == {(None, None)}, "python -m tessr names a program that did not start it"


WITHHELD = {"another git setting": {"GIT_CEILING_DIRECTORIES": "/"}, "a git to come": {"GIT_NOT_YET_NAMED": "1"},
            "a Python setting": {"PYTHONWARNINGS": "ignore"}, "TESSR_NATIVE=0": {"TESSR_NATIVE": "0"},
            "TESSR_NATIVE without command": {"TESSR_NATIVE": "search,hint"}}


@pytest.mark.parametrize("name", WITHHELD)
@pytest.mark.parametrize("argv", [("status",), ("brief", "DEC-1")], ids=lambda argv: argv[0])
def test_a_variable_that_hands_over_is_no_word_on_the_programs_package(bench, argv, name):
    # refs: AC-605
    """Such a variable may give this one Python another package: the command names neither, and the program is still
    served after it."""
    with Relay(bench) as relay:
        assert bench.native(*argv, env=WITHHELD[name], started=relay.watch).code == 0
    assert named_in(relay.heads) == {(None, None)}, name
    by_itself(bench.both("brief", "DEC-1"), f"a read after a command with {name}")


def test_a_harmless_variable_withholds_nothing(bench):
    # refs: AC-605
    with Relay(bench) as relay:
        env = {"GIT_EDITOR": "true", "PYTHONUNBUFFERED": "1", "TESSR_NATIVE": "command"}
        assert bench.native("status", env=env, started=relay.watch).code == 0
    assert named_in(relay.heads) == {(encoded(bench.installed.program), encoded(bench.installed.package))}


def _rpc(*messages: dict[str, Any]) -> list[bytes]:
    return [json.dumps({"jsonrpc": "2.0", **message}).encode() for message in messages]


def _lsp(bench: Bench) -> bytes:
    folder = bench.clone.as_uri()
    document = {"uri": f"{folder}/docs/dec/DEC-1.md", "languageId": "markdown", "version": 1, "text": "# DEC-1\n"}
    return b"".join(b"Content-Length: %d\r\n\r\n%s" % (len(body), body) for body in _rpc(
        {"id": 1, "method": "initialize", "params": {"processId": None, "rootUri": folder, "capabilities": {}}},
        {"method": "initialized", "params": {}},
        {"method": "textDocument/didOpen", "params": {"textDocument": document}}))


def _mcp(bench: Bench) -> bytes:
    return b"".join(body + b"\n" for body in _rpc(
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                     "clientInfo": {"name": "probe", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {"name": "brief", "arguments": {"address": "DEC-1"}}}))


@pytest.mark.parametrize("door, said", [(("mcp", "--client", "claude-code"), _mcp), (("lsp",), _lsp)], ids=["mcp", "lsp"])
def test_a_served_door_names_no_program(bench, door, said):
    # refs: AC-605
    """`tessr system mcp` and `tessr system lsp` live for hours with the package they were started with."""
    read, write = os.pipe()

    def talk(process) -> None:
        relay.watch(process)
        os.write(write, said(bench))
        deadline = time.monotonic() + WAIT_SECONDS
        while not relay.heads:
            assert time.monotonic() < deadline, f"tessr system {door[0]} asked its engine nothing"
            time.sleep(0.01)
        os.close(write)

    with Relay(bench) as relay:
        try:
            bench.native("system", *door, stdin=read, started=talk)
        finally:
            os.close(read)
    assert named_in(relay.heads) == {(None, None)}
