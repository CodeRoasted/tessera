"""What `tessr` answers in a clone that lacks an object: the answer of a clone that holds it, or `E-GIT`, and nothing is
remembered of the lack (AC-638). Through the command line, on `support.hiding`'s fixture."""

from __future__ import annotations

import os
import re
import shutil
from collections import Counter
from pathlib import Path

import pytest

from support.appending import APPEND
from support.catfile import GitLog, git_dir_of
from support.hiding import NAME_GONE, NO_SECTION, RETITLED_SINCE, UNKNOWN, hiding_fixture, lacks_objects, partial_clone, whole_clone
from support.lacking import ASKS, CHECKS, PATHS, PATH_IDS, ask, egit, emptied, ended, forgotten, git_first, loose, repaired, wrong
from support.objectview import OBJECT_COMMANDS
from support.scopes import CITING, landed, scopes_fixture
from support.view import ok
from support.workflow import JOB_CREDENTIAL, PrivateRepository
from support.world import World, command_shim, path_first, remove_tree, removed, run_bounded, write_lf, deletable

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


# -- partial clones ----------------------------------------------------------------------------------------------

PARTIAL = (DEFAULT, ("find", "spec", "body", "--tree", "default"), ("brief", "SPEC-1", "--tree", "default"),
           ("check", "--tree", "HEAD~2"))
FILTERS = ("blob:none", "tree:0", "tree:1", "tree:2")
"""`tree:1` holds a commit's root tree and not the trees below it: `git ls-tree -r` prints some of it, then exits 1."""


def bad_citations(answer: tuple[int, str]) -> bool:
    return all(f'"{code}"' in answer[1] for code, _ in (UNKNOWN, NO_SECTION, NAME_GONE, RETITLED_SINCE))


def wanted_of(world: World, source: Path) -> dict:
    wanted = ask(world, whole_clone(world, source, "whole"), PARTIAL)
    assert bad_citations(wanted[DEFAULT]), wanted[DEFAULT]
    return wanted


@pytest.mark.parametrize("misled", [False, True], ids=["alone", "with settings and replace refs"])
@pytest.mark.parametrize("filtered", FILTERS)
def test_a_partial_clone_answers_as_a_whole_one(world, filtered, misled):
    # refs: AC-638
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    repo = partial_clone(world, source, "partial", filtered)
    assert lacks_objects(world, repo), "the clone holds every object: the case proves nothing"
    if misled:
        def held(revision: str) -> str:
            return world.git(source, "rev-parse", revision)

        introduced = world.git(source, "log", "--format=%H", "--diff-filter=A", "--", "docs/plan.md")
        another = world.git(repo, "commit-tree", held("HEAD^{tree}"), "-p", held(f"{introduced}~1"), "-m", "another text")
        for old, new in {held("HEAD~2:docs/names.md"): held("HEAD:docs/names.md"),
                         held("HEAD~2^{tree}"): held("HEAD^{tree}"), introduced: another}.items():
            world.git(repo, "update-ref", f"refs/replace/{old}", new)
        world.git(repo, "config", "log.follow", "true")
        world.git(repo, "config", "log.showRoot", "false")
    assert ask(world, repo, PARTIAL) == wanted


@pytest.mark.parametrize("filtered", ["blob:none", "tree:0"])
def test_a_clone_that_borrows_from_a_partial_mirror_answers_as_a_whole_one(world, filtered):
    # refs: AC-638
    """It holds no pack from its promisor remote: nothing in its own store says that it is partial."""
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    for name in ("allowFilter", "allowAnySHA1InWant"):
        world.git(source, "config", f"uploadpack.{name}", "true")
    mirror, repo = world.root / "mirror.git", world.root / "borrower"
    world.git(world.root, "clone", "-q", "--mirror", f"--filter={filtered}", source.as_uri(), str(mirror))
    world.git(world.root, "clone", "-q", "--no-checkout", f"--filter={filtered}", "--reference", str(mirror),
              source.as_uri(), str(repo))
    for line in world.git(mirror, "for-each-ref", "--format=%(objectname) %(refname)", "refs/tessera/").splitlines():
        oid, ref = line.split()
        world.git(repo, "update-ref", ref, oid)
    assert not list((repo / ".git/objects/pack").glob("*.promisor")), "the clone holds a promised pack: not the case"
    world.git(repo, "checkout", "-q", "main")
    world.clones.append(repo)
    assert ask(world, repo, PARTIAL) == wanted


