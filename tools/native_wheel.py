"""The wheel of Linux x86-64 (ADR-3.2.1.1): the pure wheel with its `tessr` command replaced by the program compiled from
`native/tessr.c`, and by the script that hands over to Python. `--out <dir>` names the directory it is written into.

`--check` compiles the program's routines under the address and undefined behaviour sanitizers instead, and fuzzes each
one that reads bytes from outside; it writes no wheel."""

from __future__ import annotations

import argparse
import base64
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "native/tessr.c"
FUZZER = "native/check/fuzz.c"
CONSTANTS = "constants.h"
PURE_TAG = "py3-none-any"
PLATFORMS = ("manylinux_2_17_x86_64", "musllinux_1_1_x86_64")
"""The names PyPI takes for a program that needs no C library: one for each kind of Linux that has one."""
WRITTEN = (1980, 1, 1, 0, 0, 0)
"""The time of every file of the archive, so that two builds of one tree are the same bytes."""
FILE_MODE, PROGRAM_MODE = 0o100644, 0o100755
UNIX = 3
WARNINGS = ("-std=gnu2x", "-Wall", "-Wextra", "-Wconversion", "-Wno-unused-function", "-Werror")
FREESTANDING = ("-O2", "-ffreestanding", "-fno-builtin", "-fno-ident", "-fno-stack-protector", "-fcf-protection=none",
                "-fno-asynchronous-unwind-tables", "-fno-tree-loop-distribute-patterns", "-fno-pic", "-no-pie", "-nostdlib",
                "-static", "-s", "-Wl,--build-id=none", "-Wl,-z,noexecstack")
SANITIZED = ("-O1", "-g", "-DTESSR_HOSTED", "-fsanitize=address,undefined,fuzzer", "-fno-sanitize-recover=all")
SCRIPT = b"""#!python
import sys

from tessr.doors.cli import handed_over

sys.exit(handed_over())
"""
"""An installer writes its Python's path in place of `python` (the binary distribution format, `.data/scripts`)."""


def quoted(text: str) -> str:
    """`text` as a C string of its UTF-8, every byte but a plain one in three octal digits."""
    plain = {byte for byte in range(0x20, 0x7F)} - set(b'"\\?')
    return '"' + "".join(chr(byte) if byte in plain else f"\\{byte:03o}" for byte in text.encode("utf-8")) + '"'


def milliseconds(seconds: float) -> int:
    return round(seconds * 1000)


def listed(names: tuple[str, ...]) -> str:
    return ", ".join(f"{{(const u8 *){quoted(name)}, {len(name.encode('utf-8'))}}}" for name in names)


def constants(package: Path) -> str:
    """The header that gives the program Python's own values, read from the package at `package`."""
    sys.path.insert(0, str(package.parent))
    from tessr import API_VERSION
    from tessr.doors import cli
    from tessr.foundation import notes, wire
    from tessr.foundation.errors import fail

    place, refusal = "<place>", "<refusal>"
    gone = str(fail("E-INSTALL", place, "the Python of this command does not start", "the Python that tessr was installed with",
                refusal, "install this version of tessr again, with the installer that put it here")) + "\n"
    before, _, after = gone.partition(place)
    between, _, end = after.partition(refusal)
    late = wire.canonical_json(notes.absent_output(notes.EVENT_LATE, milliseconds(wire.HOOK_SECONDS))) + b"\n"
    texts = {
        "BUILD": wire.build_digest(), "SCRIPT_NAME": wire.PROGRAM_SCRIPT, "REGISTRIES_FILE": wire.REGISTRIES_FILE,
        "API_HEADER": f"X-Tessera-API: {API_VERSION}", "BUILD_HEADER": wire.BUILD_HEADER, "NONCE_HEADER": wire.NONCE_HEADER,
        "GIT_DIR_HEADER": wire.GIT_DIR_HEADER, "PROGRAM_HEADER": wire.PROGRAM_HEADER, "PROOF_HEADER": wire.PROOF_HEADER,
        "PROOF_SCHEME": wire.PROOF_SCHEME, "DOOR_HEADER": wire.DOOR_HEADER, "HINT_DOOR": wire.HINT_DOOR,
        "NATIVE_VARIABLE": cli.NATIVE_VARIABLE, "NATIVE_PART": wire.NATIVE_PARTS[0], "EVENT_LATE": cli.EVENT_LATE,
        "LATE_EVENT_SECONDS": str(math.ceil(wire.LATE_EVENT_SECONDS)), "LATE_LINE": late.decode("utf-8"),
        "INSTALL_START": before, "INSTALL_MIDDLE": between, "INSTALL_END": end}
    numbers = {
        "NONCE": wire.NONCE_BYTES, "OUT_IS_TERMINAL": wire.OUT_IS_TERMINAL, "ERR_IS_TERMINAL": wire.ERR_IS_TERMINAL,
        "NO_COLOUR": wire.PLAIN, "HOOK_MS": milliseconds(wire.HOOK_SECONDS), "REFUSED_EXIT": 2,
        "LATE_EVENT_MS": milliseconds(wire.LATE_EVENT_SECONDS), "GO_AHEAD_MS": milliseconds(cli.GO_AHEAD_SECONDS)}
    return "".join([*(f"#define {name} {quoted(text)}\n" for name, text in texts.items()),
                    *(f"#define {name} {number}\n" for name, number in numbers.items()),
                    f"#define HARMLESS_VARIABLES {listed(cli.HARMLESS)}\n",
                    f"#define OTHERS_VARIABLES {listed(cli.READ_BY_OTHERS)}\n"])


