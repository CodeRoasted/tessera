"""The LSP door's reads before and after the warm graph (the budget AC-225 sets), the terminal
links' gate (terminal links; AC-226), and the Markdown preview's spans' gate (the Markdown preview).

usage:
  warm_graph_budget.py lsp REPO PYTHON       the rows through `tessr system lsp`, started in REPO with PYTHON and REPO/src
  warm_graph_budget.py key REPO              the key alone, in this process: run with PYTHONPATH=REPO/src, from a tree
                                             holding the warm graph (`Service._warm_key`)
  warm_graph_budget.py terminal REPO PYTHON  AC-226's rows through `tessr system lsp`: `tessr/terminalLinks` on a terminal
                                             line holding 0, 1 and 5 addresses, sent one at a time; a hover at the
                                             citation of docs/acceptance-criteria.md alone; the same hover during a
                                             sweep (below); and, reported, not gated, the sweep with no
                                             `$/cancelRequest`, a line of 2 000 UTF-16 code units holding 40
                                             distinct addresses, and the 1-address line written with a hover
                                             before it, in one write, timed to its own answer: what a terminal
                                             line waits while the editor lane is busy
  warm_graph_budget.py preview REPO PYTHON   AC-230's rows through `tessr system lsp` (`preview`), on each of the
                                             `DOCUMENTS`: gated on docs/acceptance-criteria.md, a hover written behind
                                             a waiting `tessr/previewSpans` and beside a running one; reported, the
                                             hover alone, the tokens then the spans of a version already answered,
                                             a 1-address terminal line alone and behind waiting spans, and the first
                                             spans after an open and after an edit, and the first semantic
                                             tokens after an edit
  warm_graph_budget.py check REPO            the diagnostics' check after an edit, in this process: run with
                                             PYTHONPATH=REPO/src; per document of `DOCUMENTS`, on one engine,
                                             `Service.check` as `tessr system lsp` asks it (`--tree worktree --changed`,
                                             UTF-16 ranges) with that document as the one buffer, each run's buffer
                                             the disk's text plus a trailing line no earlier run wrote; and, per row,
                                             the git processes a timed run spawns (median) and the objects the
                                             repository's store and the system temporary directory gained
  warm_graph_budget.py shown REPO            the reads of shown text one classification makes, in this process: run
                                             with PYTHONPATH=REPO/src; per document of `DOCUMENTS`, on a fresh
                                             engine, the `Tree.shown` calls (all, distinct files, of the document
                                             itself, the document open as the one buffer) and the reads from the
                                             disk those calls make (`Path.read_bytes`: all, distinct files) of its
                                             first `/v1/citations`, of a second one, of the spans, and of a
                                             `/v1/locate` at its citation, all on one warm graph; and the SHA-256 of
                                             the tokens' answer and of the spans' answer, to compare two trees

Each document's position is its first Address citation that opens in the tree measured, read at run time from that
tree's semantic tokens (the first token with no modifier: no declaration, no retired entry, no refusal) and from the
document's bytes (the token starts a prefix, a hyphen and a number: a declared name, also a token, starts none), and
printed with the tree before its rows; a document holding none, or a tree holding no such file, stops the instrument
before any row is timed, naming the document and the tree.

REPO is a throwaway copy of the repository at the coordinate measured (`cp -a`, then one `git status` so that the
index's stat data is current, then the source clone's engine files removed), clean. Each row waits until the 1-minute
load average is below 2, and refuses to run when it is not within 15 minutes; it then sends 2 requests it discards
and 24 it times, one at a time, from the request's write to the response's read. One line per row: median,
nearest-rank 95th percentile, minimum and maximum in ms, and the load average at the row's start.

A sweep is the `SWEEP_ROWS` rows `git log --oneline -40 HEAD` prints, each a `tessr/terminalLinks` with REPO's URI as
`cwd`, each row after the first preceded by the previous row's `$/cancelRequest`, as VS Code sends them, and the hover
placed after row `HOVER_AFTER`: all in one write, the hover timed from that write to its answer's read, every answer
of a sweep read before the next sweep is written. Each sweep row is followed by the line of its last terminal answer,
timed from the same write, and by its answers counted by kind over the timed sweeps (links, RequestCancelled,
ServerCancelled); a sweep that answers any request other than by those, or the hover other than by a card, stops the
instrument."""
import json
import math
import os
import queue
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

