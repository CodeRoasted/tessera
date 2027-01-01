"""The machine of `models/one-title/OneTitle.tla`, with no rule taken out and no limit let in, in Python: `graph` gives each
state that `Next` reaches within the bounds, and `judge` is the model's `Judge`. TLC 1.7.4 gives the same count of distinct
states for each `Bounds` of `test_identity_title_model_steps.py`; `RULES` is the text it was compared at. The names are the
model's. What no check can read, which section is which (`id`), is in the states, so a promise can be asked of the code."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from hashlib import sha256
from typing import NamedTuple

from support.world import REPO

RULES = "8d522586134edb1c6f4ff27cf471fbf133956176d605af2181adc012c5e73449"
DRAFT = "draft"
FOUND, ABSENT, UNTOLD = "found", "absent", "not told"
OURS, ANOTHERS, NOBODYS = "ours", "another's", "nobody's"
SILENT, STALE, ASKED = "silent", "stale", "asked"


class Bounds(NamedTuple):
    starts: tuple[str, ...]
    titles: tuple[int, ...]
    kinds: tuple[str, ...]
    acts: int
    commits: int
    free: tuple[str, ...] = ("a",)
    branches: bool = False
    old: bool = False
    drafted: bool = False
    stranger: str = "none"


class Sec(NamedTuple):
    id: int
    title: int
    text: int


class Doc(NamedTuple):
    head: int
    secs: tuple[Sec, ...]


class Line(NamedTuple):
    addr: int = 0
    by: int = 0


class Answer(NamedTuple):
    addr: int
    title: int
    at: int
    to: int
    text: int
    n: int


class Tree(NamedTuple):
    files: tuple[tuple[str, Doc], ...]
    at: str
    relinks: frozenset[str] = frozenset()
    line: Line = Line()
    answers: frozenset[Answer] = frozenset()

    @property
    def doc(self) -> Doc:
        return dict(self.files)[self.at]

    def put(self, doc: Doc | None, at: str | None = None) -> Tree:
        """The page as `doc`, or, `at` another name, moved there."""
        files = {**dict(self.files), self.at: doc}
        if at is not None:
            files[at] = files.pop(self.at)
        return self._replace(files=tuple(sorted(files.items())), at=at or self.at)


class Commit(NamedTuple):
    tree: Tree
    first: int = 0
    second: int = 0


class Record(NamedTuple):
    last: str = ""
    docs: frozenset[Doc] = frozenset()
    heads: frozenset[int] = frozenset()


class State(NamedTuple):
    commits: tuple[Commit, ...]
    heads: tuple[int, int]
    on: int
    tree: Tree
    record: Record
    meant: int
    acts: int
    merging: int = 0
    given: frozenset[Answer] = frozenset()
    """The commit that a merge in progress brings in, 0 for none, and the answers that git gave that merge."""

    @property
    def tip(self) -> int:
        return self.heads[self.on]


class Pages(NamedTuple):
    """The versions from the commit that wrote the line, oldest first; `whose` says of each file of that commit whose it is, and
    `came` which of them the merge brought in, where the chain does not hold it, else None."""

    told: str
    docs: tuple[Doc | None, ...]
    said: tuple[frozenset[Answer], ...]
    made: tuple[int, ...]
    whose: tuple[tuple[str, str], ...] | None
    came: frozenset[str]


class Verdict(NamedTuple):
    kind: str
    to: int = 0
    taken: bool = False
    why: str = "walk"


class Walk(NamedTuple):
    """The Address where the line is followed to, 0 where it is asked; the version where that ends, counted from 0, -1 where
    nothing tells the page; the Address there; and whether the accepted silence was met."""

    to: int
    at: int
    place: int
    taken: bool


def rules() -> str:
    """The digest of the model's text below its heading."""
    text = (REPO / "models/one-title/OneTitle.tla").read_text("utf-8")
    return sha256(text[text.index("EXTENDS"):].encode()).hexdigest()


def page(start: str) -> Doc:
    texts = {"stubs": (1, 1), "own": (11, 12), "items": (0, 0)}.get(start, (11,))
    return Doc(1, tuple(Sec(n, n, text) for n, text in enumerate(texts, 1)))


STRANGE = Doc(9, (Sec(8, 8, 18), Sec(9, 1, 19)))


