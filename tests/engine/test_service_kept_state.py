"""`find`, `brief` and the Prompt hint answer from the kept state what an engine that keeps nothing answers, for each
input that can change an answer (AC-601, *One test per input*), the digest alone proving the state
(ADR-15.2.4).

A case is a list of steps. Before the first, the engine has answered every question twice, the second time from memory
(`kept_answers`). After each, every question is asked as soon as the step returns, and compared with the answer of an
engine started then with `TESSR_KEPT_STATE_BYTES=0`. `differs` names the questions whose fresh answer the steps
change: an answer out of date fails there, and a case that no longer changes them fails as well."""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.kept import (DEC_1, DEC_2, DEC_3, FILES, FIND, LEDGERS, QUESTIONS, REGISTRIES, THREE, UNTRACKED_DEC_3,
                          Clone, Engines, Question, changed, engines, kept_answers, kept_clone)
from support.scopes import TERM, landed, names_fixture, spelled
from support.view import ok
from support.world import SYMLINKS

__all__ = ["engines"]

Step = Callable[[Clone], object]
NAMES_LEDGER = "refs/tessera/alloc/lexicon"
"""The Ledger of `pub`'s names, in its store."""
IGNORES = "/docs/dec/DEC-3.md\n"
"""An ignore rule for the one document that git does not track."""
ALPHA, OTHER = "Beacon alpha", "Beacon omega"
"""Two titles of one length."""


def asked(term: str) -> Question:
    return "/v1/brief", {"term": term, "tree": "worktree"}, None


@dataclass(frozen=True)
class Case:
    name: str
    steps: tuple[Step, ...]
    differs: frozenset[str]
    prepare: tuple[Step, ...] = ()
    marks: tuple[pytest.MarkDecorator, ...] = ()


# -- steps ----------------------------------------------------------------------------------------------------------

def git(*args: str) -> Step:
    return lambda clone: clone.git(*args)


def wrote(rel: str, text: str) -> Step:
    return lambda clone: clone.write(rel, text)


def beside(name: str, text: str) -> Step:
    """A file outside the clone."""
    return lambda clone: clone.write(f"../beside/{name}", text)


def appended(rel: str, text: str) -> Step:
    return lambda clone: clone.write(rel, (clone.path / rel).read_text("utf-8") + text)


def edited(rel: str, old: str, new: str) -> Step:
    return lambda clone: clone.edit(rel, old, new)


def renamed(rel: str, to: str) -> Step:
    return lambda clone: (clone.path / rel).rename(clone.path / to)


def removed(rel: str) -> Step:
    return lambda clone: (clone.path / rel).unlink()


def made(rel: str) -> Step:
    return lambda clone: (clone.path / rel).mkdir(parents=True)


def outside(clone: Clone, name: str) -> Path:
    path = clone.path.parent / "beside" / name
    path.parent.mkdir(exist_ok=True)
    return path


def linked(rel: str, name: str, text: str | None = None) -> Step:
    """`rel` replaced by a symbolic link to the file `name` outside the clone, which holds `text`, or what `rel` held."""
    def step(clone: Clone) -> None:
        path, target = clone.path / rel, outside(clone, name)
        target.write_bytes(path.read_bytes() if text is None else text.encode("utf-8"))
        path.unlink(missing_ok=True)
        path.parent.mkdir(exist_ok=True)
        path.symlink_to(target)
    return step


def configured(key: str, name: str, *option: str) -> Step:
    """The git setting `key` naming the file `name` outside the clone."""
    return lambda clone: clone.git("config", *option, key, outside(clone, name).as_posix())


def same_size_and_time(clone: Clone) -> None:
    path = clone.path / DEC_1
    held = path.stat()
    clone.edit(DEC_1, ALPHA, OTHER)
    os.utime(path, ns=(held.st_atime_ns, held.st_mtime_ns))
    assert (path.stat().st_size, path.stat().st_mtime_ns) == (held.st_size, held.st_mtime_ns)