@pytest.mark.parametrize("case", ["its remote gone, blob:none", "its remote gone, tree:0", "shared from a partial clone"])
def test_an_object_that_no_remote_gives_is_refused_and_nothing_is_remembered(world, case):
    # refs: AC-638
    """Refused `E-GIT`; then, once the object can be had, by the engine that refused and by a new one that keeps the
    index, the wanted answers."""
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    partial = partial_clone(world, source, "partial", "tree:0" if "tree:0" in case else "blob:none")
    repo = partial
    if case.startswith("shared"):
        repo = world.root / "shared"
        world.git(world.root, "clone", "-q", "--shared", str(partial), str(repo))
        world.git(repo, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
        world.clones.append(repo)
    source.rename(world.root / "gone")
    found = ask(world, repo, PARTIAL)
    assert egit(found[("check", "--tree", "HEAD~2")]), found[("check", "--tree", "HEAD~2")]
    assert wrong(found, wanted) == []
    (world.root / "gone").rename(source)
    if case.startswith("shared"):
        whole = run_bounded(["git", "rev-list", "--objects", "--all"], cwd=source, env=world.env, capture_output=True)
        run_bounded(["git", "cat-file", "--batch-check"], cwd=partial, env=world.env, capture_output=True,
                    input=b"".join(line.split()[0] + b"\n" for line in whole.stdout.splitlines()))
    assert ask(world, repo, PARTIAL) == wanted, "the engine that refused"
    ended(world, repo)
    assert ask(world, repo, PARTIAL) == wanted, "a new engine that keeps the index"


@pytest.mark.parametrize("variable, names", [("GIT_ALTERNATE_OBJECT_DIRECTORIES", ".git/objects"),
                                             ("GIT_OBJECT_DIRECTORY", ".git/objects"), ("GIT_COMMON_DIR", ".git")])
@pytest.mark.parametrize("filtered", ["blob:none", "tree:0"])
def test_no_object_command_and_no_fetch_of_an_object_runs_in_the_clone(world, filtered, variable, names):
    # refs: AC-638 AC-639
    """Of an engine, then of a client that asks `HEAD` for the configuration file: git fetches what it lacks into an
    empty repository, which is gone once the request has ended. Nothing leads it to the clone's objects, not even a
    variable of the user's."""
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    repo = partial_clone(world, source, "partial", filtered)
    log, temporary = GitLog(world.root), world.root / "temporary"
    temporary.mkdir()
    env = {**log.env, "TMPDIR": str(temporary), "TEMP": str(temporary), "TMP": str(temporary),
           variable: str(repo / names)}
    (repo / ".git/tessera/view/.fetch.1.1").mkdir(parents=True)  # as an engine that was killed leaves it
    views = repo / ".git/tessera/view"

    def places(of: str) -> dict[str, set[str]]:
        """Where git ran each object command and each fetch: `clone`, or the folder of its git directory."""
        found: dict[str, set[str]] = {}
        for call in log.calls_all():
            command = next((word for word in call["argv"] if word in OBJECT_COMMANDS or word == "fetch"), None)
            if command is not None:
                git_dir = git_dir_of(call)
                inside = next((name for name, folder in (("view", views), ("temporary", temporary))
                               if git_dir.is_relative_to(folder)), "clone")
                found.setdefault(command, set()).add(inside)
                if command == "fetch":
                    led = {"GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR"} & call["env"].keys()
                    assert not led, f"{of}: a fetch that reads the clone's objects, by {led}"
        log.clear()
        return found

    assert ask(world, repo, PARTIAL, env) == wanted
    engine = places("the engine")
    assert "fetch" in engine and "cat-file" in engine, engine
    assert engine == dict.fromkeys(engine, {"view"})
    assert [path.name for path in views.iterdir() if path.name.startswith(".")] == []
    lost = world.git(repo, "rev-parse", "HEAD:.tessera/registries.toml")
    ended(world, repo)
    deletable(loose(world, repo / ".git")[lost]).unlink()
    deletable(repo / ".tessera/registries.toml").unlink()
    asked = world.tessr(repo, *DEFAULT, env=env)
    assert "E-GIT" not in asked.out + asked.err, asked
    client = places("the client")
    assert client["fetch"] == {"temporary"} and "clone" not in set().union(*client.values()), client
    assert list(temporary.iterdir()) == []


@pytest.mark.parametrize("how", ["two promisor remotes, the first without the objects",
                                 "a clone of an older git, with extensions.partialClone alone"])
def test_a_partial_clone_asks_each_remote_that_its_configuration_calls_a_promisor(world, how):
    # refs: AC-638
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    repo = partial_clone(world, source, "partial", "blob:none")
    if how.startswith("two"):
        world.git(repo, "remote", "set-url", "origin", str(world.bare("empty.git")))
        world.git(repo, "remote", "add", "hub", source.as_uri())
        world.git(repo, "config", "remote.hub.promisor", "true")
    else:
        world.git(repo, "config", "--unset", "remote.origin.promisor")
        world.git(repo, "config", "core.repositoryFormatVersion", "1")
        world.git(repo, "config", "extensions.partialClone", "origin")
    assert lacks_objects(world, repo), "the clone holds every object: the case proves nothing"
    assert ask(world, repo, PARTIAL) == wanted


@pytest.mark.parametrize("filtered", ["blob:none", "tree:0"])
def test_an_old_version_that_the_remote_has_lost_and_no_answer_needs_changes_no_answer(world, filtered):
    # refs: AC-638
    """Every line of the document was written again, twice. Its first version is only listed, to save turns."""
    source = hiding_fixture(world)
    cited = (source / "docs/bad.md").read_text("utf-8")
    for text in ("# First\n\nNothing of it is left.\n", "# Second\n\nNor of this one.\n", cited, f"{cited}\nOne line more.\n"):
        write_lf(source / "docs/old.md", text)
        world.git(source, "add", "docs/old.md")
        world.git(source, "commit", "-q", "--no-verify", "-m", "a version")
    wanted = wanted_of(world, source)
    repo = partial_clone(world, source, "partial", filtered)
    deletable(loose(world, source / ".git")[world.git(source, "rev-parse", "HEAD~3:docs/old.md")]).unlink()
    assert ask(world, repo, PARTIAL) == wanted


VERSIONS = 200
FAILING = """import os, subprocess, sys
argv = sys.argv[1:]
code = subprocess.run([os.environ["KLEIO_REAL_GIT"], *argv]).returncode
if code and {"blame", "diff-tree", "log", "ls-tree", "rev-list", "show"} & set(argv):
    _append(os.environ["KLEIO_MARK"], " ".join(argv) + "\\n")
sys.exit(code)
"""


def test_a_command_that_reads_a_long_history_fails_few_times(world):
    # refs: AC-638
    """After each failure one fetch brings all that the history lacks, not the one tree that git names. With
    `--filter=blob:none` no command fails here: the texts are read one by one."""
    source = hiding_fixture(world)
    path = source / "docs/spec/SPEC-1.md"
    text = path.read_text("utf-8")
    for at in range(VERSIONS):
        write_lf(path, f"{text}\nVersion {at}.\n")
        world.git(source, "commit", "-q", "--no-verify", "-am", f"version {at}")
    wanted = ask(world, whole_clone(world, source, "healthy"), (DEFAULT,))
    repo = partial_clone(world, source, "partial", "tree:0")
    command_shim(world.root / "counting", "git", APPEND + FAILING)
    mark, real = world.root / "counted", shutil.which("git")
    env = {"PATH": path_first(world.root / "counting", os.environ["PATH"]), "KLEIO_REAL_GIT": real, "KLEIO_MARK": str(mark)}
    assert ask(world, repo, (DEFAULT,), env) == wanted
    turns = Counter(mark.read_text("utf-8").splitlines())
    assert turns and max(turns.values()) <= 4, turns


@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
@pytest.mark.parametrize("filtered", ["blob:none", "tree:0"])
def test_a_partial_clone_whose_origin_is_a_relative_path_answers_as_a_whole_one(world, filtered, where):
    # refs: AC-638
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    repo = tree = partial_clone(world, source, "partial", filtered)
    if where == "a linked worktree":
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "beside", str(tree))
        world.clones.append(tree)
    world.git(repo, "remote", "set-url", "origin", os.path.relpath(source, repo))
    assert lacks_objects(world, repo), "the clone holds every object: the case proves nothing"
    assert ask(world, tree, PARTIAL) == wanted


