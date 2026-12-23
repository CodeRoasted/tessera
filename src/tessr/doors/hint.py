"""`tessr system hint --hook claude-code [--session]`: the prompt hint's hook door (ADR-22), a thin client like
`cli.py` (it imports only the client's modules).

It never blocks a prompt: it exits 0 in every case, writes nothing to standard error, and gives up at
`DEADLINE_SECONDS` counted from its process's creation as the system reports it (`created`), or from its first line
where the system reports none. A door that reaches its first line past that deadline requests an engine start, when
none runs, without waiting for it, and says so (`notes.SLOW`). When no engine runs it requests a start and waits for
it within the deadline (`Client.within`). `--session` (`SessionStart`) waits for it the same way to ask for the session's fetch of
a clone that never fetched its ledgers (`POST /v1/session`, ADR-22.2.5), the start it requests carrying that request,
so the engine queues the fetch once it serves whether or not the door still waits; it says so when one is queued, and at a folder
that is no Tessera clone prints once what lies below it (ADR-37.2.5). Otherwise it reads the hook's JSON on standard
input, sends its `prompt` to `POST /v1/hint` with `X-Tessera-Door: hint`, at a clone's working tree or, outside a
clone, at the one tree of the knowledge folder every command reads there (ADR-30.2.7), and prints one JSON object:
the notice as `systemMessage`, the note as `hookSpecificOutput.additionalContext` (`foundation.notes`). A whole answer
with no item prints nothing; a partial one says so and why; at a Tessera clone or a knowledge folder, no answer by
the deadline, an engine that cannot be reached, a refusal, or an event that ends late or never, prints one line saying
why, naming the folder's engine as the folder's (`notes.absent_output`, ADR-22.2.4, ADR-30.2.6). It prints nothing for standard input that is not
the hook's JSON, a prompt that is not a string, and a folder that is no Tessera clone and reads no knowledge folder.
It never prints a `decision`."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from ..foundation import notes
from ..foundation.created import created
from ..foundation.wire import DOOR_HEADER, HANDED_OVER, HINT_DOOR, HOOK_SECONDS, LATE_EVENT_SECONDS, canonical_json
from .client import LATE, STARTING, UNREACHABLE, Below, Client, Located, chosen, clone_header, survey

DEADLINE_SECONDS = HOOK_SECONDS
READING_SECONDS = 0.05
"""How long an event that is whole on standard input may take to be read, on a loaded machine, before the door says that
it waits for its end."""
CLAUDE_CODE = "claude-code"
PATH = "/v1/hint"
WORKTREE, DEFAULT = "worktree", "default"
"""The tree a prompt is read at: a clone's working tree, and an imported knowledge base's one tree (ADR-30.2.6)."""
SESSION_PATH = "/v1/session"
ABSENT_CASES = {STARTING: notes.STARTING, LATE: notes.LATE, UNREACHABLE: notes.UNREACHABLE}
"""The absent answer's case (`notes.absent_output`) of each way `Client.within` gets no answer at a Tessera clone."""


class _Event:
    """The hook's event, read from standard input on a thread of its own, since no system lets a read of every kind of
    input end at an instant: the door then ends while the read still waits."""

    def __init__(self) -> None:
        self._descriptor = sys.stdin.fileno()
        self._parts: list[bytes] = []
        self._refused: OSError | None = None
        self._reading = threading.Thread(target=self._read, daemon=True)
        self._reading.start()

    def _read(self) -> None:
        try:
            while part := os.read(self._descriptor, 1 << 20):
                self._parts.append(part)
        except OSError as refused:
            self._refused = refused

    def ended_by(self, instant: float) -> bool:
        """Whether the event ended by `instant`; one that was whole before the door read it always did."""
        self._reading.join(max(instant - time.monotonic(), READING_SECONDS))
        return not self._reading.is_alive()

    def prompt(self) -> str | None:
        if self._refused is not None:
            raise self._refused
        return prompt_of(b"".join(self._parts))


def prompt_of(event: bytes) -> str | None:
    """The prompt of the hook's JSON `event`; None when it names none that is a string."""
    hook = json.loads(event)
    prompt = hook.get("prompt") if isinstance(hook, dict) else None
    return prompt if isinstance(prompt, str) else None


def _answer(started: float, slow: bool) -> bytes:
    """The bytes the hook prints for a prompt: the engine's answer within the deadline, nothing for a whole answer with
    no item, and at a Tessera clone why no answer came (`_absent`). An event that never ends and a
    door whose first line came past its deadline (`slow`) ask nothing: the engine's start is requested and not waited
    for. An engine that the native command already waited for is late, never starting."""
    found = survey(Path.cwd())
    located = chosen(found, Path.cwd())
    client = Client(located.worktree, {DOOR_HEADER: HINT_DOOR, **clone_header(located.clone)}, located.kb,
                    git_dir=located.git_dir)
    read = isinstance(found, Located)
    engine = notes.CLONE_ENGINE if located.kb is None else notes.FOLDER_ENGINE
    deadline = started + DEADLINE_SECONDS
    event = _Event()
    late = not event.ended_by(started + LATE_EVENT_SECONDS)

    def absent(case: str, code: str | None = None) -> bytes:
        return _absent(read, notes.EVENT_LATE if late else case, engine, code)

    if not event.ended_by(deadline):
        client.request_start()
        return absent(notes.EVENT_LATE)
    prompt = event.prompt()
    if prompt is None:
        return b""
    if slow:
        client.request_start()
        return absent(notes.LATE if HANDED_OVER.waited else notes.SLOW)
    answer = client.within("POST", PATH, {"text": prompt, "tree": WORKTREE if located.kb is None else DEFAULT}, deadline)
    if isinstance(answer, str):
        return absent(notes.LATE if answer == STARTING and HANDED_OVER.waited else ABSENT_CASES[answer])
    status, payload = answer
    if status != 200 or payload.get("error") is not None:
        code = refusal_code(payload)
        return absent(notes.REFUSED, code) if code is not None or late else b""
    return hook_bytes(payload)


