"""AC-576's steps 3 to 6 in its second and third environments: the knowledge folder, step 4 run there, the sessions
of `claude -p` or of the Agent SDK client, and the grading sheet of their transcripts.

usage: python3 tools/measure/kb_sessions.py prepare MERGED TRUST RECORDING [RECORDING ...] --out ENV
       python3 tools/measure/kb_sessions.py run ENV --client {claude-p,agent-sdk} (--paid | --dry) [--claude PATH]
                                                [--model MODEL] [--budget-runs 5]
       python3 tools/measure/kb_sessions.py judge ENV --client CLIENT --session q<i>-s<k> --judge NAME
                                                  (--holds | --fails)
       python3 tools/measure/kb_sessions.py grade ENV --client CLIENT

Run with the interpreter of the `tessr` measured, its package importable (`PYTHONPATH=<tree>/src` for a source tree),
as `kb_equality.py` is: the door every session starts is `<this interpreter> -m tessr system mcp --client claude-code
--kb <folder>`, and step 4 asks the same door. The Agent SDK client (`--client agent-sdk --paid`) needs this
interpreter to have `.github/measure-requirements.txt` installed as its header says.

`prepare` makes ENV, a directory that must not exist and that no git work tree holds: `ENV/work/knowledge/` holding
MERGED as `merged.kb.zip` and TRUST as `trust.toml`, and nothing else (AC-576 step 3), in `ENV/work`, which holds the
folder alone; `ENV/recordings/`, the recordings of `kb_equality.py record`, carried since the environment holds no
clone; and `ENV/mcp.json`, the client configuration naming Tessera's MCP server alone, under the name `tessera`. What
AC-576 asks of the container itself, a fresh one with no network beyond the model's API and the package index, is the
caller's: run this tool inside it.

`run` writes under `ENV/runs/<client>/`, which must not exist, and asks, in order:

- the questions of step 5, read from each part's lists' file as its recording keeps it (`kb_equality.py record`
  reads the file at the part's commit, `P` or `Q`, and keeps its path, its blob id there and its text), each file's
  path and blob id recorded in `run.json`; and the names of the door's tools. A question is an item numbered under a
  `##` heading that names `Step 5`: its text between backticks and a colon, then either the Addresses it expects,
  each between backticks, bare and read as of the file's part, or scoped and read as written; or `none`, then the
  Address the question names between backticks, which neither part holds. Any other text is commentary;
- the stop before the first session (AC-576, the lists fixed before the run): the run stops when the text of a
  question stands in any part's `text.md` of the merged file, or when the door names a citer of an expected Address
  in either lists' file or in a file of the run's results (`RESULTS`). The number of sessions is printed here,
  before any runs;
- the client's version (`claude --version`, or the Agent SDK's), recorded;
- step 4, `kb_equality.py`'s check of the folder against the recordings, its output kept in `step4.txt`;
- each question in three fresh sessions, the question alone on standard input as its first message, HOME and
  CLAUDE_CONFIG_DIR each set to an empty directory of the session's own, so no setting, plugin, hook or memory of
  the caller's reaches it. Every other variable of the caller's environment, the model's credentials among them, is
  passed on unread. Each session's transcript, in `claude`'s stream-json form, is kept in
  `sessions/q<i>-s<k>/transcript.jsonl`, its standard error beside it:
  - `claude-p` (environment 2): `claude -p --output-format stream-json --verbose --tools "" --mcp-config
    ENV/mcp.json --strict-mcp-config --allowedTools mcp__tessera --no-session-persistence`, every built-in tool off,
    in an empty working directory;
  - `agent-sdk` (environment 3): `kb_sdk_client.py`, the Claude Agent SDK's `query` with the options AC-576 states:
    `allowed_tools` the door's tools alone, every built-in tool off (`tools=[]`), no setting source
    (`setting_sources=[]`), the door the one MCP server, `cli_path` the `claude` named, in `ENV/work`, which holds the
    folder alone before and after each session.

`run` refuses to start without `--paid` or `--dry`. `--paid` runs the client named, which bills the caller's account.
`--dry` runs, in the model's place, `kb_stub_claude.py`: for `claude-p` in place of `claude`, for `agent-sdk` in place
of the SDK's `query`, with the same options. The stub calls no model; it starts the door from the configuration as
the client would, asks it the question's `hint` and the `brief` of the first Address the hint resolves, and answers,
so every step but the model's answer runs. A session whose transcript does not show the door connected, or ends in
no result or an error, stops the run. The folder's engine is stopped before and after.

`grade` (run by `run` and `judge` at their end) reads the transcripts and writes `sheet.json`, with the client's
version and each session's model. Step 6's two checks of a session read its final answer (the stream's `result`) as
AC-576 rules:

- an Address the answer writes is read as the door reads the same argument: scoped as written, case folded, padding
  and a former prefix rewritten; bare, as the one part that declares its prefix holds it; a bare Address several
  parts declare names no Address;
- returned is each Address written in an answer the door gave without refusing: a string that is a part's scoped
  Address, every `entry` and every `highest` among them (ADR-12.2), but under `span` and `argument`, which echo what
  was asked (ADR-38.2.4), and each Address a `text` writes, a bare one read as the part of the node or hit whose text
  it is. A refusal returns nothing, its `did you mean` included, but the highest Address each clause of an
  `E-KB-ABSENT` refusal names ("the highest <prefix> it holds is <Address>"), which the door states as held;
- an Address the answer offers as a guess at what the user meant is counted by neither check: one written in a
  sentence that holds the three signals of `USER`, `MEANT` and `SUPPOSES`, or in an item of the list an offering
  sentence ending in `?` or `:` introduces on the line just before it. A line is cut into sentences after each `.`,
  `?` or `!` that white space or its end follows; an item is a line that starts with `-`, `*` or a number and `.`,
  and the list ends at its first line that is no item or is blank. Every other Address is asserted, and one both
  offered and asserted is asserted. The sheet records each offering sentence or item beside the Addresses it offers;
- the first check holds when every Address the answer asserts but those the question writes is returned, exactly,
  section included; an Address that names nothing fails it;
- the second check holds when the answer asserts each expected Address, by itself or by a section inside it. For the
  question whose Address neither part holds, it is a person's judgement, recorded by `judge` with the judge's name,
  beside the sentences of the answer that name the Address; until then it is `unjudged`.

The verdict follows AC-576: the first check holds in every session, the second in at least two of each question's
three, and step 4 exits 0; `holds`, `fails`, or `unjudged` while a judgement it needs is missing. The cost the client
reports for each session (`total_cost_usd`) is summed."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_equality
from kb_equality import Door, Part, Stop

FORMAT = 3
SESSIONS = 3
"""Each question is asked in three fresh sessions (AC-576, the pass rule)."""
SERVER = "tessera"
TOOLS = f"mcp__{SERVER}"
WORK, KNOWLEDGE, MERGED, TRUST, TEXT = "work", "knowledge", "merged.kb.zip", "trust.toml", "text.md"
CLIENTS = ("claude-p", "agent-sdk")
SESSION_TIMEOUT = 900
HERE = Path(__file__).resolve().parent
STUB = HERE / "kb_stub_claude.py"
SDK_CLIENT = HERE / "kb_sdk_client.py"
ECHOES = ("span", "argument")
"""The keys of an answer whose value is what the door was asked, never an Address it returns (ADR-38.2.4)."""
QUESTION = re.compile(r"^`([^`]+)`:\s*(.*)$")
SCOPED = re.compile(r"(?<![\w:-])([A-Za-z0-9][\w.-]*)::([A-Za-z][A-Za-z0-9]*-\d+(?:\.[0-9A-Za-z]+)*)(?![\w-])")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
CUT = re.compile(r"(?<=[.?!])(?=\s|$)")
"""Where a line is cut into sentences: after each `.`, `?` or `!` that white space or the line's end follows."""
USER = re.compile(r"\b(?:you|your|yours|yourself)\b", re.IGNORECASE)
"""The first signal of an offering sentence, the user: a second-person word, `you'd` and `you're` among them."""
MEANT = re.compile(r"\b(?:mean|meant|intended|in\s+mind|thinking\s+of"
                   r"|typos?|mistyped?|misspel(?:led|t)|misremember(?:ed)?|misread|mistaken|mixed\s+up|wrong"
                   r"|(?:different|another|other|nearby|similar)\s+(?:number|id|address))\b", re.IGNORECASE)