def replaced(clone: Clone) -> None:
    fresh = clone.write("../beside/new.md", FILES[DEC_1].replace(ALPHA, OTHER))
    os.replace(fresh, clone.path / DEC_1)


def hard_linked(rel: str, name: str) -> Step:
    return lambda clone: os.link(clone.path / rel, outside(clone, name))


def through_the_link(name: str, text: str) -> Step:
    def step(clone: Clone) -> None:
        with open(outside(clone, name), "r+b") as handle:
            handle.write(text.encode("utf-8"))
            handle.truncate()
    return step


def without_info(clone: Clone) -> None:
    for path in (clone.path / ".git/info").iterdir():
        path.unlink()
    (clone.path / ".git/info").rmdir()


def packed_line_changed(clone: Clone) -> None:
    """The Ledger ref moved in `packed-refs` alone, as `git pack-refs` leaves it: no loose file changes."""
    tip = clone.git("rev-parse", "refs/keep/new")
    path = clone.path / ".git/packed-refs"
    lines = path.read_text("utf-8").splitlines()
    moved = [f"{tip} {line.split(' ', 1)[1]}" if line.endswith(" refs/tessera/fetched/origin/dec") else line
             for line in lines]
    assert moved != lines
    path.write_bytes(("\n".join(moved) + "\n").encode("utf-8"))


def new_ledger_kept_aside(clone: Clone) -> None:
    clone.git("fetch", "-q", "origin", "refs/tessera/alloc/dec:refs/keep/new")
    clone.git("pack-refs", "--all")


def replaced_blob(clone: Clone) -> None:
    text = clone.write("../beside/blob.md", FILES[DEC_1].replace(ALPHA, OTHER))
    clone.git("replace", clone.git("rev-parse", f"HEAD:{DEC_1}"), clone.git("hash-object", "-w", str(text)))


def other_default_branch(clone: Clone) -> None:
    clone.git("update-ref", "refs/remotes/origin/other", "HEAD")


def another_commit(clone: Clone) -> None:
    """`HEAD` on a commit that lacks `DEC-2`, its document gone from the working tree and the index too."""
    clone.git("rm", "-q", DEC_2)
    clone.git("commit", "-q", "--no-verify", "-m", "without DEC-2")


def back_to(rev: str) -> Step:
    return lambda clone: clone.git("reset", "-q", "--hard", rev)


def nothing_declared(clone: Clone) -> None:
    """The default branch, as last fetched, declares no registry: every question is refused, with a `next:` line that
    names what to do from the branch checked out. `side` is at the same commit."""
    tree = clone.git("write-tree", "--prefix=docs/")
    clone.git("update-ref", "refs/remotes/origin/main", clone.git("commit-tree", tree, "-p", "HEAD", "-m", "bare"))
    clone.git("branch", "side")


def user_file(rel: str, text: str) -> Step:
    """A file of the user's home, its text formatted with the folder outside the clone."""
    def step(clone: Clone) -> None:
        path = Path(clone.world.env["HOME"]) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.format(beside=outside(clone, "").as_posix()).encode("utf-8"))
    return step


def user_setting(clone: Clone) -> None:
    clone.git("config", "--global", "core.excludesFile", outside(clone, "ignore").as_posix())


def in_git_order(folder: str) -> tuple[Step, ...]:
    """The files that make `folder` a repository, one at a time, in the order in which `git init` writes them."""
    return (made(f"{folder}/.git/refs/heads"), wrote(f"{folder}/.git/HEAD", "ref: refs/heads/main\n"),
            made(f"{folder}/.git/objects"),
            wrote(f"{folder}/.git/config", "[core]\n\trepositoryformatversion = 0\n\tbare = false\n"))


