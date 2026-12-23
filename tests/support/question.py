"""A `tessr` that believes some of its streams are a terminal, on every system.

`at_a_console` starts it on pipes, with a `sitecustomize` that makes `is_terminal`, the one function every question of
the command line asks, answer yes for the streams named. The answer is typed on a pipe and the question is read back
apart from the output, so the words, the streams, each answer and what is written are proved on Windows too, which has
no pseudo-terminal. What it cannot prove is that a real console is recognised: `on_a_pty` does, on POSIX."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path

from support.world import (COMMAND_SECONDS, SRC, WAIT_SECONDS, Result, path_first, run_bounded, within,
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


def on_a_pty(world, cwd: Path, *argv: str, typed: str) -> Result:
    """`tessr <argv>` with standard input and standard error on one pseudo-terminal and standard output a pipe."""
    master, slave = os.openpty()
    process = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, "NO_COLOR": "1"},
                               stdin=slave, stderr=slave, stdout=subprocess.PIPE)
    os.close(slave)
    os.write(master, typed.encode())
    out, _ = process.communicate(timeout=COMMAND_SECONDS)
    said = b""
    while True:
        try:
            chunk = os.read(master, 65536)
        except OSError:
            break
        if not chunk:
            break
        said += chunk
    os.close(master)
    return Result(process.returncode, out.decode("utf-8"), said.decode("utf-8").replace("\r\n", "\n"))
