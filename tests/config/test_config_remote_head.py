"""AC-272 and AC-304: in remote mode the default branch is the remote's HEAD, and the configuration names none (UG-1.4,
UG-15.1, UG-1.2, ADR-1.2). `init` takes it from `refs/remotes/<remote>/HEAD` and writes no key; `project.default_branch`
beside a remote is a schema defect, and in Local mode a required key; every verb that reads the Desired state refuses a
clone that records no HEAD for the remote; convergence asks the remote's own HEAD before it writes a Ledger ref. The language server's clause is in tests/doors/test_lsp.py, the Action's (AC-115, AC-123) in
tests/system/test_action.py.

Every clause starts from AC-272's fixture (`heads`): a bare remote `origin` whose HEAD names `main`, holding `main` and
`feature`; clone A, made by `git clone`; repository B, made by `git init`, `git remote add origin`, `git fetch origin`
and `git remote set-head origin --delete`. The stale-record clause renames the remote's `main` to `trunk` and prunes A
(`renamed_and_pruned`)."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.world import run_bounded, write_lf

DECLARED = """\
schema = 14

[project]
name = "heads"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
"""The configuration A declares on `main` (its `[allocator]` appended by `World.write_config`): one Registry."""

SECOND = """
[registries.design-notes]
prefix = "NOTE"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/design-notes"
"""
"""The second Registry the configuration on `origin/feature` declares."""

DEC_1 = "# DEC-1 — Use git\n"
CONFIG = ".tessera/registries.toml"
AT_KEY = f"{CONFIG}#project.default_branch"
AT_RECORD = "refs/remotes/origin/HEAD"
SET_HEAD = "git remote set-head origin --auto"
REMOVE_KEY = ("remove project.default_branch from [project]: in remote mode the default branch is the branch "
              "refs/remotes/origin/HEAD names")
"""AC-304's `next:` of a key beside a remote."""
STALE = ("the clone's record of the remote's HEAD names main, which this clone does not hold; set-head records it once "
         "the remote's HEAD names a branch the remote holds")
"""The message of a record naming a branch the clone no longer holds (AC-272's stale record)."""
FETCH_SET_HEAD = "git fetch origin && git remote set-head origin --auto"
"""Its `next:`, exactly."""

NINE = (("check", "--tree", "staged"), ("check", "--tree", "worktree"), ("status",), ("resolve", "DEC-1"),
        ("brief", "DEC-1"), ("mint", "dec", "Probe"), ("adopt", "docs/dec"), ("setup", "converge", "--plan"), ("setup", "converge",))
"""AC-272's nine runs: every verb that reads the Desired state, each a `--json` run below."""


@dataclass
class Heads:
    remote: Path
    a: Path
    b: Path


def config(second: bool = False) -> str:
    return DECLARED + (SECOND if second else "")


FOLLOW = "remote.origin.followRemoteHEAD"
"""From git 2.48 a fetch may create or repair `refs/remotes/origin/HEAD` by this key; git 2.43 ignores it. Every repository
of the fixture sets it, so what a fetch does to the record never depends on git's version or its default."""


def heads(world) -> Heads:
    """AC-272's fixture: `origin`'s HEAD names `main`; A records `refs/remotes/origin/HEAD`, B records none. Both set
    `remote.origin.followRemoteHEAD = never`: no fetch of theirs touches the record."""
    remote = world.bare("origin.git")
    assert world.git(remote, "symbolic-ref", "HEAD") == "refs/heads/main"
    seed = world.repo("seed")
    write_lf(seed / "README.md", "# Heads\n")
    world.commit_all(seed, "readme")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.git(seed, "switch", "-q", "-c", "feature")
    write_lf(seed / "feature.md", "# A feature\n")
    world.commit_all(seed, "a feature")
    world.git(seed, "push", "-q", "origin", "feature")
    a = world.clone(remote, "a")
    world.git(a, "config", FOLLOW, "never")
    assert world.git(a, "symbolic-ref", AT_RECORD) == "refs/remotes/origin/main"
    b = world.repo("b")
    world.git(b, "remote", "add", "origin", str(remote))
    world.git(b, "config", FOLLOW, "never")
    world.git(b, "fetch", "-q", "origin")
    world.git(b, "remote", "set-head", "origin", "--delete", check=False)
    assert world.git(b, "rev-parse", "--verify", "--quiet", AT_RECORD, check=False) == "", "B records a HEAD"
    return Heads(remote, a, b)


