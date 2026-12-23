"""Generated sessions of `tessr system mcp`, each answer compared with the command line's (UG-6.4, UGD-6.3, UGD-6.4,
ADR-12.2). Run by hand, never collected by pytest:

    python3 tests/doors/fuzz_mcp.py --seeds 1-20 [--ops 40] [--known] [--plant]

A seed gives a throwaway repository of random documents, the door's bounds, the protocol era and a list of
operations. An operation is a tool call compared with `tessr ... --json`, a list read by `next_offset` to its end and
compared with the unbounded one, or a message the door must refuse and survive. Each failure is reduced to its one
operation, then to the fewest documents that keep it, and that case is run twice more. `--plant` makes the harness drop
the last item of every page it reads that holds two or more, a fault it must find. Without `--known`, the operations
that meet a defect of `test_mcp_sessions_red.py` are generated too, and fail."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shlex
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import support.mcp as mcp
from support.mcp import LEGACY, MODERN, MODERN_META, Mcp, declare_mcp, engine_post
from support.world import World, local_repo_with

WAIT = 10.0
"""The longest answer a session accepts, in seconds."""
SLOW = "a slow answer, or none"
"""The kind of fault of an answer past `WAIT`, or not come within `MCP_WAIT`."""
MCP_WAIT = 20
"""How long the harness waits for one, so that a slow answer is told from none."""

REGISTRIES = """\
schema = 15

[project]
name = "fuzz"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.dec.shape]
cited_from = ["dec"]
enforce = "new"

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/note"

[global]
key = "lexicon"
prefix = "TERM"
title = "Lexicon"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""

NAMES = ("Ledger", "Read cache", "Épreuve", "Runbook", "Zebra 𝔸")
WORDS = ("cache", "ledger", "épreuve", "the", "stores", "𝔸", "jobs", "`code`", "\"quoted\"", "a\\b", "reads", "LEDGER",
         "read cache", "zebra 𝔸", "runbook")


def documents(rng: random.Random) -> dict[str, str]:
    """The repository's documents, each by its path: numbered entries of two registries that cite one another, some
    ids nobody took, one long title in some, a glossary."""
    decs, notes = rng.randint(2, 9), rng.randint(1, 5)
    ids = [f"DEC-{n}" for n in range(1, decs + 1)] + [f"NOTE-{n}" for n in range(1, notes + 1)]

    def line() -> str:
        parts = [rng.choice(WORDS) for _ in range(rng.randint(1, 12))]
        for _ in range(rng.choice((0, 1, 1, 3))):
            cited = rng.choice(ids)
            parts.insert(rng.randint(0, len(parts)), cited + rng.choice(("", "", ".decision", ".keep", ".context")))
        if rng.random() < 0.08:
            parts.append(f"DEC-{rng.randint(50, 60)}")
        return " ".join(parts) + "."

    out = {}
    for ident in ids:
        title = " ".join(rng.choice(WORDS[:9]) for _ in range(rng.randint(1, 5))).replace("`", "")
        if rng.random() < 0.04:
            title += " long" * rng.choice((300, 1100))
        body = [f"# {ident} — {title}", "", line(), "", "## Context", ""]
        body += [line() for _ in range(rng.choice((1, 2, 40)))]
        body += ["", "## Decision", "", line(), "", "### Kept {#keep}", "", *(f"- {line()}" for _ in range(3)), ""]
        folder = "dec" if ident.startswith("DEC") else "note"
        out[f"docs/{folder}/{ident}.md"] = "\n".join(body)
    rows = [f"| {name} | {'Aka ' + name if place % 2 else ''} | {line()} |" for place, name in enumerate(NAMES)]
    out["docs/lexicon.md"] = "# Lexicon\n\n| Name | Aliases | Meaning |\n|---|---|---|\n" + "\n".join(rows) + "\n"
    out["README.md"] = "# Fuzz\n\n" + "\n\n".join(line() for _ in range(rng.randint(1, 12))) + "\n"
    return out


