"""The owner's approval validates a drafted pull request, and one check, `verdict`, says whether a pull request's head may
land. Both run from the Default branch's workflows (`.github/workflows/validator.yml` and `verdict.yml`) in the
environment `validation`, whose secrets are the GitHub App's; CONTRIBUTING.md, "The owner's approval validates", is
the flow.

    python3 -I ci/validator.py plan       # validator.yml, holding no credential: authorise, then the draft's plan
    python3 -I ci/validator.py apply      # validator.yml, with the App's token: validate, commit, attest, arm the merge,
                                          # or post the refusal on the head
    python3 -I ci/validator.py drafts     # verdict.yml, holding no credential: the plan of each head not read yet
    python3 -I ci/validator.py verdict    # verdict.yml, with the App's token: post `drafts`, the pull request's comment
                                          # and `verdict` on each head it is asked about
    python3 -I ci/validator.py drafting   # tests.yml, from the Default branch's checkout: whether the head drafts acts

Trust. Nothing here imports the repository's `src/`: whether a change to code needs a review is the owners' file's to
say, not this module's, so the Default branch's `src/` is not trusted as reviewed code, and no step that holds the App's
token runs it. The
validation runs `tessr` from the commit `TESSR_COMMIT` that `validator.yml` pins, an owned file, checked to be in the
Default branch's history; Python runs it with `-P` and `PYTHONSAFEPATH`, so the pull request's tree, its working
directory, puts no module on its path. Nothing of the pull request's tree is executed. Every fact a decision rests on
is read again from the API or from git objects, never from the event that started the run.

The `verdict` check. The ruleset requires it from the App, which only the Default branch's workflows can act as. It
is a success when the head was judged and its review covers it:
- every check the base branch's rules require, but `verdict` itself, read from the host at each run (a rule that
  cannot be read fails it), is a job that completed with success on this head, in the latest workflow run of the
  event `pull_request` of this pull request, from the one workflow file of the Default branch that defines a job of
  that name, under the integration the rule names. A status or a check run a branch's own
  workflow posts is neither a workflow run nor a job, and a head whose message skips CI has none;
- when the change touches a path the owners' file of the Default branch gives an owner, an approval by one of that
  path's owners covers the head: the head is the approved commit, or the App's validation commit on top of a covered
  commit (attested by the App's own check run `validation`), or a merge of a covered commit with a commit of the
  Default branch whose tree is exactly git's clean merge of the two, as "Update branch" writes it.
It is in progress while a job runs or an owned change waits for its approval, and a failure otherwise.

What a head drafts. `drafts`, holding no credential, runs the pinned build's `tessr draft stop --plan` on each head
whose plan is not read yet, and `verdict` posts what it found as the App's check run `drafts` on the head (`neutral`
and the count of drafted acts when it drafts some, `success` when none, `failure` when the plan is refused) and as
one comment on the pull request, edited in place. A drafted act is a grant, a mint's or an adoption's, the one thing a
validation writes on the branch. A drafted ending (a retirement, a release, a restore or a relink, a line of
`.tessera/moves`) is written by no validation (ADR-34.2.11.7): it lands with the branch, under the owners' file's
review of `.tessera/`, and the first validation after the landing records it in the Ledger, as the Default branch's
drafted act it then is. So the comment and the check run name the endings, and they hold no head: counted as drafted
acts, they would keep the validated head drafting for ever. On a head that drafts nothing after the App validated the pull
request, the comment says what each validation granted, read from the App's own check run `validation` on the
validation commit, which `apply` writes from the plan it applied. The tests workflow reads the check run `drafts`
(`drafting`) and runs no test on a head that drafts acts: its job `linux` is then skipped, which
the ruleset reads as passing. `verdict` never does: on a head that drafts acts it is in progress at best, and on any
other head a skipped `linux` is a failed one. So a short-circuited run counts for nothing but the head it was meant
for, which `verdict` keeps from landing, and the drafts fact can only withhold a success, never grant one.

A stacked pull request. While a pull request's base is another branch than the Default branch, `verdict` is in
progress, "waiting for its base, <branch>, to land on <Default branch>": never a success, and never a failure that
asks for a fix. Nothing reads what it drafts and nothing validates it: `drafts` and the validator read only a pull
request into the Default branch. A change of its base (the `pull_request` event `edited`, which the bell
`base.yml` rings on) runs `verdict` again. Nothing made for another base counts: a workflow run created, or a review
submitted, before the base last changed (the pull request's event `base_ref_changed`) is not read, so an approval
given while the pull request was stacked validates nothing, and the required jobs must run again on it. No workflow
that defines a required job starts on `edited`: one that did would post its jobs as checks on every title or body
edit, skipped or run again, and the ruleset reads a skipped check as passing. So when no workflow run of the pull
request on its head was created since its base last changed, and it was not reopened since, `verdict` closes and
reopens it as the App: the event `reopened` starts every workflow of the event `pull_request` against the new base,
as a push would. A head whose message skips CI is never reopened, since nothing would run on it, and neither is a
pull request whose auto-merge is on, since closing it turns that off: a push brings their runs.

A stale approval. When a push lands after an approval and the new head is not one it covers, `verdict` dismisses
that approval as the App, its message naming the head, so the pull request shows what `verdict` reads. Coverage is
`covered`'s, so the App's attested validation commit and a clean "Update branch" never dismiss one, and a head that
may be a validation still being attested (one commit `Validate the draft` on the approved one) waits for the next
run. Nothing is dismissed unless the pull request's head, read again after its reviews, is still the judged one: an
approval of a newer head is never mistaken for an older one's."""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

