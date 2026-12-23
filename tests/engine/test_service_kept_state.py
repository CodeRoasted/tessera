"""`find`, `brief` and the Prompt hint answer from the kept state what an engine that keeps nothing answers, for each
input that can change an answer (AC-601, *One test per input*), the reread alone proving the state
(ADR-15.2.4).

A case is a list of steps. Before the first, the engine has answered every question from memory (`kept_answers`). After
each, every question is asked as soon as the step returns, and compared with the answer of an engine started then, in a
process of its own, with `TESSR_KEPT_STATE_BYTES=0`. `differs` names the questions whose fresh answer the steps
change, and `each` says that every step changes one: an answer out of date fails there, and a case that no longer
changes them fails as well.

These cases show that a change is seen. That none is missing is shown by `test_service_kept_state_trace` and
`test_service_kept_state_record`, which hold no list of inputs."""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.kept import (DEC_1, DEC_2, DEC_3, FILES, FIND, LEDGERS, QUESTIONS, REGISTRIES, THREE, UNTRACKED_DEC_3,
                          Clone, Engines, Question, changed, engines, kept_answers, kept_clone)
from support.kept_steps import (ALPHA, IGNORES, OTHER, Step, another_commit, appended, back_to, beside, configured, edited,
                                filter_set, filtered, git, git_file, grant_fetched_by_its_id, granted_objects_borrowed,
                                hard_linked, head_named_in, in_git_order, linked, made, mark_of_a_grant_held_elsewhere,
                                moved_in, monitor_set, monitored, new_ledger_kept_aside, nothing_declared,
                                other_default_branch, outside, packed_line_changed, removed, removed_entry, renamed,
                                replaced, replaced_blob, replaced_commit, replacement, same_size_and_time,
                                through_the_link, user_file, user_setting, without_info, wrote)
from support.scopes import TERM, landed, names_fixture, spelled
from support.view import ok
from support.world import SYMLINKS, run_bounded

__all__ = ["engines"]

NAMES_LEDGER = "refs/tessera/alloc/lexicon"
"""The Ledger of `pub`'s names, in its store."""


def asked(term: str) -> Question:
    return "/v1/brief", {"term": term, "tree": "worktree"}, None


