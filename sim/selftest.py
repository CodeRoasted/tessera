"""Checks of the instrument: the offer against the product's own `section_move`, the rule on hand-made histories."""

from __future__ import annotations

import random
from types import SimpleNamespace

import offer
from model import MIXES, TITLES, Commit, History, Line, Sec
from rules import ALL, Case, Past

from tessr.citations import scopes
from tessr.documents import address as grammar


def against_section_move(histories: int = 1500) -> None:
    rng, asked, given = random.Random(5), 0, 0
    for k in range(histories):
        h = History(rng, list(MIXES.values())[k % len(MIXES)], list(TITLES.values())[k % 2])
        tip = h.commits[h.tip]
        view = offer.View(tip.state)
        found = offer.trail(tip)
        view.trail = lambda: found
        for a in {a for c in h.commits for a in c.state} - tip.state.keys():
            cited = SimpleNamespace(scope="pub", address=a, written=f"pub::{a}", path="n.md", line=1, start=0, end=9,
                                    column=1, location="n.md:1:1", zeros=False)
            _, entry = view.entry(a)
            said = scopes.section_move(cited, view, grammar.parse(a), offer.REGISTRY, entry, True)
            theirs = said.rewrites[0].new if said is not None and said.rewrites else None
            ours = offer.offered(found, a)
            assert theirs == (f"pub::{ours}" if ours else None), (a, theirs, ours)
            asked, given = asked + 1, given + (ours is not None)
    print(f"section_move: {asked} gone addresses, {given} rewrites offered, no difference")


def truth_is_sound(histories: int = 1500) -> None:
    rng = random.Random(6)
    for k in range(histories):
        h = History(rng, list(MIXES.values())[k % len(MIXES)], TITLES["four"])
        assert len(Past(h.commits, h.tip).reached) == len(h.commits)
        for c in h.commits:
            assert len({s.uid for s in c.state.values()}) == len(c.state)
    print("model: one address for each true section in every commit, and the tip reaches every commit")


def history(*states, lines=()) -> Past:
    """A straight history; `lines[i]` are added by the state `i`."""
    commits, held = [], ()
    for i, state in enumerate(states):
        held += tuple(dict(lines).get(i, ()))
        commits.append(Commit((i - 1,) if i else (), {a: Sec(*s, 0) for a, s in state.items()}, held))
    return Past(commits, len(commits) - 1)


A, B = "DEC-1.2", "DEC-1.3"


