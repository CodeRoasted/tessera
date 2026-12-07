"""The engine proves its key, and only to a request that proved it (UG-21.1, the client authenticates its engine; AC-241):
`engine.json` names a key of 32 random bytes; a request is admitted by the client's proof of that key for its nonce,
the engine's clone id and `$GIT_DIR` (ADR-3.2), method and path, and by nothing else, a bearer credential refused; every answer to a
request the proof admitted carries the engine's proof, its go-ahead included, and no answer to any other request does;
and every connection the engine accepts has `TCP_NODELAY` set.

The engine is the real one, `serve` on a thread of the test (`support.serving`), spoken to over raw sockets so that
every byte of each answer, the go-ahead's headers included, is what the test reads."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import struct
import sys
import threading
from urllib.parse import quote

import pytest

from support.serving import credential, local_clone, proven_by, serve_in_thread
from support.world import SYMLINKS
from tessr import API_VERSION
from tessr.engine import connections as connections_module
from tessr.engine import engine as engine_module
from tessr.foundation.wire import (BUILD_HEADER, GIT_DIR_HEADER, NONCE_HEADER, PROOF_HEADER, PROOF_SCHEME,
                                   build_digest, client_proof, engine_proof, git_dir_header)

SECONDS = 30.0
"""How long a socket of the test waits for the engine; past it the test fails on what it awaited."""
OTHER_BUILD = "ab" * 32


def _head(port: int, method: str, path: str, headers: dict[str, str], length: int | None = None,
          expect: bool = False, build: str | None = None) -> bytes:
    """A request's line and headers as a client writes them, `Connection: close` so the engine ends the connection once
    it has answered."""
    lines = [f"{method} {path} HTTP/1.1", f"Host: 127.0.0.1:{port}", f"X-Tessera-API: {API_VERSION}",
             f"{BUILD_HEADER}: {build or build_digest()}", "Content-Type: application/json", "Connection: close",
             *(f"{name}: {value}" for name, value in headers.items())]
    if length is not None:
        lines.append(f"Content-Length: {length}")
    if expect:
        lines.append("Expect: 100-continue")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")


def _to_close(sock: socket.socket) -> bytes:
    data = b""
    while chunk := sock.recv(65536):
        data += chunk
    return data


def _exchange(port: int, head: bytes, body: bytes = b"") -> tuple[bytes, bytes]:
    """`head` sent; when it asks for the go-ahead, the engine's first answer read to its blank line and, when that is
    the go-ahead, `body` sent after it; the rest read to the engine's close. Returns the interim answer (empty when none
    was asked for or the engine answered a final status instead) and the final answer."""
    with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
        sock.sendall(head)
        if b"Expect: 100-continue" not in head:
            sock.sendall(body)
            return b"", _to_close(sock)
        first = b""
        while b"\r\n\r\n" not in first:
            chunk = sock.recv(1)
            assert chunk, f"the connection closed within the engine's first answer: {first!r}"
            first += chunk
        if not first.startswith(b"HTTP/1.1 100 "):
            return b"", first + _to_close(sock)
        sock.sendall(body)
        return first, _to_close(sock)


def _proof_of(answer: bytes) -> str | None:
    """The `X-Tessera-Proof` an answer's headers carry, or None."""
    head = answer.split(b"\r\n\r\n", 1)[0].decode("latin-1")
    found = re.findall(rf"^{PROOF_HEADER}: (.*)$", head, re.MULTILINE | re.IGNORECASE)
    assert len(found) <= 1, f"more than one {PROOF_HEADER} in {head!r}"
    return found[0].strip() if found else None


def _status(answer: bytes) -> int:
    return int(answer.split(b" ", 2)[1])


def test_engine_json_names_a_key_of_32_random_bytes_and_no_token(world, monkeypatch):
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert re.fullmatch(r"[0-9a-f]{64}", endpoint.get("key", "")), f"engine.json names key {endpoint.get('key')!r}"
    assert endpoint["key"] == served.engine.key and "token" not in endpoint, endpoint