@dataclass(frozen=True)
class Case:
    name: str
    steps: tuple[Step, ...]
    differs: frozenset[str]
    prepare: tuple[Step, ...] = ()
    each: bool = False
    never: bool = False
    marks: tuple[pytest.MarkDecorator, ...] = ()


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
    Case("an edit under assume-unchanged", (edited(DEC_1, ALPHA, OTHER),), CITERS,
         (git("update-index", "--assume-unchanged", DEC_1),)),
    Case("a change added", (git("add", DEC_1),), frozenset(), (edited(DEC_1, ALPHA, OTHER),)),
    Case("an untracked document added", (git("add", DEC_3),), frozenset(), HOLDS_DEC_3),
    Case("a document taken out of the index", (git("rm", "-q", "--cached", DEC_2),), frozenset({"find"}),
         (wrote(".gitignore", "/docs/dec/DEC-2.md\n"),)),
    Case("a citing file taken out of the index", (git("rm", "-q", "--cached", "README.md"),), CITERS,
         (wrote(".gitignore", "/README.md\n"),)),
    # 5. HEAD.
    Case("another commit", (back_to("HEAD~1"),), TEXT, (another_commit,)),
    Case("another branch at the same commit", (git("symbolic-ref", "HEAD", "refs/heads/side"),),
         TEXT, (nothing_declared,)),
    Case("another commit under a detached HEAD", (git("checkout", "-q", "--detach", "HEAD~1"),), TEXT,
         (another_commit, git("checkout", "-q", "--detach"))),
    Case("a branch checked out at a detached HEAD", (git("symbolic-ref", "HEAD", "refs/heads/main"),), TEXT,
         (nothing_declared, git("checkout", "-q", "--detach"))),
    # 6. Refs.
    Case("a Ledger ref moved", (git("fetch", "-q", "origin", LEDGERS),), frozenset({"hint", "brief of DEC-3"}),
         (wrote(DEC_3, UNTRACKED_DEC_3),)),
    Case("a Ledger ref moved in packed-refs", (packed_line_changed,), frozenset({"hint", "brief of DEC-3"}),
         (wrote(DEC_3, UNTRACKED_DEC_3), new_ledger_kept_aside)),
    Case("refs packed", (git("pack-refs", "--all"),), frozenset()),
    Case("a replace ref over a commit", (replaced_commit,), frozenset(), never=True),
    Case("a replace ref over a document's blob", (replaced_blob,), frozenset(), never=True),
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
    Case("HEAD in shallow", (head_named_in("shallow"),), frozenset({"brief of DEC-2"}), (removed_entry,)),
    Case("HEAD in info/grafts", (head_named_in("info/grafts"),), frozenset({"brief of DEC-2"}), (removed_entry,)),
    Case("another repository's objects in alternates", (granted_objects_borrowed,), frozenset({"brief of DEC-3"}),
         (mark_of_a_grant_held_elsewhere,)),
    Case("a setting that names no file", (git("config", "core.autocrlf", "input"),), TEXT,
         (lambda clone: clone.write(DEC_1, FILES[DEC_1].replace("\n", "\r\n")),)),
    Case("the refspecs of a remote", (git("config", "remote.origin.fetch", "+refs/heads/side:refs/remotes/origin/side"),),
         TEXT, (git("update-ref", "-d", "refs/remotes/origin/main"),)),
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
    Case(".tessera/moves", (wrote(".tessera/moves", "not a move\n"), wrote(".tessera/moves", "")), TEXT, each=True),
    # 10. Links. The link stays the same, what it names changes: `LINKS`, below.
    ignored("an excludes file reached through a link", beside("target", IGNORES),
            prepare=(beside("ignore", ""), linked("../beside/ignore", "target"),
                     configured("core.excludesFile", "ignore")), marks=(SYMLINKS,)),
    # 11. A folder that becomes a repository: git lists none of its documents.
    Case("a folder made a repository", in_git_order("docs/dec/notes"), CITERS, (wrote("docs/dec/notes/new.md", NOTE),)),
    Case("a folder whose .git is a file", (git_file, lambda clone: outside(clone, "apart.git").rename(
        outside(clone, "gone.git"))), CITERS, (wrote("docs/dec/notes/new.md", NOTE),)),
    # 13. A commit that a High-water mark names, which no ref leads to: it arrives by its id, then goes.
    Case("a commit fetched by its id, then pruned", (grant_fetched_by_its_id, git("prune", "--expire=now")),
         frozenset({"brief of DEC-3"}), (mark_of_a_grant_held_elsewhere,), each=True),
    # 15. The program of a clean filter: neither the document nor the configuration changes.
    Case("a filter's program, over a changed document", (filtered("omega"),), frozenset({"find"}),
         (filter_set(DEC_1), appended(DEC_1, "\nThe beacon again.\n"))),
    Case("a filter's program, over an untracked document", (filtered("omega"),), frozenset({"find"}),
         (*HOLDS_DEC_3, wrote(DEC_3, UNTRACKED_DEC_3.replace("charlie", "alpha")), filter_set(DEC_3))),
    # The program that `core.fsmonitor` names, whose answer decides which files git looks at.
    Case("a monitor's program", (monitored("/"),), CITERS, (monitor_set, edited(DEC_1, ALPHA, OTHER))),
]

WITHOUT_RULINGS = ('title = "Rulings"', 'title = "Judgments"')


def _exclude_edited(clone: Clone, target: Path, turn: int) -> None:
    target.write_bytes((IGNORES if turn % 2 else "nothing\n").encode())


def _config_edited(clone: Clone, target: Path, turn: int) -> None:
    clone.write("../beside/ignore", IGNORES)
    clone.world.git(clone.path.parent, "config", "--file", str(target), "core.excludesFile",
                    outside(clone, "ignore" if turn % 2 else "absent").as_posix())


def _registries_edited(clone: Clone, target: Path, turn: int) -> None:
    text = target.read_text("utf-8")
    target.write_bytes(text.replace(*(WITHOUT_RULINGS if turn % 2 else reversed(WITHOUT_RULINGS))).encode())


LINKS = {".git/info/exclude": _exclude_edited, ".git/config": _config_edited,
         ".tessera/registries.toml": _registries_edited}
"""The files that git and the engine follow a link for, each with what makes its target's content the one of a turn:
each turn's changes an answer."""


@SYMLINKS
@pytest.mark.parametrize("where", ["scratch/held", "../beside/held"], ids=["in-an-ignored-folder", "outside"])
@pytest.mark.parametrize("rel", LINKS)
def test_a_change_behind_a_link_is_in_the_next_answer(world, engines, rel, where):
    # refs: AC-601
    """`rel` is a link that no step touches. Its target is edited, then the target's folder is replaced by another; then
    the target goes, and comes back while the link dangles."""
    clone = kept_clone(world)
    for step in HOLDS_DEC_3:
        step(clone)
    edit, folder = LINKS[rel], clone.path / where
    folder.mkdir(parents=True)
    target, path = folder / "target", clone.at(rel)
    target.write_bytes(path.read_bytes())
    edit(clone, target, 0)
    path.unlink()
    path.symlink_to(Path(os.path.relpath(target, path.parent)))

    def another_folder(clone: Clone) -> None:
        other = folder.with_name("other")
        shutil.copytree(folder, other)
        edit(clone, other / "target", 2)
        folder.rename(folder.with_name("away"))
        other.rename(folder)

    def gone(clone: Clone) -> None:
        target.rename(target.with_name("away"))

    def back(clone: Clone) -> None:
        target.with_name("away").rename(target)

    steps: tuple[Step, ...] = (lambda clone: edit(clone, target, 1), another_folder)
    if rel == ".git/info/exclude":
        steps += (lambda clone: edit(clone, target, 3),)
    followed(clone, engines, (*steps, gone, back), QUESTIONS, each=True)