def initial(b: Bounds) -> Iterator[State]:
    at = DRAFT if b.drafted else "a"
    past = frozenset(Answer(1, 1, 1, to, 1, 1) for to in (1, 2))
    for start in b.starts:
        for answers in (frozenset(), past) if b.old else (frozenset(),):
            doc, cited = page(start), start == "cited"
            tree = Tree(((at, doc),), at, line=Line(1, 1) if cited else Line(), answers=answers)
            now = tree.put(doc._replace(secs=(doc.secs[0]._replace(title=2),))) if start == "away" else tree
            record = Record() if b.drafted else Record("a", frozenset({doc}), frozenset({1}))
            yield State((Commit(tree),), (1, 1), 0, now, record, int(cited), 0)


# -- the page, from version to version

@lru_cache(None)
def above(commits: tuple[Commit, ...], c: int) -> frozenset[int]:
    return frozenset({c}) | above(commits, commits[c - 1].first) | above(commits, commits[c - 1].second) if c else frozenset()


def chain(commits: tuple[Commit, ...], c: int) -> list[int]:
    out = []
    while c:
        out.append(c)
        c = commits[c - 1].first
    return out


def linked(old: Tree, new: Tree) -> bool:
    return (old.at != DRAFT or new.at == DRAFT) and (
        old.at == new.at or old.doc == new.doc and new.at not in dict(old.files))


def whose(b: Bounds, record: Record, name: str, doc: Doc) -> str:
    if b.stranger == "known" and doc.head == 9:
        return ANOTHERS
    return OURS if name == DRAFT or doc in record.docs or doc.head in record.heads else NOBODYS


def reach(line: list[Tree]) -> int:
    """How many versions, newest first, the page is followed through."""
    return next((i for i in range(1, len(line)) if not linked(line[i], line[i - 1])), len(line))


def stood(owners: dict[str, str], came: frozenset[str]) -> tuple[str, str | None]:
    """Which file of an old commit was the page, `came` those that a merge brought in."""
    held = [name for name, owner in owners.items() if owner != ANOTHERS]
    ours = [name for name in held if owners[name] == OURS]
    brought = [name for name in held if name in came]
    for one in (ours, brought):
        if len(one) == 1:
            return FOUND, one[0]
    return (UNTOLD if held else ABSENT), None


def pages(b: Bounds, commits: tuple[Commit, ...], record: Record, t: Tree, tip: int) -> Pages:
    made = [0, *chain(commits, tip)]
    line = [t, *(commits[c - 1].tree for c in made[1:])]
    by, last = t.line.by, reach(line)
    enters = max(i for i in range(1, len(made)) if by in above(commits, made[i])) + 1
    within = enters <= last

    def newest(n: int) -> tuple:
        some = range(n - 1, -1, -1)
        return tuple(line[i].doc for i in some), tuple(line[i].answers for i in some), tuple(made[i] for i in some)
    if within and made[enters - 1] == by:
        return Pages(FOUND, *newest(enters), None, frozenset())
    old = commits[by - 1].tree
    files = dict(old.files)
    owners = {name: whose(b, record, name, doc) for name, doc in files.items()}
    merge = line[enters - 1]
    came = frozenset(name for name, doc in files.items() if owners[name] != ANOTHERS and (
        name == merge.at or doc == merge.doc and merge.at not in files)) if within else frozenset()
    told, name = stood(owners, came)
    docs, said, commits_ = newest(enters if within else last)
    return Pages(told, (files.get(name), *docs), (old.answers, *said), (by, *commits_), tuple(sorted(owners.items())), came)


# -- the rule

def at(doc: Doc, k: int) -> Sec | None:
    return doc.secs[k - 1] if 1 <= k <= len(doc.secs) else None


def titled(doc: Doc, title: int) -> list[int]:
    return [i for i, s in enumerate(doc.secs, 1) if s.title == title]


def alike(doc: Doc, s: Sec) -> int:
    return sum((other.title, other.text) == (s.title, s.text) for other in doc.secs)


def seen(doc: Doc) -> tuple[tuple[int, int], ...]:
    """What a reader can read of a page."""
    return tuple((s.title, s.text) for s in doc.secs)


def onward(old: Doc | None, new: Doc, k: int) -> int:
    if old is None or at(old, k) is None:  # it never held a section
        return k if old == new else 0
    if seen(old) == seen(new):
        return k
    s, n = at(old, k), at(new, k)
    stands = titled(new, s.title)
    if len(titled(old, s.title)) == len(stands) == 1:
        return stands[0]
    return k if n is not None and (n.title, n.text) == (s.title, s.text) and alike(old, s) == alike(new, n) == 1 else 0


def copies(answers: frozenset[Answer], a: Answer) -> int:
    return sum(b[:5] == a[:5] for b in answers)


