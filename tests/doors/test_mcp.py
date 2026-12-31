"""The MCP door: AC-93, AC-94, AC-98 to AC-102, and the door's half of AC-95 and AC-96 (every tool,
through `tessr system mcp`; the engine's half is `tests/engine/test_bounds.py`). Every test drives `tessr system mcp` over stdio, as an
agent host does, and compares its answers with the engine's own and with the CLI's `--json`."""

from __future__ import annotations

import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from support.above import bare_clone
from support.brief import ROW_TABLE_ROWS, brief_repo, by_name_alone, keyed_repo, remote_pair, row_table_repo, text
from support.builds import DOOR_MODULES, build_of, build_environments
from support.check import shim, token_repo
from support.endpoints import MCP_ROWS, UNSERVED, WRONG_METHOD
from support.lsp import Session as LspSession, citations_of
from support.serving import serve_in_thread, stop_served
from support.mcp import (CAPABILITIES_KEY, CLIENT, CURRENT, LEGACY, MODERN, MODERN_META, Mcp, TIMEOUT, VERSION_KEY,
                         declare_mcp, engine_post)
from support.world import (FIXTURES as FIXTURE_ROOT, FORMS_REGISTRIES, INTERPRETER, INTERPRETER_ENV, SRC, WAIT_SECONDS,
                           index_root, local_repo_with, path_first, run_bounded, within, write_lf, write_sitecustomize)
from tessr.doors.client import Client
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import ENDPOINTS

TOOL_ENDPOINTS = {"hint": "/v1/hint", "resolve": "/v1/resolve", "cites": "/v1/cites", "citers": "/v1/citers", "brief": "/v1/brief",
                  "check": "/v1/check", "list": "/v1/list", "kinds": "/v1/kinds"}
TOOL_METHODS = {"kinds": "GET"}
SIZES = (4096, 65536, 1048576)
STAMP = ("coordinate", "fetched", "knowledge_base", "across", "clone")
"""The fields of an answer `max_bytes` does not count (ADR-12.2)."""
LARGE = {"max_results": 1000, "max_bytes": 1048576}
SUPPORTED = ["2026-07-28", "2025-11-25", "2025-06-18"]
SERVER_KEY = "io.modelcontextprotocol/serverInfo"


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def counted(answer: dict) -> int:
    """The bytes `max_bytes` counts: the answer's canonical JSON less its stamp (ADR-12.2)."""
    return len(canonical({key: value for key, value in answer.items() if key not in STAMP}))


def engine_body(name: str, arguments: dict, bounds: dict) -> dict:
    """The request the door maps a tool call to, written here independently of the door."""
    tree = arguments.get("tree", "worktree")
    offset = arguments.get("offset", 0)
    return {"hint": {"text": arguments.get("text")},
            "resolve": {"address": arguments.get("address"), "tree": tree, "bounds": bounds},
            "cites": {"address": arguments.get("address"), "bounds": bounds, "offset": offset},
            "citers": {"address": arguments.get("address"), "units": "utf-32", "bounds": bounds, "offset": offset},
            "brief": {"term": arguments.get("address"), "tree": tree, "bounds": bounds,
                      **({"list": arguments["list"], "offset": offset} if "list" in arguments else {})},
            "check": {"tree": tree, "changed": arguments.get("changed", False), "bounds": bounds,
                      "offset": offset},
            "list": {"registry": arguments.get("registry"), "tree": tree, "bounds": bounds, "offset": offset},
            "kinds": {"bounds": bounds}}[name]


def rendered(error) -> str:
    from tessr.foundation.errors import Diagnostic
    errors = error if isinstance(error, list) else [error]
    return "\n".join(Diagnostic.from_json(item).render() for item in errors)


def refused_start(error) -> str:
    """The message of a refused start's error (ADR-12.2): the code and the `next:` line before the message."""
    first = error[0] if isinstance(error, list) else error
    return f"tessr: error[{first['code']}] next: {first['next']} ({first['message']})"


AC78_ADDRESSES = ["DEC-1", "DEC-2", "DEC-2.d4", "NOTE-1", "NOTE-1.2", "LEX-1", "LEX-2", "LEX-3"]


def exit_event(repo: Path, session: Mcp) -> str:
    """The `exit` event the door's log holds for the ended `session`, its line's time and pid cut off."""
    marker = f" tessr mcp {session.proc.pid}: exit "
    lines = [line for line in (repo / ".git/tessera/mcp.log").read_text("utf-8").splitlines() if marker in line]
    assert len(lines) == 1, f"one exit line for pid {session.proc.pid}, found {lines}"
    return "exit " + lines[0].split(marker, 1)[1]


def snapshot(world, repo: Path) -> dict:
    """The working tree, the git index, every ref, and the clone's runtime state (the
    high-water marks, the provisional ledger, the door state)."""
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    runtime = repo / ".git/tessera"
    state = {name: (runtime / name).read_bytes() if (runtime / name).exists() else None
             for name in ("high-water.json", "provisional.json", "doors.json", "clone-id")}
    return {"files": files, "index": (repo / ".git/index").read_bytes(), "runtime": state,
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


# -- AC-93: thin door ---------------------------------------------------------------------------------------------

def test_ac93_the_door_is_a_thin_client():
    """`tessr system mcp` holds no resolution, parsing, citation, bounding or policy logic: importing it loads the CLI's
    client modules (where a knowledge folder lies, `kb.kbfolder`, among them), the doors' log and itself, never the
    engine, the service, the configuration, the bounds or the readers."""
    probe = "import sys, tessr.doors.mcp; print(' '.join(sorted(m for m in sys.modules if m.split('.')[0] == 'tessr')))"
    proc = subprocess.run([sys.executable, "-c", probe], env={**os.environ, "PYTHONPATH": str(SRC)},
                          capture_output=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0, proc.stderr
    allowed = set(DOOR_MODULES) | {"tessr.doors.lsp", "tessr.doors.mcp"}
    loaded = set(proc.stdout.split())
    assert "tessr.doors.mcp" in loaded and loaded <= allowed, \
        f"importing tessr.doors.mcp loaded {sorted(loaded - allowed)} beyond the CLI's and the LSP door's {sorted(allowed)}"


def assert_the_tools(tools: list) -> None:
    """The nine tools a clone lists, in ADR-12's order: `hint` first (AC-321), `find` after `kinds`, and no `import`,
    which a clone does not serve (ADR-30.2.6, AC-337 amended on 2026-12-19); each read-only and its schema closed."""
    assert [tool["name"] for tool in tools] == ["hint", "resolve", "cites", "citers", "brief", "check", "list",
                                                "kinds", "find"], [tool["name"] for tool in tools]
    expected_properties = {"hint": ["text"], "resolve": ["address", "tree"], "cites": ["address", "offset"],
                           "citers": ["address", "offset"], "brief": ["address", "list", "offset", "short", "tree"],
                           "check": ["changed", "offset", "tree"], "list": ["offset", "registry", "tree"], "kinds": [],
                           "find": ["any", "depth", "heading", "kind", "list", "max_results", "n", "offset", "order",
                                    "plan", "regex", "registry", "section", "title", "tree", "where", "words"],
                           "import": ["path"]}
    expected_required = {"hint": ["text"], "resolve": ["address"], "cites": ["address"], "citers": ["address"],
                         "brief": ["address"], "check": [], "list": ["registry"], "kinds": [], "find": [],
                         "import": ["path"]}
    for tool in tools:
        name, schema = tool["name"], tool["inputSchema"]
        assert tool["annotations"] == {"readOnlyHint": True, "destructiveHint": False,
                                       "idempotentHint": True, "openWorldHint": False}, (name, tool["annotations"])
        assert tool["description"], name
        assert schema["type"] == "object" and schema["additionalProperties"] is False, (name, schema)
        assert sorted(schema["properties"]) == expected_properties[name], (name, sorted(schema["properties"]))
        assert schema["required"] == expected_required[name], (name, schema["required"])


def test_ac93_initialize_and_the_tools(world):
    from tessr import product_version
    from tessr.doors.mcp import INSTRUCTIONS

    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    result = session.initialized["result"]
    assert result["protocolVersion"] == "2025-11-25", f"a revision the door does not speak gets 2025-11-25: {result}"
    assert result["capabilities"] == {"tools": {"listChanged": False}}, result["capabilities"]
    assert result["serverInfo"] == {"name": "tessera", "version": product_version()}, result["serverInfo"]
    assert result["instructions"] == INSTRUCTIONS
    for needle in ("hint", "resolve", "cites", "citers", "brief", "check", "list", "kinds", "coordinate", "bounds.truncated"):
        assert needle in INSTRUCTIONS, f"the instructions do not state {needle!r}"
    listed = session.call("tools/list", {})["result"]
    assert sorted(listed) == ["tools"], f"a legacy result carries no resultType and no _meta: {sorted(listed)}"
    assert_the_tools(listed["tools"])
    assert session.close() == 0


@pytest.mark.parametrize("asked, answered", [("2025-06-18", "2025-06-18"), ("2025-11-25", "2025-11-25"),
                                             ("2024-11-05", "2025-11-25"), ("2026-07-28", "2025-11-25")])
def test_ac93_initialize_negotiates_the_handshake_revision(world, asked, answered):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, asked=asked)
    assert session.initialized["result"]["protocolVersion"] == answered, (asked, session.initialized)
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    assert session.close() == 0


def test_ac93_discover_and_the_tools_in_a_modern_session(world):
    from tessr import product_version
    from tessr.doors.mcp import CLONE_TOOLS, INSTRUCTIONS

    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    server = {SERVER_KEY: {"name": "tessera", "version": product_version()}}
    discovered = session.call("server/discover", {})
    assert discovered.get("result") == {"resultType": "complete", "supportedVersions": SUPPORTED,
                                        "capabilities": {"tools": {}}, "instructions": INSTRUCTIONS,
                                        "_meta": server}, f"server/discover answered {discovered}"
    listed = session.call("tools/list", {})["result"]
    assert sorted(listed) == ["_meta", "cacheScope", "resultType", "tools", "ttlMs"], \
        f"a modern tools/list carries resultType, _meta, tools, ttlMs and cacheScope; found {sorted(listed)}"
    assert listed["resultType"] == "complete" and listed["ttlMs"] == 3600000 and listed["cacheScope"] == "private", \
        f"expected resultType complete, ttlMs 3600000, cacheScope private (UGD-6, item 6); found {listed}"
    assert listed["_meta"] == server and listed["tools"] == CLONE_TOOLS, listed
    assert session.call("tools/list", {})["result"] == listed, "the cache fields are constant for a build"
    assert_the_tools(listed["tools"])
    result = session.tool("resolve", {"address": "DEC-2"})
    assert result["resultType"] == "complete" and result["_meta"] == server, result
    assert json.loads(result["content"][0]["text"])["address"] == "DEC-2"
    refused = session.tool("resolve", {"address": "DEC-99"})
    assert refused["isError"] is True and refused["resultType"] == "complete" and refused["_meta"] == server, refused
    assert session.close() == 0


class _Recording:
    """An in-process engine over the real service, recording every request that carries the MCP door's header and,
    when `hold` is set, holding `cites` requests on an event: the shape of a request still running when the kill
    switch is thrown. `late` (seconds) delays each answer to `POST /v1/hint`, and `refusal`, a `TesseraError`, refuses
    it: an engine slower than the hook's deadline, and one refusing the prompt (AC-321)."""

    def __init__(self, world, repo: Path, monkeypatch):
        import tessr.engine.engine as engine_module

        assert world.tessr(repo, "system", "engine", "stop").code == 0
        for key, value in world.env.items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("GIT_INDEX_FILE", raising=False)
        self.seen: list[tuple[str, str]] = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.hold = False
        self.late = 0.0
        self.refusal: TesseraError | None = None
        recorder = self

        class Recording(engine_module.Engine):
            def gate(self, method, path, door):
                recorder.seen.append((method, path))
                return super().gate(method, path, door)

            def dispatch(self, method, path, body, progress, door, client_build):
                if path == "/v1/hint" and recorder.refusal is not None:
                    raise recorder.refusal
                if path == "/v1/hint":
                    time.sleep(recorder.late)
                result = super().dispatch(method, path, body, progress, door, client_build)
                if recorder.hold and door is not None and path == "/v1/cites":
                    recorder.entered.set()
                    assert recorder.release.wait(TIMEOUT), "the held request was never released"
                return result

        self.thread = serve_in_thread(world, monkeypatch, repo, Recording).thread

    def stop(self, world, repo: Path) -> None:
        """The in-process engine ended as the suite's teardown ends one, by its stop request and its lock's release,
        its thread joined (`stop_served`, ADR-3.3.14)."""
        stop_served(repo, self.thread, TIMEOUT)


def test_ac93_one_engine_request_per_tool_call(world, monkeypatch):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    engine = _Recording(world, repo, monkeypatch)
    try:
        session = Mcp(world, repo)
        assert engine.seen == [("POST", "/v1/door/admit")], engine.seen
        session.call("tools/list", {})
        assert engine.seen == [("POST", "/v1/door/admit")], f"tools/list reached the engine: {engine.seen}"
        calls = [("hint", {"text": "DEC-2 and the ledger"}), ("resolve", {"address": "DEC-2"}),
                 ("cites", {"address": "DEC-2"}), ("citers", {"address": "LEX-3"}), ("brief", {"address": "Ledger"}),
                 ("check", {})]
        for name, arguments in calls:
            before = len(engine.seen)
            session.data(name, arguments)
            assert engine.seen[before:] == [("POST", TOOL_ENDPOINTS[name])], \
                f"tool {name}: the engine received {engine.seen[before:]}, expected one POST {TOOL_ENDPOINTS[name]}"
        assert session.close() == 0
    finally:
        engine.stop(world, repo)


def test_ac93_one_engine_request_per_tool_call_in_a_modern_session(world, monkeypatch):
    """The session's first `server/discover` is one admission, and a second reaches no engine; each gated `tools/list`
    is one admission; each tool call its own admission, then one request to the tool's endpoint (UGD-6, after-build
    reading 3; ADR-12.2)."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    engine = _Recording(world, repo, monkeypatch)
    try:
        session = Mcp(world, repo, era=MODERN)
        session.call("server/discover", {})
        assert engine.seen == [("POST", "/v1/door/admit")], \
            f"the first server/discover: the engine received {engine.seen}, expected one POST /v1/door/admit"
        session.call("server/discover", {})
        assert engine.seen == [("POST", "/v1/door/admit")], f"a second server/discover reached the engine: {engine.seen}"
        for _ in range(2):
            before = len(engine.seen)
            session.call("tools/list", {})
            assert engine.seen[before:] == [("POST", "/v1/door/admit")], \
                f"tools/list: the engine received {engine.seen[before:]}, expected one POST /v1/door/admit"
        calls = [("hint", {"text": "DEC-2 and the ledger"}), ("resolve", {"address": "DEC-2"}),
                 ("cites", {"address": "DEC-2"}), ("citers", {"address": "LEX-3"}), ("brief", {"address": "Ledger"}),
                 ("check", {})]
        for name, arguments in calls:
            before = len(engine.seen)
            session.data(name, arguments)
            assert engine.seen[before:] == [("POST", "/v1/door/admit"), ("POST", TOOL_ENDPOINTS[name])], \
                f"tool {name}: the engine received {engine.seen[before:]}, expected POST /v1/door/admit then " \
                f"POST {TOOL_ENDPOINTS[name]}"
        assert session.close() == 0
    finally:
        engine.stop(world, repo)


def test_ac93_a_modern_call_uses_its_own_admissions_bounds(world):
    """UGD-6, item 3: a modern tool call's bounds come from its own admission, never from an earlier request
    on the connection, so a bound changed on the default branch applies to the next call with no `tools/list`."""
    repo = brief_repo(world)
    declare_mcp(world, repo, max_results=1)
    session = Mcp(world, repo, era=MODERN)
    assert session.call("tools/list", {})["result"]["resultType"] == "complete"
    first = session.data("citers", {"address": "LEX-3"})
    assert first["bounds"]["max_results"] == 1, first["bounds"]
    declare_mcp(world, repo, max_results=1000)
    second = session.data("citers", {"address": "LEX-3"})
    assert second["bounds"]["max_results"] == 1000, f"the call kept an earlier admission's bounds: {second['bounds']}"
    assert session.close() == 0


# -- AC-120: the two protocol eras ---------------------------------------------------------------------------------

def test_ac120_a_modern_first_request_is_served_as_modern(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    for method, params in (("tools/list", {}), ("tools/call", {"name": "resolve", "arguments": {"address": "DEC-2"}}),
                           ("server/discover", {})):
        response = session.call(method, params)
        assert response.get("result", {}).get("resultType") == "complete", f"{method}: {response}"
    assert session.close() == 0


def test_ac120_the_per_request_version_and_capabilities(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    for method in ("server/discover", "tools/list"):
        error = session.call(method, {}, meta={VERSION_KEY: "2099-01-01", CAPABILITIES_KEY: {}}).get("error")
        assert error is not None and error["code"] == -32022, f"{method} at 2099-01-01: {error}"
        assert error["data"] == {"supported": SUPPORTED, "requested": "2099-01-01"}, error
        error = session.call(method, {}, meta={VERSION_KEY: CURRENT}).get("error")
        assert error is not None and error["code"] == -32602, f"{method} without clientCapabilities: {error}"
    assert session.call("tools/list", {})["result"]["resultType"] == "complete", "the session is still served"
    assert session.close() == 0


def test_ac120_a_refused_version_does_not_fix_the_era(world):
    """A host probing a revision the door does not speak may fall back to the handshake (UGD-6)."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    assert session.call("server/discover", {}, meta={VERSION_KEY: "2099-01-01", CAPABILITIES_KEY: {}})["error"][
        "code"] == -32022
    answered = session.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                           "clientInfo": {"name": CLIENT, "version": "1.0"}}, meta=None)
    assert answered.get("result", {}).get("protocolVersion") == "2025-11-25", answered
    assert session.close() == 0