DISCARD, TIMED = 2, 24
LOAD_BOUND, LOAD_WAIT_SECONDS = 2.0, 900
# The documents measured, each at its first Address citation that opens in the tree measured (`first_address`): the
# criteria, the largest file of Tessera's repository, and the User guide's first chapter, a small one.
DOCUMENTS = ("docs/acceptance-criteria.md", "docs/user-guide/001-start-here.md")
HOVERED = "docs/acceptance-criteria.md"
# The start of a citation's token: a registry prefix, a hyphen, a number.
TOKEN = re.compile(r"[A-Z][A-Z0-9]*-[1-9]")
# Terminal lines and the number of links each must answer in this repository: the instrument stops on another count.
LINES = {
    0: "nothing added to commit but untracked files present (use \"git add\" to track); 3 files changed, 89 insertions",
    1: "1a2b3c4 The warm graph: hover, definition, references, completion and tokens reuse one graph (AC-225)",
    5: "ADR-3 decides it: UG-5.1 says where it answers, AC-222 and AC-225 prove it, RUL-132 brings the terminal",
}
SWEEP_ROWS, HOVER_AFTER = 40, 20
# The pause between a `tessr/previewSpans` written alone and the hover written after it, so that it runs beside them.
BESIDE_SECONDS = 0.001
REQUEST_CANCELLED, SERVER_CANCELLED = -32800, -32802
# The long line: 40 distinct addresses, each of which opens in this repository, padded to 2 000 UTF-16 code units.
LONG_ADDRESSES, LONG_UNITS = [f"AC-{number}" for number in range(1, 41)], 2000


def calm() -> float:
    """The 1-minute load average once it is below the bound; the instrument stops when it is not within the wait."""
    waited = 0
    while os.getloadavg()[0] >= LOAD_BOUND:
        if waited >= LOAD_WAIT_SECONDS:
            raise SystemExit(f"the 1-minute load average stayed at or above {LOAD_BOUND} for {waited} s: no row ran")
        time.sleep(5)
        waited += 5
    return os.getloadavg()[0]


def measured_tree(repo: Path) -> str:
    """The tree measured, as the instrument names it: REPO, its HEAD commit, and whether its working tree differs."""
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True,
                          text=True).stdout.strip()
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], check=True, capture_output=True,
                            text=True).stdout
    return f"{repo} at {head}" + (", its working tree differing from it" if status else ", clean")


def document_text(repo: Path, path: str) -> str:
    """`path`'s text in the tree measured. The instrument stops, naming the document and the tree, when the tree holds
    no such file: each document of `DOCUMENTS` is a file of Tessera's own repository, so on another tree the instrument
    names what it needs rather than failing on a read."""
    full = repo / path
    if not full.is_file():
        raise SystemExit(f"{path} is no file of the tree measured, {measured_tree(repo)}: no row of it is timed")
    return full.read_text("utf-8")


def addressed(text: str, line: int, character: int) -> bool:
    """Whether `text` starts an Address's token (`TOKEN`: a prefix, a hyphen, a number) at the zero-based `line` and
    UTF-16 `character`: a declared name, whose token the LSP door also marks, starts none."""
    lines = text.split("\n")
    rest = lines[line].encode("utf-16-le")[2 * character:].decode("utf-16-le") if line < len(lines) else ""
    return TOKEN.match(rest) is not None