def git_file(clone: Clone) -> None:
    clone.world.git(clone.path.parent, "init", "-q", "--bare", "beside/apart.git")
    clone.write("docs/dec/notes/.git", f"gitdir: {outside(clone, 'apart.git').as_posix()}\n")


def moved_in(clone: Clone) -> None:
    clone.write("../beside/folder/new.md", "# New\n\nThe beacon of DEC-1.\n")
    outside(clone, "folder").rename(clone.path / "docs/dec/moved")


NOTE = "# Note\n\nCites DEC-1 and the beacon.\n"
HOLDS_DEC_3 = (git("fetch", "-q", "origin", LEDGERS), wrote(DEC_3, UNTRACKED_DEC_3))
"""The untracked document `DEC-3`, its number in the Ledger: an ignore rule takes it out of every answer."""
READS = frozenset({"find", "brief", "hint", "brief of DEC-3"})
TEXT = frozenset({"find", "brief", "hint"})
CITERS = frozenset({"brief"})


def ignored(name: str, *steps: Step, prepare: tuple[Step, ...] = (), marks: tuple[pytest.MarkDecorator, ...] = ()
            ) -> Case:
    return Case(name, steps, READS, (*HOLDS_DEC_3, *prepare), marks=marks)


CASES = [
    # 1. A tracked document's text.
    Case("a document appended to", (appended(DEC_1, "\nThe beacon again.\n"),), frozenset({"find", "brief"})),
    Case("a document of the same size and time", (same_size_and_time,), TEXT),
    Case("an edit that git's index does not see", (same_size_and_time,), TEXT,
         (git("config", "core.trustctime", "false"),)),
    Case("a document replaced by a rename", (replaced,), TEXT),
    Case("a document truncated then written", (wrote(DEC_1, ""), wrote(DEC_1, FILES[DEC_1].replace(ALPHA, OTHER))),
         TEXT),
    Case("a document written through a hard link outside",
         (through_the_link("hard.md", FILES[DEC_1].replace(ALPHA, OTHER)),), TEXT, (hard_linked(DEC_1, "hard.md"),)),
    Case("a document edited, then put back", (edited(DEC_1, ALPHA, OTHER), edited(DEC_1, OTHER, ALPHA)), frozenset()),
    # 2. Documents that git does not track.
    Case("a document made in an empty folder", (wrote("docs/dec/notes/new.md", NOTE), appended("docs/dec/notes/new.md", "\nAnd DEC-1.\n")),
         CITERS, (made("docs/dec/notes"),)),
    Case("a folder moved in with a document", (moved_in,), CITERS),
    # 3. Folders that go.
    Case("a folder removed", (removed(DEC_1), removed(DEC_2), lambda clone: (clone.path / "docs/dec").rmdir()), TEXT),
    Case("a folder renamed, then a document in it edited",
         (renamed("docs/dec/notes", "docs/dec/other"), appended("docs/dec/other/new.md", "\nAnd DEC-1.\n")), CITERS, (wrote("docs/dec/notes/new.md", NOTE),)),
    # 4. The index alone.
    Case("an edit hidden by assume-unchanged", (git("update-index", "--assume-unchanged", DEC_1),), TEXT,
         (edited(DEC_1, ALPHA, OTHER),)),
    Case("a document taken out of the index", (git("rm", "-q", "--cached", DEC_2),), frozenset({"find"}),
         (wrote(".gitignore", "/docs/dec/DEC-2.md\n"),)),
    # 5. HEAD.
    Case("another commit", (back_to("HEAD~1"),), TEXT, (another_commit,)),
    Case("another branch at the same commit", (git("symbolic-ref", "HEAD", "refs/heads/side"),),
         TEXT, (nothing_declared,)),
    # 6. Refs.
    Case("a Ledger ref moved", (git("fetch", "-q", "origin", LEDGERS),), frozenset({"hint", "brief of DEC-3"}),
         (wrote(DEC_3, UNTRACKED_DEC_3),)),
    Case("a Ledger ref moved in packed-refs", (packed_line_changed,), frozenset({"hint", "brief of DEC-3"}),
         (wrote(DEC_3, UNTRACKED_DEC_3), new_ledger_kept_aside)),
    Case("a remote's HEAD", (git("remote", "set-head", "origin", "other"),), frozenset({"find", "brief"}),
         (other_default_branch,)),
    # 7. The git directory's own files.
    ignored("info/exclude", wrote(".git/info/exclude", IGNORES)),
    ignored("info/exclude where info was absent", wrote(".git/info/exclude", IGNORES), prepare=(without_info,)),
    ignored("info/exclude through a hard link", through_the_link("exclude", IGNORES),
            prepare=(hard_linked(".git/info/exclude", "exclude"),)),
    ignored("core.excludesFile set in config", configured("core.excludesFile", "ignore"),
            prepare=(beside("ignore", IGNORES),)),
    ignored("core.excludesFile set in config.worktree", configured("core.excludesFile", "ignore", "--worktree"),
            prepare=(beside("ignore", IGNORES), git("config", "extensions.worktreeConfig", "true"))),
    Case("info/attributes", (wrote(".git/info/attributes", "*.md text eol=crlf\n"),), TEXT,
         (lambda clone: clone.write(DEC_1, FILES[DEC_1].replace("\n", "\r\n")),)),
    Case("a setting that names no file", (git("config", "core.autocrlf", "input"),), TEXT,
         (lambda clone: clone.write(DEC_1, FILES[DEC_1].replace("\n", "\r\n")),)),
    # 8. The files that git's configuration names, and those it reads unnamed.
    ignored("the user's configuration", user_setting, prepare=(beside("ignore", IGNORES),)),
    ignored("an excludes file edited", beside("ignore", IGNORES),
            prepare=(beside("ignore", "nothing\n"), configured("core.excludesFile", "ignore"))),
    ignored("an excludes file that appears", beside("ignore", IGNORES),
            prepare=(configured("core.excludesFile", "ignore"),)),
    ignored("an included file that appears", user_file("../beside/included", "[core]\n\texcludesFile = {beside}/ignore\n"),
            prepare=(beside("ignore", IGNORES), configured("include.path", "included"))),
    ignored("the ignore file git reads by default", user_file(".config/git/ignore", IGNORES)),
    ignored("an excludes file in the git directory", wrote(".git/own", IGNORES),
            prepare=(git("config", "core.excludesFile", ".git/own"),)),
    ignored("an excludes file in a new folder of the git directory", wrote(".git/own/ignore", IGNORES),
            prepare=(git("config", "core.excludesFile", ".git/own/ignore"),)),
    ignored("an excludes file in an ignored folder", wrote("scratch/ignore", IGNORES),
            prepare=(wrote("scratch/ignore", "nothing\n"), git("config", "core.excludesFile", "scratch/ignore"))),
    # 9. The working tree's own rules.
    ignored(".gitignore", appended(".gitignore", IGNORES)),
    ignored("a new .gitignore beside the document", wrote("docs/dec/.gitignore", "DEC-3.md\n")),
    Case(".gitattributes", (wrote("docs/.gitattributes", "*.md text eol=crlf\n"),), TEXT,
         (lambda clone: clone.write(DEC_1, FILES[DEC_1].replace("\n", "\r\n")),)),
    Case(".tessera/registries.toml", (edited(".tessera/registries.toml", 'title = "Rulings"', 'title = "Judgments"'),),
         frozenset({"find", "brief"})),
    Case(".tessera/moves", (wrote(".tessera/moves", "not a move\n"),), TEXT),
    # 10. Links. The link stays the same, what it names changes.
    ignored("info/exclude, a link whose target is edited", beside("target", IGNORES),
            prepare=(linked(".git/info/exclude", "target"),), marks=(SYMLINKS,)),
    ignored("info/exclude, a link whose target appears", beside("target", IGNORES),
            prepare=(linked(".git/info/exclude", "target"), lambda clone: outside(clone, "target").unlink()),
            marks=(SYMLINKS,)),
    ignored("config, a link whose target is edited",
            lambda clone: clone.git("config", "--file", str(outside(clone, "target")), "core.excludesFile",
                                    outside(clone, "ignore").as_posix()),
            prepare=(beside("ignore", IGNORES), linked(".git/config", "target")), marks=(SYMLINKS,)),
    ignored("an excludes file reached through a link", beside("target", IGNORES),
            prepare=(beside("ignore", ""), linked("../beside/ignore", "target"),
                     configured("core.excludesFile", "ignore")), marks=(SYMLINKS,)),
    Case("registries.toml, a link whose target is edited",
         (lambda clone: clone.edit("../beside/target", 'title = "Rulings"', 'title = "Judgments"'),),
         frozenset({"find", "brief"}), (linked(".tessera/registries.toml", "target"),), marks=(SYMLINKS,)),
    # 11. A folder that becomes a repository: git lists none of its documents.
    Case("a folder made a repository", in_git_order("docs/dec/notes"), CITERS, (wrote("docs/dec/notes/new.md", NOTE),)),
    Case("a folder whose .git is a file", (git_file, lambda clone: outside(clone, "apart.git").rename(
        outside(clone, "gone.git"))), CITERS, (wrote("docs/dec/notes/new.md", NOTE),)),
]


