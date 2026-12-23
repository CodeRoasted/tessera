"""Checks of the native command's routines that read bytes from outside (`native/check/routines.h` says what holds of
each). By default the fuzzer runs them for `--seconds` under the address and undefined behaviour sanitizers.
`--prove <cbmc>` has CBMC try each on every string of bytes up to its size, which is run by hand when one changes.

Either way each routine is then checked again with a fault planted in it, which the check has to find: a check that finds
nothing in a faulty routine says nothing of the right one."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = "native"
WARNINGS = ("-std=gnu2x", "-Wall", "-Wextra", "-Wno-unused-function", "-Werror")
SANITIZERS = ("-O1", "-g", "-fsanitize=address,undefined,fuzzer", "-fno-sanitize-recover=all")
LONGEST = 700
PLANTED_SECONDS = 60
PROOF_CHECKS = ("--function", "prove", "--bounds-check", "--pointer-check", "--signed-overflow-check",
                "--undefined-shift-check", "--div-by-zero-check", "--conversion-check", "--no-malloc-may-fail",
                "--max-field-sensitivity-array-size", "200", "--drop-unused-functions")
PROOF_SECONDS = 600
WORDS = ("HTTP/1.1 100 Continue\\x0d\\x0a", "HTTP/1.1 200 OK\\x0d\\x0a", "\\x0d\\x0a", "\\x0d\\x0a\\x0d\\x0a", "X-Tessera-Proof: ",
         "a" * 64, "Content-Length: ", "Transfer-Encoding: ", "gitdir: ", "TESSR_NATIVE=", "command", "NO_COLOR=",
         "TERM=dumb", "GIT_", "PYTHON", "PYTHONHASHSEED", "\\x0a7 42\\x0a", "0123456789abcdef" * 2, '\\"key\\":\\"' + "0" * 63 + '1\\"',
         '\\"port\\":1', '\\"build\\":\\"b\\"', '\\"answer_seconds\\":90.0', "0 0\\x0a", "99999999999999999999", "0.0001")
"""What the fuzzer composes its bytes from: the words that the routines look for."""
SEEDS = ('{"answer_seconds":90.0,"build":"b","key":"' + "0" * 63 + '1","pid":1,"port":1}', "HTTP/1.1 200 OK\r\n"
         "X-Tessera-Proof: " + "a" * 64 + "\r\nContent-Length: 5\r\n\r\n", "0123456789abcdef" * 2 + "\n7 42\n",
         "gitdir: ../.git/worktrees/a\n", "0 3\none", "1 (a b) S" + " 1" * 40 + "\n", "GIT_DIR=a", "00ff00ff", "%/a b", "12.5")


@dataclass(frozen=True)
class Routine:
    """`check`, its property; `size`, the longest string of bytes it is proved for; `unwind`, one more than the most turns
    that a loop of it then takes; `file`, where the text `right` becomes `wrong`, the fault planted in it."""

    check: str
    size: int
    unwind: int
    right: str
    wrong: str
    file: str = "text.h"
    start: str = ""
    """The bytes before them, for a routine that reads nothing further without them."""
    unwindset: str = ""
    """The bound of one loop that takes fewer turns than `unwind`."""


ANSWERED = "HTTP/1.1 200\r\n"
ENGINE = '{"port":1,"answer_seconds":9'
ROUTINES = (
    Routine("check_number", 20, 21, "digits.size > MOST_DIGITS", "digits.size > MOST_DIGITS + 1"),
    Routine("check_hex", 10, 11, "if (written.size != 2 * count) return false;", "if (written.size > 2 * count) return false;"),
    Routine("check_quoted", 6, 10, "more.size > line->room - line->size", "more.size > line->room - line->size + 1"),
    Routine("check_member", 8, 17, "size + 1));\n        if (decimals == 0)", "size + 2));\n        if (decimals == 0)"),
    Routine("check_endpoint", 3, 34, "while (rest->size > 0 && (rest->at[0] == ' '", "while ((rest->at[0] == ' '", start=ENGINE,
            unwindset="endpoint_read.0:4"),
    Routine("check_clone_id", 41, 43, "take_decimal(&rest, '\\n', inode) && rest.size == 0", "take_decimal(&rest, '\\n', inode)"),
    Routine("check_git_file", 14, 16, "return path.size > 0 && found_at", "return found_at"),
    Routine("check_head", 14, 16, "i + 4 <= received.size", "i + 3 <= received.size"),
    Routine("check_answer", 2, 24, "return rest.size == 0 && answer->proved;", "return rest.size == 0;", start=ANSWERED),
    Routine("check_headers", 18, 65, "line->size == 0 || line->at", "line->at"),
    Routine("check_printed", 10, 21, "size > rest.size) return false;\n    *printed", "size > rest.size + 1) return false;\n    *printed"),
    Routine("check_created", 10, 12, "while (name_end > 0 && file.at", "while (file.at"),
    Routine("check_variable", 18, 20, "size < variable.size && !lists", "!lists"),
    Routine("check_proof", 0, 66, "i < left; i++", "i <= left; i++", "sha256.h", start="a" * 56),
)


def vectors() -> str:
    """The proofs of messages of each size up to three blocks, as Python computes them."""
    key = bytes(range(32))
    message = bytes(range(192))
    found = (hmac.new(key, message[:size], hashlib.sha256).hexdigest() for size in range(len(message) + 1))
    return "static const char *const vectors[] = {" + ", ".join(f'"{proof}"' for proof in found) + "};\n"


def planted(into: Path, routine: Routine) -> Path:
    """The C of the tree with the fault of `routine` in it."""
    shutil.copytree(ROOT / NATIVE, into / NATIVE)
    file = into / NATIVE / routine.file
    text = file.read_text("utf-8")
    if text.count(routine.right) != 1:
        raise SystemExit(f"{routine.check}: {routine.file} holds {routine.right!r} {text.count(routine.right)} times, not once")
    file.write_text(text.replace(routine.right, routine.wrong), "utf-8")
    return into


def fuzzer(tree: Path, scratch: Path) -> Path:
    (scratch / "vectors.h").write_text(vectors(), "ascii")
    program = scratch / "fuzz"
    subprocess.run(["clang", *WARNINGS, *SANITIZERS, f"-I{scratch}", "-o", str(program), f"{NATIVE}/check/fuzz.c"],
                   cwd=tree, check=True)
    return program


def fuzzed(program: Path, scratch: Path, seconds: int, routine: Routine | None = None) -> tuple[bool, str]:
    """Whether the routines, or `routine` alone, held for `seconds`, and what the fuzzer reported."""
    corpus = scratch / "corpus"
    shutil.rmtree(corpus, ignore_errors=True)
    corpus.mkdir()
    only = range(len(ROUTINES)) if routine is None else [ROUTINES.index(routine)]
    for at in only:
        for number, seed in enumerate(SEEDS):
            (corpus / f"{at}-{number}").write_bytes(bytes([at]) + seed.encode("ascii"))
    (scratch / "words").write_text("".join(f'"{word}"\n' for word in WORDS), "ascii")
    ran = subprocess.run([str(program), f"-max_total_time={seconds}", f"-max_len={LONGEST}", f"-dict={scratch / 'words'}",
                          "-print_final_stats=1", f"-artifact_prefix={scratch}/", str(corpus)],
                         capture_output=True, encoding="utf-8", errors="replace")
    return ran.returncode == 0, ran.stderr


def proved(tree: Path, cbmc: str, routine: Routine, size: int) -> tuple[bool | None, str]:
    """Whether every property of `routine` holds for each string of `size` bytes; None with no verdict."""
    try:
        ran = subprocess.run([cbmc, f"-DROUTINE={routine.check}", f"-DSIZE={size}", f"-DSTART={json.dumps(routine.start)}",
                              "--unwind", str(routine.unwind), "--unwindset", routine.unwindset, *PROOF_CHECKS, f"{NATIVE}/check/prove.c"], cwd=tree,
                             capture_output=True, encoding="utf-8", timeout=PROOF_SECONDS)
    except subprocess.TimeoutExpired:
        return None, f"no verdict in {PROOF_SECONDS} s"
    return {0: True, 10: False}.get(ran.returncode), ran.stdout + ran.stderr


def proved_up_to(tree: Path, cbmc: str, routine: Routine) -> tuple[bool | None, str]:
    """`proved` for every size up to the routine's, the longest first, or for the first that is not."""
    for size in range(routine.size, -1, -1):
        held, said = proved(tree, cbmc, routine, size)
        if held is not True:
            return held, f"{size} bytes: {said}"
    return True, ""