def test_every_answer_to_a_request_the_proof_admitted_carries_the_engine_s_proof_the_go_ahead_included(
        world, monkeypatch):
    """A read without a body, a read with one (its go-ahead and its answer), and the build's refusal, each proved for
    the nonce its request sent."""
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port, key, clone = served.engine.port, served.engine.key, served.engine.clone
    sent = credential(key, clone, "GET", "/v1/status")
    _, answer = _exchange(port, _head(port, "GET", "/v1/status", sent))
    assert _status(answer) == 200 and _proof_of(answer) == proven_by(key, clone, sent[NONCE_HEADER]), answer[:400]
    body = json.dumps({"registry": "dec", "tree": "worktree"}).encode("utf-8")
    sent = credential(key, clone, "POST", "/v1/list")
    go_ahead, answer = _exchange(port, _head(port, "POST", "/v1/list", sent, len(body), expect=True), body)
    expected = proven_by(key, clone, sent[NONCE_HEADER])
    assert go_ahead.startswith(b"HTTP/1.1 100 ") and _proof_of(go_ahead) == expected, (
        f"the go-ahead {go_ahead!r} does not carry the engine's proof {expected}")
    assert _proof_of(answer) == expected, f"the answer after the go-ahead carries {_proof_of(answer)!r}: {answer[:400]!r}"
    sent = credential(key, clone, "POST", "/v1/mint")
    _, refused = _exchange(port, _head(port, "POST", "/v1/mint", sent, 2, expect=True, build=OTHER_BUILD), b"{}")
    assert _status(refused) == 409 and _proof_of(refused) == proven_by(key, clone, sent[NONCE_HEADER]), refused[:400]


def _near(proof: str) -> str:
    """`proof` but for its last character."""
    return proof[:-1] + ("0" if proof[-1] != "0" else "1")


def _forged(key: str, clone: tuple[str, str]) -> dict[str, dict[str, str]]:
    """Credentials the engine refuses, each by one difference from a client's of `clone`, the engine's clone id and
    `$GIT_DIR`: the proof's last character; a nonce of 31 characters, of uppercase characters, or none, each proved by
    the key as it is; another path; another clone id; no `X-Tessera-Git-Dir`; one naming a directory that does not
    exist, proven as named (ADR-3.2); the proof carrying another value than the header sent; a bearer credential is
    `test_a_bearer_credential_is_refused_shutdown_included`'s."""
    nonce = secrets.token_hex(16)
    clone_id, git_dir = clone
    named = git_dir_header(git_dir)
    proof = client_proof(key, nonce, clone_id, named, "POST", "/v1/list")
    short, upper = nonce[:-1], nonce.upper()

    def proved(nonce: str, clone_id: str = clone_id, header: str = named, proven: str | None = None,
               path: str = "/v1/list") -> dict[str, str]:
        computed = client_proof(key, nonce, clone_id, header if proven is None else proven, "POST", path)
        return {"Authorization": f"{PROOF_SCHEME} {computed}", NONCE_HEADER: nonce, GIT_DIR_HEADER: header}

    return {
        "proof-last-character": {"Authorization": f"{PROOF_SCHEME} {_near(proof)}", NONCE_HEADER: nonce,
                                 GIT_DIR_HEADER: named},
        "nonce-31-characters": proved(short),
        "nonce-uppercase": proved(upper),
        "no-nonce": {"Authorization": f"{PROOF_SCHEME} {proof}", GIT_DIR_HEADER: named},
        "another-path": proved(nonce, path="/v1/check"),
        "another-clone-id": proved(nonce, clone_id=_near(clone_id)),
        "no-git-dir": {"Authorization": f"{PROOF_SCHEME} {proof}", NONCE_HEADER: nonce},
        "git-dir-absent": proved(nonce, header=git_dir_header(git_dir + "-absent")),
        "git-dir-not-proven": proved(nonce, proven=git_dir_header(git_dir + "-absent")),
    }


@pytest.mark.parametrize("forged", list(_forged("6b" * 32, ("0" * 32, "/clone/.git"))))
def test_a_request_whose_proof_or_nonce_is_wrong_is_refused_403_with_no_proof_and_no_go_ahead(
        world, monkeypatch, forged):
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port = served.engine.port
    body = json.dumps({"registry": "dec", "tree": "worktree"}).encode("utf-8")
    forged_credential = _forged(served.engine.key, served.engine.clone)[forged]
    go_ahead, answer = _exchange(port, _head(port, "POST", "/v1/list", forged_credential, len(body), expect=True), body)
    assert go_ahead == b"" and _status(answer) == 403, f"{forged}: go-ahead {go_ahead!r}, answer {answer[:400]!r}"
    assert _proof_of(answer) is None, f"{forged}: the refusal proves the key: {answer[:400]!r}"
    payload = json.loads(answer.split(b"\r\n\r\n", 1)[1])
    assert payload["error"]["code"] == "E-ENGINE-UNREACHABLE", payload