def followed(clone: Clone, engines: Engines, steps: tuple[Step, ...], questions: dict[str, Question]) -> set[str]:
    """Each step taken and every question asked after it, its answer the fresh one; the questions whose answer
    changed."""
    engine = engines.start(clone.path)
    before = kept_answers(engine, questions)
    differ: set[str] = set()
    for number, step in enumerate(steps, 1):
        step(clone)
        now = engine.answers(questions)
        fresh = engines.fresh(clone.path, questions)
        for name in questions:
            assert now[name] == fresh[name], f"step {number}, {name}: not the answer of an engine that keeps nothing"
        differ |= changed(before, fresh)
        before = fresh
    return differ


@pytest.mark.parametrize("case", [pytest.param(case, id=case.name.replace(" ", "-"), marks=case.marks)
                                  for case in CASES])
def test_a_change_is_in_the_next_answer(world, engines, case):
    clone = kept_clone(world)
    for step in case.prepare:
        step(clone)
    differ = followed(clone, engines, case.steps, QUESTIONS)
    assert differ >= case.differs, f"the steps no longer change every answer they are here to change: {differ}"


LINKED: dict[str, tuple[Step, ...]] = {
    "a document of the same size and time": (),
    "a Ledger ref moved": (),
    "another branch at the same commit": (git("symbolic-ref", "HEAD", "refs/heads/main"),),
    "info/exclude": (wrote("../reader/.git/info/exclude", IGNORES),),
    "core.excludesFile set in config.worktree": (),
    "an edit hidden by assume-unchanged": ()}