def failures(said: str) -> str:
    return "\n".join(line for line in said.splitlines() if line.endswith("FAILURE") or "rror" in line) or said[-2000:]


def fuzz_all(seconds: int, scratch: Path) -> int:
    held, said = fuzzed(fuzzer(ROOT, scratch), scratch, seconds)
    print(f"the routines: {'nothing found' if held else 'FAILED'} in {seconds} s")
    print("\n".join(line for line in said.splitlines() if "executed_units" in line) if held else said)
    missed = 0
    for routine in ROUTINES:
        folder = scratch / routine.check
        held_with, _ = fuzzed(fuzzer(planted(folder, routine), folder), folder, PLANTED_SECONDS, routine)
        missed += held_with
        print(f"{routine.check}: its planted fault {'was MISSED' if held_with else 'was found'}")
    return int(not held or missed > 0)


def prove_all(cbmc: str, scratch: Path, only: list[str]) -> int:
    bad = 0
    for routine in ROUTINES:
        if only and routine.check not in only:
            continue
        begun = time.monotonic()
        held, said = proved_up_to(ROOT, cbmc, routine)
        took = time.monotonic() - begun
        held_with, _ = proved_up_to(planted(scratch / routine.check, routine), cbmc, routine)
        bad += held is not True or held_with is not False
        print(f"{routine.check}: up to {routine.size} bytes{' after its start' if routine.start else ''}, {({True: 'proved', False: 'FAILED', None: 'NO VERDICT'})[held]} "
              f"in {took:.0f} s; its planted fault {'was found' if held_with is False else 'was MISSED'}", flush=True)
        if held is not True:
            print(failures(said), flush=True)
    return int(bad > 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--seconds", type=int, default=60, metavar="<n>")
    parser.add_argument("--prove", metavar="<cbmc>")
    parser.add_argument("--only", action="append", default=[], metavar="<check>")
    asked = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        if asked.prove is not None:
            return prove_all(asked.prove, Path(folder), asked.only)
        return fuzz_all(asked.seconds, Path(folder))


if __name__ == "__main__":
    sys.exit(main())
