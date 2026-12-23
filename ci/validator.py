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
An approval a push left behind is dismissed as the App, unless the head moved again meanwhile.

What a head drafts. `drafts`, holding no credential, runs the pinned build's `tessr draft stop --plan` on each head
whose plan is not read yet, and `verdict` posts what it found as the App's check run `drafts` on the head and as one
comment on the pull request, edited in place. The count is the layer's own: what the layers below draft is told apart.
A drafted ending (a retirement, a release, a restore or a relink, a line of `.tessera/moves`) is written by no
validation (ADR-34.2.11.7): it lands with the branch, and the first validation after the landing records it in the
Ledger; the comment and the check run name it, and it holds no head. The tests workflow reads the check run `drafts`
(`drafting`) and runs no test on a head that holds drafts: its job `linux` is then skipped, which the ruleset reads as
passing and `verdict` never does."""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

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


class Refusal(Exception):
    """A reason this run stops, in the words a pull request or the run shows."""


# -- what a run prints --------------------------------------------------------------------------------------------------

def say(prefix: str, text: str) -> None:
    """Every line printed starts with `prefix`, so no text a pull request controls (a path, a branch, tessr's output
    quoting either) begins a line and is read as a workflow command."""
    for line in str(text).splitlines() or [""]:
        print(f"{prefix}: {line}", flush=True)


def summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text.rstrip("\n") + "\n")


def code(text: str) -> str:
    """`text` as one Markdown code span: a pull request's path cannot close it or break the line."""
    return "`" + str(text).replace("`", "'").replace("\n", " ").replace("\r", " ") + "`"


# -- the host's API -----------------------------------------------------------------------------------------------------

