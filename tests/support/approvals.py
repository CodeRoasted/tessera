"""The stage of the tests of the owner's approval (`tests/system/test_validator.py`): a repository on the stand-in of
GitHub (`support.hosted`) whose `main` holds this tree's workflows, `ci/` and owners' file, and whose branches draft
Entries with this tree's `tessr`; its pull requests, what a lane pushes to them, what the owner presses, and what each
then shows.

The build of `tessr` the workflows pin is this tree's, committed first in `main`'s history: `TESSR_COMMIT` is
rewritten to that commit, the one change made to a workflow."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from support.actions import Actions, Ran, identity_step
from support.hosted import ACTIONS, ACTIONS_ID, APP, APP_ID, DEFAULT, NAME, OWNER, Hosted, Pull
from support.world import REPO, World, package_copy, write_lf, write_sitecustomize

DECISIONS = "refs/tessera/alloc/decisions"
DRAFT = re.compile(r"DEC-draft-[0-9a-f]+-\d+")
CONFIGURATION = """
[project]
name = "staged"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[registries.tasks]
prefix = "ITEM"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
TASK = "## ITEM-2 — Second\n\nDo the second thing.\n\n"
TASKS = "# Tasks\n\n## ITEM-1 — First\n\nDo it.\n\n" + TASK + "## ITEM-3 — Third\n\nAnd this.\n"
WIDE = "".join(f"line {number}\n" for number in range(40))
LAYERS = ("one", "two", "three")
"""Three branches, each cut from the one before and minting one decision: each edits the line of the layer below's
decision that names its own draft, so the numbers written below change a line the layer above changed too."""
PLAIN = ("plain-one", "plain-two", "plain-three")
"""Three branches, each cut from the one before, that draft nothing."""


