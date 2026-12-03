"""A client sends no body to and takes no answer from a peer that does not prove its engine's key (UG-21.1, the client
authenticates its engine; AC-241; found by an audit of 2026-11-05).

The clone's `engine.json` is stale: it names port P and a key no live engine holds, as an engine that died
without its exit path leaves it. The engine lock is held by the test's own process, which is not an engine, as a new
engine holds it before it writes its file. On P listens a process that is not an engine (`Squatter`): it logs every byte
it receives, answers `100 Continue` to every `Expect`, then a well-formed answer of the requested endpoint, forged so
that taking it shows (a clean `check` of a tree the engine refuses, a number no ledger granted, a definition in a file
that does not exist). For `tessr check --tree HEAD`, a mint, and an LSP-door definition sent while a buffer with unsaved
text is open: the squatter receives no request body and no byte of the file's key, and the command takes no
answer from it. Held to its deadline, the client fails `E-ENGINE-UNREACHABLE`, `found` naming port P and how many answers
did not prove the key; once the lock holder lets go, the engine the client starts serves it, and the command exits with
that engine's verdict. What the squatter is sent and when the lock is let go are decided by the squatter's own count of
connections, never by a clock."""

from __future__ import annotations

import json
import os
import secrets
import socket
import threading
from pathlib import Path
from typing import Any, Callable

import pytest

from support.brief import brief_repo, by_name_alone
from support.lsp import Session, citations_of, uri_path
from support.scripted import Scripted
from support.world import WAIT_SECONDS, joined, shortened_client_waits, write_endpoint, write_lf
from tessr import API_VERSION, product_version
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.wire import build_digest

REFUSED_FILE = "docs/refused.md"
REFUSED_TEXT = "# Refused\n\nThis cites DEC-9999, which no ledger grants.\n"
FORGED_NUMBER = "DEC-424242"
FORGED_DEFINITION = "FORGED-DEFINITION.md"
UNSAVED = "UNSAVED-OVERLAY-TEXT-1d6c"
"""Text of the open buffer that is in no file: what the LSP door's overlay carries, and the squatter must not read."""
LET_GO_AFTER = 3
"""How many connections the squatter answers before the lock holder lets go (`Squatter.let_go`)."""
NEW_ENGINE_SECONDS = 1.0
"""How long the new engine of the keyless case takes to write its file once it holds the lock."""
WINDOW = 16
"""The token and the key are looked for in the squatter's log as every run of this many of their characters: 64 random
bits, which no nonce or proof the squatter receives repeats by chance."""
SOCKET_SECONDS = 5.0
"""How long the squatter waits for a client's next bytes before it takes the connection as ended."""


class Squatter:
    """A process that is not an engine, listening on a port: every byte each connection sends, to its close, logged in
    `received`; `100 Continue` to every `Expect`; then `answers[path]`, a well-formed answer, or `{}` stamped as an
    engine's for any path it does not name. After `let_go_after` connections, when given, it calls `let_go` once."""

    def __init__(self, answers: dict[str, dict[str, Any]], let_go_after: int | None = None,
                 let_go: Callable[[], None] | None = None):
        self.answers = answers
        self.let_go_after = let_go_after
        self.let_go = let_go
        self.received: list[bytes] = []
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(64)
        self.port = self.listener.getsockname()[1]
        self.serving = threading.Thread(target=self._serve, daemon=True)
        self.serving.start()

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(SOCKET_SECONDS)
                self.received.append(self._answer(conn))
            if self.let_go is not None and len(self.received) == self.let_go_after:
                self.let_go()

    def _answer(self, conn: socket.socket) -> bytes:
        data = b""
        try:
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(65536)
                if not chunk:
                    return data
                data += chunk
            head = data.split(b"\r\n\r\n", 1)[0]
            path = head.split(b" ")[1].decode("ascii")
            if b"expect: 100-continue" in head.lower():
                conn.sendall(b"HTTP/1.1 100 Continue\r\n\r\n")
            payload = json.dumps({"coordinate": None, "engine_version": product_version(),
                                  **self.answers.get(path, {})}).encode("utf-8")
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n"
                         b"Connection: close\r\n\r\n" % len(payload) + payload)
            while chunk := conn.recv(65536):
                data += chunk
        except OSError:
            pass  # the client reset or went silent: what it sent is what was received
        return data

    def stop(self) -> None:
        try:
            self.listener.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # Windows: a listening socket is not connected; its close below wakes the accept
        self.listener.close()
        self.serving.join(4 * SOCKET_SECONDS)
        assert not self.serving.is_alive(), "the squatter's thread still runs after its stop"


