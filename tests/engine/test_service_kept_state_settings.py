"""No setting changes what an object id gives (ADR-15.2.2, ADR-29.2.5), in memory or in the Derived index: a setting that
decides how git reads or prints an object is changed and put back while an engine reads (AC-601, *A setting changed and put back
during a refresh*).

Each engine here starts with an empty Derived index, so that it reads every object while the setting is the other one.
What it answers, and what `tessr check` finds in each tree from the index it left, are compared with what the clone gave
before any setting changed, from an empty index: a fresh engine of the same moment would read the same index."""

from __future__ import annotations

import itertools
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from support.kept import (BOUND_ENV, QUESTIONS, Clone, Engines, at_process, engines, kept_answers,
                          kept_clone)
from support.kept_steps import granted_objects_borrowed, mark_of_a_grant_held_elsewhere, removed_entry, replacement
from support.world import World

__all__ = ["engines"]

ASKED = {name: QUESTIONS[name] for name in ("find", "brief", "brief of DEC-2", "brief of DEC-3")}
TREES = ("default", "staged", "worktree")


def cut_clone(world: World) -> Clone:
    """A clone whose answers need its history: a configuration file that was renamed, a submodule in a Registry's folder
    whose commit changed, a removed entry, and a mark of a grant that the clone does not hold."""
    clone = kept_clone(world)
    config, away = ".tessera/registries.toml", "docs/registries.toml"
    clone.git("mv", config, away)
    clone.git("commit", "-q", "--no-verify", "-m", "the configuration moved")
    clone.git("mv", away, config)
    clone.git("commit", "-q", "--no-verify", "-m", "the configuration put back")
    for commit in (clone.git("rev-parse", "HEAD~1"), clone.git("rev-parse", "HEAD")):
        clone.git("update-index", "--add", "--cacheinfo", f"160000,{commit},docs/dec/part")
        clone.git("commit", "-q", "--no-verify", "-m", "a submodule's commit")
    removed_entry(clone)
    mark_of_a_grant_held_elsewhere(clone)
    replacement(clone)
    return clone


Change = tuple[Callable[[], object], Callable[[], object]]
"""What sets a setting to its other value, and what puts it back: writes of files alone, with no process."""


def file_made(path: Path, text: str) -> Change:
    def made() -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    return made, path.unlink


def replace_ref(name: str, by: str) -> Callable[[Clone], Change]:
    return lambda clone: file_made(clone.at(f".git/refs/replace/{clone.git('rev-parse', name)}"),
                                   clone.git("rev-parse", by) + "\n")


def other_blob(clone: Clone) -> Change:
    text = clone.write("../beside/blob.md", "# DEC-1 — Beacon replaced\n\nCites DEC-9.\n")
    return replace_ref("HEAD:docs/dec/DEC-1.md", clone.git("hash-object", "-w", str(text)))(clone)


def alternates(clone: Clone) -> Change:
    granted_objects_borrowed(clone)
    path = clone.at(".git/objects/info/alternates")
    text = path.read_text("utf-8")
    path.unlink()
    return file_made(path, text)


def configured(text: str) -> Callable[[Clone], Change]:
    def change(clone: Clone) -> Change:
        path = clone.at(".git/config")
        held = path.read_bytes()
        return lambda: path.write_bytes(held + text.encode()), lambda: path.write_bytes(held)
    return change


FOLLOWED = "[log]\n\tfollow = true\n"
SETTINGS: dict[str, Callable[[Clone], Change]] = {
    "a replace ref over a document's blob": other_blob,
    "a replace ref over a commit": replace_ref("refs/remotes/origin/main", "refs/keep/other"),
    "shallow": lambda clone: file_made(clone.at(".git/shallow"), clone.git("rev-parse", "HEAD") + "\n"),
    "info/grafts": lambda clone: file_made(clone.at(".git/info/grafts"), clone.git("rev-parse", "HEAD") + "\n"),
    "objects/info/alternates": alternates,
    "log.follow": configured(FOLLOWED),
    "log.showRoot": configured("[log]\n\tshowRoot = false\n"),
    "submodule.<name>.ignore": configured('[submodule "docs/dec/part"]\n\tignore = all\n')}


def together(*names: str) -> Callable[[Clone], Change]:
    def change(clone: Clone) -> Change:
        changes = [SETTINGS[name](clone) for name in names]
        return lambda: [away() for away, _ in changes], lambda: [back() for _, back in changes]
    return change


