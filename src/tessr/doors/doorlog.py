"""A door's log (UGD-5, UGD-6, AC-271): `$GIT_DIR/tessera/lsp.log` or `mcp.log`, for a person, always on and
quiet while all is well. Each line is the engine log's stamp (`foundation.logstamp`), a space, `tessr <door> `, the
process's pid, `: `, then the event; an event of several lines writes each with the same stamp and pid.

An event is appended whole under an exclusive lock on a lock file beside the log that is never renamed
(`<door>.log.lock`): the log's size is read, a log the event would take past `LOG_LIMIT` bytes is renamed
`<door>.log.1` (replacing any earlier one), and the log is opened for appending, written and closed. Opened per event,
the log is held open by no process between events, so the rename succeeds on Windows too, and two processes sharing
one log never split an event or lose one at a rename.

The log never stops a door: one that cannot be created or written is reported once on standard error, and the door
serves without it. An error event also goes to standard error, the same bytes. Nothing in the log or on standard
error is coloured."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType
from typing import Any, Callable, NoReturn, TextIO

from .. import product_version, quantity
from ..foundation import cloneowner, deal, denied
from ..foundation.errors import TesseraError, json_escaped, visible
from ..foundation.gitio import Git
from ..foundation.lock import exclusive, open_lock
from ..foundation.logstamp import stamp
from ..foundation.opened import is_root, make_folder, open_private, spot
from ..foundation.runtime import BINARY, is_terminal, rename, write_all
from ..foundation.wire import build_digest

LOG_LIMIT = 1 << 20
"""The most bytes a log holds (UGD-5, where the log is): an event that would take it past this renames it first."""
BUILD_HEX = 12
"""The characters of the build a `start` line names."""
SLOW_MS = 1000
"""A request or a check answered in this many milliseconds or more is logged whatever its outcome (UGD-5)."""
ANSWERED, CANCELLED, REFUSED, FAILED = "answered", "cancelled", "refused", "failed"
OUTCOMES = (ANSWERED, CANCELLED, REFUSED, FAILED)
"""The outcomes of a request, in the order the `exit` line counts them."""
INTERRUPTED = 130
"""The exit status of a door an interrupt stops (UGD-5, what it records), and of a command stopped at its question."""
PIPE_READ = 4096
"""The bytes the main thread reads from its wake pipe at once (`Interrupt.serve`): what one read can drain of it."""


def quoted(value: object) -> str:
    """A value the client chose, as a JSON string (or JSON value), so that no control character in it starts a line."""
    return json_escaped(json.dumps(value, ensure_ascii=False))


def bare(text: str) -> str:
    """`text` as it reads when it holds no control character, else as a JSON string: a path or a method the client's
    message carries, written as the person knows it while it cannot break a line."""
    return quoted(text) if "\t" in text or visible(text) != text else text


def milliseconds(seconds: float) -> int:
    return int(seconds * 1000)


def outcome_text(kind: str, codes: str | None) -> str:
    """`answered`, `cancelled`, or `refused` and `failed` with the codes that refused or failed the request."""
    return kind if codes is None else f"{kind} {codes}"


def _of_clone(cwd: Path) -> tuple[Path, Path] | None:
    """The working tree that `cwd` is in and its git directory; None in none."""
    if is_root():
        return cloneowner.found(cwd)
    found = Git(cwd).run("rev-parse", "--absolute-git-dir", "--show-toplevel")
    lines = found.lines if found.returncode == 0 else []
    return (Path(lines[1]), Path(lines[0])) if len(lines) == 2 else None


class DoorLog:
    """The log of one door process. `path` is None when it has none: started in no git working tree (`absent` says
    so), or a log it cannot write (`absent` names the path and the reason). `terminal`: whether the door's standard
    input is a terminal, where the log's failure is told by the third line of the door's notice (`notice`) rather
    than by a line of its own, until that notice is written."""

    def __init__(self, door: str, path: Path | None, absent: str | None, lock_fd: int | None, terminal: bool):
        self.door = door
        self.path = path
        self.absent = absent
        self.lock_fd = lock_fd
        self.terminal = terminal
        self.pid = os.getpid()
        self.lock = threading.Lock()
        # The lock the one `exit` line of a process that ends itself is written under (`end`), from any thread.
        self.exit_lock = threading.Lock()
        self.counts = dict.fromkeys(OUTCOMES, 0)
        self.untold: str | None = None
        self.noticed = False
        self.wrote = False

    @classmethod
    def opened(cls, door: str, cwd: Path, terminal: bool) -> tuple[DoorLog, Path | None]:
        """The log of the clone `cwd` is in, `$GIT_DIR/tessera/<door>.log`, with its lock file opened, and that clone;
        no log and no clone for a `cwd` in no git working tree."""
        try:
            found = _of_clone(cwd)
        except TesseraError as refusal:
            return cls(door, None, refusal.diagnostics[0].message, None, terminal), None
        if found is None:
            return cls(door, None, f"{visible(cwd.as_posix())} is in no git working tree", None, terminal), None
        clone, git_dir = found
        path = git_dir / "tessera" / f"{door}.log"
        try:
            if denied.looks() and not path.parent.is_dir() and denied.killed(git_dir, [path.parent.name]) is not None:
                return cls(door, None, "a line that moves .git/tessera was stopped", None, terminal), clone
            make_folder(path.parent, parents=False)
            lock_fd = open_lock(path.with_name(f"{path.name}.lock"))
        except (OSError, TesseraError) as exc:
            log = cls(door, None, None, None, terminal)
            log._unwritable(path, exc)
            log.tell()
            return log, clone
        return cls(door, path, None, lock_fd, terminal), clone

    def start(self, where: str) -> None:
        """The `start` line: the package's version, its build, whether standard input is a terminal or a pipe, and
        `where` the door serves (`cwd <path>`, `clone <path>`)."""
        stdin = "a terminal" if self.terminal else "a pipe"
        self.event(f"start tessr {product_version()}, build {build_digest()[:BUILD_HEX]}, stdin {stdin}, {where}")

    def notice(self, head: tuple[str, str]) -> None:
        """On a terminal, the door's three lines on standard error (UGD-5): `head`, what it is and how to stop it,
        then where its log is, or why it has none."""
        shown = f"log: {visible(self.path.as_posix())}" if self.path is not None else f"log: none, {self.absent}"
        with self.lock:
            sys.stderr.write("".join(f"{line}\n" for line in (*head, shown)))
            sys.stderr.flush()
            self.noticed = True
            self.untold = None

    def event(self, text: str, error: bool = False) -> None:
        """One event, each of its lines prefixed, appended whole; an error also written to standard error."""
        prefix = f"{stamp(datetime.now(timezone.utc))} tessr {self.door} {self.pid}: "
        data = "".join(f"{prefix}{line}\n" for line in text.rstrip("\n").split("\n"))
        with self.lock:
            if error:
                sys.stderr.write(data)
                sys.stderr.flush()
            if self.path is None:
                return
            try:
                self._append(data.encode("utf-8"))
                self.wrote = True
            except (OSError, TesseraError) as exc:
                self._unwritable(self.path, exc)
                self.path = None
                self.tell()

    def _append(self, data: bytes) -> None:
        assert self.path is not None and self.lock_fd is not None
        with exclusive(self.lock_fd):
            try:
                with spot(self.path) as at:
                    size = os.stat(at.name, dir_fd=at.folder).st_size
            except FileNotFoundError:
                size = 0
            if size and size + len(data) > LOG_LIMIT:
                rename(self.path, self.path.with_name(f"{self.path.name}.1"))
            fd = open_private(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY, 0o644)
            try:
                write_all(fd, data)
            finally:
                os.close(fd)

    def _unwritable(self, path: Path, exc: OSError | TesseraError) -> None:
        """The log at `path` cannot be written: the door goes on without it and never writes it again, the failure told
        once (`tell`), `, from now on` once the log has taken a line of this process (UGD-5)."""
        reason = (exc.strerror or type(exc).__name__) if isinstance(exc, OSError) else exc.diagnostics[0].expected + " is needed"
        self.absent = f"{visible(path.as_posix())} cannot be written ({reason})"
        self.untold = f"{self.absent}, from now on" if self.wrote else self.absent

    def tell(self) -> None:
        """The log's failure, once, on standard error: held for the notice's third line while a door on a terminal
        has not written its notice yet, else one line of its own (`_told`). Called with the lock held, or before any
        other thread runs."""
        if self.untold is not None and not (self.terminal and not self.noticed):
            self._told()

    def _told(self) -> None:
        """The log's failure as one line on standard error, prefixed as a log line."""
        prefix = f"{stamp(datetime.now(timezone.utc))} tessr {self.door} {self.pid}: "
        sys.stderr.write(f"{prefix}log: none, {self.untold}\n")
        sys.stderr.flush()
        self.untold = None

    def count(self, kind: str) -> None:
        with self.lock:
            self.counts[kind] += 1

    def request(self, subject: Callable[[], str], kind: str, codes: str | None, seconds: float) -> None:
        """A request answered: counted, and logged when it was refused or failed, or took `SLOW_MS` or more, with what
        `subject` names (the method, and where), asked only then."""
        self.count(kind)
        if kind in (REFUSED, FAILED) or milliseconds(seconds) >= SLOW_MS:
            self.event(f"request {subject()}: {outcome_text(kind, codes)}, {milliseconds(seconds)} ms")

    def exited(self, status: int, cause: str) -> None:
        """The `exit` line: the status, its cause, and the requests served by outcome. A log failure still untold
        (a door on a terminal that never wrote its notice) is told first."""
        with self.lock:
            counts = dict(self.counts)
            if self.untold is not None:
                self._told()
        total = sum(counts.values())
        served = ", ".join(f"{counts[kind]} {kind}" for kind in OUTCOMES if counts[kind])
        self.event(f"exit {status}, {cause}; {quantity(total, 'request', 'requests')}"
                   + (f": {served}" if served else ""))

    def end(self, status: int, cause: str) -> NoReturn:
        """End the process with `status` once its `exit` line is written, whatever its other threads are doing; a
        second caller, from any thread, waits for the first's end."""
        with self.exit_lock:
            self.exited(status, cause)
            sys.stderr.flush()
            os._exit(status)


