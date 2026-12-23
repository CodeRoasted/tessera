"""The package that carries the native command (ADR-3.2.1, AC-draft-feeced-5): the wheel of Linux x86-64 is the pure
one plus one program, `tessr`, which holds the code of no library, names nothing of the machine that built it, and is
the same bytes wherever it is built. An install from source compiles nothing and runs in Python.

The build digest covers every file of the package directory (ADR-3.2), so the program lies outside it: a machine with
the program and one without are of one build, and their commands share an engine."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from email.parser import BytesParser
from pathlib import Path

import pytest

from support.builds import built_wheel
from support.native import (LINUX_X86_64, Bench, Install, assert_alike, by_itself, install, native_wheel, source_tree,
                            witnessed)
from support.world import REPO, executable, run_bounded, windows_environment, write_lf

pytestmark = [LINUX_X86_64, pytest.mark.reads_repository]

ELF = b"\x7fELF"
NO_BUILD = "no native build for this platform"
# Not `rustc`: pip asks it its version, to name it to the index.
COMPILERS = ("cc", "c99", "gcc", "g++", "clang", "tcc", "zig", "as", "ld", "make", "cmake", "ninja", "meson")


@dataclass(frozen=True)
class Wheel:
    path: Path
    files: dict[str, bytes]

    @classmethod
    def read(cls, path: Path) -> "Wheel":
        with zipfile.ZipFile(path) as archive:
            return cls(path, {name: archive.read(name) for name in archive.namelist()})

    def info(self, name: str) -> bytes:
        (found,) = [data for path, data in self.files.items() if re.fullmatch(rf"[^/]+\.dist-info/{name}", path)]
        return found

    @property
    def package(self) -> dict[str, bytes]:
        return {path: data for path, data in self.files.items() if path.startswith("tessr/")}

    @property
    def programs(self) -> dict[str, bytes]:
        return {path: data for path, data in self.files.items() if data[:4] == ELF}


@pytest.fixture(scope="module")
def native(tmp_path_factory) -> Wheel:
    return Wheel.read(native_wheel(tmp_path_factory.mktemp("native-wheel")))


@pytest.fixture(scope="module")
def pure(tmp_path_factory) -> Wheel:
    return Wheel.read(built_wheel(tmp_path_factory.mktemp("pure-wheel")))


def program_of(wheel: Wheel) -> bytes:
    """The wheel's one native program."""
    assert len(wheel.programs) == 1, f"{wheel.path.name} holds {len(wheel.programs)} native programs, not one"
    return next(iter(wheel.programs.values()))


# -- what the wheel holds ------------------------------------------------------------------------------------------------

def test_the_native_wheel_is_named_for_linux_x86_64_and_for_every_python(native):
    """An installer gives it to this platform alone, and to each CPython the package supports."""
    tags = BytesParser().parsebytes(native.info("WHEEL")).get_all("Tag")
    assert tags, native.info("WHEEL")
    for tag in tags:
        python, abi, on = tag.split("-")
        assert (python, abi) == ("py3", "none") and re.fullmatch(r"(many|musl)?linux(_\w+)?_x86_64", on), tag
    assert native.path.name.rpartition("-")[2] != "any.whl", native.path.name


