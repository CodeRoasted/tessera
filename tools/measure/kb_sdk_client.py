"""AC-576's third environment's client: one session of the Claude Agent SDK, configured with Tessera's MCP server
alone, with no hook, run by `kb_sessions.py run --client agent-sdk`.

usage: python3 tools/measure/kb_sdk_client.py --mcp-config FILE --cli-path CLAUDE --allowed TOOL [--allowed TOOL ...]
                                              [--model MODEL] [--dry]
       python3 tools/measure/kb_sdk_client.py --version [--dry]

It reads the question on standard input and asks it, as the session's first message, through the SDK's `query` with
the options AC-576 states (amended on 2026-12-18): `allowed_tools` the door's tools alone (`--allowed`), every
built-in tool off (`tools=[]`), no setting source (`setting_sources=[]`; the SDK's default loads the user's and the
project's, hooks included), no `system_prompt`, so the SDK's default, empty, neither the `claude_code` preset nor a
prompt written for the run, the one MCP server the configuration names, `strict_mcp_config`, the working directory
the one it is started in, and `cli_path` the `claude` executable the workflows pin. It writes each message the SDK
yields on standard output as one JSON event of `claude -p`'s stream-json form, so that `kb_sessions.py` reads both
environments' transcripts alike. `--version` prints the SDK's version.

The SDK is `.github/measure-requirements.txt`'s, installed as that file's header says; it is imported inside a
function, so the suite, which never installs it, loads this module. `--dry` calls `kb_stub_claude.query` in the
SDK's place with the same options, and `--version --dry` prints `stub`: no model is called."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, AsyncIterator

SERVER = "tessera"


def block(content: Any) -> dict[str, Any]:
    """A content block of an SDK message as stream-json writes it."""
    kind = type(content).__name__
    if kind == "TextBlock":
        return {"type": "text", "text": content.text}
    if kind == "ToolUseBlock":
        return {"type": "tool_use", "id": content.id, "name": content.name, "input": content.input}
    if kind == "ToolResultBlock":
        return {"type": "tool_result", "tool_use_id": content.tool_use_id, "content": content.content,
                "is_error": content.is_error}
    return {"type": kind}


def event(message: Any) -> dict[str, Any]:
    """A message the SDK yields as the event `claude -p --output-format stream-json` writes for it."""
    kind = type(message).__name__
    if kind == "SystemMessage":
        return {**message.data, "type": "system", "subtype": message.subtype}
    if kind == "AssistantMessage":
        return {"type": "assistant", "model": message.model,
                "message": {"role": "assistant", "content": [block(item) for item in message.content]}}
    if kind == "UserMessage":
        content = message.content if isinstance(message.content, str) else [block(item) for item in message.content]
        return {"type": "user", "message": {"role": "user", "content": content}}
    if kind == "ResultMessage":
        return {"type": "result", "subtype": message.subtype, "is_error": message.is_error, "result": message.result,
                "num_turns": message.num_turns, "session_id": message.session_id,
                "total_cost_usd": message.total_cost_usd}
    return {"type": kind}


def options(config: Path, allowed: list[str], cli_path: str, model: str | None) -> dict[str, Any]:
    """The keyword arguments of the SDK's `ClaudeAgentOptions` for one session in the working directory."""
    servers = json.loads(config.read_text("utf-8"))["mcpServers"]
    return {"tools": [], "allowed_tools": list(allowed), "setting_sources": [], "strict_mcp_config": True,
            "mcp_servers": {name: {"type": "stdio", **server} for name, server in servers.items()},
            "cwd": os.getcwd(), "cli_path": cli_path, **({"model": model} if model else {})}


def sdk_query(prompt: str, arguments: dict[str, Any]) -> AsyncIterator[Any]:
    import claude_agent_sdk
    return claude_agent_sdk.query(prompt=prompt, options=claude_agent_sdk.ClaudeAgentOptions(**arguments))


def sdk_version() -> str:
    import claude_agent_sdk
    return claude_agent_sdk.__version__


async def converse(question: str, arguments: dict[str, Any], dry: bool) -> None:
    if dry:
        from kb_stub_claude import query
    else:
        query = sdk_query
    async for message in query(question, arguments):
        sys.stdout.write(json.dumps(event(message), ensure_ascii=False) + "\n")
        sys.stdout.flush()


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--mcp-config", type=Path)
    parser.add_argument("--cli-path")
    parser.add_argument("--allowed", action="append", default=[])
    parser.add_argument("--model")
    parser.add_argument("--dry", action="store_true")
    arguments = parser.parse_args()
    if arguments.version:
        print("stub" if arguments.dry else sdk_version())
        return
    if arguments.mcp_config is None or arguments.cli_path is None or not arguments.allowed:
        parser.error("a session needs --mcp-config, --cli-path and at least one --allowed tool")
    question = sys.stdin.buffer.read().decode("utf-8")
    asyncio.run(converse(question, options(arguments.mcp_config, arguments.allowed, arguments.cli_path,
                                           arguments.model), arguments.dry))


if __name__ == "__main__":
    main()
