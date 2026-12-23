"""One system call of a program made to fail, on Linux x86-64: `python failing.py <record> <index> <errno> <program>
<argument>…` runs the program under `ptrace` and gives its call number `index` the error `errno` in place of the call;
an index below zero fails none. It writes to `record` the number of every call the program made, in order (`calls`), and
each path it named in one (`paths`), and exits as the program did, by the same signal when one ended it.

The program is let go the moment it becomes another program: what fails is a call of its own, never one of the Python
it handed over to. A program that runs out of memory, of descriptors or of disk meets one refused call; this makes each
in turn, the same at every run, with no limit to tune."""

from __future__ import annotations

import ctypes
import json
import os
import signal
import sys

TRACEME, CONT, SYSCALL, SETOPTIONS, GETREGS, SETREGS, DETACH = 0, 7, 24, 0x4200, 12, 13, 17
SYSGOOD, TRACE_EXEC, EXITKILL = 0x1, 0x10, 0x100000
EXEC_EVENT = 4
RAX, ORIG_RAX = 10, 15
"""The places of the two registers in `struct user_regs_struct` of x86-64, by eight bytes."""

RSI, RDI = 13, 14
PATHS = {2: (RDI,), 4: (RDI,), 6: (RDI,), 21: (RDI,), 59: (RDI,), 80: (RDI,), 89: (RDI,), 257: (RSI,), 262: (RSI,),
         267: (RSI,), 269: (RSI,), 322: (RSI,), 332: (RSI,), 437: (RSI,), 439: (RSI,), 254: (RSI,)}
"""The registers that hold a path, by the number of each call that opens, reads the state of, runs, enters or watches
a file."""

_libc = ctypes.CDLL(None, use_errno=True)
_libc.ptrace.argtypes = (ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
_libc.ptrace.restype = ctypes.c_long


def _ptrace(request: int, pid: int, data: object = 0) -> None:
    if _libc.ptrace(request, pid, None, data) == -1:
        error = ctypes.get_errno()
        raise OSError(error, f"ptrace {request}: {os.strerror(error)}")


def _text(pid: int, address: int) -> str:
    """The text that ends with a NUL at `address` of the process, read a page at a time."""
    told = b""
    with open(f"/proc/{pid}/mem", "rb", 0) as memory:
        while b"\0" not in told and len(told) < 8192:
            try:
                memory.seek(address + len(told))
                part = memory.read(4096 - (address + len(told)) % 4096)
            except (OSError, ValueError, OverflowError):
                break
            if not part:
                break
            told += part
    return os.fsdecode(told.partition(b"\0")[0])


def run(record: str, index: int, error: int, argv: list[str]) -> int:
    """The wait status `argv` ended with."""
    pid = os.fork()
    if pid == 0:
        try:
            _ptrace(TRACEME, 0)
            os.kill(os.getpid(), signal.SIGSTOP)
            os.execv(argv[0], argv)
        finally:
            os._exit(126)
    os.waitpid(pid, 0)
    _ptrace(SETOPTIONS, pid, SYSGOOD | TRACE_EXEC | EXITKILL)
    registers = (ctypes.c_uint64 * 27)()
    calls: list[int] = []
    paths: list[str] = []
    running = entered = False
    given = 0
    while True:
        _ptrace(SYSCALL if running else CONT, pid, given)
        given = 0
        _, status = os.waitpid(pid, 0)
        if not os.WIFSTOPPED(status):
            break
        stopped = os.WSTOPSIG(status)
        if status >> 16 == EXEC_EVENT:
            if running:
                _ptrace(DETACH, pid)
                _, status = os.waitpid(pid, 0)
                break
            running = entered = True  # the program begins: the next stop is the end of the exec that started it
        elif stopped == signal.SIGTRAP | 0x80:
            entered = not entered
            _ptrace(GETREGS, pid, registers)
            if entered:
                calls.append(registers[ORIG_RAX])
                paths += [_text(pid, registers[held]) for held in PATHS.get(registers[ORIG_RAX], ())]
                if len(calls) - 1 == index:
                    registers[ORIG_RAX] = 2**64 - 1
                    _ptrace(SETREGS, pid, registers)
            elif len(calls) - 1 == index:
                registers[RAX] = 2**64 - error
                _ptrace(SETREGS, pid, registers)
        else:
            given = stopped
    with open(record, "w", encoding="ascii") as file:
        json.dump({"calls": calls, "paths": paths}, file)
    return status


if __name__ == "__main__":
    ended = run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
    if os.WIFSIGNALED(ended):
        signal.signal(os.WTERMSIG(ended), signal.SIG_DFL)
        os.kill(os.getpid(), os.WTERMSIG(ended))
    sys.exit(os.waitstatus_to_exitcode(ended))
