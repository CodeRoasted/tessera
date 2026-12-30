"""What the scheduled Linux, Windows and macOS runs tell (.github/workflows/nightly.yml, ci/nightly.py) and the release that
waits for them: the workflows' own steps, run under bash against a stand-in of `gh` that holds the runs, their artifacts
and the issues of one repository, and keeps what a person would read there."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from support.actions import loaded
from support.expressions import condition, filled
from support.world import REPO, command_shim, path_first, run_bounded, write_lf

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="these workflows run on ubuntu alone")]

GH = r'''import json, os, pathlib, re, sys, urllib.parse
root = pathlib.Path(os.environ["STAND_IN"])
state = json.loads((root / "state.json").read_text("utf-8"))
argv = sys.argv[1:]
if state["down"]:
    sys.exit("HTTP 503")
def runs():
    return {str(run["id"]): run for found in state["runs"].values() for run in found}
if argv[:2] == ["run", "download"]:
    named = dict(zip(argv[3::2], argv[4::2]))
    assert named["--repo"] == "o/r" and named["--pattern"] == "ran-*", argv
    for name, text in runs()[argv[2]]["artifacts"].items():
        folder = pathlib.Path(named["--dir"], name)
        folder.mkdir()
        (folder / ("part-" + name.rpartition("-")[2] + ".tsv")).write_text(text, "utf-8")
    sys.exit()
assert argv[0] == "api", argv
if argv[1] == "graphql":
    assert argv[2:] == ["--input", "-"], argv
    asked = json.load(sys.stdin)
    assert "closeIssue(input: {issueId: $id, stateReason: COMPLETED})" in asked["query"], asked
    [closed] = [issue for issue in state["issues"] if issue["node_id"] == asked["variables"]["id"]]
    closed.update(state="closed", state_reason="completed")
    state["writes"] += 1
    (root / "state.json").write_text(json.dumps(state), "utf-8")
    sys.exit()
method = argv[2] if argv[1] == "--method" else "GET"
path, _, query = (argv[3] if argv[1] == "--method" else argv[1]).removeprefix("repos/o/r/").partition("?")
query = dict(urllib.parse.parse_qsl(query))
if method != "GET":
    assert argv[4:] == ["--input", "-"], argv
    body = json.load(sys.stdin)
    if method == "POST":
        assert path == "issues", path
        number = 400 + len(state["issues"])
        answer = {"number": number, "node_id": f"I_{number}", "state": "open", "user": {"login": "github-actions[bot]"},
                  "html_url": f"https://github.com/o/r/issues/{number}", **body}
        state["issues"].append(answer)
    else:
        [answer] = [issue for issue in state["issues"] if path == f"issues/{issue['number']}"]
        answer.update(body)
    state["writes"] += 1
    (root / "state.json").write_text(json.dumps(state), "utf-8")
elif found := re.fullmatch(r"actions/workflows/([\w-]+)\.yml/runs", path):
    asked = {"branch": "head_branch", "head_sha": "head_sha", "event": "event"}
    assert set(query) - {"per_page"} <= set(asked), query
    answer = {"workflow_runs": [run for run in state["runs"].get(found[1], []) if all(
        run[asked[name]] == value for name, value in query.items() if name in asked)][:int(query["per_page"])]}
elif found := re.fullmatch(r"actions/runs/(\d+)/artifacts", path):
    answer = {"artifacts": [{"name": name, "expired": False} for name in runs()[found[1]]["artifacts"]]}
elif found := re.fullmatch(r"actions/runs/(\d+)/jobs", path):
    answer = {"jobs": runs()[found[1]]["jobs"]}
else:
    assert path == "issues" and query["state"] == "open", (path, query)
    answer = [issue for issue in state["issues"] if issue["state"] == "open"
              and issue["user"]["login"] == query["creator"]]
print(json.dumps(answer))
'''
NAME = "tests.system.test_a"
COMMIT = "c0" * 20
"""The head of the release pull request."""
LEGS = {"linux": "tests", "macos": "tests-macos", "windows": "tests-windows"}
GATES = {"gates": {"outputs": {"head": COMMIT, "ref": "release-7"}}}


def step_of(workflow: str, job: str, script: str) -> tuple[dict, dict]:
    found = loaded((REPO / f".github/workflows/{workflow}.yml").read_text("utf-8"))["jobs"][job]
    [step] = [step for step in found["steps"] if "ci/nightly.py" in step.get("run", "")]
    assert script in step["run"], step
    return found, step


def title_of(leg: str, event: str = "schedule", **inputs: str) -> str:
    """What GitHub calls a run of `leg`: the workflow's own `run-name`, in the title and in `workflow_run.name` alike."""
    workflow = loaded((REPO / f".github/workflows/{LEGS[leg]}.yml").read_text("utf-8"))
    asked = {name: each["default"] for name, each in workflow["on"]["workflow_dispatch"]["inputs"].items()} | inputs
    return filled(workflow["run-name"], {"inputs": asked if event == "workflow_dispatch" else {},
                                         "github": {"event_name": event}})


