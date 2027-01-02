"""The model of the search over every tree of four names (ADR-5.2): a tree is what a branch leaves at `old.md`, `other.md`,
`last.md` and `third.md`, each one of the three documents `main` holds at the first three, a new text or nothing. It says
where each document is, for the author who answers the printed lines as it is."""

from __future__ import annotations

import itertools

NAMES = ("old", "other", "last", "third")
A, B, C, NEW, NOTHING = "abcn-"
HOME = {A: "old", B: "other", C: "last"}
OWNER = {home: each for each, home in HOME.items()}
Tree = tuple[str, str, str, str]


def truth(tree: Tree, equal: bool = False) -> dict[str, str | None]:
    """The name of each document, for an author who says what is: its home where that holds it, else the first other name that
    does, None where none does. With `equal`, `old.md` and `other.md` have one text on `main`, and each name that holds it is
    one document's."""
    held = {name: token for name, token in zip(NAMES, tree)}
    text = {A: A, B: A if equal else B, C: C}
    found: dict[str, str | None] = {each: home for each, home in HOME.items() if held[home] == text[each]}
    for each in HOME:
        if each not in found:
            found[each] = next((name for name in NAMES if held[name] == text[each] and name not in found.values()),
                               None)
    return {each: found[each] for each in HOME}


def shown(tree: Tree) -> str:
    return ", ".join(f"{name}={token}" for name, token in zip(NAMES, tree))


def every_tree(equal: bool) -> list[Tree]:
    return list(itertools.product((A, C, NEW, NOTHING) if equal else (A, B, C, NEW, NOTHING), repeat=4))


def one_of_each_kind(equal: bool, turn: int = 0) -> list[Tree]:
    """One tree of each kind, two trees being of one kind when exchanging `main`'s documents, each with its name, makes
    one the other. Where `old.md` and `other.md` have one text, they alone can be exchanged. Which tree of its kind
    stands for it goes round from one kind to the next, and with `turn`, so that no name is always the same one's."""
    orders = [(0, 1, 2), (1, 0, 2)] if equal else list(itertools.permutations(range(3)))
    kinds, seen = [], set()
    for tree in every_tree(equal):
        if tree in seen:
            continue
        twins = []
        for order in orders:
            renamed = {"abc"[place]: "abc"[to] for place, to in enumerate(order)} if not equal else {}
            held = [""] * 3
            for place, to in enumerate(order):
                held[to] = renamed.get(tree[place], tree[place])
            twins.append((*held, renamed.get(tree[3], tree[3])))
        seen.update(twins)
        members = [*dict.fromkeys(twins)]
        kinds.append(members[(len(kinds) + turn) % len(members)])
    return kinds
