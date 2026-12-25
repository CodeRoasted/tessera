"""A ref that git cannot read, and a `HEAD` whose commit was lost, are `E-GIT`; a branch with no commit yet, a detached
`HEAD` and a remote's `HEAD` that names a pruned branch are none of these (AC-draft-5017b5-1). Through the command line."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.identity import SPEC_DOC
from support.lacking import CHECKS, ask, asked_of_the_door, commands, egit, emptied, forgotten, git_first, loose, of_the_engine, repaired, stored, wrong
from support.paste import printed_nexts
from support.scopes import scopes_fixture
from support.view import ok
from support.world import FORMS_REGISTRIES, World, removed, write_lf, deletable

STATUS = ("status",)
WORKTREE, STAGED, DEFAULT = CHECKS
FETCHED = ("check", "--fetched", "--tree", "default")


def local(world: World) -> Path:
    """In local mode, `HEAD` on a branch of its own, `main` the Default branch, each ref a file."""
    repo = hiding_fixture(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "of the topic")
    return repo


def remote(world: World) -> Path:
    """In remote mode, the Default branch, the Ledgers and a Scope's tip as the last fetch left them."""
    repo = scopes_fixture(world).priv
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    world.git(repo, "checkout", "-q", "-b", "topic")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "of the topic")
    return repo


REFS = {"the branch of HEAD": (local, "refs/heads/topic", (WORKTREE, STAGED, STATUS)),
        "the Default branch": (local, "refs/heads/main", (DEFAULT, STATUS)),
        "a Ledger": (local, "refs/tessera/alloc/global", (WORKTREE, DEFAULT, STATUS)),
        "the Default branch, fetched": (remote, "refs/remotes/origin/main", (DEFAULT, STATUS)),
        "a Ledger, fetched": (remote, "refs/tessera/fetched/origin/adr", (WORKTREE, DEFAULT, STATUS)),
        "a Scope's tip": (remote, "refs/tessera/tip", (FETCHED,))}
"""Each ref, and the commands that read it."""


@pytest.mark.parametrize("held", ["", "word\n"], ids=["empty", "a word"])
@pytest.mark.parametrize("which", list(REFS))
def test_a_ref_that_git_cannot_read_is_refused_and_its_next_line_repairs_it(world, which, held):
    # refs: AC-draft-5017b5-1
    build, ref, readers = REFS[which]
    repo = build(world)
    git_dir = repo / ".git/tessera/scopes/pub.git" if which == "a Scope's tip" else repo / ".git"
    asks = tuple(dict.fromkeys((*readers, *CHECKS, STATUS)))
    wanted = ask(world, repo, asks)
    oid = world.git(git_dir, "rev-parse", ref)
    config = (repo / ".git/config").read_bytes()
    forgotten(world, repo)
    file = git_dir / ref
    file.parent.mkdir(parents=True, exist_ok=True)
    write_lf(file, held)
    found = ask(world, repo, asks)
    passed = [" ".join(argv) for argv in readers if not egit(found[argv])]
    assert passed == [], f"answered with {ref} unreadable: {[found[argv] for argv in readers if not egit(found[argv])]}"
    assert wrong(found, wanted) == []
    ran = repaired(world, repo, egit(found[readers[0]])["next"])
    assert world.git(git_dir, "rev-parse", ref) == oid, ran
    assert ask(world, repo, asks) == wanted, ran
    assert (repo / ".git/config").read_bytes() == config


def named_files(repo: Path, line: str) -> set[str]:
    """The files of the git directory that `line` names, by their path in it, those it makes aside."""
    words = (word.strip("'\"") for word in re.split(r"[\s;]+", line))
    return {Path(word).relative_to(repo / ".git").as_posix() for word in words
            if Path(word).is_relative_to(repo / ".git") and not word.endswith(".aside")}


BROKEN = (*CHECKS, STATUS)


