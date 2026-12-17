"""A GitHub Actions job run on this machine, as a hosted runner runs it, for the knowledge base's workflow templates
(AC-584): each `run:` step through `bash --noprofile --norc -eo pipefail`, in the checkout, under the workflow's, the
job's and the step's `env`, with `GITHUB_PATH` read between steps.

It knows the two actions the templates use and nothing else. `actions/checkout` is what that action does: `git init`,
`origin` added, a fetch of every branch at the depth `fetch-depth` names (1 when it names none), the default branch
checked out, and no `refs/remotes/origin/HEAD`. `actions/setup-python` puts this interpreter's base first on `PATH`,
as `python` and `python3`. The expressions it evaluates are `${{ secrets.<NAME> }}`, from the secrets of the job's
environment it is given, and `${{ github.token }}`, a stand-in token; the one step condition is `always()`, and the
one job condition `DEFAULT_BRANCH`, which holds, since the run is a push to the default branch: any other `uses:`,
expression or `if:` fails the test, naming it, so a template cannot hold a step this runner would run otherwise than a
hosted runner does."""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from support.world import run_bounded, write_lf

CHECKOUT = re.compile(r"actions/checkout@[0-9a-f]{40}")
SETUP_PYTHON = re.compile(r"actions/setup-python@[0-9a-f]{40}")
SECRET = re.compile(r"\$\{\{\s*secrets\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
EXPRESSION = re.compile(r"\$\{\{.*?\}\}")
JOB_TOKEN = re.compile(r"\$\{\{\s*github\.token\s*\}\}")
STAND_IN_TOKEN = "stand-in-job-token"
"""What `${{ github.token }}` evaluates to: the checkout's remote is a local path, which no `http.<url>` setting
reaches."""
DEFAULT_BRANCH = "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
"""The one job condition this runner evaluates, and it holds: what it runs is a push to the default branch."""


@dataclass(frozen=True)
class Step:
    """One step as it ran: its name, its exit status, and what it wrote to its two streams together."""

    name: str
    code: int
    output: str


@dataclass(frozen=True)
class Job:
    """A job's run: each step that ran, in order, and whether every one exited 0."""

    steps: list[Step]

    @property
    def passed(self) -> bool:
        return all(step.code == 0 for step in self.steps)

    @property
    def failed_at(self) -> str | None:
        return next((step.name for step in self.steps if step.code != 0), None)

    def ran(self, name: str) -> bool:
        return any(step.name == name for step in self.steps)

    def log(self) -> str:
        return "\n".join(f"--- {step.name}: exit {step.code}\n{step.output}" for step in self.steps)


def load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text("utf-8"))


def filled(workflow: dict[str, Any], job: str, env: dict[str, str], steps: dict[str, str]) -> dict[str, Any]:
    """`workflow` with only what its template marks to fill in filled: each key of `env`, which must be a key of the
    job's `env` the template leaves empty, and the `run:` of each step `steps` names, which must hold the template's
    own `exit 1`."""
    declared = workflow["jobs"][job]["env"]
    for key, value in env.items():
        assert declared.get(key) == "", f"{key} is no value of job {job}'s env the template leaves to fill in"
        declared[key] = value
    by_name = {step.get("name"): step for step in workflow["jobs"][job]["steps"]}
    for name, run in steps.items():
        assert name in by_name and "exit 1" in by_name[name]["run"], f"step {name!r} is no step left to fill in"
        by_name[name]["run"] = run
    return workflow


def _named(step: dict[str, Any]) -> str:
    return step.get("name") or step["uses"].split("@")[0]


def _expanded(value: Any, secrets: dict[str, str], where: str) -> str:
    text = str(value)
    text = SECRET.sub(lambda found: secrets[found.group(1)], text)
    text = JOB_TOKEN.sub(STAND_IN_TOKEN, text)
    left = EXPRESSION.search(text)
    assert left is None, f"{where}: this runner evaluates no expression {left.group(0)}"
    return text


