"""AC-576's step 4, mechanical: a merged knowledge folder's door answers as each part's clone answers.

usage: python3 tools/measure/kb_equality.py record CLONE --out RECORDING
       python3 tools/measure/kb_equality.py check FOLDER RECORDING [RECORDING ...] [--budget-runs 5]

Run with the interpreter of the `tessr` measured, its package importable (`PYTHONPATH=<tree>/src` for a source tree):
each side asks `python -m tessr system mcp --client claude-code`, the MCP door, as its own process.

`record` asks a clone, at its checked-out commit, what step 4 compares, and writes it to RECORDING, a JSON file the
environments carry, since they hold no clone: the brief of every Address of the clone's graph at that commit (`tessr
system graph`), with `tree` the commit; `kinds`; and the answers to the `find` queries and the `hint` texts of the
lists fixed before the run. AC-576 keeps them out of every Entry, in one file of each repository (`LISTS`): the
public one's `tools/measure/kb_sessions_lists.md`, the private one's `tools/kb_sessions_lists.md`. The clone's commit
must hold exactly one of them; it is read at that commit, and the recording keeps its path, its blob id there and
its text (`lists`), from which `kb_sessions.py` reads step 5's questions. A list is the numbered items under a `##`
heading that names `Step 4` and the tool, `find` or `hint`, between backticks, a continuation line indented:

- a `find` item is its Registry's key between backticks, then filters separated by commas: `words` and a backticked
  string; a backticked filter name and its backticked value (`n`, `title`, `heading`, `depth`, `section`, `where`,
  `kind`, `regex`, `order`, `offset`, `max_results`); a backticked `list`; `any of them`; any other piece holds no
  backtick and is the item's commentary. A piece with a backtick the grammar does not read stops the instrument;
- a `hint` item is its text between backticks, then its commentary.

A hint the clone answers `partial` while its engine is still reading is asked again until it is whole, for at most
120 s. The clone's engine is stopped when the recording ends.

`check` asks the door over FOLDER (`--kb FOLDER`, started in a directory of its own, the folder's engine stopped
before and after so that it reads the folder as it stands) the same, for each recording the part whose commit is the
recording's, every Address and Registry scoped by that part's Scope as AC-576 writes it: the brief's argument, the
`find` Registry and each Address of a `where` value, and each Address a `hint` text writes in the part's prefixes.
The door's rate limit is its process's: a call it refuses `E-MCP-RATE` is asked again in a new session.

Two answers are equal when, set aside the fields AC-333 and AC-574 state differ (`coordinate`, `fetched`,
`knowledge_base`, `across`, a Global entry's `coverage.case_variants` and `coverage.excluded.mentioning`, a
Truncation record naming one of these two, the cited node's `path`, `line`, `title`, `state`, `registry` and `entry`
in an item of `cites` for a foreign Citation, and the clone's Truncation record of the items it could not fill, ADR-12.2's
`cites.cited`), the clone's answer, each of its Addresses under an Address field (`ADDRESS_FIELDS`) scoped, the
argument of `resolved` and each hint `span` written as asked, is the door's, byte for byte as canonical JSON. In a hint, AC-333's one stated difference is set aside: a span naming an Address of the part that no node
names, which the clone answers with near items or its counter and the door with one `unresolved` item saying it is
not in this knowledge base. A refusal is compared by its text as written: the door's refusal of a scoped argument
writes the part's Address as the part's own file does, unscoped, as AC-574's test of part-locality compares it. Each
difference is printed with the tool, the argument asked of the door, and each JSON path whose values differ, with
both values.

Then, for the Global registry the parts declare under one key and prefix (`lexicon` and `TERM` in AC-576), `brief
<PREFIX>-1` and `list <key>` must be refused `E-KB-AMBIGUOUS`, naming each of those parts' scoped candidate. Then,
with `--budget-runs` above 0, the start budget of AC-576 is measured by `kb_start.py`'s instrument (the import's
first answer, no cache, then from the cache, `--budget-runs` times each): its medians must be at most 2 s and 0.5 s.

The last line is `0 differences`, else `<n> differences`; the exit status is 0 when it is `0 differences` and every
refusal and the budget hold, else 1."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

FORMAT = 2
LISTS = ("tools/measure/kb_sessions_lists.md", "tools/kb_sessions_lists.md")
"""The file of AC-576's lists each repository holds: the public one's, the private one's (AC-576, the lists fixed
before the run)."""
HANDSHAKE = "2025-11-25"
OUTSIDE = ("coordinate", "fetched", "knowledge_base", "across")
"""The top-level fields AC-333 and AC-574 set aside."""
SET_ASIDE_LISTS = ("coverage.case_variants", "coverage.excluded.mentioning", "cites.cited")
"""The fields inside a brief AC-333 sets aside, as a Truncation record names them: the two lists, and the cited-node
fields of the foreign items of `cites` a clone could not fill within 50 000 bytes (ADR-12.2)."""
CITED_NODE = ("path", "line", "title", "state", "registry", "entry")
"""The fields of an item of `cites` for a foreign Citation, one that carries its `scope`, that AC-333 sets aside: the
cited node's, which the import answers `null`."""
HINT_WAIT = 120.0
COLD_BUDGET = 2.0
CACHED_BUDGET = 0.5
AMBIGUOUS = "E-KB-AMBIGUOUS"
RATE = "E-MCP-RATE"
ADDRESS_FIELDS = ("address", "id", "entry", "superseded_by")
"""The fields whose value, when it is a string, is an Address, which the door scopes over a merged folder: a node's or
an item's, and a `find` hit's `entry` and `superseded_by` (AC-576 step 4, amended on 2026-12-19)."""
FILTERS = {"n": str, "title": str, "heading": str, "depth": str, "section": list, "where": list, "kind": list,
           "regex": str, "order": str, "offset": int, "max_results": int}
