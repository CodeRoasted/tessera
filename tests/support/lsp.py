"""One `tessr system lsp` process driven over framed JSON-RPC, and the citations of a clone: the LSP, MCP, check, move
and reset tests share them."""

from __future__ import annotations

import collections
import json
import queue
import subprocess
import threading
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse
from urllib.request import url2pathname

from support.world import INTERPRETER, INTERPRETER_ENV, Drained


TIMEOUT = 60


class ClaudeCodeDrift(UserWarning):
    """AC-87 passed at an installed Claude Code other than the one tests/fixtures/validated-claude-code-version.json
    records. It lives here, not in the test module, because a pytest-xdist controller rebuilds a worker's warning by
    importing its class's module, and it cannot import a test module."""


def uri_path(uri: str) -> Path:
    """The filesystem path of a `file:` URI the door wrote (`Path.as_uri()`'s spelling), on every OS."""
    return Path(url2pathname(urlparse(uri).path))


class Session:
    """One `tessr system lsp` process: framed JSON-RPC in and out, every message it writes kept in order. A message
    the server pushes while a request waits for its reply is kept for the next read (`unread`), never dropped: the
    server's diagnostics pass runs beside the client's requests, so whether a push lands before or after a reply is the
    platform's timing (on Windows a check's diagnostics came between two hover replies, and a test then waiting for
    them read nothing for 60 s)."""

    def __init__(self, world, repo: Path, encodings: list[str] | None = None, folders: list[Path] | None = None,
                 started: Callable[[subprocess.Popen], None] | None = None, env: dict[str, str] | None = None,
                 workspace: dict | None = None, text_document: dict | None = None):
        """`repo` is the working directory and, unless `folders` names the window's folders in order, its one
        folder; the world stops at teardown any engine a folder's clone runs. `started` is called with the process
        before the door is sent its first message. `env` is laid over the world's environment. `workspace` is the
        client's `capabilities.workspace` (none by default); `text_document` its `capabilities.textDocument`. The
        door's standard error is read as it is written (`errors`), so the door never blocks on it; the world ends
        the door at teardown if the test leaves it running (`World.doors`)."""
        self.repo = repo
        folders = [repo] if folders is None else folders
        for folder in folders:
            if folder not in world.clones:
                world.clones.append(folder)
        self.proc = subprocess.Popen([INTERPRETER, "-m", "tessr", "system", "lsp"], cwd=repo,
                                     env={**world.env, **INTERPRETER_ENV, **(env or {})},
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        world.doors.append(self.proc)
        self.errors = Drained(self.proc.stderr, "the error stream of tessr system lsp")
        self.incoming: queue.Queue = queue.Queue()
        self.unread: collections.deque[dict] = collections.deque()
        self.transcript: list[bytes] = []
        self.next_id = 0
        threading.Thread(target=self._read, daemon=True).start()
        if started is not None:
            started(self.proc)
        general = {"positionEncodings": encodings} if encodings else {}
        self.capabilities = self.request("initialize", {
            "processId": None, "rootUri": folders[0].as_uri(),
            "capabilities": {"general": general, **({"workspace": workspace} if workspace else {}),
                             **({"textDocument": text_document} if text_document else {})},
            "workspaceFolders": [{"uri": folder.as_uri(), "name": folder.name} for folder in folders]})["capabilities"]
        self.notify("initialized", {})

    def _read(self) -> None:
        stream = self.proc.stdout
        while True:
            header = b""
            while not header.endswith(b"\r\n\r\n"):
                char = stream.read(1)
                if not char:
                    self.incoming.put(None)
                    return
                header += char
            length = int(header.split(b"Content-Length: ")[1].split(b"\r\n")[0])
            body = stream.read(length)
            self.transcript.append(body)
            self.incoming.put(json.loads(body))

    def send(self, message: dict) -> None:
        body = json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8")
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.proc.stdin.flush()

    def notify(self, method: str, params: dict) -> None:
        self.send({"method": method, "params": params})

    def call(self, method: str, params: dict) -> dict:
        self.next_id += 1
        ident = self.next_id
        self.send({"id": ident, "method": method, "params": params})
        while True:
            message = self._received(f"the reply to request {ident}, {method}")
            if message.get("id") == ident:
                return message
            self.unread.append(message)

    def next_message(self, awaited: str) -> dict:
        """The next message the process wrote and no read took yet, those a request's wait set aside first
        (`unread`)."""
        return self.unread.popleft() if self.unread else self._received(awaited)

    def _received(self, awaited: str) -> dict:
        """The next message from the process; the test fails, naming `awaited`, when none comes within `TIMEOUT` s or
        the process ends its output instead, its exit then waited for as long."""
        try:
            message = self.incoming.get(timeout=TIMEOUT)
        except queue.Empty:
            raise AssertionError(f"tessr system lsp wrote no message within {TIMEOUT} s, awaited: {awaited}") from None
        if message is None:
            code = self.proc.wait(timeout=TIMEOUT)
            raise AssertionError(f"tessr system lsp exited ({code}), awaited: {awaited}: "
                                 f"{self.errors.whole().decode()}")
        return message

    def request(self, method: str, params: dict):
        response = self.call(method, params)
        assert "error" not in response, f"{method} failed: {response['error']}"
        return response["result"]

    def diagnostics(self, uri: str) -> list[dict]:
        """The next publishDiagnostics for `uri`."""
        while True:
            message = self.next_message(f"the diagnostics of {uri}")
            if message.get("method") == "textDocument/publishDiagnostics" and message["params"]["uri"] == uri:
                return message["params"]["diagnostics"]

    def shown(self) -> str:
        """The next window/showMessage: how an error located in no file of the working tree is shown."""
        while True:
            message = self.next_message("a window/showMessage")
            if message.get("method") == "window/showMessage":
                return message["params"]["message"]

    def open(self, rel: str, content: str | None = None) -> str:
        uri = (self.repo / rel).as_uri()
        body = content if content is not None else (self.repo / rel).read_text("utf-8")
        self.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "markdown", "version": 1,
                                                              "text": body}})
        return uri

    def change(self, uri: str, content: str, version: int) -> None:
        self.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                               "contentChanges": [{"text": content}]})

    def at(self, rel: str, line: int, character: int) -> dict:
        return {"textDocument": {"uri": (self.repo / rel).as_uri()}, "position": {"line": line, "character": character}}

    def close(self) -> None:
        assert self.request("shutdown", None) is None
        self.notify("exit", {})
        assert self.proc.wait(timeout=TIMEOUT) == 0
        self.errors.whole()
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.proc.stderr.close()


