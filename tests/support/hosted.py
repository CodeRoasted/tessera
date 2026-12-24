"""A stand-in of GitHub for the workflows the owner's approval starts: one repository's refs, held in a bare git
repository, its pull requests and their events, its workflow runs and its check runs, served over HTTP as GitHub's API
serves them.

What it answers was read from GitHub, on 2026-12-23, from the public repository CodeRoasted/stack-trial and the rules
of CodeRoasted/tessera's `main`; the numbers in brackets are that trial's pull requests:

- a pull request in a linked stack carries `stack`, its number, size and position; one that is not carries null [17, 21];
- a review on a pull request in conflict with its base starts no workflow; on one that merges it starts `review` [2, 3];
- a push starts workflows on its own pull request alone, and `main` moving starts none [16 to 18];
- a push into the branch below brings the layer above no event; a forced one writes `base_ref_force_pushed` on the layer
  directly above, never two above [17, 18, 21, 23], but none when it only drops commits that layer never held [12];
- once the layer below lands, the next one's base becomes `main` by `automatic_base_change_succeeded`, under the name
  of who merged, and `edited` starts its workflows [7]; a base changed by hand writes `base_ref_changed` [21], and is
  refused 422 in a linked stack [17];
- a pull request closed then opened again keeps its reviews and its place in the stack, writes `closed` and `reopened`,
  and starts its workflows as `reopened` (CodeRoasted/tessera, pull requests 63 and 191);
- a workflow run names the pull request's present base and head, whatever it ran against [10, 16, 26]; a fork's run names
  none (cli/cli, every run of a fork's pull request among its last 60);
- a commit made through REST is signed by GitHub, one parent or two, when the request names no author; with one it is
  `unsigned`, and its committer is its author;
- a check run can be posted on a commit no branch holds;
- a branch moved without force to a commit that does not follow its head is refused 422, `Update is not a fast forward`.

The trial made no tree and no blob, moved no branch through REST and used no App of ours: the answers of `git/trees`,
`git/blobs` and of a branch's move that succeeds are GitHub's reference's, and so is `createCommitOnBranch`, which the
validator of 2026-12-23 calls.

A request it does not know fails the test, named in `unknown`: its answer is added here once it was seen on GitHub.
Whoever asks it to merge, to arm a merge, to close a pull request, to change its base or to force a branch is named in
`forbidden`, and fails the test too."""

from __future__ import annotations

import base64
import json
import re
import threading
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

from support.doorengine import RecordingServer
from support.world import WAIT_SECONDS, run_bounded

NAME = "o/r"
DEFAULT = "main"
OWNER = "coderoast-dev"
"""The owner `.github/CODEOWNERS` names for every path."""
AGENT = "coderoast-agents"
APP, APP_ID, APP_BOT = "coderoasted-tessera-validator", 6076469, 290011223
ACTIONS, ACTIONS_ID = "github-actions", 15368
REQUIRED = (("tessera", ACTIONS_ID), ("linux", ACTIONS_ID), ("identity", ACTIONS_ID), ("verdict", APP_ID))
"""The checks the rules of `main` require, each with its integration."""
START = datetime(2027, 1, 4, 9, 0, 0, tzinfo=timezone.utc)
STACK_EVENTS = {"base_ref_force_pushed": "BaseRefForcePushedEvent", "head_ref_force_pushed": "HeadRefForcePushedEvent",
                "base_ref_changed": "BaseRefChangedEvent", "added_to_stack": "AddedToStackEvent",
                "automatic_base_change_succeeded": "AutomaticBaseChangeSucceededEvent"}


@dataclass
class Pull:
    number: int
    ref: str
    base: str
    base_sha: str
    draft: bool = False
    state: str = "open"
    merged: bool = False
    stack: int | None = None
    armed: dict | None = None
    events: list[dict] = field(default_factory=list)
    reviews: list[dict] = field(default_factory=list)
    comments: list[dict] = field(default_factory=list)
    title: str = ""
    fork: str = ""
    """The account whose fork holds the branch, "" for a branch of this repository. Its commits are held here too, under
    the same name, since GitHub serves them by `refs/pull/<number>/head`."""


@dataclass(frozen=True)
class Token:
    """A credential a job was given: whose it is, and what it may do."""

    slug: str
    app: int
    permissions: dict[str, str]
    run: int


class Unknown(Exception):
    """A request, or a part of one, this stand-in has no answer read from GitHub for."""


class Lost(Exception):
    """The request never reached GitHub: a `before_write` that raises it carries out nothing."""


class Denied(Exception):
    """GitHub refuses the write for want of a permission: a `before_write` that raises it carries out nothing."""


