"""The command `/mnemosyne`: the owner writes that word alone in a comment of a pull request, and Mnemosyne, one agent
on the Claude Platform, reads what the pull request changes in the knowledge files and answers in one comment. Run by
`.github/workflows/mnemosyne.yml` alone; CONTRIBUTING.md, "The command /mnemosyne", is its use and its setup.

    python3 -I ci/mnemosyne.py read     # check the caller, the change and the caps, have it read, post the answer
    python3 -I ci/mnemosyne.py ended    # after `read`, however it ended: stop a reading left running, and say so

Who may call. The workflow's condition and `calls` below read the same facts from the event GitHub wrote, never from the
comment's text: the comment is new, on a pull request, and its author, the event's sender, the run's actor and whoever
started this attempt are all the owner, by number and by name. Anybody else's comment starts no job. The Claude Platform
checks the owner's number once more, in GitHub's signed token (below).

No key. The job holds none and no secret of GitHub's names one: GitHub signs an identity token for this run, the
platform exchanges it for one that lasts minutes, and only for a run of this workflow file on the Default branch, in the
environment `mnemosyne`, that the owner started. No token is ever printed: `clean` takes them out of every text.

What the agent sees is one archive this script builds from git objects: the knowledge diff, the head's tree and the base
of each changed file, no link, nothing under `.claude`. The repository is not mounted in its session, because the
platform loads the skills of a mounted repository as instructions, and a stranger may write the head. A pull request's
title, text and comments are not given. What the agent can do is run commands in a container that reaches no network and
holds no credential, then answer: a call is refused when the platform's environment lets the container out. Nothing it
leaves there is fetched but its last message, which is posted as a code block: it mentions nobody and links nothing. The
runner's log holds it only when GitHub took it from nobody (`Call.post`).

What it may cost. Each session is created with a budget the platform enforces before each request it makes to the model,
and the request that crosses it completes. The platform has no setting that bounds what one request reads or writes, so
the model's own limits do: CONTRIBUTING.md says what that makes in dollars. The day's spending is not kept here: it is
the sum the platform reports for every session of the workspace since midnight UTC, a session still running counted at
its whole budget, and a call whose cap does not fit in what is left is refused before anything is spent. One run goes at
a time (`concurrency`), the next waits, and a head already read is not read again. The workspace's monthly limit, set in
the Console, is the real ceiling.

What was paid for is not lost, nor paid for in silence. An answer is written on the disk, then posted, the same text
until GitHub takes it. A session is asked for under a title no other has, so one whose creation got no reply is found
by it and stopped."""

from __future__ import annotations

import http.client
import importlib.util
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SPEC = importlib.util.spec_from_file_location("validator", Path(__file__).resolve().with_name("validator.py"))
validator = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(validator)
Refusal = validator.Refusal

OWNER, OWNER_ID = "coderoast-dev", 268995561
"""The one caller. The number too: a name given up on GitHub can be taken by somebody else."""
WORD = "/mnemosyne"
BOT = "github-actions[bot]"
MARK = re.compile(r"<!-- mnemosyne: call (\d+), head ([0-9a-f]{40}), (read|not read) -->")
"""The first line of an answer: the comment that called, the head, and whether it was read."""
KNOWLEDGE = ("docs", "src/tessr/manual", "README.md", "CONTRIBUTING.md", "AGENTS.md")
"""What a reading judges: the diff holds these paths alone."""
SEARCHED = (*KNOWLEDGE, "src", "ci", ".github", ".tessera/registries.toml", "action.yml")
"""What the agent may look into: no test, whose quotations of the criteria would fill every search."""
MODEL = {"id": "claude-sonnet-5-6", "effort": "medium"}
TOOLS = [{"type": "agent_toolset_20260401",
          "default_config": {"enabled": False, "permission_policy": {"type": "always_allow"}},
          "configs": [{"name": name, "enabled": True} for name in ("bash", "read", "glob", "grep")]}]
