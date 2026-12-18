"""A stand-in for `claude -p` that calls no model, run by `kb_sessions.py run --dry` with the arguments a paid run
gives `claude`, so that every step of a session but the model's answer runs.

It accepts the arguments `kb_sessions.py` passes and no other, and refuses to answer unless its HOME and
CLAUDE_CONFIG_DIR are empty directories and its working directory is empty, as a fresh session's are. It reads its
first message, the question, on standard input; starts the one server its `--mcp-config` names, `tessera`, with that
server's command, arguments and environment; asks it the `hint` of the question, then the `brief` of the first
Address the hint resolves (an item of a class but `unresolved` that holds an Address); and answers with each resolved
Address, scoped as the door returned it, or, when the hint resolves none, with each span of its items, said to be not
in this knowledge base. It writes what it
did on standard output in `claude`'s stream-json form: the `init` event naming the server connected, each tool call
and its result, the final text, and the `result` event, its cost 0."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_equality import Door

SERVER = "tessera"


def emit(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def fresh(name: str, path: str | None) -> str | None:
    """Why `path` is no fresh directory, None when it is one."""
    if not path or not Path(path).is_dir():
        return f"{name} is no directory: {path!r}"
    if any(Path(path).iterdir()):
        return f"{name} {path} is not empty"
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-p", action="store_true", required=True)
    parser.add_argument("--output-format", choices=["stream-json"], required=True)
    parser.add_argument("--verbose", action="store_true", required=True)
    parser.add_argument("--mcp-config", type=Path, required=True)
    parser.add_argument("--strict-mcp-config", action="store_true", required=True)
    parser.add_argument("--allowedTools", choices=[f"mcp__{SERVER}"], required=True)
    parser.add_argument("--no-session-persistence", action="store_true", required=True)
    parser.add_argument("--model")
    options = parser.parse_args()
    faults = [fault for fault in (fresh("HOME", os.environ.get("HOME")),
                                  fresh("CLAUDE_CONFIG_DIR", os.environ.get("CLAUDE_CONFIG_DIR")),
                                  fresh("the working directory", os.getcwd())) if fault]
    if faults:
        raise SystemExit("kb_stub_claude: no fresh session: " + "; ".join(faults))
    question = sys.stdin.read()
    servers = json.loads(options.mcp_config.read_text("utf-8"))["mcpServers"]
    if sorted(servers) != [SERVER]:
        raise SystemExit(f"kb_stub_claude: the configuration names {sorted(servers)}, not {SERVER} alone")
    server = servers[SERVER]
    session = str(uuid.uuid4())
    door = Door(Path.cwd(), env={**os.environ, **server.get("env", {})},
                command=(server["command"], *server["args"]))
    try:
        emit({"type": "system", "subtype": "init", "session_id": session, "model": options.model or "stub",
              "mcp_servers": [{"name": SERVER, "status": "connected"}]})
        turns = 0

        def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
            nonlocal turns
            turns += 1
            identifier = f"toolu_stub_{turns}"
            emit({"type": "assistant", "session_id": session, "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": identifier, "name": f"mcp__{SERVER}__{tool}", "input": arguments}]}})
            answer = door.call(tool, arguments)
            text = answer["value"] if answer["refused"] else json.dumps(answer["value"], ensure_ascii=False)
            emit({"type": "user", "session_id": session, "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": identifier, "is_error": answer["refused"],
                 "content": [{"type": "text", "text": text}]}]}})
            return answer

        hint = call("hint", {"text": question})
        items = [] if hint["refused"] else hint["value"].get("items") or []
        resolved = [item["address"] for item in items if item.get("class") != "unresolved" and item.get("address")]
        if resolved:
            call("brief", {"address": resolved[0]})
            final = "The knowledge base answers this in " + " and ".join(resolved) + "."
        else:
            final = " ".join(f"{item['span']} is not in this knowledge base." for item in items) or "No Address."
        emit({"type": "assistant", "session_id": session, "message": {"role": "assistant", "content": [
            {"type": "text", "text": final}]}})
        emit({"type": "result", "subtype": "success", "is_error": False, "session_id": session, "result": final,
              "num_turns": turns + 1, "total_cost_usd": 0})
    finally:
        door.close()


if __name__ == "__main__":
    main()