@pytest.mark.parametrize("logged", ["its own reflog", "the reflog of HEAD", "no reflog"])
@pytest.mark.parametrize("through", [None, "refs/heads/another"], ids=["HEAD names it", "through another ref"])
def test_a_broken_branch_under_head_is_the_file_named_and_never_head_s_own(world, through, logged):
    # refs: AC-draft-5017b5-1
    """Git then says only that it cannot read `HEAD`. The branch's file is moved aside, its last commit written again."""
    repo = local(world)
    if through is not None:
        world.git(repo, "symbolic-ref", through, "refs/heads/topic")
        world.git(repo, "symbolic-ref", "HEAD", through)
    wanted = ask(world, repo, BROKEN)
    oid, head = world.git(repo, "rev-parse", "HEAD"), (repo / ".git/HEAD").read_bytes()
    forgotten(world, repo)
    if logged != "its own reflog":
        deletable(repo / ".git/logs/refs/heads/topic").unlink()
    if logged == "no reflog":
        deletable(repo / ".git/logs/HEAD").unlink()
    write_lf(repo / ".git/refs/heads/topic", "word\n")
    error = egit(ask(world, repo, BROKEN)[STAGED])
    assert error, "answered with the branch of HEAD unreadable"
    assert named_files(repo, error["next"]) == {"refs/heads/topic"}, error["next"]
    (written,) = [command for command in commands(error["next"]) if "update-ref" in command]
    assert written.endswith(" <id>" if logged == "no reflog" else f" {oid}"), "not the last commit that a reflog holds"
    ran = repaired(world, repo, error["next"])
    assert (repo / ".git/refs-heads-topic.aside").read_bytes() == b"word\n", ran
    assert (repo / ".git/HEAD").read_bytes() == head and world.git(repo, "rev-parse", "HEAD") == oid, ran
    assert ask(world, repo, BROKEN) == wanted, ran


@pytest.mark.parametrize("held", ["ref: refs/../config", "ref: refs/heads/../../config"])
def test_a_head_that_names_no_branch_is_repaired_with_no_file_named(world, held):
    # refs: AC-draft-5017b5-1
    """Followed to the file it leads to, the first line would have the clone's configuration moved away."""
    repo = local(world)
    wanted = ask(world, repo, BROKEN)
    config = (repo / ".git/config").read_bytes()
    forgotten(world, repo)
    write_lf(repo / ".git/HEAD", f"{held}\n")
    error = egit(ask(world, repo, BROKEN)[STAGED])
    assert error, f"answered with HEAD holding {held!r}"
    assert commands(error["next"]) == ["git symbolic-ref HEAD refs/heads/<branch>"], error["next"]
    assert ".git/" not in error["next"], error["next"]
    ran = repaired(world, repo, error["next"], branch="topic")
    assert (repo / ".git/config").read_bytes() == config, ran
    assert ask(world, repo, BROKEN) == wanted, ran


def test_a_branch_whose_file_leads_outside_the_refs_is_the_broken_one(world):
    # refs: AC-draft-5017b5-1
    repo = local(world)
    wanted = ask(world, repo, BROKEN)
    config = (repo / ".git/config").read_bytes()
    forgotten(world, repo)
    write_lf(repo / ".git/refs/heads/topic", "ref: refs/heads/../../config\n")
    error = egit(ask(world, repo, BROKEN)[STAGED])
    assert error and named_files(repo, error["next"]) == {"refs/heads/topic"}, error
    ran = repaired(world, repo, error["next"])
    assert (repo / ".git/config").read_bytes() == config, ran
    assert ask(world, repo, BROKEN) == wanted, ran


HOOK = ("system", "pre-commit")


def undeclared(world: World) -> Path:
    """A clone whose `HEAD` holds the configuration file, removed from the index and from the working tree."""
    repo = local(world)
    world.git(repo, "rm", "-q", "-r", "--cached", ".tessera")
    deletable(repo / ".tessera/registries.toml").unlink()
    return repo


@pytest.mark.parametrize("how", ["taken away", "left empty"])
@pytest.mark.parametrize("lost", ["HEAD", "HEAD^{tree}", "HEAD:.tessera"])
def test_the_commit_hook_refuses_where_head_s_commit_or_a_tree_of_its_configuration_is_lost(world, lost, how):
    # refs: AC-draft-5017b5-1
    """The printed line then repairs the clone, and the hook says what it said before."""
    repo = undeclared(world)
    far = world.root / "far.git"
    world.git(world.root, "init", "-q", "--bare", str(far))
    world.git(repo, "push", "-q", "--no-verify", str(far), "main", "topic")
    healthy = world.tessr(repo, *HOOK)
    assert "E-CONFIG" in healthy.out + healthy.err and healthy.code != 0, healthy
    oid = world.git(repo, "rev-parse", lost)
    forgotten(world, repo)
    path = loose(world, repo / ".git")[oid]
    deletable(path).unlink() if how == "taken away" else emptied(path)
    found = world.tessr(repo, *HOOK)
    assert found.code == 2 and "error[E-GIT]" in found.err, found
    # of a lost root tree git can name nothing: it is quoted then, and `git fsck` finds the id
    assert oid in found.err or lost == "HEAD^{tree}" and re.search(r"\b(error|fatal):", found.err), found
    assert "adopt" not in found.err, f"read as a repository that declares nothing yet: {found.err}"
    (line,) = printed_nexts(found.err)
    ran = repaired(world, repo, line, lent=str(far))
    after = world.tessr(repo, *HOOK)
    assert (after.code, after.out, after.err) == (healthy.code, healthy.out, healthy.err), ran