def _named(key: str, clone_id: str, header: str, method: str, path: str) -> dict[str, str]:
    """A client's credential naming its `$GIT_DIR` as `header`, an `X-Tessera-Git-Dir` value, proven as sent."""
    nonce = secrets.token_hex(16)
    return {"Authorization": f"{PROOF_SCHEME} {client_proof(key, nonce, clone_id, header, method, path)}",
            NONCE_HEADER: nonce, GIT_DIR_HEADER: header}


@SYMLINKS
def test_ac241_any_spelling_and_any_encoding_of_the_clone_s_git_dir_reach_its_engine(world, monkeypatch):
    """The clone's `$GIT_DIR` spelled through a symbolic link, and percent-encoded otherwise than the client does (every
    `/` too): each admitted and proven over the value as sent (ADR-3.2)."""
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port, key, (clone_id, git_dir) = served.engine.port, served.engine.key, served.engine.clone
    link = world.root / "link"
    link.symlink_to(repo, target_is_directory=True)
    for header in (git_dir_header((link / ".git").as_posix()), quote(git_dir, safe="")):
        sent = _named(key, clone_id, header, "GET", "/v1/status")
        _, answer = _exchange(port, _head(port, "GET", "/v1/status", sent))
        assert _status(answer) == 200 and _proof_of(answer) == engine_proof(key, sent[NONCE_HEADER], clone_id, header), (
            header, answer[:400])


def test_ac241_a_request_naming_another_directory_is_refused_and_the_engine_keeps_running(world, monkeypatch):
    """A directory that does not exist, and the `$GIT_DIR` of another clone, each named and proven under the key: refused
    403 with no proof, and the engine, its own `$GIT_DIR` unmoved, serves on."""
    repo = local_clone(world)
    other = world.repo("other")
    served = serve_in_thread(world, monkeypatch, repo)
    port, key, (clone_id, git_dir) = served.engine.port, served.engine.key, served.engine.clone
    for directory in (git_dir + "-absent", (other / ".git").resolve().as_posix()):
        sent = _named(key, clone_id, git_dir_header(directory), "GET", "/v1/status")
        _, answer = _exchange(port, _head(port, "GET", "/v1/status", sent))
        assert _status(answer) == 403 and _proof_of(answer) is None, (directory, answer[:400])
    _, served_on = _exchange(port, _head(port, "GET", "/v1/status", credential(key, served.engine.clone, "GET",
                                                                                 "/v1/status")))
    assert _status(served_on) == 200 and served.thread.is_alive(), served_on[:400]


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses to rename a folder while a process holds a file open in "
                                            "it, and the running engine holds its lock")
def test_ac241_a_copy_put_at_a_moved_original_s_path_is_refused_and_that_engine_stops(world, monkeypatch):
    """A's engine running, A moved with a rename and a byte copy of it put at A's former path, no command run in the
    copy: the copy's request, under the key, port and clone id the copy's `engine.json` and `clone-id` carry and naming
    the copy's `$GIT_DIR`, is refused 403 with no proof, and A's engine stops, its own path no longer naming the
    directory it started in (ADR-3.2)."""
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    moved = world.root / "moved"
    os.rename(repo, moved)
    shutil.copytree(moved, repo, symlinks=True)
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    clone_id = (repo / ".git/tessera/clone-id").read_text("ascii").splitlines()[0]
    assert (endpoint["port"], clone_id) == (served.engine.port, served.engine.clone[0]), "the copy carries A's files"
    port = endpoint["port"]
    sent = _named(endpoint["key"], clone_id, git_dir_header((repo / ".git").as_posix()), "GET", "/v1/status")
    _, answer = _exchange(port, _head(port, "GET", "/v1/status", sent))
    assert _status(answer) == 403 and _proof_of(answer) is None, answer[:400]
    served.thread.join(SECONDS)
    assert not served.thread.is_alive() and served.returned == [0], (
        f"A's engine still runs after its own path came to name the copy: serve returned {served.returned}")


