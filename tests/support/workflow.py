"""A GitHub Actions job run on this machine, as a hosted runner runs it, for the knowledge base's workflow templates
(AC-584): each `run:` step through `bash --noprofile --norc -eo pipefail`, in the checkout, under the workflow's, the
job's and the step's `env`, with `GITHUB_PATH` read between steps.

The repository is served as GitHub serves a private one (`PrivateRepository`): over HTTP, answering only a request
that carries the job's token, so a step given no credential that asks `origin` anything fails as it fails on a hosted
runner, `could not read Username`. A public repository answers such a request; a template that relied on it would
fail on every private one, as tessr 0.1.0.dev2's export did on 2026-12-18 (CodeRoasted/tessera-private, run
50298547488), asking `origin` for the default branch the checkout does not record.

It knows the two actions the templates use and nothing else. `actions/checkout` is what that action does: `git init`,
`origin` added, a fetch of every branch with the job's token at the depth `fetch-depth` names (1 when it names none),
the token not kept, the default branch checked out, and no `refs/remotes/origin/HEAD`. `actions/setup-python` puts
this interpreter's base first on `PATH`, as `python` and `python3`. The expressions it evaluates are
`${{ secrets.<NAME> }}`, from the secrets of the job's environment it is given, `${{ github.token }}`, a stand-in
token, and `${{ github.event.repository.default_branch }}`, `main`; the step conditions are `always()` and `failure()`,
a step before it having failed, and the one
job condition `DEFAULT_BRANCH`, which holds, since the run is a push to the default branch: any other `uses:`,
expression or `if:` fails the test, naming it, so a template cannot hold a step this runner would run otherwise than a
hosted runner does."""

from __future__ import annotations

import base64
import os
import re
import sys
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

import yaml

from support.doorengine import RecordingServer
from support.world import WAIT_SECONDS, run_bounded, windows_environment, write_lf