def built(world: World, name: str) -> Path:
    from tessr.config.config import SCHEMA_VERSION

    bare, seed = world.bare(name), world.repo("seed")
    world.git(seed, "config", "user.name", "Claudia")
    world.git(seed, "config", "user.email", "agents@coderoast.fr")
    world.git(seed, "remote", "add", "origin", str(bare))
    write_sitecustomize(package_copy(seed))
    pinned = world.commit_all(seed, "The build of tessr the workflows pin")
    shutil.rmtree(seed / "src")
    (seed / "pyproject.toml").unlink()
    for path in [*sorted((REPO / ".github/workflows").glob("*.yml")), REPO / ".github/CODEOWNERS", REPO / "action.yml",
                 *sorted((REPO / "ci").glob("*.*"))]:
        text = re.sub(r"TESSR_COMMIT: [0-9a-f]{40}", f"TESSR_COMMIT: {pinned}", path.read_text("utf-8"))
        target = seed / path.relative_to(REPO)
        target.parent.mkdir(parents=True, exist_ok=True)
        write_lf(target, text)
    (seed / "docs/decisions").mkdir(parents=True)
    write_lf(seed / "docs/decisions/DEC-1.md", "# DEC-1 — The first\n\nBody.\n")
    write_lf(seed / "docs/tasks.md", TASKS)
    write_lf(seed / "wide.txt", WIDE)
    world.write_config(seed, f"schema = {SCHEMA_VERSION}\n" + CONFIGURATION)
    world.commit_all(seed, "The repository")
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, bare)
    converged = world.tessr(seed, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    configuration = seed / ".tessera/registries.toml"
    write_lf(configuration, configuration.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    world.commit_all(seed, "Every branch drafts")
    world.git(seed, "push", "-q", "origin", "main")
    below = ""
    for number, branch in enumerate(LAYERS):
        world.git(seed, "switch", "-q", "-c", branch)
        if below:
            path = seed / below
            write_lf(path, path.read_text("utf-8").replace("Said by", f"Said again on {branch} by"))
        below = minted(world, seed, f"Decision {branch}", edited="\nSaid by {id}.\n")
        write_lf(seed / "wide.txt", (seed / "wide.txt").read_text("utf-8").replace(
            f"line {5 + 10 * number}\n", f"line {5 + 10 * number} of {branch}\n"))
        world.commit_all(seed, f"Layer {branch}")
    world.git(seed, "switch", "-q", DEFAULT)
    for number, branch in enumerate(PLAIN):
        world.git(seed, "switch", "-q", "-c", branch)
        write_lf(seed / "wide.txt", (seed / "wide.txt").read_text("utf-8").replace(
            f"line {5 + 10 * number}\n", f"line {5 + 10 * number} of {branch}\n"))
        world.commit_all(seed, f"Layer {branch}")
    world.git(seed, "push", "-q", "origin", *LAYERS, *PLAIN)
    return bare


def minted(world: World, clone: Path, title: str, edited: str = "") -> str:
    """The path of the decision `title`, drafted in `clone`; `edited` added to it, `{id}` its Provisional id."""
    answer = world.tessr(clone, "mint", "decisions", title, "--json")
    assert answer.code == 0, answer.out + answer.err
    entry = answer.json()
    assert DRAFT.fullmatch(entry["id"]), entry
    path = clone / entry["path"]
    write_lf(path, path.read_text("utf-8") + edited.format(id=entry["id"]))
    return entry["path"]


class Stage:
    def __init__(self, world: World):
        self.world = world
        self.bare = world.from_template("origin.git", "approvals", built)
        configuration = world.root / "home/.gitconfig"
        write_lf(configuration, configuration.read_text("utf-8")
                 + f"[url \"{self.bare.as_uri()}\"]\n\tinsteadOf = https://github.com/{NAME}\n")
        self.hosted = Hosted(world, self.bare)
        self.actions = Actions(self.hosted, world.root)
        self.actions.outcome = self.outcome
        self.failing: dict[tuple[int, str], str | None] = {}
        """The conclusion of a required job on a pull request, when it is another than its head earns; None: running."""
        self.reading = False
        self._lane: Path | None = None

    # -- the lane -------------------------------------------------------------------------------------------------------

    @property
    def lane(self) -> Path:
        if self._lane is None:
            self._lane = self.world.root / "lane"
            self.world.git(self.world.root, "clone", "-q", f"https://github.com/{NAME}", str(self._lane))
            self.world.git(self._lane, "config", "user.name", "Claudia")
            self.world.git(self._lane, "config", "user.email", "agents@coderoast.fr")
            self.world.clones.append(self._lane)
        return self._lane

    def on(self, branch: str) -> Path:
        """The lane's clone, on `branch` as the repository holds it."""
        self.world.git(self.lane, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*")
        self.world.git(self.lane, "switch", "-q", "-C", branch, f"origin/{branch}")
        return self.lane

    def commit(self, message: str = "A lane's commit") -> str:
        self.world.git(self.lane, "add", "-A")
        return self.commit_as(message)

    def commit_as(self, message: str, *more: str) -> str:
        """The lane's commit of what is staged, past the hooks: what a hook refuses is another test's matter."""
        self.world.git(self.lane, "commit", "-q", "--no-verify", "--allow-empty", "-m", message, *more)
        return self.world.git(self.lane, "rev-parse", "HEAD")

    def push(self, branch: str, commit: str = "HEAD", force: bool = False) -> str:
        before = self.hosted.head(branch)
        self.world.git(self.lane, "push", "-q", "--no-verify", *(["--force"] if force else []), "origin",
                       f"{commit}:refs/heads/{branch}")
        after = self.hosted.head(branch)
        self.hosted.tick()
        if before and before != after:
            self.hosted.moved(branch, before, after, "coderoast-agents")
        return after

    def edit(self, branch: str, line: int, text: str, message: str = "A lane's change") -> str:
        """One line of `wide.txt` changed on `branch`, committed and pushed."""
        path = self.on(branch) / "wide.txt"
        lines = path.read_text("utf-8").splitlines(keepends=True)
        lines[line] = text + "\n"
        write_lf(path, "".join(lines))
        self.commit(message)
        return self.push(branch)

    def merge(self, branch: str, other: str) -> str:
        """`other`, a branch or a commit, merged into `branch` by the lane, as `git merge` writes it, and pushed."""
        self.on(branch)
        named = f"origin/{other}" if self.hosted.head(other) else other
        self.world.git(self.lane, "merge", "-q", "--no-ff", "--no-verify", "--no-edit", named)
        return self.push(branch)

    # -- the pull requests ----------------------------------------------------------------------------------------------

    def open(self, branch: str, base: str = DEFAULT, draft: bool = False, fork: str = "") -> Pull:
        number = len(self.hosted.pulls) + 1
        self.hosted.git("update-ref", f"refs/pull/{number}/head", self.hosted.head(branch))
        pull = Pull(number, branch, base, self.hosted.head(base), draft=draft, title=f"Pull request {branch}",
                    fork=fork)
        self.hosted.pulls[number] = pull
        self.actions.pushed(pull, "opened")
        return pull

    def stack(self, *branches: str, drafts: tuple[str, ...] = (), linked: bool = True, read: bool = True) -> list[Pull]:
        """A pull request of each branch, the first into `main` and each other into the one before, linked as a stack,
        `drafts` those that are GitHub drafts. `read`: the App said already what each head drafts, now and at each push,
        as a run of `verdict` that ended earlier did; False leaves the plan of each to the runs of the test, some
        seconds a head."""
        self.reading = read
        found = []
        for below, branch in zip((DEFAULT, *branches), branches):
            found.append(self.open(branch, below, branch in drafts))
        if linked:
            self.link(*found)
        return found

    def say_drafts(self, pull: Pull) -> None:
        """The App's `drafts` on the head of `pull`: `neutral` when it holds a draft, or `success` when none, which is
        what the tests workflow reads there, and how many acts are its own, no layer below holding them."""
        head = self.hosted.head(pull.ref)
        held, below = (set(DRAFT.findall(self.hosted.git("ls-tree", "-r", "--name-only", commit, "docs/decisions/")))
                       for commit in (head, self.hosted.head(pull.base)))
        self.hosted.post_check({"name": "drafts", "head_sha": head, "status": "completed",
                                "external_id": str(len(held - below)), "conclusion": "neutral" if held else "success"},
                               APP, APP_ID)

    def link(self, *pulls: Pull) -> None:
        self.hosted.tick()
        for pull in pulls:
            pull.stack = 100 + pulls[0].number
            self.hosted.event(pull, "added_to_stack")

    def outcome(self, pull: Pull, job: str) -> str | None:
        """How a job of the head ends: as `failing` says; else the App's validation is what a drafting head waits for,
        `tessera` refusing its Provisional ids and `linux` skipped, and every job of any other head passes."""
        head = self.hosted.head(pull.ref)
        if self.reading and self.hosted.check("drafts", head) is None:
            self.say_drafts(pull)
        if (pull.number, job) in self.failing:
            return self.failing[pull.number, job]
        if self.drafting(head):
            return {"tessera": "failure", "linux": "skipped"}.get(job, "success")
        return "success"

    def drafting(self, commit: str) -> bool:
        return bool(self.hosted.git("grep", "-l", "-E", "DEC-draft-[0-9a-f]+-[0-9]+", commit, "--", "docs", check=False))

    def finish(self, pull: Pull, job: str, conclusion: str) -> None:
        """A required job of `pull`'s head ends now, and its workflow's completion rings."""
        head = self.hosted.head(pull.ref)
        run = [run for run in self.hosted.runs if run["head_sha"] == head
               and any(found["name"] == job for found in self.hosted.jobs[run["id"]])][-1]
        for found in [*self.hosted.jobs[run["id"]], *(check for check in self.hosted.checks if check["head_sha"] == head)]:
            if found["name"] == job:
                found.update(status="completed", conclusion=conclusion)
        run.update(status="completed", conclusion=conclusion)
        self.actions.ring(pull, run["name"])

    def review(self, pull: Pull, state: str = "APPROVED", login: str = OWNER, commit: str = "") -> bool:
        """A review of `pull`, at its present head unless `commit` names another; whether it rang."""
        self.hosted.tick()
        head = commit or self.hosted.pull_json(pull)["head"]["sha"]
        pull.reviews.append({"id": self.hosted.next_id(), "user": {"login": login}, "state": state, "commit_id": head,
                             "submitted_at": self.hosted.stamp(), "body": ""})
        if self.hosted.conflicts(pull):
            return False
        self.actions.start(pull, "pull_request_review", "submitted", lambda pull, job: "success")
        return True

    def approve(self, *pulls: Pull) -> None:
        for pull in pulls:
            assert self.review(pull), f"#{pull.number} is in conflict with {pull.base}: this review starts nothing"

    def validate(self, pull: Pull) -> list[Ran]:
        """`Run workflow` on the validator, with the number of `pull`."""
        return self.actions.dispatch("validator", pull_request=pull.number)

    def settle(self) -> list[Ran]:
        return self.actions.settle()

    def land(self, *pulls: Pull, squash: bool = False) -> None:
        """What GitHub does once somebody merges `pulls`, a stack's layers from the bottom: each lands in `main` by a
        merge commit, and the next layer, holding a merge commit of its own, keeps its head and gets `main` as its
        base. `squash`: `main` gets the change and none of the commits."""
        hosted = self.hosted
        for pull in pulls:
            main, head = hosted.head(DEFAULT), hosted.head(pull.ref)
            tree = hosted.git("merge-tree", "--write-tree", main, head).split()[0]
            made = hosted.sign(hosted.git("commit-tree", tree, "-p", main, *([] if squash else ["-p", head]), "-m",
                                          f"Merge pull request #{pull.number}").strip())
            hosted.git("update-ref", f"refs/heads/{DEFAULT}", made)
            hosted.tick()
            pull.state, pull.merged = "closed", True
            hosted.event(pull, "merged", OWNER, commit_id=made)
        for above in hosted.open_pulls():
            if above.base == pulls[-1].ref:
                assert self.world.git(self.bare, "rev-list", "--merges", f"{DEFAULT}..{above.ref}"), \
                    f"#{above.number} holds no merge commit: GitHub rebases it, which this stand-in does not"
                above.base, above.base_sha = DEFAULT, hosted.head(DEFAULT)
                hosted.event(above, "automatic_base_change_succeeded", OWNER, previous=pulls[-1].ref, current=DEFAULT)
                self.actions.pushed(above, "edited")

    def reopen(self, pull: Pull) -> None:
        """`pull` closed, then opened again on the same head: its workflows start again, and it stays in its stack."""
        for state, event in (("closed", "closed"), ("open", "reopened")):
            self.hosted.tick()
            pull.state = state
            self.hosted.event(pull, event)
        self.actions.pushed(pull, "reopened")

    def ready(self, pull: Pull) -> None:
        """`pull` is a GitHub draft no more, which starts none of these workflows: none listens to it."""
        self.hosted.tick()
        pull.draft = False
        self.hosted.event(pull, "ready_for_review")

    def retarget(self, pull: Pull, base: str) -> None:
        """The base of `pull` changed by hand, which GitHub refuses in a linked stack."""
        assert pull.stack is None, "Cannot change the base branch because the pull request is part of a stack."
        self.hosted.tick()
        previous, pull.base, pull.base_sha = pull.base, base, self.hosted.head(base)
        self.hosted.event(pull, "base_ref_changed", previous=previous, current=base)
        self.actions.pushed(pull, "edited")

    def forge(self, commit: str, name: str, conclusion: str = "success", **more: str) -> None:
        """A check run a workflow of the branch posts, with the job's own token: GitHub Actions', whatever its name."""
        self.hosted.post_check({"name": name, "head_sha": commit, "status": "completed", "conclusion": conclusion,
                                **more}, ACTIONS, ACTIONS_ID)

    # -- what is seen ---------------------------------------------------------------------------------------------------

    def head(self, pull: Pull) -> str:
        return self.hosted.head(pull.ref)

    def heads(self) -> dict[str, str]:
        return {pull.ref: self.head(pull) for pull in self.hosted.pulls.values()}

    def verdict(self, pull: Pull) -> str:
        """The App's `verdict` on the present head: its conclusion, else its status, else "none"."""
        check = self.hosted.check("verdict", self.head(pull))
        return "none" if check is None else check["conclusion"] or check["status"]

    def said(self, pull: Pull, name: str = "verdict") -> str:
        check = self.hosted.check(name, self.head(pull))
        return "" if check is None else f"{check['output']['title']}\n{check['output']['summary']}"

    def approved(self, pull: Pull) -> bool:
        """Whether the pull request still shows the owner's last review as an approval."""
        return bool(pull.reviews) and pull.reviews[-1]["state"] == "APPROVED"

    def ledger(self) -> str:
        """The Ledger of the decisions as the repository holds it: what a granted number changes."""
        return self.hosted.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/alloc")

    def numbers(self, commit: str) -> list[int]:
        """The numbers of the decisions `commit` holds, by their files' names."""
        names = self.hosted.git("ls-tree", "-r", "--name-only", commit, "docs/decisions/").splitlines()
        return sorted(int(found[1]) for name in names if (found := re.search(r"/DEC-(\d+)\b", name)))

    def read(self, commit: str, path: str) -> str:
        return self.hosted.git("show", f"{commit}:{path}")

    def checked(self, commit: str) -> None:
        """The tree of `commit` holds no draft and passes `tessr check` in a fresh clone."""
        assert not self.drafting(commit), f"{commit} still drafts"
        clone = self.world.root / f"checked-{self.hosted.next_id()}"
        self.world.git(self.world.root, "clone", "-q", f"https://github.com/{NAME}", str(clone))
        self.world.git(clone, "checkout", "-q", "--detach", commit)
        fetched = self.world.tessr(clone, "system", "fetch")
        assert fetched.code == 0, fetched.err
        found = self.world.tessr(clone, "check", "--tree", "HEAD")
        assert found.code == 0, found.out + found.err

    def identity(self, pull: Pull):
        return identity_step(self.actions, pull)

    def log(self) -> str:
        return "\n".join(ran.output for ran in self.actions.history)

    def end(self) -> None:
        assert not self.hosted.server.errors, self.hosted.server.errors
        assert not self.hosted.unknown, "the stand-in of GitHub has no answer for:\n" + "\n".join(self.hosted.unknown)
        assert not self.hosted.forbidden, "the App merged, armed, closed or forced:\n" + "\n".join(self.hosted.forbidden)

