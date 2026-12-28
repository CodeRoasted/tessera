"""A knowledge folder of one small file whose `ADR-1` holds a word that nothing else does, and the search that says where
that word went: an exit code proves nothing of what a command read.

A Knowledge base file is a zip, and a merged one holds the parts of another, so `holds` reads the members too: the bytes of
such a file never show the word."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import signal
import sys
import time
import zipfile
from pathlib import Path

import pytest

from support.kb import Exporter, graph, public, rewritten
from support.kbimport import key, manifest_of, trust
from support.world import WAIT_SECONDS, knowledge_engines_left, starts_in_flight, write_lf

KNOWS_ITS_FOLDER = pytest.mark.skipif(sys.platform == "darwin", reason=(
    "macOS tells no process the path of its folder below one that is closed: getcwd gives Permission denied"))
"""A command that works in a folder below a closed one, entered before."""
FILE = "x.kb.zip"
TRUST = "trust.toml"
PRIVATE, OURS, OTHER = "zqxprivatexqz", "zqxoursxqz", "zqxotherxqz"
"""The words: that of a file that may not be read, that of one that may, and that of a third."""
REFUSAL = re.compile(r"^tessr: error\[(?P<code>[^\]]+)\]: (?P<location>.+?): (?P<message>.*?); expected (?P<expected>.*?), "
                     r"found (?P<found>.*?)\.\n +next: (?P<next>.*)$", re.M)


class Files:
    """Knowledge base files made in this process, one for each word, in a folder that no command is told of."""

    def __init__(self, folder: Path, monkeypatch, capsys):
        self.folder, self.monkeypatch, self.capsys = folder, monkeypatch, capsys

    def of(self, word: str, apart: bool = False) -> Path:
        """The file whose `ADR-1` holds `word`; `apart`, one of another repository than the others are."""
        made = self.folder / (f"{word}-apart" if apart else word)
        view = graph("view")
        if not made.is_dir():
            made.mkdir(parents=True)
            with self.monkeypatch.context() as patched:
                ran = Exporter(made, patched, self.capsys).run(public("remove"), "public", answer=rewritten(
                    view, {"sentence": word, **({view["identity"]: "f" * 40} if apart else {})}), out=FILE)
            assert ran.code == 0, ran.err
        return made / FILE

    def put(self, folder: Path, word: str, name: str = FILE, trusted: tuple[str, ...] = ()) -> Path:
        """`folder` made a knowledge folder that holds the file of `word`, which its `trust.toml` marks as trusted, with
        the files `trusted`."""
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.of(word), folder / name)
        write_lf(folder / TRUST, trust(trusted=(name, *trusted)))
        return folder


    def signed(self, folder: Path, word: str) -> tuple[Path, str]:
        """The file of `word` in `folder` with its signature beside it, and the public key that verifies it."""
        folder.mkdir(parents=True, exist_ok=True)
        pair = key(self.folder / f"key-{word}")
        manifest = folder / manifest_of(self.of(word)).name
        shutil.copyfile(manifest_of(self.of(word)), manifest)
        pair.sign(manifest)
        manifest.unlink()
        shutil.copyfile(self.of(word), folder / FILE)
        return folder / FILE, pair.line


def holds(data: bytes, word: str) -> bool:
    if word.encode() in data:
        return True
    if not zipfile.is_zipfile(io.BytesIO(data)):
        return False
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return any(holds(archive.read(name), word) for name in archive.namelist())


def holding(root: Path, word: str) -> set[str]:
    """Each file below `root` that holds `word`: the cache, the engine's log, the working tree. A link is not followed."""
    found = set()
    for folder, _, files in os.walk(root):
        for name in files:
            path = os.path.join(folder, name)
            try:
                if not os.path.islink(path) and holds(Path(path).read_bytes(), word):
                    found.add(os.path.relpath(path, root))
            except OSError:
                continue  # a socket, or a file an engine replaced since the folder was listed
    return found


def refusal(text: str) -> dict[str, str]:
    """The one refusal of `text`, what a command wrote on standard error or a tool answered, by its parts."""
    found = [match.groupdict() for match in REFUSAL.finditer(text)]
    assert len(found) == 1, f"expected one refusal, found {len(found)}:\n{text}"
    return found[0]


SWAP = """import os as _os, sys as _sys
_at, _moment, _where = {at!r}, {moment!r}, {where!r}
def _swap():
    if _os.path.lexists(_at + ".was"):
        return
    _os.rename(_at, _at + ".was")
    _os.rename(_at + ".next", _at)
def _opens(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)) and _os.fsdecode(args[0]).endswith(_moment):
        _swap()
if ("tessr.engine.engine" in _sys.orig_argv) in _where:
    _sys.addaudithook(_opens) if _moment else _swap()
"""
"""A `sitecustomize` that puts `<at>.next` at the path `at`, once, what stood there kept at `<at>.was`: as the process starts,
or just before the system opens the first file whose name ends with the moment, by whatever path. `where` holds True for
the engine's process, False for the door's."""


HANDSHAKE = ({"id": 0, "method": "initialize", "params": {
    "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
             {"method": "notifications/initialized"})


def calls(*tools: tuple[str, dict]) -> bytes:
    """What a client writes to the MCP door: the handshake, then a call of each of `tools`."""
    asked = [{"id": at, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
             for at, (name, arguments) in enumerate(tools, 1)]
    return "".join(json.dumps({"jsonrpc": "2.0", **message}) + "\n" for message in (*HANDSHAKE, *asked)).encode("utf-8")


def answers(out: str, count: int) -> list[tuple[bool, str]]:
    """What the door answered to each of `count` calls: whether it is an error, and its text. A door refused at its start
    answers the handshake with the refusal and ends: that is then its answer to each call."""
    replies = {reply["id"]: reply for reply in map(json.loads, out.splitlines()) if "id" in reply}
    assert 0 in replies, f"the handshake has no reply:\n{out}"
    if "error" in replies[0]:
        said = replies[0]["error"]["data"]["error"]
        return [(True, "tessr: error[{code}]: {location}: {message}; expected {expected}, found {found}.\n  next: {next}"
                 .format(**said))] * count
    assert set(range(1, count + 1)) <= set(replies), f"a call has no reply:\n{out}"
    results = [replies[at]["result"] for at in range(1, count + 1)]
    return [(bool(result.get("isError")), result["content"][0]["text"]) for result in results]


def ended(world) -> None:
    """Each engine that serves a knowledge folder ended, one whose start is in flight included: `World.stop_all` ends
    those of clones. On a loaded machine a client starts two, and the second takes the lock once the first is ended."""
    until = time.monotonic() + WAIT_SECONDS
    while True:
        starting = starts_in_flight(world.starts)  # read first: one that takes its lock meanwhile is listed next
        left = knowledge_engines_left(world.root)
        for engine in left:
            try:
                os.kill(json.loads((engine / "engine.json").read_bytes())["pid"], getattr(signal, "SIGKILL", signal.SIGTERM))
            except (OSError, ValueError):
                pass  # it holds its lock and has not said yet where it serves
        if not starting and not left:
            return
        assert time.monotonic() < until, f"engines {left} serve and starts {starting} are in flight"
        time.sleep(0.05)
