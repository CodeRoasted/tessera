"""The bridge from `models/one-title` to the code: in each state that the model's machine reaches within the bounds below,
the code says what the model says of the citing line, and one answer ends what it asks (ADR-6.2; the drafted criterion's
*The model*). The model proves its promises of its own rule; here the rule is the code's.

Each configuration has the bounds of the `.cfg` file of its name; "answers in turn", those of `broken-answers-apart.cfg`, with
no clause taken out. By day most make one act fewer. At night, or with `TESSERA_TESTS_EVERY_CASE` set, those of no more than
four million states are run whole. The counts of states are TLC's own, at the same bounds."""

from __future__ import annotations

import os
from collections import Counter
from functools import cache

import pytest

from support import meanings
from support import titlemodel as model
from support.titlemodel import ABSENT, ASKED, DRAFT, FOUND, SILENT, STALE, UNTOLD, Bounds, State

NIGHT = pytest.mark.skipif(not os.environ.get("TESSERA_TESTS_EVERY_CASE"),
                           reason="millions of states: TESSERA_TESTS_EVERY_CASE=1 runs them, as the nightly run does")
EDITS = ("insert", "remove", "retitle", "reword")
ANSWERS = ("insert", "retitle", "answer")
ALONE = {  # the bounds, then the count of states with one act fewer, and with all of them
    "answers": (Bounds(("stubs",), (1, 2, 3), (*EDITS, "back", "answer"), 4, 3, old=True), 66_282, 1_009_126),
    "answers-not-told": (Bounds(("stubs",), (1, 3), ("insert", "head", "answer"), 6, 3, ("a", "b")), 61_734, 159_140),
    "drafts": (Bounds(("stubs",), (1, 2, 3), (*EDITS, "head"), 4, 3, ("a", "b"), drafted=True), 47_776, 860_122),
    "known": (Bounds(("stubs",), (1, 3), ("insert", "remove", "retitle", "head"), 4, 3, ("a", "b"), stranger="known"),
              23_364, 316_340),
    "one-branch": (Bounds(("stubs",), (1, 2, 3), (*EDITS, "head"), 4, 3, ("a", "b"), stranger="unknown"), 59_204, 1_076_933),
    "own-texts": (Bounds(("items", "own", "stubs"), (1, 2, 3), (*EDITS, "head"), 4, 3), 124_296, 2_014_277),
    "twins": (Bounds(("stubs", "own"), (1, 2), (*EDITS, "head"), 4, 3), 41_838, 557_352)}
MERGED = {  # with None, the whole is run by day, or is more than Python holds
    "answers-cited": (Bounds(("cited",), (1, 2), ANSWERS, 4, 5, branches=True), 333_966, 3_908_526),
    "answers-merged": (Bounds(("one",), (1, 2, 3), ("retitle", "reword", "answer"), 4, 5, branches=True), 96_640, None),
    "answers-old-merged": (Bounds(("cited",), (1, 2), ANSWERS, 3, 5, branches=True, old=True), 34_508, 667_932),
    "answers in turn": (Bounds(("one",), (1, 2, 3), ("retitle", "answer"), 5, 5, branches=True), 99_554, None),
    "titles-merged": (Bounds(("stubs",), (1, 3), ("insert", "retitle"), 4, 5, branches=True), 469_914, None),
    "two-branches": (Bounds(("stubs",), (1,), ("insert", "remove"), 4, 5, ("a", "b"), branches=True), 350_512, None)}


def cases() -> list:
    out = []
    for name, (bounds, day, night) in {**ALONE, **MERGED}.items():
        whole = name in ("answers-merged", "answers in turn")
        out.append(pytest.param(bounds if whole else bounds._replace(acts=bounds.acts - 1), day, id=name))
        if night is not None:
            out.append(pytest.param(bounds, night, id=f"{name}, whole", marks=NIGHT))
    return out