def followed(clone: Clone, engines: Engines, steps: tuple[Step, ...], questions: dict[str, Question],
             each: bool = False) -> set[str]:
    """Each step taken and every question asked after it, its answer the fresh one; the questions whose answer
    changed, at least one at every step when `each`."""
    engine = engines.start(clone.path)
    before = kept_answers(engine, questions)
    differ: set[str] = set()
    for number, step in enumerate(steps, 1):
        step(clone)
        now = engine.answers(questions)
        fresh = engines.fresh(clone.path, questions)
        for name in questions:
            assert now[name] == fresh[name], f"step {number}, {name}: not the answer of an engine that keeps nothing"
        assert not each or changed(before, fresh), f"step {number} no longer changes an answer"
        differ |= changed(before, fresh)
        before = fresh
    return differ


@pytest.mark.parametrize("case", [pytest.param(case, id=case.name.replace(" ", "-"), marks=case.marks)
                                  for case in CASES])
def test_a_change_is_in_the_next_answer(world, engines, case):
    # refs: AC-601
    clone = kept_clone(world)
    for step in case.prepare:
        step(clone)
    differ = followed(clone, engines, case.steps, QUESTIONS, case.each)
    assert not (case.never and differ), f"a change that is no input of an answer changed {differ}"
    assert differ >= case.differs, f"the steps no longer change every answer they are here to change: {differ}"


LINKED: dict[str, tuple[Step, ...]] = {
    "a document of the same size and time": (),
    "a Ledger ref moved": (),
    "another branch at the same commit": (git("symbolic-ref", "HEAD", "refs/heads/main"),),
    "info/exclude": (),
    "core.excludesFile set in config.worktree": (),
    "an edit hidden by assume-unchanged": ()}
"""The cases asked again in a linked worktree by every run: the inputs that lie in its own git directory, those in the
one it shares, and a document. The steps are the case's own, or those given here where the worktree makes them others.
The other cases are asked there too, among the slow tests."""


def in_a_linked_worktree(clone: Clone) -> Clone:
    path = clone.path.parent / "linked"
    clone.git("worktree", "add", "-q", "-b", "linked", str(path))
    clone.world.clones.append(path)
    return Clone(clone.world, path)


@pytest.mark.parametrize("name", [pytest.param(case.name, id=case.name.replace(" ", "-"), marks=(
    *case.marks, *(() if case.name in LINKED else (pytest.mark.slow,)))) for case in CASES])
def test_a_change_is_in_the_next_answer_of_a_linked_worktree(world, engines, name):
    # refs: AC-601
    main = kept_clone(world)
    clone = in_a_linked_worktree(main)
    case = next(case for case in CASES if case.name == name)
    for step in case.prepare:
        step(clone)
    differ = followed(clone, engines, LINKED.get(name) or case.steps, QUESTIONS, case.each)
    assert differ >= case.differs, f"the steps no longer change every answer they are here to change: {differ}"


def test_a_linked_worktree_replaced_by_another_folder(world, engines):
    # refs: AC-601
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
    # refs: AC-601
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
    # refs: AC-601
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
    # refs: AC-601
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
    # refs: AC-601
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
    # refs: AC-601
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
    # refs: AC-601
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


