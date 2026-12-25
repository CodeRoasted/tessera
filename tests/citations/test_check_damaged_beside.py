"""An object in a damaged pack beside objects that the clone lacks (AC-draft-5017b5-1): whoever asks, the request ends after
few fetches, with the right answer or the line that repairs the pack."""

from __future__ import annotations

import random
import re
import shutil

import pytest

from support.damage import alone, asked, of_git, spoilt_end
from support.hiding import BAD, partial_clone
from support.identity import RETITLED, SPEC_DOC, write
from support.lacking import CHECKS, egit, forgotten
from support.world import World, local_repo_with, removed, deletable

FETCHES = 20
SHARDS = 3
OF_HEAD = ("HEAD", "HEAD^{tree}", "HEAD:docs", "HEAD:docs/spec", "HEAD:.tessera")
"""The commit of `HEAD` and its trees."""


class Small:
    """A small partial clone that holds every object, each in a pack of its own. It has a staged edit, so git reads the
    trees above the file to compare them with the index."""

    def __init__(self, world: World):
        source = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/a.md": BAD}, name="source")
        for turn in range(2):
            write(source, {"docs/spec/SPEC-1.md": RETITLED, "docs/a.md": f"{BAD}\nTurn {turn}, by SPEC-1.4.1.\n"})
            world.commit_all(source, f"turn {turn}")
        self.world = world
        self.repo = partial_clone(world, source, "partial", "tree:0")
        self.packs = alone(world, self.repo)
        self.ids = dict(zip(OF_HEAD, world.git(self.repo, "rev-parse", *OF_HEAD).split(), strict=True))
        write(self.repo, {"docs/a.md": f"{BAD}\nStaged, by SPEC-1.4.2.\n"})
        world.git(self.repo, "add", "docs/a.md")
        self.pristine = world.root / "pristine"
        shutil.copytree(self.packs[self.ids["HEAD"]].parent, self.pristine)

    def damaged(self, spoilt: str | None, lacking: list[str]) -> str:
        """Every object whole again, then `spoilt` damaged in its pack and `lacking` taken away, no engine and no index
        left; the name of the damaged pack."""
        forgotten(self.world, self.repo)
        folder = self.packs[self.ids["HEAD"]].parent
        removed(folder)
        shutil.copytree(self.pristine, folder)
        if spoilt is not None:
            spoilt_end(self.packs[spoilt])
        for oid in lacking:
            for path in folder.glob(f"{self.packs[oid].stem}.*"):
                deletable(path).unlink()
        return "" if spoilt is None else self.packs[spoilt].stem

    def beside(self, spoilt: str, how: str) -> list[str]:
        """The objects that the clone lacks beside `spoilt`: none, one, or half of all, drawn by its place in the history, so
        that each run draws the same ones."""
        places = list(self.packs)
        others = [oid for oid in places if oid != spoilt]
        lacking = {"none lacking": 0, "one lacking": 1, "half lacking": len(others) // 2}[how]
        return random.Random(places.index(spoilt)).sample(others, lacking)


def verdict(answer: tuple[int, str], wanted: tuple[int, str], pack: str) -> str:
    """`right`, `refused` with the line that moves the damaged `pack`, or what else was answered, in JSON or in words."""
    if answer == wanted:
        return "right"
    refused = answer[0] == 2 and re.search(r"error\[E-GIT\]|\"code\": ?\"E-GIT\"", answer[1])
    return "refused" if refused and re.search(rf"\bmv \S*{pack}\.pack ", answer[1]) else f"exit {answer[0]}: {answer[1][:400]}"


def few(how: str) -> int:
    """The number of fetches that no request reaches: 20, and with nothing lacking not one."""
    return 1 if how == "none lacking" else FETCHES


def as_it_must(found: dict[str, str], how: str, read: int) -> None:
    """The damaged object of each of the first `read` revisions was refused with its pack's line, and no other answer was
    wrong. Where the clone lacks a commit too, its fetch can bring another copy of the damaged tree: then the answer is
    right, but never beside a damaged commit of `HEAD`."""
    assert set(found.values()) <= {"refused", "right"}, found
    assert set(list(found.values())[:read if how == "none lacking" else 1]) == {"refused"}, found


@pytest.mark.parametrize("how", ["one lacking", "half lacking"])
@pytest.mark.parametrize("shard", range(SHARDS))
def test_each_damaged_object_beside_lacking_ones_ends_the_check_in_few_fetches(world, shard, how):
    # refs: AC-draft-5017b5-1
    small = Small(world)
    wanted, _ = asked(world, small.repo, *CHECKS[0])
    assert egit(wanted) is None and "E-CITE-UNKNOWN" in wanted[1], wanted
    bad, verdicts, most = [], [], 0
    for spoilt in list(small.packs)[shard::SHARDS]:
        pack = small.damaged(spoilt, small.beside(spoilt, how))
        answer, fetched = asked(world, small.repo, *CHECKS[0])
        verdicts.append(verdict(answer, wanted, pack))
        most = max(most, fetched)
        if fetched >= FETCHES or verdicts[-1] not in ("right", "refused"):
            bad.append(f"{spoilt}: {fetched} fetches, {verdicts[-1]}")
    assert bad == [], "\n".join(bad)
    assert "refused" in verdicts and most > 0, f"no damaged object was read, or none fetched: {verdicts}, {most}"


@pytest.mark.parametrize("how", ["none lacking", "one lacking", "half lacking"])
@pytest.mark.parametrize("command", [CHECKS[1], ("status",)], ids=["the staged tree", "status"])
def test_a_commit_or_a_tree_of_head_in_a_damaged_pack_ends_the_request_in_few_fetches(world, command, how):
    # refs: AC-draft-5017b5-1
    """These requests start a git that reads those trees in the clone itself."""
    small = Small(world)
    wanted, _ = asked(world, small.repo, *command)
    assert egit(wanted) is None, wanted
    found = {}
    for revision in OF_HEAD[:4]:
        spoilt = small.ids[revision]
        pack = small.damaged(spoilt, small.beside(spoilt, how))
        answer, fetched = asked(world, small.repo, *command)
        found[revision] = f"{fetched} fetches" if fetched >= few(how) else verdict(answer, wanted, pack)
    as_it_must(found, how, 2 if command == ("status",) else 4)  # `status` reads no tree of the documents


@pytest.mark.parametrize("command", [CHECKS[0], CHECKS[1], ("status",)], ids=["the working tree", "the staged tree", "status"])
def test_a_tree_of_head_that_is_lacking_is_never_fetched_by_git_itself(world, command):
    # refs: AC-draft-5017b5-1
    """A git that runs in the clone, as `git diff-index` does, would fetch it there, and nothing damaged is told apart."""
    small = Small(world)
    wanted, _ = asked(world, small.repo, *command)
    for revision in OF_HEAD[1:4]:
        small.damaged(None, [small.ids[revision]])
        answer, _ = asked(world, small.repo, *command)
        assert answer == wanted, revision
        assert of_git(world.root / "trace.txt") == [], revision


@pytest.mark.parametrize("how", ["none lacking", "half lacking"])
@pytest.mark.parametrize("who", ["the command", "the commit hook"])
def test_the_client_s_question_beside_lacking_objects_ends_in_few_fetches(world, who, how):
    # refs: AC-draft-5017b5-1
    """The working tree holds no configuration file, so the client asks the commit of `HEAD` for it, with no engine."""
    small = Small(world)
    deletable(small.repo / ".tessera/registries.toml").unlink()
    argv = CHECKS[0] if who == "the command" else ("system", "pre-commit")
    wanted, _ = asked(world, small.repo, *argv, json=False)
    assert "E-GIT" not in wanted[1] and "E-CONFIG" in wanted[1], wanted
    found = {}
    for revision in ("HEAD", "HEAD^{tree}", "HEAD:.tessera"):
        spoilt = small.ids[revision]
        pack = small.damaged(spoilt, small.beside(spoilt, how))
        answer, fetched = asked(world, small.repo, *argv, json=False)
        found[revision] = f"{fetched} fetches" if fetched >= few(how) else verdict(answer, wanted, pack)
    as_it_must(found, how, 3)