def converged(world) -> Heads:
    """AC-272's every-verb premise: A declares `dec` on `main`, with `DEC-1` committed, pushed and converged;
    `origin/feature` holds a configuration declaring a second Registry, `design-notes`. A is on `main`, clean."""
    fixture = heads(world)
    a = fixture.a
    world.write_config(a, config())
    (a / "docs/dec").mkdir(parents=True)
    write_lf(a / "docs/dec/DEC-1.md", DEC_1)
    world.commit_all(a, "Declare Tessera registries")
    world.git(a, "push", "-q", "origin", "main")
    done = world.tessr(a, "setup", "converge", "--json")
    assert done.code == 0, done.out + done.err
    world.git(a, "switch", "-q", "feature")
    world.write_config(a, config(second=True))
    world.commit_all(a, "the feature branch declares a second Registry")
    world.git(a, "push", "-q", "origin", "feature")
    world.git(a, "switch", "-q", "main")
    assert world.git(a, "status", "--porcelain") == ""
    return fixture


def set_key(repo: Path, branch: str) -> None:
    """The working tree's configuration given `project.default_branch = branch`, every other byte kept."""
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count('name = "heads"\n') == 1 and "default_branch" not in text, text
    write_lf(repo / CONFIG, text.replace('name = "heads"\n', f'name = "heads"\ndefault_branch = "{branch}"\n'))


def refused(result) -> list[dict]:
    """The errors a refused `--json` run answers: `error` (one or a list), or `check`'s `errors`."""
    try:
        answer = json.loads(result.out)
    except ValueError:
        answer = None
    assert isinstance(answer, dict), f"exit {result.code}, not JSON:\n{result.out}\n{result.err}"
    if "error" in answer:
        return answer["error"] if isinstance(answer["error"], list) else [answer["error"]]
    assert "errors" in answer, f"exit {result.code}, no error in the answer: {result.out}"
    return answer["errors"]


def names(text: str, branch: str) -> bool:
    return re.search(rf"(?<![\w/.-]){re.escape(branch)}(?![\w/.-])", text) is not None


def ledger_bytes(world, repo: Path, remote: Path) -> tuple[str, str]:
    """`git ls-remote origin 'refs/tessera/*'` and `git for-each-ref refs/tessera`, as AC-272 compares them."""
    return (world.git(repo, "ls-remote", str(remote), "refs/tessera/*"), world.git(repo, "for-each-ref", "refs/tessera"))


def nine_refuse_at_the_record(world, fixture: Heads) -> None:
    before = ledger_bytes(world, fixture.a, fixture.remote)
    for argv in NINE:
        result = world.tessr(fixture.a, *argv, "--json")
        assert result.code == 1, (argv, result.out, result.err)
        errors = refused(result)
        assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], \
            (argv, errors)
        assert SET_HEAD in errors[0]["next"], (argv, errors[0]["next"])
    assert ledger_bytes(world, fixture.a, fixture.remote) == before, "a refused run wrote a Ledger ref"


def renamed_and_pruned(world, fixture: Heads) -> None:
    """AC-272's stale record: the bare remote's `main` renamed `trunk`, which moves its HEAD too, then `git fetch
    --prune origin` in A, which leaves `refs/remotes/origin/HEAD` naming `refs/remotes/origin/main`, gone. A sets
    `followRemoteHEAD = create` first, under which a fetch creates a missing record and never rewrites one it holds."""
    world.git(fixture.a, "config", FOLLOW, "create")
    world.git(fixture.remote, "branch", "-m", "main", "trunk")
    assert world.git(fixture.remote, "symbolic-ref", "HEAD") == "refs/heads/trunk"
    world.git(fixture.a, "fetch", "-q", "--prune", "origin")
    assert world.git(fixture.a, "symbolic-ref", AT_RECORD) == "refs/remotes/origin/main"
    assert world.git(fixture.a, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/main", check=False) == ""
    assert world.git(fixture.a, "rev-parse", "--verify", "refs/remotes/origin/trunk") != ""


def refuses_the_stale_record(argv: tuple[str, ...], result) -> None:
    """One `E-CONFIG-SOURCE` at the record, its message and its `next:` exactly AC-272's, and no `git push`."""
    assert result.code == 1, (argv, result.out, result.err)
    errors = refused(result)
    assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], (argv, errors)
    assert errors[0]["message"] == STALE, (argv, errors[0])
    assert errors[0]["next"] == FETCH_SET_HEAD, (argv, errors[0]["next"])
    assert "git push" not in errors[0]["next"], (argv, errors[0]["next"])