def first_address(data: list[int], text: str) -> tuple[int, int] | None:
    """The zero-based line and UTF-16 character of the first Address citation of `text` that opens, read from its
    semantic tokens `data`: the first token with no modifier (no declaration, no retired entry, no refusal) whose
    bytes in `text` start an Address (`addressed`); None when the document holds none. A declared name is cited by a
    token too, so the first token alone is not the rule: the first Address is, whatever names a document gains."""
    line = start = 0
    for index in range(0, len(data), 5):
        delta_line, delta_start, _, _, modifiers = data[index:index + 5]
        line += delta_line
        start = delta_start if delta_line else start + delta_start
        if modifiers == 0 and addressed(text, line, start):
            return line, start
    return None


def cited_at(repo: Path, path: str, found: tuple[int, int] | None) -> tuple[int, int]:
    """`found`, the position of `path`'s first Address citation that opens (`first_address`), printed with the tree
    measured. The instrument stops, naming the document and the tree, when the document holds none."""
    tree = measured_tree(repo)
    if found is None:
        raise SystemExit(f"{path} holds no Address citation that opens in the tree measured, {tree}: no row of it is "
                         "timed")
    print(f"{path}: timed at its first Address citation that opens, zero-based line {found[0]}, character {found[1]} "
          f"(UTF-16), in {tree}", flush=True)
    return found


def report(name: str, path: str, times: list[float], load: float) -> None:
    ordered = sorted(times)
    p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
    print(f"{name:38s} {path:28s} n={len(times)} median {statistics.median(times):6.1f} ms  p95 {p95:6.1f} ms  "
          f"min {ordered[0]:6.1f}  max {ordered[-1]:6.1f}  load1 at start {load:.2f}", flush=True)


def row(name: str, path: str, sample: Callable[[int], float]) -> float:
    load = calm()
    report(name, path, [sample(index) for index in range(DISCARD + TIMED)][DISCARD:], load)
    return load


class Session:
    """`tessr system lsp` started in `repo` with `python` and `repo/src`, initialized with `repo` as its one folder; every
    message it writes is read by a thread and stamped with the time it was read."""

    def __init__(self, repo: Path, python: str):
        self.repo = repo
        env = {**os.environ, "PYTHONPATH": str(repo / "src")}
        self.proc = subprocess.Popen([python, "-m", "tessr", "system", "lsp"], cwd=repo, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, env=env)
        self.inbox: queue.Queue = queue.Queue()
        self.next_id = 0
        threading.Thread(target=self._reader, daemon=True).start()
        self.roundtrip("initialize", {"workspaceFolders": [{"uri": repo.as_uri(), "name": "w"}], "capabilities": {}})
        self.send({"method": "initialized", "params": {}})

    def _reader(self) -> None:
        while True:
            length = None
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    return
                if line in (b"\r\n", b"\n"):
                    break
                name, _, value = line.decode().partition(":")
                if name.lower() == "content-length":
                    length = int(value)
            body = self.proc.stdout.read(length)
            self.inbox.put((time.perf_counter(), json.loads(body)))

    @staticmethod
    def framed(message: dict) -> bytes:
        data = json.dumps({"jsonrpc": "2.0", **message}).encode()
        return b"Content-Length: %d\r\n\r\n" % len(data) + data

    def write(self, data: bytes) -> None:
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, message: dict) -> None:
        self.write(self.framed(message))

    def ident(self) -> int:
        self.next_id += 1
        return self.next_id

    def request(self, method: str, params: dict) -> int:
        ident = self.ident()
        self.send({"id": ident, "method": method, "params": params})
        return ident

    def responses(self, idents: set[int]) -> dict[int, tuple[float, dict]]:
        """Each of `idents`' response and the time it was read; a second response to one stops the instrument."""
        out: dict[int, tuple[float, dict]] = {}
        while len(out) < len(idents):
            at, message = self.inbox.get()
            ident = message.get("id")
            if ident in idents:
                if ident in out:
                    raise SystemExit(f"request {ident} answered twice: {out[ident][1]} then {message}")
                out[ident] = (at, message)
        return out

    def answer(self, ident: int, method: str) -> tuple[float, dict]:
        """The time a request's response was read, and its result; a response without one stops the instrument."""
        at, message = self.responses({ident})[ident]
        if "error" in message or message.get("result") is None:
            raise SystemExit(f"{method} answered no result: {message}")
        return at, message["result"]

    def roundtrip(self, method: str, params: dict) -> float:
        start = time.perf_counter()
        at, _ = self.answer(self.request(method, params), method)
        return (at - start) * 1000

    def drain(self, seconds: float) -> None:
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            try:
                self.inbox.get(timeout=0.05)
            except queue.Empty:
                pass

    def uri(self, path: str) -> str:
        return (self.repo / path).as_uri()

    def citation(self, path: str, data: list[int] | None = None) -> tuple[int, int]:
        """The position of the first citation of `path`, open, that opens in the tree measured (`cited_at`), read from
        its semantic tokens: `data` when they were asked already, else asked now."""
        if data is None:
            _, answered = self.answer(self.request("textDocument/semanticTokens/full",
                                                   {"textDocument": {"uri": self.uri(path)}}), "tokens")
            data = answered["data"]
        return cited_at(self.repo, path, first_address(data, document_text(self.repo, path)))

    def open(self, path: str, text: str) -> None:
        self.send({"method": "textDocument/didOpen", "params": {"textDocument": {
            "uri": self.uri(path), "languageId": "markdown", "version": 1, "text": text}}})

    def close(self) -> None:
        self.send({"id": 999999, "method": "shutdown", "params": None})
        self.send({"method": "exit"})
        self.proc.wait(timeout=30)


