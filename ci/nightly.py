"""What the scheduled legs of the suite say of the default branch (CONTRIBUTING.md, "The scheduled legs tell").

    python3 -I ci/nightly.py tell WORKFLOW
    python3 -I ci/nightly.py release

No pull request waits for tests-windows.yml or tests-macos.yml, so nobody sees a red run of theirs. `tell` keeps one open
issue for a workflow whose last whole run on the default branch is red, edited in place: since when, how many tests,
which are new. It closes the issue once that run is green. All it says is read again from the runs each time, so a run of
`tell` that was lost, or came twice, changes nothing.

`release` refuses (exit 1) while the last whole run of either is red, or is older than `STALE`. It reads the runs, never
whether the issue is open: a hand can close an issue, and the answer is the run's.

A whole run is a scheduled one, or a dispatch of every test on the floor's Python, which is how a repair is judged before
the next schedule; the workflow's `run-name` tells it. A run is red unless it is a success: GitHub calls `cancelled` a
run whose part reached its job's limit.

Nothing a test printed is ever written: the names come from the parts' artifacts (tools/tests_ran.py), a name is shown
only when it has the shape of a test function's, without its parameters, and always as code, where GitHub reads no
mention and no command. Environment: GH_TOKEN, REPOSITORY, DEFAULT_BRANCH. It calls `gh` alone."""

from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

LEGS = {"tests-macos": "macOS", "tests-windows": "Windows"}
STALE = timedelta(hours=48)
"""The schedule is every 6 hours, and GitHub ran it 8 to 12 hours apart in December 2026: past this, it has stopped."""
WHOLE = "{}: all, Python 3.12"
"""The `run-name` of a whole run, the same in both workflows."""
AUTHOR = "github-actions[bot]"
SHOWN = 40
"""The lines of one list of the issue: past as many test functions, it names their files."""
FUNCTION = re.compile(r"tests/[A-Za-z0-9_/]+\.py(::[A-Za-z0-9_]+)+")
JOB = re.compile(r"[A-Za-z0-9 _-]+")
PAUSES = (2, 10)
CLOSE = "mutation($id: ID!) { closeIssue(input: {issueId: $id, stateReason: COMPLETED}) { issue { number } } }"
"""It takes the id of an issue alone, where REST's route for issues would close a pull request too."""


class Unread(Exception):
    """GitHub did not answer."""


def gh(*args: str, body: dict | None = None) -> str:
    """What `gh` prints. A request is made again after each of `PAUSES`, but for a new issue, which may exist by then."""
    for pause in (*(() if "POST" in args else PAUSES), None):
        run = subprocess.run(["gh", *args], input=None if body is None else json.dumps(body), capture_output=True,
                             encoding="utf-8", errors="replace")
        if run.returncode == 0:
            return run.stdout
        if pause is None:
            raise Unread(f"gh {' '.join(args[:4])}: {run.stderr.strip()[:300]}")
        time.sleep(pause)
    raise AssertionError


class Repository:
    def __init__(self, name: str, branch: str):
        self.name, self.branch = name, branch
        self.url = f"https://github.com/{name}"

    def get(self, path: str) -> dict:
        return json.loads(gh("api", f"repos/{self.name}/{path}"))

    def whole_runs(self, workflow: str) -> list[dict]:
        """The whole runs of `workflow` on the branch that ended, the newest first."""
        found = self.get(f"actions/workflows/{workflow}.yml/runs?branch={self.branch}&status=completed&per_page=100")
        return [run for run in found["workflow_runs"] if run["event"] == "schedule" or
                (run["event"] == "workflow_dispatch" and run["display_title"] == WHOLE.format(workflow))]

    def issues(self, workflow: str) -> list[dict]:
        """The open issues `tell` keeps for `workflow`, by their author and first line: anyone can write that line."""
        found = self.get(f"issues?state=open&creator={AUTHOR}&per_page=100")
        return [issue for issue in found if issue["user"]["login"] == AUTHOR and "pull_request" not in issue
                and (issue["body"] or "").startswith(mark(workflow))]

    def failed(self, run: dict) -> tuple[set[str], list[str]]:
        """The cases that failed in `run`, and its red parts that left no list of them."""
        listed = self.get(f"actions/runs/{run['id']}/artifacts?per_page=100")["artifacts"]
        kept = {each["name"] for each in listed if each["name"].startswith("ran-") and not each["expired"]}
        jobs = self.get(f"actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        silent = [job["name"] for job in jobs if job["conclusion"] not in ("success", "skipped")
                  and " part " in job["name"] and f"ran-{job['name'].replace(' ', '-')}" not in kept]
        cases: set[str] = set()
        if kept:
            with tempfile.TemporaryDirectory(prefix="nightly-") as folder:
                gh("run", "download", str(run["id"]), "--repo", self.name, "--pattern", "ran-*", "--dir", folder)
                for path in Path(folder).rglob("part-*.tsv"):
                    for line in path.read_text("utf-8").splitlines():
                        where, name, outcome, _ = line.split("\t")
                        if outcome in ("failure", "error"):
                            cases.add(f"{where}\t{name}")
        return cases, sorted(name if JOB.fullmatch(name) else "a part" for name in silent)

    def commit(self, run: dict) -> str:
        return f"[`{run['head_sha'][:8]}`]({self.url}/commit/{run['head_sha']})"


