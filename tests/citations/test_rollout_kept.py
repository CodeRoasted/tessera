"""A baseline an engine keeps (ADR-21.2) is the one its clone's history gives now, and is found once.

The naive reading of `support.manyregistries.reference` says what each baseline is. A kept one is asked again after what
could make it wrong: the clone's shallow boundary moved, a commit landed, a Registry withdrawn and declared again, a
version that does not parse, a horizon (ADR-6.2), a second worktree, and a request whose object reader failed
(ADR-29.2.2). The baselines of 4 commits asked in turn are each found once."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from support.manyregistries import (ABSENT, CONFIGURATION, NEW, PLAIN, TREE, declared, document_of, key_of, prefix_of,
                                    reference)
from support.world import write_lf
from tessr.citations import rollout
from tessr.foundation import gitio
from tessr.foundation.gitio import Git

BROKEN = declared({0: NEW}) + "\n[broken\n"
KEPT = 4
"""The commits whose baselines an engine keeps."""


def keys(count: int) -> list[str]:
    return [key_of(number) for number in range(count)]


def asked(repo: Path, coordinate: str, wanted: list[str], start: str | None = None) -> dict[str, str]:
    """The baselines of `wanted` at `coordinate`, asked in one request of this process, as an engine asks them."""
    return gitio.serve(lambda: {key: rollout.baseline(Git(repo), coordinate, key, start) for key in wanted})


def landed(world, repo: Path, text: str, message: str = "a version") -> str:
    world.write_config(repo, text, remote=None)
    return world.commit_all(repo, message)


def history(world, name: str, versions: list[dict[int, str] | str], documents: int = 0) -> tuple[Path, list[str]]:
    """A repository whose `main` holds each of `versions`, a state per Registry or a whole text, one commit each, and a
    commit that leaves the configuration alone before each but the first; the commits of the versions. The first holds
    one document of each of the first `documents` registries."""
    repo = world.repo(name)
    for number in range(documents):
        (repo / document_of(number)).parent.mkdir(parents=True)
        write_lf(repo / document_of(number), f"# {prefix_of(number)}-1 — One\n\nBody.\n")
    commits = []
    for number, version in enumerate(versions):
        if number:
            write_lf(repo / "notes.txt", f"{number}\n")
            world.commit_all(repo, "no version")
        text = version if isinstance(version, str) else declared(version, f"edition {number}")
        commits.append(landed(world, repo, text))
    return repo, commits


def shallow(world, repo: Path, name: str, depth: int) -> Path:
    path = world.root / name
    world.git(world.root, "clone", "-q", "--depth", str(depth), repo.as_uri(), str(path))
    world.clones.append(path)
    return path


# -- the shallow boundary ------------------------------------------------------------------------------------------------


def test_a_kept_baseline_follows_the_shallow_boundary(world):
    # refs: AC-draft-ca41c2-1
    """Asked at one commit in a clone deepened twice, unshallowed, then shallowed again, through the clone and through a
    linked worktree of it, whose shallow file is the clone's."""
    repo, commits = history(world, "full", [{0: PLAIN, 1: NEW, 2: PLAIN}, {0: NEW, 1: NEW, 2: PLAIN},
                                            {0: NEW, 1: NEW, 2: NEW}, {0: NEW, 1: NEW, 2: NEW, 3: NEW}])
    clone = shallow(world, repo, "clone", 1)
    linked = world.root / "linked"
    world.git(clone, "worktree", "add", "-q", "--detach", str(linked))
    seen = []
    for fetch in (None, "--depth=2", "--depth=4", "--unshallow", "--depth=1"):
        if fetch is not None:
            world.git(clone, "fetch", "-q", fetch, "origin", "main")
        expected = reference(clone, commits[-1], keys(4), world.env)
        for at in (clone, linked):
            assert asked(at, commits[-1], keys(4)) == expected, f"after fetch {fetch}, in {at.name}"
        seen.append(tuple(expected.values()))
    assert len(set(seen)) == 4, f"the boundary moved no baseline, so this proves nothing: {seen}"


