"""Two Citations of one page, in the machine of `support/titlemodel.py`: a `State` whose trees hold a pair of lines, each told the
section it meant. Every act is a commit, made past the hook, but for what is done in a merge in progress."""

from __future__ import annotations

from collections.abc import Iterator
from typing import NamedTuple

from support import titlemodel as model
from support.titlemodel import ASKED, SILENT, STALE, Answer, Bounds, Commit, Doc, Line, Record, Sec, State, Tree

BOTH = (0, 1)


class Question(NamedTuple):
    """What a Citation is asked: the Address where its section last stood, the title and the text there, the commit that does not
    tell, and the one that wrote the line, where the page's own line does not hold it, 0 where it does."""

    place: int
    title: int
    text: int
    change: int
    enters: int


def of(s: State, i: int) -> State:
    """The state with the Citation `i` alone."""
    def cut(tree: Tree) -> Tree:
        return tree._replace(line=tree.line[i])
    return s._replace(commits=tuple(c._replace(tree=cut(c.tree)) for c in s.commits), tree=cut(s.tree), meant=s.meant[i])


def question(b: Bounds, one: State) -> Question | None:
    """What the Citation of `one` is asked; None where it is not."""
    if not one.tree.line.addr or not one.tree.line.by or model.judge(b, one).kind != ASKED:
        return None
    commits, tip = model.becoming(one, one.tree)
    page = model.pages(b, commits, one.record, one.tree, tip)
    done = model.Judge(b, commits, one.record).walk(page, one.tree.line)
    was, wrote = page.docs[done.at].secs[done.place - 1], page.made[done.at]
    return Question(done.place, was.title, was.text, page.made[done.at + 1],
                    wrote if not done.at and wrote not in model.chain(commits, tip) else 0)


def answered(b: Bounds, s: State, i: int, asked: list[Question | None]) -> Tree | None:
    """The tree once one command answers that the Citation `i` still means its section: each Citation asked about at its Address
    takes the answer. None where that section is gone, or shares its title."""
    spot = model.here(of(s, i))
    if not spot or len(model.titled(s.tree.doc, s.tree.doc.secs[spot - 1].title)) > 1:
        return None
    lines, answers = list(s.tree.line), s.tree.answers
    for j in BOTH:
        if asked[j] and asked[j].place == asked[i].place:
            after = model.answered(b, of(s, j)._replace(meant=s.meant[i]))
            lines[j], answers = after.line, answers | after.answers
    return s.tree._replace(line=tuple(lines), answers=answers)


def graph(b: Bounds, text: int) -> Iterator[State]:
    """Each state within the bounds, once. `text` 0: no section has a text; else each its own."""
    tree = Tree((("a", Doc(1, (Sec(1, 1, text and 11),))),), "a", line=(Line(1, 1), Line()))
    met = {State((Commit(tree),), (1, 1), 0, tree, Record("a", frozenset(), frozenset({1})), (1, 0), 0)}
    level = list(met)
    while level:
        yield from level
        some = {after if len({*after.heads}) > 1 else after._replace(on=0) for s in level for after in _steps(b, text, s)} - met
        met |= some
        level = list(some)


def _put(held: tuple, at: int, value: object) -> tuple:
    return (*held[:at], value, *held[at + 1:])


def _committed(s: State, tree: Tree, second: int = 0) -> State:
    c = len(s.commits) + 1
    tree = tree._replace(line=tuple(Line(one.addr, one.by or c) if one.addr else one for one in tree.line))
    return s._replace(commits=(*s.commits, Commit(tree, s.tip, second)), tree=tree, heads=_put(s.heads, s.on, c), merging=0)


def _steps(b: Bounds, text: int, s: State) -> Iterator[State]:
    t, room = s.tree, len(s.commits) < b.commits
    if s.acts < b.acts:
        done = s._replace(acts=s.acts + 1)
        if room and not s.merging:
            yield from (_committed(done, t.put(t.doc._replace(secs=secs))) for secs in _edited(b, text, s))
            if not s.meant[1]:
                for k, one in enumerate(t.doc.secs, 1):
                    yield _committed(done, t._replace(line=(t.line[0], Line(k))))._replace(meant=(s.meant[0], one.id))
        if room or s.merging:
            for tree in _repaired(b, s):
                yield done._replace(tree=tree) if s.merging else _committed(done, tree)
    if s.merging:
        yield _committed(s, t, s.merging)
        return
    yield s._replace(on=1 - s.on, tree=s.commits[s.heads[1 - s.on] - 1].tree)
    if room:
        yield from _landed(b, s)


def _edited(b: Bounds, text: int, s: State) -> Iterator[tuple[Sec, ...]]:
    """The sections after one change: the same ones in "note", a commit that leaves the page."""
    secs = s.tree.doc.secs
    new = 1 + max(2, *(one.id for c in s.commits for one in c.tree.doc.secs))
    if "note" in b.kinds:
        yield secs
    for title in b.titles:
        other = Sec(new, title, text and 10 + new)
        if "insert" in b.kinds and len(secs) < 3:
            yield (other, *secs)
        for k, one in enumerate(secs):
            if title != one.title:
                yield _put(secs, k, one._replace(title=title))
                yield _put(secs, k, other)


def _repaired(b: Bounds, s: State) -> Iterator[Tree]:
    """What the author does of a Citation that is refused: the repair; the answer, where one question is asked; else the line."""
    asked = [question(b, of(s, i)) for i in BOTH]
    for i in BOTH:
        one = of(s, i)
        if not one.tree.line.addr or (found := model.judge(b, one)).taken or found.kind == SILENT:
            continue
        spot = found.to if found.kind == STALE else model.here(one)
        if asked[i] and spot:
            tree = answered(b, s, i, asked)
            if not tree or len({held for held in asked if held and held.place == asked[i].place}) == 1:
                yield from [tree] if tree else []
                continue
        yield s.tree._replace(line=_put(s.tree.line, i, Line(spot)))


def _three(base: object, mine: object, their: object) -> object | None:
    """What git's merge of three versions gives; None for a conflict."""
    return mine if their in (base, mine) else their if mine == base else None


def _landed(b: Bounds, s: State) -> Iterator[State]:
    """The other branch merged into this one, in a commit or still in progress, or this one moved forward to it."""
    ours, theirs = s.tip, s.heads[1 - s.on]
    fork = max(model.above(s.commits, ours) & model.above(s.commits, theirs))
    base, mine, their = (s.commits[c - 1].tree for c in (fork, ours, theirs))
    if fork == ours != theirs:
        yield s._replace(heads=(theirs, theirs), tree=their)
    if fork in (ours, theirs) or any(
            tree.line[i].addr and model.judge(b, of(s._replace(tree=tree, heads=(c, c)), i)).taken
            for c, tree in ((ours, mine), (theirs, their)) for i in BOTH):
        return
    doc, *line = (_three(*held) for held in ((base.doc, mine.doc, their.doc), *zip(base.line, mine.line, their.line)))
    if doc is None or None in line:
        return
    for answers in {mine.answers | their.answers, frozenset(a._replace(n=n) for a in mine.answers | their.answers for n in range(
            1, sum(model.copies(held, a) for held in (mine.answers, their.answers)) - model.copies(base.answers, a) + 1))}:
        joined = mine.put(doc)._replace(line=tuple(line), answers=answers)
        yield _committed(s, joined, theirs)
        yield s._replace(tree=joined, merging=theirs)