"""The cases asked again in a linked worktree: the inputs that lie in its own git directory, those in the one it shares,
and a document. The steps are the case's own, or those given here where the worktree makes them others."""


def in_a_linked_worktree(clone: Clone) -> Clone:
    path = clone.path.parent / "linked"
    clone.git("worktree", "add", "-q", "-b", "linked", str(path))
    clone.world.clones.append(path)
    return Clone(clone.world, path)


@pytest.mark.parametrize("name", LINKED, ids=lambda name: name.replace(" ", "-"))
def test_a_change_is_in_the_next_answer_of_a_linked_worktree(world, engines, name):
    main = kept_clone(world)
    clone = in_a_linked_worktree(main)
    case = next(case for case in CASES if case.name == name)
    for step in case.prepare:
        step(clone)
    differ = followed(clone, engines, LINKED[name] or case.steps, QUESTIONS)
    assert differ >= case.differs, f"the steps no longer change every answer they are here to change: {differ}"


def test_a_linked_worktree_replaced_by_another_folder(world, engines):
    """The folder above a linked worktree renamed, and a copy with one document changed put in its place."""
    main = kept_clone(world)
    main.git("worktree", "add", "-q", "-b", "linked", str(main.path.parent / "above/linked"))
    clone = Clone(world, main.path.parent / "above/linked")
    world.clones.append(clone.path)

    def swapped(clone: Clone) -> None:
        above = clone.path.parent
        above.rename(above.with_name("away"))
        shutil.copytree(above.with_name("away"), above)
        clone.edit(DEC_1, ALPHA, OTHER)

    assert followed(clone, engines, (swapped,), QUESTIONS) >= TEXT


