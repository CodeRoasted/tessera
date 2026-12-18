"""The suite's one writer of a log several processes append to: a shim's log, a recording git's, a hook's.

On Windows the C runtime's append (`open(path, "a")`, `os.O_APPEND`) seeks to the file's end, then writes, so two
processes appending at once write over each other's line, which is then lost: 8 processes appending 400 lines each to
one file kept 1 924, 2 127 and 2 186 of their 3 200 (hosted windows-2025, scratch run 50280950916, 2026-12-18), and a
test then counted a file never scanned (run 50260521840). A handle opened to append alone (`FILE_APPEND_DATA`) has the
OS land each write whole at the file's end. AC-189's harness rules (`tests/system/test_layout.py`) refuse any other
append in a source a test writes for another process."""

from __future__ import annotations

APPEND = '''

def _append(path, text):
    """`text` appended to `path` in one write that lands whole at the file's end (`tests/support/appending.py`)."""
    import os as _append_os

    if _append_os.name == "nt":
        import ctypes as _append_ctypes
        import msvcrt as _append_msvcrt
        from ctypes import wintypes as _append_types

        kernel32 = _append_ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateFileW.argtypes = [_append_types.LPCWSTR, _append_types.DWORD, _append_types.DWORD,
                                         _append_ctypes.c_void_p, _append_types.DWORD, _append_types.DWORD,
                                         _append_types.HANDLE]
        kernel32.CreateFileW.restype = _append_types.HANDLE
        # FILE_APPEND_DATA, shared for read, write and delete, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL.
        handle = kernel32.CreateFileW(_append_os.fspath(path), 0x4, 0x7, None, 4, 0x80, None)
        if handle == _append_types.HANDLE(-1).value:
            raise _append_ctypes.WinError(_append_ctypes.get_last_error())
        fd = _append_msvcrt.open_osfhandle(handle, _append_os.O_WRONLY | _append_os.O_BINARY)
    else:
        fd = _append_os.open(path, _append_os.O_WRONLY | _append_os.O_APPEND | _append_os.O_CREAT)
    try:
        _append_os.write(fd, text.encode("utf-8"))
    finally:
        _append_os.close(fd)
'''
"""The source of `_append(path, text)`, added to the front of a source written for another process. It imports only
the standard library, so a shim run without `tessr` on its path (a git wrapper, a command a shell runs) appends the
same way, and it holds no brace, so it joins a template filled by `str.format` unchanged."""