def through_lsp(repo: Path, python: str) -> None:
    session = Session(repo, python)
    for path in DOCUMENTS:
        text = document_text(repo, path)
        session.open(path, text)
        line, character = session.citation(path)
        at = {"textDocument": {"uri": session.uri(path)}, "position": {"line": line, "character": character}}
        session.roundtrip("textDocument/definition", at)
        session.drain(3.0)
        row("definition", path, lambda _: session.roundtrip("textDocument/definition", at))
        row("hover", path, lambda _: session.roundtrip("textDocument/hover", at))
        tokens = {"textDocument": {"uri": session.uri(path)}}
        row("semantic tokens", path, lambda _: session.roundtrip("textDocument/semanticTokens/full", tokens))
        version = [1]

        def edited(index: int) -> float:
            session.drain(2.5)
            version[0] += 1
            session.send({"method": "textDocument/didChange", "params": {
                "textDocument": {"uri": session.uri(path), "version": version[0]},
                "contentChanges": [{"text": text + "\nAn edit.\n" + "\n" * (index % 2)}]}})
            return session.roundtrip("textDocument/definition", at)

        row("edit then definition", path, edited)
        version[0] += 1
        session.send({"method": "textDocument/didChange", "params": {
            "textDocument": {"uri": session.uri(path), "version": version[0]}, "contentChanges": [{"text": text}]}})
        session.drain(2.5)
        session.send({"method": "textDocument/didClose", "params": {"textDocument": {"uri": session.uri(path)}}})
        session.drain(1.0)
    session.close()


def long_line() -> str:
    """`LONG_ADDRESSES`, comma-separated, padded with prose to exactly `LONG_UNITS` UTF-16 code units."""
    text = "Cited: " + ", ".join(LONG_ADDRESSES) + "."
    while len(text) < LONG_UNITS:
        text += " and so on"
    text = text[:LONG_UNITS]
    if len(text.encode("utf-16-le")) // 2 != LONG_UNITS:
        raise SystemExit(f"the long line holds {len(text.encode('utf-16-le')) // 2} code units, not {LONG_UNITS}")
    return text


def kind(message: dict) -> str:
    """A terminal answer's kind; any other answer stops the instrument."""
    if "result" in message and isinstance((message["result"] or {}).get("links"), list):
        return "links"
    code = (message.get("error") or {}).get("code")
    if code == REQUEST_CANCELLED:
        return "RequestCancelled"
    if code == SERVER_CANCELLED:
        return "ServerCancelled"
    raise SystemExit(f"a terminal request answered neither links nor a cancellation: {message}")