def by_hand() -> None:
    go = Line(A, "T", "b", B, "T")
    moved = {B: ("T", "b")}
    c, d, stub = "DEC-1.9", "DEC-2.1", "To be written."
    rule, s, s2, l = (lambda x: x.rule(), lambda x: x.rule(ALL | {"slid"}), lambda x: x.rule(ALL | {"left"}),
                      lambda x: x.lineage(steps=ALL | {"acts", "brought", "slid", "left"}))
    cases = {   # the verdicts of the rule, S, S' and LSS'; a comment says what is true where one of them is wrong
        "moved with its line": (history({A: ("T", "b")}, moved, lines={1: [go]}), 1, 1, 1, 1),
        "step 3, body edited": (history({A: ("T", "a")}, {A: ("T", "b")}, moved, lines={2: [go]}), 1, 1, 1, 1),
        "step 4, renamed": (history({A: ("S", "b")}, {A: ("T", "b")}, moved, lines={2: [go]}), 1, 1, 1, 1),
        "step 4, empty body": (history({A: ("S", "")}, {A: ("T", "")}, {B: ("T", "")},
                                       lines={2: [Line(A, "T", "", B, "T")]}), 0, 0, 0, 0),
        "step 5, confirm": (history({A: ("S", "a")}, {A: ("T", "b")}, moved,
                                    lines={1: [Line(A, "S", "a", A, "T")], 2: [go]}), 1, 1, 1, 1),
        "step 6": (history({A: ("S", "a")}, {A: ("T", "b")}, moved, lines={2: [go]}), 0, 0, 0, 0),
        "no line names it": (history({A: ("S", "b")}, moved, lines={1: [go]}), 0, 0, 0, 0),
        "the whole document came back": (history({A: ("T", "b")}, {}, {A: ("T", "b")}, moved, lines={3: [go]}),
                                         1, 1, 1, 1),
        # one section, moved to B, back to A, edited, moved to B again: the first line cuts the edit
        "came back, then edited": (history({A: ("T", "a")}, {B: ("T", "a")}, {A: ("T", "a")}, {A: ("T", "b")}, moved,
                                           lines={1: [Line(A, "T", "a", B, "T")], 2: [Line(B, "T", "a", A, "T")],
                                                  4: [go]}), 0, 0, 0, 1),
        # wrong: two sections in each of the next histories, and the citation is of the first
        "deleted, the next slides in": (history({A: ("T", "a"), B: ("T", "b")}, {A: ("T", "b")}, moved, lines={2: [go]}),
                                        1, 0, 1, 0),
        "the same, by a repeated body": (history({A: ("S", "b"), B: ("T", "b")}, {A: ("T", "b")}, moved,
                                                 lines={2: [go]}), 1, 0, 1, 0),
        "a namesake inserted before": (history({A: ("T", "a")}, {A: ("T", "b"), c: ("T", "a")},
                                               {B: ("T", "b"), c: ("T", "a")}, lines={2: [go]}), 1, 1, 0, 0),
        "replaced under its title": (history({A: ("T", "a")}, {A: ("T", "b")}, moved, lines={2: [go]}), 1, 1, 1, 1),
        "slid and edited at once": (history({A: ("T", "a"), B: ("T", "c")}, {A: ("T", "b")}, moved, lines={2: [go]}),
                                    1, 1, 1, 1),
        "came from another document": (history({A: ("T", "a"), d: ("T", "b")}, {A: ("T", "b")}, moved,
                                               lines={2: [go]}), 1, 1, 1, 1),
        "the target replaced": (history({A: ("T", "b")}, moved, {B: ("T", "c")}, lines={1: [go]}), 1, 1, 1, 1),
        "the target left, then a namesake": (history({A: ("T", "b")}, moved, {}, {B: ("T", "c")}, lines={1: [go]}),
                                             1, 1, 1, 0),
        "another section, the same stock text": (
            history({A: ("T", stub), c: ("U", "u")}, {c: ("U", "v")}, {A: ("T", stub), c: ("U", "v")},
                    {B: ("T", stub), c: ("U", "v")}, lines={3: [Line(A, "T", stub, B, "T")]}), 0, 0, 0, 1),
        "replaced, and the old one restored": (
            history({A: ("T", "a")}, {A: ("T", "b")}, moved, {A: ("T", "a"), **moved}, moved, lines={2: [go]}), 0, 0, 0, 1),
        # lost: one section in each of the next histories
        "edited to the text of a namesake": (
            history({A: ("T", "a"), c: ("T", stub)}, {A: ("T", stub), c: ("T", stub)}, {B: ("T", stub), c: ("T", stub)},
                    lines={2: [Line(A, "T", stub, B, "T")]}), 1, 0, 1, 0),
        "a namesake takes its old text": (history({A: ("T", "a")}, {A: ("T", "b"), c: ("T", "a")},
                                                  {B: ("T", "b"), c: ("T", "a")}, lines={2: [go]}), 1, 1, 0, 0),
        "rewritten at the target, and back": (history({A: ("T", "b")}, moved, {B: ("S", "c")}, {B: ("T", "d")},
                                                      lines={1: [go]}), 1, 1, 1, 0),
    }
    free = {"another section, the same stock text", "replaced, and the old one restored"}   # ESS' passes, the rule not
    for name, (past, *expected) in cases.items():
        case = Case(past, A, B)
        assert offer.offered(offer.trail(past.commits[past.tip]), A) == B, name
        assert [f(case) for f in (rule, s, s2, l)] == [bool(e) for e in expected], (name, [f(case) for f in (rule, s, s2, l)])
        both = expected[1] and expected[2] or name in free
        assert case.rule(ALL | {"slid", "left"}, equal=True) is bool(both), ("ESS'", name)
    print(f"rule, S, S', ESS', LSS': {len(cases)} histories by hand")


if __name__ == "__main__":
    against_section_move()
    truth_is_sound()
    by_hand()