# -- failures that a command only prints -------------------------------------------------------------------------


LOGIN = f"Authorization: Basic {JOB_CREDENTIAL}"


def with_the_login(world: World, how: str) -> dict[str, str]:
    """The variables by which a command alone holds the login: those of `GIT_CONFIG_COUNT`, or the one that `git -c` gives
    the commands that it runs."""
    if how == "GIT_CONFIG_COUNT":
        return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": LOGIN}
    told = world.git(world.root, "-c", f"http.extraHeader={LOGIN}", "-c", "alias.told=!printf %s \"$GIT_CONFIG_PARAMETERS\"", "told")
    assert LOGIN in told, told
    return {"GIT_CONFIG_PARAMETERS": told}


@pytest.mark.parametrize("how", ["GIT_CONFIG_COUNT", "git -c"])
def test_a_partial_clone_whose_remote_asks_for_a_login_uses_that_of_the_command(world, how):
    # refs: AC-638
    source = hiding_fixture(world)
    wanted = wanted_of(world, source)
    repo = partial_clone(world, source, "partial", "blob:none")
    with PrivateRepository(source) as served:
        world.git(repo, "remote", "set-url", "origin", served.url)
        assert any(egit(answer) for answer in ask(world, repo, PARTIAL).values()), "the premise: the remote asks for a login"
        assert ask(world, repo, PARTIAL, with_the_login(world, how)) == wanted