class Repository:
    """The stand-in, and what starts on it."""

    def __init__(self, world, root: Path):
        self.world, self.root = world, root
        self.shim = command_shim(root / "shim", "gh", GH).parent
        self.state = {"runs": {}, "issues": [], "writes": 0, "down": False}
        self.write()

    def write(self) -> None:
        write_lf(self.root / "state.json", json.dumps(self.state))

    def ran(self, conclusion: str | None, *failed: str, leg: str = "macos", hours: float = 1, branch: str = "main",
            silent: bool = False, event: str = "schedule", title: str = "", sha: str = "",
            attempt: int = 1, fork: str = "") -> dict:
        """A run of `leg` that ended, or goes when `conclusion` is None, `hours` ago, its part 1 with the `failed` cases of `NAME`, or with no list."""
        found = self.state["runs"].setdefault(LEGS[leg], [])
        number = 100 + sum(map(len, self.state["runs"].values()))
        part = "part" if leg == "linux" else f"{leg} part"
        rows = [f"{NAME}\ttest_fine\tpassed\t0.1\n", *(f"{NAME}\t{name}\tfailure\t0.1\n" for name in failed)]
        run = {"id": number, "event": event, "conclusion": conclusion, "head_branch": branch,
               "display_title": title or title_of(leg), "head_sha": sha or f"{number:040x}", "run_attempt": attempt,
               "status": "completed" if conclusion else "in_progress", "head_repository": {"full_name": fork or "o/r"},
               "created_at": f"{datetime.now(timezone.utc) - timedelta(hours=hours):%Y-%m-%dT%H:%M:%SZ}",
               "html_url": f"https://github.com/o/r/actions/runs/{number}",
               "jobs": [{"name": f"{part} 1", "conclusion": conclusion}, {"name": leg, "conclusion": conclusion}],
               "artifacts": {} if silent else {f"ran-{part.replace(' ', '-')}-1": "".join(rows)}}
        found.insert(0, run)
        self.write()
        return run

    def step(self, step: dict, event: dict) -> tuple[int, str]:
        github = {"token": "t", "repository": "o/r", "ref": "refs/heads/main",
                  "ref_name": "v0.1.0.dev7",
                  "event": {**event, "repository": {"default_branch": "main"}}}
        env = {**self.world.env, "PATH": path_first(self.shim, self.world.env["PATH"]), "STAND_IN": str(self.root),
               **{name: filled(value, {"github": github, "steps": GATES}) for name, value in step["env"].items()}}
        done = run_bounded(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], cwd=REPO, env=env,
                           capture_output=True, encoding="utf-8")
        self.state = json.loads((self.root / "state.json").read_text("utf-8"))
        return done.returncode, done.stdout + done.stderr

    def tell(self, run: dict) -> str:
        """`nightly` started by the completion of `run`, the systems with no run yet long green; "" when its job does not
        start."""
        for leg in LEGS:
            if not self.state["runs"].get(LEGS[leg]):
                self.ran("success", leg=leg, hours=1000)
        event = {"workflow_run": {"name": run["display_title"], "head_branch": run["head_branch"], "event": run["event"]}}
        job, step = step_of("nightly", "tell", "tell")
        contexts = {"github": {"ref": "refs/heads/main", "event": {**event, "repository": {"default_branch": "main"}}}}
        if not condition(job["if"], contexts, {"success": lambda: True}):
            return ""
        code, said = self.step(step, event)
        assert code == 0, said
        return said

    def release(self) -> tuple[int, str]:
        """The release's own step, after the one that proved `COMMIT`, the tip of `release-7`, to be its code."""
        return self.step(step_of("release", "check", "release")[1], {})

    def open(self) -> list[dict]:
        return [issue for issue in self.state["issues"] if issue["state"] == "open"]