TOOLS = {"resolve": ("address", "tree"), "brief": ("address", "tree", "short", "list", "offset"),
         "cites": ("address", "offset"), "citers": ("address", "offset"), "check": ("tree", "changed", "offset"),
         "list": ("registry", "tree", "offset"), "kinds": (), "hint": ("text",),
         "find": ("registry", "n", "title", "section", "heading", "depth", "kind", "where", "words", "regex", "any",
                  "plan", "list", "order", "tree", "offset", "max_results")}
ODD = (None, True, 0, -1, 1.5, "", " ", "\0", "a\0b", "a\nb", "-x", "--json", "--", "\ud800", [], ["\ud800"], [1], {},
       {"a": 1}, 10 ** 40, 10 ** 4000, "9" * 3000, "nope", "DEC-0", "DEC-01", "DEC-" + "9" * 200, "x::" + "DEC-1", "DEC-1.",
       "DEC-1..x", "HEAD~99", "HEAD^{tree}", "\u202e", "a" * 70000)


def operations(rng: random.Random, files: dict[str, str], count: int, known: bool) -> list[list]:
    ids = [Path(path).stem for path in files if re.search(r"/(DEC|NOTE)-\d+\.md$", path)]

    def address() -> str:
        return rng.choice(ids) + rng.choice(("", "", "", ".decision", ".keep", ".context", ".none"))

    def term() -> str:
        return rng.choice((address(), address(), rng.choice(NAMES), rng.choice(NAMES).lower(), "Aka Read cache"))

    def tree() -> dict:
        return rng.choice(({}, {}, {"tree": "default"}, {"tree": "HEAD"}, {"tree": "staged"}))

    def find() -> dict:
        query: dict = {**tree()}
        if rng.random() < 0.7:
            query["registry"] = rng.choice(("dec", "NOTE", "lexicon", "note"))
        mode = rng.choice(("words", "words", "regex", "filter", "plan"))
        if mode == "words":
            query["words"] = [rng.choice(("cache", "ledger", "the", "read cache", "É", "𝔸", "zzz"))
                              for _ in range(rng.randint(1, 3))]
            query["any"] = rng.random() < 0.5
        elif mode == "regex":
            query["regex"] = rng.choice((r"\bcache\b", "DEC-[0-9]+", "^", "a|b", "É", "(the|jobs) "))
        elif mode == "plan":
            query["plan"] = True
        if mode == "filter":
            query["registry"] = rng.choice(("dec", "note"))
            query.update(rng.choice(({"title": "cache"}, {"depth": "0..1"}, {"kind": ["heading"]}, {"n": "2.."},
                                     {"heading": "^Deci"}, {"where": ["state = bound"]}, {"section": ["decision"]})))
        if mode != "plan" and rng.random() < 0.4:
            query["list"] = True
        if mode != "plan" and rng.random() < 0.5:
            query["max_results"] = rng.choice((1, 2, 100))
        return query

    out = []
    for _ in range(count):
        kind = rng.choices(("call", "page", "odd", "raw", "edit"), (4, 4, 4, 1, 1))[0]
        if kind == "call":
            tool = rng.choice(("resolve", "brief", "brief", "check", "list", "kinds", "hint", "find", "find"))
            arguments = {"resolve": lambda: {"address": address(), **tree()},
                         "brief": lambda: {"address": term(), **tree(), **rng.choice(({}, {"short": True}))},
                         "check": lambda: {**tree(), **rng.choice(({}, {"changed": True}))},
                         "list": lambda: {"registry": rng.choice(("dec", "note", "lexicon")), **tree()},
                         "kinds": dict, "find": find,
                         "hint": lambda: {"text": " ".join(rng.choice((*WORDS, *ids, "adress", "DEC-99"))
                                                           for _ in range(6))}}[tool]()
            out.append(["call", tool, arguments])
        elif kind == "page":
            tool = rng.choice(("cites", "citers", "check", "list", "brief", "brief", "find"))
            arguments = {"cites": lambda: {"address": address()}, "citers": lambda: {"address": address()},
                         "check": tree, "list": lambda: {"registry": rng.choice(("dec", "note", "lexicon"))},
                         "brief": lambda: {"address": term()},
                         "find": lambda: {key: value for key, value in find().items() if key != "plan"}}[tool]()
            if tool == "find" and not set(arguments) & {"words", "regex", "registry"}:
                arguments["words"] = ["the"]
            out.append(["page", tool, arguments])
        elif kind == "edit":
            path = rng.choice(sorted(files))
            out.append(["edit", path, rng.choice((
                None, files[path], files[path] + "\nMore of DEC-1.decision and DEC-77, the Ledger.\n",
                files[path].replace("## Decision", "## Decided"), files[path].replace("DEC-1", "DEC-2"),
                files[path].replace("\n", "\r\n"), files[path][:len(files[path]) // 2]))])
        elif kind == "odd":
            tool = rng.choice(tuple(tool for tool in TOOLS if tool != "kinds"))
            valid = {"resolve": {"address": ids[0]}, "brief": {"address": ids[0]}, "cites": {"address": ids[0]},
                     "citers": {"address": ids[0]}, "list": {"registry": "dec"}, "hint": {"text": "x"},
                     "find": {"registry": "dec"}}.get(tool, {})
            prop = rng.choice(TOOLS[tool])
            value = rng.choice(ODD)
            if known and (_lone(value) or prop == "tree" and isinstance(value, str) and "\0" in value):
                continue
            out.append(["odd", tool, {**valid, prop: value}])
        else:
            name = rng.choice(list(RAW) if not known else [name for name in RAW if name not in KNOWN_RAW])
            out.append(["raw", name])
    return out


def _lone(value) -> bool:
    return "\\ud800" in json.dumps(value)


def nested(depth: int) -> bytes:
    return b'{"jsonrpc":"2.0","id":"odd","method":"tools/call","params":{"name":"kinds","arguments":{"a":' + \
        b"[" * depth + b"]" * depth + b"}}}"


def _call(name, arguments) -> bytes:
    return json.dumps({"jsonrpc": "2.0", "id": "odd", "method": "tools/call",
                       "params": {"name": name, "arguments": arguments, "_meta": "META"}}).encode()


RAW = {
    "not json": b"{", "not utf-8": b'"\xff"', "a batch": b'[{"jsonrpc":"2.0","id":"odd","method":"tools/list"}]',
    "a string": b'"x"', "no version": b'{"id":"odd","method":"tools/list"}', "deep 500": nested(500),
    "an unknown tool": _call("nope", {}), "no tool": _call(None, {}), "arguments a list": _call("resolve", []),
    "arguments null": _call("kinds", None), "a method that is a list": b'{"jsonrpc":"2.0","id":"odd","method":["x"]}',
    "a method nobody serves": b'{"jsonrpc":"2.0","id":"odd","method":"resources/list"}',
    "params a list": b'{"jsonrpc":"2.0","id":"odd","method":"tools/call","params":[1]}',
    "deep 100000": nested(100000), "a tool that is a list": _call(["resolve"], {}),
    "a tool that is an object": _call({"a": 1}, {}), "a tool that is a lone surrogate": _call("\ud800", {}),
    "a property that is a lone surrogate": _call("kinds", {"\ud800": 1}),
    "a method that is a lone surrogate": b'{"jsonrpc":"2.0","id":"odd","method":"\\ud800"}',
}
KNOWN_RAW = [name for name in RAW if name.startswith("deep 1") or "that is a l" in name or "that is an o" in name]
KNOWN_RAW.remove("a method that is a list")


class Fault(Exception):
    """One difference or one broken promise: `kind` groups it, `told` says it."""

    def __init__(self, kind: str, told: str):
        super().__init__(f"{kind}: {told}")
        self.kind, self.told = kind, told


class Case:
    """One repository and its door, and the operations run on it."""

    def __init__(self, files: dict[str, str], bounds: dict[str, int], era: str, plant: bool, known: bool = False):
        self.files, self.bounds, self.era, self.plant = files, bounds, era, plant
        self.known = known
        self.root = Path(tempfile.mkdtemp(prefix="fuzz-mcp-"))
        self.world = World(self.root)
        self.calls = 0
        self.slowest = 0.0
        folders = tuple(folder for folder in ("docs/dec", "docs/note") if any(path.startswith(folder) for path in files))
        self.repo = local_repo_with(self.world, files, registries=REGISTRIES, adopt=folders)
        self.world.tessr(self.repo, "adopt", "docs/lexicon.md", "--json")  # refused E-ADOPT-KNOWN when already bound
        declare_mcp(self.world, self.repo, max_calls_per_minute=6000, **bounds)
        self.door: Mcp | None = None

    def close(self) -> None:
        try:
            self.world.stop_all()
        finally:
            shutil.rmtree(self.root, ignore_errors=True)

    def session(self) -> Mcp:
        if self.door is None or self.door.proc.poll() is not None:
            self.door = Mcp(self.world, self.repo, era=self.era)
        return self.door

    def lost(self) -> None:
        if self.door is not None:
            self.door.proc.kill()
            self.door.proc.wait()
            self.door = None

    def tool(self, name: str, arguments: dict) -> tuple[bool, str]:
        door, began = self.session(), time.monotonic()
        self.calls += 1
        try:
            result = door.tool(name, arguments)
        except (AssertionError, BrokenPipeError) as exc:
            code = door.proc.poll()
            self.lost()
            raise Fault("the door stopped" if code is not None else SLOW,
                        f"{name} {shown(arguments)}: exit {code}: {str(exc)[-400:]}") from None
        took = time.monotonic() - began
        self.slowest = max(self.slowest, took)
        text = result["content"][0]["text"]
        if took > WAIT:
            raise Fault(SLOW, f"{name} {shown(arguments)}: {took:.1f} s: {text[:300]}")
        if "E-ENGINE-" in text and result.get("isError"):
            raise Fault("an internal error", f"{name} {shown(arguments)}: {text[:200]} ... {text[-300:]}")
        if not result.get("isError") and len(text.encode("utf-8")) > 50000:
            raise Fault("over 50,000 bytes", f"{name} {shown(arguments)}: {len(text.encode('utf-8'))} bytes")
        return bool(result.get("isError")), text

    def cli(self, *argv: str) -> dict:
        done = self.world.tessr(self.repo, *argv, "--json")
        try:
            return json.loads(done.out)
        except ValueError:
            raise Fault("the command line printed no JSON", f"{argv}: {done.code}: {done.err[-300:]}") from None

    def run(self, operation: list) -> None:
        {"call": self.compare, "page": self.page, "odd": self.odd, "raw": self.raw, "edit": self.edit}[operation[0]](*operation[1:])

    def edit(self, path: str, text: str | None) -> None:
        """A file of the working tree written, or removed when `text` is None, and nothing committed."""
        if text is None:
            (self.repo / path).unlink(missing_ok=True)
        else:
            (self.repo / path).write_text(text, "utf-8")

    def argv(self, tool: str, arguments: dict) -> list[str] | None:
        tree = ["--tree", arguments["tree"]] if "tree" in arguments else []
        if tool == "resolve":
            return ["resolve", arguments["address"], *tree]
        if tool == "brief":
            return ["brief", arguments["address"], *tree, *(["--short"] if arguments.get("short") else [])]
        if tool == "check":
            return ["check", *tree, *(["--changed"] if arguments.get("changed") else [])]
        if tool == "list":
            return ["status", arguments["registry"], *tree]
        if tool == "hint":
            return ["system", "hint", arguments["text"]]
        if tool == "find":
            out = ["find"]
            if "registry" in arguments:
                out.append(arguments["registry"])
            elif not arguments.get("plan"):
                out.append("--every-registry")
            out += arguments.get("words", [])
            for key in ("n", "title", "heading", "depth", "regex", "order"):
                out += [f"--{key}", arguments[key]] if key in arguments else []
            for key in ("section", "kind", "where"):
                out += [part for value in arguments.get(key, []) for part in (f"--{key}", value)]
            out += [f"--{key}" for key in ("any", "plan", "list") if arguments.get(key)]
            out += [part for key in ("offset", "max_results") if key in arguments
                    for part in (f"--{key.replace('_', '-')}", str(arguments[key]))]
            return out + tree
        return None

    def compare(self, tool: str, arguments: dict) -> None:
        """The tool's answer beside the command line's: equal but for `bounds` and `fetched` when nothing was cut;
        a refusal, of the same code."""
        refused, text = self.tool(tool, arguments)
        argv = self.argv(tool, arguments)
        if argv is None:
            return
        printed = self.cli(*argv)
        what = f"{tool} {shown(arguments)}"
        if refused:
            code = re.search(r"error\[(E-[A-Z-]+)\]", text)[1]
            if code == "E-MCP-BOUND":
                return
            errors = printed.get("error")
            codes = {item["code"] for item in (errors if isinstance(errors, list) else [errors]) if item}
            if code not in codes:
                raise Fault("the refusals differ", f"{what}: door {code}, command line {sorted(codes)}")
            self.follow(text, what)
            return
        answered = json.loads(text)
        if "error" in printed:
            raise Fault("the door answers what the command line refuses", f"{what}: {printed['error']}")
        if answered.get("bounds", {}).get("truncated") and not (tool == "find"):
            return
        if tool == "find" and answered.get("bounds", {}).get("truncated") != printed.get("bounds", {}).get("truncated"):
            return
        if tool == "list":
            printed = {key: value for key, value in printed.items() if key in answered}
        left, right = ({key: value for key, value in item.items() if key not in ("bounds", "fetched")}
                       for item in (answered, printed))
        if left != right:
            keys = [key for key in sorted(set(left) | set(right)) if left.get(key) != right.get(key)]
            raise Fault("the answers differ", f"{what}: at {keys}: door {json.dumps(left.get(keys[0]))[:200]}, "
                                              f"command line {json.dumps(right.get(keys[0]))[:200]}")

    def unbounded(self, path: str, body: dict) -> dict:
        status, data = engine_post(self.world, self.repo, "POST", path, body, door=False)
        return json.loads(data)

    def page(self, tool: str, arguments: dict) -> None:
        """Every list of an answer read to its end, by the `next_offset` of each Truncation record."""
        refused, text = self.tool(tool, arguments)
        if refused:
            return
        answered = json.loads(text)
        what = f"{tool} {shown(arguments)}"
        if tool == "brief":
            whole = self.cli("brief", arguments["address"])
            for record in answered["bounds"]["truncated"]:
                field = record["field"]
                if field == "node.text" or field == "cited_by" and self.known:
                    continue
                kept = items_of(answered, field)
                self.read_on(what, tool, {**arguments, "list": field}, field, kept, record, items_of(whole, field))
            for field in ("cites", "cited_by", "outside_policy"):
                listed = items_of(whole, "cites" if field == "cites" else "cited_by")
                if field != "cites":
                    listed = [item for item in listed if item["outside_policy"] == (field == "outside_policy")]
                self.read_on(f"{what}, list {field}", tool, {**arguments, "list": field}, field, [],
                             {"total": len(listed), "next_offset": 0}, listed)
            return
        field = {"cites": "cites", "citers": "citers", "check": "errors", "list": "entries", "find": "hits"}[tool]
        if tool == "check":
            whole = self.cli("check", *(["--tree", arguments["tree"]] if "tree" in arguments else []))["errors"]
        elif tool == "find":
            whole = None
        else:
            body = {"cites": {**arguments}, "citers": {**arguments, "units": "utf-32"},
                    "list": {"tree": "worktree", **arguments}}[tool]
            whole = self.unbounded(f"/v1/{tool}", body)[field]
        record = next((one for one in answered["bounds"]["truncated"] if "next_offset" in one), None)
        self.read_on(what, tool, arguments, field, answered[field], record, whole)

    def read_on(self, what: str, tool: str, arguments: dict, field: str, kept: list, record: dict | None,
                whole: list | None) -> None:
        read = list(kept)
        total = record["total"] if record else len(read)
        while record is not None and record["next_offset"] is not None:
            offset = record["next_offset"]
            refused, text = self.tool(tool, {**arguments, "offset": offset})
            if refused and "E-MCP-BOUND" in text:
                return
            if refused:
                raise Fault("a next_offset is refused", f"{what}: {field} at {offset}: {text[:300]}")
            answered = json.loads(text)
            found = answered[field] if tool != "brief" else items_of(answered, field)
            if self.plant and len(found) > 1:
                found = found[:-1]
            read += found
            record = next((one for one in answered["bounds"]["truncated"]
                           if one["field"] == field and "next_offset" in one), None)
            if record is not None and record["next_offset"] is not None and record["next_offset"] <= offset:
                if self.known:
                    return
                raise Fault("a list that never ends", f"{what}: {field}: offset {offset} answers {record}")
        if len(read) != total:
            raise Fault("the pages do not hold the list", f"{what}: {field}: read {len(read)}, total {total}")
        if whole is not None and [reduced(item, like) for item, like in zip(read, whole)] != whole:
            raise Fault("the pages differ from the whole list", f"{what}: {field}: {len(read)} read, {len(whole)} whole")

    def odd(self, tool: str, arguments: dict) -> None:
        if tool in ("resolve", "brief", "list") and set(arguments) <= {"address", "registry", "tree"} and all(
                isinstance(value, str) and 0 < len(value) < 60000 and not _lone(value) and "\0" not in value
                and not value.startswith("-") for value in arguments.values()):
            self.compare(tool, arguments)
        refused, text = self.tool(tool, arguments)
        if refused:
            if "\n  next: " not in text:
                raise Fault("a refusal with no next", f"{tool} {shown(arguments)}: {text[:300]}")
            self.follow(text, f"{tool} {shown(arguments)}")
        self.alive(f"{tool} {shown(arguments)}")

    def follow(self, text: str, what: str) -> None:
        """The `next:` of a refusal, run when it holds a whole read-only command: it must not be refused."""
        said = text.rsplit("\n  next: ", 1)[-1].split("\n")[0]
        found = re.search(r"tessr (?:brief|check|status|resolve|find|setup validate|system fetch)\b[^;,()]*$", said)
        if found is None or "<" in found[0]:
            return
        try:
            argv = shlex.split(found[0])[1:]
        except ValueError:
            raise Fault("a next: no shell parses", f"{what}: {said}") from None
        done = self.world.tessr(self.repo, *argv)
        if done.code not in (0, 1) or done.code == 1 and argv[0] != "check":
            raise Fault("a next: that is refused", f"{what}: {said}: exit {done.code}: {(done.err or done.out)[:300]}")

    def raw(self, name: str) -> None:
        door = self.session()
        self.calls += 1
        body = RAW[name].replace(b'"_meta": "META"', b'"_meta": ' + json.dumps(
            MODERN_META if self.era == MODERN else {}).encode())
        try:
            door.proc.stdin.write(body + b"\n")
            door.proc.stdin.flush()
            door.next_message(f"the answer to {name}")
        except (AssertionError, BrokenPipeError) as exc:
            code = door.proc.poll()
            self.lost()
            raise Fault("the door stopped" if code is not None else SLOW,
                        f"{name}: exit {code}: {str(exc)[-300:]}") from None
        self.alive(name)

    def alive(self, after: str) -> None:
        refused, text = self.tool("kinds", {})
        if refused and "E-MCP-BOUND" not in text:
            raise Fault("the session is not served on", f"after {after}: {text[:300]}")


def items_of(answered: dict, field: str) -> list:
    """A brief's list, flat: the citers of its groups when they are grouped."""
    value = answered.get(field) if "." not in field else answered[field.split(".")[0]].get(field.split(".")[1])
    if value and isinstance(value[0], dict) and "citers" in value[0]:
        return [item for group in value for item in group["citers"]]
    return value or []


def reduced(item, like):
    """A page's item without the keys only a page writes (a flat citer's `cited` and `registry`)."""
    if isinstance(item, dict) and isinstance(like, dict):
        return {key: value for key, value in item.items() if key in like or key not in ("cited", "registry")}
    return item


def shown(arguments) -> str:
    text = json.dumps(arguments)
    return text if len(text) < 160 else text[:120] + f"… ({len(text)} characters)"


def outcome(files, bounds, era, plant, operation, known=False, before=()) -> Fault | None:
    """The fault `operation` meets in a fresh repository, once the edits of `before` are made."""
    case = Case(files, bounds, era, plant, known)
    try:
        for edit in before:
            case.edit(*edit[1:])
        case.run(operation)
        return None
    except Fault as fault:
        return fault
    finally:
        case.close()


def shrink(files, bounds, era, plant, operation, kind, known, before, tries: int = 14) -> dict[str, str]:
    """The fewest documents, dropped one at a time, that keep the fault, within `tries` runs."""
    kept = {name: files[name] for name in ("docs/dec/DEC-1.md", "docs/lexicon.md")}
    if (fault := outcome(kept, bounds, era, plant, operation, known, before)) is not None and fault.kind == kind:
        return kept
    if kind == SLOW:
        return dict(files)
    kept = dict(files)
    for path in sorted(files, key=lambda name: -len(files[name])):
        if tries == 0:
            break
        if path == "docs/lexicon.md" or len(kept) == 1:
            continue
        less = {name: text for name, text in kept.items() if name != path}
        tries -= 1
        try:
            fault = outcome(less, bounds, era, plant, operation, known, before)
        except AssertionError:  # the documents left cannot be adopted
            continue
        if fault is not None and fault.kind == kind:
            kept = less
    return kept


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-5")
    parser.add_argument("--ops", type=int, default=40)
    parser.add_argument("--known", action="store_true", help="leave out what test_mcp_sessions_red.py holds")
    parser.add_argument("--plant", action="store_true")
    parser.add_argument("--no-shrink", action="store_true")
    options = parser.parse_args()
    first, _, last = options.seeds.partition("-")
    mcp.TIMEOUT = MCP_WAIT
    met: dict[str, int] = {}
    calls = 0
    for seed in range(int(first), int(last or first) + 1):
        rng = random.Random(seed)
        files = documents(rng)
        bounds = {"max_results": rng.choice((1, 2, 3, 7, 100)), "max_bytes": rng.choice((4096, 4096, 9000, 48000))}
        era = rng.choice((LEGACY, MODERN))
        todo = operations(rng, files, options.ops, options.known)
        case = Case(files, bounds, era, options.plant, options.known)
        faults = []
        try:
            for place, operation in enumerate(todo):
                try:
                    case.run(operation)
                except Fault as fault:
                    signature = f"{fault.kind} / {operation[0]} {operation[1]}"
                    met[signature] = met.get(signature, 0) + 1
                    if met[signature] == 1:
                        faults.append((place, operation, fault))
        finally:
            calls += case.calls
            case.close()
        print(f"seed {seed}: {era}, {bounds}, {len(files)} files, {len(todo)} operations, {case.calls} calls, "
              f"slowest {case.slowest:.1f} s, {len(faults)} new faults", flush=True)
        for place, operation, fault in faults:
            print(f"  FAULT operation {place} {shown(operation)}\n    {fault}", flush=True)
            if options.no_shrink:
                continue
            before = [one for one in todo[:place] if one[0] == "edit"]
            if before and (still := outcome(files, bounds, era, options.plant, operation, options.known)) is not None \
                    and still.kind == fault.kind:
                before = []
            alone = outcome(files, bounds, era, options.plant, operation, options.known, before)
            if alone is None or alone.kind != fault.kind:
                print("    not met alone, in a fresh repository: it needs the operations before it", flush=True)
                continue
            small = shrink(files, bounds, era, options.plant, operation, fault.kind, options.known, before)
            again = [outcome(small, bounds, era, options.plant, operation, options.known, before) for _ in range(2)]
            print(f"    shrunk to {len(before)} edits, {len(small)} of {len(files)} files {sorted(small)}; replayed twice: "
                  f"{[one.kind if one else None for one in again]}", flush=True)
    print(f"{calls} calls; faults met, by kind: {json.dumps(met, indent=1)}")
    return 1 if met else 0


if __name__ == "__main__":
    os.environ.pop("GIT_DIR", None)
    sys.exit(main())
