"""`tessr system mcp`: the Model Context Protocol over stdio, a thin client of the clone's engine. It reads and
writes newline-delimited JSON-RPC 2.0 messages and serves two protocol eras (UGD-6): the current revision,
whose every request carries its version and capabilities in `_meta`, and the handshake revisions, opened by
`initialize`; the first request fixes the era of the process. It maps each tool call to one engine request carrying
the door's headers and the bounds the admission returned. It holds no
resolution, parsing, citation, bounding or policy logic: the allowlist, the kill switch, the read-only rule and the
bounds are the engine's. Like the CLI and the LSP door, it imports only the client's modules (`tests/doors/test_mcp.py`
checks it).

Every message is written as canonical JSON, so a session replayed against the same tree writes the same bytes.

The call log (`TESSR_MCP_CALL_LOG`, off by default) appends one canonical JSON line per `tools/list`
and `tools/call` served: the monotonic time the serving loop took the request, the process's session id, the era,
the tool, the outcome code and the reply's size in bytes; never an argument or an answer. It writes nothing on the
door's output, so a transcript is the same with the log on or off.

The rate limit (UGD-6 S2) is the door's: each process counts the tool calls it serves on its monotonic clock and
refuses `E-MCP-RATE`, before the tool's endpoint, a call that would put more than the admission's
`max_calls_per_minute` in a 60 s window. No other method is counted, and no other door is limited.

The door's log (`doorlog`, UGD-6) is another thing: for a person, always on, quiet while all is well. It records
the start, the client admitted, each error (also on standard error), each request refused, failed or slower than
1 s, and the exit. An interrupt stops the door with status 130 and no traceback."""

from __future__ import annotations

import json
import os
import queue
import re
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, BinaryIO, Callable, Iterator, NamedTuple

from .. import product_version
from ..foundation.errors import NAMED_CLONE, TesseraError, fail, in_next, recorded, rendered, sent, visible
from ..foundation.lock import exclusive
from ..foundation.logstamp import trace
from ..foundation.runtime import BINARY, current_folder, is_terminal, write_all
from ..foundation.wire import (BRIEF_LISTS, CLIENT_HEADER, DOOR_HEADER, FIND_KINDS, FIND_ORDERS, MCP_DOOR, build_digest,
                               canonical_json)
from ..kb import kbfolder as folders
from .client import Below, Client, Located, chosen, clone_header, survey
from . import doorlog
from .doorlog import DoorLog, bare, quoted

CURRENT_REVISION = "2026-07-28"
HANDSHAKE_REVISIONS = ("2025-11-25", "2025-06-18")
SUPPORTED_VERSIONS = (CURRENT_REVISION, *HANDSHAKE_REVISIONS)
HANDSHAKE_DEFAULT = "2025-11-25"
MODERN, LEGACY = "modern", "legacy"
VERSION_KEY = "io.modelcontextprotocol/protocolVersion"
CAPABILITIES_KEY = "io.modelcontextprotocol/clientCapabilities"
SERVER_KEY = "io.modelcontextprotocol/serverInfo"
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
REFUSED = -32000
UNSUPPORTED_VERSION = -32022
TESSERA_REFUSAL = -31000
ENDING = ("E-MCP-CLOSED", "E-MCP-CLIENT")
REFUSED_ENDS = ("initialize", "tools/list", "tools/call")
"""The requests after whose answer a refused start exits 1 (ADR-12.2): a host that got no discovery falls back to
`initialize`, so the door keeps reading after `server/discover` and `ping`."""
LAUNCH_REFUSED = "the launch refused"
ADMISSION_REFUSED = "the admission refused"
EXIT_SERVED = 0
EXIT_REFUSED = 1
CLIENT_NAME = re.compile(r"[A-Za-z0-9._-]{1,64}")
CHUNK_BYTES = 65536
PLUGIN_MANIFEST = ".claude/plugins/tessera/.claude-plugin/plugin.json"
CALL_LOG_ENV = "TESSR_MCP_CALL_LOG"
LOGGED_KINDS = {"tools/list": "list", "tools/call": "call"}
OUTCOME_OK = "ok"
SECOND_NS = 1_000_000_000
WINDOW_NS = 60 * SECOND_NS
TOOLS_TTL_MS = 3_600_000
TOOLS_CACHE_SCOPE = "private"
CLIENT_INFO_KEY = "io.modelcontextprotocol/clientInfo"
NOTICE = ("tessr system mcp: the MCP door an agent starts. It is waiting for an agent's MCP",
          "messages on standard input: there is nothing to type. Ctrl-C stops it.")
"""The first two of the three lines the door writes on standard error when its standard input is a terminal
(UGD-6); the third names its log."""

POINTER_FIRST = (
    "Call hint with the user's message first: it returns the declared addresses and names the message mentions, with "
    "titles, never content. Then call brief on the addresses you need, and read them before relying on them. Never "
    "guess an id: cite or offer only an address that hint, find, list or brief returned, or that resolve accepted. ")
"""The instructions' first sentences, the pointer-first habit (ADR-12.2), fixed text."""
INSTRUCTIONS = (
    POINTER_FIRST
    + "Tessera answers questions about this repository's registries of numbered documents. "
    "hint: the declared addresses and names a text mentions, at most 5, each with its title and why it matched; "
    "partial true and its partial_reason say that the answer is not the whole one, and why. "
    "resolve: the file, byte range and line range of one address. "
    "cites: the addresses a node cites. citers: the citations of an address. "
    "brief: everything the repository declares about an address or a declared name, one hop each way. The short brief "
    "(short true) is a map, not the answer: the outline of a document, or what a row cites, each with its path and "
    "lines. Ask for it first, then read the lines that hold what you were asked, by path and line range, before you "
    "answer. "
    "check: the verdict on a tree, every refused citation and entry. "
    "list: every allocated number of one registry with its title, state, path and line. "
    "kinds: every declared registry and the address forms it serves. "
    "find: search every registry by words, or one registry by what it declares and by words, each hit in its entry "
    "with its registry, address, state and successor; plan true with no registry lists what each registry declares; "
    "read the rest of its hits with offset. "
    "A refusal's did you mean line names addresses to ask for, by address and title: a suggestion is never an "
    "answer; call the tool again with the address you chose. "
    "Every answer is the engine's JSON, stamped with the coordinate it describes (the tree or commit it read). "
    "Every answer is bounded: a non-empty bounds.truncated means the answer is incomplete; call cites, citers, "
    "check or list again with next_offset to read the rest of a list, or brief with list set to the record's field "
    "and offset to its next_offset, at the same coordinate. "
    "The door is read-only: it never writes; in a clone that never fetched its ledgers, its first read waits while "
    "the engine fetches them from the clone's own remote. "
    "If you also run tessr in a shell here, draft first, unless the human told you not to: run tessr status, and if "
    "it prints drafting: off, run tessr draft start and do what its next: line says. While you draft, never edit "
    ".tessera/moves by hand, never switch branch to get a final number and never add --now. When your work is done, "
    "push the branch and report tessr draft stop --plan to the human, who alone validates.")