@pytest.fixture
def repository(world, tmp_path) -> Repository:
    return Repository(world, tmp_path)


def test_a_red_run_opens_one_issue_that_says_since_when_how_many_and_which(repository):
    green = repository.ran("success", hours=20)
    first = repository.ran("failure", "test_old", hours=10)
    last = repository.ran("failure", "test_old", "test_new[1]", "test_new[2]")
    repository.tell(last)
    [issue] = repository.open()
    assert issue["title"] == f"macOS is red on main since {first['created_at'][:10]}: 3 tests"
    body = issue["body"]
    for run in (green, first, last):
        assert run["html_url"] in body and run["head_sha"][:8] in body, body
    assert f"/compare/{green['head_sha']}...{first['head_sha']}" in body
    new, old = body.split("**2 tests new since the run before:**")[1].split("**1 test red in the run before too:**")
    assert "- `tests/system/test_a.py::test_new` (2 cases)\n" in new and "test_old" not in new, body
    assert "- `tests/system/test_a.py::test_old`\n" in old and "test_new" not in old and "test_fine" not in body, body


def test_the_next_red_run_edits_the_issue_and_a_green_one_closes_it_and_the_next_red_opens_another(repository):
    repository.tell(repository.ran("failure", "test_one", hours=4))
    second = repository.ran("failure", "test_two", hours=3)
    repository.tell(second)
    [issue] = repository.open()
    assert "2 runs in a row" in issue["body"] and "**1 test new since the run before:**" in issue["body"], issue["body"]
    repository.tell(second)
    assert repository.open() == [issue], "the same run told twice changes nothing"
    green = repository.ran("success", hours=2)
    repository.tell(green)
    [closed] = repository.state["issues"]
    assert (closed["state"], closed["state_reason"]) == ("closed", "completed") and green["html_url"] in closed["body"]
    writes = repository.state["writes"]
    repository.tell(green)
    assert repository.state["writes"] == writes, "a green system writes nothing"
    repository.tell(repository.ran("failure", "test_one"))
    assert len(repository.state["issues"]) == 2 and len(repository.open()) == 1


def test_a_run_red_by_the_hundred_names_the_files_of_its_tests(repository):
    repository.tell(repository.ran("failure", *(f"test_{n}" for n in range(300))))
    [issue] = repository.open()
    assert "**300 tests failed:**\n- `tests/system/test_a.py`: 300 tests\n" in issue["body"], issue["body"]


def test_each_system_has_its_issue(repository):
    repository.tell(repository.ran("failure", "test_one"))
    repository.tell(repository.ran("failure", "test_one", leg="windows"))
    repository.tell(repository.ran("failure", "test_one", leg="linux"))
    assert [issue["title"].split()[0] for issue in repository.open()] == ["macOS", "Windows", "Linux"]
    repository.tell(repository.ran("success", hours=0))
    assert [issue["title"].split()[0] for issue in repository.open()] == ["Windows", "Linux"]


def test_any_run_that_ends_tells_what_an_earlier_one_did_not(repository):
    """A `tell` that was lost, or refused, as each was from 2026-12-25 to 30."""
    repository.tell(repository.ran("failure", "test_one", hours=9))
    repository.ran("success", hours=6)
    repository.ran("failure", "test_two", leg="windows", hours=5)
    repository.tell(repository.ran("success", leg="linux"))
    assert [issue["title"].split()[0] for issue in repository.open()] == ["Windows"]


