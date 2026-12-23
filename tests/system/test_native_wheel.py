"""The package that carries the native command (ADR-3.2.1.1, AC-605): the wheel of Linux x86-64 is the pure
one plus one program, `tessr`, which holds the code of no library, names nothing of the machine that built it, and is
the same bytes wherever it is built. An install from source compiles nothing and runs in Python. Every installer gives
the program to the machines it runs on, and a release holds the two wheels and the source package.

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
import tarfile
import tomllib
import zipfile
from dataclasses import dataclass
from email.parser import BytesParser
from pathlib import Path
from typing import Any

import pytest

from support.builds import built_wheel
from support.native import (LINUX_X86_64, Bench, Install, assert_alike, by_itself, by_python, install, native_wheel, source_tree,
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

TAGS = {"py3-none-manylinux_2_17_x86_64", "py3-none-musllinux_1_1_x86_64"}


def test_the_native_wheel_is_tagged_for_linux_x86_64_and_for_every_python(native):
    # refs: AC-605
    """The two tags PyPI accepts for a program that needs no C library, in the file's name and in `WHEEL`."""
    tags = BytesParser().parsebytes(native.info("WHEEL")).get_all("Tag")
    assert sorted(tags) == sorted(TAGS), tags
    python, abi, platforms = native.path.name.removesuffix(".whl").split("-")[-3:]
    assert {f"{python}-{abi}-{platform}" for platform in platforms.split(".")} == TAGS, native.path.name