APP_SLUG = "coderoasted-tessera-validator"
"""The App's slug, its bot's login without `[bot]`. A check run is the App's when its `app.slug` is this."""
ATTESTATION = "validation"
"""The App's check run on a validation commit, `external_id` the approved commit it validates."""
VERDICT = "verdict"
WORKFLOWS = ".github/workflows/"
GATE = (".github/", "action.yml", "ci/")
"""The gate: these files decide what the App's key may do, so the App never validates a pull request that changes one.
Such a pull request that drafts nothing has nothing to validate; one that drafts acts is refused (`gate_change`)."""
SKIP_CI = ("[skip ci]", "[ci skip]", "[no ci]", "[skip actions]", "[actions skip]")
OWNERS_FILES = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
"""The host reads the first of these that exists."""
COVER_DEPTH = 64
"""How many commits a coverage walk follows from the head before it gives up: far more than validation commits and
branch updates ever stack."""
TEXT_LIMIT = 60000
"""A check run's summary holds at most 65535 characters."""
DRAFTS = "drafts"
"""The App's check run on a head that says what it drafts: `neutral`, `external_id` the count of drafted acts, when
it drafts some; `success` when it drafts none; `failure` when its plan is refused."""
AFTER_VALIDATION = ("tessera", "linux")
"""The jobs a head that drafts acts cannot pass, whether or not a rule requires them: `tessera` refuses its
Provisional ids, and the Linux leg's tests run after the validation. `verdict` judges them on the validated head. The
Windows and macOS legs run on no pull request, so no rule can require their jobs (`required_jobs`)."""
DRAFTS_WAIT = 600
"""How many seconds the tests workflow waits for the App's `drafts` on its head before it runs every test."""
DRAFTS_POLL = 15
MARK = "<!-- tessera: what this pull request drafts -->"
"""The first line of the App's one comment on a pull request, which `verdict` edits in place."""
LISTED = 50
"""How many drafted acts the comment and the check run name; the count names them all."""


class Refusal(Exception):
    """A reason this run stops. `state` is what the pull request shows for it: `failure`, or `nothing` when there is
    nothing to do and nothing wrong."""

    def __init__(self, message: str, state: str = "failure") -> None:
        super().__init__(message)
        self.state = state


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
            raise GraphqlError("; ".join(str(error.get("message")) for error in answer["errors"]))
        return answer["data"]