def test_the_program_is_installed_as_tessr_and_can_be_run(native, tmp_path):
    installed = install(native.path, tmp_path / "venv")
    data = installed.program.read_bytes()
    assert data[:4] == ELF, f"the installed tessr is no native program: it begins {data[:40]!r}"
    assert data == program_of(native), "the installed tessr is not the wheel's program"
    assert stat.S_IMODE(installed.program.stat().st_mode) & 0o111 == 0o111, oct(installed.program.stat().st_mode)
    ran = run_bounded([str(installed.program), "--version"], cwd=tmp_path, env={**windows_environment()}, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0 and ran.stdout.startswith("tessr "), ran


def test_the_program_lies_outside_the_package_whose_bytes_are_the_pure_wheels(native, pure):
    assert native.programs, f"{native.path.name} holds no native program"
    assert not [path for path in native.programs if path in native.package], sorted(native.programs)
    differ = sorted(path for path in native.package.keys() | pure.package.keys()
                    if native.package.get(path) != pure.package.get(path))
    assert not differ, f"the package directory differs between the two wheels: {differ[:5]}"


def test_the_two_wheels_state_the_same_package_and_no_requirement(native, pure):
    """Its version, its licence and its texts are one, whatever carries it."""
    assert native.programs, f"{native.path.name} holds no native program"
    assert native.info("METADATA") == pure.info("METADATA")
    assert BytesParser().parsebytes(native.info("METADATA")).get_all("Requires-Dist") is None
    texts = [{path.partition("/licenses/")[2]: data for path, data in wheel.files.items() if "/licenses/" in path}
             for wheel in (native, pure)]
    assert texts[0] == texts[1] and sorted(texts[0]) == ["LICENSE", "LICENSES/MIT-0.txt", "LICENSES/Unicode-3.0.txt"]


def test_the_record_lists_every_file_of_the_native_wheel_with_its_digest(native):
    assert native.programs, f"{native.path.name} holds no native program"
    rows = {row[0]: row[1:] for row in csv.reader(io.StringIO(native.info("RECORD").decode("utf-8")))}
    assert rows.keys() == native.files.keys()
    for path, data in native.files.items():
        if path.endswith(".dist-info/RECORD"):
            continue
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
        assert rows[path] == [f"sha256={digest}", str(len(data))], path


# -- what the program is made of ---------------------------------------------------------------------------------------

def segments(program: bytes) -> list[tuple[int, int, int]]:
    """The kind, offset and size of each segment of a 64-bit little-endian ELF file."""
    assert program[:6] == ELF + b"\x02\x01" and struct.unpack_from("<H", program, 18)[0] == 62, "not for x86-64"
    begin, = struct.unpack_from("<Q", program, 32)
    size, count = struct.unpack_from("<HH", program, 54)
    found = []
    for at in range(begin, begin + size * count, size):
        kind, _, offset, _, _, length = struct.unpack_from("<IIQQQQ", program, at)
        found.append((kind, offset, length))
    return found


def test_the_program_needs_no_shared_library(native):
    """It names no loader, and no library in a dynamic section when it has one."""
    needed = 0
    for kind, offset, length in segments(program_of(native)):
        assert kind != 3, "the program names a loader, so it links to a shared library"
        if kind == 2:
            entries = struct.iter_unpack("<qQ", program_of(native)[offset:offset + length])
            needed += sum(tag == 1 for tag, _ in entries)
    assert needed == 0, f"the program needs {needed} shared libraries"


LIBRARY_MARKS = {"glibc": (rb"GNU C Library", rb"\bGLIBC_[A-Z0-9.]+\b", rb"glibc[ -.]", rb"\bLOCPATH\b", rb"/usr/lib/locale"),
                 "musl": (rb"musl", rb"No error information"),
                 "dietlibc": (rb"diet ?libc",), "OpenSSL": (rb"OpenSSL", rb"CRYPTOGAMS"),
                 "a text of a licence": (rb"(?i)copyright", rb"(?i)general public licen[cs]e")}
"""What a program that holds each library's code shows. A static link puts the library itself in the wheel, with its
licence: the GNU C Library's asks for its source, or the program's objects, beside every copy."""


def test_the_program_holds_the_code_of_no_library(native):
    program = program_of(native)
    held = {name: [found[0] for mark in marks if (found := re.search(mark, program))]
            for name, marks in LIBRARY_MARKS.items()}
    held = {name: found for name, found in held.items() if found}
    assert not held, f"the program carries the code of another project, whose licence the wheel does not state: {held}"


def test_the_marks_of_a_library_are_found_in_a_program_that_holds_one(tmp_path):
    """The test above can fail: a program linked to the C library statically shows it."""
    if shutil.which("cc") is None:
        pytest.skip("no C compiler")
    write_lf(tmp_path / "one.c", "#include <stdio.h>\nint main(void) { return printf(\"one\\n\") < 0; }\n")
    built = run_bounded(["cc", "-static", "-s", "-o", "one", "one.c"], cwd=tmp_path, capture_output=True)
    if built.returncode != 0:
        pytest.skip("no static C library")
    program = (tmp_path / "one").read_bytes()
    assert any(re.search(mark, program) for mark in LIBRARY_MARKS["glibc"] + LIBRARY_MARKS["musl"])


# -- the same bytes wherever it is built -------------------------------------------------------------------------------

def test_the_native_wheel_is_the_same_bytes_wherever_and_whenever_it_is_built(tmp_path):
    """Two builds of one tree: in folders of other names and lengths, files of other times, another user's home, clock
    zone, locale, file mode mask and temporary directory. The program names none of it."""
    built = []
    for at, (folder, env, mask) in enumerate(((tmp_path / "a", {}, "022"), (
            tmp_path / "another folder" / ("deep" * 10), {"TZ": "Asia/Tokyo", "LC_ALL": "C", "USER": "someone",
                                                          "LOGNAME": "someone", "HOSTNAME": "elsewhere"}, "077"))):
        folder.mkdir(parents=True)
        tree = source_tree(folder / "tree")
        for path in tree.rglob("*"):
            os.utime(path, (1_000_000_000 + at * 86_400 * 400,) * 2)
        scratch = folder / "tmp"
        scratch.mkdir()
        old = os.umask(int(mask, 8))
        try:
            wheel = native_wheel(folder / "out", tree, {**os.environ, **env, "TMPDIR": str(scratch)})
        finally:
            os.umask(old)
        built.append(Wheel.read(wheel))
    first, second = built
    program = program_of(first)
    assert program == program_of(second), "the program differs between two builds of one tree"
    for name in (str(tmp_path), str(REPO), os.path.expanduser("~"), "someone", "elsewhere"):
        assert name.encode() not in program and name.encode() not in program_of(second), f"the program names {name}"
    assert first.path.name == second.path.name
    differ = sorted(path for path in first.files.keys() | second.files.keys()
                    if first.files.get(path) != second.files.get(path))
    assert not differ, f"files that differ between two builds of one tree: {differ}"
    assert first.path.read_bytes() == second.path.read_bytes(), "the two archives differ, their files being the same"


# -- the pure wheel, and what an installer does with the two -----------------------------------------------------------

def test_an_install_from_source_compiles_nothing_and_answers_as_the_native_one(world, tmp_path, native, monkeypatch):
    """With a compiler on the `PATH`, which a build that wanted one would find: none is run."""
    called = tmp_path / "compilers.log"
    shims = tmp_path / "shims"
    shims.mkdir()
    for name in COMPILERS:
        write_lf(shims / name, f"#!/bin/sh\necho {name} >> '{called}'\nexit 1\n")
        (shims / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{shims}{os.pathsep}{os.environ['PATH']}")
    made = Wheel.read(built_wheel(tmp_path / "wheel"))
    assert made.path.name.endswith("-py3-none-any.whl") and not made.programs and not called.exists(), made.path.name
    in_python = Bench(world, install(made.path, tmp_path / "pure-venv"))
    beside = Bench(world, install(native.path, tmp_path / "native-venv"), in_python.clone)
    for argv in (("find", "dec", "ledger"), ("brief", "DEC-1", "--json"), ("brief", "DEC-99"), ("status",)):
        assert_alike(beside.native(*argv), in_python.native(*argv), "the two installs, one engine")
    status = json.loads(in_python.python("system", "engine", "status", "--json").out)["in_python"]
    told = in_python.native("status")
    assert b"notice[native]" not in told.out + told.err, told
    in_python.stopped()
    in_python.warm()
    status = json.loads(in_python.python("system", "engine", "status", "--json").out)["in_python"]
    assert status["command"] == NO_BUILD, status
    by_itself(beside.native("find", "dec", "ledger"), "the native install, an engine the pure one started")


def pip(python: Path, *argv: str) -> None:
    ran = run_bounded([sys.executable, "-m", "pip", "--python", str(python), "--disable-pip-version-check", *argv],
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"pip {' '.join(argv)}: {ran.stderr}"


def test_one_wheel_replaces_the_other_and_an_uninstall_leaves_no_command(world, tmp_path, native, pure):
    """A platform gains or loses its native build between two versions: the install that follows is whole."""
    installed = install(native.path, tmp_path / "venv")
    bench = Bench(world, installed)
    expected = bench.warm()
    seen = []
    for wheel in (native, pure, native):
        pip(installed.python, "install", "--quiet", "--no-deps", "--no-index", "--force-reinstall", str(wheel.path))
        assert_alike(bench.native("brief", "DEC-1"), expected, f"{wheel.path.name} installed over the other")
        seen.append(installed.program.read_bytes()[:4] == ELF)
    assert seen == [True, False, True], f"a native tessr after each of the native, pure and native wheels: {seen}"
    bench.stopped()
    pip(installed.python, "uninstall", "--quiet", "--yes", "tessr")
    left = sorted(path.name for path in installed.program.parent.iterdir() if "tessr" in path.name)
    assert not left, f"the uninstall left {left} in {installed.program.parent}"


UV = executable(Path(sys.executable).parent, "uv")


@pytest.mark.skipif(not UV.exists(), reason="uv is not installed")
def test_uv_installs_the_native_program_as_the_one_command(world, tmp_path, native):
    """`uv tool install tessr`, the guide's line, with this wheel in the index's place: `tessr` is a
    link to the program."""
    env = {**windows_environment(), "HOME": str(world.root / "home"), "PATH": "/usr/bin:/bin", "UV_TOOL_DIR": str(tmp_path / "tools"),
           "UV_TOOL_BIN_DIR": str(tmp_path / "bin"), "UV_CACHE_DIR": str(tmp_path / "cache")}
    put = subprocess.run([str(UV), "tool", "install", "--offline", "--no-config", "--python", sys.executable,
                          str(native.path)], env=env, capture_output=True, encoding="utf-8", timeout=600)
    assert put.returncode == 0, put.stderr
    program = tmp_path / "bin/tessr"
    (package,) = (tmp_path / "tools").glob("tessr/lib/python3*/site-packages/tessr")
    placed: Install = witnessed(program, tmp_path / "tools/tessr/bin/python", package)
    bench = Bench(world, placed)
    bench.warm()
    by_itself(bench.both("find", "dec", "ledger"), "installed by uv")
