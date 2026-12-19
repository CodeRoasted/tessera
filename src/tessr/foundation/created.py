"""When this process was created, as the system reports it (ADR-22.2.4): the hook door counts its deadline from that
instant, since what the user waits for is the hook process, spawn to exit, and starting the interpreter alone can take
most of a second on a loaded machine.

- Windows: `GetProcessTimes` of the current process, against `GetSystemTimePreciseAsFileTime`, both in 100 ns units
  of the same clock.
- Linux: `/proc/self/stat`'s `starttime`, in clock ticks since the boot, against `CLOCK_BOOTTIME`, the time since the
  same boot: the boot time `/proc/stat` writes is whole seconds, too coarse for a deadline of 1 000 ms.
- macOS: `sysctl` of `KERN_PROC_PID`, whose `kinfo_proc` begins with the process's start as a `timeval`, against the
  wall clock.

Anywhere else, or when the system answers nothing usable, there is no creation instant, and the caller counts from its
own first line."""

from __future__ import annotations

import os
import sys
import time


def created() -> float | None:
    """The `time.monotonic()` instant this process was created at, None when the system reports none: its age, read
    from the system, subtracted from now. An age below zero, which only a clock set back can give, reports none."""
    age = _age()
    if age is None or age < 0:
        return None
    return time.monotonic() - age


def _age() -> float | None:
    try:
        if os.name == "nt":
            return _windows_age()
        if sys.platform.startswith("linux"):
            return _linux_age()
        if sys.platform == "darwin":
            return _darwin_age()
    except (OSError, ValueError, IndexError, AttributeError):
        return None
    return None


def _windows_age() -> float | None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4]
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    kernel32.GetSystemTimePreciseAsFileTime.argtypes = [ctypes.POINTER(wintypes.FILETIME)]
    kernel32.GetSystemTimePreciseAsFileTime.restype = None
    creation, ended, kernel, user, now = (wintypes.FILETIME() for _ in range(5))
    if not kernel32.GetProcessTimes(kernel32.GetCurrentProcess(), ctypes.byref(creation), ctypes.byref(ended),
                                    ctypes.byref(kernel), ctypes.byref(user)):
        return None
    kernel32.GetSystemTimePreciseAsFileTime(ctypes.byref(now))

    def units(filetime: wintypes.FILETIME) -> int:
        return (filetime.dwHighDateTime << 32) | filetime.dwLowDateTime

    return (units(now) - units(creation)) / 10_000_000


def _linux_age() -> float | None:
    with open("/proc/self/stat", "rb") as stat:
        line = stat.read()
    fields = line[line.rindex(b")") + 2:].split()
    starttime = int(fields[19])  # field 22 of proc(5); the fields after the name begin at field 3
    return time.clock_gettime(time.CLOCK_BOOTTIME) - starttime / os.sysconf("SC_CLK_TCK")


KINFO_PROC_BYTES = 648
"""The size of macOS's `struct kinfo_proc`, the buffer `sysctl` of `KERN_PROC_PID` fills."""


def _darwin_age() -> float | None:
    import ctypes
    import ctypes.util

    path = ctypes.util.find_library("c")
    if path is None:
        return None
    libc = ctypes.CDLL(path, use_errno=True)
    name = (ctypes.c_int * 4)(1, 14, 1, os.getpid())  # CTL_KERN, KERN_PROC, KERN_PROC_PID, this process
    buffer = ctypes.create_string_buffer(KINFO_PROC_BYTES)
    size = ctypes.c_size_t(KINFO_PROC_BYTES)
    if libc.sysctl(name, 4, buffer, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0 or size.value < 16:
        return None
    seconds = ctypes.c_int64.from_buffer(buffer, 0).value  # kp_proc.p_starttime.tv_sec
    micros = ctypes.c_int32.from_buffer(buffer, 8).value  # kp_proc.p_starttime.tv_usec
    if seconds <= 0:
        return None
    return time.time() - (seconds + micros / 1_000_000)