def terminal(repo: Path, python: str) -> None:
    """AC-226's rows, `HOVERED` open and equal to the disk: the terminal lines alone, the hover alone, the hover during
    a sweep with VS Code's cancellations, then, reported, the sweep without them and the long line."""
    session = Session(repo, python)
    session.open(HOVERED, document_text(repo, HOVERED))
    line, character = session.citation(HOVERED)
    hover = {"textDocument": {"uri": session.uri(HOVERED)}, "position": {"line": line, "character": character}}
    session.roundtrip("textDocument/hover", hover)
    session.drain(3.0)
    cwd = repo.as_uri()
    lines = {**LINES, len(LONG_ADDRESSES): long_line()}
    for count, text in lines.items():
        _, answered = session.answer(session.request("tessr/terminalLinks", {"text": text, "cwd": cwd}), "links")
        if len(answered["links"]) != count:
            raise SystemExit(f"the line meant to hold {count} links answered {len(answered['links'])}: {answered}")
    for count, text in LINES.items():
        row(f"terminal {count} links", HOVERED,
            lambda _: session.roundtrip("tessr/terminalLinks", {"text": text, "cwd": cwd}))
    sweep = subprocess.run(["git", "log", "--oneline", f"-{SWEEP_ROWS}", "HEAD"], cwd=repo, check=True,
                           capture_output=True, text=True).stdout.splitlines()
    if len(sweep) != SWEEP_ROWS:
        raise SystemExit(f"git log printed {len(sweep)} rows, not {SWEEP_ROWS}")
    row("hover alone", HOVERED, lambda _: session.roundtrip("textDocument/hover", hover))
    for cancelled in (True, False):
        lasts: list[float] = []
        kinds: dict[str, int] = {"links": 0, "RequestCancelled": 0, "ServerCancelled": 0}

        def during_sweep(index: int) -> float:
            session.drain(0.5)
            data, rows, hovered, previous = b"", [], session.ident(), None
            for number, text in enumerate(sweep, start=1):
                if cancelled and previous is not None:
                    data += session.framed({"method": "$/cancelRequest", "params": {"id": previous}})
                previous = session.ident()
                rows.append(previous)
                data += session.framed({"id": previous, "method": "tessr/terminalLinks",
                                        "params": {"text": text, "cwd": cwd}})
                if number == HOVER_AFTER:
                    data += session.framed({"id": hovered, "method": "textDocument/hover", "params": hover})
            start = time.perf_counter()
            session.write(data)
            answers = session.responses({hovered, *rows})
            at, message = answers[hovered]
            if message.get("result") is None:
                raise SystemExit(f"the hover during a sweep answered no card: {message}")
            if index >= DISCARD:
                lasts.append((max(answers[each][0] for each in rows) - start) * 1000)
                for each in rows:
                    kinds[kind(answers[each][1])] += 1
            return (at - start) * 1000

        name = "hover mid-sweep" if cancelled else "hover mid-sweep, no cancel"
        load = row(name, HOVERED, during_sweep)
        report("  last terminal answer", HOVERED, lasts, load)
        print(f"  answers by kind over {TIMED} sweeps of {SWEEP_ROWS} rows: "
              + ", ".join(f"{each} {count}" for each, count in kinds.items()), flush=True)
    long_text = lines[len(LONG_ADDRESSES)]
    row(f"terminal {len(LONG_ADDRESSES)} links, {LONG_UNITS} units", HOVERED,
        lambda _: session.roundtrip("tessr/terminalLinks", {"text": long_text, "cwd": cwd}))

    def behind_hover(_: int) -> float:
        hovered, linked = session.ident(), session.ident()
        start = time.perf_counter()
        session.write(session.framed({"id": hovered, "method": "textDocument/hover", "params": hover})
                      + session.framed({"id": linked, "method": "tessr/terminalLinks",
                                        "params": {"text": LINES[1], "cwd": cwd}}))
        answers = session.responses({hovered, linked})
        if kind(answers[linked][1]) != "links" or answers[hovered][1].get("result") is None:
            raise SystemExit(f"a hover and a terminal line written together answered {answers}")
        return (answers[linked][0] - start) * 1000

    row("terminal 1 links behind a hover", HOVERED, behind_hover)
    session.close()