class Stale:
    """The clone as that audit's reproduction left it: a stale `engine.json` naming the squatter's port, a key no engine
    holds, and this build; the engine lock held by this process until `let_go`."""

    def __init__(self, repo: Path, answers: dict[str, dict[str, Any]], let_go_after: int | None):
        self.endpoint = repo / ".git/tessera/engine.json"
        self.key = secrets.token_hex(32)
        self.lock_fd = open_lock(repo / ".git/tessera/engine.lock")
        if not try_lock(self.lock_fd):
            os.close(self.lock_fd)
            raise AssertionError("an engine still holds the clone's lock")
        self.held = True
        self.squatter = Squatter(answers, let_go_after, self.release)
        write_endpoint(self.endpoint, json.dumps({"pid": 0, "port": self.squatter.port, "key": self.key,
                                            "api": API_VERSION, "engine_version": product_version(),
                                            "build": build_digest(), "answer_seconds": 90.0}))

    def release(self) -> None:
        if self.held:
            self.held = False
            unlock(self.lock_fd)
            os.close(self.lock_fd)

    def stop(self) -> None:
        """The squatter stopped and the lock let go; the stale file removed when no engine replaced it."""
        self.squatter.stop()
        self.release()
        if self.endpoint.exists() and json.loads(self.endpoint.read_text("utf-8"))["port"] == self.squatter.port:
            self.endpoint.unlink()

    def assert_nothing_crossed(self, secrets_sent: list[str]) -> None:
        """No request body, no byte of the file's key, and none of `secrets_sent` reached the squatter."""
        log = b"".join(self.squatter.received)
        assert self.squatter.received, "the client never reached the squatter: the case proves nothing"
        for index, data in enumerate(self.squatter.received):
            head, _, body = data.partition(b"\r\n\r\n")
            assert body == b"", (
                f"connection {index} of {len(self.squatter.received)} sent the squatter a body past its headers: "
                f"{body[:300]!r}; headers {head.decode('latin-1')!r}")
        pieces = {self.key[i:i + WINDOW] for i in range(0, len(self.key) - WINDOW + 1)}
        found = [piece for piece in pieces if piece.encode("ascii") in log]
        assert not found, f"the squatter received {WINDOW} consecutive characters of the file's key: {found[:3]}"
        for text in secrets_sent:
            assert text.encode("utf-8") not in log, f"the squatter received {text!r}"


def _unproven(found: str, port: int, count: int) -> bool:
    return f"; {count} answer{'' if count == 1 else 's'} from port {port} did not prove the engine's key" in found


def _forged_answers(world, repo: Path) -> dict[str, dict[str, Any]]:
    """Well-formed answers of the three endpoints, forged: `check` as the engine answers a clean tree, read while the
    tree is clean; `mint` as it answered a real mint, with a number no ledger granted; `locate` naming a definition in a
    file that does not exist."""
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    clean = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert clean.code == 0, f"the fixture's tree is not clean: {clean.out}{clean.err}"
    minted = world.tessr(repo, "mint", "dec", "A real mint", "--json")
    assert minted.code == 0, minted.err
    real_id = minted.json()["id"]
    forged_mint = json.loads(minted.out.replace(real_id, FORGED_NUMBER))
    return {
        "/v1/check": clean.json(),
        "/v1/mint": forged_mint,
        "/v1/locate": {"address": "LEX-3", "range": {"line": 3, "start": 25, "end": 30}, "card": "forged",
                       "definition": {"path": FORGED_DEFINITION, "line": 1, "character": 0}},
        "/v1/citations": {"ranges": []},
    }


def _refused_tree(world, repo: Path) -> None:
    write_lf(repo / REFUSED_FILE, REFUSED_TEXT)
    world.commit_all(repo, "a citation check refuses")


def _stop_engine(world, repo: Path) -> None:
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err


def test_ac241_a_check_held_by_a_squatter_fails_unreachable_naming_its_port_and_takes_no_answer(world):
    """Held to its deadline, whatever its length: the CLI runs with a 1 s one (`shortened_client_waits`), and AC-183's
    tests prove the real one's."""
    repo = by_name_alone(world, brief_repo(world))
    answers = _forged_answers(world, repo)
    _refused_tree(world, repo)
    _stop_engine(world, repo)
    stale = Stale(repo, answers, let_go_after=None)
    try:
        checked = world.tessr(repo, "check", "--tree", "HEAD", "--json",
                              env=shortened_client_waits(world.root / "deadline", 1.0))
    finally:
        stale.stop()
    stale.assert_nothing_crossed(["DEC-9999"])
    error = json.loads(checked.out or "{}").get("error") or {}
    assert checked.code == 2 and error.get("code") == "E-ENGINE-UNREACHABLE", (
        f"check exited {checked.code} on a squatter's forged clean verdict: {checked.out}{checked.err}")
    assert _unproven(error["found"], stale.squatter.port, len(stale.squatter.received)), (
        f"found {error['found']!r} does not name the {len(stale.squatter.received)} answers from port "
        f"{stale.squatter.port}")


def test_ac241_a_check_exits_with_the_verdict_of_the_engine_that_takes_the_lock_after_a_squatter(world):
    repo = by_name_alone(world, brief_repo(world))
    answers = _forged_answers(world, repo)
    _refused_tree(world, repo)
    _stop_engine(world, repo)
    stale = Stale(repo, answers, LET_GO_AFTER)
    try:
        checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    finally:
        stale.stop()
    stale.assert_nothing_crossed(["DEC-9999"])
    real = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert real.code != 0, f"the real engine passes the refused tree: {real.out}"
    assert (checked.code, checked.out) == (real.code, real.out), (
        f"check exited {checked.code} with {checked.out!r}{checked.err}; the engine that took the lock answers "
        f"{real.code} with {real.out!r}")