def test_the_program_is_installed_as_tessr_and_can_be_run(native, tmp_path):
    # refs: AC-605
    installed = install(native.path, tmp_path / "venv")
    data = installed.program.read_bytes()
    assert data[:4] == ELF, f"the installed tessr is no native program: it begins {data[:40]!r}"
    assert data == program_of(native), "the installed tessr is not the wheel's program"
    assert stat.S_IMODE(installed.program.stat().st_mode) & 0o111 == 0o111, oct(installed.program.stat().st_mode)
    ran = run_bounded([str(installed.program), "--version"], cwd=tmp_path, env={**windows_environment()}, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0 and ran.stdout.startswith("tessr "), ran


def test_the_program_lies_outside_the_package_whose_bytes_are_the_pure_wheels(native, pure):
    # refs: AC-605
    assert native.programs, f"{native.path.name} holds no native program"
    assert not [path for path in native.programs if path in native.package], sorted(native.programs)
    differ = sorted(path for path in native.package.keys() | pure.package.keys()
                    if native.package.get(path) != pure.package.get(path))
    assert not differ, f"the package directory differs between the two wheels: {differ[:5]}"


def test_the_two_wheels_state_the_same_package_and_no_requirement(native, pure):
    # refs: AC-605
    """Its version, its licence and its texts are one, whatever carries it."""
    assert native.programs, f"{native.path.name} holds no native program"
    assert native.info("METADATA") == pure.info("METADATA")
    assert BytesParser().parsebytes(native.info("METADATA")).get_all("Requires-Dist") is None
    texts = [{path.partition("/licenses/")[2]: data for path, data in wheel.files.items() if "/licenses/" in path}
             for wheel in (native, pure)]
    assert texts[0] == texts[1] and sorted(texts[0]) == ["LICENSE", "LICENSES/MIT-0.txt", "LICENSES/Unicode-3.0.txt"]


def test_the_record_lists_every_file_of_the_native_wheel_with_its_digest(native):
    # refs: AC-605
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
    # refs: AC-605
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
    # refs: AC-605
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
    # refs: AC-605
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
    # refs: AC-605
    """With a compiler on the `PATH`, which a build that wanted one would find: none is run. The two installs are of one
    build, so either one's engine answers both."""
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
    in_python.stopped()
    told = in_python.native("status")
    assert b"notice[native]" not in told.out + told.err, told
    for argv in (("find", "dec", "ledger"), ("brief", "DEC-1", "--json"), ("brief", "DEC-99")):
        assert_alike(beside.native(*argv), in_python.native(*argv), "the two installs, one engine")
    for run in (in_python.native, in_python.python):
        parts = json.loads(run("system", "engine", "status", "--json").out)["in_python"]
        assert parts == dict.fromkeys(("command", "search", "hint"), NO_BUILD), parts
    beside.stopped()
    beside.served("find", "dec", "ledger", where="the native install, its own engine serving")


SOURCE_OF_A_PROGRAM = re.compile(r"\.(c|h|s|S|o|a|so|cc|cpp|hpp|zig|rs)$")


def test_the_source_package_holds_no_c_and_builds_the_pure_wheel(tmp_path):
    # refs: AC-605
    """The tree holds the program's source, and the source package leaves it out: what `pip` builds from it is the pure
    wheel, on any machine."""
    listed = run_bounded(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True).stdout.decode().split("\0")
    assert [name for name in listed if SOURCE_OF_A_PROGRAM.search(name)], "the tree holds no source of a program"
    uv = needed(UV, "uv")
    run_bounded([str(uv), "build", "--sdist", "--no-config", "--out-dir", str(tmp_path / "out"),
                 str(source_tree(tmp_path / "tree"))], capture_output=True, check=True)
    (sdist,) = (tmp_path / "out").glob("*.tar.gz")
    with tarfile.open(sdist) as archive:
        names = archive.getnames()
        held = [name for name in names if SOURCE_OF_A_PROGRAM.search(name) or
                ((member := archive.extractfile(name)) is not None and member.read(4) == ELF)]
    assert not held, f"the source package holds {held}"
    built = Wheel.read(built_wheel(tmp_path / "built", sdist))
    assert built.path.name.endswith("-py3-none-any.whl") and not built.programs, built.path.name


def pip(python: Path, *argv: str) -> None:
    ran = run_bounded([sys.executable, "-m", "pip", "--python", str(python), "--disable-pip-version-check", *argv],
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"pip {' '.join(argv)}: {ran.stderr}"


def test_one_wheel_replaces_the_other_and_an_uninstall_leaves_no_command(world, tmp_path, native, pure):
    # refs: AC-605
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
    bench.served("brief", "DEC-1", where="the native wheel over the pure one")
    bench.stopped()
    pip(installed.python, "uninstall", "--quiet", "--yes", "tessr")
    left = sorted(path.name for path in installed.program.parent.iterdir() if "tessr" in path.name)
    assert not left, f"the uninstall left {left} in {installed.program.parent}"


# -- what each installer gives a user -------------------------------------------------------------------------------------

UV = executable(Path(sys.executable).parent, "uv")
PIPX = executable(Path(sys.executable).parent, "pipx")


def needed(tool: Path, name: str) -> Path:
    if not tool.exists():
        pytest.skip(f"{name} is not installed")
    return tool


def assert_works(bench: Bench, where: str, **options: Any) -> None:
    """A read is served by the program, and another command reaches the Python the install came with: only that one
    writes its starts down (`witnessed`)."""
    bench.served("find", "dec", "ledger", where=where, **options)
    other = bench.both("resolve", "DEC-1", where=where, **options)
    assert other.code == 0
    by_python(other, where)


def ran_by(command: list[str], env: dict[str, str]) -> None:
    ran = subprocess.run(command, env=env, capture_output=True, encoding="utf-8", timeout=600)
    assert ran.returncode == 0, f"{' '.join(command)}: {ran.stdout}{ran.stderr}"


def installer_environment(world, tmp_path: Path) -> dict[str, str]:
    """An environment whose every installer directory lies under the test's own."""
    return {**windows_environment(), "HOME": str(world.root / "home"), "PATH": "/usr/bin:/bin",
            "UV_TOOL_DIR": str(tmp_path / "tools"), "UV_TOOL_BIN_DIR": str(tmp_path / "bin"),
            "UV_CACHE_DIR": str(tmp_path / "cache"), "PIPX_HOME": str(tmp_path / "pipx"),
            "PIPX_BIN_DIR": str(tmp_path / "bin"), "PIPX_MAN_DIR": str(tmp_path / "man"),
            "PIPX_DEFAULT_PYTHON": sys.executable, "PIP_CACHE_DIR": str(tmp_path / "pip-cache")}


def test_a_virtual_environment_of_pip_runs_the_program(world, tmp_path, native):
    # refs: AC-605
    assert_works(Bench(world, install(native.path, tmp_path / "venv")), "pip in a virtual environment")


def test_a_user_install_has_no_interpreter_beside_the_program(world, tmp_path, native):
    # refs: AC-605
    """`pip install --user` puts `tessr` in `~/.local/bin`, where there is no Python: the program still reaches the one
    it was installed with."""
    wide, home = tmp_path / "wide", world.root / "home"
    run_bounded([os.path.realpath(sys.executable), "-m", "venv", "--without-pip", "--system-site-packages", str(wide)],
                check=True)
    put = run_bounded([sys.executable, "-m", "pip", "--python", str(wide / "bin/python"), "install", "--quiet",
                       "--user", "--no-deps", "--no-index", "--disable-pip-version-check", "--ignore-installed",
                       str(native.path)], env={**installer_environment(world, tmp_path),
                                               "PYTHONUSERBASE": str(home / ".local")}, capture_output=True, encoding="utf-8")
    assert put.returncode == 0, put.stderr
    (package,) = home.glob(".local/lib/python3*/site-packages/tessr")
    assert_works(Bench(world, witnessed(home / ".local/bin/tessr", wide / "bin/python", package)), "pip install --user")


def test_uv_installs_the_native_program_as_the_one_command(world, tmp_path, native):
    # refs: AC-605
    """`uv tool install tessr`, the guide's line, with this wheel in the index's place: `tessr` is a
    link to the program."""
    env = installer_environment(world, tmp_path)
    ran_by([str(needed(UV, "uv")), "tool", "install", "--offline", "--no-config", "--python", sys.executable,
            str(native.path)], env)
    (package,) = (tmp_path / "tools").glob("tessr/lib/python3*/site-packages/tessr")
    assert [path.name for path in (tmp_path / "bin").iterdir() if not path.name.startswith(".")] == ["tessr"]
    assert_works(Bench(world, witnessed(tmp_path / "bin/tessr", tmp_path / "tools/tessr/bin/python", package)),
                 "uv tool install")


def test_pipx_installs_the_native_program_as_the_one_command(world, tmp_path, native):
    # refs: AC-605
    env = installer_environment(world, tmp_path)
    ran_by([str(needed(PIPX, "pipx")), "install", "--pip-args=--no-index --no-deps", str(native.path)], env)
    (package,) = (tmp_path / "pipx").glob("venvs/tessr/lib/python3*/site-packages/tessr")
    assert [path.name for path in (tmp_path / "bin").iterdir() if not path.name.startswith(".")] == ["tessr"]
    assert_works(Bench(world, witnessed(tmp_path / "bin/tessr", tmp_path / "pipx/venvs/tessr/bin/python", package)),
                 "pipx install")


def test_uvx_runs_the_native_program_from_its_cache(world, tmp_path, native):
    # refs: AC-605
    """`uvx` keeps the install in its cache and starts the program itself."""
    env = installer_environment(world, tmp_path)
    uvx = [str(needed(UV, "uv")), "tool", "run", "--offline", "--no-config", "--python", sys.executable, "--from",
           str(native.path), "tessr"]
    ran_by([*uvx, "--version"], env)
    (package,) = (tmp_path / "cache").glob("archive-v0/*/lib/python3*/site-packages/tessr")
    environment = package.parents[3]
    bench = Bench(world, witnessed(environment / "bin/tessr", environment / "bin/python", package))
    told = {name: value for name, value in env.items() if name.startswith("UV_")}
    assert bench.run(uvx, ("status",), env=told).code == 0
    ran = bench.run(uvx, ("find", "dec", "ledger"), env=told)
    assert_alike(ran, bench.python("find", "dec", "ledger"), "uvx")
    by_itself(ran, "uvx")
    by_python(bench.run(uvx, ("resolve", "DEC-1"), env=told), "uvx")


def _moved(installed: Install, tmp_path: Path) -> Path:
    os.rename(tmp_path / "venv", tmp_path / "moved")
    return tmp_path / "moved/bin/tessr"


def _script_gone(installed: Install, tmp_path: Path) -> Path:
    (installed.program.parent / ".tessr-python").unlink()
    return installed.program


@pytest.mark.parametrize("change", [_moved, _script_gone], ids=["a virtual environment that was moved", "its script gone"])
def test_a_program_whose_python_is_gone_says_how_to_install_it_again(world, tmp_path, native, change):
    # refs: AC-605
    installed = install(native.path, tmp_path / "venv")
    bench = Bench(world, installed)
    bench.warm()
    bench.stopped()
    program = change(installed, tmp_path)
    script = program.parent / ".tessr-python"
    for argv in (("status",), ("find", "dec", "ledger"), ("--version",)):
        ran = bench.run([program], argv)
        assert (ran.code, ran.out) == (2, b""), ran
        first, last = ran.err.decode().splitlines()
        assert first.startswith(f"tessr: error[E-INSTALL]: {script}: "), ran
        assert "; expected the Python that tessr was installed with, found " in first, ran
        assert "No such file or directory" in first.partition(", found ")[2], ran
        assert last == "  next: install this version of tessr again, with the installer that put it here", ran


# -- what an index gives each platform ------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def index(tmp_path_factory, native, pure) -> Path:
    """A local folder that holds both wheels, as PyPI does after a release."""
    assert native.path.name != pure.path.name, f"there is no native wheel to pick: {native.path.name} is the pure one"
    folder = tmp_path_factory.mktemp("index")
    for wheel in (native, pure):
        shutil.copy(wheel.path, folder)
    return folder


def assert_picked(name: str, platform: str | None, itself: bool, native: Wheel, pure: Wheel) -> None:
    assert name == (native if itself else pure).path.name, f"{platform or 'this machine'} was given {name}"


@pytest.mark.parametrize("platform, itself", [
    (None, True), ("manylinux_2_17_x86_64", True), ("musllinux_1_1_x86_64", True), ("manylinux_2_17_aarch64", False),
    ("musllinux_1_1_aarch64", False), ("macosx_11_0_arm64", False), ("macosx_10_13_x86_64", False), ("win_amd64", False)])
def test_pip_picks_the_native_wheel_for_linux_x86_64_alone(index, tmp_path, native, pure, platform, itself):
    # refs: AC-605
    pip(Path(sys.executable), "download", "--quiet", "--no-deps", "--no-index", "--pre", "--find-links", str(index),
        "--dest", str(tmp_path), *(["--platform", platform, "--only-binary=:all:"] if platform else []), "tessr")
    (picked,) = tmp_path.iterdir()
    assert_picked(picked.name, platform, itself, native, pure)


@pytest.mark.parametrize("platform, itself", [
    (None, True), ("x86_64-manylinux_2_17", True), ("x86_64-unknown-linux-gnu", True), ("x86_64-unknown-linux-musl", True),
    ("aarch64-unknown-linux-gnu", False), ("aarch64-unknown-linux-musl", False), ("aarch64-apple-darwin", False),
    ("x86_64-apple-darwin", False), ("x86_64-pc-windows-msvc", False)])
def test_uv_picks_the_native_wheel_for_linux_x86_64_alone(index, tmp_path, native, pure, platform, itself):
    # refs: AC-605
    ran_by([str(needed(UV, "uv")), "pip", "install", "--quiet", "--no-config", "--no-deps", "--no-index",
            "--prerelease=allow", "--cache-dir", str(tmp_path / "cache"), "--python", sys.executable, "--find-links",
            str(index), "--target", str(tmp_path / "put"), *(["--python-platform", platform] if platform else []),
            "tessr"], {**os.environ})
    (stated,) = (tmp_path / "put").glob("tessr-*.dist-info/WHEEL")
    tags = set(BytesParser().parsebytes(stated.read_bytes()).get_all("Tag"))
    assert tags == (TAGS if itself else {"py3-none-any"}), f"{platform or 'this machine'} was given {sorted(tags)}"


# -- what a release publishes ----------------------------------------------------------------------------------------------

def _script(step: dict[str, Any], env: dict[str, str], cwd: Path) -> subprocess.CompletedProcess:
    return run_bounded(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], cwd=cwd, env=env,
                       capture_output=True, encoding="utf-8")


@pytest.mark.slow
def test_a_release_holds_the_two_wheels_and_the_source_package_and_no_other_file(world, tmp_path, native):
    # refs: AC-605
    """The release workflow's own steps, run here: `build` writes the files that every later job publishes, and each
    later job refuses any other number of them before it uploads one. Nothing is uploaded: the steps run are the ones
    that build, and that check the files they were given."""
    import yaml
    jobs = yaml.safe_load((REPO / ".github/workflows/release.yml").read_text("utf-8"))["jobs"]
    tree = source_tree(tmp_path / "tree")
    for argv in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "a release"]):
        world.git(tree, *argv)
    version = tomllib.loads((tree / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    output = tmp_path / "output"
    output.touch()
    env = {**world.env, "PATH": f"{Path(sys.executable).parent}{os.pathsep}/usr/bin:/bin", "RUNNER_TEMP": str(tmp_path),
           "GITHUB_OUTPUT": str(output), "VERSION": version, "GITHUB_WORKSPACE": str(tree)}
    env = {name: value for name, value in env.items() if not name.startswith("PYTHON")}
    for step in jobs["build"]["steps"]:
        if "run" in step:
            ran = _script(step, env, tree)
            assert ran.returncode == 0, f"build, {step.get('name')}: {ran.stdout}{ran.stderr}"
    files = sorted(path.name for path in (tree / "dist").iterdir())
    assert files == sorted([native.path.name, f"tessr-{version}-py3-none-any.whl", f"tessr-{version}.tar.gz"]), files
    sums = re.search(r"^sums<<(\S+)\n(.*?)\n\1$", output.read_text("utf-8"), re.M | re.S)
    assert sums is not None and len(sums[2].splitlines()) == 3, output.read_text("utf-8")
    checks = [(name, step) for name, job in jobs.items() if name != "build" for step in job["steps"]
              if "sha256sum --check" in step.get("run", "")]
    assert {name for name, _ in checks} >= {"publish", "release"}, "a job uploads files it does not check"
    for name, step in checks:
        ran = _script(step, {**env, "SUMS": sums[2]}, tree)
        assert ran.returncode == 0, f"{name}, {step.get('name')}, given the release's three files: {ran.stdout}{ran.stderr}"
    (tree / "dist/a-fourth-file").write_bytes(b"")
    for name, step in checks:
        assert _script(step, {**env, "SUMS": sums[2]}, tree).returncode != 0, f"{name} accepts a fourth file"
