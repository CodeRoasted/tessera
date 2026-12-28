"""`tessr system lsp`: the Language Server Protocol (3.17) over stdio, a thin client of the engines of the window's Tessera
clones. It frames JSON-RPC messages, keeps the open editor buffers, and maps each request to one engine API
call (`/v1/locate`, `/v1/citers`, `/v1/complete`, `/v1/citations`, `/v1/rename`, `/v1/check`, `/v1/brief`) of the
document's own clone, sending that clone's buffers as the overlay of its working tree; its custom request
`tessr/terminalLinks` maps a terminal line to `/v1/text-links` of the clone of the terminal's directory (without
one, of the window's only served clone), and `tessr/previewSpans` a document to `/v1/citations` with each opening
citation's definition, for the Markdown preview. It holds no resolution, parsing or citation logic: like the CLI, it
imports only the client's modules (`tests/doors/test_lsp.py` checks it).

One process serves the window: a document is answered when its clone (`git rev-parse --show-toplevel` in its
directory) holds `.tessera/registries.toml` and is a workspace folder's own clone or lies below a workspace folder,
tested at each request; anywhere else every request answers `null` and nothing is published or shown (where
it answers). An engine answer is read by its HTTP status: the five reads answer `null` on a failure and show it once;
rename and `tessr.brief` answer it as an error; the process never exits on one (UGD-5, failures).

One thread reads the input as it arrives, whatever is being answered (UGD-5, order and cancellation; ADR-25.2.2):
it applies notifications and `$/cancelRequest`, answers `initialize`, and queues each other request, with the
buffers, folders and unit it reads (`View`), on its lane: `tessr/terminalLinks` on the terminal lane, which keeps only
the newest line; `tessr/previewSpans` on the preview lane, which keeps the newest request per document and drops a
waiting one once a buffer of its clone changes (ADR-25.2.3); every other request on the editor lane. A
worker per lane answers its lane's requests one at a time, in the order read, so an editor request never waits behind
a terminal or a preview one; a terminal request starts only while the editor lane is idle, and a preview request only
while the editor and the terminal lanes are both idle.

Diagnostics are the findings `check --tree worktree` locates in a clone's open buffers, changed or not, and in its
changed paths (`/v1/check` with `changed` and the buffers, ADR-25.2.6.1), run once the buffers have been quiet for
`DEBOUNCE_SECONDS`, one Error diagnostic per error; an error located in no file is shown as a message. A change of the
working tree is one too: after `initialized`, a client that offers dynamic registration is asked to watch `**/*`
(`workspace/didChangeWatchedFiles`), and, when it offers relative patterns, each served clone's Ledger view and Scope
stores in its git directories; an event outside a clone's git directories judges its buffers again, and so does one
that moves its Ledger view or a Scope's store, a fetch made outside the editor, while the engine's own writes there
judge nothing; `workspace/semanticTokens/refresh` follows that judgement when the client supports it
(ADR-25.2.6.1). Every message is written as canonical JSON, so a session replayed against the same tree answers the
same bytes.

Standard output carries the protocol alone. The process keeps a log for a person (`doorlog`, UGD-5): its start,
its client, its folders, the engines it connects to or starts, each error, each request refused, failed or slower
than 1 s, each check that failed or was that slow, and its exit. An error also goes to standard error, which holds
nothing else but the three lines a terminal is told and the log's own failure. An interrupt stops it with status 130
and no traceback."""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO
from urllib.parse import urlparse
from urllib.request import url2pathname

from .. import product_version, quantity
from ..foundation.errors import TesseraError, fail, recorded, rendered, shown_answer, visible
from ..foundation.gitio import Git
from ..foundation.logstamp import trace
from ..foundation.numbers import number_of
from ..foundation.runtime import current_folder, is_terminal
from ..foundation.wire import UNANSWERED, build_digest, canonical_json
from .cli import UNPAINTED, brief_text, names_notices
from .client import Client, declares, find_worktree, read_log
from .doorlog import (ANSWERED, CANCELLED, FAILED, REFUSED, SLOW_MS, DoorLog, Interrupt, bare, milliseconds,
                      outcome_text, quoted)

DEBOUNCE_SECONDS = 0.3
BRIEF_COMMAND = "tessr.brief"
ERROR_SEVERITY = 1
DEBT_SEVERITY = 3
"""A finding counted as debt is published as Information (ADR-26.2.25.5): what a file paid down has left, never red."""
RESOLVE = "completionItem/resolve"
STEM_ITEM = "stem"
"""The engine's kind of a prefix stem's item (`navigation.PREFIX_STEM`)."""
ITEM_KINDS = {"address": 20, "name": 20, "alias": 20, STEM_ITEM: 13}
"""Each item's LSP `kind` (ADR-25.2.13): an Address (an id or a section), a name and an alias `EnumMember` (20), the
token type of the Citation it writes; a prefix stem `Enum` (13), the Registry being the enumeration. Never `Text`
(1)."""
MARK = "Tessera"
"""What every completion item says it is, in `labelDetails.description` and at the head of its `detail`."""
TOKEN_TYPE = "enumMember"
DECLARATION_MODIFIER = "declaration"
TOKEN_MODIFIERS = (DECLARATION_MODIFIER, "deprecated", "refused")
MODIFIER_BITS = {"declaration": 1, "retired": 2, "refused": 4}
_ENCODED_DRIVE = re.compile(r"\A/([A-Za-z])%3[Aa](?=/|\Z)")
DEPRECATED_TAG = 1
SHOW_ERROR = 1
STALE = "E-CLIENT-STALE"
REQUEST_FAILED = -32803
METHOD_NOT_FOUND = -32601
INVALID_REQUEST = -32600
PARSE_ERROR = -32700
SERVER_NOT_INITIALIZED = -32002
REQUEST_CANCELLED = -32800
SERVER_CANCELLED = -32802
DIAGNOSTICS_NOTE = ("pushed: textDocument/publishDiagnostics, the errors of tessr check --tree worktree located in "
                    "every open buffer and every changed path")
UNREADABLE_CONFIGURATION = "configuration: default branch (the working tree's .tessera/ is unreadable)"
TERMINAL_LINKS = "tessr/terminalLinks"
TERMINAL_UNITS = "utf-16"
PREVIEW_SPANS = "tessr/previewSpans"
PREVIEW_UNITS = "utf-16"
OPENS = "opens"
"""The `kind` of a `/v1/text-links` link that opens: the only one a terminal links."""
TERMINAL_LANE, EDITOR_LANE, PREVIEW_LANE = "terminal", "editor", "preview"
LANES = (EDITOR_LANE, TERMINAL_LANE, PREVIEW_LANE)
"""The lanes, in the order they are woken and outrank each other (ADR-25.2.2)."""
BUFFER_CHANGES = ("textDocument/didOpen", "textDocument/didChange", "textDocument/didClose")
WATCHED_FILES = "workspace/didChangeWatchedFiles"
WATCHER = {"globPattern": "**/*", "kind": 7}
"""The watcher of the window the server registers (ADR-25.2.6.1): every path of it, created, changed or deleted."""
LEDGER_PATTERNS = ("refs/tessera/**", "packed-refs")
"""The paths of a clone's common git directory a fetch, a sync or a write of a Ledger moves and a judgement reads, the
Ledger view: what the server watches there, relative to it (ADR-25.2.6.1)."""
STORES_PATTERN = "tessera/scopes/**"
"""The paths of a clone's own git directory that hold each Scope's store (`scopes.STORES`), which a fetch moves and a
judgement reads: what the server watches there, relative to it (ADR-25.2.6.1)."""
REGISTER = "client/registerCapability"
TOKENS_REFRESH = "workspace/semanticTokens/refresh"
NOT_WATCHED = "working tree not watched"
READ_CHUNK = 1 << 16
WAITING, RUNNING = "waiting", "running"
CANCELLED_ANSWER = {"error": {"code": REQUEST_CANCELLED, "message": "the client cancelled this request"}}
SUPERSEDED_ANSWER = {"error": {"code": SERVER_CANCELLED,
                               "message": f"a newer {TERMINAL_LINKS} line replaced this one before it started"}}
NEWER_PREVIEW_ANSWER = {"error": {"code": SERVER_CANCELLED,
                                  "message": f"a newer {PREVIEW_SPANS} of this document replaced this one before it "
                                             "started"}}
CHANGED_PREVIEW_ANSWER = {"error": {"code": SERVER_CANCELLED,
                                    "message": f"a buffer of this document's clone changed before this {PREVIEW_SPANS} "
                                               "started"}}
LSP_DOOR = "lsp"
NOTICE = ("tessr system lsp: the language server an editor starts. It is waiting for an editor's",
          "LSP messages on standard input: there is nothing to type. Ctrl-C stops it.")
"""The first two of the three lines the server writes on standard error when its standard input is a terminal
(UGD-5); the third names its log."""
UNEXPECTED = "an exception the server did not expect"