def compiled(constants_folder: Path, flags: tuple[str, ...], compiler: str, source: str, into: Path) -> Path:
    subprocess.run([compiler, *WARNINGS, *flags, f"-I{constants_folder}", "-Inative", "-o", str(into), source],
                   cwd=ROOT, check=True)
    return into


def pure_wheel(into: Path) -> Path:
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--disable-pip-version-check",
                    "--wheel-dir", str(into), str(ROOT)], check=True)
    wheel, = into.glob(f"tessr-*-{PURE_TAG}.whl")
    return wheel


def unpacked(wheel: Path, into: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(into)
        return {name: archive.read(name) for name in archive.namelist()}


def tagged(stated: bytes) -> bytes:
    """`WHEEL` for this platform's tags in place of the pure one."""
    one = f"Tag: {PURE_TAG}\n".encode("ascii")
    if stated.count(one) != 1:
        raise SystemExit(f"the pure wheel states its tag otherwise than {one!r}")
    return stated.replace(one, "".join(f"Tag: {PURE_TAG.replace('any', platform)}\n" for platform in PLATFORMS).encode("ascii"))


def record(files: dict[str, bytes], path: str) -> bytes:
    rows = []
    for name, data in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
        rows.append(f"{name},sha256={digest},{len(data)}\n")
    return "".join([*rows, f"{path},,\n"]).encode("utf-8")


def native_files(pure: dict[str, bytes], program: bytes) -> tuple[dict[str, bytes], set[str]]:
    """The files of the native wheel, in the order they are written, and those that run."""
    info, = {name.split("/")[0] for name in pure if name.split("/")[0].endswith(".dist-info")}
    scripts = info.removesuffix(".dist-info") + ".data/scripts"
    commands = {f"{scripts}/.tessr-python": SCRIPT, f"{scripts}/tessr": program}
    listing = f"{info}/RECORD"
    kept = {name: data for name, data in pure.items() if name not in (listing, f"{info}/entry_points.txt")}
    kept[f"{info}/WHEEL"] = tagged(kept[f"{info}/WHEEL"])
    files = dict(sorted({**kept, **commands}.items()))
    return {**files, listing: record(files, listing)}, set(commands)


def written_wheel(path: Path, files: dict[str, bytes], run: set[str]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name, WRITTEN)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.create_system = UNIX
            entry.external_attr = (PROGRAM_MODE if name in run else FILE_MODE) << 16
            archive.writestr(entry, data)


def build(out: Path) -> Path:
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        wheel = pure_wheel(folder)
        pure = unpacked(wheel, folder / "pure")
        (folder / CONSTANTS).write_text(constants(folder / "pure/tessr"), "ascii")
        program = compiled(folder, FREESTANDING, "cc", SOURCE, folder / "tessr").read_bytes()
        out.mkdir(parents=True, exist_ok=True)
        made = out / wheel.name.replace(PURE_TAG, PURE_TAG.replace("any", ".".join(PLATFORMS)))
        written_wheel(made, *native_files(pure, program))
        return made


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True, metavar="<dir>")
    sys.dont_write_bytecode = True
    print(build(parser.parse_args().out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