def test_ac120_one_era_per_process(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    modern = Mcp(world, repo, era=MODERN)
    assert "result" in modern.call("server/discover", {})
    handshake = modern.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                           "clientInfo": {"name": CLIENT, "version": "1.0"}}, meta=None)
    assert handshake.get("error", {}).get("code") == -32600, f"initialize after a modern request: {handshake}"
    unversioned = modern.call("tools/list", {}, meta=None)
    assert unversioned.get("error", {}).get("code") == -32600, f"an unversioned request in a modern process: {unversioned}"
    assert modern.call("tools/list", {})["result"]["resultType"] == "complete"
    assert modern.close() == 0

    legacy = Mcp(world, repo)
    assert "result" in legacy.initialized
    versioned = legacy.call("tools/list", {}, meta=MODERN_META)
    assert versioned.get("error", {}).get("code") == -32600, f"a per-request version after initialize: {versioned}"
    assert "result" in legacy.call("tools/list", {})
    assert legacy.close() == 0

    neither = Mcp(world, repo, era=MODERN)
    early = neither.call("tools/list", {}, meta=None)
    assert early.get("error", {}).get("code") == -32600, f"tools/list before any initialize: {early}"
    assert neither.close() == 0


def test_ac120_an_unversioned_ping_fixes_no_era(world):
    """UGD-6, item 2: both handshake revisions allow a ping before `initialize`; it answers an empty result,
    and the `initialize` after it is served as legacy."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    ping = session.call("ping", {}, meta=None)
    assert ping.get("result") == {}, f"a ping before initialize: {ping}"
    answered = session.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                           "clientInfo": {"name": CLIENT, "version": "1.0"}}, meta=None)
    assert answered.get("result", {}).get("protocolVersion") == "2025-11-25", answered
    assert session.call("ping", {}, meta=None).get("result") == {}, "a ping after initialize"
    assert session.close() == 0

    modern = Mcp(world, repo, era=MODERN)
    assert modern.call("ping", {}, meta=None).get("result") == {}
    assert modern.call("tools/list", {})["result"]["resultType"] == "complete", "a ping fixed the legacy era"
    assert modern.call("ping", {}, meta=None).get("error", {}).get("code") == -32600, \
        "an unversioned ping in a modern process"
    assert modern.close() == 0


def test_ac120_subscriptions_listen_is_not_served(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=MODERN)
    for method in ("subscriptions/listen", "resources/list"):
        assert session.call(method, {}).get("error", {}).get("code") == -32601, method
    assert session.close() == 0


def pipe_drained(session: Mcp) -> bool:
    """Whether the door has read every byte the test wrote: FIONREAD on POSIX counts a pipe's unread bytes. On Windows,
    measured, PeekNamedPipe refuses the pipe's write end (ERROR_ACCESS_DENIED) and blocks on a duplicate of its read
    end while the door waits in a read of it, so the write end's local information is read instead
    (`windows_pipe_unread`)."""
    if os.name == "nt":
        return windows_pipe_unread(session.proc.stdin.fileno()) == 0
    import fcntl
    import struct
    import termios

    unread = fcntl.ioctl(session.proc.stdin.fileno(), termios.FIONREAD, struct.pack("i", 0))
    return struct.unpack("i", unread)[0] == 0


def windows_pipe_unread(fd: int) -> int:
    """The bytes written to the pipe `fd` and not yet read, from its write end, on Windows: NtQueryInformationFile's
    FilePipeLocalInformation gives the free part of the outbound quota, the quota less the unread bytes, and 0 while
    the reader waits in a read, which then holds every byte (measured); a test writing less than the quota between two
    reads never sees a full pipe, so 0 reads as nothing unread."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    class StatusBlock(ctypes.Structure):
        _fields_ = [("status", ctypes.c_void_p), ("information", ctypes.c_void_p)]

    class PipeLocalInformation(ctypes.Structure):
        _fields_ = [(name, wintypes.ULONG) for name in (
            "pipe_type", "configuration", "maximum_instances", "current_instances", "inbound_quota",
            "read_data_available", "outbound_quota", "write_quota_available", "state", "end")]

    information, status = PipeLocalInformation(), StatusBlock()
    pipe_local_information = 24
    result = ctypes.WinDLL("ntdll").NtQueryInformationFile(
        wintypes.HANDLE(msvcrt.get_osfhandle(fd)), ctypes.byref(status), ctypes.byref(information),
        ctypes.sizeof(information), pipe_local_information)
    assert result == 0, f"NtQueryInformationFile refused the pipe: NTSTATUS {result & 0xFFFFFFFF:#010x}"
    if information.write_quota_available == 0:
        return 0
    return information.outbound_quota - information.write_quota_available


@pytest.mark.parametrize("era", [MODERN, LEGACY])
def test_ac120_a_cancelled_request_is_never_answered(world, monkeypatch, era):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    engine = _Recording(world, repo, monkeypatch)
    try:
        session = Mcp(world, repo, era=era)
        assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
        engine.hold = True
        session.next_id += 1
        held = session.next_id
        session.post(held, "tools/call", {"name": "cites", "arguments": {"address": "DEC-2"}})
        assert engine.entered.wait(TIMEOUT), "the held cites request never reached the engine"
        session.notify("notifications/cancelled", {"requestId": held, "reason": "the user moved on"})
        deadline = time.monotonic() + TIMEOUT
        while not pipe_drained(session):
            assert time.monotonic() < deadline, "the door never read the cancellation"
            time.sleep(0.01)
        time.sleep(0.2)
        engine.hold = False
        engine.release.set()
        assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2", "the session is still served"
        assert session.close() == 0
        answered = [json.loads(line).get("id") for line in session.transcript]
        assert held not in answered, f"the cancelled request {held} was answered: {session.transcript}"
    finally:
        engine.stop(world, repo)


# -- AC-94: the engine's answer, verbatim -------------------------------------------------------------------------

def tool_calls() -> list[tuple[str, dict]]:
    """Every tool on every entry of the AC-78 fixture and the sub-addresses its documents cite or declare."""
    calls = []
    for address in AC78_ADDRESSES:
        calls += [("resolve", {"address": address}), ("cites", {"address": address}),
                  ("citers", {"address": address}), ("brief", {"address": address})]
    return calls + [("hint", {"text": "what did DEC-2 decide about the ledger?"}), ("brief", {"address": "Ledger"}),
                    ("check", {}), ("check", {"tree": "default"}),
                    ("resolve", {"address": "DEC-2", "tree": "default"}), ("list", {"registry": "dec"}),
                    ("list", {"registry": "design-notes", "tree": "default"}), ("kinds", {})]


def test_ac94_the_engines_answer_verbatim(world):
    """Every tool's text item is the engine's response to the request the door maps it to, byte for byte, under the
    default bounds. On the AC-78 fixture no answer reaches them (the largest is under 2 KiB), so larger bounds take the
    same path; an answer they cut is AC-96's, and one under bounds that cut nothing is the next test's."""
    bounds = {"max_results": 100, "max_bytes": 48000}
    repo = brief_repo(world)
    declare_mcp(world, repo, max_results=bounds["max_results"], max_bytes=bounds["max_bytes"])
    session = Mcp(world, repo)
    for name, arguments in tool_calls():
        result = session.tool(name, arguments)
        assert not result.get("isError"), f"{name} {arguments}: {result['content'][0]['text']}"
        item = result["content"][0]["text"].encode("utf-8")
        status, direct = engine_post(world, repo, TOOL_METHODS.get(name, "POST"), TOOL_ENDPOINTS[name],
                                     engine_body(name, arguments, bounds))
        assert status == 200, (name, arguments, direct[:300])
        assert item == direct, f"{name} {arguments}: the tool's text item differs from the engine's response\n" \
                               f"tool:   {item[:400]!r}\nengine: {direct[:400]!r}"
    assert session.close() == 0


def test_ac94_with_bounds_that_cut_nothing_the_cli_answer(world):
    """With bounds large enough to cut nothing, the tool's answer is the CLI's `--json` for the same verb plus a
    `bounds` object whose `truncated` is empty (resolve, brief and check: the verbs the CLI has)."""
    repo = brief_repo(world)
    declare_mcp(world, repo, **LARGE)
    session = Mcp(world, repo)
    cli = {"resolve": lambda args: ("resolve", args["address"], "--tree", args.get("tree", "worktree")),
           "brief": lambda args: ("brief", args["address"], "--tree", args.get("tree", "worktree")),
           "check": lambda args: ("check", "--tree", args.get("tree", "worktree"))}
    compared = 0
    for name, arguments in tool_calls():
        if name not in cli:
            continue
        data = session.data(name, arguments)
        argv = cli[name](arguments)
        out = world.tessr(repo, *argv, "--json")
        assert out.code in (0, 1), out.err
        expected = {**json.loads(out.out), "bounds": {**LARGE, "truncated": []}}
        assert canonical(data) == canonical(expected), \
            f"{name} {arguments}: the tool's answer is not tessr {' '.join(argv)} --json plus its bounds"
        compared += 1
    assert compared == len(AC78_ADDRESSES) * 2 + 4, compared
    assert session.close() == 0


def test_ac199_the_brief_tool_with_short(world):
    """`short: true` answers exactly `brief --short --json` (plus the bounds that cut nothing), and the answer
    without `short`, or with `short: false`, is the long brief's, unchanged (AC-199)."""
    repo = brief_repo(world, extended=True)
    declare_mcp(world, repo, **LARGE)
    session = Mcp(world, repo)
    schema = next(tool for tool in session.call("tools/list", {})["result"]["tools"] if tool["name"] == "brief")
    assert schema["inputSchema"]["properties"]["short"]["type"] == "boolean", schema
    for arguments, argv in (({"address": "Ledger", "short": True}, ("brief", "Ledger", "--short")),
                            ({"address": "Ledger"}, ("brief", "Ledger")),
                            ({"address": "Ledger", "short": False}, ("brief", "Ledger")),
                            ({"address": "DEC-1", "short": True}, ("brief", "DEC-1", "--short"))):
        data = session.data("brief", arguments)
        out = world.tessr(repo, *argv, "--json")
        assert out.code == 0, out.err
        expected = {**json.loads(out.out), "bounds": {**LARGE, "truncated": []}}
        assert canonical(data) == canonical(expected), \
            f"brief {arguments}: the tool's answer is not tessr {' '.join(argv)} --json plus its bounds\n" \
            f"tool: {data['coverage']}\ncli:  {expected['coverage']}"
    assert isinstance(session.data("brief", {"address": "Ledger", "short": True})["coverage"]["case_variants"], int)
    refused = session.tool("brief", {"address": "Ledger", "short": "yes"})
    assert refused.get("isError") and "error[E-CLI-USAGE]: brief.short" in refused["content"][0]["text"], refused
    assert session.close() == 0