def file_path(uri_path: str) -> Path:
    """The filesystem path of a `file:` URI's path, through `url2pathname`: on Windows a drive letter, written
    `/C:/` or, as VS Code writes it, `/c%3A/`, becomes `C:\\`; the colon is decoded first because `url2pathname`
    reads a drive only from a literal one (without it, both spellings gave no path on Windows 11, CPython 3.12.10,
    surveyed 2026-10-28)."""
    return Path(url2pathname(_ENCODED_DRIVE.sub(r"/\1:", uri_path)))


def _moves_ledger_view(parts: tuple[str, ...]) -> bool:
    """Whether a path of a common git directory, as its parts below it, holds the Ledger view: below `refs/tessera/`,
    or `packed-refs`, where git packs those refs too."""
    return parts == ("packed-refs",) or (len(parts) > 2 and parts[:2] == ("refs", "tessera"))


def _moves_store(parts: tuple[str, ...]) -> bool:
    """Whether a path of a clone's own git directory, as its parts below it, lies in a Scope's store: below
    `tessera/scopes/`."""
    return len(parts) > 2 and parts[:2] == ("tessera", "scopes")


class ResponseError(Exception):
    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data

    def answer(self) -> dict[str, Any]:
        error = {"code": self.code, "message": self.message}
        if self.data is not None:
            error["data"] = self.data
        return {"error": error}


@dataclass(frozen=True)
class View:
    """What a request reads of the server's state, as it stood when the request was read (ADR-25.2.3): the open
    buffers by URI, the version of each the client last sent, the workspace folders, and the column unit
    `initialize` agreed."""
    documents: dict[str, str]
    versions: dict[str, int | None]
    folders: tuple[Path, ...]
    units: str


@dataclass
class Pending:
    """A request read and not yet answered, in the table of requests (ADR-25.2.2): `WAITING` on its lane's
    queue, then `RUNNING` on its lane's worker; `cancelled` once a `$/cancelRequest` of it is read while it runs."""
    ident: Any
    method: str
    params: dict[str, Any]
    lane: str
    view: View
    state: str = WAITING
    cancelled: bool = field(default=False)
    read_at: float = field(default_factory=time.monotonic)


def _document_uri(params: dict[str, Any]) -> str | None:
    """The URI of a request's `textDocument`, None when it names none."""
    document = params.get("textDocument")
    return document.get("uri") if isinstance(document, dict) else None


def _engine_error(payload: dict[str, Any]) -> ResponseError:
    return ResponseError(REQUEST_FAILED, rendered(payload["error"]), payload["error"])


class FramingLost(Exception):
    """A header block with no `Content-Length`, or one whose value is no non-negative integer: nothing says where the
    message ends, so no later byte can be read as a message (UGD-5, a message it cannot read). Its text says what
    was read."""


@dataclass(frozen=True)
class Unreadable:
    """A body whose framing holds but which is no JSON (`PARSE_ERROR`) or no JSON-RPC 2.0 message
    (`INVALID_REQUEST`): answered with that error, `id` null, and the stream read on. `what` says why."""
    code: int
    what: str


class Frames:
    """The JSON-RPC messages of a `Content-Length` framed stream, read a burst at a time: `burst` answers every
    message that the bytes read so far complete, and reads one more chunk (`read1`: what is buffered, else one read,
    which blocks until input arrives) only when none is complete. A client's single write of many messages is thus
    one burst, handled whole before the server answers or wakes a lane (on 2026-11-03, waking a lane per message made a
    hover written behind 20 sweep rows wait 2.08 ms, against 0.12 ms alone, Linux under WSL2). A body that is no
    JSON-RPC 2.0 message is an `Unreadable` among them; a header block that loses the framing ends the messages
    read before it, and the next burst raises `FramingLost`."""

    def __init__(self, stream: BinaryIO):
        self.stream = stream
        self.buffer = bytearray()
        self.lost: str | None = None

    def burst(self) -> list[dict[str, Any] | Unreadable] | None:
        """The complete messages read so far, at least one; None at the end of the stream."""
        while True:
            messages = self._complete()
            if messages:
                return messages
            if self.lost is not None:
                raise FramingLost(self.lost)
            chunk = self.stream.read1(READ_CHUNK)
            if not chunk:
                return None
            self.buffer += chunk

    def _complete(self) -> list[dict[str, Any] | Unreadable]:
        out: list[dict[str, Any] | Unreadable] = []
        start = 0
        while self.lost is None:
            length, cursor = None, start
            while True:
                end = self.buffer.find(b"\n", cursor)
                if end < 0:
                    del self.buffer[:start]
                    return out
                line, cursor = bytes(self.buffer[cursor:end + 1]), end + 1
                if line in (b"\r\n", b"\n"):
                    break
                name, _, value = line.partition(b":")
                if name.strip().lower() == b"content-length":
                    written = value.strip()
                    length = number_of(written)
                    if length is None:
                        self.lost = f"a Content-Length of {quoted(written.decode('utf-8', 'replace'))}, " \
                            "not a non-negative integer"
                        return out
            if length is None:
                self.lost = "a header block with no Content-Length"
                return out
            if len(self.buffer) - cursor < length:
                del self.buffer[:start]
                return out
            out.append(_message(bytes(self.buffer[cursor:cursor + length])))
            start = cursor + length
        return out


def _message(body: bytes) -> dict[str, Any] | Unreadable:
    """A framed body as the message it carries, or why it carries none."""
    try:
        message = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return Unreadable(PARSE_ERROR, f"not a JSON message: {exc}")
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return Unreadable(INVALID_REQUEST, "not a JSON-RPC 2.0 message")
    return message


def frame(message: dict[str, Any]) -> bytes:
    body = canonical_json(message)
    return b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body


def _where(card: dict[str, Any]) -> str:
    return f"{card['path']}:{card['line']}" if card["path"] and card["line"] else (card["path"] or "no file")


def _item(item: dict[str, Any], position: int, replace: dict[str, Any], uri: str) -> dict[str, Any]:
    """An engine's completion item as LSP's (ADR-25.2.13), the same bytes for every client: its `kind`, `Tessera` as
    `labelDetails.description`, its `labelDetails.detail` and `detail` saying each fact once, a retired one tagged
    deprecated, and in `data` what its resolve reads."""
    kind, label = item["kind"], item["label"]
    written, item = item, shown_answer(item)
    if kind == STEM_ITEM:
        shown, detail = f" {item['title']}", f"{MARK} registry · {item['title']}"
    elif kind == "alias":
        shown, detail = f" alias of {item['primary']}", f"{MARK} name · alias of {item['primary']}"
    elif kind == "name":
        shown, detail = None, f"{MARK} name · {item['meaning']}"
    else:
        title = item["title"]
        shown = f" {title}" if title else None
        detail = (f"{MARK} · {label} · {title}" + (" (retired)" if item["retired"] else "")) if title \
            else f"{MARK} · {label} · {item['state']}"
    out = {"label": label, "kind": ITEM_KINDS[kind],
           "labelDetails": {**({"detail": shown} if shown is not None else {}), "description": MARK},
           "detail": detail, "sortText": f"{position:05d}", "filterText": written["insert"],
           "textEdit": {"range": replace, "newText": written["insert"]}, "data": {"uri": uri, "label": label}}
    if item.get("retired"):
        out["tags"] = [DEPRECATED_TAG]
    return out


def _card_markdown(card: dict[str, Any]) -> str:
    """The hover card: address and title, registry key and title, path:line, state, then the lead
    paragraph (labelled: the markerless summary) or a table row's fields. A global
    entry's card is headed by its name alone, never its number (ADR-23.2.10), and shows the name's meaning under its
    header line, as `tessr explain` prints it. A name's number that this clone only counts (`counted`) says so in place of
    a name (ADR-23.2.6). A foreign node's card that no local clone opens ends with the setting
    that would (`clone_setting`, ADR-33.2.5)."""
    card = shown_answer(card)
    if card.get("counted"):
        return (f"**{card['address']}**\n\nthis clone holds no ledger of {card['registry']}, so it cannot say which name "
                "this number is")
    if card.get("global") and card["title"]:
        head = f"**{card['title']}**"
    else:
        head = f"**{card['address']}**" + (f" · {card['title']}" if card["title"] else "")
    lines = [head, "",
             f"`{card['registry']}` ({card['registry_title']}) · {_where(card)} · {card['state']}"]
    if card["reason"]:
        lines += ["", f"Retired: {card['reason']}"]
    if card.get("meaning"):
        lines += ["", card["meaning"]]
    if card["fields"]:
        lines += [""] + [f"{header}: {value}  " for header, value in card["fields"]]
    elif card["lead"]:
        lines += ["", "*Lead paragraph:*", "", card["lead"]]
    unopened = card.get("clone_setting")
    if unopened is not None:
        lines += ["", f"Open in a clone of {unopened['scope']}: `{unopened['command']}`"]
    return "\n".join(lines)


BREAK = "\u200b"
"""A zero-width space: where a terminal link's tooltip may wrap. VS Code's hover writes the tooltip as text, every space
a no-break space (`MarkdownString.appendText`), so its only other break points would be its hyphens and slashes."""

JOIN = "\u2060"
"""A word joiner: no wrap at the hyphen or slash it follows, so a path is never cut there."""


