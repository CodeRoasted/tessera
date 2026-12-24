"""AC-471: every push of a Ledger commit names the commit its builder read on the remote, and lands only there.

The change is injected by the test's git, first on the PATH of the engine the command starts: before the command's
first push of the Ledger of `dec`, once, it makes the change on the remote, then runs the push, and records the
remote's refs under refs/tessera/ right after it. Every push the engine runs is recorded with its arguments, so the
form of each is read from what git was given, never from what the engine says it ran."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from support.appending import APPEND
from support.world import EXAMPLE_REGISTRIES, command_shim, local_repo_with, path_first, run_bounded

REF = "refs/tessera/alloc/dec"
LEASE = "--force-with-lease="

WRAPPER = APPEND + '''"""The test's git (tests/registries/test_allocator_lease.py): every git it is given runs as its child, since a Windows
exec starts a new process and exits, so its parent would read the exit code before the git ends."""
import json, os, subprocess, sys

REAL, LOG, GUARD, REMOTE, REF = {real!r}, {log!r}, {guard!r}, {remote!r}, {ref!r}
CHANGE = {change!r}


def command(args):
    rest = list(args)
    while rest and rest[0].startswith("-"):
        if rest.pop(0) in ("-C", "-c"):
            rest.pop(0)
    return rest[0] if rest else None


def refs():
    out = subprocess.run([REAL, "-C", REMOTE, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/"],
                         capture_output=True, text=True, check=True).stdout
    return dict(line.split(" ", 1) for line in out.splitlines())


args = sys.argv[1:]
if command(args) != "push":
    sys.exit(subprocess.run([REAL, *args]).returncode)
first = not os.path.exists(GUARD) and any(arg.endswith(":" + REF) for arg in args)
changed = None
if first:
    open(GUARD, "w").close()
    for step in CHANGE:
        subprocess.run([REAL, "-C", REMOTE, *step], check=True, capture_output=True)
    changed = refs()
code = subprocess.run([REAL, *args]).returncode
_append(LOG, json.dumps({{"argv": args, "first": first, "changed": changed, "after": refs() if first else None,
                          "exit": code}}) + "\\n")
sys.exit(code)
'''


class Injected:
    """What one command run under the test's git did: its result, and each push it ran (`pushes`)."""

    def __init__(self, result, log: Path):
        self.result = result
        self.pushes = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []

    @property
    def first(self) -> dict:
        firsts = [push for push in self.pushes if push["first"]]
        assert len(firsts) == 1, f"expected one push of {REF} after the change, found {self.pushes}"
        return firsts[0]


def under_change(world, repo: Path, remote: Path, change: list[list[str]], *argv: str) -> Injected:
    """`tessr <argv>` in `repo`, its engine started for it under the test's git, which makes `change` (git commands
    run in `remote`) just before the command's first push of `REF`; the engine stopped before and after."""
    world.tessr(repo, "system", "engine", "stop")
    tag = f"{repo.name}-{len(list(world.root.glob('lease-*')))}"
    bin_dir = world.root / f"lease-{tag}"
    bin_dir.mkdir()
    log = world.root / f"lease-{tag}.log"
    command_shim(bin_dir, "git", WRAPPER.format(real=shutil.which("git"), log=str(log),
                                                guard=str(world.root / f"lease-{tag}.guard"), remote=str(remote),
                                                ref=REF, change=change))
    result = world.tessr(repo, *argv, env={"PATH": path_first(bin_dir, world.env["PATH"])})
    world.tessr(repo, "system", "engine", "stop")
    return Injected(result, log)


def leases(argv: list[str]) -> dict[str, str]:
    return dict(arg[len(LEASE):].split(":", 1) for arg in argv if arg.startswith(LEASE))


def refspecs(argv: list[str]) -> list[str]:
    """The refspecs of a push's `argv`, as git reads them: the operands after `push` and after the repository, so a
    path given to `-C` or a repository's, `C:\\...` on Windows, is never read as one."""
    operands = [arg for arg in argv[argv.index("push") + 1:] if not arg.startswith("-")]
    return operands[1:]