REFUSED_MODIFIER = 4
"""The `refused` bit of a semantic token's modifiers, in the legend's order (`doors/lsp.py`, `TOKEN_MODIFIERS`)."""


def semantic_tokens(session: Session, rel: str) -> list[tuple[int, int, int, int]]:
    """The semantic tokens of `rel` (`textDocument/semanticTokens/full`), each as its 0-based line, its start, its
    length and its modifiers."""
    data = session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": (session.repo / rel).as_uri()}})
    decoded, line, column = [], 0, 0
    for index in range(0, len(data["data"]), 5):
        delta_line, delta_start, length, _, modifiers = data["data"][index:index + 5]
        line, column = line + delta_line, (column + delta_start if delta_line == 0 else delta_start)
        decoded.append((line, column, length, modifiers))
    return decoded


def tokens_and_diagnostics(world, repo: Path, rel: str,
                           published: bool) -> tuple[list[tuple[int, int, int, int]], list[dict] | None]:
    """`rel` opened in a session of `repo`: its semantic tokens (`semantic_tokens`) and, when `published` (a file
    with no finding is published nothing), the diagnostics the session publishes for it first."""
    session = Session(world, repo)
    try:
        uri = session.open(rel)
        found = semantic_tokens(session, rel)
        diagnostics = session.diagnostics(uri) if published else None
    finally:
        session.close()
    return found, diagnostics


def citations_of(repo: Path) -> list[tuple[str, int, int, str]]:
    """The AC-78 fixture's address citations (path, 0-based line, 0-based column, address): the two written in prose
    (the entry ids on the root headings of `NOTE-1` and `DEC-2` are declarations, UGD-8.2). The Ledger's number
    `LEX-3`, which `README.md` and NOTE-1.2 still write beside its name, cites nothing and is refused
    `E-CITE-NAME-NUMBER` (AC-432, ADR-23.2.10): those lines cite the Ledger by its name. Under `keyed_registries`,
    where `LEX` is a File registry's prefix, `LEX-3` is an address Citation of its row, and is listed first, twice."""
    numbered = [("README.md", 2, 25, "LEX-3"), ("docs/design-notes/NOTE-1.md", 3, 41, "LEX-3")]
    named = "[global]" in (repo / ".tessera/registries.toml").read_text("utf-8")
    return [*([] if named else numbered), ("docs/lexicon.md", 10, 85, "DEC-2.d4"), ("docs/lexicon.md", 10, 106, "DEC-1")]