def preview(repo: Path, python: str) -> None:
    """AC-230's rows (ADR-25.2.3), per document of `DOCUMENTS`, open and equal to the disk, its
    semantic tokens answered for the version it holds before each row. Gated on `HOVERED` (marked `gated`): the hover
    at its citation written in one write behind a `tessr/previewSpans` of the document (spans waiting), and written
    `BESIDE_SECONDS` after a `tessr/previewSpans` written alone (spans running), each timed from the hover's write to
    its answer's read. Reported: the hover alone; the semantic tokens on a version already answered, then the spans of
    that version, each sent once the previous answer is read and each timed; the 1-address terminal line alone, and
    written in one write behind a `tessr/previewSpans`, timed to the line's answer; the first spans after the document
    is opened, the slot holding the other document's graph; the first spans after an edit; the first semantic tokens
    after an edit. Each pair's answers are
    read before the next pair is written. A spans answer that is no result, answers another version than the
    buffer's, or holds another number of ranges than the tokens, stops the instrument, as does any other answer that
    is no result."""
    session = Session(repo, python)
    cwd = repo.as_uri()
    terminal_line = {"text": LINES[1], "cwd": cwd}
    for path in DOCUMENTS:
        other = next(each for each in DOCUMENTS if each != path)
        text = document_text(repo, path)
        document = {"textDocument": {"uri": session.uri(path)}}
        gated = " gated" if path == HOVERED else ""
        version = [1]
        session.open(path, text)
        data = session.answer(session.request("textDocument/semanticTokens/full", document), "tokens")[1]["data"]
        tokens = len(data)
        line, character = session.citation(path, data)
        hover = {**document, "position": {"line": line, "character": character}}

        def spanned(message: dict) -> None:
            if "error" in message or message.get("result") is None:
                raise SystemExit(f"{path}: tessr/previewSpans answered no result: {message}")
            answered = message["result"]
            if answered["version"] != version[0]:
                raise SystemExit(f"{path}: the spans answered version {answered['version']}, the buffer's is "
                                 f"{version[0]}")
            if len(answered["ranges"]) * 5 != tokens:
                raise SystemExit(f"{path}: {len(answered['ranges'])} spans for {tokens // 5} tokens")

        def spans() -> float:
            ident, start = session.ident(), time.perf_counter()
            session.send({"id": ident, "method": "tessr/previewSpans", "params": document})
            at, message = session.responses({ident})[ident]
            spanned(message)
            return (at - start) * 1000

        def answered_tokens() -> float:
            return session.roundtrip("textDocument/semanticTokens/full", document)

        spans()
        session.drain(3.0)

        def measured(name: str, sample: Callable[[int], float]) -> float:
            answered_tokens()
            return row(name, path, sample)

        measured("hover alone", lambda _: session.roundtrip("textDocument/hover", hover))

        def behind_spans(method: str, params: dict, pause: float | None) -> Callable[[int], float]:
            """The request written behind a `tessr/previewSpans`: in the same write (`pause` None), or in its own write
            `pause` seconds after it; timed from its own write to its answer's read."""
            def sample(_: int) -> float:
                spanned_id, asked = session.ident(), session.ident()
                spans_frame = session.framed({"id": spanned_id, "method": "tessr/previewSpans", "params": document})
                asked_frame = session.framed({"id": asked, "method": method, "params": params})
                if pause is None:
                    start = time.perf_counter()
                    session.write(spans_frame + asked_frame)
                else:
                    session.write(spans_frame)
                    time.sleep(pause)
                    start = time.perf_counter()
                    session.write(asked_frame)
                answers = session.responses({spanned_id, asked})
                spanned(answers[spanned_id][1])
                if "error" in answers[asked][1] or answers[asked][1].get("result") is None:
                    raise SystemExit(f"{method} written behind spans answered {answers[asked][1]}")
                return (answers[asked][0] - start) * 1000
            return sample

        measured("hover behind waiting spans" + gated, behind_spans("textDocument/hover", hover, None))
        measured("hover beside running spans" + gated, behind_spans("textDocument/hover", hover, BESIDE_SECONDS))
        lasts: list[float] = []

        def after_tokens(_: int) -> float:
            lasts.append(answered_tokens())
            return spans()

        load = measured("spans after tokens", after_tokens)
        report("  the tokens before", path, lasts[DISCARD:], load)
        measured("terminal 1 alone", lambda _: session.roundtrip("tessr/terminalLinks", terminal_line))
        measured("terminal 1 behind waiting spans", behind_spans("tessr/terminalLinks", terminal_line, None))

        def opened(_: int) -> float:
            session.send({"method": "textDocument/didClose", "params": document})
            session.roundtrip("textDocument/semanticTokens/full", {"textDocument": {"uri": session.uri(other)}})
            session.drain(1.0)
            version[0] += 1
            session.send({"method": "textDocument/didOpen", "params": {"textDocument": {
                "uri": session.uri(path), "languageId": "markdown", "version": version[0], "text": text}}})
            return spans()

        session.open(other, document_text(repo, other))
        measured("first spans after open", opened)
        session.send({"method": "textDocument/didClose", "params": {"textDocument": {"uri": session.uri(other)}}})

        def edited(index: int) -> float:
            session.drain(2.5)
            version[0] += 1
            session.send({"method": "textDocument/didChange", "params": {
                "textDocument": {"uri": session.uri(path), "version": version[0]},
                "contentChanges": [{"text": text + "\nAn edit.\n" + "\n" * (index % 2)}]}})
            return spans()

        measured("first spans after edit", edited)

        def edited_tokens(index: int) -> float:
            session.drain(2.5)
            version[0] += 1
            session.send({"method": "textDocument/didChange", "params": {
                "textDocument": {"uri": session.uri(path), "version": version[0]},
                "contentChanges": [{"text": text + "\nAn edit.\n" + "\n" * (index % 2)}]}})
            return answered_tokens()

        measured("first tokens after edit", edited_tokens)
        session.send({"method": "textDocument/didClose", "params": document})
        session.drain(1.0)
    session.close()


