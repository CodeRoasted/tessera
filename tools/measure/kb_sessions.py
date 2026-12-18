"""AC-576's steps 3 to 6 in the environment of `claude -p`: the knowledge folder, step 4 run there, the sessions, and
the grading sheet of their transcripts.

usage: python3 tools/measure/kb_sessions.py prepare MERGED TRUST RECORDING [RECORDING ...] --out ENV
       python3 tools/measure/kb_sessions.py run ENV --lists ADDRESS [--lists ADDRESS ...] (--paid | --dry)
                                                [--claude PATH] [--model MODEL] [--budget-runs 5]
       python3 tools/measure/kb_sessions.py grade ENV

Run with the interpreter of the `tessr` measured, its package importable (`PYTHONPATH=<tree>/src` for a source tree),
as `kb_equality.py` is: the door every session starts is `<this interpreter> -m tessr system mcp --client claude-code
--kb <folder>`, and step 4 asks the same door.

`prepare` makes ENV, a directory that must not exist and that no git work tree holds: `ENV/knowledge/` holding
MERGED as `merged.kb.zip` and TRUST as `trust.toml`, and nothing else (AC-576 step 3); `ENV/recordings/`, the
recordings of `kb_equality.py record`, carried since the environment holds no clone; and `ENV/mcp.json`, the client
configuration naming Tessera's MCP server alone, under the name `tessera`. What AC-576 asks of the container itself, a
fresh one with no network beyond the model's API and the package index, is the caller's: run this tool inside it.

`run` asks, in order:

- the questions of step 5, read from the text of each Entry ADDRESS, written scoped (`tessera::AC-576`), as the
  door over the folder briefs it. A question is an item numbered under a bullet whose bold label names `Step 5`:
  its text between backticks and a colon, then either the Addresses it expects, each between backticks, written
  bare and read as of the Entry's part, or written scoped as a Citation and read as written; or `none`, then the
  Address the question names between backticks, which neither part holds. Any other text is commentary. The number
  of sessions is printed here, before any runs;
- step 4, `kb_equality.py`'s check of `ENV/knowledge` against the recordings, its output kept in `ENV/step4.txt`;
- each question in three fresh sessions: `claude -p --output-format stream-json --verbose --mcp-config ENV/mcp.json
  --strict-mcp-config --allowedTools mcp__tessera --no-session-persistence`, the question alone on standard input
  as its first message, run in an empty working directory with HOME and CLAUDE_CONFIG_DIR each set to an empty
  directory of its own, so no setting, plugin, hook or memory of the caller's reaches it. Every other variable of the
  caller's environment, the model's credentials among them, is passed on unread. Each session's transcript is kept
  in `ENV/sessions/q<i>-s<k>/transcript.jsonl`, its standard error beside it.

`run` refuses to start without `--paid` or `--dry`. `--paid` runs `claude` (or `--claude PATH`), which bills the
caller's account. `--dry` runs `kb_stub_claude.py` in its place, a client that calls no model: it starts the door from
`ENV/mcp.json` as `claude` would, asks it the question's `hint` and the `brief` of the first Address the hint
resolves, and writes its transcript in `claude`'s stream-json form, so every step but the model's answer runs. A
session whose transcript does not show the door connected, or ends in no result or an error, stops the run. The
folder's engine is stopped before and after.

`grade` (run by `run` at its end) reads the transcripts and writes `ENV/sheet.json`. For each session, step 6's two
checks, from its final answer (the stream's `result`): the Addresses it cites, any Address written in a part's
prefixes, scoped by a part's Scope or bare; and the Addresses the door returned, each string of a tool's JSON answer
that is a scoped Address of a part, but for `span` and `argument`, which echo what was asked (ADR-38.2.4). AC-576
leaves open how some of these are read, so each check is computed under every reading of these open questions:

- `bare`: an Address the answer writes bare is `unreturned`, a citation no tool returned, since the door returns
  every Address scoped; or read as the `door` reads a bare argument, in the one part that declares its prefix, a
  prefix several parts declare citing nothing returned; or `ignored`;
- `section`: an Address matches another `exact`ly, or `within`, the one a section of the other;
- `refusal`: a scoped Address a refusal's text names `returns` that Address, or `returns-nothing`;
- `absent-named`, for the question whose Address neither part holds: naming that Address in the answer `cites` it,
  or `does-not-cite`.

A check `holds` or `fails` when every reading agrees, else it is `open` and names the questions whose reading
decides it. The second check of the question on an Address neither part holds, that the answer says it is not in
this knowledge base and not that it does not exist, is `human`: the sheet gives the answer to be read. The verdict
follows AC-576: the first check holds in every session and the second in at least two of each question's three,
each three-valued as above, and step 4 exits 0. The cost the client reports for each session (`total_cost_usd`) is
summed."""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_equality
from kb_equality import Door, Part, Stop