"""No web tool, and no call that waits for an approval nobody would give."""
DIFF_LIMIT = 150_000
"""How many characters of diff one reading takes, about 50,000 tokens: 37 of the 40 pull requests that changed knowledge
among the 60 merged before 2026-12-24 are under it."""
TREE_LIMIT = 60_000_000
ANSWER_LIMIT = 15_000
WIDTH = 110
READING_SECONDS = 900
DRAIN_SECONDS = 60
POLL_SECONDS = 10
ENDED = ("idle", "terminated")
"""The states of a session that spends nothing more. `rescheduling` is none of them: the platform is about to retry."""
BETA = "managed-agents-2026-04-01"
VERSION = "2026-10-21"
AUDIENCE = "https://api.anthropic.com"
SETTINGS = ("ANTHROPIC_ORGANIZATION_ID", "ANTHROPIC_FEDERATION_RULE_ID", "MNEMOSYNE_AGENT_ID",
            "MNEMOSYNE_ENVIRONMENT_ID")
"""The environment's variables: names of things, none a secret."""
SECRETS: list[str] = []
"""Every token this process was given or got."""


def taken(name: str) -> str:
    """The credential `name`, out of the environment, so that no child process is given it."""
    value = os.environ.pop(name, "")
    if value:
        SECRETS.append(value)
    return value


def clean(text: object) -> str:
    shown = str(text)
    for value in SECRETS:
        shown = shown.replace(value, "***")
    return shown


def say(text: object) -> None:
    validator.say("mnemosyne", clean(text))


def money(cents: int) -> str:
    return f"${cents / 100:.2f}"


def cap(name: str) -> int:
    """A cap of the workflow's, in cents."""
    return round(float(os.environ[name]) * 100)


# -- who calls ----------------------------------------------------------------------------------------------------------

def calls(event: dict, env: dict[str, str]) -> str:
    """Why this run answers nobody, or "". It repeats the workflow's condition: a change that loosens one alone still
    finds the other."""
    comment, issue, sender = (event.get(key) or {} for key in ("comment", "issue", "sender"))
    author = comment.get("user") or {}
    if env.get("GITHUB_EVENT_NAME") != "issue_comment" or event.get("action") != "created":
        return "the event is not a new comment"
    if not issue.get("pull_request"):
        return "the comment is on an issue, not on a pull request"
    if any((who.get("id"), who.get("login"), who.get("type")) != (OWNER_ID, OWNER, "User") for who in (author, sender)):
        return "the comment is not the owner's"
    if comment.get("performed_via_github_app"):
        return "an application wrote the comment in the owner's name"
    if env.get("GITHUB_ACTOR_ID") != str(OWNER_ID) or env.get("GITHUB_TRIGGERING_ACTOR") != OWNER:
        return "somebody else started this run"
    if not str(comment.get("body") or "").startswith(WORD):
        return "the comment does not call"
    return ""


# -- what it reads ------------------------------------------------------------------------------------------------------

def changed(git_dir: str, base: str, head: str) -> tuple[list[str], str]:
    """The knowledge files that differ between `base` and `head`, and their diff. No attribute or driver a tree could
    name hides a line of it."""
    options = ("--no-renames", "--no-ext-diff", "--no-textconv", "--text", "--no-color")
    names = validator.git(git_dir, "diff", *options, "--name-only", "-z", base, head, "--", *KNOWLEDGE).stdout
    diff = validator.git(git_dir, "diff", *options, base, head, "--", *KNOWLEDGE).stdout
    return [name for name in names.split("\0") if name], diff


def files_of(git_dir: str, commit: str, paths: tuple[str, ...] | list[str]) -> list[tuple[str, str, int]]:
    """Each regular file of `commit` under `paths`: path, blob, size. No link, no submodule, nothing under `.claude`,
    where an agent looks for instructions."""
    listed = validator.git(git_dir, "--literal-pathspecs", "ls-tree", "-r", "-l", "-z", commit, "--", *paths).stdout
    found = []
    for line in filter(None, listed.split("\0")):
        about, path = line.split("\t", 1)
        mode, _, blob, size = about.split()
        if mode in ("100644", "100755") and ".claude" not in path.lower().split("/"):
            found.append((path, blob, int(size)))
    return found