def test_a_bearer_credential_is_refused_shutdown_included(world, monkeypatch):
    """No token is drawn or admitted (ADR-3.2, ADR-1.2): a request carrying `Authorization: Bearer <64 hex>` is refused
    403 without a proof, `shutdown` included, and the engine keeps serving (AC-241)."""
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port, bearer = served.engine.port, {"Authorization": f"Bearer {secrets.token_hex(32)}"}
    for method, path, body in (("GET", "/v1/status", b""), ("POST", "/v1/list", b'{"registry": "dec"}'),
                               ("POST", "/v1/mint", b'{"registry": "dec", "title": "T"}'), ("POST", "/v1/shutdown", b"{}")):
        _, answer = _exchange(port, _head(port, method, path, bearer, len(body) if body else None), body)
        assert _status(answer) == 403 and _proof_of(answer) is None, f"{method} {path}: {answer[:400]!r}"
    sent = credential(served.engine.key, served.engine.clone, "GET", "/v1/status")
    _, answer = _exchange(port, _head(port, "GET", "/v1/status", sent))
    assert _status(answer) == 200, f"the engine stopped serving after the bearer requests: {answer[:400]!r}"


def _recording_closes(monkeypatch) -> tuple[list[int | str], list[BaseException], threading.Event]:
    """The bytes left unread on each connection the engine closes, peeked as its socket is closed, and every error a
    connection's thread raised: a socket closed with bytes unread is reset, and on macOS a reset drops what its peer had
    not read yet, the refusal before it included."""
    unread: list[int | str] = []
    errors: list[BaseException] = []
    closed = threading.Event()
    close = engine_module._Server.close_request

    def recording(self, request):
        request.setblocking(False)
        try:
            unread.append(len(request.recv(65536, socket.MSG_PEEK)))
        except BlockingIOError:
            unread.append(0)
        except OSError as exc:
            unread.append(repr(exc))
        close(self, request)
        closed.set()

    monkeypatch.setattr(engine_module._Server, "close_request", recording)
    monkeypatch.setattr(engine_module._Server, "handle_error", lambda self, request, address: errors.append(
        sys.exc_info()[1]))
    return unread, errors, closed


def _byte_by_byte(monkeypatch) -> None:
    """The engine's reads of a connection given one byte at a time, as a socket may deliver them."""
    readinto = connections_module.Prefixed.readinto
    monkeypatch.setattr(connections_module.Prefixed, "readinto", lambda self, buffer: readinto(self, buffer[:1]))


@pytest.mark.parametrize("pieces", ["as sent", "byte by byte"])
def test_a_refusal_at_the_head_reads_the_body_sent_unasked_before_its_connection_closes(world, monkeypatch, pieces):
    """A request refused at its head, its body of `REFUSED_BODY_BYTES` sent at once without asking for the go-ahead,
    gets its 403, then its connection closed with no byte of that body unread, so it ends with the refusal and no reset
    (UG-21.1): the body, longer than what the engine read with the head, is read and dropped after the refusal is
    written, in whatever pieces the socket gives it."""
    unread, errors, closed = _recording_closes(monkeypatch)
    if pieces == "byte by byte":
        _byte_by_byte(monkeypatch)
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port = served.engine.port
    body = b"x" * engine_module.REFUSED_BODY_BYTES
    with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
        sock.sendall(_head(port, "POST", "/v1/list", {}, len(body)) + body)
        answer = _to_close(sock)
        assert closed.wait(SECONDS), "the engine never closed the refused connection"
    assert _status(answer) == 403, answer[:400]
    assert (unread, errors) == ([0], []), (
        f"the engine closed the refused connection with {unread} bytes of its {len(body)}-byte body unread, "
        f"its thread raising {errors}")


def test_a_refusal_at_the_head_waits_for_no_body_past_its_bound_unasked_for_cut_short_or_of_no_length(world,
                                                                                                    monkeypatch):
    """After a 403 at the head, the engine waits for no body longer than `REFUSED_BODY_BYTES`, none of a request that
    asked for the go-ahead, which its client does not send, none past its client's end of sending, and none whose
    `Content-Length` is no number: each connection closes once the 403 is written. The engine's waits for a peer's next
    byte and for an unadmitted head are longer here than the test's socket waits, so a wait for any of these bodies
    fails the test."""
    unread, errors, closed = _recording_closes(monkeypatch)
    monkeypatch.setattr(engine_module, "PEER_WAIT_SECONDS", 4 * SECONDS)
    monkeypatch.setattr(connections_module, "HEAD_DEADLINE_SECONDS", 4 * SECONDS)
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port = served.engine.port
    cases = {"past the bound": _head(port, "POST", "/v1/list", {}, engine_module.REFUSED_BODY_BYTES + 1),
             "asking for the go-ahead": _head(port, "POST", "/v1/list", {}, 16, expect=True),
             "cut short": _head(port, "POST", "/v1/list", {}, 16),
             "no number": _head(port, "POST", "/v1/list", {"Content-Length": "sixteen"})}
    for case, head in cases.items():
        closed.clear()
        with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
            sock.sendall(head)
            if case == "cut short":
                sock.shutdown(socket.SHUT_WR)
            answer = _to_close(sock)
            assert closed.wait(SECONDS), f"{case}: the engine never closed the refused connection"
        assert _status(answer) == 403, (case, answer[:400])
    assert (unread, errors) == ([0] * len(cases), []), (unread, errors)


