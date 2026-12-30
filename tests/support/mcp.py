"""One `tessr system mcp` process, its protocol constants, the `[mcp]` declaration, and a raw engine call through the door:
the MCP, LSP, purge and reset tests share them."""

from __future__ import annotations

import json
import queue
import subprocess
import threading
import time
from pathlib import Path

from support.finals import FinalAnswers
from support.serving import RUNS_NO_GIT, bringing, credential, serving_endpoint
from support.world import INTERPRETER, INTERPRETER_ENV, Drained, clone_of, write_lf


TIMEOUT = 60


CLIENT = "claude-code"


LEGACY, MODERN = "legacy", "modern"


CURRENT = "2026-07-28"


VERSION_KEY = "io.modelcontextprotocol/protocolVersion"


CAPABILITIES_KEY = "io.modelcontextprotocol/clientCapabilities"


MODERN_META = {VERSION_KEY: CURRENT, CAPABILITIES_KEY: {}}


class Mcp:
    """One `tessr system mcp` process: newline-delimited JSON-RPC in and out, every line it writes kept in order."""

    def __init__(self, world, repo: Path, client: str | None = CLIENT, era: str = LEGACY,
                 info: str | None = None, env: dict[str, str] | None = None, asked: str = "2025-03-26",
                 options: tuple[str, ...] = ()):
        """`client` is the launch argument (`--client`, UGD-6 S1; None: launched without it); `era` the protocol
        era the host speaks (UGD-6): a legacy host sends `initialize` asking the revision `asked`, with
        `info` as `clientInfo.name` (by default the launch name); a modern host sends no handshake and puts the
        per-request `_meta` on every request (`call`); `env` overrides the world's environment (a build of
        `test_engine.build_environments`); `options` stand last on the launch (`--kb <dir>`)."""
        self.repo = repo
        self.era = era
        if repo not in world.clones:
            world.clones.append(repo)
        launch = ["--client", client] if client is not None else []
        self.proc = subprocess.Popen([INTERPRETER, "-m", "tessr", "system", "mcp", *launch, *options], cwd=repo,
                                     env={**world.env, **INTERPRETER_ENV, **(env or {})}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE)
        world.doors.append(self.proc)
        self.errors = Drained(self.proc.stderr, "the error stream of tessr system mcp")
        self.incoming: queue.Queue = queue.Queue()
        self.transcript: list[bytes] = []
        self.next_id = 0
        self.ended_at: float | None = None
        self.ended = threading.Event()
        """Set once the server's output has ended, `ended_at` the `time.monotonic()` instant it did."""
        threading.Thread(target=self._read, daemon=True).start()
        self.initialized = None
        if era == LEGACY:
            self.initialized = self.call("initialize", {
                "protocolVersion": asked, "capabilities": {},
                "clientInfo": {"name": info if info is not None else client, "version": "1.0"}})
            if "result" in self.initialized:
                self.notify("notifications/initialized", {})

    def _read(self) -> None:
        for line in self.proc.stdout:
            self.transcript.append(line)
            self.incoming.put(json.loads(line))
        self.ended_at = time.monotonic()
        self.ended.set()
        self.incoming.put(None)

    def send(self, message: dict) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8") + b"\n")
        self.proc.stdin.flush()

    def notify(self, method: str, params: dict) -> None:
        self.send({"method": method, "params": params})

    def call(self, method: str, params: dict | None, meta: dict | None | bool = True) -> dict:
        """`meta`: in a modern session, True sends the per-request `_meta` of `MODERN_META`, a dict sends that
        `_meta` instead, None sends none; a legacy session sends none unless a dict is given."""
        self.next_id += 1
        ident = self.next_id
        self.post(ident, method, params, meta)
        return self.reply(ident)

    def post(self, ident, method: str, params: dict | None, meta: dict | None | bool = True) -> None:
        if meta is True:
            meta = MODERN_META if self.era == MODERN else None
        if meta is not None:
            params = {**(params or {}), "_meta": meta}
        self.send({"id": ident, "method": method, **({"params": params} if params is not None else {})})

    def reply(self, ident) -> dict:
        while True:
            message = self.next_message(f"the reply to request {ident}")
            if message.get("id") == ident:
                return message

    def next_message(self, awaited: str) -> dict:
        """The next message the process wrote; the test fails, naming `awaited`, when none comes within `TIMEOUT` s or
        the process ends its output instead, its exit then waited for as long."""
        try:
            message = self.incoming.get(timeout=TIMEOUT)
        except queue.Empty:
            raise AssertionError(f"tessr system mcp wrote no message within {TIMEOUT} s, awaited: {awaited}") from None
        if message is None:
            code = self.proc.wait(timeout=TIMEOUT)
            raise AssertionError(f"tessr system mcp exited ({code}), awaited: {awaited}: "
                                 f"{self.errors.whole().decode()}")
        return message

    def tool(self, name: str, arguments: dict) -> dict:
        response = self.call("tools/call", {"name": name, "arguments": arguments})
        assert "result" in response, f"tools/call {name} {arguments}: {response}"
        result = response["result"]
        assert len(result["content"]) == 1 and result["content"][0]["type"] == "text", result
        return result

    def data(self, name: str, arguments: dict) -> dict:
        result = self.tool(name, arguments)
        assert not result.get("isError"), f"{name} {arguments}: {result['content'][0]['text']}"
        return json.loads(result["content"][0]["text"])

    def close(self) -> int:
        self.proc.stdin.close()
        code = self.proc.wait(timeout=TIMEOUT)
        self.errors.whole()
        self.proc.stdout.close()
        self.proc.stderr.close()
        return code


def declare_mcp(world, repo: Path, clients=(CLIENT,), max_results: int | None = None, max_bytes: int | None = None,
                commit: bool = True, max_calls_per_minute: int | None = None) -> None:
    """The `[mcp]` table of the repository's configuration, replaced, and committed on the checked-out branch."""
    path = repo / ".tessera/registries.toml"
    base = path.read_text("utf-8").split("\n[mcp]\n", 1)[0].rstrip("\n") + "\n"
    if clients is not None:
        base += "\n[mcp]\nclients = [" + ", ".join(f'"{name}"' for name in clients) + "]\n"
        base += f"max_results = {max_results}\n" if max_results is not None else ""
        base += f"max_bytes = {max_bytes}\n" if max_bytes is not None else ""
        base += f"max_calls_per_minute = {max_calls_per_minute}\n" if max_calls_per_minute is not None else ""
    write_lf(path, base)
    if commit:
        world.commit_all(repo, "the [mcp] table")


def engine_post(world, repo: Path, method: str, path: str, body: dict | None, door: bool = True,
                client: str = CLIENT) -> tuple[int, bytes]:
    """One engine request of the world's environment answered as raw bytes, with the MCP door's headers unless `door` is
    False."""
    from tessr import API_VERSION, product_version
    from tessr.foundation.wire import build_digest

    info = serving_endpoint(world, repo)
    headers = {**credential(info["key"], clone_of(repo), method, path), "X-Tessera-API": str(API_VERSION),
               "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(),
               "Content-Type": "application/json"}
    if door:
        headers.update({"X-Tessera-Door": "mcp", "X-Tessera-Client": client})
    conn = FinalAnswers("127.0.0.1", info["port"], timeout=120)
    sent = body if (method, path) in RUNS_NO_GIT else bringing(repo, body, world.variables())
    conn.request(method, path, body=json.dumps(sent).encode("utf-8") if sent is not None else None, headers=headers)
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, data
