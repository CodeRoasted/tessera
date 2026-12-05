"""AC-193: only the engine's own account reads its key or takes its port (ADR-3.2). `engine.json` is mode 0600 on
Linux and macOS whatever the umask and the directory's mode, and on Windows carries a protected DACL with one ACE,
full control for the engine's user SID, from the temporary file's creation, whatever the directory grants; a second
socket cannot bind the engine's address and port; a proof under a key that differs in its last character is refused
as no proof is."""

from __future__ import annotations

import errno
import http.client
import json
import os
import socket
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from support.serving import credential
from support.world import clone_of, local_repo_with

POSIX = pytest.mark.skipif(os.name == "nt", reason="Windows does not enforce the file mode; its arm reads the DACL")
WINDOWS = pytest.mark.skipif(os.name != "nt", reason="a DACL is Windows's")
WSAEACCES = 10013
DEC = {"docs/dec/DEC-1.md": "# DEC-1 — First\n"}


def endpoint(repo: Path) -> dict:
    return json.loads((repo / ".git/tessera/engine.json").read_bytes())


def started_under_umask(world, repo: Path, umask: int) -> None:
    """The clone's engine started by `tessr status` from a process whose umask is `umask`."""
    world.tessr(repo, "system", "engine", "stop")
    proc = subprocess.run([sys.executable, "-m", "tessr", "status"], cwd=repo, env=world.env, capture_output=True,
                          encoding="utf-8", timeout=120, preexec_fn=lambda: os.umask(umask))
    assert proc.returncode == 0, proc.stderr


@POSIX
@pytest.mark.parametrize("umask", [0o000, 0o022], ids=["umask-000", "umask-022"])
def test_ac193_engine_json_is_mode_0600_owned_by_the_engines_user(world, umask):
    repo = local_repo_with(world, DEC)
    (repo / ".git/tessera").chmod(0o755)
    started_under_umask(world, repo, umask)
    found = os.lstat(repo / ".git/tessera/engine.json")
    assert stat.S_ISREG(found.st_mode) and stat.S_IMODE(found.st_mode) == 0o600, oct(found.st_mode)
    assert found.st_uid == os.getuid(), (found.st_uid, os.getuid())


def windows_security():
    """`(user SID, read SDDL of a path's DACL, set a path's DACL from SDDL, the SDDL Windows writes for an SDDL)`
    through ctypes, never icacls. Windows writes a well-known account's SID as its alias (the built-in Administrator's,
    `S-1-5-21-…-500`, as `LA`, the account a hosted runner's job runs as), so an expected DACL is compared in the form
    Windows writes it."""
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    dacl_information, sddl_revision = 0x4, 1
    for name, argtypes in (
            ("GetFileSecurityW", [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                  ctypes.POINTER(wintypes.DWORD)]),
            ("SetFileSecurityW", [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]),
            ("ConvertSecurityDescriptorToStringSecurityDescriptorW",
             [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p]),
            ("ConvertStringSecurityDescriptorToSecurityDescriptorW",
             [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p])):
        getattr(advapi32, name).argtypes = argtypes
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]

    def text_of(descriptor) -> str:
        text = wintypes.LPWSTR()
        assert advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            descriptor, sddl_revision, dacl_information, ctypes.byref(text), None), ctypes.get_last_error()
        try:
            return text.value
        finally:
            kernel32.LocalFree(text)

    def read(path: Path) -> str:
        needed = wintypes.DWORD()
        advapi32.GetFileSecurityW(str(path), dacl_information, None, 0, ctypes.byref(needed))
        buffer = ctypes.create_string_buffer(needed.value)
        assert advapi32.GetFileSecurityW(str(path), dacl_information, buffer, needed, ctypes.byref(needed)), (
            ctypes.get_last_error())
        return text_of(buffer)

    def written(sddl: str) -> str:
        descriptor = ctypes.c_void_p()
        assert advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, sddl_revision, ctypes.byref(descriptor), None), ctypes.get_last_error()
        try:
            return text_of(descriptor)
        finally:
            kernel32.LocalFree(descriptor)

    def write(path: Path, sddl: str) -> None:
        descriptor = ctypes.c_void_p()
        assert advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, sddl_revision, ctypes.byref(descriptor), None), ctypes.get_last_error()
        try:
            assert advapi32.SetFileSecurityW(str(path), dacl_information, descriptor), ctypes.get_last_error()
        finally:
            kernel32.LocalFree(descriptor)

    sid = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, encoding="utf-8",
                         check=True, timeout=60).stdout.strip().split(",")[-1].strip('"')
    return sid, read, write, written


@WINDOWS
def test_ac193_engine_json_holds_one_ace_for_the_engines_user(world, tmp_path):
    sid, read, write, written = windows_security()
    owner_alone = written(f"D:P(A;;FA;;;{sid})")
    shared = tmp_path / "shared"
    shared.mkdir()
    write(shared, f"D:P(A;OICI;FA;;;{sid})(A;OICI;FR;;;BU)")
    assert "(A;OICI;FR;;;BU)" in read(shared), read(shared)
    world.root = shared
    repo = local_repo_with(world, DEC)
    served = world.tessr(repo, "status")
    assert served.code == 0, served.err
    assert read(repo / ".git/tessera/engine.json") == owner_alone, (read(repo / ".git/tessera/engine.json"), owner_alone)
    from tessr.foundation.runtime import _create_private
    fresh = repo / ".git/tessera/.probe.tmp"
    fd = _create_private(fresh)
    try:
        assert read(fresh) == owner_alone, f"the temporary file before any byte: {read(fresh)}, not {owner_alone}"
    finally:
        os.close(fd)
        fresh.unlink()


def request(info: dict, credentials: dict[str, str]) -> int:
    """`GET /v1/status` with `credentials`, the request's `Authorization` and nonce (UG-21.1); its status."""
    connection = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=30)
    connection.request("GET", "/v1/status", headers={"X-Tessera-API": "1", "X-Tessera-Build": info["build"],
                                                     **credentials})
    status = connection.getresponse().status
    connection.close()
    return status


def test_ac193_no_second_socket_takes_the_port_and_a_proof_under_a_near_key_is_refused(world):
    repo = local_repo_with(world, DEC)
    assert world.tessr(repo, "status").code == 0
    info = endpoint(repo)
    intruder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        intruder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        with pytest.raises(OSError) as refused:
            intruder.bind(("127.0.0.1", info["port"]))
    finally:
        intruder.close()
    expected = WSAEACCES if os.name == "nt" else errno.EADDRINUSE
    assert getattr(refused.value, "winerror", None) == expected or refused.value.errno == expected, refused.value
    own = credential(info["key"], clone_of(repo), "GET", "/v1/status")
    assert request(info, own) == 200, "the engine stopped answering its own client"
    near = info["key"][:-1] + ("0" if info["key"][-1] != "0" else "1")
    assert request(info, credential(near, clone_of(repo), "GET", "/v1/status")) == request(info, {}) == 403