def test_a_repository_with_no_commit_yet_is_no_broken_one(world):
    # refs: AC-draft-5017b5-1
    repo = world.repo("unborn")
    world.write_config(repo, FORMS_REGISTRIES, remote="")
    write_lf_into(repo, "docs/spec/SPEC-1.md", SPEC_DOC)
    world.git(repo, "add", "-A")
    found = ask(world, repo, (WORKTREE, STAGED))
    assert [code for code, _ in found.values()] == [0, 0], found
    bare = world.repo("undeclared")
    write_lf(bare / "a.md", "# A\n")
    world.git(bare, "add", "-A")
    hook = world.tessr(bare, *HOOK)
    assert "E-GIT" not in hook.out + hook.err, hook


def write_lf_into(repo: Path, path: str, text: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / path, text)


def test_a_detached_head_answers_as_its_branch(world):
    # refs: AC-draft-5017b5-1
    repo = hiding_fixture(world)
    wanted = ask(world, repo, CHECKS)
    world.git(repo, "checkout", "-q", "--detach")
    assert ask(world, repo, CHECKS) == wanted


def test_a_remote_s_head_that_names_a_pruned_branch_answers_as_before(world):
    # refs: AC-draft-5017b5-1
    repo = whole_clone(world, hiding_fixture(world), "whole")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    world.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/pruned")
    assert ask(world, repo, CHECKS) == wanted


# -- parents, absent paths, the working tree's text ------------------------------------------------------------------


def in_the_clone(env: dict[str, str]) -> list[str]:
    mark = Path(env["KLEIO_MARK"])
    return mark.read_text("utf-8").split() if mark.exists() else []


@pytest.mark.parametrize("cut", [None, "shallow", "a graft", "shallow, in capitals", "a graft, in capitals"])
def test_a_parent_that_is_cut_is_absent_and_one_that_was_lost_is_refused(world, cut):
    # refs: AC-draft-5017b5-1
    repo = hiding_fixture(world)
    objects = loose(world, repo / ".git")
    first, tip = world.git(repo, "rev-list", "--max-parents=0", "HEAD"), world.git(repo, "rev-parse", "HEAD")
    parent = world.git(repo, "rev-parse", "HEAD~1")
    env = git_first(world, KLEIO_SPOIL="1")
    asks = [f"{tip}^", f"{tip}~1"]
    if cut is None:
        assert asked_of_the_door(world, repo, [f"{first}^", f"{first}~1", *asks], env) == [None, None, parent, parent]
        assert in_the_clone(env) == []
        deletable(objects[parent]).unlink()
        assert asked_of_the_door(world, repo, asks) == ["E-GIT", "E-GIT"]
        return
    line = tip.upper() if cut.endswith("in capitals") else tip
    write_lf(repo / (".git/shallow" if cut.startswith("shallow") else ".git/info/grafts"), f"{line}\n")
    deletable(objects[parent]).unlink()
    assert asked_of_the_door(world, repo, asks, env) == [None, None]
    assert in_the_clone(env) == []


@pytest.mark.parametrize("clone", ["whole", "partial"])
def test_an_absent_path_is_an_answer(world, clone):
    # refs: AC-draft-5017b5-1
    source = hiding_fixture(world)
    world.git(source, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},docs/part")
    world.git(source, "commit", "-q", "--no-verify", "-m", "a submodule")
    tip = world.git(source, "rev-parse", "HEAD")
    repo = whole_clone(world, source, "whole") if clone == "whole" else partial_clone(world, source, "partial", "blob:none")
    env = git_first(world, KLEIO_SPOIL="1")
    paths = ["nowhere.md", "docs/nowhere/deep.md", "docs/bad.md/below", "docs/part", "docs/part/below", "docs/not\nthere.md"]
    assert asked_of_the_door(world, repo, [f"{tip}:{path}" for path in paths], env) == [None] * len(paths)
    assert in_the_clone(env) == []


