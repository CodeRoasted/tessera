"""Every question at a terminal goes through one door, `doorlog.Answers`: read in the source, so no command needs a test
of its own for an interrupt at its question. And the interrupt after the answer, which that door does not hold."""

from __future__ import annotations

import ast
import sys

import pytest

from support.restore import decisions_fixture
from support.terminal import POSIX_ONLY, Asked
from support.world import SRC, write_lf

PACKAGE = SRC / "tessr"
READERS = {
    "doors/doorlog.py:Answers._decoded", "doors/doorlog.py:Answers._raw_line",  # the door
    "doors/cli.py:_given", "doors/cli.py:_stdin_text", "doors/hint.py:_answer",  # a whole input, never one answer
    "doors/lsp.py:main", "doors/mcp.py:main"}  # a protocol
"""The functions that read standard input, or name it other than to ask whether it is a terminal."""


def called(node: ast.AST) -> str:
    """The last name of what `node` calls, or none."""
    return ast.unparse(node.func).split(".")[-1] if isinstance(node, ast.Call) else ""


def reads(node: ast.AST) -> bool:
    """Whether `node` reads standard input or the terminal, or names what does."""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return bool({alias.name for alias in node.names} & {"stdin", "getpass", "fileinput"})
    if isinstance(node, (ast.Attribute, ast.Constant)):
        return ast.unparse(node) in ("sys.stdin", "sys.__stdin__", "'/dev/tty'")
    return called(node) == "input" or (
        called(node) in ("open", "fdopen", "read") and [ast.unparse(word) for word in node.args[:1]] == ["0"])


def asked_outside(source: str) -> tuple[set[str], list[str]]:
    """The functions of `source` that read standard input; and each `Answers` neither assigned to a name nor opened by a
    `with`, with each `Answers.line` that is given no question, or stands outside the `with` that ends the command at an
    interrupt."""
    readers: set[str] = set()
    loose: list[str] = []

    def walk(node: ast.AST, inside: tuple[str, ...], doors: set[str], held: set[str]) -> None:
        placed: list[ast.AST] = []
        if called(node) == "is_terminal":
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inside, doors, held = (*inside, node.name), set(), set()
        if isinstance(node, ast.Assign):
            placed = node.value.elts if isinstance(node.value, ast.Tuple) else [node.value]
            if "Answers" in map(called, placed):
                doors |= {name.id for target in node.targets for name in ast.walk(target) if isinstance(name, ast.Name)}
        if isinstance(node, ast.With):
            placed = [item.context_expr for item in node.items]
            held = held | {ast.unparse(item.optional_vars or item.context_expr) for item in node.items
                           if called(item.context_expr) == "Answers" or ast.unparse(item.context_expr) in doors}
        if reads(node):
            readers.add(".".join(inside))
        if called(node) == "line" and isinstance(node.func, ast.Attribute):
            door = ast.unparse(node.func.value)
            if door in doors | held and (door not in held or not (node.args or node.keywords)):
                loose.append(f"{'.'.join(inside)}: {ast.unparse(node)}")
        loose.extend(f"{'.'.join(inside)}: {ast.unparse(part)}" for child in ast.iter_child_nodes(node)
                     for part in [child, *(child.elts if isinstance(child, ast.Tuple) else [])]
                     if called(part) == "Answers" and part not in placed
                     and not isinstance(node, (ast.withitem, ast.Tuple)))
        for child in ast.iter_child_nodes(node):
            walk(child, inside, doors, held)

    walk(ast.parse(source), (), set(), set())
    return readers, loose


def test_every_question_at_a_terminal_goes_through_the_one_door():
    # refs: ADR-26.2.23
    found = {path.relative_to(PACKAGE).as_posix(): asked_outside(path.read_text("utf-8"))
             for path in sorted(PACKAGE.rglob("*.py")) if "foundation/deal/" not in path.as_posix()}
    assert {f"{path}:{where}" for path, (readers, _) in found.items() for where in readers} == READERS, \
        "a person is asked by `doorlog.Answers.line`"
    assert {path: loose for path, (_, loose) in found.items() if loose} == {}, "ask inside `with Answers() as typed:`"


def test_each_way_to_ask_outside_the_door_is_seen():
    seen = ["input('sure? ')", "sys.stdin.readline()", "os.read(0, 9)", "import getpass", "open('/dev/tty').readline()",
            "Answers().line('sure? ')", "typed = Answers(); typed.line('sure? ')",
            "if typed := Answers(): typed.line('sure? ')", "ask(Answers())", "with Answers() as typed: typed.line()",
            "typed, n = Answers(), 1\n    with typed: pass\n    typed.line('sure? ')"]
    unseen = ["is_terminal(sys.stdin)", "typed = Answers(); row.line()", "os.read(fd, 9)",
              "with Answers() as typed: typed.line('sure? ')", "typed = Answers()\n    with typed: typed.line('sure? ')"]
    assert [body for body in seen if not any(asked_outside(f"def ask():\n    {body}\n"))] == []
    assert [body for body in unseen if any(asked_outside(f"def ask():\n    {body}\n"))] == []


INTERRUPTED_ONCE_WRITTEN = """\
import os, signal, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
from tessr.doors.cli import main
from tessr.doors.client import Client
request = Client.request

def interrupted(self, *words, **how):
    answered = request(self, *words, **how)
    if self.acts:
        os.kill(os.getpid(), signal.SIGINT)
    return answered

Client.request = interrupted
sys.exit(main(sys.argv[1:]))
"""
"""`tessr <argv>` sent one SIGINT once the engine has answered the request that writes, before the command prints it."""


@POSIX_ONLY
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="an interrupt after the last answer leaves the write made "
                   "and the person untold: `init` ends with 130 and no word, a typed confirmation in a traceback")
@pytest.mark.parametrize("command", ["init", "ledger restore"])
def test_an_interrupt_after_the_last_answer_tells_what_was_written(world, command):
    # refs: ADR-26.2.23
    if command == "init":
        clone = world.repo("acme")
        write_lf(clone / "README.md", "# Acme\n")
        world.commit_all(clone, "readme")
        argv, answers = ("init",), [("Project name [acme]", ""), ("[Y/n]", "")]
    else:
        remote, clone = decisions_fixture(world)
        argv, answers = ("ledger", "restore", "DEC-3", "--now"), [("to apply this restore: ", "decisions")]

    def state():
        return (clone / ".tessera/registries.toml").exists() if command == "init" else world.remote_refs(remote)

    before = state()
    asked = Asked(world, clone, *argv, launcher=(sys.executable, "-c", INTERRUPTED_ONCE_WRITTEN, *argv))
    for question, answer in answers:
        asked.answer(question, answer)
    done = asked.finish()
    if state() == before or done.code == 0:
        raise RuntimeError(f"the interrupt did not follow a write: {done.shown()}")
    assert b"Traceback" not in done.err and (done.out + done.err).strip(), done.shown()
