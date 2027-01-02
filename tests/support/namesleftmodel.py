"""The steps of `models/names-left/NamesLeft.tla`, in Python, with no rule taken out, no other author and no newest version
that fails: `graph` gives each state that `Next` reaches, and `said` what the model's rule says of one. `RULES` is the
digest of the text that it was ported from. The names are the model's."""

from __future__ import annotations

from collections.abc import Iterator
from functools import cache
from hashlib import sha256
from itertools import product
from typing import NamedTuple

from support.placerule import HAD, MAY, NAME, Doc, Entry, Told, Tree
from support.world import REPO

RULES = "04494b2649762e3c8ca6cf4b019193eee57b345a7e12acc8d460629489177566"
DOCS = NUMS = (1, 2, 3)
Ver = tuple[int, int, int]
"""A version: whose document it is, its title, its text."""
NONE: Ver = (0, 0, 0)
Row = tuple[int, ...]


class Bounds(NamedTuple):
    names: int = 4
    hands: int = 3
    reds: int = 0


class State(NamedTuple):
    main: tuple[Ver, ...]
    work: tuple[Ver, ...]
    ln: Row
    led: Row
    mln: Row
    seed: tuple[frozenset[int], ...]
    edge: frozenset[tuple[int, int]]
    had: tuple[frozenset[int], ...]
    base: tuple[Ver, ...]
    walk: Row
    know: tuple[frozenset[tuple[int, int]], ...]
    top: tuple[Ver, ...]
    mean: Row
    truth: Row
    said: Row
    hands: int = 0
    reds: int = 0


def rules() -> str:
    """The digest of the model's text below its heading."""
    text = (REPO / "models/names-left/NamesLeft.tla").read_text("utf-8")
    return sha256(text[text.index("EXTENDS"):].encode()).hexdigest()


def put(held: tuple, at: int, value) -> tuple:
    return (*held[:at - 1], value, *held[at:])


def title(c: Ver) -> tuple[int, int]:
    return c[:2]


@cache
def along(edge: frozenset[tuple[int, int]], names: frozenset[int]) -> frozenset[int]:
    while more := {to for start, to in edge if start in names} - names:
        names |= more
    return names


class Rule:
    """The model's rule over the tree of one state."""

    def __init__(self, s: State):
        self.s, self.T, self.L = s, s.work, s.ln
        self.names = range(1, len(s.work) + 1)
        self.given = [n for n in NUMS if s.led[n - 1]]
        self.had = {n: along(s.edge, s.seed[n - 1] | {s.led[n - 1], self.place(n)}) for n in self.given}
        self.reset()

    def reset(self) -> None:
        self.at = {n: self.home(n) for n in self.given}
        self.open = {n for n in self.given if not (self.at[n] and self.newest(self.T[self.at[n] - 1], n))}

    def relined(self, ln: Row) -> Rule:
        other = object.__new__(Rule)
        other.s, other.T, other.L, other.names, other.given, other.had = self.s, self.T, ln, self.names, self.given, self.had
        return other

    def stands(self, p: int) -> bool:
        return p != 0 and self.T[p - 1] != NONE

    def record(self, c: Ver, n: int) -> bool:
        return c != NONE and (c == self.s.top[n - 1] or title(c) in self.s.know[n - 1])

    def newest(self, c: Ver, n: int) -> bool:
        return c != NONE and title(c) == title(self.s.top[n - 1])

    def place(self, n: int) -> int:
        return self.s.mln[n - 1] or self.s.led[n - 1]

    def barred(self, p: int, n: int) -> bool:
        return any(p in self.had[m] for m in self.given if m != n)

    def taken(self, p: int) -> bool:
        return any(p in self.had[m] for m in self.given)

    def anothers(self, c: Ver, n: int) -> bool:
        return not self.record(c, n) and any(self.record(c, m) for m in self.given if m != n)

    def fits(self, q: int, n: int) -> bool:
        return not self.barred(q, n) and not self.anothers(self.T[q - 1], n) and all(
            self.L[m - 1] != q for m in self.given if m != n)

    def exact(self, n: int) -> list[int]:
        """Where git's exact moves take the number from its place in the last commit."""
        base, walk = self.s.base, self.s.walk
        was = walk[n - 1]
        if not was or base[was - 1] == NONE or any(
                walk[m - 1] and base[walk[m - 1] - 1] == base[was - 1] and self.T[walk[m - 1] - 1] == NONE
                for m in self.given if m != n):
            return []
        return [q for q in self.names if self.T[q - 1] == base[was - 1] and base[q - 1] == NONE]

    def moved(self, n: int) -> int:
        was = self.s.walk[n - 1]
        if self.stands(was):
            return was if self.fits(was, n) else 0
        found = [q for q in self.exact(n) if self.fits(q, n)]
        return found[0] if len(found) == 1 else 0

    def there(self, n: int) -> int:
        place, led = self.place(n), self.s.led[n - 1]
        if self.stands(place) and self.newest(self.T[place - 1], n):
            return place
        return self.moved(n) or (place if self.stands(place) else
                                 led if self.stands(led) and self.record(self.T[led - 1], n) else 0)

    def counts(self, n: int) -> bool:
        p = self.L[n - 1]
        if not self.stands(p) or self.barred(p, n) or any(self.L[m - 1] == p for m in self.given if m != n) \
                or self.anothers(self.T[p - 1], n):
            return False
        if p not in self.had[n]:
            return True
        here = self.there(n)
        return here in (0, p) or self.record(self.T[p - 1], n) and not self.newest(self.T[here - 1], n)

    def home(self, n: int) -> int:
        return self.L[n - 1] if self.counts(n) else self.there(n)

    # -- the findings ----------------------------------------------------------------------------------------------------

    def lost(self) -> list[int]:
        return [n for n in self.given if not self.at[n] and self.s.seed[n - 1]]

    def wrong(self) -> set[int]:
        return {p for p in self.names if self.T[p - 1] != NONE and any(
            p in self.had[n] and not self.record(self.T[p - 1], n) and any(
                m != n and m in self.open and self.record(self.T[p - 1], m) for m in self.given) for n in self.given)}

    def free(self) -> set[int]:
        return {p for p in self.names if self.T[p - 1] != NONE} - set(self.at.values())

    def may(self, p: int) -> set[int]:
        c = self.T[p - 1]
        known = any(self.record(c, m) for m in self.given)
        return {n for n in self.given if n in self.open and (self.record(c, n) or p in self.had[n] and not known)}

    def dead(self) -> list[int]:
        return [n for n in self.given if (p := self.L[n - 1]) and (
            not self.stands(p) or p not in self.had[n] and self.at[n] != p
            or any(self.L[m - 1] == p for m in self.given if m != n))]

    def green(self) -> bool:
        return not self.dead() and not self.lost() and not self.wrong() and all(
            self.s.main[p - 1] != NONE and not self.may(p) and not self.taken(p) for p in self.free())


# -- the author ----------------------------------------------------------------------------------------------------------

def goes(truth: Row, p: int, q: int) -> Row:
    return tuple(q if at == p else 0 if at == q else at for at in truth)


def rename(s: State, p: int, q: int) -> State:
    return s._replace(work=put(put(s.work, q, s.work[p - 1]), p, NONE), truth=goes(s.truth, p, q))


def by_hand(s: State, rule: Rule) -> Iterator[State]:
    names, work, truth = rule.names, s.work, s.truth
    for p, q in product(names, names):
        if p == q or work[p - 1] == NONE:
            continue
        if work[q - 1] == NONE:
            yield rename(s, p, q)
        elif work[p - 1][0] == work[q - 1][0] and truth[work[q - 1][0] - 1] == q:
            yield s._replace(work=put(put(work, q, work[p - 1]), p, NONE))
        else:
            yield rename(s, p, q)
    for p in names:
        d, t, _ = held = work[p - 1]
        for new in range(t, 2) if held != NONE else ():
            if (d, new, 1) != held and all(title(work[q - 1]) != (d, new) for q in names if q != p):
                yield s._replace(work=put(work, p, (d, new, 1)))
        if held == NONE:
            for d in DOCS:
                if truth[d - 1] == 0 and all(s.mean[n - 1] != d for n in rule.given):
                    yield s._replace(work=put(work, p, (d, 0, 0)), truth=put(truth, d, p))
            for n in rule.given:
                mean = s.mean[n - 1]
                if mean and (n, 0) in s.know[n - 1] and truth[mean - 1] and work[truth[mean - 1] - 1][1] == 1:
                    yield s._replace(work=put(work, p, (n, 0, 0)))
        elif p not in truth:
            yield s._replace(work=put(work, p, NONE))
    for n in NUMS:
        if s.ln[n - 1]:
            d, place = s.mean[n - 1], rule.place(n)
            stands = work[place - 1]
            back = d and stands[0] == d and (not truth[d - 1] or work[truth[d - 1] - 1][0] != d
                                             or stands[1] >= work[truth[d - 1] - 1][1])
            yield s._replace(ln=put(s.ln, n, 0), said=put(s.said, n, 0), truth=put(truth, d, place) if back else truth)


def adopts(s: State, rule: Rule) -> Iterator[State]:
    if len(rule.given) == len(NUMS):
        return
    n = min(k for k in NUMS if k not in rule.given)
    for p in rule.free():
        c = s.work[p - 1]
        if p in (s.ln[k - 1] for k in rule.given) or rule.taken(p) or any(k in rule.open and rule.record(c, k) for k in rule.given):
            continue
        twins = [k for k in rule.given if rule.at[k] and title(s.work[rule.at[k] - 1]) == title(c)]
        own = [e for e in DOCS if s.truth[e - 1] == p and all(s.mean[k - 1] != e for k in twins)]
        mean = tuple((own[0] if own else 0) if m == n else
                     0 if s.mean[m - 1] and s.truth[s.mean[m - 1] - 1] == p and not rule.record(c, m) else s.mean[m - 1] for m in NUMS)
        truth = list(s.truth)
        for e in DOCS:
            its = [k for k in twins if s.mean[k - 1] == e]
            if s.truth[e - 1] == p and its:
                truth[e - 1] = rule.at[its[0]]
        yield s._replace(led=put(s.led, n, p), know=put(s.know, n, frozenset({title(c)})), top=put(s.top, n, c), mean=mean,
                         truth=tuple(truth))


# -- the answers ---------------------------------------------------------------------------------------------------------

def answers(s: State, rule: Rule) -> Iterator[State]:
    work, truth, mean = s.work, s.truth, s.mean
    new = [q for q in rule.names if work[q - 1] == NONE and not rule.taken(q)]

    def own(n: int, p: int) -> bool:
        return mean[n - 1] != 0 and truth[mean[n - 1] - 1] == p

    def would(n: int, p: int) -> bool:
        return rule.relined(tuple(p if m == n else 0 if at == p else at for m, at in zip(NUMS, s.ln))).counts(n)

    def relink(n: int, p: int) -> Iterator[State]:
        if not (n in rule.open or rule.at[n] == p) or any(m != n and rule.at[m] == p and m not in rule.open for m in rule.given):
            return
        if would(n, p):
            if s.ln[n - 1] != p:
                yield s._replace(ln=put(s.ln, n, p))
            return
        for q in new:
            yield rename(s, p, q)._replace(ln=put(s.ln, n, q))

    def at_document(n: int) -> Iterator[State]:
        for p in rule.names:
            if own(n, p):
                yield from relink(n, p)

    for n in rule.lost():
        place = rule.place(n)
        if mean[n - 1] and truth[mean[n - 1] - 1] == 0 and work[place - 1] == NONE:
            yield s._replace(work=put(work, place, s.top[n - 1]), truth=put(truth, mean[n - 1], place))
        yield from at_document(n)
    wrong = rule.wrong()
    for p in wrong:
        for q in new:
            yield rename(s, p, q)
    for n in rule.given:
        p = truth[mean[n - 1] - 1] if mean[n - 1] else 0
        if p in rule.free() and n not in rule.open and work[rule.at[n] - 1][0] == work[p - 1][0]:
            yield s._replace(work=put(work, p, NONE), truth=put(truth, mean[n - 1], rule.at[n]))
    for p in rule.free() - wrong:
        may = rule.may(p)
        mine = [n for n in may if own(n, p)]
        for n in mine:
            yield from relink(n, p)
        if mine:
            continue
        if rule.taken(p):
            for q in new:
                yield rename(s, p, q)
        elif any(rule.record(work[p - 1], n) for n in may) and p not in truth:
            yield s._replace(work=put(work, p, NONE))
    for n in rule.dead():
        line = s.ln[n - 1]
        if own(n, line) and rule.barred(line, n) and not rule.anothers(work[line - 1], n):
            yield from relink(n, line)
        elif not (own(n, line) and any(s.ln[m - 1] == line for m in rule.given if m != n)):
            p = truth[mean[n - 1] - 1] if mean[n - 1] else 0
            yield s._replace(ln=put(s.ln, n, p if p not in (0, rule.place(n), line) and would(n, p) else 0))


def replies(s: State, rule: Rule) -> Iterator[State]:
    for after in answers(s, rule):
        said = []
        for n in NUMS:
            at = after.truth[s.mean[n - 1] - 1] if s.mean[n - 1] else None
            over = at is not None and (at == (s.mln[n - 1] or s.led[n - 1]) or at != s.said[n - 1])
            said.append(after.ln[n - 1] or (0 if over else s.said[n - 1]))
        yield after._replace(said=tuple(said))


# -- the Default branch --------------------------------------------------------------------------------------------------

def landing(s: State, rule: Rule, numbers: set[int]) -> State:
    main, work = s.main, s.work
    at = {n: rule.at.get(n, 0) for n in NUMS}
    place = {n: rule.place(n) for n in NUMS}

    def one(n: int) -> bool:
        return bool(s.seed[n - 1]) and work[at[n] - 1] == main[place[n] - 1] and main[at[n] - 1] == NONE and work[place[n] - 1] == NONE

    moves = {n for n in numbers if at[n] != place[n] and one(n)}
    mean = []
    for n in NUMS:
        d = s.mean[n - 1]
        if d and n in numbers:
            there, document = work[at[n] - 1], s.truth[d - 1]
            if document == 0 and there[0] != d or document and title(there) != title(work[document - 1]):
                d = 0
        mean.append(d)

    def each(held: tuple, new) -> tuple:
        return tuple(new(n) if n in numbers else held[n - 1] for n in NUMS)
    return s._replace(
        main=work, base=work, mln=each(s.mln, lambda n: 0 if at[n] == s.led[n - 1] else at[n]),
        edge=s.edge | {(place[n], at[n]) for n in moves},
        seed=each(s.seed, lambda n: s.seed[n - 1] | {at[n]} if not s.seed[n - 1] or at[n] != place[n] and n not in moves
                  else s.seed[n - 1]),
        had=each(s.had, lambda n: s.had[n - 1] | {at[n]}), know=each(s.know, lambda n: s.know[n - 1] | {title(work[at[n] - 1])}),
        top=each(s.top, lambda n: work[at[n] - 1]), mean=tuple(mean),
        walk=tuple(at[n] if n in numbers else place[n] if n in rule.given else 0 for n in NUMS))


def steps(s: State, rule: Rule, bounds: Bounds) -> Iterator[State]:
    if s.hands < bounds.hands:
        for after in by_hand(s, rule):
            yield after._replace(hands=s.hands + 1)
    yield from adopts(s, rule)
    yield from replies(s, rule)
    if s.base != s.work:
        yield s._replace(base=s.work, walk=tuple(rule.there(n) if n in rule.given else 0 for n in NUMS))
    at, green = {n for n in rule.given if rule.at[n]}, rule.green()
    if green and (s.work != s.main or any(not s.seed[n - 1] for n in at)):
        yield landing(s, rule, at)
    if not green and s.reds < bounds.reds and s.work != s.main:
        yield landing(s, rule, {n for n in at if rule.record(s.work[rule.at[n] - 1], n)})._replace(reds=s.reds + 1)
    if s.work == s.main and any(s.mln[n - 1] for n in rule.given):
        yield s._replace(led=tuple(rule.place(n) for n in NUMS), mln=(0, 0, 0),
                         seed=tuple(s.seed[n - 1] | {rule.place(n)} if s.seed[n - 1] else frozenset() for n in NUMS),
                         ln=tuple(0 if s.ln[n - 1] == rule.place(n) or n in rule.given and s.ln[n - 1] in rule.had[n] else s.ln[n - 1]
                                  for n in NUMS))


def first(bounds: Bounds) -> State:
    main = tuple((p, 0, 0) if p <= 2 else NONE for p in range(1, bounds.names + 1))
    had = (frozenset({1}), frozenset({2}), frozenset())
    return State(main, main, (0, 0, 0), (1, 2, 0), (0, 0, 0), had, frozenset(), had, main, (1, 2, 0),
                 (frozenset({(1, 0)}), frozenset({(2, 0)}), frozenset()), ((1, 0, 0), (2, 0, 0), NONE), (1, 2, 0), (1, 2, 0), (0, 0, 0))


def graph(bounds: Bounds) -> Iterator[tuple[State, Rule]]:
    """Each state that the machine reaches, once, with the rule over its tree."""
    ahead = [first(bounds)]
    seen = set(ahead)
    while ahead:
        state = ahead.pop()
        rule = Rule(state)
        yield state, rule
        for after in steps(state, rule, bounds):
            if after not in seen:
                seen.add(after)
                ahead.append(after)


# -- the same tree, in the values of the function --------------------------------------------------------------------------

@cache
def _document(c: Ver) -> Doc:
    return Doc(f"{c}", f"{c}", f"{title(c)}")


def as_tree(s: State, rule: Rule) -> Tree:
    """The tree of a state, as the one function reads it (`support.placerule`)."""
    names = " abcde"
    entries = {n: Entry(frozenset(names[p] for p in rule.had[n]), names[rule.place(n)], names[s.led[n - 1]],
                        tuple(names[p] for p in ([s.walk[n - 1]] if rule.stands(s.walk[n - 1]) else rule.exact(n))),
                        _document(s.top[n - 1]), frozenset({f"{s.top[n - 1]}"}), frozenset(map(str, s.know[n - 1])))
               for n in rule.given}
    return Tree(entries, {names[p]: _document(s.work[p - 1]) for p in rule.names if s.work[p - 1] != NONE},
                {n: names[s.ln[n - 1]] for n in rule.given if s.ln[n - 1]},
                frozenset(names[p] for p in rule.names if s.work[p - 1] != s.main[p - 1]))


def said(rule: Rule) -> Told:
    """What the model's rule says of that tree. Of a line beside a finding at its file it says nothing, but where another line
    names that file too."""
    names, wrong, files = " abcde", rule.wrong(), {}
    for p in rule.names:
        owners = frozenset(n for n in rule.given if p in rule.had[n])
        if p in wrong:
            files[names[p]] = (NAME, owners, frozenset(n for n in rule.open if rule.record(rule.T[p - 1], n)))
        elif p in rule.free() and (may := rule.may(p)):
            files[names[p]] = (MAY, frozenset(may))
        elif p in rule.free() and owners:
            files[names[p]] = (HAD, owners)
    return Told({n: names[p] if p else None for n, p in rule.at.items()}, files,
                {n: () for n in rule.dead() if names[rule.L[n - 1]] not in files or rule.L.count(rule.L[n - 1]) > 1})