def exact(world, repo: Path, injected: Injected) -> None:
    """AC-471's last clause, over every push the command ran: each names the commit it expects for every ref it
    writes, empty where it expects no ref; the commit it pushes to a Ledger ref descends from that commit (its child for
    a mint or a reset, several commits ahead for a publish) or, with no ref expected, creates the ref, whatever its
    history; none carries `--force`, and none a lease with no expected value."""
    assert injected.pushes, "the command ran no push"
    for push in injected.pushes:
        argv = push["argv"]
        assert not any(arg in ("--force", "-f") or arg.startswith("--force=") for arg in argv), argv
        assert all(":" in arg[len(LEASE):] for arg in argv if arg.startswith("--force-with-lease")), argv
        named = leases(argv)
        for refspec in refspecs(argv):
            commit, ref = refspec.split(":", 1)
            assert ref in named, f"the push of {ref} names no expected commit: {argv}"
            if not ref.startswith("refs/tessera/alloc/"):
                continue
            expected = named[ref]
            if not expected:
                continue
            below = run_bounded(["git", "merge-base", "--is-ancestor", expected, commit], cwd=repo, env=world.env,
                                capture_output=True).returncode
            assert commit != expected and below == 0, f"{commit} pushed to {ref} does not descend from {expected}"


def held(world) -> tuple[Path, Path, Path, str]:
    """A remote, clone `a` that granted DEC-1 and DEC-2, whose head is `H`, and clone `b`."""
    remote = world.seeded_remote()
    a = world.clone(remote, "a")
    for title in ("One", "Two"):
        assert world.tessr(a, "mint", "dec", title).code == 0
    b = world.clone(remote, "b")
    return remote, a, b, world.remote_refs(remote)[REF]


def change_steps(world, remote: Path, b: Path, head: str, kind: str) -> list[list[str]]:
    """The git commands, run in `remote`, that make the change `kind` to `REF`, standing at `head`."""
    if kind == "another clone's commit":
        assert world.tessr(b, "mint", "dec", "Taken by b").code == 0
        added = world.remote_refs(remote)[REF]
        world.git(remote, "update-ref", REF, head, added)
        return [["update-ref", REF, added, head]]
    if kind == "forced back":
        return [["update-ref", REF, world.git(remote, "rev-parse", f"{head}~1"), head]]
    if kind == "deleted":
        return [["update-ref", "-d", REF, head]]
    foreign = world.git(remote, "commit-tree", world.git(remote, "rev-parse", f"{head}^{{tree}}"), "-m", "another")
    return [["update-ref", REF, foreign, head]]


REGRESSIONS = ["forced back", "deleted", "another history"]
COMMANDS = {"mint": ("mint", "dec", "Three", "--json"), "retire": ("retire", "--now", "DEC-1", "--force", "--json")}


def ending(result) -> tuple:
    error = result.error() if result.code else None
    return (result.code, error and error["code"], error and error["next"])


@pytest.mark.parametrize("kind", REGRESSIONS)
@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_ac471_a_ledger_changed_between_the_fetch_and_the_push_keeps_its_value(world, command, kind):
    remote, a, b, head = held(world)
    steps = change_steps(world, remote, b, head, kind)
    worktree = world.git(a, "status", "--porcelain", "--untracked-files=all")
    for step in steps:
        world.git(remote, *step)
    before = world.tessr(a, *COMMANDS[command])
    assert before.code == 1 and before.error()["code"] == "E-ALLOC-REGRESSION", before.out
    world.git(remote, "update-ref", REF, head)
    between = under_change(world, a, remote, steps, *COMMANDS[command])
    push = between.first
    assert push["after"] == push["changed"], \
        f"the push changed the remote: as the change left it {push['changed']}, after the push {push['after']}"
    assert world.remote_refs(remote) == push["changed"], "a later push of the command changed the remote"
    assert ending(between.result) == ending(before), \
        f"made between the fetch and the push: {between.result.out}\nmade before the fetch: {before.out}"
    assert world.git(a, "status", "--porcelain", "--untracked-files=all") == worktree, "the command wrote a file"
    exact(world, a, between)


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_ac471_another_clones_commit_between_the_fetch_and_the_push_is_built_on(world, command):
    remote, a, b, head = held(world)
    steps = change_steps(world, remote, b, head, "another clone's commit")
    added = steps[0][2]
    between = under_change(world, a, remote, steps, *COMMANDS[command])
    push = between.first
    assert push["after"] == push["changed"] and push["changed"][REF] == added, push
    assert between.result.code == 0, between.result.out
    landed = world.remote_refs(remote)[REF]
    assert world.git(remote, "rev-parse", f"{landed}^") == added, "the command's commit is not a child of b's"
    if command == "mint":
        assert between.result.json()["id"] == "DEC-4", between.result.out
    else:
        assert "1\tretired\t" in world.ledger_file(remote, REF, "entries"), world.ledger_file(remote, REF, "entries")
    exact(world, a, between)


