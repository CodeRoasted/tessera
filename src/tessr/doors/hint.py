"""`tessr system hint --hook claude-code [--session]`: the prompt hint's hook door (ADR-22, UG-6.3), a thin client like
`cli.py` (it imports only the client's modules).

It never blocks a prompt: it exits 0 in every case, writes nothing to standard error, and gives up at
`DEADLINE_SECONDS` counted from its start. When no engine runs it requests a start and waits for it within that
deadline (`Client.within`). `--session` (`SessionStart`) requests that start without waiting, and at a folder that is no
Tessera clone prints once what lies below it (ADR-37.2.5). Otherwise it reads the hook's JSON on standard input, sends
its `prompt` to `POST /v1/hint` with `X-Tessera-Door: hint`, and prints one JSON object: the notice as `systemMessage`,
the note as `hookSpecificOutput.additionalContext` (`foundation.notes`). A whole answer with no item prints nothing; a
partial one says so and why; at a Tessera clone, no answer by the deadline, an engine that cannot be reached, or a
refusal, prints one line saying why (`notes.absent_output`, ADR-22.2.4). It prints nothing for standard input that is not the hook's JSON, a prompt that is
not a string, and a folder that is no Tessera clone. It never prints a `decision`."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from ..foundation import notes
from ..foundation.wire import DOOR_HEADER, HINT_DOOR, canonical_json
from .client import LATE, STARTING, UNREACHABLE, Below, Client, Located, chosen, clone_header, survey

DEADLINE_SECONDS = 1.0
CLAUDE_CODE = "claude-code"
PATH = "/v1/hint"
ABSENT_CASES = {STARTING: notes.STARTING, LATE: notes.LATE, UNREACHABLE: notes.UNREACHABLE}
"""The absent answer's case (`notes.absent_output`) of each way `Client.within` gets no answer at a Tessera clone."""


def _answer(started: float, session: bool) -> bytes:
    """The bytes the hook prints: on a prompt, the engine's answer within the deadline, nothing for a whole answer with
    no item, and at a Tessera clone why no answer came (`_absent`); at the session's start, the note on what lies below
    a folder that is no Tessera clone (`_session`)."""
    if session:
        return _session(Path.cwd(), started)
    found = survey(Path.cwd())
    located = chosen(found, Path.cwd())
    client = Client(located.worktree, {DOOR_HEADER: HINT_DOOR, **clone_header(located.clone)})
    hook = json.loads(sys.stdin.buffer.read())
    prompt = hook.get("prompt") if isinstance(hook, dict) else None
    if not isinstance(prompt, str):
        return b""
    answer = client.within("POST", PATH, {"text": prompt, "tree": "worktree"}, started + DEADLINE_SECONDS)
    if isinstance(answer, str):
        return _absent(isinstance(found, Located), ABSENT_CASES[answer])
    status, payload = answer
    error = payload.get("error")
    if status != 200 or error is not None:
        first = error[0] if isinstance(error, list) and error else error
        code = first.get("code") if isinstance(first, dict) else None
        return _absent(isinstance(found, Located) and isinstance(code, str), notes.REFUSED, code)
    items = payload.get("items") or []
    partial = payload.get("partial_reason")
    if not items and partial is None:
        return b""
    return canonical_json(notes.hook_output(items, int(payload.get("not_shown", 0)), payload.get("clone"),
                                            partial)) + b"\n"


def _absent(clone: bool, case: str, code: str | None = None) -> bytes:
    """At a Tessera clone (`clone`), the line saying why no answer came (`notes.absent_output`, ADR-22.2.4); elsewhere
    nothing."""
    if not clone:
        return b""
    return canonical_json(notes.absent_output(case, round(DEADLINE_SECONDS * 1000), code)) + b"\n"


def _session(folder: Path, started: float) -> bytes:
    """`SessionStart` (ADR-22.2, ADR-37.2.5): the clone's engine start requested, never waited for; and at a folder
    that is no Tessera clone, what lies below it said once (`notes.session_output`): the one clone read, the several
    none is chosen among, or a folder too wide to search. Inside a clone, and where no clone lies here or below,
    nothing is printed, and nothing past `DEADLINE_SECONDS` counted from the door's start, the search included."""
    found = survey(folder)
    if isinstance(found, Below) and (found.clones is None or found.clones):
        return _in_time(notes.session_output(found.clones), started)
    located = found if isinstance(found, Located) else Located(found.top) if found.top is not None else None
    if located is None:
        return b""
    Client(located.worktree, {DOOR_HEADER: HINT_DOOR}).request_start()
    if located.clone is None:
        return b""
    return _in_time(notes.session_output([located.clone]), started)


def _in_time(output: dict, started: float) -> bytes:
    """`output`'s line, or nothing once `DEADLINE_SECONDS` have passed since the door's start."""
    return canonical_json(output) + b"\n" if time.monotonic() < started + DEADLINE_SECONDS else b""


def note_text(payload: dict) -> str:
    """`tessr system hint <text>`'s output: the note, or nothing when a whole answer names nothing (ADR-22.2.4)."""
    items, not_shown, partial = payload["items"], payload["not_shown"], payload.get("partial_reason")
    return notes.note(items, not_shown, payload.get("clone"), partial) if items or not_shown or partial else ""


def hook(argv: list[str], started: float) -> int:
    """The hook door: `argv` after `hint`, exactly `--hook claude-code` and optionally `--session`; any other is a
    silent exit 0, since a hook may never refuse."""
    try:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
        flags = list(argv)
        session = "--session" in flags
        if session:
            flags.remove("--session")
        if flags != ["--hook", CLAUDE_CODE]:
            return 0
        out = _answer(started, session)
        if out:
            sys.stdout.buffer.write(out)
            sys.stdout.buffer.flush()
    except BaseException:
        return 0
    return 0