def test_an_engine_that_lives_across_an_unshallowing_answers_as_a_new_one(world):
    # refs: AC-draft-ca41c2-1
    """`status` asks the baselines of a shallow clone, which `check` refuses. Once the clone is unshallowed, the same
    engine's `check` and `status` name the baselines a full clone has."""
    count = 3
    repo, commits = history(world, "full", [{n: PLAIN for n in range(count)}, {0: NEW, 1: PLAIN, 2: PLAIN},
                                            {0: NEW, 1: NEW, 2: PLAIN}, {0: NEW, 1: NEW, 2: NEW}], documents=count)
    tip = commits[-1]
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    clone = shallow(world, repo, "clone", 2)
    world.git(clone, "fetch", "-q", "--depth=1", "origin", "refs/tessera/*:refs/tessera/*")

    def status() -> dict[str, str]:
        answer = world.tessr(clone, "status", "--json")
        assert answer.code == 0, answer.out + answer.err
        return {notice["registry"]: notice["baseline"] for notice in answer.json()["notices"]
                if notice["kind"] == "shape"}

    before = status()
    starts = world.engine_starts()
    assert before == reference(clone, tip, keys(count), world.env)
    world.git(clone, "fetch", "-q", "--unshallow", "origin")
    expected = reference(repo, tip, keys(count), world.env)
    assert before != expected, "the boundary hid no baseline, so this proves nothing"
    checked = world.tessr(clone, "check", "--json")
    assert checked.json().get("baselines") == expected, checked.out + checked.err
    assert status() == expected
    assert world.engine_starts() == starts, "a second engine answered, so this proves nothing"


# -- the history's shapes ------------------------------------------------------------------------------------------------


def test_a_new_commit_is_asked_afresh(world):
    # refs: AC-draft-ca41c2-1
    """Each version landed and asked in turn, in a process that has answered at every commit before it: the Registry is
    withdrawn, declared again, taken off `"new"` and put back; then every commit again, newest first."""
    versions = [{0: NEW}, {0: NEW, 1: PLAIN}, {0: NEW, 1: NEW}, {0: ABSENT, 1: NEW}, {0: NEW, 1: PLAIN},
                {0: NEW, 1: NEW}]
    repo = world.repo("grown")
    expected = {}
    for number, version in enumerate(versions):
        commit = landed(world, repo, declared(version, f"edition {number}"))
        expected[commit] = reference(repo, commit, keys(3), world.env)
        assert asked(repo, commit, keys(3)) == expected[commit], f"version {number}"
    assert len({tuple(found.values()) for found in expected.values()}) >= 4, expected
    for commit in reversed(expected):
        assert asked(repo, commit, keys(3)) == expected[commit]


def test_a_registry_declared_again_is_adopted_again(world):
    # refs: AC-draft-ca41c2-1
    """Declared under `"new"`, removed, declared again under `"new"`: the last run alone counts, and its first commit is
    the adoption. A Registry declared all along keeps the baseline of its own run."""
    repo, commits = history(world, "again", [{0: NEW, 1: PLAIN}, {0: ABSENT, 1: NEW}, {0: NEW, 1: NEW}, {0: NEW, 1: NEW}])
    before = world.git(repo, "rev-parse", f"{commits[1]}^")
    assert asked(repo, commits[-1], keys(3)) == {"r000": commits[2], "r001": before, "r002": TREE}


@pytest.mark.parametrize("broken", [BROKEN, "\ufeff\x00"], ids=["not-toml", "no-text"])
def test_a_version_that_does_not_parse_is_neither_new_nor_absent(world, broken):
    # refs: AC-draft-ca41c2-1
    """Between two versions that declare a Registry under `"new"`, it ends the run and adopts nothing: the baseline is
    the first parent of the commit after it. A Registry first declared after it has the same one. At the tip, each
    Registry's baseline is the tip."""
    repo, commits = history(world, "broken", [{0: NEW}, broken, {0: NEW, 1: NEW}])
    parent = world.git(repo, "rev-parse", f"{commits[2]}^")
    assert asked(repo, commits[2], keys(3)) == {"r000": parent, "r001": parent, "r002": TREE}
    assert asked(repo, commits[1], keys(2)) == {"r000": commits[1], "r001": commits[1]}


def test_a_horizon_bounds_the_answer_and_not_what_is_kept(world):
    # refs: AC-draft-ca41c2-1
    """One commit asked with no horizon, with each commit of the branch as the horizon, oldest first then newest first,
    and with none again: a baseline behind the horizon is the horizon, and any other stands."""
    repo, commits = history(world, "horizon", [{0: NEW, 1: PLAIN}, {0: NEW, 1: NEW}, {0: NEW, 1: NEW, 2: NEW},
                                               {0: NEW, 1: NEW, 2: NEW}])
    chain = world.git(repo, "log", "--first-parent", "--reverse", "--format=%H", "main").split()
    raw = reference(repo, commits[-1], keys(4), world.env)
    assert asked(repo, commits[-1], keys(4)) == raw
    for at, start in [*enumerate(chain), *reversed(list(enumerate(chain)))]:
        expected = {key: found if found == TREE or chain.index(found) >= at else start for key, found in raw.items()}
        assert asked(repo, commits[-1], keys(4), start) == expected, f"the horizon at commit {at}"
    assert asked(repo, commits[-1], keys(4)) == raw