def _reftable() -> bool:
    return subprocess.run(["git", "init", "-h"], capture_output=True, encoding="utf-8").stdout.count("--ref-format") > 0


@pytest.mark.skipif(not _reftable(), reason="this git has no --ref-format")
def test_a_ledger_ref_moved_in_a_reftable(world, engines):
    held = kept_clone(world)
    path = world.root / "tables"
    world.git(world.root, "clone", "-q", "--ref-format=reftable", held.git("remote", "get-url", "origin"), str(path))
    world.clones.append(path)
    clone = Clone(world, path)
    assert (path / ".git/reftable").is_dir()
    clone.fetch_ledgers()
    tip = clone.git("rev-parse", "refs/tessera/fetched/origin/dec")
    clone.git("update-ref", "refs/tessera/fetched/origin/dec", f"{tip}^")
    clone.write(DEC_3, UNTRACKED_DEC_3)
    moved = git("update-ref", "refs/tessera/fetched/origin/dec", tip)
    assert followed(clone, engines, (moved,), QUESTIONS) >= {"hint", "brief of DEC-3"}


def test_a_mark_raised_above_the_ledger(world, engines):
    """The view of `dec` stands one grant behind; the High-water file then says that this clone saw the grant."""
    clone = kept_clone(world)
    clone.fetch_ledgers()
    view = "refs/tessera/fetched/origin/dec"
    granted = clone.git("rev-parse", view)
    clone.git("update-ref", view, f"{view}^")
    clone.write(DEC_3, UNTRACKED_DEC_3)
    raised = wrote(".git/tessera/high-water.json", json.dumps({"dec": {"ledger": granted, "counter": 3}}))
    assert followed(clone, engines, (raised,), QUESTIONS) >= {"brief of DEC-3"}


@pytest.mark.parametrize("proven", ["a document", "info/exclude"])
def test_two_writes_within_one_tick_of_the_clock(world, engines, monkeypatch, proven):
    """The system's clock made so coarse that every time the engine reads is the same one: each of two writes, of one
    size and in the same file, is in the next answer. A proof by sizes and times keeps the answer of the first."""
    clone = kept_clone(world)
    clone.fetch_ledgers()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    if proven == "a document":
        clone.edit(DEC_1, ALPHA, OTHER)
        steps, differs = (edited(DEC_1, OTHER, "Beacon gamma"), edited(DEC_1, "Beacon gamma", ALPHA)), TEXT
    else:
        clone.write(".git/info/exclude", IGNORES.replace("3", "4"))
        steps, differs = (through(".git/info/exclude", IGNORES), through(".git/info/exclude", IGNORES.replace("3", "4"))
                          ), READS
    for name in ("stat", "lstat", "fstat"):
        monkeypatch.setattr(os, name, _timeless(getattr(os, name)))
    assert followed(clone, engines, steps, QUESTIONS) >= differs


def through(rel: str, text: str) -> Step:
    """`rel` written in place, on the inode it has."""
    def step(clone: Clone) -> None:
        with open(clone.path / rel, "r+b") as handle:
            handle.write(text.encode("utf-8"))
            handle.truncate()
    return step