def nine_refuse_the_stale_record(world, fixture: Heads) -> None:
    """Each of the nine runs refuses the stale record (`refuses_the_stale_record`); neither the remote's ledgers nor
    the clone's change."""
    before = ledger_bytes(world, fixture.a, fixture.remote)
    for argv in NINE:
        refuses_the_stale_record(argv, world.tessr(fixture.a, *argv, "--json"))
    assert ledger_bytes(world, fixture.a, fixture.remote) == before, "a refused run wrote a Ledger ref"


def worktree_files(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def written_branch(repo: Path) -> str | None:
    """The `project.default_branch` the working tree's configuration names, None when it names none."""
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["project"].get("default_branch")


def init_text(world, repo: Path):
    """`tessr init --preset decisions` in text, then the same run in `--json` once the first's `.tessera/` is
    removed: the text result, the JSON answer, and the branch both wrote (the same, or the test fails)."""
    text = world.tessr(repo, "init", "--defaults", "--preset", "decisions")
    assert text.code == 0, text.out + text.err
    branch = written_branch(repo)
    shutil.rmtree(repo / ".tessera")
    answer = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert answer.code == 0, answer.out + answer.err
    assert written_branch(repo) == branch, "the text and JSON runs wrote different branches"
    shutil.rmtree(repo / ".tessera")
    return text, answer.drafted(), branch


# -- init ---------------------------------------------------------------------------------------------------------

def checkouts(world, repo: Path):
    """`main`, `feature` and a detached `HEAD`, each checked out in turn; yields its name."""
    world.git(repo, "switch", "-q", "main")
    yield "main"
    world.git(repo, "switch", "-q", "feature")
    yield "feature"
    world.git(repo, "switch", "-q", "--detach", "origin/main")
    yield "detached"


def test_ac272_init_in_a_clone_recording_no_remote_head_refuses_and_writes_nothing(world):
    """In B, `init` on `main`, on `feature` and on a detached `HEAD` exits 1 with `E-CONFIG-SOURCE` at
    `refs/remotes/origin/HEAD`, its `next:` holding `git remote set-head origin --auto`, and writes no file; after that
    command, each of the three runs names `main` as the default branch and writes no `default_branch` key."""
    b = heads(world).b
    world.git(b, "switch", "-q", "-c", "main", "origin/main")
    for where in checkouts(world, b):
        before = (worktree_files(b), world.git(b, "for-each-ref"))
        result = world.tessr(b, "init", "--defaults", "--preset", "decisions", "--json")
        assert result.code == 1, (where, result.out, result.err)
        errors = refused(result)
        assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], \
            (where, errors)
        assert SET_HEAD in errors[0]["next"], (where, errors[0]["next"])
        assert not (b / ".tessera").exists(), f"{where}: init wrote .tessera/"
        assert (worktree_files(b), world.git(b, "for-each-ref")) == before, f"{where}: init wrote something"
    world.git(b, "remote", "set-head", "origin", "--auto")
    for where in checkouts(world, b):
        result = world.tessr(b, "init", "--defaults", "--preset", "decisions", "--json")
        assert result.code == 0, (where, result.out, result.err)
        assert result.drafted()["default_branch"] == "main", (where, result.out)
        assert written_branch(b) is None, (where, (b / CONFIG).read_text("utf-8"))
        shutil.rmtree(b / ".tessera")


def test_ac272_init_in_a_clone_off_the_default_branch_writes_the_remotes_head(world):
    """In A, `init` on `feature` writes no `default_branch` key, prints `default branch: main` on its second line (AC-304),
    and its `next` lands the commit on main with no `git push`; on a detached `HEAD` its `next` is the same; on `main`
    it pushes main."""
    a = heads(world).a
    landed = ('git add .tessera && git commit -m "Declare Tessera registries"; then land that commit on main (merge or '
              'pull request), and set up this clone: git fetch origin && tessr init')
    pushed = 'git add .tessera && git commit -m "Declare Tessera registries" && git push origin main && tessr init'
    expected = {"main": pushed, "feature": landed, "detached": landed}
    for where in checkouts(world, a):
        text, answer, branch = init_text(world, a)
        assert branch is None, where
        assert text.out.splitlines()[1] == "default branch: main", (where, text.out)
        assert answer["default_branch"] == "main", (where, answer)
        assert answer["next"] == expected[where], (where, answer["next"])
        if where != "main":
            assert "git push" not in answer["next"], (where, answer["next"])