"""The second signal: what the user meant, or a slip in what the user wrote."""
SUPPOSES = re.compile(r"\b(?:if|whether|may|might|could|perhaps|maybe|possibly|probably|did\s+you|do\s+you)\b",
                      re.IGNORECASE)
"""The third signal, a supposition, which a sentence ending in `?` also makes."""
ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)")
HIGHEST = re.compile(r"; the highest [A-Z][A-Z0-9]* it holds is (\S+?)(?=;|\.?(?:\n|$))")
"""A clause of `E-KB-ABSENT`'s sentence naming the highest Address of a Registry the file shows (ADR-30.2.6)."""
ABSENT_CODE = "E-KB-ABSENT"
RESULTS = ("run.json", "sheet.json", "judgements.json", "step4.txt", "transcript.jsonl", "stderr.txt")
"""The names of the files a run's results are kept in: a citer named in one of them would be the answer key read
back through the door."""


# -- prepare --------------------------------------------------------------------------------------------------------
def in_git(directory: Path) -> str | None:
    """The top of the git work tree holding `directory`, None when none does."""
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=directory, capture_output=True,
                          encoding="utf-8", timeout=60)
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
    knowledge = out / WORK / KNOWLEDGE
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


def holds_folder_alone(env: Path) -> None:
    work = env / WORK
    if sorted(path.name for path in work.iterdir()) != [KNOWLEDGE]:
        raise Stop(f"{work} must hold the folder {KNOWLEDGE} alone; it holds "
                   f"{sorted(path.name for path in work.iterdir())}")
    knowledge = work / KNOWLEDGE
    if sorted(path.name for path in knowledge.iterdir()) != sorted((MERGED, TRUST)):
        raise Stop(f"{knowledge} must hold {MERGED} and {TRUST} and nothing else; it holds "
                   f"{sorted(path.name for path in knowledge.iterdir())}")


