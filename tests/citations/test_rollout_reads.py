"""What finding the baselines of many registries under `shape.enforce = "new"` costs (ADR-21.2), by counts and never by
time: in one engine, each read and each parse of a version of the configuration, and each git process.

With R registries and V versions of the configuration the work grows as V plus R, never as R times V:
- a request reads and parses each version, and the configuration of each baseline, a number of times that does not depend
  on R;
- the first request of an engine walks the configuration's history once, and one more version adds one read and one parse;
- a request the engine answers again at the same commit walks no history, and costs the same whatever R and V;
- one more Registry adds a few git processes to a first request, and one more version adds none.

Counted at 4 registries, then at 16 and at 65: an engine that remembers one answer per Registry in 64 places loses each
before it is asked again at 65, the smallest R that shows it."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.manyregistries import CONFIGURATION, COUNTING, NEW, PLAIN, declared, document_of, key_of, prefix_of
from support.world import SRC, World, path_first, removed, run_bounded, write_lf, write_sitecustomize

FEW, BELOW, ABOVE = 4, 16, 65
"""The numbers of registries measured: the first is what the others are compared with."""
VERSIONS = (3, 6)
"""The numbers of versions each repository is measured at; its registries take `"new"` over the first three."""
FIRST = ("check-first", "changed-first", "commit-first")
"""The requests a new engine answers first; the Derived index is deleted before each."""
AGAIN = ("check-again", "changed-again", "commit-again")
"""The same requests to an engine that has answered at the same commit."""
PROCESSES_PER_REGISTRY = 2
"""The git processes one more Registry may add to a first request: each lists its folder at its baseline."""


@dataclass(frozen=True)
class Work:
    """What one request did: the versions of the configuration it read and parsed, each counted as often as it was; its
    git processes; and those of them that walk the configuration's history."""

    reads: int
    parses: int
    processes: int
    walks: int


class Counted:
    """A Local mode repository of `count` registries, one old document each, and the engine that logs what it does."""

    def __init__(self, world: World, count: int):
        self.world, self.count = world, count
        shim = world.root / f"counting-{count}"
        write_sitecustomize(shim, COUNTING)
        self.log = world.root / f"counting-{count}.log"
        self.env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_COUNT_LOG": str(self.log)}
        self.edits = 0
        self.landed = 0
        self.repo: Path = world.repo(f"many-{count}")
        for number in range(count):
            path = self.repo / document_of(number)
            path.parent.mkdir(parents=True)
            write_lf(path, f"# {prefix_of(number)}-1 — One\n\nBody.\n")
        self.land(VERSIONS[0])
        for argv in (("setup", "converge"), ("setup", "hooks")):
            done = world.tessr(self.repo, *argv, "--json")
            assert done.code == 0, done.out + done.err

    def land(self, versions: int) -> None:
        """Versions of the configuration landed on `main` until it has `versions`: every Registry is declared from the
        first, and stands under `"new"` from the first, the second or the third."""
        self.world.git(self.repo, "checkout", "-q", "-f", *(["main"] if self.landed else ["-B", "main"]))
        for version in range(self.landed, versions):
            states = {number: NEW if version >= number % 3 else PLAIN for number in range(self.count)}
            self.world.write_config(self.repo, declared(states, f"edition {version}"), remote=None)
            self.world.commit_all(self.repo, f"version {version}")
        self.landed = versions

    def edit(self) -> None:
        self.edits += 1
        path = self.repo / document_of(1)
        write_lf(path, path.read_text("utf-8") + f"\nEdit {self.edits}.\n")

    def new_engine(self) -> None:
        self.world.tessr(self.repo, "system", "engine", "stop")
        removed(self.repo / ".git/tessera/index")

    def check(self, *argv: str) -> None:
        checked = self.world.tessr(self.repo, "check", *argv, "--json", env=self.env)
        assert checked.code == 0, checked.out + checked.err
        assert set(checked.json()["baselines"]) == {key_of(number) for number in range(self.count)}, checked.out

    def commit(self) -> None:
        """One edited document committed through the installed hook, on `work`, so the default branch stays."""
        self.edit()
        self.world.git(self.repo, "add", "-A")
        done = run_bounded(["git", "commit", "-q", "-m", "an edit"], cwd=self.repo, capture_output=True,
                           env={**self.world.env, **self.env})
        assert done.returncode == 0, done.stdout + done.stderr

    def counted(self, request: Callable[[], None]) -> Work:
        """What the engine did for `request`, by the versions of the configuration `main` holds."""
        self.log.unlink(missing_ok=True)
        request()
        events = [json.loads(line) for line in self.log.read_text("utf-8").splitlines()] if self.log.exists() else []
        kinds = {kind: [value for logged, value in events if logged == kind] for kind in ("read", "parse", "git")}
        assert all(kinds.values()), f"the engine logged {({k: len(v) for k, v in kinds.items()})}: the shim did not run"
        return Work(sum(blob in self.versions for blob in kinds["read"]),
                    sum(blob in self.versions for blob in kinds["parse"]), len(kinds["git"]),
                    sum("log" in args and CONFIGURATION in args for args in kinds["git"]))

    def measured(self, versions: int) -> dict[str, Work]:
        """Each request of `FIRST` and `AGAIN`, the default branch holding `versions` versions."""
        self.land(versions)
        git = self.world.git
        commits = git(self.repo, "log", "--format=%H", "main", "--", CONFIGURATION).split()
        self.versions = {git(self.repo, "rev-parse", f"{commit}:{CONFIGURATION}") for commit in commits}
        assert len(self.versions) == versions
        git(self.repo, "checkout", "-q", "-B", "work")
        out = {}
        self.new_engine()
        out["check-first"] = self.counted(self.check)
        out["check-again"] = self.counted(self.check)
        self.edit()
        self.new_engine()
        out["changed-first"] = self.counted(lambda: self.check("--changed"))
        out["changed-again"] = self.counted(lambda: self.check("--changed"))
        self.new_engine()
        out["commit-first"] = self.counted(self.commit)
        out["commit-again"] = self.counted(self.commit)
        self.world.tessr(self.repo, "system", "engine", "stop")
        return out