def test_only_a_run_whose_processes_all_start_for_real_judges_the_night_of_linux(repository):
    """A pull request and a push to the Default branch fork them, and so does a dispatch by default."""
    red = repository.ran("failure", "test_one", leg="linux", hours=5)
    assert "gh workflow run tests --ref main -f starts=real\n" in (repository.tell(red), repository.open())[1][0]["body"]
    forked = title_of("linux", "workflow_dispatch")
    repository.tell(repository.ran("success", leg="linux", event="workflow_dispatch", title=forked, hours=4))
    assert len(repository.open()) == 1
    for event in ("push", "pull_request"):
        assert title_of("linux", event) == "", "the title stays the commit's or the pull request's"
        assert repository.tell(repository.ran("success", leg="linux", event=event, hours=3)) == "", "the job does not start"
    real = title_of("linux", "workflow_dispatch", starts="real")
    repository.tell(repository.ran("success", leg="linux", event="workflow_dispatch", title=real))
    assert not repository.open()


def test_a_night_stopped_by_its_preflight_names_it(repository):
    red = repository.ran("failure", leg="linux", silent=True)
    red["jobs"] = [{"name": "preflight 1/2", "conclusion": "failure"}, {"name": "part 1", "conclusion": "skipped"},
                   {"name": "linux", "conclusion": "failure"}]
    repository.write()
    repository.tell(red)
    assert "Red with no list of tests: `preflight 1/2`. Read the run." in repository.open()[0]["body"]


def test_nothing_a_test_is_named_can_mention_or_command_in_the_issue(repository):
    """The parameters of a test are free text, and so is the file a part uploads."""
    repository.tell(repository.ran("failure", "test_a[@coderoast-dev]", "test_a[\n/mnemosyne]".replace("\n", " "),
                                   "test_b`@coderoast-dev", "<!-- x -->"))
    [issue] = repository.open()
    assert "4 tests" in issue["title"] and "- `tests/system/test_a.py::test_a` (2 cases)" in issue["body"]
    assert "- and 2 tests whose name is not shown here" in issue["body"], issue["body"]
    assert not any(text in issue["body"] for text in ("@", "/mnemosyne", "<!-- x")), issue["body"]


def test_a_part_that_left_no_list_is_named_and_what_is_new_is_then_not_claimed(repository):
    """`cancelled` is how GitHub ends a run whose part reached its job's limit."""
    repository.tell(repository.ran("cancelled", silent=True, hours=3))
    [issue] = repository.open()
    assert "no test named" in issue["title"] and "Red with no list of tests: `macos part 1`" in issue["body"], issue
    repository.tell(repository.ran("failure", "test_one"))
    [issue] = repository.open()
    assert "which are new is not known" in issue["body"].replace("\n", " "), issue["body"]


def test_an_issue_that_another_account_wrote_is_never_edited(repository):
    planted = {"number": 7, "node_id": "I_7", "state": "open", "title": "mine", "body": "<!-- nightly: tests-macos -->\n",
               "user": {"login": "somebody"}, "html_url": ""}
    repository.state["issues"].append(dict(planted))
    repository.write()
    repository.tell(repository.ran("failure", "test_one"))
    assert planted in repository.state["issues"] and len(repository.state["issues"]) == 2


def test_only_a_whole_run_of_the_default_branch_counts(repository):
    repository.tell(repository.ran("failure", "test_one", hours=5))
    assert repository.tell(repository.ran("success", branch="lane", hours=4)) == "", "the job does not start"
    repository.tell(repository.ran("success", event="workflow_dispatch", title="tests-macos: slow, Python 3.12", hours=3))
    assert len(repository.open()) == 1, "the slow part alone proves nothing"
    repository.tell(repository.ran("success", event="workflow_dispatch", title="tests-macos: all, Python 3.12"))
    assert not repository.open()


OTHER = "0d" * 20


def others(repository, conclusion: str | None = "success", **more) -> dict:
    """Linux and Windows green on the tagged commit, and macOS as told."""
    repository.ran("success", leg="linux", sha=COMMIT, event="workflow_dispatch",
                   title=title_of("linux", "workflow_dispatch", starts="real"))
    repository.ran("success", leg="windows", sha=COMMIT)
    return repository.ran(conclusion, **{"sha": COMMIT, **more})


