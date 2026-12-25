"""The model of the search over every tree of four names (ADR-5.2): a tree is what a branch leaves at `old.md`, `other.md`,
`last.md` and `third.md`, each one of the three documents `main` holds at the first three, a new text or nothing. It says
which documents' numbers must end on them, for each of the two authors who follow the printed lines."""

from __future__ import annotations

import itertools

NAMES = ("old", "other", "last", "third")
A, B, C, NEW, NOTHING = "abcn-"
HOME = {A: "old", B: "other", C: "last"}
OWNER = {home: each for each, home in HOME.items()}
AUTHORS = ("first", "second")
"""Who takes the first action of every choice (the document moved, the page is new, the name goes back), and who takes
the second (each number is right where it stands, the page was rewritten, the text is a new document, the Entry is
retired)."""

Tree = tuple[str, str, str, str]


def moved(tree: Tree) -> dict[str, str]:
    """Each document that has moved, and the name it has: its home no longer holds it and exactly one name does."""
    held = dict(zip(NAMES, tree))
    return {each: NAMES[tree.index(each)] for each, home in HOME.items() if held[home] != each and tree.count(each) == 1}


def exchanged(tree: Tree) -> set[str]:
    """The documents of a change of names, read from ADR-5.2. A moved document stands at another's home: where that
    one's document moved too, both are of it, whatever stands at the name the first left; else the first alone, and
    only where that name holds nothing or another moved document."""
    held, away, found = dict(zip(NAMES, tree)), moved(tree), set()
    for each, name in away.items():
        if name not in OWNER:
            continue
        left = held[HOME[each]]
        if OWNER[name] in away:
            found |= {each, OWNER[name]}
        elif left == NOTHING or left in away:
            found.add(each)
    return found


def turned(tree: Tree) -> set[str]:
    """The documents of an exchange or a turn: each stands at the home of the next, and the last at that of the first."""
    away, found = moved(tree), set()
    for each in away:
        round_, at = [], each
        while at in away and at not in round_:
            round_.append(at)
            at = OWNER.get(away[at])
        if at == each:
            found |= {*round_}
    return found


def settled(tree: Tree, author: str, equal: bool = False) -> set[str]:
    """The documents whose numbers must end on them once `author` has followed every line. With `equal`, `old.md` and
    `other.md` have one text on `main`, neither is told from the other, and `last.md`'s alone is settled."""
    held, away = dict(zip(NAMES, tree)), moved(tree)
    if equal:
        alone = NEW not in tree and tree.count(C) == 1 and held["last"] in (C, NOTHING)
        return {C} if alone and (author == "first" or held["last"] == C or held["third"] == C) else set()
    at_home = {each for each, home in HOME.items() if held[home] == each}
    found = at_home | exchanged(tree) | {each for each, name in away.items() if name not in OWNER}
    if author == "second":
        rewritten = {each for each in away if held[HOME[each]] not in (NOTHING, *away)}
        retired = {each for each, name in away.items() if name in OWNER and OWNER[name] not in away}
        found -= rewritten | retired | turned(tree)
    return found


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
