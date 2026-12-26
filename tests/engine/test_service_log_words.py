"""What a log keeps of a refusal (ADR-3.2.2, "Secrets"): its code and its message, never what git said, since git quotes the
value of a setting that it cannot read."""

from __future__ import annotations

import json
import os

import pytest

from support.environment import patient, real_git, run, script
from support.unfetched import never_fetched, ok, published
from support.world import path_first

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the program in the place of git is a POSIX shell script")
SAID = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"
LAUNCH = {"mcp": ("system", "mcp", "--client", "claude-code"), "lsp": ("system", "lsp")}


def framed(body: dict) -> bytes:
    data = json.dumps({"jsonrpc": "2.0", **body}).encode()
    return f"Content-Length: {len(data)}\r\n\r\n".encode() + data


def session(clone, door: str) -> bytes:
    """What a client sends for one read, a brief or a hover."""
    if door == "mcp":
        asked = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "claude-code", "version": "1"}}
        return json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": asked}).encode() + b"\n"
    hover = {"textDocument": {"uri": (clone / "docs/doc/DOC-1.md").as_uri()}, "position": {"line": 4, "character": 14}}
    return b"".join(map(framed, (
        {"id": 1, "method": "initialize", "params": {"processId": None, "rootUri": clone.as_uri(), "capabilities": {}}},
        {"method": "initialized", "params": {}}, {"id": 2, "method": "textDocument/hover", "params": hover},
        {"id": 3, "method": "shutdown"}, {"method": "exit"})))


@pytest.mark.parametrize("door", LAUNCH)
def test_no_log_keeps_what_git_said_in_a_failure(world, door):
    # refs: AC-draft-6aa761-1
    """The command line's own refusal shows the words, which is the control."""
    clone = never_fetched(world, published(world))
    ok(world.tessr(clone, "system", "fetch"))
    git = script(world.root / "unread/git", f"""case " $* " in *" for-each-ref "*) echo "fatal: bad numeric config value '{SAID}'" >&2; exit 128;; esac
exec "{real_git(world)}" "$@"
""")
    env = patient(world)
    env["PATH"] = path_first(git.parent, env["PATH"])
    shown = run(world, clone, env, "status")
    assert SAID.encode() in shown.err, f"the premise: git's words hold it: {shown}"
    said = run(world, clone, env, *LAUNCH[door], stdin=session(clone, door))
    logs = {path.name: path.read_text("utf-8") for path in (clone / ".git/tessera").glob("*.log")}
    assert "error[E-GIT]: git for-each-ref: " in logs[f"{door}.log"], f"the premise: the door logs that failure: {logs}"
    assert SAID not in "".join(logs.values()) + said.err.decode(), f"{logs} {said.err!r}"