def test_ac78b_the_brief_tool_serves_a_table_row_once(world):
    """AC-78.b, the MCP clause: on the AC-78.b fixture, the `brief` tool answers each row's `node.text` and
    `node.table_header` equal to `tessr brief --json`'s, and no `node.fields`."""
    repo = row_table_repo(world, b"\n")
    declare_mcp(world, repo, **LARGE)
    session = Mcp(world, repo)
    for number, row in enumerate(ROW_TABLE_ROWS, start=1):
        served = session.data("brief", {"address": f"LEX-{number}"})["node"]
        cli = world.tessr(repo, "brief", f"LEX-{number}", "--json")
        assert cli.code == 0, cli.err
        node = json.loads(cli.out)["node"]
        assert node["table_header"] is not None, f"brief {row} --json carries no table header: {node}"
        assert (served["text"], served["table_header"]) == (node["text"], node["table_header"]), \
            f"the brief tool's row {row}: {served}\n--json: {node}"
        assert "fields" not in served, f"the brief tool still carries node.fields for {row}: {sorted(served)}"
    assert session.close() == 0


# -- AC-101: determinism -------------------------------------------------------------------------------------------

def scripted(session: Mcp) -> None:
    if session.era == MODERN:
        session.call("server/discover", {})
    session.call("tools/list", {})
    for name, arguments in tool_calls():
        session.tool(name, arguments)
    session.tool("resolve", {"address": "DEC-99"})
    session.tool("resolve", {"address": "DEC-2", "extra": 1})
    session.call("tools/call", {"name": "nothing", "arguments": {}})


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_ac101_a_session_is_deterministic(world, era):
    first, second = remote_pair(world)
    declare_mcp(world, first)
    world.git(first, "push", "-q", "origin", "main")
    world.git(second, "pull", "-q", "--ff-only")
    transcripts = []
    for repo, rebuild in ((first, False), (second, False), (second, True)):
        if rebuild:
            assert world.tessr(repo, "system", "index", "rebuild").code == 0
        session = Mcp(world, repo, era=era)
        scripted(session)
        assert session.close() == 0
        transcripts.append(b"".join(session.transcript))
    assert str(first).encode() not in transcripts[0] and str(second).encode() not in transcripts[1], \
        "a transcript holds an absolute path"
    assert transcripts[0] == transcripts[1], f"one {era} session in two clones at two paths wrote different bytes"
    assert transcripts[1] == transcripts[2], f"one {era} session wrote different bytes after the derived index was " \
                                             "deleted"
    expected_marker = b'"resultType":"complete"'
    assert (expected_marker in transcripts[0]) == (era == MODERN), f"resultType in the {era} transcript"


# -- G9: the door's call log ---------------------------------------------------------------------------------------

LOG_FIELDS = {"t_ns", "session", "era", "kind", "tool", "outcome", "bytes"}


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_g9_the_call_log_records_every_gated_request_and_changes_no_byte(world, era, tmp_path):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    transcripts = []
    log = tmp_path / "calls.jsonl"
    for env in ({}, {"TESSR_MCP_CALL_LOG": str(log)}):
        session = Mcp(world, repo, era=era, env=env)
        scripted(session)
        assert session.close() == 0
        transcripts.append(session.transcript)
    assert b"".join(transcripts[0]) == b"".join(transcripts[1]), f"the call log changed the {era} transcript"
    records = [json.loads(line) for line in log.read_bytes().splitlines()]
    replies = {json.loads(line)["id"]: len(line) for line in transcripts[1]}
    calls = [name for name, _ in tool_calls()] + ["resolve", "resolve", None]
    expected = [("list", None)] + [("call", name) for name in calls]
    found = [(record["kind"], record["tool"]) for record in records]
    assert found == expected, f"logged (kind, tool) in order:\n{found}\nexpected:\n{expected}"
    assert [record["bytes"] for record in records] == [replies[ident] for ident in range(2, 2 + len(records))], \
        f"logged sizes {[record['bytes'] for record in records]} against the replies' {replies}"
    assert all(set(record) == LOG_FIELDS for record in records), [sorted(record) for record in records]
    assert {record["era"] for record in records} == {era}, {record["era"] for record in records}
    assert len({record["session"] for record in records}) == 1, {record["session"] for record in records}
    times = [record["t_ns"] for record in records]
    assert times == sorted(times), f"timestamps out of order: {times}"
    outcomes = [record["outcome"] for record in records]
    assert outcomes[:-3] == ["ok"] * (len(records) - 3), outcomes
    assert outcomes[-3:] == ["E-RESOLVE-UNKNOWN", "E-CLI-USAGE", "jsonrpc:-32602"], outcomes[-3:]
    raw = log.read_bytes()
    for leaked in (b"DEC-2", b"Ledger", b"extra", b"nothing", str(repo).encode()):
        assert leaked not in raw, f"the call log holds {leaked!r}: an argument or an answer"


def test_g9_an_unopenable_call_log_refuses_the_launch(world, tmp_path):
    repo = brief_repo(world)
    target = tmp_path / "missing" / "calls.jsonl"
    proc = subprocess.run([sys.executable, "-m", "tessr", "system", "mcp", "--client", CLIENT], cwd=repo,
                          env={**world.env, "TESSR_MCP_CALL_LOG": str(target)}, input=b"", capture_output=True,
                          timeout=TIMEOUT)
    assert proc.returncode == 1 and proc.stdout == b"", (proc.returncode, proc.stdout, proc.stderr)
    assert b"error[E-MCP-LAUNCH]: TESSR_MCP_CALL_LOG" in proc.stderr, proc.stderr


# -- UGD-21: the coordinate of cites and citers ---------------------------------------------------------------

def test_cites_and_door_citers_carry_the_stamp_of_the_tree_they_read(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    head = world.git(repo, "rev-parse", "HEAD")
    session = Mcp(world, repo)
    clean = {"tree": "worktree", "head": head, "differ": 0, "digest": None}
    brief = session.data("brief", {"address": "DEC-2"})
    assert brief["coordinate"] == clean, brief["coordinate"]
    for name in ("cites", "citers"):
        assert session.data(name, {"address": "DEC-2"})["coordinate"] == clean, name
    stamps = []
    for edit in ("one edit\n", "another edit\n"):
        write_lf(repo / "README.md", text("README.md") + edit)
        brief = session.data("brief", {"address": "DEC-2"})["coordinate"]
        assert brief["differ"] == 1 and brief["digest"], brief
        for name in ("cites", "citers"):
            found = session.data(name, {"address": "DEC-2"})["coordinate"]
            assert found == brief, f"{name} after {edit!r}: {found}, the brief's stamp is {brief}"
        stamps.append(brief)
    assert stamps[0] != stamps[1], "two different trees printed one stamp"
    assert session.close() == 0
    status, lsp_citers = engine_post(world, repo, "POST", "/v1/citers", {"address": "DEC-2", "units": "utf-32"},
                                     door=False)
    assert status == 200 and json.loads(lsp_citers)["coordinate"] == head, \
        f"citers outside the MCP door keeps the default-branch commit (UGD-21): {lsp_citers[:200]!r}"
    status, cites = engine_post(world, repo, "POST", "/v1/cites", {"address": "DEC-2"}, door=False)
    assert status == 200 and json.loads(cites)["coordinate"] == stamps[1], \
        f"cites carries the stamp through every door: {cites[:200]!r}"


# -- AC-95 and AC-96, the door's half ------------------------------------------------------------------------------

def test_ac95_the_count_bound_through_the_door(world):
    files = {"docs/dec/DEC-1.md": "# DEC-1 — Target\n\nBody.\n",
             "notes.md": "".join(f"Line {index} cites DEC-1.\n" for index in range(1, 251))}
    repo = local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))
    declare_mcp(world, repo, max_results=100)
    status, unbounded = engine_post(world, repo, "POST", "/v1/citers", {"address": "DEC-1", "units": "utf-32"})
    full = json.loads(unbounded)["citers"]
    assert status == 200 and len(full) == 250, (status, len(full))
    session = Mcp(world, repo)
    first = session.data("citers", {"address": "DEC-1"})
    assert first["citers"] == full[:100], "the first page is the first 100 citers in canonical order"
    assert first["bounds"]["truncated"] == [{"field": "citers", "total": 250, "offset": 0, "returned": 100,
                                             "next_offset": 100}], first["bounds"]
    middle = session.data("citers", {"address": "DEC-1", "offset": 100})
    last = session.data("citers", {"address": "DEC-1", "offset": 200})
    assert len(last["citers"]) == 50, len(last["citers"])
    assert [record for record in last["bounds"]["truncated"] if record["field"] == "citers"] == [], last["bounds"]
    assert first["citers"] + middle["citers"] + last["citers"] == full, "offsets 0, 100, 200 read the unbounded list"
    assert session.close() == 0


def test_ac95_a_check_that_tells_many_files_is_read_page_by_page(world):
    letters = "abcdefghijklmnopqrstuvwxyz"
    told = [f"docs/dec/notes-{first}{second}.md" for first in letters for second in letters][:300]
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n", **dict.fromkeys(told, "# Notes\n")})
    declare_mcp(world, repo)
    session, read, offset = Mcp(world, repo), [], 0
    while offset is not None:
        found = session.data("check", {"offset": offset} if offset else {})
        assert found["exit"] == 0 and found["errors"] == []
        read += [each["path"] for each in found["unregistered"]]
        after = [record["next_offset"] for record in found["bounds"]["truncated"]]
        assert len(after) < 2 and all(each > offset for each in after), (offset, found["bounds"])
        offset = after[0] if after else None
    assert read == told
    assert session.close() == 0


NODE_LINE = ("address", "title", "registry", "registry_title", "path", "lines", "state")
"""The brief's node line, written here independently of the engine."""


def variants_250(world) -> Path:
    """The AC-78 fixture whose name `Ledger` has exactly 250 case variants."""
    repo = brief_repo(world, name="variants250")
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "Ledger", "tree": "worktree"}, door=False)
    already = len(json.loads(data)["coverage"]["case_variants"])
    write_lf(repo / "docs/variants.md",
             "".join(f"The ledger, line {index}.\n" for index in range(1, 250 - already + 1)))
    world.commit_all(repo, "250 case variants")
    return repo


def listed(full: dict, name: str, items) -> dict:
    """A brief read through `list`: the brief's coordinate, its node line and that one list."""
    return {"coordinate": full["coordinate"], "node": {key: full["node"][key] for key in NODE_LINE},
            "coverage": {name: items}}


def test_ac95_brief_reads_one_coverage_list_from_an_offset(world):
    """A name with 250 case variants at `max_results = 100`: the full brief keeps 100 under a Truncation record naming the
    field and its `next_offset`; `list` at offsets 0, 100 and 200 answers the coordinate, the node line and that list
    alone, and the 250 items read so equal the unbounded list."""
    repo = variants_250(world)
    declare_mcp(world, repo, max_results=100)
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "Ledger", "tree": "worktree"}, door=False)
    full = json.loads(data)
    variants = full["coverage"]["case_variants"]
    assert status == 200 and len(variants) == 250, (status, len(variants))
    session = Mcp(world, repo)
    whole = session.data("brief", {"address": "Ledger"})
    assert whole["coverage"]["case_variants"] == variants[:100], "the full brief keeps the first 100 case variants"
    assert {"field": "coverage.case_variants", "total": 250, "offset": 0, "returned": 100, "next_offset": 100} in \
        whole["bounds"]["truncated"], whole["bounds"]
    read = []
    for offset, kept, record in ((0, 100, 100), (100, 100, 200), (200, 50, None)):
        arguments = {"address": "Ledger", "list": "coverage.case_variants", **({"offset": offset} if offset else {})}
        page = session.data("brief", arguments)
        truncated = [] if record is None else [{"field": "coverage.case_variants", "total": 250, "offset": offset,
                                                "returned": kept, "next_offset": record}]
        expected = {**listed(full, "case_variants", variants[offset:offset + kept]),
                    "engine_version": full["engine_version"],
                    "bounds": {"max_results": 100, "max_bytes": 48000, "truncated": truncated}}
        assert canonical(page) == canonical(expected), f"offset {offset}:\n{page}\nexpected\n{expected}"
        read += page["coverage"]["case_variants"]
    assert read == variants, "offsets 0, 100, 200 read the unbounded list"
    assert session.close() == 0


def test_ac95_brief_reads_case_variants_and_equal_titles_the_same_way(world):
    repo = brief_repo(world, extended=True)
    declare_mcp(world, repo, **LARGE)
    session = Mcp(world, repo)
    for term in ("Ledger", "DEC-1"):
        status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": term, "tree": "worktree"}, door=False)
        full = json.loads(data)
        for name in ("case_variants", "equal_titles"):
            page = session.data("brief", {"address": term, "list": f"coverage.{name}"})
            expected = {**listed(full, name, full["coverage"][name]), "engine_version": full["engine_version"],
                        "bounds": {**LARGE, "truncated": []}}
            assert canonical(page) == canonical(expected), f"{term} {name}:\n{page}\nexpected\n{expected}"
            if (term, name) == ("Ledger", "equal_titles"):
                assert page["coverage"]["equal_titles"], "the extended fixture's Ledger has an equal title (NOTE-2)"
    full = json.loads(engine_post(world, repo, "POST", "/v1/brief", {"term": "Ledger", "tree": "worktree"},
                                  door=False)[1])
    unshort = session.data("brief", {"address": "Ledger", "list": "coverage.case_variants", "short": False})
    assert unshort["coverage"] == {"case_variants": full["coverage"]["case_variants"]}, "list with short false is the long brief's"
    for body, accepted in (({"short": False}, True), ({"short": True}, False), ({"offset": 0}, True)):
        status, data = engine_post(world, repo, "POST", "/v1/brief", {
            "term": "Ledger", "tree": "worktree", "list": "coverage.case_variants", "bounds": LARGE, **body}, door=False)
        answer = json.loads(data)
        if accepted:
            assert status == 200 and answer["coverage"] == {"case_variants": full["coverage"]["case_variants"]}, (body, answer)
        else:
            assert status == 422 and (answer["error"]["code"], answer["error"]["location"]) == ("E-CLI-USAGE", "list"), \
                (body, answer)
    assert session.close() == 0


@pytest.mark.parametrize("arguments, location", [
    ({"address": "Ledger", "offset": 0}, "brief.offset"),
    ({"address": "Ledger", "list": "coverage.case_variants", "short": True}, "brief.list"),
    ({"address": "Ledger", "list": "coverage.case_variants", "short": True, "offset": 100}, "brief.list")],
    ids=["offset without list", "list with short", "list with short and offset"])