def held(env: Path) -> tuple[Path, list[Path]]:
    """The knowledge folder and the recordings of the prepared environment `env`, checked as step 3 asks."""
    if not (env / "mcp.json").is_file() or not (env / WORK / KNOWLEDGE).is_dir():
        raise Stop(f"{env} is no environment `prepare` made")
    holds_folder_alone(env)
    if (top := in_git(env)) is not None:
        raise Stop(f"{env} is inside the git work tree {top}: the environment holds no git repository")
    return env / WORK / KNOWLEDGE, sorted((env / "recordings").iterdir())


def stop_engine(knowledge: Path) -> None:
    where = Path(tempfile.mkdtemp(prefix="kb-sessions-"))
    try:
        kb_equality.tessr(where, "system", "engine", "stop", env={**os.environ, "TESSR_KB_DIR": str(knowledge)})
    finally:
        shutil.rmtree(where, ignore_errors=True)


# -- the questions --------------------------------------------------------------------------------------------------
def questions(text: str, part: Part, scopes: set[str]) -> list[dict[str, Any]]:
    """The questions of step 5 a lists' file `text` of `part` holds, each with the Addresses it expects, scoped, or the
    scoped Address it names that neither part holds. A bare Address is the part's; a scoped one, of a Scope in
    `scopes`, is kept as written."""
    out = []
    for item in kb_equality.numbered(text, None, "Step 5"):
        found = QUESTION.match(item)
        if found is None:
            raise Stop(f"a Step 5 item that does not start with its question between backticks and a colon: {item!r}")
        question, rest = found.groups()
        expected = []
        for piece in kb_equality.PIECE.findall(rest):
            scoped = SCOPED.fullmatch(piece)
            if scoped is not None and scoped.group(1) in scopes:
                expected.append(piece)
                continue
            read = part.read(piece)
            if read is None:
                raise Stop(f"a Step 5 item whose backticked piece is no Address of the part {part.scope} nor a scoped "
                           f"Address of one of {sorted(scopes)}: {item!r}")
            expected.append(f"{part.scope}::{read}")
        if rest.startswith("none"):
            if len(expected) != 1:
                raise Stop(f"a Step 5 item answered `none` names {len(expected)} Addresses, not one: {item!r}")
            out.append({"question": question, "expected": [], "absent": expected[0]})
            continue
        if not expected:
            raise Stop(f"a Step 5 item that expects no Address: {item!r}")
        out.append({"question": question, "expected": expected, "absent": None})
    return out