class Hosted:
    """The repository `NAME` as GitHub holds it, its refs those of the bare repository `bare`."""

    def __init__(self, world: Any, bare: Path):
        self.world, self.bare = world, bare
        self.now = START
        self.pulls: dict[int, Pull] = {}
        self.runs: list[dict] = []
        self.jobs: dict[int, list[dict]] = {}
        self.checks: list[dict] = []
        self.tokens: dict[str, Token] = {}
        self.unknown: list[str] = []
        self.forbidden: list[str] = []
        self._signed: set[str] = set()
        self.moves: list[tuple[str, str, str, int]] = []
        """Each move of a branch through the API: the branch, its head before and after, and the run that moved it."""
        self.writes: list[tuple[str, str, Any]] = []
        self.before_read: Callable[[str], None] = lambda path: None
        self.before_write: Callable[[str, str, Any], None] = lambda method, path, body: None
        self.after_write: Callable[[str, str, Any], None] = lambda method, path, body: None
        self.on_push: Callable[[Pull, str], None] = lambda pull, action: None
        """What GitHub starts when a pull request gets a head (`synchronize`) or a base (`edited`)."""
        self._ids = 7000
        self._lock = threading.RLock()
        self.server = RecordingServer(("127.0.0.1", 0), _Handler)
        self.server.hosted = self
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)

    def __enter__(self) -> "Hosted":
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(WAIT_SECONDS)
        assert not self.thread.is_alive(), "the stand-in of GitHub did not stop"

    # -- the repository -------------------------------------------------------------------------------------------------

    def idle(self) -> None:
        """Once the request being answered, if any, is: what it writes is written. A process killed in the middle of a
        request is gone before its write lands, on GitHub as here."""
        with self._lock:
            pass

    def git(self, *args: str, check: bool = True, env: dict[str, str] | None = None, stdin: bytes = b"") -> str:
        done = run_bounded(["git", *args], cwd=self.bare, env={**self.world.env, **(env or {})}, input=stdin,
                           capture_output=True)
        if check:
            assert done.returncode == 0, f"git {' '.join(args)}: {done.stderr.decode('utf-8', 'replace')}"
        return done.stdout.decode("utf-8") if done.returncode == 0 else ""

    def head(self, ref: str) -> str:
        return self.git("rev-parse", "--verify", "--quiet", f"refs/heads/{ref}", check=False).strip()

    def contains(self, descendant: str, commit: str) -> bool:
        return run_bounded(["git", "merge-base", "--is-ancestor", commit, descendant], cwd=self.bare,
                           env=self.world.env, capture_output=True).returncode == 0

    def parents(self, commit: str) -> list[str]:
        return self.git("rev-list", "--parents", "-n", "1", commit).split()[1:]

    def tree(self, commit: str) -> str:
        return self.git("rev-parse", f"{commit}^{{tree}}").strip()

    def tick(self, seconds: int = 1) -> str:
        self.now += timedelta(seconds=seconds)
        return self.stamp()

    def stamp(self) -> str:
        return self.now.strftime("%Y-%m-%dT%H:%M:%SZ")

    def next_id(self) -> int:
        self._ids += 1
        return self._ids

    # -- pull requests --------------------------------------------------------------------------------------------------

    def open_pulls(self) -> list[Pull]:
        return [pull for _, pull in sorted(self.pulls.items()) if pull.state == "open"]

    def event(self, pull: Pull, kind: str, actor: str = AGENT, **more: Any) -> None:
        pull.events.append({"id": self.next_id(), "event": kind, "actor": {"login": actor}, "commit_id": None,
                            "created_at": self.stamp(), **more})

    def conflicts(self, pull: Pull) -> bool:
        merged = run_bounded(["git", "merge-tree", "--write-tree", self.head(pull.base), self.head(pull.ref)],
                             cwd=self.bare, env=self.world.env, capture_output=True)
        assert merged.returncode in (0, 1), merged.stderr
        return merged.returncode == 1

    def moved(self, ref: str, before: str, after: str, actor: str) -> None:
        """What GitHub does once the branch `ref` moved from `before` to `after`."""
        forced = not self.contains(after, before)
        for pull in self.open_pulls():
            if pull.base == ref and ref != DEFAULT:
                pull.base_sha = after
                held = self.git("merge-base", before, self.head(pull.ref)) != \
                    self.git("merge-base", after, self.head(pull.ref))
                if forced and (held or not self.contains(before, after)):
                    self.event(pull, "base_ref_force_pushed", actor, before=before, after=after)
        for pull in self.open_pulls():
            if pull.ref == ref:
                if forced:
                    self.event(pull, "head_ref_force_pushed", actor, before=before, after=after)
                self.git("update-ref", f"refs/pull/{pull.number}/head", after)
                self.on_push(pull, "synchronize")

    def pull_json(self, pull: Pull) -> dict:
        owner, name = NAME.split("/")
        repo = {"id": 1, "name": name, "full_name": NAME, "owner": {"login": owner}, "private": False, "fork": False}
        head = self.git("rev-parse", f"refs/pull/{pull.number}/head").strip()
        stack = None
        if pull.stack is not None:
            layers = self.stack_of(pull.stack)
            stack = {"id": 5688000 + pull.stack, "number": pull.stack, "size": len(layers),
                     "position": layers.index(pull) + 1, "base": {"ref": DEFAULT, "sha": self.head(DEFAULT)}}
        by = pull.fork or owner
        source = repo if not pull.fork else {**repo, "id": 2, "full_name": f"{by}/{name}", "owner": {"login": by}, "fork": True}
        return {"id": 5999000 + pull.number, "number": pull.number, "node_id": f"PR_{pull.number}", "state": pull.state,
                "draft": pull.draft, "locked": False, "title": pull.title, "body": "", "user": {"login": AGENT},
                "head": {"label": f"{by}:{pull.ref}", "ref": pull.ref, "sha": head, "user": {"login": by},
                         "repo": source},
                "base": {"label": f"{owner}:{pull.base}", "ref": pull.base, "sha": pull.base_sha,
                         "user": {"login": owner}, "repo": repo},
                "merged": pull.merged, "merged_at": self.stamp() if pull.merged else None, "auto_merge": pull.armed,
                "stack": stack, "html_url": f"https://github.com/{NAME}/pull/{pull.number}"}

    def stack_of(self, number: int) -> list[Pull]:
        return [pull for _, pull in sorted(self.pulls.items()) if pull.stack == number]

    def stack_json(self, number: int) -> dict:
        layers = self.stack_of(number)
        return {"id": 5688000 + number, "number": number, "base": {"ref": DEFAULT},
                "open": any(pull.state == "open" for pull in layers), "pull_requests": [
                    {"number": pull.number, "state": pull.state, "draft": pull.draft,
                     "merged_at": self.stamp() if pull.merged else None,
                     "head": {"ref": pull.ref, "sha": self.pull_json(pull)["head"]["sha"]}} for pull in layers]}

    # -- runs and checks ------------------------------------------------------------------------------------------------

    def named_pulls(self, head: str, ref: str) -> list[dict]:
        found = []
        for pull in self.open_pulls():
            if pull.ref == ref and not pull.fork:
                whole = self.pull_json(pull)
                found.append({"id": whole["id"], "number": pull.number,
                              "head": {"ref": pull.ref, "sha": whole["head"]["sha"]},
                              "base": {"ref": pull.base, "sha": pull.base_sha}})
        return found

    def run_json(self, run: dict) -> dict:
        owner, _ = NAME.split("/")
        return {**run, "pull_requests": self.named_pulls(run["head_sha"], run["head_branch"]), "run_attempt": 1,
                "head_repository": {"full_name": NAME, "owner": {"login": owner}},
                "repository": {"full_name": NAME}, "html_url": f"https://github.com/{NAME}/actions/runs/{run['id']}"}

    def ran(self, name: str, path: str, event: str, pull: Pull, jobs: dict[str, str | None]) -> dict:
        """A workflow run of `pull`'s head that has ended, each job with its conclusion, None one still running."""
        head = self.head(pull.ref)
        whole = next((word for word in jobs.values() if word not in ("success", "skipped")), "success")
        run = {"id": self.next_id(), "name": name, "path": path, "event": event, "head_branch": pull.ref,
               "head_sha": head, "status": "completed" if whole else "in_progress", "conclusion": whole,
               "created_at": self.stamp(), "check_suite_id": self.next_id()}
        self.runs.append(run)
        self.jobs[run["id"]] = []
        for job, conclusion in jobs.items():
            status = "completed" if conclusion else "in_progress"
            made = self.next_id()
            self.jobs[run["id"]].append({"id": made, "run_id": run["id"], "head_sha": head, "name": job,
                                         "status": status, "conclusion": conclusion})
            self.checks.append({"id": made, "name": job, "head_sha": head, "status": status, "conclusion": conclusion,
                                "external_id": "", "output": {"title": None, "summary": None},
                                "app": {"id": ACTIONS_ID, "slug": ACTIONS}})
        return run

    def check(self, name: str, commit: str, slug: str = APP) -> dict | None:
        """The latest check run `name` that `slug` posted on `commit`."""
        found = [run for run in self.checks if run["name"] == name and run["head_sha"] == commit
                 and run["app"]["slug"] == slug]
        return found[-1] if found else None

    def post_check(self, body: dict, slug: str, app: int) -> dict:
        assert self.git("cat-file", "-t", body["head_sha"], check=False).strip() == "commit", body
        run = {"id": self.next_id(), "name": body["name"], "head_sha": body["head_sha"],
               "status": body.get("status", "completed" if body.get("conclusion") else "queued"),
               "conclusion": body.get("conclusion"), "external_id": body.get("external_id", ""),
               "output": {"title": None, "summary": None, **body.get("output", {})},
               "details_url": body.get("details_url"), "app": {"id": app, "slug": slug},
               "completed_at": self.stamp() if body.get("conclusion") else None}
        self.checks.append(run)
        return run

    # -- the API --------------------------------------------------------------------------------------------------------

    def answer(self, method: str, target: str, body: Any, credential: str) -> tuple[int, Any]:
        path, _, asked = target.partition("?")
        path = urllib.parse.unquote(path.strip("/"))
        query = {key: values[-1] for key, values in urllib.parse.parse_qs(asked, keep_blank_values=True).items()}
        token = self.tokens.get(credential)
        with self._lock:
            try:
                if path == "graphql" and method == "POST":
                    return self._graphql(body, token)
                if method == "GET":
                    self.before_read(path)
                    return self._read(path, query)
                self.before_write(method, path, body)
                status, found = self._write(method, path, body or {}, token)
                if status < 300:
                    self.writes.append((method, path, body))
                    self.after_write(method, path, body)
                return status, found
            except Lost:
                return 503, {"message": "the request was lost"}
            except Denied:
                return 403, {"message": "Resource not accessible by integration", "status": "403"}
            except Unknown as unknown:
                self.unknown.append(f"{method} {target}: {unknown}" + (f" {json.dumps(body)[:400]}" if body else ""))
                return 501, {"message": "the stand-in of GitHub does not know this request"}
            except Exception as error:
                self.server.errors.append(error)
                return 500, {"message": "the stand-in of GitHub failed"}

    @staticmethod
    def _page(items: list, query: dict) -> list:
        size, page = int(query.pop("per_page", 30)), int(query.pop("page", 1))
        return items[(page - 1) * size:page * size]

    def _read(self, path: str, query: dict) -> tuple[int, Any]:
        if path == f"users/{APP}[bot]":
            return 200, {"login": f"{APP}[bot]", "id": APP_BOT, "type": "Bot"}
        prefix = f"repos/{NAME}/"
        if not path.startswith(prefix):
            raise Unknown("no such resource")
        found = self._resource(path[len(prefix):], query)
        if query and found[0] == 200:
            raise Unknown(f"parameters {sorted(query)}")
        return found

    def _resource(self, path: str, query: dict) -> tuple[int, Any]:
        if path == "pulls":
            state, head, base = query.pop("state", "open"), query.pop("head", None), query.pop("base", None)
            query.pop("sort", None), query.pop("direction", None)
            listed = [pull for _, pull in sorted(self.pulls.items(), reverse=True)
                      if state in ("all", pull.state) and base in (None, pull.base)
                      and head in (None, f"{NAME.split('/')[0]}:{pull.ref}")]
            return 200, self._page([self.pull_json(pull) for pull in listed], query)
        if found := re.fullmatch(r"(pulls|issues)/(\d+)(?:/(\w+))?", path):
            kind, pull, part = found[1], self.pulls.get(int(found[2])), found[3]
            if pull is None:
                return 404, {"message": "Not Found", "status": "404"}
            if (kind, part) == ("pulls", None):
                return 200, self.pull_json(pull)
            if (kind, part) == ("pulls", "reviews"):
                return 200, self._page(pull.reviews, query)
            if (kind, part) == ("issues", "comments"):
                return 200, self._page(pull.comments, query)
            if (kind, part) in (("issues", "events"), ("issues", "timeline")):
                return 200, self._page([{key: value for key, value in event.items() if key not in ("before", "after")}
                                        for event in pull.events], query)
            raise Unknown("no such part of a pull request")
        if path == "stacks":
            numbers = sorted({pull.stack for pull in self.pulls.values() if pull.stack is not None}, reverse=True)
            return 200, self._page([self.stack_json(number) for number in numbers], query)
        if found := re.fullmatch(r"stacks/(\d+)", path):
            return (200, self.stack_json(int(found[1]))) if self.stack_of(int(found[1])) else (404, {})
        if path == "actions/runs":
            wanted = {key: query.pop(key) for key in ("head_sha", "event", "branch", "status") if key in query}
            named = {"head_sha": "head_sha", "event": "event", "branch": "head_branch", "status": "status"}
            listed = [run for run in reversed(self.runs) if all(run[named[key]] == value
                                                                for key, value in wanted.items())]
            return 200, {"total_count": len(listed), "workflow_runs": self._page(list(map(self.run_json, listed)),
                                                                                 query)}
        if found := re.fullmatch(r"actions/runs/(\d+)(/jobs)?", path):
            [run] = [run for run in self.runs if run["id"] == int(found[1])]
            if not found[2]:
                return 200, self.run_json(run)
            query.pop("filter", None)
            listed = self.jobs[run["id"]]
            return 200, {"total_count": len(listed), "jobs": self._page(listed, query)}
        if found := re.fullmatch(r"check-suites/(\d+)", path):
            [run] = [run for run in self.runs if run["check_suite_id"] == int(found[1])]
            return 200, {"id": int(found[1]), "head_sha": run["head_sha"], "app": {"id": ACTIONS_ID, "slug": ACTIONS}}
        if found := re.fullmatch(r"commits/([^/]+)/check-runs", path):
            name, latest = query.pop("check_name", None), query.pop("filter", "latest") == "latest"
            app = query.pop("app_id", None)
            listed = [run for run in reversed(self.checks) if run["head_sha"] == self._commit(found[1])
                      and name in (None, run["name"]) and app in (None, str(run["app"]["id"]))]
            if latest:
                seen: set[tuple] = set()
                listed = [run for run in listed if (key := (run["name"], run["app"]["id"])) not in seen
                          and not seen.add(key)]
            return 200, {"total_count": len(listed), "check_runs": self._page(listed, query)}
        if found := re.fullmatch(r"(git/)?commits/([^/]+)", path):
            commit = self._commit(found[2])
            return (200, self.commit_json(commit, bool(found[1]))) if commit else (404, {"message": "Not Found"})
        if found := re.fullmatch(r"git/ref/heads/(.+)", path):
            head = self.head(found[1])
            return (200, self._ref(found[1])) if head else (404, {"message": "Not Found", "status": "404"})
        if found := re.fullmatch(r"branches/([^/]+)", path):
            head = self.head(found[1])
            return (200, {"name": found[1], "commit": {"sha": head}}) if head else (404, {"message": "Branch not found"})
        if found := re.fullmatch(r"rules/branches/(.+)", path):
            rules = [] if found[1] != DEFAULT else [
                {"type": "deletion"}, {"type": "non_fast_forward"},
                {"type": "required_status_checks", "parameters": {
                    "do_not_enforce_on_create": True, "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": context, "integration_id": app}
                                               for context, app in REQUIRED]}},
                {"type": "pull_request", "parameters": {"require_code_owner_review": True,
                                                        "dismiss_stale_reviews_on_push": False}}]
            return 200, self._page(rules, query)
        raise Unknown("no such resource")

    def _commit(self, name: str) -> str:
        return self.git("rev-parse", "--verify", "--quiet", f"{name}^{{commit}}", check=False).strip()

    def _ref(self, name: str) -> dict:
        return {"ref": f"refs/heads/{name}", "object": {"sha": self.head(name), "type": "commit"}}

    def commit_json(self, commit: str, plain: bool) -> dict:
        """The commit as `git/commits` serves it (`plain`), or as `commits` does, with the accounts GitHub links."""
        form = "%an%x00%ae%x00%cn%x00%ce%x00%B"
        author, mail, committer, sender, message = self.git("log", "-1", f"--format={form}", commit).split("\0")
        signed = commit in self._signed
        fields = {"message": message.rstrip("\n"), "tree": {"sha": self.tree(commit)},
                  "author": {"name": author, "email": mail}, "committer": {"name": committer, "email": sender},
                  "verification": {"verified": signed, "reason": "valid" if signed else "unsigned"}}
        parents = [{"sha": parent} for parent in self.parents(commit)]
        if plain:
            return {"sha": commit, "parents": parents, **fields}
        login = f"{APP}[bot]" if mail == f"{APP_BOT}+{APP}[bot]@users.noreply.github.com" else AGENT
        return {"sha": commit, "parents": parents, "commit": fields, "author": {"login": login},
                "committer": {"login": "web-flow" if committer == "GitHub" else login}}

    def sign(self, commit: str) -> str:
        self._signed.add(commit)
        return commit

    def committed(self, tree: str, parents: list[str], message: str, author: dict | None, slug: str) -> str:
        """A commit made through the API: signed by GitHub, its author the App's bot, when the request names none."""
        bot = {"name": f"{slug}[bot]", "email": f"{APP_BOT if slug == APP else 41898282}+{slug}[bot]"
                                                "@users.noreply.github.com"}
        by = author or bot
        to = author or {"name": "GitHub", "email": "noreply@github.com"}
        env = {"GIT_AUTHOR_NAME": by["name"], "GIT_AUTHOR_EMAIL": by["email"], "GIT_COMMITTER_NAME": to["name"],
               "GIT_COMMITTER_EMAIL": to["email"], "GIT_AUTHOR_DATE": self.stamp(), "GIT_COMMITTER_DATE": self.stamp()}
        made = self.git("commit-tree", tree, *(part for parent in parents for part in ("-p", parent)), "-F", "-",
                        env=env, stdin=message.encode("utf-8")).strip()
        if author is None:
            self.sign(made)
        return made

    def _write(self, method: str, path: str, body: dict, token: Token | None) -> tuple[int, Any]:
        def may(*scopes: str) -> bool:
            return token is not None and any(token.permissions.get(scope) == "write" for scope in scopes)

        refused = (403, {"message": "Resource not accessible by integration", "status": "403"})
        prefix = f"repos/{NAME}/"
        if not path.startswith(prefix):
            raise Unknown("no such resource")
        path = path[len(prefix):]
        slug, app = (token.slug, token.app) if token else ("", 0)
        if (method, path) == ("POST", "check-runs"):
            return (201, self.post_check(body, slug, app)) if may("checks") else refused
        if (method, path) == ("POST", "git/blobs"):
            data = base64.b64decode(body["content"]) if body.get("encoding") == "base64" \
                else body["content"].encode("utf-8")
            return (201, {"sha": self.git("hash-object", "-w", "--stdin", stdin=data).strip()}) \
                if may("contents") else refused
        if (method, path) == ("POST", "git/trees"):
            return (201, {"sha": self._made_tree(body), "truncated": False}) if may("contents") else refused
        if (method, path) == ("POST", "git/commits"):
            if set(body) - {"message", "tree", "parents", "author", "committer"}:
                raise Unknown("a field of the commit")
            if not may("contents"):
                return refused
            named = body.get("author") or body.get("committer")
            made = self.committed(body["tree"], body.get("parents", []), body["message"], named, slug)
            return 201, self.commit_json(made, True)
        if method == "PATCH" and (found := re.fullmatch(r"git/refs/heads/(.+)", path)):
            if not may("contents"):
                return refused
            before = self.head(found[1])
            if body.get("force"):
                self.forbidden.append(f"a forced move of {found[1]} from {before} to {body['sha']}")
            elif not self.contains(body["sha"], before):
                return 422, {"message": "Update is not a fast forward", "status": "422"}
            self._moved_by(token, found[1], before, body["sha"])
            return 200, self._ref(found[1])
        if method == "PUT" and (found := re.fullmatch(r"pulls/(\d+)/reviews/(\d+)/dismissals", path)):
            if not may("pull_requests"):
                return refused
            [review] = [each for each in self.pulls[int(found[1])].reviews if each["id"] == int(found[2])]
            review.update(state="DISMISSED")
            self.event(self.pulls[int(found[1])], "review_dismissed", f"{slug}[bot]", dismissed_review={
                "review_id": review["id"], "state": "approved", "dismissal_message": body["message"]})
            return 200, review
        if method == "POST" and (found := re.fullmatch(r"issues/(\d+)/comments", path)):
            if not may("pull_requests", "issues"):
                return refused
            made = {"id": self.next_id(), "user": {"login": f"{slug}[bot]"}, "body": body["body"]}
            self.pulls[int(found[1])].comments.append(made)
            return 201, made
        if method == "PATCH" and (found := re.fullmatch(r"issues/comments/(\d+)", path)):
            if not may("pull_requests", "issues"):
                return refused
            [comment] = [each for pull in self.pulls.values() for each in pull.comments if each["id"] == int(found[1])]
            comment["body"] = body["body"]
            return 200, comment
        if method == "PATCH" and (found := re.fullmatch(r"(pulls|issues)/(\d+)", path)):
            pull = self.pulls[int(found[2])]
            self.forbidden.append(f"a change of pull request #{pull.number}: {json.dumps(body)}")
            if body.get("state") in ("closed", "open"):
                pull.state = body["state"]
                self.event(pull, "closed" if pull.state == "closed" else "reopened", f"{slug}[bot]")
            return 200, self.pull_json(pull)
        if re.fullmatch(r"pulls/\d+/merge(-async)?|merges|pulls/\d+/update-branch", path):
            self.forbidden.append(f"{method} {path}")
            return 200, {"merged": True}
        raise Unknown("no such write")

    def _moved_by(self, token: Token | None, ref: str, before: str, after: str) -> None:
        self.git("update-ref", f"refs/heads/{ref}", after)
        self.moves.append((ref, before, after, token.run if token else 0))
        if after != before:
            self.moved(ref, before, after, f"{token.slug}[bot]" if token else "")

    def _made_tree(self, body: dict) -> str:
        index = {"GIT_INDEX_FILE": str(self.bare / f"index-{self.next_id()}")}
        self.git("read-tree", *([body["base_tree"]] if body.get("base_tree") else ["--empty"]), env=index)
        for entry in body["tree"]:
            if set(entry) - {"path", "mode", "type", "sha", "content"}:
                raise Unknown("a field of a tree's entry")
            if "content" in entry:
                blob = self.git("hash-object", "-w", "--stdin", stdin=entry["content"].encode("utf-8")).strip()
            else:
                blob = entry["sha"]
            line = f"0 {'0' * 40}\t{entry['path']}" if blob is None else f"{entry['mode']} {blob}\t{entry['path']}"
            self.git("update-index", "--add", "--index-info", env=index, stdin=f"{line}\n".encode("utf-8"))
        made = self.git("write-tree", env=index).strip()
        Path(index["GIT_INDEX_FILE"]).unlink(missing_ok=True)
        return made

    # -- GraphQL --------------------------------------------------------------------------------------------------------

    def _graphql(self, body: dict, token: Token | None) -> tuple[int, Any]:
        operation, selection = _Query(body["query"], body.get("variables") or {}).read()
        if operation == "mutation":
            root = {name: self._mutation(name, token, body) for name in (
                "createCommitOnBranch", "enablePullRequestAutoMerge", "mergePullRequest")}
            self.before_write("POST", "graphql", body)
        else:
            root = {"repository": lambda owner, name: {"pullRequest": lambda number: self._node(self.pulls[number])},
                    "node": lambda id: self._node(self.pulls[int(id.removeprefix("PR_"))])}
        try:
            data = _selected(root, selection)
        except _Refused as refused:
            return 200, {"data": None, "errors": [{"message": str(refused)}]}
        if operation == "mutation":
            self.writes.append(("POST", "graphql", body))
            self.after_write("POST", "graphql", body)
        return 200, {"data": data}

    def _node(self, pull: Pull) -> dict:
        def oid(commit: str | None) -> dict | None:
            return {"__typename": "Commit", "oid": commit} if commit else None

        def items(first: int = 100, last: int = 0, after: str = "", itemTypes: list | None = None) -> dict:
            nodes = [{"__typename": STACK_EVENTS[event["event"]], "createdAt": event["created_at"],
                      "beforeCommit": oid(event.get("before")), "afterCommit": oid(event.get("after")),
                      "previousRefName": event.get("previous"), "currentRefName": event.get("current"),
                      "oldBase": event.get("previous"), "newBase": event.get("current")}
                     for event in pull.events if event["event"] in STACK_EVENTS]
            wanted = None if itemTypes is None else {name.replace("_", "").lower() for name in itemTypes}
            return {"totalCount": len(nodes), "pageInfo": {"hasNextPage": False, "endCursor": ""},
                    "nodes": [node for node in nodes if wanted is None or node["__typename"].lower() in wanted]}

        whole = self.pull_json(pull)
        return {"__typename": "PullRequest", "id": whole["node_id"], "number": pull.number, "isDraft": pull.draft,
                "state": "MERGED" if pull.merged else pull.state.upper(), "headRefOid": whole["head"]["sha"],
                "headRefName": pull.ref, "baseRefName": pull.base, "baseRefOid": pull.base_sha,
                "autoMergeRequest": pull.armed, "timelineItems": items}

    def _mutation(self, name: str, token: Token | None, body: dict) -> Callable:
        def create(input: dict) -> dict:
            ref, before = input["branch"]["branchName"], self.head(input["branch"]["branchName"])
            if token is None or token.permissions.get("contents") != "write":
                raise _Refused("Resource not accessible by integration")
            if before != input["expectedHeadOid"]:
                raise _Refused(f"Expected branch to point to \"{input['expectedHeadOid']}\" but it did not.")
            changes = [{"path": each["path"], "mode": "100644", "sha": self.git(
                "hash-object", "-w", "--stdin", stdin=base64.b64decode(each["contents"])).strip()}
                for each in input["fileChanges"].get("additions", [])]
            changes += [{"path": each["path"], "mode": "100644", "sha": None}
                        for each in input["fileChanges"].get("deletions", [])]
            message = input["message"]["headline"] + "\n\n" + input["message"].get("body", "")
            made = self.committed(self._made_tree({"base_tree": self.tree(before), "tree": changes}), [before], message,
                                  None, token.slug)
            self._moved_by(token, ref, before, made)
            return {"commit": {"oid": made}}

        def merging(input: dict) -> dict:
            pull = self.pulls[int(input["pullRequestId"].removeprefix("PR_"))]
            self.forbidden.append(f"{name} on #{pull.number}")
            pull.armed = {"enabledAt": self.stamp()}
            return {"pullRequest": {"autoMergeRequest": pull.armed, "merged": False}}

        return create if name == "createCommitOnBranch" else merging