def mark(workflow: str) -> str:
    return f"<!-- nightly: {workflow} -->"


def when(run: dict) -> datetime:
    return datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))


def said(run: dict) -> str:
    return f"{when(run):%Y-%m-%d %H:%M} UTC"


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def red_since(runs: list[dict]) -> tuple[list[dict], dict | None]:
    """The red runs since the last green one, the newest first, and that green one if the runs still hold it."""
    green = next((at for at, run in enumerate(runs) if run["conclusion"] == "success"), None)
    return (runs, None) if green is None else (runs[:green], runs[green])


def function(case: str) -> str:
    """`<file>::<name>` of a case that a part recorded, without its parameters; "" for a name of another shape."""
    where, name = case.split("\t")
    parts = where.split(".")
    depth = next((n for n in range(len(parts), 0, -1) if parts[n - 1].startswith("test_")), 0)
    shown = "::".join(["/".join(parts[:depth]) + ".py", *parts[depth:], name.partition("[")[0]])
    return shown if FUNCTION.fullmatch(shown) else ""


def names(cases: set[str]) -> list[str]:
    """One line for each test function of `cases`, or for each of their files, the reddest first, when they are many."""
    held = collections.Counter(map(function, cases))
    nameless = held.pop("", 0)
    lines = [f"- `{name}`" + (f" ({count} cases)" if count > 1 else "") for name, count in sorted(held.items())]
    rest = 0
    if len(lines) > SHOWN:
        files: collections.Counter[str] = collections.Counter()
        for name, count in held.items():
            files[name.partition("::")[0]] += count
        ranked = sorted(files.items(), key=lambda each: (-each[1], each[0]))
        lines = [f"- `{path}`: {counted(count, 'test')}" for path, count in ranked[:SHOWN]]
        rest = sum(count for _, count in ranked[SHOWN:])
    return [*lines, *([f"- and {counted(rest, 'test')} in other files"] if rest else []),
            *([f"- and {counted(nameless, 'test')} whose name is not shown here"] if nameless else [])]


def issue_of(repository: Repository, workflow: str, red: list[dict], green: dict | None) -> tuple[str, str]:
    """The title and the text of the issue while `red`, the newest first, are the runs since `green`."""
    last, first = red[0], red[-1]
    cases, silent = repository.failed(last)
    since = f"{when(first):%Y-%m-%d}"
    failing = counted(len(cases), "test") if cases else "no test named"
    title = f"{LEGS[workflow]} is red on {repository.branch} since {since}: {failing}"
    row = "| {} | {} | [{}]({}) |".format
    lines = [mark(workflow),
             f"`{workflow}` is red on `{repository.branch}` since {since}: {counted(len(red), 'run')}{' in a row' if len(red) > 1 else ''}.", "",
             "| | Commit | Run |", "|---|---|---|"]
    if green:
        lines.append(row("Last green", repository.commit(green), said(green), green["html_url"]))
    lines.append(row("First red", repository.commit(first), said(first), first["html_url"]))
    if last is not first:
        lines.append(row("Last red", repository.commit(last), said(last), last["html_url"]))
    if green and green["head_sha"] != first["head_sha"]:
        lines += ["", "[What landed between the last green run and the first red one]"
                      f"({repository.url}/compare/{green['head_sha']}...{first['head_sha']})"]
    before: set[str] | None = None
    if last is not first:
        before, unsaid = repository.failed(red[1])
        if unsaid or not before:
            before = None
    if cases and last is first:
        lines += ["", f"**{counted(len(cases), 'test')} failed:**", *names(cases)]
    elif cases and before is None:
        lines += ["", f"**{counted(len(cases), 'test')} failed.** The run before left no whole list, so which are new "
                      "is not known.", *names(cases)]
    elif cases:
        new = cases - before
        lines += ["", f"**{counted(len(new), 'test')} new since the run before{':' if new else '.'}**", *names(new)]
        if old := cases & before:
            lines += ["", f"**{counted(len(old), 'test')} red in the run before too:**", *names(old)]
    if silent:
        lines += ["", "Red with no list of tests: " + ", ".join(f"`{name}`" for name in silent) + ". Read the run."]
    elif not cases:
        lines += ["", "No part names a failed test. Read the run."]
    lines += ["", "No release is published while this lasts. To judge a repair on "
                  f"`{repository.branch}` before the next scheduled run:", "", "```",
              f"gh workflow run {workflow} --ref {repository.branch}", "```", "",
              "Each run edits this issue, and a green one closes it."]
    return title, "\n".join(lines) + "\n"