"""The `find` filters an item writes as a backticked name and a backticked value, each with its argument's type."""
PIECE = re.compile(r"`([^`]*)`")


class Stop(Exception):
    """The instrument cannot measure: its message names why."""


# -- the door -------------------------------------------------------------------------------------------------------
class Door:
    """The MCP door, started in `cwd` with `launch` after `command` (by default this interpreter's `tessr system mcp
    --client claude-code`); each call answered in turn, as
    `{"refused": bool, "value": ...}`, the value the engine's JSON or, refused, the refusal's text. The door limits
    the tool calls one process serves in 60 s (`E-MCP-RATE`): a call it refuses so, after the session's first, is
    asked again in a new session, the engine staying up; one refused so as a session's first stops the instrument."""

    def __init__(self, cwd: Path, *launch: str, env: dict[str, str] | None = None,
                 command: tuple[str, ...] = (sys.executable, "-m", "tessr", "system", "mcp", "--client",
                                             "claude-code")):
        self.cwd, self.launch, self.env, self.command = cwd, launch, env, command
        self.sessions = 0
        self._start()

    def _start(self) -> None:
        self.process = subprocess.Popen([*self.command, *self.launch], cwd=self.cwd, env=self.env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        encoding="utf-8")
        self.sessions += 1
        self.number = 0
        reply = self._ask("initialize", {"protocolVersion": HANDSHAKE, "capabilities": {},
                                         "clientInfo": {"name": "kb-equality", "version": "0"}})
        if "result" not in reply:
            raise Stop(f"the door in {self.cwd} refused initialize: {json.dumps(reply)}")
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, message: dict[str, Any]) -> None:
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def _ask(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.number += 1
        self._send({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params})
        while True:
            line = self.process.stdout.readline()
            if not line:
                self.process.kill()
                raise Stop(f"the door ended its output awaiting {method} {json.dumps(params)}; its standard error:\n"
                           f"{self.process.stderr.read()}")
            reply = json.loads(line)
            if reply.get("id") == self.number:
                return reply

    def call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        reply = self._ask("tools/call", {"name": tool, "arguments": arguments})
        if "result" not in reply:
            raise Stop(f"the door answered {tool} {json.dumps(arguments)} with no result: {json.dumps(reply)}")
        text = reply["result"]["content"][0]["text"]
        if reply["result"].get("isError") and f"[{RATE}]" in text:
            if self.number == 2:
                raise Stop(f"the door refused a session's first call {RATE}: {text}")
            self.close()
            self._start()
            return self.call(tool, arguments)
        if reply["result"].get("isError"):
            return {"refused": True, "value": text}
        return {"refused": False, "value": json.loads(text)}

    def tools(self) -> list[str]:
        """The names of the tools the door lists."""
        reply = self._ask("tools/list", {})
        if "result" not in reply:
            raise Stop(f"the door answered tools/list with no result: {json.dumps(reply)}")
        return [tool["name"] for tool in reply["result"]["tools"]]

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=120)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process.stdout.close()
        self.process.stderr.close()