ABOVE = ("This session's folder is no Tessera clone: this door reads the one below it, {clone}, and every path in its "
         "answers is relative to this folder.")
"""The paragraph the instructions gain after their first when the door's folder lies above its clone (ADR-37.2.3)."""
NAMED_TOP = "the top of the clone, which git rev-parse --show-toplevel prints there"
"""What stands for the top of a clone that is not plain (ADR-26.2.24.14)."""


IMPORTED = ("This door serves an imported knowledge base, not a clone: every answer's knowledge_base names the parts it "
            "read, each with its scope, its commit and the commit's date. Paths and line ranges name files of the "
            "repository it was exported from, which are not here: read the text brief returns. It is read-only: it "
            "serves no check, and every writing command is refused. A part whose withholds is true is a view: it "
            "answers only what its owner chose to show, so a list may be shorter than in its repository, and what it "
            "does not show is answered as what it does not hold. Where knowledge_base names several parts, cite the "
            "scoped address a tool returned, never an address as the text writes it. A part whose newer_tessera is "
            "true was built by a newer Tessera than this one: an answer from it may differ from its repository's "
            "where Tessera changed since.")
"""The paragraph the instructions gain over an import (ADR-30.2.6, amended on 2026-12-16 and 2026-12-19): the same bytes
over every knowledge folder, so the handshake needs nothing of the import and never waits for it."""


FROM_TOP = "Run every command its answers name from {top}."
"""The paragraph the instructions gain last when the door's folder is not the top of the clone it reads: the answers
write each command from there (ADR-26.2.24.2)."""


def instructions(found: Located | Below, cwd: Path) -> str:
    """The door's `instructions`: `INSTRUCTIONS`, then `IMPORTED` when `found` (`client.survey`) is a knowledge folder,
    or `ABOVE` naming the clone when it is one clone below the folder, then `FROM_TOP` when `cwd`, the door's folder, is
    not the clone's top."""
    if isinstance(found, Located) and found.kb is not None:
        return f"{INSTRUCTIONS}\n\n{IMPORTED}"
    said = [INSTRUCTIONS]
    if isinstance(found, Located) and found.clone is not None:
        said.append(ABOVE.format(clone=in_next(found.clone, NAMED_CLONE)))
    if isinstance(found, Located) and cwd.resolve() != found.worktree.resolve():
        said.append(FROM_TOP.format(top=in_next(found.worktree.as_posix(), NAMED_TOP)))
    return "\n\n".join(said)


_TREE = {"type": "string", "minLength": 1,
         "description": 'the tree judged: "default", "worktree", "staged", or a revision; default "worktree"'}
_ADDRESS = {"type": "string", "minLength": 1, "description": "a registry address, <PREFIX>-<n> or <PREFIX>-<n>.<section>"}
_OFFSET = {"type": "integer", "minimum": 0,
           "description": "the position of the first list item to return; a truncation record's next_offset"}
FIND_DESCRIPTION = (
    "Search every registry by words, or one registry a call by what it declares; each hit is answered inside the "
    "entry that holds it. "
    "A query is narrowed in four stages: the entries by number and title (n, title); their parts by section, heading, "
    "depth and kind (section, heading, depth, kind); the parts by the value of a declared field, the state or the "
    "successor (where); the passages by words, or one pattern (words, regex). "
    "A word matches as a substring of the text, so write a word as its stem: \"sign\" finds \"signs\" and "
    "\"signing\", while \"signing\" does not find \"signs\". "
    "Words or a pattern with no registry search every registry, ranked as one list; a filter of the first three "
    "stages reads one registry's declarations, so it needs one registry. "
    "With plan true and no registry, the answer lists every registry with what it declares, which is what the "
    "filters read. "
    "A field, a value, an operator or a section the registry does not declare is refused, and the refusal names the "
    "declared ones. "
    "A hit carries its place, its registry, the address of the deepest node that holds its passage, that node's kind "
    "and depth, its entry's state, successor and declared field values, the titles down to it, its file and lines, "
    "and its text. "
    "Code and files no registry declares are not searched: use grep for them.")
"""The `find` tool's description (ADR-36.2.10): fixed text."""


def _strings(description: str) -> dict[str, Any]:
    """The schema of a property that takes an array of strings."""
    return {"type": "array", "items": {"type": "string"}, "description": description}


_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"name": name, "description": description, "annotations": _ANNOTATIONS,
            "inputSchema": {"type": "object", "properties": properties, "required": required,
                            "additionalProperties": False}}


HINT_DESCRIPTION = ("Call this first, with the user's message as text. It returns the declared addresses and names the "
                    "message mentions, each with its title and why it matched: pointers, never a document's text. Then "
                    "call brief on the addresses you need, and read them before relying on them. Never guess an id: "
                    "cite or offer only an address that hint, find, list or brief returned, or that resolve accepted.")
"""`hint`'s description, which every MCP client shows its agent (ADR-12.2), fixed text."""