def run(workflow: dict[str, Any], job: str, remote: Path, root: Path, secrets: dict[str, str],
        env: dict[str, str], depth: int | None = None) -> Job:
    """Job `job` of `workflow` run against the repository `remote`, in fresh directories under `root`: `env` the
    machine's environment (PATH, HOME and what the package index needs), `secrets` the secrets of the environment the
    job enters; `depth`, when given, the checkout's fetch depth in place of the step's own, as a shallow checkout would
    leave."""
    condition = workflow["jobs"][job].get("if")
    assert condition in (None, DEFAULT_BRANCH), f"job {job}: this runner evaluates no condition {condition!r}"
    workspace, temp = root / "workspace", root / "runner-temp"
    workspace.mkdir(parents=True)
    temp.mkdir()
    github_path = temp / "github-path"
    github_path.write_bytes(b"")
    python = root / "python-bin"
    python.mkdir()
    environment = {**env, "CI": "true", "GITHUB_ACTIONS": "true", "RUNNER_OS": "Linux", "RUNNER_TEMP": str(temp),
                   "GITHUB_PATH": str(github_path), "GITHUB_WORKSPACE": str(workspace)}
    for key, value in {**workflow.get("env", {}), **workflow["jobs"][job].get("env", {})}.items():
        environment[key] = _expanded(value, secrets, f"env {key}")
    done: list[Step] = []
    for step in workflow["jobs"][job]["steps"]:
        name = _named(step)
        condition = step.get("if")
        assert condition in (None, "always()"), f"step {name}: this runner evaluates no condition {condition!r}"
        if condition is None and not all(ran.code == 0 for ran in done):
            continue
        added = [line for line in github_path.read_text("utf-8").splitlines() if line]
        here = {**environment, "PATH": os.pathsep.join([*reversed(added), environment["PATH"]])}
        if "uses" in step:
            done.append(_action(step, name, here, remote, workspace, python, depth))
            continue
        for key, value in step.get("env", {}).items():
            here[key] = _expanded(value, secrets, f"step {name}, env {key}")
        assert step.get("shell", "bash") == "bash", f"step {name}: this runner runs bash steps alone"
        script = temp / "step.sh"
        write_lf(script, _expanded(step["run"], secrets, f"step {name}"))
        ran = run_bounded(["bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)], cwd=workspace,
                          env=here, capture_output=True, encoding="utf-8")
        done.append(Step(name, ran.returncode, ran.stdout + ran.stderr))
    return Job(done)


def _action(step: dict[str, Any], name: str, env: dict[str, str], remote: Path, workspace: Path, python: Path,
            depth: int | None) -> Step:
    uses = step["uses"]
    if CHECKOUT.fullmatch(uses):
        fetch_depth = int(step.get("with", {}).get("fetch-depth", 1)) if depth is None else depth
        deepened = [f"--depth={fetch_depth}"] if fetch_depth > 0 else []
        output = []
        for argv in (["git", "init", "-q", "-b", "main"], ["git", "remote", "add", "origin", remote.as_uri()],
                     ["git", "fetch", "-q", "--no-tags", *deepened, "origin", "+refs/heads/*:refs/remotes/origin/*"],
                     ["git", "checkout", "-q", "-B", "main", "refs/remotes/origin/main"]):
            ran = run_bounded(argv, cwd=workspace, env=env, capture_output=True, encoding="utf-8")
            output.append(ran.stdout + ran.stderr)
            if ran.returncode != 0:
                return Step(name, ran.returncode, "".join(output))
        return Step(name, 0, "".join(output))
    if SETUP_PYTHON.fullmatch(uses):
        base = Path(getattr(sys, "_base_executable", sys.executable))
        for alias in ("python", "python3"):
            (python / alias).symlink_to(base)
        with open(env["GITHUB_PATH"], "a", encoding="utf-8") as path:
            path.write(f"{python}\n")
        return Step(name, 0, "")
    raise AssertionError(f"step {name}: this runner runs no action {uses}")