class Code:
    """What the code says of a tree over the commits of one state: the versions are the machine's, what they mean the code's."""

    def __init__(self, bounds: Bounds, state: State):
        self.bounds, self.state = bounds, state
        self.of = model.Judge(bounds, state.commits, state.record)

    @staticmethod
    @cache
    def page(doc: model.Doc | None) -> tuple:
        return tuple(meanings.section(k, str(one.title), str(one.text)) for k, one in enumerate(doc.secs, 1)) if doc else ()

    def versions(self, tree: model.Tree, tip: int) -> list:
        found, names = model.pages(self.bounds, self.state.commits, self.state.record, tree, tip), meanings.core()
        first = self.page(found.docs[0])
        if found.whose is not None:
            word, path = meanings.page(dict(found.whose), found.came)
            files = dict(self.state.commits[tree.line.by - 1].tree.files)
            first = {FOUND: lambda: self.page(files[path]), ABSENT: lambda: names.Absent("every file is another Entry's"),
                     UNTOLD: lambda: names.Untold(tuple(files))}[word]()
        return [meanings.version(page, [meanings.answer(a.addr, str(a.title), a.at, str(a.to), str(a.text)) for a in said],
                                 self.vouched(made, tree.line))
                for page, said, made in zip([first, *map(self.page, found.docs[1:])], found.said, found.made)]

    def vouched(self, commit: int, line: model.Line):
        """None for a version that is no merge."""
        commits = self.state.commits
        if not commit or not commits[commit - 1].second:
            return None
        parents = [(self.page(commits[p - 1].tree.doc), lambda p=p: self.says(commits[p - 1].tree, p)[0] != SILENT)
                   for p in self.of.held(commit, line)]
        return lambda: meanings.core().vouched(self.page(commits[commit - 1].tree.doc), parents)

    def says(self, tree: model.Tree, tip: int) -> tuple[str, int]:
        """The kind of the verdict, and the new Address where there is one."""
        there = tree.line.addr <= len(tree.doc.secs)
        if not self.bound(tree, tip):
            return ASKED, 0
        if not tree.line.by:
            return (SILENT if there else ASKED), 0
        word, *more = meanings.told(self.versions(tree, tip), tree.line.addr)
        if word == "absent":
            return (SILENT if there else ASKED), 0
        if word == "asks":
            return ASKED, 0
        return (SILENT, 0) if more[0] + 1 == tree.line.addr else (STALE, more[0] + 1)

    def bound(self, tree: model.Tree, tip: int) -> bool:
        return self.of.bound(tree, tip)

    def answered(self) -> model.Tree | None:
        """The tree once its author answered what it asks: any other section of that title retitled, and the line written as
        often as the code says. None where the code no longer asks once the titles differ."""
        state, doc, spot = self.state, self.state.tree.doc, model.here(self.state)
        title = doc.secs[spot - 1].title
        tree = state.tree.put(doc._replace(secs=tuple(
            one._replace(title=30 + one.id) if k != spot and one.title == title else one for k, one in enumerate(doc.secs, 1))))
        if self.says(tree, state.tip)[0] != ASKED or not self.bound(tree, state.tip):
            return None
        versions = self.versions(tree, state.tip)
        word, *more = meanings.told(versions, tree.line.addr)
        if word != "asks":
            return None
        at, place = more
        was = versions[at].page[place] if place is not None else meanings.section(tree.line.addr, str(title), "0")
        number = int(was.address.rpartition(".")[2])
        line = meanings.answer(number, was.title, spot, str(title), was.text)
        times = meanings.core().copies(tuple(versions), at, line)
        written = {model.Answer(number, int(was.title), spot, title, int(was.text), n) for n in range(1, times + 1)}
        return tree._replace(answers=tree.answers | written,
                             line=tree.line if spot == tree.line.addr else model.Line(spot))


@pytest.mark.reads_repository
def test_the_machine_is_that_of_the_model():
    # refs: AC-draft-5e7241-2
    """The model's text changed: port the change to `support/titlemodel.py`, compare each count of states with TLC's, then
    write the new digest."""
    assert model.rules() == model.RULES


@pytest.mark.parametrize(("bounds", "states"), cases())
def test_the_code_keeps_each_promise_of_the_model_in_every_state(bounds, states):
    # refs: AC-draft-5e7241-2
    """`KeptOrQuestioned`, `RightRepair` and `OneCommand`, and never a question that the model does not ask."""
    count, found, met = 0, Counter(), set()
    for state in model.graph(bounds):
        count += 1
        tree, question = state.tree, (state.commits, state.tip, state.tree, state.record)
        if not tree.line.addr or tree.at == DRAFT or question in met:
            continue
        met.add(question)
        code, expected = Code(bounds, state), model.judge(bounds, state, as_read=True)
        kind, to = said = code.says(tree, state.tip)
        assert said == (expected.kind, expected.to), state
        found[kind] += 1
        spot = model.here(state)
        if model.judge(bounds, state)[:2] != said:
            found["bytes alike"] += 1
        elif not expected.taken and kind != ASKED:
            assert spot == (to or tree.line.addr), state
        if kind == ASKED and spot and not expected.taken and "answer" in bounds.kinds and (after := code.answered()):
            assert code.says(after, state.tip) == (SILENT, 0), state
            found["answered"] += 1
    assert count == states
    assert found[SILENT] and found[STALE if "insert" in bounds.kinds else ASKED], found