TOOLS: list[dict[str, Any]] = [
    _tool("hint", HINT_DESCRIPTION,
          {"text": {"type": "string", "minLength": 1, "description": "the user's message, as written"}}, ["text"]),
    _tool("resolve", "Resolve one address: its file, byte range, line range and state.",
          {"address": _ADDRESS, "tree": _TREE}, ["address"]),
    _tool("cites", "The addresses the node at an address cites, in first-occurrence order, in the working tree.",
          {"address": _ADDRESS, "offset": _OFFSET}, ["address"]),
    _tool("citers", "The citations of an address and of every address under it, by path then line, in the working "
                    "tree; columns in Unicode code points.",
          {"address": _ADDRESS, "offset": _OFFSET}, ["address"]),
    _tool("brief", "Everything the repository declares about an address or a declared name: the node's text, its "
                   "cites and citers, and what one hop does not cover. The short brief (short true) is a map, not the "
                   "answer: the outline of a document, or what a row cites, each with its path and lines. Ask for it "
                   "first, then read the lines that hold what you were asked before you answer: the long brief, the "
                   "default, can be many times the node's text. Over an imported knowledge base, paths and line "
                   "ranges name files of the repository it was exported from, which are not here: read the text "
                   "brief returns.",
          {"address": {**_ADDRESS, "description": f"{_ADDRESS['description']}, or a declared name"},
           "tree": _TREE,
           "short": {"type": "boolean", "description": "the short brief: the node's text as its outline (each "
                                                       "addressed heading with its lines and bytes), a row's cites "
                                                       "listed with their paths, lines and bytes, and the coverage and "
                                                       "the other neighbours as counts per registry, with the commands "
                                                       "that list them; default false"},
           "list": {"type": "string", "enum": list(BRIEF_LISTS),
                    "description": "one list of the long brief, read alone from offset: a coverage list, or cites, "
                                   "cited_by or outside_policy, each citer carrying the address it cites (cited), or "
                                   "a list of across, what other parts of a merged knowledge base add; a truncation "
                                   "record's field"},
           "offset": {**_OFFSET, "description": "with list only: the position of its first item to return; a "
                                                "truncation record's next_offset"}}, ["address"]),
    _tool("check", "Judge a tree: the configuration, the entries, the unregistered files and every citation; reads "
                   "the ledgers as last fetched.",
          {"tree": _TREE, "changed": {"type": "boolean",
                                      "description": "judge only what a change relative to HEAD can affect"},
           "offset": _OFFSET}, []),
    _tool("list", "Every allocated number of one registry, ascending, with its title, its state in the tree, its path "
                  "and the line of its root.",
          {"registry": {"type": "string", "minLength": 1, "description": "a declared registry key, as kinds lists it"},
           "tree": _TREE, "offset": _OFFSET}, ["registry"]),
    _tool("kinds", "Every declared registry: its prefix, title, lifetime, storage, counter, row counts by state and "
                   "the address forms it serves.", {}, []),
    _tool("find", FIND_DESCRIPTION,
          {"registry": {"type": "string", "minLength": 1,
                        "description": "a declared registry, by its key or its prefix; none with words or regex "
                                       "searches every registry, and none with plan lists every registry"},
           "n": {"type": "string", "minLength": 1,
                 "description": "stage 1: the entries of these numbers, as ranges: 10..20,35,40.."},
           "title": {"type": "string", "minLength": 1,
                     "description": "stage 1: the entries whose title matches this pattern"},
           "section": _strings("stage 2: a declared section's title, or what follows the id in the address of a "
                               "node; that part and everything under it"),
           "heading": {"type": "string", "minLength": 1,
                       "description": "stage 2: the headings whose title matches this pattern, and everything under "
                                      "them"},
           "depth": {"type": "string", "minLength": 1,
                     "description": "stage 2: the parts at these depths, the entry at 0, as ranges: 1..2"},
           "kind": {**_strings("stage 2: the parts of these kinds"), "items": {"type": "string", "enum": list(FIND_KINDS)}},
           "where": _strings("stage 3: predicates, each '<name> <operator> <value>', '<name>' (written) or '!<name>' "
                             "(not written), on a declared field, state or superseded-by"),
           "words": {"type": ["array", "string"], "items": {"type": "string"},
                     "description": "stage 4: the words a passage holds, as an array of strings, or as one string "
                                    "split on white space as a shell splits words"},
           "regex": {"type": "string", "minLength": 1,
                     "description": "stage 4, in place of words: a pattern one line of the passage matches"},
           "any": {"type": "boolean", "description": "keep a passage that holds one of the words; default false"},
           "plan": {"type": "boolean",
                    "description": "answer what the registry declares and what each filter leaves, and no text; "
                                   "default false"},
           "list": {"type": "boolean", "description": "answer each hit without its text; default false"},
           "order": {"type": "string", "enum": list(FIND_ORDERS),
                     "description": "rank, the default with words, or address, the default otherwise"},
           "tree": _TREE, "offset": _OFFSET,
           "max_results": {"type": "integer", "minimum": 1,
                           "description": "the hits of one answer: 12 by default, 100 with list, at most 100"}}, []),
    _tool("import", "Add one knowledge base file (a .kb.zip another repository exported) to what this door answers "
                    "from, until its engine stops; the knowledge folder's trust file decides whether it is admitted. "
                    "It writes no file. Only outside a clone: a clone answers from its own tree.",
          {"path": {"type": "string", "minLength": 1, "description": "the path of the knowledge base file"}},
          ["path"]),
]
_BY_NAME = {tool["name"]: tool for tool in TOOLS}
CLONE_TOOLS = [tool for tool in TOOLS if tool["name"] != "import"]
"""The tools the door lists in a clone, which answers from its own tree and imports nothing (ADR-30.2.6)."""
FOLDER_TOOLS = [tool for tool in TOOLS if tool["name"] != "check"]
"""The tools the door lists anywhere else, a knowledge folder among them, where no tree is judged (ADR-30.2.6). A tool
both lists hold is the same object in both, so the same bytes; a call of the tool a list leaves out is still answered
with its refusal."""


def served_tools(found: Located | Below | None) -> list[dict[str, Any]]:
    """The tools `tools/list` answers for the source `found` names (`client.survey`): in a clone, or above one clone it
    reads, `CLONE_TOOLS`; otherwise `FOLDER_TOOLS`."""
    in_clone = isinstance(found, Located) and found.kb is None
    return CLONE_TOOLS if in_clone else FOLDER_TOOLS
_TYPES = {"string": lambda value: isinstance(value, str),
          "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
          "boolean": lambda value: isinstance(value, bool),
          "array": lambda value: isinstance(value, list)}


