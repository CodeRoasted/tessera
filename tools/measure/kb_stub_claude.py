"""Stand-ins for AC-576's two model clients that call no model, run by `kb_sessions.py run --dry`, so that every step
of a session but the model's answer runs.

- Run as a program, it stands for `claude -p`: it accepts the arguments `kb_sessions.py` gives `claude` and no
  other, `--tools ""` among them, `--version` printing `stub`, and refuses to answer unless its HOME and
  CLAUDE_CONFIG_DIR are empty directories and its working directory is empty, as a fresh session's are.
- `query(prompt, options)` stands for the Agent SDK's `query`, which `kb_sdk_client.py --dry` calls with the options
  it gives the SDK. It refuses options other than AC-576's: no built-in tool (`tools` empty), only the `tessera`
  server's tools allowed, no setting source, no system prompt but the SDK's default, empty, the one MCP server
  `tessera` with `strict_mcp_config`, and a working directory that holds the knowledge folder alone; and the same
  fresh HOME and CLAUDE_CONFIG_DIR.

Either way it reads the question; starts the one server its configuration names, with that server's command,
arguments and environment; asks it the `hint` of the question, then the `brief` of the first Address the hint
resolves (an item of a class but `unresolved` that holds an Address); and answers with each resolved Address, scoped
as the door returned it, or, when the hint resolves none, with each span of its items, said to be not in this
knowledge base. It yields what it did as the SDK's messages (an `init` system message naming the server connected,
each tool call and its result, the final text, the result, its cost 0), which the program writes as `claude`'s
stream-json events."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_equality import Door
from kb_sdk_client import event

SERVER = "tessera"
KNOWLEDGE = "knowledge"


# The SDK's message and block types, as many of their fields as kb_sdk_client.event reads.
@dataclass
class TextBlock:
    text: str


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: list[dict[str, Any]]
    is_error: bool


@dataclass
class SystemMessage:
    subtype: str
    data: dict[str, Any]


@dataclass
class AssistantMessage:
    content: list[Any]
    model: str


@dataclass
class UserMessage:
    content: list[Any] = field(default_factory=list)


@dataclass
class ResultMessage:
    subtype: str
    is_error: bool
    num_turns: int
    session_id: str
    total_cost_usd: float
    result: str


def fresh(name: str, path: str | None) -> str | None:
    """Why `path` is no fresh directory, None when it is one."""
    if not path or not Path(path).is_dir():
        return f"{name} is no directory: {path!r}"
    if any(Path(path).iterdir()):
        return f"{name} {path} is not empty"
    return None


def home_faults() -> list[str]:
    return [fault for fault in (fresh("HOME", os.environ.get("HOME")),
                                fresh("CLAUDE_CONFIG_DIR", os.environ.get("CLAUDE_CONFIG_DIR"))) if fault]


def session(question: str, server: dict[str, Any], model: str) -> Iterator[Any]:
    """The stub's session of `question` with the door `server` starts, as the SDK's messages."""
    identifier = str(uuid.uuid4())
    door = Door(Path.cwd(), env={**os.environ, **server.get("env", {})}, command=(server["command"], *server["args"]))
    try:
        yield SystemMessage("init", {"session_id": identifier, "model": model,
                                     "mcp_servers": [{"name": SERVER, "status": "connected"}]})
        turns = 0

        def call(tool: str, arguments: dict[str, Any]) -> Iterator[Any]:
            nonlocal turns
            turns += 1
            use = f"toolu_stub_{turns}"
            yield AssistantMessage([ToolUseBlock(use, f"mcp__{SERVER}__{tool}", arguments)], model)
            answer = door.call(tool, arguments)
            text = answer["value"] if answer["refused"] else json.dumps(answer["value"], ensure_ascii=False)
            yield UserMessage([ToolResultBlock(use, [{"type": "text", "text": text}], answer["refused"])])
            answers.append(answer)

        answers: list[dict[str, Any]] = []
        yield from call("hint", {"text": question})
        hint = answers[-1]
        items = [] if hint["refused"] else hint["value"].get("items") or []
        resolved = [item["address"] for item in items if item.get("class") != "unresolved" and item.get("address")]
        if resolved:
            yield from call("brief", {"address": resolved[0]})
            final = "The knowledge base answers this in " + " and ".join(resolved) + "."
        else:
            final = " ".join(f"{item['span']} is not in this knowledge base." for item in items) or "No Address."
        yield AssistantMessage([TextBlock(final)], model)
        yield ResultMessage("success", False, turns + 1, identifier, 0, final)
    finally:
        door.close()


def option_faults(options: dict[str, Any]) -> list[str]:
    """How the Agent SDK's options depart from AC-576's third environment."""
    faults = []
    if options.get("tools") != []:
        faults.append(f"tools is {options.get('tools')!r}, not [] (every built-in tool off)")
    allowed = options.get("allowed_tools") or []
    if not allowed or any(not tool.startswith(f"mcp__{SERVER}__") for tool in allowed):
        faults.append(f"allowed_tools {allowed!r} must name the {SERVER} server's tools alone")
    if options.get("setting_sources") != []:
        faults.append(f"setting_sources is {options.get('setting_sources')!r}, not [] (no setting source, no hook)")
    if sorted(options.get("mcp_servers") or {}) != [SERVER] or options.get("strict_mcp_config") is not True:
        faults.append(f"the MCP servers must be {SERVER} alone, strictly: {sorted(options.get('mcp_servers') or {})}")
    cwd = options.get("cwd")
    if cwd != os.getcwd() or sorted(path.name for path in Path(cwd).iterdir()) != [KNOWLEDGE]:
        faults.append(f"the working directory {cwd!r} must be the session's and hold the folder {KNOWLEDGE} alone")
    if options.get("system_prompt") is not None:
        faults.append(f"system_prompt is {options['system_prompt']!r}: the SDK's default, empty, is AC-576's")
    if not options.get("cli_path"):
        faults.append("no cli_path names the claude executable")
    return faults


async def query(prompt: str, options: dict[str, Any]) -> AsyncIterator[Any]:
    """The Agent SDK's `query`, called with the keyword arguments of its options, answered by the stub."""
    faults = option_faults(options) + home_faults()
    if faults:
        raise SystemExit("kb_stub_claude: not AC-576's Agent SDK client: " + "; ".join(faults))
    for message in session(prompt, options["mcp_servers"][SERVER], options.get("model") or "stub"):
        yield message


