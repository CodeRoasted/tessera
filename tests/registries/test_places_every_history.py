"""ADR-5.2's rule on a number and its document, over every short history of two authors that `support.coinhistories`
lists: 24 shapes of git, up to 486 contents each. No tree passes with the number on a document that is not its own, save
by a limit that the model names; none of the first author's own is refused, save the one question of her squash.

One repository holds a Registry per content, so one `tessr check` judges a whole batch. The parallel half runs the
shapes on the contents where she left her document as it was granted and `main` left it as it landed; the slow half runs
every content of every shape, so nothing is left to a draw."""

from __future__ import annotations

import collections
import itertools
import string
from pathlib import Path

import pytest

from support import coinhistories as model
from support.coinhistories import Acts, Doc, Outcome, Shape
from support.coins import KINDS, STORAGE
from support.world import World, local_repo_with, write_lf
from tessr.engine.service import MintRequest, Service

EVERY = {shape: model.acts(shape) for shape in model.shapes()}
WIDTH = 54
"""How many Registries the repository holds: what one `check` judges at once."""


class Histories:
    """One Registry per history, `c<key>`, each with number 1 on `main` and number 2 granted to "Gamma" on `first`.
    The repository is built once per run and kind."""

    def __init__(self, world, kind: str):
        self.world, self.kind = world, kind
        self.keys = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)][:WIDTH]

        def built(builder: World, name: str) -> Path:
            self.world = builder
            self.build(name)
            self.git("checkout", "-q", "main")
            builder.stop_all()
            return self.repo

        self.repo = world.from_template("histories", f"histories-{kind}", built)
        self.world = world
        self.base, self.mint = self.git("rev-parse", "main"), self.git("rev-parse", "first")

    def build(self, name: str) -> None:
        world, kind = self.world, self.kind
        declared = "".join(
            f'\n[registries.c{key}]\nprefix = "C{key.upper()}"\ntitle = "Coins {key}"\ncounter_start = 1\n'
            f"\n[registries.c{key}.storage]\n" + STORAGE[kind].replace("docs/coins", f"docs/{key}")
            .replace("registries.coins", f"registries.c{key}") for key in self.keys)
        held = dict(self.page(key, None) for key in self.keys)
        self.repo = local_repo_with(world, held, registries=f'schema = 15\n\n[project]\nname = "coins"\n{declared}',
                                    name=name)
        if world.git(self.repo, "status", "--porcelain"):
            world.commit_all(self.repo, "what converge writes")
        self.git("checkout", "-q", "-b", "first")
        minted = self.service.mint([MintRequest(f"c{key}", model.GRANTED, False) for key in self.keys])
        assert [each["id"] for each in minted] == [f"C{key.upper()}-2" for key in self.keys]
        self.write({key: Doc(model.HERS, model.GRANTED, "her text") for key in self.keys})
        self.save()

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *args: str, check: bool = True) -> str:
        return self.world.git(self.repo, *args, check=check)

    def page(self, key: str, doc: Doc | None) -> tuple[str, str]:
        """The file that holds number 2: a File registry's, whole, or the file of the number."""
        prefix = f"C{key.upper()}"
        if self.kind == "file":
            return (f"docs/{key}/{prefix}-2.md", f"# {prefix}-2 — {doc.title}\n\n{doc.body}\n") if doc else \
                (f"docs/{key}/{prefix}-1.md", f"# {prefix}-1 — Alpha\n\na\n")
        rows = [(1, "Alpha", "a"), *([(2, doc.title, doc.body)] if doc else [])]
        if self.kind == "table":
            return f"docs/{key}.md", "# Coins\n\n| Id | Name | Note |\n|---|---|---|\n" + "".join(
                f"| {prefix}-{number} | {title} | {body} |\n" for number, title, body in rows)
        return f"docs/{key}.md", "# Coins\n" + "".join(
            f"\n## {prefix}-{number} — {title}\n\n{body}\n" for number, title, body in rows)

    def write(self, docs: dict[str, Doc | None]) -> None:
        for key, doc in docs.items():
            path, text = self.page(key, doc)
            if self.kind == "file" and doc is None:
                (self.repo / f"docs/{key}/C{key.upper()}-2.md").unlink(missing_ok=True)
            else:
                write_lf(self.repo / path, text)

    def save(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "an act")
        return self.git("rev-parse", "HEAD")

    def play(self, shape: Shape, batch: dict[str, Acts]) -> None:
        """The history of each Registry, one git act for all of them; `second` is checked out at its end."""
        at = {key: model.steps(shape, act) for key, act in batch.items()}

        def commit(step: str) -> None:
            self.write({key: getattr(each, step) for key, each in at.items()})
            self.save()

        self.git("checkout", "-q", "-f", "-B", "second", self.base)
        self.git("branch", "-q", "-f", "main", self.base)
        commit("written")
        commit("second")
        self.git("checkout", "-q", "-B", "first", self.mint)
        commit("first")
        if shape.squashed:
            self.git("reset", "-q", "--soft", self.base)
            self.save()
        if shape.landing:
            self.git("checkout", "-q", "main")
            self.git("merge", "-q", *(["--squash"] if shape.landing == "squash" else ["--no-ff", "--no-commit"]), "first")
            self.save()
            commit("main")
        self.git("checkout", "-q", "second")
        if shape.merged:
            self.git("merge", "-q", "--no-ff", "--no-commit", "main" if shape.landing else "first", check=False)
            assert self.git("rev-parse", "-q", "--verify", "MERGE_HEAD")
            commit("merged")
            commit("last")
        if shape.folded:
            self.git("reset", "-q", "--soft", "main" if shape.landing and shape.merged else self.base)
            self.save()

    def verdicts(self) -> dict[str, tuple[str, str, str]]:
        """For each Registry: `refused`, `told` or `silent` for number 2, then the sentence or the item, and the
        `next:`. A place left empty is `silent` here: its other findings are not this rule's."""
        answer = self.service.check("HEAD", False, None)
        found = {key: ("silent", "", "") for key in self.keys}
        for item in answer.get("retitled", []):
            prefix, number = item["id"].split("-")
            assert number == "2", f"a title told that nobody changed: {item}"
            found[prefix[1:].lower()] = ("told", f'"{item["was"]}" "{item["title"]}"', item.get("next", ""))
        for error in answer["errors"]:
            if error["code"] == "E-ENTRY-UNREGISTERED":
                key = error["location"].split("/")[1][:2]
                assert found[key][0] == "silent", f"two answers for one place: {found[key]}, {error}"
                found[key] = ("refused", f"{error['message']} {error['found']}", error["next"])
        return found