def refusal_code(payload: dict) -> str | None:
    """The code of the engine's refusal `payload`, the first of several; None when it names none."""
    error = payload.get("error")
    first = error[0] if isinstance(error, list) and error else error
    code = first.get("code") if isinstance(first, dict) else None
    return code if isinstance(code, str) else None


def hook_bytes(payload: dict) -> bytes:
    """What the hook prints for the engine's answer `payload` to `POST /v1/hint`, the JSON the MCP door's `hint` tool
    returns as it is: nothing for a whole answer with no item, else the notice and the note (`notes.hook_output`), a
    partial answer's ending with its reason (ADR-22.2.4)."""
    items = payload.get("items") or []
    partial = payload.get("partial_reason")
    if not items and partial is None:
        return b""
    return canonical_json(notes.hook_output(items, int(payload.get("not_shown", 0)), payload.get("clone"),
                                            partial)) + b"\n"


def _absent(read: bool, case: str, engine: str, code: str | None = None) -> bytes:
    """At a Tessera clone or a knowledge folder the door reads (`read`), the line saying why no answer came, naming the
    engine as `engine` says (`notes.absent_output`, ADR-22.2.4, ADR-30.2.6); elsewhere nothing."""
    if not read:
        return b""
    return canonical_json(notes.absent_output(case, round(DEADLINE_SECONDS * 1000), code, engine)) + b"\n"


def _session(folder: Path, started: float) -> bytes:
    """`SessionStart` (ADR-22.2, ADR-37.2.5, ADR-22.2.5). At a Tessera clone, or the one clone below the folder, the
    clone's engine waited for within `DEADLINE_SECONDS` counted from the door's start, the search included, and asked
    for the session's fetch (`POST /v1/session`): when it answers that one is queued, the fetch's note and notice
    (`notes.fetching_output`), joined after the folder's own at a folder above the clone (`notes.session_output`). At a
    folder that is no Tessera clone, what lies below it said once: the one clone read, the several none is chosen
    among, or a folder too wide to search. The folder's note never waits on the engine: a search that ends past the
    deadline prints nothing, and an engine that has not answered by the deadline leaves the folder's note alone. At a
    working tree that is no Tessera clone, its engine's start requested, never waited for, and nothing printed. The
    start the session requests at a clone carries its request (`session`), so the engine queues the fetch once it
    serves, whether or not the door still waits; a door past its deadline requests it and prints nothing."""
    found = survey(folder)
    if isinstance(found, Below) and (found.clones is None or found.clones):
        return _in_time(notes.session_output(found.clones), started)
    if not isinstance(found, Located):
        if found.top is not None:
            Client(found.top, {DOOR_HEADER: HINT_DOOR}, git_dir=found.git_dir).request_start()
        return b""
    client = Client(found.worktree, {DOOR_HEADER: HINT_DOOR, **clone_header(found.clone)}, git_dir=found.git_dir)
    if time.monotonic() >= started + DEADLINE_SECONDS:
        client.request_start(session=True)
        return b""
    remote = _queued(client.within("POST", SESSION_PATH, {}, started + DEADLINE_SECONDS, session=True))
    if found.clone is not None:
        return canonical_json(notes.session_output([found.clone], remote)) + b"\n"
    return b"" if remote is None else canonical_json(notes.fetching_output(remote)) + b"\n"


def _queued(answer: tuple[int, dict] | str) -> str | None:
    """The remote of the session's fetch the engine answers queued (`{"fetch": "queued", "remote": <name>}`), else
    None: no answer by the deadline, `{"fetch": null}`, or a refusal, whose answer holds no `fetch`."""
    if isinstance(answer, str):
        return None
    remote = answer[1].get("remote")
    return remote if answer[1].get("fetch") == "queued" and isinstance(remote, str) else None


def _in_time(output: dict, started: float) -> bytes:
    """`output`'s line, or nothing once `DEADLINE_SECONDS` have passed since the door's start."""
    return canonical_json(output) + b"\n" if time.monotonic() < started + DEADLINE_SECONDS else b""


def note_text(payload: dict) -> str:
    """`tessr system hint <text>`'s output: the note, or nothing when a whole answer names nothing (ADR-22.2.4)."""
    items, not_shown, partial = payload["items"], payload["not_shown"], payload.get("partial_reason")
    return notes.note(items, not_shown, payload.get("clone"), partial) if items or not_shown or partial else ""


def hook(argv: list[str], first_line: float) -> int:
    """The hook door: `argv` after `hint`, exactly `--hook claude-code` and optionally `--session`; any other is a
    silent exit 0, since a hook may never refuse. Its deadline counts from its process's creation (`created`), or from
    `first_line`, the `time.monotonic()` instant of the door's first line, where the system reports none."""
    try:
        born = created()
        started = born if born is not None else first_line
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
        flags = list(argv)
        session = "--session" in flags
        if session:
            flags.remove("--session")
        if flags != ["--hook", CLAUDE_CODE]:
            return 0
        out = (_session(Path.cwd(), started) if session
               else _answer(started, first_line >= started + DEADLINE_SECONDS))
        if out:
            sys.stdout.buffer.write(out)
            sys.stdout.buffer.flush()
    except BaseException:
        return 0
    return 0