def main() -> None:
    if sys.argv[1:] == ["--version"]:
        print("stub")
        return
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-p", action="store_true", required=True)
    parser.add_argument("--output-format", choices=["stream-json"], required=True)
    parser.add_argument("--verbose", action="store_true", required=True)
    parser.add_argument("--tools", choices=[""], required=True)
    parser.add_argument("--mcp-config", type=Path, required=True)
    parser.add_argument("--strict-mcp-config", action="store_true", required=True)
    parser.add_argument("--allowedTools", choices=[f"mcp__{SERVER}"], required=True)
    parser.add_argument("--no-session-persistence", action="store_true", required=True)
    parser.add_argument("--model")
    options = parser.parse_args()
    faults = home_faults() + [fault for fault in [fresh("the working directory", os.getcwd())] if fault]
    if faults:
        raise SystemExit("kb_stub_claude: no fresh session: " + "; ".join(faults))
    question = sys.stdin.buffer.read().decode("utf-8")
    servers = json.loads(options.mcp_config.read_text("utf-8"))["mcpServers"]
    if sorted(servers) != [SERVER]:
        raise SystemExit(f"kb_stub_claude: the configuration names {sorted(servers)}, not {SERVER} alone")
    for message in session(question, servers[SERVER], options.model or "stub"):
        sys.stdout.write(json.dumps(event(message), ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
