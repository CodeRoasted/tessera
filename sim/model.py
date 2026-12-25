"""Random histories of `pub`, the true identity of every section kept beside them.

A section is (title, body, uid): `uid` is the truth, which no rule may read. A commit is (parents, state, lines):
`state` maps an address such as "DEC-1.2" to its section, `lines` are the `section` and `confirm` lines its Moves file
holds. An act edits a working state; the lines are those a commit records against its first parent, as tessr writes
them. README.md lists what the model leaves out."""

from __future__ import annotations

import random
from collections import namedtuple

Sec = namedtuple("Sec", "title body uid")
Commit = namedtuple("Commit", "parents state lines")
Line = namedtuple("Line", "source title body target to")  # target None: dropped; a `confirm` has target == source

ACTS = ("move", "edit", "rename", "rewrite", "delete", "insert", "replace", "takeover", "swap", "insert_shift",
        "delete_shift", "comeback", "revert")

BASE = dict(
    weights=dict.fromkeys(ACTS, 1.0),
    line=0.7,        # a move, swap or shift records its `section` lines
    drop=0.5,        # a deletion records a dropped line
    confirm=0.5,     # a new title at the same address records a `confirm` line
    no_body=0.0,     # a `section` line in the old form, without a body
    more=0.0,        # chance of one more act in the same commit, again and again
    squash=0.0,      # a commit folded into the next one: its state is never seen, its lines stay
    landing=0.5,     # a squash also records the lines of the one step it makes, as `sync` does
    branch=0.15,     # a step is a branch and its merge
    pull=0.3,        # the merge was made by `git pull`: the former tip is its second parent
    reuse=0.5,       # a new address fills a hole; otherwise it is the first after the last
    empty=0.05,      # a body is empty
    stub=0.0,        # a body is a stock sentence that other sections also hold
    same=0.3,        # `replace` writes the new section under the old title
    retitle=0.15,    # a move changes the title too
    commits=(8, 24), docs=3, sections=(2, 5))

EVEN = {}
CAREFUL = dict(
    weights=dict(move=3, edit=10, rename=2, rewrite=.5, delete=1, insert=4, replace=.3, takeover=.2, swap=.3,
                 insert_shift=2, delete_shift=1, comeback=.3, revert=.5),
    line=.97, drop=.8, confirm=.9, more=.3, empty=.02, same=.1, reuse=.3)
CARELESS = dict(
    weights=dict(move=3, edit=4, rename=2, rewrite=2, delete=3, insert=4, replace=2, takeover=1, swap=.5,
                 insert_shift=1, delete_shift=1, comeback=.5, revert=.5),
    line=.5, drop=.1, confirm=.1, more=.3, reuse=.8, no_body=.2)
RENUMBER = dict(
    weights=dict(move=1, edit=4, rename=1, rewrite=.5, delete=.5, insert=1, replace=.3, takeover=.3, swap=1,
                 insert_shift=5, delete_shift=5, comeback=.3, revert=.5),
    line=.85, more=.2)
SQUASHED = dict(squash=.5, more=.2)
CALM = dict(
    weights=dict(move=4, edit=4, rename=2, delete=1, insert=2, comeback=.3, revert=.2),
    line=.9, commits=(2, 8), reuse=.2, retitle=0, branch=.05)
STUBS = dict(stub=.3)
SLIDE = dict(
    weights=dict(move=4, edit=4, rename=1, rewrite=.3, delete=.5, insert=2, replace=.5, takeover=2, swap=1,
                 insert_shift=4, delete_shift=5, comeback=.3, revert=.3),
    line=.6, drop=.2, stub=.2, reuse=.2)
MIXES = dict(calm=CALM, stubs=STUBS, even=EVEN, careful=CAREFUL, careless=CARELESS, renumber=RENUMBER, squashed=SQUASHED, slide=SLIDE)

FOUR = dict(common=1.0)    # every title is one of four
REAL = dict(common=0.08)   # 8 % are one of four words that every document uses, the rest are new
TITLES = dict(four=FOUR, real=REAL)


def doc(address: str) -> str:
    return address.split(".")[0]


def drawn(rng: random.Random) -> dict:
    """A mix nobody chose: every weight and every chance drawn at random."""
    return dict(
        weights={k: rng.random() ** 3 * 10 for k in ACTS},
        line=rng.uniform(.4, 1), drop=rng.random(), confirm=rng.random(), no_body=rng.choice((0, 0, .2)),
        more=rng.uniform(0, .5), squash=rng.choice((0, 0, .3, .6)), landing=rng.random(), branch=rng.uniform(0, .4),
        pull=rng.random(), reuse=rng.random(), empty=rng.uniform(0, .1), stub=rng.choice((0, 0, .05, .2)),
        same=rng.uniform(0, .5), retitle=rng.uniform(0, .4), commits=rng.choice(((2, 8), (8, 24), (20, 40))),
        docs=rng.randint(1, 4))


class History:
    def __init__(self, rng: random.Random, mix: dict, titles: dict) -> None:
        self.rng, self.p, self.common = rng, {**BASE, **mix}, titles["common"]
        self.kinds = [k for k in ACTS if self.p["weights"].get(k)]
        self.kind_weights = [self.p["weights"][k] for k in self.kinds]
        self.uids = self.texts = 0
        self.gone: list[tuple[str, Sec]] = []
        self.commits: list[Commit] = []
        self.tips: list[int] = []   # the commits a reader of `pub` could have fetched
        state = {}
        for d in range(1, self.p["docs"] + 1):
            for n in range(1, rng.randint(*self.p["sections"]) + 1):
                state[f"DEC-{d}.{n}"] = self.new(state)
        tip = self.add((), state, ())
        self.tips.append(tip)
        for _ in range(rng.randint(*self.p["commits"])):
            tip = self.merge(tip) if self.chance("branch") else self.commit(tip)
            self.tips.append(tip)
        self.tip = tip

    # small things
    def chance(self, name: str) -> bool:
        return self.rng.random() < self.p[name]

    def add(self, parents, state, lines) -> int:
        self.commits.append(Commit(parents, state, lines))
        return len(self.commits) - 1

    def title(self, unlike: str | None = None) -> str:
        while True:
            if self.rng.random() < self.common:
                title = self.rng.choice(("Context", "Example", "Limits", "Cost"))
            else:
                self.texts += 1
                title = f"t{self.texts}"
            if title != unlike:
                return title

    def body(self) -> str:
        if self.chance("empty"):
            return ""
        if self.chance("stub"):
            return "To be written."
        self.texts += 1
        return f"b{self.texts}"

    def new(self, state, title: str | None = None) -> Sec:
        self.uids += 1
        return Sec(title or self.title(), self.body(), self.uids)

    def free(self, state) -> str:
        d = f"DEC-{self.rng.randint(1, self.p['docs'])}"
        held = {int(a.split(".")[1]) for a in state if doc(a) == d}
        last = max(held, default=0)
        holes = [n for n in range(1, last) if n not in held]
        return f"{d}.{self.rng.choice(holes) if holes and self.chance('reuse') else last + 1}"

    # one commit
    def act(self, state: dict, said: dict[int, bool], base: Commit) -> dict | None:
        """One act on the working `state`; `said[uid]`: whether its author records what becomes of that section.
        Returns a state that replaces everything (`revert`), else None."""
        rng = self.rng
        kind = rng.choices(self.kinds, self.kind_weights)[0]
        if kind == "revert":
            return self.commits[base.parents[0]] if base.parents else None
        if kind == "comeback":
            if self.gone:
                a, sec = rng.choice(self.gone[-4:])
                if sec.uid not in {s.uid for s in state.values()}:
                    if rng.random() < .3:
                        sec = sec._replace(body=self.body())
                    state[self.free(state) if a in state else a] = sec
            return None
        if kind == "insert" or not state:
            state[self.free(state)] = self.new(state)
            return None
        a = rng.choice(sorted(state))
        sec = state[a]
        if kind == "move":
            b = self.free(state)
            del state[a]
            state[b] = sec._replace(title=self.title(sec.title)) if self.chance("retitle") else sec
            said[sec.uid] = self.chance("line")
        elif kind == "edit":
            state[a] = sec._replace(body=self.body())
        elif kind in ("rename", "rewrite"):
            state[a] = Sec(self.title(sec.title), self.body() if kind == "rewrite" else sec.body, sec.uid)
            said[sec.uid] = self.chance("confirm")
        elif kind in ("delete", "replace"):
            del state[a]
            said[sec.uid] = self.chance("drop")
            if kind == "replace":
                state[a] = self.new(state, sec.title if self.chance("same") else None)
        elif kind == "takeover":
            b = rng.choice(sorted(state))
            if b != a:
                said[state[b].uid], said[sec.uid] = self.chance("drop"), self.chance("line")
                state[b] = state.pop(a)
        elif kind == "swap":
            b = rng.choice(sorted(state))
            if b != a:
                said[sec.uid] = said[state[b].uid] = self.chance("line")
                state[a], state[b] = state[b], sec
        else:   # insert_shift, delete_shift: every later section of the document takes a new number
            d, n = a.split(".")
            after = {k: s for k, s in state.items() if doc(k) == d and int(k.split(".")[1]) >= int(n)}
            for k in after:
                del state[k]
            step, line = (1, self.chance("line")) if kind == "insert_shift" else (-1, self.chance("line"))
            for k, s in after.items():
                if k == a and step == -1:
                    said[s.uid] = self.chance("drop")
                    continue
                state[f"{d}.{int(k.split('.')[1]) + step}"] = s
                said[s.uid] = line
            if step == 1:
                state[a] = self.new(state)
        return None

    def recorded(self, before: dict, after: dict, said: dict[int, bool]) -> list[Line]:
        """The lines a commit writes for the sections whose authors record them, against the state before it."""
        where = {s.uid: (a, s) for a, s in after.items()}
        out = []
        for a, s in sorted(before.items()):
            b, t = where.get(s.uid, (None, None))
            if not said.get(s.uid) or b == a and t.title == s.title:
                continue
            body = None if b != a and self.chance("no_body") else s.body
            out.append(Line(a, s.title, body, b, t.title if t else ""))
        return out

    def commit(self, parent: int) -> int:
        base = self.commits[parent]
        start, state, lines, all_said = base.state, dict(base.state), list(base.lines), {}
        first = start
        while True:
            said: dict[int, bool] = {}
            while True:
                back = self.act(state, said, base)
                if back is not None:
                    state, lines, said, all_said = dict(back.state), list(back.lines), {}, {}
                    break
                if not self.chance("more"):
                    break
            lines += [l for l in self.recorded(start, state, said) if l not in lines]
            all_said.update(said)
            held = {s.uid for s in state.values()}
            self.gone += [(a, s) for a, s in start.items() if s.uid not in held]
            if not self.chance("squash"):
                break
            start = dict(state)     # squashed: the next acts start here, and nobody sees this state
        if start is not first and self.chance("landing"):
            lines += [l for l in self.recorded(first, state, all_said) if l not in lines]
        return self.add((parent,), state, tuple(lines))

    def merge(self, tip: int) -> int:
        ours, theirs = tip, tip
        for _ in range(self.rng.randint(1, 3)):
            theirs = self.commit(theirs)
        for _ in range(self.rng.randint(0, 3)):
            ours = self.commit(ours)
            self.tips.append(ours)
        base, one, two = (self.commits[i] for i in (tip, ours, theirs))
        at = [{s.uid: (a, s) for a, s in c.state.items()} for c in (base, one, two)]
        state, late, said = {}, [], {}
        for uid in sorted(at[0].keys() | at[1].keys() | at[2].keys()):
            was, x, y = (side.get(uid) for side in at)
            if x == y or y == was:
                got = x
            elif x == was:
                got = y
            elif x is None or y is None:
                got = self.rng.choice((x, y))
            else:           # both changed it: field by field, a field both changed taken from one side
                def pick(o, m, n):
                    return m if m == n or n == o else n if m == o else self.rng.choice((m, n))
                o = was or (None, Sec(None, None, uid))
                got = pick(o[0], x[0], y[0]), Sec(*(pick(*f) for f in zip(o[1], x[1], y[1])))
            if got is None:
                continue
            if got[0] in state:
                late.append(got[1])
            else:
                state[got[0]] = got[1]
        for s in late:      # two sections want one address: the later one is given another
            state[self.free(state)] = s
            said[s.uid] = self.chance("line")
        kept = [l for l in base.lines if l in one.lines and l in two.lines]
        lines = kept + [l for side in (one, two) for l in side.lines if l not in base.lines]
        lines = list(dict.fromkeys(lines))
        lines += [l for l in self.recorded(two.state, state, said) if l not in lines]
        parents = (theirs, ours) if ours != tip and self.chance("pull") else (ours, theirs)
        return self.add(parents, state, tuple(lines))