def brought(said: tuple[frozenset[Answer], ...], i: int, s: int) -> set[Answer]:
    """What version `s` holds, the last one too, and none before it since version `i`."""
    before = frozenset().union(*said[i:s])
    return {a for a in said[s] - before if copies(said[s], a) <= copies(said[-1], a)}


def united(commits: tuple[Commit, ...], c: int, a: Answer) -> int:
    """How often the parents of the merge `c` hold a line together, 0 for no merge."""
    _, *parents = commits[c - 1]
    return sum(copies(commits[p - 1].tree.answers, a) for p in parents) if all(parents) else 0


def ends(answers: set[Answer], node: tuple[int, int], doc: Doc) -> set[int]:
    led: set[tuple[int, int]] = set()
    more = {(a.at, a.to) for a in answers if (a.addr, a.title) == node}
    while more - led:
        led |= more
        more = {(a.at, a.to) for a in answers if (a.addr, a.title) in led}
    return {k for k, title in led if titled(doc, title) == [k]}


class Judge:
    """The model's `Judge` over the commits of one state."""

    def __init__(self, b: Bounds, commits: tuple[Commit, ...], record: Record):
        self.b, self.commits, self.record = b, commits, record

    def held(self, c: int, cited: Line) -> list[int]:
        """The parents of the merge `c` that hold the line; none for a commit that is no merge."""
        first, second = self.commits[c - 1][1:] if c else (0, 0)
        return [p for p in dict.fromkeys((first, second)) if self.commits[p - 1].tree.line == cited] if second else []

    def own(self, new: set[Answer], c: int) -> set[Answer]:
        """The lines that the merge `c` itself writes: more of them than its parents hold together."""
        return {a for a in new if a.n > united(self.commits, c, a)} if c and self.commits[c - 1].second else set()

    def vouched(self, c: int, cited: Line) -> bool:
        held = self.held(c, cited)
        quiet = [p for p in held if self(self.commits[p - 1].tree, p).kind != ASKED]
        return quiet == held or any(seen(self.commits[p - 1].tree.doc) == seen(self.commits[c - 1].tree.doc) for p in quiet)

    def told(self, found: Pages, cited: Line, i: int, node: tuple[int, int]) -> tuple[int, int]:
        for s in range(i + 1, len(found.docs)):
            new = brought(found.said, i, s)
            own, stands = (ends(some, node, found.docs[s]) for some in (self.own(new, found.made[s]), new))
            if len(own) == 1 or len(stands) == 1 and self.vouched(found.made[s], cited):
                return s, (own if len(own) == 1 else stands).pop()
        return 0, 0

    def start(self, found: Pages, cited: Line, k: int) -> tuple[int, int]:
        """The version, counted from 0, and the Address from where the line is followed; -1 where nothing tells it."""
        if found.told != UNTOLD:
            return 0, k
        for s in range(1, len(found.docs)):
            good = {a for a in brought(found.said, 0, s)
                    if a.addr == a.at == k and a.title == a.to and titled(found.docs[s], a.to) == [k]}
            if self.own(good, found.made[s]) or good and self.vouched(found.made[s], cited):
                return s, k
        return -1, 0

    def bound(self, t: Tree, tip: int) -> bool:
        """Whether the number leads to the page."""
        names = {self.record.last} | t.relinks
        if t.at in names:
            return True
        line = [t, *(self.commits[c - 1].tree for c in chain(self.commits, tip))]
        return any(line[i].at in names for i in range(reach(line)))

    def __call__(self, t: Tree, tip: int) -> Verdict:
        cited, now = t.line, at(t.doc, t.line.addr)
        plain = Verdict(SILENT, why="plain") if now else Verdict(ASKED, why="none")
        if not self.bound(t, tip):
            return Verdict(ASKED, why="unbound")
        if not cited.by:
            return plain
        found = pages(self.b, self.commits, self.record, t, tip)
        if found.told == ABSENT or found.told == FOUND and at(found.docs[0], cited.addr) is None:
            return plain
        done = self.walk(found, cited)
        if done.at < 0:
            return Verdict(ASKED, why=UNTOLD)
        if not done.to:
            return Verdict(ASKED, taken=done.taken)
        return Verdict(SILENT, taken=done.taken) if done.to == cited.addr else Verdict(STALE, done.to, done.taken)

    def walk(self, found: Pages, cited: Line) -> Walk:
        i, k = self.start(found, cited, cited.addr)
        taken = False
        while 0 <= i < len(found.docs) - 1:
            old, new = found.docs[i], found.docs[i + 1]
            there = onward(old, new, k)
            if there:
                taken = taken or self.takes(old, new, at(old, k), at(new, there))
                i, k = i + 1, there
                continue
            s, there = self.told(found, cited, i, (k, getattr(at(old, k), "title", 0)))
            if not s:
                return Walk(0, i, k, taken)
            i, k = s, there
        return Walk(k, i, k, taken)

    meant = 0

    def takes(self, old: Doc, new: Doc, was: Sec, now: Sec) -> bool:
        """The one silence that the owner accepts, at a step."""
        def same(doc: Doc, one: int, text: bool) -> bool:
            return any(s.id == one and s.title == was.title and (not text or s.text == was.text) for s in doc.secs)
        return was is not None and was.id == self.meant != now.id and now.title == was.title and (
            not same(old, now.id, False) and not same(new, self.meant, False)
            or now.text == was.text and not same(old, now.id, True) and not same(new, self.meant, True)
            or seen(old) == seen(new))