class GraphqlError(RuntimeError):
    pass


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
    review submitted before `since`, when the pull request's base last changed, was given for another base and decides
    nothing."""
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

class Graph:
    """The facts coverage reads about a commit, from git objects and the App's check runs."""

    def __init__(self, git_dir: str, main: str, attested: Callable[[str], str | None]) -> None:
        self.git_dir = git_dir
        self.main = main
        self._attested = attested

    def parents(self, commit: str) -> list[str]:
        return git(self.git_dir, "rev-list", "--parents", "-n", "1", commit).stdout.split()[1:]

    def attested_parent(self, commit: str) -> str | None:
        return self._attested(commit)

    def on_main(self, commit: str) -> bool:
        return git(self.git_dir, "merge-base", "--is-ancestor", commit, self.main, check=False).returncode == 0

    def clean_merge(self, commit: str) -> bool:
        first, second = self.parents(commit)
        merged = git(self.git_dir, "merge-tree", "--write-tree", first, second, check=False)
        tree = git(self.git_dir, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
        return merged.returncode == 0 and merged.stdout.split("\n", 1)[0].strip() == tree


def covered(head: str, approved: str, graph: Graph) -> bool:
    """Whether an approval of `approved` covers `head`: the same commit, or one reached from it by the App's
    validation commits and clean merges of the Default branch, each on its first parent."""
    for _ in range(COVER_DEPTH):
        if head == approved:
            return True
        parents = graph.parents(head)
        if len(parents) == 1 and graph.attested_parent(head) == parents[0]:
            head = parents[0]
        elif len(parents) == 2 and graph.on_main(parents[1]) and graph.clean_merge(head):
            head = parents[0]
        else:
            return False
    return False


def left_behind(approvals: dict[str, tuple[str, int]], head: str, graph: Graph) -> dict[str, tuple[str, int]]:
    """The standing approvals that do not cover `head`: a push came after each, and none of the commits since is the
    App's attested validation or a clean merge of the Default branch."""
    return {login: (commit, review) for login, (commit, review) in approvals.items()
            if commit != head and not covered(head, commit, graph)}


def attesting(head: str, approvals: dict[str, tuple[str, int]], graph: Graph) -> bool:
    """Whether `head` may be the App's validation commit, made and not attested yet: one commit headed `Validate the
    draft` on an approved commit. It covers nothing until the App attests it, and dismisses nothing either."""
    parents = graph.parents(head)
    headline = git(graph.git_dir, "log", "-1", "--format=%s", head).stdout.strip()
    return len(parents) == 1 and headline == "Validate the draft" and \
        any(commit == parents[0] for commit, _ in approvals.values())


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


def required_contexts(api: Api, branch: str) -> dict[str, int | None]:
    """Every check the rules of `branch` require, `verdict` included, each with the integration its rule names, read
    from the host now. A Refusal when they cannot be read, so whatever reads them fails closed."""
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
    return found


def required_checks(api: Api, branch: str) -> list[tuple[str, int | None]]:
    """The checks the rules of `branch` require, each with the integration its rule names, `verdict` itself left out
    (`required_contexts`)."""
    return sorted((context, integration) for context, integration in required_contexts(api, branch).items()
                  if context != VERDICT)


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


def unarmable(api: Api, git_dir: str) -> str:
    """Why the App may not arm the merge of an approved head that drafts nothing, or "" when it may: the rules of the
    Default branch must require `verdict`, which alone judges the owner's approval, and every other required check must
    be a job a pull request runs (`required_jobs`), so that the armed merge waits for a known set of jobs and never
    lands on a rule this script cannot read."""
    default = os.environ["DEFAULT_BRANCH"]
    try:
        if VERDICT not in required_contexts(api, default):
            return f"the rules of {default} do not require {VERDICT}, so nothing would hold the merge for the approval"
        required_jobs(api, git_dir, default, "refs/validator/main")
    except Refusal as refusal:
        return str(refusal)
    return ""


RERUN_BY_HAND = "push a commit, or close and reopen the pull request"
"""What a pull request needs when the required jobs have not run since its base changed and the App did not reopen it."""


def judge_jobs(runs: list[dict], jobs_of: Callable[[dict], list[dict]], pull: dict, head: str,
               required: list[tuple[str, str, int | None]],
               integration_of: Callable[[dict], int | None], since: str = "",
               rerun: str = RERUN_BY_HAND) -> tuple[list, list]:
    """The required jobs on `head`: the ones still to come and the ones that failed, each as a line. Each is judged
    as a job of the latest run of its own workflow file, of this pull request, on this head: it counts once it has
    completed, whatever the run's other jobs still do, so a job no check requires never holds the verdict. A job
    skipped is a job that did not pass: the tests workflow skips `linux` on a head that drafts acts. `required` holds
    each job's workflow file, name and the integration its rule names (None: any). A run created before `since`, when
    the pull request's base last changed, ran against another base and is not read: the host names its present base
    in every run's `pull_requests`, whatever base it ran against (measured on CodeRoasted/tessera#66, 2026-12-07).
    `rerun` says what brings a run on the new base."""
    waiting, failed = [], []
    for path, job, integration in required:
        mine = [run for run in runs if run.get("event") == "pull_request" and run.get("head_sha") == head
                and str(run.get("path", "")).split("@", 1)[0] == path and of_this_pull_request(run, pull)
                and str(run.get("created_at") or "") >= since]
        if not mine:
            waiting.append(f"{job}: no run of {path} for this head since its base became {pull['base']['ref']} at"
                           f" {since}: {rerun}" if since else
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


BASE_CHANGES = ("base_ref_changed", "automatic_base_change_succeeded")
"""The pull request's events that change its base: by hand, or by the host when the base's branch is deleted."""


def based_since(api: Api, number: int) -> str:
    """When the pull request's base last changed, as the host stamps its events, or "" when it never did."""
    return last_event(api.pages(api.repo(f"issues/{number}/events")), BASE_CHANGES)


def last_event(events: list[dict], kinds: tuple[str, ...]) -> str:
    """When the last of the pull request's events of one of `kinds` happened, as the host stamps it, or "" if none."""
    return max((str(event.get("created_at") or "") for event in events if event.get("event") in kinds), default="")


def runs_since(runs: list[dict], pull: dict, head: str, since: str) -> bool:
    return any(run.get("event") == "pull_request" and run.get("head_sha") == head and of_this_pull_request(run, pull)
               and str(run.get("created_at") or "") >= since for run in runs)


# -- git ----------------------------------------------------------------------------------------------------------------

def git(git_dir: str, *args: str, check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    done = subprocess.run(["git", "-C", git_dir, *args], capture_output=True, text=True, encoding="utf-8",
                          env=env, check=False)
    if check and done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: exit {done.returncode}: {done.stderr.strip()}")
    return done


def fetch_pull(git_dir: str, number: int) -> None:
    git(git_dir, "fetch", "--quiet", "--no-tags", "origin", f"+refs/pull/{number}/head:refs/validator/pull/{number}",
        f"+refs/heads/{os.environ['DEFAULT_BRANCH']}:refs/validator/main")


def changed_paths(git_dir: str, head: str) -> list[str]:
    base = git(git_dir, "merge-base", "refs/validator/main", head).stdout.strip()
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
    """The approved commit the App's validation commit `commit` validates, read from the App's check run on it."""
    run = attestation(api, commit)
    return run["external_id"] if run else None


def attestation_summary(chosen: dict, tree: str) -> str:
    """The summary of the App's `validation`: who approved what, the validated tree, then one line per grant, which
    `recorded_grants` reads back, then one line per landed act it recorded in the Ledger."""
    return (f"{chosen['login']} approved {chosen['approved']} (review {chosen['review']}); this commit is its"
            f" validation, tree {tree}.\n\n" + "\n".join(f"- {code(grant)}" for grant in chosen["grants"])
            + "".join(f"\n- recorded {code(line)}" for line in chosen["recorded"]))


GRANTED = re.compile(r"- `([^`]+) -> ([^`]+)`")
"""One grant as `apply` records it in the summary of the App's `validation`: `- `<draft or adoption> -> <id>``."""


def recorded_grants(run: dict) -> list[str]:
    """The grants the App's `validation` check run records, in its order, each `<draft> \u2192 <id>`."""
    text = str((run.get("output") or {}).get("summary") or "")
    return [f"{found[1]} \u2192 {found[2]}" for found in map(GRANTED.fullmatch, text.splitlines()) if found]


def validations(api: Api, git_dir: str, number: int, head: str) -> list[tuple[str, list[str]]]:
    """The App's attested validation commits on `head`'s first-parent line since it left the Default branch, oldest
    first, each with the grants its `validation` check run records: one parent, headed `Validate the draft` as `apply`
    heads it, and the App's check run on it names that parent, as `covered` reads it. Only such a commit costs a call
    to the host."""
    fetch_pull(git_dir, number)
    base = git(git_dir, "merge-base", "refs/validator/main", head).stdout.strip()
    listed = git(git_dir, "log", "--first-parent", f"--max-count={COVER_DEPTH}", "--format=%H %P%x00%s",
                 f"{base}..{head}").stdout
    found = []
    for line in listed.splitlines():
        hashes, _, headline = line.partition("\0")
        commit, *parents = hashes.split()
        if headline != "Validate the draft" or len(parents) != 1:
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
    status_code, answer = api.call("POST", api.repo("check-runs"), body)
    if status_code != 201:
        raise RuntimeError(f"POST check-runs {name}: HTTP {status_code}: {answer}")


def drafts_check(api: Api, head: str) -> dict | None:
    """The App's latest completed `drafts` check run on `head`, or None. A check run of that name that anyone else
    posts is not read."""
    runs = api.pages(api.repo(f"commits/{head}/check-runs?check_name={DRAFTS}&filter=all"), "check_runs")
    mine = [run for run in runs if (run.get("app") or {}).get("slug") == APP_SLUG and run.get("status") == "completed"]
    return max(mine, key=lambda run: run["id"]) if mine else None


def drafted_count(check: dict | None) -> int:
    """How many acts the App's `drafts` check run says its head drafts: none when the head drafts none, its plan is
    refused, or no such check run exists, each judged as a head that drafts nothing."""
    if not check or check.get("conclusion") != "neutral":
        return 0
    count = str(check.get("external_id") or "")
    return int(count) if count.isdigit() else 0


def quantity(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def grants(answer: dict, arrow: str) -> list[str]:
    """Each grant of a plan, its Provisional id (or the adoption) `arrow` the id it gets."""
    return [f"{grant['draft'] if 'draft' in grant else 'adopt ' + str(grant.get('adopt'))} {arrow} {grant['id']}"
            for grant in answer["sync"].get("grants", [])]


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


def plan_of(head: str, answer: dict) -> dict:
    """What `head` drafts by its plan `answer`: `drafts` when the validation would grant something, its grants as
    `lines`, else `none`; its drafted endings, which hold no head, aside."""
    lines = grants(answer, "\u2192")
    return {"head": head, "state": "drafts" if lines else "none", "lines": lines, "endings": endings(answer),
            "text": ""}


def sound_plan(plan: object, head: str) -> dict | None:
    """The plan `drafts` wrote for `head`, or None. It was computed from the pull request's tree, so its shape is
    checked before anything is posted from it; whatever it says, it can only withhold `verdict`'s success."""
    if not isinstance(plan, dict) or plan.get("head") != head or plan.get("state") not in ("drafts", "none", "refused"):
        return None
    lines, ends, text = plan.get("lines"), plan.get("endings"), plan.get("text")
    if not all(isinstance(each, list) and all(isinstance(line, str) for line in each) for each in (lines, ends)) \
            or not isinstance(text, str):
        return None
    if (plan["state"] == "drafts") != bool(lines) or (plan["state"] == "refused" and ends):
        return None
    return {"head": head, "state": plan["state"], "lines": [line[:200] for line in lines],
            "endings": [line[:200] for line in ends], "text": text[:TEXT_LIMIT]}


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
    if plan["state"] == "drafts":
        them = "it" if len(lines) == 1 else "them"
        return (f"{MARK}\nThis pull request drafts {quantity(len(lines), 'act', 'acts')}. Approving it validates {them}:"
                f" {listed(lines)}. Until then, checks that refuse provisional ids are expected to fail, and the tests"
                f" run after the validation.\n\nAt {code(head[:12])}. The numbers are the plan's as the Ledger stands"
                " now: if another pull request takes them first, the validation grants the next free ones."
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
        post_check(app, DRAFTS, head, "completed", "neutral",
                   f"{quantity(len(lines), 'drafted act', 'drafted acts')}: approving the head validates"
                   f" {'it' if len(lines) == 1 else 'them'}",
                   "\n".join(f"- {code(line)}" for line in lines) + ends, external_id=str(len(lines)))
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
        status, answer = app.call("PATCH", app.repo(f"issues/comments/{comment['id']}"), {"body": body})
        if status != 200:
            raise RuntimeError(f"PATCH issues/comments/{comment['id']}: HTTP {status}: {answer}")
    elif plan["state"] == "drafts" or plan["endings"] or validated:
        status, answer = app.call("POST", app.repo(f"issues/{number}/comments"), {"body": body})
        if status != 201:
            raise RuntimeError(f"POST issues/{number}/comments: HTTP {status}: {answer}")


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


def judge(api: Api, git_dir: str, pull: dict, drafts: int = 0,
          dismiss: Callable[[int, str], str | None] | None = None,
          reopen: Callable[[], str | None] | None = None) -> tuple[str, str | None, str, list[str]]:
    """The verdict on the pull request's present head, which drafts `drafts` acts: its status, conclusion, title and
    lines. A head that drafts acts is never a success: its required jobs among `AFTER_VALIDATION` are judged on the
    validated head.
    `dismiss(review, message)` dismisses a stale approval and returns None, or the reason it could not.
    `reopen()` closes and reopens the pull request as the App, which starts its workflows on its present base, and
    returns None, or the reason it could not ("A stacked pull request")."""
    head = pull["head"]["sha"]
    default = os.environ["DEFAULT_BRANCH"]
    lines: list[str] = []
    if pull["base"]["ref"] != default:
        return "in_progress", None, f"waiting for its base, {pull['base']['ref']}, to land on {default}", [
            f"stacked: judged once its base is {default}; when the base's pull request lands, change this one's base to"
            f" {default}, and update its branch if {default} moved",
            "review: an approval given now validates nothing; approve the head once the base is " + default]
    owner = pull["head"]["repo"]["owner"]["login"] if pull["head"].get("repo") else ""
    siblings = api.pages(api.repo(f"pulls?state=open&head={owner}:{pull['head']['ref']}")) if owner else []
    elsewhere = sorted({sibling["base"]["ref"] for sibling in siblings if sibling["base"]["ref"] != default})
    if elsewhere:
        return "completed", "failure", "a pull request from this branch targets another base", [
            f"the branch is also proposed into {', '.join(elsewhere)}, whose runs cannot be told from this one's;"
            " close that pull request"]
    fetch_pull(git_dir, pull["number"])
    events = api.pages(api.repo(f"issues/{pull['number']}/events"))
    since = last_event(events, BASE_CHANGES)
    message = git(git_dir, "log", "-1", "--format=%B", head).stdout
    runs = api.pages(api.repo(f"actions/runs?head_sha={head}&event=pull_request"), "workflow_runs")
    every = required_jobs(api, git_dir, default, "refs/validator/main")
    required = [item for item in every if not drafts or item[1] not in AFTER_VALIDATION]
    rerun, failed = RERUN_BY_HAND, []
    if since and reopen and not skips_ci(message) and not runs_since(runs, pull, head, since):
        reopened = last_event(events, ("reopened",))
        if reopened >= since:
            rerun = f"the pull request was reopened at {reopened}, and its runs on {default} are to come"
        elif pull.get("auto_merge"):
            rerun = "push a commit: closing the pull request would turn its auto-merge off"
        else:
            refused = reopen()
            if refused:
                failed.append(f"closing and reopening the pull request as the App, so the required jobs run on"
                              f" {default}, failed: {refused}: reopen it if it is closed, or push a commit")
            else:
                rerun = f"the App closed and reopened the pull request, so they run on {default}"
                lines.append(f"rerun: no run since the base became {default} at {since}; the App closed and reopened"
                             f" the pull request, which starts every required job on {default}")
    waiting, judged = judge_jobs(runs, lambda run: api.pages(api.repo(f"actions/runs/{run['id']}/jobs?filter=latest"),
                                                             "jobs"), pull, head, required,
                                 lambda run: (api.get(api.repo(f"check-suites/{run['check_suite_id']}")).get("app")
                                              or {}).get("id"), since, rerun)
    failed += judged
    lines.append("required: " + ", ".join(job for _, job, _ in every))
    if drafts:
        later = [job for _, job, _ in every if job in AFTER_VALIDATION]
        lines.append(f"drafts: {quantity(drafts, 'act', 'acts')}; {' and '.join(later) or 'no required job'} judged on"
                     " the validated head")
    if waiting and skips_ci(message):
        failed.append("this head's message skips CI, so no required job runs on it: push a commit whose message does"
                      " not")
    rules = read_owners(git_dir, "refs/validator/main")
    owned = owned_paths(changed_paths(git_dir, head), rules)
    reviews = api.pages(api.repo(f"pulls/{pull['number']}/reviews"))
    approvals = standing_approvals(reviews, since)
    earlier = sorted(set(standing_approvals(reviews)) - set(approvals))
    if earlier:
        lines.append(f"review: {', '.join(earlier)} approved before the base became {default} at {since}, which"
                     f" covers nothing: approve {head[:12]} again")
    graph = Graph(git_dir, "refs/validator/main", lambda commit: attested_parent(api, commit))
    behind = left_behind(approvals, head, graph)
    if dismiss and behind and not attesting(head, approvals, graph) and \
            api.get(api.repo(f"pulls/{pull['number']}"))["head"]["sha"] == head:
        for login, (_, review) in sorted(behind.items()):
            refused = dismiss(review, f"dismissed: {head[:7]} came after this approval")
            if refused:
                lines.append(f"review: the approval of {login} does not cover this head, and dismissing it failed:"
                             f" {refused}")
            else:
                lines.append(f"review: dismissed {login}'s approval, which {head[:12]} came after")
                del approvals[login]
    missing = uncovered(owned, approvals, head, graph) if owned else []
    lines += [f"waiting: {line}" for line in waiting] + [f"failed: {line}" for line in failed]
    if missing:
        stale = sorted(login for login, (commit, _) in approvals.items() if commit != head)
        reason = (f"approved {', '.join(stale)} on an earlier head that does not cover this one; ask for a review of"
                  f" {head[:12]}") if stale else f"waiting for an owner's approval of {head[:12]}"
        lines.append(f"review: {len(missing)} owned paths need it, the first {missing[0]}: {reason}")
    if failed:
        return "completed", "failure", f"{len(failed)} required jobs failed or cannot run", lines
    if missing and any(commit != head for commit, _ in approvals.values()):
        return "completed", "failure", "an approval does not cover this head", lines
    if drafts:
        counted = quantity(drafts, "draft", "drafts")
        return "in_progress", None, (f"waiting for the owner's approval: {counted}" if missing else
                                     f"approved, waiting for the validation: {counted}"), lines
    if waiting or missing:
        return "in_progress", None, "waiting" + (" for the required jobs" if waiting else " for the owner's review"), \
            lines
    covered_by = "no owned path changed" if not owned else "covered by the owner's approval"
    return "completed", "success", f"judged, and {covered_by}", lines


def verdict() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    reader = Api(os.environ["READ_TOKEN"], repository)
    poster = Api(os.environ["APP_TOKEN"], repository)
    git_dir = os.environ["TRUSTED"]
    numbers = pulls_of_event(reader)
    if not numbers:
        say("verdict", "no pull request of this repository is named by this event: nothing to judge")
        return 0
    try:
        plans = json.loads(os.environ.get("PLANS") or "{}")
    except json.JSONDecodeError:
        plans = {}
    for number in numbers:
        pull = reader.get(reader.repo(f"pulls/{number}"))
        if pull["state"] != "open":
            say("verdict", f"#{number} is {pull['state']}: nothing to judge")
            continue
        head = pull["head"]["sha"]
        plan = sound_plan(plans.get(str(number)) if isinstance(plans, dict) else None, head)
        if plan:
            say_drafts(poster, plan)
            say("verdict", f"#{number} at {head}: {plan['state']}: " + (", ".join(plan["lines"]) or "no drafted act")
                + "".join(f"; {line}, lands with the branch" for line in plan["endings"]))
        check = None if plan else drafts_check(reader, head)
        drafts = len(plan["lines"]) if plan else drafted_count(check)

        def dismiss(review: int, message: str, number: int = number) -> str | None:
            status, answer = poster.call("PUT", poster.repo(f"pulls/{number}/reviews/{review}/dismissals"),
                                         {"message": message, "event": "DISMISS"})
            return None if status == 200 else f"HTTP {status}: {answer}"

        def reopen(number: int = number) -> str | None:
            for state in ("closed", "open"):
                status, answer = poster.call("PATCH", poster.repo(f"pulls/{number}"), {"state": state})
                if status != 200:
                    return f"setting it {state}: HTTP {status}: {answer}"
            return None

        try:
            status, conclusion, title, lines = judge(reader, git_dir, pull, drafts, dismiss, reopen)
        except Refusal as refusal:
            status, conclusion, title, lines = "completed", "failure", str(refusal), []
        post_check(poster, VERDICT, head, status, conclusion, title, "\n".join(f"- {code(line)}" for line in lines))
        say("verdict", f"#{number} at {head}: {conclusion or status}: {title}")
        for line in lines:
            say("verdict", f"  {line}")
        summary(f"**#{number}** at {code(head)}: **{conclusion or status}**: {code(title)}")
        summary("\n".join(f"- {code(line)}" for line in lines))
        # A head that drafts nothing says what the App's validations on it granted, read at each run: the App attests
        # its validation commit after the push that starts this run, so a later run reads what an earlier one missed.
        nothing = plan["state"] == "none" if plan else (check or {}).get("conclusion") == "success"
        validated = validations(reader, git_dir, number, head) if nothing else []
        if plan or validated:
            say_comment(poster, number, plan or {"head": head, "state": "none", "lines": [], "endings": [], "text": ""},
                        validated)
        for commit, granted in validated:
            say("verdict", f"#{number}: validated at {commit}: " + (", ".join(granted) or "no number granted"))
    return 0


# -- what a head drafts -------------------------------------------------------------------------------------------------

def output(name: str, value: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def read_drafts(trusted: str, number: int, pull: dict) -> dict:
    """What the pull request's head drafts, by the pinned build's plan in a fresh clone of the head."""
    head = pull["head"]["sha"]
    work = str(Path(os.environ["WORK"]) / str(number))
    subprocess.run(["git", "clone", "--quiet", "--no-checkout", repository_url(), work], check=True)
    try:
        fetch_pull(work, number)
        git(work, "checkout", "--quiet", "-B", pull["head"]["ref"], head)
        fetched = tessr(["system", "fetch"], work)
        if fetched.returncode != 0:
            raise RuntimeError("tessr system fetch:\n" + fetched.stdout + fetched.stderr)
        answer, _ = plan_json(work)
    except (Refusal, RuntimeError) as refused:
        return {"head": head, "state": "refused", "lines": [], "endings": [], "text": str(refused)}
    finally:
        stop_engine(work)
    return plan_of(head, answer)


def drafts() -> int:
    """The plan of each head the event names that has no `drafts` of the App yet: a new head, whose first completed
    workflow reads it, or one a run cancelled while it waited left unread. Holds no credential, posts nothing, and
    hands what it read to `verdict` as the job's output `plans`."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted = os.environ["TRUSTED"]
    found: dict[str, dict] = {}
    built = False
    for number in pulls_of_event(api):
        pull = api.get(api.repo(f"pulls/{number}"))
        head = pull["head"]["sha"]
        if pull["state"] != "open" or pull["base"]["ref"] != os.environ["DEFAULT_BRANCH"]:
            continue
        if drafts_check(api, head):
            say("drafts", f"#{number} at {head}: read already")
            continue
        fetch_pull(trusted, number)
        if not built:
            fetch_build(trusted)
            built = True
        found[str(number)] = read_drafts(trusted, number, pull)
        plan = found[str(number)]
        say("drafts", f"#{number} at {head}: {plan['state']}: " + (", ".join(plan["lines"]) or plan["text"] or "none")
            + "".join(f"; {line}, lands with the branch" for line in plan["endings"]))
    output("plans", json.dumps(found, separators=(",", ":")))
    return 0


def drafting() -> int:
    """For the tests workflow, from the Default branch's checkout: `drafting=true` when the App's `drafts` on the
    pull request's head says it drafts acts, so that the workflow runs no test on it. Any other answer, no answer
    within `DRAFTS_WAIT` seconds, or an error reading it runs every test: the short cut is taken only on the App's
    word, and `verdict` never counts it as a pass."""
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
    count = drafted_count(check)
    if check is None:
        say("drafting", f"no {DRAFTS} of the App on {head} within {DRAFTS_WAIT} s, so every test runs")
    elif count:
        print("::notice title=tests::drafting head, tests run after validation", flush=True)
        say("drafting", f"{head} drafts {quantity(count, 'act', 'acts')}: the tests run on the validated head")
        summary(f"Drafting head, tests run after validation: {code(head)} drafts {quantity(count, 'act', 'acts')}.")
    else:
        say("drafting", f"{head} drafts no act: every test runs")
    output("drafting", "true" if count else "false")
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


def authorise(api: Api, trusted: str, number: int) -> dict:
    """The pull request, the approved commit and its approval, or a Refusal: `nothing` when no owner approved its
    present head, `failure` when one did and the change cannot be validated here."""
    repository = os.environ["GITHUB_REPOSITORY"]
    default = os.environ["DEFAULT_BRANCH"]
    pull = api.get(api.repo(f"pulls/{number}"))
    if pull["state"] != "open":
        raise Refusal(f"#{number} is {pull['state']}", "nothing")
    if pull["base"]["ref"] != default:
        raise Refusal(f"#{number} is stacked on {pull['base']['ref']}: approving it validates nothing until its base is"
                      f" {default}; approve its head then", "nothing")
    if (pull["head"].get("repo") or {}).get("full_name") != repository:
        raise Refusal(f"#{number} comes from another repository: a fork's change is validated at the desk", "nothing")
    head = pull["head"]["sha"]
    fetch_pull(trusted, number)
    parents = Graph(trusted, "refs/validator/main", lambda commit: None).parents(head)
    approvals = standing_approvals(api.pages(api.repo(f"pulls/{number}/reviews")), based_since(api, number))
    rules = read_owners(trusted, "refs/validator/main")
    paths = changed_paths(trusted, head)
    owned = owned_paths(paths, rules)
    if not owned:
        raise Refusal(f"#{number} changes no path the owners' file gives an owner", "nothing")
    candidates = [(login, commit, review) for login, (commit, review) in approvals.items()
                  if all(login in owners for owners in owned.values())]
    exact = [found for found in candidates if found[1] == head]
    # A run after one that stopped part way: the head is then one commit on top of the approved one. Attested, only
    # the merge may be left to arm; not attested, `apply` attests it only if its tree is the validation's, recomputed.
    on_approved = [found for found in candidates if len(parents) == 1 and found[1] == parents[0]]
    attested = attested_parent(api, head) if on_approved else None
    stage = "arm" if not exact and on_approved and attested == parents[0] else "validate"
    chosen = (exact or on_approved or [None])[0]
    if chosen is None:
        stale = [login for login, commit, _ in candidates if commit != head]
        raise Refusal(f"#{number}: no owner's standing approval of its head {head[:12]}"
                      + (f" ({', '.join(stale)} approved an earlier head)" if stale else ""), "nothing")
    gate = sorted(path for path in paths if path == "action.yml" or path.startswith(GATE))
    login, approved, review = chosen
    return {"number": number, "ref": pull["head"]["ref"], "head": head, "approved": approved, "login": login,
            "review": review, "node": pull["node_id"], "stage": stage, "gate": gate[0] if gate else ""}


def fetch_build(trusted: str) -> None:
    """The pinned build of `tessr`, checked out alone, once it is shown to be in the Default branch's history."""
    commit = os.environ["TESSR_COMMIT"]
    if git(trusted, "merge-base", "--is-ancestor", commit, "refs/validator/main", check=False).returncode != 0:
        raise SystemExit(f"validator: TESSR_COMMIT {commit} is not in the Default branch's history")
    build = os.environ["TESSR_BUILD"]
    subprocess.run(["git", "init", "--quiet", build], check=True)
    git(build, "fetch", "--quiet", "--no-tags", "--depth", "1", repository_url(), commit)
    git(build, "checkout", "--quiet", "--detach", commit)


def repository_url() -> str:
    return f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}"


def decide(chosen: dict, outcome: str, text: str = "") -> int:
    """Record what `apply` does next, `apply`, `arm` or `refuse`, and tell the workflow to acquire the App's token for it."""
    chosen.update(outcome=outcome, text=text)
    state_path().write_text(json.dumps(chosen), "utf-8")
    output("next", "app")
    return 0


def plan() -> int:
    """Authorise, then compute the plan in a fresh clone of the approved commit. Holds no credential and writes
    nothing shared. A pull request to validate, or one to refuse on its head, sends the next steps to `apply`."""
    api = Api(os.environ["READ_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    trusted = os.environ["TRUSTED"]
    numbers = [int(os.environ["DISPATCHED"])] if os.environ.get("DISPATCHED") else pulls_of_event(api)
    if not numbers:
        say("validator", "this event names no pull request of this repository: nothing to do")
        return 0
    refused: list[tuple[int, Refusal]] = []
    for number in numbers:
        try:
            chosen = authorise(api, trusted, number)
            break
        except Refusal as refusal:
            refused.append((number, refusal))
            say("validator", f"{refusal.state}: {refusal}")
            summary(f"{code(refusal.state)}: {code(str(refusal))}")
    else:
        failed = [(number, refusal) for number, refusal in refused if refusal.state == "failure"]
        if not failed:
            return 0
        number, refusal = failed[0]
        pull = api.get(api.repo(f"pulls/{number}"))
        return decide({"number": number, "head": pull["head"]["sha"]}, "refuse", str(refusal))
    if chosen["stage"] == "arm" and not chosen["gate"]:
        say("validator", f"#{chosen['number']}: {chosen['head']} is the attested validation of {chosen['approved']}")
        return decide(chosen, "arm")
    fetch_build(trusted)
    work = os.environ["WORK"]
    subprocess.run(["git", "clone", "--quiet", "--no-checkout", repository_url(), work], check=True)
    fetch_pull(work, chosen["number"])
    git(work, "checkout", "--quiet", "-B", chosen["ref"], chosen["approved"])
    try:
        fetched = tessr(["system", "fetch"], work)
        if fetched.returncode != 0:
            raise RuntimeError("tessr system fetch:\n" + fetched.stdout + fetched.stderr)
        answer, digest = plan_json(work)
    except Refusal as refusal:
        return decide(chosen, "refuse", str(refusal))
    finally:
        stop_engine(work)
    if chosen["gate"]:
        return gate_change(chosen, answer)
    chosen.update(digest=digest, grants=grants(answer, "->"), recorded=recorded(answer))
    if not chosen["grants"] and not chosen["recorded"]:
        # Nothing to validate: approving the head means merging it once green, so `apply` arms it if it may.
        chosen.update(unarmed=unarmable(api, trusted) if chosen["head"] == chosen["approved"] else
                      f"the head {chosen['head'][:12]} is not the approved commit {chosen['approved'][:12]}")
    say("validator", f"#{chosen['number']}: {chosen['login']} approved {chosen['approved']} (review {chosen['review']})")
    say("validator", f"plan {digest}: " + (", ".join(chosen["grants"]) or "grants nothing")
        + "".join(f"; records {line}" for line in chosen["recorded"]))
    return decide(chosen, "apply")


def gate_change(chosen: dict, answer: dict) -> int:
    """A pull request that changes the gate, whose plan is `answer`. Drafting nothing, it has nothing to validate: no
    check is posted, as for any head that drafts nothing, and `verdict` alone decides whether it lands. Drafting acts,
    it is refused on its head with the route that validates them: the gate change lands on its own first."""
    number, path, acts = chosen["number"], chosen["gate"], drafted(answer)
    if not acts:
        say("validator", f"#{number} changes the gate ({path}) and drafts no act: nothing to validate")
        summary(f"#{number}: changes the gate ({code(path)}) and drafts no act: nothing to validate")
        return 0
    return decide(chosen, "refuse",
                  f"#{number} changes the gate ({path}) and drafts {quantity(len(acts), 'act', 'acts')}: the App never"
                  " validates a change to the files that decide what its key may do. Split it: land the gate change in"
                  " a pull request of its own, which drafts nothing, then update this branch from"
                  f" {os.environ['DEFAULT_BRANCH']} so that it changes nothing under .github/, ci/ or action.yml, and"
                  " approve its new head: the App validates it.")


def refusal_check(chosen: dict, text: str) -> int:
    """A refusal after authorisation is the owner's to read: the App's `validation` check, failed, on the head."""
    say("validator", text)
    summary(f"#{chosen['number']} not validated:\n\n```\n{text[:TEXT_LIMIT]}\n```")
    post_check(Api(os.environ["APP_TOKEN"], os.environ["GITHUB_REPOSITORY"]), ATTESTATION, chosen["head"],
               "completed", "failure", "not validated", f"```\n{text}\n```")
    return 1


def file_changes(work: str, approved: str) -> dict:
    """What the validation changed in the clean clone of `approved`, as createCommitOnBranch takes it."""
    git(work, "add", "--all")
    listed = git(work, "diff", "--cached", "--name-status", "--no-renames", "-z", approved).stdout.split("\0")
    additions, deletions = [], []
    for status, path in zip(listed[0::2], listed[1::2]):
        if status == "D":
            deletions.append({"path": path})
        else:
            contents = Path(work, path).read_bytes()
            additions.append({"path": path, "contents": base64.b64encode(contents).decode("ascii")})
    return {"additions": additions, "deletions": deletions}


COMMIT = """mutation($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}"""
ARM = """mutation($id: ID!, $head: GitObjectID!) {
  enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: MERGE, expectedHeadOid: $head}) {
    pullRequest { autoMergeRequest { enabledAt } }
  }
}"""
MERGE = """mutation($id: ID!, $head: GitObjectID!) {
  mergePullRequest(input: {pullRequestId: $id, mergeMethod: MERGE, expectedHeadOid: $head}) { pullRequest { merged } }
}"""
ARMED = """query($id: ID!) { node(id: $id) { ... on PullRequest { autoMergeRequest { enabledAt } } } }"""


def apply() -> int:
    """Apply the plan, commit it on the branch as the App, attest it, and arm the merge; with nothing to validate, arm
    the approved head's merge when `plan` found it may (`unarmable`). Each write can run again: the Ledger keeps a
    draft's granted number (`tessr draft stop` from any clone finishes a validation another run recorded), the commit
    is made only while the branch is at the approved commit, and an armed merge is left as it is."""
    chosen = json.loads(state_path().read_text("utf-8"))
    if chosen["outcome"] == "refuse":
        return refusal_check(chosen, chosen["text"])
    app = Api(os.environ["APP_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    if chosen["outcome"] == "arm":
        return arm(app, chosen, chosen["head"])
    work = os.environ["WORK"]
    url = repository_url()
    # The App's token reaches git through this process's environment alone, for this repository's URL alone.
    push = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.https://x-access-token:{os.environ['APP_TOKEN']}@"
            f"{url.split('://', 1)[1]}.insteadOf", "GIT_CONFIG_VALUE_0": url}
    digest = chosen["digest"]
    nothing = False
    try:
        for attempt in range(1, 4):
            done = tessr(["draft", "stop", "--digest", digest], work, push)
            say("validator", (done.stdout + done.stderr).strip())
            if done.returncode == 0:
                break
            said = done.stdout + done.stderr
            if "E-DRAFT-FINDINGS" in said:
                return refusal_check(chosen, "the validation is refused before it granted anything:\n"
                                     + with_findings(work, said.strip(), push))
            if "E-SYNC-MOVED" not in said or attempt == 3:
                return refusal_check(chosen, "the validation is refused; its numbers may be granted already, and"
                                     " running the validator again finishes it:\n" + said)
            try:
                answer, digest = plan_json(work, push)
            except Refusal as refusal:
                return refusal_check(chosen, str(refusal))
            # The plan applied now is the one this run records: the commit message and the App's `validation` name
            # its grants, and the pull request's comment reads them from there.
            chosen.update(grants=grants(answer, "->"), recorded=recorded(answer))
            say("validator", f"the Ledger moved: plan {digest}: " + (", ".join(chosen["grants"]) or "grants nothing")
                + "".join(f"; records {line}" for line in chosen["recorded"]))
        changes = file_changes(work, chosen["approved"])
        if not changes["additions"] and not changes["deletions"]:
            say("validator", f"#{chosen['number']}: nothing to validate at {chosen['approved']}")
            summary(f"#{chosen['number']}: nothing to validate")
            unarmed = chosen.get("unarmed", "the plan read by this run's first step grants or records something")
            if unarmed:
                say("validator", f"#{chosen['number']}: the merge is not armed: {unarmed}")
                summary(f"#{chosen['number']}: the merge is not armed: {code(unarmed)}")
                return 0
            nothing = True
        else:
            checked = tessr(["check"], work)
            if checked.returncode != 0:
                return refusal_check(chosen, "the validated tree fails tessr check, so it is not committed; its"
                                     " numbers are granted:\n" + checked.stdout + checked.stderr + "\n" + WAY_OUT)
    finally:
        stop_engine(work)
    if nothing:
        return arm(app, chosen, chosen["approved"])
    tree = git(work, "write-tree").stdout.strip()
    pull = app.get(app.repo(f"pulls/{chosen['number']}"))
    head = pull["head"]["sha"]
    if head == chosen["approved"]:
        body = (f"Validated-by: {chosen['login']}, review {chosen['review']}, on {chosen['approved']}\n"
                + "".join(f"Granted: {grant}\n" for grant in chosen["grants"])
                + "".join(f"Recorded: {line}\n" for line in chosen["recorded"]))
        made = app.graphql(COMMIT, {"input": {
            "branch": {"repositoryNameWithOwner": app.repository, "branchName": chosen["ref"]},
            "expectedHeadOid": chosen["approved"], "message": {"headline": "Validate the draft", "body": body},
            "fileChanges": changes}})
        validated = made["createCommitOnBranch"]["commit"]["oid"]
    elif [parent["sha"] for parent in app.get(app.repo(f"git/commits/{head}"))["parents"]] == [chosen["approved"]]:
        validated = head
    else:
        return refusal_check(chosen, f"the branch moved after the approval of {chosen['approved']}; its numbers are"
                             " granted: approve the new head and the validator writes them there")
    remote_tree = app.get(app.repo(f"git/commits/{validated}"))["tree"]["sha"]
    if remote_tree != tree:
        return refusal_check(chosen, f"the commit {validated} holds tree {remote_tree}, not the validation's {tree}:"
                             " it is not attested, so no approval covers it")
    post_check(app, ATTESTATION, validated, "completed", "success", f"validated {chosen['approved'][:12]}",
               attestation_summary(chosen, tree), external_id=chosen["approved"])
    say("validator", f"#{chosen['number']}: validated {chosen['approved']} as {validated}")
    summary(f"#{chosen['number']}: validated {code(chosen['approved'])} as {code(validated)}\n\n"
            + "\n".join(f"- {code(grant)}" for grant in chosen["grants"]))
    return arm(app, chosen, validated)


ARM_WAIT = 120
"""How many seconds `arm` waits for the pull request's head to read as the commit it arms."""
ARM_POLL = 5
HEAD_MISMATCH = "expected head oid does not match"
"""What the host answers an arm or a merge whose `expectedHeadOid` is not the pull request's head as it reads it."""


def arm(app: Api, chosen: dict, validated: str) -> int:
    """Ask the host to merge the pull request at `validated`, the App's validation commit or an approved head that
    drafts nothing, once its requirements are met, as the App, so that the merge is a push that starts the Default
    branch's own runs. Left as it is when armed already; merged at once when the host reads it as mergeable now,
    which it refuses to arm.

    The host moves a pull request's head some time after `createCommitOnBranch` answers, and refuses an arm whose
    head it does not read yet (CodeRoasted/tessera-private#34, validator run 48513290288). So the head is read back
    until it is `validated`, for at most `ARM_WAIT` seconds, and an arm refused for its head is tried again within that
    time.
    While the head still reads as the approved commit, the host is behind; any other head is a push after the
    validation, which no approval covers: nothing is armed, and the owner approves the new head."""
    number = chosen["number"]
    armed = app.graphql(ARMED, {"id": chosen["node"]})["node"]["autoMergeRequest"]
    if armed:
        say("validator", f"#{number}: the merge was armed already, at {armed['enabledAt']}")
        return 0
    deadline = time.monotonic() + ARM_WAIT
    while True:
        head = app.get(app.repo(f"pulls/{number}"))["head"]["sha"]
        if head == validated:
            try:
                app.graphql(ARM, {"id": chosen["node"], "head": validated})
                say("validator", f"#{number}: the merge is armed; it lands once {VERDICT} and every check pass")
                break
            except GraphqlError as error:
                if "clean status" in str(error):
                    app.graphql(MERGE, {"id": chosen["node"], "head": validated})
                    say("validator", f"#{number}: mergeable already, so merged at {validated}")
                    break
                if HEAD_MISMATCH not in str(error):
                    raise
        elif head != chosen["approved"]:
            text = (f"#{number}: the head moved to {head} after {validated}, so the merge is not armed: approve the new"
                    " head")
            say("validator", text)
            summary(code(text))
            return 1
        if time.monotonic() >= deadline:
            text = (f"#{number}: the host still reads the head as {head}, not {validated}, after {ARM_WAIT} s, so the"
                    " merge is not armed: run the validator again for this pull request")
            say("validator", text)
            summary(code(text))
            return 1
        time.sleep(ARM_POLL)
    summary(f"#{number}: merge armed at {code(validated)}")
    return 0


def main(argv: list[str]) -> int:
    commands = {"plan": plan, "apply": apply, "verdict": verdict, "drafts": drafts, "drafting": drafting}
    if len(argv) != 2 or argv[1] not in commands:
        print(f"usage: validator.py {{{','.join(commands)}}}", file=sys.stderr)
        return 2
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
