"""What the scheduled legs of the suite say of the default branch (CONTRIBUTING.md, "The scheduled legs tell").

    python3 -I ci/nightly.py tell
    python3 -I ci/nightly.py release COMMIT REF

No pull request waits for tests-windows.yml or tests-macos.yml, nor for the nightly run of tests.yml, which alone starts
every process of the tests for real, so nobody sees a red run of theirs. `tell` keeps one open issue for each workflow
whose last whole run on the default branch is red, edited in place: since when, how many tests, which are new. It closes
the issue once that run is green. It takes no workflow's name: all it says of the three is read again from their runs each
time, so a run of `tell` that was lost, or came twice, changes nothing.

`release` passes only when the newest whole run of each system on COMMIT itself ended green, its last attempt: what the
default branch says is of other code. COMMIT is the head of the release pull request, the tagged commit but for the line
that states the version (release.yml proves it). It asks for the runs by that commit, so no branch, tag or fork of a
chosen name stands for it. REF, the pull request's branch, is what its refusal tells a person to start a run on.

A whole run is a scheduled one, or a dispatch of every test on the floor's Python, on Linux with real starts; the
workflow's `run-name` tells it.
The two are asked for apart: a fork's pull requests, whose branch may have any name, then fill no page. A run is red
unless it is a success: GitHub calls `cancelled` a run whose part reached its job's limit.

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
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Leg:
    system: str
    verdict: str
    """The job that is red when any other is."""
    whole: str
    """The `run-name` of a whole run."""
    dispatch: str = ""
    """What starts a whole run by hand, past the workflow's defaults."""


LEGS = {"tests": Leg("Linux", "linux", "tests: all, Python 3.12, real starts", " -f starts=real"),
        "tests-macos": Leg("macOS", "macos", "tests-macos: all, Python 3.12"),
        "tests-windows": Leg("Windows", "windows", "tests-windows: all, Python 3.12")}
RELEASED = ("tests-macos", "tests-windows")
"""The workflows whose green whole run on its own commit a release waits for. Linux's pull request runs `linux`, a
required check."""
AUTHOR = "github-actions[bot]"
SHOWN = 40
"""The lines of one list of the issue: past as many test functions, it names their files."""
FUNCTION = re.compile(r"tests/[A-Za-z0-9_/]+\.py(::[A-Za-z0-9_]+)+")
JOB = re.compile(r"[A-Za-z0-9 _/-]+")
COMMIT = re.compile(r"[0-9a-f]{40}")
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

    def whole_runs(self, workflow: str, of: str) -> list[dict]:
        """The whole runs of `workflow` that `of`, a part of the query, selects, ended or not, the newest first."""
        found = [run for event in ("schedule", "workflow_dispatch") for run in
                 self.get(f"actions/workflows/{workflow}.yml/runs?{of}&event={event}&per_page=100")["workflow_runs"]]
        return sorted((run for run in found if run["head_repository"]["full_name"] == self.name and
                       (run["event"] == "schedule" or run["display_title"] == LEGS[workflow].whole)),
                      key=lambda run: (run["created_at"], run["id"]), reverse=True)

    def issues(self, workflow: str) -> list[dict]:
        """The open issues `tell` keeps for `workflow`, by their author and first line: anyone can write that line."""
        found = self.get(f"issues?state=open&creator={AUTHOR}&per_page=100")
        return [issue for issue in found if issue["user"]["login"] == AUTHOR and "pull_request" not in issue
                and (issue["body"] or "").startswith(mark(workflow))]

    def failed(self, run: dict, leg: Leg) -> tuple[set[str], list[str]]:
        """The cases that failed in `run`, and its red jobs but the verdict that left no list of them."""
        listed = self.get(f"actions/runs/{run['id']}/artifacts?per_page=100")["artifacts"]
        kept = {each["name"] for each in listed if each["name"].startswith("ran-") and not each["expired"]}
        jobs = self.get(f"actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        silent = [job["name"] for job in jobs if job["conclusion"] not in ("success", "skipped")
                  and job["name"] != leg.verdict and f"ran-{job['name'].replace(' ', '-')}" not in kept]
        cases: set[str] = set()
        if kept:
            with tempfile.TemporaryDirectory(prefix="nightly-") as folder:
                gh("run", "download", str(run["id"]), "--repo", self.name, "--pattern", "ran-*", "--dir", folder)
                for path in Path(folder).rglob("part-*.tsv"):
                    for line in path.read_text("utf-8").splitlines():
                        where, name, outcome, _ = line.split("\t")
                        if outcome in ("failure", "error"):
                            cases.add(f"{where}\t{name}")
        return cases, sorted(name if JOB.fullmatch(name) else "a job" for name in silent)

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
    leg = LEGS[workflow]
    cases, silent = repository.failed(last, leg)
    since = f"{when(first):%Y-%m-%d}"
    failing = counted(len(cases), "test") if cases else "no test named"
    title = f"{leg.system} is red on {repository.branch} since {since}: {failing}"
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
        before, unsaid = repository.failed(red[1], leg)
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
    needed = "A release needs a green run of this system on its own commit. " if workflow in RELEASED else ""
    lines += ["", f"{needed}To judge a repair on `{repository.branch}` before the next scheduled run:", "", "```",
              f"gh workflow run {workflow} --ref {repository.branch}{leg.dispatch}", "```", "",
              "Each run edits this issue, and a green one closes it."]
    return title, "\n".join(lines) + "\n"