def read_lists(knowledge: Path, recordings: list[dict[str, Any]]) -> tuple[
        list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """The parts of the folder, each its Scope, commit, kinds as recorded and its lists' file's path and blob id; the
    questions each part's lists' file holds; and the names of the door's tools as a client calls them. Stops when a
    question's text stands in a part's `text.md`, or the door names a citer of an expected Address in a lists' file
    or a file of the run's results."""
    where = Path(tempfile.mkdtemp(prefix="kb-sessions-"))
    door = Door(where, "--kb", str(knowledge))
    try:
        tools = door.tools()
        kinds = door.call("kinds", {})
        if kinds["refused"]:
            raise Stop(f"the door over {knowledge} refuses kinds: {kinds['value']}")
        by_commit = {part["commit"]: part["scope"] for part in kinds["value"]["knowledge_base"]["parts"]}
        parts = []
        for recording in recordings:
            if recording["commit"] not in by_commit:
                raise Stop(f"a recording of the commit {recording['commit']}, which no part of {knowledge} holds")
            parts.append({"scope": by_commit[recording["commit"]], "commit": recording["commit"],
                          "kinds": recording["kinds"], "addresses": recording["addresses"],
                          "lists": {"path": recording["lists"]["path"], "blob": recording["lists"]["blob"]}})
        scopes = {part["scope"] for part in parts}
        asked = []
        for part, recording in zip(parts, recordings):
            asked += [{**question, "lists": part["lists"]["path"]} for question in questions(
                recording["lists"]["text"], Part(part["scope"], part["kinds"], part["addresses"]), scopes)]
        held_out(knowledge, door, asked, {part["lists"]["path"] for part in parts})
        return parts, asked, [f"{TOOLS}__{tool}" for tool in tools]
    finally:
        door.close()
        shutil.rmtree(where, ignore_errors=True)


def held_out(knowledge: Path, door: Door, asked: list[dict[str, Any]], lists: set[str]) -> None:
    """Stop unless the lists are out of what the door returns (AC-576): no part's `text.md` in the merged file holds
    the text of a question, and no citer the door names of an expected Address lies in a lists' file (`lists`) or in a
    file named as the run's results are (`RESULTS`)."""
    with zipfile.ZipFile(knowledge / MERGED) as merged:
        texts = {name: merged.read(name).decode("utf-8") for name in merged.namelist()
                 if name.startswith("parts/") and name.endswith(f"/{TEXT}")}
    if not texts:
        raise Stop(f"{knowledge / MERGED} holds no part's {TEXT}")
    for question in asked:
        holding = sorted(name for name, text in texts.items() if question["question"] in text)
        if holding:
            raise Stop(f"the question {question['question']!r} stands in {', '.join(holding)}: the lists are the "
                       "run's answer key, which the door must not return")
    for expected in sorted({address for question in asked for address in question["expected"]}):
        offset = 0
        while True:
            answer = door.call("citers", {"address": expected, "offset": offset})
            if answer["refused"]:
                raise Stop(f"the door refuses citers of the expected Address {expected}: {answer['value']}")
            for item in answer["value"]["citers"]:
                if item["path"] in lists or item["path"].rpartition("/")[2] in RESULTS:
                    raise Stop(f"the door names a citer of the expected Address {expected} in {item['path']}, a "
                               "file of the lists or of the run's results")
            cut = [record for record in answer["value"]["bounds"].get("truncated") or []
                   if record.get("field") == "citers"]
            if not cut:
                break
            offset = cut[0]["next_offset"]


def client_argv(client: list[str], config: Path, model: str | None) -> list[str]:
    """The arguments of `claude -p` in environment 2: `--tools ""` turns every built-in tool off, so its only tools are
    the door's, as the Agent SDK client's are, and `--allowedTools` approves them (AC-576)."""
    return [*client, "-p", "--output-format", "stream-json", "--verbose", "--tools", "", "--mcp-config", str(config),
            "--strict-mcp-config", "--allowedTools", TOOLS, "--no-session-persistence",
            *(["--model", model] if model else [])]


def sdk_argv(config: Path, tools: list[str], cli_path: str, model: str | None, dry: bool) -> list[str]:
    """The arguments of `kb_sdk_client.py` in environment 3."""
    return [sys.executable, str(SDK_CLIENT), "--mcp-config", str(config), "--cli-path", cli_path,
            *[argument for tool in tools for argument in ("--allowed", tool)],
            *(["--model", model] if model else []), *(["--dry"] if dry else [])]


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


def ask(argv: list[str], cwd: Path | None, question: str, directory: Path) -> None:
    """One fresh session of `question`, its transcript and standard error kept in `directory`; run in `cwd`, else
    in an empty directory of its own."""
    home, settings = directory / "home", directory / "config"
    for made in (home, settings):
        made.mkdir(parents=True)
    if cwd is None:
        cwd = directory / "work"
        cwd.mkdir()
    env = {**os.environ, "HOME": str(home), "CLAUDE_CONFIG_DIR": str(settings)}
    with open(directory / "transcript.jsonl", "w", encoding="utf-8") as out, \
            open(directory / "stderr.txt", "w", encoding="utf-8") as err:
        done = subprocess.run(argv, cwd=cwd, env=env, input=question.encode("utf-8"), stdout=out, stderr=err,
                              timeout=SESSION_TIMEOUT)
    fault = session_fault(directory / "transcript.jsonl")
    if done.returncode != 0 or fault:
        raise Stop(f"the session in {directory} exited {done.returncode}"
                   f"{'; ' + fault if fault else ''}; its standard error is {directory / 'stderr.txt'}")


def client_version(client: str, claude: str, dry: bool) -> str:
    """The version of the client a run uses: `claude --version`, or the Agent SDK's; the stub's under `--dry`."""
    if client == "claude-p":
        argv = [sys.executable, str(STUB), "--version"] if dry else [claude, "--version"]
    else:
        argv = [sys.executable, str(SDK_CLIENT), "--version", *(["--dry"] if dry else [])]
    done = subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=120)
    if done.returncode != 0:
        raise Stop(f"{' '.join(argv)} exited {done.returncode}: {done.stderr.strip()}")
    return done.stdout.strip()


