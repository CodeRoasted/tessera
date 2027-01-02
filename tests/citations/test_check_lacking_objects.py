"""What `tessr` answers in a clone that lacks an object: the answer of a clone that holds it, or `E-GIT`, and nothing is
remembered of the lack (AC-638). Through the command line, on `support.hiding`'s fixture."""

from __future__ import annotations

import re
import shlex
import shutil
from pathlib import Path

import pytest

from support.catfile import GitLog, git_dir_of
from support.hiding import NAME_GONE, NO_SECTION, RETITLED_SINCE, UNKNOWN, hiding_fixture, partial_clone, whole_clone
from support.lacking import ASKS, ask, egit, emptied, ended, forgotten, git_first, loose, not_way_out, wrong
from support.objectview import OBJECT_COMMANDS
from support.scopes import CITING, landed, scopes_fixture
from support.view import ok
from support.world import World, remove_tree, run_bounded, write_lf, deletable

SHARDS = 8
DEFAULT = ("check", "--tree", "default")


def on_a_topic(world: World, name: str = "damaged") -> Path:
    """A whole clone on a branch with a commit of its own and an edit, each object of its store a file."""
    repo = whole_clone(world, hiding_fixture(world), name)
    world.git(repo, "checkout", "-q", "-b", "topic")
    plan = repo / "docs/plan.md"
    write_lf(plan, plan.read_text("utf-8") + "More, by SPEC-1.99.\n")
    world.git(repo, "commit", "-q", "--no-verify", "-am", "of the topic")
    write_lf(plan, plan.read_text("utf-8") + "Not staged, SPEC-1.98.\n")
    return repo


def share(paths: dict[str, Path], shard: int, of: int) -> list[tuple[str, Path]]:
    return list(paths.items())[shard::of]


def without_each(world: World, repo: Path, objects: list[tuple[str, Path]], how: str, asks) -> tuple[list[str], int]:
    """Each of `objects` taken away or emptied in turn, the index emptied and a new engine started: what was wrong of
    the answers, and of the same engine's once the object is there; and how many answers were `E-GIT`."""
    wanted = ask(world, repo, asks)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    bad, refusals = [], 0
    for oid, path in objects:
        aside = repo / ".git/one-object"
        forgotten(world, repo)
        shutil.copyfile(path, aside)
        deletable(path).unlink() if how == "taken away" else emptied(path)
        try:
            found = ask(world, repo, asks)
        finally:
            deletable(path).unlink(missing_ok=True)
            aside.rename(path)
        bad += [f"{oid} {how}: {line}" for line in wrong(found, wanted, oid)]
        lacked = tuple(argv for argv, answer in found.items() if egit(answer))
        refusals += len(lacked)
        if lacked:
            after = ask(world, repo, lacked)
            bad += [f"{oid} there again: {' '.join(argv)}: {after[argv][1][:200]}" for argv in lacked
                    if after[argv] != wanted[argv]]
    return bad, refusals


@pytest.mark.parametrize("how", ["taken away", "left empty"])
@pytest.mark.parametrize("shard", range(SHARDS))
def test_each_object_that_a_clone_lacks_is_refused_or_changes_nothing(world, shard, how):
    # refs: AC-638
    repo = on_a_topic(world)
    bad, refusals = without_each(world, repo, share(loose(world, repo / ".git"), shard, SHARDS), how, ASKS)
    assert bad == [], "\n".join(bad)
    assert refusals, "no answer missed an object: the trial proves nothing"


@pytest.mark.parametrize("how", ["taken away", "left empty"])
@pytest.mark.parametrize("shard", range(4))
def test_each_object_that_a_scope_s_store_lacks_is_refused_or_changes_nothing(world, shard, how):
    # refs: AC-638
    repo = scopes_fixture(world).priv
    landed(world, repo, {CITING: "# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9 and pub::@-1.7.\n"}, "notes")
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    objects = loose(world, repo / ".git/tessera/scopes/pub.git")
    bad, refusals = without_each(world, repo, share(objects, shard, 4), how, (("check", "--fetched", "--tree", "default"),))
    assert bad == [], "\n".join(bad)
    assert refusals, "no answer missed an object: the trial proves nothing"


# -- a clone that borrows, and where git runs -------------------------------------------------------------------------

PAST = ("check", "--tree", "HEAD~2")
ASKED = (DEFAULT, ("find", "spec", "body", "--tree", "default"), ("brief", "SPEC-1", "--tree", "default"), PAST)


