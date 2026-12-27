"""The owner's approval validates what a pull request, or a stack of them, drafts, and one check, `verdict`, says whether
a head may land. Nothing here merges: the owner presses Merge. Both run from the Default branch's workflows
(`.github/workflows/validator.yml` and `verdict.yml`) in the environment `validation`, whose secrets are the GitHub
App's; CONTRIBUTING.md, "The owner's approval validates", is the flow.

    python3 -I ci/validator.py plan       # validator.yml, holding no credential: which layers, and whether each may be
    python3 -I ci/validator.py apply      # validator.yml, with the App's token: grant, commit, attest, move each branch,
                                          # or post the refusal on the head
    python3 -I ci/validator.py drafts     # verdict.yml, holding no credential: the plan of each head not read yet
    python3 -I ci/validator.py verdict    # verdict.yml, with the App's token: post `drafts`, the pull request's comment
                                          # and `verdict` on every layer of the stacks it is asked about
    python3 -I ci/validator.py drafting   # tests.yml, from the Default branch's checkout: whether the head holds drafts

Trust. Nothing here imports the repository's `src/`: whether a change to code needs a review is the owners' file's to
say, not this module's, so no step that holds the App's token runs the Default branch's `src/`. The validation runs
`tessr` from the commit `TESSR_COMMIT` that `validator.yml` pins, an owned file, checked to be in the Default branch's
history; Python runs it with `-P` and `PYTHONSAFEPATH`, so the pull request's tree, its working directory, puts no
module on its path. Nothing of that tree is executed, so a pull request that changes the gate is validated like any
other. Every fact a decision rests on is read again from the API or from git objects, never from the event.

A stack. A layer is an open pull request; the one below it is the pull request whose branch is its base, and a stack
is the layers GitHub links, from the one into the Default branch up. A review of a pull request in conflict with its
base starts no workflow, and a validation written on a layer puts the next in conflict: so the validator writes
nothing until an owner approved every layer below the first GitHub draft (`waits`), then validates them all in one
run, from the bottom up. `Run workflow` takes the layers up to the one it names. No layer is validated that lacks what
the layer below holds: its tree would undo it. A validation of an upper layer has two parents, its approved head and
the validated layer below.

What an approval covers (`covered`): the approved commit; the App's validation of a covered head, attested by the
App's own check run `validation`; a merge of a covered head with a commit of the Default branch or of the layer below
whose tree is exactly git's clean merge of the two. Nothing given, a review or a workflow run, before the base was
changed or force-pushed, or before a layer above another was reopened, counts (`reset_at`): the owner read another
change then.

The `verdict` check. The ruleset requires it from the App, which only the Default branch's workflows can act as. Each
run judges every layer of the stack, since nothing that happens on a layer starts a run on the ones above. It is a
success when all of these hold:
- the head holds no draft;
- every check the Default branch's rules require, but `verdict` itself, read from the host at each run (a rule that
  cannot be read fails it), is a job that completed with success on this head, in the latest workflow run of the event
  `pull_request` of this pull request, from the one workflow file of the Default branch that defines a job of that
  name, under the integration the rule names. A status or a check run a branch's own workflow posts is neither;
- when the change touches a path the owners' file of the Default branch gives an owner, an approval by one of that
  path's owners covers the head;
- the layer below, if any, is linked to it, is contained in the head and is a success itself.
An approval a push left behind is dismissed as the App, unless the head moved again meanwhile. Reading one pull request
may fail, by what it holds or by the host's fault: that one is then red, and the others of its stack are judged.

What a person reads. The App writes one comment on a pull request, and `verdict` alone writes it, whole at each run, from
what stands then: what its head drafts and what the validation waits for, or what was refused, why and what to do, or
what was granted. `apply` posts a refusal as the App's `validation`, failed, on the head, and the comment copies it. A
run of the validator that died says nothing: its end starts `verdict.yml`, which finds a stack that waits for nothing,
no word of that run, and posts the `validation` in its place (`say_stopped`). Whether numbers were granted is read from
the Ledger, never remembered. Every text of a pull request goes through `code` or `fenced`, and each printed line
through `say`.

What stays possible. An approval withdrawn after `moved_since` read it, in the seconds or minutes a run then takes to
grant, still grants. When `verdict` itself dies, nobody says so: its check stays absent or as it was, and any later run
posts it.

What a head drafts. `drafts`, holding no credential, runs the pinned build's `tessr draft stop --plan` on each head
whose plan is not read yet, and `verdict` posts what it found as the App's check run `drafts` on the head and as one
comment on the pull request, edited in place. The count is the layer's own: what the layers below draft is told apart.
A drafted ending (a retirement, a release, a restore or a relink, a line of `.tessera/moves`) is written by no
validation (ADR-34.2.11.7): it lands with the branch, and the first validation after the landing records it in the
Ledger; the comment and the check run name it, and it holds no head. The tests workflow reads the check run `drafts`
(`drafting`) and runs no test on a head that holds drafts: its job `linux` is then skipped, which the ruleset reads as
passing and `verdict` never does."""

from __future__ import annotations

import base64
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple

APP_SLUG = "coderoasted-tessera-validator"
"""The App's slug, its bot's login without `[bot]`. A check run is the App's when its `app.slug` is this."""
ATTESTATION = "validation"
"""The App's check run on a validation commit, `external_id` the head it validates, its first parent."""
HEADLINE = "Validate the draft"
VERDICT = "verdict"
WORKFLOWS = ".github/workflows/"
SKIP_CI = ("[skip ci]", "[ci skip]", "[no ci]", "[skip actions]", "[actions skip]")
OWNERS_FILES = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
"""The host reads the first of these that exists."""
COVER_DEPTH = 64
"""How many commits a coverage walk follows from the head before it gives up: far more than validation commits and
branch updates ever stack."""
MAIN = "refs/validator/main"
"""The Default branch, as this run last fetched it."""
TEXT_LIMIT = 60000
"""A check run's summary holds at most 65535 characters."""
DRAFTS = "drafts"
"""The App's check run on a head that says what it drafts: `neutral` when it holds drafts, `external_id` how many are its
own; `success` when it holds none; `failure` when its plan is refused."""
DRAFTS_WAIT = 600
"""How many seconds the tests workflow waits for the App's `drafts` on its head before it runs every test."""
DRAFTS_POLL = 15
MARK = "<!-- tessera: what this pull request drafts -->"
"""The first line of the App's one comment on a pull request, which `verdict` edits in place."""
LISTED = 50
"""How many drafted acts the comment and the check run name; the count names them all."""


TOKENS = ("APP_TOKEN", "READ_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")
"""The variables that may hold a credential: `tessr` is given none, and no text says one."""
DETAIL_LIMIT = 20000
"""How many characters of a tool's own words a refusal quotes: a comment holds 65536 at most."""
PLANS_LIMIT = 100_000
"""How many bytes the plans `drafts` hands to `verdict` hold at most: they are one environment variable there, and Linux
starts no process given one of 128 KiB."""
DRAFTS_SECONDS = 360
"""After how many seconds `drafts` leaves the heads not read yet to the next run: its job has ten minutes, and anybody may
open a pull request onto a layer."""
PAUSES = (2, 8, 20)
"""The seconds waited before each new try of a request GitHub failed to answer."""
PROVISIONAL = "[A-Za-z][A-Za-z0-9]*-draft-[0-9a-f]+-[0-9]+"
"""A Provisional id, for `git grep -E` and for `re`."""


class Refusal(Exception):
    """A reason this run stops, for somebody who never read this code: `what` it refuses, in one line that quotes nothing
    of a pull request; `why`, a sentence; `do`, the steps out, in order; `detail`, a tool's own words. `why` and `do` are
    Markdown, and what they quote of a pull request goes through `code`."""

    def __init__(self, what: str, why: str = "", do: Iterable[str] = (), detail: str = "") -> None:
        super().__init__(what)
        self.what, self.why, self.do, self.detail = what, why, list(do), detail

    def __str__(self) -> str:
        return self.what + (f"\n{self.detail}" if self.detail else "")

    def told(self, *facts: str) -> str:
        """What the pull request's comment and the check run say under `what`: why, the `facts`, what to do."""
        parts = [self.why, *facts]
        if self.do:
            parts.append("**What to do**\n\n" + "\n".join(f"{at}. {step}" for at, step in enumerate(self.do, 1)))
        if self.detail:
            parts.append("<details><summary>What the tool printed</summary>\n\n" + fenced(self.detail) + "\n\n</details>")
        return "\n\n".join(part for part in parts if part)


class Unread(RuntimeError):
    """What a head drafts could not be read, for a reason that is not the head's: the next run reads it again."""


class Wait(NamedTuple):
    """What a validation waits for: `short`, in the words of a title, and `step`, the act that brings it, in Markdown."""

    short: str
    step: str


# -- what a run prints --------------------------------------------------------------------------------------------------

def say(prefix: str, text: str) -> None:
    """Every line printed starts with `prefix`, so no text a pull request controls (a path, a branch, tessr's output
    quoting either) begins a line and is read as a workflow command. The runner reads its older form, `##[`, anywhere in
    a line, so that one is broken."""
    for line in plain(text).splitlines() or [""]:
        print(f"{prefix}: {line}".replace("##[", "## ["), flush=True)


def summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text.rstrip("\n") + "\n")


def plain(text: object) -> str:
    """`text` with no control character, no character that shows nothing or turns the order of the others, and no byte
    of a path that is not UTF-8, which nothing could send. A token is taken out of it too: git may print the URL that
    holds the App's when a push fails, and the runner hides it in its log alone, not in what is posted."""
    shown = str(text).replace("\r\n", "\n")
    for name in TOKENS:
        if value := os.environ.get(name):
            shown = shown.replace(value, "***")
    return "".join(char if char in "\n\t" or unicodedata.category(char)[0] != "C" else "\ufffd" for char in shown)


def code(text: object) -> str:
    """`text` as one Markdown code span, where a name mentions nobody and links nothing: a pull request's path cannot
    close it or break the line."""
    return "`" + (re.sub(r"[\n\t\u2028\u2029]", " ", plain(text)).replace("`", "'") or " ") + "`"


def fenced(text: str) -> str:
    """The first `DETAIL_LIMIT` characters of `text` as a Markdown code block no line of it can close."""
    shown = plain(text)
    if len(shown) > DETAIL_LIMIT:
        shown = shown[:DETAIL_LIMIT] + "\n(cut here: the run's log holds the rest)"
    fence = "`" * max(3, 1 + max(map(len, re.findall("`+", shown)), default=0))
    return f"{fence}\n{shown}\n{fence}"


# -- the host's API -----------------------------------------------------------------------------------------------------

class Api:
    def __init__(self, token: str, repository: str) -> None:
        self.token = token
        self.repository = repository
        self.url = os.environ.get("GITHUB_API_URL", "https://api.github.com")

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, object]:
        """What the host answers. A request it failed to answer, by its own fault, is made again after each of `PAUSES`;
        a new comment is not, since the first one may have been written."""
        for pause in () if method == "POST" and path.endswith("/comments") else PAUSES:
            try:
                status, answer = self.once(method, path, body)
            except OSError as error:
                status, answer = 0, error
            if status not in (0, 429, 500, 502, 503, 504):
                return status, answer
            say("github", f"{method} {path}: {status or answer}: asked again in {pause} s")
            time.sleep(pause)
        try:
            return self.once(method, path, body)
        except OSError as error:
            raise RuntimeError(f"{method} {path}: no answer: {error}") from error

    def once(self, method: str, path: str, body: dict | None) -> tuple[int, object]:
        url = path if path.startswith("https://") else f"{self.url}/{path.lstrip('/')}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "tessera-validator"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        try:
            return status, (json.loads(raw) if raw.strip() else None)
        except ValueError:  # a gateway's page
            return status, raw[:200].decode("utf-8", "replace")

    def get(self, path: str) -> object:
        status, answer = self.call("GET", path)
        if status != 200:
            raise RuntimeError(f"GET {path}: HTTP {status}: {answer}")
        return answer

    def pages(self, path: str, key: str | None = None) -> list:
        """Every item of a listed resource, 100 a page."""
        items: list = []
        page = 1
        while True:
            separator = "&" if "?" in path else "?"
            answer = self.get(f"{path}{separator}per_page=100&page={page}")
            batch = answer[key] if key else answer
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1

    def repo(self, path: str) -> str:
        return f"repos/{self.repository}/{path}"

    def graphql(self, query: str, variables: dict) -> dict:
        status, answer = self.call("POST", "graphql", {"query": query, "variables": variables})
        if status != 200 or not isinstance(answer, dict):
            raise RuntimeError(f"graphql: HTTP {status}: {answer}")
        if answer.get("errors"):
            raise RuntimeError("graphql: " + "; ".join(str(error.get("message")) for error in answer["errors"]))
        return answer["data"]