@pytest.mark.parametrize("how", ["GIT_CONFIG_COUNT", "git -c"])
def test_a_scope_s_store_whose_promisor_asks_for_a_login_uses_that_of_the_command(world, how):
    # refs: AC-638
    scopes, asked = scopes_fixture(world), (("check", "--fetched", "--tree", "default"),)
    repo, store = scopes.priv, scopes.priv / ".git/tessera/scopes/pub.git"
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    wanted = ask(world, repo, asked)
    oid = world.git(scopes.pub, "rev-parse", "origin/main:" + next(
        path for path in world.git(scopes.pub, "ls-tree", "-r", "--name-only", "origin/main", "docs/adr/").splitlines()))
    forgotten(world, repo)
    loose(world, store)[oid].unlink()
    assert egit(ask(world, repo, asked)[asked[0]]), "the premise: the check reads the object"
    forgotten(world, repo)
    world.git(scopes.pub_remote, "config", "uploadpack.allowAnySHA1InWant", "true")
    world.git(scopes.pub_remote, "config", "uploadpack.allowFilter", "true")
    with PrivateRepository(scopes.pub_remote) as served:
        for key, value in (("url", served.url), ("promisor", "true")):
            world.git(repo, "--git-dir", str(store), "config", f"remote.origin.{key}", value)
        assert ask(world, repo, asked, with_the_login(world, how)) == wanted
    assert world.git(repo, "--git-dir", str(store), "cat-file", "-t", oid) == "blob", "the store holds it again"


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


# -- the `next:` repairs ---------------------------------------------------------------------------------------------


def repairs(world: World, repo: Path, wanted: dict, asks, turns: int = 1, lent: str | None = None) -> list[str]:
    """`asks` refused `E-GIT`, the printed `next:` run, at most `turns` times: the wanted answers follow, and the
    clone's configuration is the same bytes. The commands run."""
    config, ran = (repo / ".git/config").read_bytes(), []
    for turn in range(turns + 1):
        found = ask(world, repo, asks)
        error = next((error for answer in found.values() if (error := egit(answer))), None)
        if error is None:
            break
        assert turn < turns, f"still refused after {ran}: {error}"
        ran += repaired(world, repo, error["next"], lent)
    assert ran, f"nothing was refused: {found}"
    assert found == wanted, ran
    assert (repo / ".git/config").read_bytes() == config, f"the configuration changed by {ran}"
    return ran


