"""`tessr system hint --hook claude-code [--session]`: the prompt hint's hook door (ADR-22, UG-6.3), a thin client like
`cli.py` (it imports only the client's modules).

It never blocks a prompt: it exits 0 in every case, writes nothing to standard error, and prints nothing on a
refusal, a failure, an engine that does not answer, a response read after `DEADLINE_SECONDS` counted from the
door's start, or a prompt that names nothing. It never waits for an engine: when none runs it requests a start and
prints nothing. `--session` (`SessionStart`) only requests that start. Otherwise it reads the hook's JSON on standard
input, sends its `prompt` to `POST /v1/hint` with `X-Tessera-Door: hint`, and prints one JSON object: the notice as
`systemMessage`, the note as `hookSpecificOutput.additionalContext` (`foundation.notes`). It never prints a
`decision`."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from ..foundation import notes
from ..foundation.wire import DOOR_HEADER, HINT_DOOR, canonical_json
from .client import Client, find_worktree

DEADLINE_SECONDS = 1.0
CLAUDE_CODE = "claude-code"
PATH = "/v1/hint"


def _client() -> Client:
    return Client(find_worktree(Path.cwd()), {DOOR_HEADER: HINT_DOOR})


def _answer(started: float, session: bool) -> bytes:
    """The bytes the hook prints: empty unless the engine answered within the deadline with at least one item."""
    client = _client()
    if session:
        client.request_start()
        return b""
    hook = json.loads(sys.stdin.buffer.read())
    prompt = hook.get("prompt") if isinstance(hook, dict) else None
    if not isinstance(prompt, str):
        return b""
    answer = client.glance("POST", PATH, {"text": prompt, "tree": "worktree"}, started + DEADLINE_SECONDS)
    if answer is None:
        return b""
    status, payload = answer
    items = payload.get("items") if status == 200 and "error" not in payload else None
    if not items:
        return b""
    return canonical_json(notes.hook_output(items, int(payload.get("not_shown", 0)))) + b"\n"


def note_text(payload: dict) -> str:
    """`tessr system hint <text>`'s output: the note, or nothing when the text names nothing."""
    items, not_shown = payload["items"], payload["not_shown"]
    return notes.note(items, not_shown) if items or not_shown else ""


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