def send(api: Api, method: str, path: str, body: dict) -> dict:
    """What the host answers a write, or a Refusal with its reason."""
    status, answer = api.call(method, api.repo(path), body)
    if status not in (200, 201):
        raise Refusal("Not validated: GitHub refused a write of the validator",
                      "The validator writes the final numbers on the branch through GitHub, and GitHub refused one of its"
                      " requests, so the branch was left as it was.",
                      [again(), "If it is refused again, give what GitHub answered, below, to whoever maintains the"
                                " validator."], f"{method} {path}: HTTP {status}: {answer}")
    return answer


def quoted(name: str) -> str:
    """A branch's name in a URL: `#`, `%`, `?` and every letter outside ASCII would name another branch, or none."""
    return urllib.parse.quote(name, safe="/", errors="surrogateescape")


def again(number: int | None = None) -> str:
    """The step that runs the validator again, on the stack up to `number`."""
    named = f"the number {number}" if number else "the number of the highest pull request to validate"
    return (f"Run the validator again, which is safe at any time: open [validator]({repository_url()}/actions/workflows/"
            f"validator.yml), press **Run workflow** and give {named}.")


# -- the owners' file ---------------------------------------------------------------------------------------------------

def owners_rules(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """The rules of an owners' file, in order: each pattern and the logins it names, lowercased.

    Only the forms Tessera's own file uses are read: `*` alone, which owns every path, a pattern rooted at `/`, with no
    wildcard, and owners that are accounts. Any other rule refuses the whole file, since a rule misread here could leave a path unowned that the
    host owns, and that path's change would then need no approval to land."""
    rules = []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        if "#" in [field[:1] for field in fields]:
            fields = fields[:[field[:1] for field in fields].index("#")]
        if not fields:
            continue
        pattern, owners = fields[0], fields[1:]
        if pattern != "*" and (not pattern.startswith("/") or any(char in pattern for char in "*?[]\\!")
                               or pattern == "/"):
            raise Refusal(f"the owners' file's line {number} has a pattern this check does not read: {pattern}")
        for owner in owners:
            if not owner.startswith("@") or "/" in owner or len(owner) < 2:
                raise Refusal(f"the owners' file's line {number} names an owner this check does not read: {owner}")
        rules.append((pattern, tuple(owner[1:].lower() for owner in owners)))
    return rules


def owners_of(path: str, rules: list[tuple[str, tuple[str, ...]]]) -> tuple[str, ...]:
    """The owners of `path` by the last rule that matches it, as the host reads the file; none when no rule does."""
    found: tuple[str, ...] = ()
    for pattern, owners in rules:
        rooted = pattern[1:]
        if pattern == "*":
            matched = True
        elif rooted.endswith("/"):
            matched = path.startswith(rooted)
        else:
            matched = path == rooted or path.startswith(rooted + "/")
        if matched:
            found = owners
    return found


def owned_paths(paths: Iterable[str], rules: list[tuple[str, tuple[str, ...]]]) -> dict[str, tuple[str, ...]]:
    return {path: owners for path in paths if (owners := owners_of(path, rules))}


def read_owners(git_dir: str, commit: str) -> list[tuple[str, tuple[str, ...]]]:
    for name in OWNERS_FILES:
        shown = git(git_dir, "show", f"{commit}:{name}", check=False)
        if shown.returncode == 0:
            return owners_rules(shown.stdout)
    return []


# -- reviews ------------------------------------------------------------------------------------------------------------

def standing_approvals(reviews: list[dict], since: str = "") -> dict[str, tuple[str, int]]:
    """Each account whose latest deciding review approves: its login, lowercased, the commit it approved and the
    review's id. A comment decides nothing; a request for changes or a dismissal withdraws an earlier approval. A
    review submitted at `since` (`reset_at`) or before was given for another change and decides nothing: the host stamps
    whole seconds, and which of two events of one second came first is not known."""
    latest: dict[str, tuple[str, str, int]] = {}
    for review in reviews:
        if since and str(review.get("submitted_at") or "") <= since:
            continue
        state = review.get("state")
        login = str((review.get("user") or {}).get("login", "")).lower()
        if login and state in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[login] = (state, review.get("commit_id") or "", review["id"])
    return {login: (commit, review) for login, (state, commit, review) in latest.items() if state == "APPROVED"}


# -- coverage -----------------------------------------------------------------------------------------------------------

def holds(git_dir: str, commit: str, ancestor: str) -> bool:
    return git(git_dir, "merge-base", "--is-ancestor", ancestor, commit, check=False).returncode == 0


class Graph:
    """The facts coverage reads about a commit, from git objects and the App's check runs. `below` is the head of the
    layer below, if any."""

    def __init__(self, git_dir: str, main: str, attested: Callable[[str], str | None], below: str = "") -> None:
        self.git_dir = git_dir
        self.bases = [main, below] if below else [main]
        self.attested = attested
        self.known: dict[str, str | None] = {}

    def parents(self, commit: str) -> list[str]:
        return git(self.git_dir, "rev-list", "--parents", "-n", "1", commit).stdout.split()[1:]

    def validates(self, commit: str) -> str:
        """The head the App's validation commit `commit` validates, its first parent, or "" when it is no such commit."""
        parents = self.parents(commit)
        if commit not in self.known:
            self.known[commit] = self.attested(commit)
        return parents[0] if parents and self.known[commit] == parents[0] else ""

    def clean_merge(self, commit: str) -> bool:
        """Whether `commit` merges a commit of the Default branch or of the layer below, and changes nothing more."""
        parents = self.parents(commit)
        if len(parents) != 2 or not any(holds(self.git_dir, base, parents[1]) for base in self.bases):
            return False
        merged = git(self.git_dir, "merge-tree", "--write-tree", *parents, check=False)
        tree = git(self.git_dir, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
        return merged.returncode == 0 and merged.stdout.split("\n", 1)[0].strip() == tree


def covered(head: str, approved: str, graph: Graph) -> bool:
    """Whether an approval of `approved` covers `head`: the same commit, or one reached from it by the App's
    validation commits and clean merges of the Default branch or of the layer below, each on its first parent."""
    for _ in range(COVER_DEPTH):
        if head == approved:
            return True
        if graph.validates(head) or graph.clean_merge(head):
            head = graph.parents(head)[0]
        else:
            return False
    return False


def uncovered(owned: dict[str, tuple[str, ...]], approvals: dict[str, tuple[str, int]], head: str,
              graph: Graph) -> list[str]:
    """The owned paths no standing approval by one of their owners covers at `head`."""
    covering = {login for login, (commit, _) in approvals.items() if commit and covered(head, commit, graph)}
    return sorted(path for path, owners in owned.items() if not covering.intersection(owners))


# -- the required jobs --------------------------------------------------------------------------------------------------

def skips_ci(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in SKIP_CI) or any(
        line.strip().lower().replace(" ", "") == "skip-checks:true" for line in message.splitlines())


def of_this_pull_request(run: dict, pull: dict) -> bool:
    """Whether a workflow run of the event `pull_request` was started by this pull request. A run of a pull request
    from this repository names it, with its base; a fork's run names none and is matched by its head repository and
    branch, which `verdict` first checks no pull request into another base shares."""
    named = run.get("pull_requests") or []
    if named:
        return any(entry.get("number") == pull["number"] and (entry.get("base") or {}).get("ref") == pull["base"]["ref"]
                   for entry in named)
    head = pull["head"]["repo"]["full_name"]
    return head != pull["base"]["repo"]["full_name"] and run.get("head_branch") == pull["head"]["ref"] and \
        (run.get("head_repository") or {}).get("full_name") == head


def required_checks(api: Api, branch: str) -> list[tuple[str, int | None]]:
    """The checks the rules of `branch` require, `verdict` itself left out, each with the integration its rule names,
    read from the host now. A Refusal when they cannot be read, so whatever reads them fails closed."""
    status, answer = api.call("GET", api.repo(f"rules/branches/{urllib.parse.quote(branch, safe='')}?per_page=100"))
    if status != 200 or not isinstance(answer, list):
        raise Refusal(f"the rules of {branch} cannot be read (HTTP {status}), so no required check can be judged")
    rules = [rule for rule in answer if isinstance(rule, dict) and rule.get("type") == "required_status_checks"]
    if not rules:
        raise Refusal(f"the rules of {branch} require no status check, not even {VERDICT}: nothing says what to judge")
    found: dict[str, int | None] = {}
    try:
        for rule in rules:
            for check in rule["parameters"]["required_status_checks"]:
                context, integration = str(check["context"]), check.get("integration_id")
                found[context] = int(integration) if integration is not None else None
    except (KeyError, TypeError, ValueError) as error:
        raise Refusal(f"the rules of {branch} hold a required check this check does not read: {error!r}") from error
    return sorted((context, integration) for context, integration in found.items() if context != VERDICT)


def job_names(text: str) -> list[str]:
    """The check name of each job a workflow file defines: its `name`, or its id when it has none. Only the form
    this repository's workflows use is read: `jobs:` at the margin, each job's id indented two spaces, its `name`
    four; a name that is an expression names no fixed check."""
    names: list[str] = []
    in_jobs = False
    for line in text.splitlines():
        if line and not line.startswith((" ", "#")):
            in_jobs = line.rstrip() == "jobs:"
            continue
        if not in_jobs:
            continue
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":") and \
                not line.lstrip().startswith("#"):
            names.append(line.strip()[:-1])
        elif line.startswith("    name: ") and not line.startswith("     ") and names:
            named = line[len("    name: "):].strip().strip("'\"")
            names[-1] = "" if "${{" in named else named
    return [name for name in names if name]


def triggers(text: str) -> set[str]:
    """The events a workflow file names under `on`, in the forms this repository's workflows use: `on:` at the margin
    with each event indented two spaces, or `on: <event>` and `on: [<event>, ...]` on one line."""
    events: set[str] = set()
    in_on = False
    for line in text.splitlines():
        if line and not line.startswith((" ", "#")):
            key, _, rest = line.partition(":")
            rest = rest.split("#", 1)[0].strip()
            in_on = key.strip() == "on" and not rest
            if key.strip() == "on" and rest:
                events.update(event.strip() for event in rest.strip("[]").split(",") if event.strip())
            continue
        if in_on and line.startswith("  ") and not line.startswith("   ") and not line.lstrip().startswith("#"):
            events.add(line.strip().split(":", 1)[0])
    return events


def workflow_of(git_dir: str, commit: str) -> dict[str, list[str]]:
    """Each check name a job of the Default branch's workflows carries, and the files that define it."""
    listed = git(git_dir, "ls-tree", "--name-only", commit, WORKFLOWS).stdout.split("\n")
    found: dict[str, list[str]] = {}
    for path in sorted(path for path in listed if path.endswith((".yml", ".yaml"))):
        for name in job_names(git(git_dir, "show", f"{commit}:{path}").stdout):
            found.setdefault(name, []).append(path)
    return found


def required_jobs(api: Api, git_dir: str, branch: str, commit: str) -> list[tuple[str, str, int | None]]:
    """The required checks as jobs: the one workflow file of `commit` that defines each, its name, its integration.
    A Refusal when a check is no job of exactly one workflow file, or of one that no pull request runs, so the verdict
    fails closed and says which rule to change, never waits for a job that cannot come."""
    files = workflow_of(git_dir, commit)
    jobs = []
    for context, integration in required_checks(api, branch):
        defined = files.get(context, [])
        if len(defined) != 1:
            raise Refusal(f"the required check {context} is a job of {len(defined)} workflow files of {branch}, not one:"
                          f" {', '.join(defined) or 'none'}")
        if "pull_request" not in triggers(git(git_dir, "show", f"{commit}:{defined[0]}").stdout):
            raise Refusal(f"the required check {context} is a job of {defined[0]}, which no pull request runs: remove"
                          f" {context} from the required checks of {branch}'s rules")
        jobs.append((defined[0], context, integration))
    return jobs


def cancelled_twin(run: dict, runs: list[dict]) -> bool:
    """Whether `run`, one of `runs` of one workflow on one head, was cancelled on its first attempt while another of
    them, created in the same second, was not cancelled."""
    return run.get("conclusion") == "cancelled" and run.get("run_attempt") == 1 and bool(run.get("created_at")) and any(
        other.get("conclusion") != "cancelled" and other.get("created_at") == run["created_at"] for other in runs)


def judge_jobs(runs: list[dict], jobs_of: Callable[[dict], list[dict]], pull: dict, head: str,
               required: list[tuple[str, str, int | None]],
               integration_of: Callable[[dict], int | None], since: str = "") -> tuple[list, list]:
    """The required jobs on `head`: the ones still to come and the ones that failed, each as a line. Each is judged
    as a job of the latest run of its own workflow file, of this pull request, on this head: it counts once it has
    completed, whatever the run's other jobs still do, so a job no check requires never holds the verdict. A job
    skipped is a job that did not pass: the tests workflow skips `linux` on a head that drafts acts. A run cancelled on
    its first attempt is not the latest while another run of its workflow, created in the same second, was not cancelled.
    `required` holds each job's workflow file, name and the integration its rule names (None: any). A run created before
    `since` (`reset_at`) ran on another base and is not read: the host names its present base in every run's
    `pull_requests`, whatever base it ran against (measured on CodeRoasted/tessera#66, 2026-12-07)."""
    waiting, failed = [], []
    for path, job, integration in required:
        mine = [run for run in runs if run.get("event") == "pull_request" and run.get("head_sha") == head
                and str(run.get("path", "")).split("@", 1)[0] == path and of_this_pull_request(run, pull)
                and str(run.get("created_at") or "") >= since]
        if not mine:
            waiting.append(f"{job}: no run of {path} for this head since its base changed at {since}: push a commit"
                           if since else
                           f"{job}: no run of {path} for this head yet")
            continue
        run = max([found for found in mine if not cancelled_twin(found, mine)], key=lambda found: found["id"])
        if integration is not None and integration_of(run) != integration:
            failed.append(f"{job}: run {run['id']} is not of the integration {integration} its rule names")
            continue
        named = [found for found in jobs_of(run) if found.get("name") == job]
        if not named:
            if run.get("status") == "completed":
                failed.append(f"{job}: run {run['id']} of {path} has no job {job}")
            else:
                waiting.append(f"{job}: run {run['id']} is {run.get('status')}, and job {job} not started")
        elif any(found.get("status") != "completed" for found in named):
            waiting.append(f"{job}: job {job} of run {run['id']} is "
                           f"{', '.join(str(f.get('status')) for f in named if f.get('status') != 'completed')}")
        elif any(found.get("conclusion") != "success" for found in named):
            failed.append(f"{job}: run {run['id']} concluded {', '.join(str(f.get('conclusion')) for f in named)}")
    return waiting, failed


# -- git ----------------------------------------------------------------------------------------------------------------

def git(git_dir: str, *args: str, check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    """`git` in `git_dir`. A path that is not UTF-8 is read with its bytes kept, and `git` given it back reads them."""
    done = subprocess.run(["git", "-C", git_dir, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="surrogateescape", env=env, check=False)
    if check and done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: exit {done.returncode}: {done.stderr.strip()}")
    return done


def fetch(git_dir: str, *refs: str) -> None:
    """`refs` fetched from the repository, tried again after each of `PAUSES`."""
    for pause in (*PAUSES, 0):
        done = git(git_dir, "fetch", "--quiet", "--no-tags", "origin", *refs, check=not pause)
        if done.returncode == 0:
            return
        say("git", f"fetch: {done.stderr.strip()}: asked again in {pause} s")
        time.sleep(pause)


def fetch_pull(git_dir: str, number: int) -> None:
    fetch(git_dir, f"+refs/pull/{number}/head:refs/validator/pull/{number}",
          f"+refs/heads/{os.environ['DEFAULT_BRANCH']}:{MAIN}")


def changed_paths(git_dir: str, head: str, onto: str) -> list[str]:
    """Every path landing `head` on `onto` may change: what differs from any of their merge bases. There are several once
    `head` merged two commits of `onto` that neither holds the other: a head that kept one side alone differs in nothing
    from that side, and landing it would undo the other."""
    paths = set()
    for base in git(git_dir, "merge-base", "--all", onto, head).stdout.split():
        paths.update(git(git_dir, "diff", "--name-only", "--no-renames", "-z", base, head).stdout.split("\0"))
    return sorted(paths - {""})


def paths_holding(git_dir: str, commit: str, drafts: list[str]) -> list[str]:
    """The files of `commit` that hold one of `drafts`, Provisional ids, which its validation rewrites."""
    if not drafts:
        return []
    listed = git(git_dir, "grep", "-l", "-z", "-a", "-E", f"({'|'.join(drafts)})([^0-9]|$)", commit, "--", check=False)
    if listed.returncode not in (0, 1):
        raise RuntimeError(f"git grep: exit {listed.returncode}: {listed.stderr.strip()}")
    return [path.split(":", 1)[1] for path in listed.stdout.split("\0") if path]


def provisional_ids(git_dir: str, commit: str) -> set[str]:
    return set(git(git_dir, "grep", "-h", "-o", "-a", "-E", PROVISIONAL, commit, "--", check=False).stdout.split())


def ledger_grants(git_dir: str, held: set[str]) -> list[str]:
    """Each of `held`, Provisional ids, that the Ledger gave a number, read now, `<draft> \u2192 <id>`."""
    fetch(git_dir, "--prune", "+refs/tessera/alloc/*:refs/validator/alloc/*")
    lines = [line.split("\t") for ref in git(git_dir, "for-each-ref", "--format=%(refname)",
                                             "refs/validator/alloc/").stdout.split()
             for line in git(git_dir, "show", f"{ref}:map", check=False).stdout.splitlines()]
    return [f"{words[1]} \u2192 {words[2]}" for words in lines if words[0] == "draft" and len(words) > 2
            and words[1] in held]


def moves_drafts(git_dir: str, commit: str) -> set[str]:
    """The Provisional ids `commit` drafts by its Moves file, an adopted file's and a name's among them."""
    text = git(git_dir, "show", f"{commit}:.tessera/moves", check=False).stdout
    return {words[1] for words in (line.split("\t") for line in text.splitlines()) if words[0] == "draft" and len(words) > 1}


def own_grants(git_dir: str, head: str, drafts_of: Callable[[str, str], set[str]], below: str = "") -> list[str]:
    """The numbers the Ledger gave to the drafts of `head` that are its own, by what `drafts_of` finds in a commit. A branch
    cut from another holds the other's drafts until it is updated, and those are not told as its own: a draft that landed,
    which `main` held where the two parted; one that another branch of the repository held where they parted and holds no
    more, its validation having numbered it; and one of the layer `below`, if it is given."""
    held = drafts_of(git_dir, head) - drafts_of(git_dir, MAIN)
    parted = git(git_dir, "merge-base", "--all", MAIN, head, check=False).stdout.split() if held else []
    if held and below:
        parted.append(git(git_dir, "merge-base", below, head).stdout.strip())
    for commit in parted:
        held -= drafts_of(git_dir, commit)
    if not held or not (found := ledger_grants(git_dir, held)):
        return []
    fetch(git_dir, "--prune", "+refs/heads/*:refs/validator/heads/*")
    for other in set(git(git_dir, "for-each-ref", "--format=%(objectname)", "refs/validator/heads/").stdout.split()):
        commit = git(git_dir, "merge-base", other, head, check=False).stdout.strip()
        if commit and commit != other and not holds(git_dir, MAIN, commit):
            held -= drafts_of(git_dir, commit) - drafts_of(git_dir, other)
    return [line for line in found if line.split(" ", 1)[0] in held]


def kept_grants(git_dir: str, head: str, below: str, lines: list[str]) -> list[str]:
    """The numbers the Ledger gave to what `head` drafts of its own, on the layer `below` if any, and that `lines`, its
    plan's, do not say: a plan names no more a name or an adopted file whose number a stopped run granted."""
    said = {line.rsplit(" ", 1)[-1] for line in lines}
    return [line for line in own_grants(git_dir, head, moves_drafts, below) if line.rsplit(" ", 1)[-1] not in said]


def granted_numbers(git_dir: str, head: str) -> str:
    """Whether the Ledger granted a number to a draft of `head`, in the words a refusal quotes, read now: a run that
    stopped may have granted them before. An id the Default branch holds too is a text's example, or landed."""
    try:
        found = own_grants(git_dir, head, provisional_ids)
    except RuntimeError as error:
        say("validator", f"the Ledger could not be read: {error}")
        return ("**Numbers:** whether one was granted already could not be read. If one was, it stays this pull request's:"
                " a new run writes it, and never grants a second one.")
    if not found:
        return "**Numbers:** none was granted."
    return (f"**Numbers:** already granted, and kept for this pull request: {listed(found)}. A new run writes them on the"
            " branch, and never grants a second one.")


# -- the App's check runs -----------------------------------------------------------------------------------------------

def attestation(api: Api, commit: str) -> dict | None:
    """The App's successful check run `validation` on `commit`, which names the approved commit it validates, or
    None. A check run of that name that anyone else posts is not read."""
    runs = api.pages(api.repo(f"commits/{commit}/check-runs?check_name={ATTESTATION}&filter=all"), "check_runs")
    for run in runs:
        if (run.get("app") or {}).get("slug") == APP_SLUG and run.get("conclusion") == "success" and run.get("external_id"):
            return run
    return None


def attested_parent(api: Api, commit: str) -> str | None:
    """The head the App's validation commit `commit` validates, read from the App's check run on it."""
    run = attestation(api, commit)
    return run["external_id"] if run else None


def attestation_summary(chosen: dict, tree: str) -> str:
    """The summary of the App's `validation`: who approved what, the validated tree, then one line per grant, which
    `recorded_grants` reads back, then one line per landed act it recorded in the Ledger."""
    return (f"The approval of {chosen['login']} (review {chosen['review']}) covers {chosen['approved']}; this commit is"
            f" its validation, tree {tree}.\n\n" + "\n".join(f"- {code(grant)}" for grant in chosen["grants"])
            + "".join(f"\n- recorded {code(line)}" for line in chosen["recorded"]))


GRANTED = re.compile(r"- `([^`]+) -> ([^`]+)`")
"""One grant as `apply` records it in the summary of the App's `validation`: `- `<draft or adoption> -> <id>``."""


def recorded_grants(run: dict) -> list[str]:
    """The grants the App's `validation` check run records, in its order, each `<draft> \u2192 <id>`."""
    text = str((run.get("output") or {}).get("summary") or "")
    return [f"{found[1]} \u2192 {found[2]}" for found in map(GRANTED.fullmatch, text.splitlines()) if found]


def validations(api: Api, git_dir: str, number: int, head: str) -> list[tuple[str, list[str]]]:
    """The App's attested validation commits on `head`'s first-parent line since it left the Default branch, oldest
    first, each with the grants its `validation` check run records: headed as `apply` heads it, and the App's check run
    on it names its first parent, as `covered` reads it. Only such a commit costs a call to the host."""
    fetch_pull(git_dir, number)
    base = git(git_dir, "merge-base", MAIN, head).stdout.strip()
    listed = git(git_dir, "log", "--first-parent", f"--max-count={COVER_DEPTH}", "--format=%H %P%x00%s",
                 f"{base}..{head}").stdout
    found = []
    for line in listed.splitlines():
        hashes, _, headline = line.partition("\0")
        commit, *parents = hashes.split()
        if headline != HEADLINE or not parents:
            continue
        run = attestation(api, commit)
        if run and run["external_id"] == parents[0]:
            found.append((commit, recorded_grants(run)))
    return found[::-1]


def run_url() -> str:
    """The workflow run that posts a check run, which its "details" link opens, whatever the App's homepage says."""
    return attempt_url(os.environ["GITHUB_RUN_ID"], os.environ.get("GITHUB_RUN_ATTEMPT"))


def attempt_url(run: object, attempt: object) -> str:
    return f"{repository_url()}/actions/runs/{run}" + (f"/attempts/{attempt}" if attempt else "")


def post_check(api: Api, name: str, head: str, status: str, conclusion: str | None, title: str, text: str,
               external_id: str = "") -> None:
    body: dict = {"name": name, "head_sha": head, "status": status, "details_url": run_url(),
                  "output": {"title": plain(title)[:250], "summary": plain(text)[:TEXT_LIMIT] or plain(title)}}
    if conclusion:
        body["conclusion"] = conclusion
    if external_id:
        body["external_id"] = external_id
    send(api, "POST", "check-runs", body)


def drafts_check(api: Api, head: str) -> dict | None:
    return latest_check(api, head, DRAFTS)


def latest_check(api: Api, head: str, name: str) -> dict | None:
    """The App's latest completed check run `name` on `head`, or None. A check run of that name that anyone else posts is
    not read."""
    runs = api.pages(api.repo(f"commits/{head}/check-runs?check_name={name}&filter=all"), "check_runs")
    mine = [run for run in runs if (run.get("app") or {}).get("slug") == APP_SLUG and run.get("status") == "completed"]
    return max(mine, key=lambda run: run["id"]) if mine else None


def drafted_count(check: dict | None) -> int:
    """How many acts of its own the App's `drafts` check run says its head drafts: none when it drafts none, its plan is
    refused, or no such check run exists."""
    if not check or check.get("conclusion") != "neutral":
        return 0
    count = str(check.get("external_id") or "")
    return int(count) if count.isdigit() else 0


def quantity(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def grants(answer: dict, arrow: str) -> list[str]:
    """Each grant of a plan, its Provisional id (or the adoption) `arrow` the id it gets, then each name it binds,
    quoted, `arrow` its entry's id: a plan says them under `bound`, which a build before 0.1.0.dev7 leaves out."""
    lines = [f"{grant['draft'] if 'draft' in grant else 'adopt ' + str(grant.get('adopt'))} {arrow} {grant['id']}"
             for grant in answer["sync"].get("grants", [])]
    return lines + [f'"{" ".join(named["name"].split())}" {arrow} {row["id"]}'
                    for row in answer["sync"].get("bound", []) for named in row["names"]]


def drafts_in(lines: Iterable[str], arrow: str) -> list[str]:
    """What each line of `grants` drafts, without the id it gets."""
    return [line.rsplit(f" {arrow} ", 1)[0] for line in lines]


def endings(answer: dict) -> list[str]:
    """The drafted endings of a plan, one line each, its act and its entry or name: what lands with the branch and
    the first validation after the landing records (ADR-34.2.11.7), never a grant of this validation."""
    lines = []
    for ending in answer["sync"].get("endings", []):
        successor = f", superseded by {ending['successor']}" if ending.get("successor") else ""
        lines.append(f"{ending['act']} {ending['key']}{successor}")
    return lines


def drafted(answer: dict) -> list[str]:
    """Everything a plan drafts, one line each: each grant, its Provisional id (or the adoption) and the id it would
    get now, then each drafted ending."""
    return grants(answer, "\u2192") + endings(answer)


def recorded(answer: dict) -> list[str]:
    """The Default branch's drafted acts a plan records in the Ledger, one line each, `<act> <key> in <registry>`:
    the endings that landed with an earlier pull request, recorded by this validation."""
    lines = []
    for act in answer["sync"].get("acts", []):
        words = str(act["line"]).split("\t")
        lines.append(f"{words[0]} {words[1] if len(words) > 1 else ''} in {act['registry']}")
    return lines


def plan_of(head: str, answer: dict, lower: Iterable[str] = ()) -> dict:
    """What `head` drafts by its plan `answer`: `drafts` when the validation would write a grant, else `none`; its own
    grants as `lines`, those of the drafts `lower`, which the layers below hold too, as `below` when there are some;
    its drafted endings, which hold no head, aside."""
    lines = grants(answer, "\u2192")
    below = [line for line, name in zip(lines, drafts_in(lines, "\u2192")) if name in set(lower)]
    return {"head": head, "state": "drafts" if lines else "none", "lines": [line for line in lines if line not in below],
            "endings": endings(answer), "text": "", **({"below": below} if below else {})}


def sound_plan(plan: object, head: str) -> dict | None:
    """The plan `drafts` wrote for `head`, or None. It was computed from the pull request's tree, so its shape is
    checked before anything is posted from it; whatever it says, it can only withhold `verdict`'s success."""
    if not isinstance(plan, dict) or plan.get("head") != head or \
            plan.get("state") not in ("drafts", "none", "refused", "unread"):
        return None
    lines, ends, below, text = plan.get("lines"), plan.get("endings"), plan.get("below", []), plan.get("text")
    if not all(isinstance(each, list) and all(isinstance(line, str) for line in each) for each in (lines, ends, below)) \
            or not isinstance(text, str):
        return None
    if (plan["state"] == "drafts") != bool(lines or below) or (plan["state"] in ("refused", "unread") and ends):
        return None
    count = plan.get("count", len(lines))
    if not isinstance(count, int) or count < len(lines):
        return None
    return {"head": head, "state": plan["state"], "lines": [line[:200] for line in lines],
            "endings": [line[:200] for line in ends], "text": text[:TEXT_LIMIT],
            **({"below": [line[:200] for line in below]} if below else {}),
            **({"seen": plan["seen"]} if type(plan.get("seen")) is int else {}),
            **({"count": count} if count > len(lines) else {})}


def own_count(plan: dict) -> int:
    """How many acts of its own a plan drafts; its `lines` may be fewer (`handed`)."""
    return plan.get("count", len(plan["lines"]))


def handed(plans: dict[str, dict]) -> str:
    """`plans` as the job's output, within `PLANS_LIMIT`: the longest texts and lists are cut until they fit, `count`
    then saying how many acts a list held."""
    text, most = TEXT_LIMIT, 4096
    while len(found := json.dumps(plans, separators=(",", ":"))) > PLANS_LIMIT and most > 1:
        text, most = text // 2, most // 2
        plans = {number: {**plan, "text": plan["text"][:text], "endings": plan["endings"][:most],
                          "lines": plan["lines"][:most], "count": own_count(plan),
                          **({"below": plan["below"][:most]} if plan.get("below") else {})}
                 for number, plan in plans.items()}
    return found


NOT_READ = {"head": "", "state": "unread", "lines": [], "endings": [], "text": ""}
"""The plan of a head that could not be read, for a reason that is not its own."""
DRAFTED = re.compile(r"- `([^`]+)`(, of a layer below|, lands with the branch)?")
"""One line of the App's `drafts`, as `say_drafts` writes it."""


def plan_said(check: dict, head: str) -> dict:
    """The plan the App's `drafts` on `head` says, for a run that did not read it again."""
    parts: dict[str, list[str]] = {"": [], ", of a layer below": [], ", lands with the branch": []}
    text = str((check.get("output") or {}).get("summary") or "")
    if check.get("conclusion") == "failure":
        return {"head": head, "state": "refused", "lines": [], "endings": [], "text": "", "said": text}
    for found in map(DRAFTED.fullmatch, text.splitlines()):
        if found:
            parts[found[2] or ""].append(found[1])
    own, below, ends = parts.values()
    return {"head": head, "state": "drafts" if check.get("conclusion") == "neutral" else "none", "lines": own,
            "endings": ends, "text": "", "count": max(drafted_count(check), len(own)), **({"below": below} if below else {})}


def listed(lines: list[str], count: int = 0) -> str:
    """The first `LISTED` of `lines`, and how many more there are of the `count` the plan held."""
    shown, more = ", ".join(code(line) for line in lines[:LISTED]), max(count, len(lines)) - min(len(lines), LISTED)
    return shown + (f" and {more} more" if more else "")


def landing(ends: list[str]) -> str:
    """The comment's paragraph on the drafted endings of a head, empty when it has none."""
    if not ends:
        return ""
    them = "it" if len(ends) == 1 else "them"
    return (f"\n\nIt also drafts {quantity(len(ends), 'ending', 'endings')}, which no validation writes: {listed(ends)}."
            f" Approving the head lets {them} land with the branch, and the first validation after the landing"
            f" records {them} in the Ledger.")


def plan_refusal(text: str) -> Refusal:
    """`tessr` refuses the plan of a head, by its own words `text`."""
    main = code(os.environ.get("DEFAULT_BRANCH", "main"))
    return Refusal("Not validated: tessr finds a mistake in what this pull request holds",
                   "A final number is given for good, so none is given while `tessr`, the tool that keeps this repository's"
                   " numbered documents, finds a mistake in the files. The mistake may be this branch's own, or come from a"
                   f" change that {main} got meanwhile.",
                   ["Read what `tessr` printed, below: each finding names a file and a line.",
                    f"Correct it on the branch, or update the branch from {main} when the finding is about something that"
                    " changed there, and push.",
                    "The owner approves the pull request again if GitHub no longer shows the approval: approve its new head,"
                    " and the validation starts by itself."], text)


UNREAD = Refusal("Not validated yet: what this pull request drafts could not be read",
                 "GitHub, or the validator's own tool, failed while the pull request was being read. So nothing is known yet"
                 " of what it drafts, and this reading granted nothing.",
                 ["Wait for the next push or review, which reads it again, or open the run named in the check `verdict` and"
                  " press **Re-run all jobs**.",
                  "If it fails again, give the link of that run to whoever maintains the validator."])


def titled(what: str, text: str) -> str:
    """The body of the App's comment: `what` as its first line, one of this module's own."""
    return f"{MARK}\n**{what}**\n\n{text}".rstrip("\n")


def drafts_comment(plan: dict, validated: list[tuple[str, list[str]]] = (), waiting: Iterable[Wait] = (),
                   kept: list[str] = ()) -> str:
    """The App's comment on a pull request nothing was refused on, in plain words: what its head drafts, what approving
    it does and what it waits for; or, on a head that drafts nothing after the App validated the pull request, what each
    validation granted, as the App's `validation` on it records; then the head's drafted endings, if any. `kept`, the
    numbers an earlier run granted that the plan does not name (`kept_grants`)."""
    head, lines, ends, count = plan["head"], plan["lines"], plan["endings"], own_count(plan)
    given = ("**Numbers:** already granted by an earlier run, and kept for this pull request:"
             f" {listed(list(kept))}.") if kept else ""
    lower = quantity(len(plan.get("below", [])), "draft", "drafts") + " of the layers below"
    if plan["state"] == "refused":
        refusal = plan_refusal(plan["text"])
        return titled(refusal.what, plan.get("said") or refusal.told())
    if plan["state"] == "unread":
        return titled(UNREAD.what, UNREAD.told())
    if plan["state"] == "drafts":
        them = "it" if count == 1 else "them"
        waiting = list(waiting)
        waits_for = "; ".join(wait.short for wait in waiting) or "the validator, which runs by itself once approved"
        what = f"Not validated yet: this pull request drafts {quantity(count, 'act', 'acts')}" if count else \
            "Not validated yet: this pull request drafts no act of its own, and holds those of the layers below"
        why = (f"It waits for {waits_for}. A drafted number is provisional, and the final one is given for good,"
               " so nobody gets one before the owner approves. Until then the tests do not run, and the checks that refuse"
               " a provisional number stay red.")
        steps = [wait.step for wait in waiting] or [
            f"Nothing, if the approval is minutes old: this comment changes once it is validated. Otherwise: {again()}"]
        gives = f"Approving it validates {them}: {listed(lines, count)}." if lines else ""
        note = f"At {code(head[:12])}. If another pull request takes a number first, the validation grants the next free one."
        if count and plan.get("below"):
            note += f" It also holds {lower}, validated with them."
        return titled(what, Refusal(what, why, steps).told(gives, given, note)) + landing(ends)
    if validated:
        said = "; then ".join(f"at {code(commit[:12])}: {listed(granted) if granted else 'no number granted'}"
                              for commit, granted in validated)
        where = "" if validated[-1][0] == head else f" at {code(head[:12])}, which drafts no act"
        return titled("Validated", f"This pull request was validated {said}; the tests run in full{where}."
                      + (f"\n\n{given}" if given else "")) + landing(ends)
    return titled("Nothing to validate",
                  f"This pull request drafts no act at {code(head[:12])}: the tests run in full."
                  + (f"\n\n{given}" if given else "")) + landing(ends)


def say_drafts(app: Api, plan: dict, check: dict | None = None) -> None:
    """Post what the head drafts as the App's check run `drafts` on it, unless its latest one, `check`, says it already."""
    head, lines, count = plan["head"], plan["lines"], own_count(plan)
    ends = "".join(f"\n- {code(line)}, lands with the branch" for line in plan["endings"])
    if plan["state"] == "drafts":
        ends = "".join(f"\n- {code(line)}, of a layer below" for line in plan.get("below", [])) + ends
        said = ("neutral", f"{quantity(count, 'drafted act', 'drafted acts')}: approving the head validates"
                f" {'it' if count == 1 else 'them'}" if count else "no drafted act but those of the layers below",
                ("\n".join(f"- {code(line)}" for line in lines) + ends).lstrip("\n"))
    elif plan["state"] == "refused":
        refusal = plan_refusal(plan["text"])
        said = ("failure", refusal.what, refusal.told())
    else:
        said = ("success", "no drafted act: the tests run in full", ends.lstrip("\n"))
    output = (check or {}).get("output") or {}
    if check and (check.get("conclusion"), output.get("title"), output.get("summary")) == said:
        return
    post_check(app, DRAFTS, head, "completed", *said, external_id=str(count))


def say_comment(app: Api, number: int, body: str, starts: bool) -> None:
    """Write `body` as the App's one comment on the pull request, edited in place. `starts`: whether it is worth a first
    one; a pull request that never drafted and was refused nothing gets none."""
    mine = [comment for comment in app.pages(app.repo(f"issues/{number}/comments"))
            if (comment.get("user") or {}).get("login") == f"{APP_SLUG}[bot]"
            and str(comment.get("body", "")).startswith(MARK)]
    if mine:
        comment = min(mine, key=lambda found: found["id"])
        if comment.get("body") != body:
            send(app, "PATCH", f"issues/comments/{comment['id']}", {"body": body})
    elif starts:
        send(app, "POST", f"issues/{number}/comments", {"body": body})


# -- the layers of a stack ----------------------------------------------------------------------------------------------

class Layer:
    """An open pull request, the layer below it, and what `read_layer` reads of its review: `approval` is the owner whose
    approval covers the whole change at the head, and its review's id."""

    def __init__(self, pull: dict) -> None:
        self.pull = pull
        self.number, self.head = pull["number"], pull["head"]["sha"]
        self.ref, self.base = pull["head"]["ref"], pull["base"]["ref"]
        self.below: Layer | None = None
        self.graph: Graph | None = None
        self.since = ""
        self.changed: list[str] = []
        self.owned: dict[str, tuple[str, ...]] = {}
        self.reviews: list[dict] = []
        self.approvals: dict[str, tuple[str, int]] = {}
        self.missing: list[str] = []
        self.approval: tuple[str, int] | None = None
        self.broken = ""
        """Why its review could not be read, or ""."""

    @property
    def fork(self) -> bool:
        repo = self.pull["base"].get("repo") or {}
        return (self.pull["head"].get("repo") or {}).get("full_name") != repo.get("full_name")

    @property
    def linked(self) -> bool:
        """Whether GitHub lands it on the Default branch: into it, or in one linked stack with the layer below."""
        stack = self.pull.get("stack")
        return self.base == os.environ["DEFAULT_BRANCH"] or bool(
            self.below and stack and (self.below.pull.get("stack") or {}).get("number") == stack["number"])

    @property
    def undone(self) -> str:
        """The commit of the layer below that a validation of this head would undo, or "": the head of the layer below,
        its last validations aside, which this layer's own validation brings."""
        if not self.below or self.broken or self.below.broken:
            return ""
        commit = self.below.head
        while validated := self.below.graph.validates(commit):
            commit = validated
        return "" if holds(self.graph.git_dir, self.head, commit) else commit


def open_layers(api: Api) -> dict[int, Layer]:
    """Every open pull request, by its number, each with the layer below it: the one whose branch is its base."""
    found = {pull["number"]: Layer(pull) for pull in api.pages(api.repo("pulls?state=open"))}
    branches = {layer.ref: layer for layer in found.values()
                if (layer.pull["head"].get("repo") or {}).get("full_name") == api.repository}
    for layer in found.values():
        layer.below = branches.get(layer.base) if layer.base != os.environ["DEFAULT_BRANCH"] else None
    return found


def beneath(layer: Layer) -> list[Layer]:
    """`layer` and every layer below it, the lowest first."""
    line = [layer]
    while line[0].below and line[0].below not in line:
        line.insert(0, line[0].below)
    return line


def joined(found: dict[int, Layer], number: int) -> list[Layer]:
    """Every layer that shares a stack with `number`, linked or not, each after the one below it."""
    line = beneath(found[number])[:1]
    for layer in line:
        line += [above for above in found.values() if above.below is layer and above not in line]
    return line


def linked_stack(found: dict[int, Layer], layer: Layer) -> list[Layer]:
    """The linked stack of `layer`, from the layer into the Default branch up, or none when it does not reach it."""
    line = beneath(layer)
    if line[0].base != os.environ["DEFAULT_BRANCH"] or not all(each.linked for each in line):
        return []
    while above := next((each for each in found.values() if each.below is line[-1] and each.linked), None):
        line.append(above)
    return line


def ready(line: list[Layer]) -> list[Layer]:
    """The layers below the first that is still a GitHub draft."""
    return line[:next((at for at, layer in enumerate(line) if layer.pull.get("draft")), len(line))]


def waits(line: list[Layer]) -> list[Wait]:
    """What must happen before `line`, read already, is validated in one run, each naming its pull request."""
    found = []
    for layer in line:
        name = f"#{layer.number}"
        if layer.broken:
            found.append(Wait(f"a reading of {name}, which failed", f"Re-run the checks of {name}: GitHub or git failed"
                              " while it was read."))
            continue
        if layer.pull.get("draft"):
            found.append(Wait(f"{name}, still a draft pull request",
                              f"Press **Ready for review** on {name} once its author is done, then approve it. {again()}"))
        elif not layer.approval:
            found.append(Wait(f"the owner's approval of {name}", f"The owner reads {name} and approves it."))
        if undone := layer.undone:
            below = f"#{layer.below.number}"
            found.append(Wait(
                f"an update of {name} from {below}, the layer below, whose {undone[:12]} it lacks",
                f"Merge the branch {code(layer.below.ref)} of {below} into {code(layer.ref)}, the branch of {name}, and"
                f" push: {name} lacks the commit {code(undone[:12])}, and validated without it, it would undo it."))
    return found


def linking(layer: Layer, repository: str) -> str:
    numbers = " ".join(f"-F 'pull_requests[]={each.number}'" for each in beneath(layer))
    return f"gh api repos/{repository}/stacks {numbers}"


def waiting_for(found: dict[int, Layer], layer: Layer, green: set[int], repository: str) -> list[Wait]:
    """What the validation of `layer`, whose head drafts, waits for; nothing when the validator may run."""
    if layer.fork:
        return [Wait("a validation by hand, since its branch is in another repository",
                     "A maintainer brings the change to a branch of this repository, and opens a pull request from it.")]
    if layer.below and not layer.linked:
        return [Wait("the link of its stack", f"Link the stack, then push: {code(linking(layer, repository))}")]
    stack = linked_stack(found, layer)
    if waiting := waits(taken_with(stack, layer)):
        return waiting
    if below := waits_below(layer, green):
        return [below]
    return []


def taken_with(stack: list[Layer], layer: Layer) -> list[Layer]:
    """The layers one run validates with `layer`: every one ready for review, else those up to it."""
    return ready(stack) if layer in ready(stack) else stack[:stack.index(layer) + 1] if stack else []


OLD_BASES = """query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    timelineItems(last: 100, itemTypes: [AUTOMATIC_BASE_CHANGE_SUCCEEDED_EVENT]) {
      nodes { ... on AutomaticBaseChangeSucceededEvent { createdAt oldBase } } } } } }"""
"""The base each automatic change left, which the REST timeline does not say."""


def reset_at(api: Api, git_dir: str, layer: Layer) -> str:
    """When what the pull request shows last became another change, as the host stamps it, or "" when it never did: its
    base was changed by hand; the layer below was force-pushed, which can show a change it hid; it was reopened while it
    stood on another layer, whose branch may have been deleted and made again meanwhile; or that layer landed, and the
    Default branch does not hold its head. It stood on another layer when it does now, or was moved to the Default
    branch since."""
    times: dict[str, list[str]] = {}
    for event in api.pages(api.repo(f"issues/{layer.number}/timeline")):
        times.setdefault(str(event.get("event")), []).append(str(event.get("created_at")))
    moved = times.get("automatic_base_change_succeeded", [])
    found = ["", *times.get("base_ref_changed", []), *times.get("base_ref_force_pushed", [])]
    found += [at for at in times.get("reopened", [])
              if layer.base != os.environ["DEFAULT_BRANCH"] or any(move >= at for move in moved)]
    if moved:
        owner, name = api.repository.split("/")
        data = api.graphql(OLD_BASES, {"owner": owner, "name": name, "number": layer.number})
        left = {node["createdAt"]: node["oldBase"]
                for node in data["repository"]["pullRequest"]["timelineItems"]["nodes"]}
        for at in moved:
            closed = api.pages(api.repo(f"pulls?state=closed&head={owner}:{quoted(left[at])}")) \
                if at in left else []
            landed = next((pull["head"]["sha"] for pull in closed if pull.get("merged_at")), "")
            if not landed or not holds(git_dir, MAIN, landed):
                found.append(at)
    return max(found)


def read_layer(api: Api, git_dir: str, layer: Layer) -> None:
    """The review of `layer`, read once the layer below it was."""
    fetch_pull(git_dir, layer.number)
    below = layer.below.head if layer.below else ""
    layer.graph = Graph(git_dir, MAIN, lambda commit: attested_parent(api, commit), below)
    layer.since = reset_at(api, git_dir, layer)
    rules = read_owners(git_dir, MAIN)
    layer.changed = changed_paths(git_dir, layer.head, below or MAIN)
    layer.owned = owned_paths(layer.changed, rules)
    layer.reviews = api.pages(api.repo(f"pulls/{layer.number}/reviews"))
    layer.approvals = standing_approvals(layer.reviews, layer.since)
    layer.missing = uncovered(layer.owned, layer.approvals, layer.head, layer.graph)
    if not layer.missing:
        owners = {owner for _, owners in rules for owner in owners}
        layer.approval = next(((login, review) for login, (commit, review) in layer.approvals.items()
                               if login in owners and covered(layer.head, commit, layer.graph)), None)


# -- the verdict --------------------------------------------------------------------------------------------------------

ASKED = re.compile(r"validator for (run|pull request) (\d+)")
"""The title `validator.yml` gives its runs: the run whose completion started it, or the pull request it was asked for."""


def event_read() -> dict:
    return json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))


def validator_run() -> dict | None:
    """The run of the Default branch's validator whose completion started this one, or None. A workflow of a pull request
    may take its name, never its file on the Default branch."""
    run = event_read().get("workflow_run") or {}
    mine = str(run.get("path", "")).split("@", 1)[0] == f"{WORKFLOWS}validator.yml" and \
        run.get("event") in ("workflow_run", "workflow_dispatch") and run.get("head_branch") == os.environ["DEFAULT_BRANCH"]
    return run if mine else None


def pulls_of_event(api: Api) -> list[int]:
    run = event_read().get("workflow_run") or {}
    if validator_run():
        asked = ASKED.fullmatch(str(run.get("display_title")))
        if not asked:
            say("verdict", "the validator's run does not say what it was asked for")
            return []
        if asked[1] == "pull request":
            return [int(asked[2])]
        run = api.get(api.repo(f"actions/runs/{asked[2]}"))
    numbers = [entry["number"] for entry in run.get("pull_requests") or []]
    if numbers or not run:
        return numbers
    head = run.get("head_repository") or {}
    owner = (head.get("owner") or {}).get("login")
    if not owner or not run.get("head_branch"):
        return []
    found = api.pages(api.repo(f"pulls?state=open&head={owner}:{quoted(run['head_branch'])}"))
    return [pull["number"] for pull in found if pull["head"]["sha"] == run.get("head_sha")]


def asked_layers(api: Api) -> tuple[dict[int, Layer], list[Layer]]:
    """Every open pull request, and the layers of each stack this event names one of, each after the one below it: the
    linked ones first, since anybody may open a pull request onto a layer, and as many as they like."""
    found, layers = open_layers(api), []
    for number in pulls_of_event(api):
        if number in found:
            layers += [layer for layer in joined(found, number) if layer not in layers]
    return found, sorted(layers, key=lambda layer: not linked_stack(found, layer))


FAILURES = (Refusal, RuntimeError, OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError)
"""What reading one pull request may raise, by its content or by the host's fault: the others are judged all the same."""


def read_or_broken(api: Api, git_dir: str, layer: Layer) -> None:
    try:
        read_layer(api, git_dir, layer)
    except FAILURES as error:
        layer.broken = f"{type(error).__name__}: {error}"
        say("verdict", f"#{layer.number} at {layer.head} could not be read: {layer.broken}")


def dismiss_stale(reader: Api, poster: Api, layer: Layer) -> list[str]:
    """Dismiss each standing approval that does not cover the head, a push having come after it, and say so. Nothing is
    dismissed unless the head, read again after the reviews, is still the judged one: an approval of a newer head is
    never mistaken for an older one's."""
    stale = {login: review for login, (commit, review) in sorted(layer.approvals.items())
             if not covered(layer.head, commit, layer.graph)}
    if not stale or reader.get(reader.repo(f"pulls/{layer.number}"))["head"]["sha"] != layer.head:
        return []
    lines = []
    for login, review in stale.items():
        try:
            send(poster, "PUT", f"pulls/{layer.number}/reviews/{review}/dismissals",
                 {"message": f"dismissed: {layer.head[:7]} came after this approval", "event": "DISMISS"})
            lines.append(f"review: dismissed {login}'s approval, which {layer.head[:12]} came after")
        except Refusal as refusal:
            lines.append(f"review: the approval of {login} does not cover this head, and dismissing it failed: {refusal}")
    return lines


def waits_below(layer: Layer, green: set[int]) -> Wait | None:
    """Why the layer below keeps `layer` from landing, or None; `green`, the layers whose `verdict` is a success."""
    below = layer.below
    if not below:
        return None if layer.linked else Wait("an open pull request of its base branch",
                                              "Open a pull request of the branch this one is based on, or make the Default"
                                              " branch its base.")
    name = f"#{below.number}, the layer below"
    if below.broken:
        return Wait(f"{name}, which could not be read", f"Re-run the checks of #{below.number}.")
    if undone := layer.undone:
        return Wait(f"an update from {name}, whose {undone[:12]} this branch lacks",
                    f"Merge the branch of #{below.number} into this one, and push.")
    if not holds(layer.graph.git_dir, layer.head, below.head):
        return Wait(f"the validation of #{below.number} to be brought up: run workflow validator with {layer.number}",
                    again(layer.number))
    return None if below.number in green else Wait(f"{name}, which is not green",
                                                   f"See the check `verdict` of #{below.number}.")


UNJUDGED = "not judged: GitHub or git failed while it was read; re-run this check's run"


def judge(api: Api, git_dir: str, layer: Layer, found: dict[int, Layer], held: str, green: set[int],
          required_now: Callable[[], list], refused: dict[int, dict] | None = None) -> tuple[str, str | None, str, list[str]]:
    """The verdict on `layer`, its stack read already: its status, conclusion, title and lines. `held` says
    what the head drafts, "" when nothing: such a head runs no gate and no test, and waits. `required_now` reads the
    required jobs (`required_jobs`); `refused`, the failed `validation` of each layer that has one."""
    if layer.broken:
        return "completed", "failure", UNJUDGED, [f"failed: {layer.broken[:500]}"]
    default = os.environ["DEFAULT_BRANCH"]
    lines: list[str] = []
    elsewhere = sorted({other.base for other in found.values() if other.pull["head"]["label"] ==
                        layer.pull["head"]["label"] and other.base != layer.base})
    if elsewhere:
        return "completed", "failure", "a pull request from this branch targets another base", [
            f"the branch is also proposed into {', '.join(elsewhere)}, whose runs cannot be told from this one's;"
            " close that pull request"]
    if layer.below and not layer.linked:
        return "completed", "failure", f"link this stack: merged now, it would land in {layer.base}, not in {default}", [
            f"link: {linking(layer, api.repository)}",
            "linking starts no run: rerun the workflow tessera of this pull request, or push"]
    earlier = sorted(set(standing_approvals(layer.reviews)) - set(layer.approvals))
    if earlier:
        lines.append(f"review: {', '.join(earlier)} approved before the base changed at {layer.since}, which covers"
                     f" nothing: approve {layer.head[:12]} again")
    if layer.missing:
        lines.append(f"review: {len(layer.missing)} owned paths need an owner's approval of {layer.head[:12]}, the first"
                     f" {layer.missing[0]}")
    if held:
        taken = taken_with(linked_stack(found, layer), layer)
        if blamed := blame(layer, taken, refused or {}):
            where = "the comment on this pull request says why" if blamed is layer else f"see #{blamed.number}"
            return "completed", "failure", f"the validation of #{blamed.number} was refused, {where}: {held}", lines
        waiting = [wait.short for wait in waiting_for(found, layer, green, api.repository)] or ["the validation"]
        lines += [f"waiting: {line}" for line in waiting]
        if len(taken) > 1:
            lines.append("to validate the layers up to this one alone: Actions, validator, Run workflow, with the number"
                         f" {layer.number}")
        if not layer.approval:
            return "in_progress", None, f"waiting for the owner's approval: {held}", lines
        return "in_progress", None, f"approved, waiting for {'; '.join(waiting)}: {held}", lines
    if blame(layer, [], refused or {}):
        lines.append("the validation of this head was refused: the comment on this pull request says why")
    message = git(git_dir, "log", "-1", "--format=%B", layer.head).stdout
    runs = api.pages(api.repo(f"actions/runs?head_sha={layer.head}&event=pull_request"), "workflow_runs")
    required = required_now()
    waiting, failed = judge_jobs(runs, lambda run: api.pages(api.repo(f"actions/runs/{run['id']}/jobs?filter=latest"),
                                                             "jobs"), layer.pull, layer.head, required,
                                 lambda run: (api.get(api.repo(f"check-suites/{run['check_suite_id']}")).get("app")
                                              or {}).get("id"), layer.since)
    if waiting and skips_ci(message):
        failed.append("this head's message skips CI, so no required job runs on it: push a commit whose message does"
                      " not")
    lines.insert(0, "required: " + ", ".join(job for _, job, _ in required))
    lines += [f"waiting: {line}" for line in waiting] + [f"failed: {line}" for line in failed]
    if failed:
        return "completed", "failure", f"{len(failed)} required jobs failed or cannot run", lines
    below = waits_below(layer, green)
    reasons = [reason for reason in (below.short if below else "", "the required jobs" if waiting else "",
                                     "the owner's review" if layer.missing else "") if reason]
    if reasons:
        return "in_progress", None, f"waiting for {', and '.join(reasons)}", lines
    covered_by = "covered by the owner's approval" if layer.owned else "no owned path changed"
    return "completed", "success", f"judged, and {covered_by}", lines


def blame(layer: Layer, taken: list[Layer], refused: dict[int, dict]) -> Layer | None:
    """The layer whose refused validation keeps `layer`, approved, from being validated: itself first, else one of those a
    run takes with it, since a stack is validated whole."""
    if not layer.approval:
        return None
    return next((each for each in (layer, *taken) if each.number in refused and each.approval), None)


def refusal_gone(api: Api, layer: Layer, refusal: dict, plan: dict | None) -> bool:
    """Whether the failed `validation` on the head was for a finding that a later reading of the head no longer meets:
    `plan`, read by this run, or the App's `drafts`, posted since."""
    if (refusal.get("output") or {}).get("title") != plan_refusal("").what:
        return False
    if plan and plan["state"] != "unread":
        return plan["state"] != "refused"
    check = drafts_check(api, layer.head)
    return bool(check) and check["id"] > refusal["id"] and check.get("conclusion") != "failure"


def held_drafts(plan: dict | None, check: dict | None) -> str:
    """What a head drafts, in the words of its `verdict`, by the plan read now or the App's `drafts` on it; "" when it
    holds no draft, or its plan is refused, which its required jobs then say."""
    if not plan and not check:
        return "what it drafts is not read yet"
    if plan and plan["state"] == "unread":
        return "what it drafts could not be read, re-run this check's run"
    if (plan["state"] != "drafts") if plan else (check.get("conclusion") != "neutral"):
        return ""
    count = own_count(plan) if plan else drafted_count(check)
    return quantity(count, "draft", "drafts") if count else "no draft but those of the layers below"


def say_stopped(reader: Api, poster: Api, git_dir: str, found: dict[int, Layer], number: int, run: dict) -> None:
    """The validator's run `run` ended without success. A refusal it posted says why, and so does what the stack waits
    for; when neither does, it died, and each layer it was to validate is told so by the App's `validation`, failed."""
    if number not in found or run.get("conclusion") in ("success", "skipped"):
        return
    layer = found[number]
    stack = [] if layer.fork else linked_stack(found, layer)
    line = stack[:stack.index(layer) + 1] if stack and run["event"] == "workflow_dispatch" else ready(stack)
    if not line or any(not each.graph and not each.broken for each in line) or waits(line):
        return
    # Its own word, or a later run's: a review and a push each start one, and the second may end before this is read. The
    # queue runs one at a time, so what was said after this run ended was said by a later one.
    url = attempt_url(run["id"], run.get("run_attempt"))
    for said in filter(None, (latest_check(reader, each.head, ATTESTATION) for each in line)):
        if said.get("details_url") == url or str(said.get("completed_at") or "") > str(run.get("updated_at") or ""):
            return
    for each in line:
        if each.graph.validates(each.head) or (drafts_check(reader, each.head) or {}).get("conclusion") == "success":
            continue
        refusal = Refusal(
            f"Not validated: the validator's run stopped before its end ({run.get('conclusion') or 'no conclusion'})",
            f"The run did not refuse this pull request: it was cut short, by an error of GitHub's, by a machine that was"
            f" lost or by a fault of the validator. [Its log]({url}) says where it stopped.",
            [again(number), "If it stops again at the same place, give the link of its log to whoever maintains the"
                            " validator."])
        post_check(poster, ATTESTATION, each.head, "completed", "failure", refusal.what,
                   refusal.told(granted_numbers(git_dir, each.head)))


def comment_for(layer: Layer, taken: list[Layer], refused: dict[int, dict], plan: dict,
                validated: list[tuple[str, list[str]]], waiting: list[Wait], kept: list[str]) -> tuple[str, bool]:
    """The App's comment on `layer`, and whether it is worth a first one."""
    blamed = blame(layer, taken, refused)
    if blamed and (blamed is layer or plan["state"] == "drafts"):
        output = refused[blamed.number].get("output") or {}
        if blamed is layer:
            return titled(str(output.get("title")), str(output.get("summary"))), True
        refusal = Refusal(f"Not validated: the validation of #{blamed.number}, in the same stack, was refused",
                          "The pull requests of a stack are validated together or not at all, because the final numbers of"
                          " one change lines the next one changes too.",
                          [f"Do what the comment on #{blamed.number} says. Nothing is wrong with this pull request."])
        return titled(refusal.what, refusal.told()), True
    if plan["state"] == "drafts" and not layer.fork and (refusal := workflow_refusal(layer)):
        return titled(refusal.what, refusal.told()), True  # said before the owner spends an approval on it
    return (drafts_comment(plan, validated, waiting, kept),
            bool(plan["state"] != "none" or plan["endings"] or validated or kept))


def verdict() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    reader = Api(os.environ["READ_TOKEN"], repository)
    poster = Api(os.environ["APP_TOKEN"], repository)
    git_dir = os.environ["TRUSTED"]
    found, layers = asked_layers(reader)
    if not layers:
        say("verdict", "this event names no open pull request of this repository: nothing to judge")
        return 0
    try:
        plans = json.loads(os.environ.get("PLANS") or "{}")
    except json.JSONDecodeError:
        plans = {}
    linked = [layer for layer in layers if linked_stack(found, layer)]
    for layer in linked:
        read_or_broken(reader, git_dir, layer)
    if run := validator_run():
        try:
            for number in pulls_of_event(reader):
                say_stopped(reader, poster, git_dir, found, number, run)
        except FAILURES as error:
            say("verdict", f"the end of the validator's run {run['id']} is not told: {type(error).__name__}: {error}")
    drafting = {layer.number: sound_plan(plans.get(str(layer.number)) if isinstance(plans, dict) else None, layer.head)
                for layer in layers}
    for layer in linked:  # what was read before the validator refused the head says nothing of that refusal
        plan, last = drafting[layer.number], latest_check(reader, layer.head, ATTESTATION)
        if plan and plan["state"] != "unread" and last and last["conclusion"] == "failure" and last["id"] > plan.get("seen", 0):
            say("verdict", f"#{layer.number}: the validator refused {layer.head} after it was read: the next run reads it again")
            drafting[layer.number] = None
    refused = {layer.number: check for layer in linked if layer.approval
               and (check := latest_check(reader, layer.head, ATTESTATION)) and check["conclusion"] == "failure"
               and not refusal_gone(reader, layer, check, drafting[layer.number])}
    green: set[int] = set()
    required = functools.cache(lambda: required_jobs(reader, git_dir, os.environ["DEFAULT_BRANCH"], MAIN))
    ended = 0
    for layer in layers:
        if layer not in linked:
            read_or_broken(reader, git_dir, layer)
        try:
            judge_and_say(reader, poster, git_dir, layer, found, drafting[layer.number], green, required, refused)
        except FAILURES as error:
            say("verdict", f"#{layer.number} at {layer.head}: nothing more is posted: {type(error).__name__}: {error}")
            ended = 1 if layer in linked else ended
    return ended


def judge_and_say(reader: Api, poster: Api, git_dir: str, layer: Layer, found: dict[int, Layer], plan: dict | None,
                  green: set[int], required: Callable[[], list], refused: dict[int, dict]) -> None:
    """Post on `layer` what its head drafts, `verdict`, and the App's comment."""
    number, head = layer.number, layer.head
    check = drafts_check(reader, head)
    if plan and plan["state"] != "unread":
        say_drafts(poster, plan, check)
    dismissed = [] if layer.broken else dismiss_stale(reader, poster, layer)
    try:
        status, conclusion, title, lines = judge(
            reader, git_dir, layer, found, held_drafts(plan, check), green, required, refused)
    except Refusal as refusal:
        status, conclusion, title, lines = "completed", "failure", str(refusal), []
    except FAILURES as error:
        status, conclusion, title, lines = "completed", "failure", UNJUDGED, [f"failed: {str(error)[:500]}"]
    lines = dismissed + lines
    if conclusion == "success":
        green.add(number)
    post_check(poster, VERDICT, head, status, conclusion, title, "\n".join(f"- {code(line)}" for line in lines))
    say("verdict", f"#{number} at {head}: {conclusion or status}: {title}")
    for line in lines:
        say("verdict", f"  {line}")
    summary(f"**#{number}** at {code(head)}: **{conclusion or status}**: {code(title)}")
    summary("\n".join(f"- {code(line)}" for line in lines))
    taken = taken_with(linked_stack(found, layer), layer)
    if layer.broken or not (plan or check or blame(layer, taken, refused)):
        return
    # The comment is made whole at each run from what stands now, so none says what no longer holds.
    plan = plan or (plan_said(check, head) if check else dict(NOT_READ, head=head))
    validated = validations(reader, git_dir, number, head) if plan["state"] == "none" else []
    waiting = waiting_for(found, layer, green, reader.repository) if plan["state"] == "drafts" else []
    kept = []
    if plan["state"] in ("none", "drafts"):
        try:
            kept = kept_grants(git_dir, head, layer.below.head if layer.below else "", plan["lines"])
        except RuntimeError as error:
            say("verdict", f"#{number}: whether an earlier run granted numbers could not be read: {error}")
    say_comment(poster, number, *comment_for(layer, taken, refused, plan, validated, waiting, kept))


# -- what a head drafts -------------------------------------------------------------------------------------------------

def output(name: str, value: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def cloned(number: int, ref: str, head: str) -> str:
    """A fresh clone of the pull request at `head`, on a branch of its name, the Ledger fetched. `Unread` when the
    repository could not be read."""
    work = str(Path(os.environ["WORK"]) / str(number))
    for pause in (*PAUSES, 0):
        made = subprocess.run(["git", "clone", "--quiet", "--no-checkout", repository_url(), work], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", check=False)
        if made.returncode == 0:
            break
        if not pause:
            raise Unread(f"the clone of #{number}: {made.stderr.strip()}")
        shutil.rmtree(work, ignore_errors=True)
        time.sleep(pause)
    try:
        fetch_pull(work, number)
        git(work, "checkout", "--quiet", "-B", ref, head)
    except RuntimeError as error:
        raise Unread(f"the clone of #{number}: {error}") from error
    fetched = tessr(["system", "fetch"], work)
    if fetched.returncode != 0:
        stop_engine(work)
        raise Unread("tessr system fetch:\n" + fetched.stdout + fetched.stderr)
    return work


def read_drafts(trusted: str, number: int, pull: dict, below: str = "") -> dict:
    """What the pull request's head drafts, by the pinned build's plan in a fresh clone of the head. The drafts it shares
    with the layer below, whose head is `below`, are those of the plan of the commit where it left that layer."""
    head, ref = pull["head"]["sha"], pull["head"]["ref"]
    work, lower = str(Path(os.environ["WORK"]) / str(number)), []
    try:
        cloned(number, ref, head)
        answer, _ = plan_json(work)
        if below and grants(answer, ""):
            git(work, "checkout", "--quiet", "-B", ref, git(trusted, "merge-base", below, head).stdout.strip())
            try:
                lower = drafts_in(grants(plan_json(work)[0], "\u2192"), "\u2192")
            except Refusal as refused:
                say("drafts", f"#{number}: the drafts of the layer below are not told apart: {refused}")
    except Refusal as refused:
        return {"head": head, "state": "refused", "lines": [], "endings": [], "text": refused.detail or refused.what}
    except FAILURES as error:
        say("drafts", f"#{number} at {head}: {error}")
        return dict(NOT_READ, head=head)
    finally:
        stop_engine(work)
    return plan_of(head, answer, lower)


def drafts() -> int:
    """The plan of each head that has no `drafts` of the App yet, or a refused one, since what it was refused for may be
    gone; of every layer of the stacks the event names. Holds no credential, posts nothing, and hands what it read to
    `verdict` as the job's output `plans`."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted = os.environ["TRUSTED"]
    found: dict[str, dict] = {}
    deadline = time.monotonic() + DRAFTS_SECONDS
    for layer in asked_layers(api)[1]:
        number, head = layer.number, layer.head
        if time.monotonic() > deadline:
            say("drafts", f"#{number} at {head}: left to the next run, this one having read for {DRAFTS_SECONDS} s")
            continue
        try:
            fetch_pull(trusted, number)
            if (check := drafts_check(api, head)) and check.get("conclusion") != "failure":
                say("drafts", f"#{number} at {head}: read already")
                continue
            if not found:
                fetch_build(trusted)
            # The last `validation` posted before the reading: `verdict` drops a reading that a refusal came after.
            seen = (latest_check(api, head, ATTESTATION) or {"id": 0})["id"]
            plan = dict(read_drafts(trusted, number, layer.pull, layer.below.head if layer.below else ""), seen=seen)
        except FAILURES as error:
            say("drafts", f"#{number} at {head}: {type(error).__name__}: {error}")
            plan = dict(NOT_READ, head=head)
        found[str(number)] = plan
        say("drafts", f"#{number} at {head}: {plan['state']}: " + (", ".join(plan["lines"]) or plan["text"] or "none")
            + "".join(f"; {line}, of a layer below" for line in plan.get("below", []))
            + "".join(f"; {line}, lands with the branch" for line in plan["endings"]))
    output("plans", handed(found))
    return 0


def drafting() -> int:
    """For the tests workflow, from the Default branch's checkout: `drafting=true` when the App's `drafts` on the pull
    request's head says it holds drafts, its own or those of the layers below, so that the workflow runs no test on
    it. Any other answer, no answer within `DRAFTS_WAIT` seconds, or an error reading it runs every test: the short
    cut is taken only on the App's word, and `verdict` never counts it as a pass."""
    if os.environ["GITHUB_EVENT_NAME"] != "pull_request":
        say("drafting", f"a {os.environ['GITHUB_EVENT_NAME']} run tests every head it is given")
        output("drafting", "false")
        return 0
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    head = os.environ["HEAD_SHA"]
    deadline = time.monotonic() + DRAFTS_WAIT
    try:
        check = drafts_check(api, head)
        while check is None and time.monotonic() < deadline:
            time.sleep(DRAFTS_POLL)
            check = drafts_check(api, head)
    except (RuntimeError, OSError, ValueError) as error:
        say("drafting", f"the App's {DRAFTS} on {head} could not be read, so every test runs: {error}")
        output("drafting", "false")
        return 0
    held = check is not None and check.get("conclusion") == "neutral"
    if check is None:
        say("drafting", f"no {DRAFTS} of the App on {head} within {DRAFTS_WAIT} s, so every test runs")
    elif held:
        print("::notice title=tests::drafting head, tests run after validation", flush=True)
        say("drafting", f"{head} holds drafts, {drafted_count(check)} its own: the tests run on the validated head")
        summary(f"Drafting head, tests run after validation: {code(head)}, {drafted_count(check)} drafts its own.")
    else:
        say("drafting", f"{head} drafts no act: every test runs")
    output("drafting", "true" if held else "false")
    return 0


# -- the validation -----------------------------------------------------------------------------------------------------

def state_path() -> Path:
    return Path(os.environ["RUNNER_TEMP"]) / "validation.json"


def tessr(arguments: list[str], cwd: str, extra: dict | None = None) -> subprocess.CompletedProcess[str]:
    """`tessr` as the pinned build, with the pull request's tree as its working directory and never on its path."""
    env = dict(os.environ, PYTHONPATH=str(Path(os.environ["TESSR_BUILD"]) / "src"), PYTHONSAFEPATH="1",
               PYTHONDONTWRITEBYTECODE="1", **(extra or {}))
    for name in TOKENS:
        env.pop(name, None)
    return subprocess.run([sys.executable, "-P", "-m", "tessr", *arguments], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", env=env, check=False)


def stop_engine(work: str) -> None:
    if Path(work, ".git").is_dir():
        tessr(["system", "engine", "stop"], work)


HOST_CODES = re.compile(r"^(?:tessr: )?error\[E-(ALLOC-(REMOTE|CONTENTION)|GIT|ENGINE)\b", re.MULTILINE)
"""The refusals of `tessr` that say the remote, git or the engine failed, and nothing of the tree."""


def with_findings(work: str, text: str, extra: dict | None = None) -> str:
    """`text`, a refusal of `tessr draft stop`; refused for the tree's findings (`E-DRAFT-FINDINGS`, judged against
    the refs the validation read from the remote, before it granted anything), followed by each finding, read by `tessr
    check` once the clone has fetched those refs. `extra`, the step's credentials for git, if any."""
    if "E-DRAFT-FINDINGS" not in text:
        return text
    fetched = tessr(["system", "fetch"], work, extra)
    checked = tessr(["check"], work) if fetched.returncode == 0 else fetched
    return text + "\n\n" + (checked.stdout + checked.stderr).strip()


def plan_json(work: str, extra: dict | None = None) -> tuple[dict, str]:
    """The validation's plan and its digest, read from the remote with `extra`, the step's credentials for git if any,
    or a Refusal that says why (`with_findings`); `Unread` when it is the remote that failed."""
    done = tessr(["draft", "stop", "--plan", "--json"], work, extra)
    if done.returncode != 0:
        shown = tessr(["draft", "stop", "--plan"], work, extra)
        said = (shown.stdout + shown.stderr).strip()
        if HOST_CODES.search(said) or shown.returncode == 0:
            raise Unread(f"tessr draft stop --plan: exit {done.returncode}: {said}")
        raise plan_refusal(with_findings(work, said, extra))
    answer = json.loads(done.stdout)
    return answer, answer["sync"]["digest"]


def authorise(api: Api, trusted: str, number: int, alone: bool) -> list[Layer]:
    """The layers to validate now, from the bottom up, or a Refusal that says what they wait for: those up to `number`
    when `alone`, as `Run workflow` asks, else every one of its stack that is ready for review."""
    found = open_layers(api)
    if number not in found:
        raise Refusal(f"#{number} is not open")
    layer = found[number]
    if layer.fork:
        raise Refusal(f"#{number} comes from another repository: a fork's change is validated at the desk")
    stack = linked_stack(found, layer)
    if not stack:
        raise Refusal(f"#{number} is in no linked stack that reaches {os.environ['DEFAULT_BRANCH']}")
    line = stack[:stack.index(layer) + 1] if alone else ready(stack)
    for each in line:
        read_layer(api, trusted, each)
    waiting = [wait.short for wait in waits(line)] or ([] if line else [f"#{stack[0].number}, still a draft pull request"])
    if waiting:
        raise Refusal(f"#{number} waits for {'; '.join(waiting)}")
    return line


def may_bind_names(layer: Layer) -> bool:
    """Whether the change touches what a validation binds names from: `.tessera/`, or a file the Default branch declares
    under `[global]`. The App's `drafts` on a head read before the pin listed names says none of them."""
    text = git(layer.graph.git_dir, "show", f"{MAIN}:.tessera/registries.toml").stdout
    files = tomllib.loads(text).get("global", {}).get("files", [])
    return any(path.startswith(".tessera/") or path in files for path in layer.changed)


def validated_already(api: Api, layer: Layer) -> bool:
    """Whether a validation would write nothing on `layer`: it holds the layer below, and its head is the App's
    validation, or drafts nothing by the App's `drafts` and binds no name. So a bell that rings on such a stack holds
    the one queue for seconds. A head whose last validation was refused is read again, which takes the refusal back."""
    if layer.below and not holds(layer.graph.git_dir, layer.head, layer.below.head):
        return False
    if (latest_check(api, layer.head, ATTESTATION) or {}).get("conclusion") == "failure":
        return False
    return bool(layer.graph.validates(layer.head)) or (
        (drafts_check(api, layer.head) or {}).get("conclusion") == "success" and not may_bind_names(layer))


def fetch_build(trusted: str) -> None:
    """The pinned build of `tessr`, checked out alone, once it is shown to be in the Default branch's history."""
    commit = os.environ["TESSR_COMMIT"]
    if git(trusted, "merge-base", "--is-ancestor", commit, MAIN, check=False).returncode != 0:
        raise SystemExit(f"validator: TESSR_COMMIT {commit} is not in the Default branch's history")
    build = os.environ["TESSR_BUILD"]
    subprocess.run(["git", "init", "--quiet", build], check=True)
    git(build, "remote", "add", "origin", repository_url())
    fetch(build, "--depth", "1", commit)
    git(build, "checkout", "--quiet", "--detach", commit)


def repository_url() -> str:
    return f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}"


def workflow_refusal(layer: Layer) -> Refusal | None:
    """The refusal of `layer`, which drafts, when it or a layer below changes a workflow, or None. The App asks for no
    permission to write workflows, and GitHub's reference names that permission for a branch's move: whether it asks for it
    when the branch changed one and the validation did not was never tried."""
    changing = [each for each in beneath(layer) if any(path.startswith(WORKFLOWS) for path in each.changed)]
    if not changing:
        return None
    main = code(os.environ["DEFAULT_BRANCH"])
    why = ("The validator has no permission to write GitHub's workflow files, which decide what runs with the repository's"
           " keys. GitHub may then refuse to move the branch, once the numbers are given: so none is given.")
    last = "The owner approves its new head: the validation starts by itself."
    if layer in changing:
        return Refusal(f"Not validated: this pull request drafts, and changes a file of {WORKFLOWS}", why,
                       [f"Put the change of {code(WORKFLOWS)} in a pull request of its own, which drafts nothing, and land it.",
                        f"Update this branch from {main}, so that it no longer changes these files, and push.", last])
    names = ", ".join(f"#{each.number}" for each in changing)
    return Refusal(f"Not validated: this pull request drafts, on top of {names}, which changes a file of {WORKFLOWS}",
                   f"{why} This branch holds the change of {names} too.",
                   [f"Land {names} first, alone. If it drafts too, its own comment says what to do.",
                    f"Update this branch from {main}, and push.", last])


def unwritable(work: str, layer: Layer, drafts: list[str]) -> None:
    """A Refusal when the App could not write the validation of `layer`, found before any number is granted: the change of a
    workflow (`workflow_refusal`), or a file whose name is not UTF-8, which no request can name. `drafts`, the Provisional
    ids it writes a number for."""
    if refusal := workflow_refusal(layer):
        raise refusal
    written = paths_holding(work, layer.head, drafts)
    named = [path for path in written if plain(path) != path]
    if named:
        raise Refusal("Not validated: a file that holds a draft has a name GitHub's API cannot take",
                      f"The validator writes the final numbers through GitHub's API, which names a file in plain UTF-8"
                      f" text, and {code(named[0])} is not.",
                      ["Rename the file, or take the provisional number out of it, and push.",
                       "The owner approves its new head: the validation starts by itself."])


def plan() -> int:
    """Authorise, then compute the plan of each layer not validated yet in a fresh clone of its head, so that a refusal
    of one stops the run before any number is granted. Holds no credential and writes nothing shared. Something to
    validate, or a refusal to post on a head, sends the next steps to `apply`. A stack that waits ends the run green when
    a bell rang, `verdict` saying what it waits for, and red when somebody asked for it by number."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted, asked = os.environ["TRUSTED"], os.environ.get("DISPATCHED")
    line: list[Layer] = []
    number, refused = 0, False
    for number in [int(asked)] if asked else pulls_of_event(api):
        try:
            line = authorise(api, trusted, number, bool(asked))
            break
        except Refusal as refusal:
            say("validator", str(refusal))
            summary(f"nothing validated: {code(str(refusal))}")
            refused = True
    known: list[str] = []
    while line and validated_already(api, line[0]):
        done = line.pop(0)
        for _, granted in validations(api, trusted, done.number, done.head):
            known += drafts_in(granted, "\u2192")
    if not line:
        say("validator", "nothing to validate")
        return 1 if asked and refused else 0
    fetch_build(trusted)
    state = {"known": known, "refused": None, "asked": number, "alone": bool(asked), "layers": [
        {"number": layer.number, "ref": layer.ref, "approved": layer.head, "login": layer.approval[0],
         "review": layer.approval[1], "below": layer.below.head if layer.below else ""} for layer in line]}
    writes = False
    for chosen, layer in zip(state["layers"], line):
        try:
            work = cloned(chosen["number"], chosen["ref"], chosen["approved"])
            try:
                answer, _ = plan_json(work)
            finally:
                stop_engine(work)
            say("validator", f"#{chosen['number']} at {chosen['approved']}, approved by {chosen['login']} (review"
                             f" {chosen['review']}): {', '.join(drafted(answer)) or 'drafts nothing'}")
            writes = writes or bool(grants(answer, "")) or bool(chosen["below"]) and not holds(
                trusted, chosen["approved"], chosen["below"])
            if writes:
                drafts = [grant["draft"] for grant in answer["sync"].get("grants", []) if "draft" in grant]
                unwritable(work, layer, drafts)
        except Refusal as refusal:
            state.update(refused=[refusal.what, refusal.why, refusal.do, refusal.detail], layers=[chosen])
            break
    state_path().write_text(json.dumps(state), "utf-8")
    output("next", "app")
    return 0


def moved_since(state: dict) -> tuple[str, int]:
    """Why the layers `plan` chose may no longer be validated as it read them, or "", and how the run then ends. Read last
    before the first number is granted, which nothing takes back: an approval withdrawn meanwhile grants none. A layer
    that changed rang for a run of its own."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    try:
        line = authorise(api, os.environ["TRUSTED"], state["asked"], state["alone"])
    except Refusal as refusal:
        return str(refusal), 1
    now = {(layer.number, layer.ref, layer.head, layer.below.head if layer.below else "") for layer in line}
    changed = [each["number"] for each in state["layers"]
               if (each["number"], each["ref"], each["approved"], each["below"]) not in now]
    return (f"#{changed[0]} changed since this run read it: the next run takes it", 0) if changed else ("", 0)


def refusal_check(app: Api, chosen: dict, refusal: Refusal) -> int:
    """A refusal after authorisation is the owner's to read: the App's `validation` check, failed, on the head, which
    `verdict` copies in the pull request's comment."""
    text = refusal.told(granted_numbers(os.environ["TRUSTED"], chosen["approved"]))
    say("validator", str(refusal))
    summary(f"#{chosen['number']}: **{refusal.what}**\n\n{text}")
    post_check(app, ATTESTATION, chosen["approved"], "completed", "failure", refusal.what, text)
    return 1


def grant(chosen: dict, work: str, known: list[str], push: dict) -> None:
    """Validate the layer in its clone: grant its numbers in the Ledger, write them in its tree, and judge that tree. The
    plan is read again just before, from the Ledger as it stands, and again if it moves in between, so what the commit
    and the attestation say is what was granted. A number granted already stays the draft's."""
    for _ in range(3):
        answer, digest = plan_json(work, push)
        done = tessr(["draft", "stop", "--digest", digest], work, push)
        said = (done.stdout + done.stderr).strip()
        say("validator", said)
        if done.returncode == 0:
            break
        if "E-DRAFT-FINDINGS" in said:
            raise plan_refusal(with_findings(work, said, push))
        if "E-SYNC-MOVED" not in said:
            raise stopped(chosen, said)
    else:
        raise stopped(chosen, said)
    names = drafts_in(grants(answer, "->"), "->")
    try:
        kept = kept_grants(os.environ["TRUSTED"], chosen["approved"], chosen["below"], grants(answer, "->"))
    except RuntimeError as error:
        kept = []
        say("validator", f"whether an earlier run granted numbers could not be read: {error}")
    chosen.update(grants=[line for name, line in zip(names, grants(answer, "->")) if name not in known]
                  + [line.replace("\u2192", "->") for line in kept],
                  recorded=recorded(answer))
    known += names
    git(work, "add", "--all")
    chosen["tree"] = git(work, "write-tree").stdout.strip()
    if chosen["tree"] == git(work, "rev-parse", "HEAD^{tree}").stdout.strip():
        return
    checked = tessr(["check"], work)
    if checked.returncode != 0:
        said = checked.stdout + checked.stderr
        if HOST_CODES.search(said):
            raise Refusal("Not validated: the validator's own tool failed once the numbers were given",
                          "`tessr` failed before it could check the files the final numbers are written in, so the branch"
                          " was left as it was. It found no mistake in this pull request.",
                          [again(chosen["number"]), "If it fails again, give what `tessr` printed, below, to whoever"
                                                    " maintains the validator."], said)
        refusal = plan_refusal(said)
        refusal.what = "Not validated: once numbered, the files of this pull request fail tessr check"
        raise refusal


def stopped(chosen: dict, said: str) -> Refusal:
    return Refusal("Not validated: tessr stopped while it was giving the numbers",
                   "The numbers are recorded in a register that every branch shares. Another branch may have written there"
                   " several times in a row, GitHub may have refused the write, or `tessr` itself failed.",
                   [again(chosen["number"]), "If it stops again, give what `tessr` printed, below, to whoever maintains the"
                                             " validator."], said)


def unmoved(chosen: dict, now: str, refusal: Refusal) -> Refusal:
    """The branch stands at `now`, not at its validation: pushed since, or GitHub refused the move for a reason of its
    own, which a new approval would not change."""
    if now and now != chosen["approved"]:
        return Refusal("Not validated: the branch was pushed while the validator worked",
                       "The final numbers were ready, but the branch holds a newer commit than the approved one, and the"
                       " validator never overwrites a push.",
                       ["The owner reads the new commits and approves the pull request again: approve its new head, and"
                        " the validation starts by itself."], refusal.detail)
    return Refusal("Not validated: GitHub refused to move the branch",
                   "The final numbers were ready, and GitHub refused to put them on the branch, though nobody pushed"
                   " there meanwhile. A new approval would change nothing: a permission or a rule of the repository"
                   " stands in the way.",
                   ["Read what GitHub answered, below. If it names a permission, an administrator checks the permissions of"
                    " the App `" + APP_SLUG + "`; if it names a rule, the repository's rulesets.", again(chosen["number"])],
                   refusal.detail)


def content(app: Api, data: bytes) -> dict:
    """A file's bytes in a tree's entry: as text, or, since a request is UTF-8, as a blob made first."""
    try:
        return {"content": data.decode("utf-8")}
    except UnicodeDecodeError:
        return {"sha": send(app, "POST", "git/blobs", {"content": base64.b64encode(data).decode("ascii"),
                                                      "encoding": "base64"})["sha"]}


def write(app: Api, chosen: dict, work: str, below: str) -> str:
    """The head of the layer once validated: its own when the validation changes nothing, it holds `below`, the head of
    the layer below, and the App's `drafts` does not say that it drafts; else the App's commit on it, whose second parent
    is `below` when the head does not hold it. The successor of a drafted rename is bound with no change to the tree, and
    only a new head starts the tests: its commit is empty.
    GitHub signs the commit because the request names no author. Its tree is compared before the commit exists, and it is
    attested before the branch moves, without force, so no head is ever a validation nothing attests."""
    approved, before = chosen["approved"], git(work, "rev-parse", "HEAD^{tree}").stdout.strip()
    brought = [below] if below and not holds(work, approved, below) else []
    held = (drafts_check(app, approved) or {}).get("conclusion") == "neutral"
    if chosen["tree"] == before and not brought and not held:
        say("validator", f"#{chosen['number']}: nothing to validate at {approved}")
        if (latest_check(app, approved, ATTESTATION) or {}).get("conclusion") == "failure":  # an earlier refusal
            post_check(app, ATTESTATION, approved, "completed", "success", "nothing to validate", "")
        return approved
    listed = git(work, "diff", "--cached", "--raw", "--no-abbrev", "--no-renames", "-z", approved).stdout.split("\0")
    entries = []
    for change, path in zip(listed[0::2], listed[1::2]):
        _, mode, _, blob, status = change.split(" ")
        if status == "D":
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
        else:  # read from git, never through the working tree, where a link of the pull request could lead elsewhere
            data = subprocess.run(["git", "-C", work, "cat-file", "blob", blob], capture_output=True, check=True).stdout
            entries.append({"path": path, "mode": mode, "type": "blob", **content(app, data)})
    tree = send(app, "POST", "git/trees", {"base_tree": before, "tree": entries})["sha"] if entries else before
    if tree != chosen["tree"]:
        raise Refusal("Not validated: GitHub did not store the files as the validator sent them",
                      "The validator compares what GitHub stored with what it made, and the two differ, so it committed"
                      " nothing.", [again(chosen["number"]), "If it happens again, tell whoever maintains the validator."],
                      f"GitHub holds tree {tree}, not the validation's {chosen['tree']}")
    message = (f"{HEADLINE}\n\nValidated-by: {chosen['login']}, review {chosen['review']}, on {approved}\n"
               + "".join(f"Granted: {line}\n" for line in chosen["grants"])
               + "".join(f"Recorded: {line}\n" for line in chosen["recorded"]))
    made = send(app, "POST", "git/commits", {"message": message, "tree": tree, "parents": [approved, *brought]})["sha"]
    post_check(app, ATTESTATION, made, "completed", "success", f"validated {approved[:12]}",
               attestation_summary(chosen, tree), external_id=approved)
    branch = quoted(chosen["ref"])
    try:
        send(app, "PATCH", f"git/refs/heads/{branch}", {"sha": made, "force": False})
    except Refusal as refusal:
        status, found = app.call("GET", app.repo(f"git/ref/heads/{branch}"))
        now = found["object"]["sha"] if status == 200 and isinstance(found, dict) else ""
        if now != made:  # else the answer of a move that was made got lost
            raise unmoved(chosen, now, refusal) from refusal
    say("validator", f"#{chosen['number']}: validated {approved} as {made}")
    summary(f"#{chosen['number']}: validated {code(approved)} as {code(made)}\n\n"
            + "\n".join(f"- {code(line)}" for line in chosen["grants"]))
    return made


def apply() -> int:
    """Validate every layer in its clone, then write each on its branch, from the bottom up: a layer refused leaves every
    branch where it was. Each write can run again: the Ledger keeps a draft's number, and a run takes the stack where
    the one before left it."""
    state = json.loads(state_path().read_text("utf-8"))
    app = Api(os.environ["APP_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    if state["refused"]:
        return refusal_check(app, state["layers"][0], Refusal(*state["refused"]))
    why, ended = moved_since(state)
    if why:
        say("validator", why)
        summary(f"nothing validated: {code(why)}")
        return ended
    url = repository_url()
    # The App's token reaches git through this process's environment alone, for this repository's URL alone.
    push = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.https://x-access-token:{os.environ['APP_TOKEN']}@"
            f"{url.split('://', 1)[1]}.insteadOf", "GIT_CONFIG_VALUE_0": url}
    below = state["layers"][0]["below"]
    try:
        for chosen in state["layers"]:
            work = str(Path(os.environ["WORK"]) / str(chosen["number"]))
            try:
                grant(chosen, work, state["known"], push)
            finally:
                stop_engine(work)
        for chosen in state["layers"]:
            below = write(app, chosen, str(Path(os.environ["WORK"]) / str(chosen["number"])), below)
    except Refusal as refusal:
        return refusal_check(app, chosen, refusal)
    return 0


def main(argv: list[str]) -> int:
    commands = {"plan": plan, "apply": apply, "verdict": verdict, "drafts": drafts, "drafting": drafting}
    if len(argv) != 2 or argv[1] not in commands:
        print(f"usage: validator.py {{{','.join(commands)}}}", file=sys.stderr)
        return 2
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