def test_ac272_init_in_local_mode_writes_the_checked_out_branch_and_refuses_a_detached_head(world):
    """In a repository with no remote that holds no `main`, `master` or `init.defaultBranch` branch, `init` on
    `feature` writes `default_branch = "feature"` and says so on its second line (AC-272, AC-304); on a detached
    `HEAD` it refuses with `E-CONFIG-SOURCE` (UG-1.2)."""
    repo = world.repo("solo")
    world.git(repo, "switch", "-q", "-c", "work")
    write_lf(repo / "README.md", "# Solo\n")
    world.commit_all(repo, "readme")
    world.git(repo, "switch", "-q", "-c", "feature")
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/heads/").split() == [
        "refs/heads/feature", "refs/heads/work"]
    text, answer, branch = init_text(world, repo)
    assert branch == "feature" and answer["default_branch"] == "feature", answer
    assert text.out.splitlines()[1] == "default branch: feature", text.out
    world.git(repo, "switch", "-q", "--detach", "work")
    detached = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert detached.code == 1, detached.out + detached.err
    assert [(error["code"], error["location"]) for error in refused(detached)] == [("E-CONFIG-SOURCE", "HEAD")], \
        detached.out
    assert not (repo / ".tessera").exists()


def test_ac272_init_in_local_mode_writes_the_branch_the_repository_integrates_on(world):
    """In a repository with no remote, `init` run on `feature` while `main` is held writes `default_branch = "main"`,
    says so on its second line, and its `next:` lands the commit on `main`; with `init.defaultBranch` naming `trunk`
    and both `trunk` and `main` held it writes `trunk`; `main` comes before `master`, and `master` is taken when it
    is the one held; with no commit, the branch `HEAD` names (AC-272)."""
    repo = world.repo("solo")
    write_lf(repo / "README.md", "# Solo\n")
    world.commit_all(repo, "readme")
    world.git(repo, "switch", "-q", "-c", "feature")
    text, answer, branch = init_text(world, repo)
    assert branch == "main" and answer["default_branch"] == "main", answer
    assert text.out.splitlines()[1] == "default branch: main", text.out
    assert answer["next"] == 'git add .tessera && git commit -m "Declare Tessera registries"; then land that commit ' \
        "on main (merge or cherry-pick), and set up this clone: tessr init", answer
    world.git(repo, "branch", "-q", "trunk")
    world.git(repo, "config", "init.defaultBranch", "trunk")
    _, answer, branch = init_text(world, repo)
    assert branch == "trunk" and answer["default_branch"] == "trunk", answer
    world.git(repo, "config", "init.defaultBranch", "absent")
    world.git(repo, "branch", "-q", "master")
    _, answer, _ = init_text(world, repo)
    assert answer["default_branch"] == "main", answer
    world.git(repo, "branch", "-q", "-D", "main", "trunk")
    _, answer, _ = init_text(world, repo)
    assert answer["default_branch"] == "master", answer
    fresh = world.repo("fresh")
    world.git(fresh, "symbolic-ref", "HEAD", "refs/heads/drafts")
    world.git(fresh, "config", "init.defaultBranch", "main")
    _, answer, branch = init_text(world, fresh)
    assert branch == "drafts" and answer["default_branch"] == "drafts", answer


def test_ac272_init_then_converge_on_a_feature_branch_of_a_git_init_clone_writes_no_ledger_ref(world):
    """The defect's reproduction: in B, which records no HEAD for `origin`, on a checked-out `feature`, `init` then
    convergence, whatever the configuration (the one `init` writes, else one declaring the checked-out branch, as
    `init` once wrote it) committed and pushed to `origin/feature`, creates no Ledger ref, on the remote or in B."""
    fixture = heads(world)
    b = fixture.b
    world.git(b, "switch", "-q", "-c", "feature", "origin/feature")
    world.tessr(b, "init", "--defaults", "--preset", "decisions")
    if not (b / ".tessera").exists():
        world.write_config(b, config())
    world.commit_all(b, "Declare Tessera registries")
    world.git(b, "push", "-q", "origin", "feature")
    world.git(b, "fetch", "-q", "origin")
    world.git(b, "remote", "set-head", "origin", "--delete", check=False)
    converge = world.tessr(b, "setup", "converge", "--json")
    assert world.git(b, "ls-remote", str(fixture.remote), "refs/tessera/*") == "", \
        f"convergence pushed ledgers for a declaration never merged to main: {converge.out}"
    assert world.git(b, "for-each-ref", "refs/tessera") == "", converge.out
    assert converge.code == 1, converge.out + converge.err