def key_alone(repo: Path) -> None:
    from tessr.engine.service import Service

    service = Service(repo)
    load = calm()
    for path in DOCUMENTS:
        buffers = {path: document_text(repo, path).encode("utf-8")}
        times = []
        for _ in range(DISCARD + TIMED):
            start = time.perf_counter()
            service._warm_key(buffers)
            times.append((time.perf_counter() - start) * 1000)
        report("key alone", path, times[DISCARD:], load)


def checked(repo: Path) -> None:
    import tempfile
    from tessr.engine.service import Service

    def stored() -> int:
        found = subprocess.run(["git", "-C", str(repo), "count-objects", "-v"], capture_output=True, text=True,
                               check=True).stdout
        fields = dict(line.split(": ", 1) for line in found.splitlines())
        return int(fields["count"]) + int(fields["in-pack"])

    def scratch() -> int:
        return sum(1 for item in Path(tempfile.gettempdir()).iterdir() if item.name.startswith("tessr-objects-"))

    spawned = []
    original = subprocess.Popen.__init__

    def counted(self, args, *rest, **options):
        spawned.append(args)
        original(self, args, *rest, **options)

    service = Service(repo)
    edits = iter(range(1, 1_000_000))
    subprocess.Popen.__init__ = counted
    try:
        for path in DOCUMENTS:
            text = document_text(repo, path)
            load = calm()
            before = (stored(), scratch())
            times, processes = [], []
            for _ in range(DISCARD + TIMED):
                overlay = {path: f"{text}\nMeasurement edit {next(edits)}.\n"}
                spawned.clear()
                start = time.perf_counter()
                outcome = service.check("worktree", True, None, overlay, "utf-16")
                times.append((time.perf_counter() - start) * 1000)
                processes.append(sum(1 for args in spawned if Path(str(args[0])).name == "git"))
                if not isinstance(outcome.get("errors"), list):
                    raise SystemExit(f"the check of {path} answered without errors: {sorted(outcome)}")
            report("check after an edit", path, times[DISCARD:], load)
            gained = (stored() - before[0], scratch() - before[1])
            print(f"{'':38s} {path:28s} git processes per run (median) {statistics.median(processes[DISCARD:]):.0f}  "
                  f"objects gained by the store {gained[0]}  scratch directories left {gained[1]}", flush=True)
    finally:
        subprocess.Popen.__init__ = original