class Api:
    def __init__(self, token: str, repository: str) -> None:
        self.token = token
        self.repository = repository
        self.url = os.environ.get("GITHUB_API_URL", "https://api.github.com")

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, object]:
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
        return status, (json.loads(raw) if raw.strip() else None)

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
        raise Refusal(f"GitHub refused {method} {path}: HTTP {status}: {answer}")
    return answer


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
    review submitted before `since` (`reset_at`) was given for another change and decides nothing."""
    latest: dict[str, tuple[str, str, int]] = {}
    for review in reviews:
        if since and str(review.get("submitted_at") or "") < since:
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


def judge_jobs(runs: list[dict], jobs_of: Callable[[dict], list[dict]], pull: dict, head: str,
               required: list[tuple[str, str, int | None]],
               integration_of: Callable[[dict], int | None], since: str = "") -> tuple[list, list]:
    """The required jobs on `head`: the ones still to come and the ones that failed, each as a line. Each is judged
    as a job of the latest run of its own workflow file, of this pull request, on this head: it counts once it has
    completed, whatever the run's other jobs still do, so a job no check requires never holds the verdict. A job
    skipped is a job that did not pass: the tests workflow skips `linux` on a head that drafts acts. `required` holds
    each job's workflow file, name and the integration its rule names (None: any). A run created before `since`
    (`reset_at`) ran on another base and is not read: the host names its present base in every run's `pull_requests`,
    whatever base it ran against (measured on CodeRoasted/tessera#66, 2026-12-07)."""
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
        run = max(mine, key=lambda found: found["id"])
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
    done = subprocess.run(["git", "-C", git_dir, *args], capture_output=True, text=True, encoding="utf-8",
                          env=env, check=False)
    if check and done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: exit {done.returncode}: {done.stderr.strip()}")
    return done


def fetch_pull(git_dir: str, number: int) -> None:
    git(git_dir, "fetch", "--quiet", "--no-tags", "origin", f"+refs/pull/{number}/head:refs/validator/pull/{number}",
        f"+refs/heads/{os.environ['DEFAULT_BRANCH']}:{MAIN}")


def changed_paths(git_dir: str, head: str, onto: str) -> list[str]:
    """The paths the pull request's page shows: what `head` changes since it left `onto`."""
    base = git(git_dir, "merge-base", onto, head).stdout.strip()
    listed = git(git_dir, "diff", "--name-only", "--no-renames", "-z", base, head).stdout
    return [path for path in listed.split("\0") if path]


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
    return f"{repository_url()}/actions/runs/{os.environ['GITHUB_RUN_ID']}"


def post_check(api: Api, name: str, head: str, status: str, conclusion: str | None, title: str, text: str,
               external_id: str = "") -> None:
    body: dict = {"name": name, "head_sha": head, "status": status, "details_url": run_url(),
                  "output": {"title": title[:250], "summary": text[:TEXT_LIMIT] or title}}
    if conclusion:
        body["conclusion"] = conclusion
    if external_id:
        body["external_id"] = external_id
    send(api, "POST", "check-runs", body)


def drafts_check(api: Api, head: str) -> dict | None:
    """The App's latest completed `drafts` check run on `head`, or None. A check run of that name that anyone else
    posts is not read."""
    runs = api.pages(api.repo(f"commits/{head}/check-runs?check_name={DRAFTS}&filter=all"), "check_runs")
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
    if not isinstance(plan, dict) or plan.get("head") != head or plan.get("state") not in ("drafts", "none", "refused"):
        return None
    lines, ends, below, text = plan.get("lines"), plan.get("endings"), plan.get("below", []), plan.get("text")
    if not all(isinstance(each, list) and all(isinstance(line, str) for line in each) for each in (lines, ends, below)) \
            or not isinstance(text, str):
        return None
    if (plan["state"] == "drafts") != bool(lines or below) or (plan["state"] == "refused" and ends):
        return None
    return {"head": head, "state": plan["state"], "lines": [line[:200] for line in lines],
            "endings": [line[:200] for line in ends], "text": text[:TEXT_LIMIT],
            **({"below": [line[:200] for line in below]} if below else {})}


def listed(lines: list[str]) -> str:
    shown = ", ".join(code(line) for line in lines[:LISTED])
    return shown + (f" and {len(lines) - LISTED} more" if len(lines) > LISTED else "")


def landing(ends: list[str]) -> str:
    """The comment's paragraph on the drafted endings of a head, empty when it has none."""
    if not ends:
        return ""
    them = "it" if len(ends) == 1 else "them"
    return (f"\n\nIt also drafts {quantity(len(ends), 'ending', 'endings')}, which no validation writes: {listed(ends)}."
            f" Approving the head lets {them} land with the branch, and the first validation after the landing"
            f" records {them} in the Ledger.")


def drafts_comment(plan: dict, validated: list[tuple[str, list[str]]] = ()) -> str:
    """The App's comment on a pull request, in plain words: what its head drafts and what approving it does, or, on a
    head that drafts nothing after the App validated the pull request, what each validation granted, as the App's
    `validation` on it records; then the head's drafted endings, if any."""
    head, lines, ends = plan["head"], plan["lines"], plan["endings"]
    lower = quantity(len(plan.get("below", [])), "draft", "drafts") + " of the layers below"
    if plan["state"] == "drafts" and not lines:
        return (f"{MARK}\nThis pull request drafts no act of its own at {code(head[:12])}, and holds {lower}: the tests run"
                " once every layer is approved and validated." + landing(ends))
    if plan["state"] == "drafts":
        them = "it" if len(lines) == 1 else "them"
        return (f"{MARK}\nThis pull request drafts {quantity(len(lines), 'act', 'acts')}. Approving it validates {them}:"
                f" {listed(lines)}. Until then, checks that refuse provisional ids are expected to fail, and the tests"
                f" run after the validation.\n\nAt {code(head[:12])}. The numbers are the plan's as the Ledger stands"
                " now: if another pull request takes them first, the validation grants the next free ones."
                + (f" It also holds {lower}, validated with them." if plan.get("below") else "")
                + landing(ends))
    if plan["state"] == "refused":
        first = (plan["text"].strip().splitlines() or ["refused"])[0]
        return (f"{MARK}\nThe draft's plan is refused at {code(head[:12])}, so approving this head validates nothing:"
                f" {code(first)}")
    if validated:
        said = "; then ".join(f"at {code(commit[:12])}: {listed(granted) if granted else 'no number granted'}"
                              for commit, granted in validated)
        where = "" if validated[-1][0] == head else f" at {code(head[:12])}, which drafts no act"
        return f"{MARK}\nThis pull request was validated {said}; the tests run in full{where}." + landing(ends)
    return f"{MARK}\nThis pull request drafts no act at {code(head[:12])}: the tests run in full." + landing(ends)


def say_drafts(app: Api, plan: dict) -> None:
    """Post what the head drafts as the App's check run `drafts` on it."""
    head, lines = plan["head"], plan["lines"]
    ends = "".join(f"\n- {code(line)}, lands with the branch" for line in plan["endings"])
    if plan["state"] == "drafts":
        ends = "".join(f"\n- {code(line)}, of a layer below" for line in plan.get("below", [])) + ends
        post_check(app, DRAFTS, head, "completed", "neutral",
                   f"{quantity(len(lines), 'drafted act', 'drafted acts')}: approving the head validates"
                   f" {'it' if len(lines) == 1 else 'them'}" if lines else "no drafted act but those of the layers below",
                   ("\n".join(f"- {code(line)}" for line in lines) + ends).lstrip("\n"), external_id=str(len(lines)))
    elif plan["state"] == "refused":
        post_check(app, DRAFTS, head, "completed", "failure", "the draft's plan is refused",
                   f"```\n{plan['text']}\n```", external_id="0")
    else:
        post_check(app, DRAFTS, head, "completed", "success", "no drafted act: the tests run in full", ends.lstrip("\n"),
                   external_id="0")


def say_comment(app: Api, number: int, plan: dict, validated: list[tuple[str, list[str]]] = ()) -> None:
    """Write the App's one comment on the pull request, edited in place. Only a head that drafts acts, or one the App
    validated, starts it: a pull request that never drafted gets none, and one whose plan is refused for a reason of
    the host's own (a fetch that failed) gets no new one."""
    body = drafts_comment(plan, validated)
    mine = [comment for comment in app.pages(app.repo(f"issues/{number}/comments"))
            if (comment.get("user") or {}).get("login") == f"{APP_SLUG}[bot]"
            and str(comment.get("body", "")).startswith(MARK)]
    if mine:
        comment = min(mine, key=lambda found: found["id"])
        if comment.get("body") == body:
            return
        send(app, "PATCH", f"issues/comments/{comment['id']}", {"body": body})
    elif plan["state"] == "drafts" or plan["endings"] or validated:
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
        if not self.below:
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


def waits(line: list[Layer]) -> list[str]:
    """What must happen before `line`, read already, is validated in one run, each naming its pull request."""
    found = []
    for layer in line:
        if layer.pull.get("draft"):
            found.append(f"#{layer.number}, still a draft pull request")
        elif not layer.approval:
            found.append(f"the owner's approval of #{layer.number}")
        if undone := layer.undone:
            found.append(f"an update of #{layer.number} from {layer.below.ref}, #{layer.below.number}, whose"
                         f" {undone[:12]} it lacks")
    return found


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
            closed = api.pages(api.repo(f"pulls?state=closed&head={owner}:{urllib.parse.quote(left[at])}")) \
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

def pulls_of_event(api: Api) -> list[int]:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    if "pull_request" in event:
        return [event["pull_request"]["number"]]
    run = event.get("workflow_run") or {}
    numbers = [entry["number"] for entry in run.get("pull_requests") or []]
    if numbers or not run:
        return numbers
    head = run.get("head_repository") or {}
    owner = (head.get("owner") or {}).get("login")
    if not owner or not run.get("head_branch"):
        return []
    found = api.pages(api.repo(f"pulls?state=open&head={owner}:{run['head_branch']}"))
    return [pull["number"] for pull in found if pull["head"]["sha"] == run.get("head_sha")]


def asked_layers(api: Api) -> tuple[dict[int, Layer], list[Layer]]:
    """Every open pull request, and the layers of each stack this event names one of, each after the one below it."""
    found, layers = open_layers(api), []
    for number in pulls_of_event(api):
        if number in found:
            layers += [layer for layer in joined(found, number) if layer not in layers]
    return found, layers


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


def waits_below(layer: Layer, green: set[int]) -> str:
    """Why the layer below keeps `layer` from landing, or ""; `green`, the layers whose `verdict` is a success."""
    below = layer.below
    if not below:
        return "" if layer.linked else f"an open pull request of {layer.base}, its base"
    if undone := layer.undone:
        return f"an update from {below.ref}, #{below.number}, whose {undone[:12]} this branch lacks"
    if not holds(layer.graph.git_dir, layer.head, below.head):
        return f"the validation of #{below.number} to be brought up: run workflow validator with {layer.number}"
    return "" if below.number in green else f"#{below.number}, the layer below, which is not green"


def judge(api: Api, git_dir: str, layer: Layer, found: dict[int, Layer], held: str,
          green: set[int], required_now: Callable[[], list]) -> tuple[str, str | None, str, list[str]]:
    """The verdict on `layer`, its stack read already: its status, conclusion, title and lines. `held` says
    what the head drafts, "" when nothing: such a head runs no gate and no test, and waits. `required_now` reads the
    required jobs (`required_jobs`)."""
    default = os.environ["DEFAULT_BRANCH"]
    lines: list[str] = []
    elsewhere = sorted({other.base for other in found.values() if other.pull["head"]["label"] ==
                        layer.pull["head"]["label"] and other.base != layer.base})
    if elsewhere:
        return "completed", "failure", "a pull request from this branch targets another base", [
            f"the branch is also proposed into {', '.join(elsewhere)}, whose runs cannot be told from this one's;"
            " close that pull request"]
    if layer.below and not layer.linked:
        numbers = " ".join(f"-F 'pull_requests[]={each.number}'" for each in beneath(layer))
        return "completed", "failure", f"link this stack: merged now, it would land in {layer.base}, not in {default}", [
            f"link: gh api repos/{api.repository}/stacks {numbers}",
            "linking starts no run: rerun the workflow tessera of this pull request, or push"]
    earlier = sorted(set(standing_approvals(layer.reviews)) - set(layer.approvals))
    if earlier:
        lines.append(f"review: {', '.join(earlier)} approved before the base changed at {layer.since}, which covers"
                     f" nothing: approve {layer.head[:12]} again")
    if layer.missing:
        lines.append(f"review: {len(layer.missing)} owned paths need an owner's approval of {layer.head[:12]}, the first"
                     f" {layer.missing[0]}")
    if held:
        stack = linked_stack(found, layer)
        taken = ready(stack) if layer in ready(stack) else stack[:stack.index(layer) + 1] if stack else []
        waiting = waits(taken) or [waits_below(layer, green) or "the validation"]
        lines += [f"waiting: {line}" for line in waiting]
        if len(taken) > 1:
            lines.append("to validate the layers up to this one alone: Actions, validator, Run workflow, with the number"
                         f" {layer.number}")
        if not layer.approval:
            return "in_progress", None, f"waiting for the owner's approval: {held}", lines
        return "in_progress", None, f"approved, waiting for {'; '.join(waiting)}: {held}", lines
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
    reasons = [reason for reason in (waits_below(layer, green), "the required jobs" if waiting else "",
                                     "the owner's review" if layer.missing else "") if reason]
    if reasons:
        return "in_progress", None, f"waiting for {', and '.join(reasons)}", lines
    covered_by = "covered by the owner's approval" if layer.owned else "no owned path changed"
    return "completed", "success", f"judged, and {covered_by}", lines


def held_drafts(plan: dict | None, check: dict | None) -> str:
    """What a head drafts, in the words of its `verdict`, by the plan read now or the App's `drafts` on it; "" when it
    holds no draft, or its plan is refused, which its required jobs then say."""
    if not plan and not check:
        return "what it drafts is not read yet"
    if (plan["state"] != "drafts") if plan else (check.get("conclusion") != "neutral"):
        return ""
    count = len(plan["lines"]) if plan else drafted_count(check)
    return quantity(count, "draft", "drafts") if count else "no draft but those of the layers below"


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
    for layer in layers:
        read_layer(reader, git_dir, layer)
    green: set[int] = set()
    required = functools.cache(lambda: required_jobs(reader, git_dir, os.environ["DEFAULT_BRANCH"], MAIN))
    for layer in layers:
        number, head = layer.number, layer.head
        plan = sound_plan(plans.get(str(number)) if isinstance(plans, dict) else None, head)
        if plan:
            say_drafts(poster, plan)
        check = None if plan else drafts_check(reader, head)
        dismissed = dismiss_stale(reader, poster, layer)
        try:
            status, conclusion, title, lines = judge(
                reader, git_dir, layer, found, held_drafts(plan, check), green, required)
        except Refusal as refusal:
            status, conclusion, title, lines = "completed", "failure", str(refusal), []
        lines = dismissed + lines
        if conclusion == "success":
            green.add(number)
        post_check(poster, VERDICT, head, status, conclusion, title, "\n".join(f"- {code(line)}" for line in lines))
        say("verdict", f"#{number} at {head}: {conclusion or status}: {title}")
        for line in lines:
            say("verdict", f"  {line}")
        summary(f"**#{number}** at {code(head)}: **{conclusion or status}**: {code(title)}")
        summary("\n".join(f"- {code(line)}" for line in lines))
        # A head that drafts nothing says what the App's validations on it granted, read at each run.
        nothing = plan["state"] == "none" if plan else (check or {}).get("conclusion") == "success"
        validated = validations(reader, git_dir, number, head) if nothing else []
        if plan or validated:
            say_comment(poster, number, plan or {"head": head, "state": "none", "lines": [], "endings": [], "text": ""},
                        validated)
    return 0


# -- what a head drafts -------------------------------------------------------------------------------------------------

def output(name: str, value: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def cloned(number: int, ref: str, head: str) -> str:
    """A fresh clone of the pull request at `head`, on a branch of its name, the Ledger fetched."""
    work = str(Path(os.environ["WORK"]) / str(number))
    subprocess.run(["git", "clone", "--quiet", "--no-checkout", repository_url(), work], check=True)
    fetch_pull(work, number)
    git(work, "checkout", "--quiet", "-B", ref, head)
    fetched = tessr(["system", "fetch"], work)
    if fetched.returncode != 0:
        stop_engine(work)
        raise RuntimeError("tessr system fetch:\n" + fetched.stdout + fetched.stderr)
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
    except (Refusal, RuntimeError) as refused:
        return {"head": head, "state": "refused", "lines": [], "endings": [], "text": str(refused)}
    finally:
        stop_engine(work)
    return plan_of(head, answer, lower)


def drafts() -> int:
    """The plan of each head that has no `drafts` of the App yet, of every layer of the stacks the event names. Holds no
    credential, posts nothing, and hands what it read to `verdict` as the job's output `plans`."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted = os.environ["TRUSTED"]
    found: dict[str, dict] = {}
    for layer in asked_layers(api)[1]:
        number, head = layer.number, layer.head
        fetch_pull(trusted, number)
        if drafts_check(api, head):
            say("drafts", f"#{number} at {head}: read already")
            continue
        if not found:
            fetch_build(trusted)
        plan = found[str(number)] = read_drafts(trusted, number, layer.pull, layer.below.head if layer.below else "")
        say("drafts", f"#{number} at {head}: {plan['state']}: " + (", ".join(plan["lines"]) or plan["text"] or "none")
            + "".join(f"; {line}, of a layer below" for line in plan.get("below", []))
            + "".join(f"; {line}, lands with the branch" for line in plan["endings"]))
    output("plans", json.dumps(found, separators=(",", ":")))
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
    for name in ("APP_TOKEN", "READ_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        env.pop(name, None)
    return subprocess.run([sys.executable, "-P", "-m", "tessr", *arguments], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", env=env, check=False)


def stop_engine(work: str) -> None:
    if Path(work, ".git").is_dir():
        tessr(["system", "engine", "stop"], work)


WAY_OUT = ("Fix the branch until tessr check passes on it (a finding a change of the Default branch brought goes once"
           " the branch is updated from it), then approve its new head: that validation grants what is left and"
           " renames under its number every draft the Ledger grants already.")
"""What the owner does after a validation refused for the tree's findings, whether or not it granted first: a draft
the Ledger already grants is judged as the validation's own (ADR-34.2.11.1) and the next validation finishes it."""


def with_findings(work: str, text: str, extra: dict | None = None) -> str:
    """`text`, a refusal of `tessr draft stop`; refused for the tree's findings (`E-DRAFT-FINDINGS`, judged against
    the refs the validation read from the remote, before it granted anything), followed by each finding, read by `tessr
    check` once the clone has fetched those refs, and the way out. `extra`, the step's credentials for git, if any."""
    if "E-DRAFT-FINDINGS" not in text:
        return text
    fetched = tessr(["system", "fetch"], work, extra)
    checked = tessr(["check"], work) if fetched.returncode == 0 else fetched
    return text + "\n\n" + (checked.stdout + checked.stderr).strip() + "\n\n" + WAY_OUT


def plan_json(work: str, extra: dict | None = None) -> tuple[dict, str]:
    """The validation's plan and its digest, read from the remote with `extra`, the step's credentials for git if any,
    or a Refusal that says why (`with_findings`)."""
    done = tessr(["draft", "stop", "--plan", "--json"], work, extra)
    if done.returncode != 0:
        shown = tessr(["draft", "stop", "--plan"], work, extra)
        raise Refusal("the draft's plan is refused:\n"
                      + with_findings(work, (shown.stdout + shown.stderr).strip(), extra))
    answer = json.loads(done.stdout)
    return answer, answer["sync"]["digest"]


def authorise(api: Api, trusted: str, number: int, alone: bool) -> list[Layer]:
    """The layers to validate now, from the bottom up, or a Refusal that says what they wait for: those up to `number`
    when `alone`, as `Run workflow` asks, else every one of its stack that is ready for review."""
    found = open_layers(api)
    if number not in found:
        raise Refusal(f"#{number} is not open")
    layer = found[number]
    if (layer.pull["head"].get("repo") or {}).get("full_name") != api.repository:
        raise Refusal(f"#{number} comes from another repository: a fork's change is validated at the desk")
    stack = linked_stack(found, layer)
    if not stack:
        raise Refusal(f"#{number} is in no linked stack that reaches {os.environ['DEFAULT_BRANCH']}")
    line = stack[:stack.index(layer) + 1] if alone else ready(stack)
    for each in line:
        read_layer(api, trusted, each)
    waiting = waits(line) or ([] if line else [f"#{stack[0].number}, still a draft pull request"])
    if waiting:
        raise Refusal(f"#{number} waits for {'; '.join(waiting)}")
    return line


def may_bind_names(layer: Layer) -> bool:
    """Whether the change touches what a validation binds names from: `.tessera/`, or a file the Default branch declares
    under `[global]`. A plan cannot say it: a build before 0.1.0.dev7 leaves out the names it would bind."""
    text = git(layer.graph.git_dir, "show", f"{MAIN}:.tessera/registries.toml").stdout
    files = tomllib.loads(text).get("global", {}).get("files", [])
    return any(path.startswith(".tessera/") or path in files for path in layer.changed)


def validated_already(api: Api, layer: Layer) -> bool:
    """Whether a validation would write nothing on `layer`: it holds the layer below, and its head is the App's
    validation, or drafts nothing by the App's `drafts` and binds no name. So a bell that rings on such a stack holds
    the one queue for seconds."""
    if layer.below and not holds(layer.graph.git_dir, layer.head, layer.below.head):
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
    git(build, "fetch", "--quiet", "--no-tags", "--depth", "1", repository_url(), commit)
    git(build, "checkout", "--quiet", "--detach", commit)


def repository_url() -> str:
    return f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}"


def plan() -> int:
    """Authorise, then compute the plan of each layer not validated yet in a fresh clone of its head, so that a refusal
    of one stops the run before any number is granted. Holds no credential and writes nothing shared. Something to
    validate, or a refusal to post on a head, sends the next steps to `apply`."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted, asked = os.environ["TRUSTED"], os.environ.get("DISPATCHED")
    line: list[Layer] = []
    for number in [int(asked)] if asked else pulls_of_event(api):
        try:
            line = authorise(api, trusted, number, bool(asked))
            break
        except Refusal as refusal:
            say("validator", str(refusal))
            summary(f"nothing validated: {code(str(refusal))}")
    known: list[str] = []
    while line and validated_already(api, line[0]):
        done = line.pop(0)
        for _, granted in validations(api, trusted, done.number, done.head):
            known += drafts_in(granted, "\u2192")
    if not line:
        say("validator", "nothing to validate")
        return 0
    fetch_build(trusted)
    state = {"known": known, "refused": "", "layers": [
        {"number": layer.number, "ref": layer.ref, "approved": layer.head, "login": layer.approval[0],
         "review": layer.approval[1], "below": layer.below.head if layer.below else ""} for layer in line]}
    for chosen in state["layers"]:
        try:
            work = cloned(chosen["number"], chosen["ref"], chosen["approved"])
            try:
                answer, _ = plan_json(work)
            finally:
                stop_engine(work)
            say("validator", f"#{chosen['number']} at {chosen['approved']}, approved by {chosen['login']} (review"
                             f" {chosen['review']}): {', '.join(drafted(answer)) or 'drafts nothing'}")
        except Refusal as refusal:
            state.update(refused=str(refusal), layers=[chosen])
            break
    state_path().write_text(json.dumps(state), "utf-8")
    output("next", "app")
    return 0


def refusal_check(app: Api, chosen: dict, text: str) -> int:
    """A refusal after authorisation is the owner's to read: the App's `validation` check, failed, on the head."""
    say("validator", text)
    summary(f"#{chosen['number']} not validated:\n\n```\n{text[:TEXT_LIMIT]}\n```")
    post_check(app, ATTESTATION, chosen["approved"], "completed", "failure", "not validated", f"```\n{text}\n```")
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
            raise Refusal("the validation is refused before it granted anything:\n" + with_findings(work, said, push))
        if "E-SYNC-MOVED" not in said:
            raise Refusal(STOPPED + said)
    else:
        raise Refusal(STOPPED + said)
    names = drafts_in(grants(answer, "->"), "->")
    chosen.update(grants=[line for name, line in zip(names, grants(answer, "->")) if name not in known],
                  recorded=recorded(answer))
    known += names
    git(work, "add", "--all")
    chosen["tree"] = git(work, "write-tree").stdout.strip()
    if chosen["tree"] == git(work, "rev-parse", "HEAD^{tree}").stdout.strip():
        return
    checked = tessr(["check"], work)
    if checked.returncode != 0:
        raise Refusal("the validated tree fails tessr check, so it is not committed; its numbers are granted:\n"
                      + checked.stdout + checked.stderr + "\n" + WAY_OUT)


STOPPED = ("the validation is refused; its numbers may be granted already, and running the validator again finishes"
           " it:\n")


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
        return approved
    listed = git(work, "diff", "--cached", "--raw", "--no-abbrev", "--no-renames", "-z", approved).stdout.split("\0")
    entries = []
    for change, path in zip(listed[0::2], listed[1::2]):
        _, mode, _, blob, status = change.split(" ")
        if status == "D":
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
        else:  # read from git, never through the working tree, where a link of the pull request could lead elsewhere
            text = subprocess.run(["git", "-C", work, "cat-file", "blob", blob], capture_output=True, check=True).stdout
            entries.append({"path": path, "mode": mode, "type": "blob", "content": text.decode("utf-8")})
    tree = send(app, "POST", "git/trees", {"base_tree": before, "tree": entries})["sha"] if entries else before
    if tree != chosen["tree"]:
        raise Refusal(f"GitHub holds tree {tree}, not the validation's {chosen['tree']}: nothing is committed")
    message = (f"{HEADLINE}\n\nValidated-by: {chosen['login']}, review {chosen['review']}, on {approved}\n"
               + "".join(f"Granted: {line}\n" for line in chosen["grants"])
               + "".join(f"Recorded: {line}\n" for line in chosen["recorded"]))
    made = send(app, "POST", "git/commits", {"message": message, "tree": tree, "parents": [approved, *brought]})["sha"]
    post_check(app, ATTESTATION, made, "completed", "success", f"validated {approved[:12]}",
               attestation_summary(chosen, tree), external_id=approved)
    try:
        send(app, "PATCH", f"git/refs/heads/{chosen['ref']}", {"sha": made, "force": False})
    except Refusal as refusal:
        raise Refusal(f"the branch {chosen['ref']} was not moved to its validation. If it was pushed after its approval,"
                      f" approve the new head; its numbers are granted, and are written there. {refusal}") from refusal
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
        return refusal_check(app, state["layers"][0], state["refused"])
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
        return refusal_check(app, chosen, str(refusal))
    return 0


def main(argv: list[str]) -> int:
    commands = {"plan": plan, "apply": apply, "verdict": verdict, "drafts": drafts, "drafting": drafting}
    if len(argv) != 2 or argv[1] not in commands:
        print(f"usage: validator.py {{{','.join(commands)}}}", file=sys.stderr)
        return 2
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