# -- every verb ---------------------------------------------------------------------------------------------------

def test_ac304_a_key_beside_a_remote_is_a_schema_defect(world):
    """In A, the working tree's configuration naming `default_branch = "main"`: `setup validate --worktree` exits 1
    with one `E-CONFIG-SCHEMA` at the key, its `next:` AC-304's; no run of the nine refuses `E-CONFIG-SOURCE` at the
    key, and `status`, which reads the Desired state alone, answers."""
    fixture = converged(world)
    a = fixture.a
    set_key(a, "main")
    validated = world.tessr(a, "setup", "validate", "--worktree", "--json")
    assert validated.code == 1, validated.out
    errors = refused(validated)
    assert [(error["code"], error["location"], error["next"]) for error in errors] == [
        ("E-CONFIG-SCHEMA", AT_KEY, REMOVE_KEY)], errors
    for argv in NINE:
        result = world.tessr(a, *argv, "--json")
        try:
            answer = json.loads(result.out)
        except ValueError:
            answer = {}
        found = answer.get("errors", answer.get("error", []))
        found = found if isinstance(found, list) else [found]
        assert ("E-CONFIG-SOURCE", AT_KEY) not in [(error["code"], error["location"]) for error in found], \
            (argv, result.out)
    status = world.tessr(a, "status", "--json")
    assert status.code == 0, (status.out, status.err)


def test_ac304_local_mode_requires_the_key(world):
    """With `allocator.remote = ""` and no `project.default_branch`: one `E-CONFIG-SCHEMA` at `project`, naming
    `default_branch` as required."""
    repo = world.repo("solo")
    world.write_config(repo, DECLARED + '\n[allocator]\nremote = ""\n', remote=None)
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    errors = refused(result)
    assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SCHEMA", f"{CONFIG}#project")], errors
    assert "default_branch" in errors[0]["message"] and "default_branch" in errors[0]["expected"], errors[0]


def test_ac304_a_renamed_default_branch_needs_no_configuration_change(world):
    """The remote's HEAD moved to `trunk`, a commit past `main` holding the same configuration, then `git remote
    set-head origin --auto` in A: `tessr status` names trunk's commit on its configuration line, every configuration byte unchanged;
    `setup converge` leaves every Ledger ref."""
    fixture = converged(world)
    a, remote = fixture.a, fixture.remote
    ledgers = world.remote_refs(remote)
    world.git(a, "switch", "-q", "-c", "trunk")
    write_lf(a / "README.md", "# Heads, on trunk\n")
    world.commit_all(a, "trunk moves past main")
    world.git(a, "push", "-q", "origin", "trunk")
    world.git(a, "switch", "-q", "main")
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
    world.git(a, "fetch", "-q", "origin")
    world.git(a, "remote", "set-head", "origin", "--auto")
    assert world.git(a, "symbolic-ref", AT_RECORD) == "refs/remotes/origin/trunk"
    configuration = (a / CONFIG).read_bytes()
    status = world.tessr(a, "status")
    assert status.code == 0, status.out + status.err
    trunk = world.git(a, "rev-parse", "refs/remotes/origin/trunk")
    assert f"configuration: default branch at {trunk[:12]}" in status.out.splitlines(), status.out
    assert (a / CONFIG).read_bytes() == configuration and world.git(a, "status", "--porcelain") == ""
    healed = world.tessr(a, "setup", "converge", "--json")
    assert healed.code == 0, healed.out + healed.err
    assert world.remote_refs(remote) == ledgers, "the rename changed a Ledger ref already on the remote"


def test_ac272_a_clone_recording_no_remote_head_refuses_every_verb_until_set_head(world):
    """In A after `git remote set-head origin --delete`, the nine runs refuse at `refs/remotes/origin/HEAD`, their
    `next:` holding `git remote set-head origin --auto`; after that command they run as they did before it."""
    fixture = converged(world)
    a = fixture.a
    world.git(a, "remote", "set-head", "origin", "--delete")
    nine_refuse_at_the_record(world, fixture)
    world.git(a, "remote", "set-head", "origin", "--auto")
    for argv in NINE:
        result = world.tessr(a, *argv, "--json")
        assert result.code == 0, (argv, result.out, result.err)