def pairs(clone: Clone) -> list[tuple[Step, Step]]:
    """Changes of each kind above that can be undone, each with what undoes it. The clone is prepared for them all."""
    clone.write(DEC_3, UNTRACKED_DEC_3)
    new_ledger_kept_aside(clone)
    ledger, main = "refs/tessera/fetched/origin/dec", "refs/remotes/origin/main"
    old, tip = clone.git("rev-parse", ledger), clone.git("rev-parse", main)
    replacement(clone)
    filter_set("docs/rulings.md")(clone)
    for step in (git("branch", "side"), beside("ignore", IGNORES), beside("empty", ""), other_default_branch,
                 git("config", "include.path", outside(clone, "included").as_posix())):
        step(clone)

    def unlisted(clone: Clone) -> None:
        clone.at(".git/info/exclude").unlink()

    return [
        (edited(DEC_1, ALPHA, OTHER), edited(DEC_1, OTHER, ALPHA)),
        (renamed(DEC_2, "docs/away.md"), renamed("docs/away.md", DEC_2)),
        (wrote("docs/dec/sub/new.md", NOTE), removed("docs/dec/sub/new.md")),
        (edited("README.md", "DEC-1, DEC-2", "DEC-2"), edited("README.md", "DEC-2", "DEC-1, DEC-2")),
        (git("add", "-f", DEC_3), git("rm", "-q", "--cached", DEC_3)),
        (git("update-index", "--assume-unchanged", DEC_1), git("update-index", "--no-assume-unchanged", DEC_1)),
        (git("symbolic-ref", "HEAD", "refs/heads/side"), git("symbolic-ref", "HEAD", "refs/heads/main")),
        (git("update-ref", ledger, "refs/keep/new"), git("update-ref", ledger, old)),
        (git("update-ref", main, "refs/keep/other"), git("update-ref", main, tip)),
        (git("replace", tip, "refs/keep/other"), git("replace", "-d", tip)),
        (git("remote", "set-head", "origin", "other"), git("remote", "set-head", "origin", "main")),
        (git("pack-refs", "--all"), git("pack-refs", "--all")),
        (wrote(".git/info/exclude", IGNORES), unlisted),
        (wrote(".git/shallow", f"{tip}\n"), removed(".git/shallow")),
        (wrote(".git/info/grafts", f"{tip}\n"), removed(".git/info/grafts")),
        (granted_objects_borrowed, removed(".git/objects/info/alternates")),
        (configured("core.excludesFile", "ignore"), configured("core.excludesFile", "empty")),
        (beside("included", "[core]\n\tautocrlf = input\n"), lambda clone: outside(clone, "included").unlink()),
        (user_file(".config/git/ignore", IGNORES), user_file(".config/git/ignore", "")),
        (appended(".gitignore", IGNORES), wrote(".gitignore", FILES[".gitignore"])),
        (wrote("docs/.gitattributes", "*.md text eol=crlf\n"), removed("docs/.gitattributes")),
        (edited(".tessera/registries.toml", *WITHOUT_RULINGS), edited(".tessera/registries.toml", *WITHOUT_RULINGS[::-1])),
        (appended("docs/rulings.md", "\nalpha\n"), wrote("docs/rulings.md", FILES["docs/rulings.md"])),
        (filtered("omega"), filtered("gamma"))]


@pytest.mark.parametrize("steps", [40, pytest.param(1000, marks=pytest.mark.slow)])
def test_a_session_of_random_changes(world, engines, steps):
    # refs: AC-601
    """Changes drawn one after the other, each made or undone, and each answer the fresh one after each."""
    seed = 20261223
    draw = random.Random(seed)
    clone = kept_clone(world)
    changes = pairs(clone)
    done = [False] * len(changes)
    engine = engines.start(clone.path)
    before, differed = kept_answers(engine, THREE), 0
    taken: list[tuple[int, bool]] = []
    for _ in range(steps):
        number = draw.randrange(len(changes))
        changes[number][done[number]](clone)
        done[number] = not done[number]
        taken.append((number, done[number]))
        now, fresh = engine.answers(THREE), engines.fresh(clone.path, THREE)
        assert now == fresh, f"seed {seed}, after the steps {taken}"
        differed += before != fresh
        before = fresh
    assert differed > steps // 3, f"seed {seed}: only {differed} steps of {len(taken)} changed an answer"


MOUNTED = """
import subprocess, sys
from pathlib import Path
from support.kept import DEC_1, QUESTIONS, Engines, changed, kept_answers

clone, engines = Path(sys.argv[1]), Engines()
engine = engines.start(clone)
before = kept_answers(engine, QUESTIONS)
for command in (["mount", "-t", "tmpfs", "none", "docs/dec"], ["umount", "docs/dec"]):
    subprocess.run(command, cwd=clone, check=True)
    now, fresh = engine.answers(QUESTIONS), engines.fresh(clone, QUESTIONS)
    assert now == fresh, f"{command[0]}: not the answers of an engine that keeps nothing"
    assert changed(before, fresh), f"{command[0]} changes no answer"
    before = fresh
engines.stop()
"""
"""An engine asked while a file system is mounted over a storage folder, then unmounted, in one mount namespace."""


def _own_mounts() -> bool:
    return sys.platform == "linux" and shutil.which("unshare") is not None and subprocess.run(
        ["unshare", "-Urm", "mount", "-t", "tmpfs", "none", "/mnt"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _own_mounts(), reason="this system gives a user no mount namespace of its own")
def test_a_file_system_mounted_over_a_storage_folder(world):
    # refs: AC-601
    clone = kept_clone(world)
    ran = run_bounded(["unshare", "-Urm", sys.executable, "-c", MOUNTED, str(clone.path)], capture_output=True,
                      encoding="utf-8", env=world.env | {"PYTHONPATH": str(Path(__file__).parents[1])})
    assert ran.returncode == 0, ran.stderr
