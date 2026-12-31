"""`tessr` run with each of its output streams a raw pseudo-terminal or a pipe, the bytes each stream received read
back apart. A raw pseudo-terminal turns no LF into CR LF, so the bytes read are the bytes the process wrote."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.world import COMMAND_SECONDS, WAIT_SECONDS, World

POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal")
TERMINAL = {"TERM": "xterm-256color"}


@dataclass(frozen=True)
class Streams:
    code: int
    out: bytes
    err: bytes

    def shown(self) -> str:
        return f"exit {self.code}\nstdout:\n{self.out!r}\nstderr:\n{self.err!r}"


def drained(master: int, into: bytearray) -> threading.Thread:
    def drain() -> None:
        while True:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                return
            if not chunk:
                return
            into.extend(chunk)

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    return thread


def run(world: World, cwd: Path, *argv: str, stdout: str = "tty", stderr: str = "tty") -> Streams:
    """`tessr <argv>` in `cwd`, `stdout` and `stderr` each "tty" (a raw pseudo-terminal of its own) or "pipe"; no
    standard input."""
    import tty

    reads = {"stdout": bytearray(), "stderr": bytearray()}
    handles, masters, readers = {}, [], []
    for stream, kind in (("stdout", stdout), ("stderr", stderr)):
        if kind == "tty":
            master, slave = os.openpty()
            tty.setraw(slave)
            handles[stream] = slave
            masters.append((master, slave))
            readers.append(drained(master, reads[stream]))
        else:
            handles[stream] = subprocess.PIPE
    proc = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, **TERMINAL},
                            stdin=subprocess.DEVNULL, **handles)
    for _, slave in masters:
        os.close(slave)
    if cwd not in world.clones:
        world.clones.append(cwd)
    try:
        piped_out, piped_err = proc.communicate(timeout=COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise AssertionError(f"tessr {' '.join(argv)} had not exited {COMMAND_SECONDS} s after it started") from None
    for reader in readers:
        reader.join(WAIT_SECONDS)
        assert not reader.is_alive(), f"a terminal was still open {WAIT_SECONDS:g} s after tessr exited"
    for master, _ in masters:
        os.close(master)
    return Streams(proc.returncode, piped_out if stdout == "pipe" else bytes(reads["stdout"]),
                   piped_err if stderr == "pipe" else bytes(reads["stderr"]))


UNCOLOURED = {"NO_COLOR": "1"}
"""The environment that keeps a terminal's output free of colour, so a test reads the words alone."""
END_OF_INPUT = b"\x04"
"""What a terminal sends for an end of input at the start of a line (Ctrl-D)."""
FOREGROUND = ("import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); "
              "os.execv(sys.executable, [sys.executable, '-m', 'tessr', *sys.argv[1:]])")
"""`python -m tessr <argv>` started as an interactive shell starts a foreground command: SIGINT at its default
disposition, which `execv` keeps and over which Python installs its `KeyboardInterrupt` handler. A disposition the
suite inherited stays out: a suite started as a background job of a non-interactive shell runs with SIGINT ignored,
`subprocess` passes an ignored signal on (`restore_signals` restores SIGPIPE and SIGXFSZ alone), and Python installs no
handler over it, so a command it ran ignored the interrupt a test sent (tests/harness/test_terminal.py). Not
`preexec_fn`, which is unsafe in a process that runs threads, as the suite's does."""


LATE_INTERRUPT = """\
import os, signal, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
from tessr.doors import doorlog
read = doorlog.Answers._raw_line
def late(self):
    os.kill(os.getpid(), signal.SIGINT)
    return read(self)
doorlog.Answers._raw_line = late
from tessr.doors.cli import main
sys.exit(main(sys.argv[1:]))
"""
"""`tessr <argv>` run as `python -m tessr` runs it, SIGINT at Python's own handler whoever started the suite, with every
answer read through `doorlog.Answers` (ADR-26.2.23) sent SIGINT by its own reader thread just before that thread's
blocking read: the window a read in the main thread misses, a signal the C-level handler takes after Python last looked
for one and before the read blocks. A question read any other way is not interrupted, and waits for an answer that
never comes."""


INTERRUPT_AT_THE_QUESTION = """\
import builtins, os, signal, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
from tessr.doors.cli import main
show, watch, where = builtins.print, sys.monitoring, sys.argv.pop(1)

def interrupt():
    watch.set_events(watch.DEBUGGER_ID, 0)
    os.kill(os.getpid(), signal.SIGINT)

def started(code, at):
    dropped = code.co_filename == "<frozen importlib._bootstrap>" and code.co_name in ("cb", "remove")
    if dropped or code.co_qualname == "Answers._raw_line":
        interrupt()

def asking(*words, **how):
    show(*words, **how)
    if how.get("end") == "" and how.get("flush"):
        builtins.print = show
        if where == "shown":
            interrupt()
        watch.set_events(watch.DEBUGGER_ID, watch.events.PY_START)

watch.use_tool_id(watch.DEBUGGER_ID, "interrupt")
watch.register_callback(watch.DEBUGGER_ID, watch.events.PY_START, started)
builtins.print = asking
sys.exit(main(sys.argv[1:]))
"""
"""`tessr <argv>` sent one SIGINT between its question and the read of the answer. `shown`: as soon as the question is
printed. `waiting`: in the first call after it whose exception Python drops, a function that the import system runs as it
releases a module; where the command imports nothing there, just before the read, as `LATE_INTERRUPT` does."""