def test_ac471_the_push_that_creates_a_ledger_expects_no_ref(world):
    """The word is typed (ADR-2.2): the world gives it once for a Ledger, and `b`'s took it."""
    remote = world.seeded_remote()
    b = world.clone(remote, "b")
    assert world.tessr(b, "mint", "dec", "b's first").code == 0
    created = world.remote_refs(remote)[REF]
    world.git(remote, "update-ref", "-d", REF, created)
    a = world.clone(remote, "a")
    between = under_change(world, a, remote, [["update-ref", REF, created, ""]], "setup", "converge", "--new-ledger",
                           "dec", "--json")
    push = between.first
    assert push["after"] == push["changed"] and push["changed"][REF] == created, push
    assert between.result.code == 0, between.result.out
    assert world.git(a, "rev-parse", "refs/tessera/fetched/origin/dec") == created, "the Ledger found is not accepted"
    exact(world, a, between)


@pytest.mark.parametrize("kind", ["forced back", "deleted"])
def test_ac471_a_publication_expects_the_ledger_it_read(world, kind):
    repo = local_repo_with(world, {}, registries=EXAMPLE_REGISTRIES, name="local")
    for title in ("One", "Two", "Three"):
        assert world.tessr(repo, "mint", "dec", title).code == 0
    local = world.git(repo, "rev-parse", REF)
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, EXAMPLE_REGISTRIES)
    world.commit_all(repo, "declare the remote")
    world.git(repo, "push", "-q", "origin", "main", f"{local}~2:{REF}")
    world.record_default(repo, remote)
    read = world.git(remote, "rev-parse", REF)
    steps = ([["update-ref", REF, world.git(remote, "rev-parse", f"{read}~1"), read]] if kind == "forced back"
             else [["update-ref", "-d", REF, read]])
    between = under_change(world, repo, remote, steps, "setup", "converge", "--json")
    push = between.first
    assert push["after"] == push["changed"], push
    error = between.result.error()
    assert (between.result.code, error["code"]) == (1, "E-ALLOC-PUBLISH"), between.result.out
    exact(world, repo, between)


@pytest.mark.parametrize("kind", ["another clone's commit", "forced back", "deleted"])
def test_ac471_a_resets_push_expects_the_ledger_it_read(world, kind):
    """Forced back or deleted between the reset's read and its push, the Ledger keeps its value, and the reset is
    refused `E-RESET-MOVED`, as it is when another clone's commit lands there meanwhile."""
    remote, a, b, head = held(world)
    plan = world.tessr(a, "ledger", "reset", "dec", "--floor", "10", "--plan", "--json")
    assert plan.code == 0, plan.out
    apply = ("ledger", "reset", "dec", "--floor", "10", "--confirm", "dec", "--digest", plan.json()["digest"], "--json")
    between = under_change(world, a, remote, change_steps(world, remote, b, head, kind), *apply)
    push = between.first
    assert push["after"] == push["changed"], push
    assert not [name for name in push["after"] if name.startswith("refs/tessera/reset/")], push
    assert ending(between.result)[:2] == (1, "E-RESET-MOVED"), between.result.out
    exact(world, a, between)