def _tooltip(card: dict[str, Any]) -> str:
    """A terminal link's tooltip (terminal links): the hover card's first two lines as one line of text,
    `ADR-3 · One engine per clone, thin doors · adr · docs/adr/ADR-003-….md:1 · bound`. It wraps after a separator
    (`BREAK` after each ` · `) or between two words of the title, never inside the path (`JOIN` after each of its
    hyphens and slashes); the address, which a break opportunity follows three characters on, is never cut either."""
    card = shown_answer(card)
    title = [card["title"].replace(" ", f" {BREAK}")] if card["title"] else []
    where = re.sub(r"([-/])", rf"\1{JOIN}", _where(card))
    head = [] if card.get("global") and card["title"] else [card["address"]]
    return f" · {BREAK}".join([*head, *title, card["registry"], where, card["state"]])


def _is_address(arguments: Any) -> bool:
    """Whether `tessr.brief`'s arguments are `[{"address": string}]`, an Address or a declared name, as the MCP door's
    `brief` tool takes it."""
    return (isinstance(arguments, list) and len(arguments) == 1 and isinstance(arguments[0], dict)
            and isinstance(arguments[0].get("address"), str))


def _is_position(arguments: Any) -> bool:
    """Whether `tessr.brief`'s arguments are `[uri string, {"line": int, "character": int}]`, each int not negative
    and no bool."""
    if not (isinstance(arguments, list) and len(arguments) == 2 and isinstance(arguments[0], str)
            and isinstance(arguments[1], dict)):
        return False
    return all(type(arguments[1].get(key)) is int and arguments[1][key] >= 0 for key in ("line", "character"))


