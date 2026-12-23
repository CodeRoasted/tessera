"""Lines typed at the interactive prompts of bash, of zsh, with and without `extendedglob`, and of fish, on a
pseudo-terminal, as a suggested command is pasted: what each program it starts received, word by word.

Every program on the shell's PATH is one of `PROGRAMS`, which only records its words, so nothing of a line runs. A shell
that waits for more, for a quote no line closed, is ended and opened again, and its line has no answer."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

import pytest

PROGRAMS = ("git", "tessr", "mkdir", "mv", "echo", "ls", "INJECTED")
QUIET = "function fish_prompt; end; function fish_command_not_found; end"
"""Fish's own prompt starts programs that this PATH does not hold."""
SHELLS = {
    "bash": (["bash", "--norc", "--noprofile", "-i"], ""),
    "zsh": (["zsh", "-f", "-i"], ""),
    "zsh with extendedglob": (["zsh", "-f", "-i"], "setopt extendedglob"),
    "fish": (["fish", "--no-config", "-i", "-C", QUIET], ""),
}
"""Each prompt: the command that opens it, with no start-up file, and what is typed first."""
SECONDS = 5.0
"""The longest a prompt may take to run one line, on a loaded machine."""


def need(shell: str) -> None:
    """Skips where the shell is missing, but fails in CI on Linux (AC-draft-dce5e6-3)."""
    if sys.platform == "win32":
        pytest.skip("no pseudo-terminal on Windows")
    if shutil.which(SHELLS[shell][0][0]) is None:
        if os.environ.get("CI") and sys.platform == "linux":
            pytest.fail(f"{SHELLS[shell][0][0]} is missing, and CI on Linux must hold the three shells")
        pytest.skip(f"{SHELLS[shell][0][0]} is not on PATH")


class Prompt:
    """One shell at a prompt, in `folder`, which holds the recording programs and their record."""

    def __init__(self, shell: str, folder: Path):
        need(shell)
        argv, first = SHELLS[shell]
        self.folder = folder
        self.record = folder / "record"
        self.count = 0
        stubs = folder / "stubs"
        stubs.mkdir(parents=True)
        for program in (*PROGRAMS, "mark"):
            stub = stubs / program
            stub.write_text(f"#!{sys.executable} -ISB\nimport json, sys\nopen({str(self.record)!r}, 'a').write("
                            f"json.dumps([{program!r}, *sys.argv[1:]]) + '\\n')\n", "utf-8")
            stub.chmod(0o755)
        self.record.write_text("", "utf-8")
        home = folder / "home"
        home.mkdir()
        env = {"PATH": str(stubs), "HOME": str(home), "TERM": "dumb", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PS1": "> "}
        self.opening = (shutil.which(argv[0]), argv, env, first)
        self.open()

    def open(self) -> None:
        import pty

        program, argv, env, first = self.opening
        self.pid, self.terminal = pty.fork()
        if self.pid == 0:  # the child: the shell itself
            os.chdir(self.folder)
            os.execve(program, argv, env)
        os.set_blocking(self.terminal, False)
        self.shown = b""
        if first:
            os.write(self.terminal, first.encode() + b"\r")
        self.count += 1
        self.sent(f"mark {self.count}\r".encode())
        assert self.marked(str(self.count), SECONDS), f"no prompt:\n{self.shown.decode('utf-8', 'replace')}"

    def drained(self) -> None:
        try:
            while data := os.read(self.terminal, 65536):
                self.shown += data
        except OSError:
            return

    def marked(self, mark: str, seconds: float) -> bool:
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            self.drained()
            if f'["mark", "{mark}"]' in self.record.read_text("utf-8"):
                return True
            time.sleep(0.005)
        return False

    def sent(self, text: bytes) -> None:
        while text:
            self.drained()
            try:
                text = text[os.write(self.terminal, text[:1024]):]
            except BlockingIOError:
                time.sleep(0.005)

    def typed(self, line: str) -> list[list[str]] | None:
        """The commands the shell ran for `line`, each its words, or None when it was left waiting for more."""
        import json

        self.count += 1
        before = len(self.record.read_text("utf-8").splitlines())
        self.sent(line.encode("utf-8") + b"\r")
        self.sent(f"mark {self.count}\r".encode())
        if not self.marked(str(self.count), SECONDS):
            self.close()
            self.open()
            return None
        ran = [json.loads(item) for item in self.record.read_text("utf-8").splitlines()[before:]]
        return [item for item in ran if item[0] != "mark"]

    def close(self) -> None:
        import signal

        os.kill(self.pid, signal.SIGKILL)
        os.close(self.terminal)
        os.waitpid(self.pid, 0)