def tessr(cwd: Path, *argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=cwd, env=env, capture_output=True,
                          encoding="utf-8", timeout=600)


def hinted(door: Door, text: str) -> dict[str, Any]:
    """The hint of `text`, asked again while the engine answers it partial because it is still reading."""
    deadline = time.monotonic() + HINT_WAIT
    while True:
        answer = door.call("hint", {"text": text})
        value = answer["value"]
        if answer["refused"] or value.get("partial_reason") != "reading" or time.monotonic() > deadline:
            return answer
        time.sleep(0.5)


# -- the lists ------------------------------------------------------------------------------------------------------
def numbered(text: str, tool: str | None, step: str = "Step 4") -> list[str]:
    """The items numbered under every `##` heading that names `step` and, unless None, `tool` between backticks, each
    its continuation lines, indented, joined by one space."""
    items: list[str] = []
    inside, listed = False, 0
    for line in text.splitlines():
        if line.startswith("#"):
            inside = line.startswith("## ") and step in line and (tool is None or f"`{tool}`" in line)
            listed = 0
            continue
        if not inside:
            continue
        item = re.match(r"^\d+\.\s+(.*)$", line)
        if item:
            items.append(item.group(1).strip())
            listed += 1
        elif line.strip() and listed and line.startswith(" "):
            items[-1] += " " + line.strip()
        elif line.strip() and listed:
            inside = False
    if not items:
        raise Stop(f"no list{f' of `{tool}`' if tool else ''} under a heading naming {step}")
    return items


def pieces(item: str) -> list[str]:
    """`item` split at each comma outside backticks, its final `;` or `.` dropped."""
    out, current, quoted = [], "", False
    for character in item.rstrip(";.").rstrip():
        if character == "`":
            quoted = not quoted
        if character == "," and not quoted:
            out.append(current.strip())
            current = ""
        else:
            current += character
    out.append(current.strip())
    return out


def find_query(item: str) -> dict[str, Any]:
    first, *rest = pieces(item)
    registry = PIECE.fullmatch(first)
    if registry is None:
        raise Stop(f"a find item that does not start with its Registry between backticks: {item!r}")
    query: dict[str, Any] = {"registry": registry.group(1)}
    for piece in rest:
        quoted = PIECE.findall(piece)
        words = re.fullmatch(r"words `([^`]+)`", piece)
        if words:
            query["words"] = words.group(1)
        elif piece == "`list`":
            query["list"] = True
        elif piece == "any of them":
            query["any"] = True
        elif re.fullmatch(r"`[^`]+` `[^`]+`", piece) and quoted[0] in FILTERS:
            name, value = quoted
            kind = FILTERS[name]
            query[name] = [value] if kind is list else int(value) if kind is int else value
        elif "`" in piece:
            raise Stop(f"a find filter the grammar does not read: {piece!r} in {item!r}")
    return query


def hint_text(item: str) -> str:
    found = re.match(r"^`([^`]+)`", item)
    if found is None:
        raise Stop(f"a hint item that does not start with its text between backticks: {item!r}")
    return found.group(1)


