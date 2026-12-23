"""The `git` that `support.kept_replay` puts first on `PATH`: it keeps each answer of the real one, or gives a kept answer
again. It imports nothing of the suite, since one runs for each git the engine starts."""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

TAPE_ENV, MODE_ENV, REAL_GIT_ENV = "TESSR_TEST_TAPE", "TESSR_TEST_TAPE_MODE", "TESSR_TEST_REAL_GIT"
KEEPS, REPLAYS = "keeps", "replays"


def _scratchless(text: str) -> str:
    """`text` with each path in the temporary directory named by its place and not by its random name."""
    return re.sub(re.escape(tempfile.gettempdir()) + r"/[^/\s]+", "<scratch>", text)


def _question(argv: list[str], given: bytes) -> bytes:
    """What names a run of git: its arguments, its input, its `GIT_` environment, and the bytes of a private index."""
    environment = {}
    for name, value in sorted(os.environ.items()):
        if name.startswith("GIT_"):
            private = value.startswith(tempfile.gettempdir()) or "/.git/tessera/" in value
            environment[name] = (hashlib.sha256(Path(value).read_bytes()).hexdigest()
                                 if name == "GIT_INDEX_FILE" and private and Path(value).is_file()
                                 else _scratchless(value))
    return json.dumps([[_scratchless(arg) for arg in argv], environment, given.hex()]).encode("utf-8")


class _GitTape:
    def __init__(self) -> None:
        self.folder = Path(os.environ[TAPE_ENV])
        self.replays = os.environ[MODE_ENV] == REPLAYS

    def answer(self, question: bytes, ask: Callable[[], Any]) -> Any:
        path = self.folder / hashlib.sha256(question).hexdigest()
        if self.replays:
            if path.exists():
                return pickle.loads(path.read_bytes())
            fd, _ = tempfile.mkstemp(prefix="missing-", dir=self.folder)
            with os.fdopen(fd, "wb") as handle:
                handle.write(b"git " + question)
            return None
        answered = ask()
        fd, spare = tempfile.mkstemp(prefix="spare-", dir=self.folder)
        with os.fdopen(fd, "wb") as handle:
            pickle.dump(answered, handle)
        try:
            os.link(spare, path)  # the first answer stays
        except FileExistsError:
            pass
        os.unlink(spare)
        return answered


def main(argv: list[str]) -> int:
    tape = _GitTape()
    real = os.environ[REAL_GIT_ENV]
    if "cat-file" in argv and any(arg.startswith("--batch") for arg in argv) and not {"-z", "-Z"} & set(argv):
        return _batch(tape, real, argv)
    given = b"" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.buffer.read()

    def ask() -> tuple[int, bytes, bytes]:
        done = subprocess.run([real, *argv], input=given, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        return done.returncode, done.stdout, done.stderr

    answered = tape.answer(_question(argv, given), ask)
    if answered is None:
        sys.stderr.write("fatal: git is out of reach\n")
        return 128
    code, out, err = answered
    sys.stdout.buffer.write(out)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(err)
    return code


def _batch(tape: _GitTape, real: str, argv: list[str]) -> int:
    """`git cat-file --batch`, one question at a time."""
    child = None if tape.replays else subprocess.Popen([real, *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    checks = any(arg.startswith("--batch-check") for arg in argv)

    def ask() -> bytes:
        child.stdin.write(line)
        child.stdin.flush()
        header = child.stdout.readline()
        words = header.split()
        if checks or not words or not words[-1].isdigit():
            return header
        return header + child.stdout.read(int(words[-1]) + 1)

    for line in iter(sys.stdin.buffer.readline, b""):
        answered = tape.answer(_question(argv, line), ask)
        if answered is None:
            return 128
        sys.stdout.buffer.write(answered)
        sys.stdout.buffer.flush()
    if child is not None:
        child.stdin.close()
        return child.wait()
    return 0