def tell(repository: Repository, workflow: str) -> int:
    held = repository.whole_runs(workflow, f"branch={repository.branch}")
    runs = [run for run in held if run["status"] == "completed"]
    if not runs:
        print(f"::error title=nightly::{workflow} has no whole run on {repository.branch} that ended")
        return 1
    if any(run["run_attempt"] > 1 for run in held[:held.index(runs[0])]):
        print(f"nightly: a newer run of {workflow} runs again, and its end will tell")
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


def tell_all(repository: Repository) -> int:
    """`tell` for each workflow: what GitHub does not answer of one leaves the others told."""
    refused = False
    for workflow in LEGS:
        try:
            refused |= bool(tell(repository, workflow))
        except Unread as unread:
            print(f"::error title=nightly::GitHub did not answer, so nothing is known of {workflow}: {unread}")
            refused = True
    return int(refused)


def release(repository: Repository, commit: str, ref: str) -> int:
    """0 when the newest whole run of each system on `commit` itself is green; `ref` is the branch it is the
    tip of, which a dispatch needs."""
    refused = False
    for workflow in RELEASED:
        system = LEGS[workflow].system
        run = next(iter(repository.whole_runs(workflow, f"head_sha={commit}")), None)
        start = f"start it with `gh workflow run {workflow} --ref {ref}`; when it is green, re-run this job"
        on = f"on {commit[:8]}, the head of the release"
        if run is None:
            why, then = f"{system} has no whole run {on}", start
        elif run["status"] != "completed":
            why, then = f"{system} still runs {on}: {run['html_url']}", "wait; when it is green, re-run this job"
        elif run["conclusion"] == "success":
            print(f"nightly: {system} is green {on}: {run['html_url']}")
            continue
        elif run["conclusion"] == "cancelled":
            why, then = (f"{system}'s run {on}, was cancelled, by hand or at a part's limit: {run['html_url']}",
                         f"if by hand, {start}; if a part reached its limit, repair it and cut a new release")
        else:
            why, then = (f"{system} is red {on}: {run['html_url']}",
                         f"repair it on {repository.branch} and cut a new release, with a new number: the repair is not in "
                         "this one. Only when the machine failed, and no test, re-run that run, then this job")
        refused = True
        print(f"::error title=release::{why}; nothing is published\n  next: {then}")
    return int(refused)


def main(argv: list[str]) -> int:
    repository = Repository(os.environ["REPOSITORY"], os.environ["DEFAULT_BRANCH"])
    try:
        if argv == ["tell"]:
            return tell_all(repository)
        if len(argv) == 3 and argv[0] == "release" and COMMIT.fullmatch(argv[1]):
            return release(repository, argv[1], argv[2])
    except Unread as unread:
        print(f"::error title=nightly::GitHub did not answer, so nothing is known: {unread}")
        return 1
    print("usage: nightly.py tell | nightly.py release COMMIT REF", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