def shown_reads(repo: Path) -> None:
    """The `shown` mode: each `Tree.shown` call counted by path, whichever tree class answers it, and each read of a
    file under `repo` by `Path.read_bytes` that a `Tree.shown` call makes."""
    import hashlib
    from collections import Counter

    from tessr.engine.service import Service
    from tessr.registries import trees

    calls: Counter[str] = Counter()
    disk: Counter[str] = Counter()
    originals = {cls: cls.__dict__["shown"] for cls in (trees.Tree, trees.WorktreeTree)}
    read_bytes = Path.read_bytes
    root = str(repo) + os.sep
    inside = [0]

    def counted_read(self: Path) -> bytes:
        if inside[0] and str(self).startswith(root):
            disk[str(self)[len(root):]] += 1
        return read_bytes(self)

    def counted(original: Callable) -> Callable:
        def shown(self, path: str) -> bytes | None:
            calls[path] += 1
            inside[0] += 1
            try:
                return original(self, path)
            finally:
                inside[0] -= 1
        return shown

    for cls, original in originals.items():
        setattr(cls, "shown", counted(original))
    Path.read_bytes = counted_read

    def measured(name: str, path: str, ask: Callable[[], dict]) -> dict:
        calls.clear()
        disk.clear()
        answer = ask()
        print(f"{name:18s} {path:28s} shown calls {sum(calls.values()):4d}  files {len(calls):3d}  "
              f"of the document itself {calls[path]:4d}  disk reads {sum(disk.values()):4d}  files {len(disk):3d}",
              flush=True)
        return answer

    try:
        for path in DOCUMENTS:
            service = Service(repo)
            text = document_text(repo, path)
            body = {"path": path, "overlay": {path: text}}
            tokens = measured("first citations", path, lambda: service.citations(body))
            opening = next(((token["line"] - 1, token["start"]) for token in tokens["ranges"]
                            if not any(token.get(flag) for flag in ("declaration", "retired", "refused"))
                            and addressed(text, token["line"] - 1, token["start"])), None)
            line, character = cited_at(repo, path, opening)
            measured("second citations", path, lambda: service.citations(body))
            spans = measured("spans", path, lambda: service.citations({**body, "definitions": True}))
            measured("locate", path, lambda: service.locate({**body, "line": line + 1, "character": character}))
            for name, answer in (("tokens", tokens), ("spans", spans)):
                digest = hashlib.sha256(json.dumps(answer, sort_keys=True).encode("utf-8")).hexdigest()
                print(f"{name} answer {path:28s} ranges {len(answer['ranges']):5d}  sha256 {digest}", flush=True)
    finally:
        for cls, original in originals.items():
            setattr(cls, "shown", original)
        Path.read_bytes = read_bytes


def main(argv: list[str]) -> None:
    if len(argv) == 3 and argv[0] == "lsp":
        through_lsp(Path(argv[1]).resolve(), argv[2])
    elif len(argv) == 3 and argv[0] == "terminal":
        terminal(Path(argv[1]).resolve(), argv[2])
    elif len(argv) == 3 and argv[0] == "preview":
        preview(Path(argv[1]).resolve(), argv[2])
    elif len(argv) == 2 and argv[0] == "shown":
        shown_reads(Path(argv[1]).resolve())
    elif len(argv) == 2 and argv[0] == "check":
        checked(Path(argv[1]).resolve())
    elif len(argv) == 2 and argv[0] == "key":
        key_alone(Path(argv[1]).resolve())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
