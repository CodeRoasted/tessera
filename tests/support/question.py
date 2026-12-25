"""A `tessr` that believes some of its streams are a terminal, on every system.

`at_a_console` starts it on pipes, with a `sitecustomize` that makes `is_terminal`, the one function every question of
the command line asks, answer yes for the streams named. The answer is typed on a pipe and the question is read back
apart from the output, so the words, the streams, each answer and what is written are proved on Windows too, which has
no pseudo-terminal. What it cannot prove is that a real terminal is recognised: `on_a_terminal` does."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path

from support.terminal import drained
from support.world import (COMMAND_SECONDS, SRC, WAIT_SECONDS, Result, joined, path_first, run_bounded, within,
                           write_sitecustomize)

CONSOLE = """
import os as _os, sys as _sys
if "tessr.engine.engine" not in _sys.orig_argv:
    import tessr.foundation.runtime as _runtime
    _runtime.is_terminal = lambda stream: any(stream is getattr(_sys, name) for name in
                                              _os.environ["TESSR_TEST_CONSOLE"].split(","))
"""


TYPED = (re.compile(rb"\[y/N\] (?!y\n)"), b"[y/N] y\n")
"""The question as a pipe shows it, and with the `y` a terminal would echo after it."""


def at_a_console(world, cwd: Path, *argv: str, typed: str = "", terminals: str = "stdin,stderr,stdout",
                 env: dict[str, str] | None = None) -> Result:
    """`tessr <argv>` in `cwd`, whose streams named in `terminals` are a terminal to it, `typed` its whole input."""
    shim = world.root / "console-shim"
    write_sitecustomize(shim, CONSOLE)
    ran = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, input=typed.encode(), capture_output=True,
                      env={**world.env, "PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_CONSOLE": terminals,
                           "NO_COLOR": "1", **(env or {})})
    if cwd not in world.clones:
        world.clones.append(cwd)
    return Result(ran.returncode, ran.stdout.decode("utf-8").replace("\r\n", "\n"),
                  ran.stderr.decode("utf-8").replace("\r\n", "\n"))


def meanwhile(world, cwd: Path, *argv: str, act: Callable[[], None], typed: str) -> Result:
    """`tessr <argv>` at a terminal, `act` run once its question is printed and before `typed` answers it."""
    shim = world.root / "console-shim"
    write_sitecustomize(shim, CONSOLE)
    process = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=cwd, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env={**world.env, "PYTHONPATH": path_first(shim, str(SRC)), "NO_COLOR": "1",
                                    "TESSR_TEST_CONSOLE": "stdin,stderr"})
    asked = b""
    try:
        while b"[y/N]" not in asked:
            char = within(partial(process.stderr.read, 1), "question", COMMAND_SECONDS)
            assert char, f"{' '.join(argv)} ended with no question: {asked.decode('utf-8', 'replace')}"
            asked += char
        act()
        out, err = process.communicate(typed.encode(), timeout=COMMAND_SECONDS)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=WAIT_SECONDS)
    return Result(process.returncode, out.decode("utf-8"), (asked + err).decode("utf-8"))


QUESTION = re.compile(r"\S[^\n]* holds no ledger of [^\n]*\[y/N\] ?")


def answered(world, cwd: Path, *argv: str, env: dict[str, str] | None = None) -> Result:
    """`tessr <argv>` with `y` typed at a terminal, its question taken off standard error: the word a fixture gives where
    `--new-ledger` is no option (`World._worded`)."""
    result = at_a_console(world, cwd, *argv, typed="y\n", terminals="stdin,stderr", env=env)
    return Result(result.code, result.out, QUESTION.sub("", result.err, count=1))


IN_A_CONSOLE = """
import ctypes, json, subprocess, sys
from ctypes import wintypes

class Coord(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short)]

class Key(ctypes.Structure):
    _fields_ = [("event", wintypes.WORD), ("down", wintypes.BOOL), ("repeat", wintypes.WORD), ("key", wintypes.WORD),
                ("scan", wintypes.WORD), ("char", wintypes.WCHAR), ("state", wintypes.DWORD)]

class Screen(ctypes.Structure):
    _fields_ = [("size", Coord), ("cursor", Coord), ("rest", ctypes.c_byte * 14)]

wanted = json.load(sys.stdin)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
import msvcrt
with open("CONIN$", "r+b", buffering=0) as keys, open("CONOUT$", "r+b", buffering=0) as screen:
    typed = [Key(1, down, 1, 13 if char == "\\r" else 0, 0, char, 0) for char in wanted["typed"] for down in (True, False)]
    count = wintypes.DWORD()
    if not kernel32.WriteConsoleInputW(wintypes.HANDLE(msvcrt.get_osfhandle(keys.fileno())), (Key * len(typed))(*typed),
                                       len(typed), ctypes.byref(count)):
        raise ctypes.WinError(ctypes.get_last_error())
    ran = subprocess.run([sys.executable, "-m", "tessr", *wanted["argv"]], stdin=keys, stderr=screen, stdout=subprocess.PIPE)
    handle, found = wintypes.HANDLE(msvcrt.get_osfhandle(screen.fileno())), Screen()
    if not kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(found)):
        raise ctypes.WinError(ctypes.get_last_error())
    size = found.size.x * (found.cursor.y + 1)
    said = ctypes.create_unicode_buffer(size + 1)
    kernel32.ReadConsoleOutputCharacterW(handle, said, size, Coord(0, 0), ctypes.byref(count))
with open(wanted["told"], "w", encoding="utf-8") as told:
    json.dump({"code": ran.returncode, "out": ran.stdout.decode("utf-8"), "err": said[:count.value]}, told)
"""
"""Run in a console window of its own: the keys typed there first, `tessr` with that console for standard input and error,
then what its screen shows, each row whole and joined to the next."""


def on_a_console(world, cwd: Path, *argv: str, typed: str) -> Result:
    """`on_a_pty` on Windows, whose terminal is a console: `err` is the text of its screen."""
    told = world.root / "console.json"
    run_bounded([sys.executable, "-c", IN_A_CONSOLE], cwd=cwd, env={**world.env, "NO_COLOR": "1"}, check=True,
                input=json.dumps({"argv": argv, "typed": typed.replace("\n", "\r"), "told": str(told)}).encode(),
                creationflags=subprocess.CREATE_NEW_CONSOLE)
    said = json.loads(told.read_text("utf-8"))
    if cwd not in world.clones:
        world.clones.append(cwd)
    return Result(said["code"], said["out"].replace("\r\n", "\n"), said["err"])


def on_a_terminal(world, cwd: Path, *argv: str, typed: str) -> Result:
    """`tessr <argv>` with standard input and standard error on a real terminal of this system, `typed` typed there, and
    standard output a pipe."""
    return (on_a_console if os.name == "nt" else on_a_pty)(world, cwd, *argv, typed=typed)


def on_a_pty(world, cwd: Path, *argv: str, typed: str) -> Result:
    """`tessr <argv>` with standard input and standard error on one pseudo-terminal and standard output a pipe.
    The terminal is read while the process runs: macOS discards what one still holds once its last writer closes it."""
    master, slave = os.openpty()
    process = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, "NO_COLOR": "1"},
                               stdin=slave, stderr=slave, stdout=subprocess.PIPE)
    os.close(slave)
    said = bytearray()
    reader = drained(master, said)
    os.write(master, typed.encode())
    out, _ = process.communicate(timeout=COMMAND_SECONDS)
    joined(reader, "the reading of the terminal")
    os.close(master)
    return Result(process.returncode, out.decode("utf-8"), said.decode("utf-8").replace("\r\n", "\n"))