LIGHT = {name: SETTINGS[name] for name in ("a replace ref over a commit", "shallow", "info/grafts")} | {
    "the others": lambda clone: together("a replace ref over a document's blob", "objects/info/alternates")(clone),
    "the configuration": configured(FOLLOWED + "\tshowRoot = false\n[submodule \"docs/dec/part\"]\n\tignore = all\n")}
"""The same settings for every run, some changed at once: none of those hides what another one does. Each is changed
alone, at each point, among the slow tests."""


def checks(engines: Engines, clone: Clone) -> list[tuple[int, bytes]]:
    """What `tessr check` finds in each tree, by an engine started now that reads the Derived index as it is."""
    engine = engines.start(clone.path, **{BOUND_ENV: "0"})
    found = [engine.request("POST", "/v1/check", {"tree": tree})[:2] for tree in TREES]
    engine.stop()
    return found


def unread(clone: Clone) -> None:
    """The Derived index emptied."""
    shutil.rmtree(clone.at(".git/tessera/index"), ignore_errors=True)


def put_back_at_each_point(clone: Clone, engines: Engines, change: Change, first: int, stride: int, apart: int) -> None:
    unread(clone)
    expected, found = engines.fresh(clone.path, ASKED), checks(engines, clone)
    unread(clone)
    assert (engines.fresh(clone.path, ASKED), checks(engines, clone)) == (expected, found), "the clone is not at rest"
    away, back = change
    for number in itertools.count(first, stride):
        unread(clone)
        engine = engines.start(clone.path)
        question = list(ASKED.values())[number // stride % len(ASKED)]
        with at_process(number, away) as met, at_process(number + apart, back) as undone:
            engine.ask(question)
        if met and not undone:
            back()
        if not met:
            break
        assert engine.answers(ASKED) == expected, f"process {number}: an answer read under the other value"
        assert engine.proof()["proof"] == "reread", engine.proof()
        engine.stop()
        assert checks(engines, clone) == found, f"process {number}: the Derived index holds what the other value gave"
    assert number > first, "the engine started too few processes"


SOME = (2, 7, 5)
EACH = [(1, 1, 1), (1, 1, 6)]
"""The first process at which the setting changes, how many further the next engine's is, and how many processes later
it is put back: a few points in every run, each of them among the slow tests."""


@pytest.mark.parametrize("name, points", [
    *((name, SOME) for name in LIGHT),
    *(pytest.param(name, points, marks=pytest.mark.slow) for name in SETTINGS for points in EACH)],
    ids=lambda value: value.replace(" ", "-") if isinstance(value, str) else "-".join(map(str, value)))
def test_a_setting_put_back_while_the_engine_reads_leaves_nothing(world, engines, name, points):
    # refs: AC-601
    clone = cut_clone(world)
    put_back_at_each_point(clone, engines, (SETTINGS | LIGHT)[name](clone), *points)


def test_a_setting_changed_for_good_changes_no_answer(world, engines):
    # refs: AC-601
    """`log.follow` changed while an engine keeps a state, and left so, then put back: each answer is the fresh one, and
    the one from before, by the engine that keeps the state and by one that finds the Derived index it left."""
    clone = cut_clone(world)
    unread(clone)
    expected, found = engines.fresh(clone.path, ASKED), checks(engines, clone)
    away, back = configured(FOLLOWED)(clone)
    engine = engines.start(clone.path)
    assert kept_answers(engine, ASKED) == expected
    for change in (away, back):
        change()
        unread(clone)
        assert engine.answers(ASKED) == expected
        assert engines.fresh(clone.path, ASKED) == expected
        assert checks(engines, clone) == found


@pytest.mark.parametrize("points", [SOME, *(pytest.param(points, marks=pytest.mark.slow) for points in EACH)],
                         ids=lambda points: "-".join(map(str, points)))
def test_the_common_directory_put_back_while_the_engine_reads_leaves_nothing(world, engines, points):
    # refs: AC-601
    """`commondir`, in a linked worktree, names for a while a copy of the common directory whose default branch is on
    another commit."""
    main = cut_clone(world)
    main.git("worktree", "add", "-q", "-b", "linked", str(main.path.parent / "linked"))
    clone = Clone(world, main.path.parent / "linked")
    world.clones.append(clone.path)
    copy = main.path.parent / "beside/common"
    shutil.copytree(main.path / ".git", copy, ignore=shutil.ignore_patterns("tessera"))
    world.git(copy, "--git-dir", str(copy), "update-ref", "refs/remotes/origin/main", "refs/keep/other")
    path = clone.at(".git/commondir")
    held = path.read_bytes()
    put_back_at_each_point(clone, engines, (lambda: path.write_bytes(f"{copy}\n".encode()),
                                            lambda: path.write_bytes(held)), *points)