def misjudged(expected: Outcome, found: tuple[str, str, str]) -> str:
    """What `found` has wrong, empty when it says what the contract says."""
    verdict, words, line = found
    if verdict != ("silent" if expected.verdict == "empty" else expected.verdict):
        return f"{verdict} in place of {expected.verdict}: {words}"
    if verdict == "silent":
        return ""
    if f'"{expected.was}"' not in words or f'"{expected.doc.title}"' not in words:
        return f"the titles {expected.was} and {expected.doc.title} are not both named: {words}"
    if verdict == "refused" and line.startswith("if it is ") == expected.main:
        return f"a relink is offered where main holds the document, or not where it holds none: {line}"
    return ""


def judged(histories: Histories, shape: Shape, contents: list[Acts]) -> tuple[list[str], collections.Counter]:
    """Each history of `shape` that is misjudged, and how many of the second author's ended at each verdict."""
    wrong, count, hers = [], collections.Counter(), set()
    batches = -(-len(contents) // len(histories.keys))
    for at in range(batches):
        batch = dict(zip(histories.keys, contents[at::batches]))
        histories.play(shape, batch)
        her_acts = {(act.she, act.main) for act in batch.values()}
        for author, told in (("second", model.outcome), ("first", model.hers)):
            if author == "first" and her_acts <= hers:
                continue  # nothing he writes reaches her branch
            histories.git("checkout", "-q", "-f", author)
            found = histories.verdicts()
            for key, act in batch.items():
                expected = told(shape, act)
                if author == "second":
                    count[expected.verdict, expected.limit] += 1
                if fault := misjudged(expected, found[key]):
                    wrong.append(f"{author}, {shape}, {act}: {fault}")
        hers |= her_acts
    return wrong, count


def assert_all(wrong: list[str], count: collections.Counter) -> None:
    assert not wrong, f"{len(wrong)} of {count.total()} histories\n" + "\n".join(wrong[:12])


@pytest.mark.parametrize("kind", KINDS)
def test_no_number_passes_to_a_second_document_in_the_plain_histories(world, kind):
    # refs: AC-draft-753603-1, AC-draft-753603-2, ADR-5.2
    histories = Histories(world, kind)
    wrong, count = [], collections.Counter()
    for shape, contents in EVERY.items():
        if shape.squashed:
            continue
        found, counted = judged(histories, shape, [act for act in contents if act.she == act.main == "nothing"])
        wrong += found
        count += counted
    assert_all(wrong, count)


@pytest.mark.slow
@pytest.mark.parametrize("landing", ("", "merge", "squash"), ids=("not landed", "landed by a merge", "by a squash"))
@pytest.mark.parametrize("squashed", (False, True), ids=("as committed", "squashed by her"))
@pytest.mark.parametrize("kind", KINDS)
def test_no_number_passes_to_a_second_document_in_any_history(world, kind, squashed, landing):
    # refs: AC-draft-753603-1, AC-draft-753603-2, ADR-5.2
    histories = Histories(world, kind)
    wrong, count = [], collections.Counter()
    for shape, contents in EVERY.items():
        if (shape.squashed, shape.landing) == (squashed, landing):
            found, counted = judged(histories, shape, contents)
            wrong += found
            count += counted
    assert_all(wrong, count)