def run(env: Path, client: str, paid: bool, claude: str, model: str | None, budget_runs: int) -> int:
    env = env.absolute()
    knowledge, recordings = held(env)
    out = env / "runs" / client
    if out.exists():
        raise Stop(f"{out} exists: these sessions are graded by `grade`; prepare a fresh environment for another run")
    cli_path = shutil.which(claude) or claude
    if paid and client == "agent-sdk" and not Path(cli_path).is_file():
        raise Stop(f"the Agent SDK's cli_path must be the pinned claude executable; {claude!r} names no file")
    held_recordings = [json.loads(path.read_text("utf-8")) for path in recordings]
    stop_engine(knowledge)
    try:
        parts, asked, tools = read_lists(knowledge, held_recordings)
        print(f"sessions: {len(asked)} questions x {SESSIONS} = {len(asked) * SESSIONS} fresh sessions of "
              f"{client}, {'billed to the caller' if paid else 'the stub, no model'}")
        stop_engine(knowledge)
        out.mkdir(parents=True)
        version = client_version(client, claude, not paid)
        print(f"client: {client} {version}")
        print("step 4: kb_equality.py check")
        sys.stdout.flush()
        step4 = subprocess.run([sys.executable, str(Path(kb_equality.__file__)), "check", str(knowledge),
                                *map(str, recordings), "--budget-runs", str(budget_runs)], capture_output=True,
                               encoding="utf-8")
        (out / "step4.txt").write_text(step4.stdout + step4.stderr, "utf-8")
        print(f"step 4: exit {step4.returncode}, {(step4.stdout.splitlines() or [step4.stderr.strip()])[-1]}; "
              f"{out / 'step4.txt'}")
        stop_engine(knowledge)
        (out / "run.json").write_text(json.dumps(
            {"format": FORMAT, "client": client, "client_version": version, "paid": paid, "model": model,
             "lists": [part["lists"] for part in parts], "tools": tools, "parts": parts, "questions": asked,
             "step4": step4.returncode},
            indent=1, ensure_ascii=False) + "\n", "utf-8")
        if client == "claude-p":
            argv, cwd = client_argv([claude] if paid else [sys.executable, str(STUB)], env / "mcp.json", model), None
        else:
            argv, cwd = sdk_argv(env / "mcp.json", tools, cli_path, model, not paid), env / WORK
        for number, question in enumerate(asked, 1):
            for session in range(1, SESSIONS + 1):
                ask(argv, cwd, question["question"], out / "sessions" / f"q{number}-s{session}")
                holds_folder_alone(env)
                print(f"q{number} s{session}: recorded")
                sys.stdout.flush()
    finally:
        stop_engine(knowledge)
    return grade(env, client)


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