def test_two_worktrees_of_a_clone_each_get_their_own_answer(world):
    # refs: AC-draft-ca41c2-1
    """One engine, two worktrees: the second's branch declares under `"new"` a Registry that the default branch declares
    with no shape, and one that it does not declare. The first asks before and after it, and names neither."""
    repo, commits = history(world, "main-worktree", [{0: PLAIN, 1: PLAIN}, {0: NEW, 1: PLAIN}])
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    linked = world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "-b", "work", str(linked))
    world.write_config(linked, declared({0: NEW, 1: NEW, 2: NEW}), remote=None)
    before = world.git(repo, "rev-parse", f"{commits[1]}^")

    def named(at: Path) -> dict[str, str]:
        answer = world.tessr(at, "check", "--json")
        assert "baselines" in answer.json(), answer.out + answer.err
        return answer.json()["baselines"]

    for _ in range(2):
        assert named(repo) == {"r000": before}
        assert named(linked) == {"r000": before, "r001": commits[1], "r002": TREE}


# -- what is kept, and what is not ---------------------------------------------------------------------------------------


@pytest.fixture
def walks(monkeypatch) -> Callable[[], int]:
    """The walks of the configuration's history this process has made since the last ask."""
    made: list[tuple[str, ...]] = []
    real = Git.popen

    def started(self: Git, args: tuple[str, ...], *rest, **named):
        if "log" in args and CONFIGURATION in args:
            made.append(tuple(args))
        return real(self, args, *rest, **named)

    monkeypatch.setattr(Git, "popen", started)

    def since() -> int:
        count = len(made)
        made.clear()
        return count

    return since


def test_the_baselines_of_four_commits_are_each_found_by_one_walk_and_kept(world, walks):
    # refs: AC-draft-ca41c2-1
    """70 registries, asked at 4 commits in turn, three times over, one request each: one walk a commit in the first
    round, none after it."""
    count = 70
    repo, commits = history(world, "kept", [{n: NEW if n % KEPT <= version else PLAIN for n in range(count)}
                                            for version in range(KEPT)])
    expected = {commit: reference(repo, commit, keys(count), world.env) for commit in commits}
    walks()
    rounds = []
    for _ in range(3):
        for commit in commits:
            assert asked(repo, commit, keys(count)) == expected[commit]
        rounds.append(walks())
    assert rounds == [KEPT, 0, 0]


@pytest.mark.parametrize("failing", ["before-the-ask", "at-the-read"])
def test_a_request_whose_reader_failed_keeps_no_baseline(world, walks, monkeypatch, failing):
    # refs: AC-draft-ca41c2-1, AC-312
    """The reader fails before the baselines are asked, or as it reads the configuration's versions, and each later read
    answers that there is no such object, as a call site that caught the failure could make of it. The request answers
    the failure; the next one walks the history again and has the right baselines, which the one after it finds kept."""
    repo, commits = history(world, "failed", [{0: PLAIN}, {0: NEW}, {0: NEW, 1: NEW}])
    expected = reference(repo, commits[-1], keys(3), world.env)

    def fail() -> None:
        scope = gitio._SCOPE.get(None)
        if scope.failed() is None:
            scope.record(gitio.ReaderFailed("fatal: injected by the test"))

    def unread(self: Git, questions: list[str]) -> list[None]:
        fail()
        return [None] * len(questions)

    def job() -> dict[str, str]:
        if failing == "before-the-ask":
            fail()
        return {key: rollout.baseline(Git(repo), commits[-1], key) for key in keys(3)}

    with monkeypatch.context() as patch:
        patch.setattr(Git, "objects", unread)
        with pytest.raises(gitio.ReaderFailed):
            gitio.serve(job)
    walks()
    assert asked(repo, commits[-1], keys(3)) == expected
    assert walks() > 0, "the failed request kept an answer"
    assert asked(repo, commits[-1], keys(3)) == expected
    assert walks() == 0, "the request that did not fail kept none"