def test_ac95_brief_refuses_offset_without_list_and_list_with_short_before_the_engine(tmp_path, arguments, location):
    """In process, the door's admission replaced by one that fails the test: the call is a tool result with `isError`
    and `E-CLI-USAGE` at the argument, and nothing reaches the engine."""
    from tessr.doors.mcp import Server

    server = Server(io.BytesIO(), io.BytesIO(), tmp_path, CLIENT)

    def admit(*_args):
        raise AssertionError(f"brief {arguments} reached the engine")

    server._admit = admit
    result, ending = server._call({"name": "brief", "arguments": arguments})
    assert result.get("isError") is True and not ending, result
    assert result["content"][0]["text"].startswith(f"tessr: error[E-CLI-USAGE]: {location}: "), result


def test_ac169_list_and_kinds_through_the_door(world):
    """AC-169's door half: `list` and `kinds` answer the engine's responses, `list` cut by count at `offset` with its
    truncation record, and neither writes anything. The snapshot follows the copied fixture's first command, which
    draws its own clone id (ADR-3.2)."""
    repo = keyed_repo(world)
    declare_mcp(world, repo, max_results=2)
    assert world.tessr(repo, "status").code == 0
    before = snapshot(world, repo)
    status, unbounded = engine_post(world, repo, "POST", "/v1/list", {"registry": "lexicon", "tree": "worktree"})
    full = json.loads(unbounded)["entries"]
    assert status == 200 and [entry["address"] for entry in full] == ["LEX-1", "LEX-2", "LEX-3"], unbounded
    session = Mcp(world, repo)
    first = session.data("list", {"registry": "lexicon"})
    assert first["entries"] == full[:2], first
    assert first["bounds"]["truncated"] == [{"field": "entries", "total": 3, "offset": 0, "returned": 2,
                                             "next_offset": 2}], first["bounds"]
    rest = session.data("list", {"registry": "lexicon", "offset": 2})
    assert (rest["entries"], rest["bounds"]["truncated"]) == (full[2:], []), rest
    kinds = session.data("kinds", {})
    assert [item["registry"] for item in kinds["registries"]] == ["dec", "design-notes", "lexicon"], kinds
    assert kinds["bounds"] == {"max_results": 2, "max_bytes": 48000, "truncated": []}, kinds["bounds"]
    refused = session.tool("list", {"registry": "nope"})
    assert refused.get("isError") and "E-MINT-REGISTRY" in refused["content"][0]["text"], refused
    assert session.close() == 0
    assert snapshot(world, repo) == before, "a list or kinds call wrote"


MINTED = ("Counter", "Remote", "Mint", "Tree", "Index", "Hook", "Door", "Bound")
"""The names minted after the brief fixture's three, so the lexicon holds LEX-1 to LEX-11."""


def test_ac169_the_door_lists_past_nine_in_numeric_order_cut_at_nine(world):
    """Past nine entries, through the door: LEX-10 and LEX-11 follow LEX-9 (an order by text puts them after LEX-1),
    and a cut at nine results leaves exactly those two for `offset` 9. The expected rows are written here, not read
    from the engine."""
    repo = keyed_repo(world)
    for term in MINTED:
        minted = world.tessr(repo, "mint", "lexicon", term, "--json")
        assert minted.code == 0, minted.out + minted.err
    declare_mcp(world, repo, max_results=9)
    expected = [{"address": f"LEX-{number}", "title": title, "state": "bound", "path": "docs/lexicon.md",
                 "line": number + 8} for number, title in enumerate(("Engine", "Allocator", "Ledger", *MINTED), start=1)]
    assert len(expected) == 11, "the lexicon holds eleven entries"
    session = Mcp(world, repo)
    first = session.data("list", {"registry": "lexicon"})
    assert first["entries"] == expected[:9], json.dumps(first["entries"], indent=1)
    assert first["bounds"]["truncated"] == [{"field": "entries", "total": 11, "offset": 0, "returned": 9,
                                             "next_offset": 9}], first["bounds"]
    rest = session.data("list", {"registry": "lexicon", "offset": first["bounds"]["truncated"][0]["next_offset"]})
    assert (rest["entries"], rest["bounds"]["truncated"]) == (expected[9:], []), rest
    assert session.close() == 0


def citing_repo(world) -> Path:
    """DEC-1 cited by 250 lines and citing 152 addresses, 150 of them unknown, so that every bounded list is long."""
    target = ("# DEC-1 — Target\n\nIt follows DEC-2 and DEC-3.\n\n"
              + "".join(f"Also DEC-{number}.\n" for number in range(100, 250)) + "Again DEC-2.\n")
    files = {"docs/dec/DEC-1.md": target, "docs/dec/DEC-2.md": "# DEC-2 — Second\n\nSee DEC-1.\n",
             "docs/dec/DEC-3.md": "# DEC-3 — Third\n\nBody.\n",
             "notes.md": "".join(f"Line {index} cites DEC-1.\n" for index in range(1, 251))}
    return local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))


def long_text_repo(world) -> Path:
    lines = ["# DEC-1 — Long\n", "\n", "It follows DEC-2.\n", "\n"]
    filler = 0
    while sum(len(line.encode("utf-8")) for line in lines) < 300 * 1024:
        filler += 1
        lines.append(f"Line {filler:05d} of a long decision, with some prose to fill it — é.\n")
    files = {"docs/dec/DEC-1.md": "".join(lines), "docs/dec/DEC-2.md": "# DEC-2 — Short\n\nSee DEC-1.\n",
             "notes.md": "Cites DEC-1.\n"}
    return local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",),
                           name="long")


def variants_repo(world) -> Path:
    repo = brief_repo(world, name="variants")
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "Ledger", "tree": "worktree"}, door=False)
    already = len(json.loads(data)["coverage"]["case_variants"])
    write_lf(repo / "docs/variants.md", "".join(f"The ledger, line {index}.\n" for index in range(1, 1200 - already + 1)))
    world.commit_all(repo, "many case variants")
    return repo


FIXTURES = {
    "ac78": (lambda world: brief_repo(world), ["DEC-1", "DEC-2", "DEC-2.d4", "NOTE-1", "NOTE-1.2", "LEX-3"],
             ["Ledger"]),
    "ac78-extended": (lambda world: brief_repo(world, extended=True), ["DEC-1", "DEC-3", "DEC-4", "NOTE-2", "LEX-3"],
                      ["Ledger", "Engine"]),
    "citations": (token_repo, ["DEC-1", "DEC-11", "DEC-1.context"], []),
    "citing": (citing_repo, ["DEC-1", "DEC-2", "DEC-3"], []),
    "long-text": (long_text_repo, ["DEC-1", "DEC-2"], []),
    "variants": (variants_repo, ["LEX-3", "DEC-1"], ["Ledger"]),
}


@pytest.mark.parametrize("fixture", sorted(FIXTURES))
def test_ac96_every_tool_answers_within_the_bound(world, fixture):
    """For every tool, on every fixture of AC-96, at each of the three byte bounds: the text item less its stamp is at
    most `max_bytes` bytes (ADR-12.2) and names that bound, or the call is refused `E-MCP-BOUND`. That the item is the
    engine's own bytes is AC-94's (`test_ac94_the_engines_answer_verbatim`)."""
    build, addresses, terms = FIXTURES[fixture]
    repo = build(world)
    calls = [(name, {"address": address}) for address in addresses for name in ("resolve", "cites", "citers")]
    calls += [("brief", {"address": term}) for term in addresses + terms]
    calls += [("check", {}), ("check", {"tree": "default"}), ("check", {"changed": True})]
    for max_bytes in SIZES:
        declare_mcp(world, repo, max_bytes=max_bytes)
        session = Mcp(world, repo)
        for name, arguments in calls:
            result = session.tool(name, arguments)
            item = result["content"][0]["text"]
            if result.get("isError"):
                assert "error[E-MCP-BOUND]" in item, f"{fixture} {name} {arguments} at {max_bytes}: {item}"
                continue
            size = counted(json.loads(item))
            assert size <= max_bytes, \
                f"{fixture} {name} {arguments}: {size} bytes less the stamp, over the bound {max_bytes}"
            assert json.loads(item)["bounds"]["max_bytes"] == max_bytes
        assert session.close() == 0


def test_ac96_a_long_text_is_cut_after_a_whole_line(world):
    repo = long_text_repo(world)
    declare_mcp(world, repo, max_bytes=65536)
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "DEC-1", "tree": "worktree"}, door=False)
    full = json.loads(data)
    total = len(full["node"]["text"].encode("utf-8"))
    assert total >= 300 * 1024, total
    session = Mcp(world, repo)
    result = session.tool("brief", {"address": "DEC-1"})
    item = result["content"][0]["text"].encode("utf-8")
    found = json.loads(item)
    assert counted(found) <= 65536, counted(found)
    assert found["cites"] == full["cites"] and found["cited_by"] == full["cited_by"], "the neighbours are whole"
    kept = found["node"]["text"]
    assert kept and kept.endswith("\n") and full["node"]["text"].startswith(kept), "cut after a whole line"
    assert found["bounds"]["truncated"] == [{"field": "node.text", "total_bytes": total,
                                             "returned_bytes": len(kept.encode("utf-8"))}], found["bounds"]
    following = full["node"]["text"][len(kept):].split("\n", 1)[0] + "\n"
    longer = copy.deepcopy(found)
    longer["node"]["text"] = kept + following
    longer["bounds"]["truncated"][0]["returned_bytes"] += len(following.encode("utf-8"))
    assert counted(longer) > 65536, "the greedy fill: adding the next line exceeds the bound"
    assert session.close() == 0


def test_ac96_case_variants_are_cut_and_recorded(world):
    repo = variants_repo(world)
    declare_mcp(world, repo, max_results=1000, max_bytes=16384)
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "Ledger", "tree": "worktree"}, door=False)
    full = json.loads(data)
    assert len(full["coverage"]["case_variants"]) == 1200, len(full["coverage"]["case_variants"])
    session = Mcp(world, repo)
    item = session.tool("brief", {"address": "Ledger"})["content"][0]["text"].encode("utf-8")
    found = json.loads(item)
    kept = found["coverage"]["case_variants"]
    assert counted(found) <= 16384 and 0 < len(kept) < 1200, (counted(found), len(kept))
    assert kept == full["coverage"]["case_variants"][:len(kept)], "the kept case variants are a prefix"
    assert found["bounds"]["truncated"] == [{"field": "coverage.case_variants", "total": 1200, "offset": 0,
                                             "returned": len(kept), "next_offset": len(kept)}], found["bounds"]
    longer = copy.deepcopy(found)
    longer["coverage"]["case_variants"] = full["coverage"]["case_variants"][:len(kept) + 1]
    longer["bounds"]["truncated"][0].update(returned=len(kept) + 1, next_offset=len(kept) + 1)
    assert counted(longer) > 16384, "the greedy fill: adding the next case variant exceeds the bound"
    assert session.close() == 0


def test_ac96_a_row_over_the_bound_is_refused_naming_its_size(world):
    repo = brief_repo(world)
    meaning = "A definition " + "that runs on " * 383 + "and ends."
    write_lf(repo / "docs/lexicon.md", text("docs/lexicon.md") + f"| Wide | {meaning} |\n")
    world.commit_all(repo, "a wide row")
    assert world.tessr(repo, "adopt", "docs/lexicon.md", "--json").code == 0
    declare_mcp(world, repo, max_bytes=4096)
    session = Mcp(world, repo)
    result = session.tool("brief", {"address": "Wide"})
    assert result.get("isError") is True, result
    status, direct = engine_post(world, repo, "POST", "/v1/brief",
                                 {"term": "Wide", "tree": "worktree", "bounds": {"max_results": 100, "max_bytes": 4096}})
    error = json.loads(direct)["error"]
    assert status == 422 and error["code"] == "E-MCP-BOUND", (status, error)
    assert result["content"][0]["text"] == rendered(error), result["content"][0]["text"]
    assert error["found"].endswith(" bytes") and int(error["found"].split()[0]) > 4096, error
    assert session.close() == 0


# -- AC-98: the allowlist ------------------------------------------------------------------------------------------

def refused_initialize(world, repo: Path, client: str, info: str | None = None) -> dict:
    session = Mcp(world, repo, client=client, info=info)
    response = session.initialized
    assert "error" in response, f"client {client!r} was admitted: {response}"
    assert session.proc.wait(timeout=TIMEOUT) == 1, "a refused admission exits 1"
    assert len(session.transcript) == 1, f"the server answered more than initialize: {session.transcript}"
    session.proc.stdin.close()
    return response["error"]


def test_in_a_clone_of_a_remote_the_refused_client_is_told_to_fetch_after_its_step(world):
    """ADR-26.2.24.7: with a remote, the allowlist lands on the default branch and reaches this clone by a fetch, so
    the `next:` ends on that command after `: `, never after a comma: `…, then fetch it: git fetch`."""
    _, clone = remote_pair(world)
    error = refused_initialize(world, clone, CLIENT)["data"]["error"]
    assert (error["code"], error["next"]) == (
        "E-MCP-CLIENT", f'add an [mcp] table with clients = ["{CLIENT}"] to .tessera/registries.toml on the default '
                        "branch, then fetch it: git fetch"), error


def test_ac98_the_allowlist(world):
    repo = brief_repo(world)
    error = refused_initialize(world, repo, CLIENT)
    assert error["data"]["error"]["code"] == "E-MCP-CLIENT", error
    assert error["data"]["error"]["found"] == "no [mcp] table" and "error[E-MCP-CLIENT]" in error["message"], error
    assert error["data"]["error"]["location"] == ".tessera/registries.toml#mcp.clients", error
    assert error["data"]["error"]["next"] == (f'add an [mcp] table with clients = ["{CLIENT}"] to '
                                             ".tessera/registries.toml on the default branch"), error

    declare_mcp(world, repo)
    served = Mcp(world, repo)
    assert "result" in served.initialized and served.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    assert served.close() == 0

    error = refused_initialize(world, repo, "other")
    diagnostic = error["data"]["error"]
    assert diagnostic["code"] == "E-MCP-CLIENT" and \
        diagnostic["location"] == ".tessera/registries.toml#mcp.clients", error
    assert diagnostic["expected"] == f"one of {CLIENT}" and diagnostic["found"] == "other", diagnostic
    assert diagnostic["next"] == 'add "other" to [mcp] clients in .tessera/registries.toml on the default branch', \
        diagnostic
    assert error["message"] == refused_start(diagnostic), error["message"]
    assert refused_initialize(world, repo, "Claude-Code")["data"]["error"]["code"] == "E-MCP-CLIENT", \
        "the name is matched exactly, case included"

    declare_mcp(world, repo, clients=(CLIENT, "other"), commit=False)
    assert refused_initialize(world, repo, "other")["data"]["error"]["code"] == "E-MCP-CLIENT", \
        "a name added only in the working tree is refused"
    world.git(repo, "checkout", "-q", "-b", "feature")
    world.commit_all(repo, "other, on a feature branch")
    assert refused_initialize(world, repo, "other")["data"]["error"]["code"] == "E-MCP-CLIENT", \
        "a name added only on a feature branch is refused"