@pytest.fixture(scope="module")
def work(sandboxed_process, tmp_path_factory) -> Iterator[dict[tuple[int, int], dict[str, Work]]]:
    """What each request did, by the registries and the versions: measured once for the tests of this file."""
    world = World(tmp_path_factory.mktemp("many"))
    try:
        out = {}
        for count, numbers in ((FEW, VERSIONS), (BELOW, VERSIONS[:1]), (ABOVE, VERSIONS)):
            repo = Counted(world, count)
            out |= {(count, versions): repo.measured(versions) for versions in numbers}
        yield out
    finally:
        world.stop_all()


def held(bounds: list[tuple[str, int, int]]) -> None:
    """Each `(what, count, bound)`: the count is at most the bound; every breach is told."""
    broken = [f"{what}: {count}, at most {bound}" for what, count, bound in bounds if count > bound]
    assert not broken, "\n".join(broken)


@pytest.mark.parametrize("request_", FIRST + AGAIN)
@pytest.mark.parametrize("count, versions", [(BELOW, VERSIONS[0]), (ABOVE, VERSIONS[0]), (ABOVE, VERSIONS[1])],
                         ids=["below-64", "above-64", "above-64-more-versions"])
def test_more_registries_add_no_read_and_no_parse_of_a_version(work, request_, count, versions):
    # refs: AC-draft-ca41c2-1
    few, many = work[FEW, versions][request_], work[count, versions][request_]
    first = request_ in FIRST
    held([("reads", many.reads, few.reads), ("parses", many.parses, few.parses),
          ("walks of the configuration's history", many.walks, 1 if first else 0),
          ("git processes", many.processes,
           few.processes + (PROCESSES_PER_REGISTRY * (count - FEW) if first else 0))])


@pytest.mark.parametrize("request_", FIRST + AGAIN)
@pytest.mark.parametrize("count", [FEW, ABOVE])
def test_one_more_version_adds_one_read_and_one_parse_to_a_first_request_alone(work, request_, count):
    # refs: AC-draft-ca41c2-1
    low, high = VERSIONS
    fewer, more = work[count, low][request_], work[count, high][request_]
    added = high - low if request_ in FIRST else 0
    held([("reads", more.reads, fewer.reads + added), ("parses", more.parses, fewer.parses + added),
          ("git processes", more.processes, fewer.processes)])