def test_the_working_tree_s_text_is_never_read_by_its_id(world):
    # refs: AC-draft-5017b5-1
    """With `core.autocrlf=true`, an untracked file and an edited one have ids that no store holds."""
    repo = hiding_fixture(world)
    world.git(repo, "config", "core.autocrlf", "true")
    (repo / "docs/new.md").write_bytes(b"# New\r\n\r\nSee SPEC-1.97.\r\n")
    (repo / "docs/plan.md").write_bytes((repo / "docs/plan.md").read_bytes().replace(b"\n", b"\r\n") + b"SPEC-1.96.\r\n")
    env = git_first(world, KLEIO_SPOIL="1")
    code, out = ask(world, repo, (WORKTREE,), env)[WORKTREE]
    assert code == 1 and "SPEC-1.96" in out and "E-GIT" not in out, out
    assert in_the_clone(env) == []


@pytest.mark.parametrize("path", ["docs/plan.md", "docs/bad.md"])
def test_an_editor_s_buffer_is_never_read_by_its_id(world, path):
    # refs: AC-draft-5017b5-1
    """With `core.autocrlf=true`, a buffer that ends its lines as Windows does is converted, to an id that no store
    holds. The file on the disk is as committed, so no answer but the buffer's names the line added."""
    repo = hiding_fixture(world)
    world.git(repo, "config", "core.autocrlf", "true")
    text = (repo / path).read_text("utf-8").replace("\n", "\r\n") + "SPEC-1.96.\r\n"
    before = stored(repo)
    env = git_first(world, KLEIO_SPOIL="1")
    status, answer = of_the_engine(world, repo, "/v1/check", {"tree": "worktree", "overlay": {path: text}}, env)
    assert status == 200, answer
    line = text.count("\r\n")
    assert ("E-CITE-SECTION", f"{path}:{line}:1") in {(item["code"], item["location"]) for item in answer["errors"]}, answer
    assert in_the_clone(env) == []
    assert stored(repo) == before, "the buffer's text was written in the clone's store"


def test_a_merge_head_that_names_a_lost_commit_is_refused(world):
    # refs: AC-draft-5017b5-1
    repo = local(world)
    write_lf(repo / ".git/MERGE_HEAD", "1" * 40 + "\n")
    error = egit(ask(world, repo, (WORKTREE,))[WORKTREE])
    assert error and "1" * 40 in error["found"], error
    deletable(repo / ".git/MERGE_HEAD").unlink()
    removed(repo / ".git/tessera/index")
    assert not egit(ask(world, repo, (WORKTREE,))[WORKTREE])


@pytest.mark.parametrize("how", ["a folder in its place", "no right to read it"])
@pytest.mark.parametrize("name, asks", [("shallow", (*CHECKS, STATUS)), ("MERGE_HEAD", (WORKTREE, STAGED))])
def test_a_file_of_the_git_directory_that_cannot_be_read_is_not_absent(world, name, asks, how):
    # refs: AC-draft-5017b5-1
    """It is there and it is not read, so the clone may be cut, or a merge in progress: `E-GIT`, from the engine that
    answered before as from a new one. Once it is gone, that engine answers as before."""
    if how == "no right to read it" and (os.name == "nt" or os.geteuid() == 0):
        pytest.skip("this account reads a file whatever its mode")
    repo = local(world)
    write_lf(repo / "docs/plan.md", (repo / "docs/plan.md").read_text("utf-8") + "Not staged, SPEC-1.98.\n")
    wanted = ask(world, repo, asks)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    path = repo / ".git" / name
    if how == "a folder in its place":
        path.mkdir()
    else:
        write_lf(path, world.git(repo, "rev-parse", "main") + "\n")
        path.chmod(0)
    try:
        running = ask(world, repo, asks)
        forgotten(world, repo)
        started = ask(world, repo, asks)
    finally:
        path.rmdir() if path.is_dir() else deletable(path).unlink()
    for whose, found in (("the engine that ran", running), ("a new engine", started)):
        assert [" ".join(argv) for argv in asks if not egit(found[argv])] == [], f"{whose}: {found}"
    assert ask(world, repo, asks) == wanted