def test_ac98_the_name_is_the_launch_argument_never_client_info(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    served = Mcp(world, repo, client=CLIENT, info="other")
    assert "result" in served.initialized, served.initialized
    assert served.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    assert served.close() == 0
    error = refused_initialize(world, repo, "other", info=CLIENT)
    assert error["data"]["error"]["code"] == "E-MCP-CLIENT" and error["data"]["error"]["found"] == "other", error


LAUNCH_NEXT = ("to launch it as .claude/plugins/tessera/.claude-plugin/plugin.json declares, a file this writes: tessr "
               "setup agents; to launch it by hand: tessr system mcp --client <name>")


@pytest.mark.parametrize("launch", [[], ["--client", "a b"], ["--client", ""], ["--client", "x" * 65]],
                         ids=["no-client", "space", "empty", "too-long"])
@pytest.mark.parametrize("terminal", [False, pytest.param(True, marks=pytest.mark.skipif(
    os.name == "nt", reason="no pseudo-terminal on Windows"))], ids=["pipe", "terminal"])
def test_ac98_a_door_launched_without_a_valid_name_refuses_at_launch(world, launch, terminal):
    """On a pipe, the refused launch answers `server/discover` and then `initialize` each with `-32000`, its code and
    `next:` first, and exits 1 after the `initialize`; on a terminal it exits 1 before reading its input (ADR-12.2).
    Either way its standard error holds the refusal as its log writes it."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    keyboard, typed = os.openpty() if terminal else (None, None)
    proc = subprocess.Popen([INTERPRETER, "-m", "tessr", "system", "mcp", *launch], cwd=repo,
                            env={**world.env, **INTERPRETER_ENV},
                            stdin=typed if terminal else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        if terminal:
            os.close(typed)
        else:
            requests = [{"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": MODERN_META}},
                        {"jsonrpc": "2.0", "id": 2, "method": "initialize",
                         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                                    "clientInfo": {"name": CLIENT, "version": "1.0"}}}]
            proc.stdin.write(b"".join(json.dumps(request).encode("utf-8") + b"\n" for request in requests))
            proc.stdin.flush()
        code = proc.wait(timeout=TIMEOUT)
    finally:
        if terminal:
            os.close(keyboard)
        else:
            proc.stdin.close()
    out = within(proc.stdout.read, "output of the refused door")
    err = within(proc.stderr.read, "error stream of the refused door").decode("utf-8")
    proc.stdout.close()
    proc.stderr.close()
    assert code == 1, f"exit {code}, stderr {err!r}"
    if terminal:
        assert out == b"", f"a refused launch on a terminal reads no input and writes nothing: {out!r}"
    else:
        answers = [json.loads(line) for line in out.splitlines()]
        assert [answer["id"] for answer in answers] == [1, 2], f"server/discover then initialize answered: {out!r}"
        for answer in answers:
            assert "result" not in answer and answer["error"]["code"] == -32000, answer
            assert answer["error"]["message"].startswith(f"tessr: error[E-MCP-LAUNCH] next: {LAUNCH_NEXT} ("), \
                answer["error"]["message"]
            assert answer["error"]["data"]["error"]["code"] == "E-MCP-LAUNCH", answer
            assert answer["error"]["message"] == refused_start(answer["error"]["data"]["error"]), answer
    prefix = re.compile(rf"\d{{4}}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{{3}}Z tessr mcp {proc.pid}: ")
    lines = err.splitlines()
    assert len(lines) == 2 and all(prefix.match(line) for line in lines), \
        f"the refusal is the door's error, each line as its log writes it (UGD-6): {err}"
    lines = [prefix.sub("", line, count=1) for line in lines]
    assert lines[0].startswith("error tessr: error[E-MCP-LAUNCH]: tessr system mcp --client: "), err
    assert lines[1] == f"  next: {LAUNCH_NEXT}", err


def test_ac98_the_kill_switch_takes_no_client_name(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    refused = world.tessr(repo, "system", "mcp", "close", "--client", CLIENT)
    assert refused.code == 1 and "error[E-CLI-USAGE]: tessr system mcp close: " in refused.err, refused
    assert world.tessr(repo, "system", "mcp", "status").out == "open\n", "a refused close still closed the door"


def test_ac98_a_name_removed_on_the_default_branch_ends_open_sessions(world):
    first, second = remote_pair(world)
    declare_mcp(world, first)
    world.git(first, "push", "-q", "origin", "main")
    world.git(second, "pull", "-q", "--ff-only")
    session = Mcp(world, second)
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    declare_mcp(world, first, clients=())
    world.git(first, "push", "-q", "origin", "main")
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2", \
        "the removal takes effect once the clone has fetched, not before"
    world.git(second, "fetch", "-q", "origin")
    result = session.tool("resolve", {"address": "DEC-2"})
    assert result.get("isError") is True and "error[E-MCP-CLIENT]" in result["content"][0]["text"], result
    assert session.proc.wait(timeout=TIMEOUT) == 0, "the withdrawn client's session ends"
    assert exit_event(second, session).startswith("exit 0, the client removed; "), exit_event(second, session)


def test_ac98_a_modern_session_is_admitted_on_the_launch_name(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    with_info = {**MODERN_META, "io.modelcontextprotocol/clientInfo": {"name": "other", "version": "1.0"}}
    session = Mcp(world, repo, era=MODERN)
    assert session.call("tools/list", {}, meta=with_info)["result"]["resultType"] == "complete"
    assert session.call("tools/call", {"name": "resolve", "arguments": {"address": "DEC-2"}}, meta=with_info)[
        "result"].get("isError") is None, "admitted on the launch name, whatever clientInfo says"
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2", "admitted without clientInfo"
    assert session.close() == 0

    claimed = {**MODERN_META, "io.modelcontextprotocol/clientInfo": {"name": CLIENT, "version": "1.0"}}
    listing = Mcp(world, repo, client="other", era=MODERN)
    discovered = listing.call("server/discover", {}, meta=claimed)
    for error in (discovered.get("error"), listing.call("tools/list", {}, meta=claimed).get("error")):
        assert error is not None and error["code"] == -32000, f"a start refused by a name not in clients: {error}"
        assert error["data"]["error"]["code"] == "E-MCP-CLIENT" and error["data"]["error"]["found"] == "other", error
        assert error["message"] == refused_start(error["data"]["error"]), error["message"]
    assert listing.proc.wait(timeout=TIMEOUT) == 1, "a start refused at server/discover exits 1 after its tools/list"

    calling = Mcp(world, repo, client="other", era=MODERN)
    result = calling.tool("resolve", {"address": "DEC-2"})
    assert result.get("isError") is True and "error[E-MCP-CLIENT]" in result["content"][0]["text"], result
    assert result["resultType"] == "complete", result
    assert calling.proc.wait(timeout=TIMEOUT) == 0


# -- AC-99: the kill switch ----------------------------------------------------------------------------------------

def test_ac99_a_call_the_open_door_would_refuse_answers_that_the_door_is_closed(world):
    # refs: AC-99
    """Once the switch is thrown the next tool call says so, a question about an absent entry too: its own refusal
    would tell the closed door's caller which entries the clone holds."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    asked = session.tool("resolve", {"address": "DEC-99"})
    assert asked.get("isError") is True and "E-MCP-CLOSED" not in asked["content"][0]["text"], asked
    assert world.tessr(repo, "system", "mcp", "close").out == "closed\n"
    result = session.tool("resolve", {"address": "DEC-99"})
    assert result.get("isError") is True and "error[E-MCP-CLOSED]" in result["content"][0]["text"], result
    assert session.proc.wait(timeout=TIMEOUT) == 0


def test_ac99_the_kill_switch(world, monkeypatch):
    repo = by_name_alone(world, brief_repo(world))
    declare_mcp(world, repo)
    engine = _Recording(world, repo, monkeypatch)
    pid = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    try:
        assert world.tessr(repo, "system", "mcp", "status").out == "open\n"
        sessions = [Mcp(world, repo), Mcp(world, repo), Mcp(world, repo)]
        editor = LspSession(world, repo)
        for session in sessions:
            assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
        held = sessions[2]
        engine.hold = True
        answer: list = []
        caller = threading.Thread(target=lambda: answer.append(held.tool("cites", {"address": "DEC-2"})), daemon=True)
        caller.start()
        assert engine.entered.wait(TIMEOUT), "the held cites request never reached the engine"
        closed = world.tessr(repo, "system", "mcp", "close")
        assert (closed.code, closed.out) == (0, "closed\n"), (closed.code, closed.out, closed.err)
        engine.release.set()
        caller.join(TIMEOUT)
        assert answer and answer[0].get("isError") is True, answer
        assert "error[E-MCP-CLOSED]" in answer[0]["content"][0]["text"], answer[0]
        for session in sessions[:2]:
            result = session.tool("brief", {"address": "Ledger"})
            replied = time.monotonic()
            assert result.get("isError") is True and "error[E-MCP-CLOSED]" in result["content"][0]["text"], result
            assert session.proc.wait(timeout=TIMEOUT) == 0
            assert session.ended.wait(TIMEOUT), f"the server's output had not ended {TIMEOUT} s after its exit"
            assert session.ended_at - replied < 1.0, f"the server ended {session.ended_at - replied:.3f} s after"
            assert exit_event(repo, session).startswith("exit 0, the door closed; "), exit_event(repo, session)
        assert held.proc.wait(timeout=TIMEOUT) == 0
        assert world.tessr(repo, "brief", "Ledger").code == 0
        assert world.tessr(repo, "check").code == 0
        hover = editor.request("textDocument/hover", editor.at("README.md", 2, 5))
        assert hover is not None and hover["contents"]["value"].startswith("**Ledger**"), hover
        assert json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"] == pid, \
            "the same engine served the CLI and the editor"
        assert world.tessr(repo, "system", "mcp", "status").out == "closed\n"
        editor.close()
    finally:
        engine.stop(world, repo)
    assert world.tessr(repo, "system", "mcp", "status").out == "closed\n", "a closed door stays closed across a restart"
    restarted = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    assert restarted != pid, "the engine did not restart"
    error = refused_initialize(world, repo, CLIENT)
    assert error["data"]["error"]["code"] == "E-MCP-CLOSED", error
    opened = world.tessr(repo, "system", "mcp", "open")
    assert (opened.code, opened.out) == (0, "open\n"), opened.err
    session = Mcp(world, repo)
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    assert session.close() == 0


def test_ac99_a_door_of_another_build_replaces_the_engine_and_keeps_the_kill_switch(world):
    """UGD-6, item 8: the build handshake's `shutdown` carries no door header, so the read-only rule does not
    refuse it, the door is served by an engine of its own build, and a closed door survives the restart."""
    builds = build_environments(world)
    repo = brief_repo(world)
    declare_mcp(world, repo)
    engine_json = repo / ".git/tessera/engine.json"
    assert world.tessr(repo, "status", env=builds["a"]).code == 0
    first = json.loads(engine_json.read_text("utf-8"))
    assert first["build"] == build_of(world, builds["a"]), first
    session = Mcp(world, repo, env=builds["b"])
    assert "result" in session.initialized, session.initialized
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    assert session.close() == 0
    served = json.loads(engine_json.read_text("utf-8"))
    assert served["build"] == build_of(world, builds["b"]), f"the door of build b was served by {served}"
    assert served["pid"] != first["pid"], f"build a's engine {first['pid']} still serves: {served}"
    assert world.tessr(repo, "status", env=builds["a"]).code == 0
    closed = world.tessr(repo, "system", "mcp", "close", env=builds["a"])
    assert (closed.code, closed.out) == (0, "closed\n"), closed.err
    second = json.loads(engine_json.read_text("utf-8"))
    refused = Mcp(world, repo, env=builds["b"])
    assert refused.proc.wait(timeout=TIMEOUT) == 1, "a door started while closed exits 1"
    error = refused.initialized["error"]["data"]["error"]
    assert error["code"] == "E-MCP-CLOSED", f"expected E-MCP-CLOSED after the restart, found {error}"
    restarted = json.loads(engine_json.read_text("utf-8"))
    assert restarted["build"] == build_of(world, builds["b"]) and restarted["pid"] != second["pid"], (second, restarted)


def test_ac99_the_kill_switch_in_a_modern_session(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    calling, listing = Mcp(world, repo, era=MODERN), Mcp(world, repo, era=MODERN)
    for session in (calling, listing):
        assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2"
    closed = world.tessr(repo, "system", "mcp", "close")
    assert (closed.code, closed.out) == (0, "closed\n"), closed.err
    result = calling.tool("brief", {"address": "Ledger"})
    replied = time.monotonic()
    assert result.get("isError") is True and "error[E-MCP-CLOSED]" in result["content"][0]["text"], result
    assert result["resultType"] == "complete", result
    assert calling.proc.wait(timeout=TIMEOUT) == 0
    assert calling.ended.wait(TIMEOUT), f"the server's output had not ended {TIMEOUT} s after its exit"
    assert calling.ended_at - replied < 1.0, f"the server ended {calling.ended_at - replied:.3f} s after"
    error = listing.call("tools/list", {}).get("error")
    assert error is not None and error["code"] == -31000, f"tools/list at a closed door: {error}"
    assert error["data"]["error"]["code"] == "E-MCP-CLOSED" and error["message"] == rendered(error["data"]["error"])
    assert listing.proc.wait(timeout=TIMEOUT) == 0

    for first in ("tools/list", "tools/call"):
        started = Mcp(world, repo, era=MODERN)
        discovered = started.call("server/discover", {})
        params = {} if first == "tools/list" else {"name": "resolve", "arguments": {"address": "DEC-2"}}
        for error in (discovered.get("error"), started.call(first, params).get("error")):
            assert error is not None and error["code"] == -32000, f"a modern door started while closed: {error}"
            assert error["data"]["error"]["code"] == "E-MCP-CLOSED", error
        assert started.proc.wait(timeout=TIMEOUT) == 1, f"a modern door started while closed exits 1 at its {first}"
        assert len(started.transcript) == 2 and not any(b'"tools"' in line for line in started.transcript), \
            started.transcript
    error = refused_initialize(world, repo, CLIENT)
    assert error["data"]["error"]["code"] == "E-MCP-CLOSED", "the legacy refused initialize keeps exit 1"


# -- AC-100: read-only ---------------------------------------------------------------------------------------------

def test_ac100_read_only(world):
    """Every row of the endpoint table, in its order: those AC-100 does not name, sent with the MCP door's headers and
    the body `{}`, a path the engine does not serve, and a served path under a method its row does not declare, are
    each refused `E-MCP-READONLY`; each row it names is answered, never refused so. Nothing changes and the engine,
    sent `shutdown` among them, still runs."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    assert world.tessr(repo, "status").code == 0
    before = snapshot(world, repo)
    refused = [(row.method, row.path) for row in ENDPOINTS if (row.method, row.path) not in MCP_ROWS]
    assert len(refused) == len(ENDPOINTS) - len(MCP_ROWS), "every row AC-100 names is a row of the table"
    for method, path in [*refused, UNSERVED, WRONG_METHOD["mcp"]]:
        status, data = engine_post(world, repo, method, path, {})
        error = json.loads(data).get("error", {})
        assert (status, error.get("code")) == (422, "E-MCP-READONLY"), f"{method} {path}: {status} {data[:300]!r}"
    for method, path in MCP_ROWS:
        status, data = engine_post(world, repo, method, path, {})
        assert json.loads(data).get("error", {}).get("code") != "E-MCP-READONLY", f"{method} {path}: {data[:300]!r}"
    assert snapshot(world, repo) == before, "a refused request changed the tree, the index, a ref or the runtime state"
    assert Client(repo).engine_running(), "the MCP door's shutdown was not refused"
    session = Mcp(world, repo)
    scripted(session)
    assert session.close() == 0
    assert snapshot(world, repo) == before, "a session calling every tool changed the tree, the index, a ref or the " \
                                            "runtime state"


# -- AC-102: errors ------------------------------------------------------------------------------------------------

def test_ac102_errors(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    result = session.tool("resolve", {"address": "DEC-99"})
    assert result.get("isError") is True, result
    status, direct = engine_post(world, repo, "POST", "/v1/resolve",
                                 {"address": "DEC-99", "tree": "worktree",
                                  "bounds": {"max_results": 100, "max_bytes": 48000}})
    error = json.loads(direct)["error"]
    assert status == 422 and error["code"] == "E-RESOLVE-UNKNOWN", error
    assert result["content"][0]["text"] == rendered(error), result["content"][0]["text"]
    lines = result["content"][0]["text"].split("\n")
    assert len(lines) == 2 and lines[0].startswith("tessr: error[E-RESOLVE-UNKNOWN]: ") and \
        lines[1].startswith("  next: "), lines
    assert session.call("tools/call", {"name": "nothing", "arguments": {}})["error"]["code"] == -32602, \
        "an unknown tool is a protocol error"
    assert session.close() == 0


SCHEMA_FAILURES = [
    ({"name": "resolve", "arguments": {}}, "resolve.address",
     "tessr: error[E-CLI-USAGE]: resolve.address: the tool input fails its schema; expected a non-empty string "
     "(required), found nothing.\n  next: call resolve with address, a registry address, <PREFIX>-<n> or <PREFIX>-<n>.<section>"),
    ({"name": "resolve", "arguments": {"address": "DEC-2", "extra": 1}}, "resolve.extra",
     "tessr: error[E-CLI-USAGE]: resolve.extra: the tool input fails its schema; expected one of address, tree, "
     "found an unknown argument.\n  next: call resolve with its declared arguments only"),
    ({"name": "cites", "arguments": {"address": "DEC-2", "offset": -1}}, "cites.offset",
     "tessr: error[E-CLI-USAGE]: cites.offset: the tool input fails its schema; expected an integer >= 0, found -1."
     "\n  next: call cites with offset, the position of the first list item to return; a truncation record's "
     "next_offset"),
    ({"name": "check", "arguments": {"changed": "yes"}}, "check.changed",
     'tessr: error[E-CLI-USAGE]: check.changed: the tool input fails its schema; expected a boolean, found "yes".'
     "\n  next: call check with changed, judge only what a change relative to HEAD can affect"),
    ({"name": "brief", "arguments": {"address": ""}}, "brief.address",
     'tessr: error[E-CLI-USAGE]: brief.address: the tool input fails its schema; expected a non-empty string, found "".'
     "\n  next: call brief with address, a registry address, <PREFIX>-<n> or <PREFIX>-<n>.<section>, or a declared "
     "name"),
    ({"name": "brief", "arguments": {"term": "SPEC-1"}}, "brief.term",
     "tessr: error[E-CLI-USAGE]: brief.term: the tool input fails its schema; expected one of address, list, offset, "
     "short, tree, found an unknown argument.\n  next: call brief with its declared arguments only"),
    ({"name": "brief", "arguments": {"address": "Ledger", "offset": 100}}, "brief.offset",
     "tessr: error[E-CLI-USAGE]: brief.offset: offset reads the one list that list names; expected offset "
     "together with list, found offset without list.\n  next: call brief with list, one of "
     "coverage.case_variants, coverage.equal_titles, cites, cited_by, outside_policy, across.citers, "
     "across.bindings, or without offset"),
    ({"name": "brief", "arguments": {"address": "Ledger", "list": "coverage.case_variants", "short": True}}, "brief.list",
     "tessr: error[E-CLI-USAGE]: brief.list: list reads one list of the long brief; expected list without "
     "short, found list with short.\n  next: call brief with list and without short"),
    ({"name": "brief", "arguments": {"address": "Ledger", "list": "citers"}}, "brief.list",
     "tessr: error[E-CLI-USAGE]: brief.list: the tool input fails its schema; expected one of "
     'coverage.case_variants, coverage.equal_titles, cites, cited_by, outside_policy, across.citers, '
     'across.bindings, found "citers".\n  next: call brief with list, one list of the long brief, read alone from '
     "offset: a coverage list, or cites, cited_by or outside_policy, each citer carrying the address it cites "
     "(cited), or a list of across, what other parts of a merged knowledge base add; a truncation record's field"),
    ({"name": "check", "arguments": []}, "check",
     "tessr: error[E-CLI-USAGE]: check: the tool input fails its schema; expected an object of arguments, found []."
     "\n  next: call check with an object of its declared arguments"),
]


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_ac102_schema_failures_are_tool_errors_naming_the_property(world, era):
    """UGD-6: input failing a tool's schema is a tool execution error in both eras, as `2025-11-25` and the
    current revision classify it; an unknown tool stays a protocol error."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo, era=era)
    for params, location, expected in SCHEMA_FAILURES:
        response = session.call("tools/call", params)
        assert "result" in response, f"{params}: {response}"
        result = response["result"]
        assert result.get("isError") is True and len(result["content"]) == 1, (params, result)
        assert result["content"][0]["text"] == expected, \
            f"{params}:\nfound    {result['content'][0]['text']!r}\nexpected {expected!r}"
        assert f"E-CLI-USAGE]: {location}: " in expected
    assert session.call("tools/call", {"name": "nothing", "arguments": {}})["error"]["code"] == -32602
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2", "the session survives its errors"
    assert session.close() == 0


def test_ac102_the_session_survives_its_errors(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    assert session.call("resources/list", {})["error"]["code"] == -32601
    assert session.data("resolve", {"address": "DEC-2"})["address"] == "DEC-2", "the session survives its errors"
    assert session.close() == 0


HOST_SHOWN = 200
"""The characters of a handshake error's message a host shows, measured with Claude Code (ADR-12.2)."""
INITIALIZE = {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": CLIENT, "version": "1.0"}}


def refused_state(world, state: str) -> tuple[Path, str | None, str]:
    """The folder a door is started in, its launch name, and the code its start is refused with, for each state a start
    refuses (AC-102)."""
    if state == "above":
        above = world.root / "above"
        for name in ("widget", "gadget"):
            world.clones.append(bare_clone(world, above / name, name))
        return above, CLIENT, "E-ROOT-CLONES"
    repo = brief_repo(world)
    declare_mcp(world, repo)
    if state == "closed":
        closed = world.tessr(repo, "system", "mcp", "close")
        assert (closed.code, closed.out) == (0, "closed\n"), closed.err
        return repo, CLIENT, "E-MCP-CLOSED"
    return (repo, "other", "E-MCP-CLIENT") if state == "client" else (repo, None, "E-MCP-LAUNCH")


def assert_refused_start(answer: dict, ident: int, code: str, shown: bool) -> None:
    """`answer` is the refused start's error (ADR-12.2): `-32000`, no `result`, its message `refused_start` of its
    `data.error`, whole; `shown`: its `next:` line ends within the characters a host shows."""
    assert answer.get("id") == ident and "result" not in answer, answer
    error = answer["error"]
    assert error["code"] == -32000 and error["data"]["error"]["code"] == code, error
    assert set(error["data"]["error"]) >= {"code", "location", "message", "expected", "found", "next"}, error
    assert error["message"] == refused_start(error["data"]["error"]), error["message"]
    if shown:
        ends = len(f"tessr: error[{code}] next: {error['data']['error']['next']}")
        assert ends <= HOST_SHOWN, f"the next: line ends at character {ends}, past {HOST_SHOWN}: {error['message']}"


@pytest.mark.parametrize("era", [MODERN, LEGACY])
@pytest.mark.parametrize("state", ["closed", "client", "launch", "above"])
def test_ac102_a_refused_start_fails_and_says_why(world, state, era):
    """A door whose start is refused answers `server/discover` and `initialize`, or a legacy host's `initialize`, with
    one JSON-RPC error, `-32000`, its code and `next:` first, then exits 1 with the `tools/list` sent after them
    unanswered; no answer holds a tool or the instructions (ADR-12.2)."""
    folder, client, code = refused_state(world, state)
    session = Mcp(world, folder, client=client, era=MODERN)
    asked = [(1, "server/discover", {}, MODERN_META)] if era == MODERN else []
    asked += [(2, "initialize", INITIALIZE, None), (3, "tools/list", {}, MODERN_META if era == MODERN else None)]
    for ident, method, params, meta in asked:
        session.post(ident, method, params, meta)
    for ident, _, _, _ in asked[:-1]:
        assert_refused_start(session.reply(ident), ident, code, state in ("closed", "client"))
    assert session.proc.wait(timeout=TIMEOUT) == 1, f"a refused start exits 1: {session.errors.whole().decode()}"
    assert session.ended.wait(TIMEOUT), f"the door's output had not ended {TIMEOUT} s after its exit"
    assert len(session.transcript) == len(asked) - 1, f"the tools/list is unanswered: {session.transcript}"
    answers = [json.loads(line) for line in session.transcript]
    assert not any("result" in answer for answer in answers), f"a refused start lists no tool: {answers}"
    session.close()


def test_ac102_the_verdict_of_a_refused_start_holds_for_the_process(world):
    """A door refused at a closed door, the door opened between its `server/discover` and its `initialize`, still
    refuses the `initialize` with `E-MCP-CLOSED`, and exits 1 (ADR-12.2)."""
    repo, client, code = refused_state(world, "closed")
    session = Mcp(world, repo, client=client, era=MODERN)
    assert_refused_start(session.call("server/discover", {}), 1, code, True)
    opened = world.tessr(repo, "system", "mcp", "open")
    assert (opened.code, opened.out) == (0, "open\n"), opened.err
    assert_refused_start(session.call("initialize", INITIALIZE, meta=None), 2, code, True)
    assert session.proc.wait(timeout=TIMEOUT) == 1
    session.close()
    assert Mcp(world, repo).initialized.get("result") is not None, "a door started after the reopen is served"


# -- AC-121: the door's rate limit ---------------------------------------------------------------------------------

SECOND_NS = 1_000_000_000


class InProcessDoor:
    """One `tessr system mcp` server run in this process on pipes, reading the test clock `now_ns` instead of the monotonic
    clock: the window is moved by setting `now_ns`, never by sleeping."""

    def __init__(self, world, repo: Path, monkeypatch, era: str):
        from tessr.doors.mcp import Server

        for key, value in world.env.items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("GIT_INDEX_FILE", raising=False)
        if repo not in world.clones:
            world.clones.append(repo)
        self.era, self.now_ns, self.next_id = era, 0, 0
        in_read, self.in_write = os.pipe()
        out_read, out_write = os.pipe()
        self.output = os.fdopen(out_read, "rb")
        self.server = Server(os.fdopen(in_read, "rb", buffering=0), os.fdopen(out_write, "wb"), repo, CLIENT,
                             clock=lambda: self.now_ns)
        self.exit: list[int] = []
        self.thread = threading.Thread(target=lambda: self.exit.append(self.server.run()), daemon=True)
        self.thread.start()
        if era == LEGACY:
            assert "result" in self.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                                        "clientInfo": {"name": CLIENT, "version": "1.0"}})

    def call(self, method: str, params: dict) -> dict:
        self.next_id += 1
        if self.era == MODERN:
            params = {**params, "_meta": MODERN_META}
        line = json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}) + "\n"
        os.write(self.in_write, line.encode("utf-8"))
        reply = json.loads(within(self.output.readline, f"reply to {method} {self.next_id}", TIMEOUT))
        assert reply.get("id") == self.next_id, f"expected the reply to {self.next_id}, read {reply}"
        return reply

    def tool(self, name: str, arguments: dict, at_s: float) -> dict:
        self.now_ns = int(at_s * SECOND_NS)
        reply = self.call("tools/call", {"name": name, "arguments": arguments})
        assert "result" in reply, f"tools/call at {at_s} s: {reply}"
        return reply["result"]

    def close(self) -> int:
        os.close(self.in_write)
        self.thread.join(timeout=TIMEOUT)
        assert not self.thread.is_alive(), "the in-process door did not stop"
        self.server.stdout.close()
        self.output.close()
        return self.exit[0]