def archive(git_dir: str, base: str, head: str, names: list[str], diff: str) -> bytes:
    """`change.diff`, `head/` and `base/`, read blob by blob: `git archive` would obey the head's `export-ignore`."""
    wanted = [("head/" + path, blob, size) for path, blob, size in files_of(git_dir, head, SEARCHED)]
    wanted += [("base/" + path, blob, size) for path, blob, size in files_of(git_dir, base, names)]
    if sum(size for _, _, size in wanted) > TREE_LIMIT:
        raise Refusal("Not read: the repository is too large for a reading",
                      f"Its texts and its code exceed {TREE_LIMIT // 1_000_000} MB at this head, which is unusual here.",
                      ["Look for a large file this pull request adds under `docs` or `src`."])
    answered = subprocess.run(["git", "-C", git_dir, "cat-file", "--batch"], check=True, capture_output=True,
                              input="".join(f"{blob}\n" for _, blob, _ in wanted).encode()).stdout
    packed, at = io.BytesIO(), 0
    with tarfile.open(fileobj=packed, mode="w:gz", format=tarfile.PAX_FORMAT) as tar:
        def add(path: str, data: bytes) -> None:
            entry = tarfile.TarInfo(path)
            entry.size, entry.mode = len(data), 0o644
            tar.addfile(entry, io.BytesIO(data))

        add("change.diff", diff.encode("utf-8", "surrogateescape"))
        for path, _, size in wanted:
            start = answered.index(b"\n", at) + 1
            add(path, answered[start:start + size])
            at = start + size + 1
    return packed.getvalue()


# -- the Claude Platform ------------------------------------------------------------------------------------------------