class Interrupt:
    """SIGINT in a door's process (UGD-5, UGD-6): the door ends with `INTERRUPTED`, its `exit` line written, and
    no traceback. Python's default handler raises `KeyboardInterrupt` in the main thread at whatever instruction it
    is running, and the standard library's locks are not safe against an exception raised there: one raised in
    `threading.Condition.wait` after it released its lock and before the `try` that takes it back leaves the lock
    released, and the `with` that took it then fails `RuntimeError: release unlocked lock` (a `queue.Queue.get`
    waiting for the MCP door's input, a `threading.Thread.start` waiting for its thread to start). So the handler
    installed here raises nothing: it records the interrupt.

    Nor does the main thread learn of it by being interrupted in a blocking wait: a signal that lands after Python
    last looked for one and before the thread blocks, or that the OS hands to another thread, interrupts no wait,
    and the thread sleeps on. It learns of it from a pipe: the signal's C-level handler writes a byte to it
    (`signal.set_wakeup_fd`) on whichever thread runs it, before or after the main thread blocks, and the main thread
    waits on nothing else (`serve`).

    Until the door serves, an interrupt is only recorded; then the main thread, holding no lock, ends the process on
    it (`DoorLog.end`), an interrupt recorded earlier at once. Once the serving has returned, the door ends with its
    own status, as a door whose launch is refused before it serves does: an interrupt then is too late to change it.
    Constructed first thing in the door's main thread, before any lock is taken."""

    def __init__(self) -> None:
        self.received = False
        self.woken, self.wake = os.pipe()
        os.set_blocking(self.wake, False)
        signal.set_wakeup_fd(self.wake, warn_on_full_buffer=False)
        signal.signal(signal.SIGINT, self._handler)

    def _handler(self, signum: int, frame: object) -> None:
        self.received = True

    def serve(self, log: DoorLog, serving: Callable[[], int]) -> int:
        """`serving`'s status, run on a thread of its own while the main thread waits on the pipe for its end or an
        interrupt, whichever comes first; an exception it raised is raised here."""
        outcome: list[int | BaseException] = []

        def run() -> None:
            try:
                outcome.append(serving())
            except BaseException as exc:
                outcome.append(exc)
            try:
                os.write(self.wake, b"\0")
            except BlockingIOError:
                pass  # the pipe is full of bytes the main thread has yet to read: it wakes on them all the same

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        while True:
            if self.received:
                log.end(INTERRUPTED, "an interrupt")
            if outcome:
                break
            os.read(self.woken, PIPE_READ)
        thread.join()
        if isinstance(outcome[0], BaseException):
            raise outcome[0]
        return outcome[0]