def tell(repository: Repository, workflow: str) -> int:
    runs = repository.whole_runs(workflow)
    if not runs:
        print(f"nightly: {workflow} has no whole run on {repository.branch}")
        return 0
    red, green = red_since(runs)
    kept = repository.issues(workflow)
    path = f"repos/{repository.name}/issues"
    if not red:
        for issue in kept:
            ended = f"\n---\n\nGreen again: {repository.commit(green)}, [{said(green)}]({green['html_url']}).\n"
            gh("api", "graphql", "--input", "-", body={"query": CLOSE, "variables": {"id": issue["node_id"]}})
            gh("api", "--method", "PATCH", f"{path}/{issue['number']}", "--input", "-",
               body={"body": issue["body"].rstrip("\n") + "\n" + ended})
            print(f"nightly: {workflow} is green again: issue #{issue['number']} closed")
        if not kept:
            print(f"nightly: {workflow} is green")
        return 0
    title, body = issue_of(repository, workflow, red, green)
    if kept:
        oldest = min(kept, key=lambda issue: issue["number"])
        gh("api", "--method", "PATCH", f"{path}/{oldest['number']}", "--input", "-",
           body={"title": title, "body": body})
        print(f"nightly: {title}: issue #{oldest['number']} edited")
    else:
        made = json.loads(gh("api", "--method", "POST", path, "--input", "-", body={"title": title, "body": body}))
        print(f"nightly: {title}: issue #{made['number']} opened")
    return 0


def release(repository: Repository, now: datetime) -> int:
    refused = False
    for workflow, system in LEGS.items():
        runs = repository.whole_runs(workflow)
        red, _ = red_since(runs)
        if runs and not red and now - when(runs[0]) <= STALE:
            print(f"nightly: {system} is green on {repository.branch}: {runs[0]['head_sha'][:8]}, {said(runs[0])}, "
                  f"{runs[0]['html_url']}")
            continue
        refused = True
        if red:
            where = [issue["html_url"] for issue in repository.issues(workflow)] or [red[0]["html_url"]]
            why = (f"{system} is red on {repository.branch} since {red[-1]['head_sha'][:8]} ({said(red[-1])}, "
                   f"{counted(len(red), 'run')}): {where[0]}")
        else:
            why = (f"{system} has no whole run on {repository.branch} in the last {STALE.days * 24} hours"
                   + (f": the last is of {said(runs[0])}" if runs else ""))
        print(f"::error title=release::{why}; nothing is published")
        print(f"  next: once {repository.branch} holds the repair, if one is needed, run `gh workflow run {workflow} --ref "
              f"{repository.branch}`; when it is green, re-run this job")
    return int(refused)


def main(argv: list[str]) -> int:
    repository = Repository(os.environ["REPOSITORY"], os.environ["DEFAULT_BRANCH"])
    try:
        if len(argv) == 2 and argv[0] == "tell" and argv[1] in LEGS:
            return tell(repository, argv[1])
        if argv == ["release"]:
            return release(repository, datetime.now(timezone.utc))
    except Unread as unread:
        print(f"::error title=nightly::GitHub did not answer, so nothing is known: {unread}")
        return 1
    print("usage: nightly.py tell WORKFLOW | nightly.py release", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