def _fits(rule: dict[str, Any], value: Any) -> bool:
    """Whether `value` passes the schema `rule` of one property: one of its types, and for a string its least length
    and its enum, for an integer its minimum, for an array the schema of its items."""
    types = rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
    kind = next((name for name in types if _TYPES[name](value)), None)
    if kind is None:
        return False
    if kind == "array":
        return all(_fits(rule["items"], item) for item in value)
    if kind == "string" and len(value) < rule.get("minLength", 0) or kind == "integer" and value < rule["minimum"]:
        return False
    return "enum" not in rule or value in rule["enum"]


class ProtocolError(Exception):
    """A JSON-RPC error answer; `ending` closes the session after it is written (UGD-6: a refused gated
    `tools/list` at a closed door or for a withdrawn client)."""

    def __init__(self, code: int, message: str, data: Any = None, ending: bool = False):
        super().__init__(message)
        self.code, self.message, self.data, self.ending = code, message, data, ending


class Refused(Exception):
    """The engine's refusal of a gated request: its error object, and whether it ends the session. `failed`: no
    refusal by Tessera's rules but a failure of the engine, or of the client reaching it (UGD-6, an error)."""

    def __init__(self, error: Any, failed: bool = False):
        super().__init__(rendered(error))
        self.error, self.ending, self.failed = error, bool(_codes(error) & set(ENDING)), failed


def _expected(rule: dict[str, Any]) -> str:
    if isinstance(rule["type"], list):
        return " or ".join(_expected({**rule, "type": name}) for name in rule["type"])
    if "enum" in rule:
        return f"one of {', '.join(rule['enum'])}"
    if rule["type"] == "array":
        return f"an array, each item {_expected(rule['items'])}" if "enum" in rule["items"] else "an array of strings"
    if rule["type"] == "string":
        return "a non-empty string" if rule.get("minLength") else "a string"
    if rule["type"] == "integer":
        return f"an integer >= {rule['minimum']}"
    return "a boolean"


def _schema_failure(name: str, arguments: Any) -> TesseraError | None:
    """Why `arguments` fail the tool's input schema, as the `E-CLI-USAGE` naming the property, or `brief`'s rule
    across its arguments (`_brief_failure`); None when they pass (the schemas use only these keywords)."""
    schema = _BY_NAME[name]["inputSchema"]
    properties = schema["properties"]

    def usage(prop: str, expected: str, found: str) -> TesseraError:
        return fail("E-CLI-USAGE", f"{name}.{prop}", "the tool input fails its schema", expected, found,
                    f"call {name} with {prop}, {properties[prop]['description']}")

    if not isinstance(arguments, dict):
        return fail("E-CLI-USAGE", name, "the tool input fails its schema", "an object of arguments",
                    canonical_json(arguments).decode("utf-8"), f"call {name} with an object of its declared arguments")
    unknown = sorted(set(arguments) - set(properties))
    if unknown:
        return fail("E-CLI-USAGE", f"{name}.{unknown[0]}", "the tool input fails its schema",
                    f"one of {', '.join(sorted(properties))}", "an unknown argument",
                    f"call {name} with its declared arguments only")
    missing = [prop for prop in schema["required"] if prop not in arguments]
    if missing:
        return usage(missing[0], f"{_expected(properties[missing[0]])} (required)", "nothing")
    for prop, value in sorted(arguments.items()):
        rule = properties[prop]
        if not _fits(rule, value):
            return usage(prop, _expected(rule), canonical_json(value).decode("utf-8"))
    return _brief_failure(arguments) if name == "brief" else None


def _brief_failure(arguments: dict[str, Any]) -> TesseraError | None:
    """`brief`'s rule across its arguments: `offset` reads the one list `list` names, and `list` reads it
    from the long brief, so `offset` without `list` and `list` with `short` are refused."""
    if "offset" in arguments and "list" not in arguments:
        return fail("E-CLI-USAGE", "brief.offset", "offset reads the one list that list names",
                    "offset together with list", "offset without list",
                    f"call brief with list, one of {', '.join(BRIEF_LISTS)}, or without offset")
    if "list" in arguments and arguments.get("short"):
        return fail("E-CLI-USAGE", "brief.list", "list reads one list of the long brief",
                    "list without short", "list with short", "call brief with list and without short")
    return None


def _request(name: str, arguments: dict[str, Any], bounds: dict[str, int]) -> tuple[str, str, dict[str, Any]]:
    """The one engine request a tool call maps to: its method, path and body, with the admission's bounds; `hint`'s,
    the text alone, bounded by the hint's own items (ADR-12.2). A call that names no `tree` sends none: the engine
    reads its source's own tree, a clone's working tree, and an imported knowledge base's only one, which refuses a
    `worktree` (ADR-30.2.6)."""
    tree = {"tree": arguments["tree"]} if "tree" in arguments else {}
    if name == "hint":
        return "POST", "/v1/hint", {"text": arguments["text"]}
    if name == "kinds":
        return "GET", "/v1/kinds", {"bounds": bounds}
    if name == "import":
        return "POST", "/v1/kb/import", {"path": arguments["path"]}
    if name == "resolve":
        return "POST", "/v1/resolve", {"address": arguments["address"], **tree, "bounds": bounds}
    if name == "brief":
        short = {"short": True} if arguments.get("short") else {}
        listed = {"list": arguments["list"], "offset": arguments.get("offset", 0)} if "list" in arguments else {}
        return "POST", "/v1/brief", {"term": arguments["address"], **tree, "bounds": bounds, **short, **listed}
    if name == "find":
        return "POST", "/v1/find", {**arguments, **tree, "bounds": bounds}
    offset = arguments.get("offset", 0)
    if name == "cites":
        return "POST", "/v1/cites", {"address": arguments["address"], "bounds": bounds, "offset": offset}
    if name == "citers":
        return "POST", "/v1/citers", {"address": arguments["address"], "units": "utf-32", "bounds": bounds,
                                      "offset": offset}
    if name == "list":
        return "POST", "/v1/list", {"registry": arguments["registry"], **tree, "bounds": bounds,
                                    "offset": offset}
    return "POST", "/v1/check", {**tree, "changed": arguments.get("changed", False), "bounds": bounds,
                                 "offset": offset}


def _codes(error: Any) -> set[str]:
    return {item["code"] for item in (error if isinstance(error, list) else [error])}