def _timeless(call: Callable[..., os.stat_result]) -> Callable[..., os.stat_result]:
    def stat(*args, **options) -> os.stat_result:
        found = call(*args, **options)
        times = {name: getattr(found, name) for name in dir(found) if name.startswith("st_")}
        times |= {name: 0 if name.endswith("_ns") else 0.0 for name in times if "time" in name}
        return os.stat_result((*tuple(found)[:7], 0, 0, 0), times)
    return stat


def test_a_merge_given_up_where_the_names_have_no_ledger(world, engines):
    """The number a name gets when its Ledger is created follows from the commits being merged: `git merge --quit`
    removes `MERGE_HEAD`, and changes neither `HEAD`, the index nor a file."""
    registries = REGISTRIES.replace('files = ["docs/lexicon.md"]', 'files = ["docs/lexicon.md", "docs/names.md"]')
    names = "# More\n\n| Term | Meaning |\n|---|---|\n| Lens | Glass. |\n"
    remote = world.seeded_remote(registries, {**FILES, "docs/names.md": names})
    clone = Clone(world, world.clone(remote, "writer"))
    ok(world.tessr(clone.path, "setup", "converge"), "converge")
    clone.git("switch", "-q", "-c", "side")
    ok(world.tessr(clone.path, "mint", "global", "Lamp", "--in", "docs/names.md"), "mint Lamp")
    clone.git("commit", "-q", "--no-verify", "-am", "Lamp")
    clone.git("switch", "-q", "main")
    clone.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "beside")
    clone.git("merge", "-q", "--no-commit", "-s", "ours", "side")
    world.stop_all()
    questions = {"find": FIND, "brief": asked(f"{TERM}-3")}
    assert followed(clone, engines, (git("merge", "--quit"),), questions) == set(questions)


def test_ledgers_made_in_local_mode_then_published(world, engines):
    """With no remote the view is the clone's own Ledgers and the default branch its own `main`: `main` is reset by one
    commit, then the repository moves to a remote, and its Ledgers are pushed there and fetched."""
    clone = Clone(world, world.repo("local"))
    world.write_config(clone.path, REGISTRIES, remote="")
    for rel, text in FILES.items():
        clone.write(rel, text)
    world.commit_all(clone.path, "configuration")
    ok(world.tessr(clone.path, "setup", "converge"), "converge")
    ok(world.tessr(clone.path, "adopt", "docs/dec", "docs/rulings.md"), "adopt")
    clone.edit(DEC_2, "bravo", "bravissimo")
    world.commit_all(clone.path, "one more")
    world.stop_all()
    remote = world.bare("shared.git")

    def shared(clone: Clone) -> None:
        clone.git("remote", "add", "origin", str(remote))
        world.write_config(clone.path, REGISTRIES)
        world.commit_all(clone.path, "shared")
        clone.git("push", "-q", "origin", "main", "refs/tessera/alloc/*:refs/tessera/alloc/*")
        clone.git("remote", "set-head", "origin", "main")

    steps: tuple[Step, ...] = (git("reset", "-q", "--hard", "HEAD~1"), shared, Clone.fetch_ledgers)
    assert followed(clone, engines, steps, THREE) >= {"find", "brief", "hint"}