def test_ac272_a_bare_remote_whose_head_names_no_branch_it_holds_is_given_one_by_the_next(world):
    """A bare remote `git init --bare` made naming `master`, to which only `main` was pushed: `git remote set-head origin
    --auto` cannot determine its HEAD, so a clone recording none gets `E-CONFIG-SOURCE` whose `next:` holds set-head,
    then the command that gives the bare remote's HEAD the branch the configuration names, `main`; that command in the
    bare remote, then set-head, lets the command run."""
    remote = world.root / "fresh.git"
    world.git(world.root, "init", "--bare", "-q", "--initial-branch=master", str(remote))
    repo = world.repo("fresh")
    world.write_config(repo, config())
    world.commit_all(repo, "Declare Tessera registries")
    world.git(repo, "branch", "-M", "main")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "config", FOLLOW, "never")
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "fetch", "-q", "origin")
    cannot = run_bounded(["git", "remote", "set-head", "origin", "--auto"], cwd=repo, env=world.env,
                         capture_output=True, encoding="utf-8")
    assert cannot.returncode != 0, f"set-head determined the fresh bare remote's HEAD: {cannot.stdout}{cannot.stderr}"
    result = world.tessr(repo, "status", "--json")
    assert result.code == 1, (result.out, result.err)
    errors = refused(result)
    assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], errors
    assert errors[0]["next"] == SET_HEAD, errors[0]
    assert errors[0]["message"].endswith("; set-head records it once the remote's HEAD names a branch the remote "
                                         "holds: if set-head cannot determine it, as on a new bare repository, make "
                                         "main its default branch in the hosting service's settings, or in the bare "
                                         "repository with git symbolic-ref HEAD refs/heads/main"), errors[0]
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    ran = world.tessr(repo, "status", "--json")
    assert ran.code == 0, (ran.out, ran.err)