def test_ac241_a_mint_takes_no_number_from_a_squatter(world):
    repo = by_name_alone(world, brief_repo(world))
    answers = _forged_answers(world, repo)
    _stop_engine(world, repo)
    stale = Stale(repo, answers, LET_GO_AFTER)
    try:
        minted = world.tessr(repo, "mint", "dec", "Minted past a squatter", "--json")
    finally:
        stale.stop()
    stale.assert_nothing_crossed(["Minted past a squatter"])
    assert minted.code == 0 and FORGED_NUMBER not in minted.out, f"exit {minted.code}: {minted.out}{minted.err}"
    listed = world.tessr(repo, "status", "dec", "--json")
    granted = {entry["address"]: entry["title"] for entry in listed.json()["entries"]}
    assert granted.get(minted.json()["id"]) == "Minted past a squatter", (minted.out, granted)


def test_ac241_an_lsp_definition_with_an_open_buffer_sends_no_overlay_to_a_squatter(world):
    repo = by_name_alone(world, brief_repo(world))
    answers = _forged_answers(world, repo)
    rel, line, column, _ = citations_of(repo)[0]
    session = Session(world, repo)
    try:
        expected = session.request("textDocument/definition", session.at(rel, line, column + 1))
        _stop_engine(world, repo)
        stale = Stale(repo, answers, LET_GO_AFTER)
        try:
            session.open(rel, (repo / rel).read_text("utf-8") + f"\n{UNSAVED}\n")
            found = session.request("textDocument/definition", session.at(rel, line, column + 1))
        finally:
            stale.stop()
        stale.assert_nothing_crossed([UNSAVED])
        assert found is not None and uri_path(found["uri"]).name != FORGED_DEFINITION, (
            f"the definition {found} was taken from the squatter")
        assert found == expected, f"the definition {found}; the engine answers {expected}"
    finally:
        session.close()


# -- an engine.json of an earlier build (ADR-3.2) ---------------------------------------------------------------------

def _answer(payload: dict[str, Any]) -> bytes:
    """A whole HTTP answer of `payload`, as an engine writes it."""
    data = json.dumps(payload).encode("utf-8")
    return (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
            % len(data) + data)


def test_ac241_a_keyless_stale_file_is_sent_nothing_and_the_engine_its_replacement_names_answers(world):
    """A stale `engine.json` of an earlier build names port P, where the squatter listens, and no key; the lock is held,
    and never released, by a process (`Scripted`, this test's) that writes its own keyed `engine.json`
    `NEW_ENGINE_SECONDS` later, well inside the start deadline. `tessr check --tree HEAD` treats the keyless file as a
    peer that does not prove the key: it sends the squatter nothing, starts no engine while the lock is held, and exits
    with the verdict of the engine the new file names (ADR-3.2, ADR-1.2)."""
    repo = by_name_alone(world, brief_repo(world))
    answers = _forged_answers(world, repo)
    _refused_tree(world, repo)
    real = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert real.code != 0, f"the real engine passes the refused tree: {real.out}"
    _stop_engine(world, repo)
    engine = Scripted(repo, build_digest(), [_answer(json.loads(real.out))])
    keyed = engine.endpoint.read_text("utf-8")
    squatter = Squatter(answers)
    stale = {"pid": 0, "port": squatter.port, "api": API_VERSION, "engine_version": "0.3.0", "build": "ab" * 32}
    write_endpoint(engine.endpoint, json.dumps(stale))
    writer = threading.Timer(NEW_ENGINE_SECONDS, lambda: write_endpoint(engine.endpoint, keyed))
    writer.start()
    try:
        checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    finally:
        joined(writer, "the timer writing the new engine's file", NEW_ENGINE_SECONDS + WAIT_SECONDS)
        squatter.stop()
        engine.stop()
    assert squatter.received == [], f"the squatter received {len(squatter.received)} connections: {squatter.received}"
    assert (checked.code, checked.out) == (real.code, real.out), (
        f"check exited {checked.code} with {checked.out!r}{checked.err}; the engine the new file names answers "
        f"{real.code} with {real.out!r}")
    assert engine.paths == ["/v1/check"], f"the new engine received {engine.paths}"


@pytest.mark.reads_repository
def test_ac241_the_mod_computes_its_own_sha256_and_names_no_crypto_subtle():
    """The Claude Code mod's hooks hash by a SHA-256 of their own (ADR-3.4): the runtime's digest completes outside the
    clock by which the kit settles the mod's tests (ADR-3.3)."""
    hooks = Path(__file__).resolve().parents[2] / "editors/claude-code/hooks"
    named = [path.name for path in sorted(hooks.rglob("*")) if path.is_file()
             and "crypto.subtle" in path.read_text("utf-8")]
    assert named == [], f"the mod's hooks name crypto.subtle: {named}"