def refused(repository, *words: str) -> None:
    code, said = repository.release()
    assert code == 1 and all(f"{system} is green on c0c0c0c0" in said for system in ("Linux", "Windows")), said
    assert "nothing is published\n  next: " in said, said
    assert all(word in said for word in words), said


def test_a_release_passes_on_a_green_whole_run_of_each_system_on_its_own_commit_however_old(repository):
    others(repository, hours=900)
    code, said = repository.release()
    assert code == 0 and "macOS is green on c0c0c0c0" in said and "::error" not in said, said


@pytest.mark.parametrize("event, inputs, fork", [("pull_request", {}, ""), ("push", {}, ""), ("workflow_dispatch", {}, ""),
                                                 ("workflow_dispatch", {"starts": "real", "marks": "slow"}, ""),
                                                 ("workflow_dispatch", {"starts": "real", "python": "3.13"}, ""),
                                                 ("workflow_dispatch", {"starts": "real"}, "f/r")])
def test_no_run_of_linux_but_a_whole_one_with_real_starts_releases_a_commit(repository, event, inputs, fork):
    """The release pull request's own run is green on the same commit, and its processes were forked."""
    for leg in ("windows", "macos"):
        repository.ran("success", leg=leg, sha=COMMIT)
    title = title_of("linux", event, **inputs) or "Release 0.1.0.dev7"
    repository.ran("success", leg="linux", sha=COMMIT, event=event, title=title, fork=fork)
    code, said = repository.release()
    assert code == 1 and "Linux has no whole run on c0c0c0c0" in said, said
    assert "next: start it with `gh workflow run tests --ref release-7 -f starts=real`" in said, said
    red = repository.ran("failure", "test_one", leg="linux", sha=COMMIT, event="workflow_dispatch", hours=0.5,
                         title=title_of("linux", "workflow_dispatch", starts="real"))
    code, said = repository.release()
    assert code == 1 and f"Linux is red on c0c0c0c0, the head of the release: {red['html_url']}" in said, said
    repository.ran("success", leg="linux", sha=COMMIT, event="workflow_dispatch", hours=0,
                   title=title_of("linux", "workflow_dispatch", starts="real"))
    assert repository.release()[0] == 0


def test_a_repair_that_landed_after_the_tagged_commit_does_not_release_it(repository):
    red = others(repository, "failure", hours=3)
    repository.ran("success", sha=OTHER)
    refused(repository, "macOS is red on c0c0c0c0", red["html_url"], "cut a new release")
    repository.state["runs"]["tests-macos"].pop()
    repository.write()
    refused(repository, "macOS has no whole run on c0c0c0c0", "gh workflow run tests-macos --ref release-7")


@pytest.mark.parametrize("attempt", [1, 2])
def test_a_run_that_still_goes_or_goes_again_hides_nothing_behind_an_older_green_one(repository, attempt):
    repository.ran("success", sha=COMMIT, hours=9)
    others(repository, None, attempt=attempt)
    refused(repository, "macOS still runs on c0c0c0c0", "next: wait")


@pytest.mark.parametrize("conclusion, words", [
    ("cancelled", "was cancelled"), ("timed_out", "is red"), ("skipped", "is red"), ("startup_failure", "is red")])
def test_a_newest_run_that_is_no_success_refuses_over_an_older_green_one(repository, conclusion, words):
    repository.ran("success", sha=COMMIT, hours=9)
    others(repository, conclusion)
    refused(repository, words)


def test_a_partial_run_of_the_commit_neither_releases_it_nor_hides_the_whole_one(repository):
    slow = {"event": "workflow_dispatch", "title": "tests-macos: slow, Python 3.12"}
    others(repository, **slow)
    refused(repository, "has no whole run")
    repository.ran("success", sha=COMMIT, event="workflow_dispatch", title="tests-macos: all, Python 3.12", hours=5)
    assert repository.release()[0] == 0


def test_a_ref_named_as_the_default_branch_stands_for_no_commit(repository):
    others(repository, sha=OTHER, event="workflow_dispatch", title="tests-macos: all, Python 3.12")
    refused(repository, "has no whole run")