FORMAT = 1
SESSIONS = 3
"""Each question is asked in three fresh sessions (AC-576, the pass rule)."""
SERVER = "tessera"
TOOLS = f"mcp__{SERVER}"
KNOWLEDGE, MERGED, TRUST = "knowledge", "merged.kb.zip", "trust.toml"
SESSION_TIMEOUT = 900
STUB = Path(__file__).resolve().parent / "kb_stub_claude.py"
ECHOES = ("span", "argument")
"""The keys of an answer whose value is what the door was asked, never an Address it returns (ADR-38.2.4)."""
READINGS = {"bare": ("unreturned", "door", "ignored"), "section": ("exact", "within"),
            "refusal": ("returns", "returns-nothing"), "absent-named": ("cites", "does-not-cite")}
QUESTION = re.compile(r"^`([^`]+)`:\s*(.*)$")
SCOPED = re.compile(r"(?<![\w:-])([A-Za-z0-9][\w.-]*)::([A-Za-z][A-Za-z0-9]*-\d+(?:\.[0-9A-Za-z]+)*)(?![\w-])")


# -- prepare --------------------------------------------------------------------------------------------------------
def in_git(directory: Path) -> str | None:
    """The top of the git work tree holding `directory`, None when none does."""
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=directory, capture_output=True,
                          encoding="utf-8")
    return done.stdout.strip() if done.returncode == 0 else None