def assert_rate_refused(result: dict, limit: int, wait_s: int) -> None:
    assert result.get("isError") is True, f"expected E-MCP-RATE, the call was served: {result}"
    text = result["content"][0]["text"]
    assert text.startswith("tessr: error[E-MCP-RATE]: mcp.max_calls_per_minute: "), f"expected E-MCP-RATE, found {text!r}"
    assert f"at most {limit} tool calls in any 60 s" in text, f"the refusal does not name the limit {limit}: {text!r}"
    assert f"retry after {wait_s} s, or raise mcp.max_calls_per_minute on the default branch" in text, \
        f"the refusal does not name the wait of {wait_s} s: {text!r}"


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_ac121_the_limit_over_a_moving_window(world, monkeypatch, era):
    repo = brief_repo(world)
    declare_mcp(world, repo, max_calls_per_minute=5)
    engine = _Recording(world, repo, monkeypatch)
    try:
        door = InProcessDoor(world, repo, monkeypatch, era)
        for _ in range(8):
            assert "result" in door.call("tools/list", {}), "tools/list is never refused by the limit"
            if era == MODERN:
                assert "result" in door.call("server/discover", {}), "server/discover is never refused by the limit"
        for second in range(5):
            served = door.tool("resolve", {"address": "DEC-2"}, second)
            assert not served.get("isError"), f"call {second + 1} of 5 at {second} s: {served}"
        before = len(engine.seen)
        assert_rate_refused(door.tool("resolve", {"address": "DEC-2"}, 10), limit=5, wait_s=50)
        admission = [("POST", "/v1/door/admit")] if era == MODERN else []
        assert engine.seen[before:] == admission, \
            f"the refused call reached the engine: {engine.seen[before:]}, expected {admission}"
        assert "result" in door.call("tools/list", {}), "the process keeps serving after a refusal"
        assert_rate_refused(door.tool("resolve", {"address": "DEC-2"}, 59.25), limit=5, wait_s=1)
        served = door.tool("resolve", {"address": "DEC-2"}, 60)
        assert not served.get("isError"), f"at 60 s the call of 0 s has left the window: {served}"
        assert_rate_refused(door.tool("resolve", {"address": "DEC-2"}, 60.5), limit=5, wait_s=1)
        assert not door.tool("check", {}, 61).get("isError"), "at 61 s the call of 1 s has left the window"
        assert door.close() == 0
    finally:
        engine.stop(world, repo)