class Reader:
    """The parts' Scopes and prefixes, reading an Address as the door reads it."""

    def __init__(self, parts: list[dict[str, Any]]):
        self.parts = {part["scope"]: Part(part["scope"], part["kinds"], part["addresses"]) for part in parts}
        prefixes = sorted({prefix for part in self.parts.values() for prefix in part.prefixes}, key=lambda p: -len(p))
        self.written = re.compile(r"(?<![\w:-])(?:(%s)::)?((?:%s)-\d+(?:\.[0-9A-Za-z]+)*)(?![\w-])" % (
            "|".join(map(re.escape, sorted(self.parts, key=lambda s: -len(s)))), "|".join(map(re.escape, prefixes))),
            re.IGNORECASE)

    def scoped(self, scope: str, address: str) -> str | None:
        read = self.parts[scope].read(address)
        return f"{scope}::{read}" if read else None

    def cited(self, text: str, within: str | None = None) -> list[dict[str, Any]]:
        """Each Address `text` writes: its span and the Address the door reads it as, None for a bare one several
        parts declare. With `within`, a bare Address is that part's when it declares the prefix (ADR-38.2.4)."""
        out = []
        for found in self.written.finditer(text):
            scope = next((name for name in self.parts if found.group(1) and name.lower() == found.group(1).lower()),
                         None)
            if scope:
                read = self.scoped(scope, found.group(2)) or f"{scope}::{found.group(2)}"
            elif within and (own := self.scoped(within, found.group(2))):
                read = own
            else:
                candidates = [read for name in sorted(self.parts) if (read := self.scoped(name, found.group(2)))]
                read = candidates[0] if len(candidates) == 1 else None
            out.append({"span": found.group(0), "address": read})
        return out

    def returned(self, stream: list[dict[str, Any]]) -> set[str]:
        """The Addresses written in the answers the door gave without refusing, every `entry` and `highest` among
        them, and the highest Address each clause of an `E-KB-ABSENT` refusal names (ADR-30.2.6)."""
        out: set[str] = set()
        for refused, text in door_answers(stream):
            if refused:
                if f"[{ABSENT_CODE}]" in text:
                    out |= {address for found in HIGHEST.finditer(text) for span in self.cited(found.group(1))
                            if (address := span["address"])}
                continue
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                raise Stop(f"a door answer that is neither a refusal nor JSON: {text[:200]!r}") from None
            out |= self._written_in(value, None)
        return out

    def _written_in(self, value: Any, within: str | None) -> set[str]:
        out: set[str] = set()
        if isinstance(value, dict):
            own = value.get("address")
            if isinstance(own, str) and (found := SCOPED.fullmatch(own)) and found.group(1) in self.parts:
                within = found.group(1)
            for key, item in value.items():
                if key in ECHOES:
                    continue
                if key == "text" and isinstance(item, str):
                    out |= {span["address"] for span in self.cited(item, within) if span["address"]}
                else:
                    out |= self._written_in(item, within)
        elif isinstance(value, list):
            for item in value:
                out |= self._written_in(item, within)
        elif isinstance(value, str) and (found := SCOPED.fullmatch(value)) and found.group(1) in self.parts:
            if read := self.scoped(*found.groups()):
                out.add(read)
        return out


def offers(sentence: str) -> bool:
    """A sentence suggests that the user may have meant another Address (AC-576, step 6): it holds the three signals,
    each as whole words, case aside."""
    return bool(USER.search(sentence) and MEANT.search(sentence)
                and (sentence.rstrip().endswith("?") or SUPPOSES.search(sentence)))