def test_a_clone_shared_from_a_partial_one_is_refused_what_neither_holds_and_nothing_is_remembered(world):
    # refs: AC-638, ADR-29.2.5
    """Its configuration sets no filter: nothing says that it lacks an object but the object. Once the objects are there,
    the engine that refused gives the wanted answers, and so does a new one that keeps the index."""
    source = hiding_fixture(world)
    wanted = ask(world, whole_clone(world, source, "whole"), ASKED)
    assert all(f'"{code}"' in wanted[DEFAULT][1] for code, _ in (UNKNOWN, NO_SECTION, NAME_GONE, RETITLED_SINCE)), wanted
    partial, repo = partial_clone(world, source, "partial", "blob:none"), world.root / "shared"
    world.git(world.root, "clone", "-q", "--shared", str(partial), str(repo))
    world.git(repo, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
    world.clones.append(repo)
    assert "partialclonefilter" not in world.git(repo, "config", "--list", "--local"), "the premise: no filter"
    found = ask(world, repo, ASKED)
    assert egit(found[PAST]), found[PAST]
    assert wrong(found, wanted) == [] and not_way_out(found) == []
    whole = run_bounded(["git", "rev-list", "--objects", "--all"], cwd=source, env=world.env, capture_output=True)
    run_bounded(["git", "cat-file", "--batch-check"], cwd=partial, env=world.env, capture_output=True,
                input=b"".join(line.split()[0] + b"\n" for line in whole.stdout.splitlines()))
    assert ask(world, repo, ASKED) == wanted, "the engine that refused"
    ended(world, repo)
    assert ask(world, repo, ASKED) == wanted, "a new engine that keeps the index"


@pytest.mark.parametrize("variable, names", [("GIT_ALTERNATE_OBJECT_DIRECTORIES", ".git/objects"),
                                             ("GIT_OBJECT_DIRECTORY", ".git/objects"), ("GIT_COMMON_DIR", ".git")])
def test_no_object_command_runs_in_the_clone(world, variable, names):
    # refs: AC-638 AC-639
    """Of an engine, then of a client that asks `HEAD` for the configuration file. Nothing leads either to the clone's
    objects, not even a variable of the user's."""
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "whole")
    wanted = ask(world, repo, ASKED)
    forgotten(world, repo)
    log, temporary = GitLog(world.root), world.root / "temporary"
    temporary.mkdir()
    env = {**log.env, "TMPDIR": str(temporary), "TEMP": str(temporary), "TMP": str(temporary),
           variable: str(repo / names)}

    def places() -> dict[str, set[str]]:
        """Where git ran each object command: `clone`, or the folder of its git directory."""
        found: dict[str, set[str]] = {}
        for call in log.calls_all():
            command = next((word for word in call["argv"] if word in OBJECT_COMMANDS), None)
            if command is not None:
                git_dir = git_dir_of(call)
                found.setdefault(command, set()).add(next(
                    (name for name, folder in (("view", repo / ".git/tessera/view"), ("temporary", temporary))
                     if git_dir.is_relative_to(folder)), "clone"))
        log.clear()
        return found

    assert ask(world, repo, ASKED, env) == wanted
    engine = places()
    assert "cat-file" in engine and engine == dict.fromkeys(engine, {"view"}), engine
    ended(world, repo)
    log.clear()
    deletable(repo / ".tessera/registries.toml").unlink()
    answer = world.tessr(repo, *DEFAULT, env=env)
    assert "E-GIT" not in answer.out + answer.err, answer
    client = places()
    assert "temporary" in client["cat-file"] and "clone" not in set().union(*client.values()), client
    assert list(temporary.iterdir()) == []


# -- failures that a command only prints -------------------------------------------------------------------------


@pytest.mark.parametrize("command", ["blame", "log", "ls-tree", "rev-list"])
@pytest.mark.parametrize("line, refused", [
    ("error: Could not read {id}", True), ("fatal: bad object {id}", True),
    ("error: something is odd here", False), ("error: packfile .git/objects/pack/pack-{id}.pack cannot be accessed", False),
    ("error: index file /a/b/pack-{id}.idx is too small", False), ("warning: {id} is odd", False)])
def test_an_error_line_refuses_only_where_it_names_an_object(world, command, line, refused):
    # refs: AC-638
    repo = hiding_fixture(world)
    wanted = ask(world, repo, (DEFAULT,))
    forgotten(world, repo)
    env = git_first(world, KLEIO_LINE=line.format(id=world.git(repo, "rev-parse", "HEAD")), KLEIO_ONLY=command)
    found = ask(world, repo, (DEFAULT,), env)
    assert Path(env["KLEIO_MARK"]).exists(), f"check asks no git {command} here: the line was never printed"
    if refused:
        assert egit(found[DEFAULT]), found
    else:
        assert found == wanted