def refused_start(error: Any) -> str:
    """The message of a refused start's JSON-RPC error (ADR-12.2): `tessr: error[<CODE>] next: <next> (<message>)` of
    its first diagnostic, the code and the `next:` line first, since a host shows that message cut near 200
    characters. Every other message keeps the one rendered shape (`rendered`)."""
    first = (error if isinstance(error, list) else [error])[0]
    return visible(f"tessr: error[{first['code']}] next: {first['next']} ({first['message']})")


class Refusal(NamedTuple):
    """A refused start (ADR-12.2): the engine's error object, whole; whether it is a failure rather than a refusal by
    Tessera's rules (`Refused.failed`); and the cause the log's `exit` line names."""

    error: Any
    failed: bool
    cause: str


def launch_name(client: str | None) -> str:
    """The client name the door admits on: its launch argument, the rule of `mcp.clients` (UGD-6 S1), checked
    before the door reads its input."""
    if client is None or CLIENT_NAME.fullmatch(client) is None:
        raise fail("E-MCP-LAUNCH", "tessr system mcp --client", "the door was launched without a valid client name",
                   "1 to 64 characters of [A-Za-z0-9._-]", "no --client" if client is None else sent(client),
                   f"to launch it as {PLUGIN_MANIFEST} declares, a file this writes: tessr setup agents; to launch it by "
                   "hand: tessr system mcp --client <name>")
    return client


def server_info() -> dict[str, str]:
    """The MCP `serverInfo`: the server's name and the product's version (AC-269)."""
    return {"name": "tessera", "version": product_version()}

_EOF = object()


class Admission(NamedTuple):
    """What one `POST /v1/door/admit` returned: the client carrying the door's headers, the bounds of every answer,
    and the rate limit (UGD-6 S2)."""

    client: Client
    bounds: dict[str, int]
    max_calls_per_minute: int