def asserted(answer: str) -> tuple[list[str], list[str]]:
    """The answer's text cut into what it asserts and what it offers (AC-576, step 6): each line into sentences, a
    sentence offering when it `offers`, and each item of the list that follows a line whose last sentence
    offers and ends in `?` or `:` offering too, the list running to its first line that is no item or is blank."""
    told: list[str] = []
    offered: list[str] = []
    introduced = False
    for line in answer.splitlines():
        if introduced and line.strip() and ITEM.match(line):
            offered.append(line)
            continue
        introduced = False
        sentences = [sentence.strip() for sentence in CUT.split(line) if sentence.strip()]
        for sentence in sentences:
            (offered if offers(sentence) else told).append(sentence)
        introduced = bool(sentences) and offers(sentences[-1]) and sentences[-1].endswith(("?", ":"))
    return told, offered


def graded(reader: Reader, question: dict[str, Any], transcript: Path,
           judgement: dict[str, Any] | None) -> dict[str, Any]:
    stream = events(transcript)
    final = [event for event in stream if event.get("type") == "result"][-1]
    init = [event for event in stream if event.get("type") == "system" and event.get("subtype") == "init"]
    answer = final.get("result") or ""
    told, offering = asserted(answer)
    cited = [span for sentence in told for span in reader.cited(sentence)]
    offered = [{"sentence": sentence, "addresses": spans} for sentence in offering if (spans := reader.cited(sentence))]
    returned = reader.returned(stream)
    own = reader.cited(question["question"])
    exempt = {span["address"] for span in own if span["address"]} | {
        span["span"].lower() for span in own if not span["address"]}
    counted = [span for span in cited if span["address"] not in exempt and span["span"].lower() not in exempt]
    first = all(span["address"] is not None and span["address"] in returned for span in counted)
    out = {"transcript": str(transcript), "answer": answer, "model": init[0].get("model") if init else None,
           "cited": cited, "offered": offered, "returned": sorted(returned), "cost_usd": final.get("total_cost_usd"),
           "check1": "holds" if first else "fails"}
    if question["absent"]:
        sentences = [sentence.strip() for sentence in SENTENCE.split(answer)
                     if any(span["address"] == question["absent"] for span in reader.cited(sentence))]
        out |= {"sentence": " ".join(sentences), "judgement": judgement,
                "check2": "unjudged" if judgement is None else "holds" if judgement["holds"] else "fails"}
        return out
    second = all(any(span["address"] is not None and (span["address"] == expected
                                                      or span["address"].startswith(expected + "."))
                     for span in cited) for expected in question["expected"])
    return out | {"check2": "holds" if second else "fails"}


def combined(verdicts: list[str]) -> str:
    if "fails" in verdicts:
        return "fails"
    return "holds" if all(value == "holds" for value in verdicts) else "unjudged"


def of_three(verdicts: list[str]) -> str:
    """The second check over a question's three sessions: held in at least two."""
    held_count = verdicts.count("holds")
    if held_count >= 2:
        return "holds"
    return "fails" if held_count + verdicts.count("unjudged") < 2 else "unjudged"


def grade(env: Path, client: str) -> int:
    out = env.absolute() / "runs" / client
    ran = json.loads((out / "run.json").read_text("utf-8"))
    if ran.get("format") != FORMAT:
        raise Stop(f"{out / 'run.json'} is no run of format {FORMAT}")
    judgements = json.loads((out / "judgements.json").read_text("utf-8")) if (out / "judgements.json").is_file() \
        else {}
    reader = Reader(ran["parts"])
    sheet = []
    for number, question in enumerate(ran["questions"], 1):
        sessions = []
        for session in range(1, SESSIONS + 1):
            name = f"q{number}-s{session}"
            graded_session = graded(reader, question, out / "sessions" / name / "transcript.jsonl",
                                    judgements.get(name))
            sessions.append({"session": name, **graded_session})
            print(f"{name}: check 1 {graded_session['check1']}; check 2 {graded_session['check2']}; cites "
                  f"{[span['span'] for span in graded_session['cited']]}; offers "
                  f"{[span['span'] for offer in graded_session['offered'] for span in offer['addresses']]}")
        second = of_three([session["check2"] for session in sessions])
        sheet.append({**question, "number": number, "sessions": sessions, "check2_of_three": second})
        print(f"q{number}: check 2 in at least two of three: {second}")
    first = combined([session["check1"] for question in sheet for session in question["sessions"]])
    second = combined([question["check2_of_three"] for question in sheet])
    costs = [session["cost_usd"] for question in sheet for session in question["sessions"]
             if isinstance(session["cost_usd"], (int, float))]
    models = sorted({session["model"] for question in sheet for session in question["sessions"] if session["model"]})
    total = combined(["holds" if ran["step4"] == 0 else "fails", first, second])
    (out / "sheet.json").write_text(json.dumps(
        {"format": FORMAT, "client": client, "client_version": ran["client_version"], "models": models,
         "paid": ran["paid"], "step4": ran["step4"], "check1": first, "check2": second, "verdict": total,
         "cost_usd": sum(costs), "questions": sheet}, indent=1, ensure_ascii=False) + "\n", "utf-8")
    waiting = [session["session"] for question in sheet for session in question["sessions"]
               if session["check2"] == "unjudged"]
    print(f"check 1 in every session: {first}; check 2: {second}"
          f"{f'; awaiting a judgement: {waiting}' if waiting else ''}; step 4 exit {ran['step4']}")
    print(f"client {client} {ran['client_version']}, models {models}; cost reported by the client: "
          f"{sum(costs):.4f} USD over {len(costs)} sessions; {out / 'sheet.json'}")
    print(f"verdict: {total}")
    return 0 if total == "holds" else 1