@pytest.mark.parametrize("lost", ["behind a citing line", "on the way to the base"])
def test_a_commit_that_git_only_says_it_cannot_read_is_refused(world, lost):
    # refs: AC-638
    """`git blame` then exits 0, and `git merge-base` of 2.34.1 exits 1, as where there is no common ancestor."""
    repo = on_a_topic(world)
    objects = loose(world, repo / ".git")
    path = {"behind a citing line": "docs/plan.md", "on the way to the base": "docs/bad.md"}[lost]
    commit = world.git(repo, "log", "--format=%H", "--diff-filter=A", "main", "--", path)
    if lost == "on the way to the base":
        for at in range(3):
            world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", f"on {at}")
        commit = world.git(repo, "rev-parse", "HEAD~1")
        objects = loose(world, repo / ".git")
    forgotten(world, repo)
    deletable(objects[commit]).unlink()
    found = ask(world, repo, (("check", "--tree", "worktree"),))
    error = egit(found[("check", "--tree", "worktree")])
    assert error and commit in error["found"], found


# -- a whole clone that git complains of ---------------------------------------------------------------------------


def stale_alternate(world: World, repo: Path, where: str) -> None:
    write_lf(repo / ".git/objects/info/alternates", f"{where}\n")


def damaged_graph(world: World, repo: Path) -> None:
    world.git(repo, "commit-graph", "write", "--reachable")
    graph = repo / ".git/objects/info/commit-graph"
    data = graph.read_bytes()
    deletable(graph).unlink()
    graph.write_bytes(b"XXXX" + data[4:])


def second_pack(world: World, repo: Path) -> None:
    """A second pack of the same objects, whose index a crash left empty."""
    packs = repo / ".git/objects/pack"
    listed = world.git(repo, "rev-list", "--objects", "--all").splitlines()[:3]
    before = set(packs.glob("*.idx"))
    run_bounded(["git", "pack-objects", "-q", str(packs / "pack")], cwd=repo, env=world.env, check=True, capture_output=True,
                input="".join(line.split()[0] + "\n" for line in listed).encode())
    (index,) = set(packs.glob("*.idx")) - before
    emptied(index)


HARMLESS = {"an absolute alternate": lambda world, repo: stale_alternate(world, repo, str(world.root / "gone/objects")),
            "a relative alternate": lambda world, repo: stale_alternate(world, repo, "../../../gone/objects"),
            "a damaged commit-graph": damaged_graph, "a second pack": second_pack}


@pytest.mark.parametrize("what", list(HARMLESS))
def test_a_whole_clone_that_git_complains_of_answers_as_before(world, what):
    # refs: AC-638
    repo = whole_clone(world, hiding_fixture(world), "whole")
    wanted = ask(world, repo)
    forgotten(world, repo)
    HARMLESS[what](world, repo)
    complained = run_bounded(["git", "log", "-1", "HEAD"], cwd=repo, env=world.env, capture_output=True).stderr
    complained += run_bounded(["git", "cat-file", "-e", "0" * 39 + "1"], cwd=repo, env=world.env, capture_output=True).stderr
    assert re.search(rb"^(error|warning):", complained, re.MULTILINE), f"git complains of nothing: {complained!r}"
    assert ask(world, repo) == wanted
    if "alternate" in what:
        forgotten(world, repo)
        deletable(loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]).unlink()
        assert egit(ask(world, repo, (DEFAULT,))[DEFAULT]), "an object that is lost beside it"


def test_the_next_line_repairs_a_scope_s_store(world):
    # refs: AC-638
    asked = (("check", "--fetched", "--tree", "default"),)
    repo = scopes_fixture(world).priv
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    store = repo / ".git/tessera/scopes/pub.git"
    wanted = ask(world, repo, asked)
    forgotten(world, repo)
    cited = world.git(store, "ls-tree", "-r", "refs/tessera/tip", "docs/adr").splitlines()[0].split()[2]
    deletable(loose(world, store)[cited]).unlink()
    error = egit(ask(world, repo, asked)[asked[0]])
    assert error and error["next"] == f"delete the folder {shlex.quote(str(store))}, then run: tessr system fetch", error
    remove_tree(store)
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    assert ask(world, repo, asked) == wanted