class Stay(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: followed, it would carry the token to another host."""

    def redirect_request(self, *_: object) -> None:
        return None


class Unsure(Refusal):
    """A write got no reply that says whether it was carried out."""


class Platform:
    """The few requests a reading needs, over HTTP with the standard library: the job that may spend installs nothing."""

    def __init__(self, asks: str) -> None:
        self.url = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
        self.open = urllib.request.build_opener(Stay).open
        self.asked, self.asks = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL", ""), asks
        self.token, self.until = "", 0.0

    def once(self, method: str, url: str, headers: dict, data: bytes | None) -> tuple[int, Any]:
        try:
            with self.open(urllib.request.Request(url, data=data, method=method, headers=headers), timeout=60) as answer:
                status, raw = answer.status, answer.read()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read()
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw[:200].decode("utf-8", "replace")

    def sign_in(self) -> str:
        """The platform's token, exchanged again a minute before it ends. GitHub's is good for one exchange."""
        if time.monotonic() < self.until:
            return self.token
        status, answer = self.once("GET", f"{self.asked}&audience={urllib.parse.quote(AUDIENCE, safe='')}",
                                   {"Authorization": f"Bearer {self.asks}"}, None)
        if status != 200:
            raise RuntimeError(f"GitHub gave this run no identity token: HTTP {status}")
        SECRETS.append(answer["value"])
        status, answer = self.once("POST", f"{self.url}/v1/oauth/token", {"Content-Type": "application/json"}, json.dumps({
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": answer["value"],
            "organization_id": os.environ["ANTHROPIC_ORGANIZATION_ID"],
            "federation_rule_id": os.environ["ANTHROPIC_FEDERATION_RULE_ID"]}).encode())
        if status != 200:
            raise Refusal("Not read: the Claude Platform does not admit this run",
                          "It answers every refusal of this kind alike, and keeps the reason for its owner.",
                          ["Open the [authentication history](https://platform.claude.com/keys/workload-identity"
                                      "?tab=history) and read why the last attempt was denied."], fault_shown(status, answer))
        SECRETS.append(answer["access_token"])
        self.token, self.until = answer["access_token"], time.monotonic() + max(int(answer["expires_in"]) - 60, 0)
        return self.token

    def call(self, method: str, path: str, body: dict | None = None, form: tuple[str, bytes] | None = None,
             again: bool = False) -> Any:
        """What the platform answers. Only a read, or a write that says `again`, is asked again when it fails: a session
        created twice is paid twice."""
        for pause in (*(validator.PAUSES if method == "GET" or again else ()), 0):
            headers = {"Authorization": f"Bearer {self.sign_in()}", "anthropic-version": VERSION, "anthropic-beta": BETA,
                       "Content-Type": form[0] if form else "application/json"}
            data = form[1] if form else None if body is None else json.dumps(body).encode()
            try:
                status, answer = self.once(method, f"{self.url}/v1/{path}", headers, data)
            except (OSError, http.client.HTTPException) as error:
                status, answer = 0, error
            if status == 200 and isinstance(answer, dict):
                return answer
            if not pause or status not in (0, 429, 500, 502, 503, 504, 529):
                break
            say(f"{method} {path.split('?')[0]}: {status or answer}: asked again in {pause} s")
            time.sleep(pause)
        unsure = method == "POST" and (status in (0, 200, 408) or status >= 500)
        raise (Unsure if unsure else Refusal)(
            "Not read: the Claude Platform refused a request",
            " ".join(filter(None, ("Mnemosyne reads on the Claude Platform, which answered with an error.", reason_of(answer)))),
            ["Look in the [Claude Console](https://platform.claude.com) for the cause: the credit balance, the workspace's"
             " spend limit, or an outage.", f"Then comment `{WORD}` again."],
            f"{method} {path.split('?')[0]}: {fault_shown(status, answer)}")

    def upload(self, name: str, data: bytes) -> str:
        """The archive, which the platform forgets after an hour."""
        edge = uuid.uuid4().hex
        body = (f'--{edge}\r\nContent-Disposition: form-data; name="expires_in_seconds"\r\n\r\n3600\r\n--{edge}\r\n'
                f'Content-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/gzip\r\n'
                "\r\n").encode() + data + f"\r\n--{edge}--\r\n".encode()
        return self.call("POST", "files", form=(f"multipart/form-data; boundary={edge}", body))["id"]

    def last(self, session: str, kind: str) -> dict:
        """The session's last event of one type, or {}."""
        query = urllib.parse.urlencode({"types[]": kind, "order": "desc", "limit": 1})
        return next(iter(self.call("GET", f"sessions/{session}/events?{query}")["data"]), {})

    def interrupt(self, session: str) -> None:
        """Said twice, it stops a session once."""
        self.call("POST", f"sessions/{session}/events", {"events": [{"type": "user.interrupt"}]}, again=True)

    def wait(self, session: dict, seconds: float) -> dict:
        """The session once it ended, or as it stands after `seconds`."""
        until = time.monotonic() + seconds
        while session["status"] not in ENDED and time.monotonic() < until:
            time.sleep(POLL_SECONDS)
            session = self.call("GET", f"sessions/{session['id']}")
        return session

    def today(self) -> Iterator[dict]:
        """Every session of the workspace created since midnight UTC, the newest first."""
        query = {"created_at[gte]": datetime.now(timezone.utc).strftime("%Y-%m-%dT00:00:00Z"),
                 "include_archived": "true", "limit": "100"}
        while True:
            answer = self.call("GET", f"sessions?{urllib.parse.urlencode(query)}")
            yield from answer["data"]
            if not answer.get("next_page"):
                return
            query["page"] = answer["next_page"]

    def titled(self, title: str) -> list[dict]:
        """The sessions of this title. The list may be a moment late, so an empty one is asked for again."""
        for pause in (*validator.PAUSES, 0):
            if found := [session for session in self.today() if session.get("title") == title]:
                break
            time.sleep(pause)
        return found


def fault(answer: Any) -> dict:
    error = answer.get("error") if isinstance(answer, dict) else None
    return error if isinstance(error, dict) else {}


def fault_shown(status: int, answer: Any) -> str:
    """What of the platform's error anybody may read: its status, its symbols and the request's number. Its message may
    name the workspace or the organization, and the log and the comment are public."""
    if not status:
        return f"no answer ({type(answer).__name__})"
    details = fault(answer).get("details")
    symbols = [fault(answer).get("type"), details.get("error_code") if isinstance(details, dict) else None,
               answer.get("request_id") if isinstance(answer, dict) else None]
    return ", ".join([f"HTTP {status}", *(text for text in symbols if re.fullmatch(r"\w{1,80}", str(text or "")))])


def reason_of(answer: Any) -> str:
    """The two causes the owner can mend, in this file's words."""
    said = str(fault(answer).get("message") or "").lower()
    if "credit balance" in said:
        return "The organization's credit balance is too low."
    if "usage limit" in said or "spend limit" in said or "spend_limit" in json.dumps(fault(answer).get("details")):
        return "A spend limit is reached."
    return ""


def cents(amount: Any) -> int | None:
    """An amount of the platform's, in cents, rounded up."""
    return math.ceil(float(amount["amount"])) if amount else None


def spent(session: dict) -> int:
    """What a session counts for in its day: its cost once it stopped, its whole budget until then or if none is told."""
    cost = cents((session.get("usage") or {}).get("list_cost"))
    whole = cents((session.get("budget") or {}).get("max_list_cost")) or 0
    return cost if cost is not None and session.get("status") in ENDED else max(cost or 0, whole)


# -- what a person reads ------------------------------------------------------------------------------------------------

def quoted(answer: str) -> str:
    """The agent's words as one code block, its long lines folded: nothing in it is a mention, a link, an image or HTML."""
    lines = []
    for line in validator.plain(clean(answer)).strip().splitlines():
        indent = line[:len(line) - len(line.lstrip())][:20]
        lines += textwrap.wrap(line, WIDTH, subsequent_indent=indent, break_long_words=False,
                               break_on_hyphens=False) or [""]
    shown = "\n".join(lines)
    if len(shown) > ANSWER_LIMIT:
        shown = shown[:ANSWER_LIMIT] + "\n(cut here: the answer was longer than a comment should be)"
    return validator.fenced(shown)


class Unposted(Exception):
    """GitHub did not take the answer. The log holds it."""


class Call:
    """One call: the comment that made it, the pull request, and what stands on the disk for `ended`: the head, the
    session and the `title` it was asked for under, whether it is `running`, what was `paid`, and the `text` to post."""

    def __init__(self, event: dict) -> None:
        self.api = validator.Api(taken("GH_TOKEN"), os.environ["GITHUB_REPOSITORY"])
        self.asks = taken("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
        self.id, self.number = int(event["comment"]["id"]), int(event["issue"]["number"])
        self.body, self.open = str(event["comment"]["body"]).strip(), event["issue"].get("state") == "open"
        self.signed: Platform | None = None
        self.state = Path(os.environ["RUNNER_TEMP"]) / "mnemosyne.json"
        self.held = json.loads(self.state.read_text("utf-8")) if self.state.exists() else {
            "head": "0" * 40, "title": "", "session": "", "running": False, "paid": "", "text": "", "answered": False}

    def platform(self) -> Platform:
        self.signed = self.signed or Platform(self.asks)
        return self.signed

    def keep(self, **facts: Any) -> None:
        self.held.update(facts)
        self.state.write_text(json.dumps(self.held), encoding="utf-8")

    def answers(self) -> list[tuple[dict, re.Match]]:
        """The answers already on this pull request. Anybody can write their first line: only the bot's count."""
        return [(comment, mark) for comment in self.api.pages(self.api.repo(f"issues/{self.number}/comments"))
                if (comment.get("user") or {}).get("login") == BOT
                and (mark := MARK.match(str(comment.get("body") or "")))]

    def answer(self, title: str, text: str, read: bool = False) -> None:
        """The one comment that answers this call, written over if the run is started again. What it says is on the disk
        before it is sent."""
        mark = f"<!-- mnemosyne: call {self.id}, head {self.held['head']}, {'read' if read else 'not read'} -->"
        self.keep(text=f"{mark}\n**{title}**\n\n{clean(text)}")
        self.post()
        say(title)

    def post(self) -> None:
        """Have GitHub take the text on the disk. It may write a comment and fail to say so: each try looks for the
        comment first and sends the same text, and the end is a look. A reading's answer is never written over by a failure's."""
        text = self.held["text"]
        for pause in (*validator.PAUSES, 0, None):
            try:
                mine = [(comment, found[3]) for comment, found in self.answers() if int(found[1]) == self.id]
                if any(same(comment["body"], text) or state == "read" != MARK.match(text)[3] for comment, state in mine):
                    return self.keep(answered=True)
                if pause is None:
                    break
                method, path = ("PATCH", f"issues/comments/{mine[0][0]['id']}") if mine else (
                    "POST", f"issues/{self.number}/comments")
                status, answer = self.api.call(method, self.api.repo(path), {"body": text})
                if status in (200, 201):
                    return self.keep(answered=True)
                why = f"HTTP {status}: {answer}"
            except (RuntimeError, OSError, http.client.HTTPException) as error:
                why = str(error)
            say(f"the answer is not posted yet: {why}")
            time.sleep(pause or 0)
        say(f"GitHub did not take this answer. Here it is, whole. If it is a reading, it is paid for: read it here, and"
            f" do not comment {WORD} again for the same commit.")
        say(text)
        raise Unposted


def same(posted: str, text: str) -> bool:
    return posted.replace("\r\n", "\n").strip() == text.strip()


# -- the commands -------------------------------------------------------------------------------------------------------

def reading(call: Call) -> None:
    """The whole of one call, or the Refusal that ends it. Nothing is spent before the session is created."""
    if call.body != WORD:
        raise Refusal("Not read: the command takes no words", f"`{WORD}` stands alone in its comment.",
                      [f"Comment `{WORD}` and nothing else."])
    if not call.open:
        raise Refusal("Not read: this pull request is closed", "Mnemosyne reads a pull request before it lands.")
    missing = [name for name in SETTINGS if not os.environ.get(name)]
    if missing:
        raise Refusal("Not read: the command is turned off, or not set up yet",
                      "The environment `mnemosyne` lacks " + ", ".join(f"`{name}`" for name in missing) + ".",
                      ["Give the environment its variables: CONTRIBUTING.md, \"The command /mnemosyne\"."])
    git_dir = os.environ["GITHUB_WORKSPACE"]
    pull = call.api.get(call.api.repo(f"pulls/{call.number}"))
    onto = pull["base"]["sha"]
    validator.fetch(git_dir, f"+refs/pull/{call.number}/head:refs/mnemosyne/head", onto)
    head = validator.git(git_dir, "rev-parse", "refs/mnemosyne/head^{commit}").stdout.strip()
    call.keep(head=head)
    for comment, mark in call.answers():
        if mark[2] == head and mark[3] == "read":
            if int(mark[1]) == call.id:
                return call.keep(answered=True)
            raise Refusal("Not read again: this head was already read",
                          f"[The answer]({comment['html_url']}) is about the same commit, {validator.code(head[:12])}.",
                          [f"Push a change, or delete that answer to have the same commit read again, then comment `{WORD}`."])
    base = validator.git(git_dir, "merge-base", onto, head, check=False).stdout.strip()
    if not base:
        raise Refusal("Not read: this branch shares no history with its base", "There is no change to compare.")
    names, diff = changed(git_dir, base, head)
    if not names:
        raise Refusal("Nothing to read: this pull request changes no knowledge file",
                      "Mnemosyne reads changes to " + ", ".join(f"`{path}`" for path in KNOWLEDGE) + ".")
    if len(diff) > DIFF_LIMIT:
        raise Refusal("Not read: the change is too large for one reading",
                      f"Its diff of the knowledge files holds {len(diff):,} characters, and a reading takes {DIFF_LIMIT:,}:"
                      " beyond that, the cap would stop it before it answers.",
                      [f"Comment `{WORD}` on the smaller pull requests this one gathers."])
    most, day = cap("USD_PER_CALL"), cap("USD_PER_DAY")
    platform = call.platform()
    before = sum(spent(session) for session in platform.today())
    if before + most > day:
        raise Refusal("Not read: the day's money is spent",
                      f"{money(before)} of {money(day)} is spent or held since midnight UTC, and a reading may take"
                      f" {money(most)}.",
                      [f"Comment `{WORD}` again after midnight UTC, or raise `USD_PER_DAY` in"
                       " `.github/workflows/mnemosyne.yml`."])
    if not closed(platform.call("GET", f"environments/{os.environ['MNEMOSYNE_ENVIRONMENT_ID']}")):
        raise Refusal("Not read: the agent's container could reach the network",
                      "The environment of the Claude Platform that `MNEMOSYNE_ENVIRONMENT_ID` names is not limited, or it"
                      " allows a host. The agent reads texts that strangers write, so its container reaches nothing.",
                      ["Create the environment again with the command CONTRIBUTING.md gives, `--config` included, and put"
                       " its id in the variable."])
    status, _ = call.api.call("POST", call.api.repo(f"issues/comments/{call.id}/reactions"), {"content": "eyes"})
    if status not in (200, 201):
        say(f"no reaction on the comment: HTTP {status}")
    packed = archive(git_dir, base, head, names, diff)
    say(f"{len(names)} files, {len(diff)} characters of diff, {len(packed)} bytes to send")
    file = platform.upload("pull.tgz", packed)
    title = (f"{WORD} #{call.number} {head[:12]} run {os.environ['GITHUB_RUN_ID']}."
             f"{os.environ.get('GITHUB_RUN_ATTEMPT') or 1}")
    call.keep(title=title)
    asked = {
        "agent": {"type": "agent_with_overrides", "id": os.environ["MNEMOSYNE_AGENT_ID"], "model": MODEL, "tools": TOOLS,
                  "system": Path(__file__).with_name("mnemosyne.md").read_text("utf-8"), "mcp_servers": [], "skills": []},
        "environment_id": os.environ["MNEMOSYNE_ENVIRONMENT_ID"],
        "title": title,
        "budget": {"type": "limit", "max_list_cost": {"amount": str(most), "currency": "USD"}},
        "resources": [{"type": "file", "file_id": file, "mount_path": "/pull.tgz"}],
        "initial_events": [{"type": "user.message", "content": [{"type": "text", "text":
            "Read the pull request in /mnt/session/uploads/pull.tgz and answer as your instructions say."}]}]}
    try:
        session = platform.call("POST", "sessions", asked)
    except Refusal as refusal:
        if not isinstance(refusal, Unsure):
            call.keep(title="")
        raise
    call.keep(session=session["id"], running=True)
    say(f"session {session['id']}, at most {money(most)}")
    session = platform.wait(session, READING_SECONDS)
    late = session["status"] not in ENDED
    if late:
        platform.interrupt(session["id"])
        session = platform.wait(session, DRAIN_SECONDS)
    cost = cents((session.get("usage") or {}).get("list_cost"))
    paid = f"It cost {money(cost)}." if cost is not None else "The platform has not told its cost yet."
    call.keep(running=session["status"] not in ENDED, paid=paid)
    ended = platform.last(session["id"], "session.status_idle") if session["status"] == "idle" else {}
    reason = "too late" if late else (ended.get("stop_reason") or {}).get("type", session["status"])
    if reason == "budget_reached":  # the request that crossed the cap may also have been the answer
        thread = platform.last(session["id"], "session.thread_status_idle")
        reason = "end_turn" if (thread.get("stop_reason") or {}).get("type") == "end_turn" else reason
    if reason != "end_turn":
        why = {"budget_reached": f"It reached the cap of a call, {money(most)}, before it answered.",
               "too late": f"It had not answered after {READING_SECONDS // 60} minutes, so it was stopped.",
               "refusal": "The model declined to read this change."}.get(
                   reason, f"Its session ended without an answer: {validator.code(reason)}.")
        raise Refusal("Not read: Mnemosyne stopped before it answered", f"{why} {paid}",
                      [f"Comment `{WORD}` again only if you accept to pay again: a smaller pull request costs less."])
    message = platform.last(session["id"], "agent.message")
    said = "".join(block.get("text", "") for block in message.get("content", []) if block.get("type") == "text")
    if not said.strip():
        raise Refusal("Not read: Mnemosyne ended without a word", paid, [f"Comment `{WORD}` again."])
    call.answer("Mnemosyne read this pull request's knowledge changes",
                f"{len(names)} file{'s' * (len(names) > 1)}, {validator.code(head[:12])} against {validator.code(base[:12])}."
                f" {paid} The day stands at {money(before + (cost if cost is not None else most))} of {money(day)}."
                f" This is advice: it approves and blocks nothing.\n\n{quoted(said)}", read=True)


def read() -> int:
    event = validator.event_read()
    if refused := calls(event, dict(os.environ)):
        say(f"no answer: {refused}")
        return 1
    call = Call(event)
    call.keep()
    try:
        try:
            reading(call)
        except Refusal as refusal:
            spending = stop(call)
            call.answer(refusal.what, refusal.told(*(() if spending in refusal.why else (spending,))))
        except Unposted:
            raise
        except Exception as error:  # noqa: BLE001: whatever stopped it, the caller is told
            say(f"{type(error).__name__}: {error}")
            call.answer("Not read: the command failed", failure(call))
            return 1
    except Unposted:
        return 1
    return 0


def closed(environment: dict) -> bool:
    """The platform's environment gives a container no way out."""
    config = environment.get("config") or {}
    network = config.get("networking") or {}
    return config.get("type") == "cloud" and network.get("type") == "limited" and not any(
        network.get(way) for way in ("allowed_hosts", "allow_package_managers", "allow_mcp_servers"))


def stop(call: Call) -> str:
    """End the reading this call may have left running, and say what the call spent or may have spent. A session whose
    creation got no reply is looked for by its title."""
    held, most = call.held, money(cap("USD_PER_CALL"))
    if not held["running"] and (held["session"] or not held["title"]):
        return held["paid"] or "This call spent nothing."
    bound = f"it costs {most} at most, and what its last request adds"
    try:
        platform = call.platform()
        found = [held["session"]] if held["session"] else [session["id"] for session in platform.titled(held["title"])]
        if not found:
            return (f"The platform did not say whether it started a reading, and lists none by the name"
                    f" {validator.code(held['title'])}. If one runs all the same, {bound}. Look for it in the Console,"
                    " Managed Agents, Sessions, before you call again.")
        for session in found:
            platform.interrupt(session)
        states = [platform.wait({"id": session, "status": "running"}, DRAIN_SECONDS) for session in found]
    except Exception as error:  # noqa: BLE001: the caller is told that it may still run
        say(f"the reading was not stopped: {type(error).__name__}: {error}")
        return f"A reading had started, and the command could not make sure that it stopped: {bound}."
    call.keep(session=found[0], running=any(state["status"] not in ENDED for state in states))
    if call.held["running"]:
        return f"A reading had started. It was told to stop, and had not yet: {bound}."
    costs = [cents((state.get("usage") or {}).get("list_cost")) for state in states]
    paid = (f"A reading had started. It was stopped, and it cost {money(sum(costs))}." if None not in costs else
            f"A reading had started. It was stopped, and the platform has not told its cost yet: {bound}.")
    call.keep(paid=paid)
    return paid


def failure(call: Call) -> str:
    return Refusal("", f"This is a fault of the command, not of the pull request. {stop(call)}",
                   [f"Open [the run]({validator.run_url()}), whose log says what stopped it."]).told()


def ended() -> int:
    """Whatever `read` could not finish: nothing, if it answered. An answer it could not post is posted now."""
    event = validator.event_read()
    if calls(event, dict(os.environ)):
        return 0
    call = Call(event)
    if call.held["answered"]:
        return 0
    try:
        if call.held["text"]:
            call.post()
        else:
            call.answer("Not read: the run was stopped before it answered", failure(call))
    except Unposted:
        return 1
    return 0


def main(argv: list[str]) -> int:
    commands = {"read": read, "ended": ended}
    if len(argv) != 2 or argv[1] not in commands:
        print(f"usage: mnemosyne.py {{{','.join(commands)}}}", file=sys.stderr)
        return 2
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