class Answers:
    """Every question a command asks a person at a terminal: `line` prints it on `to` and reads its answer, so whoever asks
    has this module loaded first. As a context, it ends the command with `INTERRUPTED` at an interrupt, on a line of its own:
    Python drops an interrupt raised while it imports, and one outside a `try` ends in a traceback.

    Each answer is read so that an interrupt always ends the wait. A blocking read in the main thread does not: a SIGINT
    that lands after Python last looked for one and before the read blocks is taken by the C-level handler, and the read
    then waits for a line that never comes. So, as `Interrupt` does for a door, the read runs on a thread of its own and
    the main thread waits on a pipe the signal's C-level handler writes a byte to (`signal.set_wakeup_fd`), before or
    after the reader blocks; the interrupt is then raised in the main thread as `KeyboardInterrupt`, between two
    statements.

    The handler and the wake-up descriptor are installed for the question and its wait alone: outside them, an interrupt
    is Python's own, `KeyboardInterrupt` where the main thread runs. A SIGINT the process inherited ignored (`nohup`, a
    background job) stays ignored, and the wait with it. The reader reads standard input's descriptor, never
    `sys.stdin`'s buffer: a reader still blocked when the process ends holds no lock the interpreter's shutdown takes.
    What one read brings past a line's end is kept for the next question. Used in the main thread."""

    def __init__(self, to: TextIO | None = None) -> None:
        self.to = to
        self.pending = b""
        self.ended = False

    def __enter__(self) -> Answers:
        return self

    def __exit__(self, kind: type[BaseException] | None, exc: BaseException | None, trace: TracebackType | None) -> None:
        if kind is KeyboardInterrupt:
            print(file=self.to)
            raise SystemExit(INTERRUPTED) from None

    @deal.pre(lambda self, question="": bool(question) or not is_terminal(sys.stdin),
              message="a person at a terminal is asked by the one who reads the answer")
    def line(self, question: str = "") -> str:
        """The next line typed after `question` is printed, its line ending kept, decoded as standard input decodes; `""` at
        the end of input. `KeyboardInterrupt` when an interrupt came since just before the question: the
        reader is left waiting, its pipe open, for a process that ends."""
        previous: Any = signal.getsignal(signal.SIGINT)
        if previous is signal.SIG_IGN:
            self._ask(question)
            return self._decoded(self._raw_line())
        received: list[int] = []
        woken, wake = os.pipe()
        os.set_blocking(wake, False)
        outcome: list[bytes | BaseException] = []

        def read() -> None:
            try:
                outcome.append(self._raw_line())
            except BaseException as exc:
                outcome.append(exc)
            try:
                os.write(wake, b"\0")
            except OSError:
                pass  # the pipe is full, the main thread waking on it all the same, or the wait is over and closed

        thread = threading.Thread(target=read, daemon=True)
        previous_fd = signal.set_wakeup_fd(wake, warn_on_full_buffer=False)
        try:
            signal.signal(signal.SIGINT, lambda signum, frame: received.append(signum))
            self._ask(question)
            thread.start()
            while not outcome and not received:
                os.read(woken, PIPE_READ)
        finally:
            signal.signal(signal.SIGINT, previous)
            signal.set_wakeup_fd(previous_fd)
        if received:
            raise KeyboardInterrupt  # the reader may still write to the pipe: it stays open while the process ends
        thread.join()
        os.close(woken)
        os.close(wake)
        if isinstance(outcome[0], BaseException):
            raise outcome[0]
        return self._decoded(outcome[0])

    def _ask(self, question: str) -> None:
        if question:
            print(question, end="", file=self.to, flush=True)

    @staticmethod
    def _decoded(raw: bytes) -> str:
        stream = sys.stdin
        return raw.decode(getattr(stream, "encoding", None) or "utf-8", getattr(stream, "errors", None) or "strict")

    def _raw_line(self) -> bytes:
        """Standard input's bytes up to and including the next LF, or to its end."""
        while b"\n" not in self.pending and not self.ended:
            chunk = os.read(sys.stdin.fileno(), PIPE_READ)
            if not chunk:
                self.ended = True
            self.pending += chunk
        end = self.pending.find(b"\n") + 1 or len(self.pending)
        found, self.pending = self.pending[:end], self.pending[end:]
        return found