def test_ac272_a_remote_that_holds_no_branch_is_given_the_checked_out_one_by_the_next(world):
    """A bare remote that holds no branch, cloned before anything was pushed, `main` committed in the clone: the clone
    records no ref of `origin`, so the remote is empty as last fetched (AC-421, ADR-26.2.3), its default branch the
    branch `HEAD` names, with no commit yet; `status` refuses `E-CONFIG-SOURCE` there, its `next:` the push, the
    record and `tessr init`, never the fetch and set-head git refuses on an empty remote; run as printed, it lets the
    command run."""
    remote = world.root / "empty.git"
    world.git(world.root, "init", "--bare", "-q", "--initial-branch=main", str(remote))
    repo = world.clone(remote, "first")
    world.write_config(repo, config())
    world.commit_all(repo, "Declare Tessera registries")
    result = world.tessr(repo, "status", "--json")
    assert result.code == 1, (result.out, result.err)
    errors = refused(result)
    landing = "git push origin main && git remote set-head origin --auto && tessr init"
    assert [(error["code"], error["location"], error["next"]) for error in errors] == [
        ("E-CONFIG-SOURCE", "refs/remotes/origin/main", landing)], errors
    ran = run_bounded(["sh", "-c", landing], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.tessr(repo, "status", "--json").code == 0


def test_ac272_an_empty_remote_on_a_detached_head_names_both_cases_and_the_push_case_runs_as_printed(world):
    """UG-1.4: the same empty remote read on a detached `HEAD`, so no branch names its default branch: `status`
    refuses at `refs/remotes/origin/HEAD`, its `next:` naming the push of `<branch>` then set-head for a remote that
    holds no branch yet, else the fetch then set-head; the push case, `<branch>` written `main`, lets the command run."""
    remote = world.root / "empty-detached.git"
    world.git(world.root, "init", "--bare", "-q", "--initial-branch=main", str(remote))
    repo = world.clone(remote, "detached")
    world.write_config(repo, config())
    world.commit_all(repo, "Declare Tessera registries")
    world.git(repo, "checkout", "-q", "--detach")
    result = world.tessr(repo, "status", "--json")
    assert result.code == 1, (result.out, result.err)
    errors = refused(result)
    both = ("if the remote holds no branch yet: git push -u origin <branch> && git remote set-head origin --auto; "
            "else: git fetch origin && git remote set-head origin --auto")
    assert [(error["code"], error["location"], error["next"]) for error in errors] == [
        ("E-CONFIG-SOURCE", AT_RECORD, both)], errors
    assert errors[0]["message"].endswith(", and this clone holds no branch of it"), errors[0]
    pushed = "git push -u origin HEAD:refs/heads/main && git remote set-head origin --auto"
    ran = run_bounded(["sh", "-c", pushed], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.tessr(repo, "status", "--json").code == 0


def test_ac272_a_stale_record_refuses_every_verb_at_the_record(world):
    """In A, after the remote's `main` is renamed `trunk` and A fetches with `--prune`, the nine runs refuse at
    `refs/remotes/origin/HEAD` with AC-272's message and `next:`, which names no `git push`."""
    fixture = converged(world)
    renamed_and_pruned(world, fixture)
    nine_refuse_the_stale_record(world, fixture)


def test_ac272_init_in_a_clone_with_a_stale_record_refuses_and_writes_nothing(world):
    """`tessr init --preset decisions` in A, which holds no `.tessera/`, after the rename and the pruning fetch:
    refused at the record as the nine runs are, in `--json` and in text, and no file written."""
    fixture = heads(world)
    a = fixture.a
    renamed_and_pruned(world, fixture)
    assert not (a / ".tessera").exists()
    before = (worktree_files(a), world.git(a, "for-each-ref"))
    argv = ("init", "--defaults", "--preset", "decisions")
    refuses_the_stale_record(argv, world.tessr(a, *argv, "--json"))
    text = world.tessr(a, *argv)
    assert text.code == 1, (text.out, text.err)
    lines = text.err.splitlines()
    assert any(line.startswith(f"tessr: error[E-CONFIG-SOURCE]: {AT_RECORD}: {STALE}; ") for line in lines), text.err
    assert f"  next: {FETCH_SET_HEAD}" in lines and "git push" not in text.err, text.err
    assert not (a / ".tessera").exists(), "init wrote .tessera/"
    assert (worktree_files(a), world.git(a, "for-each-ref")) == before, "init wrote something"


def test_ac272_after_set_head_a_stale_records_clone_reads_the_renamed_branch(world):
    """After `git remote set-head origin --auto` records `trunk`, every run reads `origin/trunk`: `status` names its
    commit, with no configuration change."""
    fixture = converged(world)
    renamed_and_pruned(world, fixture)
    world.git(fixture.a, "remote", "set-head", "origin", "--auto")
    assert world.git(fixture.a, "symbolic-ref", AT_RECORD) == "refs/remotes/origin/trunk"
    for argv in NINE:
        result = world.tessr(fixture.a, *argv, "--json")
        assert result.code == 0, (argv, result.out, result.err)
    trunk = world.git(fixture.a, "rev-parse", "refs/remotes/origin/trunk")
    assert world.tessr(fixture.a, "status", "--json").json()["configuration"]["commit"] == trunk


def test_ac272_a_prune_between_the_record_and_its_read_is_refused_at_the_record(world, monkeypatch):
    """A fetch that prunes `origin/main` after the record is judged and before the default branch is read: the
    configuration's location is refused as the stale record, never "the default branch is absent" with a push. The
    prune lands at one fixed point, the first resolution of `refs/remotes/origin/main`, in this process's `Git`."""
    from tessr.config.config import locate_coordinate
    from tessr.foundation.errors import TesseraError
    from tessr.foundation.gitio import Git

    fixture = converged(world)
    world.sandbox_this_process(monkeypatch)
    tracking = "refs/remotes/origin/main"
    pruned = []

    class PrunedAfterTheRecord(Git):
        def resolve(self, ref: str) -> str | None:
            commit = super().resolve(ref)
            if ref == tracking and commit is not None and not pruned:
                self.check("update-ref", "-d", ref)
                pruned.append(commit)
            return commit

    with pytest.raises(TesseraError) as raised:
        locate_coordinate(PrunedAfterTheRecord(fixture.a))
    assert len(pruned) == 1, "the prune landed between the two reads"
    assert [(d.code, d.location, d.message, d.next) for d in raised.value.diagnostics] == [
        ("E-CONFIG-SOURCE", AT_RECORD, STALE, FETCH_SET_HEAD)], str(raised.value)


def test_ac272_a_running_engine_reads_the_record_afresh(world):
    """With an engine running in A, `git remote set-head origin feature` makes the next `tessr status` read
    `origin/feature`, and `git remote set-head origin main` makes the one after it read `origin/main` again, the same
    engine serving."""
    a = converged(world).a
    started = world.tessr(a, "status", "--json")
    assert started.code == 0, started.out + started.err
    pid = json.loads((a / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    world.git(a, "remote", "set-head", "origin", "feature")
    moved = world.tessr(a, "status", "--json")
    assert moved.code == 0, moved.out + moved.err
    assert moved.json()["configuration"]["commit"] == world.git(a, "rev-parse", "origin/feature"), moved.out
    world.git(a, "remote", "set-head", "origin", "main")
    back = world.tessr(a, "status", "--json")
    assert back.code == 0, back.out + back.err
    assert back.json()["configuration"]["commit"] == world.git(a, "rev-parse", "origin/main"), back.out
    assert json.loads((a / ".git/tessera/engine.json").read_text("utf-8"))["pid"] == pid, "another engine answered"


# -- convergence asks the remote ----------------------------------------------------------------------------------

def test_ac272_convergence_asks_the_remotes_head_before_it_writes_a_ledger_ref(world):
    """`origin/main` declaring a Registry with no Ledger: with the bare remote's HEAD set to `feature` while A records
    `main`, `converge --plan` and `converge` refuse at `refs/remotes/origin/HEAD`, found `feature`, expected `main`;
    with it set to a branch it does not hold, they refuse at the same place, found saying so; no Ledger ref is
    written."""
    fixture = converged(world)
    a, remote = fixture.a, fixture.remote
    world.write_config(a, config(second=True))
    world.commit_all(a, "declare design-notes")
    world.git(a, "push", "-q", "origin", "main")
    before = ledger_bytes(world, a, remote)
    assert "design-notes" not in before[0], "design-notes has no Ledger on the remote yet"
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/feature")
    for argv in (("setup", "converge", "--plan"), ("setup", "converge",)):
        result = world.tessr(a, *argv, "--json")
        assert result.code == 1, (argv, result.out, result.err)
        errors = refused(result)
        assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], \
            (argv, errors)
        error = errors[0]
        assert names(error["found"], "feature") and names(error["expected"], "main"), (argv, error)
        assert not names(error["expected"], "feature"), (argv, error)
        assert SET_HEAD in error["next"], (argv, error["next"])
    assert ledger_bytes(world, a, remote) == before, "a Ledger ref was written past a remote naming another HEAD"
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/none")
    for argv in (("setup", "converge", "--plan"), ("setup", "converge",)):
        result = world.tessr(a, *argv, "--json")
        assert result.code == 1, (argv, result.out, result.err)
        errors = refused(result)
        assert [(error["code"], error["location"]) for error in errors] == [("E-CONFIG-SOURCE", AT_RECORD)], \
            (argv, errors)
        assert "no branch" in errors[0]["found"], (argv, errors[0])
        assert errors[0]["next"].endswith("; if it is a bare repository: git -C <its path> symbolic-ref HEAD "
                                          "refs/heads/main"), (argv, errors[0]["next"])
    assert ledger_bytes(world, a, remote) == before, "a Ledger ref was written past a remote naming no branch"
    head = world.git(a, "symbolic-ref", "HEAD")
    route = errors[0]["next"].rsplit(": ", 1)[1].replace("<its path>", shlex.quote(str(remote)))
    ran = run_bounded(["sh", "-c", route], cwd=a, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stderr
    assert (world.git(remote, "symbolic-ref", "HEAD"), world.git(a, "symbolic-ref", "HEAD")) == (
        "refs/heads/main", head), "the route run in the clone moved the remote's HEAD, never the clone's own"


def test_ac272_a_convergence_that_writes_no_ledger_ref_does_not_ask_the_remote(world):
    """With every declared Registry's Ledger present and stamped, `mint` in A grants one number while the bare
    remote's HEAD names `feature`."""
    fixture = converged(world)
    world.git(fixture.remote, "symbolic-ref", "HEAD", "refs/heads/feature")
    minted = world.tessr(fixture.a, "mint", "dec", "Second", "--json")
    assert minted.code == 0, minted.out + minted.err
    assert minted.json()["id"] == "DEC-2", minted.out


# -- Local mode ---------------------------------------------------------------------------------------------------

def test_ac272_local_mode_reads_its_key_whatever_branch_is_checked_out(world):
    """With no remote, a configuration declaring `default_branch = "trunk"`, committed and converged on `trunk`:
    `status` and `check --tree worktree` exit 0 on a branch `feature` of `trunk`."""
    repo = world.repo("solo")
    world.git(repo, "switch", "-q", "-c", "trunk")
    world.write_config(repo, DECLARED.replace('name = "heads"\n', 'name = "heads"\ndefault_branch = "trunk"\n') +
                       '\n[allocator]\nremote = ""\n', remote=None)
    world.commit_all(repo, "Declare Tessera registries")
    done = world.tessr(repo, "setup", "converge", "--json")
    assert done.code == 0, done.out + done.err
    world.git(repo, "switch", "-q", "-c", "feature")
    for argv in (("status",), ("check", "--tree", "worktree")):
        result = world.tessr(repo, *argv, "--json")
        assert result.code == 0, (argv, result.out, result.err)