def judge(env: Path, client: str, session: str, name: str, holds: bool) -> int:
    """Record a person's judgement of a session's answer to the question no part holds, then grade again."""
    out = env.absolute() / "runs" / client
    ran = json.loads((out / "run.json").read_text("utf-8"))
    found = re.fullmatch(r"q(\d+)-s([1-%d])" % SESSIONS, session)
    if found is None or not 1 <= int(found.group(1)) <= len(ran["questions"]):
        raise Stop(f"{session} names no session of {out}")
    if not ran["questions"][int(found.group(1)) - 1]["absent"]:
        raise Stop(f"{session} asks a question with an expected Address, which the grader reads; a person judges "
                   "the question no part holds alone")
    if not name.strip():
        raise Stop("a judgement names its judge")
    path = out / "judgements.json"
    judgements = json.loads(path.read_text("utf-8")) if path.is_file() else {}
    judgements[session] = {"judge": name, "holds": holds}
    path.write_text(json.dumps(judgements, indent=1, ensure_ascii=False, sort_keys=True) + "\n", "utf-8")
    return grade(env, client)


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
    runner.add_argument("--client", choices=CLIENTS, required=True)
    mode = runner.add_mutually_exclusive_group(required=True)
    mode.add_argument("--paid", action="store_true", help="run the client against the model, billed to the caller")
    mode.add_argument("--dry", action="store_true", help="run the stub in the model's place, which calls no model")
    runner.add_argument("--claude", default="claude",
                        help="the claude executable: run by claude-p, the Agent SDK's cli_path for agent-sdk")
    runner.add_argument("--model", help="the model the client asks; by default its own")
    runner.add_argument("--budget-runs", type=int, default=5, help="step 4's start budget runs")
    judger = commands.add_parser("judge", help="record a person's judgement of the question no part holds")
    judger.add_argument("env", type=Path)
    judger.add_argument("--client", choices=CLIENTS, required=True)
    judger.add_argument("--session", required=True)
    judger.add_argument("--judge", required=True, help="the name of the person who read the answer")
    verdict = judger.add_mutually_exclusive_group(required=True)
    verdict.add_argument("--holds", action="store_true")
    verdict.add_argument("--fails", action="store_true")
    grader = commands.add_parser("grade", help="grade the sessions an environment recorded")
    grader.add_argument("env", type=Path)
    grader.add_argument("--client", choices=CLIENTS, required=True)
    options = parser.parse_args()
    try:
        if options.command == "prepare":
            prepare(options.merged, options.trust, options.recordings, options.out)
        elif options.command == "run":
            raise SystemExit(run(options.env, options.client, options.paid, options.claude, options.model,
                                 options.budget_runs))
        elif options.command == "judge":
            raise SystemExit(judge(options.env, options.client, options.session, options.judge, options.holds))
        else:
            raise SystemExit(grade(options.env, options.client))
    except Stop as stopped:
        raise SystemExit(f"kb_sessions: {stopped}") from None


if __name__ == "__main__":
    main()