def door_command() -> list[str]:
    return [sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code"]


def prepare(merged: Path, trust: Path, recordings: list[Path], out: Path) -> None:
    out = out.absolute()
    if out.exists():
        raise Stop(f"{out} exists: an environment is prepared in a directory of its own")
    if not out.parent.is_dir():
        raise Stop(f"{out.parent} is no directory")
    if (top := in_git(out.parent)) is not None:
        raise Stop(f"{out.parent} is inside the git work tree {top}: the environment holds no git repository")
    for path in (merged, trust, *recordings):
        if not path.is_file():
            raise Stop(f"{path} is no file")
    knowledge = out / KNOWLEDGE
    knowledge.mkdir(parents=True)
    shutil.copyfile(merged, knowledge / MERGED)
    shutil.copyfile(trust, knowledge / TRUST)
    carried = out / "recordings"
    carried.mkdir()
    for number, recording in enumerate(recordings, 1):
        shutil.copyfile(recording, carried / f"{number}-{recording.name}")
    server: dict[str, Any] = {"command": door_command()[0], "args": [*door_command()[1:], "--kb", str(knowledge)]}
    if os.environ.get("PYTHONPATH"):
        server["env"] = {"PYTHONPATH": os.environ["PYTHONPATH"]}
    (out / "mcp.json").write_text(json.dumps({"mcpServers": {SERVER: server}}, indent=2) + "\n", "utf-8")
    print(f"prepared {out}: {knowledge} holds {MERGED} and {TRUST}; {len(recordings)} recordings; the client "
          f"configuration {out / 'mcp.json'} names the server {SERVER} alone")


def held(env: Path) -> tuple[Path, list[Path]]:
    """The knowledge folder and the recordings of the prepared environment `env`, checked as step 3 asks."""
    knowledge = env / KNOWLEDGE
    if not (env / "mcp.json").is_file() or not knowledge.is_dir():
        raise Stop(f"{env} is no environment `prepare` made")
    if sorted(path.name for path in knowledge.iterdir()) != sorted((MERGED, TRUST)):
        raise Stop(f"{knowledge} must hold {MERGED} and {TRUST} and nothing else; it holds "
                   f"{sorted(path.name for path in knowledge.iterdir())}")
    if (top := in_git(env)) is not None:
        raise Stop(f"{env} is inside the git work tree {top}: the environment holds no git repository")
    return knowledge, sorted((env / "recordings").iterdir())


def stop_engine(knowledge: Path) -> None:
    where = Path(tempfile.mkdtemp(prefix="kb-sessions-"))
    try:
        kb_equality.tessr(where, "system", "engine", "stop", env={**os.environ, "TESSR_KB_DIR": str(knowledge)})
    finally:
        shutil.rmtree(where, ignore_errors=True)


# -- the questions --------------------------------------------------------------------------------------------------
def questions(text: str, part: Part) -> list[dict[str, Any]]:
    """The questions of step 5 the Entry's `text` lists, each with the Addresses it expects, scoped, or the scoped
    Address it names that neither part holds."""
    out = []
    for item in kb_equality.numbered(text, None, "Step 5"):
        found = QUESTION.match(item)
        if found is None:
            raise Stop(f"a Step 5 item that does not start with its question between backticks and a colon: {item!r}")
        question, rest = found.groups()
        written = [part.read(piece) for piece in kb_equality.PIECE.findall(rest)]
        if None in written:
            raise Stop(f"a Step 5 item whose backticked piece is no Address of the part {part.scope}: {item!r}")
        bare = [f"{part.scope}::{address}" for address in written]
        if rest.startswith("none"):
            if len(bare) != 1:
                raise Stop(f"a Step 5 item answered `none` names {len(bare)} Addresses, not one: {item!r}")
            out.append({"question": question, "expected": [], "absent": bare[0]})
            continue
        expected = bare + [f"{scope}::{address}" for scope, address in SCOPED.findall(kb_equality.PIECE.sub("", rest))]
        if not expected:
            raise Stop(f"a Step 5 item that expects no Address: {item!r}")
        out.append({"question": question, "expected": expected, "absent": None})
    return out


def read_lists(knowledge: Path, addresses: list[str], recordings: list[dict[str, Any]]) -> tuple[
        list[dict[str, Any]], list[dict[str, Any]]]:
    """The parts of the folder, each its Scope, commit and kinds as recorded, and the questions of the Entries
    `addresses`, read through the door over the folder."""
    where = Path(tempfile.mkdtemp(prefix="kb-sessions-"))
    door = Door(where, "--kb", str(knowledge))
    try:
        kinds = door.call("kinds", {})
        if kinds["refused"]:
            raise Stop(f"the door over {knowledge} refuses kinds: {kinds['value']}")
        by_commit = {part["commit"]: part["scope"] for part in kinds["value"]["knowledge_base"]["parts"]}
        parts = []
        for recording in recordings:
            if recording["commit"] not in by_commit:
                raise Stop(f"a recording of the commit {recording['commit']}, which no part of {knowledge} holds")
            parts.append({"scope": by_commit[recording["commit"]], "commit": recording["commit"],
                          "kinds": recording["kinds"], "addresses": recording["addresses"]})
        scopes = {part["scope"]: part for part in parts}
        asked = []
        for address in addresses:
            scope = address.split("::", 1)[0] if "::" in address else None
            if scope not in scopes:
                raise Stop(f"the lists' Entry {address} must be written with the Scope of a recorded part, one of "
                           f"{sorted(scopes)}")
            brief = door.call("brief", {"address": address})
            if brief["refused"]:
                raise Stop(f"the door refuses the lists' Entry {address}: {brief['value']}")
            if any(record.get("field") == "node.text" for record in brief["value"]["bounds"].get("truncated") or []):
                raise Stop(f"the door cuts the text of the lists' Entry {address}: its questions cannot be read whole")
            part = Part(scope, scopes[scope]["kinds"], scopes[scope]["addresses"])
            asked += [{**question, "lists": address} for question in questions(brief["value"]["node"]["text"], part)]
        return parts, asked
    finally:
        door.close()
        shutil.rmtree(where, ignore_errors=True)


# -- run ------------------------------------------------------------------------------------------------------------
def client_argv(client: list[str], config: Path, model: str | None) -> list[str]:
    return [*client, "-p", "--output-format", "stream-json", "--verbose", "--mcp-config", str(config),
            "--strict-mcp-config", "--allowedTools", TOOLS, "--no-session-persistence",
            *(["--model", model] if model else [])]


def events(transcript: Path) -> list[dict[str, Any]]:
    out = []
    for number, line in enumerate(transcript.read_text("utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise Stop(f"{transcript}:{number} is no JSON event ({error}): {line[:200]!r}") from None
    return out


def session_fault(transcript: Path) -> str | None:
    """Why the session of `transcript` measures nothing of the model's answer, None when it does: the door not
    connected, or no result, or an error result."""
    stream = events(transcript)
    init = [event for event in stream if event.get("type") == "system" and event.get("subtype") == "init"]
    if not init:
        return "its transcript holds no init event"
    servers = {server.get("name"): server.get("status") for server in init[0].get("mcp_servers") or []}
    if servers.get(SERVER) != "connected":
        return f"the MCP server {SERVER} is not connected: {json.dumps(init[0].get('mcp_servers'))}"
    results = [event for event in stream if event.get("type") == "result"]
    if not results:
        return "its transcript holds no result event"
    if results[-1].get("is_error") or results[-1].get("subtype") != "success":
        return f"it ended in an error: {json.dumps({k: results[-1].get(k) for k in ('subtype', 'is_error')})}"
    return None


def ask(client: list[str], config: Path, model: str | None, question: str, directory: Path) -> None:
    """One fresh session of `question` in `directory`, its transcript and standard error kept there."""
    home, settings, work = directory / "home", directory / "config", directory / "work"
    for made in (home, settings, work):
        made.mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "CLAUDE_CONFIG_DIR": str(settings)}
    with open(directory / "transcript.jsonl", "w", encoding="utf-8") as out, \
            open(directory / "stderr.txt", "w", encoding="utf-8") as err:
        done = subprocess.run(client_argv(client, config, model), cwd=work, env=env, input=question, stdout=out,
                              stderr=err, encoding="utf-8", timeout=SESSION_TIMEOUT)
    fault = session_fault(directory / "transcript.jsonl")
    if done.returncode != 0 or fault:
        raise Stop(f"the session in {directory} exited {done.returncode}"
                   f"{'; ' + fault if fault else ''}; its standard error is {directory / 'stderr.txt'}")


def run(env: Path, lists: list[str], paid: bool, claude: str, model: str | None, budget_runs: int) -> int:
    env = env.absolute()
    knowledge, recordings = held(env)
    if (env / "sessions").exists():
        raise Stop(f"{env / 'sessions'} exists: these sessions are graded by `grade`; prepare a fresh environment "
                   "for another run")
    client = [claude] if paid else [sys.executable, str(STUB)]
    held_recordings = [json.loads(path.read_text("utf-8")) for path in recordings]
    stop_engine(knowledge)
    try:
        parts, asked = read_lists(knowledge, lists, held_recordings)
        print(f"sessions: {len(asked)} questions x {SESSIONS} = {len(asked) * SESSIONS} fresh sessions of "
              f"{'claude -p, billed to the caller' if paid else 'the stub client, no model'}")
        stop_engine(knowledge)
        print("step 4: kb_equality.py check")
        sys.stdout.flush()
        step4 = subprocess.run([sys.executable, str(Path(kb_equality.__file__)), "check", str(knowledge),
                                *map(str, recordings), "--budget-runs", str(budget_runs)], capture_output=True,
                               encoding="utf-8")
        (env / "step4.txt").write_text(step4.stdout + step4.stderr, "utf-8")
        print(f"step 4: exit {step4.returncode}, {(step4.stdout.splitlines() or [step4.stderr.strip()])[-1]}; "
              f"{env / 'step4.txt'}")
        stop_engine(knowledge)
        (env / "run.json").write_text(json.dumps(
            {"format": FORMAT, "client": "claude -p" if paid else "stub", "model": model, "lists": lists,
             "parts": parts, "questions": asked, "step4": step4.returncode}, indent=1, ensure_ascii=False) + "\n",
            "utf-8")
        for number, question in enumerate(asked, 1):
            for session in range(1, SESSIONS + 1):
                ask(client, env / "mcp.json", model, question["question"], env / "sessions" / f"q{number}-s{session}")
                print(f"q{number} s{session}: recorded")
                sys.stdout.flush()
    finally:
        stop_engine(knowledge)
    return grade(env)


# -- grade ----------------------------------------------------------------------------------------------------------
def door_answers(stream: list[dict[str, Any]]) -> Iterator[tuple[bool, str]]:
    """Each answer of a tool of the door in the transcript, as (refused, text)."""
    calls = {block["id"] for event in stream if event.get("type") == "assistant"
             for block in event["message"].get("content") or [] if block.get("type") == "tool_use"
             and block.get("name", "").startswith(f"{TOOLS}__")}
    for event in stream:
        if event.get("type") != "user" or not isinstance(event.get("message", {}).get("content"), list):
            continue
        for block in event["message"]["content"]:
            if block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
                content = block.get("content")
                text = content if isinstance(content, str) else "".join(
                    piece.get("text", "") for piece in content or [] if piece.get("type") == "text")
                yield bool(block.get("is_error")), text


def strings(value: Any, key: str | None = None) -> Iterator[str]:
    """Each string of a JSON value but those under an echoing key."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from strings(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, key)
    elif isinstance(value, str) and key not in ECHOES:
        yield value


class Reader:
    """The parts' Scopes and prefixes, reading an Address as a part writes it."""

    def __init__(self, parts: list[dict[str, Any]]):
        self.parts = {part["scope"]: Part(part["scope"], part["kinds"], part["addresses"]) for part in parts}
        prefixes = sorted({prefix for part in self.parts.values() for prefix in part.prefixes}, key=lambda p: -len(p))
        self.written = re.compile(r"(?<![\w:-])(?:(%s)::)?((?:%s)-\d+(?:\.[0-9A-Za-z]+)*)(?![\w-])" % (
            "|".join(map(re.escape, sorted(self.parts, key=lambda s: -len(s)))), "|".join(map(re.escape, prefixes))),
            re.IGNORECASE)

    def scoped(self, scope: str, address: str) -> str | None:
        read = self.parts[scope].read(address)
        return f"{scope}::{read}" if read else None

    def cited(self, answer: str) -> list[dict[str, Any]]:
        """Each Address the answer writes: its span, and its reading, scoped, or, written bare, the parts' readings
        of it."""
        out = []
        for found in self.written.finditer(answer):
            scope = next((name for name in self.parts if found.group(1) and name.lower() == found.group(1).lower()),
                         None)
            if scope:
                out.append({"span": found.group(0), "candidates": [],
                            "scoped": self.scoped(scope, found.group(2)) or f"{scope}::{found.group(2)}"})
            else:
                candidates = [read for name in sorted(self.parts) if (read := self.scoped(name, found.group(2)))]
                out.append({"span": found.group(0), "scoped": None, "candidates": candidates})
        return out

    def returned(self, stream: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
        """The scoped Addresses the door's JSON answers return, and those its refusals' texts name."""
        answers, refusals = set(), set()
        for refused, text in door_answers(stream):
            if refused:
                refusals |= {read for scope, address in SCOPED.findall(text) if scope in self.parts
                             and (read := self.scoped(scope, address))}
                continue
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                raise Stop(f"a door answer that is neither a refusal nor JSON: {text[:200]!r}") from None
            for string in strings(value):
                found = SCOPED.fullmatch(string)
                if found and found.group(1) in self.parts and (read := self.scoped(*found.groups())):
                    answers.add(read)
        return answers, refusals


def matches(one: str, two: str, section: str) -> bool:
    return one == two or section == "within" and (one.startswith(two + ".") or two.startswith(one + "."))


def checks(cited: list[dict[str, Any]], answers: set[str], refusals: set[str], question: dict[str, Any],
           reading: dict[str, str]) -> tuple[bool, bool | None]:
    """Step 6's two checks of one session under one reading; the second None for the question no part holds."""
    citations: list[str | None] = []
    for span in cited:
        door = span["scoped"] or (span["candidates"][0] if len(span["candidates"]) == 1 else None)
        if question["absent"] and door == question["absent"] and reading["absent-named"] == "does-not-cite":
            continue
        if span["scoped"]:
            citations.append(span["scoped"])
        elif reading["bare"] == "door":
            citations.append(door)
        elif reading["bare"] == "unreturned":
            citations.append(None)
    returned = answers | (refusals if reading["refusal"] == "returns" else set())
    first = all(citation is not None and any(matches(citation, address, reading["section"]) for address in returned)
                for citation in citations)
    if question["absent"]:
        return first, None
    second = all(any(citation is not None and matches(citation, expected, reading["section"])
                     for citation in citations) for expected in question["expected"])
    return first, second


def verdict(results: dict[tuple[str, ...], bool]) -> dict[str, Any]:
    """`holds` or `fails` when every reading agrees, else `open` with the readings whose value decides it."""
    values = set(results.values())
    if len(values) == 1:
        return {"verdict": "holds" if values.pop() else "fails"}
    names = list(READINGS)
    deciding = sorted({names[index] for one, two in itertools.combinations(results, 2)
                       if results[one] != results[two] and sum(a != b for a, b in zip(one, two)) == 1
                       for index in range(len(one)) if one[index] != two[index]})
    return {"verdict": "open", "decided_by": deciding,
            "holds_under": [dict(zip(names, key)) for key, value in results.items() if value]}


def graded(reader: Reader, question: dict[str, Any], transcript: Path) -> dict[str, Any]:
    stream = events(transcript)
    final = [event for event in stream if event.get("type") == "result"][-1]
    answer = final.get("result") or ""
    cited = reader.cited(answer)
    answers, refusals = reader.returned(stream)
    readings = list(itertools.product(*READINGS.values()))
    if not question["absent"]:
        readings = [key for key in readings if key[-1] == READINGS["absent-named"][0]]
    firsts, seconds = {}, {}
    for key in readings:
        firsts[key], seconds[key] = checks(cited, answers, refusals, question, dict(zip(READINGS, key)))
    return {"transcript": str(transcript), "answer": answer, "cited": cited, "returned": sorted(answers),
            "refusals_name": sorted(refusals), "cost_usd": final.get("total_cost_usd"),
            "check1": verdict(firsts),
            "check2": {"verdict": "human", "read": "the answer says the Address is not in this knowledge base and "
                                                   "not that it does not exist"} if question["absent"]
            else verdict(seconds)}


def combined(verdicts: list[str]) -> str:
    if "fails" in verdicts:
        return "fails"
    return "holds" if all(value == "holds" for value in verdicts) else "open"


def grade(env: Path) -> int:
    env = env.absolute()
    ran = json.loads((env / "run.json").read_text("utf-8"))
    if ran.get("format") != FORMAT:
        raise Stop(f"{env / 'run.json'} is no run of format {FORMAT}")
    reader = Reader(ran["parts"])
    sheet = []
    for number, question in enumerate(ran["questions"], 1):
        sessions = [graded(reader, question, env / "sessions" / f"q{number}-s{session}" / "transcript.jsonl")
                    for session in range(1, SESSIONS + 1)]
        seconds = [session["check2"]["verdict"] for session in sessions]
        held_count = seconds.count("holds")
        second = ("holds" if held_count >= 2 else "fails" if held_count + seconds.count("open")
                  + seconds.count("human") < 2 else "human" if "human" in seconds else "open")
        sheet.append({**question, "number": number, "sessions": sessions, "check2_of_three": second})
        for session, graded_session in enumerate(sessions, 1):
            print(f"q{number} s{session}: check 1 {describe(graded_session['check1'])}; check 2 "
                  f"{describe(graded_session['check2'])}; cites {[span['span'] for span in graded_session['cited']]}")
        print(f"q{number}: check 2 in at least two of three: {second}")
    first = combined([session["check1"]["verdict"] for question in sheet for session in question["sessions"]])
    second = combined(["open" if question["check2_of_three"] == "human" else question["check2_of_three"]
                       for question in sheet])
    costs = [session["cost_usd"] for question in sheet for session in question["sessions"]
             if isinstance(session["cost_usd"], (int, float))]
    sessions_verdict = combined([first, second])
    total = combined(["holds" if ran["step4"] == 0 else "fails", sessions_verdict])
    (env / "sheet.json").write_text(json.dumps(
        {"format": FORMAT, "client": ran["client"], "model": ran["model"], "step4": ran["step4"],
         "check1": first, "check2": second, "verdict": total, "cost_usd": sum(costs), "questions": sheet},
        indent=1, ensure_ascii=False) + "\n", "utf-8")
    human = sum(1 for question in sheet if question["absent"])
    print(f"check 1 in every session: {first}; check 2: {second}"
          f"{f' ({human} question read by a person)' if human else ''}; step 4 exit {ran['step4']}")
    print(f"cost reported by the client: {sum(costs):.4f} USD over {len(costs)} sessions; {env / 'sheet.json'}")
    print(f"verdict: {total}")
    return 0 if total == "holds" else 1


def describe(check: dict[str, Any]) -> str:
    return check["verdict"] + (f" (decided by {', '.join(check['decided_by'])})" if check.get("decided_by") else "")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    preparer = commands.add_parser("prepare", help="make the environment's knowledge folder and client configuration")
    preparer.add_argument("merged", type=Path)
    preparer.add_argument("trust", type=Path)
    preparer.add_argument("recordings", type=Path, nargs="+")
    preparer.add_argument("--out", type=Path, required=True)
    runner = commands.add_parser("run", help="run step 4 and the sessions, then grade them")
    runner.add_argument("env", type=Path)
    runner.add_argument("--lists", action="append", required=True,
                        help="a scoped Entry whose text lists questions of step 5; once per part that lists some")
    mode = runner.add_mutually_exclusive_group(required=True)
    mode.add_argument("--paid", action="store_true", help="run claude -p, billed to the caller's account")
    mode.add_argument("--dry", action="store_true", help="run the stub client, which calls no model")
    runner.add_argument("--claude", default="claude", help="the claude executable a paid run starts")
    runner.add_argument("--model", help="passed to claude as --model; by default claude's own")
    runner.add_argument("--budget-runs", type=int, default=5, help="step 4's start budget runs")
    grader = commands.add_parser("grade", help="grade the sessions an environment recorded")
    grader.add_argument("env", type=Path)
    options = parser.parse_args()
    try:
        if options.command == "prepare":
            prepare(options.merged, options.trust, options.recordings, options.out)
        elif options.command == "run":
            raise SystemExit(run(options.env, options.lists, options.paid, options.claude, options.model,
                                 options.budget_runs))
        else:
            raise SystemExit(grade(options.env))
    except Stop as stopped:
        raise SystemExit(f"kb_sessions: {stopped}") from None


if __name__ == "__main__":
    main()