OBJECTS = {"blob": "HEAD:docs/bad.md", "tree": "HEAD:docs", "commit": "HEAD~1"}


@pytest.mark.parametrize("spelled", ["a path", "a URL"])
@pytest.mark.parametrize("kind", list(OBJECTS))
@pytest.mark.parametrize("clone", ["whole", "partial"])
def test_the_next_line_brings_an_object_that_was_lost(world, clone, kind, spelled):
    # refs: AC-638
    """In the partial clone the remote was away when it was asked, and is back when the line is run."""
    source = hiding_fixture(world)
    wanted = ask(world, whole_clone(world, source, "healthy"), CHECKS)
    if clone == "whole":
        repo = whole_clone(world, source, "lossy")
        path = loose(world, repo / ".git")[world.git(repo, "rev-parse", OBJECTS[kind])]
        deletable(path).unlink()
    else:
        repo = partial_clone(world, source, "lossy", "tree:0" if kind != "blob" else "blob:none")
        if kind == "commit":
            deletable(loose(world, repo / ".git")[world.git(source, "rev-parse", OBJECTS[kind])]).unlink()
    world.git(repo, "remote", "set-url", "origin", str(source) if spelled == "a path" else source.as_uri())
    asks = CHECKS
    if clone == "partial" and kind != "commit":  # what the tip needs was fetched with the checkout: ask an older commit
        asks = (("check", "--tree", "HEAD~2"),)
        wanted = ask(world, world.root / "healthy", asks)
    source.rename(world.root / "away")
    refused = ask(world, repo, asks)
    assert any(egit(answer) for answer in refused.values()), refused
    (world.root / "away").rename(source)
    error = next(error for answer in refused.values() if (error := egit(answer)))
    ran = repaired(world, repo, error["next"])
    assert any(" origin " in line for line in ran), ran
    config = (repo / ".git/config").read_bytes()
    assert ask(world, repo, asks) == wanted, ran
    assert (repo / ".git/config").read_bytes() == config


@pytest.mark.parametrize("case", ["shared", "no remote", "an empty file", "an empty file, a stale alternate",
                                  "taken away, a stale alternate"])
def test_the_next_line_repairs_a_clone_with_another_repository(world, case):
    # refs: AC-638
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "lossy")
    lent, objects = None, loose(world, repo / ".git")
    if case == "shared":
        lender, repo = repo, world.root / "shared"
        world.git(world.root, "clone", "-q", "--shared", str(lender), str(repo))
        world.git(repo, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
        world.clones.append(repo)
        lent = str(source)
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    if case == "no remote":
        world.git(repo, "remote", "remove", "origin")
        world.git(repo, "config", "tessera.kleio", "kept")
        lent = source.as_uri()
        wanted = ask(world, repo, CHECKS)
        forgotten(world, repo)
    path = objects[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]
    lost = world.git(repo, "rev-parse", "HEAD:docs/bad.md")
    emptied(path) if "empty" in case else deletable(path).unlink()
    if "alternate" in case:
        stale_alternate(world, repo, str(world.root / "nowhere/objects"))
    repairs(world, repo, wanted, CHECKS, lent=lent)
    aside = repo / f".git/{lost}.aside"
    assert ([path.name for path in aside.iterdir()] if aside.exists() else None) == ([lost[2:]] if "empty" in case else None), "the file that git cannot read is not where the contract puts it"


def lost_tree(world: World, repo: Path) -> str:
    """The tree of a commit that `git log` and `git blame` walk: their failure names the commit."""
    tree = world.git(repo, "rev-parse", "HEAD~2^{tree}")
    deletable(loose(world, repo / ".git")[tree]).unlink()
    return tree


def test_the_next_line_brings_a_tree_that_git_does_not_name(world):
    # refs: AC-638
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    world.git(repo, "repack", "-q", "-a", "-d")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    tree = lost_tree(world, repo)
    error = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))
    assert tree in error["found"] and tree in error["next"], "the commit that git names is there: its tree is not"
    repairs(world, repo, wanted, CHECKS)