def test_ac121_each_door_process_has_its_own_window(world, monkeypatch):
    repo = brief_repo(world)
    declare_mcp(world, repo, max_calls_per_minute=1)
    first, second = (InProcessDoor(world, repo, monkeypatch, era) for era in (LEGACY, MODERN))
    assert not first.tool("resolve", {"address": "DEC-2"}, 0).get("isError")
    assert not second.tool("resolve", {"address": "DEC-2"}, 0).get("isError"), \
        "a second door process was refused on the first process's window"
    assert_rate_refused(first.tool("resolve", {"address": "DEC-2"}, 1), limit=1, wait_s=59)
    assert_rate_refused(second.tool("resolve", {"address": "DEC-2"}, 30), limit=1, wait_s=30)
    assert first.close() == 0 and second.close() == 0


def test_ac121_the_cli_the_hook_and_the_lsp_door_are_never_limited(world, monkeypatch, tmp_path):
    repo = brief_repo(world)
    declare_mcp(world, repo, max_calls_per_minute=1)
    door = InProcessDoor(world, repo, monkeypatch, LEGACY)
    assert not door.tool("resolve", {"address": "DEC-2"}, 0).get("isError")
    assert_rate_refused(door.tool("resolve", {"address": "DEC-2"}, 1), limit=1, wait_s=59)
    for attempt in range(3):
        result = world.tessr(repo, "resolve", "DEC-2", "--json")
        assert result.code == 0, f"CLI resolve {attempt + 1}: exit {result.code}: {result.out}{result.err}"
    assert world.tessr(repo, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    for attempt in range(3):
        write_lf(repo / f"note-{attempt}.md", f"Note {attempt}, citing DEC-2.\n")
        world.git(repo, "add", f"note-{attempt}.md")
        committed = run_bounded(["git", "commit", "-q", "-m", f"commit {attempt}"], cwd=repo, env=env,
                                capture_output=True, encoding="utf-8")
        assert committed.returncode == 0, f"commit {attempt + 1} through the pre-commit hook: {committed.stderr}"
    lsp = LspSession(world, repo)
    path, line, column, address = citations_of(repo)[0]
    for attempt in range(3):
        hover = lsp.request("textDocument/hover", lsp.at(path, line, column + 1))
        assert hover is not None and hover["contents"]["value"].startswith(f"**{address}**"), \
            f"LSP hover {attempt + 1} on {address} at {path}:{line + 1}: {hover}"
    lsp.close()
    assert door.close() == 0


def test_ac121_the_default_is_the_value_gate_g9_published(world):
    """Gate G9's published score, less its per-session rows and the paths of its logs, is the fixture
    `door-rate-limit-g9.json`: the figures the default rests on travel with the test, so the criterion holds in a tree
    that carries no measurement."""
    from tessr.config.config import MCP_MAX_CALLS_PER_MINUTE

    published = json.loads((FIXTURE_ROOT / "door-rate-limit-g9.json").read_text("utf-8"))["proposed_default"]
    assert MCP_MAX_CALLS_PER_MINUTE == published == 130, \
        f"the default is {MCP_MAX_CALLS_PER_MINUTE}, gate G9 published {published}"
    repo = brief_repo(world)
    declare_mcp(world, repo)
    status, data = engine_post(world, repo, "POST", "/v1/door/admit", {"door": "mcp", "client": CLIENT})
    admitted = json.loads(data)
    limits = {key: admitted.get(key) for key in ("admitted", "max_results", "max_bytes", "max_calls_per_minute")}
    assert status == 200 and limits == {"admitted": True, "max_results": 100, "max_bytes": 48000,
                                        "max_calls_per_minute": 130}, f"admission answered {status} {admitted}"


# -- AC-192: doors sharing one call log ---------------------------------------------------------------------------

LOGGING_DOOR = """import io, sys
from pathlib import Path
from tessr.doors.mcp import Server, open_call_log
server = Server(io.BytesIO(), io.BytesIO(), Path.cwd(), "claude-code", open_call_log({"TESSR_MCP_CALL_LOG": sys.argv[1]}))
server.era = "legacy"
for number in range(int(sys.argv[2])):
    server._log(number, "tools/call", {"name": "resolve", "padding": "x" * 200}, 4096 + number)
"""
LOGGED_CALLS = 1000


def test_ac192_two_doors_appending_to_one_call_log_leave_whole_lines(world, tmp_path):
    log = tmp_path / "calls.jsonl"
    doors = [subprocess.Popen([sys.executable, "-c", LOGGING_DOOR, str(log), str(LOGGED_CALLS)], env=world.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
    for door in doors:
        out, err = door.communicate(timeout=TIMEOUT)
        assert door.returncode == 0, err
    lines = log.read_bytes().split(b"\n")
    assert lines[-1] == b"", "the log does not end with a whole line"
    records = [json.loads(line) for line in lines[:-1]]
    assert len(records) == 2 * LOGGED_CALLS, f"{len(records)} lines, expected {2 * LOGGED_CALLS}"
    sessions = {record["session"] for record in records}
    assert len(sessions) == 2 and all(sum(record["session"] == session for record in records) == LOGGED_CALLS
                                      for session in sessions), sessions


def test_a_refused_read_names_its_own_verb_in_the_refresh(world):
    """ADR-26.2.24.3: after a refused `resolve` or `brief` of a number above the view, the MCP door included, the
    refresh's `next:` runs the verb that refused again after the fetch, `tessr system fetch && tessr resolve DEC-4` or
    `… && tessr brief DEC-4`, never a `check` (ADR-26.2.24.7)."""
    from support.check import stale_clone

    stale, _ = stale_clone(world)
    declare_mcp(world, stale)
    world.git(stale, "push", "-q", "origin", "main")
    session = Mcp(world, stale)
    try:
        for tool, argument in (("resolve", {"address": "DEC-4"}), ("brief", {"address": "DEC-4"})):
            result = session.tool(tool, argument)
            text = result["content"][0]["text"]
            assert result.get("isError") is True and "E-RESOLVE-UNKNOWN" in text, (tool, text)
            assert f"  next: tessr system fetch && tessr {tool} DEC-4" in text.splitlines(), (tool, text)
            assert "tessr check" not in text, (tool, text)
    finally:
        assert session.close() == 0


# -- AC-548: a brief is where to read, not what to answer (ADR-12.2) -----------------------------------

BRIEF_SENTENCES = ("brief: everything the repository declares about an address or a declared name, one hop each way. "
                   "The short brief (short true) is a map, not the answer: the outline of a document, or what a row "
                   "cites, each with its path and lines. Ask for it first, then read the lines that hold what you were "
                   "asked, by path and line range, before you answer. ")
"""The instructions' sentences on `brief`, byte for byte as AC-548 fixes them, its last space included."""
BRIEF_DESCRIPTION = ("Everything the repository declares about an address or a declared name: the node's text, its cites "
                     "and citers, and what one hop does not cover. The short brief (short true) is a map, not the "
                     "answer: the outline of a document, or what a row cites, each with its path and lines. Ask for it "
                     "first, then read the lines that hold what you were asked before you answer: the long brief, the "
                     "default, can be many times the node's text. Over an imported knowledge base, paths and line "
                     "ranges name files of the repository it was exported from, which are not here: read the text "
                     "brief returns.")
SHORT_DESCRIPTION = ("the short brief: the node's text as its outline (each addressed heading with its lines and bytes), "
                     "a row's cites listed with their paths, lines and bytes, and the coverage and the other neighbours "
                     "as counts per registry, with the commands that list them; default false")


def test_ac548_the_door_says_a_brief_is_where_to_read(world):
    """AC-548: the door's instructions hold `BRIEF_SENTENCES` in place of the sentence on `brief` they held,
    between the sentences on `citers` and `check`, and no longer `then only what it does not answer`; `tools/list`
    describes `brief` and its `short` property byte for byte."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    try:
        instructions = session.initialized["result"]["instructions"]
        listed = session.call("tools/list", {})["result"]["tools"]
    finally:
        assert session.close() == 0
    assert ("cites: the addresses a node cites. citers: the citations of an address. " + BRIEF_SENTENCES
            + "check: the verdict on a tree") in instructions, instructions
    assert "then only what it does not answer" not in instructions, instructions
    brief = next(tool for tool in listed if tool["name"] == "brief")
    assert brief["description"] == BRIEF_DESCRIPTION, brief["description"]
    assert brief["inputSchema"]["properties"]["short"]["description"] == SHORT_DESCRIPTION, brief["inputSchema"]


# -- AC-321: the hint tool answers the Prompt hint's JSON (ADR-12.2, ADR-22.2) -----------------------------------------

HINT_REGISTRIES = """\
schema = 15

[project]
name = "hint-tool"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = false

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
HINT_BODY = "a body no hint may print"
"""Every line of every node's text holds it, so an answer holding a line of a node's text holds it."""
HINT_TITLES = {1: "One engine per clone", 2: "Thin doors for every reader", 3: "Ledger heads and their digests",
               4: "Release cadence", 5: "Quota mirror cursor", 6: "Archive rotation"}
HINT_TEXTS = (
    "what does DEC-1 decide?",
    "read DEC-1.2 before you start",
    "how is the ledger kept?",
    "Ledgers, and what holds them",
    "is there one engine per clone?",
    "see DEC-99 for the reason",
    "DEC-1.9 says otherwise",
    "nothing in this sentence names anything declared",
    "DEC-2 and DEC-3, then the Ledger",
    "LEX-1 is the name",
    'what is a "Ledgr" anyway',
    "XYZ-4 is no prefix declared here",
    "quel est le registre de DEC-2 ?",
    "the fence:\n```\nDEC-4\n```\nand DEC-5 after it",
    "DEC-1 DEC-2 DEC-3 DEC-4 DEC-5 DEC-6 and the Ledger",
    "dec-1 written in lower case",
    "Ledger — DEC-1 ✓ émoji 🚀",
    "DEC-1.2.3 nested deeper",
    "the release cadence and the quota mirror cursor",
    "thin doors for every reader of the archive rotation",
)
"""AC-321's 20 texts: addresses, sections, names and a plural, title words, an Address that does not resolve, a
quoted misspelling, a prefix no Registry declares, French, a code fence, more than 5 items, and non-ASCII text."""
HINT_DESCRIPTION = ("Call this first, with the user's message as text. It returns the declared addresses and names the "
                    "message mentions, each with its title and why it matched: pointers, never a document's text. Then "
                    "call brief on the addresses you need, and read them before relying on them. Never guess an id: "
                    "cite or offer only an address that hint, find, list or brief returned, or that resolve accepted.")
"""`hint`'s description, byte for byte as ADR-12.2 fixes it (AC-322, amended on 2026-12-19)."""
HINT_LEAD = ("Call hint with the user's message first: it returns the declared addresses and names the message mentions, "
             "with titles, never content. Then call brief on the addresses you need, and read them before relying on "
             "them. Never guess an id: cite or offer only an address that hint, find, list or brief returned, or that "
             "resolve accepted.")
"""The instructions' first sentences, byte for byte as ADR-12.2 fixes them (AC-322, amended on 2026-12-19)."""
HELD_BUILD = """import os as _os, sys as _sys, time as _time
if "tessr.engine.engine" in _sys.orig_argv:
    import tessr.engine.service as _service
    _pause = _service.Service._after_prompts

    def _held(self):
        until = _time.monotonic() + {seconds!r}
        while not _os.path.exists({released!r}) and _time.monotonic() < until:
            _time.sleep(0.01)
        _pause(self)

    _service.Service._after_prompts = _held
"""
"""A `sitecustomize` holding an engine's background build before its first document until the file `released` exists
(for `seconds` at most), so the hint stays `reading` for as long as a test asks it (ADR-22.2.4)."""


def hint_tool_repo(world, extra: dict[str, str] | None = None) -> Path:
    """AC-321's fixture: DEC-1 to DEC-6 bound, DEC-1 with the sections DEC-1.1 and DEC-1.2, the Global registry
    declaring `Ledger` (LEX-1), `[mcp]` admitting the plugin's client; `extra` added to the documents."""
    sections = f"## 1. Context\n\n{HINT_BODY}, its context.\n\n## 2. Decision\n\n{HINT_BODY}, its decision.\n"
    files = {f"docs/dec/DEC-{number}.md": (f"# DEC-{number} — {title}\n\n{HINT_BODY}, decision {number}.\n\n"
                                           + (sections if number == 1 else ""))
             for number, title in HINT_TITLES.items()}
    files["docs/lexicon.md"] = f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | {HINT_BODY}. |\n"
    repo = local_repo_with(world, {**files, **(extra or {})}, registries=HINT_REGISTRIES, adopt=("docs/dec",),
                           name="hint-tool")
    declare_mcp(world, repo)
    return repo


def cli_hint(world, repo: Path, text: str) -> bytes:
    """`tessr system hint --json -`, the text on standard input, its output without its final newline."""
    out = world.tessr(repo, "system", "hint", "--json", "-", stdin=text.encode("utf-8"))
    assert out.code == 0 and out.out.endswith("\n"), f"tessr system hint --json {text!r}: exit {out.code}\n{out.err}"
    return out.out[:-1].encode("utf-8")


def hook_hint(world, repo: Path, text: str, env: dict[str, str] | None = None) -> bytes:
    """The hook door's output for `text`, as Claude Code runs it, its deadline lifted (`unhurried_hint`) so that a
    loaded machine changes how long it takes, never what it prints."""
    from support.hint import unhurried_hint

    event = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": text}).encode("utf-8")
    out = world.tessr(repo, "system", "hint", "--hook", "claude-code", stdin=event,
                      env={**unhurried_hint(world), **(env or {})})
    assert out.code == 0 and out.err == "", f"the hook on {text!r}: exit {out.code}, stderr {out.err!r}"
    return out.out.encode("utf-8")


def assert_hint_carried(world, repo: Path, session: Mcp, text: str) -> dict:
    """The tool's answer for `text` is one text item equal, byte for byte, to `tessr system hint --json` of it, with
    `isError` absent, and what the hook prints for it is the hook's rendering of that very answer: the hook and the
    tool carry the same answer, framed for their transports. Returns the answer."""
    from tessr.doors.hint import hook_bytes

    result = session.tool("hint", {"text": text})
    assert "isError" not in result, f"hint {text!r}: {result}"
    item = result["content"][0]["text"].encode("utf-8")
    cli = cli_hint(world, repo, text)
    assert item == cli, f"hint {text!r}: the tool's item is not tessr system hint --json\ntool: {item!r}\ncli:  {cli!r}"
    answer = json.loads(item)
    hooked = hook_hint(world, repo, text)
    assert hooked == hook_bytes(answer), (f"hint {text!r}: the hook printed what the tool's answer does not carry\n"
                                          f"hook:     {hooked!r}\nrendered: {hook_bytes(answer)!r}")
    return answer


@pytest.mark.parametrize("era", [LEGACY, MODERN])
def test_ac321_the_hint_tool_answers_the_prompt_hints_json(world, era):
    """AC-321: `tools/list` lists `hint` first, its schema requiring `text`, a string of at least one character, and
    refusing any other property, annotated read-only; for each of the 20 texts the tool answers one text item equal,
    byte for byte, to `tessr system hint --json` of the text at the same coordinate, with `isError` absent, and the hook
    prints the rendering of that same answer; no item holds a line of a node's text."""
    repo = hint_tool_repo(world)
    session = Mcp(world, repo, era=era)
    try:
        tools = session.call("tools/list", {})["result"]["tools"]
        assert_the_tools(tools)
        hint = tools[0]
        assert hint["inputSchema"] == {"type": "object", "properties": {"text": {
            "type": "string", "minLength": 1, "description": hint["inputSchema"]["properties"]["text"]["description"]}},
            "required": ["text"], "additionalProperties": False}, hint["inputSchema"]
        named = set()
        for text in HINT_TEXTS:
            answer = assert_hint_carried(world, repo, session, text)
            assert answer["partial"] is False, f"{text!r}: a fixture this small is answered whole: {answer}"
            assert HINT_BODY not in json.dumps(answer, ensure_ascii=False), f"{text!r}: an item holds a node's text"
            named |= {item["class"] for item in answer["items"]}
        assert named >= {"address", "name", "title", "near"}, f"the 20 texts reach every class but one: {named}"
    finally:
        assert session.close() == 0


def test_ac321_only_the_first_32768_bytes_are_read_and_a_text_off_the_schema_is_refused(world):
    """AC-321: a text of 40 000 bytes whose only Address stands after byte 32 768 answers no item; a text that is not
    valid for the schema is refused `E-CLI-USAGE` at `hint.text`, and a property other than `text` at its own name."""
    repo = hint_tool_repo(world)
    session = Mcp(world, repo)
    try:
        long = "x " * 16_400 + "see DEC-1 " + "y" * (40_000 - 32_800 - 10)
        assert len(long.encode("utf-8")) == 40_000 and long.encode("utf-8").index(b"DEC-1") > 32_768
        assert session.data("hint", {"text": long})["items"] == [], "an Address after byte 32 768 was read"
        for arguments, location in (({}, "hint.text"), ({"text": ""}, "hint.text"), ({"text": 7}, "hint.text"),
                                    ({"text": None}, "hint.text"), ({"text": "DEC-1", "tree": "default"}, "hint.tree")):
            result = session.tool("hint", arguments)
            assert result.get("isError") is True, f"hint {arguments}: served {result}"
            assert result["content"][0]["text"].startswith(f"tessr: error[E-CLI-USAGE]: {location}: "), (
                f"hint {arguments}: expected E-CLI-USAGE at {location}, found {result['content'][0]['text']!r}")
    finally:
        assert session.close() == 0


def test_ac321_the_hint_tool_is_rate_limited_closed_by_the_switch_and_waits_for_a_slow_engine(world, monkeypatch):
    """AC-321: the call is counted by the door's rate limit, refused `E-MCP-CLOSED` once the door is closed, and served
    when the engine answers after 1 000 ms: the tool has none of the hook's deadline."""
    repo = hint_tool_repo(world)
    declare_mcp(world, repo, max_calls_per_minute=2)
    engine = _Recording(world, repo, monkeypatch)
    try:
        door = InProcessDoor(world, repo, monkeypatch, MODERN)
        assert not door.tool("hint", {"text": "DEC-1"}, 0).get("isError")
        assert not door.tool("resolve", {"address": "DEC-1"}, 1).get("isError")
        before = len(engine.seen)
        assert_rate_refused(door.tool("hint", {"text": "DEC-1"}, 2), limit=2, wait_s=58)
        assert engine.seen[before:] == [("POST", "/v1/door/admit")], f"the refused hint reached {engine.seen[before:]}"
        assert door.close() == 0
        declare_mcp(world, repo)
        engine.late = 1.2
        session = Mcp(world, repo)
        began = time.monotonic()
        answer = session.data("hint", {"text": "what does DEC-1 decide?"})
        took = time.monotonic() - began
        assert took >= 1.2 and [item["address"] for item in answer["items"]] == ["DEC-1"], (took, answer)
        engine.late = 0.0
        closed = world.tessr(repo, "system", "mcp", "close")
        assert (closed.code, closed.out) == (0, "closed\n"), closed.err
        refused = session.tool("hint", {"text": "DEC-1"})
        assert refused.get("isError") is True and "error[E-MCP-CLOSED]" in refused["content"][0]["text"], refused
        assert session.proc.wait(timeout=TIMEOUT) == 0, "a session refused E-MCP-CLOSED ends"
    finally:
        engine.stop(world, repo)


def test_ac321_the_engine_admits_the_hint_to_the_mcp_door_alone_among_new_rows(world):
    """AC-321: the engine admits `POST /v1/hint` with `X-Tessera-Door: mcp`, answering the hint, and still refuses every
    side-effecting endpoint to that header `E-MCP-READONLY` (every row is AC-100's test)."""
    repo = hint_tool_repo(world)
    assert world.tessr(repo, "status").code == 0
    status, data = engine_post(world, repo, "POST", "/v1/hint", {"text": "what does DEC-1 decide?", "tree": "worktree"})
    assert status == 200, data[:300]
    assert [item["address"] for item in json.loads(data)["items"]] == ["DEC-1"], data[:300]
    for row in ENDPOINTS:
        if row.cls != "read":
            status, data = engine_post(world, repo, row.method, row.path, {})
            assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), (row, data[:300])
    assert ("POST", "/v1/hint") in MCP_ROWS, "AC-100's rows of the MCP door name the hint (AC-321)"


def test_ac321_a_partial_hint_is_stated_as_the_hook_states_it(world, tmp_path):
    """ADR-22.2.4 through the tool: while the engine's background build is held, so the hint stays `reading`, the tool's
    answer is `tessr system hint --json`'s, `"partial": true` with the catalogue's reason and the classes missing, and
    the hook prints that answer's rendering, the note ending with the reason's line; once released, the tool's answer is
    whole."""
    filler = "filler " * (300 * 1024 // 7)
    repo = hint_tool_repo(world, {"docs/dec/DEC-7.md": f"# DEC-7 — Filler\n\n{filler}\n"})
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    shutil.rmtree(index_root(repo).parent)
    released = tmp_path / "released"
    shim = tmp_path / "held-build"
    write_sitecustomize(shim, HELD_BUILD.format(seconds=WAIT_SECONDS, released=str(released)))
    started = world.tessr(repo, "status", env={"PYTHONPATH": path_first(shim, str(SRC))})
    assert started.code == 0, started.err
    session = Mcp(world, repo)
    try:
        answer = assert_hint_carried(world, repo, session, "DEC-1 and the release cadence")
        assert (answer["partial"], answer["partial_reason"], answer["missing"]) == (
            True, "reading", ["title", "near", "unresolved"]), answer
        assert [item["address"] for item in answer["items"]] == ["DEC-1"], answer
        context = json.loads(hook_hint(world, repo, "DEC-1 and the release cadence"))["hookSpecificOutput"]
        assert context["additionalContext"].endswith(
            "\n- partial: tessr is still reading this tree's documents, so matches by name or title may be missing"), \
            context
    finally:
        released.touch()
    deadline = time.monotonic() + WAIT_SECONDS
    whole = session.data("hint", {"text": "DEC-1 and the release cadence"})
    while whole["partial"] and time.monotonic() < deadline:
        time.sleep(0.05)
        whole = session.data("hint", {"text": "DEC-1 and the release cadence"})
    assert [(item["address"], item["class"]) for item in whole["items"]] == [("DEC-1", "address"), ("DEC-4", "title")], \
        whole
    assert session.close() == 0


def test_ac321_an_unfetched_clone_is_stated_as_the_hook_states_it(world):
    """ADR-22.2.4 through the tool: in a fresh clone whose ledgers were never fetched, the tool's answer is
    `tessr system hint --json`'s, partial `unfetched` with every class missing and no item, and the hook prints its
    rendering, the note's last line naming the fetch. The session's admission starts the ledger fetch (ADR-3.2), so the
    clone reaches its remote through an `upload-pack` that fails: the fetch is asked for, and the clone stays one that
    never fetched its ledgers."""
    files = {"docs/dec/DEC-1.md": f"# DEC-1 — One engine per clone\n\n{HINT_BODY}.\n",
             "docs/lexicon.md": f"# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | {HINT_BODY}. |\n"}
    registries = HINT_REGISTRIES + f'\n[mcp]\nclients = ["{CLIENT}"]\n'
    remote = world.seeded_remote(registries, files)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    first = world.clone(remote, "first")
    assert world.tessr(first, "setup", "converge", "--json").code == 0
    assert world.tessr(first, "adopt", "docs/dec", "--json").code == 0
    assert world.tessr(first, "system", "engine", "stop").code == 0
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "config", "remote.origin.uploadpack", "false")
    session = Mcp(world, fresh)
    try:
        answer = assert_hint_carried(world, fresh, session, "DEC-1 and the ledger")
        assert (answer["items"], answer["partial_reason"], answer["missing"]) == (
            [], "unfetched", ["address", "name", "title", "near", "unresolved"]), answer
        context = json.loads(hook_hint(world, fresh, "DEC-1 and the ledger"))["hookSpecificOutput"]
        assert context["additionalContext"].endswith(
            "\n- partial: this clone lacks ledgers, so no address of their registries is read here: tessr system fetch"), \
            context
    finally:
        assert session.close() == 0


def test_ac321_a_refused_hint_names_the_code_the_hook_names(world, monkeypatch):
    """An absent answer through the tool: the engine refusing the prompt is a tool result with `isError: true`, the
    diagnostic in the door's one message shape (ADR-12.2), naming the code the hook's line names for the same refusal.
    The hook's other absent cases, an engine starting or answering after 1 000 ms, are the deadline's, which the tool
    does not have: it waits, as `test_ac321_the_hint_tool_is_rate_limited_closed_by_the_switch_and_waits_for_a_slow_engine`
    shows."""
    from tessr.foundation.errors import fail

    repo = hint_tool_repo(world)
    engine = _Recording(world, repo, monkeypatch)
    try:
        engine.refusal = fail("E-RESOLVE-UNKNOWN", "DEC-1", "the prompt is refused", "a prompt the engine answers",
                              "a refused one", "ask again: tessr system hint")
        session = Mcp(world, repo)
        result = session.tool("hint", {"text": "DEC-1"})
        assert session.close() == 0
        hooked = json.loads(hook_hint(world, repo, "DEC-1"))
    finally:
        engine.stop(world, repo)
    assert result.get("isError") is True, result
    assert result["content"][0]["text"] == rendered(engine.refusal.to_json()), result
    assert hooked["hookSpecificOutput"]["additionalContext"] == (
        "tessr system hint: no hint for this prompt: tessr refused it with E-RESOLVE-UNKNOWN. Ask the MCP door's hint "
        "tool for it, which has no deadline."), hooked


# -- AC-322: the pointer-first habit, in the door's two carriers (ADR-12.2) -------------------------------------------

@pytest.mark.parametrize("revision", ["2025-11-25", "2025-06-18", "2026-07-28"])
def test_ac322_the_hint_description_and_the_instructions_say_call_hint_first(world, revision):
    """AC-322: `tools/list` describes `hint` with ADR-12.2's fixed text; `initialize` in each handshake revision, and
    `server/discover` at `2026-07-28`, answer instructions that begin with ADR-12.2's sentences and name `hint` among
    the tools whose answers they describe."""
    from tessr.doors.mcp import INSTRUCTIONS

    repo = hint_tool_repo(world)
    era = MODERN if revision == CURRENT else LEGACY
    session = Mcp(world, repo, era=era, asked=revision)
    try:
        if era == LEGACY:
            assert session.initialized["result"]["protocolVersion"] == revision
            instructions = session.initialized["result"]["instructions"]
        else:
            instructions = session.call("server/discover", {})["result"]["instructions"]
        tools = session.call("tools/list", {})["result"]["tools"]
    finally:
        assert session.close() == 0
    assert instructions == INSTRUCTIONS and instructions.startswith(HINT_LEAD + " "), instructions
    assert " hint: " in instructions[len(HINT_LEAD):] and instructions.index(" hint: ") < instructions.index(
        " resolve: "), f"the instructions do not describe hint's answer among the tools': {instructions}"
    assert tools[0]["name"] == "hint" and tools[0]["description"] == HINT_DESCRIPTION, tools[0]