def _answer(sock: socket.socket) -> bytes:
    """One whole answer read, its head and the body its `Content-Length` names, the connection left open."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(65536)
        assert chunk, f"the connection closed within the answer's head: {data!r}"
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    length = int(re.search(rb"(?im)^Content-Length: *([0-9]+)", head).group(1))
    while len(body) < length:
        chunk = sock.recv(65536)
        assert chunk, f"the connection closed within the answer's body: {data!r}"
        body += chunk
    return head + b"\r\n\r\n" + body


def test_a_refusal_at_the_head_waits_for_its_body_within_its_bound_and_counts_no_peer_gone(world, monkeypatch):
    """A body sent unasked after a 403 at the head is waited for `PEER_WAIT_SECONDS` at most: a client that declares
    one and sends none sees its connection closed at that bound, with its 403. One that resets its connection instead
    ends the wait. Neither is counted gone before its refusal, which was written (UG-21.3)."""
    unread, errors, closed = _recording_closes(monkeypatch)
    gone: list[connections_module.Connection] = []
    record_gone = connections_module.Connections.gone
    monkeypatch.setattr(connections_module.Connections, "gone",
                        lambda self, connection: (gone.append(connection), record_gone(self, connection))[1])
    monkeypatch.setattr(engine_module, "PEER_WAIT_SECONDS", 0.2)
    monkeypatch.setattr(connections_module, "HEAD_DEADLINE_SECONDS", 4 * SECONDS)
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    port = served.engine.port
    with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
        sock.sendall(_head(port, "POST", "/v1/list", {}, 16))
        answer = _to_close(sock)
        assert closed.wait(SECONDS), "the engine never closed the refused connection"
    assert _status(answer) == 403, answer[:400]
    monkeypatch.setattr(engine_module, "PEER_WAIT_SECONDS", 4 * SECONDS)
    closed.clear()
    with socket.create_connection(("127.0.0.1", port), timeout=SECONDS) as sock:
        sock.sendall(_head(port, "POST", "/v1/list", {}, 16))
        reset = _answer(sock)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    assert closed.wait(SECONDS), "the engine never closed the refused connection its client reset"
    assert _status(reset) == 403, reset[:400]
    assert (len(unread), errors, gone) == (2, [], []), (unread, errors, gone)


def _recording_nodelay(monkeypatch, seen: list[int]) -> None:
    """`TCP_NODELAY` read back on each connection the engine records accepted (`Connections.accept`): a connection that
    sends nothing never reaches a handler."""
    accept = connections_module.Connections.accept

    def recording(self, sock):
        seen.append(sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY))
        return accept(self, sock)

    monkeypatch.setattr(connections_module.Connections, "accept", recording)


def test_every_connection_the_engine_accepts_has_tcp_nodelay_set(world, monkeypatch):
    """Read back with `getsockopt` on the engine's own socket of each connection, whatever the connection carries: a
    proved request, a refused one, one that sends nothing (accepted before the request after it, the engine accepting in
    order)."""
    seen: list[int] = []
    repo = local_clone(world)
    _recording_nodelay(monkeypatch, seen)
    served = serve_in_thread(world, monkeypatch, repo)
    port, key, clone = served.engine.port, served.engine.key, served.engine.clone
    _exchange(port, _head(port, "GET", "/v1/status", credential(key, clone, "GET", "/v1/status")))
    _exchange(port, _head(port, "GET", "/v1/status", {}))
    silent = socket.create_connection(("127.0.0.1", port), timeout=SECONDS)
    try:
        _exchange(port, _head(port, "GET", "/v1/status", credential(key, clone, "GET", "/v1/status")))
    finally:
        silent.close()
    assert len(seen) == 4 and all(seen), f"TCP_NODELAY read back on each accepted connection: {seen}"
