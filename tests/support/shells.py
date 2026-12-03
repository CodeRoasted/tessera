"""An interactive shell driven through a pseudo-terminal, as a person types into it (ADR-31.2.2, AC-365): the script of
`tessr system completion` loaded, a line typed, Tab pressed, and the line readline then holds read back by a key bound
to print it. bash is driven so; zsh and fish, where the machine holds them, by their own means (`zpty`, `complete -C`).

The terminal is 1 000 columns wide, so readline lists candidates on one row, in the order it shows them."""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from support.world import WAIT_SECONDS

COLUMNS = 1000
MARK = "<<"
"""What the bound key prints before the line readline holds, and `>>` after it."""
SHOWN = re.compile(r"<<(.*?)>>")
SETUP = (
    "bind 'set show-all-if-ambiguous on'; bind 'set completion-query-items 0'; bind 'set page-completions off'; "
    "bind 'set bell-style none'; bind -x '\"\\C-x\": printf \"\\n<<%s>>\\n\" \"$READLINE_LINE\"'; PS1='$ '; PS2=''\n")
KILL_LINE = b"\x15"
SHOW_LINE = b"\x18"


def bash_found() -> str | None:
    """The machine's bash, when it is 4.4 or later."""
    found = shutil.which("bash")
    if found is None:
        return None
    version = subprocess.run([found, "-c", "echo ${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"], capture_output=True,
                             encoding="utf-8", timeout=WAIT_SECONDS).stdout.strip()
    major, minor = (int(part) for part in version.split("."))
    return found if (major, minor) >= (4, 4) else None


@dataclass
class Typed:
    """A Tab's outcome: the line readline holds after it, and what the terminal showed between the typing and that
    line, the candidates listed among it."""

    line: str
    shown: str


class InteractiveBash:
    """`bash -i` on a pseudo-terminal, its rc files skipped, `env` its environment, in `cwd`; `load` the line run
    before the first Tab (the script's loading)."""

    def __init__(self, cwd: Path, env: dict[str, str], load: str):
        import fcntl  # here, with termios: Windows has no pseudo-terminal, and a module that imports this one runs there
        import termios

        self.master, slave = os.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, COLUMNS, 0, 0))
        self.proc = subprocess.Popen([bash_found() or "bash", "--norc", "--noprofile", "-i"], cwd=cwd, env=env,
                                     stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        self.buffer = bytearray()
        self._send((SETUP + load + "\nprintf '%s\\n' READY-$((1+1))\n").encode("utf-8"))
        self.loaded = self._until(b"READY-2\r\n")

    def _send(self, data: bytes) -> None:
        os.write(self.master, data)

    def _until(self, marker: bytes) -> str:
        deadline = time.monotonic() + WAIT_SECONDS
        while marker not in self.buffer:
            assert time.monotonic() < deadline, f"bash never printed {marker!r}; it showed:\n{self.buffer.decode()!r}"
            try:
                chunk = os.read(self.master, 65536)
            except OSError:
                break
            self.buffer.extend(chunk)
        at = self.buffer.index(marker) + len(marker)
        text = self.buffer[:at].decode("utf-8", "replace")
        del self.buffer[:at]
        return text

    def tab(self, typed: str) -> Typed:
        """`typed`, then Tab, then the bound key: the line readline holds, and what was shown before it."""
        self._send(typed.encode("utf-8") + b"\t" + SHOW_LINE)
        shown = self._until(b">>\r\n")
        found = SHOWN.findall(shown)
        self._send(KILL_LINE)
        return Typed(found[-1] if found else "", shown)

    def close(self) -> None:
        self.proc.kill()
        self.proc.wait(timeout=WAIT_SECONDS)
        os.close(self.master)
