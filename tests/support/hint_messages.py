"""What the tests of a Prompt hint told by its message share (ADR-22.2.6, ADR-22.2.7, ADR-22.2.8): a repository that
declares scopes and their fetched stores, the transcript Claude Code writes, and the hook run on a message.

**The rows.** The forms of a row were read from a transcript Claude Code 2.1.357 wrote on 2026-12-23 for one prompt with a
`UserPromptSubmit` hook, its model unreachable: a note is a row of type `attachment`, its `attachment` of type
`hook_additional_context`, its `content` a list of texts, `rendered` repeating them. The rows of a compaction, of a
rewind and of a subagent's start were not recorded there: they hold the fields ADR-22 names and no more is read of
them."""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from support.appending import APPEND
from support.hint import unhurried_hint
from support.view import ok
from support.world import SRC, World, index_root, local_repo_with, path_first, write_lf, write_sitecustomize
from tessr.config.config import SCHEMA_VERSION
from tessr.foundation import notes

NOTICE_TAG = "<task-notification>"
AGENT_TAG = '<agent-message from="helper">'
SESSION_TAG = '<cross-session-message from="x">'
REPORT = (f"{NOTICE_TAG}\n<task-id>a0b1c2d3e4f5a6b7c</task-id>\n<status>completed</status>\n"
          "<summary>Agent \"look\" completed</summary>\n<result>{text}</result>\n</task-notification>")
"""A notice that carries a subagent's report, on a line that begins with `<result>`."""


def registry(key: str, prefix: str, *lines: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{prefix}"\ncounter_start = 1\n'
            + "".join(f"{line}\n" for line in lines) +
            f'\n[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def configuration(name: str, *registries: tuple[str, ...]) -> str:
    """Each of `registries` a key, a prefix and the lines its table holds beside them."""
    return (f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "{name}"\n'
            + "".join(registry(*declared) for declared in registries))


LEXICON = """
[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
LEXICON_FILE = {"docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | A history. |\n"}


def entries(key: str, prefix: str, titles: dict[int, str]) -> dict[str, str]:
    return {f"docs/{key}/{prefix}-{number}.md": f"# {prefix}-{number} — {title}\n\nThe body.\n"
            for number, title in titles.items()}


def scope_store(world: World, name: str, held: dict[tuple[str, ...], dict[int, str]]) -> Path:
    """The bare remote of a scope `name`, whose Registries, each as `configuration` takes it, grant the numbers of
    `held`."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    world.git(seed, "remote", "add", "origin", str(remote))
    files = {path: text for (key, prefix, *_), titles in held.items() for path, text in entries(key, prefix, titles).items()}
    world.write_config(seed, configuration(name, *held))
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "decisions")
    world.git(seed, "push", "-q", "-u", "origin", "main")
    world.record_default(seed, remote)
    ok(world.tessr(seed, "setup", "converge"), f"converge {name}")
    for key, *_ in held:
        ok(world.tessr(seed, "adopt", f"docs/{key}"), f"adopt in {name}")
    world.git(seed, "push", "-q", "origin", "main")
    return remote


def declare_scope(world: World, repo: Path, name: str, remote: Path) -> None:
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + f'\n[scopes.{name}]\nurl = "{remote.as_posix()}"\n')
    world.commit_all(repo, f"declare the scope {name}")


def fetch_scopes(world: World, repo: Path) -> None:
    ok(world.tessr(repo, "system", "fetch"), "tessr system fetch")


# -- a transcript --------------------------------------------------------------------------------------------------

SESSION = "0f8a2c34-5b6d-4e7f-8a9b-0c1d2e3f4a5b"