def interrupted_at_the_question(where: str, *argv: str) -> list[str]:
    return [sys.executable, "-c", INTERRUPT_AT_THE_QUESTION, where, *argv]


def late_interrupted(*argv: str) -> list[str]:
    return [sys.executable, "-c", LATE_INTERRUPT, *argv]


def interrupted_at_prompt(world: World, cwd: Path, *argv: str, launcher: list[str] | None = None) -> Streams:
    """`tessr <argv>` under `LATE_INTERRUPT`, or as `launcher` runs it, its standard input a pseudo-terminal that never brings a line, its
    standard output and error pipes: a confirmation's prompt (`ledger reset`, `ledger purge`, `setup clear`) read so
    that the interrupt sent just before its read ends the command."""
    master, slave = os.openpty()
    proc = subprocess.Popen(launcher or late_interrupted(*argv), cwd=cwd, env=world.env, stdin=slave, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    os.close(slave)
    if cwd not in world.clones:
        world.clones.append(cwd)
    try:
        out, err = proc.communicate(timeout=COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate(timeout=WAIT_SECONDS)
        raise AssertionError(f"tessr {' '.join(argv)} had not exited {COMMAND_SECONDS} s after it started, its prompt "
                             f"not interrupted: {out!r}") from None
    finally:
        os.close(master)
    return Streams(proc.returncode, out, err)


class Asked:
    """`tessr <argv>` in `cwd`, its standard input and output one pseudo-terminal, its standard error a pipe: a
    command that asks (ADR-26.2.23), answered line by line as a user types, started as the shell starts a foreground
    command (`FOREGROUND`), so `interrupt` is a Ctrl-C whoever started the suite. The terminal reads lines, as a shell's
    does, so Ctrl-D at the start of a line ends the input; it echoes nothing and turns no LF into CR LF, so the bytes
    read are the bytes the process wrote. Each read waits at most `WAIT_SECONDS` for
    the text it expects; one that does not come fails with everything the terminal printed, and standard error."""

    def __init__(self, world: World, cwd: Path, *argv: str, launcher: tuple[str, ...] | None = None):
        """`launcher`, the command line that runs `tessr <argv>` (`late_interrupted`); `FOREGROUND`'s by default."""
        import termios

        self.master, slave = os.openpty()
        modes = termios.tcgetattr(slave)
        modes[1] &= ~termios.OPOST
        modes[3] &= ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, modes)
        self.argv = argv
        self.proc = subprocess.Popen(list(launcher) if launcher is not None else [sys.executable, "-c", FOREGROUND, *argv], cwd=cwd,
                                     env={**world.env, **TERMINAL, **UNCOLOURED}, stdin=slave, stdout=slave,
                                     stderr=subprocess.PIPE)
        os.close(slave)
        if cwd not in world.clones:
            world.clones.append(cwd)
        self.shown = bytearray()
        self.read_to = 0
        self.closed = False

    def _read(self, until: float) -> None:
        import select

        ready, _, _ = select.select([self.master], [], [], max(0.0, until - time.monotonic()))
        if not ready:
            return
        try:
            chunk = os.read(self.master, 65536)
        except OSError:
            chunk = b""
        self.closed = chunk == b""
        self.shown.extend(chunk)

    def printed(self) -> str:
        """What the terminal showed so far; standard error is read by `finish`, which bounds its wait."""
        return f"tessr {' '.join(self.argv)} printed:\n{bytes(self.shown).decode('utf-8', 'replace')}"

    def expect(self, text: str) -> str:
        """What the terminal printed from the last read through `text`, once printed."""
        wanted = text.encode("utf-8")
        until = time.monotonic() + WAIT_SECONDS
        while wanted not in self.shown[self.read_to:]:
            if self.closed or time.monotonic() > until:
                raise AssertionError(f"waited for {text!r}; {self.printed()}")
            self._read(until)
        end = self.shown.index(wanted, self.read_to) + len(wanted)
        out, self.read_to = bytes(self.shown[self.read_to:end]), end
        return out.decode("utf-8")

    def answer(self, prompt: str, line: str) -> str:
        out = self.expect(prompt)
        os.write(self.master, line.encode("utf-8") + b"\n")
        return out

    def end_input(self, prompt: str) -> str:
        out = self.expect(prompt)
        os.write(self.master, END_OF_INPUT)
        return out

    def interrupt(self, prompt: str) -> str:
        out = self.expect(prompt)
        self.proc.send_signal(signal.SIGINT)
        return out

    def finish(self) -> Streams:
        """The exit code, what the terminal printed after the last read, and standard error, once the process ends.
        The terminal is read while the process runs, never only after it exits: macOS discards what a pseudo-terminal
        still holds once its last writer closes it, and its buffer is small enough that a long output blocks the
        process until it is read (hosted macOS 26 runner, 2026-12-06: AC-366's output read back empty, and AC-367's
        `init --plan` had not exited after 300 s)."""
        def drain() -> None:
            while not self.closed:
                self._read(time.monotonic() + WAIT_SECONDS)

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        try:
            err = self.proc.communicate(timeout=COMMAND_SECONDS)[1]
        except subprocess.TimeoutExpired:
            self.proc.kill()
            reader.join(WAIT_SECONDS)
            raise AssertionError(f"not exited {COMMAND_SECONDS} s after it started; {self.printed()}") from None
        reader.join(WAIT_SECONDS)
        assert not reader.is_alive(), f"the terminal was still open {WAIT_SECONDS:g} s after tessr exited"
        os.close(self.master)
        return Streams(self.proc.returncode, bytes(self.shown[self.read_to:]), err)