def lists(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    return [find_query(item) for item in numbered(text, "find")], [hint_text(item) for item in numbered(text, "hint")]


# -- record ---------------------------------------------------------------------------------------------------------
def lists_file(clone: Path, commit: str) -> dict[str, str]:
    """The lists' file `commit` holds, the one of `LISTS`: its path, its blob id at that commit and its text."""
    held = subprocess.run(["git", "ls-tree", commit, "--", *LISTS], cwd=clone, capture_output=True, encoding="utf-8")
    if held.returncode != 0:
        raise Stop(f"git ls-tree {commit} in {clone} exited {held.returncode}: {held.stderr.strip()}")
    found = [line.split("\t", 1) for line in held.stdout.splitlines()]
    if len(found) != 1:
        raise Stop(f"{commit} in {clone} holds {len(found)} of the lists' files {', '.join(LISTS)}, not one")
    (meta, path), = found
    blob = meta.split()[2]
    text = subprocess.run(["git", "cat-file", "blob", blob], cwd=clone, capture_output=True, encoding="utf-8")
    if text.returncode != 0:
        raise Stop(f"git cat-file blob {blob} in {clone} exited {text.returncode}: {text.stderr.strip()}")
    return {"path": path, "blob": blob, "text": text.stdout}


def record(clone: Path, out: Path) -> None:
    clone = clone.resolve()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, encoding="utf-8")
    if head.returncode != 0:
        raise Stop(f"{clone} is no git clone: {head.stderr.strip()}")
    commit = head.stdout.strip()
    held = lists_file(clone, commit)
    finds, texts = lists(held["text"])
    graph = tessr(clone, "system", "graph", "--tree", commit, "--json")
    if graph.returncode != 0:
        raise Stop(f"tessr system graph at {commit} exited {graph.returncode}:\n{graph.stderr}")
    addresses = [node["address"] for node in json.loads(graph.stdout)["nodes"]]
    door = Door(clone)
    try:
        kinds = door.call("kinds", {})
        if kinds["refused"]:
            raise Stop(f"kinds is refused in {clone}: {kinds['value']}")
        recording = {
            "format": FORMAT, "commit": commit, "lists": held, "kinds": kinds["value"]["registries"],
            "addresses": addresses,
            "brief": [door.call("brief", {"address": address, "tree": commit}) for address in addresses],
            "find": [{"query": query, "answer": door.call("find", {**query, "tree": commit})} for query in finds],
            "hint": [{"text": text, "answer": hinted(door, text)} for text in texts]}
    finally:
        door.close()
        tessr(clone, "system", "engine", "stop")
    out.write_bytes((json.dumps(recording, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    print(f"recorded {clone} at {commit}: {len(addresses)} briefs, {len(finds)} find queries, {len(texts)} hint "
          f"texts, from {held['path']} (blob {held['blob']}); {out}")


# -- compare --------------------------------------------------------------------------------------------------------
class Part:
    """A recording's part of the merged folder: its Scope, the prefixes its Addresses are written in, each read as its
    Registry's prefix, and the Addresses its graph's nodes name."""

    def __init__(self, scope: str, kinds: list[dict[str, Any]], addresses: list[str] = ()):
        self.scope = scope
        self.reads = {row["prefix"]: row["prefix"] for row in kinds} | {
            former: row["prefix"] for row in kinds for former in row["declared"].get("former", [])}
        self.prefixes = sorted(self.reads, key=lambda prefix: (-len(prefix), prefix))
        self.addresses = set(addresses)
        self.written = re.compile(r"(?<![\w:-])((?:%s)-\d+(?:\.[0-9A-Za-z]+)*)(?![\w-])"
                                  % "|".join(map(re.escape, self.prefixes)), re.IGNORECASE)

    def owns(self, address: str) -> bool:
        return "::" not in address and address.split("-", 1)[0] in self.prefixes

    def scoped_text(self, text: str) -> str:
        """`text` with each Address it writes in the part's prefixes, in any case, scoped."""
        return self.written.sub(lambda found: f"{self.scope}::{found.group(1)}", text)

    def absent(self, span: str) -> bool:
        """Whether `span`, read as the hint reads it (its scope dropped, case folded, padding and a former prefix
        rewritten), names an Address of one of the part's Registries that no node of the part's graph names."""
        read = self.read(span)
        return read is not None and read not in self.addresses

    def read(self, span: str) -> str | None:
        """The Address of one of the part's Registries `span` names, read as the hint reads it (its scope dropped,
        case folded, padding and a former prefix rewritten), unscoped; None when it names none."""
        found = re.fullmatch(r"(?:%s::)?([A-Za-z][A-Za-z0-9]*)-0*(\d+)((?:\.[0-9A-Za-z]+)*)" % re.escape(self.scope),
                             span)
        if found is None or found.group(1).upper() not in self.reads:
            return None
        return f"{self.reads[found.group(1).upper()]}-{found.group(2)}{found.group(3)}"

    def scoped(self, value: Any, spans: bool = False) -> Any:
        """A clone's answer as the door writes it: each Address under `ADDRESS_FIELDS` scoped, and each `find` hit's
        `registry`; with `spans`, each hint `span` the text wrote in the part's prefixes."""
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if key in ADDRESS_FIELDS and isinstance(item, str) and self.owns(item):
                    out[key] = f"{self.scope}::{item}"
                elif key == "hits" and isinstance(item, list):
                    out[key] = [{**self.scoped(hit, spans), "registry": f"{self.scope}::{hit['registry']}"}
                                if isinstance(hit, dict) and isinstance(hit.get("registry"), str)
                                else self.scoped(hit, spans) for hit in item]
                elif spans and key == "span" and isinstance(item, str):
                    out[key] = self.scoped_text(item)
                else:
                    out[key] = self.scoped(item, spans)
            return out
        if isinstance(value, list):
            return [self.scoped(item, spans) for item in value]
        return value


def compared(answer: Any) -> Any:
    """An answer less the fields AC-333 and AC-574 set aside, and less the Truncation record of a field set aside,
    which names that field: the clone's `coverage.case_variants` is a list the bound can cut, the import's is `null`;
    the foreign items of `cites` a clone could not fill hold `null` as the import's do, and its record names them.
    Each item of `cites` for a foreign Citation is kept less the cited node's fields (`CITED_NODE`)."""
    if not isinstance(answer, dict):
        return answer
    kept = {key: value for key, value in answer.items() if key not in OUTSIDE}
    if isinstance(kept.get("coverage"), dict):
        coverage = {key: value for key, value in kept["coverage"].items() if key != "case_variants"}
        if isinstance(coverage.get("excluded"), dict):
            coverage["excluded"] = {key: value for key, value in coverage["excluded"].items() if key != "mentioning"}
        kept["coverage"] = coverage
    if isinstance(kept.get("cites"), list):
        kept["cites"] = [{key: value for key, value in item.items() if key not in CITED_NODE}
                         if isinstance(item, dict) and "scope" in item else item for item in kept["cites"]]
    if isinstance(kept.get("bounds"), dict) and isinstance(kept["bounds"].get("truncated"), list):
        kept["bounds"] = {**kept["bounds"], "truncated": [
            record for record in kept["bounds"]["truncated"]
            if not (isinstance(record, dict) and record.get("field") in SET_ASIDE_LISTS)]}
    return kept


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def paths(one: Any, two: Any, at: str = "") -> Iterator[tuple[str, Any, Any]]:
    """Each JSON path at which `one` and `two` differ, with both values; a list of another length is one path."""
    if isinstance(one, dict) and isinstance(two, dict):
        for key in sorted(set(one) | set(two)):
            where = f"{at}.{key}" if at else key
            if key not in one or key not in two:
                yield where, one.get(key, "<absent>"), two.get(key, "<absent>")
            else:
                yield from paths(one[key], two[key], where)
    elif isinstance(one, list) and isinstance(two, list) and len(one) == len(two):
        for index, (left, right) in enumerate(zip(one, two)):
            yield from paths(left, right, f"{at}[{index}]")
    elif canonical(one) != canonical(two):
        yield at or "<answer>", one, two


def difference(tool: str, argument: str, clone: dict[str, Any], door: dict[str, Any], part: Part,
               spans: bool = False) -> list[str]:
    """The lines naming how `door` differs from `clone`, the latter scoped; none when they are equal."""
    if clone["refused"] or door["refused"]:
        expected = clone["value"] if clone["refused"] else "<answered>"
        found = door["value"] if door["refused"] else "<answered>"
        if clone["refused"] and door["refused"] and expected == found:
            return []
        return [f"{tool} {argument}: clone {'refused' if clone['refused'] else 'answered'}, door "
                f"{'refused' if door['refused'] else 'answered'}", f"  clone: {expected if clone['refused'] else ''}",
                f"  door:  {found if door['refused'] else ''}"]
    expected = part.scoped(compared(clone["value"]), spans)
    if isinstance(expected.get("resolved"), dict) and "argument" in expected["resolved"]:
        expected["resolved"] = {**expected["resolved"], "argument": argument}
    found = compared(door["value"])
    if spans:
        expected, found = not_here(expected, found, part)
    differing = list(paths(expected, found))
    if not differing:
        return []
    return [f"{tool} {argument}: {len(differing)} fields differ"] + [
        f"  {where}\n    clone: {canonical(left)}\n    door:  {canonical(right)}" for where, left, right in differing]


NOT_HERE = "is not in this knowledge base"
"""How the door's `unresolved` item for an Address the file holds no node for begins its `why` (ADR-30.2.6)."""


def not_here(expected: dict[str, Any], found: dict[str, Any], part: Part) -> tuple[dict[str, Any], dict[str, Any]]:
    """AC-333's stated difference in a hint: for a span naming an Address of the part that no node names, the clone's
    items (its near items, or its unresolved item naming the counter) are set aside, and the door's, when they are one
    `unresolved` item saying the Address is not in this knowledge base; any other item of the door's for that span
    stays, and differs."""
    if not isinstance(expected.get("items"), list) or not isinstance(found.get("items"), list):
        return expected, found
    absent = {item["span"] for item in expected["items"] if part.absent(item["span"])} | {
        item["span"] for item in found["items"] if part.absent(item["span"])}
    stated = {span for span in absent
              if [(item["class"], (item.get("why") or "").startswith(NOT_HERE)) for item in found["items"]
                  if item["span"] == span] == [("unresolved", True)]}
    return ({**expected, "items": [item for item in expected["items"] if item["span"] not in stated]},
            {**found, "items": [item for item in found["items"] if item["span"] not in stated]})


def scoped_query(query: dict[str, Any], part: Part) -> dict[str, Any]:
    out = {**query, "registry": f"{part.scope}::{query['registry']}"}
    if "where" in out:
        out["where"] = [part.scoped_text(predicate) for predicate in out["where"]]
    return out


def checked(folder: Path, recordings: list[Path], budget_runs: int) -> int:
    folder = folder.resolve()
    held = [json.loads(path.read_text("utf-8")) for path in recordings]
    for path, recording in zip(recordings, held):
        if recording.get("format") != FORMAT:
            raise Stop(f"{path} is no recording of format {FORMAT}")
    where = Path(tempfile.mkdtemp(prefix="kb-equality-"))
    env = {**os.environ, "TESSR_KB_DIR": str(folder)}
    tessr(where, "system", "engine", "stop", env=env)
    door = Door(where, "--kb", str(folder))
    differences: list[list[str]] = []
    failures: list[str] = []
    try:
        kinds = door.call("kinds", {})
        if kinds["refused"]:
            raise Stop(f"the door over {folder} refuses kinds: {kinds['value']}")
        by_commit = {part["commit"]: part["scope"] for part in kinds["value"]["knowledge_base"]["parts"]}
        if len(by_commit) < 2:
            raise Stop(f"{folder} serves {len(by_commit)} part: a folder of one file answers no Address scoped "
                       "(AC-574), and this check asks a merged folder")
        for path, recording in zip(recordings, held):
            if recording["commit"] not in by_commit:
                raise Stop(f"{path} records the commit {recording['commit']}, which no part of {folder} holds: "
                           f"{sorted(by_commit)}")
            part = Part(by_commit[recording["commit"]], recording["kinds"], recording["addresses"])
            print(f"part {part.scope} at {recording['commit']}: {len(recording['addresses'])} briefs, "
                  f"{len(recording['find'])} find queries, {len(recording['hint'])} hint texts")
            for address, clone in zip(recording["addresses"], recording["brief"]):
                argument = f"{part.scope}::{address}"
                found = difference("brief", argument, clone, door.call("brief", {"address": argument}), part)
                if found:
                    differences.append(found)
            for asked in recording["find"]:
                query = scoped_query(asked["query"], part)
                found = difference("find", canonical(query), asked["answer"], door.call("find", query), part)
                if found:
                    differences.append(found)
            for asked in recording["hint"]:
                text = part.scoped_text(asked["text"])
                found = difference("hint", json.dumps(text, ensure_ascii=False), asked["answer"],
                                   hinted(door, text), part, spans=True)
                if found:
                    differences.append(found)
        failures += ambiguous(door, held, by_commit)
    finally:
        door.close()
        tessr(where, "system", "engine", "stop", env=env)
        shutil.rmtree(where, ignore_errors=True)
    for lines in differences:
        print("\n".join(lines))
    if budget_runs > 0:
        failures += budget(folder, held[0]["addresses"][0] if held else "", by_commit, held, budget_runs)
    for failure in failures:
        print(failure)
    print(f"{len(differences)} differences")
    return 0 if not differences and not failures else 1


def ambiguous(door: Door, held: list[dict[str, Any]], by_commit: dict[str, str]) -> list[str]:
    """The refusals step 4 asks: with the Global registry declared by several parts under one key and prefix,
    `brief <PREFIX>-1` and `list <key>` are each refused `E-KB-AMBIGUOUS`, naming every part's scoped candidate."""
    declared: dict[tuple[str, str], list[str]] = {}
    for recording in held:
        for row in recording["kinds"]:
            if row.get("global"):
                declared.setdefault((row["registry"], row["prefix"]), []).append(by_commit[recording["commit"]])
    shared = {pair: sorted(scopes) for pair, scopes in declared.items() if len(scopes) > 1}
    if not shared:
        return [f"refusal fails: no Global registry is declared by two parts under one key and prefix "
                f"({canonical(sorted(declared))}), so {AMBIGUOUS} cannot be asked"]
    failures = []
    for (key, prefix), scopes in sorted(shared.items()):
        for tool, arguments, bare in (("brief", {"address": f"{prefix}-1"}, f"{prefix}-1"),
                                      ("list", {"registry": key}, key)):
            answer = door.call(tool, arguments)
            candidates = [f"{scope}::{bare}" for scope in scopes]
            holds = answer["refused"] and f"[{AMBIGUOUS}]" in answer["value"] and all(
                candidate in answer["value"] for candidate in candidates)
            print(f"{tool} {bare}: {'refused ' + AMBIGUOUS + ', naming ' if holds else 'FAILS, expected '}"
                  f"{', '.join(candidates)}")
            if not holds:
                failures.append(f"refusal fails: {tool} {bare} must be refused {AMBIGUOUS} naming "
                                f"{', '.join(candidates)}; the door answered: "
                                f"{answer['value'] if answer['refused'] else canonical(answer['value'])[:2000]}")
    return failures


def usable_cpus() -> int | None:
    """The CPUs this process may run on, which `nproc` prints; `os.cpu_count()` counts the machine's."""
    return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()


def budget(folder: Path, address: str, by_commit: dict[str, str], held: list[dict[str, Any]],
           runs: int) -> list[str]:
    """AC-576's start budget, measured by `kb_start.py`'s instrument: the import's first answer with no cache and
    from the cache, `runs` times each, interleaved; the medians held to 2 s and 0.5 s."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kb_start import Instrument
    argument = f"{by_commit[held[0]['commit']]}::{address}"
    instrument = Instrument(folder, argument)
    cold: list[float] = []
    cached: list[float] = []
    try:
        for _ in range(runs):
            cold.append(instrument.imported(cold=True))
            cached.append(instrument.imported(cold=False))
    finally:
        instrument.close()
    failures = []
    for name, values, bound in (("no cache", cold, COLD_BUDGET), ("from the cache", cached, CACHED_BUDGET)):
        median = statistics.median(values)
        print(f"start, {name}: median {median:.3f} s, budget {bound} s, "
              f"{'holds' if median <= bound else 'FAILS'}; runs {', '.join(f'{value:.3f}' for value in values)}; "
              f"python {sys.version.split()[0]}, cpus {os.cpu_count()}, usable {usable_cpus()}")
        if median > bound:
            failures.append(f"budget fails: the start {name} takes {median:.3f} s, above {bound} s")
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    recorder = commands.add_parser("record", help="record a clone's answers")
    recorder.add_argument("clone", type=Path)
    recorder.add_argument("--out", type=Path, required=True)
    checker = commands.add_parser("check", help="ask the door over a folder and compare")
    checker.add_argument("folder", type=Path)
    checker.add_argument("recordings", type=Path, nargs="+")
    checker.add_argument("--budget-runs", type=int, default=5)
    options = parser.parse_args()
    try:
        if options.command == "record":
            record(options.clone, options.out)
        else:
            raise SystemExit(checked(options.folder, options.recordings, options.budget_runs))
    except Stop as stopped:
        raise SystemExit(f"kb_equality: {stopped}") from None


if __name__ == "__main__":
    main()