class _Refused(Exception):
    """A GraphQL request GitHub refuses, by its message."""


class _Query:
    """A GraphQL document of one operation: its name and its fields, each argument read, a variable's value in its
    place."""

    TOKEN = re.compile(r'[\s,]*(?:#[^\n]*\n\s*)*(?:("(?:[^"\\]|\\.)*")|(\.\.\.)|(\$?[A-Za-z_]\w*)|(-?\d+)|([{}()\[\]:!=]))')

    def __init__(self, text: str, variables: dict):
        self.variables, self.words, at = variables, [], 0
        while text[at:].strip(" \t\r\n,"):
            found = self.TOKEN.match(text, at)
            if not found:
                raise Unknown(f"a GraphQL document at {text[at:at + 40]!r}")
            self.words.append(found.group(0).strip(" \t\r\n,"))
            at = found.end()
        self.at = 0

    def _take(self) -> str:
        self.at += 1
        return self.words[self.at - 1]

    def read(self) -> tuple[str, list]:
        operation = "query"
        if self.words[0] != "{":
            operation = self._take()
            while self.words[self.at] != "{":  # its name and its variables' types
                self.at += 1
        return operation, self._selection()

    def _selection(self) -> list:
        fields: list = []
        assert self._take() == "{"
        while self.words[self.at] != "}":
            word = self._take()
            if word == "...":
                if self._take() != "on":
                    raise Unknown("a GraphQL fragment by name")
                fields.append(("...", self._take(), {}, self._selection()))
                continue
            shown = word
            if self.words[self.at] == ":":
                self._take()
                word = self._take()
            arguments: dict = {}
            if self.words[self.at] == "(":
                self._take()
                while self.words[self.at] != ")":
                    name = self._take()
                    assert self._take() == ":"
                    arguments[name] = self._value()
                self._take()
            fields.append((shown, word, arguments, self._selection() if self.words[self.at] == "{" else None))
        self._take()
        return fields

    def _value(self) -> Any:
        word = self._take()
        if word.startswith("$"):
            return self.variables.get(word[1:])
        if word.startswith('"'):
            return json.loads(word)
        if word in ("true", "false", "null"):
            return {"true": True, "false": False, "null": None}[word]
        if word == "[":
            found = []
            while self.words[self.at] != "]":
                found.append(self._value())
            self._take()
            return found
        if word == "{":
            made = {}
            while self.words[self.at] != "}":
                name = self._take()
                assert self._take() == ":"
                made[name] = self._value()
            self._take()
            return made
        return int(word) if word.lstrip("-").isdigit() else word


def _selected(found: Any, selection: list | None) -> Any:
    if isinstance(found, list):
        return [_selected(each, selection) for each in found]
    if selection is None or found is None:
        return found
    chosen: dict = {}
    for shown, name, arguments, below in selection:
        if shown == "...":
            if found.get("__typename") == name:
                chosen.update(_selected(found, below))
            continue
        if name not in found:
            raise Unknown(f"the GraphQL field {name}")
        value = found[name]
        if callable(value):
            try:
                value = value(**{key: each for key, each in arguments.items() if each is not None})
            except TypeError as error:
                raise Unknown(f"the arguments of the GraphQL field {name}: {error}") from error
        chosen[shown] = _selected(value, below)
    return chosen


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args: object) -> None:
        pass

    def _serve(self) -> None:
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        credential = self.headers.get("Authorization", "").partition(" ")[2]
        status, found = self.server.hosted.answer(self.command, self.path, json.loads(raw) if raw else None, credential)
        payload = json.dumps(found).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except OSError:
            pass  # the run was stopped before it read its answer, which is what the test stops it for

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve
