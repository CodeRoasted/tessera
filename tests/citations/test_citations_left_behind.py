"""What a prefix names is one function of values, `citations.named`: a Registry of the tree, an id left behind, or a word
(AC-draft-bcc7b7-6). It is asked on every small input, against the rule of ADR-draft-bcc7b7-1, sections 2.2 to 2.4,
written here apart from the code. This proof is why no door is asked here which of the three it takes an id for."""

from __future__ import annotations

from itertools import combinations, combinations_with_replacement, product

import pytest

KEYS = ("a", "b", "c")
PREFIXES = ("P", "Q", "R")
OTHERS = PREFIXES[1:]


def rule(prefix, tree, compared, given, landed) -> tuple[str, str | None]:
    for key, declared in tree.items():
        if declared == prefix:
            return "entry", key
    here = set(tree).union(*compared)
    had = {key for commit in compared for key, declared in commit.items() if declared == prefix}
    gave = {key for key, recorded in given.items() if prefix in recorded and (key in here or key not in landed)}
    return ("left", min(gave or had)) if gave or had else ("word", None)


def configurations() -> list[dict[str, str]]:
    """Each way to declare up to three keys, no two under one prefix."""
    chosen = product((None, *PREFIXES), repeat=len(KEYS))
    return [{key: prefix for key, prefix in zip(KEYS, row) if prefix} for row in chosen
            if len({prefix for prefix in row if prefix}) == sum(prefix is not None for prefix in row)]


def accepted(tree: dict[str, str], given: dict[str, tuple[str, ...]]) -> bool:
    """Whether `E-CONVERGE-PREFIX` refuses nothing (AC-129, AC-282): a Registry that gave a number declares a prefix of its
    own, one that its Ledger records and that no other such Registry has by its table; another Registry, one that is nobody's."""
    def own(key: str) -> set[str]:
        return {prefix for prefix in given.get(key, ()) if not any(
            tree.get(other) == prefix and prefix in given.get(other, ()) for other in KEYS if other != key)}
    return all(prefix in own(key) if own(key) else not any(prefix in own(other) for other in KEYS)
               for key, prefix in tree.items())


def ledgers(tree: dict[str, str]) -> list[dict[str, tuple[str, ...]]]:
    """What each Ledger that gave a number records, in byte order, for a tree that is judged: none is where the prefix is refused."""
    records = [(), *combinations(PREFIXES, 1), *combinations(PREFIXES, 2)]
    rows = ({key: recorded for key, recorded in zip(KEYS, row) if recorded} for row in product(records, repeat=len(KEYS)))
    return [given for given in rows if accepted(tree, given)]


def swapped(state):
    """`state` with the two prefixes that are not asked about exchanged."""
    other = dict(zip(PREFIXES, (PREFIXES[0], *reversed(OTHERS))))
    tree, given = state
    return ({key: other[prefix] for key, prefix in tree.items()},
            {key: tuple(sorted(other[prefix] for prefix in recorded)) for key, recorded in given.items()})


def first_wrong(named, stop: int | None = None):
    """The first input where `named` gives an answer that the rule does not, and how many were asked. P is asked about: any
    other prefix is P under another name."""
    declared = configurations()
    pairs = [(), *((one,) for one in declared), *combinations_with_replacement(declared, 2)]
    landings = [frozenset(key for key, on in zip(KEYS, row) if on) for row in product((False, True), repeat=len(KEYS))]
    asked = 0
    for tree in declared:
        for given in ledgers(tree):
            if repr(swapped((tree, given))) < repr((tree, given)):
                continue
            for compared, landed in product(pairs, landings):
                asked += 1
                answer = named("P", tree, compared, given, landed)
                if answer != rule("P", tree, compared, given, landed):
                    return (tree, compared, given, landed, answer), asked
    return None, asked


def named():
    from tessr.citations import citations

    return citations.named


@pytest.mark.slow
def test_a_prefix_names_what_the_record_says_on_every_small_input():
    # refs: AC-draft-bcc7b7-6
    wrong, asked = first_wrong(named())
    assert wrong is None, wrong
    assert asked > 5_000_000, asked


def left_read_as_a_word(answer, prefix, tree, compared, given, landed):
    return ("word", None) if answer[0] == "left" else answer


def an_earlier_prefix_read_as_a_name(answer, prefix, tree, compared, given, landed):
    return next((("entry", key) for key in tree if prefix in given.get(key, ())), answer)


def refused_for_the_default_branch(answer, prefix, tree, compared, given, landed):
    return next((("left", key) for key in landed if answer[0] == "word" and prefix in given.get(key, ())), answer)


@pytest.mark.parametrize("fault", [left_read_as_a_word, an_earlier_prefix_read_as_a_name, refused_for_the_default_branch])
def test_each_broken_rule_is_caught(fault):
    # refs: AC-draft-bcc7b7-6
    sound = named()
    wrong, _ = first_wrong(lambda *state: fault(sound(*state), *state))
    assert wrong is not None