def test_a_forks_runs_neither_release_a_commit_nor_hide_its_run_nor_a_red_night(repository):
    red = others(repository, "failure", hours=3)
    for n in range(100):
        repository.ran("success", sha=COMMIT, event="pull_request", title="tests-macos: all, Python 3.12", hours=n / 100,
                       fork="f/r")
    refused(repository, "macOS is red")
    repository.tell(red)
    assert len(repository.open()) == 1
    repository.ran("success", sha=COMMIT, fork="f/r", hours=0)
    refused(repository, "macOS is red")


def test_a_red_night_that_runs_again_is_not_told_green(repository):
    green = repository.ran("success", hours=9)
    repository.tell(repository.ran("failure", "test_one", hours=5))
    repository.state["runs"]["tests-macos"][0].update(status="in_progress", conclusion=None, run_attempt=2)
    repository.write()
    assert "runs again" in repository.tell(green) and len(repository.open()) == 1


def test_a_release_refuses_when_github_does_not_answer(repository):
    others(repository)
    repository.state["down"] = True
    repository.write()
    code, said = repository.release()
    assert code == 1 and "GitHub did not answer" in said, said


def test_telling_of_no_run_fails(repository):
    job, step = step_of("nightly", "tell", "tell")
    repository.ran("failure", "test_one", leg="windows")
    code, said = repository.step(step, {"workflow_run": {"head_branch": "main", "event": "schedule"}})
    assert code == 1 and "tests-macos has no whole run on main" in said, said
    assert [issue["title"].split()[0] for issue in repository.open()] == ["Windows"], "the others are told"


def test_the_release_asks_of_the_very_head_that_its_step_before_compared_with_the_tagged_commit():
    steps = loaded((REPO / ".github/workflows/release.yml").read_text("utf-8"))["jobs"]["check"]["steps"]
    [at] = [n for n, step in enumerate(steps) if step.get("id") == "gates"]
    gates, asked = steps[at], steps[at + 1]
    assert asked["env"]["HEAD"] == "${{ steps.gates.outputs.head }}" and "if" not in asked, asked
    written = gates["run"].index('echo "head=$head" >> "$GITHUB_OUTPUT"')
    for proof in ('!= "$head $commit"', '"$changed" != pyproject.toml', '"$verdict" != success'):
        assert gates["run"].index(proof) < written, proof


def test_the_legs_give_what_the_issue_reads_and_hold_no_right_to_write():
    """The names, the `run-name` and the artifacts that ci/nightly.py reads; a red part leaves its list; and each part
    gives itself its limit, in words (which parts, and the limit's length: tests/harness/test_shards.py)."""
    nightly = loaded((REPO / ".github/workflows/nightly.yml").read_text("utf-8"))
    assert set(nightly["on"]) == {"workflow_run"} and nightly["permissions"] == {}, nightly
    assert sorted(nightly["on"]["workflow_run"]["workflows"]) == sorted(LEGS.values())
    assert nightly["jobs"]["tell"]["permissions"] == {"actions": "read", "contents": "read", "issues": "write"}
    for leg, name in LEGS.items():
        workflow = loaded((REPO / f".github/workflows/{name}.yml").read_text("utf-8"))
        assert workflow["name"] == name and workflow["permissions"] == {"contents": "read"}
        starts = ", real starts" if leg == "linux" else ""
        assert title_of(leg) == f"{name}: all, Python 3.12{starts}"
        assert f"{name}: slow, Python 3.13" in title_of(leg, "workflow_dispatch", marks="slow", python="3.13")
        part = "part" if leg == "linux" else f"{leg}-part"
        job = workflow["jobs"][part]
        assert job["name"] == f"{part.replace('-', ' ')} ${{{{ matrix.part }}}}", job["name"]
        [pytest_step] = [step for step in job["steps"] if step.get("id") == "pytest"]
        assert pytest_step["run"].count('--limit "$PART_SECONDS"') == 2, "the slices and the slow parts"
        record, upload = job["steps"][-2:]
        assert "tests_ran.py record" in record["run"] and upload["with"]["name"] == f"ran-{part}-${{{{ matrix.part }}}}"
        assert upload["with"]["retention-days"] == 7
        for step in (record, upload):
            assert step["if"] == "${{ !cancelled() && steps.pytest.outcome != 'skipped' }}", step