def test_a_scope_s_store(world, engines):
    """The store of an imported Scope made by its first fetch, then its tip moved, then its Ledger; and, with no store,
    the record of a tip that this build does not read, then of another."""
    scopes = names_fixture(world)
    clone = Clone(world, scopes.priv)
    world.git(scopes.pub, "tag", "before")
    landed(world, scopes.pub, {f"docs/adr/{spelled('@-1')}.md": f"# {spelled('@-1')} — Motor\n"}, "renamed")
    newest = ok(world.tessr(scopes.pub, "mint", "lexicon", "Newest", "--json"), "mint in pub").json()["number"]
    ok(world.tessr(clone.path, "system", "fetch"), "fetch")
    world.stop_all()
    stores = clone.path / ".git/tessera/scopes"
    store = stores / "pub.git"
    tip, names = (world.git(store, "rev-parse", ref) for ref in ("refs/tessera/tip", NAMES_LEDGER))
    world.git(store, "fetch", "-q", str(scopes.pub), "refs/tags/before:refs/keep/before")
    world.git(store, "update-ref", "refs/tessera/tip", "refs/keep/before")
    world.git(store, "update-ref", NAMES_LEDGER, f"{names}^")
    store.rename(clone.path.parent / "pub.git.away")
    questions = {"tip": asked(spelled("pub::@-1")), "ledger": asked(f"pub::{TERM}-{newest}")}
    unread = stores / "pub.git.unread"
    steps: tuple[Step, ...] = (
        lambda _: unread.write_bytes(f"{tip} 999\n".encode()),
        lambda _: unread.write_bytes(f"{tip} 998\n".encode()),
        lambda _: (unread.unlink(), (clone.path.parent / "pub.git.away").rename(store)),
        lambda _: world.git(store, "update-ref", "refs/tessera/tip", tip),
        lambda _: world.git(store, "update-ref", NAMES_LEDGER, names))
    changes = [{"tip", "ledger"}, {"tip", "ledger"}, {"tip", "ledger"}, {"tip"}, {"ledger"}]
    engine = engines.start(clone.path)
    before = kept_answers(engine, questions)
    for step, differs in zip(steps, changes, strict=True):
        step(clone)
        now, fresh = engine.answers(questions), engines.fresh(clone.path, questions)
        assert now == fresh
        assert changed(before, fresh) >= differs
        before = fresh


def test_a_session_of_random_changes(world, engines):
    """Changes drawn one after the other from those that can be undone, each answer the fresh one after each."""
    seed = 20261223
    draw = random.Random(seed)
    clone = kept_clone(world)
    clone.write(DEC_3, UNTRACKED_DEC_3)
    new_ledger_kept_aside(clone)
    old = clone.git("rev-parse", "refs/tessera/fetched/origin/dec")
    ledger = "refs/tessera/fetched/origin/dec"
    clone.git("branch", "side")
    pairs: list[tuple[Step, Step]] = [
        (edited(DEC_1, ALPHA, OTHER), edited(DEC_1, OTHER, ALPHA)),
        (wrote(".git/info/exclude", IGNORES), wrote(".git/info/exclude", "")),
        (appended(".gitignore", IGNORES), wrote(".gitignore", FILES[".gitignore"])),
        (git("update-ref", ledger, "refs/keep/new"), git("update-ref", ledger, old)),
        (renamed(DEC_2, "docs/away.md"), renamed("docs/away.md", DEC_2)),
        (git("add", "-f", DEC_3), git("rm", "-q", "--cached", DEC_3)),
        (git("symbolic-ref", "HEAD", "refs/heads/side"), git("symbolic-ref", "HEAD", "refs/heads/main")),
        (wrote("docs/dec/sub/new.md", NOTE), removed("docs/dec/sub/new.md"))]
    done = [False] * len(pairs)
    engine = engines.start(clone.path)
    before, differed = kept_answers(engine, THREE), 0
    taken: list[tuple[int, bool]] = []
    for _ in range(30):
        number = draw.randrange(len(pairs))
        pairs[number][done[number]](clone)
        done[number] = not done[number]
        taken.append((number, done[number]))
        now, fresh = engine.answers(THREE), engines.fresh(clone.path, THREE)
        assert now == fresh, f"seed {seed}, after the steps {taken}"
        differed += before != fresh
        before = fresh
    assert differed > 15, f"seed {seed}: only {differed} steps of {len(taken)} changed an answer"