class Transcript:
    """A session's transcript, written row by row as Claude Code writes it. A row of the conversation holds `uuid`,
    `parentUuid` and `cwd`, its parent the row before it unless one is given; `loose` writes a row that holds neither
    `uuid` nor `parentUuid`. Each method that writes a row of the conversation returns its `uuid`."""

    def __init__(self, path: Path, cwd: Path):
        self.path, self.cwd = path, cwd
        self.last: str | None = None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        self.loose("queue-operation", operation="enqueue", content="queued text")

    def _write(self, row: dict[str, Any]) -> None:
        with self.path.open("ab") as file:
            file.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n")

    def loose(self, kind: str, **fields: Any) -> None:
        self._write({"type": kind, **fields, "sessionId": SESSION})

    def row(self, kind: str, *, parent: str | None | type[Ellipsis] = ..., cwd: Path | None = None, **fields: Any) -> str:
        """A row of the conversation, its parent the last one written unless `parent` names another, or None."""
        made = str(uuid.uuid4())
        self._write({"parentUuid": self.last if parent is ... else parent, "isSidechain": False, "type": kind, **fields,
                     "uuid": made, "timestamp": "2026-12-23T14:26:28.151Z", "userType": "external",
                     "entrypoint": "cli", "cwd": str(cwd if cwd is not None else self.cwd), "sessionId": SESSION,
                     "version": "2.1.357", "gitBranch": "main"})
        self.last = made
        return made

    def said(self, text: str, **more: Any) -> str:
        """A message the session received, typed or not: the row holds it as the user's."""
        return self.row("user", message={"role": "user", "content": text}, **more)

    def answered(self, text: str) -> str:
        return self.row("assistant", message={"role": "assistant", "type": "message", "content": [
            {"type": "text", "text": text}]})

    def tool_result(self, text: str) -> str:
        return self.row("user", message={"role": "user", "content": [
            {"tool_use_id": "toolu_01", "type": "tool_result", "content": text}]}, toolUseResult={"stdout": text})

    def note(self, text: str, **more: Any) -> str:
        """A note a `UserPromptSubmit` hook added."""
        call = str(uuid.uuid4())
        return self.row("attachment", attachment={
            "type": "hook_additional_context", "content": [text], "hookName": "UserPromptSubmit",
            "toolUseID": f"hook-{call}", "hookEvent": "UserPromptSubmit"}, rendered=[{"content": (
                f"<system-reminder>\nUserPromptSubmit hook additional context: {text}\n</system-reminder>")}],
            renderedRole="system", **more)

    def launched(self, agent_id: str, brief: str) -> str:
        """The row a subagent's start in the background writes: its `toolUseResult` holds the id and the brief."""
        return self.row("user", message={"role": "user", "content": [
            {"tool_use_id": "toolu_02", "type": "tool_result", "content": [
                {"type": "text", "text": f"Async agent launched successfully.\nagentId: {agent_id}"}]}]},
            toolUseResult={"isAsync": True, "status": "async_launched", "agentId": agent_id, "description": "a task",
                           "prompt": brief})

    def ended(self) -> None:
        """The rows with no `uuid` that follow the last message."""
        self.loose("last-prompt", lastPrompt="the last prompt", leafUuid=self.last)
        self.loose("cost-state", totalCostUSD=0)
        self.loose("queue-operation", operation="dequeue")


# -- the hook ------------------------------------------------------------------------------------------------------

def hook_json(prompt: str, repo: Path, transcript: Path | None = None) -> bytes:
    """The JSON Claude Code gives the `UserPromptSubmit` hook."""
    return json.dumps({"session_id": SESSION, **({} if transcript is None else {"transcript_path": str(transcript)}),
                       "cwd": str(repo), "permission_mode": "default", "hook_event_name": "UserPromptSubmit",
                       "prompt": prompt}).encode("utf-8")


def printed(world: World, repo: Path, prompt: str, transcript: Path | None = None,
            env: dict[str, str] | None = None) -> str:
    """What the hook prints for `prompt`, its deadline lifted (`unhurried_hint`): it exits 0 and writes nothing to
    standard error."""
    result = world.tessr(repo, "system", "hint", "--hook", "claude-code", stdin=hook_json(prompt, repo, transcript),
                         env=env if env is not None else unhurried_hint(world))
    assert result.code == 0 and result.err == "", f"{prompt[:200]!r}: {result}"
    return result.out


def note_of(output: str) -> str:
    """The note of what the hook printed, `""` for no output."""
    return json.loads(output)["hookSpecificOutput"]["additionalContext"] if output else ""


def lines_of(output: str) -> list[str]:
    """The note's lines after its header; none for no output."""
    if not output:
        return []
    header, *lines = note_of(output).split("\n")
    assert header == notes.HEADER, output
    return lines


def given(world: World, repo: Path, prompt: str, transcript: Path | None = None) -> list[str]:
    """The lines of the note the hook prints for `prompt`, after its header."""
    return lines_of(printed(world, repo, prompt, transcript))


def agent(text: str) -> str:
    return f"{AGENT_TAG}\n{text}\n</agent-message>"


RECORDED = APPEND + """
import json as _json, sys as _sys
def _tessr_seen(event, args):
    if event in ("http.client.send", "socket.connect", "socket.getaddrinfo", "subprocess.Popen"):
        said = {{"argv": _sys.orig_argv, "event": event,
                 "args": [value.decode("utf-8", "replace") if isinstance(value, (bytes, bytearray)) else str(value)
                          for value in args[1:]] if event != "subprocess.Popen" else [str(args[0]), str(args[1])]}}
        if event == "socket.getaddrinfo":
            said["args"] = [str(value) for value in args]
        _append({path!r}, _json.dumps(said) + "\\n")
_sys.addaudithook(_tessr_seen)
import tessr.doors.hint
tessr.doors.hint.DEADLINE_SECONDS = 60.0
"""
"""A `sitecustomize` that writes to a file each request, connection, name lookup and process of a `tessr` process, the
engine it starts included, by CPython's own audit events, and lifts the hook's deadline."""


def recording(world: World, name: str) -> tuple[dict[str, str], Path]:
    """The environment that loads `RECORDED`, and the file it writes."""
    directory, log = world.root / f"recording-{name}", world.root / f"recorded-{name}.jsonl"
    write_sitecustomize(directory, RECORDED.format(path=str(log)))
    log.write_bytes(b"")
    return {"PYTHONPATH": path_first(directory, str(SRC))}, log


def recorded(log: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()]


def kept(repo: Path, transcripts: Path) -> dict[str, bytes]:
    """Each file under the git directory and beside the transcript, the derived index and the engine's own files aside."""
    derived = index_root(repo).parent
    return {str(path): path.read_bytes() for root in (repo / ".git", transcripts) for path in sorted(root.rglob("*"))
            if path.is_file() and derived not in path.parents and not path.name.startswith("engine")}


def subagent_json(repo: Path, transcript: Path, agent_id: str) -> bytes:
    """The JSON Claude Code gives a `SubagentStart` hook, `transcript` the parent's."""
    return json.dumps({"session_id": SESSION, "transcript_path": str(transcript), "cwd": str(repo),
                       "hook_event_name": "SubagentStart", "agent_id": agent_id,
                       "agent_type": "general-purpose"}).encode("utf-8")


def started_subagent(world: World, repo: Path, transcript: Path, agent_id: str, env: dict[str, str]
                     ) -> subprocess.Popen:
    """`tessr system hint --hook claude-code --subagent`, running, its JSON written to its standard input."""
    door = subprocess.Popen([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code", "--subagent"],
                            cwd=repo, env={**world.env, **env}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    door.stdin.write(subagent_json(repo, transcript, agent_id))
    door.stdin.close()
    door.stdin = None
    return door


def ended_door(door: subprocess.Popen) -> bytes:
    """What a started door printed: it exits 0 and writes nothing to standard error."""
    out, err = door.communicate(timeout=120)
    assert (door.returncode, err) == (0, b""), (door.returncode, out, err)
    return out


def message_repo(world: World, name: str = "repo") -> Path:
    """`DEC-1` to `DEC-9`, titled `Number <n>`, and the name `Ledger` (`LEX-1`), in local mode; no `DEC-90`."""
    return local_repo_with(world, {**entries("dec", "DEC", {n: f"Number {n}" for n in range(1, 10)}), **LEXICON_FILE},
                           registries=configuration("messages", ("dec", "DEC")) + LEXICON, adopt=("docs/dec",),
                           name=name)