class CallWindow:
    """The monotonic times of the tool calls one door process served in the last 60 s (UGD-6 S2).
    invariant: a time is kept only while it is less than 60 s old, so the window holds at most the largest limit
    admitted (6 000 times)."""

    def __init__(self) -> None:
        self.served: deque[int] = deque()

    def take(self, now_ns: int, limit: int) -> int | None:
        """Count a call at `now_ns` when fewer than `limit` served calls are less than 60 s old, and return None;
        else count nothing and return the whole seconds until enough of them leave the window to serve it."""
        while self.served and self.served[0] <= now_ns - WINDOW_NS:
            self.served.popleft()
        if len(self.served) < limit:
            self.served.append(now_ns)
            return None
        leaving = self.served[len(self.served) - limit]
        return -(-(leaving + WINDOW_NS - now_ns) // SECOND_NS)


def _rate_refusal(limit: int, counted: int, wait_s: int) -> TesseraError:
    return fail("E-MCP-RATE", "mcp.max_calls_per_minute", "the door has served its limit of tool calls",
                f"at most {limit} tool calls in any 60 s", f"{counted} tool calls in the last 60 s",
                f"retry after {wait_s} s, or raise mcp.max_calls_per_minute on the default branch")


class Server:
    def __init__(self, stdin: BinaryIO, stdout: BinaryIO, cwd: Path, name: str, call_log: int | None = None,
                 clock: Callable[[], int] = time.monotonic_ns, log: DoorLog | None = None,
                 found: Located | Below | None = None, refusal: Refusal | None = None):
        """`name` is the launch name (`launch_name`); `clientInfo` is never read for admission, in either era: it is
        only written to the door's log. `call_log` is the open descriptor of the call log (`open_call_log`), None
        when it is off. `clock` is the monotonic clock, in nanoseconds, that the call log and the rate limit read.
        `log` is the door's log (`DoorLog`); without one, the door writes no log file and its errors still go to
        standard error. `refusal`: the launch's own, a door that starts refused (ADR-12.2), whose folder is then not
        searched."""
        self.stdin, self.stdout, self.cwd, self.name, self.call_log = stdin, stdout, cwd, name, call_log
        # The verdict of a refused start, held for the process (ADR-12.2): set by the launch, or by the session's
        # first admission when it is refused, at `initialize` or at the first `server/discover`. While it is set,
        # every request is answered its error and no engine request is sent.
        self.refusal = refusal
        self.discovered = False
        # What the door's folder holds, searched once at its start (ADR-37.2.2): the clone every admission reads, and
        # the instructions, which name it when it lies below the folder.
        # `found`, what the launch already searched (`main`, which names a knowledge folder with `--kb`,
        # ADR-30.2.7).
        self.found = found if found is not None or refusal is not None else survey(cwd)
        self.instructions = "" if self.found is None else instructions(self.found, cwd)
        self.clock = clock
        self.log = log if log is not None else DoorLog(MCP_DOOR, None, None, None, False)
        self.session = uuid.uuid4().hex if call_log is not None else None
        self.outcome = OUTCOME_OK
        # Whether the request being answered failed rather than being refused (UGD-6, an error), and the cause of
        # the session's end, which the log's `exit` line names; the client line is written once (`_introduce`).
        self.failed = False
        self.cause = "the input ended"
        self.introduced = False
        self.taken = 0
        self.window = CallWindow()
        self.era: str | None = None
        self.admission: Admission | None = None
        self.lock = threading.Lock()
        self.pending: set[Any] = set()
        self.cancelled: set[Any] = set()

    def send(self, message: dict[str, Any]) -> int:
        """Write one message; returns the bytes written, its newline included."""
        line = canonical_json({"jsonrpc": "2.0", **message}) + b"\n"
        self.stdout.write(line)
        self.stdout.flush()
        return len(line)

    def _log(self, taken: int, method: Any, params: Any, size: int | None) -> None:
        """One call-log line for a served `tools/list` or `tools/call`; `size` is None when the host cancelled the
        request and no reply was written. The tool is named only when it is one of `TOOLS`."""
        if self.call_log is None or method not in LOGGED_KINDS:
            return
        name = params.get("name") if isinstance(params, dict) else None
        record = {"t_ns": taken, "session": self.session, "era": self.era, "kind": LOGGED_KINDS[method],
                  "tool": name if method == "tools/call" and name in _BY_NAME else None,
                  "outcome": self.outcome, "bytes": size}
        with exclusive(self.call_log):
            write_all(self.call_log, canonical_json(record) + b"\n")

    def _read(self, inbox: queue.Queue) -> None:
        """The input, line by line, onto `inbox`; a cancellation is taken here, so that it reaches a request the
        serving loop is still answering."""
        for line in _lines(self.stdin):
            if not line.strip():
                continue
            try:
                message: Any = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                inbox.put(ValueError(f"not a JSON message: {exc}"))
                continue
            if isinstance(message, dict) and message.get("method") == "notifications/cancelled" and "id" not in message:
                params = message.get("params")
                ident = params.get("requestId") if isinstance(params, dict) else None
                with self.lock:
                    if _hashable(ident) and ident in self.pending:
                        self.cancelled.add(ident)
                continue
            if isinstance(message, dict) and "method" in message and "id" in message and \
                    message["method"] != "initialize" and _hashable(message["id"]):
                with self.lock:
                    self.pending.add(message["id"])
            inbox.put(message)
        inbox.put(_EOF)

    def _answered(self, ident: Any) -> bool:
        """Whether the reply to `ident` is still owed: false once the host cancelled it (UGD-6)."""
        with self.lock:
            if not _hashable(ident):
                return True
            owed = ident not in self.cancelled
            self.pending.discard(ident)
            self.cancelled.discard(ident)
            return owed

    def run(self) -> int:
        """Serve until the host closes the input (exit 0), or the engine closes the door on this session (exit 0, after
        answering the request); a refused start (ADR-12.2) exits 1 once it has answered an `initialize`, a
        `tools/list` or a `tools/call`, or when the input ends. `cause` then names why, for the log's `exit` line. A
        message the door cannot read is answered and logged as an error (UGD-6)."""
        inbox: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, args=(inbox,), daemon=True).start()
        if self.refusal is not None:
            self.cause = self.refusal.cause
        while True:
            message = inbox.get()
            if message is _EOF:
                if self.refusal is not None:
                    return EXIT_REFUSED
                self.cause = "the input ended"
                return EXIT_SERVED
            if isinstance(message, Exception):
                self.send({"id": None, "error": {"code": PARSE_ERROR, "message": visible(str(message))}})
                self.log.event(f"error a message the door cannot read: {visible(str(message))}", error=True)
                continue
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                self.send({"id": None, "error": {"code": INVALID_REQUEST, "message": "not a JSON-RPC 2.0 message"}})
                self.log.event("error a message the door cannot read: not a JSON-RPC 2.0 message", error=True)
                continue
            if "method" not in message or "id" not in message:
                continue
            ident, method, params = message["id"], message["method"], message.get("params") or {}
            taken = self.taken = self.clock()
            began = time.monotonic()
            self.outcome = OUTCOME_OK
            self.failed = False
            try:
                result, ending = self._answer(method, params)
                reply: dict[str, Any] = {"id": ident, "result": result}
            except ProtocolError as exc:
                error = {"code": exc.code, "message": exc.message}
                if exc.data is not None:
                    error["data"] = exc.data
                reply, ending = {"id": ident, "error": error}, exc.ending
                self.outcome = _protocol_outcome(exc)
            size = self.send(reply) if self._answered(ident) else None
            self._log(taken, method, params, size)
            self._logged(method, params, size, time.monotonic() - began)
            if self.refusal is not None and method in REFUSED_ENDS:
                self.cause = self.refusal.cause
                return EXIT_REFUSED
            if ending:
                self.cause = "the door closed" if "E-MCP-CLOSED" in self.outcome.split(",") else "the client removed"
                return EXIT_SERVED

    def _logged(self, method: Any, params: Any, size: int | None, seconds: float) -> None:
        """The request in the door's log (UGD-6): counted by outcome, and a `request` line, naming the method and a
        `tools/call`'s tool, when it was refused or failed or took 1 000 ms or more; never an argument or an
        answer."""
        if size is None:
            kind = doorlog.CANCELLED
        elif self.outcome == OUTCOME_OK:
            kind = doorlog.ANSWERED
        else:
            kind = doorlog.FAILED if self.failed else doorlog.REFUSED
        name = params.get("name") if isinstance(params, dict) else None
        named = bare(method) if isinstance(method, str) else quoted(method)
        subject = f"{named} {name}" if method == "tools/call" and name in _BY_NAME else named
        codes = self.outcome if kind in (doorlog.REFUSED, doorlog.FAILED) else None
        self.log.request(lambda: subject, kind, codes, seconds)

    def _error(self, error: Any) -> None:
        """A failure of the engine, or of the client reaching it: an `error` event, in the log and on standard
        error."""
        self.log.event(f"error {recorded(error)}", error=True)

    def _introduce(self, verdict: str, era: str, info: Any) -> None:
        """The log's `client` line, once a session's first admission is decided: the launch name, `verdict`, the
        era's protocol version, and the name and version the client reports (`clientInfo`), as JSON strings."""
        if self.introduced:
            return
        self.introduced = True
        reports = ""
        if isinstance(info, dict) and "name" in info:
            reports = f", reports {quoted(info['name'])}" + (f" {quoted(info['version'])}" if "version" in info else "")
        self.log.event(f"client {self.name}: {verdict}, era {era}{reports}")

    def _client(self) -> Client:
        """A client of what the door reads; a knowledge folder is judged by each one made (`Client`)."""
        located = chosen(self.found, self.cwd)
        return Client(located.worktree, {DOOR_HEADER: MCP_DOOR, CLIENT_HEADER: self.name, **clone_header(located.clone)},
                      located.kb, git_dir=located.git_dir)

    def _admit(self, era: str, info: Any) -> Admission:
        """The admission on the launch name: one `POST /v1/door/admit`, the session's first one introduced
        in the log (`_introduce`). A refusal raises `Refused`, failed when the engine failed or could not be
        reached."""
        try:
            client = self._client()
            status, payload = client.request("POST", "/v1/door/admit", {"door": MCP_DOOR, "client": self.name})
        except TesseraError as exc:
            status, payload = 0, {"error": exc.to_json(), "exit": exc.exit_code}
        if "error" in payload:
            failed = _failure(status)
            if failed:
                self._error(payload["error"])
            codes = ",".join(sorted(_codes(payload["error"])))
            self._introduce(f"{doorlog.FAILED if failed else doorlog.REFUSED} {codes}", era, info)
            raise Refused(payload["error"], failed)
        self._introduce("admitted", era, info)
        return Admission(client, {"max_results": payload["max_results"], "max_bytes": payload["max_bytes"]},
                         payload["max_calls_per_minute"])

    def _answer(self, method: Any, params: Any) -> tuple[dict[str, Any], bool]:
        """The era rules of UGD-6: a request carrying a per-request version is modern, `initialize` is legacy,
        and the first request served fixes the era of the process; an unversioned `ping` is answered before and
        after `initialize` and fixes nothing (reading 2)."""
        if self.refusal is not None:
            self.failed = self.refusal.failed
            raise _refused(self.refusal)
        meta = params.get("_meta") if isinstance(params, dict) else None
        if isinstance(meta, dict) and VERSION_KEY in meta:
            if self.era == LEGACY:
                raise ProtocolError(INVALID_REQUEST, "this process serves a handshake session: a request carrying "
                                                     "a per-request protocol version is refused")
            requested = meta[VERSION_KEY]
            if requested != CURRENT_REVISION:
                raise ProtocolError(UNSUPPORTED_VERSION, f"unsupported protocol version {visible(str(requested))}",
                                    {"supported": list(SUPPORTED_VERSIONS), "requested": requested})
            if not isinstance(meta.get(CAPABILITIES_KEY), dict):
                raise ProtocolError(INVALID_PARAMS, f"the request's _meta carries no {CAPABILITIES_KEY}")
            self.era = MODERN
            return self._modern(method, params)
        if method == "ping" and self.era != MODERN:
            return {}, False
        if self.era == MODERN:
            raise ProtocolError(INVALID_REQUEST, "this process serves the current revision: every request carries "
                                                 f"_meta {VERSION_KEY}")
        if method == "initialize":
            if self.era == LEGACY:
                raise ProtocolError(INVALID_REQUEST, "the server is already initialized")
            return self._initialize(params), False
        if self.era is None:
            raise ProtocolError(INVALID_REQUEST, "the server is not initialized and the request carries no _meta "
                                                 f"{VERSION_KEY}")
        if method == "tools/list":
            return {"tools": served_tools(self.found)}, False
        if method == "tools/call":
            return self._call(params)
        raise ProtocolError(METHOD_NOT_FOUND, f"tessr system mcp does not serve {visible(str(method))}")

    def _start_refused(self, exc: Refused) -> ProtocolError:
        """The session's first admission refused: the verdict held for the process, and the error that answers it."""
        self.refusal = Refusal(exc.error, exc.failed, ADMISSION_REFUSED)
        self.failed = exc.failed
        return _refused(self.refusal)

    def _modern(self, method: Any, params: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """A current-revision request: the session's first `server/discover` is gated by the engine's admission, as a
        handshake's `initialize` is, and a refusal there refuses the start (ADR-12.2); `tools/list` and `tools/call`
        are gated by the engine, each by its own admission (reading 3), every result marked complete and stamped
        with the server's identity; `tools/list` also carries its cache fields, constant for a build (reading 6)."""
        stamp = {"resultType": "complete", "_meta": {SERVER_KEY: server_info()}}
        if method == "server/discover":
            if not self.discovered:
                try:
                    self._admit(CURRENT_REVISION, meta_of(params).get(CLIENT_INFO_KEY))
                except Refused as exc:
                    raise self._start_refused(exc) from None
                self.discovered = True
            return {**stamp, "supportedVersions": list(SUPPORTED_VERSIONS), "capabilities": {"tools": {}},
                    "instructions": self.instructions}, False
        if method == "tools/list":
            try:
                self._admit(CURRENT_REVISION, meta_of(params).get(CLIENT_INFO_KEY))
            except Refused as exc:
                self.failed = exc.failed
                raise ProtocolError(TESSERA_REFUSAL, str(exc), {"error": exc.error}, exc.ending) from None
            return {**stamp, "tools": served_tools(self.found), "ttlMs": TOOLS_TTL_MS,
                    "cacheScope": TOOLS_CACHE_SCOPE}, False
        if method == "tools/call":
            result, ending = self._call(params)
            return {**stamp, **result}, ending
        raise ProtocolError(METHOD_NOT_FOUND, f"tessr system mcp does not serve {visible(str(method))}")

    def _initialize(self, params: Any) -> dict[str, Any]:
        """The handshake: the admission, then the client's requested revision when the door speaks it, else
        `HANDSHAKE_DEFAULT`; a refused admission is this request's error."""
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        version = requested if requested in HANDSHAKE_REVISIONS else HANDSHAKE_DEFAULT
        try:
            self.admission = self._admit(version, params.get("clientInfo") if isinstance(params, dict) else None)
        except Refused as exc:
            raise self._start_refused(exc) from None
        self.era = LEGACY
        return {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": server_info(), "instructions": self.instructions}

    def _call(self, params: Any) -> tuple[dict[str, Any], bool]:
        """One tool call, one engine request: the engine's response as the one text item, or its refusal, or the
        input's schema failure, as an error result; a closed door or a withdrawn client ends the session after the
        answer. A modern call is admitted first and uses that admission's bounds and rate limit; a handshake call
        uses the one admission of `initialize`. A call over the rate limit is refused before the tool's endpoint
        (UGD-6 S2)."""
        name = params.get("name") if isinstance(params, dict) else None
        if name not in _BY_NAME:
            raise ProtocolError(INVALID_PARAMS, f"unknown tool {visible(str(name))}")
        arguments = params.get("arguments", {})
        failure = _schema_failure(name, arguments)
        if failure is not None:
            self.outcome = failure.diagnostics[0].code
            return _error_result(failure.to_json()), False
        try:
            admission = self.admission if self.admission is not None else \
                self._admit(CURRENT_REVISION, meta_of(params).get(CLIENT_INFO_KEY))
            limit = admission.max_calls_per_minute
            wait_s = self.window.take(self.taken, limit)
            if wait_s is not None:
                refusal = _rate_refusal(limit, len(self.window.served), wait_s)
                self.outcome = refusal.diagnostics[0].code
                return _error_result(refusal.to_json()), False
            method, path, body = _request(name, arguments, admission.bounds)
            try:
                client = admission.client if self.admission is None or admission.client.kb is None else self._client()
                status, payload = client.request(method, path, body)
            except TesseraError as exc:
                status, payload = 0, {"error": exc.to_json(), "exit": exc.exit_code}
            if "error" in payload:
                if _failure(status):
                    self._error(payload["error"])
                raise Refused(payload["error"], _failure(status))
        except Refused as exc:
            self.outcome = ",".join(sorted(_codes(exc.error)))
            self.failed = exc.failed
            return _error_result(exc.error, name), exc.ending
        return {"content": [{"type": "text", "text": canonical_json(payload).decode("utf-8")}]}, False


def _refused(refusal: Refusal) -> ProtocolError:
    """The error a refused start answers every request with (ADR-12.2): `-32000`, its message `refused_start`, its
    `data.error` the engine's error object, whole."""
    return ProtocolError(REFUSED, refused_start(refusal.error), {"error": refusal.error})


def _failure(status: int) -> bool:
    """Whether an engine request's error is a failure (UGD-6, an error) rather than a refusal by Tessera's rules:
    no answer (status 0, the client's own failure to reach the engine) or the engine's own failure (status 500 and
    above)."""
    return status == 0 or status >= 500


def meta_of(params: Any) -> dict[str, Any]:
    """A request's `_meta`, empty when it carries none."""
    meta = params.get("_meta") if isinstance(params, dict) else None
    return meta if isinstance(meta, dict) else {}


def _protocol_outcome(exc: ProtocolError) -> str:
    """The call-log outcome of a JSON-RPC error answer: the engine's codes when it carries a refusal, else the
    JSON-RPC code."""
    if isinstance(exc.data, dict) and "error" in exc.data:
        return ",".join(sorted(_codes(exc.data["error"])))
    return f"jsonrpc:{exc.code}"


def open_call_log(environ: dict[str, str]) -> int | None:
    """The call log's descriptor, opened for appending, when `TESSR_MCP_CALL_LOG` names a path; None when it is unset
    or empty. Every line is one `os.write` on an `O_APPEND` descriptor under the file's lock (`foundation.lock.exclusive`),
    so doors sharing one log never interleave a line, on Windows too, where O_APPEND is not atomic across processes.
    A path that cannot be opened refuses the launch."""
    path = environ.get(CALL_LOG_ENV, "")
    if not path:
        return None
    try:
        return os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY, 0o600)
    except OSError as exc:
        raise fail("E-MCP-LAUNCH", CALL_LOG_ENV, "the door's call log cannot be opened", "a writable file path",
                   f'"{path}" ({exc.strerror})', f"set {CALL_LOG_ENV} to a writable path, or unset it") from None


def _error_result(error: Any, tool: str | None = None) -> dict[str, Any]:
    """A refusal as a tool's error result; a suggestion is rendered as the call to make, `<tool> <address>`."""
    return {"content": [{"type": "text", "text": rendered(error, tool)}], "isError": True}


def _lines(stream: BinaryIO) -> Iterator[bytes]:
    """The stream's lines, read in chunks from an unbuffered stream, which holds no lock while it blocks: a reader
    thread still blocked in it when the door exits does not abort the interpreter's shutdown, as a blocked read of
    the buffered `sys.stdin.buffer` does (the interpreter cannot take its lock to finalize it)."""
    pending = b""
    while True:
        chunk = stream.read(CHUNK_BYTES)
        if not chunk:
            if pending:
                yield pending
            return
        pending += chunk
        *complete, pending = pending.split(b"\n")
        for line in complete:
            yield line + b"\n"


def _hashable(value: Any) -> bool:
    return isinstance(value, (str, int)) and not isinstance(value, bool)


def main(client: str | None, kb: str | None = None) -> int:
    """Serve the door (UGD-6), over the knowledge folder `kb` names, wherever it starts, inside a clone too; else over
    the clone its folder reads or, outside a clone, over the knowledge folder found there (ADR-30.2.7): its log opened
    first, so that a refused launch is logged too; on a terminal, its three lines on standard error before it reads
    anything. A refused launch is logged, on standard error too; on a terminal it then exits 1 at once, and on a pipe
    the door reads its input and answers every request with the refusal (ADR-12.2). An interrupt ends it with status
    130 and no traceback; an exception it did not expect is logged with its traceback, also on standard error, and
    ends it with status 1."""
    interrupt = doorlog.Interrupt()
    log: DoorLog | None = None
    try:
        terminal = is_terminal(sys.stdin)
        try:
            cwd, untold = current_folder(), None
        except TesseraError as refused:  # each call is answered with it, as with any refused launch
            cwd, untold = Path(os.curdir), refused
        log, clone = DoorLog.opened(MCP_DOOR, cwd, terminal)
        if clone is not None:
            # The source that answers: the folder `--kb` names wins over the clone the log lives in (ADR-30.2.7).
            log.start(visible(f"knowledge folder {folders.resolved(cwd / kb)}" if kb else f"clone {clone.as_posix()}"))
        name, found, call_log, refusal = client or "", None, None, None
        try:
            name = launch_name(client)
            if untold is not None:
                raise untold
            found = survey(cwd, kb)
            call_log = open_call_log(dict(os.environ))
        except TesseraError as exc:
            log.event(f"error {recorded(exc.to_json())}", error=True)
            if terminal:
                log.exited(exc.exit_code, LAUNCH_REFUSED)
                return exc.exit_code
            refusal = Refusal(exc.to_json(), False, LAUNCH_REFUSED)
        if terminal:
            log.notice(NOTICE)
        build_digest()  # the door's build, taken before its first message (a stale client)
        server = Server(sys.stdin.buffer.raw, sys.stdout.buffer, cwd, name, call_log, log=log, found=found,
                        refusal=refusal)
        try:
            status = interrupt.serve(log, server.run)
        finally:
            sys.stdout.buffer.close()
            if call_log is not None:
                os.close(call_log)
        log.exited(status, server.cause)
        return status
    except Exception:
        failed = log if log is not None else DoorLog(MCP_DOOR, None, None, None, False)
        failed.event(f"error {trace(sys.exception())}", error=True)
        failed.exited(EXIT_REFUSED, "an exception the door did not expect")
        return EXIT_REFUSED