def with_a_multi_pack_index(world: World, repo: Path, also: str, chain: bool) -> list[Path]:
    """The store of `repo` with a multi-pack-index, or a chain of them, over its packs, and a cited document's file
    taken away or left empty; the files of the index."""
    packs = repo / ".git/objects/pack"
    if also == "nothing":
        world.git(repo, "repack", "-q", "-a", "-d")
    else:  # every object a file, and one of them in a pack too
        path = loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]
        tip = world.git(repo, "rev-parse", "HEAD") + "\n"
        run_bounded(["git", "pack-objects", "-q", str(packs / "pack")], cwd=repo, env=world.env, input=tip.encode(),
                    capture_output=True, check=True)
        deletable(path).unlink() if also == "an object taken away" else emptied(path)
    written = run_bounded(["git", "multi-pack-index", "write", *(["--incremental"] if chain else [])], cwd=repo,
                          env=world.env, capture_output=True)
    if chain and not (packs / "multi-pack-index.d").is_dir():
        pytest.skip(f"this git writes no chain: {written.stderr!r}")
    return [path for path in packs.rglob("multi-pack-index*") if path.is_file() and "chain" not in path.name]


@pytest.mark.parametrize("also", ["nothing", "an object taken away", "an object left empty"])
@pytest.mark.parametrize("how", ["its second half", "every byte", "a chain"])
def test_the_next_line_moves_a_damaged_multi_pack_index_aside(world, how, also):
    # refs: AC-638
    """A damaged one can stop the fetch itself, and git does not always name it: each line first moves it into the git
    directory, where its bytes are kept."""
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "lossy")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    listed = with_a_multi_pack_index(world, repo, also, how == "a chain")
    assert listed, "no multi-pack-index was written"
    damaged = []
    for path in listed:
        data = path.read_bytes()
        whole = len(data) // 2 if how == "its second half" else 0
        deletable(path).unlink()
        path.write_bytes(data[:whole] + bytes(len(data) - whole))
        damaged.append(path.read_bytes())
    found = ask(world, repo, CHECKS)
    if not any(egit(answer) for answer in found.values()):
        assert also == "nothing" and found == wanted, "git does without the damaged multi-pack-index"
        return
    ran = repairs(world, repo, wanted, CHECKS, turns=2)
    aside = repo / ".git" / ("multi-pack-index.d.aside" if how == "a chain" else "multi-pack-index.aside")
    held = [path.read_bytes() for path in sorted(aside.rglob("*.midx" if how == "a chain" else "multi-pack-index"))]
    assert sorted(held) == sorted(damaged), ran


SHELLS = ("bash", "zsh", "fish")


@pytest.mark.parametrize("names", PATHS, ids=PATH_IDS)
@pytest.mark.parametrize("shell", SHELLS)
def test_a_next_line_runs_as_printed_in_each_shell_from_a_linked_worktree(world, shell, names):
    # refs: AC-638
    """The clone's path and the worktree's hold a space, then a `:`. One line moves a multi-pack-index and the empty file of an
    object, then fetches; what it moves lies in the git directory that the worktrees share."""
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    source = hiding_fixture(world)
    repo, tree = whole_clone(world, source, names[0]), world.root / names[1]
    world.git(repo, "worktree", "add", "-q", "-b", "topic", str(tree))
    world.clones.append(tree)
    wanted = ask(world, tree, CHECKS)
    ended(world, tree)
    for index in (repo / ".git").rglob("tessera/index"):
        removed(index)
    lost = world.git(repo, "rev-parse", "HEAD:docs/bad.md")
    with_a_multi_pack_index(world, repo, "an object left empty", False)
    error = next((error for answer in ask(world, tree, CHECKS).values() if (error := egit(answer))), None)
    assert error is not None, "nothing was refused"
    ran = repaired(world, repo, error["next"], shell=shell, where=tree)
    assert ask(world, tree, CHECKS) == wanted, ran
    assert {f"{lost}.aside", "multi-pack-index.aside"} <= {path.name for path in (repo / ".git").iterdir()}, ran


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
    assert error and error["next"] == f"delete the folder {store}, then run: tessr system fetch", error
    remove_tree(store)
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    assert ask(world, repo, asked) == wanted