class Server:
    def __init__(self, stdin: BinaryIO, stdout: BinaryIO, cwd: Path, log: DoorLog | None = None):
        """`log` is the server's log (`DoorLog`, UGD-5); without one, the server writes no log file and its errors
        still go to standard error."""
        self.stdin, self.stdout, self.cwd = stdin, stdout, cwd
        self.log = log if log is not None else DoorLog(LSP_DOOR, None, None, None, False)
        # The engine each clone's client was last answered by, as the log last named it: its pid, and the engines the
        # client had started then (UGD-5, the log's `engine` line).
        self.engines: dict[Path, tuple[int, int]] = {}
        # Why `run` returned, which the log's `exit` line names.
        self.cause = "the input ended without shutdown and exit"
        self.write_lock = threading.Lock()
        # One state lock, a condition per waiter on it: the diagnostics thread (`state_lock`), each lane's worker
        # (`lane_ready`) and `exit` (`drained`), so that what wakes one never wakes the others.
        lock = threading.RLock()
        self.state_lock = threading.Condition(lock)
        self.lane_ready = {lane: threading.Condition(lock) for lane in LANES}
        self.drained = threading.Condition(lock)
        self.failure_lock = threading.Lock()
        self.initialized = False
        self.folders: list[Path] = []
        self.toplevels: dict[Path, Path | None] = {}
        self.names: dict[tuple[Path, str], str] = {}
        self.clients: dict[Path, Client] = {}
        self.units = "utf-16"
        self.documents: dict[str, str] = {}
        self.versions: dict[str, int | None] = {}
        self.published: dict[Path, set[str]] = {}
        self.shown: dict[Path, list[str]] = {}
        self.failures: dict[Path, tuple[Any, ...]] = {}
        self.dirty: set[Path] = set()
        # The clones a working-tree change made dirty (`workspace/didChangeWatchedFiles`): their next judgement is
        # followed by `workspace/semanticTokens/refresh` (ADR-25.2.6.1).
        self.watched: set[Path] = set()
        # What the client declared at `initialize`: dynamic registration of watched files, its relative patterns, and
        # token refresh.
        self.watching = False
        self.relative = False
        self.refreshing = False
        # The clones whose git directories' watchers are registered (`_watch_git_dirs`), each once.
        self.git_watched: set[Path] = set()
        # The server's own requests to the client, by id, the method each sent; each clone's own and common git
        # directories (`git_dirs_of`).
        self.asked: dict[str, str] = {}
        self.git_dirs: dict[Path, tuple[Path, Path]] = {}
        self.due: float | None = None
        self.shutdown_requested = False
        # Set once `run` has written its last answer: every thread it started ends, the diagnostics thread at
        # `shutdown` already (`_diagnosing`).
        self.ended = False
        self.threads: list[threading.Thread] = []
        # The exit status once a client of this server is stale (UGD-5, a stale server exits), else None.
        self.stale: int | None = None
        self.requests: dict[Any, Pending] = {}
        self.lanes: dict[str, deque[Pending]] = {lane: deque() for lane in LANES}
        self.running: set[str] = set()
        self.unwritten = 0
        # `shutdown`'s id while it waits for the requests read before it, and the time it was read, held in a tuple so
        # that any id is held.
        self.closing: tuple[Any, float] | None = None
        # The reader's burst (`Frames.burst`): the answers it decided (a cancellation, a newer terminal line) and the
        # lanes it queued requests on, written and woken once the burst is handled (`_end_burst`). Reader only.
        self.outbox: list[tuple[Any, dict[str, Any]]] = []
        self.woken: set[str] = set()
        self.local = threading.local()

    # -- transport ---------------------------------------------------------------------------------------

    def send(self, message: dict[str, Any]) -> None:
        self._write(frame({"jsonrpc": "2.0", **message}))

    def _write(self, data: bytes) -> None:
        with self.write_lock:
            self.stdout.write(data)
            self.stdout.flush()

    def notify(self, method: str, params: Any) -> None:
        self.send({"method": method, "params": params})

    def run(self) -> int:
        """The reader: every message as it arrives, a burst at a time (`Frames`). `exit` (or the end of the input)
        returns once every request read before it has been answered, `shutdown`'s included, and every thread it
        started has ended (`_end`): once it returns, the door sends the engine nothing. A body that is no JSON-RPC 2.0
        message is answered `-32700` or `-32600`, `id` null, logged as an error, and the next message read; a header
        block that loses the framing is logged as an error and ends the reading, as the end of the input does, with
        status 1 (UGD-5, a message it cannot read)."""
        self.threads = [threading.Thread(target=self._diagnostics_loop, daemon=True),
                        *(threading.Thread(target=self._lane_loop, args=(lane,), daemon=True) for lane in self.lanes)]
        for thread in self.threads:
            thread.start()
        frames = Frames(self.stdin)
        exited = False
        while not exited:
            try:
                burst = frames.burst()
            except FramingLost as lost:
                self.log.event(f"error the input lost its framing: {lost}", error=True)
                self.cause = "the input lost its framing"
                break
            if burst is None:
                break
            for message in burst:
                if isinstance(message, Unreadable):
                    self.send({"id": None, "error": {"code": message.code, "message": message.what}})
                    self.log.event(f"error a message the server cannot read: {message.what}", error=True)
                    continue
                method, params = message.get("method"), message.get("params") or {}
                if method == "exit":
                    exited = True
                    break
                if "method" not in message:
                    self._reply(message)
                    continue
                if "id" not in message:
                    if method == "$/cancelRequest":
                        self._cancel(params.get("id"))
                    else:
                        self._notification(method, params)
                    continue
                self._read_request(message["id"], method, params)
            self._end_burst()
        with self.drained:
            while self.unwritten or self.closing is not None:
                self.drained.wait()
        self._end()
        if exited:
            self.cause = "the editor sent shutdown and exit" if self.shutdown_requested else \
                "the editor sent exit without shutdown"
        return 0 if exited and self.shutdown_requested else 1

    def _end(self) -> None:
        """Once every answer is written: each thread `run` started is woken to end, and has ended. A lane's worker has
        no request left; the diagnostics thread ends its check in flight, if any, and starts none."""
        with self.state_lock:
            self.ended = True
            self.state_lock.notify()
            for ready in self.lane_ready.values():
                ready.notify()
        for thread in self.threads:
            thread.join()

    def _end_burst(self) -> None:
        """Once a burst is handled: wake each lane a request was queued on, once, then write the answers the reader
        decided, in one write. A worker woken for every request of a burst would take the interpreter from the reader
        for each, only to find the request already cancelled or replaced."""
        if self.woken:
            with self.state_lock:
                for lane in sorted(self.woken, key=LANES.index):
                    self.lane_ready[lane].notify()
            self.woken.clear()
        if self.outbox:
            answers, self.outbox = self.outbox, []
            self._respond_all(answers)

    def _read_request(self, ident: Any, method: str, params: dict[str, Any]) -> None:
        """A request as it is read: `initialize`, one before it and one after `shutdown` are answered at once;
        `shutdown` once every request read before it has been answered; any other is entered in the table with the
        view it reads and queued on its lane, where a terminal request answers the one waiting there, if any,
        ServerCancelled (the newest line is kept), and a preview request the one of its document waiting there, if
        any (the newest per document is kept); the lane is woken, and that answer written, when the burst ends."""
        read_at = time.monotonic()
        if method == "initialize" or not self.initialized or self.shutdown_requested:
            self.local.outcome = None
            try:
                answer = {"result": self._request(method, params)}
            except ResponseError as exc:
                answer = exc.answer()
            self.send({"id": ident, **answer})
            self._answered(method, params, read_at, answer, False)
            return
        if method == "shutdown":
            with self.state_lock:
                self.shutdown_requested = True
                self.state_lock.notify()  # the diagnostics thread ends (`_diagnosing`)
                if self.unwritten:
                    self.closing = (ident, read_at)
                    return
            self.send({"id": ident, "result": None})
            self.log.request(lambda: method, ANSWERED, None, time.monotonic() - read_at)
            return
        lane = {TERMINAL_LINKS: TERMINAL_LANE, PREVIEW_SPANS: PREVIEW_LANE}.get(method, EDITOR_LANE)
        pending = Pending(ident, method, params, lane, self.view())
        with self.state_lock:
            if lane == TERMINAL_LANE:
                superseded = list(self.lanes[lane])
            elif lane == PREVIEW_LANE:
                document = _document_uri(params)
                superseded = [waiting for waiting in self.lanes[lane] if _document_uri(waiting.params) == document]
            else:
                superseded = []
            self._drop(lane, superseded)
            self.lanes[lane].append(pending)
            self.requests[ident] = pending
            self.unwritten += 1
        self.woken.add(lane)
        answer = SUPERSEDED_ANSWER if lane == TERMINAL_LANE else NEWER_PREVIEW_ANSWER
        self.outbox += [(waiting.ident, answer) for waiting in superseded]
        for _ in superseded:
            self.log.count(CANCELLED)

    def _drop(self, lane: str, dropped: list[Pending]) -> None:
        """Take waiting requests off their lane and out of the table, under the state lock, the reader answering
        them when its burst ends."""
        for waiting in dropped:
            self.lanes[lane].remove(waiting)
            self._forget(waiting)

    def _buffers_changed(self, clone: Path) -> None:
        """A buffer of `clone` changed (`didOpen`, `didChange`, `didClose`): each preview request of a document of that
        clone still waiting is answered ServerCancelled when the burst ends (ADR-25.2.3). Run, it would
        answer for buffers the client has left, and its graph, built and kept for them, would replace the slot's warm
        one; the one running is never stopped."""
        with self.state_lock:
            waiting = list(self.lanes[PREVIEW_LANE])
        stale = [pending for pending in waiting
                 if (found := self.located(_document_uri(pending.params) or "")) is not None and found[0] == clone]
        if not stale:
            return
        with self.state_lock:
            # A request the preview lane started meanwhile was read before this notification: it runs.
            stale = [pending for pending in stale if pending.state == WAITING]
            self._drop(PREVIEW_LANE, stale)
        self.outbox += [(pending.ident, CHANGED_PREVIEW_ANSWER) for pending in stale]
        for _ in stale:
            self.log.count(CANCELLED)

    def _cancel(self, ident: Any) -> None:
        """`$/cancelRequest`: a waiting request leaves its lane and makes no engine call, answered RequestCancelled
        when the burst it was read in ends (`_end_burst`); a running one is marked, and answered RequestCancelled once
        its engine call returns; an answered or unknown one is ignored."""
        with self.state_lock:
            pending = self.requests.get(ident)
            if pending is None:
                return
            if pending.state == RUNNING:
                pending.cancelled = True
                return
            self.lanes[pending.lane].remove(pending)
            self._forget(pending)
        self.outbox.append((ident, CANCELLED_ANSWER))
        self.log.count(CANCELLED)

    def _idle(self, lane: str) -> bool:
        """Whether a lane has nothing waiting and nothing running, under the state lock."""
        return lane not in self.running and not self.lanes[lane]

    def _startable(self, lane: str) -> bool:
        """Whether a lane's worker may start its oldest request, under the state lock: one is waiting, and every lane
        that outranks it (`LANES`) is idle (`_idle`). So a terminal read starts only while the editor lane is idle
        (ADR-25.2.2), and never shares the door or the engine with an editor request that
        started after it was read; a preview read only while the editor and the terminal lanes are idle
        (ADR-25.2.3), and never shares them with a gesture's request that started after it was read. A request read
        while a read of a lower lane runs shares them with that one read only."""
        if not self.lanes[lane]:
            return False
        return all(self._idle(above) for above in LANES[:LANES.index(lane)])

    def _lane_loop(self, lane: str) -> None:
        """A lane's worker: the oldest request waiting there, once it may start (`_startable`), answered with the view
        it was read with. Its answer is decided under the state lock, where the request leaves the table; a
        cancellation read while it ran drops the result. A lane, once idle, wakes the first lane below it that may
        start (`_startable`), the terminal lane after the editor lane, the preview lane after both. A failure
        that is no `ResponseError` is a defect: it is reported and ends the process, as it did when the reader
        answered requests itself."""
        try:
            while True:
                with self.lane_ready[lane]:
                    while not self.ended and not self._startable(lane):
                        self.lane_ready[lane].wait()
                    if self.ended:
                        return
                    pending = self.lanes[lane].popleft()
                    pending.state = RUNNING
                    self.running.add(lane)
                self.local.view = pending.view
                self.local.outcome = None
                try:
                    answer = {"result": self._answer(pending.method, pending.params)}
                except ResponseError as exc:
                    answer = exc.answer()
                finally:
                    self.local.view = None
                with self.state_lock:
                    self._forget(pending)
                    if pending.cancelled:
                        answer = CANCELLED_ANSWER
                    self.running.discard(lane)
                    below = next((other for other in LANES[LANES.index(lane) + 1:] if self._startable(other)), None)
                    if below is not None:
                        self.lane_ready[below].notify()
                self._respond(pending.ident, answer)
                self._answered(pending.method, pending.params, pending.read_at, answer, answer is CANCELLED_ANSWER)
                self._exit_if_stale()
        except BaseException:
            self.log.event(f"error {trace(sys.exception())}", error=True)
            self.log.end(1, UNEXPECTED)

    def _answered(self, method: str, params: dict[str, Any], read_at: float, answer: dict[str, Any],
                  cancelled: bool) -> None:
        """A request answered, in the log (UGD-5): counted by outcome, and a `request` line when it was refused or
        failed or took 1 000 ms or more. Its outcome is the engine's, as the thread that answered it recorded it
        (`engine`), else a protocol error's code, else answered."""
        recorded = getattr(self.local, "outcome", None)
        if cancelled:
            kind, codes = CANCELLED, None
        elif recorded is not None:
            kind, codes = recorded
        elif "error" in answer:
            kind, codes = REFUSED, f"jsonrpc:{answer['error']['code']}"
        else:
            kind, codes = ANSWERED, None
        self.log.request(lambda: self._subject(method, params), kind, codes, time.monotonic() - read_at)

    def _subject(self, method: str, params: dict[str, Any]) -> str:
        """A request as its log line names it: the method, then its document's clone and path relative to it, with
        the position's line and column counted from 1, when it names a document of a git working tree."""
        named = bare(method) if isinstance(method, str) else quoted(method)
        uri = _document_uri(params) if isinstance(params, dict) else None
        found = self.located(uri) if isinstance(uri, str) else None
        if found is None:
            return named
        clone, path = found
        position = params.get("position")
        at = f":{position['line'] + 1}:{position['character'] + 1}" if isinstance(position, dict) and \
            isinstance(position.get("line"), int) and isinstance(position.get("character"), int) else ""
        return f"{named} {bare(clone.as_posix())} {bare(path)}{at}"

    def _respond(self, ident: Any, answer: dict[str, Any]) -> None:
        self._respond_all([(ident, answer)])

    def _respond_all(self, answers: list[tuple[Any, dict[str, Any]]]) -> None:
        """Write queued requests' answers, one each, in one write; once the last request read before `shutdown` is
        written, `shutdown`'s answer follows it."""
        self._write(b"".join(frame({"jsonrpc": "2.0", "id": ident, **answer}) for ident, answer in answers))
        with self.drained:
            self.unwritten -= len(answers)
            closing = self.closing if self.unwritten == 0 else None
            if self.unwritten == 0 and closing is None:
                self.drained.notify_all()
        if closing is not None:
            self.send({"id": closing[0], "result": None})
            self.log.request(lambda: "shutdown", ANSWERED, None, time.monotonic() - closing[1])
            with self.drained:
                self.closing = None
                self.drained.notify_all()

    def _forget(self, pending: Pending) -> None:
        """Take a request out of the table, under the state lock; a later request reusing its id stays."""
        if self.requests.get(pending.ident) is pending:
            del self.requests[pending.ident]

    # -- clones, paths and the engine ----------------------------------------------------------------------

    def toplevel(self, directory: Path) -> Path | None:
        """The clone a directory is in (`git rev-parse --show-toplevel` run in it, where it answers),
        cached per directory; None for a directory in no git working tree."""
        with self.state_lock:
            if directory in self.toplevels:
                return self.toplevels[directory]
        try:
            found = find_worktree(directory)
        except TesseraError:
            found = None
        with self.state_lock:
            self.toplevels[directory] = found
        return found

    def view(self) -> View:
        """The state a read reads: on a lane's worker, the view its request was read with; elsewhere (diagnostics, a
        request answered as it is read), the state now."""
        held = getattr(self.local, "view", None)
        if held is not None:
            return held
        with self.state_lock:
            return View(dict(self.documents), dict(self.versions), tuple(self.folders), self.units)

    def serves(self, clone: Path) -> bool:
        """Whether the server answers for a clone (where it answers): its working tree holds
        `.tessera/registries.toml`, readable or not, tested now, and it is a workspace folder's own clone or lies
        below a workspace folder, as each clone of a folder opened on a directory of several repositories does; the
        folders are the view's (`view`)."""
        if not declares(clone):
            return False
        return any(clone.is_relative_to(folder) or self.toplevel(folder) == clone for folder in self.view().folders)

    def folder_clones(self) -> list[Path]:
        """The folders' own served clones, in the folders' order: each distinct clone of a workspace folder that the
        server `serves`. A read that names no clone reads one of these, never a clone below a folder, whose being the
        only one the server cannot know (ADR-25.2.1). The folders are the view's (`view`)."""
        return self._serving(clone for folder in self.view().folders if (clone := self.toplevel(folder)) is not None)

    def shown_clones(self) -> list[Path]:
        """The served clones the window shows: each clone holding an open buffer, in the order its first buffer
        opened, then each one whose diagnostics are still published, so that a change of its working tree clears
        them. The buffers are the view's (`view`)."""
        documents = [found[0] for uri in self.view().documents if (found := self.located(uri)) is not None]
        published = sorted((clone for clone, paths in list(self.published.items()) if paths), key=str)
        return self._serving([*documents, *published])

    def sole_clone(self) -> Path | None:
        """The clone a read that names no clone is read in (ADR-25.2.1): the window's one candidate, when the
        candidates, the folders' own served clones and the shown clones below a folder, are exactly one and it is a
        folder's own; else None, since the server never guesses among clones."""
        own = self.folder_clones()
        candidates = [*own, *(clone for clone in self.shown_clones() if clone not in own)]
        return candidates[0] if len(candidates) == 1 and candidates[0] in own else None

    def _serving(self, clones: Iterable[Path]) -> list[Path]:
        """Each distinct clone of `clones` that the server `serves`, in their order."""
        out: list[Path] = []
        for clone in clones:
            if clone not in out and self.serves(clone):
                out.append(clone)
        return out

    def located(self, uri: str) -> tuple[Path, str] | None:
        """A `file:` URI's clone, the working tree its directory is in, and its repository path there; None for
        any other URI or a directory in no git working tree."""
        parsed = urlparse(uri)
        if parsed.scheme != "file":
            return None
        full = file_path(parsed.path)
        clone = self.toplevel(full.parent)
        if clone is None:
            return None
        try:
            relative = full.relative_to(clone)
        except ValueError:
            return None
        return clone, self.listed(clone, PurePosixPath(*relative.parts).as_posix())

    def listed(self, clone: Path, path: str) -> str:
        """`path` as git names it, asked once for each path: an editor spells an ASCII name as the disk does, and may
        spell an accented one otherwise (`listed_name`)."""
        if path.isascii():
            return path
        from ..foundation.listedname import listed_name
        with self.state_lock:
            held = self.names.get((clone, path))
        if held is None:
            held = listed_name(Git(clone), path)
            with self.state_lock:
                self.names[clone, path] = held
        return held

    def path_of(self, uri: str) -> tuple[Path, str] | None:
        """A document's served clone and its repository path there; None for a document of any other clone, which
        the server is silent about."""
        found = self.located(uri)
        return found if found is not None and self.serves(found[0]) else None

    @staticmethod
    def uri_of(clone: Path, path: str) -> str:
        return (clone / path).as_uri()

    def overlay(self, clone: Path) -> dict[str, str]:
        """The open buffers of one clone, by repository path: a buffer belongs to its own clone's overlay only; the
        buffers are the view's (`view`)."""
        return {found[1]: text for uri, text in self.view().documents.items()
                if (found := self.located(uri)) is not None and found[0] == clone}

    def _client(self, clone: Path) -> Client:
        with self.state_lock:
            if clone not in self.clients:
                self.clients[clone] = Client(clone)
            return self.clients[clone]

    def engine(self, clone: Path, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """The engine's answer, read by its status (UGD-5): `200` is an answer; any other status, an engine that
        cannot be started or reached, or an answer that cannot be read is a failure, raised as a `ResponseError` in
        the one message shape. The thread's request records its outcome for the log (`_answered`): an error of status
        below 500 is a refusal by Tessera's rules; the rest is a failure, logged as an `error`, also on standard
        error (UGD-5)."""
        client = self._client(clone)
        try:
            status, payload = client.request("POST", path, {"units": self.view().units, **body,
                                                            "overlay": self.overlay(clone)})
        except TesseraError as exc:
            error = _engine_error({"error": exc.to_json()})
            self._failure(clone, error)
            if any(diag.code == STALE for diag in exc.diagnostics):
                self._failed(clone, error)
                self.stale = exc.exit_code
            raise error from exc
        except (OSError, ValueError) as exc:
            failure = fail("E-ENGINE-UNREACHABLE", client.runtime.endpoint_path.as_posix(),
                           "the engine cannot be started or reached, or its answer cannot be read",
                           "a complete answer from the engine",
                           f"{type(exc).__name__}: {exc}", f"{read_log(client.runtime)} for its report")
            error = _engine_error({"error": failure.to_json()})
            self._failure(clone, error)
            raise error from exc
        self._engine_seen(clone, client)
        if status != 200:
            if "error" not in payload:
                failure = fail("E-ENGINE-UNREACHABLE", client.runtime.endpoint_path.as_posix(),
                               "the engine answered no error with a failing status", "an answer of status 200",
                               f"status {status}", f"{read_log(client.runtime)} for its report")
                error = _engine_error({"error": failure.to_json()})
                self._failure(clone, error)
                raise error
            error = _engine_error(payload)
            if status >= 500:
                self._failure(clone, error)
            else:
                self._record(REFUSED, error)
            raise error
        return payload

    def _record(self, kind: str, error: ResponseError) -> None:
        """The outcome of the request this thread answers, for the log: its first engine call's that did not
        answer."""
        if getattr(self.local, "outcome", None) is None:
            self.local.outcome = (kind, ",".join(sorted(_codes(error.data))))

    def _failure(self, clone: Path, error: ResponseError) -> None:
        """A failure of an engine, or of the client reaching it: recorded, and an `error` event of the clone."""
        self._record(FAILED, error)
        self.log.event(f"error {bare(clone.as_posix())}: {recorded(error.data)}", error=True)

    def _engine_seen(self, clone: Path, client: Client) -> None:
        """The log's `engine` line, when the engine that answered a clone's client is not the one it last named: the
        client started it, or connected to one running."""
        pid = client.answered_by
        if pid is None:
            return
        with self.state_lock:
            seen = self.engines.get(clone)
            if seen is not None and seen[0] == pid:
                return
            started = client.engines_started > (seen[1] if seen is not None else 0)
            self.engines[clone] = (pid, client.engines_started)
        self.log.event(f"engine {bare(clone.as_posix())}: {'started' if started else 'connected'}, pid {pid}")

    def read(self, clone: Path, path: str, body: dict[str, Any]) -> dict[str, Any] | None:
        """One of the five reads: the engine's answer, or None when it answers nothing (no configuration
        can be read) or fails; a failure is shown once, and again only once a read has been answered or the failure
        has changed (RUL-130). Diagnostics share the gate: their failure is shown through it, and their answer does
        not reopen it."""
        try:
            payload = self.engine(clone, path, body)
        except ResponseError as exc:
            self._failed(clone, exc)
            return None
        with self.failure_lock:
            self.failures.pop(clone, None)
        return None if payload.get(UNANSWERED) else payload

    def _failed(self, clone: Path, exc: ResponseError) -> None:
        errors = exc.data if isinstance(exc.data, list) else [exc.data]
        identity = tuple((error["code"], error["location"]) for error in errors)
        with self.failure_lock:
            if self.failures.get(clone) == identity:
                return
            self.failures[clone] = identity
        self.notify("window/showMessage", {"type": SHOW_ERROR, "message": self._prefixed(clone, exc.message)})

    def _prefixed(self, clone: Path, message: str) -> str:
        """A message about one clone, preceded by its path and a line break when more than one clone is served."""
        return f"{visible(str(clone))}\n{message}" if len({*self.folder_clones(), *self.shown_clones()}) > 1 else message

    def _at(self, params: dict[str, Any]) -> tuple[Path, dict[str, Any]] | None:
        found = self.path_of(params["textDocument"]["uri"])
        if found is None:
            return None
        position = params["position"]
        return found[0], {"path": found[1], "line": position["line"] + 1, "character": position["character"]}

    @staticmethod
    def _range(found: dict[str, Any]) -> dict[str, Any]:
        """An engine range as the protocol's: it ends on `end_line` when it carries one (a name crossing a line
        ending), else on its own line."""
        line = found["line"] - 1
        return {"start": {"line": line, "character": found["start"]},
                "end": {"line": found.get("end_line", found["line"]) - 1, "character": found["end"]}}

    def _location(self, clone: Path, path: str, found: dict[str, Any]) -> dict[str, Any]:
        return {"uri": self.uri_of(clone, path), "range": self._range(found)}

    # -- requests ----------------------------------------------------------------------------------------

    def _request(self, method: str, params: dict[str, Any]) -> Any:
        """The answer to a request `_read_request` answers at once: `initialize`, one before it, one after `shutdown`
        (`shutdown` itself is `_read_request`'s); gated: `initialize` first, nothing after `shutdown`."""
        if method == "initialize":
            return self._initialize(params)
        if not self.initialized:
            raise ResponseError(SERVER_NOT_INITIALIZED, "the server is not initialized")
        if self.shutdown_requested:
            raise ResponseError(INVALID_REQUEST, "the server is shutting down")
        return self._answer(method, params)

    def _answer(self, method: str, params: dict[str, Any]) -> Any:
        """The answer to a request past the gate, read in the view (`view`) of the thread answering it."""
        if method == "workspace/executeCommand":
            return self._brief(params)
        if method == "textDocument/semanticTokens/full":
            return self._semantic_tokens(params)
        if method == TERMINAL_LINKS:
            return self._terminal_links(params)
        if method == PREVIEW_SPANS:
            return self._preview_spans(params)
        if method == RESOLVE:
            return self._resolve(params)
        handlers = {
            "textDocument/hover": self._hover, "textDocument/definition": self._definition,
            "textDocument/references": self._references, "textDocument/prepareRename": self._prepare_rename,
            "textDocument/rename": self._rename, "textDocument/completion": self._completion,
        }
        if method not in handlers:
            raise ResponseError(METHOD_NOT_FOUND, f"tessr system lsp does not serve {visible(str(method))}")
        found = self._at(params)
        return None if found is None else handlers[method](params, *found)

    def _initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        """The window's folders (ADR-25.2.1): `workspaceFolders`, else `rootUri`, `rootPath`, the working
        directory. No folder makes it fail: a folder whose clone is no Tessera clone is only never served."""
        folders = [folder["uri"] for folder in params.get("workspaceFolders") or []]
        if not folders and params.get("rootUri"):
            folders = [params["rootUri"]]
        paths = [file_path(urlparse(uri).path) for uri in folders]
        with self.state_lock:
            self.folders = paths or [Path(params.get("rootPath") or self.cwd)]
        offered = ((params.get("capabilities") or {}).get("general") or {}).get("positionEncodings") or []
        self.units = "utf-32" if "utf-32" in offered else "utf-16"
        workspace = (params.get("capabilities") or {}).get("workspace") or {}
        self.watching = (workspace.get("didChangeWatchedFiles") or {}).get("dynamicRegistration") is True
        self.relative = (workspace.get("didChangeWatchedFiles") or {}).get("relativePatternSupport") is True
        self.refreshing = (workspace.get("semanticTokens") or {}).get("refreshSupport") is True
        self.initialized = True
        info = params.get("clientInfo")
        watched = "" if self.watching else f", {NOT_WATCHED}"
        if isinstance(info, dict) and "name" in info:
            version = f" {quoted(info['version'])}" if "version" in info else ""
            self.log.event(f"client {quoted(info['name'])}{version}{watched}")
        else:
            self.log.event(f"client unnamed{watched}")
        self._log_folders()
        return {
            "capabilities": {
                "positionEncoding": self.units,
                "textDocumentSync": {"openClose": True, "change": 1, "save": {"includeText": False}},
                "hoverProvider": True,
                "definitionProvider": True,
                "referencesProvider": True,
                "renameProvider": {"prepareProvider": True},
                "completionProvider": {"triggerCharacters": ["-", "."], "resolveProvider": True},
                "semanticTokensProvider": {"legend": {"tokenTypes": [TOKEN_TYPE],
                                                      "tokenModifiers": list(TOKEN_MODIFIERS)}, "full": True},
                "executeCommandProvider": {"commands": [BRIEF_COMMAND]},
                "workspace": {"workspaceFolders": {"supported": True, "changeNotifications": True}},
                "experimental": {"tessrDiagnostics": DIAGNOSTICS_NOTE},
            },
            "serverInfo": {"name": "tessr", "version": product_version()},
        }

    def _hover(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        """A card only beside a definition (RUL-130): `/v1/locate` decides both in one routine. A red token's reason is
        its diagnostic, whose range is the token's: the editor's own hover shows it (ADR-25.2.6.1)."""
        found = self.read(clone, "/v1/locate", at)
        if found is None or found.get("card") is None:
            return None
        marked = ["", UNREADABLE_CONFIGURATION] if found["unreadable_configuration"] else []
        return {"contents": {"kind": "markdown", "value": "\n".join([_card_markdown(found["card"]), *marked])},
                "range": self._range(found["range"])}

    def _definition(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        found = self.read(clone, "/v1/locate", at)
        definition = None if found is None else found.get("definition")
        return None if definition is None else self._opened(clone, definition)

    def _opened(self, clone: Path, definition: dict[str, Any]) -> dict[str, Any]:
        """The location an engine's `definition` opens, as `textDocument/definition` answers it."""
        position = {"line": definition["line"] - 1, "character": definition["character"]}
        return {"uri": self.uri_of(clone, definition["path"]), "range": {"start": position, "end": position}}

    def _references(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        include = bool((params.get("context") or {}).get("includeDeclaration", False))
        found = self.read(clone, "/v1/citers", {**at, "include_declaration": include})
        if found is None or found.get("address") is None:
            return None
        out = [self._location(clone, found["declaration"]["path"], found["declaration"]["range"])] \
            if found.get("declaration") else []
        return out + [self._location(clone, item["path"], item["range"]) for item in found["citers"]]

    def _prepare_rename(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        found = self.engine(clone, "/v1/rename", at)
        if found["address"] is None:
            return None
        return {"range": self._range(found["range"]), "placeholder": found["label"]}

    def _rename(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        found = self.engine(clone, "/v1/rename", {**at, "new_name": params["newName"]})
        if found["address"] is None:
            return None
        changes: dict[str, list[dict[str, Any]]] = {}
        for edit in found["edits"]:
            changes.setdefault(self.uri_of(clone, edit["path"]), []).append({"range": self._range(edit),
                                                                              "newText": edit["text"]})
        return {"changes": changes}

    def _completion(self, params: dict[str, Any], clone: Path, at: dict[str, Any]) -> Any:
        """The items at a position (ADR-25.2.12, ADR-25.2.13), each marked as Tessera's whatever the client declares
        (`_item`), carrying in `data` the document and the label its resolve reads."""
        found = self.read(clone, "/v1/complete", at)
        if found is None:
            return None
        uri = params["textDocument"]["uri"]
        return {"isIncomplete": found["incomplete"],
                "items": [_item(item, position, self._range(item["range"]), uri)
                          for position, item in enumerate(found["items"])]}

    def _resolve(self, params: dict[str, Any]) -> Any:
        """`completionItem/resolve` (ADR-25.2.13): the item as sent, with `documentation` the hover card of the
        Citation it writes, read from the kept graph; an item with no card (a stem, or an id hover answers nothing on),
        or of no served document, as sent. It never answers an error."""
        data = params.get("data")
        located = self.path_of(data["uri"]) if isinstance(data, dict) and isinstance(data.get("uri"), str) else None
        if located is None:
            return params
        found = self.read(located[0], "/v1/complete", {"path": located[1], "card": data["label"]})
        if found is None or found.get("card") is None:
            return params
        marked = ["", UNREADABLE_CONFIGURATION] if found["unreadable_configuration"] else []
        return {**params, "documentation": {"kind": "markdown",
                                            "value": "\n".join([_card_markdown(found["card"]), *marked])}}

    def _semantic_tokens(self, params: dict[str, Any]) -> Any:
        """A whole document's tokens, so no position: each range as the protocol's five integers, a range
        carrying `declaration`, `retired` or `refused` with the legend's `declaration`, `deprecated` or `refused`
        set (`MODIFIER_BITS`)."""
        located = self.path_of(params["textDocument"]["uri"])
        if located is None:
            return None
        clone, path = located
        found = self.read(clone, "/v1/citations", {"path": path})
        if found is None:
            return None
        data: list[int] = []
        last_line, last_start = 1, 0
        for token in found["ranges"]:
            start_delta = token["start"] - last_start if token["line"] == last_line else token["start"]
            data += [token["line"] - last_line, start_delta, token["end"] - token["start"], 0,
                     sum(bit for key, bit in MODIFIER_BITS.items() if token.get(key))]
            last_line, last_start = token["line"], token["start"]
        return {"data": data}

    def _preview_spans(self, params: dict[str, Any]) -> Any:
        """`tessr/previewSpans` `{"textDocument"}` (the Markdown preview): the semantic tokens' ranges of the
        document (`/v1/citations`, the routine `_semantic_tokens` reads), each citation that opens with the location
        `textDocument/definition` answers there (`_opened`), so the preview cannot classify or open an address apart
        from the editor. `version` is the version of the buffer the answer was computed for, the one the client last
        sent before this request (the view, `View`), so the client keeps the answer under the exact text of that
        version; None when no buffer of the document is open, the answer then computed for the file on the disk.
        Each range is `{"line", "start", "end"}` with `declaration`, `retired`, `refused` or `definition` when it
        carries one, its line zero-based and its offsets in UTF-16 code units whatever `initialize` agreed, since
        the preview's parser indexes a JavaScript string. A document the server is silent about, or a read that
        fails or answers nothing, answers `null`, a failure shown once, as for the five reads."""
        uri = params["textDocument"]["uri"]
        located = self.path_of(uri)
        if located is None:
            return None
        clone, path = located
        found = self.read(clone, "/v1/citations", {"path": path, "units": PREVIEW_UNITS, "definitions": True})
        if found is None:
            return None
        ranges = []
        for token in found["ranges"]:
            span = {**token, "line": token["line"] - 1}
            if "definition" in token:
                span["definition"] = self._opened(clone, token["definition"])
            ranges.append(span)
        return {"version": self.view().versions.get(uri), "ranges": ranges}

    def _terminal_links(self, params: dict[str, Any]) -> dict[str, Any]:
        """`tessr/terminalLinks` `{"text", "cwd"}` (terminal links): the links of one terminal line, its
        offsets in UTF-16 code units whatever `initialize` agreed (`TerminalLink.startIndex` indexes a JavaScript
        string), each with its tooltip (`_tooltip`) and the location `textDocument/definition` answers. `cwd` is the
        terminal directory's URI, read as a document's (`file_path`: a `file:` URI's path, with its drive letter on
        Windows); the clone is the working tree that directory is in. Another scheme, a directory in no git working
        tree, or a clone the server does not serve (`serves`) answers no link and contacts no engine. Without
        `cwd` (a terminal whose directory the editor does not know: no shell integration, no creation directory), the
        clone is the window's one candidate (`sole_clone`); without one there is no link and no engine is contacted
        (ADR-25.2.1). A failure answers no link
        and is shown once, as for the five reads. Only an address that opens is a link: the engine's `refused` and
        `retired` ones (the editor's red and grey) have no location to open, and a terminal's only hover is a link's
        tooltip."""
        text, cwd = params.get("text"), params.get("cwd")
        if not isinstance(text, str) or not isinstance(cwd, (str, type(None))):
            raise ResponseError(INVALID_REQUEST, f'{TERMINAL_LINKS} takes {{"text": string, "cwd"?: string}}')
        if cwd is None:
            clone = self.sole_clone()
        else:
            parsed = urlparse(cwd)
            directory = file_path(parsed.path) if parsed.scheme == "file" else None
            clone = self.toplevel(directory) if directory is not None and directory.is_absolute() else None
        if clone is None or not self.serves(clone):
            return {"links": []}
        found = self.read(clone, "/v1/text-links", {"text": text, "tree": "worktree", "units": TERMINAL_UNITS})
        if found is None:
            return {"links": []}
        return {"links": [{"start": link["start"], "end": link["end"], "tooltip": _tooltip(link["card"]),
                           "location": self._opened(clone, link["definition"])} for link in found["links"]
                          if link["kind"] == OPENS]}

    def _brief(self, params: Any) -> Any:
        """`tessr.brief`: of an address or a name, read in the window's one candidate clone (`sole_clone`); of a
        position, in its document's clone. Silent (`null`) without a candidate, or where no clone of the position is
        served. Its arguments are `[{"address": string}]` or `[uri string, {"line": int, "character": int}]`, each
        checked before it is read: any other shape is refused InvalidRequest, and the server serves on."""
        if not isinstance(params, dict):
            raise ResponseError(INVALID_REQUEST, "workspace/executeCommand takes an object of params")
        if params.get("command") != BRIEF_COMMAND:
            raise ResponseError(METHOD_NOT_FOUND, f"tessr system lsp has no command {visible(str(params.get('command')))}")
        arguments = params.get("arguments") or []
        if _is_address(arguments):
            clone = self.sole_clone()
            if clone is None:
                return None
            payload = self.engine(clone, "/v1/brief", {"term": arguments[0]["address"], "tree": "worktree",
                                                       "named": True})
        elif _is_position(arguments):
            found = self._at({"textDocument": {"uri": arguments[0]}, "position": arguments[1]})
            if found is None:
                return None
            clone, at = found
            payload = self.engine(clone, "/v1/brief", {**at, "named": True})
        else:
            raise ResponseError(INVALID_REQUEST, f"{BRIEF_COMMAND} takes [{{\"address\": string}}] or "
                                                 f"[uri string, {{\"line\": int, \"character\": int}}]")
        shown = shown_answer(payload)
        text = brief_text(shown, UNPAINTED, False)
        return "\n".join([text, *names_notices(shown, text, UNPAINTED)])

    # -- notifications and diagnostics -----------------------------------------------------------------

    def _notification(self, method: str, params: dict[str, Any]) -> None:
        if method == "initialized":
            if self.watching:
                self._ask(REGISTER, {"registrations": [{"id": WATCHED_FILES, "method": WATCHED_FILES, "registerOptions": {
                    "watchers": [WATCHER, *self._git_watchers(self.folder_clones())]}}]})
            return
        if method == WATCHED_FILES:
            self._files_changed(params.get("changes") or [])
            return
        if method == "workspace/didChangeWorkspaceFolders":
            self._folders_changed(params.get("event") or {})
            self._watch_git_dirs(self.folder_clones())
            return
        if method not in ("textDocument/didOpen", "textDocument/didChange", "textDocument/didClose",
                          "textDocument/didSave"):
            return
        document = params.get("textDocument") or {}
        found = self.located(document["uri"])
        with self.state_lock:
            if method == "textDocument/didOpen":
                self.documents[document["uri"]] = document["text"]
                self.versions[document["uri"]] = document.get("version")
            elif method == "textDocument/didChange":
                for change in params.get("contentChanges") or []:
                    self.documents[document["uri"]] = change["text"]
                self.versions[document["uri"]] = document.get("version")
            elif method == "textDocument/didClose":
                self.documents.pop(document["uri"], None)
                self.versions.pop(document["uri"], None)
            if found is not None:
                self.dirty.add(found[0])
                self.due = time.monotonic() + DEBOUNCE_SECONDS
                self.state_lock.notify()
        if found is not None and method in BUFFER_CHANGES:
            self._buffers_changed(found[0])
        if found is not None and method == "textDocument/didOpen":
            self._watch_git_dirs(self._serving([found[0]]))

    def _ask(self, method: str, params: Any) -> None:
        """A request of the server to the client: its id, `tessr/<n>`, never one the client's own requests use."""
        with self.state_lock:
            ident = f"tessr/{len(self.asked) + 1}"
            self.asked[ident] = method
        self.send({"id": ident, "method": method, **({} if params is None else {"params": params})})

    def _reply(self, message: dict[str, Any]) -> None:
        """The client's answer to a request of the server: nothing to do but log a refusal."""
        error = message.get("error")
        if isinstance(error, dict):
            with self.state_lock:
                method = self.asked.get(message.get("id"), "an unknown request")
            self.log.event(f"client refused {method}: {visible(str(error.get('message')))}")

    def git_dirs_of(self, clone: Path) -> tuple[Path, Path]:
        """A clone's own git directory and its common one, as git names them (`rev-parse --absolute-git-dir
        --git-common-dir`, the second relative to the clone when git writes it so), cached: two paths for a linked
        worktree, one twice for any other clone. The engine and the door write in the own one at every request; a
        fetch moves the Ledger view in the common one and each Scope's store in the own one."""
        with self.state_lock:
            if clone in self.git_dirs:
                return self.git_dirs[clone]
        own, common = Git(clone).check("rev-parse", "--absolute-git-dir", "--git-common-dir").lines
        found = Path(own), Path(os.path.normpath(clone / common))
        with self.state_lock:
            self.git_dirs[clone] = found
        return found

    def _git_watchers(self, clones: list[Path]) -> list[dict[str, Any]]:
        """The watchers of each of `clones`' git directories not watched yet (ADR-25.2.6.1), when the client declared
        relative patterns: `refs/tessera/**` and `packed-refs` relative to its common git directory, `tessera/scopes/**`
        relative to its own, every kind of change; none otherwise. Each clone is watched once: its watchers are then
        registered, whatever the client answers."""
        if not self.relative:
            return []
        watchers = []
        for clone in clones:
            with self.state_lock:
                if clone in self.git_watched:
                    continue
                self.git_watched.add(clone)
            own, common = self.git_dirs_of(clone)
            watchers += [{"globPattern": {"baseUri": base.as_uri(), "pattern": pattern}, "kind": 7}
                         for base, pattern in [*((common, pattern) for pattern in LEDGER_PATTERNS),
                                               (own, STORES_PATTERN)]]
        return watchers

    def _watch_git_dirs(self, clones: list[Path]) -> None:
        """A served clone the window shows after `initialized`, a folder's own or one of an opened document: the
        watchers of its git directories registered, one registration of their own (`_git_watchers`)."""
        if not self.watching:
            return
        watchers = self._git_watchers(clones)
        if watchers:
            with self.state_lock:
                ident = f"{WATCHED_FILES}/{len(self.git_watched)}"
            self._ask(REGISTER, {"registrations": [{"id": ident, "method": WATCHED_FILES,
                                                    "registerOptions": {"watchers": watchers}}]})

    def _git_change(self, path: Path, known: Iterable[Path]) -> tuple[bool, set[Path]]:
        """Whether `path` lies in the git directory of a clone of `known`, own or common, and the clones whose
        judgement it moves (ADR-25.2.6.1): below `refs/tessera/` or at `packed-refs` in the common one, below
        `tessera/scopes/` in the own one. Every other path there is the engine's or the door's own write, and moves
        none, so that judging on it does not judge for ever."""
        inside = False
        moved: set[Path] = set()
        for clone in known:
            own, common = self.git_dirs_of(clone)
            for base, moves in ((common, _moves_ledger_view), (own, _moves_store)):
                if path.is_relative_to(base):
                    inside = True
                    if moves(path.relative_to(base).parts):
                        moved.add(clone)
        return inside, moved

    def _files_changed(self, changes: list[Any]) -> None:
        """`workspace/didChangeWatchedFiles` (ADR-25.2.6.1): a changed path's own clone, the working tree its nearest
        existing directory is in (`toplevel`, as for a document), is judged again, once the buffers are quiet, and its
        tokens refreshed after (`_diagnostics_loop`), when it is a folder's own clone or one the window shows. A path in
        such a clone's git directory, own or common, judges each clone whose Ledger view or Scope stores it holds
        (`_git_change`), and no other. A path in no such clone is skipped before any git is run but the one that
        locates each known clone's git directories, once; one in a clone nested in it is that nested clone's, never the
        outer one's."""
        known = {*self.folder_clones(), *self.shown_clones()}
        clones: set[Path] = set()
        for change in changes:
            parsed = urlparse(change.get("uri", "") if isinstance(change, dict) else "")
            if parsed.scheme != "file":
                continue
            path = file_path(parsed.path)
            inside, moved = self._git_change(path, known)
            if inside:
                clones |= moved
                continue
            if not any(path.is_relative_to(clone) for clone in known):
                continue
            directory = next((parent for parent in path.parents if parent.is_dir()), None)
            clone = None if directory is None else self.toplevel(directory)
            if clone in known:
                clones.add(clone)
        if clones:
            with self.state_lock:
                self.dirty |= clones
                self.watched |= clones
                self.due = time.monotonic() + DEBOUNCE_SECONDS
                self.state_lock.notify()

    def _folders_changed(self, event: dict[str, Any]) -> None:
        """`workspace/didChangeWorkspaceFolders`: the folders change, and every clone holding an open buffer or a
        published diagnostic is judged again, so a clone served from now on is diagnosed and one no longer served
        is cleared."""
        added = [file_path(urlparse(folder["uri"]).path) for folder in event.get("added") or []]
        removed = {file_path(urlparse(folder["uri"]).path) for folder in event.get("removed") or []}
        with self.state_lock:
            uris = list(self.documents)
        clones = {found[0] for uri in uris if (found := self.located(uri)) is not None}
        with self.state_lock:
            self.folders = [folder for folder in self.folders if folder not in removed] + \
                [folder for folder in added if folder not in self.folders]
            self.dirty |= clones | {clone for clone, paths in self.published.items() if paths}
            self.due = time.monotonic() + DEBOUNCE_SECONDS
            self.state_lock.notify()
        self._log_folders()

    def _log_folders(self) -> None:
        """One `folder` line per workspace folder (UGD-5): served and its clone, or not served and why."""
        with self.state_lock:
            folders = list(self.folders)
        for folder in folders:
            clone = self.toplevel(folder)
            if clone is None:
                verdict = "not served, no git working tree"
            elif not declares(clone):
                verdict = "not served, no .tessera/registries.toml"
            else:
                verdict = f"served, clone {visible(clone.as_posix())}"
            self.log.event(f"folder {quoted(folder.as_posix())}: {verdict}")

    def _diagnostics_loop(self) -> None:
        """The diagnostics thread: once the debounce has passed, a `check` per dirty clone (`_publish`), until
        `shutdown` is read or `run` ends (`_diagnosing`). A check due then is never sent, nor one of a clone after the
        check in flight, so a closing door starts no engine; a failure that check met still makes a stale server exit
        (`_exit_if_stale`)."""
        while True:
            with self.state_lock:
                while self._diagnosing() and (self.due is None or time.monotonic() < self.due):
                    self.state_lock.wait(None if self.due is None else max(self.due - time.monotonic(), 0))
                if not self._diagnosing():
                    return
                self.due = None
                dirty, self.dirty = sorted(self.dirty, key=str), set()
                watched, self.watched = self.watched, set()
            served = {clone for clone in dirty if self.serves(clone)}
            for clone in dirty:
                with self.state_lock:
                    if not self._diagnosing():
                        break
                self._publish(clone, clone in served)
            if self.refreshing and watched & served and self._diagnosing():
                self._ask(TOKENS_REFRESH, None)
            self._exit_if_stale()

    def _diagnosing(self) -> bool:
        """Whether diagnostics may still send a check, under the state lock: neither `shutdown` read nor `run` ended."""
        return not (self.shutdown_requested or self.ended)

    def _exit_if_stale(self) -> None:
        """A stale server exits (UGD-5) once the request that met the failure is answered and the failure shown: no
        engine it can start is of its build, and an editor starts the current server in its place."""
        if self.stale is not None:
            self.log.end(self.stale, "a stale server: no engine it can start is of its build")

    def _publish(self, clone: Path, served: bool) -> None:
        """One clone's diagnostics: `check` over its buffers, scoped to them and to the changed paths, when it is
        served; when it is not, the diagnostics it published before are cleared and nothing is computed."""
        by_path: dict[str, list[dict[str, Any]]] = {}
        unlocated = []
        if served:
            began = time.monotonic()
            self.local.outcome = None
            try:
                outcome = self.engine(clone, "/v1/check", {"tree": "worktree", "changed": True, "index_file": None})
            except ResponseError as exc:
                kind, codes = self.local.outcome or (FAILED, ",".join(sorted(_codes(exc.data))))
                self.log.event(f"check {bare(clone.as_posix())}: {outcome_text(kind, codes)}, "
                               f"{milliseconds(time.monotonic() - began)} ms")
                self._failed(clone, exc)
                return
            took = milliseconds(time.monotonic() - began)
            if took >= SLOW_MS:
                found = len(outcome["errors"])
                self.log.event(f"check {bare(clone.as_posix())}: {quantity(found, 'finding', 'findings')}, {took} ms")
            located = [(error, where, ERROR_SEVERITY) for error, where in zip(outcome["errors"], outcome["ranges"])]
            located += [(error, where, DEBT_SEVERITY)
                        for error, where in zip(outcome.get("debt", []), outcome.get("debt_ranges", []))]
            for error, where, severity in located:
                message = rendered(error)
                if where is None:
                    unlocated.append(message)
                    continue
                line = where["line"] - 1
                span = {"start": {"line": line, "character": where["start"]},
                        "end": {"line": line, "character": where["end"]}}
                by_path.setdefault(where["path"], []).append({"range": span, "severity": severity,
                                                              "code": error["code"], "source": "tessr",
                                                              "message": message})
        published = self.published.get(clone, set())
        for path in sorted(set(by_path) | published, key=lambda name: name.encode("utf-8", "surrogateescape")):
            self.notify("textDocument/publishDiagnostics", {"uri": self.uri_of(clone, path),
                                                            "diagnostics": by_path.get(path, [])})
        self.published[clone] = set(by_path)
        messages = [self._prefixed(clone, message) for message in unlocated]
        if messages != self.shown.get(clone, []):
            for message in messages:
                self.notify("window/showMessage", {"type": SHOW_ERROR, "message": message})
        self.shown[clone] = messages


def _codes(error: Any) -> list[str]:
    """The codes of an engine error, one object or a list of them."""
    return [item["code"] for item in (error if isinstance(error, list) else [error]) if isinstance(item, dict)]


def main() -> int:
    """Serve the window (UGD-5): the log opened at start, and on a terminal three lines on standard error before
    the first read. An interrupt ends the process with status 130, its exit line written and no traceback, whatever
    its other threads are doing; an exception the server did not expect is logged with its traceback, also on
    standard error, and ends it with status 1. Where the system does not tell the current folder, the refusal is the
    caller's to print, before anything is read."""
    cwd = current_folder()
    interrupt = Interrupt()
    log: DoorLog | None = None
    try:
        terminal = is_terminal(sys.stdin)
        log, _ = DoorLog.opened(LSP_DOOR, cwd, terminal)
        log.start(f"cwd {visible(cwd.as_posix())}")
        if terminal:
            log.notice(NOTICE)
        build_digest()  # the door's build, taken before its first message (a stale client)
        server = Server(sys.stdin.buffer, sys.stdout.buffer, cwd, log)
        status = interrupt.serve(log, server.run)
        log.exited(status, server.cause)
        return status
    except Exception:
        failed = log if log is not None else DoorLog(LSP_DOOR, None, None, None, False)
        failed.event(f"error {trace(sys.exception())}", error=True)
        failed.exited(1, UNEXPECTED)
        return 1