CHECKOUT = re.compile(r"actions/checkout@[0-9a-f]{40}")
SETUP_PYTHON = re.compile(r"actions/setup-python@[0-9a-f]{40}")
SECRET = re.compile(r"\$\{\{\s*secrets\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
EXPRESSION = re.compile(r"\$\{\{.*?\}\}")
JOB_TOKEN = re.compile(r"\$\{\{\s*github\.token\s*\}\}")
STAND_IN_TOKEN = "stand-in-job-token"
"""What `${{ github.token }}` evaluates to: the one credential `PrivateRepository` answers."""
JOB_CREDENTIAL = base64.b64encode(f"x-access-token:{STAND_IN_TOKEN}".encode("ascii")).decode("ascii")
"""The basic credential the job's token makes, as actions/checkout and the ledger fetch send it."""
DEFAULT_BRANCH_EVENT = re.compile(r"\$\{\{\s*github\.event\.repository\.default_branch\s*\}\}")
DEFAULT_BRANCH_NAME = "main"
"""What `${{ github.event.repository.default_branch }}` evaluates to: the fixture's default branch."""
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
    text = DEFAULT_BRANCH_EVENT.sub(DEFAULT_BRANCH_NAME, text)
    left = EXPRESSION.search(text)
    assert left is None, f"{where}: this runner evaluates no expression {left.group(0)}"
    return text


def run(workflow: dict[str, Any], job: str, remote: Path, root: Path, secrets: dict[str, str],
        env: dict[str, str], depth: int | None = None) -> Job:
    """Job `job` of `workflow` run against the repository `remote`, in fresh directories under `root`: `env` the
    machine's environment (PATH, HOME and what the package index needs), `secrets` the secrets of the environment the
    job enters; `depth`, when given, the checkout's fetch depth in place of the step's own, as a shallow checkout would
    leave. `remote` is served as a private repository (`PrivateRepository`) while the job runs."""
    with PrivateRepository(remote) as private:
        return _run(workflow, job, private.url, root, secrets, env, depth)


def _run(workflow: dict[str, Any], job: str, url: str, root: Path, secrets: dict[str, str], env: dict[str, str],
         depth: int | None) -> Job:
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
        assert condition in (None, "always()", "failure()"), \
            f"step {name}: this runner evaluates no condition {condition!r}"
        failed = not all(ran.code == 0 for ran in done)
        if (condition is None and failed) or (condition == "failure()" and not failed):
            continue
        added = [line for line in github_path.read_text("utf-8").splitlines() if line]
        here = {**environment, "PATH": os.pathsep.join([*reversed(added), environment["PATH"]])}
        if "uses" in step:
            done.append(_action(step, name, here, url, workspace, python, depth))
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


def _action(step: dict[str, Any], name: str, env: dict[str, str], url: str, workspace: Path, python: Path,
            depth: int | None) -> Step:
    uses = step["uses"]
    if CHECKOUT.fullmatch(uses):
        fetch_depth = int(step.get("with", {}).get("fetch-depth", 1)) if depth is None else depth
        deepened = [f"--depth={fetch_depth}"] if fetch_depth > 0 else []
        output = []
        token = ["-c", f"http.extraheader=AUTHORIZATION: basic {JOB_CREDENTIAL}"]
        for argv in (["git", "init", "-q", "-b", "main"], ["git", "remote", "add", "origin", url],
                     ["git", *token, "fetch", "-q", "--no-tags", *deepened, "origin",
                      "+refs/heads/*:refs/remotes/origin/*"],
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


class PrivateRepository:
    """A bare repository served over git's smart HTTP on the loopback, as GitHub serves a private repository: a request
    that carries the job's token (`JOB_CREDENTIAL`) is answered by `git http-backend`, any other 401, which git with
    no credential to offer reports as `could not read Username`. `url` is its address while it is entered."""

    def __init__(self, bare: Path):
        self.bare = bare.resolve()
        self.server = RecordingServer(("127.0.0.1", 0), _GitHandler)
        self.server.repository = self
        self.url = f"http://127.0.0.1:{self.server.server_port}/{self.bare.name}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "PrivateRepository":
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(WAIT_SECONDS)
        assert not self.thread.is_alive(), "the repository's server did not stop"
        assert not self.server.errors, self.server.errors


class _GitHandler(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self._serve()

    def do_POST(self) -> None:
        self._serve()

    def _authorized(self) -> bool:
        scheme, _, credential = self.headers.get("Authorization", "").partition(" ")
        return scheme.lower() == "basic" and credential.strip() == JOB_CREDENTIAL

    def _body(self) -> bytes:
        if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
            return self.rfile.read(int(self.headers.get("Content-Length") or 0))
        chunks = []
        while size := int(self.rfile.readline().split(b";", 1)[0], 16):
            chunks.append(self.rfile.read(size))
            self.rfile.readline()
        self.rfile.readline()
        return b"".join(chunks)

    def _serve(self) -> None:
        repository: PrivateRepository = self.server.repository
        if not self._authorized():
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="private repository"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = self._body()
        path, _, query = self.path.partition("?")
        cgi = {"PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_PROJECT_ROOT": str(repository.bare.parent), "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": path,
               "QUERY_STRING": query, "REQUEST_METHOD": self.command, "REMOTE_USER": "x-access-token",
               "REMOTE_ADDR": "127.0.0.1", "CONTENT_TYPE": self.headers.get("Content-Type", ""),
               "CONTENT_LENGTH": str(len(body)), **windows_environment()}
        for header in ("Content-Encoding", "Git-Protocol"):
            if header in self.headers:
                cgi["HTTP_" + header.upper().replace("-", "_")] = self.headers[header]
        done = run_bounded(["git", "http-backend"], input=body, env=cgi, cwd=repository.bare, capture_output=True)
        assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
        fields, payload = [], done.stdout
        while True:
            line, _, payload = payload.partition(b"\n")
            if not line.rstrip(b"\r"):
                break
            name, _, value = line.rstrip(b"\r").decode("latin-1").partition(":")
            fields.append((name.strip(), value.strip()))
        status = next((value for name, value in fields if name.lower() == "status"), "200 OK")
        self.send_response(int(status.split()[0]))
        for name, value in fields:
            if name.lower() != "status":
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