def judge(b: Bounds, s: State, tree: Tree | None = None) -> Verdict:
    """What the rule says of the tree of `s`, or of `tree` in its place."""
    commits, tip = becoming(s, tree or s.tree)
    one = Judge(b, commits, s.record)
    one.meant = s.meant
    return one(tree or s.tree, tip)


def becoming(s: State, tree: Tree) -> tuple[tuple[Commit, ...], int]:
    """The commits and the tip that `tree` is judged on: a merge in progress, as the commit it becomes."""
    return ((*s.commits, Commit(tree, s.tip, s.merging)), len(s.commits) + 1) if s.merging else (s.commits, s.tip)


# -- the acts

def here(s: State) -> int:
    """Where the section that the line meant stands now, 0 for nowhere."""
    return next((i for i, one in enumerate(s.tree.doc.secs, 1) if one.id == s.meant), 0)


def answered(b: Bounds, s: State) -> Tree:
    """The tree once a person answered, who knows which section the line meant."""
    doc, spot = s.tree.doc, here(s)
    title = doc.secs[spot - 1].title
    t = s.tree.put(doc._replace(secs=tuple(
        one._replace(title=30 + one.id) if i != spot and one.title == title else one for i, one in enumerate(doc.secs, 1))))
    found = judge(b, s, t)
    if found.kind == SILENT:
        return t
    if found.kind == STALE:
        return t._replace(line=Line(found.to))
    commits, tip = becoming(s, t)
    known = pages(b, commits, s.record, t, tip)
    done = Judge(b, commits, s.record).walk(known, t.line)
    was = at(known.docs[done.at], done.place) if done.at >= 0 and known.docs[done.at] else None
    line = ((t.line.addr, title, spot, title, 0) if done.at < 0
            else (done.place, was.title, spot, title, was.text) if was else (done.place, 0, spot, title, 99))
    held = {a.n for a in t.answers.union(*known.said[max(done.at, 0):]) if a[:5] == line}
    times = 1 + max(len(held), united(commits, tip, Answer(*line, 1)) if s.merging else 0)
    return t._replace(answers=t.answers | {Answer(*line, n) for n in range(1, times + 1)},
                      line=t.line if spot == t.line.addr else Line(spot))


def steps(b: Bounds, s: State) -> Iterator[State]:
    """Each state that one act of `Next` makes of `s`."""
    t, other = s.tree, 1 - s.on
    tip = s.commits[s.tip - 1].tree
    clean, record = t == tip and not s.merging, len(b.free) > 1 or "head" in b.kinds or b.drafted
    if s.acts < b.acts:
        done = s._replace(acts=s.acts + 1)
        if (not t.line.addr or t.line.by) and t.answers == (s.given if s.merging else tip.answers):
            yield from (done._replace(tree=tree) for tree in edited(b, s))
        if t.at != DRAFT:
            for name in b.free:
                if name not in dict(t.files):
                    yield done._replace(tree=t.put(t.doc, name))
            if record and t.at not in t.relinks:
                yield done._replace(tree=t._replace(relinks=t.relinks | {t.at}))
            if record and not s.on and clean:
                new = Record(t.at, s.record.docs | {t.doc}, s.record.heads | {t.doc.head})
                if new != s.record:
                    yield done._replace(record=new)
        elif not s.on and "a" not in dict(t.files):
            yield done._replace(tree=t.put(t.doc, "a"), record=Record("a", frozenset({t.doc}), frozenset({t.doc.head})))
        if b.stranger != "none" and not any(STRANGE in dict(one.files).values() for one in (t, *(c.tree for c in s.commits))):
            for name in b.free:
                if name not in dict(t.files):
                    yield done._replace(tree=t._replace(files=tuple(sorted((*t.files, (name, STRANGE))))))
        if not s.meant:
            for k, one in enumerate(t.doc.secs, 1):
                yield done._replace(tree=t._replace(line=Line(k)), meant=one.id)
        if t.line.addr and t.at != DRAFT:
            found = judge(b, s)
            if not found.taken and found.kind == STALE:
                yield done._replace(tree=t._replace(line=Line(found.to)))
            if not found.taken and found.kind == ASKED and "answer" in b.kinds and found.why != "unbound" and here(s):
                yield done._replace(tree=answered(b, s))
    if not clean and len(s.commits) < b.commits:
        c = len(s.commits) + 1
        signed = t._replace(line=Line(t.line.addr, c)) if t.line.addr and not t.line.by else t
        yield s._replace(commits=(*s.commits, Commit(signed, s.tip, s.merging)), tree=signed, heads=_put(s.heads, s.on, c),
                         merging=0, given=frozenset())
    if b.branches and clean:
        if t.at != DRAFT:
            yield s._replace(on=other, tree=s.commits[s.heads[other] - 1].tree)
        yield from landed(b, s)


def _put(held: tuple, at: int, value: object) -> tuple:
    return (*held[:at], value, *held[at + 1:])


def edited(b: Bounds, s: State) -> Iterator[Tree]:
    t, doc = s.tree, s.tree.doc
    secs = doc.secs

    def becomes(new: tuple[Sec, ...]) -> Tree:
        return t.put(doc._replace(secs=new))
    if "insert" in b.kinds and len(secs) < 3:
        used = {8, 9} | {one.id for tree in (t, *(c.tree for c in s.commits)) for _, d in tree.files for one in d.secs}
        new = next(i for i in range(3, 13) if i not in used)
        for title in b.titles:
            for text in (1, 10 + new):
                for k in range(len(secs) + 1):
                    yield becomes((*secs[:k], Sec(new, title, text), *secs[k:]))
    for k, one in enumerate(secs):
        if "remove" in b.kinds and len(secs) > 1:
            yield becomes(_put(secs, k, one)[:k] + secs[k + 1:])
        if "retitle" in b.kinds:
            yield from (becomes(_put(secs, k, one._replace(title=title))) for title in b.titles if title != one.title)
        if "reword" in b.kinds and 1 <= one.text <= 19:
            yield becomes(_put(secs, k, one._replace(text=20 + one.id)))
    if "head" in b.kinds and doc.head == 1:
        yield t.put(doc._replace(head=2))
    if "back" in b.kinds:
        for commit in s.commits:
            was = commit.tree
            if was.at == t.at and was.doc != doc:
                yield t.put(was.doc)
                yield t.put(was.doc)._replace(answers=was.answers)


def landed(b: Bounds, s: State) -> Iterator[State]:
    """The other branch merged into this one, or this one moved forward to it."""
    ours, theirs = s.tip, s.heads[1 - s.on]
    fork = max(above(s.commits, ours) & above(s.commits, theirs))
    if fork == theirs:
        return
    base, mine, their = (s.commits[c - 1].tree for c in (fork, ours, theirs))
    if fork == ours:
        yield s._replace(heads=_put(s.heads, s.on, theirs), tree=their)
    if len(s.commits) >= b.commits or any(
            tree.line.addr and tree.at != DRAFT and judge(b, s._replace(tree=tree, heads=(c, c))).taken
            for c, tree in ((ours, mine), (theirs, their))):
        return
    same = [(tree.files, tree.at) == (base.files, base.at) for tree in (mine, their)]
    if not any(same) or base.line not in (mine.line, their.line):
        return
    files = their if same[0] else mine
    joined = Tree(files.files, files.at, mine.relinks | their.relinks, their.line if mine.line == base.line else mine.line)
    both = mine.answers | their.answers
    added = frozenset(a._replace(n=n) for a in both for n in range(
        1, copies(mine.answers, a) + copies(their.answers, a) - copies(base.answers, a) + 1))
    c = len(s.commits) + 1
    for answers in {both, added}:
        tree = joined._replace(answers=answers)
        yield s._replace(commits=(*s.commits, Commit(tree, ours, theirs)), tree=tree, heads=_put(s.heads, s.on, c))
        if "open" in b.kinds:
            yield s._replace(tree=tree, merging=theirs, given=answers)


def graph(b: Bounds) -> Iterator[State]:
    """Each distinct state, once, in the order that a breadth-first search meets it."""
    met = dict.fromkeys(initial(b))
    level = list(met)
    while level:
        yield from level
        level = [after for state in level for after in steps(b, state) if after not in met and met.setdefault(after, None) is None]
