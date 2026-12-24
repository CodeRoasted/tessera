"""The workflows that act on a pull request, run as GitHub starts them, against the stand-in of GitHub
(`support.hosted`). A test pushes, reviews or dispatches; what it then reads is what the pull request shows and what
the refs hold, whatever the workflows' scripts are made of.

A workflow a pull request starts (`pull_request`, `pull_request_review`) is the pull request's own copy: its jobs are
not run here, they end as `outcome` says, and its completion rings. A workflow `workflow_run` or `workflow_dispatch`
starts is the Default branch's: each job is run on this machine, its condition, environment, expressions and
permissions read as a runner reads them (`support.expressions`), each step under bash. `actions/checkout` is a clone at
the run's commit, or at the `ref` it names, and `actions/create-github-app-token` a credential of the App that may do
what the step asks for and nothing else, given to a job of the environment `validation` alone, which holds the App's
key. Any other action fails the test.

The required workflows of a head end together, and the fastest one, `tessera`, rings for them all: a ring of
`tests` or `identity` after it is what `finish` gives. One completion starts the validator, then `verdict`, or the other
way round when `verdict_first`: they are two queues, and nothing orders them on GitHub."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from support.expressions import condition, filled
from support.hosted import ACTIONS, ACTIONS_ID, APP, APP_ID, DEFAULT, NAME, OWNER, Hosted, Pull, Token
from support.world import command_shim, path_first, run_bounded, write_lf

WORKFLOWS = ".github/workflows/"
SECRETS = {"VALIDATOR_CLIENT_ID": "the App's client id", "VALIDATOR_PRIVATE_KEY": "the App's private key"}
RINGS = frozenset({"tessera", "review", "base"})
STEP_SECONDS = 300
MOST_OF_ONE_VARIABLE = 128 * 1024
"""What Linux takes of one environment variable, its name with it (`MAX_ARG_STRLEN`): a step given more never starts."""

GH = """import json, os, subprocess, sys, urllib.request
assert sys.argv[1] == "api" and sys.argv[3] == "--jq" and len(sys.argv) == 5, sys.argv
request = urllib.request.Request(os.environ["GITHUB_API_URL"] + "/" + sys.argv[2],
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
with urllib.request.urlopen(request, timeout=60) as answer:
    read = answer.read()
sys.exit(subprocess.run(["jq", "-r", sys.argv[4]], input=read).returncode)
"""
"""`gh api <path> --jq <filter>`, the one form the workflows call, answered by the stand-in."""


def permissions_of(declared: Any) -> dict[str, str]:
    assert declared is None or isinstance(declared, dict), f"permissions named by a word: {declared!r}"
    return {key.replace("-", "_"): value for key, value in (declared or {}).items()}


def loaded(text: str) -> dict[str, Any]:
    """A workflow file. YAML 1.1 reads the key `on` as the boolean true."""
    found = yaml.safe_load(text)
    on = found.pop(True, found.pop("on", None))
    found["on"] = {on: None} if isinstance(on, str) else dict.fromkeys(on) if isinstance(on, list) else on
    return found


@dataclass(frozen=True)
class Ran:
    """One run of a workflow of the Default branch: its id, and each job's conclusion and what it printed."""

    workflow: str
    id: int
    jobs: dict[str, str]
    output: str


MOST = 80
"""The runs of `validator` and `verdict` one act may start, about twice the most a stack of three starts."""


class Actions:
    def __init__(self, hosted: Hosted, root: Path):
        self.hosted, self.world, self.root = hosted, hosted.world, root
        self.queue: list[tuple[str, dict]] = []
        self.history: list[Ran] = []
        self.verdict_first = False
        self.outcome: Callable[[Pull, str], str | None] = lambda pull, job: "success"
        self.before_token: Callable[[str], None] = lambda workflow: None
        """What happens once a job of a workflow has read all it reads with no credential, before it gets the App's."""
        self.process: subprocess.Popen | None = None
        self.stopped = False
        self.current = ""
        """The workflow of the run in progress, or of the last one."""
        self.validator_ends: str | None = None
        """The conclusion GitHub gives the validator's next run instead of its own: `cancelled`, `timed_out`."""
        self.gh = command_shim(root / "gh-shim", "gh", GH).parent
        hosted.on_push = self.pushed

    # -- what a pull request starts -------------------------------------------------------------------------------------

    def workflows(self, commit: str) -> dict[str, dict]:
        """Each workflow `commit` holds, by its path."""
        listed = self.hosted.git("ls-tree", "--name-only", commit, WORKFLOWS).split()
        return {path: loaded(self.hosted.git("show", f"{commit}:{path}")) for path in listed}

    def pushed(self, pull: Pull, action: str) -> None:
        """The runs of `pull_request` a head (`opened`, `synchronize`) or a base (`edited`) starts, ended as `outcome`
        says."""
        assert not self.hosted.conflicts(pull), \
            f"#{pull.number} is in conflict with {pull.base}: no answer was read from GitHub for a push there"
        self.start(pull, "pull_request", action)

    def start(self, pull: Pull, event: str, action: str, outcome: Callable[[Pull, str], str | None] | None = None,
              rings: frozenset[str] = RINGS) -> None:
        self.hosted.tick()
        for path, workflow in self.workflows(self.hosted.head(pull.ref)).items():
            if event not in workflow["on"]:
                continue
            types = (workflow["on"][event] or {}).get("types", ["opened", "synchronize", "reopened"])
            if action not in types:
                continue
            jobs = {}
            for key, job in workflow["jobs"].items():
                name = job.get("name", key)
                if "${{" not in name:
                    jobs[name] = (outcome or self.outcome)(pull, name)
            run = self.hosted.ran(workflow["name"], path, event, pull, jobs)
            if run["status"] == "completed" and workflow["name"] in rings:
                self.queue.append((workflow["name"], self.hosted.run_json(run)))

    def ring(self, pull: Pull, name: str) -> None:
        """The latest run of the workflow `name` on `pull`'s head completes."""
        head = self.hosted.head(pull.ref)
        run = [run for run in self.hosted.runs if run["name"] == name and run["head_sha"] == head][-1]
        self.queue.append((name, self.hosted.run_json(run)))

    # -- what the Default branch runs -----------------------------------------------------------------------------------

    def settle(self) -> list[Ran]:
        """Every workflow a completion started, run in turn until nothing rings."""
        began = len(self.history)
        while self.queue:
            assert len(self.history) - began < MOST, f"the workflows start each other without end: {self.history[-6:]}"
            name, run = self.queue.pop(0)
            listening = [(path, workflow) for path, workflow in self.workflows(self.hosted.head(DEFAULT)).items()
                         if name in (workflow["on"].get("workflow_run") or {}).get("workflows", [])]
            listening.sort(key=lambda found: found[1]["name"], reverse=self.verdict_first)
            for path, workflow in listening:
                self.run(path, workflow, "workflow_run", {"action": "completed", "workflow_run": run})
        return self.history[began:]

    def dispatch(self, name: str, **inputs: Any) -> list[Ran]:
        """`Run workflow`, pressed on the Default branch, and all it starts."""
        began = len(self.history)
        self.dispatch_alone(name, **inputs)
        self.settle()
        return self.history[began:]

    def dispatch_alone(self, name: str, **inputs: Any) -> Ran:
        [(path, workflow)] = [(path, workflow) for path, workflow in
                              self.workflows(self.hosted.head(DEFAULT)).items() if workflow["name"] == name]
        declared = (workflow["on"]["workflow_dispatch"] or {}).get("inputs", {})
        assert set(inputs) <= set(declared), f"{name} takes {sorted(declared)}, not {sorted(inputs)}"
        return self.run(path, workflow, "workflow_dispatch", {"inputs": inputs})

    def stop(self) -> None:
        """The run stops here, as one cancelled or whose machine is lost: the step's processes killed, nothing after.
        Called as a write arrives (`Hosted.before_write`), it returns once they are gone, so the write lands after
        them; the run ends only once it has (`Hosted.idle`)."""
        self.stopped = True
        if self.process:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(STEP_SECONDS)

    def run(self, path: str, workflow: dict, event_name: str, event: dict) -> Ran:
        self.hosted.tick()
        number, sha = self.hosted.next_id(), self.hosted.head(DEFAULT)
        owner, name = NAME.split("/")
        event = {**event, "repository": {"name": name, "full_name": NAME, "default_branch": DEFAULT, "private": False,
                                         "owner": {"login": owner}}}
        github = {"event_name": event_name, "event": event, "ref": f"refs/heads/{DEFAULT}", "ref_name": DEFAULT,
                  "sha": sha, "repository": NAME, "repository_owner": owner, "run_id": number, "run_attempt": 1,
                  "workflow": workflow["name"], "actor": OWNER, "server_url": "https://github.com"}
        ended: dict[str, str] = {}
        outputs: dict[str, dict] = {}
        printed: list[str] = []
        self.stopped = False
        self.current = workflow["name"]
        for key, job in workflow["jobs"].items():
            needed = job.get("needs", [])
            needed = [needed] if isinstance(needed, str) else needed
            assert set(needed) <= set(ended), f"{path}: job {key} needs {needed}, not run yet"
            contexts = {"github": github, "inputs": event.get("inputs", {}), "secrets": {}, "vars": {},
                        "needs": {name: {"result": ended[name], "outputs": outputs[name]} for name in needed}}
            before = [ended[name] for name in needed]
            if not condition(job.get("if"), contexts, _status(before)):
                ended[key], outputs[key] = "skipped", {}
                continue
            ended[key], outputs[key], said = self.job(workflow, key, job, contexts, number)
            printed.append(f"=== {workflow['name']}, job {key}: {ended[key]}\n{said}")
        ran = Ran(workflow["name"], number, ended, "\n".join(printed))
        self.history.append(ran)
        self.completed(path, workflow, event_name, contexts, number, sha, list(ended.values()))
        return ran

    def completed(self, path: str, workflow: dict, event_name: str, contexts: dict, number: int, sha: str,
                  ended: list[str]) -> None:
        """The run of the Default branch's workflow completed, which rings where one listens to it. GitHub names no pull
        request on it, since its head is the Default branch's."""
        whole = next((word for word in ended if word not in ("success", "skipped")),
                     "success" if "success" in ended else "skipped")
        if workflow["name"] == "validator" and self.validator_ends:
            whole, self.validator_ends = self.validator_ends, None
        made = {"id": number, "name": workflow["name"], "path": path, "event": event_name, "head_branch": DEFAULT,
                "head_sha": sha, "status": "completed", "conclusion": whole, "created_at": self.hosted.stamp(),
                "updated_at": self.hosted.stamp(), "check_suite_id": self.hosted.next_id(),
                "display_title": filled(workflow["run-name"], contexts) if "run-name" in workflow else workflow["name"]}
        self.hosted.runs.append(made)
        self.hosted.jobs[number] = []
        if any(workflow["name"] in ((other["on"].get("workflow_run") or {}).get("workflows") or [])
               for other in self.workflows(self.hosted.head(DEFAULT)).values()):
            self.queue.append((workflow["name"], {**self.hosted.run_json(made), "pull_requests": []}))

    def job(self, workflow: dict, key: str, job: dict, contexts: dict, number: int) -> tuple[str, dict, str]:
        root = self.root / f"run-{number}-{key}"
        workspace, temp = root / "workspace", root / "temp"
        workspace.mkdir(parents=True)
        temp.mkdir()
        github = dict(contexts["github"])
        token = f"job-token-{number}-{key}"
        self.hosted.tokens[token] = Token(ACTIONS, ACTIONS_ID, permissions_of(
            job.get("permissions", workflow.get("permissions"))), number)
        github["token"] = token
        environment = job.get("environment")
        environment = environment["name"] if isinstance(environment, dict) else environment
        contexts = {**contexts, "github": github, "steps": {}, "env": {}, "runner": {"temp": str(temp), "os": "Linux"},
                    "secrets": SECRETS if environment == "validation" else {}}
        write_lf(temp / "event.json", json.dumps(github["event"]))
        machine = {name: value for name, value in self.world.env.items() if name != "PYTHONPATH"}
        base = {**machine, "PATH": path_first(self.gh, machine["PATH"]), "CI": "true", "GITHUB_ACTIONS": "true",
                "RUNNER_OS": "Linux", "RUNNER_TEMP": str(temp), "GITHUB_WORKSPACE": str(workspace),
                "GITHUB_API_URL": self.hosted.url, "GITHUB_GRAPHQL_URL": self.hosted.url + "/graphql",
                "GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": NAME, "GITHUB_ACTOR": github["actor"],
                "GITHUB_REPOSITORY_OWNER": github["repository_owner"], "GITHUB_RUN_ID": str(number), "GITHUB_RUN_ATTEMPT": "1",
                "GITHUB_REF": github["ref"], "GITHUB_REF_NAME": DEFAULT, "GITHUB_SHA": github["sha"],
                "GITHUB_EVENT_NAME": github["event_name"], "GITHUB_EVENT_PATH": str(temp / "event.json"),
                "GITHUB_WORKFLOW": github["workflow"], "GITHUB_JOB": key}
        for name, value in {**workflow.get("env", {}), **job.get("env", {})}.items():
            base[name] = contexts["env"][name] = filled(value, contexts)
        ended: list[str] = []
        printed: list[str] = []
        for at, step in enumerate(job["steps"]):
            named = step.get("name") or step.get("uses", f"step {at}").split("@")[0]
            if self.stopped:
                ended.append("cancelled")
                break
            if not condition(step.get("if"), contexts, _status(ended)):
                if "id" in step:
                    contexts["steps"][step["id"]] = {"outputs": {}, "conclusion": "skipped"}
                continue
            if "uses" in step:
                if step["uses"].startswith("actions/create-github-app-token@"):
                    self.before_token(workflow["name"])
                code, said, given = self.action(step, contexts, workspace, number)
            else:
                code, said, given = self.script(step, contexts, base, workspace, temp)
            ended.append("success" if code == 0 else "failure")
            printed.append(f"--- {named}: exit {code}\n{said}")
            if "id" in step:
                contexts["steps"][step["id"]] = {"outputs": given, "conclusion": ended[-1], "outcome": ended[-1]}
        self.world.clones += [found.parent.parent for found in root.glob("**/.git/tessera")]
        result = next((word for word in ended if word != "success"), "success")
        return result, {name: filled(value, contexts) for name, value in job.get("outputs", {}).items()}, \
            "\n".join(printed)

    def action(self, step: dict, contexts: dict, workspace: Path, number: int) -> tuple[int, str, dict]:
        given = {name: filled(value, contexts) for name, value in step.get("with", {}).items()}
        if re.fullmatch(r"actions/checkout@[0-9a-f]{40}", step["uses"]):
            assert given.get("fetch-depth") == "0" and set(given) <= {"fetch-depth", "persist-credentials", "ref"}, given
            url = f"https://github.com/{NAME}"
            for argv in (["clone", "-q", "--no-checkout", url, str(workspace)],
                         ["-C", str(workspace), "fetch", "-q", "origin", "+refs/pull/*/head:refs/remotes/pull/*/head"],
                         ["-C", str(workspace), "checkout", "-q", "--detach", given.get("ref") or
                          contexts["github"]["sha"]]):
                self.world.git(self.root, *argv)
            return 0, "", {}
        if re.fullmatch(r"actions/create-github-app-token@[0-9a-f]{40}", step["uses"]):
            if (given.pop("client-id"), given.pop("private-key")) != tuple(SECRETS.values()):
                return 1, "the App's key does not reach this job", {}
            assert all(name.startswith("permission-") for name in given), given
            token = f"app-token-{number}-{len(self.hosted.tokens)}"
            self.hosted.tokens[token] = Token(APP, APP_ID, permissions_of(
                {name.removeprefix("permission-"): value for name, value in given.items()}), number)
            return 0, "", {"token": token, "app-slug": APP}
        raise AssertionError(f"this runner runs no action {step['uses']}")

    def script(self, step: dict, contexts: dict, base: dict, workspace: Path, temp: Path) -> tuple[int, str, dict]:
        env = dict(base)
        for name, value in step.get("env", {}).items():
            env[name] = filled(value, contexts)
        for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ENV", "GITHUB_PATH"):
            write_lf(temp / name.lower(), "")
            env[name] = str(temp / name.lower())
        write_lf(temp / "step.sh", filled(step["run"], contexts))
        longest = max(len(f"{name}={value}".encode("utf-8")) for name, value in env.items())
        if longest >= MOST_OF_ONE_VARIABLE:
            return 1, f"Argument list too long: a variable of {longest} bytes", {}
        with subprocess.Popen(["bash", "--noprofile", "--norc", "-eo", "pipefail", str(temp / "step.sh")], cwd=workspace,
                              env=env, stdin=subprocess.DEVNULL, stdout=(temp / "said").open("wb"),
                              stderr=subprocess.STDOUT, start_new_session=True) as self.process:
            code = self.process.wait(timeout=STEP_SECONDS)
        self.hosted.idle()
        self.process = None
        return code, (temp / "said").read_text("utf-8", "replace"), _outputs((temp / "github_output").read_text("utf-8"))


def _status(ended: list[str]) -> dict[str, Callable]:
    failed = any(word in ("failure", "cancelled") for word in ended)
    return {"always": lambda: True, "cancelled": lambda: "cancelled" in ended, "failure": lambda: failed,
            "success": lambda: all(word == "success" for word in ended)}


def _outputs(text: str) -> dict[str, str]:
    """What a step wrote to `GITHUB_OUTPUT`: `<name>=<value>` lines, and values of several lines between two marks."""
    found: dict[str, str] = {}
    lines = iter(text.splitlines())
    for line in lines:
        if opened := re.fullmatch(r"([^=]+?)<<(.+)", line):
            value = []
            for inner in lines:
                if inner == opened[2]:
                    break
                value.append(inner)
            found[opened[1]] = "\n".join(value)
        elif line:
            name, _, value = line.partition("=")
            found[name] = value
    return found


def identity_step(actions: Actions, pull: Pull) -> subprocess.CompletedProcess:
    """The required check `identity` of `pull`'s head: the one `run:` step of `identity.yml`, as the Default branch holds
    it, in a clone of the repository at that head."""
    [workflow] = [found for found in actions.workflows(actions.hosted.head(DEFAULT)).values()
                  if found["name"] == "identity"]
    [job] = workflow["jobs"].values()
    [step] = [step for step in job["steps"] if "run" in step]
    hosted, token = actions.hosted, f"identity-token-{actions.hosted.next_id()}"
    hosted.tokens[token] = Token(ACTIONS, ACTIONS_ID, permissions_of(workflow["permissions"]), 0)
    clone = actions.root / f"identity-{hosted.next_id()}"
    actions.world.git(actions.root, "clone", "-q", f"https://github.com/{NAME}", str(clone))
    whole = hosted.pull_json(pull)
    actions.world.git(clone, "checkout", "-q", "--detach", whole["head"]["sha"])
    github = {"event": {"pull_request": whole, "repository": {"default_branch": DEFAULT}}, "actor": "coderoast-agents",
              "repository": NAME, "token": token}
    env = {**actions.world.env, "PATH": path_first(actions.gh, actions.world.env["PATH"]),
           "GITHUB_API_URL": hosted.url}
    env.update({name: filled(value, {"github": github}) for name, value in step.get("env", {}).items()})
    # The job waits up to two minutes for an attestation still to come: here none ever comes later, so none is waited for.
    command_shim(actions.root / "no-wait", "sleep", "import sys\nsys.exit(0)\n")
    env["PATH"] = path_first(actions.root / "no-wait", env["PATH"])
    return run_bounded(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], cwd=clone, env=env,
                       capture_output=True, encoding="utf-8")


__all__ = ["Actions", "Ran", "identity_step", "loaded"]
